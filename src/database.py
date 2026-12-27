"""Dual-backend application state (PostgreSQL via DATABASE_URL for cloud launch; SQLite fallback locally).

Static catalogs stay in CSV (editable in Excel/Admin); persistent student state lives here:
users, auth/Google OAuth/recovery codes, profiles, skills, custom skills, editable courses & grades,
projects, private job applications, saved items, and paper cache.
Role rule: a student may only read their own record; advisor may read demo (authorized) students;
admin sees aggregates only.
"""
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
from datetime import datetime
from pathlib import Path

import pandas as pd

from src.data_loader import DATA_DIR, DB_PATH, load_csv

DATABASE_URL_ENV = "DATABASE_URL"

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    user_id TEXT PRIMARY KEY, username TEXT UNIQUE NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('student','advisor','admin')), anon_student_id TEXT);
CREATE TABLE IF NOT EXISTS student_profiles (
    anon_student_id TEXT PRIMARY KEY, program TEXT NOT NULL, batch TEXT, semester INTEGER,
    interests TEXT, career_preference TEXT);
CREATE TABLE IF NOT EXISTS student_skills (
    anon_student_id TEXT NOT NULL, skill_id TEXT NOT NULL, level REAL NOT NULL,
    PRIMARY KEY (anon_student_id, skill_id));
CREATE TABLE IF NOT EXISTS student_projects (
    project_id INTEGER PRIMARY KEY AUTOINCREMENT, anon_student_id TEXT NOT NULL, title TEXT NOT NULL,
    description TEXT, technologies TEXT, url TEXT, certificate_title TEXT, certificate_url TEXT,
    skills_demonstrated TEXT, confidence TEXT);
CREATE TABLE IF NOT EXISTS saved_items (
    user_id TEXT NOT NULL, item_type TEXT NOT NULL CHECK(item_type IN ('idea','paper','faculty')),
    item_id TEXT NOT NULL, item_label TEXT, saved_at TEXT NOT NULL,
    PRIMARY KEY (user_id, item_type, item_id));
CREATE TABLE IF NOT EXISTS paper_cache (
    query TEXT PRIMARY KEY, source TEXT, json_result TEXT, fetched_at TEXT);
