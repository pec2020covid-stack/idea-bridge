"""Map a skill typed by a student to one of the catalog skill categories ("niches").

Order of attempts:
1. exact name match with a catalog skill;
2. semantic similarity (Sentence-Transformer) against every catalog skill's name + description,
   or TF-IDF similarity if the embedding model is not available.
The result is a SUGGESTION: the student can change the category before saving.
"""
import numpy as np
import pandas as pd

from src.recommender import EmbeddingRanker, TfidfRanker

# Similarity needed before we trust the suggestion (heuristics - tune by testing real inputs).
NICHE_MIN = {"embedding": 0.40, "tfidf": 0.05}        # below this -> "Uncategorized"
SAME_SKILL_MIN = {"embedding": 0.60, "tfidf": 0.30}   # at or above this -> treat as the catalog skill


def _result(category="Uncategorized", skill_id=None, skill_name=None, score=0.0, method="none"):
    return dict(category=category, matched_skill_id=skill_id, matched_skill_name=skill_name,
                score=round(float(score), 2), method=method)


def suggest_niche(text: str, skills: pd.DataFrame, embed_model=None) -> dict:
    text = (text or "").strip()
    if not text:
        return _result()
    skills = skills.reset_index(drop=True)
    exact = skills[skills.skill_name.str.lower() == text.lower()]
    if not exact.empty:
        r = exact.iloc[0]
        return _result(r.category, r.skill_id, r.skill_name, 1.0, "exact")
    docs = (skills.skill_name + ". " + skills.description.fillna("")).tolist()
    if embed_model is not None:
        sims = EmbeddingRanker(docs, model=embed_model).scores(text)
        method = "embedding"
    else:
        sims = TfidfRanker(docs).scores(text)
        method = "tfidf"
    best = int(np.argmax(sims))
    score = float(sims[best])
    if score < NICHE_MIN[method]:
        return _result(score=score, method=method)
    r = skills.iloc[best]
    if score >= SAME_SKILL_MIN[method]:
        return _result(r.category, r.skill_id, r.skill_name, score, method)
    return _result(r.category, None, None, score, method)
