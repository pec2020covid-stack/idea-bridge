"""Recommendation evaluation: Precision@5, mean normalised relevance, NDCG@5, inter-labeller agreement.

Labels: 2 = clearly relevant, 1 = partially relevant, 0 = not relevant.
Each (query, item) is labelled by two people independently; the final label is their mean.
A result counts as 'relevant' for Precision@k when its mean label >= 1.
Every number reported must come from real labels - nothing here invents values.
"""
import numpy as np
import pandas as pd
from sklearn.metrics import cohen_kappa_score

RELEVANT_AT = 1.0
MAX_LABEL = 2.0


def precision_at_k(labels, k: int = 5, threshold: float = RELEVANT_AT) -> float:
    labels = list(labels)[:k]
    return sum(1 for x in labels if x >= threshold) / k


def mean_normalized_relevance(labels, k: int = 5) -> float:
    labels = list(labels)[:k]
    return float(np.mean(labels) / MAX_LABEL) if labels else 0.0


def dcg(labels, k: int = 5) -> float:
    labels = np.asarray(list(labels)[:k], dtype=float)
    return float(np.sum((2 ** labels - 1) / np.log2(np.arange(2, len(labels) + 2))))


def ndcg_at_k(labels, ideal_pool, k: int = 5) -> float:
    """ideal_pool = all judged labels for this query (from every method), used for the ideal ordering."""
    ideal = dcg(sorted(ideal_pool, reverse=True), k)
    return dcg(labels, k) / ideal if ideal > 0 else 0.0


def evaluate(runs: pd.DataFrame, labels: pd.DataFrame, k: int = 5) -> tuple:
    """runs: query_id, method, rank, item_id    labels: query_id, item_id, label_1, label_2
    Returns (per_query DataFrame, summary DataFrame, agreement dict)."""
    lab = labels.copy()
    for c in ("label_1", "label_2"):
        lab[c] = pd.to_numeric(lab[c], errors="coerce")
    if lab[["label_1", "label_2"]].isna().any().any():
        missing = lab[lab[["label_1", "label_2"]].isna().any(axis=1)]
        raise ValueError(f"{len(missing)} row(s) are not labelled yet (label_1/label_2 must be 0, 1 or 2).")
    if not set(lab.label_1.unique()) | set(lab.label_2.unique()) <= {0, 1, 2}:
        raise ValueError("Labels must be 0, 1 or 2.")
    lab["label"] = (lab.label_1 + lab.label_2) / 2
    agreement = dict(
        exact_agreement=round(float((lab.label_1 == lab.label_2).mean()), 3),
        cohen_kappa_weighted=round(float(cohen_kappa_score(lab.label_1, lab.label_2, weights="quadratic")), 3),
        n_pairs=int(len(lab)))

    m = runs.merge(lab[["query_id", "item_id", "label"]], on=["query_id", "item_id"], how="left")
    if m.label.isna().any():
        raise ValueError("Some retrieved items have no label - regenerate the labelling sheet.")
    pool = lab.groupby("query_id").label.apply(list).to_dict()
    rows = []
    for (q, method), g in m.sort_values("rank").groupby(["query_id", "method"]):
        ls = g.label.tolist()
        ls += [0.0] * (k - len(ls))   # a method that returned fewer than k results gets 0 for the empty slots
        rows.append(dict(query_id=q, method=method, precision_at_k=precision_at_k(ls, k),
                         mean_norm_relevance=mean_normalized_relevance(ls, k), ndcg_at_k=ndcg_at_k(ls, pool[q], k)))
    per_q = pd.DataFrame(rows)
    summary = (per_q.groupby("method")[["precision_at_k", "mean_norm_relevance", "ndcg_at_k"]]
               .agg(["mean", "std"]).round(3))
    summary.columns = [f"{a}_{b}" for a, b in summary.columns]
    summary = summary.reset_index()
    summary.insert(1, "n_queries", per_q.groupby("method").size().values)
    return per_q, summary, agreement