"""


class AccessDenied(Exception):
    pass


def normalize_database_url(database_url: str = "") -> str:
    """Normalize Postgres connection strings (e.g., postgres:// -> postgresql://)."""
    url = (database_url or "").strip()
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    return url


def _replace_qmarks(sql: str) -> str:
    """Replace SQLite '?' placeholders with PostgreSQL '%s' outside single-quoted string literals."""
    out = []
    in_quote = False
    i = 0
    while i < len(sql):
        ch = sql[i]
        if ch == "'":
            out.append(ch)
            if in_quote and i + 1 < len(sql) and sql[i + 1] == "'":
                out.append("'")
                i += 2
                continue
            in_quote = not in_quote
        elif ch == "?" and not in_quote:
            out.append("%s")
        else:
            out.append(ch)
        i += 1
    return "".join(out)


def translate_sql_to_pg(sql: str) -> str:
    """Translate our small SQLite SQL dialect cleanly into valid PostgreSQL SQL."""
    s = sql.strip()
    # 1. AUTOINCREMENT -> SERIAL PRIMARY KEY
    s = re.sub(r"INTEGER\s+PRIMARY\s+KEY\s+AUTOINCREMENT", "SERIAL PRIMARY KEY", s, flags=re.I)
    # 2. Specific INSERT OR REPLACE upserts -> PostgreSQL ON CONFLICT DO UPDATE
    if re.match(r"INSERT\s+OR\s+REPLACE\s+INTO\s+paper_cache\b", s, flags=re.I):
        s = (
            "INSERT INTO paper_cache (query, source, json_result, fetched_at) VALUES (?,?,?,?) "
            "ON CONFLICT (query) DO UPDATE SET source=EXCLUDED.source, "
            "json_result=EXCLUDED.json_result, fetched_at=EXCLUDED.fetched_at"
        )
    elif re.match(r"INSERT\s+OR\s+REPLACE\s+INTO\s+custom_skills\b", s, flags=re.I):
        s = (
            "INSERT INTO custom_skills (anon_student_id, skill_text, category, matched_skill_id, level, added_at) "
            "VALUES (?,?,?,?,?,?) ON CONFLICT (anon_student_id, skill_text) DO UPDATE SET "
            "category=EXCLUDED.category, matched_skill_id=EXCLUDED.matched_skill_id, "
            "level=EXCLUDED.level, added_at=EXCLUDED.added_at"
        )
    # 3. INSERT OR IGNORE INTO ... -> INSERT INTO ... ON CONFLICT DO NOTHING
    elif re.match(r"INSERT\s+OR\s+IGNORE\s+INTO\b", s, flags=re.I):
        s = re.sub(r"^INSERT\s+OR\s+IGNORE\s+INTO\b", "INSERT INTO", s, flags=re.I)
        if "ON CONFLICT" not in s.upper():
            s = s.rstrip(";") + " ON CONFLICT DO NOTHING"
    # 4. Aggregate AVG rounding subquery alias + numeric cast for Postgres
    if "ROUND(AVG(n),1)" in s:
        s = (
            "SELECT ROUND(AVG(n)::numeric, 1) FROM "
            "(SELECT COUNT(*) AS n FROM student_skills GROUP BY anon_student_id) AS sub"
        )
    return _replace_qmarks(s)


class _DualRow:
    """Row wrapper matching sqlite3.Row: supports row[0], row['col'], keys(), and dict(row)."""

    def __init__(self, columns: list, values: tuple):
        self._cols = [str(c) for c in columns]
        self._vals = tuple(values)
        self._map = {c: v for c, v in zip(self._cols, self._vals)}

    def __getitem__(self, key):
        if isinstance(key, int):
            return self._vals[key]
        return self._map[key]

    def keys(self):
        return list(self._cols)

    def __iter__(self):
        return iter(self._vals)

    def __len__(self):
        return len(self._vals)


class _PgCursor:
    def __init__(self, raw_cur):
        self._cur = raw_cur
        self.description = raw_cur.description
        self.rowcount = raw_cur.rowcount
        self.lastrowid = None

    def _cols(self):
        return [d[0] for d in (self._cur.description or [])]

    def fetchone(self):
        r = self._cur.fetchone()
        return _DualRow(self._cols(), r) if r is not None else None

    def fetchall(self):
        cols = self._cols()
        return [_DualRow(cols, r) for r in self._cur.fetchall()]

    def __iter__(self):
        return iter(self.fetchall())


class _PgConn:
    """Thin PostgreSQL connection adapter matching sqlite3.Connection's exact interface."""
    backend = "postgres"

    def __init__(self, dsn: str):
        self.dsn = normalize_database_url(dsn)
        self._driver, self._raw = self._open()
        self._ensured_ddl = set()

    def _open(self):
        try:
            import psycopg  # psycopg v3
            return "psycopg", psycopg.connect(self.dsn)
        except ImportError:
            pass
        try:
            import psycopg2
            return "psycopg2", psycopg2.connect(self.dsn)
        except ImportError as e:
            raise RuntimeError(
                "DATABASE_URL is set for PostgreSQL, but neither 'psycopg2-binary' nor 'psycopg' is installed. "
                "Install it with: pip install psycopg2-binary"
            ) from e

    def _ensure_alive(self):
        closed = getattr(self._raw, "closed", 0)
        if closed:
            self._driver, self._raw = self._open()

    @staticmethod
    def _is_connection_error(exc: Exception) -> bool:
        name = type(exc).__name__
        msg = str(exc).lower()
        return name in ("OperationalError", "InterfaceError") or any(
            tok in msg for tok in ("server closed", "connection already closed", "terminating connection", "ssl syscall", "eof detected")
        )

    def _run_with_reconnect(self, fn):
        self._ensure_alive()
        try:
            return fn()
        except Exception as exc:
            if self._is_connection_error(exc):
                try:
                    self._raw.close()
                except Exception:
                    pass
                self._driver, self._raw = self._open()
                return fn()
            try:
                self._raw.rollback()
            except Exception:
                pass
            raise

    def execute(self, sql: str, params=()):
        pg_sql = translate_sql_to_pg(sql)
        is_ddl = pg_sql.upper().startswith("CREATE TABLE IF NOT EXISTS")
        if is_ddl and pg_sql in self._ensured_ddl:
            return _PgCursor(self._raw.cursor())

        def _do():
            cur = self._raw.cursor()
            cur.execute(pg_sql, tuple(params) if params else None)
            if is_ddl:
                self._raw.commit()
                self._ensured_ddl.add(pg_sql)
            return _PgCursor(cur)

        return self._run_with_reconnect(_do)

    def executemany(self, sql: str, seq_of_params):
        rows = [tuple(p) for p in seq_of_params]
        if not rows:
            self._ensure_alive()
            return _PgCursor(self._raw.cursor())
        pg_sql = translate_sql_to_pg(sql)

        def _do():
            cur = self._raw.cursor()
            cur.executemany(pg_sql, rows)
            return _PgCursor(cur)

        return self._run_with_reconnect(_do)

    def executescript(self, script: str):
        for stmt in script.split(";"):
            stmt = stmt.strip()
            if stmt:
                self.execute(stmt)

    def commit(self):
        self._raw.commit()

    def rollback(self):
        self._raw.rollback()

    def close(self):
        try:
            self._raw.close()
        except Exception:
            pass


def is_postgres(conn) -> bool:
    return getattr(conn, "backend", "sqlite") == "postgres"


def database_backend_label(conn) -> str:
    return "PostgreSQL (Cloud Persistent)" if is_postgres(conn) else "SQLite (Local)"


def _read_df(conn, sql: str, params=()) -> pd.DataFrame:
    """Backend-agnostic DataFrame query helper (zero Pandas SQLAlchemy warnings on SQLite or Postgres)."""
    cur = conn.execute(sql, params)
    cols = [d[0] for d in (cur.description or [])]
    rows = [tuple(r) for r in cur.fetchall()]
    return pd.DataFrame(rows, columns=cols)


def connect(db_path: Path = DB_PATH, database_url: str = ""):
    url = normalize_database_url(database_url or os.environ.get(DATABASE_URL_ENV, ""))
    if url:
        return _PgConn(url)
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Path = DB_PATH, data_dir: Path = DATA_DIR, reset: bool = False, database_url: str = "") -> None:
    """Create tables and seed demo users/profiles/skills safely on SQLite or PostgreSQL."""
    url = normalize_database_url(database_url or os.environ.get(DATABASE_URL_ENV, ""))
    if not url:
        db_path = Path(db_path)
        if reset and db_path.exists():
            db_path.unlink()
    conn = connect(db_path=db_path, database_url=url)
    conn.executescript(SCHEMA)
    conn.execute(CUSTOM_SKILLS_SQL)
    conn.execute(JOB_APPS_SQL)
    conn.execute(COURSE_RECORDS_SQL)
    _ensure_user_auth(conn)
    # Seed demo users/profiles/skills safely so new demo accounts sync without wiping real users
    users = load_csv("demo_users", data_dir)
    conn.executemany("INSERT OR IGNORE INTO users VALUES (?,?,?,?)",
                     users[["user_id", "username", "role", "anon_student_id"]].values.tolist())
    prof = load_csv("demo_profiles", data_dir)
    conn.executemany("INSERT OR IGNORE INTO student_profiles VALUES (?,?,?,?,?,?)",
                     [(r.anon_student_id, r.program, r.batch, int(r.current_semester), r.interests,
                       r.career_preference) for r in prof.itertuples()])
    sk = load_csv("demo_student_skills", data_dir)
    for sid, grp in sk.groupby("anon_student_id"):
        has_any = conn.execute("SELECT COUNT(*) FROM student_skills WHERE anon_student_id=?", (sid,)).fetchone()[0]
        if has_any == 0:
            conn.executemany("INSERT OR IGNORE INTO student_skills VALUES (?,?,?)",
                             [(r.anon_student_id, r.skill_id, float(r.level)) for r in grp.itertuples()])
    # SQLite local mirror of CSV catalogs (app reads directly from data/*.csv on both SQLite & Postgres)
    if not is_postgres(conn):
        for name in ("fyp_ideas", "faculty_profiles"):
            load_csv(name, data_dir).to_sql(name, conn, if_exists="replace", index=False)
    conn.commit()
    conn.close()


