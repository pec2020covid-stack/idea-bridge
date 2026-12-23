"""Text ranking used for FYP ideas, faculty interests and papers.

Method 1 (baseline): TF-IDF vectors + cosine similarity (scikit-learn).
Method 2 (improved): Sentence-Transformer embeddings (all-MiniLM-L6-v2) + cosine similarity.
Method 3 (optional):  Hybrid = average of the two scores.

Similarity % = cosine similarity x 100, clipped to 0-100. It is a similarity score, NOT a probability.
"""
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from src.data_loader import EMBED_CACHE_DIR, split_list

EMBEDDING_MODEL = "all-MiniLM-L6-v2"
# Below these values the app warns that nothing in the catalog matches well (heuristic, tune after testing).
LOW_SIMILARITY = {"tfidf": 0.10, "embedding": 0.30, "hybrid": 0.20}
METHODS = {"tfidf": "TF-IDF baseline", "embedding": "Sentence-Transformer semantic", "hybrid": "Hybrid (average)"}


def idea_text(row) -> str:
    """One searchable text per FYP idea (title repeated to give it more weight)."""
    parts = [row.get("title", ""), row.get("title", ""), row.get("domain", ""), row.get("problem_statement", ""),
             row.get("abstract", ""), row.get("description", ""), row.get("technical_skills", ""),
             row.get("detailed_skills", ""), row.get("tools", ""), row.get("paper_keywords", "")]
    return " . ".join(str(p) for p in parts if str(p).strip())


def faculty_text(row) -> str:
    """Searchable text for a faculty member (past supervised MCS FYPs weighted alongside research interests)."""
    sup = row.get("supervised_fyp_titles", "")
    parts = [sup, sup, row.get("research_areas", ""), row.get("keywords", ""), row.get("approved_paper_titles", "")]
    return " . ".join(str(p) for p in parts if str(p).strip())


def build_query(topic: str, interests: str = "", skill_names=None) -> str:
    parts = [topic or "", interests or ""] + list(skill_names or [])
    return " . ".join(p for p in parts if str(p).strip())


class TfidfRanker:
    def __init__(self, texts):
        self.texts = list(texts)
        self.vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True,
                                          token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z0-9\-\+]+\b")
        self.matrix = self.vectorizer.fit_transform(self.texts)
        self.vocab = np.array(self.vectorizer.get_feature_names_out())

    def scores(self, query: str) -> np.ndarray:
        q = self.vectorizer.transform([query])
        return cosine_similarity(q, self.matrix).ravel()

    def matched_terms(self, query: str, idx: int, n: int = 6) -> list:
        """Evidence: terms present in both the query and document, ordered by TF-IDF weight product."""
        q = self.vectorizer.transform([query]).toarray().ravel()
        d = self.matrix[idx].toarray().ravel()
        prod = q * d
        top = np.argsort(-prod)[:n]
        return [self.vocab[i] for i in top if prod[i] > 0]


class EmbeddingRanker:
    """Lazy-loads the Sentence-Transformer model and caches document embeddings on disk."""

    def __init__(self, texts, model_name: str = EMBEDDING_MODEL, cache_dir: Path = EMBED_CACHE_DIR, model=None):
        self.texts = list(texts)
        self.model_name = model_name
        self.model = model or load_embedding_model(model_name)
        self.doc_emb = self._cached_encode(self.texts, Path(cache_dir))

    def _cached_encode(self, texts, cache_dir: Path) -> np.ndarray:
        key = hashlib.md5((self.model_name + "||" + "\n".join(texts)).encode("utf-8")).hexdigest()[:16]
        cache_dir.mkdir(parents=True, exist_ok=True)
        f = cache_dir / f"{key}.npy"
        if f.exists():
            return np.load(f)
        emb = self.model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        np.save(f, emb)
        return emb

    def scores(self, query: str) -> np.ndarray:
        q = self.model.encode([query], normalize_embeddings=True, show_progress_bar=False)
        return cosine_similarity(q, self.doc_emb).ravel()


def load_embedding_model(model_name: str = EMBEDDING_MODEL):
    """Load Sentence-Transformer instantly from local cache first (zero HF network lag); download only if missing."""
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as e:
        raise RuntimeError("sentence-transformers is not installed. Run: pip install sentence-transformers") from e
    try:
        return SentenceTransformer(model_name, local_files_only=True)
    except Exception:
        pass
    try:
        return SentenceTransformer(model_name)
    except Exception as e:  # network error on first download, etc.
        raise RuntimeError(f"Could not load embedding model '{model_name}'. Connect to the internet once so it can "
                           f"download (about 90 MB), then it works offline. Details: {e}") from e


def to_pct(score: float) -> float:
    return round(float(np.clip(score, 0, 1)) * 100, 1)


def rank(df: pd.DataFrame, texts, query: str, method: str, tfidf: TfidfRanker,
         emb: "EmbeddingRanker | None" = None, top_k: int = 10) -> tuple:
    """Return (ranked DataFrame, warning or None). Columns added: similarity, similarity_pct, matched_terms."""
    if not query or not query.strip():
        return pd.DataFrame(), "Please enter a topic or interest first."
    if df.empty:
        return pd.DataFrame(), "No catalog records available for this program."
    s_tfidf = tfidf.scores(query)
    if method == "tfidf":
        s = s_tfidf
    else:
        if emb is None:
            raise RuntimeError("Embedding ranker not available.")
        s_emb = emb.scores(query)
        s = s_emb if method == "embedding" else (s_tfidf + s_emb) / 2
    order = [i for i in np.argsort(-s)[:top_k] if s[i] > 0]   # zero similarity = no shared meaning/terms -> hide
    if not order:
        return pd.DataFrame(), ("Low similarity: nothing in the catalog matches this topic at all. "
                                "Try different words or discuss the idea with an advisor.")
    out = df.iloc[order].copy()
    out["similarity"] = [float(s[i]) for i in order]
    out["similarity_pct"] = [to_pct(s[i]) for i in order]
    out["matched_terms"] = [", ".join(tfidf.matched_terms(query, int(i))) for i in order]
    out = out.reset_index(drop=True)
    warning = None
    if float(s[order[0]]) < LOW_SIMILARITY[method]:
        warning = ("Low similarity: nothing in the catalog closely matches this topic. The list below is the "
                   "closest available, not a strong recommendation. Try different words or discuss with an advisor.")
    return out, warning


def skill_overlap(idea_skills: str, student_skill_names) -> tuple:
    need = split_list(idea_skills)
    have = set(student_skill_names or [])
    return [s for s in need if s in have], [s for s in need if s not in have]
