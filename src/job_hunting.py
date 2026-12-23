"""Job-Hunt module (FR18 & FR19, Proposal Section 13.10):
- Dictionary skill extraction from pasted job postings with safe word boundaries
  (e.g. 'C++' and 'CI/CD' match cleanly while 'JavaScript' is never read as 'Java').
- Skill overlap %, closest career roles, gap-closing courses and FYP ideas.
- Demand frequency across the student's own saved postings.
- CV sections generated directly from the student's profile.

Every percentage is a skill overlap with the posting — NEVER a hiring probability.
"""
import re
from collections import Counter

import pandas as pd

from src.career_matching import MATCHED_LEVEL_THRESHOLD, level_name, suggest_courses
from src.data_loader import split_list
from src.market_refresh import SKILL_KEYWORDS

EXAMPLE_POSTINGS = {
    "Embedded Systems & IoT Engineer (Islamabad)": (
        "We are hiring a Junior Embedded Systems Engineer in Islamabad to develop firmware for smart IoT sensor "
        "devices. Required skills: strong C/C++ programming, STM32/ARM microcontrollers or ESP32, FreeRTOS (RTOS), "
        "UART/I2C/SPI protocols, sensor interfacing, MQTT, and PCB debugging with oscilloscope and multimeter. "
        "Familiarity with Python scripting, Git, and Embedded Linux / Raspberry Pi is a plus."
    ),
    "Junior AI / Machine Learning Engineer (Lahore / Remote)": (
        "Looking for an ML Engineer to build NLP and LLM-powered analytics pipelines. Must have Python, SQL "
        "(PostgreSQL), Pandas and NumPy, scikit-learn, PyTorch or TensorFlow, Hugging Face Transformers / LLMs, "
        "FastAPI REST APIs, Docker, Git, and CI/CD (GitHub Actions). Experience with AWS and Explainable AI (SHAP) "
        "is strongly preferred."
    ),
    "Cybersecurity / SOC Analyst (Rawalpindi / Islamabad)": (
        "Seeking an Information Security Analyst for our Managed SOC team. Key requirements: Network security "
        "fundamentals, Intrusion detection (Snort/Suricata/SIEM/Wazuh), Malware and phishing analysis, Linux "
        "system administration, Wireshark, Nmap, TCP/IP networking, Cryptography basics, and Python scripting "
        "for incident automation."
    ),
}

# Extra aliases on top of SKILL_KEYWORDS so pasted postings match natural employer wording cleanly
EXTRA_POSTING_ALIASES = {
    "Data structures and algorithms": [r"data structures", r"algorithms", r"dsa"],
    "Object-oriented programming": [r"object-?oriented", r"oop"],
    "Model evaluation and validation": [r"cross-?validation", r"model evaluation", r"f1-?score"],
    "Feature engineering": [r"feature engineering"],
    "Text preprocessing and tokenization": [r"tokenization", r"text preprocessing", r"nltk", r"spacy"],
    "Dataset annotation": [r"dataset annotation", r"labelimg", r"roboflow"],
    "Routing and switching": [r"routing and switching", r"ccna", r"vlan", r"ospf"],
    "Circuit analysis": [r"circuit analysis"],
    "Analog circuit design (op-amps, filters)": [r"analog circuit", r"op-?amp", r"analog design"],
    "Lab instruments (oscilloscope, multimeter)": [r"oscilloscope", r"multimeter", r"logic analyzer"],
    "Soldering and hardware debugging": [r"soldering", r"hardware debugging"],
    "Power systems analysis": [r"power systems", r"load flow"],
    "Electrical machines and motor control": [r"motor control", r"bldc", r"induction motor"],
    "Power-flow tools (ETAP/PowerWorld/pandapower)": [r"etap", r"powerworld", r"pandapower"],
    "Protection and grid standards": [r"grid protection", r"relay coordination", r"smart grid"],
    "State-space modelling": [r"state-?space"],
    "PLC and SCADA basics": [r"plc", r"scada"],
    "Simulink control design": [r"simulink control"],
    "Signal feature extraction": [r"feature extraction", r"mfcc"],
}


def _skill_patterns(skills_df: pd.DataFrame) -> list:
    """Compile (skill_id, skill_name, regex) tuples with strict non-alphanumeric word boundaries."""
    rules = []
    for r in skills_df.itertuples():
        pats = list(SKILL_KEYWORDS.get(r.skill_name, [])) + list(EXTRA_POSTING_ALIASES.get(r.skill_name, []))
        base_name = re.sub(r"\s*\(.*?\)", "", r.skill_name).strip()
        if len(base_name) >= 3:
            pats.append(re.escape(base_name))
        if not pats:
            continue
        # Custom boundary: neither preceded nor followed by letter/digit/underscore/+
        pat = re.compile(
            r"(?<![A-Za-z0-9_+])(?:" + "|".join(dict.fromkeys(pats)) + r")(?![A-Za-z0-9_+])",
            re.I,
        )
        rules.append((r.skill_id, r.skill_name, pat))
    return rules


