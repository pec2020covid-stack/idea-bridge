"""Shared paths, disclaimers and safe CSV loading for Idea Bridge.

Every other module loads catalogs through `load_csv`, so a missing, empty or
badly-formatted file produces ONE clear error message instead of a crash.
"""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
MODELS_DIR = ROOT / "models"
EMBED_CACHE_DIR = MODELS_DIR / "embeddings_cache"
PAPER_CACHE_FILE = DATA_DIR / "paper_cache" / "cached_papers.json"
DB_PATH = ROOT / "pathfinder.db"

# Columns each catalog MUST have. Extra columns are allowed.
REQUIRED_COLUMNS = {
    "skills": ["skill_id", "skill_name", "category", "description"],
    "career_roles": ["role_id", "program", "role_name", "description", "suggested_projects", "source"],
    "role_skill_weights": ["role_id", "skill_id", "importance"],
    "courses": ["program", "course_code", "course_title", "credits", "type", "semester_offered"],
    "prerequisites": ["program", "course_code", "prerequisite_code"],
    "degree_requirements": ["program", "core_credits_required", "elective_credits_required", "total_credits_required"],
    "course_skill_map": ["program", "course_code", "skill_id", "strength"],
    "fyp_ideas": ["idea_id", "program", "title", "domain", "problem_statement", "description",
                  "technical_skills", "tools", "datasets", "paper_keywords", "difficulty",
                  "software_hardware", "ethics_privacy", "source", "last_reviewed"],
    "faculty_profiles": ["faculty_id", "program", "faculty_name", "research_areas", "keywords"],
    "datasets": ["dataset_id", "name", "source", "url", "license", "limitations", "data_class"],
    "demo_users": ["user_id", "username", "role", "anon_student_id"],
    "demo_profiles": ["anon_student_id", "program", "batch", "current_semester"],
    "demo_student_skills": ["anon_student_id", "skill_id", "level"],
    "demo_students": ["anon_student_id", "program", "course_code", "status", "grade", "attempt"],
    "eval_queries": ["query_id", "query_text", "program"],
    "job_market_skills": ["role_id", "skill_name", "frequency_pct", "country", "dataset_name", "dataset_date", "source_url"],
    "salary_ranges": ["role_id", "salary_min", "salary_max", "currency", "country", "dataset_name", "dataset_date", "source_url"],
    "market_domains": ["category", "global_demand_score", "global_trend", "pakistan_demand_score", "pakistan_trend",
                       "pakistan_companies", "global_companies", "sources", "source_url", "last_updated"],
    "market_live_skills": ["skill_id", "skill_name", "mention_count", "total_postings", "mention_pct",
                           "source_api", "source_url", "region", "fetched_at"],
}

# Files that are allowed to be empty (the app hides the related panel instead).
ALLOW_EMPTY = {"job_market_skills", "salary_ranges", "demo_students", "market_live_skills"}

DISCLAIMERS = {
    "career": ("Career alignment is based on selected skills, course mappings and historical/public job-market "
               "information. It is not a prediction of employment, employer selection or salary. Actual outcomes "
               "depend on employer, location, timing, experience, interview performance and other factors."),
    "academic": ("Academic information and any risk estimate are for guidance only. They do not replace official "
                 "academic advising, instructor decisions or departmental policy."),
    "faculty": ("Match percentage represents similarity between the student's selected FYP topic and publicly "
                "available or faculty-approved research interests. It does not represent faculty availability, "
                "workload, approval, quality ranking or supervisor allocation. Final supervision must be discussed "
                "with the faculty member and approved by the department."),
    "papers": "Verify the original paper and dataset license before relying on any claim or using the data.",
    "fyp": ("Similarity is a text-matching score, not a probability and not project approval. Novelty is not "
            "claimed; confirm it through a literature review and supervisor discussion."),
    "hardware": ("Hardware and electrical safety note: Prototype hardware ideas are for supervised academic work. "
                 "Follow laboratory safety rules and your supervisor's instructions. Idea Bridge does not provide "
                 "safety certification or design approval."),
    "synthetic": ("Course catalogs for EE, SE, and IS are compiled from public NUST MCS program listings "
                  "(mcs.nust.edu.pk — verify batch-specific electives/prerequisites with your MCS handbook). "
                  "Demo student transcripts are synthetic (no real student records). The 320-project FYP archive "
                  "and 60 matched MCS faculty profiles come from public/archived MCS records."),
    "market": ("Market standard scores are curated demand indices grounded in public global reports "
               "(WEF Future of Jobs 2025, Stack Overflow Developer Survey 2025, GitHub Octoverse 2025) and "
               "Pakistan industry benchmarks (P@SHA/PSEB), optionally paired with live public job-API snapshots. "
               "They indicate relative market demand, NOT a prediction of hiring, placement, or salary."),
    "job_hunt": ("Every percentage on Job Hunt is a skill overlap with the pasted posting — NOT a chance "
                 "of getting the job, interview, or salary offer. Saved-posting demand reflects only your "
                 "own saved sample."),
}


class DataError(Exception):
    """Raised when a catalog file is missing, empty or malformed."""


