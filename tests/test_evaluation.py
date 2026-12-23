import pandas as pd
import pytest

from src.evaluation import evaluate, mean_normalized_relevance, ndcg_at_k, precision_at_k


def test_basic_metrics():
    assert precision_at_k([2, 1, 0, 0, 2]) == 0.6
    assert mean_normalized_relevance([2, 2, 2, 2, 2]) == 1.0
    assert ndcg_at_k([2, 1, 0], [2, 1, 0]) == pytest.approx(1.0)
    assert ndcg_at_k([0, 1, 2], [2, 1, 0]) < 1.0


def test_evaluate_end_to_end_and_unlabelled_rows_fail():
    runs = pd.DataFrame(dict(query_id=["Q1"] * 2, method=["tfidf", "tfidf"], rank=[1, 2], item_id=["a", "b"]))
    labels = pd.DataFrame(dict(query_id=["Q1", "Q1"], item_id=["a", "b"], label_1=[2, 0], label_2=[2, 1]))
    per_q, summary, agree = evaluate(runs, labels, k=2)
    assert per_q.precision_at_k.iloc[0] == 0.5      # item b has mean label 0.5 -> not relevant
    assert agree["exact_agreement"] == 0.5
    labels.loc[1, "label_2"] = None
    with pytest.raises(ValueError):
        evaluate(runs, labels, k=2)
