"""Tests for compute_metrics.run_evaluation_report (uses isolated tmp_path — never touches real sheets)."""
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from compute_metrics import run_evaluation_report


def _write_fixture_dir(tmp_path: Path, filled: bool = True):
    runs = pd.DataFrame([
        dict(query_id="Q01", method="tfidf", rank=1, item_id="F01", similarity=0.8),
        dict(query_id="Q01", method="tfidf", rank=2, item_id="F02", similarity=0.6),
        dict(query_id="Q01", method="embedding", rank=1, item_id="F02", similarity=0.9),
        dict(query_id="Q01", method="embedding", rank=2, item_id="F03", similarity=0.7),
        dict(query_id="Q02", method="tfidf", rank=1, item_id="F04", similarity=0.7),
        dict(query_id="Q02", method="embedding", rank=1, item_id="F04", similarity=0.85),
    ])
    runs.to_csv(tmp_path / "eval_runs.csv", index=False)

    pairs = runs[["query_id", "item_id"]].drop_duplicates().reset_index(drop=True)
    pairs["query_text"] = "test query"
    pairs["title"] = "test idea"
    pairs["description"] = "test description"

    s1 = pairs.copy()
    s2 = pairs.copy()
    if filled:
        s1["label"] = [2, 1, 2, 0]
        s2["label"] = [2, 2, 2, 0]
    else:
        s1["label"] = ""
        s2["label"] = ""
    s1.to_csv(tmp_path / "labelling_sheet_labeller1.csv", index=False)
    s2.to_csv(tmp_path / "labelling_sheet_labeller2.csv", index=False)


def test_run_evaluation_report_rejects_unlabelled(tmp_path):
    _write_fixture_dir(tmp_path, filled=False)
    with pytest.raises(ValueError, match="not labelled"):
        run_evaluation_report(tmp_path)


def test_run_evaluation_report_generates_all_viva_outputs(tmp_path):
    _write_fixture_dir(tmp_path, filled=True)
    res = run_evaluation_report(tmp_path)
    assert (tmp_path / "eval_summary.csv").exists()
    assert (tmp_path / "eval_per_query.csv").exists()
    assert (tmp_path / "eval_agreement.json").exists()
    assert (tmp_path / "eval_comparison.png").exists()
    assert (tmp_path / "eval_report.md").exists()
    assert (tmp_path / "eval_comparison.png").stat().st_size > 1000

    ag = json.loads((tmp_path / "eval_agreement.json").read_text(encoding="utf-8"))
    assert ag["n_pairs"] == 4
    assert ag["n_queries"] == 2
    assert 0.0 <= ag["exact_agreement"] <= 1.0
    assert "Method Comparison" in res["report_md"]
