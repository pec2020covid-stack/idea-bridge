"""Step: download the Sentence-Transformer model once and cache embeddings for ideas and faculty.

Run from the project root WITH internet (first time only):   python scripts/precompute_embeddings.py
After this, semantic matching works offline.
"""
import time

import _path  # noqa: F401
from src.data_loader import load_csv
from src.faculty_matching import prepare_faculty
from src.recommender import EMBEDDING_MODEL, EmbeddingRanker, idea_text, load_embedding_model

t0 = time.time()
model = load_embedding_model()
print(f"Loaded {EMBEDDING_MODEL} in {time.time() - t0:.1f}s")
ideas = load_csv("fyp_ideas")
faculty = load_csv("faculty_profiles")
for prog in ("EE", "CS", "ALL"):
    sub = ideas if prog == "ALL" else ideas[ideas.program.isin([prog, "All", "Interdisciplinary"])].reset_index(drop=True)
    EmbeddingRanker(sub.apply(idea_text, axis=1).tolist(), model=model)
    fsub = faculty if prog == "ALL" else faculty[faculty.program.isin([prog, "All", "Interdisciplinary"])]
    f, _ = prepare_faculty(fsub)
    if not f.empty:
        EmbeddingRanker(f["text"].tolist(), model=model)
    print(f"Cached embeddings for {prog}: {len(sub)} ideas, {len(f)} faculty profiles")
print("Done - embeddings saved in models/embeddings_cache/")