# ---------------- users & access control ----------------
def list_users(conn) -> pd.DataFrame:
    return _read_df(conn, "SELECT * FROM users ORDER BY role DESC, username")


def get_user(conn, username: str):
    r = conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
    return dict(r) if r else None


def check_access(user: dict, target_student_id: str) -> None:
    """Raise AccessDenied unless this user may read this student's private record."""
    if user["role"] == "student" and user["anon_student_id"] != target_student_id:
        raise AccessDenied("Access denied: students can only view their own record.")
    if user["role"] == "admin":
        raise AccessDenied("Access denied: admin accounts see aggregate data only.")
    # advisor: allowed for demo (authorized) students in this prototype


def get_student_records(user: dict, target_student_id: str, records: pd.DataFrame) -> pd.DataFrame:
    check_access(user, target_student_id)
    return records[records.anon_student_id == target_student_id].reset_index(drop=True)


# ---------------- profile & skills ----------------
def get_profile(conn, sid: str):
    r = conn.execute("SELECT * FROM student_profiles WHERE anon_student_id=?", (sid,)).fetchone()
    return dict(r) if r else None


def update_profile(conn, sid: str, program: str, interests: str, career_preference: str,
                   semester: int = None, batch: str = None) -> None:
    if semester is not None and batch is not None:
        conn.execute(
            "UPDATE student_profiles SET program=?, interests=?, career_preference=?, semester=?, batch=? "
            "WHERE anon_student_id=?",
            (program, interests, career_preference, int(semester), str(batch).strip(), sid),
        )
    elif semester is not None:
        conn.execute(
            "UPDATE student_profiles SET program=?, interests=?, career_preference=?, semester=? "
            "WHERE anon_student_id=?",
            (program, interests, career_preference, int(semester), sid),
        )
    else:
        conn.execute(
            "UPDATE student_profiles SET program=?, interests=?, career_preference=? WHERE anon_student_id=?",
            (program, interests, career_preference, sid),
        )
    conn.commit()


def get_skills(conn, sid: str) -> dict:
    return {r["skill_id"]: r["level"] for r in
            conn.execute("SELECT skill_id, level FROM student_skills WHERE anon_student_id=?", (sid,))}


def set_skills(conn, sid: str, levels: dict) -> None:
    """Replace the student's skills with {skill_id: level}; level 0 means not stored."""
    conn.execute("DELETE FROM student_skills WHERE anon_student_id=?", (sid,))
    conn.executemany("INSERT INTO student_skills VALUES (?,?,?)",
                     [(sid, k, float(v)) for k, v in levels.items() if float(v) > 0])
    conn.commit()


# ---------------- projects / certificates ----------------
def add_project(conn, sid: str, **fields) -> None:
    cols = ["title", "description", "technologies", "url", "certificate_title", "certificate_url",
            "skills_demonstrated", "confidence"]
    conn.execute(f"INSERT INTO student_projects (anon_student_id, {', '.join(cols)}) VALUES (?{', ?' * len(cols)})",
                 [sid] + [fields.get(c, "") for c in cols])
    conn.commit()


def list_projects(conn, sid: str) -> pd.DataFrame:
    return _read_df(conn, "SELECT * FROM student_projects WHERE anon_student_id=?", (sid,))


def delete_project(conn, project_id: int, sid: str) -> None:
    conn.execute("DELETE FROM student_projects WHERE project_id=? AND anon_student_id=?", (project_id, sid))
    conn.commit()


# ---------------- saved items ----------------
def save_item(conn, user_id: str, item_type: str, item_id: str, label: str = "") -> bool:
    cur = conn.execute("INSERT OR IGNORE INTO saved_items VALUES (?,?,?,?,?)",
                       (user_id, item_type, str(item_id), label, datetime.now().strftime("%Y-%m-%d %H:%M")))
    conn.commit()
    return cur.rowcount == 1   # False if it was already saved


def list_saved(conn, user_id: str) -> pd.DataFrame:
    return _read_df(conn, "SELECT * FROM saved_items WHERE user_id=? ORDER BY saved_at DESC", (user_id,))


