"""Paper discovery: Semantic Scholar first, arXiv as fallback, JSON cache for offline demos.

Flow: look in cache -> if present show cached -> otherwise call API (timeout, try/except)
      -> remove duplicates -> save to cache -> rank by similarity to the query.
API keys (optional) are read from the environment variable SEMANTIC_SCHOLAR_API_KEY, never from code.
"""
import json
import os
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from src.data_loader import PAPER_CACHE_FILE

S2_URL = "https://api.semanticscholar.org/graph/v1/paper/search"
S2_FIELDS = "title,authors,year,venue,abstract,citationCount,url,openAccessPdf,externalIds"
ARXIV_URL = "https://export.arxiv.org/api/query"
TIMEOUT = 15
NO_ABSTRACT = "Abstract not available"
STOP = {"a", "an", "the", "of", "for", "and", "in", "on", "with", "using", "to", "by", "from", "based", "system", "via"}


def normalize_query(q: str) -> str:
    return re.sub(r"\s+", " ", (q or "").strip().lower())


def normalize_title(t: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (t or "").lower())


# ---------------- cache ----------------
def load_cache(path: Path = PAPER_CACHE_FILE) -> dict:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_cache(cache: dict, path: Path = PAPER_CACHE_FILE) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(cache, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


# ---------------- cleaning ----------------
def clean_paper(p: dict) -> dict:
    out = {k: p.get(k) for k in ("title", "authors", "year", "venue", "abstract", "citations", "url",
                                 "open_access_url", "doi", "source_api", "category")}
    out["title"] = (out["title"] or "Untitled").strip()
    out["abstract"] = (out["abstract"] or "").strip() or NO_ABSTRACT
    out["authors"] = out["authors"] or "Unknown authors"
    out["venue"] = out["venue"] or ""
    return out


def deduplicate(papers: list) -> list:
    """Remove duplicates by DOI, else by normalised title (keeps the first occurrence)."""
    seen, out = set(), []
    for p in papers:
        key = ("doi:" + p["doi"].lower()) if p.get("doi") else ("t:" + normalize_title(p.get("title", "")))
        if key in seen:
            continue
        seen.add(key)
        out.append(p)
    return out


# ---------------- API calls ----------------
def _s2_search(query: str, limit: int, session) -> list:
    headers = {}
    if os.environ.get("SEMANTIC_SCHOLAR_API_KEY"):
        headers["x-api-key"] = os.environ["SEMANTIC_SCHOLAR_API_KEY"]
    r = session.get(S2_URL, params={"query": query, "limit": limit, "fields": S2_FIELDS},
                    headers=headers, timeout=TIMEOUT)
    r.raise_for_status()
    papers = []
    for d in r.json().get("data", []) or []:
        oa = d.get("openAccessPdf") or {}
        papers.append(clean_paper(dict(
            title=d.get("title"), year=d.get("year"), venue=d.get("venue"), abstract=d.get("abstract"),
            authors=", ".join(a.get("name", "") for a in (d.get("authors") or [])[:6]),
            citations=d.get("citationCount"), url=d.get("url"), open_access_url=oa.get("url"),
            doi=(d.get("externalIds") or {}).get("DOI"), source_api="Semantic Scholar")))
    return papers


def _content_words(query: str) -> list:
    return [w for w in re.findall(r"[A-Za-z0-9]+", (query or "").lower()) if w not in STOP and len(w) > 1]


def arxiv_query_string(query: str, max_words: int = 5, joiner: str = "AND") -> str:
    words = _content_words(query)[:max_words]
    return f" {joiner} ".join(f"all:{w}" for w in words) if words else f"all:{query}"


def parse_arxiv_atom(xml_text: str) -> list:
    ns = {"a": "http://www.w3.org/2005/Atom", "x": "http://arxiv.org/schemas/atom"}
    root = ET.fromstring(xml_text)
    papers = []
    for e in root.findall("a:entry", ns):
        pdf = next((l.get("href") for l in e.findall("a:link", ns) if l.get("title") == "pdf"), None)
        cat = e.find("x:primary_category", ns)
        doi = e.find("x:doi", ns)
        papers.append(clean_paper(dict(
            title=" ".join((e.findtext("a:title", "", ns) or "").split()),
            abstract=" ".join((e.findtext("a:summary", "", ns) or "").split()),
            year=(e.findtext("a:published", "", ns) or "")[:4] or None,
            authors=", ".join(a.findtext("a:name", "", ns) for a in e.findall("a:author", ns)[:6]),
            venue="arXiv" + (f" [{cat.get('term')}]" if cat is not None else ""),
            citations=None, url=e.findtext("a:id", "", ns), open_access_url=pdf,
            doi=doi.text if doi is not None else None, source_api="arXiv",
            category=cat.get("term") if cat is not None else None)))
    return papers


def _arxiv_search(query: str, limit: int, session) -> list:
    """Try strict AND first; if 0 hits on a long/specific query, gracefully broaden to core terms."""
    words = _content_words(query)
    attempts = [arxiv_query_string(query, max_words=5, joiner="AND")]
    if len(words) >= 3:
        # Broaden to the 2 most informative (longest) terms with AND
        core = sorted(dict.fromkeys(words), key=lambda w: (-len(w), words.index(w)))[:2]
        attempts.append(" AND ".join(f"all:{w}" for w in core))
    if len(words) >= 2:
        attempts.append(arxiv_query_string(query, max_words=3, joiner="OR"))

    seen_q = set()
    for aq in attempts:
        if aq in seen_q:
            continue
        seen_q.add(aq)
        r = session.get(ARXIV_URL, params={"search_query": aq, "start": 0,
                                           "max_results": limit, "sortBy": "relevance"}, timeout=TIMEOUT)
        r.raise_for_status()
        papers = parse_arxiv_atom(r.text)
        if papers:
            return papers
    return []


def _closest_cached_entry(query: str, cache: dict):
    """Find best cached topic sharing at least 2 content words (used only when live search fails)."""
    q_words = set(_content_words(query))
    if len(q_words) < 2 or not cache:
        return None
    best_key, best_score = None, 0.0
    for k, entry in cache.items():
        if not entry.get("papers"):
            continue
        k_words = set(_content_words(k))
        overlap = len(q_words & k_words)
        if overlap >= 2:
            jaccard = overlap / len(q_words | k_words)
            if jaccard > best_score:
                best_key, best_score = k, jaccard
    return cache[best_key] if best_key else None


def search_papers(query: str, limit: int = 10, force_refresh: bool = False, cache_path: Path = PAPER_CACHE_FILE,
                  session=None, fallback_query: str = "", cache_only: bool = False) -> dict:
    """Returns dict(papers=list, source=str, from_cache=bool, fetched_date=str, message=str|None)."""
    key = normalize_query(query)
    if not key:
        return dict(papers=[], source="", from_cache=False, fetched_date="", message="Please enter a search topic.")
    cache = load_cache(cache_path)
    if key in cache and not force_refresh:
        c = cache[key]
        return dict(papers=c["papers"], source=c["source_api"], from_cache=True, fetched_date=c["fetched_date"],
                    message=f"Showing cached results from {c['fetched_date']} ({c['source_api']}).")
    fb_key = normalize_query(fallback_query)
    if cache_only and not force_refresh:
        if fb_key and fb_key in cache:
            c = cache[fb_key]
            return dict(papers=c["papers"], source=c["source_api"], from_cache=True, fetched_date=c["fetched_date"],
                        message=f"Showing offline cached papers for '{c['query']}' ({c['fetched_date']}).")
        near = _closest_cached_entry(query, cache)
        if near is not None:
            return dict(papers=near["papers"], source=near["source_api"], from_cache=True, fetched_date=near["fetched_date"],
                        message=f"Showing closest offline cached topic '{near['query']}' ({near['fetched_date']}).")
        return dict(papers=[], source="", from_cache=True, fetched_date="",
                    message="No exact offline cached topic matched — click 'Fetch live papers' below to search Semantic Scholar / arXiv.")
    if session is None:
        import requests
        session = requests.Session()

    queries_to_try = [(query, False)]
    if fb_key and fb_key != key:
        queries_to_try.append((fallback_query, True))

    errors = []
    for q_try, is_fallback in queries_to_try:
        for name, fn in (("Semantic Scholar", _s2_search), ("arXiv", _arxiv_search)):
            try:
                papers = deduplicate(fn(q_try, limit, session))
                if papers:
                    today = datetime.now().strftime("%Y-%m-%d")
                    cache[key] = dict(query=query, fetched_date=today, source_api=name, papers=papers)
                    save_cache(cache, cache_path)
                    msg = (f"Exact keyword returned no results — broadened search to '{q_try}' ({name})."
                           if is_fallback else None)
                    return dict(papers=papers, source=name, from_cache=False, fetched_date=today, message=msg)
                errors.append(f"{name}: no results")
            except Exception as e:  # timeout, HTTP 429 rate limit, no internet, bad XML ...
                errors.append(f"{name}: {type(e).__name__}")
    if key in cache:
        c = cache[key]
        return dict(papers=c["papers"], source=c["source_api"], from_cache=True, fetched_date=c["fetched_date"],
                    message=f"Live search failed ({'; '.join(errors)}). Showing cached results from {c['fetched_date']}.")
    if fb_key and fb_key in cache:
        c = cache[fb_key]
        return dict(papers=c["papers"], source=c["source_api"], from_cache=True, fetched_date=c["fetched_date"],
                    message=f"Showing cached results for broader topic '{c['query']}' ({c['fetched_date']}).")
    near = _closest_cached_entry(query, cache)
    if near is not None:
        return dict(papers=near["papers"], source=near["source_api"], from_cache=True, fetched_date=near["fetched_date"],
                    message=f"Live search unavailable — showing closest cached topic '{near['query']}' ({near['fetched_date']}).")
    return dict(papers=[], source="", from_cache=False, fetched_date="",
                message=f"Paper APIs unavailable and no cached result for this topic ({'; '.join(errors)}). "
                        "Run scripts/prefetch_papers.py while online before the demo.")


def rank_papers(papers: list, query: str) -> pd.DataFrame:
    """Add a similarity % (TF-IDF cosine between the query and title+abstract)."""
    if not papers:
        return pd.DataFrame()
    from src.recommender import TfidfRanker, to_pct
    df = pd.DataFrame(papers)
    texts = (df["title"] + " . " + df["abstract"].replace(NO_ABSTRACT, "")).tolist()
    try:
        s = TfidfRanker(texts).scores(query)
    except ValueError:  # empty vocabulary
        s = np.zeros(len(df))
    df["similarity_pct"] = [to_pct(x) for x in s]
    return df.sort_values("similarity_pct", ascending=False).reset_index(drop=True)


def polite_sleep(seconds: float = 3.0):
    """arXiv asks for ~3 seconds between requests."""
    time.sleep(seconds)
