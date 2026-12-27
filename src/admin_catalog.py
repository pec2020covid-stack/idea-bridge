"""Admin Catalog & Faculty Verification helpers (validated, atomic CSV updates + SQLite sync).

Admins edit static catalogs (faculty verification, official profile URLs, campus availability,
and FYP ideas) without ever accessing individual student records.
Every save writes atomically and verifies `validate_catalogs()` before finalizing.
"""
import hmac
import os
import re
from datetime import datetime
from pathlib import Path

import pandas as pd

from src.data_loader import DATA_DIR, PAPER_CACHE_FILE, PROGRAMS, load_csv, split_list, validate_catalogs
from src.degree_audit import build_prerequisite_graph
from src.paper_api import load_cache

ADMIN_PASSWORD_ENV = "IDEA_BRIDGE_ADMIN_PASSWORD"
HIDE_DEMO_ADMIN_ENV = "IDEA_BRIDGE_HIDE_DEMO_ADMIN"
HIDE_DEMO_USERS_ENV = "IDEA_BRIDGE_HIDE_DEMO_USERS"
ALLOW_CLOUD_DEMOS_ENV = "IDEA_BRIDGE_ALLOW_CLOUD_DEMOS"


def configured_admin_password(secret_override: str = "") -> str:
    """Return configured admin write password from secret override or IDEA_BRIDGE_ADMIN_PASSWORD env var."""
    return (secret_override or os.environ.get(ADMIN_PASSWORD_ENV, "")).strip()


def hide_demo_admin_enabled(secret_override: str = "") -> bool:
    val = (secret_override or os.environ.get(HIDE_DEMO_ADMIN_ENV, "")).strip().lower()
    return val in ("1", "true", "yes")


def hide_demo_users_enabled(secret_override: str = "") -> bool:
    val = (secret_override or os.environ.get(HIDE_DEMO_USERS_ENV, "")).strip().lower()
    return val in ("1", "true", "yes")


def should_hide_demo_users(
    hide_secret: str = "",
    is_cloud_pg: bool = False,
    allow_cloud_secret: str = "",
) -> bool:
    """Hide student/advisor demo accounts in production cloud DBs or when explicitly configured.

    Admin Sign-In stays accessible separately via IDEA_BRIDGE_ADMIN_PASSWORD so the owner can
    perform daily health checks while real students only see Google & Email sign-in.
    """
    if hide_demo_users_enabled(hide_secret):
        return True
    if is_cloud_pg:
        allow_val = (allow_cloud_secret or os.environ.get(ALLOW_CLOUD_DEMOS_ENV, "")).strip().lower()
        return allow_val not in ("1", "true", "yes")
    return False


def verify_admin_password(entered: str, secret_override: str = "") -> tuple:
    """Constant-time check against IDEA_BRIDGE_ADMIN_PASSWORD. Returns (ok, message)."""
    expected = configured_admin_password(secret_override)
    if not expected:
        return False, "No IDEA_BRIDGE_ADMIN_PASSWORD is set; use local-mode unlock or set the env var."
    if not entered:
        return False, "Enter the admin password."
    if hmac.compare_digest(str(entered), expected):
        return True, "Admin catalog editing unlocked."
    return False, "Invalid admin password."

FACULTY_CONFIDENCE_LEVELS = ("High", "Medium", "Verified (MCS)")
FACULTY_PROGRAMS = ("EE", "SE", "IS", "CS", "All")
IDEA_PROGRAMS = ("EE", "SE", "IS", "CS", "All", "Interdisciplinary")
DIFFICULTIES = ("Beginner", "Intermediate", "Advanced")
SW_HW_OPTIONS = ("Software", "Hardware", "Both")


def _atomic_write_csv(df: pd.DataFrame, path: Path) -> None:
    path = Path(path)
    tmp = path.with_suffix(path.suffix + ".tmp")
    df.to_csv(tmp, index=False, encoding="utf-8")
    os.replace(tmp, path)


