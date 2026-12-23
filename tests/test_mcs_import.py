"""Tests for MCS FYP archive parsing, supervisor matching, and supervised-FYP faculty ranking."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import import_mcs_fyp as imp  # noqa: E402
from src.faculty_matching import match_faculty  # noqa: E402


def test_parse_source_strips_students_and_extracts_both_supervisors():
    src = ("MCS Thesis Archive (PCS-530, May 2026; Student One, Student Two; "
           "Sup. Dr. Narmeen Shafqat; Co-Sup. Dr. Maemoona Farooq Kayani)")
    p = imp.parse_source(src)
    assert p["year"] == "2026"
    assert p["supervisors"] == ["Dr. Narmeen Shafqat"]
    assert p["co_supervisors"] == ["Dr. Maemoona Farooq Kayani"]
    assert "Student One" in p["students"] and "Student One" not in p["supervisor"]


def test_parse_source_keeps_ap_and_phd_intact():
    p1 = imp.parse_source("MCS Thesis Archive (PIS-13, April 2025; A, B; Sup. A/P Aimen Aakif)")
    assert p1["supervisors"] == ["AP Aimen Aakif"]
    p2 = imp.parse_source("MCS Thesis Archive (PCS-540, May 2026; A, B; Sup. Lecturer Rabia Khan, PhD; Co-Sup. Dr. Maemoona Farooq)")
    assert p2["supervisors"] == ["Lecturer Rabia Khan"]
    assert p2["co_supervisors"] == ["Dr. Maemoona Farooq"]


def test_match_name_prefers_token_subset_over_wrong_fuzzy():
    fac_norm = {"F011": "muhammad zeeshan zahid", "F079": "zeeshan shahid", "F068": "usman mehmood malik"}
    fid, status, _, _ = imp.match_name("Assoc. Prof. Dr. Zeeshan Zahid", fac_norm, {})
    assert fid == "F011" and status == "subset"
    fid2, status2, _, _ = imp.match_name("Lt Col Usman Mahmood Malik", fac_norm, {})
    assert fid2 == "F068" and status2 == "fuzzy"


def test_faculty_matching_uses_supervised_fyp_titles():
    fac = pd.DataFrame([
        dict(faculty_id="F1", program="EE", faculty_name="Prof A", department="EE",
             research_areas="Signal processing", keywords="filters", approved_paper_titles="",
             supervised_fyp_titles="FPGA Based RISC-V Processor for Wearable AI"),
        dict(faculty_id="F2", program="EE", faculty_name="Prof B", department="EE",
             research_areas="Power systems", keywords="smart grid", approved_paper_titles="",
             supervised_fyp_titles="Solar PV Inverter Protection"),
    ])
    out = match_faculty(fac, "RISC-V processor on FPGA", method="tfidf", top_k=2)
    assert out["results"].iloc[0].faculty_id == "F1"