def load_csv(name: str, data_dir: Path = DATA_DIR) -> pd.DataFrame:
    """Load data/<name>.csv, check required columns and clean text cells.

    Raises DataError with a human-readable message on any problem.
    """
    path = Path(data_dir) / f"{name}.csv"
    if not path.exists():
        raise DataError(f"Missing file: {path.name}. Put it inside the data/ folder.")
    try:
        df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    except pd.errors.EmptyDataError:
        raise DataError(f"{path.name} is completely empty (no header row).")
    except UnicodeDecodeError:
        raise DataError(f"{path.name} is not UTF-8. In Excel use 'Save As > CSV UTF-8'.")

    df.columns = [c.strip() for c in df.columns]
    missing = [c for c in REQUIRED_COLUMNS.get(name, []) if c not in df.columns]
    if missing:
        raise DataError(f"{path.name} is missing column(s): {', '.join(missing)}")
    if df.empty and name not in ALLOW_EMPTY:
        raise DataError(f"{path.name} has a header but no rows.")

    for c in df.columns:
        df[c] = df[c].astype(str).str.strip()

    # convert known numeric columns
    for col in ("credits", "semester_offered", "importance", "strength", "level", "attempt",
                "core_credits_required", "elective_credits_required", "total_credits_required",
                "current_semester", "frequency_pct", "salary_min", "salary_max",
                "global_demand_score", "pakistan_demand_score", "mention_count", "total_postings", "mention_pct"):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col].replace("", None), errors="coerce")
    return df


def split_list(value) -> list:
    """'a; b;c' -> ['a', 'b', 'c'] (empty strings removed)."""
    if value is None:
        return []
    return [x.strip() for x in str(value).split(";") if x.strip()]


PROGRAMS = ("EE", "SE", "IS", "CS")
PROGRAM_LABELS = {
    "EE": "EE — BE Electrical Engineering (MCS)",
    "SE": "SE — BE Software Engineering (MCS)",
    "IS": "IS — BE Information Security (MCS)",
    "CS": "CS — General Computing (Demo Extension)",
}


def filter_by_program(df: pd.DataFrame, program: str, shared=("All", "Interdisciplinary")) -> pd.DataFrame:
    """Keep rows for the selected program plus shared rows (All / Interdisciplinary).

    When `shared` is non-empty (e.g. career_roles, fyp_ideas, faculty_profiles), MCS `SE` and `IS`
    also match computing rows labelled `CS`. When `shared=()` (courses, prerequisites, course_skill_map),
    only exact program matches are returned.
    """
    if "program" not in df.columns or not program:
        return df
    allowed = [program, *shared]
    if shared and program in ("SE", "IS"):
        allowed.append("CS")
    return df[df["program"].isin(allowed)].reset_index(drop=True)


def validate_catalogs(data_dir: Path = DATA_DIR) -> list:
    """Return a list of human-readable problems found across all catalogs (empty list = OK)."""
    problems = []
    frames = {}
    for name in REQUIRED_COLUMNS:
        try:
            frames[name] = load_csv(name, data_dir)
        except DataError as e:
            problems.append(str(e))
    if problems:
        return problems

    def dup(name, cols):
        d = frames[name][frames[name].duplicated(cols, keep=False)]
        if not d.empty:
            problems.append(f"{name}.csv has duplicate {cols}: {d[cols].drop_duplicates().values.tolist()[:5]}")

    dup("skills", ["skill_id"]); dup("career_roles", ["role_id"]); dup("fyp_ideas", ["idea_id"])
    dup("faculty_profiles", ["faculty_id"]); dup("datasets", ["dataset_id"])
    dup("courses", ["program", "course_code"]); dup("role_skill_weights", ["role_id", "skill_id"])
    dup("market_domains", ["category"])

    skill_ids = set(frames["skills"].skill_id)
    skill_names = set(frames["skills"].skill_name)
    for name in ("role_skill_weights", "course_skill_map", "demo_student_skills"):
        bad = set(frames[name].skill_id) - skill_ids
        if bad:
            problems.append(f"{name}.csv references unknown skill_id(s): {sorted(bad)}")
    bad_roles = set(frames["role_skill_weights"].role_id) - set(frames["career_roles"].role_id)
    if bad_roles:
        problems.append(f"role_skill_weights.csv references unknown role_id(s): {sorted(bad_roles)}")
    w = frames["role_skill_weights"].importance
    if w.isna().any() or (w < 0).any() or (w > 1).any():
        problems.append("role_skill_weights.csv: importance must be a number between 0 and 1")

    for prog, grp in frames["courses"].groupby("program"):
        codes = set(grp.course_code)
        pre = frames["prerequisites"][frames["prerequisites"].program == prog]
        bad = (set(pre.course_code) | set(pre.prerequisite_code)) - codes
        if bad:
            problems.append(f"prerequisites.csv ({prog}) uses course codes not in courses.csv: {sorted(bad)}")
        if grp.credits.isna().any():
            problems.append(f"courses.csv ({prog}) has missing/non-numeric credits")
        if not set(grp.type) <= {"core", "elective"}:
            problems.append(f"courses.csv ({prog}) type must be 'core' or 'elective'")

    ds_ids = set(frames["datasets"].dataset_id)
    for _, r in frames["fyp_ideas"].iterrows():
        bad = set(split_list(r.datasets)) - ds_ids
        if bad:
            problems.append(f"fyp_ideas.csv {r.idea_id} references unknown dataset(s): {sorted(bad)}")
        bad = set(split_list(r.technical_skills)) - skill_names
        if bad:
            problems.append(f"fyp_ideas.csv {r.idea_id} lists skills not in skills.csv: {sorted(bad)}")
    valid_status = {"passed", "failed", "in_progress", "withdrawn"}
    bad = set(frames["demo_students"].status) - valid_status
    if bad:
        problems.append(f"demo_students.csv has invalid status values: {sorted(bad)}")
    skill_cats = set(frames["skills"].category)
    bad_cats = set(frames["market_domains"].category) - skill_cats
    if bad_cats:
        problems.append(f"market_domains.csv references unknown skill categories: {sorted(bad_cats)}")
    for col in ("global_demand_score", "pakistan_demand_score"):
        s = frames["market_domains"][col]
        if s.isna().any() or (s < 0).any() or (s > 100).any():
            problems.append(f"market_domains.csv: {col} must be a number between 0 and 100")
    return problems