def delete_saved(conn, user_id: str, item_type: str, item_id: str) -> None:
    conn.execute("DELETE FROM saved_items WHERE user_id=? AND item_type=? AND item_id=?", (user_id, item_type, item_id))
    conn.commit()


# ---------------- paper cache mirror ----------------
def cache_paper_result(conn, query: str, source: str, papers: list) -> None:
    conn.execute("INSERT OR REPLACE INTO paper_cache VALUES (?,?,?,?)",
                 (query.lower().strip(), source, json.dumps(papers), datetime.now().strftime("%Y-%m-%d %H:%M")))
    conn.commit()


# ---------------- aggregates (admin) ----------------
def aggregates(conn) -> dict:
    conn.execute(JOB_APPS_SQL)
    conn.execute(USER_AUTH_SQL)
    conn.execute(COURSE_RECORDS_SQL)
    q = lambda s: conn.execute(s).fetchone()[0]
    real_students = q("SELECT COUNT(*) FROM user_auth")
    total_students = q("SELECT COUNT(*) FROM users WHERE role='student'")
    return dict(students=total_students,
                demo_students=max(total_students - real_students, 0),
                registered_students=real_students,
                saved_items=q("SELECT COUNT(*) FROM saved_items"),
                projects=q("SELECT COUNT(*) FROM student_projects"),
                job_applications=q("SELECT COUNT(*) FROM job_applications"),
                custom_course_entries=q("SELECT COUNT(*) FROM student_course_records"),
                avg_skills=float(q("SELECT ROUND(AVG(n),1) FROM (SELECT COUNT(*) n FROM student_skills GROUP BY anon_student_id)") or 0),
                saved_by_type=_read_df(conn, "SELECT item_type, COUNT(*) AS count FROM saved_items GROUP BY item_type"))


# ---------------- additional (free-text) skills ----------------
CUSTOM_SKILLS_SQL = """CREATE TABLE IF NOT EXISTS custom_skills (
    anon_student_id TEXT NOT NULL, skill_text TEXT NOT NULL, category TEXT NOT NULL,
    matched_skill_id TEXT, level REAL NOT NULL, added_at TEXT NOT NULL,
    PRIMARY KEY (anon_student_id, skill_text))"""


def add_custom_skill(conn, sid: str, skill_text: str, category: str, matched_skill_id, level: float) -> None:
    conn.execute(CUSTOM_SKILLS_SQL)
    conn.execute("INSERT OR REPLACE INTO custom_skills VALUES (?,?,?,?,?,?)",
                 (sid, skill_text.strip(), category, matched_skill_id, float(level),
                  datetime.now().strftime("%Y-%m-%d %H:%M")))
    conn.commit()


def list_custom_skills(conn, sid: str) -> pd.DataFrame:
    conn.execute(CUSTOM_SKILLS_SQL)
    return _read_df(conn, "SELECT * FROM custom_skills WHERE anon_student_id=? ORDER BY category, skill_text", (sid,))


def delete_custom_skill(conn, sid: str, skill_text: str) -> None:
    conn.execute(CUSTOM_SKILLS_SQL)
    conn.execute("DELETE FROM custom_skills WHERE anon_student_id=? AND skill_text=?", (sid, skill_text))
    conn.commit()


# ---------------- private job-application tracker (FR19) ----------------
JOB_APP_STATUSES = ("Saved", "Applied", "Interview", "Offer", "Rejected")

JOB_APPS_SQL = """CREATE TABLE IF NOT EXISTS job_applications (
    app_id INTEGER PRIMARY KEY AUTOINCREMENT,
    anon_student_id TEXT NOT NULL,
    company TEXT NOT NULL,
    role_title TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Saved',
    link TEXT,
    notes TEXT,
    posting_text TEXT,
    extracted_skills TEXT,
    overlap_pct REAL,
    updated_at TEXT NOT NULL)"""


def add_job_application(
    conn,
    sid: str,
    company: str,
    role_title: str,
    status: str = "Saved",
    link: str = "",
    notes: str = "",
    posting_text: str = "",
    extracted_skills: str = "",
    overlap_pct=None,
) -> int:
    """Save a private job application for one student. Raises ValueError if company or role title is empty."""
    company = (company or "").strip()
    role_title = (role_title or "").strip()
    if not company or not role_title:
        raise ValueError("Company and role title are required.")
    if status not in JOB_APP_STATUSES:
        status = "Saved"
    conn.execute(JOB_APPS_SQL)
    vals = (
        sid, company, role_title, status, (link or "").strip(), (notes or "").strip(),
        (posting_text or "").strip(), (extracted_skills or "").strip(),
        float(overlap_pct) if overlap_pct is not None else None,
        datetime.now().strftime("%Y-%m-%d %H:%M"),
    )
    if is_postgres(conn):
        row = conn.execute(
            "INSERT INTO job_applications (anon_student_id, company, role_title, status, link, notes, "
            "posting_text, extracted_skills, overlap_pct, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?) RETURNING app_id",
            vals,
        ).fetchone()
        conn.commit()
        return int(row[0])
    cur = conn.execute(
        "INSERT INTO job_applications (anon_student_id, company, role_title, status, link, notes, "
        "posting_text, extracted_skills, overlap_pct, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
        vals,
    )
    conn.commit()
    return int(cur.lastrowid)


def list_job_applications(conn, sid: str) -> pd.DataFrame:
    """Return ONLY this student's own private applications."""
    conn.execute(JOB_APPS_SQL)
    return _read_df(
        conn,
        "SELECT * FROM job_applications WHERE anon_student_id=? ORDER BY updated_at DESC, app_id DESC",
        (sid,),
    )


