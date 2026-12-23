"""Build NUST MCS curricula catalogs for first-class EE, SE, and IS programs (while retaining CS demo extension).

Sources:
  - Official NUST MCS undergraduate program pages & course listings (mcs.nust.edu.pk, verified 2026)
  - NUST Unified Curriculum (BE Electrical Engineering, BE Software Engineering, BE Information Security)
  - Batch-specific elective pools/prerequisites should always be verified against the student's MCS handbook.

Backs up existing CSVs to data/backup_before_mcs_curricula/ before writing.
"""
import shutil
from pathlib import Path

import pandas as pd

import _path  # noqa: F401
from src.data_loader import DATA_DIR, load_csv, validate_catalogs
from src.degree_audit import build_prerequisite_graph

BACKUP_DIR = DATA_DIR / "backup_before_mcs_curricula"

SRC_EE = "NUST MCS BE Electrical Engineering (mcs.nust.edu.pk & NUST Unified Curriculum; verify batch handbook)"
SRC_SE = "NUST MCS BE Software Engineering (mcs.nust.edu.pk & NUST BESE Curriculum; verify batch handbook)"
SRC_IS = "NUST MCS BE Information Security (mcs.nust.edu.pk & NUST BE-IS Curriculum; verify batch handbook)"

# ---------------- 1. COURSES ----------------
EE_COURSES = [
    # Sem 1 (19 Cr)
    ("EE", "EE-111", "Linear Circuit Analysis", 4, "core", 1, SRC_EE),
    ("EE", "CS-117", "Applications of ICT", 3, "core", 1, SRC_EE),
    ("EE", "MATH-101", "Calculus and Analytical Geometry", 3, "core", 1, SRC_EE),
    ("EE", "PHY-102", "Applied Physics", 3, "core", 1, SRC_EE),
    ("EE", "HU-114", "Functional English", 3, "core", 1, SRC_EE),
    ("EE", "CHE-102", "Fundamentals of Chemistry", 2, "core", 1, SRC_EE),
    ("EE", "ME-105", "Workshop Practice", 1, "core", 1, SRC_EE),
    # Sem 2 (18 Cr)
    ("EE", "EE-211", "Electrical Network Analysis", 4, "core", 2, SRC_EE),
    ("EE", "CS-114", "Fundamentals of Programming", 3, "core", 2, SRC_EE),
    ("EE", "MATH-121", "Linear Algebra and ODEs", 3, "core", 2, SRC_EE),
    ("EE", "MATH-234", "Multivariable Calculus", 3, "core", 2, SRC_EE),
    ("EE", "HU-101", "Islamic Studies", 2, "core", 2, SRC_EE),
    ("EE", "HU-107", "Pakistan Studies", 2, "core", 2, SRC_EE),
    ("EE", "HU-131", "Understanding of Quran I", 1, "core", 2, SRC_EE),
    # Sem 3 (18 Cr)
    ("EE", "EE-215", "Electronic Devices and Circuits", 4, "core", 3, SRC_EE),
    ("EE", "EE-221", "Digital Logic Design", 4, "core", 3, SRC_EE),
    ("EE", "CS-250", "Data Structures and Algorithms", 4, "core", 3, SRC_EE),
    ("EE", "MATH-232", "Complex Variables and Transforms", 3, "core", 3, SRC_EE),
    ("EE", "HU-212", "Technical and Business Writing", 3, "core", 3, SRC_EE),
    # Sem 4 (18 Cr)
    ("EE", "EE-232", "Signals and Systems", 4, "core", 4, SRC_EE),
    ("EE", "EE-313", "Electronic Circuit Design", 4, "core", 4, SRC_EE),
    ("EE", "EE-241", "Electromagnetic Field Theory", 3, "core", 4, SRC_EE),
    ("EE", "EE-222", "Microprocessor Systems", 4, "core", 4, SRC_EE),
    ("EE", "EE-326", "Probability and Statistics for Engineers", 3, "core", 4, SRC_EE),
    # Sem 5 (17 Cr)
    ("EE", "EE-260", "Electrical Machines", 4, "core", 5, SRC_EE),
    ("EE", "EE-351", "Communication Systems", 4, "core", 5, SRC_EE),
    ("EE", "EE-371", "Linear Control Systems", 4, "core", 5, SRC_EE),
    ("EE", "EE-321", "Computer Architecture and Organization", 4, "core", 5, SRC_EE),
    ("EE", "OHS-101", "Occupational Health and Safety", 1, "core", 5, SRC_EE),
    # Sem 6 (17 Cr)
    ("EE", "EE-355", "Digital Signal Processing", 4, "core", 6, SRC_EE),
    ("EE", "EE-364", "Power Electronics", 4, "core", 6, SRC_EE),
    ("EE", "EE-366", "Power Engineering", 3, "core", 6, SRC_EE),
    ("EE", "EE-432", "Embedded System Design", 4, "core", 6, SRC_EE),
    ("EE", "ECO-130", "Engineering Economics", 2, "core", 6, SRC_EE),
    # Sem 7 (10 Cr core)
    ("EE", "EE-498", "Senior Design Project I", 2, "core", 7, SRC_EE),
    ("EE", "OTM-455", "Engineering Project Management", 2, "core", 7, SRC_EE),
    ("EE", "ME-102", "Thermodynamics", 2, "core", 7, SRC_EE),
    ("EE", "CS-371", "Artificial Intelligence", 4, "core", 7, SRC_EE),
    # Sem 8 (7 Cr core) -> total core = 19+18+18+18+17+17+10+7 = 124 Cr
    ("EE", "EE-499", "Senior Design Project II", 4, "core", 8, SRC_EE),
    ("EE", "HU-222", "Professional Ethics", 3, "core", 8, SRC_EE),
    # EE Technical Electives (12 Cr required)
    ("EE", "CS-471", "Machine Learning", 3, "elective", 7, SRC_EE),
    ("EE", "EE-452", "Satellite Communication Systems", 3, "elective", 7, SRC_EE),
    ("EE", "CS-381", "Network Security", 3, "elective", 7, SRC_EE),
    ("EE", "EE-413", "Renewable Energy Systems", 3, "elective", 7, SRC_EE),
    ("EE", "EE-424", "VLSI Design", 3, "elective", 7, SRC_EE),
    ("EE", "EE-425", "FPGA-Based System Design", 3, "elective", 7, SRC_EE),
    ("EE", "EE-381", "Robotics", 3, "elective", 8, SRC_EE),
    ("EE", "EE-471", "Digital Control Systems", 3, "elective", 8, SRC_EE),
    ("EE", "CS-335", "Internet of Things", 3, "elective", 8, SRC_EE),
    ("EE", "EE-353", "Computer Networks", 3, "elective", 7, SRC_EE),
    ("EE", "EE-451", "Antenna and Microwave Engineering", 3, "elective", 8, SRC_EE),
    ("EE", "EE-435", "Biomedical Instrumentation", 3, "elective", 8, SRC_EE),
    ("EE", "CS-472", "Deep Learning", 3, "elective", 8, SRC_EE),
    ("EE", "EE-463", "Smart Grid Technologies", 3, "elective", 8, SRC_EE),
    ("EE", "CS-474", "Computer Vision", 3, "elective", 8, SRC_EE),
]

