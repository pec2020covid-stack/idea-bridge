"""Unit & integration tests for the Idea Bridge AI Assistant and Cloud demo-hide policy."""
from src.admin_catalog import should_hide_demo_users
from src.ai_assistant import answer_question, assistant_mode_label
from src.data_loader import load_csv


def _load_mini_catalogs():
    return {
        name: load_csv(name)
        for name in (
            "courses",
            "prerequisites",
            "faculty_profiles",
            "fyp_ideas",
            "skills",
            "market_domains",
            "market_live_skills",
        )
    }


def test_should_hide_demo_users_cloud_vs_local():
    # Live cloud PostgreSQL hides demo accounts by default even if HIDE_DEMO_USERS is "0"
    assert should_hide_demo_users(hide_secret="0", is_cloud_pg=True) is True
    assert should_hide_demo_users(hide_secret="", is_cloud_pg=True) is True
    # Explicit opt-in override works if ever needed
    assert should_hide_demo_users(hide_secret="0", is_cloud_pg=True, allow_cloud_secret="1") is False
    # Local SQLite keeps demo accounts unless explicitly hidden
    assert should_hide_demo_users(hide_secret="", is_cloud_pg=False) is False
    assert should_hide_demo_users(hide_secret="1", is_cloud_pg=False) is True


def test_ai_assistant_builtin_app_help_and_cgpa_diagnosis():
    cats = _load_mini_catalogs()
    ctx = dict(logged_in=True, program="EE", semester=5, current_page="Home", progress_pct=0.0, gpa=None, skills_count=0)
    res = answer_question("Why is my CGPA showing — and 0% progress?", cats, user_ctx=ctx, api_key="")
    assert "Edit Courses & Grades" in res["reply"]
    assert "0 passed courses" in res["reply"]
    assert any(pg == "My Profile" for _, pg in res["actions"])
    assert res["mode"] == "Idea Bridge Built-in Smart AI"


def test_ai_assistant_live_course_prereq_lookup():
    cats = _load_mini_catalogs()
    res = answer_question("What are the prerequisites for EE-351?", cats, user_ctx=dict(logged_in=True, program="EE"), api_key="")
    assert "EE-351" in res["reply"]
    assert "Prerequisites:" in res["reply"]
    assert any(pg == "Degree Audit" for _, pg in res["actions"])


def test_ai_assistant_active_faculty_and_fyp_and_market_lookup():
    cats = _load_mini_catalogs()
    # Active MCS faculty lookup (never returns former/overseas faculty)
    res_fac = answer_question("Find MCS supervisors for 5G antenna design and metasurfaces", cats, user_ctx=dict(logged_in=True, program="EE"), api_key="")
    assert "Maryam Rasool" in res_fac["reply"] or "Muhammad Zeeshan Zahid" in res_fac["reply"]
    assert "Sunway University" not in res_fac["reply"]
    assert any(pg == "Faculty Matching" for _, pg in res_fac["actions"])

    # FYP idea lookup
    res_fyp = answer_question("Suggest FYP ideas in cybersecurity and intrusion detection", cats, user_ctx=dict(logged_in=True, program="IS"), api_key="")
    assert "360-Project Catalog" in res_fyp["reply"]
    assert any(pg == "FYP Finder" for _, pg in res_fyp["actions"])

    # Market demand lookup
    res_mk = answer_question("Top skills in demand in Pakistan", cats, user_ctx=dict(logged_in=True, program="SE"), api_key="")
    assert "Pakistan Demand" in res_mk["reply"]
    assert any(pg == "Market Trends" for _, pg in res_mk["actions"])


def test_ai_assistant_logged_out_login_help_and_gemini_mock():
    cats = _load_mini_catalogs()
    res_out = answer_question("How do I sign in with Google?", cats, user_ctx=dict(logged_in=False), api_key="")
    assert "Continue with Google" in res_out["reply"]
    assert res_out["actions"] == []  # Never show student-only navigation actions while logged out

    # Mock Gemini REST response cleanly (no network call)
    class _FakeResp:
        status_code = 200
        def json(self):
            return {"candidates": [{"content": {"parts": [{"text": "Mocked Gemini grounded reply for MCS!"}]}}]}

    class _FakeSession:
        def post(self, url, json=None, timeout=None):
            assert "generativelanguage.googleapis.com" in url
            return _FakeResp()

    assert assistant_mode_label("fake-key") == "Gemini AI + Live MCS Brain"
    res_gem = answer_question(
        "How do I pick an FYP?",
        cats,
        user_ctx=dict(logged_in=True, program="SE", semester=6),
        api_key="fake-key",
        session=_FakeSession(),
    )
    assert res_gem["reply"] == "Mocked Gemini grounded reply for MCS!"
    assert res_gem["mode"] == "Gemini AI + Live MCS Brain"