def update_job_application(conn, app_id: int, sid: str, status: str, notes: str = None) -> None:
    conn.execute(JOB_APPS_SQL)
    if status not in JOB_APP_STATUSES:
        raise ValueError(f"Invalid status: {status}")
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    if notes is None:
        conn.execute("UPDATE job_applications SET status=?, updated_at=? WHERE app_id=? AND anon_student_id=?",
                     (status, now, int(app_id), sid))
    else:
        conn.execute("UPDATE job_applications SET status=?, notes=?, updated_at=? WHERE app_id=? AND anon_student_id=?",
                     (status, notes.strip(), now, int(app_id), sid))
    conn.commit()


def delete_job_application(conn, app_id: int, sid: str) -> None:
    conn.execute(JOB_APPS_SQL)
    conn.execute("DELETE FROM job_applications WHERE app_id=? AND anon_student_id=?", (int(app_id), sid))
    conn.commit()


# ---------------- real student accounts (salted PBKDF2-HMAC-SHA256 + Email + Google OAuth) ----------------
PBKDF2_ITERATIONS = 200_000
USERNAME_RE = re.compile(r"^[a-z][a-z0-9_-]{2,29}$")
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")

USER_AUTH_SQL = """CREATE TABLE IF NOT EXISTS user_auth (
    username TEXT PRIMARY KEY,
    password_hash TEXT NOT NULL,
    salt TEXT NOT NULL,
    created_at TEXT NOT NULL,
    recovery_hash TEXT DEFAULT '',
    recovery_salt TEXT DEFAULT '',
    email TEXT DEFAULT '',
    display_name TEXT DEFAULT '',
    auth_provider TEXT DEFAULT 'local',
    google_sub TEXT DEFAULT '')"""


def _ensure_user_auth(conn) -> None:
    """Create user_auth if missing and safely migrate older DBs to include recovery & email/OAuth columns."""
    conn.execute(USER_AUTH_SQL)
    if is_postgres(conn):
        cols = {
            r[0]
            for r in conn.execute(
                "SELECT column_name FROM information_schema.columns WHERE table_name='user_auth'"
            ).fetchall()
        }
    else:
        cols = {r[1] for r in conn.execute("PRAGMA table_info(user_auth)").fetchall()}
    for col, ddl in (
        ("recovery_hash", "TEXT DEFAULT ''"),
        ("recovery_salt", "TEXT DEFAULT ''"),
        ("email", "TEXT DEFAULT ''"),
        ("display_name", "TEXT DEFAULT ''"),
        ("auth_provider", "TEXT DEFAULT 'local'"),
        ("google_sub", "TEXT DEFAULT ''"),
    ):
        if col not in cols:
            conn.execute(f"ALTER TABLE user_auth ADD COLUMN {col} {ddl}")


def _derive_username_from_email(conn, email: str) -> str:
    local = re.sub(r"[^a-z0-9_-]+", "_", email.split("@")[0].lower()).strip("_-")
    if not local or not local[0].isalpha():
        local = "stu_" + local
    base = local[:22] if len(local) >= 3 else (local + "_mcs")[:22]
    cand = base
    n = 1
    while conn.execute("SELECT 1 FROM users WHERE LOWER(username)=?", (cand,)).fetchone():
        cand = f"{base[:20]}{n}"
        n += 1
    return cand


def _next_student_ids(conn) -> tuple:
    existing_sids = [r[0] for r in conn.execute("SELECT anon_student_id FROM users WHERE anon_student_id LIKE 'STU%'")]
    nums = [int(m.group(1)) for s in existing_sids if (m := re.fullmatch(r"STU(\d+)", str(s or "")))]
    nxt = (max(nums) + 1) if nums else 1
    sid, uid = f"STU{nxt:03d}", f"UR{nxt:03d}"
    while conn.execute("SELECT 1 FROM users WHERE user_id=?", (uid,)).fetchone():
        nxt += 1
        sid, uid = f"STU{nxt:03d}", f"UR{nxt:03d}"
    return uid, sid


def _new_recovery_code() -> str:
    raw = secrets.token_hex(4).upper()
    return f"MCS-{raw[:4]}-{raw[4:]}"


def _norm_recovery_code(code: str) -> str:
    return re.sub(r"[\s-]+", "", (code or "").strip().upper())


def _hash_password(password: str, salt_hex: str) -> str:
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), PBKDF2_ITERATIONS)
    return dk.hex()


def list_demo_users(conn) -> pd.DataFrame:
    """Return ONLY seeded demo accounts (never exposes real registered student usernames)."""
    _ensure_user_auth(conn)
    return _read_df(
        conn,
        "SELECT u.* FROM users u LEFT JOIN user_auth a ON u.username = a.username "
        "WHERE a.username IS NULL ORDER BY u.role DESC, u.username",
    )


def is_real_account(conn, username: str) -> bool:
    _ensure_user_auth(conn)
    r = conn.execute("SELECT 1 FROM user_auth WHERE username=?", ((username or "").strip().lower(),)).fetchone()
    return r is not None


def is_real_student_id(conn, sid: str) -> bool:
    _ensure_user_auth(conn)
    r = conn.execute(
        "SELECT 1 FROM users u JOIN user_auth a ON u.username = a.username WHERE u.anon_student_id=?",
        (sid,),
    ).fetchone()
    return r is not None