SE_COURSES = [
    # Sem 1 (19 Cr)
    ("SE", "CS-110", "Fundamentals of Computer Programming", 4, "core", 1, SRC_SE),
    ("SE", "CS-117", "Applications of ICT", 3, "core", 1, SRC_SE),
    ("SE", "MATH-101", "Calculus and Analytical Geometry", 3, "core", 1, SRC_SE),
    ("SE", "PHY-102", "Applied Physics", 3, "core", 1, SRC_SE),
    ("SE", "CHE-102", "Fundamentals of Chemistry", 2, "core", 1, SRC_SE),
    ("SE", "HU-101", "Islamic Studies", 2, "core", 1, SRC_SE),
    ("SE", "HU-127", "Ideology and Constitution of Pakistan", 2, "core", 1, SRC_SE),
    # Sem 2 (17 Cr)
    ("SE", "CS-212", "Object-Oriented Programming", 4, "core", 2, SRC_SE),
    ("SE", "MATH-121", "Linear Algebra and ODEs", 3, "core", 2, SRC_SE),
    ("SE", "MATH-161", "Discrete Mathematics", 3, "core", 2, SRC_SE),
    ("SE", "HU-114", "Functional English", 3, "core", 2, SRC_SE),
    ("SE", "EE-221", "Digital Logic Design", 3, "core", 2, SRC_SE),
    ("SE", "HU-131", "Fehm-e-Quran I", 1, "core", 2, SRC_SE),
    # Sem 3 (19 Cr)
    ("SE", "CS-250", "Data Structures and Algorithms", 4, "core", 3, SRC_SE),
    ("SE", "CS-220", "Database Systems", 4, "core", 3, SRC_SE),
    ("SE", "SE-200", "Software Engineering", 3, "core", 3, SRC_SE),
    ("SE", "EE-353", "Computer Networks", 4, "core", 3, SRC_SE),
    ("SE", "MATH-361", "Probability and Statistics", 3, "core", 3, SRC_SE),
    ("SE", "OHS-101", "Occupational Health and Safety", 1, "core", 3, SRC_SE),
    # Sem 4 (18 Cr)
    ("SE", "SE-210", "Software Design and Architecture", 4, "core", 4, SRC_SE),
    ("SE", "CS-330", "Operating Systems", 4, "core", 4, SRC_SE),
    ("SE", "SE-311", "Software Requirements Engineering", 3, "core", 4, SRC_SE),
    ("SE", "CS-251", "Design and Analysis of Algorithms", 3, "core", 4, SRC_SE),
    ("SE", "MATH-232", "Complex Variables and Transforms", 3, "core", 4, SRC_SE),
    ("SE", "HU-132", "Fehm-e-Quran II", 1, "core", 4, SRC_SE),
    # Sem 5 (16 Cr)
    ("SE", "CS-370", "Artificial Intelligence", 4, "core", 5, SRC_SE),
    ("SE", "SE-314", "Software Construction", 3, "core", 5, SRC_SE),
    ("SE", "SE-315", "Cloud Computing", 3, "core", 5, SRC_SE),
    ("SE", "HU-212", "Technical and Business Writing", 3, "core", 5, SRC_SE),
    ("SE", "FIN-100", "Principles of Accounting", 3, "core", 5, SRC_SE),
    # Sem 6 (16 Cr)
    ("SE", "SE-321", "Software Quality Engineering", 3, "core", 6, SRC_SE),
    ("SE", "SE-330", "Web Engineering", 4, "core", 6, SRC_SE),
    ("SE", "SE-322", "Software Project Management", 3, "core", 6, SRC_SE),
    ("SE", "CS-382", "Fundamentals of Cryptography", 3, "core", 6, SRC_SE),
    ("SE", "ECO-130", "Engineering Economics", 3, "core", 6, SRC_SE),
    # Sem 7 (10 Cr core)
    ("SE", "SE-498", "Final Year Project I", 2, "core", 7, SRC_SE),
    ("SE", "CS-261", "Human-Computer Interaction", 3, "core", 7, SRC_SE),
    ("SE", "CS-434", "Information Security", 3, "core", 7, SRC_SE),
    ("SE", "MGT-271", "Entrepreneurship", 2, "core", 7, SRC_SE),
    # Sem 8 (9 Cr core) -> total core = 19+17+19+18+16+16+10+9 = 124 Cr
    ("SE", "SE-499", "Final Year Project II", 4, "core", 8, SRC_SE),
    ("SE", "SE-420", "Formal Methods in Software Engineering", 3, "core", 8, SRC_SE),
    ("SE", "HU-222", "Professional Practices and Ethics", 2, "core", 8, SRC_SE),
    # SE Electives (12 Cr required)
    ("SE", "CS-335", "Internet of Things", 3, "elective", 7, SRC_SE),
    ("SE", "CS-471", "Machine Learning", 3, "elective", 7, SRC_SE),
    ("SE", "CS-472", "Deep Learning", 3, "elective", 8, SRC_SE),
    ("SE", "CS-473", "Natural Language Processing", 3, "elective", 8, SRC_SE),
    ("SE", "CS-474", "Computer Vision", 3, "elective", 8, SRC_SE),
    ("SE", "SE-421", "DevOps and Container Engineering", 3, "elective", 7, SRC_SE),
    ("SE", "SE-430", "Mobile Application Development", 3, "elective", 7, SRC_SE),
    ("SE", "CS-481", "Big Data Analytics", 3, "elective", 8, SRC_SE),
    ("SE", "IS-379", "Digital Information Forensics", 3, "elective", 8, SRC_SE),
    ("SE", "PHY-434", "Quantum Computation", 3, "elective", 8, SRC_SE),
]

