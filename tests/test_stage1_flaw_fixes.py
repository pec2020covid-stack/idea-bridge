"""Regression tests for Stage 1 flaw fixes:
1. All 7 formerly Medium-confidence MCS faculty verified against official mcs.nust.edu.pk profiles (0 Medium left).
2. Verified HTTP-200 official_profile_url entries are well-formed HTTPS links.
3. Active on-campus MCS faculty filtering excludes confirmed former/overseas faculty by default
   while keeping active tenured MCS professors and supporting opt-in historical matching.
"""
from src.admin_catalog import catalog_quality_summary
from src.data_loader import load_csv
from src.faculty_matching import filter_active_faculty, is_former_or_offcampus, match_faculty


def test_all_faculty_profiles_verified_and_urls_valid():
    fac = load_csv("faculty_profiles")
    summary = catalog_quality_summary()

    assert summary["problems"] == []
    assert summary["faculty_inferred"] == 0, "No Medium-confidence/inferred faculty profiles should remain"
    assert (fac["data_confidence"] == "Medium").sum() == 0
    assert summary["faculty_missing_url"] <= 15

    urls = fac["official_profile_url"].astype(str).str.strip()
    non_empty = urls[urls != ""]
    assert len(non_empty) >= 45
    assert non_empty.str.startswith("https://mcs.nust.edu.pk/faculty/").all()
    assert not non_empty.str.contains(r"\s", regex=True).any()


def test_is_former_or_offcampus_and_active_filter():
    assert is_former_or_offcampus("Former MCS faculty (currently Senior Lecturer at Sunway University, Malaysia)") is True
    assert is_former_or_offcampus("Currently Assistant Professor at University of Sharjah, UAE (NUST collaborator)") is True
    assert is_former_or_offcampus("Also affiliated internationally (King Faisal University)", "Faculty Member (Former/Visiting MCS)") is True
    assert is_former_or_offcampus("Tenured MCS faculty (also held leave appointment at Sunway University, Malaysia)", "Associate Professor") is False
    assert is_former_or_offcampus("Not modelled (shown only if officially supplied)", "Assistant Professor") is False

    fac = load_csv("faculty_profiles")
    active = filter_active_faculty(fac)
    active_ids = set(active["faculty_id"])
    former_ids = {"F103", "F109", "F110", "F116", "F118", "F120", "F121"}

    assert former_ids.isdisjoint(active_ids)
    assert {"F018", "F021", "F030", "F042", "F071", "F075", "F085", "F099", "F100", "F101", "F111"}.issubset(active_ids)
    assert len(active) == len(fac) - len(former_ids)

    out_active = match_faculty(fac, "Deep learning IoMT security and cyber deception forensics", top_k=10, active_only=True)
    assert not out_active["results"].empty
    assert set(out_active["results"]["faculty_id"]).isdisjoint(former_ids)


def test_verified_mcs_faculty_align_with_real_specializations():
    fac = load_csv("faculty_profiles")
    # Bilal Ahmed (F071): official MCS profile is Network Security / SOC / VANET security (not DevOps/Agile)
    res_sec = match_faculty(fac, "Network Operations Center SOC cybersecurity policy frameworks VANET security", top_k=5, active_only=True)
    assert "F071" in set(res_sec["results"]["faculty_id"])

    # Yasir Awais Butt (F075): official MCS profile is Control Systems / Data-Driven Control / FPGA / EMG Robotics
    res_ctrl = match_faculty(fac, "Data-driven control systems EMG robotic arm FPGA embedded systems", top_k=5, active_only=True)
    assert "F075" in set(res_ctrl["results"]["faculty_id"])

    # Syed Hasnain Kabir (F085): official MCS profile is Differentially Private Encrypted Image Retrieval / Bi-LSTM NLP
    res_priv = match_faculty(fac, "Differentially private encrypted-domain image retrieval masked modeling abstractive summarization", top_k=5, active_only=True)
    assert "F085" in set(res_priv["results"]["faculty_id"])


def test_program_switch_isolates_saved_course_records(tmp_path):
    """Switching degree from EE to SE must NOT leak saved EE courses into the SE audit."""
    from pathlib import Path
    from src import database as db

    fixtures = Path(__file__).resolve().parent / "fixtures"
    db_path = tmp_path / "prog_switch.db"
    db.init_db(db_path, data_dir=fixtures)
    conn = db.connect(db_path)
    try:
        u, _ = db.find_or_create_google_student(conn, "switch.test@mcs.edu.pk", "Switch Test", "sub_sw1", program="EE")
        sid = u["anon_student_id"]
        db.upsert_course_record(conn, sid, "EE", "EE-100", "passed", "A", 1, 1)
        assert db.has_custom_course_records(conn, sid, program="EE") is True
        assert db.has_custom_course_records(conn, sid, program="SE") is False

        ee_recs = db.get_effective_student_records(conn, u, sid, None, program="EE")
        se_recs = db.get_effective_student_records(conn, u, sid, None, program="SE")
        assert len(ee_recs) == 1 and ee_recs.iloc[0]["course_code"] == "EE-100"
        assert se_recs.empty
    finally:
        conn.close()