def register_student(
    conn,
    username: str,
    password: str,
    program: str = "EE",
    semester: int = 5,
    batch: str = "",
    interests: str = "",
    career_preference: str = "",
    email: str = "",
    display_name: str = "",
) -> dict:
    """Create a real student account with an anonymous student ID and salted PBKDF2 password.
    Supports registration by email (auto-deriving a unique username if blank) or by username.
    """
    _ensure_user_auth(conn)
    email_clean = (email or "").strip().lower()
    if email_clean:
        if not EMAIL_RE.fullmatch(email_clean):
            raise ValueError("Please enter a valid email address (e.g. name@mcs.edu.pk or name@gmail.com).")
        if conn.execute("SELECT 1 FROM user_auth WHERE LOWER(email)=?", (email_clean,)).fetchone():
            raise ValueError("An account with this email already exists. Please sign in instead.")

    uname = (username or "").strip().lower()
    if not uname and email_clean:
        uname = _derive_username_from_email(conn, email_clean)
    if not USERNAME_RE.fullmatch(uname):
        raise ValueError("Username must be 3-30 characters, start with a letter, and use only letters, digits, _ or -.")
    if not password or len(password) < 6:
        raise ValueError("Password must be at least 6 characters long.")
    if program not in ("EE", "SE", "IS", "CS"):
        raise ValueError("Program must be EE, SE, IS, or CS.")
    sem = int(semester)
    if sem < 1 or sem > 8:
        raise ValueError("Semester must be between 1 and 8.")

    exists = conn.execute("SELECT 1 FROM users WHERE LOWER(username)=?", (uname,)).fetchone()
    if exists:
        raise ValueError("That username is already taken. Please choose another.")

    uid, sid = _next_student_ids(conn)
    disp = (display_name or "").strip() or uname

    salt = secrets.token_hex(16)
    pw_hash = _hash_password(password, salt)
    rec_code = _new_recovery_code()
    rec_salt = secrets.token_hex(16)
    rec_hash = _hash_password(_norm_recovery_code(rec_code), rec_salt)
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    conn.execute("INSERT INTO users (user_id, username, role, anon_student_id) VALUES (?,?,?,?)",
                 (uid, uname, "student", sid))
    conn.execute(
        "INSERT INTO user_auth (username, password_hash, salt, created_at, recovery_hash, recovery_salt, "
        "email, display_name, auth_provider, google_sub) VALUES (?,?,?,?,?,?,?,?,?,?)",
        (uname, pw_hash, salt, now, rec_hash, rec_salt, email_clean, disp, "local", ""),
    )
    conn.execute(
        "INSERT INTO student_profiles (anon_student_id, program, batch, semester, interests, career_preference) "
        "VALUES (?,?,?,?,?,?)",
        (sid, program, (batch or "").strip() or str(datetime.now().year), sem,
         (interests or "").strip(), (career_preference or "").strip()),
    )
    conn.commit()
    return dict(user_id=uid, username=uname, role="student", anon_student_id=sid,
                email=email_clean, display_name=disp, recovery_code=rec_code)


def get_auth_meta(conn, username: str) -> dict:
    """Return non-secret auth metadata (email, display_name, auth_provider) for a user."""
    _ensure_user_auth(conn)
    r = conn.execute(
        "SELECT email, display_name, auth_provider FROM user_auth WHERE username=?",
        ((username or "").strip().lower(),),
    ).fetchone()
    return dict(r) if r else dict(email="", display_name="", auth_provider="demo")


def authenticate_student(conn, identifier: str, password: str):
    """Verify a real student account by email OR username + password. Returns user dict or None."""
    _ensure_user_auth(conn)
    ident = (identifier or "").strip().lower()
    if not ident or not password:
        return None
    row = conn.execute(
        "SELECT username, password_hash, salt, email, display_name, auth_provider FROM user_auth "
        "WHERE username=? OR (email != '' AND LOWER(email)=?)",
        (ident, ident),
    ).fetchone()
    if not row or not row["password_hash"] or not row["salt"]:
        return None
    expected = _hash_password(password, row["salt"])
    if not hmac.compare_digest(expected, row["password_hash"]):
        return None
    u = get_user(conn, row["username"])
    if u:
        u["email"] = row["email"] or ""
        u["display_name"] = row["display_name"] or u["username"]
        u["auth_provider"] = row["auth_provider"] or "local"
    return u


def find_or_create_google_student(
    conn,
    email: str,
    display_name: str = "",
    google_sub: str = "",
    program: str = "EE",
    semester: int = 5,
    career_preference: str = "",
) -> tuple:
    """Sign in or auto-create a student linked to a verified Google account. Returns (user_dict, is_new)."""
    _ensure_user_auth(conn)
    email_clean = (email or "").strip().lower()
    if not EMAIL_RE.fullmatch(email_clean):
        raise ValueError("Invalid Google email address.")
    sub_clean = (google_sub or "").strip()

    row = None
    if sub_clean:
        row = conn.execute("SELECT * FROM user_auth WHERE google_sub=?", (sub_clean,)).fetchone()
    if row is None:
        row = conn.execute("SELECT * FROM user_auth WHERE LOWER(email)=?", (email_clean,)).fetchone()

    if row is not None:
        if sub_clean and not row["google_sub"]:
            conn.execute("UPDATE user_auth SET google_sub=? WHERE username=?", (sub_clean, row["username"]))
            conn.commit()
        u = get_user(conn, row["username"])
        u["email"] = row["email"] or email_clean
        u["display_name"] = row["display_name"] or display_name or u["username"]
        u["auth_provider"] = "google"
        return u, False

    uname = _derive_username_from_email(conn, email_clean)
    uid, sid = _next_student_ids(conn)
    disp = (display_name or "").strip() or uname
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    conn.execute("INSERT INTO users (user_id, username, role, anon_student_id) VALUES (?,?,?,?)",
                 (uid, uname, "student", sid))
    conn.execute(
        "INSERT INTO user_auth (username, password_hash, salt, created_at, recovery_hash, recovery_salt, "
        "email, display_name, auth_provider, google_sub) VALUES (?,?,?,?,?,?,?,?,?,?)",
        (uname, "", "", now, "", "", email_clean, disp, "google", sub_clean),
    )
    conn.execute(
        "INSERT INTO student_profiles (anon_student_id, program, batch, semester, interests, career_preference) "
        "VALUES (?,?,?,?,?,?)",
        (sid, program if program in ("EE", "SE", "IS", "CS") else "EE", str(datetime.now().year),
         int(semester), "", career_preference),
    )
    conn.commit()
    return dict(user_id=uid, username=uname, role="student", anon_student_id=sid,
                email=email_clean, display_name=disp, auth_provider="google"), True


