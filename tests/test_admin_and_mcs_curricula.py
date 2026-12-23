"""Unit tests for:
- Official NUST MCS EE, SE, IS first-class curricula & prerequisite DAGs
- Real student password change flow (salted PBKDF2)
- Admin Catalog & Faculty Verification panel (atomic writes, URL/skill validation, rollback safety)
"""
import shutil
from pathlib import Path

import pytest

from src import database as db
from src.admin_catalog import (add_faculty_record, add_fyp_idea, catalog_quality_summary,
                               update_faculty_record, update_fyp_idea, upsert_course_catalog,
                               verify_admin_password)
from src.data_loader import DATA_DIR, PROGRAMS, filter_by_program, load_csv, validate_catalogs
from src.degree_audit import build_prerequisite_graph, run_audit
from src.niche_engine import compute_niches

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _copy_data_dir(tmp_path: Path) -> Path:
    dst = tmp_path / "data"
    dst.mkdir(parents=True, exist_ok=True)
    for f in DATA_DIR.glob("*.csv"):
        shutil.copy2(f, dst / f.name)
    return dst


def test_mcs_ee_se_is_curricula_audit_and_niches():
    courses = load_csv("courses")
    prereqs = load_csv("prerequisites")
    reqs = load_csv("degree_requirements").set_index("program")
    cmap = load_csv("course_skill_map")
    skills = load_csv("skills")
    demo = load_csv("demo_students")
    roles = load_csv("career_roles")

    for prog in PROGRAMS:
        c = filter_by_program(courses, prog, shared=())
        p = filter_by_program(prereqs, prog, shared=())
        assert not c.empty, f"No courses for {prog}"
        build_prerequisite_graph(c, p)  # raises if cycle exists
        assert not filter_by_program(roles, prog).empty

    # Verify SE001 and IS001 demo transcripts run clean degree audit + meaningful niches
    for sid, prog, expected_cat in [
        ("SE001", "SE", "Programming"),
        ("IS001", "IS", "Cybersecurity"),
    ]:
        c = filter_by_program(courses, prog, shared=())
        p = filter_by_program(prereqs, prog, shared=())
        rec = demo[demo.anon_student_id == sid]
        res = run_audit(rec, c, p, reqs.loc[prog], prog)
        assert res.progress_pct > 40.0
        assert res.invalid_codes == []
        niches = compute_niches(rec, courses, cmap, skills, prog)
        assert niches["courses_counted"].sum() > 5
        row_cat = niches[niches["niche"] == expected_cat].iloc[0]
        assert row_cat["score_pct"] > 0 and row_cat["courses_counted"] >= 3


def test_change_student_password(tmp_path):
    db_path = tmp_path / "pw.db"
    db.init_db(db_path, data_dir=FIXTURES)
    conn = db.connect(db_path)
    try:
        u = db.register_student(conn, "se_student1", "OldPass123", program="SE", semester=5)
        assert u["anon_student_id"] == "STU001"

        with pytest.raises(ValueError, match="Current password"):
            db.change_student_password(conn, "se_student1", "WrongOld", "NewPass456")
        with pytest.raises(ValueError, match="at least 6"):
            db.change_student_password(conn, "se_student1", "OldPass123", "123")
        with pytest.raises(ValueError, match="different"):
            db.change_student_password(conn, "se_student1", "OldPass123", "OldPass123")

        db.change_student_password(conn, "se_student1", "OldPass123", "NewPass456")
        assert db.authenticate_student(conn, "se_student1", "OldPass123") is None
        assert db.authenticate_student(conn, "se_student1", "NewPass456")["anon_student_id"] == "STU001"
    finally:
        conn.close()


def test_admin_faculty_and_fyp_editor_with_validation(tmp_path):
    d = _copy_data_dir(tmp_path)
    assert validate_catalogs(d) == []

    # Invalid URL rejected cleanly
    fac0 = load_csv("faculty_profiles", d).iloc[0]
    with pytest.raises(ValueError, match="http://"):
        update_faculty_record(fac0.faculty_id, {"official_profile_url": "not-a-url"}, data_dir=d)

    # Valid update succeeds and persists
    updated = update_faculty_record(
        fac0.faculty_id,
        {"official_profile_url": "https://mcs.nust.edu.pk/faculty/test/", "data_confidence": "Verified (MCS)"},
        data_dir=d,
    )
    assert updated["data_confidence"] == "Verified (MCS)"
    assert validate_catalogs(d) == []

    # Add new faculty member
    new_fid = add_faculty_record(dict(
        faculty_name="Dr. Test MCS Faculty",
        designation="Assistant Professor",
        department="Department of Information Security",
        program="IS",
        research_areas="Cloud Security; Applied Cryptography",
        keywords="cloud security, cryptography, intrusion detection",
        official_profile_url="https://mcs.nust.edu.pk/faculty/dr-test/",
    ), data_dir=d)
    assert new_fid.startswith("F")
    assert validate_catalogs(d) == []

    # FYP update rejects unknown catalog skills
    with pytest.raises(ValueError, match="Unknown catalog skill"):
        update_fyp_idea("F01", {"technical_skills": ["FakeNonexistentSkill123"]}, data_dir=d)

    # Add valid curated FYP idea
    new_iid = add_fyp_idea(dict(
        title="Post-Quantum TLS Benchmarking on Embedded ARM Devices",
        domain="Cybersecurity",
        program="IS",
        mcs_program="IS",
        difficulty="Advanced",
        software_hardware="Both",
        problem_statement="Evaluate Kyber/Dilithium handshake latency on STM32/ESP32.",
        technical_skills=["Cryptography basics", "C/C++", "ESP32"],
        tools="OpenSSL; liboqs; ESP-IDF",
    ), data_dir=d)
    assert new_iid.startswith("F")
    assert validate_catalogs(d) == []

    summary = catalog_quality_summary(data_dir=d)
    assert summary["problems"] == []
    assert summary["courses_by_program"]["SE"] >= 45
    assert summary["courses_by_program"]["IS"] >= 45