IS_COURSES = [
    # Sem 1 (18 Cr)
    ("IS", "IS-201", "Introduction to Information Security Engineering", 3, "core", 1, SRC_IS),
    ("IS", "CS-114", "Fundamentals of Programming", 3, "core", 1, SRC_IS),
    ("IS", "MATH-101", "Calculus and Analytical Geometry", 3, "core", 1, SRC_IS),
    ("IS", "PHY-102", "Applied Physics", 3, "core", 1, SRC_IS),
    ("IS", "HU-114", "Functional English", 3, "core", 1, SRC_IS),
    ("IS", "HU-107", "Pakistan Studies", 2, "core", 1, SRC_IS),
    ("IS", "HU-131", "Fehm-ul-Quran I", 1, "core", 1, SRC_IS),
    # Sem 2 (17 Cr)
    ("IS", "CS-212", "Object-Oriented Programming", 4, "core", 2, SRC_IS),
    ("IS", "MATH-121", "Linear Algebra and ODEs", 3, "core", 2, SRC_IS),
    ("IS", "MATH-161", "Discrete Mathematics", 3, "core", 2, SRC_IS),
    ("IS", "EE-111", "Linear Circuit Analysis", 3, "core", 2, SRC_IS),
    ("IS", "HU-109", "Communication Skills", 2, "core", 2, SRC_IS),
    ("IS", "HU-101", "Islamic Studies", 2, "core", 2, SRC_IS),
    # Sem 3 (18 Cr)
    ("IS", "CS-250", "Data Structures and Algorithms", 4, "core", 3, SRC_IS),
    ("IS", "EE-221", "Digital Logic Design", 4, "core", 3, SRC_IS),
    ("IS", "IS-353", "Cryptographic Design Engineering", 4, "core", 3, SRC_IS),
    ("IS", "CS-117", "Applications of ICT", 3, "core", 3, SRC_IS),
    ("IS", "MATH-361", "Probability and Statistics", 3, "core", 3, SRC_IS),
    # Sem 4 (18 Cr)
    ("IS", "EE-353", "Computer and Communication Networks", 4, "core", 4, SRC_IS),
    ("IS", "CS-330", "Operating Systems", 4, "core", 4, SRC_IS),
    ("IS", "EE-321", "Computer Architecture and Organization", 3, "core", 4, SRC_IS),
    ("IS", "IS-220", "Database Security", 4, "core", 4, SRC_IS),
    ("IS", "MATH-234", "Multivariable Calculus", 3, "core", 4, SRC_IS),
    # Sem 5 (18 Cr)
    ("IS", "IS-241", "Network Security Engineering", 4, "core", 5, SRC_IS),
    ("IS", "IS-379", "Digital Information Forensics", 3, "core", 5, SRC_IS),
    ("IS", "IS-348", "Cloud Architecture Engineering and Security", 4, "core", 5, SRC_IS),
    ("IS", "SE-200", "Software Engineering", 3, "core", 5, SRC_IS),
    ("IS", "CS-261", "Human-Computer Interaction", 3, "core", 5, SRC_IS),
    ("IS", "OHS-101", "Occupational Health and Safety", 1, "core", 5, SRC_IS),
    # Sem 6 (14 Cr)
    ("IS", "IS-372", "Malicious Software and Hardware", 3, "core", 6, SRC_IS),
    ("IS", "IS-342", "Secure Software Development", 3, "core", 6, SRC_IS),
    ("IS", "IS-344", "Operating System Security", 3, "core", 6, SRC_IS),
    ("IS", "IS-360", "Vulnerability Assessment and Penetration Testing", 3, "core", 6, SRC_IS),
    ("IS", "HU-212", "Technical and Business Writing", 2, "core", 6, SRC_IS),
    # Sem 7 (14 Cr)
    ("IS", "IS-498", "Final Year Design Project I", 2, "core", 7, SRC_IS),
    ("IS", "IS-345", "Secure Wireless Communication", 4, "core", 7, SRC_IS),
    ("IS", "IS-346", "Mobile Devices Security", 3, "core", 7, SRC_IS),
    ("IS", "IS-443", "Security Operations Engineering", 3, "core", 7, SRC_IS),
    ("IS", "ECO-130", "Engineering Economics", 2, "core", 7, SRC_IS),
    # Sem 8 (7 Cr) -> total core = 18+17+18+18+18+14+14+7 = 124 Cr
    ("IS", "IS-499", "Final Year Design Project II", 4, "core", 8, SRC_IS),
    ("IS", "IS-382", "Security Engineering Management", 3, "core", 8, SRC_IS),
    # IS Electives (12 Cr required)
    ("IS", "IS-451", "Web Application Security", 3, "elective", 7, SRC_IS),
    ("IS", "IS-452", "IoT and Embedded Security", 3, "elective", 7, SRC_IS),
    ("IS", "IS-453", "AI and Machine Learning for Cybersecurity", 3, "elective", 8, SRC_IS),
    ("IS", "IS-454", "Blockchain and Distributed Ledger Security", 3, "elective", 8, SRC_IS),
    ("IS", "IS-455", "Reverse Engineering and Exploit Development", 3, "elective", 8, SRC_IS),
    ("IS", "IS-456", "Hardware Security and Side-Channel Analysis", 3, "elective", 8, SRC_IS),
    ("IS", "CS-471", "Machine Learning", 3, "elective", 7, SRC_IS),
    ("IS", "IS-457", "Cyber Law and Digital Privacy", 3, "elective", 8, SRC_IS),
]

# ---------------- 2. PREREQUISITES ----------------
EE_PREREQS = [
    ("EE", "EE-211", "EE-111"),
    ("EE", "MATH-121", "MATH-101"),
    ("EE", "MATH-234", "MATH-101"),
    ("EE", "EE-215", "EE-211"),
    ("EE", "CS-250", "CS-114"),
    ("EE", "MATH-232", "MATH-121"),
    ("EE", "EE-232", "MATH-121"),
    ("EE", "EE-313", "EE-215"),
    ("EE", "EE-241", "MATH-234"),
    ("EE", "EE-222", "EE-221"),
    ("EE", "EE-260", "EE-211"),
    ("EE", "EE-351", "EE-232"),
    ("EE", "EE-371", "EE-232"),
    ("EE", "EE-321", "EE-221"),
    ("EE", "EE-355", "EE-232"),
    ("EE", "EE-364", "EE-313"),
    ("EE", "EE-364", "EE-260"),
    ("EE", "EE-366", "EE-260"),
    ("EE", "EE-432", "EE-222"),
    ("EE", "CS-371", "CS-250"),
    ("EE", "EE-498", "EE-432"),
    ("EE", "EE-499", "EE-498"),
    ("EE", "CS-471", "EE-326"),
    ("EE", "CS-471", "CS-250"),
    ("EE", "EE-452", "EE-351"),
    ("EE", "CS-381", "EE-353"),
    ("EE", "EE-413", "EE-366"),
    ("EE", "EE-424", "EE-313"),
    ("EE", "EE-424", "EE-221"),
    ("EE", "EE-425", "EE-221"),
    ("EE", "EE-381", "EE-371"),
    ("EE", "EE-471", "EE-371"),
    ("EE", "CS-335", "EE-432"),
    ("EE", "EE-353", "EE-351"),
    ("EE", "EE-451", "EE-241"),
    ("EE", "EE-435", "EE-215"),
    ("EE", "CS-472", "CS-471"),
    ("EE", "EE-463", "EE-366"),
    ("EE", "CS-474", "EE-355"),
    ("EE", "CS-474", "CS-471"),
]

