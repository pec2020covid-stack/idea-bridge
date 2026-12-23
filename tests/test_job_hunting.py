"""Unit tests for Job Hunt (FR18-FR19), Skill Roadmap (FR17), and Faculty Email Draft (FR20).

Covers every test case listed in Proposal Section 14.3 & Appendix C:
1. Alias extraction & word boundaries ('C++', 'CI/CD', 'JavaScript' NOT read as 'Java')
2. Posting with no known skills ('we like cats')
3. Skill overlap (Have / Partial / Missing)
4. Closest roles ranking from a posting
5. Gap-closing courses and FYP ideas for missing skills
6. Saved-postings skill demand frequency
7. CV sections generation & Skill Roadmap priority order (hides Strong >= 0.85)
8. Approach email safety (asks to discuss, [bracketed] placeholders present) & private tracker isolation
"""
from pathlib import Path

import pandas as pd
import pytest

from src import database as db
from src.career_matching import build_skill_roadmap
from src.faculty_matching import draft_faculty_email
from src.job_hunting import analyze_posting, extract_posting_skills, generate_cv_sections, posting_skill_frequency

SKILLS = pd.DataFrame([
    dict(skill_id="S1", skill_name="Python", category="Programming", description=""),
    dict(skill_id="S2", skill_name="C/C++", category="Programming", description=""),
    dict(skill_id="S3", skill_name="Java", category="Programming", description=""),
    dict(skill_id="S4", skill_name="SQL", category="Data and Databases", description=""),
    dict(skill_id="S5", skill_name="CI/CD", category="Software Engineering and Cloud", description=""),
    dict(skill_id="S6", skill_name="Web development (HTML/CSS/JS)", category="Software Engineering and Cloud", description=""),
])

ROLES = pd.DataFrame([
    dict(role_id="R1", role_name="Software Engineer"),
    dict(role_id="R2", role_name="Embedded Engineer"),
])

ROLE_WEIGHTS = pd.DataFrame([
    dict(role_id="R1", skill_id="S1", skill_name="Python", importance=0.9),
    dict(role_id="R1", skill_id="S4", skill_name="SQL", importance=0.8),
    dict(role_id="R1", skill_id="S5", skill_name="CI/CD", importance=0.6),
    dict(role_id="R2", skill_id="S2", skill_name="C/C++", importance=1.0),
    dict(role_id="R2", skill_id="S1", skill_name="Python", importance=0.5),
])

COURSES = pd.DataFrame([
    dict(program="EE", course_code="CS-202", course_title="Database Systems", type="core", semester_offered=3),
])

CMAP = pd.DataFrame([
    dict(program="EE", course_code="CS-202", skill_id="S4", skill_name="SQL", strength=1.0),
])

IDEAS = pd.DataFrame([
    dict(idea_id="F1", title="SQL & CI/CD Pipeline Dashboard", domain="Software", technical_skills="SQL; CI/CD; Python"),
    dict(idea_id="F2", title="Embedded C++ Firmware", domain="Embedded", technical_skills="C/C++"),
])


def test_alias_extraction_and_word_boundaries():
    text = "Looking for JavaScript, PostgreSQL, C++, and CI/CD experience."
    names = {name for _, name in extract_posting_skills(text, SKILLS)}
    assert "Web development (HTML/CSS/JS)" in names
    assert "SQL" in names          # alias PostgreSQL
    assert "C/C++" in names
    assert "CI/CD" in names
    assert "Java" not in names     # JavaScript MUST NOT match Java!


def test_posting_with_no_known_skills_shows_clear_message():
    out = analyze_posting("we like cats", SKILLS, {}, ROLE_WEIGHTS, ROLES, CMAP, COURSES, IDEAS)
    assert out["extracted"] == []
    assert "No known skills were found" in out["message"]