def test_admin_password_lock_and_course_catalog_upsert(tmp_path):
    # Admin password verification (constant-time)
    ok, _ = verify_admin_password("WrongPass", secret_override="SuperSecretAdmin!")
    assert ok is False
    ok2, _ = verify_admin_password("SuperSecretAdmin!", secret_override="SuperSecretAdmin!")
    assert ok2 is True

    # Batch-specific course addition & cycle rollback
    d = _copy_data_dir(tmp_path)
    action = upsert_course_catalog(
        program="EE",
        course_code="EE-488",
        course_title="5G Beamforming Systems (Fall 2025 Elective)",
        credits=3,
        course_type="elective",
        semester_offered=8,
        prerequisite_codes=["EE-351"],
        skill_ids=["S043"],
        data_dir=d,
    )
    assert action == "added"
    assert validate_catalogs(d) == []

    # Cycle must be rejected and rolled back cleanly
    with pytest.raises(ValueError, match="rolled back"):
        upsert_course_catalog(
            program="EE",
            course_code="EE-351",
            course_title="Communication Systems",
            credits=4,
            course_type="core",
            semester_offered=5,
            prerequisite_codes=["EE-488"],
            data_dir=d,
        )
    assert validate_catalogs(d) == []


def test_zero_pii_recovery_code_password_reset(tmp_path):
    db_path = tmp_path / "rec.db"
    db.init_db(db_path, data_dir=FIXTURES)
    conn = db.connect(db_path)
    try:
        u = db.register_student(conn, "is_student9", "InitPass123", program="IS", semester=5)
        code1 = u["recovery_code"]
        assert code1.startswith("MCS-")

        # Wrong recovery code rejected cleanly
        with pytest.raises(ValueError, match="recovery code"):
            db.reset_student_password_with_recovery(conn, "is_student9", "MCS-0000-0000", "NewPass789")

        # Valid recovery code resets password AND rotates recovery code (voiding code1)
        code2 = db.reset_student_password_with_recovery(conn, "is_student9", code1.lower(), "NewPass789")
        assert code2.startswith("MCS-") and code2 != code1
        assert db.authenticate_student(conn, "is_student9", "InitPass123") is None
        assert db.authenticate_student(conn, "is_student9", "NewPass789")["anon_student_id"] == u["anon_student_id"]

        # Old recovery code cannot be reused
        with pytest.raises(ValueError, match="recovery code"):
            db.reset_student_password_with_recovery(conn, "is_student9", code1, "AnotherPass1")

        # Logged-in regeneration rotates code cleanly
        code3 = db.regenerate_recovery_code(conn, "is_student9", "NewPass789")
        assert code3 != code2
        with pytest.raises(ValueError, match="recovery code"):
            db.reset_student_password_with_recovery(conn, "is_student9", code2, "AnotherPass2")
    finally:
        conn.close()


def test_skills_csv_synced_and_faculty_verified():
    sk = load_csv("skills")
    assert not sk["related_courses"].str.contains("EE-101|EE-102|CS-101", regex=True).any()
    fac = load_csv("faculty_profiles")
    assert (fac["data_confidence"] == "Medium").sum() <= 10


def test_email_auth_and_google_oauth_linking(tmp_path):
    from src.google_auth import build_google_auth_url, google_oauth_configured

    # Google OAuth URL builder check
    cfg = dict(client_id="cid123", client_secret="sec456", redirect_uri="http://localhost:8501")
    assert google_oauth_configured(cfg) is True
    url = build_google_auth_url(cfg, state="xyz987")
    assert "accounts.google.com/o/oauth2/v2/auth" in url and "state=xyz987" in url
    assert google_oauth_configured(dict(client_id="", client_secret="")) is False

    # Email registration, email login, and Google account linking to existing email
    db_path = tmp_path / "oauth.db"
    db.init_db(db_path, data_dir=FIXTURES)
    conn = db.connect(db_path)
    try:
        u1 = db.register_student(
            conn, username="", password="EmailPass123", program="SE", semester=5,
            email="Ali.Khan@mcs.edu.pk", display_name="Ali Khan",
        )
        assert u1["anon_student_id"] == "STU001"
        assert u1["email"] == "ali.khan@mcs.edu.pk"
        assert u1["display_name"] == "Ali Khan"

        # Sign in with email (case-insensitive)
        signed = db.authenticate_student(conn, "ALI.KHAN@MCS.EDU.PK", "EmailPass123")
        assert signed is not None and signed["anon_student_id"] == "STU001"

        # Duplicate email rejected
        with pytest.raises(ValueError, match="already exists"):
            db.register_student(conn, "", "AnotherPass9", program="EE", email="ali.khan@mcs.edu.pk")

        # Google sign-in with same email links to existing STU001 (is_new=False)
        linked, is_new = db.find_or_create_google_student(conn, "ali.khan@mcs.edu.pk", "Ali Khan", "sub_111")
        assert is_new is False and linked["anon_student_id"] == "STU001"

        # Brand-new Google user creates STU002 (is_new=True)
        g2, is_new2 = db.find_or_create_google_student(conn, "zara.is@gmail.com", "Zara Malik", "sub_222", program="IS")
        assert is_new2 is True and g2["anon_student_id"] == "STU002"
        g2_again, is_new3 = db.find_or_create_google_student(conn, "zara.is@gmail.com", "Zara Malik", "sub_222")
        assert is_new3 is False and g2_again["anon_student_id"] == "STU002"
    finally:
        conn.close()

