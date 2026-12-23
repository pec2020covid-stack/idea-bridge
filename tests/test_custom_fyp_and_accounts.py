"""Unit tests for Point 1 features:
- Custom FYP Idea Validator (Part 2 end-to-end)
- Real Student Self-Registration & Salted PBKDF2 Authentication
- Editable Own Courses & Grades feeding Degree Audit + Niche Engine
- Strict privacy isolation for real registered students
"""
from pathlib import Path

import pytest

from src import database as db
from src.custom_fyp_validator import ALT_MODES, extract_custom_idea_skills, validate_custom_idea
from src.data_loader import filter_by_program, load_csv
from src.degree_audit import run_audit
from src.domain_classifier import load_model
from src.faculty_matching import prepare_faculty
from src.niche_engine import compute_niches
from src.recommender import TfidfRanker, idea_text

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _fresh_conn(tmp_path):
    p = tmp_path / "test_app.db"
    db.init_db(p, data_dir=FIXTURES)
    return db.connect(p)


def test_extract_custom_idea_skills_exact_and_fallback():
    skills = load_csv("skills")
    ideas = load_csv("fyp_ideas")
    tf = TfidfRanker(ideas.apply(idea_text, axis=1).tolist())

    # Exact detection with strict word boundaries (JavaScript must NOT trigger Java)
    res = extract_custom_idea_skills(
        "Smart Campus Solar Microgrid Monitor",
        "Built with ESP32, MQTT, Python, React JavaScript frontend, and Solar PV sensors.",
        skills, ideas, tf,
    )
    assert "ESP32" in res["exact_skills"]
    assert "MQTT and IoT cloud" in res["exact_skills"]
    assert "Python" in res["exact_skills"]
    assert "Web development (HTML/CSS/JS)" in res["exact_skills"]
    assert "Java" not in res["exact_skills"]

    # Conceptual title with no explicit tech words falls back to closest catalog ideas
    vague = extract_custom_idea_skills("Autonomous Agricultural Irrigation System", "", skills, ideas, tf)
    assert len(vague["combined_skills"]) >= 1


def test_validate_custom_idea_end_to_end():
    skills = load_csv("skills")
    ideas = load_csv("fyp_ideas")
    fac = load_csv("faculty_profiles")
    md = load_csv("market_domains")
    live = load_csv("market_live_skills")
    idea_tf = TfidfRanker(ideas.apply(idea_text, axis=1).tolist())
    usable_fac, _ = prepare_faculty(fac)
    fac_tf = TfidfRanker(usable_fac["text"])
    model, _ = load_model()

    # Empty title returns clean error message
    empty = validate_custom_idea(
        "", "", [], [], skills, md, live, ideas, idea_tf, fac, fac_tf, domain_model=model
    )
    assert empty["ok"] is False
    assert empty["message"]

    # Real custom FYP idea validation across all 3 alternative modes
    for mode in ALT_MODES:
        out = validate_custom_idea(
            title="5G mmWave Microstrip Patch Antenna Array with Beamforming",
            description="Design and test a 28 GHz microstrip antenna array for 5G MIMO wireless systems in MATLAB.",
            required_skills=["RF and antenna basics", "Modulation and communication theory", "MATLAB"],
            student_skill_names=["MATLAB", "Python"],
            skills_df=skills,
            market_domains_df=md,
            market_live_skills_df=live,
            fyp_ideas_df=ideas,
            idea_tfidf=idea_tf,
            faculty_df=fac,
            faculty_tfidf=fac_tf,
            domain_model=model,
            alt_mode=mode,
        )
        assert out["ok"] is True
        assert out["have"] == ["MATLAB"]
        assert set(out["need"]) == {"RF and antenna basics", "Modulation and communication theory"}
        assert out["skill_fit_pct"] == 33.3
        assert out["market"]["combined_score"] > 0
        assert not out["professors"].empty
        assert not out["similar_ideas"].empty
        assert len(out["alternatives"]) >= 1
        # Every alternative must include matched MCS professors
        assert not out["alternatives"][0]["professors"].empty
        if model is not None:
            assert len(out["domain_preds"]) >= 1


def test_register_and_authenticate_student(tmp_path):
    conn = _fresh_conn(tmp_path)
    try:
        # Validation checks
        with pytest.raises(ValueError, match="Username"):
            db.register_student(conn, "1bad!", "secret123", "EE")
        with pytest.raises(ValueError, match="Password"):
            db.register_student(conn, "valid_user", "12345", "EE")

        u1 = db.register_student(conn, "Ali_EE24", "StrongPass99", program="EE", semester=6, batch="2022")
        assert u1["username"] == "ali_ee24"
        assert u1["anon_student_id"] == "STU001"
        assert u1["role"] == "student"

        # Case-insensitive duplicate rejected
        with pytest.raises(ValueError, match="already taken"):
            db.register_student(conn, "ALI_EE24", "AnotherPass1", program="CS")

        # Second student gets STU002
        u2 = db.register_student(conn, "sara_se23", "MyPass2026", program="CS", semester=5)
        assert u2["anon_student_id"] == "STU002"

        # Authentication checks
        assert db.authenticate_student(conn, "ali_ee24", "StrongPass99")["anon_student_id"] == "STU001"
        assert db.authenticate_student(conn, "ali_ee24", "WrongPassword") is None
        assert db.authenticate_student(conn, "student_demo1", "anything") is None
        assert db.authenticate_student(conn, "nobody_here", "StrongPass99") is None

        # Real accounts NEVER leak into demo login / advisor demo lists
        demo_usernames = set(db.list_demo_users(conn)["username"].tolist())
        assert "ali_ee24" not in demo_usernames
        assert "sara_se23" not in demo_usernames
        assert "student_demo1" in demo_usernames

        # Profile semester & batch update works
        db.update_profile(conn, "STU001", "EE", "embedded, robotics", "Embedded Systems Engineer", semester=7, batch="2021")
        prof = db.get_profile(conn, "STU001")
        assert prof["semester"] == 7
        assert prof["batch"] == "2021"
    finally:
        conn.close()