SE_PREREQS = [
    ("SE", "CS-212", "CS-110"),
    ("SE", "MATH-121", "MATH-101"),
    ("SE", "CS-250", "CS-212"),
    ("SE", "CS-220", "CS-212"),
    ("SE", "SE-200", "CS-212"),
    ("SE", "EE-353", "CS-212"),
    ("SE", "SE-210", "SE-200"),
    ("SE", "CS-330", "CS-250"),
    ("SE", "SE-311", "SE-200"),
    ("SE", "CS-251", "CS-250"),
    ("SE", "CS-251", "MATH-161"),
    ("SE", "CS-370", "CS-250"),
    ("SE", "SE-314", "SE-210"),
    ("SE", "SE-315", "EE-353"),
    ("SE", "SE-321", "SE-200"),
    ("SE", "SE-330", "CS-220"),
    ("SE", "SE-322", "SE-200"),
    ("SE", "CS-382", "MATH-161"),
    ("SE", "CS-434", "EE-353"),
    ("SE", "SE-498", "SE-210"),
    ("SE", "SE-499", "SE-498"),
    ("SE", "SE-420", "MATH-161"),
    ("SE", "CS-335", "EE-353"),
    ("SE", "CS-471", "CS-370"),
    ("SE", "CS-471", "MATH-361"),
    ("SE", "CS-472", "CS-471"),
    ("SE", "CS-473", "CS-471"),
    ("SE", "CS-474", "CS-471"),
    ("SE", "SE-421", "SE-315"),
    ("SE", "SE-430", "CS-212"),
    ("SE", "CS-481", "CS-220"),
    ("SE", "IS-379", "CS-330"),
]

IS_PREREQS = [
    ("IS", "CS-212", "CS-114"),
    ("IS", "MATH-121", "MATH-101"),
    ("IS", "CS-250", "CS-212"),
    ("IS", "IS-353", "MATH-161"),
    ("IS", "IS-353", "IS-201"),
    ("IS", "EE-353", "CS-250"),
    ("IS", "CS-330", "CS-250"),
    ("IS", "EE-321", "EE-221"),
    ("IS", "IS-220", "CS-212"),
    ("IS", "MATH-234", "MATH-101"),
    ("IS", "IS-241", "EE-353"),
    ("IS", "IS-241", "IS-353"),
    ("IS", "IS-379", "CS-330"),
    ("IS", "IS-348", "EE-353"),
    ("IS", "SE-200", "CS-212"),
    ("IS", "IS-372", "CS-330"),
    ("IS", "IS-342", "SE-200"),
    ("IS", "IS-344", "CS-330"),
    ("IS", "IS-360", "IS-241"),
    ("IS", "IS-345", "IS-241"),
    ("IS", "IS-346", "IS-241"),
    ("IS", "IS-443", "IS-241"),
    ("IS", "IS-498", "IS-241"),
    ("IS", "IS-499", "IS-498"),
    ("IS", "IS-382", "IS-201"),
    ("IS", "IS-451", "IS-342"),
    ("IS", "IS-452", "IS-241"),
    ("IS", "IS-453", "IS-241"),
    ("IS", "IS-453", "MATH-361"),
    ("IS", "IS-454", "IS-353"),
    ("IS", "IS-455", "IS-372"),
    ("IS", "IS-456", "EE-221"),
    ("IS", "IS-456", "IS-353"),
    ("IS", "CS-471", "MATH-361"),
    ("IS", "CS-471", "CS-250"),
]