def extract_posting_skills(posting_text: str, skills_df: pd.DataFrame) -> list:
    """Return list of (skill_id, skill_name) mentioned in the pasted job posting."""
    if not posting_text or not str(posting_text).strip() or skills_df is None or skills_df.empty:
        return []
    text = str(posting_text)
    found = []
    for sid, sname, pat in _skill_patterns(skills_df):
        if pat.search(text):
            found.append((sid, sname))
    return found


def analyze_posting(
    posting_text: str,
    skills_df: pd.DataFrame,
    student_levels: dict,
    role_weights: pd.DataFrame,
    career_roles: pd.DataFrame,
    course_skill_map: pd.DataFrame,
    courses: pd.DataFrame,
    fyp_ideas: pd.DataFrame,
    completed: set = frozenset(),
    custom_skill_names=None,
) -> dict:
    """Analyze a pasted job posting against the student's skills, roles, courses, and FYP ideas."""
    empty = dict(
        extracted=[], overlap_pct=0.0, table=pd.DataFrame(),
        have=[], partial=[], missing=[],
        closest_roles=pd.DataFrame(), gap_courses=pd.DataFrame(), gap_ideas=pd.DataFrame(),
        message="",
    )
    if not posting_text or not str(posting_text).strip():
        empty["message"] = "Paste a job posting above to analyze its required skills."
        return empty

    extracted = extract_posting_skills(posting_text, skills_df)
    if not extracted:
        empty["message"] = "No known skills were found in this posting. Try pasting the full requirements section."
        return empty

    custom_lower = {str(x).strip().lower() for x in (custom_skill_names or []) if str(x).strip()}
    rows = []
    have, partial, missing, missing_ids = [], [], [], []
    scores = []
    for sid, sname in extracted:
        sc = float(student_levels.get(sid, 0.0))
        if sc == 0.0 and sname.lower() in custom_lower:
            sc = 0.60  # custom skill explicitly added by student
        scores.append(sc)
        if sc >= MATCHED_LEVEL_THRESHOLD:
            status = "Have"
            have.append(sname)
        elif sc > 0:
            status = "Partial"
            partial.append(sname)
            missing_ids.append(sid)
        else:
            status = "Missing"
            missing.append(sname)
            missing_ids.append(sid)
        rows.append(dict(skill_id=sid, skill_name=sname, student_level=level_name(sc),
                         student_score=round(sc, 2), status=status))

    overlap_pct = round(100.0 * sum(scores) / len(scores), 1)
    table = pd.DataFrame(rows).sort_values(["student_score", "skill_name"], ascending=[False, True]).reset_index(drop=True)

    # Closest career roles: importance-weighted share of each role's skills mentioned in the posting
    mentioned_ids = {sid for sid, _ in extracted}
    role_rows = []
    if role_weights is not None and not role_weights.empty and career_roles is not None and not career_roles.empty:
        r_info = career_roles.set_index("role_id").to_dict("index")
        for rid, grp in role_weights.groupby("role_id"):
            if rid not in r_info:
                continue
            w_all = grp.importance.astype(float).sum()
            w_hit = grp[grp.skill_id.isin(mentioned_ids)].importance.astype(float).sum()
            if w_hit > 0 and w_all > 0:
                role_rows.append(dict(
                    role_id=rid,
                    role_name=r_info[rid]["role_name"],
                    posting_match_pct=round(100.0 * w_hit / w_all, 1),
                    matched_role_skills=int(grp.skill_id.isin(mentioned_ids).sum()),
                ))
    closest_roles = (
        pd.DataFrame(role_rows).sort_values(["posting_match_pct", "matched_role_skills"], ascending=False).head(5).reset_index(drop=True)
        if role_rows else pd.DataFrame(columns=["role_id", "role_name", "posting_match_pct", "matched_role_skills"])
    )

    # Gap-closing courses (uncompleted courses teaching missing/partial skills)
    gap_courses = suggest_courses(missing_ids, course_skill_map, courses, completed=completed, top_n=6)

    # Gap-closing FYP ideas (ideas that build the most missing/partial skills)
    need_names = set(missing + partial)
    idea_rows = []
    if need_names and fyp_ideas is not None and not fyp_ideas.empty:
        for r in fyp_ideas.itertuples():
            isk = split_list(r.technical_skills)
            covers = [s for s in isk if s in need_names]
            if covers:
                idea_rows.append(dict(
                    idea_id=r.idea_id,
                    title=r.title,
                    domain=r.domain,
                    missing_skills_built=len(covers),
                    skills_covered=", ".join(covers),
                ))
    gap_ideas = (
        pd.DataFrame(idea_rows).sort_values(["missing_skills_built", "idea_id"], ascending=[False, True]).head(5).reset_index(drop=True)
        if idea_rows else pd.DataFrame(columns=["idea_id", "title", "domain", "missing_skills_built", "skills_covered"])
    )

    return dict(
        extracted=extracted,
        overlap_pct=overlap_pct,
        table=table,
        have=have,
        partial=partial,
        missing=missing,
        closest_roles=closest_roles,
        gap_courses=gap_courses,
        gap_ideas=gap_ideas,
        message="",
    )


