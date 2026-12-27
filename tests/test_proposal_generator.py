"""Tests for the free FYP Proposal & Viva Defense Pack generator."""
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