# ---------------- 3. COURSE -> SKILL MAPPINGS ----------------
EE_SKILLS = [
    ("EE", "EE-111", "S061", 1.0), ("EE", "EE-111", "S067", 0.5),
    ("EE", "CS-117", "S001", 0.4), ("EE", "CS-117", "S092", 0.4),
    ("EE", "MATH-101", "S092", 0.4),
    ("EE", "PHY-102", "S067", 0.3),
    ("EE", "HU-114", "S089", 0.6), ("EE", "HU-114", "S090", 0.5),
    ("EE", "ME-105", "S068", 1.0), ("EE", "ME-105", "S067", 0.6),
    ("EE", "EE-211", "S061", 1.0), ("EE", "EE-211", "S063", 0.5),
    ("EE", "CS-114", "S002", 0.8), ("EE", "CS-114", "S001", 0.6), ("EE", "CS-114", "S007", 0.6), ("EE", "CS-114", "S005", 0.3),
    ("EE", "MATH-121", "S011", 0.3),
    ("EE", "HU-101", "S095", 0.2),
    ("EE", "EE-215", "S062", 0.7), ("EE", "EE-215", "S063", 0.6), ("EE", "EE-215", "S067", 0.7),
    ("EE", "EE-221", "S069", 1.0), ("EE", "EE-221", "S065", 0.4),
    ("EE", "CS-250", "S006", 1.0), ("EE", "CS-250", "S002", 0.6), ("EE", "CS-250", "S001", 0.4),
    ("EE", "HU-212", "S089", 0.8), ("EE", "HU-212", "S090", 0.7), ("EE", "HU-212", "S091", 0.5),
    ("EE", "EE-232", "S085", 0.7), ("EE", "EE-232", "S004", 0.6), ("EE", "EE-232", "S084", 0.4),
    ("EE", "EE-313", "S062", 1.0), ("EE", "EE-313", "S063", 0.8), ("EE", "EE-313", "S064", 0.4),
    ("EE", "EE-241", "S043", 0.6),
    ("EE", "EE-222", "S053", 0.6), ("EE", "EE-222", "S057", 0.8), ("EE", "EE-222", "S058", 0.7), ("EE", "EE-222", "S002", 0.6),
    ("EE", "EE-326", "S011", 1.0),
    ("EE", "EE-260", "S072", 1.0),
    ("EE", "EE-351", "S041", 1.0), ("EE", "EE-351", "S004", 0.5), ("EE", "EE-351", "S042", 0.4),
    ("EE", "EE-371", "S078", 1.0), ("EE", "EE-371", "S083", 0.7), ("EE", "EE-371", "S079", 0.5), ("EE", "EE-371", "S004", 0.5),
    ("EE", "EE-321", "S069", 0.7), ("EE", "EE-321", "S002", 0.5),
    ("EE", "EE-355", "S084", 1.0), ("EE", "EE-355", "S085", 1.0), ("EE", "EE-355", "S088", 0.6), ("EE", "EE-355", "S004", 0.6),
    ("EE", "EE-364", "S071", 1.0), ("EE", "EE-364", "S063", 0.5),
    ("EE", "EE-366", "S070", 1.0), ("EE", "EE-366", "S076", 0.5), ("EE", "EE-366", "S075", 0.6), ("EE", "EE-366", "S077", 0.5),
    ("EE", "EE-432", "S055", 0.9), ("EE", "EE-432", "S056", 0.7), ("EE", "EE-432", "S054", 0.6), ("EE", "EE-432", "S057", 0.7), ("EE", "EE-432", "S002", 0.7),
    ("EE", "ECO-130", "S093", 0.4),
    ("EE", "EE-498", "S094", 0.9), ("EE", "EE-498", "S093", 0.7), ("EE", "EE-498", "S089", 0.6), ("EE", "EE-498", "S091", 0.6),
    ("EE", "OTM-455", "S093", 1.0),
    ("EE", "CS-371", "S014", 0.6), ("EE", "CS-371", "S001", 0.6), ("EE", "CS-371", "S016", 0.4),
    ("EE", "EE-499", "S089", 0.9), ("EE", "EE-499", "S090", 0.8), ("EE", "EE-499", "S093", 0.7),
    ("EE", "HU-222", "S095", 0.9),
    # Electives
    ("EE", "CS-471", "S014", 1.0), ("EE", "CS-471", "S016", 0.8), ("EE", "CS-471", "S017", 0.6), ("EE", "CS-471", "S001", 0.6), ("EE", "CS-471", "S012", 0.6),
    ("EE", "EE-452", "S040", 0.8), ("EE", "EE-452", "S041", 0.8), ("EE", "EE-452", "S043", 0.6),
    ("EE", "CS-381", "S032", 1.0), ("EE", "CS-381", "S033", 0.6), ("EE", "CS-381", "S037", 0.6),
    ("EE", "EE-413", "S073", 1.0), ("EE", "EE-413", "S074", 0.7),
    ("EE", "EE-424", "S065", 0.8), ("EE", "EE-424", "S069", 0.8),
    ("EE", "EE-425", "S065", 1.0), ("EE", "EE-425", "S066", 1.0),
    ("EE", "EE-381", "S080", 0.8), ("EE", "EE-381", "S081", 1.0), ("EE", "EE-381", "S078", 0.5),
    ("EE", "EE-471", "S079", 1.0), ("EE", "EE-471", "S083", 0.8), ("EE", "EE-471", "S082", 0.5),
    ("EE", "CS-335", "S059", 1.0), ("EE", "CS-335", "S040", 0.7), ("EE", "CS-335", "S054", 0.8), ("EE", "CS-335", "S060", 0.6),
    ("EE", "EE-353", "S038", 1.0), ("EE", "EE-353", "S039", 0.7), ("EE", "EE-353", "S044", 0.6),
    ("EE", "EE-451", "S043", 1.0), ("EE", "EE-451", "S042", 0.4),
    ("EE", "EE-435", "S086", 0.9), ("EE", "EE-435", "S058", 0.6), ("EE", "EE-435", "S062", 0.5),
    ("EE", "CS-472", "S015", 1.0), ("EE", "CS-472", "S028", 0.6), ("EE", "CS-472", "S016", 0.6),
    ("EE", "EE-463", "S070", 0.7), ("EE", "EE-463", "S076", 0.7), ("EE", "EE-463", "S018", 0.5),
    ("EE", "CS-474", "S027", 1.0), ("EE", "CS-474", "S028", 0.7), ("EE", "CS-474", "S029", 0.7),
]