def _validate_url(url: str) -> str:
    u = (url or "").strip()
    if u and not re.match(r"^https?://", u, re.I):
        raise ValueError("Official profile URL must start with http:// or https:// (or be left blank).")
    return u


def _sync_sqlite(table_name: str, df: pd.DataFrame, conn) -> None:
    if conn is not None and getattr(conn, "backend", "sqlite") != "postgres":
        df.to_sql(table_name, conn, if_exists="replace", index=False)
        conn.commit()


def update_faculty_record(faculty_id: str, updates: dict, data_dir: Path = DATA_DIR, conn=None) -> dict:
    """Update an existing faculty profile in faculty_profiles.csv with validation & rollback safety."""
    path = Path(data_dir) / "faculty_profiles.csv"
    df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    matches = df.index[df["faculty_id"] == faculty_id].tolist()
    if not matches:
        raise ValueError(f"Faculty ID '{faculty_id}' not found.")
    idx = matches[0]
    original_csv = path.read_text(encoding="utf-8")

    editable = [
        "faculty_name", "designation", "department", "program", "research_areas",
        "keywords", "official_profile_url", "availability", "data_confidence", "source",
    ]
    for col in editable:
        if col in updates and col in df.columns:
            val = str(updates[col] or "").strip()
            if col == "official_profile_url":
                val = _validate_url(val)
            df.at[idx, col] = val

    if not df.at[idx, "faculty_name"] or not df.at[idx, "research_areas"] or not df.at[idx, "keywords"]:
        raise ValueError("Faculty name, research areas, and keywords cannot be empty.")

    if "last_reviewed" in df.columns:
        df.at[idx, "last_reviewed"] = datetime.now().strftime("%Y-%m-%d")

    _atomic_write_csv(df, path)
    problems = validate_catalogs(data_dir)
    if problems:
        path.write_text(original_csv, encoding="utf-8")
        raise ValueError("Update rolled back — catalog validation failed: " + "; ".join(problems))

    _sync_sqlite("faculty_profiles", load_csv("faculty_profiles", data_dir), conn)
    return df.iloc[idx].to_dict()


def add_faculty_record(fields: dict, data_dir: Path = DATA_DIR, conn=None) -> str:
    """Append a new MCS faculty profile to faculty_profiles.csv with auto-assigned F### ID."""
    path = Path(data_dir) / "faculty_profiles.csv"
    df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    original_csv = path.read_text(encoding="utf-8")

    name = (fields.get("faculty_name") or "").strip()
    areas = (fields.get("research_areas") or "").strip()
    keywords = (fields.get("keywords") or "").strip()
    if not name or not areas or not keywords:
        raise ValueError("Faculty name, research areas, and keywords are required.")

    url = _validate_url(fields.get("official_profile_url", ""))
    nums = [int(m.group(1)) for fid in df["faculty_id"] if (m := re.fullmatch(r"F(\d+)", str(fid)))]
    new_id = f"F{(max(nums) + 1) if nums else 1:03d}"

    row = {c: "" for c in df.columns}
    row.update(
        faculty_id=new_id,
        program=(fields.get("program") or "All").strip(),
        faculty_name=name,
        department=(fields.get("department") or "Military College of Signals (MCS)").strip(),
        research_areas=areas,
        keywords=keywords,
        recent_papers=(fields.get("recent_papers") or "").strip(),
        official_profile_url=url,
        availability=(fields.get("availability") or "Not modelled (shown only if officially supplied)").strip(),
        data_class="Public",
        source=(fields.get("source") or "Admin verified MCS faculty profile").strip(),
        last_reviewed=datetime.now().strftime("%Y-%m-%d"),
    )
    if "designation" in row:
        row["designation"] = (fields.get("designation") or "").strip()
    if "data_confidence" in row:
        row["data_confidence"] = (fields.get("data_confidence") or "Verified (MCS)").strip()
    if "supervised_count" in row:
        row["supervised_count"] = "0"

    out_df = pd.concat([df, pd.DataFrame([row])], ignore_index=True)
    _atomic_write_csv(out_df, path)
    problems = validate_catalogs(data_dir)
    if problems:
        path.write_text(original_csv, encoding="utf-8")
        raise ValueError("Add rolled back — catalog validation failed: " + "; ".join(problems))

    _sync_sqlite("faculty_profiles", load_csv("faculty_profiles", data_dir), conn)
    return new_id


