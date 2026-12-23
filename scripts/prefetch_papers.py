"""Step: download paper results into the local cache so the Papers screen works OFFLINE during the demo.

Run from the project root WITH internet:
    python scripts/prefetch_papers.py --demo      # 40 curated ideas + 18 eval queries + 20 MCS archive (~4 min)
    python scripts/prefetch_papers.py --all       # every single idea in fyp_ideas.csv + eval queries (~20 min)
    python scripts/prefetch_papers.py --limit 60  # stop after 60 new topics (progress is saved after each topic)

Optional: set SEMANTIC_SCHOLAR_API_KEY as an environment variable for higher limits.
"""
import argparse
import time

import pandas as pd

import _path  # noqa: F401
from src.data_loader import load_csv, split_list
from src.paper_api import load_cache, normalize_query, search_papers

ap = argparse.ArgumentParser()
ap.add_argument("--demo", action="store_true", help="cache 40 curated ideas + 18 eval queries + 20 MCS archive ideas")
ap.add_argument("--all", action="store_true", help="cache every idea in fyp_ideas.csv + all eval queries")
ap.add_argument("--limit", type=int, default=0, help="maximum number of new topics to fetch in this run (0 = no cap)")
args = ap.parse_args()

ideas = load_csv("fyp_ideas")
queries = load_csv("eval_queries")
if args.demo or not args.all:
    curated = ideas[ideas.get("origin", "") != "MCS archive"] if "origin" in ideas.columns else ideas.head(40)
    archive = ideas[ideas.get("origin", "") == "MCS archive"].head(20) if "origin" in ideas.columns else ideas.iloc[0:0]
    selected = pd.concat([curated, archive], ignore_index=True)
else:
    selected = ideas

topics = [(q, "") for q in queries.query_text.tolist()]
for r in selected.itertuples():
    kws = split_list(r.paper_keywords.replace(",", ";"))
    topics.append((kws[0] if kws else r.title, str(getattr(r, "domain", "") or "")))

cache = load_cache()
seen_keys = set()
todo = []
for q_text, fb in topics:
    nk = normalize_query(q_text)
    if nk not in seen_keys and nk not in cache:
        seen_keys.add(nk)
        todo.append((q_text, fb))
if args.limit > 0:
    todo = todo[:args.limit]
print(f"{len(topics)} topics selected ({len(cache)} already cached), {len(todo)} to fetch now.\n")
ok = 0
for i, (t, fb) in enumerate(todo, 1):
    res = search_papers(t, limit=10, fallback_query=fb)
    status = f"{len(res['papers'])} papers from {res['source']}" if res["papers"] else res["message"]
    print(f"[{i}/{len(todo)}] {t[:60]:60s} -> {status}")
    ok += bool(res["papers"])
    time.sleep(3.5)  # be polite: Semantic Scholar/arXiv rate limits
print(f"\nDone. {ok}/{len(todo)} new topics cached in data/paper_cache/cached_papers.json")