def test_skill_overlap_closest_role_and_gap_closing():
    text = "Need Python, MySQL, and CI/CD for our backend engineering team."
    levels = {"S1": 0.85, "S4": 0.25}  # Python Have (0.85), SQL Partial (0.25), CI/CD Missing (0.0)
    out = analyze_posting(text, SKILLS, levels, ROLE_WEIGHTS, ROLES, CMAP, COURSES, IDEAS)
    # Overlap = (0.85 + 0.25 + 0.0) / 3 * 100 = 36.7%
    assert out["overlap_pct"] == 36.7
    assert out["have"] == ["Python"]
    assert out["partial"] == ["SQL"]
    assert out["missing"] == ["CI/CD"]
    assert out["closest_roles"].iloc[0].role_name == "Software Engineer"
    assert out["gap_courses"].iloc[0].course_code == "CS-202"
    assert out["gap_ideas"].iloc[0].idea_id == "F1"


def test_posting_skill_frequency_across_saved_sample():
    apps = pd.DataFrame([
        dict(extracted_skills="Python; SQL", posting_text=""),
        dict(extracted_skills="Python; CI/CD", posting_text=""),
    ])
    freq = posting_skill_frequency(apps, SKILLS).set_index("skill_name")
    assert freq.loc["Python", "share_pct"] == 100.0
    assert freq.loc["SQL", "share_pct"] == 50.0


def test_cv_sections_generation():
    prof = dict(program="EE", semester=5, career_preference="Software Engineer", interests="AI, IoT")
    cv = generate_cv_sections(prof, {"S1": 0.85}, SKILLS, progress_pct=53.7)
    assert "BE Electrical Engineering" in cv["education"]
    assert "Python (Strong)" in cv["skills"]
    assert "[Your Full Name]" in cv["full_markdown"]


def test_skill_roadmap_priority_order_and_hides_strong():
    # For R1: Python (0.9) is Strong (0.85 -> hidden!), SQL (0.8, score 0.25 -> 0.8*0.75 = 0.60),
    # CI/CD (0.6, score 0.0 -> 0.6*1.0 = 0.60). Add R2: C/C++ (1.0, score 0.0 -> 1.00) comes first!
    out = build_skill_roadmap(["R1", "R2"], ROLE_WEIGHTS, {"S1": 0.85, "S4": 0.25}, SKILLS, CMAP, COURSES, IDEAS)
    rm = out["roadmap"]
    assert "Python" not in rm.skill_name.tolist()        # Strong (>=0.85) hidden
    assert rm.iloc[0].skill_name == "C/C++"              # highest priority = 1.0
    assert rm.iloc[0].priority == 1.0
    assert len(out["four_week_plan"]) <= 4


def test_approach_email_draft_safety_and_placeholders():
    fac = dict(faculty_name="Dr. Shahzaib Tahir", research_areas="Cloud Security; Applied Cryptography")
    draft = draft_faculty_email(fac, "Cloud searchable encryption", "cloud, encryption", ["Python", "SQL"], "CS")
    assert "discuss" in draft["body"].lower()
    assert "[" in draft["body"] and "]" in draft["body"]  # student must fill placeholders
    assert "Cloud Security" in draft["body"]
    assert len(draft["checklist"]) >= 4


def test_private_tracker_isolation_and_required_fields(tmp_path):
    p = tmp_path / "t.db"
    db.init_db(p, data_dir=Path(__file__).resolve().parent / "fixtures")
    conn = db.connect(p)
    with pytest.raises(ValueError, match="Company and role title are required"):
        db.add_job_application(conn, "EE001", "", "ML Engineer")
    with pytest.raises(ValueError, match="Company and role title are required"):
        db.add_job_application(conn, "EE001", "10Pearls", "   ")
    app_id = db.add_job_application(conn, "EE001", "10Pearls", "Junior ML Engineer", status="Applied")
    assert len(db.list_job_applications(conn, "EE001")) == 1
    assert len(db.list_job_applications(conn, "EE002")) == 0  # EE002 cannot see EE001's applications!
    db.update_job_application(conn, app_id, "EE002", "Offer")  # cross-student update ignored!
    assert db.list_job_applications(conn, "EE001").iloc[0].status == "Applied"
    db.update_job_application(conn, app_id, "EE001", "Interview")
    assert db.list_job_applications(conn, "EE001").iloc[0].status == "Interview"
    db.delete_job_application(conn, app_id, "EE001")
    assert len(db.list_job_applications(conn, "EE001")) == 0
    conn.close()