SE_SKILLS = [
    ("SE", "CS-110", "S002", 0.8), ("SE", "CS-110", "S001", 0.6), ("SE", "CS-110", "S092", 0.6),
    ("SE", "CS-117", "S001", 0.4), ("SE", "CS-117", "S005", 0.3),
    ("SE", "MATH-101", "S092", 0.4),
    ("SE", "CS-212", "S007", 1.0), ("SE", "CS-212", "S002", 0.7), ("SE", "CS-212", "S003", 0.6), ("SE", "CS-212", "S005", 0.5),
    ("SE", "MATH-161", "S092", 0.7),
    ("SE", "HU-114", "S089", 0.6), ("SE", "HU-114", "S090", 0.5),
    ("SE", "EE-221", "S069", 0.8),
    ("SE", "CS-250", "S006", 1.0), ("SE", "CS-250", "S002", 0.5),
    ("SE", "CS-220", "S008", 1.0), ("SE", "CS-220", "S009", 0.5),
    ("SE", "SE-200", "S051", 0.9), ("SE", "SE-200", "S047", 0.6), ("SE", "SE-200", "S093", 0.5),
    ("SE", "EE-353", "S038", 1.0), ("SE", "EE-353", "S039", 0.6), ("SE", "EE-353", "S044", 0.5),
    ("SE", "MATH-361", "S011", 1.0),
    ("SE", "SE-210", "S051", 1.0), ("SE", "SE-210", "S007", 0.7),
    ("SE", "CS-330", "S036", 0.9), ("SE", "CS-330", "S002", 0.4),
    ("SE", "SE-311", "S051", 1.0), ("SE", "SE-311", "S089", 0.5),
    ("SE", "CS-251", "S006", 1.0), ("SE", "CS-251", "S092", 0.7),
    ("SE", "CS-370", "S014", 0.7), ("SE", "CS-370", "S001", 0.7), ("SE", "CS-370", "S016", 0.5),
    ("SE", "SE-314", "S047", 0.8), ("SE", "SE-314", "S005", 0.7), ("SE", "SE-314", "S046", 0.5),
    ("SE", "SE-315", "S048", 1.0), ("SE", "SE-315", "S049", 0.8), ("SE", "SE-315", "S050", 0.6),
    ("SE", "HU-212", "S089", 0.8), ("SE", "HU-212", "S090", 0.6),
    ("SE", "SE-321", "S047", 1.0), ("SE", "SE-321", "S050", 0.6),
    ("SE", "SE-330", "S045", 1.0), ("SE", "SE-330", "S046", 0.9),
    ("SE", "SE-322", "S093", 1.0), ("SE", "SE-322", "S091", 0.6),
    ("SE", "CS-382", "S034", 1.0),
    ("SE", "SE-498", "S094", 0.9), ("SE", "SE-498", "S093", 0.7), ("SE", "SE-498", "S091", 0.6),
    ("SE", "CS-261", "S045", 0.5), ("SE", "CS-261", "S010", 0.5),
    ("SE", "CS-434", "S032", 0.9), ("SE", "CS-434", "S034", 0.6), ("SE", "CS-434", "S037", 0.5),
    ("SE", "SE-499", "S089", 0.9), ("SE", "SE-499", "S090", 0.9),
    ("SE", "HU-222", "S095", 0.9),
    # Electives
    ("SE", "CS-335", "S059", 0.9), ("SE", "CS-335", "S054", 0.7), ("SE", "CS-335", "S040", 0.6), ("SE", "CS-335", "S060", 0.6),
    ("SE", "CS-471", "S014", 1.0), ("SE", "CS-471", "S016", 0.8), ("SE", "CS-471", "S012", 0.7), ("SE", "CS-471", "S017", 0.6),
    ("SE", "CS-472", "S015", 1.0), ("SE", "CS-472", "S016", 0.6), ("SE", "CS-472", "S028", 0.5),
    ("SE", "CS-473", "S022", 1.0), ("SE", "CS-473", "S023", 0.8), ("SE", "CS-473", "S024", 0.8), ("SE", "CS-473", "S026", 0.7),
    ("SE", "CS-474", "S027", 1.0), ("SE", "CS-474", "S028", 0.8), ("SE", "CS-474", "S029", 0.7),
    ("SE", "SE-421", "S049", 1.0), ("SE", "SE-421", "S050", 1.0), ("SE", "SE-421", "S048", 0.8), ("SE", "SE-421", "S036", 0.6),
    ("SE", "SE-430", "S052", 1.0), ("SE", "SE-430", "S046", 0.5),
    ("SE", "CS-481", "S013", 1.0), ("SE", "CS-481", "S009", 0.8), ("SE", "CS-481", "S010", 0.6),
    ("SE", "IS-379", "S035", 0.7), ("SE", "IS-379", "S037", 0.7),
]

IS_SKILLS = [
    ("IS", "IS-201", "S032", 0.8), ("IS", "IS-201", "S034", 0.5), ("IS", "IS-201", "S095", 0.5),
    ("IS", "CS-114", "S001", 0.7), ("IS", "CS-114", "S002", 0.7), ("IS", "CS-114", "S092", 0.6),
    ("IS", "MATH-101", "S092", 0.4),
    ("IS", "HU-114", "S089", 0.6), ("IS", "HU-114", "S090", 0.5),
    ("IS", "CS-212", "S007", 1.0), ("IS", "CS-212", "S002", 0.6), ("IS", "CS-212", "S005", 0.4),
    ("IS", "MATH-161", "S092", 0.7), ("IS", "MATH-161", "S034", 0.3),
    ("IS", "EE-111", "S061", 0.7),
    ("IS", "HU-109", "S090", 0.7), ("IS", "HU-109", "S091", 0.5),
    ("IS", "CS-250", "S006", 1.0), ("IS", "CS-250", "S001", 0.4),
    ("IS", "EE-221", "S069", 1.0), ("IS", "EE-221", "S065", 0.4),
    ("IS", "IS-353", "S034", 1.0), ("IS", "IS-353", "S001", 0.5),
    ("IS", "CS-117", "S001", 0.4),
    ("IS", "MATH-361", "S011", 1.0),
    ("IS", "EE-353", "S038", 1.0), ("IS", "EE-353", "S039", 0.7), ("IS", "EE-353", "S044", 0.6),
    ("IS", "CS-330", "S036", 1.0),
    ("IS", "EE-321", "S069", 0.6), ("IS", "EE-321", "S002", 0.5),
    ("IS", "IS-220", "S008", 1.0), ("IS", "IS-220", "S032", 0.6),
    ("IS", "IS-241", "S032", 1.0), ("IS", "IS-241", "S033", 0.9), ("IS", "IS-241", "S037", 0.9), ("IS", "IS-241", "S038", 0.7),
    ("IS", "IS-379", "S035", 0.8), ("IS", "IS-379", "S037", 0.8), ("IS", "IS-379", "S036", 0.6),
    ("IS", "IS-348", "S048", 1.0), ("IS", "IS-348", "S049", 0.7), ("IS", "IS-348", "S032", 0.6),
    ("IS", "SE-200", "S051", 0.8), ("IS", "SE-200", "S047", 0.5),
    ("IS", "CS-261", "S045", 0.4),
    ("IS", "IS-372", "S035", 1.0), ("IS", "IS-372", "S033", 0.6), ("IS", "IS-372", "S002", 0.5),
    ("IS", "IS-342", "S047", 0.8), ("IS", "IS-342", "S046", 0.6), ("IS", "IS-342", "S032", 0.6),
    ("IS", "IS-344", "S036", 1.0), ("IS", "IS-344", "S033", 0.6),
    ("IS", "IS-360", "S037", 1.0), ("IS", "IS-360", "S032", 0.8), ("IS", "IS-360", "S035", 0.6),
    ("IS", "HU-212", "S089", 0.8), ("IS", "HU-212", "S090", 0.6),
    ("IS", "IS-498", "S094", 0.9), ("IS", "IS-498", "S093", 0.7),
    ("IS", "IS-345", "S040", 0.9), ("IS", "IS-345", "S032", 0.7), ("IS", "IS-345", "S041", 0.5),
    ("IS", "IS-346", "S052", 0.7), ("IS", "IS-346", "S035", 0.7),
    ("IS", "IS-443", "S033", 1.0), ("IS", "IS-443", "S037", 0.9), ("IS", "IS-443", "S032", 0.8),
    ("IS", "IS-499", "S089", 0.9), ("IS", "IS-499", "S090", 0.9),
    ("IS", "IS-382", "S095", 0.9), ("IS", "IS-382", "S093", 0.7),
    # Electives
    ("IS", "IS-451", "S045", 0.7), ("IS", "IS-451", "S046", 0.7), ("IS", "IS-451", "S037", 0.7),
    ("IS", "IS-452", "S059", 0.8), ("IS", "IS-452", "S054", 0.7), ("IS", "IS-452", "S032", 0.7),
    ("IS", "IS-453", "S014", 0.9), ("IS", "IS-453", "S015", 0.7), ("IS", "IS-453", "S033", 0.9), ("IS", "IS-453", "S019", 0.6),
    ("IS", "IS-454", "S034", 1.0), ("IS", "IS-454", "S046", 0.5),
    ("IS", "IS-455", "S035", 1.0), ("IS", "IS-455", "S002", 0.6),
    ("IS", "IS-456", "S065", 0.7), ("IS", "IS-456", "S069", 0.7), ("IS", "IS-456", "S034", 0.7),
    ("IS", "CS-471", "S014", 1.0), ("IS", "CS-471", "S016", 0.8), ("IS", "CS-471", "S012", 0.7),
    ("IS", "IS-457", "S095", 1.0),
]


