"""Tests for the niche engine and the skill-to-niche mapper."""
import pandas as pd

from src.niche_engine import compute_estimated_gpa, compute_niches, grade_weight
from src.skill_mapper import suggest_niche

SKILLS = pd.DataFrame([
    dict(skill_id="S1", skill_name="Python", category="Programming", description="General purpose language"),
    dict(skill_id="S2", skill_name="Arduino", category="Embedded", description="Microcontroller boards"),
])
COURSES = pd.DataFrame([
    dict(program="EE", course_code="C1", credits=4), dict(program="EE", course_code="C2", credits=2)])
CMAP = pd.DataFrame([
    dict(program="EE", course_code="C1", skill_id="S1", strength=1.0),
    dict(program="EE", course_code="C2", skill_id="S2", strength=0.5)])


def rec(code, status, grade, attempt=1):
    return dict(anon_student_id="X", program="EE", course_code=code, status=status, grade=grade, attempt=attempt)


def score(df, niche):
    return float(df[df.niche == niche].score_pct.iloc[0])


def test_grade_weight():
    assert grade_weight("A") == (1.0, False)
    assert grade_weight("B")[0] == 0.75
    assert grade_weight(None)[1] is True


def test_worked_example_credits_and_grade_matter():
    # C1: 4 credits x strength 1.0 x B (0.75) = 3.0 earned of 4.0 possible -> 75 %
    df = compute_niches(pd.DataFrame([rec("C1", "passed", "B")]), COURSES, CMAP, SKILLS, "EE")
    assert score(df, "Programming") == 75.0
    assert score(df, "Embedded") == 0.0


def test_failed_withdrawn_in_progress_earn_nothing():
    recs = pd.DataFrame([rec("C1", "failed", "F"), rec("C2", "in_progress", None)])
    df = compute_niches(recs, COURSES, CMAP, SKILLS, "EE")
    assert df.score_pct.sum() == 0.0


def test_repeated_course_uses_latest_attempt():
    recs = pd.DataFrame([rec("C1", "failed", "F", 1), rec("C1", "passed", "A", 2)])
    df = compute_niches(recs, COURSES, CMAP, SKILLS, "EE")
    assert score(df, "Programming") == 100.0


def test_empty_record_gives_zero_not_crash():
    df = compute_niches(pd.DataFrame(), COURSES, CMAP, SKILLS, "EE")
    assert (df.score_pct == 0).all()


def test_mapper_exact_match_and_empty_text():
    r = suggest_niche("python", SKILLS)
    assert r["category"] == "Programming" and r["method"] == "exact" and r["matched_skill_id"] == "S1"
    assert suggest_niche("   ", SKILLS)["category"] == "Uncategorized"


def test_mapper_unrelated_text_is_uncategorized():
    assert suggest_niche("zzzz qqqq", SKILLS)["category"] == "Uncategorized"


def test_compute_estimated_gpa():
    # C1 (4 cr, A=4.0) + C2 (2 cr, B=3.0) => (16 + 6) / 6 = 3.67
    recs = pd.DataFrame([
        rec("C1", "failed", "F", 1),
        rec("C1", "passed", "A", 2),
        rec("C2", "passed", "B", 1),
    ])
    out = compute_estimated_gpa(recs, COURSES, "EE")
    assert out["gpa"] == 3.67
    assert out["graded_credits"] == 6.0
    assert out["graded_courses"] == 2
    assert compute_estimated_gpa(pd.DataFrame(), COURSES, "EE")["gpa"] is None