def update_fyp_idea(idea_id: str, updates: dict, data_dir: Path = DATA_DIR, conn=None) -> dict:
    """Update an existing FYP idea with strict skill-name validation & rollback safety."""
    path = Path(data_dir) / "fyp_ideas.csv"
    df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    matches = df.index[df["idea_id"] == idea_id].tolist()
    if not matches:
        raise ValueError(f"Idea ID '{idea_id}' not found.")
    idx = matches[0]
    original_csv = path.read_text(encoding="utf-8")

    valid_skills = set(load_csv("skills", data_dir)["skill_name"].tolist())
    if "technical_skills" in updates:
        sk_list = updates["technical_skills"]
        if isinstance(sk_list, str):
            sk_list = split_list(sk_list)
        bad = [s for s in sk_list if s not in valid_skills]
        if bad:
            raise ValueError(f"Unknown catalog skill(s): {', '.join(bad)}")
        if not sk_list:
            raise ValueError("Select at least one technical skill.")
        updates = dict(updates, technical_skills="; ".join(dict.fromkeys(sk_list)))

    editable = [
        "title", "program", "mcs_program", "domain", "problem_statement", "description",
        "technical_skills", "tools", "paper_keywords", "difficulty", "software_hardware",
        "supervisor", "co_supervisor", "ethics_privacy", "source",
    ]
    for col in editable:
        if col in updates and col in df.columns:
            df.at[idx, col] = str(updates[col] or "").strip()

    if not df.at[idx, "title"] or not df.at[idx, "domain"] or not df.at[idx, "problem_statement"]:
        raise ValueError("Title, domain, and problem statement cannot be empty.")

    df.at[idx, "last_reviewed"] = datetime.now().strftime("%Y-%m-%d")
    _atomic_write_csv(df, path)
    problems = validate_catalogs(data_dir)
    if problems:
        path.write_text(original_csv, encoding="utf-8")
        raise ValueError("Update rolled back — catalog validation failed: " + "; ".join(problems))

    _sync_sqlite("fyp_ideas", load_csv("fyp_ideas", data_dir), conn)
    return df.iloc[idx].to_dict()


