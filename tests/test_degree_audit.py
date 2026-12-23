"""Degree-audit edge cases from the proposal's testing table. Run: pytest -q"""
import pandas as pd
import pytest

from src.data_loader import filter_by_program, load_csv
from src.degree_audit import build_prerequisite_graph, run_audit

from pathlib import Path

FIX = Path(__file__).resolve().parent / "fixtures"   # frozen copy of the synthetic data
C = {n: load_csv(n, FIX) for n in ("courses", "prerequisites", "degree_requirements", "demo_students")}


def audit(sid=None, program="EE", records=None):
    courses = filter_by_program(C["courses"], program, shared=())
    pre = filter_by_program(C["prerequisites"], program, shared=())
    req = C["degree_requirements"].set_index("program").loc[program]
    if records is None:
        records = C["demo_students"][C["demo_students"].anon_student_id == sid]
    return run_audit(records, courses, pre, req, program)


def test_no_completed_courses_gives_zero_progress():
    r = audit("EE003")
    assert r.progress_pct == 0
    assert "EE-101" in r.eligible and "CS-101" in r.eligible
    assert "EE-102" in r.blocked


def test_all_requirements_completed_gives_100():
    r = audit("EE004")
    assert r.progress_pct == 100
    assert r.remaining_core == []
    assert r.elective_credits_remaining == 0


def test_manual_progress_check_ee001():
    r = audit("EE001")   # all core courses of semesters 1-4 passed = 20+17+18+18 = 73 credits
    assert r.completed_credits == 73
    assert r.progress_pct == round(73 / 136 * 100, 1)
    assert set(r.in_progress) == {"EE-301", "EE-302", "EE-303", "EE-304", "MA-301"}


def test_failed_prerequisite_blocks_dependents_and_repeat_is_detected():
    r = audit("EE002")
    assert "EE-102" in r.failed_current
    assert r.blocked["EE-201"] == ["EE-102"]
    assert "EE-102" in r.blocked["EE-207"]
    assert "CS-101" in r.completed and "CS-101" in r.repeated
    assert "MA-201" in r.grade_missing


def test_invalid_code_and_withdrawal():
    r = audit("EE005")
    assert r.invalid_codes == ["EE-999"]
    assert "EE-303" in r.withdrawn
    assert "EE-303" in r.blocked["EE-416"]


def test_student_a_and_b_from_proposal():
    pf_pass = pd.DataFrame([dict(course_code="CS-101", status="passed", grade="B", attempt=1)])
    pf_fail = pd.DataFrame([dict(course_code="CS-101", status="failed", grade="F", attempt=1)])
    assert "CS-102" in audit(records=pf_pass).eligible
    assert audit(records=pf_fail).blocked["CS-102"] == ["CS-101"]


def test_bottleneck_is_a_course_that_unlocks_many():
    r = audit("EE003")
    top = [c for c, _ in r.bottlenecks]
    assert top[0] in {"EE-101", "EE-102", "MA-101", "MA-201", "EE-204"}


def test_prerequisite_cycle_is_rejected():
    courses = pd.DataFrame([dict(course_code=c, course_title=c, credits=3, type="core", semester_offered=1)
                            for c in ("A", "B")])
    pre = pd.DataFrame([dict(course_code="A", prerequisite_code="B"), dict(course_code="B", prerequisite_code="A")])
    with pytest.raises(ValueError):
        build_prerequisite_graph(courses, pre)
