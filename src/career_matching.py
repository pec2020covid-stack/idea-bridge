"""Transparent career-role alignment (rule-based weighted formula, not a prediction).

Role Alignment = sum(importance x student_score) / sum(importance) x 100
"""
import pandas as pd

from src.data_loader import split_list

# Five self-rating levels from the proposal (Section 22)
LEVELS = {
    "Not practiced": 0.0,
    "Beginner": 0.25,
    "Comfortable": 0.60,
    "Strong": 0.85,
    "Project/certificate evidence": 1.00,
}
LEVEL_NAMES = {v: k for k, v in LEVELS.items()}

# Documented thresholds (change here, and mention the values in the report)
IMPORTANT_SKILL_THRESHOLD = 0.6   # a skill with importance >= 0.6 is "important" for the role
MATCHED_LEVEL_THRESHOLD = 0.6     # student score >= 0.6 (Comfortable or better) counts as matched


def level_name(score: float) -> str:
    return LEVEL_NAMES.get(round(float(score), 2), f"{score:.2f}")


def compute_alignment(role_weights: pd.DataFrame, student_levels: dict) -> dict:
    """role_weights: rows of role_skill_weights.csv for ONE role (skill_id, skill_name, importance).
    student_levels: {skill_id: score in [0,1]} (missing skill = 0).

    Returns score, the numerator/denominator (for showing the formula), a per-skill table,
    matched skills and missing skills.
    """
    if role_weights is None or role_weights.empty:
        return dict(score=0.0, numerator=0.0, denominator=0.0, table=pd.DataFrame(), matched=[], missing=[],
                    message="This role has no skill weights in role_skill_weights.csv.")
    t = role_weights[["skill_id", "skill_name", "importance"]].copy()
    t["importance"] = t["importance"].astype(float)
    t["student_score"] = t["skill_id"].map(lambda s: float(student_levels.get(s, 0.0)))
    t["student_level"] = t["student_score"].map(level_name)
    t["contribution"] = (t["importance"] * t["student_score"]).round(3)
    num, den = float(t["contribution"].sum()), float(t["importance"].sum())
    score = round(num / den * 100, 1) if den > 0 else 0.0

    t["status"] = "Partial"
    t.loc[t.student_score >= MATCHED_LEVEL_THRESHOLD, "status"] = "Matched"
    missing_mask = (t.importance >= IMPORTANT_SKILL_THRESHOLD) & (t.student_score < MATCHED_LEVEL_THRESHOLD)
    t.loc[missing_mask, "status"] = "Missing (important)"
    t = t.sort_values(["importance", "student_score"], ascending=[False, True]).reset_index(drop=True)

    msg = "" if student_levels else "No skills selected yet: alignment is 0%. Add skills on the My Profile page."
    return dict(score=score, numerator=round(num, 3), denominator=round(den, 3), table=t,
                matched=t[t.status == "Matched"].skill_name.tolist(),
                missing=t[t.status == "Missing (important)"].skill_name.tolist(),
                missing_ids=t[t.status == "Missing (important)"].skill_id.tolist(), message=msg)


def suggest_courses(missing_skill_ids: list, course_skill_map: pd.DataFrame, courses: pd.DataFrame,
                    completed: set = frozenset(), top_n: int = 6) -> pd.DataFrame:
    """Courses (not yet completed) that teach the missing skills, ranked by total strength."""
    if not missing_skill_ids:
        return pd.DataFrame()
    m = course_skill_map[course_skill_map.skill_id.isin(missing_skill_ids) & ~course_skill_map.course_code.isin(completed)]
    if m.empty:
        return pd.DataFrame()
    agg = (m.groupby("course_code")
             .agg(covers=("skill_name", lambda s: ", ".join(sorted(set(s)))), total_strength=("strength", "sum"))
             .reset_index())
    agg = agg.merge(courses[["course_code", "course_title", "type", "semester_offered"]], on="course_code", how="left")
    return agg.sort_values("total_strength", ascending=False).head(top_n).reset_index(drop=True)


def job_market_panel(role_id: str, job_market: pd.DataFrame, salaries: pd.DataFrame) -> dict:
    """Only returns data that has a named source, date and country. Otherwise explains why it is hidden."""
    out = {"skills": None, "salary": None,
           "skills_msg": "No historical job-posting data loaded for this role (job_market_skills.csv is empty). "
                         "Panel hidden instead of showing invented numbers.",
           "salary_msg": "Salary information is unavailable or insufficiently reliable for this dataset."}
    if job_market is not None and not job_market.empty:
        j = job_market[(job_market.role_id == role_id) & (job_market.dataset_name != "") &
                       (job_market.dataset_date != "") & (job_market.country != "")]
        if not j.empty:
            out["skills"] = j.sort_values("frequency_pct", ascending=False)
    if salaries is not None and not salaries.empty:
        s = salaries[(salaries.role_id == role_id) & (salaries.currency != "") & (salaries.country != "") &
                     (salaries.dataset_date != "") & (salaries.source_url != "")]
        if not s.empty:
            out["salary"] = s
    return out


