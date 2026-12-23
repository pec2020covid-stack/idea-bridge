from src.data_loader import load_csv
from src.recommender import TfidfRanker, idea_text, rank, to_pct

from pathlib import Path

ideas = load_csv("fyp_ideas", Path(__file__).resolve().parent / "fixtures")
texts = ideas.apply(idea_text, axis=1).tolist()
tf = TfidfRanker(texts)


def test_empty_query_prompts_user():
    res, msg = rank(ideas, texts, "   ", "tfidf", tf)
    assert res.empty and "enter" in msg.lower()


def test_relevant_query_ranks_expected_idea_first():
    res, warn = rank(ideas, texts, "smart home energy monitoring ESP32", "tfidf", tf, top_k=5)
    assert res.iloc[0].idea_id == "F01" and warn is None
    assert res.similarity.is_monotonic_decreasing


def test_unknown_topic_shows_low_similarity_warning():
    _, warn = rank(ideas, texts, "medieval poetry translation", "tfidf", tf)
    assert warn and "Low similarity" in warn


def test_similarity_percentage_is_clipped():
    assert to_pct(1.3) == 100 and to_pct(-0.2) == 0


class FakeModel:
    """Stands in for SentenceTransformer so the embedding path can be tested offline."""
    def encode(self, texts, normalize_embeddings=True, show_progress_bar=False, **kw):
        import numpy as np
        out = []
        for t in texts:
            v = np.array([t.lower().count(w) for w in ("energy", "phishing", "robot", "image", "fpga")], float) + 0.01
            out.append(v / np.linalg.norm(v))
        return np.array(out)


def test_embedding_and_hybrid_paths_with_cache(tmp_path):
    from src.recommender import EmbeddingRanker
    emb = EmbeddingRanker(texts, model=FakeModel(), cache_dir=tmp_path)
    assert len(list(tmp_path.glob("*.npy"))) == 1
    for m in ("embedding", "hybrid"):
        res, _ = rank(ideas, texts, "energy energy", m, tf, emb, top_k=3)
        assert len(res) == 3 and res.similarity_pct.between(0, 100).all()
    EmbeddingRanker(texts, model=FakeModel(), cache_dir=tmp_path)   # second time loads from cache
    assert len(list(tmp_path.glob("*.npy"))) == 1