def add_fyp_idea(fields: dict, data_dir: Path = DATA_DIR, conn=None) -> str:
    """Add a new curated FYP idea to fyp_ideas.csv with validated skills & auto-assigned F## ID."""
    path = Path(data_dir) / "fyp_ideas.csv"
    df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    original_csv = path.read_text(encoding="utf-8")

    title = (fields.get("title") or "").strip()
    domain = (fields.get("domain") or "").strip()
    prob = (fields.get("problem_statement") or "").strip()
    desc = (fields.get("description") or prob).strip()
    if not title or not domain or not prob:
        raise ValueError("Title, domain, and problem statement are required.")

    sk_list = fields.get("technical_skills") or []
    if isinstance(sk_list, str):
        sk_list = split_list(sk_list)
    valid_skills = set(load_csv("skills", data_dir)["skill_name"].tolist())
    bad = [s for s in sk_list if s not in valid_skills]
    if bad:
        raise ValueError(f"Unknown catalog skill(s): {', '.join(bad)}")
    if not sk_list:
        raise ValueError("Select at least one technical skill from the catalog.")

    nums = [int(m.group(1)) for iid in df["idea_id"] if (m := re.fullmatch(r"F(\d+)", str(iid)))]
    new_id = f"F{(max(nums) + 1) if nums else 1:02d}"

    prog = (fields.get("program") or "All").strip()
    row = {c: "" for c in df.columns}
    row.update(
        idea_id=new_id,
        program=prog,
        title=title,
        domain=domain,
        problem_statement=prob,
        description=desc,
        technical_skills="; ".join(dict.fromkeys(sk_list)),
        tools=(fields.get("tools") or "").strip(),
        datasets="",
        paper_keywords=(fields.get("paper_keywords") or title).strip(),
        difficulty=(fields.get("difficulty") or "Intermediate").strip(),
        software_hardware=(fields.get("software_hardware") or "Software").strip(),
        ethics_privacy=(fields.get("ethics_privacy") or "Use public or approved datasets; respect privacy.").strip(),
        source=(fields.get("source") or "Admin curated MCS FYP idea").strip(),
        last_reviewed=datetime.now().strftime("%Y-%m-%d"),
    )
    if "origin" in row:
        row["origin"] = "Curated idea"
    if "mcs_program" in row:
        row["mcs_program"] = (fields.get("mcs_program") or prog).strip()
    if "expected_duration" in row:
        row["expected_duration"] = "2 semesters"
    if "hardware_cost_band" in row:
        row["hardware_cost_band"] = "None" if row["software_hardware"] == "Software" else "Low"
    if "supervisor" in row:
        row["supervisor"] = (fields.get("supervisor") or "").strip()

    out_df = pd.concat([df, pd.DataFrame([row])], ignore_index=True)
    _atomic_write_csv(out_df, path)
    problems = validate_catalogs(data_dir)
    if problems:
        path.write_text(original_csv, encoding="utf-8")
        raise ValueError("Add rolled back — catalog validation failed: " + "; ".join(problems))

    _sync_sqlite("fyp_ideas", load_csv("fyp_ideas", data_dir), conn)
    return new_id


def catalog_quality_summary(data_dir: Path = DATA_DIR, cache_path: Path = PAPER_CACHE_FILE) -> dict:
    """Compute live data-health metrics for the Admin panel."""
    fac = load_csv("faculty_profiles", data_dir)
    ideas = load_csv("fyp_ideas", data_dir)
    courses = load_csv("courses", data_dir)
    cache = load_cache(cache_path)
    avail = fac.get("availability", pd.Series("", index=fac.index)).astype(str).str.lower()
    conf = fac.get("data_confidence", pd.Series("", index=fac.index)).astype(str)
    urls = fac.get("official_profile_url", pd.Series("", index=fac.index)).astype(str).str.strip()
    origin = ideas.get("origin", pd.Series("", index=ideas.index)).astype(str)
    summary = dict(
        problems=validate_catalogs(data_dir),
        faculty_total=len(fac),
        faculty_inferred=int((conf == "Medium").sum()),
        faculty_missing_url=int((urls == "").sum()),
        faculty_verify_status=int(avail.str.contains("former|leave|sharjah|verify", regex=True).sum()),
        ideas_total=len(ideas),
        ideas_archive=int((origin == "MCS archive").sum()),
        ideas_curated=int((origin != "MCS archive").sum()),
        courses_by_program=courses.groupby("program").size().to_dict(),
        cached_paper_topics=len(cache),
        cached_papers_total=sum(len(v.get("papers", [])) for v in cache.values()),
    )
    return summary


