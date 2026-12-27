"""Tests for Idea Bridge Pro Pass licensing, revenue ledger, and FYP Proposal & Viva Defense Pack."""
import pytest

from src import database as db
from src.monetization import (
    PRO_GATING_ENV,
    PRO_LICENSES_SQL,
    USER_SUBSCRIPTIONS_SQL,
    generate_license_codes,
    get_user_subscription,
    grant_pro_manually,
    is_user_pro,
    normalize_license_code,
    redeem_license_code,
    revenue_summary,
    revoke_pro,
)
from src.project_manual import build_project_manual
from src.proposal_generator import generate_fyp_proposal_pack


def test_proposal_pack_for_hardware_software_and_both():
    for kind, title, desc, skills in (
        ("Hardware", "28 GHz 5G Microstrip Patch Antenna Array", "HFSS simulation and VNA fabrication.", ["Antenna Design", "MATLAB"]),
        ("Software", "Explainable Urdu Phishing Detection API", "Python FastAPI + scikit-learn + SHAP.", ["Python", "Machine Learning", "NLP"]),
        ("Both", "Smart Campus Solar Microgrid Monitor", "ESP32 current sensors with MQTT & Python dashboard.", ["Embedded Systems", "IoT", "Python"]),
    ):
        manual = build_project_manual(title=title, description=desc, required_skills=skills, explicit_type=kind)
        pack = generate_fyp_proposal_pack(
            title=title,
            description=desc,
            manual=manual,
            market={"combined_score": 85.0, "global_score": 86.0, "pakistan_score": 84.0, "tier": "High Demand",
                    "pakistan_companies": ["Systems Limited", "Jazz"], "global_companies": ["Qualcomm"]},
            domain="Engineering",
            program="EE",
            semester=7,
            student_name="Ali Khan",
            professors=["Dr. Example Prof"],
            required_skills=skills,
            have_skills=skills[:1],
            need_skills=skills[1:],
        )
        assert pack["project_type"] == kind
        assert len(pack["timeline"]) == 8
        assert len(pack["viva_qa"]) == 5
        assert title in pack["markdown"]
        assert "16 Weeks" in pack["markdown"]
        assert "Dr. Example Prof" in pack["markdown"]
        if kind in ("Hardware", "Both"):
            assert "Hardware & Lab Safety Notice" in pack["markdown"]


def test_monetization_key_generation_redemption_and_revenue(tmp_path, monkeypatch):
    monkeypatch.setenv(PRO_GATING_ENV, "1")
    db_path = tmp_path / "pro.db"
    db.init_db(db_path)
    conn = db.connect(db_path)
    try:
        u1 = db.get_user(conn, "student_demo1")
        u2 = db.get_user(conn, "student_demo2")
        admin = db.get_user(conn, "admin_demo")

        assert not is_user_pro(conn, u1)
        assert is_user_pro(conn, admin)  # Admins always have Pro access

        codes = generate_license_codes(conn, count=2, price_pkr=499, note="Batch A")
        assert len(codes) == 2
        assert all(c.startswith("IBPRO-") and len(c) == 15 for c in codes)
        assert normalize_license_code(codes[0].replace("-", "").lower()) == codes[0]

        # Redeem first key for u1
        sub = redeem_license_code(conn, u1, codes[0].lower())
        assert sub["license_code"] == codes[0]
        assert is_user_pro(conn, u1)
        assert get_user_subscription(conn, u1["user_id"]) is not None

        # Single-use enforcement: cannot redeem same key again!
        with pytest.raises(ValueError):
            redeem_license_code(conn, u2, codes[0])

        # Invalid key fails cleanly
        with pytest.raises(ValueError):
            redeem_license_code(conn, u2, "IBPRO-FAKE-0000")

        # Manual Admin grant + revenue check + revoke
        grant_pro_manually(conn, u2["user_id"], u2["username"], days=90, price_pkr=300, note="EasyPaisa")
        assert is_user_pro(conn, u2)

        rev = revenue_summary(conn)
        assert rev["total_revenue_pkr"] == 799
        assert rev["active_pro_users"] == 2
        assert rev["redeemed_keys"] == 1
        assert rev["unused_keys"] == 1

        revoke_pro(conn, u2["user_id"])
        assert not is_user_pro(conn, u2)
    finally:
        conn.close()


def test_monetization_sql_translates_to_postgres():
    for ddl in (PRO_LICENSES_SQL, USER_SUBSCRIPTIONS_SQL):
        pg = db.translate_sql_to_pg(ddl)
        assert "AUTOINCREMENT" not in pg.upper()
        assert "CREATE TABLE IF NOT EXISTS" in pg.upper()