# ---------------- Skill Roadmap (FR17, Proposal Section 13.3) ----------------
EVIDENCE_BY_CATEGORY = {
    "Programming": "GitHub repository with clean code, README, and automated unit tests",
    "Data and Databases": "Reproducible analysis notebook + SQL schema/queries on a public dataset",
    "Machine Learning and AI": "Trained model notebook with CV/test metrics, error analysis, and a model card",
    "Natural Language Processing": "Text/LLM pipeline demo with evaluation metrics on a held-out benchmark",
    "Computer Vision": "Annotated sample results, precision/recall metrics, and inference demo video",
    "Cybersecurity": "Home-lab write-up (e.g. packet capture, IDS rules, or CTF/vulnerability report)",
    "Networks and Communications": "Network topology simulation / SDR capture screenshots with link-budget metrics",
    "Software Engineering and Cloud": "Deployed web/API app with Docker/CI workflow and architecture diagram",
    "Embedded Systems and IoT": "Working hardware prototype demo video, wiring schematic, and firmware repo",
    "Electronics, VLSI and Hardware": "Simulation waveforms / testbench report or verified PCB schematic & layout",
    "Power and Energy": "Simulink/pandapower simulation study or measured converter/PV efficiency report",
    "Control and Robotics": "Step-response/stability plots or ROS simulation / robot tracking demo video",
    "Signal Processing": "Filter/spectrum comparison plots with SNR or accuracy metrics on real signals",
    "Soft Skills": "Technical report, presentation slide deck, or documented team milestone log",
}

NEXT_LEVEL = {
    "Not practiced": "Beginner",
    "Beginner": "Comfortable",
    "Comfortable": "Strong",
    "Strong": "Project/certificate evidence",
    "Project/certificate evidence": "Project/certificate evidence",
}


def build_skill_roadmap(
    role_ids: list,
    role_weights: pd.DataFrame,
    student_levels: dict,
    skills_df: pd.DataFrame,
    course_skill_map: pd.DataFrame,
    courses: pd.DataFrame,
    fyp_ideas: pd.DataFrame,
    completed: set = frozenset(),
    hide_at_or_above: float = 0.85,
) -> dict:
    """Rank skills to learn across 1..3 target roles using Priority(skill) = sum(importance * (1 - score)).

    Skills already at Strong (>= 0.85) are hidden. Top 4 rows form a concrete 4-week focus plan.
    """
    role_ids = list(dict.fromkeys(r for r in (role_ids or []) if r))[:3]
    if not role_ids or role_weights is None or role_weights.empty:
        return dict(roadmap=pd.DataFrame(), four_week_plan=pd.DataFrame(),
                    message="Select 1 to 3 target roles to generate your skill roadmap.")

    w = role_weights[role_weights.role_id.isin(role_ids)].copy()
    if w.empty:
        return dict(roadmap=pd.DataFrame(), four_week_plan=pd.DataFrame(),
                    message="No skill weights found for the selected role(s).")

    w["importance"] = w["importance"].astype(float)
    w["student_score"] = w["skill_id"].map(lambda s: float(student_levels.get(s, 0.0)))
    w["gap"] = 1.0 - w["student_score"]
    w["priority_part"] = w["importance"] * w["gap"]

    # Hide skills already at Strong (0.85) or higher
    agg = (
        w.groupby(["skill_id", "skill_name"], as_index=False)
        .agg(priority=("priority_part", "sum"), roles_needing=("role_id", "nunique"),
             student_score=("student_score", "first"))
    )
    agg = agg[agg.student_score < hide_at_or_above].copy()
    if agg.empty:
        return dict(roadmap=pd.DataFrame(), four_week_plan=pd.DataFrame(),
                    message="You are already rated Strong or higher on every required skill for the selected role(s).")

    sk_cat = dict(zip(skills_df.skill_id, skills_df.category)) if skills_df is not None else {}

    # Best uncompleted course per skill
    best_course = {}
    if course_skill_map is not None and not course_skill_map.empty and courses is not None and not courses.empty:
        cm = course_skill_map[~course_skill_map.course_code.isin(completed)].merge(
            courses[["course_code", "course_title"]].drop_duplicates("course_code"),
            on="course_code", how="inner",
        )
        cm = cm.sort_values("strength", ascending=False)
        for r in cm.itertuples():
            if r.skill_id not in best_course:
                best_course[r.skill_id] = f"{r.course_code} ({r.course_title})"

    # Matching FYP ideas per skill name (up to 3 titles)
    ideas_by_skill = {}
    if fyp_ideas is not None and not fyp_ideas.empty:
        for r in fyp_ideas.itertuples():
            for sk in split_list(r.technical_skills):
                lst = ideas_by_skill.setdefault(sk, [])
                if len(lst) < 3:
                    lst.append(f"{r.idea_id}: {r.title}")

    rows = []
    for r in agg.sort_values(["priority", "roles_needing", "skill_name"], ascending=[False, False, True]).itertuples():
        cur = level_name(r.student_score)
        cat = sk_cat.get(r.skill_id, "")
        rows.append(
            dict(
                skill_id=r.skill_id,
                skill_name=r.skill_name,
                category=cat,
                priority=round(float(r.priority), 3),
                roles_needing=int(r.roles_needing),
                current_level=cur,
                next_target=NEXT_LEVEL.get(cur, "Strong"),
                best_course=best_course.get(r.skill_id, "Self-study / lab project"),
                fyp_ideas="; ".join(ideas_by_skill.get(r.skill_name, [])) or "-",
                evidence_to_show=EVIDENCE_BY_CATEGORY.get(cat, "Documented project or portfolio artifact"),
            )
        )

    roadmap = pd.DataFrame(rows)
    plan = roadmap.head(4).copy()
    plan.insert(0, "week", [f"Week {i}" for i in range(1, len(plan) + 1)])
    return dict(roadmap=roadmap, four_week_plan=plan, message="")