def change_student_password(conn, username: str, current_password: str, new_password: str) -> None:
    """Verify current password and update to a newly salted PBKDF2-HMAC-SHA256 hash."""
    _ensure_user_auth(conn)
    uname = (username or "").strip().lower()
    if authenticate_student(conn, uname, current_password) is None:
        raise ValueError("Current password is incorrect.")
    if not new_password or len(new_password) < 6:
        raise ValueError("New password must be at least 6 characters long.")
    if new_password == current_password:
        raise ValueError("New password must be different from your current password.")
    salt = secrets.token_hex(16)
    pw_hash = _hash_password(new_password, salt)
    conn.execute("UPDATE user_auth SET password_hash=?, salt=? WHERE username=?", (pw_hash, salt, uname))
    conn.commit()


def regenerate_recovery_code(conn, username: str, current_password: str) -> str:
    """Generate a brand-new 1-time zero-PII recovery code for a logged-in student (invalidates any old code)."""
    _ensure_user_auth(conn)
    uname = (username or "").strip().lower()
    if authenticate_student(conn, uname, current_password) is None:
        raise ValueError("Current password is incorrect.")
    rec_code = _new_recovery_code()
    rec_salt = secrets.token_hex(16)
    rec_hash = _hash_password(_norm_recovery_code(rec_code), rec_salt)
    conn.execute("UPDATE user_auth SET recovery_hash=?, recovery_salt=? WHERE username=?", (rec_hash, rec_salt, uname))
    conn.commit()
    return rec_code


def reset_student_password_with_recovery(conn, identifier: str, recovery_code: str, new_password: str) -> str:
    """Reset a forgotten password by email OR username using the 1-time recovery code.
    Rotates both the password hash and the recovery code, returning the brand-new recovery code.
    """
    _ensure_user_auth(conn)
    ident = (identifier or "").strip().lower()
    norm_code = _norm_recovery_code(recovery_code)
    if not ident or not norm_code:
        raise ValueError("Invalid email/username or recovery code.")
    if not new_password or len(new_password) < 6:
        raise ValueError("New password must be at least 6 characters long.")
    row = conn.execute(
        "SELECT username, recovery_hash, recovery_salt FROM user_auth "
        "WHERE username=? OR (email != '' AND LOWER(email)=?)",
        (ident, ident),
    ).fetchone()
    if not row or not row["recovery_hash"] or not row["recovery_salt"]:
        raise ValueError("Invalid email/username or recovery code.")
    expected = _hash_password(norm_code, row["recovery_salt"])
    if not hmac.compare_digest(expected, row["recovery_hash"]):
        raise ValueError("Invalid email/username or recovery code.")

    uname = row["username"]
    new_pw_salt = secrets.token_hex(16)
    new_pw_hash = _hash_password(new_password, new_pw_salt)
    next_rec = _new_recovery_code()
    next_rec_salt = secrets.token_hex(16)
    next_rec_hash = _hash_password(_norm_recovery_code(next_rec), next_rec_salt)
    conn.execute(
        "UPDATE user_auth SET password_hash=?, salt=?, recovery_hash=?, recovery_salt=? WHERE username=?",
        (new_pw_hash, new_pw_salt, next_rec_hash, next_rec_salt, uname),
    )
    conn.commit()
    return next_rec


# ---------------- editable student course records (own courses & grades) ----------------
COURSE_STATUSES = ("passed", "in_progress", "failed", "withdrawn")
COURSE_GRADES = ("", "A+", "A", "A-", "B+", "B", "B-", "C+", "C", "C-", "D+", "D", "F")
RECORD_COLS = ["anon_student_id", "program", "course_code", "status", "grade", "attempt", "semester_taken"]

COURSE_RECORDS_SQL = """CREATE TABLE IF NOT EXISTS student_course_records (
    record_id INTEGER PRIMARY KEY AUTOINCREMENT,
    anon_student_id TEXT NOT NULL,
    program TEXT NOT NULL,
    course_code TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('passed','failed','in_progress','withdrawn')),
    grade TEXT DEFAULT '',
    attempt INTEGER NOT NULL DEFAULT 1,
    semester_taken INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL)"""


def _clean_course_row(program: str, course_code: str, status: str, grade: str, attempt: int, semester_taken: int):
    code = str(course_code or "").strip().upper()
    if not code:
        raise ValueError("Course code is required.")
    st_clean = str(status or "").strip().lower()
    if st_clean not in COURSE_STATUSES:
        raise ValueError(f"Status must be one of: {', '.join(COURSE_STATUSES)}.")
    g_clean = str(grade or "").strip().upper()
    if g_clean == "NAN":
        g_clean = ""
    if st_clean in ("in_progress", "withdrawn"):
        g_clean = ""
    elif st_clean == "failed" and not g_clean:
        g_clean = "F"
    if g_clean and g_clean not in COURSE_GRADES:
        raise ValueError(f"Unsupported grade '{g_clean}'. Use A+, A, A-, B+, B, B-, C+, C, C-, D+, D, F, or blank.")
    att = max(int(attempt or 1), 1)
    sem = max(min(int(semester_taken or 1), 12), 1)
    return code, program, st_clean, g_clean, att, sem


