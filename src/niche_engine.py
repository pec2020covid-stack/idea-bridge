"""Niche engine: which skill areas ("niches") is a student strongest in, judged from their course record.

For every niche (= skill category in skills.csv):
    earned   = sum over PASSED courses of  credits x grade_weight x strength
    possible = sum over ALL courses of the program of  credits x strength
    score %  = earned / possible x 100
strength comes from course_skill_map.csv (how strongly a course teaches a skill of that niche; if a course
teaches several skills of one niche, the strongest one is used). grade_weight = grade points / 4.0.
Failed, withdrawn and in-progress courses earn nothing. Grades are NOT proof of practical skill, so the
result is a hint that is combined with the student's own skills, never a verdict.
"""
import pandas as pd

GRADE_POINTS = {"A+": 4.0, "A": 4.0, "A-": 3.67, "B+": 3.33, "B": 3.0, "B-": 2.67,
                "C+": 2.33, "C": 2.0, "C-": 1.67, "D+": 1.33, "D": 1.0, "F": 0.0}
DEFAULT_GRADE_POINTS = 3.0   # status 'passed' but grade missing: assume a middle grade (flagged on screen)


def grade_weight(grade) -> tuple:
    """Return (weight 0-1, was_grade_missing)."""
    g = str(grade).strip().upper() if grade is not None and str(grade) != "nan" else ""
    if g in GRADE_POINTS:
        return GRADE_POINTS[g] / 4.0, False
    return DEFAULT_GRADE_POINTS / 4.0, True


def course_niche_strength(course_skill_map: pd.DataFrame, skills: pd.DataFrame, program: str) -> pd.DataFrame:
    """One row per (course_code, niche) with the strongest skill strength of that niche in that course."""
    m = course_skill_map[course_skill_map.program == program].merge(
        skills[["skill_id", "category"]], on="skill_id", how="inner")
    return (m.groupby(["course_code", "category"], as_index=False).strength.max()
            .rename(columns={"category": "niche"}))


NON_NICHE = ("Soft Skills",)   # useful for everyone, but not a project niche


def compute_niches(records: pd.DataFrame, courses: pd.DataFrame, course_skill_map: pd.DataFrame,
                   skills: pd.DataFrame, program: str) -> pd.DataFrame:
    """Return one row per niche, best first: niche, score_pct, earned, possible, courses_counted, avg_grade_pts."""
    cn = course_niche_strength(course_skill_map, skills, program)
    cn = cn[~cn.niche.isin(NON_NICHE)]
    credits = courses[courses.program == program].set_index("course_code").credits.to_dict()
    cn = cn[cn.course_code.isin(credits)].copy()
    cn["credits"] = cn.course_code.map(credits)
    cn["possible"] = cn.credits * cn.strength

    passed = pd.DataFrame(columns=["course_code", "weight"])
    if records is not None and not records.empty:
        r = records[records.status == "passed"].copy()
        # latest attempt decides (a repeated course that was finally passed counts with its last grade)
        r = r.sort_values("attempt").drop_duplicates("course_code", keep="last")
        r["weight"] = [grade_weight(g)[0] for g in r.grade]
        passed = r[["course_code", "weight"]]

    cn = cn.merge(passed, on="course_code", how="left")
    cn["earned"] = cn.possible * cn.weight.fillna(0.0)
    cn["taken"] = cn.weight.notna()
    rows = []
    for niche, g in cn.groupby("niche"):
        possible = g.possible.sum()
        taken = g[g.taken]
        rows.append(dict(niche=niche,
                         score_pct=round(100 * g.earned.sum() / possible, 1) if possible else 0.0,
                         earned=round(g.earned.sum(), 2), possible=round(possible, 2),
                         courses_counted=int(g.taken.sum()),
                         avg_grade_pts=round(4 * taken.weight.mean(), 2) if len(taken) else None))
    out = pd.DataFrame(rows)
    if out.empty:
        return pd.DataFrame(columns=["niche", "score_pct", "earned", "possible", "courses_counted", "avg_grade_pts"])
    return out.sort_values(["score_pct", "courses_counted"], ascending=False).reset_index(drop=True)


def compute_estimated_gpa(records: pd.DataFrame, courses: pd.DataFrame, program: str) -> dict:
    """Credit-weighted GPA estimate from the student's latest graded attempts (passed or failed).

    Ignores in_progress, withdrawn, invalid codes, and missing grades. Always shown as an estimate
    to verify against official NUST CMS transcripts.
    """
    empty = dict(gpa=None, graded_credits=0.0, graded_courses=0, ungraded_passed=0,
                 note="No graded courses entered yet.")
    if records is None or records.empty or courses is None or courses.empty:
        return empty
    credits_map = courses[courses.program == program].set_index("course_code").credits.to_dict()
    valid = records[records.course_code.isin(credits_map)].copy()
    if valid.empty:
        return empty
    valid["attempt_num"] = pd.to_numeric(valid["attempt"], errors="coerce").fillna(1)
    latest = valid.sort_values("attempt_num").drop_duplicates("course_code", keep="last")

    total_pts = 0.0
    total_cr = 0.0
    graded_n = 0
    ungraded_passed = 0
    for r in latest.itertuples():
        st = str(r.status or "").strip().lower()
        if st not in ("passed", "failed"):
            continue
        g = str(r.grade or "").strip().upper()
        if g == "NAN":
            g = ""
        if g in GRADE_POINTS:
            cr = float(credits_map[r.course_code])
            total_pts += cr * GRADE_POINTS[g]
            total_cr += cr
            graded_n += 1
        elif st == "passed":
            ungraded_passed += 1

    if total_cr <= 0:
        return dict(gpa=None, graded_credits=0.0, graded_courses=0, ungraded_passed=ungraded_passed,
                    note="Add letter grades (A+ to F) on your completed courses to estimate CGPA.")
    gpa = round(total_pts / total_cr, 2)
    note = f"Estimated from {graded_n} graded course(s) ({total_cr:.0f} credits). Verify official CGPA on NUST CMS."
    if ungraded_passed:
        note += f" ({ungraded_passed} passed course(s) missing a letter grade were excluded.)"
    return dict(gpa=gpa, graded_credits=round(total_cr, 1), graded_courses=graded_n,
                ungraded_passed=ungraded_passed, note=note)
