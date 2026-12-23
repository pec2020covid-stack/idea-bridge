"""Step: produce top-5 FYP recommendations for every evaluation query with each method,
and create BLIND labelling sheets (the method is hidden, rows are shuffled).

Run from the project root:   python scripts/make_labelling_sheet.py
Outputs:
  results/eval_runs.csv                     <- answer key (which method returned what). Do NOT open while labelling.
  results/labelling_sheet_labeller1.csv     <- Labeller 1 fills the 'label' column (0, 1 or 2)
  results/labelling_sheet_labeller2.csv     <- Labeller 2 fills it independently (do not look at each other's)
Ranking is done against the WHOLE catalog (all programs) so every query sees every idea.
"""
import pandas as pd

import _path  # noqa: F401
from src.data_loader import ROOT, load_csv
from src.recommender import EmbeddingRanker, TfidfRanker, idea_text, rank

K = 5
out = ROOT / "results"
out.mkdir(exist_ok=True)
ideas = load_csv("fyp_ideas")
queries = load_csv("eval_queries")
texts = ideas.apply(idea_text, axis=1).tolist()
tf = TfidfRanker(texts)
methods = ["tfidf"]
emb = None
try:
    emb = EmbeddingRanker(texts)
    methods += ["embedding", "hybrid"]
except RuntimeError as e:
    print(f"WARNING: embeddings unavailable, only TF-IDF will be evaluated.\n  {e}\n")

runs = []
for q in queries.itertuples():
    for m in methods:
        res, _ = rank(ideas, texts, q.query_text, m, tf, emb, top_k=K)
        for i, r in res.iterrows():
            runs.append(dict(query_id=q.query_id, method=m, rank=i + 1, item_id=r.idea_id,
                             similarity=round(float(r.similarity), 4)))
runs = pd.DataFrame(runs)
runs.to_csv(out / "eval_runs.csv", index=False)

pool = runs[["query_id", "item_id"]].drop_duplicates()
sheet = (pool.merge(queries[["query_id", "query_text"]], on="query_id")
             .merge(ideas[["idea_id", "title", "description"]], left_on="item_id", right_on="idea_id")
             .drop(columns="idea_id"))
sheet = sheet.sample(frac=1, random_state=7).reset_index(drop=True)   # shuffle -> blind to rank and method
sheet["label"] = ""
for n in (1, 2):
    sheet.to_csv(out / f"labelling_sheet_labeller{n}.csv", index=False)
print(f"{len(queries)} queries x {len(methods)} methods x top-{K} = {len(runs)} results")
print(f"{len(sheet)} unique (query, idea) pairs to label in each sheet.")
print("Labelling guide: 2 = clearly relevant, 1 = partially relevant, 0 = not relevant.")
