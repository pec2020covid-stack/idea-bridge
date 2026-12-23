import pandas as pd

from src.career_matching import compute_alignment, job_market_panel


def test_worked_example_from_proposal():
    w = pd.DataFrame(dict(skill_id=["P", "S", "M"], skill_name=["Python", "SQL", "ML"], importance=[1.0, 0.8, 0.9]))
    a = compute_alignment(w, {"P": 0.85, "S": 0.25, "M": 0.60})
    assert a["numerator"] == 1.59 and a["denominator"] == 2.7
    assert a["score"] == 58.9
    assert a["missing"] == ["SQL"]
    assert set(a["matched"]) == {"Python", "ML"}


def test_no_skills_selected_gives_zero_and_message():
    w = pd.DataFrame(dict(skill_id=["P"], skill_name=["Python"], importance=[1.0]))
    a = compute_alignment(w, {})
    assert a["score"] == 0 and a["message"]


def test_salary_panel_hidden_without_data():
    empty = pd.DataFrame(columns=["role_id", "currency", "country", "dataset_date", "source_url", "dataset_name",
                                  "frequency_pct"])
    p = job_market_panel("R01", empty, empty)
    assert p["salary"] is None and "unavailable" in p["salary_msg"]
