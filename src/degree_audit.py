"""Level-1 degree audit: deterministic rules + prerequisite graph (NetworkX).

No machine learning here on purpose: degree policy is exact, so rules are safer than predictions.
"""
from dataclasses import dataclass, field

import networkx as nx
import pandas as pd

PASSED, FAILED, IN_PROGRESS, WITHDRAWN = "passed", "failed", "in_progress", "withdrawn"


def build_prerequisite_graph(courses: pd.DataFrame, prereqs: pd.DataFrame) -> nx.DiGraph:
    """Directed graph with an edge prerequisite -> course. Raises ValueError on cycles."""
    g = nx.DiGraph()
    for r in courses.itertuples():
        g.add_node(r.course_code, title=r.course_title, credits=float(r.credits), type=r.type,
                   semester=int(r.semester_offered))
    for r in prereqs.itertuples():
        g.add_edge(r.prerequisite_code, r.course_code)
    if not nx.is_directed_acyclic_graph(g):
        cycle = nx.find_cycle(g)
        raise ValueError(f"Prerequisite cycle found: {cycle}")
    return g


@dataclass
class AuditResult:
    program: str
    completed: list = field(default_factory=list)          # course codes (latest attempt passed)
    failed_current: list = field(default_factory=list)     # latest attempt failed
    repeated: list = field(default_factory=list)           # more than one attempt
    in_progress: list = field(default_factory=list)
    withdrawn: list = field(default_factory=list)
    grade_missing: list = field(default_factory=list)
    invalid_codes: list = field(default_factory=list)
    completed_credits: float = 0.0
    core_credits_done: float = 0.0
    elective_credits_done: float = 0.0
    required_credits: float = 0.0
    core_required: float = 0.0
    elective_required: float = 0.0
    progress_pct: float = 0.0
    remaining_core: list = field(default_factory=list)
    eligible: list = field(default_factory=list)
    blocked: dict = field(default_factory=dict)            # course -> list of missing prerequisites
    bottlenecks: list = field(default_factory=list)        # (course, number of courses it unlocks)
    messages: list = field(default_factory=list)

    @property
    def remaining_credits(self):
        return max(self.required_credits - self.completed_credits, 0.0)

    @property
    def elective_credits_remaining(self):
        return max(self.elective_required - self.elective_credits_done, 0.0)


def run_audit(records: pd.DataFrame, courses: pd.DataFrame, prereqs: pd.DataFrame,
              requirements: pd.Series, program: str) -> AuditResult:
    """records: one student's rows from demo_students.csv (may be empty).
    courses / prereqs: already filtered to the student's program.
    requirements: the degree_requirements row for the program."""
    res = AuditResult(program=program)
    g = build_prerequisite_graph(courses, prereqs)
    info = courses.set_index("course_code")
    res.core_required = float(requirements["core_credits_required"])
    res.elective_required = float(requirements["elective_credits_required"])
    res.required_credits = float(requirements["total_credits_required"])

    if records is None or records.empty:
        res.messages.append("No academic records found: progress is 0%. First-semester courses are shown as eligible.")
        records = pd.DataFrame(columns=["course_code", "status", "grade", "attempt"])

    # 1) invalid codes
    valid = set(courses.course_code)
    bad = records[~records.course_code.isin(valid)]
    res.invalid_codes = sorted(set(bad.course_code))
    if res.invalid_codes:
        res.messages.append(f"Invalid course code(s) ignored: {', '.join(res.invalid_codes)} (not in the {program} catalog).")
    records = records[records.course_code.isin(valid)].copy()
    records["attempt"] = pd.to_numeric(records["attempt"], errors="coerce").fillna(1)

    # 2) latest attempt decides the status
    for code, grp in records.groupby("course_code"):
        latest = grp.sort_values("attempt").iloc[-1]
        if len(grp) > 1:
            res.repeated.append(code)
        status = latest["status"]
        if status == PASSED:
            res.completed.append(code)
            if str(latest.get("grade", "")).strip() == "":
                res.grade_missing.append(code)
        elif status == FAILED:
            res.failed_current.append(code)
        elif status == IN_PROGRESS:
            res.in_progress.append(code)
        elif status == WITHDRAWN:
            res.withdrawn.append(code)
    if res.grade_missing:
        res.messages.append(f"Grade missing for {', '.join(res.grade_missing)}: counted as passed from its status "
                            "but flagged for verification.")

    done = set(res.completed)
    # 3) credits and progress
    for code in done:
        cr = float(info.loc[code, "credits"])
        if info.loc[code, "type"] == "core":
            res.core_credits_done += cr
        else:
            res.elective_credits_done += cr
    # electives beyond the requirement do not count toward the degree total
    counted_electives = min(res.elective_credits_done, res.elective_required)
    res.completed_credits = res.core_credits_done + counted_electives
    res.progress_pct = round(min(res.completed_credits / res.required_credits * 100, 100.0), 1) if res.required_credits else 0.0
    res.remaining_core = sorted(c for c in courses[courses.type == "core"].course_code if c not in done)

    # 4) eligibility
    for code in courses.course_code:
        if code in done or code in res.in_progress:
            continue
        missing = sorted(p for p in g.predecessors(code) if p not in done)
        if missing:
            res.blocked[code] = missing
        else:
            res.eligible.append(code)
    if res.elective_credits_remaining == 0:  # elective requirement met -> hide remaining electives from 'eligible'
        res.eligible = [c for c in res.eligible if info.loc[c, "type"] == "core"]

    # 5) bottlenecks: incomplete courses that (directly or indirectly) unlock the most other incomplete courses
    incomplete = [c for c in courses.course_code if c not in done]
    scores = []
    for code in incomplete:
        n = len([d for d in nx.descendants(g, code) if d not in done])
        if n > 0:
            scores.append((code, n))
    res.bottlenecks = sorted(scores, key=lambda x: (-x[1], x[0]))[:5]
    if res.progress_pct >= 100 and not res.remaining_core:
        res.messages.append("All degree requirements in this catalog are completed (100%).")
    return res


def eligible_table(res: AuditResult, courses: pd.DataFrame) -> pd.DataFrame:
    c = courses.set_index("course_code")
    rows = [dict(course_code=x, title=c.loc[x, "course_title"], credits=c.loc[x, "credits"],
                 type=c.loc[x, "type"], semester=c.loc[x, "semester_offered"]) for x in res.eligible]
    return pd.DataFrame(rows).sort_values(["semester", "course_code"]) if rows else pd.DataFrame()


def blocked_table(res: AuditResult, courses: pd.DataFrame) -> pd.DataFrame:
    c = courses.set_index("course_code")
    rows = [dict(course_code=x, title=c.loc[x, "course_title"], semester=c.loc[x, "semester_offered"],
                 blocked_because=", ".join(f"{p} ({c.loc[p, 'course_title']}) not completed" for p in miss))
            for x, miss in res.blocked.items()]
    return pd.DataFrame(rows).sort_values(["semester", "course_code"]) if rows else pd.DataFrame()