def list_course_records(conn, sid: str, program: str = "") -> pd.DataFrame:
    conn.execute(COURSE_RECORDS_SQL)
    if program:
        return _read_df(
            conn,
            "SELECT record_id, anon_student_id, program, course_code, status, grade, attempt, semester_taken, updated_at "
            "FROM student_course_records WHERE anon_student_id=? AND program=? ORDER BY semester_taken, course_code, attempt",
            (sid, program),
        )
    return _read_df(
        conn,
        "SELECT record_id, anon_student_id, program, course_code, status, grade, attempt, semester_taken, updated_at "
        "FROM student_course_records WHERE anon_student_id=? ORDER BY semester_taken, course_code, attempt",
        (sid,),
    )


def has_custom_course_records(conn, sid: str, program: str = "") -> bool:
    conn.execute(COURSE_RECORDS_SQL)
    if program:
        return conn.execute(
            "SELECT COUNT(*) FROM student_course_records WHERE anon_student_id=? AND program=?",
            (sid, program),
        ).fetchone()[0] > 0
    return conn.execute("SELECT COUNT(*) FROM student_course_records WHERE anon_student_id=?", (sid,)).fetchone()[0] > 0


def upsert_course_record(
    conn,
    sid: str,
    program: str,
    course_code: str,
    status: str,
    grade: str = "",
    attempt: int = 1,
    semester_taken: int = 1,
) -> None:
    conn.execute(COURSE_RECORDS_SQL)
    code, prog, st_clean, g_clean, att, sem = _clean_course_row(
        program, course_code, status, grade, attempt, semester_taken
    )
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    existing = conn.execute(
        "SELECT record_id FROM student_course_records WHERE anon_student_id=? AND course_code=? AND attempt=?",
        (sid, code, att),
    ).fetchone()
    if existing:
        conn.execute(
            "UPDATE student_course_records SET program=?, status=?, grade=?, semester_taken=?, updated_at=? "
            "WHERE record_id=?",
            (prog, st_clean, g_clean, sem, now, existing["record_id"]),
        )
    else:
        conn.execute(
            "INSERT INTO student_course_records (anon_student_id, program, course_code, status, grade, attempt, "
            "semester_taken, updated_at) VALUES (?,?,?,?,?,?,?,?)",
            (sid, prog, code, st_clean, g_clean, att, sem, now),
        )
    conn.commit()


def replace_course_records(conn, sid: str, program: str, rows: list) -> int:
    """Replace all saved course records for one student in this program with validated rows."""
    conn.execute(COURSE_RECORDS_SQL)
    cleaned = []
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    for r in rows:
        code, prog, st_clean, g_clean, att, sem = _clean_course_row(
            program,
            r.get("course_code", ""),
            r.get("status", "passed"),
            r.get("grade", ""),
            r.get("attempt", 1),
            r.get("semester_taken", 1),
        )
        cleaned.append((sid, prog, code, st_clean, g_clean, att, sem, now))
    conn.execute("DELETE FROM student_course_records WHERE anon_student_id=? AND program=?", (sid, program))
    if cleaned:
        conn.executemany(
            "INSERT INTO student_course_records (anon_student_id, program, course_code, status, grade, attempt, "
            "semester_taken, updated_at) VALUES (?,?,?,?,?,?,?,?)",
            cleaned,
        )
    conn.commit()
    return len(cleaned)


def delete_course_record(conn, record_id: int, sid: str) -> None:
    conn.execute(COURSE_RECORDS_SQL)
    conn.execute("DELETE FROM student_course_records WHERE record_id=? AND anon_student_id=?", (int(record_id), sid))
    conn.commit()


def clear_course_records(conn, sid: str, program: str = "") -> None:
    conn.execute(COURSE_RECORDS_SQL)
    if program:
        conn.execute("DELETE FROM student_course_records WHERE anon_student_id=? AND program=?", (sid, program))
    else:
        conn.execute("DELETE FROM student_course_records WHERE anon_student_id=?", (sid,))
    conn.commit()


def get_effective_student_records(conn, user: dict, target_student_id: str, demo_records: pd.DataFrame, program: str = "") -> pd.DataFrame:
    """Return a student's active academic records (saved personal records if present, else demo CSV for demo users).
    When `program` is provided, scopes records strictly to that MCS degree so switching EE/SE/IS never leaks old courses.
    Always enforces role-based privacy via check_access first.
    """
    check_access(user, target_student_id)
    if user["role"] == "advisor" and is_real_student_id(conn, target_student_id):
        raise AccessDenied("Access denied: advisor accounts may only view authorized demo students.")
    saved = list_course_records(conn, target_student_id, program=program)
    if not saved.empty:
        return saved[RECORD_COLS].reset_index(drop=True)
    if is_real_student_id(conn, target_student_id):
        return pd.DataFrame(columns=RECORD_COLS)
    if demo_records is None or demo_records.empty:
        return pd.DataFrame(columns=RECORD_COLS)
    sub = demo_records[demo_records.anon_student_id == target_student_id]
    if program and "program" in sub.columns:
        sub = sub[sub.program == program]
    return sub.reset_index(drop=True)
