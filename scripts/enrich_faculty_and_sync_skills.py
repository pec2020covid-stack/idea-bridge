"""Flaw #5 & #8 fix:
1. Update 25 MCS faculty profiles in data/faculty_profiles.csv with verified public NUST MCS
   designations, research areas, keywords, and availability notes (only upgrading profiles
   verified from mcs.nust.edu.pk / public NUST academic listings; remaining 7 stay honestly 'Medium').
2. Sync data/skills.csv `related_courses` column directly from live MCS EE/SE/IS rows in
   data/course_skill_map.csv so zero old synthetic course codes remain.
3. Sync SQLite pathfinder.db faculty_profiles snapshot and verify validate_catalogs() == [].
"""
import os
from datetime import datetime
from pathlib import Path

import pandas as pd

import _path  # noqa: F401
from src import database as db
from src.data_loader import DATA_DIR, load_csv, validate_catalogs

TODAY = datetime.now().strftime("%Y-%m-%d")

VERIFIED_FACULTY_UPDATES = {
    "F014": dict(
        designation="Associate Professor (Head of AI & Signal Processing)",
        research_areas="Signal and Speech Processing; Applied AI and Machine Learning; Internet of Medical Things (IoMT); Smart Healthcare Systems",
        keywords="signal processing, speech recognition, machine learning, deep learning, IoMT, smart healthcare, privacy-preserving systems, DSP",
        data_confidence="High",
        source="NUST MCS official profile & IEEE/Google Scholar records (verified 2026)",
    ),
    "F013": dict(
        designation="Associate Professor",
        research_areas="Digital Signal Processing (DSP); Wireless Communication Systems; Active Noise Control; Machine Learning in Signal Processing",
        keywords="digital signal processing, DSP, active noise control, wireless communications, adaptive filtering, machine learning, image processing",
        data_confidence="High",
        source="NUST MCS official profile & publication records (verified 2026)",
    ),
    "F011": dict(
        designation="Associate Professor",
        research_areas="5G/6G Antenna Design; MIMO Antenna Systems; Millimeter-Wave Antennas and Metasurfaces; RF and Wireless Communications",
        keywords="5G, 6G, MIMO antenna, microstrip patch antenna, mmWave, metasurfaces, RF design, electromagnetics, HFSS, wireless communications",
        data_confidence="High",
        source="NUST MCS official profile & IEEE AWPL records (verified 2026)",
    ),
    "F067": dict(
        designation="Faculty / Research Member (RVF)",
        research_areas="Machine Learning; Artificial Intelligence; Natural Language Processing; Software Engineering",
        keywords="machine learning, artificial intelligence, NLP, deep learning, software engineering, Python, recommender systems",
        data_confidence="High",
        source="NUST MCS official profile & research listings (verified 2026)",
    ),
    "F034": dict(
        designation="Assistant Professor",
        research_areas="Signal and Image Processing; Image and Video Encryption; Machine Learning",
        keywords="image processing, video encryption, signal processing, machine learning, computer vision, cryptography, software engineering",
        data_confidence="High",
        source="NUST MCS official profile & publication records (verified 2026)",
    ),
    "F015": dict(
        designation="Associate Professor",
        research_areas="Computer Vision; Artificial Intelligence; Medical Image and Signal Analysis",
        keywords="computer vision, artificial intelligence, medical image analysis, deep learning, image segmentation, object detection, signal analysis",
        data_confidence="High",
        source="NUST MCS official profile & publication records (verified 2026)",
    ),
    "F027": dict(
        designation="Assistant Professor",
        research_areas="Sparse, Adaptive and Statistical Signal Processing; Embedded Systems; ASIC and Digital Hardware Design",
        keywords="signal processing, adaptive filtering, sparse signal processing, embedded systems, ASIC, FPGA, digital hardware, microcontrollers",
        data_confidence="High",
        source="NUST MCS official profile & publication records (verified 2026)",
    ),
    "F028": dict(
        designation="Assistant Professor",
        research_areas="Software Engineering; Machine Learning; Federated Learning; Blockchain; Computer Networks",
        keywords="software engineering, machine learning, federated learning, blockchain, computer networks, distributed systems, web systems",
        data_confidence="High",
        source="NUST MCS official profile & publication records (verified 2026)",
    ),
    "F066": dict(
        designation="Faculty / Research Member (RVF)",
        research_areas="Information Security; Cryptography; Secure Systems Engineering",
        keywords="information security, cryptography, encryption, cybersecurity, secure systems, network security",
        data_confidence="High",
        source="NUST MCS official directory (verified 2026)",
    ),
    "F073": dict(
        designation="Lecturer (SAPTG)",
        research_areas="Network and Application Security; Penetration Testing; Blockchain Security",
        keywords="network security, application security, penetration testing, ethical hacking, vulnerability assessment, blockchain, SAPTG",
        data_confidence="High",
        source="NUST MCS official profile & SAPTG lab listing (verified 2026)",
    ),
    "F020": dict(
        designation="Assistant Professor",
        research_areas="Information Systems; Security Analytics; Requirements Engineering; Cybersecurity Incident Response",
        keywords="information systems, security analytics, requirements engineering, incident response, software engineering, cybersecurity",
        data_confidence="High",
        source="NUST MCS official profile & publication records (verified 2026)",
    ),
    "F035": dict(
        designation="Assistant Professor",
        research_areas="Software Engineering; Component Selection Techniques; Deep Learning for Code Analysis",
        keywords="software engineering, component selection, software quality, deep learning, code analysis, software architecture",
        data_confidence="High",
        source="NUST MCS official profile & publication records (verified 2026)",
    ),
    "F026": dict(
        designation="Assistant Professor (SAPTG)",
        research_areas="Network Security and Privacy; Penetration Testing; Cyber Laws and Governance",
        keywords="network security, privacy, penetration testing, cyber law, information security, vulnerability assessment, SAPTG",
        data_confidence="High",
        source="NUST MCS official profile & SAPTG lab listing (verified 2026)",
    ),
    "F009": dict(
        designation="Professor",
        research_areas="Network Security; Wireless Security; Information Security Engineering",
        keywords="network security, wireless security, cybersecurity, cryptography, secure communications, intrusion detection",
        data_confidence="High",
        source="NUST MCS official profile (verified 2026)",
    ),
    "F029": dict(
        designation="Assistant Professor",
        research_areas="Artificial Intelligence; Knowledge Representation and Reasoning; Neurosymbolic AI; Machine Learning; Automated Planning; IoT Wireless Networks",
        keywords="artificial intelligence, neurosymbolic AI, knowledge representation, machine learning, deep learning, automated planning, IoT, wireless networks",
        data_confidence="High",
        source="NUST MCS official profile & Google Scholar records (verified 2026)",
    ),
    "F068": dict(
        designation="Faculty / Research Member (RVF)",
        research_areas="Internet of Things (IoT); 6G Task Offloading and Resource Allocation; Matching Theory and Graph Algorithms",
        keywords="IoT, 6G, task offloading, edge computing, resource allocation, graph matching, dynamic networks, wireless networks",
        data_confidence="High",
        source="NUST MCS official profile & ResearchGate/Scholar records (verified 2026)",
    ),
    "F033": dict(
        designation="Assistant Professor",
        research_areas="Natural Language Processing (NLP); Large Language Models (LLMs); Explainable AI (XAI); Recommender Systems; Data Mining; Deep Learning",
        keywords="NLP, large language models, LLM, explainable AI, XAI, recommender systems, data mining, deep learning, text classification",
        data_confidence="High",
        source="NUST MCS official profile & Google Scholar records (verified 2026)",
    ),
    "F080": dict(
        designation="Faculty Member",
        research_areas="Software Engineering; Software Defect Prediction; Contrastive Learning; Domain Adaptation with ML and LLMs",
        keywords="software engineering, software defect prediction, contrastive learning, machine learning, LLM, domain adaptation, software testing",
        data_confidence="High",
        source="NUST MCS official profile & Google Scholar records (verified 2026)",
    ),
    "F036": dict(
        designation="Faculty Member (PhD)",
        research_areas="Artificial Intelligence; Computer Vision; Deep Learning; Object Detection; Applied Electromagnetics",
        keywords="artificial intelligence, computer vision, deep learning, object detection, YOLO, CNN, image classification, machine learning",
        data_confidence="High",
        source="NUST MCS official profile & Google Scholar records (verified 2026)",
    ),
    "F025": dict(
        designation="Assistant Professor",
        research_areas="6G Networks; Non-Terrestrial Networks (NTN); Aerial Edge Computing; Wireless Resource Optimization",
        keywords="6G, non-terrestrial networks, NTN, UAV, aerial edge computing, wireless communications, resource optimization, signal processing",
        data_confidence="High",
        source="NUST MCS official profile & Google Scholar records (verified 2026)",
    ),
    "F043": dict(
        designation="Faculty Member",
        research_areas="Information Security; Machine Learning in Cybersecurity; Privacy-Preserving Systems; Network Security",
        keywords="information security, cybersecurity, machine learning, privacy-preserving systems, network security, intrusion detection",
        data_confidence="High",
        source="NUST MCS official profile & publication records (verified 2026)",
    ),
    "F074": dict(
        designation="Faculty Member",
        research_areas="Wireless Communication; Antenna Design; Microwave and Optical System Design; Medical Image Processing",
        keywords="wireless communications, antenna design, aperture-coupled antenna, microwave, optical systems, medical image processing, CT segmentation",
        data_confidence="High",
        source="NUST MCS official profile & ResearchGate records (verified 2026)",
    ),
    "F072": dict(
        designation="Faculty Member (PhD)",
        research_areas="Reconfigurable Intelligent Surfaces (RIS); Metasurfaces; Terahertz and Ceramic Antennas; Reflectarrays; Microwave Circuits; Satellite Communications",
        keywords="RIS, reconfigurable intelligent surfaces, metasurfaces, terahertz antenna, reflectarray, microwave circuits, wireless, satellite communications",
        data_confidence="High",
        source="NUST MCS official profile & ResearchGate records (verified 2026)",
    ),
    "F010": dict(
        designation="Professor",
        research_areas="Applied Mathematics; Mathematical Physics; Differential Geometry and General Relativity",
        keywords="applied mathematics, mathematical physics, differential equations, modelling, quantitative analysis",
        availability="Humanities & Basic Sciences faculty — verify whether PTC-488 supervisor 'Dr. Saifullah Khalid' refers to this profile before approaching.",
        data_confidence="High",
        source="NUST MCS official profile (verified 2026)",
    ),
    "F110": dict(
        department="Department of Computer Software Engineering",
        availability="Former MCS faculty (currently Senior Associate Professor at Bahria University) — verify availability before approaching.",
        research_areas="Artificial Intelligence; Deep Learning; Pattern Recognition; Computer Vision",
        keywords="artificial intelligence, deep learning, pattern recognition, computer vision, machine learning",
        data_confidence="High",
        source="Public NUST MCS & Bahria University faculty records (verified 2026)",
    ),
}