def test_real_student_privacy_isolation(tmp_path):
    conn = _fresh_conn(tmp_path)
    demo_records = load_csv("demo_students")
    try:
        u1 = db.register_student(conn, "priv_one", "pass1234", program="EE", semester=5)
        u2 = db.register_student(conn, "priv_two", "pass5678", program="EE", semester=5)
        db.upsert_course_record(conn, u1["anon_student_id"], "EE", "EE-101", "passed", "A", 1, 1)

        # Student 1 reads own record cleanly
        own = db.get_effective_student_records(conn, u1, u1["anon_student_id"], demo_records)
        assert len(own) == 1 and own.iloc[0]["course_code"] == "EE-101"

        # Student 2 CANNOT read Student 1's record
        with pytest.raises(db.AccessDenied):
            db.get_effective_student_records(conn, u2, u1["anon_student_id"], demo_records)

        # Advisor CANNOT read a real self-registered student's record (only demo authorized students)
        advisor = dict(user_id="U07", username="advisor_demo", role="advisor", anon_student_id="")
        with pytest.raises(db.AccessDenied):
            db.get_effective_student_records(conn, advisor, u1["anon_student_id"], demo_records)
        # Advisor CAN still read authorized demo student EE001
        ee001 = db.get_effective_student_records(conn, advisor, "EE001", demo_records)
        assert not ee001.empty

        # Admin CANNOT read any individual student
        admin = dict(user_id="U08", username="admin_demo", role="admin", anon_student_id="")
        with pytest.raises(db.AccessDenied):
            db.get_effective_student_records(conn, admin, u1["anon_student_id"], demo_records)
    finally:
        conn.close()


def test_custom_course_records_drive_audit_and_niches(tmp_path):
    conn = _fresh_conn(tmp_path)
    demo_records = load_csv("demo_students")
    courses = filter_by_program(load_csv("courses"), "EE", shared=())
    prereqs = filter_by_program(load_csv("prerequisites"), "EE", shared=())
    req = load_csv("degree_requirements").set_index("program").loc["EE"]
    cmap = load_csv("course_skill_map")
    skills = load_csv("skills")
    try:
        u = db.register_student(conn, "course_tester", "pass1234", program="EE", semester=4)
        sid = u["anon_student_id"]

        # Starts empty -> 0% progress, 0 courses counted in niches
        rec0 = db.get_effective_student_records(conn, u, sid, demo_records)
        assert rec0.empty
        audit0 = run_audit(rec0, courses, prereqs, req, "EE")
        assert audit0.progress_pct == 0.0

        # Bulk save passed courses + in-progress course + repeated course (using real MCS EE codes)
        n = db.replace_course_records(conn, sid, "EE", [
            dict(course_code="EE-111", status="passed", grade="A", attempt=1, semester_taken=1),
            dict(course_code="CS-114", status="passed", grade="A", attempt=1, semester_taken=2),
            dict(course_code="EE-211", status="failed", grade="F", attempt=1, semester_taken=2),
            dict(course_code="EE-211", status="passed", grade="B+", attempt=2, semester_taken=3),
            dict(course_code="CS-250", status="in_progress", grade="A", attempt=1, semester_taken=3),
        ])
        assert n == 5

        rec1 = db.get_effective_student_records(conn, u, sid, demo_records)
        # In-progress course grade must be automatically cleared
        cs250 = rec1[rec1.course_code == "CS-250"].iloc[0]
        assert cs250["grade"] == ""

        audit1 = run_audit(rec1, courses, prereqs, req, "EE")
        assert set(audit1.completed) == {"EE-111", "CS-114", "EE-211"}
        assert "EE-211" in audit1.repeated
        assert "CS-250" in audit1.in_progress
        assert audit1.progress_pct > 0.0

        niches = compute_niches(rec1, load_csv("courses"), cmap, skills, "EE")
        assert niches["courses_counted"].sum() > 0
        assert niches.iloc[0]["score_pct"] > 0.0

        # Clearing resets back to 0 for a real account
        db.clear_course_records(conn, sid)
        assert db.get_effective_student_records(conn, u, sid, demo_records).empty
    finally:
        conn.close()