def upsert_course_catalog(
    program: str,
    course_code: str,
    course_title: str,
    credits: float,
    course_type: str = "elective",
    semester_offered: int = 7,
    source: str = "Admin updated MCS batch curriculum",
    prerequisite_codes: list = None,
    skill_ids: list = None,
    data_dir: Path = DATA_DIR,
) -> str:
    """Add or update a batch-specific course in courses.csv (with optional prereqs & skill links).
    Validates catalog integrity and prerequisite DAG acyclicity; rolls back automatically on error.
    """
    if program not in PROGRAMS:
        raise ValueError(f"Program must be one of {', '.join(PROGRAMS)}.")
    code = str(course_code or "").strip().upper()
    title = str(course_title or "").strip()
    if not code or not title:
        raise ValueError("Course code and title are required.")
    cr = float(credits)
    if cr <= 0 or cr > 12:
        raise ValueError("Credits must be between 1 and 12.")
    ctype = str(course_type or "").strip().lower()
    if ctype not in ("core", "elective"):
        raise ValueError("Course type must be 'core' or 'elective'.")
    sem = int(semester_offered)
    if sem < 1 or sem > 8:
        raise ValueError("Semester offered must be between 1 and 8.")

    c_path = Path(data_dir) / "courses.csv"
    p_path = Path(data_dir) / "prerequisites.csv"
    m_path = Path(data_dir) / "course_skill_map.csv"
    orig_c = c_path.read_text(encoding="utf-8")
    orig_p = p_path.read_text(encoding="utf-8")
    orig_m = m_path.read_text(encoding="utf-8")

    try:
        cdf = pd.read_csv(c_path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
        mask = (cdf["program"] == program) & (cdf["course_code"] == code)
        row_vals = dict(
            program=program,
            course_code=code,
            course_title=title,
            credits=str(int(cr) if cr.is_integer() else cr),
            type=ctype,
            semester_offered=str(sem),
            source=(source or "Admin updated MCS batch curriculum").strip(),
        )
        if mask.any():
            for col, val in row_vals.items():
                if col in cdf.columns:
                    cdf.loc[mask, col] = val
            action = "updated"
        else:
            row = {col: row_vals.get(col, "") for col in cdf.columns}
            cdf = pd.concat([cdf, pd.DataFrame([row])], ignore_index=True)
            action = "added"
        _atomic_write_csv(cdf, c_path)

        if prerequisite_codes is not None:
            pdf = pd.read_csv(p_path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
            pdf = pdf[~((pdf["program"] == program) & (pdf["course_code"] == code))]
            new_p = [
                dict(program=program, course_code=code, prerequisite_code=str(pc).strip().upper())
                for pc in dict.fromkeys(prerequisite_codes) if str(pc).strip()
            ]
            if new_p:
                pdf = pd.concat([pdf, pd.DataFrame(new_p)], ignore_index=True)
            _atomic_write_csv(pdf, p_path)

        if skill_ids is not None:
            sk_df = load_csv("skills", data_dir)
            sk_map = dict(zip(sk_df["skill_id"], sk_df["skill_name"]))
            mdf = pd.read_csv(m_path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
            mdf = mdf[~((mdf["program"] == program) & (mdf["course_code"] == code))]
            new_m = []
            for sid in dict.fromkeys(skill_ids):
                if sid not in sk_map:
                    raise ValueError(f"Unknown skill_id: {sid}")
                new_m.append(dict(program=program, course_code=code, skill_id=sid, skill_name=sk_map[sid], strength="0.7"))
            if new_m:
                mdf = pd.concat([mdf, pd.DataFrame(new_m)], ignore_index=True)
            _atomic_write_csv(mdf, m_path)

        # Verify DAG acyclicity + full catalog validation
        c_loaded = load_csv("courses", data_dir)
        p_loaded = load_csv("prerequisites", data_dir)
        build_prerequisite_graph(c_loaded[c_loaded.program == program], p_loaded[p_loaded.program == program])
        problems = validate_catalogs(data_dir)
        if problems:
            raise ValueError("; ".join(problems))
        return action
    except Exception as e:
        c_path.write_text(orig_c, encoding="utf-8")
        p_path.write_text(orig_p, encoding="utf-8")
        m_path.write_text(orig_m, encoding="utf-8")
        raise ValueError(f"Course save rolled back: {e}") from e