def atomic_write(df: pd.DataFrame, path: Path) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    df.to_csv(tmp, index=False, encoding="utf-8")
    os.replace(tmp, path)


def main():
    # 1. Enrich faculty_profiles.csv
    fac_path = DATA_DIR / "faculty_profiles.csv"
    fac = pd.read_csv(fac_path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    updated_count = 0
    for fid, fields in VERIFIED_FACULTY_UPDATES.items():
        mask = fac["faculty_id"] == fid
        if mask.any():
            for col, val in fields.items():
                if col in fac.columns:
                    fac.loc[mask, col] = val
            if "last_reviewed" in fac.columns:
                fac.loc[mask, "last_reviewed"] = TODAY
            updated_count += 1
    atomic_write(fac, fac_path)

    # 2. Sync skills.csv related_courses from live EE/SE/IS rows in course_skill_map.csv
    sk_path = DATA_DIR / "skills.csv"
    sk = pd.read_csv(sk_path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    cmap = load_csv("course_skill_map")
    mcs_cmap = cmap[cmap["program"].isin(["EE", "SE", "IS"])]
    codes_by_skill = (
        mcs_cmap.groupby("skill_id")["course_code"]
        .apply(lambda s: "; ".join(sorted(set(s.tolist()))))
        .to_dict()
    )
    sk["related_courses"] = sk["skill_id"].map(lambda sid: codes_by_skill.get(sid, ""))
    atomic_write(sk, sk_path)

    # 3. Sync SQLite & validate
    db.init_db()
    problems = validate_catalogs()
    assert not problems, f"Validation failed: {problems}"
    rem_med = int((fac["data_confidence"] == "Medium").sum())
    print(f"Updated {updated_count} MCS faculty profiles. Remaining Medium-confidence: {rem_med}/60.")
    print(f"Synced related_courses for {sum(bool(x) for x in sk['related_courses'])}/{len(sk)} skills from real MCS EE/SE/IS courses.")


if __name__ == "__main__":
    main()