def posting_skill_frequency(applications_df: pd.DataFrame, skills_df: pd.DataFrame) -> pd.DataFrame:
    """Count skill demand across the student's own saved job postings."""
    cols = ["skill_name", "postings_mentioning", "share_pct"]
    if applications_df is None or applications_df.empty:
        return pd.DataFrame(columns=cols)
    counts = Counter()
    n_with_skills = 0
    for r in applications_df.itertuples():
        names = split_list(getattr(r, "extracted_skills", ""))
        if not names and getattr(r, "posting_text", ""):
            names = [s for _, s in extract_posting_skills(r.posting_text, skills_df)]
        if names:
            n_with_skills += 1
            for name in set(names):
                counts[name] += 1
    if n_with_skills == 0:
        return pd.DataFrame(columns=cols)
    rows = [
        dict(skill_name=k, postings_mentioning=v, share_pct=round(100.0 * v / n_with_skills, 1))
        for k, v in counts.items()
    ]
    return pd.DataFrame(rows).sort_values(["postings_mentioning", "skill_name"], ascending=[False, True]).reset_index(drop=True)


def generate_cv_sections(
    profile: dict,
    student_levels: dict,
    skills_df: pd.DataFrame,
    custom_skills: pd.DataFrame = None,
    projects_df: pd.DataFrame = None,
    progress_pct: float = None,
    saved_ideas: pd.DataFrame = None,
) -> dict:
    """Generate clean, copy-ready CV sections from the student's profile (with editable placeholders)."""
    prog_full = {
        "EE": "BE Electrical Engineering (MCS, NUST)",
        "SE": "BE Software Engineering (MCS, NUST)",
        "IS": "BE Information Security (MCS, NUST)",
        "CS": "BS Computer / Software Engineering",
    }.get(profile.get("program", "EE"), profile.get("program", "Engineering"))
    sem = profile.get("semester", "")
    prog_note = f" ({progress_pct:.1f}% credits completed)" if progress_pct is not None else ""

    header = (
        "## [Your Full Name]\n"
        "[your.email@mcs.nust.edu.pk] | [LinkedIn URL] | [GitHub URL] | Rawalpindi / Islamabad, Pakistan\n\n"
        f"**Target Role:** {profile.get('career_preference') or '[Target Role]'}  \n"
        f"**Interests:** {profile.get('interests') or '[Key technical interests]'}"
    )

    education = (
        "## Education\n"
        f"**Military College of Signals (MCS), NUST** — *{prog_full}*  \n"
        f"Semester {sem}{prog_note} | Expected Graduation: [Month Year] | CGPA: [X.XX / 4.00]"
    )

    # Skills grouped by category (including additional custom skills)
    by_cat = {}
    if skills_df is not None and not skills_df.empty:
        smap = skills_df.set_index("skill_id").to_dict("index")
        for sid, sc in sorted(student_levels.items(), key=lambda x: -float(x[1])):
            if sid in smap and float(sc) > 0:
                cat = smap[sid]["category"]
                by_cat.setdefault(cat, []).append(f"{smap[sid]['skill_name']} ({level_name(sc)})")
    if custom_skills is not None and not custom_skills.empty:
        for r in custom_skills.itertuples():
            by_cat.setdefault(r.category, []).append(f"{r.skill_text} ({level_name(r.level)})")

    if by_cat:
        sk_lines = ["## Technical Skills"] + [f"- **{cat}:** {', '.join(items)}" for cat, items in by_cat.items()]
        skills_md = "\n".join(sk_lines)
    else:
        skills_md = "## Technical Skills\n- [Add your rated skills on My Profile to populate this section]"

    # Projects & certificates
    proj_lines = ["## Projects & Certificates"]
    if projects_df is not None and not projects_df.empty:
        for r in projects_df.itertuples():
            tech = f" *(Tech: {r.technologies})*" if str(r.technologies).strip() else ""
            link = f" — {r.url}" if str(r.url).strip() else ""
            proj_lines.append(f"- **{r.title}**{tech}{link}")
            if str(r.description).strip():
                proj_lines.append(f"  - {r.description}")
    else:
        proj_lines.append("- **[Project Title]** *(Tech: [Tools])* — [1–2 bullets on what you built and the measurable result]")
    if saved_ideas is not None and not saved_ideas.empty:
        fyp_title = saved_ideas.iloc[0]["item_label"]
        proj_lines.append(f"- **Planned / Shortlisted FYP:** {fyp_title} — [Add problem, methodology, and deliverables once approved]")
    projects_md = "\n".join(proj_lines)

    full_cv = "\n\n".join([header, education, skills_md, projects_md])
    return dict(header=header, education=education, skills=skills_md, projects=projects_md, full_markdown=full_cv)