def main():
    # 0. Safe backup
    if not BACKUP_DIR.exists():
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        for name in ("courses", "prerequisites", "degree_requirements", "course_skill_map",
                     "demo_users", "demo_profiles", "demo_student_skills", "demo_students"):
            shutil.copy2(DATA_DIR / f"{name}.csv", BACKUP_DIR / f"{name}.csv")
        print(f"Backed up original CSVs to {BACKUP_DIR}")

    skills_df = load_csv("skills")
    skill_name = dict(zip(skills_df.skill_id, skills_df.skill_name))

    # Preserve existing CS rows from original backup so student_cs_demo stays 100% compatible
    orig_courses = load_csv("courses", BACKUP_DIR)
    orig_prereqs = load_csv("prerequisites", BACKUP_DIR)
    orig_cmap = load_csv("course_skill_map", BACKUP_DIR)
    orig_req = load_csv("degree_requirements", BACKUP_DIR)
    orig_demo_st = load_csv("demo_students", BACKUP_DIR)

    cs_courses = orig_courses[orig_courses.program == "CS"].copy()
    cs_prereqs = orig_prereqs[orig_prereqs.program == "CS"].copy()
    cs_cmap = orig_cmap[orig_cmap.program == "CS"].copy()
    cs_req = orig_req[orig_req.program == "CS"].copy()

    # 1. courses.csv
    cols_c = ["program", "course_code", "course_title", "credits", "type", "semester_offered", "source"]
    new_courses = pd.concat([
        pd.DataFrame(EE_COURSES + SE_COURSES + IS_COURSES, columns=cols_c),
        cs_courses[cols_c],
    ], ignore_index=True)

    # Assert exact 124 core credits for EE, SE, IS
    for p in ("EE", "SE", "IS"):
        sub = new_courses[(new_courses.program == p) & (new_courses.type == "core")]
        tot = int(sub.credits.sum())
        assert tot == 124, f"{p} core credits = {tot}, expected 124"
    new_courses.to_csv(DATA_DIR / "courses.csv", index=False)

    # 2. prerequisites.csv
    cols_p = ["program", "course_code", "prerequisite_code"]
    new_prereqs = pd.concat([
        pd.DataFrame(EE_PREREQS + SE_PREREQS + IS_PREREQS, columns=cols_p),
        cs_prereqs[cols_p],
    ], ignore_index=True)
    # Verify cycle-free DAG for every program
    for p in ("EE", "SE", "IS", "CS"):
        build_prerequisite_graph(
            new_courses[new_courses.program == p],
            new_prereqs[new_prereqs.program == p],
        )
    new_prereqs.to_csv(DATA_DIR / "prerequisites.csv", index=False)

    # 3. degree_requirements.csv
    req_rows = [
        dict(program="EE", core_credits_required=124, elective_credits_required=12, total_credits_required=136,
             source=SRC_EE, notes="4-year NUST MCS BE Electrical Engineering (~136 Cr: 124 core + 12 technical electives)."),
        dict(program="SE", core_credits_required=124, elective_credits_required=12, total_credits_required=136,
             source=SRC_SE, notes="4-year NUST MCS BE Software Engineering (~136 Cr: 124 core + 12 SE/CS electives)."),
        dict(program="IS", core_credits_required=124, elective_credits_required=12, total_credits_required=136,
             source=SRC_IS, notes="4-year NUST MCS BE Information Security (~136 Cr: 124 core + 12 IS electives)."),
    ]
    new_req = pd.concat([pd.DataFrame(req_rows), cs_req], ignore_index=True)
    new_req.to_csv(DATA_DIR / "degree_requirements.csv", index=False)

    # 4. course_skill_map.csv
    cmap_rows = [
        dict(program=p, course_code=c, skill_id=sid, skill_name=skill_name[sid], strength=st)
        for p, c, sid, st in (EE_SKILLS + SE_SKILLS + IS_SKILLS)
    ]
    new_cmap = pd.concat([pd.DataFrame(cmap_rows), cs_cmap], ignore_index=True)
    new_cmap.to_csv(DATA_DIR / "course_skill_map.csv", index=False)

    # 5. Update demo_users, demo_profiles, demo_student_skills, demo_students to match real MCS EE + add SE001 & IS001
    demo_users = load_csv("demo_users", BACKUP_DIR)
    extra_users = pd.DataFrame([
        dict(user_id="U09", username="student_se_demo", role="student", anon_student_id="SE001"),
        dict(user_id="U10", username="student_is_demo", role="student", anon_student_id="IS001"),
    ])
    demo_users = pd.concat([demo_users, extra_users], ignore_index=True).drop_duplicates("user_id")
    demo_users.to_csv(DATA_DIR / "demo_users.csv", index=False)

    demo_prof = load_csv("demo_profiles", BACKUP_DIR)
    extra_prof = pd.DataFrame([
        dict(anon_student_id="SE001", program="SE", batch="2023", current_semester=5,
             interests="full-stack web, AI, cloud DevOps", career_preference="Software Engineer",
             test_purpose="MCS BE Software Engineering (Sem 5) demo", data_class="Synthetic"),
        dict(anon_student_id="IS001", program="IS", batch="2023", current_semester=5,
             interests="network security, cryptography, malware analysis", career_preference="Cybersecurity Analyst",
             test_purpose="MCS BE Information Security (Sem 5) demo", data_class="Synthetic"),
    ])
    demo_prof = pd.concat([demo_prof, extra_prof], ignore_index=True).drop_duplicates("anon_student_id")
    demo_prof.to_csv(DATA_DIR / "demo_profiles.csv", index=False)

    demo_sk = load_csv("demo_student_skills", BACKUP_DIR)
    extra_sk = pd.DataFrame([
        dict(anon_student_id="SE001", skill_id="S001", level=0.85),
        dict(anon_student_id="SE001", skill_id="S006", level=0.85),
        dict(anon_student_id="SE001", skill_id="S007", level=0.85),
        dict(anon_student_id="SE001", skill_id="S008", level=0.60),
        dict(anon_student_id="SE001", skill_id="S045", level=0.85),
        dict(anon_student_id="SE001", skill_id="S046", level=0.60),
        dict(anon_student_id="SE001", skill_id="S051", level=0.60),
        dict(anon_student_id="IS001", skill_id="S001", level=0.60),
        dict(anon_student_id="IS001", skill_id="S032", level=0.85),
        dict(anon_student_id="IS001", skill_id="S034", level=0.85),
        dict(anon_student_id="IS001", skill_id="S036", level=0.60),
        dict(anon_student_id="IS001", skill_id="S037", level=0.60),
        dict(anon_student_id="IS001", skill_id="S038", level=0.85),
    ])
    demo_sk = pd.concat([demo_sk, extra_sk], ignore_index=True).drop_duplicates(["anon_student_id", "skill_id"])
    demo_sk.to_csv(DATA_DIR / "demo_student_skills.csv", index=False)

    # Build clean MCS-aligned demo_students.csv preserving every test case
    rec = []

    def add_rec(sid, prog, code, status, grade="", attempt=1, sem=1):
        rec.append(dict(anon_student_id=sid, program=prog, course_code=code, status=status,
                        grade=grade, attempt=attempt, semester_taken=sem))

    ee_core = [c for c in EE_COURSES if c[4] == "core"]
    ee_grades = ["A", "B+", "B", "A-", "B+", "B", "A"]
    # EE001: Sem 1-4 core passed (73 Cr), Sem 5 in_progress
    for idx, (_, code, _, _, _, sem, _) in enumerate(ee_core):
        if sem <= 4:
            add_rec("EE001", "EE", code, "passed", ee_grades[idx % len(ee_grades)], 1, sem)
        elif sem == 5:
            add_rec("EE001", "EE", code, "in_progress", "", 1, sem)

    # EE002: failed prereq EE-211, repeated CS-114 (failed then passed), missing grade on MATH-232
    add_rec("EE002", "EE", "EE-111", "passed", "B", 1, 1)
    add_rec("EE002", "EE", "CS-117", "passed", "B+", 1, 1)
    add_rec("EE002", "EE", "MATH-101", "passed", "C+", 1, 1)
    add_rec("EE002", "EE", "PHY-102", "passed", "B", 1, 1)
    add_rec("EE002", "EE", "HU-114", "passed", "B+", 1, 1)
    add_rec("EE002", "EE", "CS-114", "failed", "F", 1, 2)
    add_rec("EE002", "EE", "CS-114", "passed", "B+", 2, 3)
    add_rec("EE002", "EE", "EE-211", "failed", "F", 1, 2)
    add_rec("EE002", "EE", "MATH-121", "passed", "B", 1, 2)
    add_rec("EE002", "EE", "EE-221", "passed", "A-", 1, 3)
    add_rec("EE002", "EE", "MATH-232", "passed", "", 1, 3)

    # EE003: empty (new student)
    # EE004: 100% completed (all core + 4 electives = 136 Cr)
    for idx, (_, code, _, _, _, sem, _) in enumerate(ee_core):
        add_rec("EE004", "EE", code, "passed", ee_grades[idx % len(ee_grades)], 1, sem)
    for code, sem in [("CS-471", 7), ("EE-413", 7), ("EE-425", 8), ("EE-463", 8)]:
        add_rec("EE004", "EE", code, "passed", "A-", 1, sem)

    # EE005: Sem 1-4 passed + invalid code EE-999 + withdrawn EE-371
    for idx, (_, code, _, _, _, sem, _) in enumerate(ee_core):
        if sem <= 4:
            add_rec("EE005", "EE", code, "passed", ee_grades[idx % len(ee_grades)], 1, sem)
    add_rec("EE005", "EE", "EE-351", "passed", "A", 1, 5)
    add_rec("EE005", "EE", "EE-371", "withdrawn", "", 1, 5)
    add_rec("EE005", "EE", "EE-999", "passed", "A", 1, 5)

    # SE001: Sem 1-4 core passed, Sem 5 in_progress
    se_core = [c for c in SE_COURSES if c[4] == "core"]
    for idx, (_, code, _, _, _, sem, _) in enumerate(se_core):
        if sem <= 4:
            add_rec("SE001", "SE", code, "passed", ee_grades[idx % len(ee_grades)], 1, sem)
        elif sem == 5:
            add_rec("SE001", "SE", code, "in_progress", "", 1, sem)

    # IS001: Sem 1-4 core passed, Sem 5 in_progress
    is_core = [c for c in IS_COURSES if c[4] == "core"]
    for idx, (_, code, _, _, _, sem, _) in enumerate(is_core):
        if sem <= 4:
            add_rec("IS001", "IS", code, "passed", ee_grades[idx % len(ee_grades)], 1, sem)
        elif sem == 5:
            add_rec("IS001", "IS", code, "in_progress", "", 1, sem)

    cs_demo_rows = orig_demo_st[orig_demo_st.program == "CS"].copy()
    new_demo_st = pd.concat([pd.DataFrame(rec), cs_demo_rows], ignore_index=True)
    new_demo_st.to_csv(DATA_DIR / "demo_students.csv", index=False)

    problems = validate_catalogs()
    assert not problems, f"Catalog validation failed: {problems}"
    print("SUCCESS: Built official NUST MCS EE, SE, IS curricula (+ CS retained).")
    for p in ("EE", "SE", "IS", "CS"):
        c_n = len(new_courses[new_courses.program == p])
        pr_n = len(new_prereqs[new_prereqs.program == p])
        cm_n = len(new_cmap[new_cmap.program == p])
        print(f"  {p}: {c_n} courses, {pr_n} prerequisites, {cm_n} course-skill mappings")


if __name__ == "__main__":
    main()
