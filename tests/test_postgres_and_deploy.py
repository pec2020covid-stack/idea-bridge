"""Tests for dual PostgreSQL/SQLite backend, production locks, cloud assets, and deployment configs."""
from pathlib import Path

from src import database as db
from src.admin_catalog import (
    HIDE_DEMO_ADMIN_ENV,
    HIDE_DEMO_USERS_ENV,
    hide_demo_admin_enabled,
    hide_demo_users_enabled,
)
from src.data_loader import ROOT


def test_normalize_database_url():
    assert db.normalize_database_url("") == ""
    assert db.normalize_database_url("  postgres://u:p@host/db?sslmode=require  ") == (
        "postgresql://u:p@host/db?sslmode=require"
    )
    assert db.normalize_database_url("postgresql://u:p@host/db") == "postgresql://u:p@host/db"


def test_translate_sql_to_pg_ddl_and_placeholders():
    for ddl in (db.SCHEMA, db.CUSTOM_SKILLS_SQL, db.JOB_APPS_SQL, db.COURSE_RECORDS_SQL, db.USER_AUTH_SQL):
        pg = db.translate_sql_to_pg(ddl)
        assert "AUTOINCREMENT" not in pg.upper()
    assert "SERIAL PRIMARY KEY" in db.translate_sql_to_pg(db.JOB_APPS_SQL)
    assert "SERIAL PRIMARY KEY" in db.translate_sql_to_pg(db.COURSE_RECORDS_SQL)

    # Question marks inside string literals must NOT be replaced
    q = "SELECT * FROM users WHERE username=? AND note='what? don''t?'"
    assert db.translate_sql_to_pg(q) == "SELECT * FROM users WHERE username=%s AND note='what? don''t?'"


def test_translate_sql_to_pg_upserts_and_aggregates():
    ign = db.translate_sql_to_pg("INSERT OR IGNORE INTO users VALUES (?,?,?,?)")
    assert ign == "INSERT INTO users VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING"

    pc = db.translate_sql_to_pg("INSERT OR REPLACE INTO paper_cache VALUES (?,?,?,?)")
    assert "ON CONFLICT (query) DO UPDATE SET" in pc
    assert pc.count("%s") == 4

    cs = db.translate_sql_to_pg("INSERT OR REPLACE INTO custom_skills VALUES (?,?,?,?,?,?)")
    assert "ON CONFLICT (anon_student_id, skill_text) DO UPDATE SET" in cs
    assert cs.count("%s") == 6

    agg = db.translate_sql_to_pg(
        "SELECT ROUND(AVG(n),1) FROM (SELECT COUNT(*) n FROM student_skills GROUP BY anon_student_id)"
    )
    assert "::numeric" in agg
    assert "AS sub" in agg


def test_dual_row_and_backend_labels(tmp_path):
    row = db._DualRow(["user_id", "role"], ("U01", "student"))
    assert row[0] == "U01"
    assert row["role"] == "student"
    assert dict(row) == {"user_id": "U01", "role": "student"}
    assert list(row.keys()) == ["user_id", "role"]
    assert len(row) == 2

    sq_path = tmp_path / "t.db"
    db.init_db(sq_path)
    conn = db.connect(sq_path)
    try:
        assert not db.is_postgres(conn)
        assert "SQLite" in db.database_backend_label(conn)
    finally:
        conn.close()

    class _FakePg:
        backend = "postgres"

    assert db.is_postgres(_FakePg())
    assert "PostgreSQL" in db.database_backend_label(_FakePg())


def test_pg_conn_auto_reconnects_on_dropped_connection():
    class OperationalError(Exception):
        pass

    calls = {"opens": 0, "execs": 0}

    class FakeCursor:
        description = [("cnt",)]
        rowcount = 1

        def execute(self, sql, params=None):
            calls["execs"] += 1
            if calls["execs"] == 1:
                raise OperationalError("server closed the connection unexpectedly")

        def fetchone(self):
            return (42,)

        def fetchall(self):
            return [(42,)]

    class FakeRaw:
        closed = 0

        def cursor(self):
            return FakeCursor()

        def commit(self):
            pass

        def rollback(self):
            pass

        def close(self):
            self.closed = 1

    pg = db._PgConn.__new__(db._PgConn)
    pg.dsn = "postgresql://u:p@host/db"
    pg._ensured_ddl = set()

    def fake_open():
        calls["opens"] += 1
        return "psycopg2", FakeRaw()

    pg._open = fake_open
    pg._driver, pg._raw = fake_open()

    res = pg.execute("SELECT COUNT(*) FROM users WHERE role=?", ("student",)).fetchone()
    assert res[0] == 42
    assert calls["opens"] == 2
    assert calls["execs"] == 2


def test_production_demo_and_admin_flags(monkeypatch):
    monkeypatch.delenv(HIDE_DEMO_ADMIN_ENV, raising=False)
    monkeypatch.delenv(HIDE_DEMO_USERS_ENV, raising=False)
    assert not hide_demo_admin_enabled()
    assert not hide_demo_users_enabled()
    assert hide_demo_admin_enabled("1")
    assert hide_demo_users_enabled("true")
    monkeypatch.setenv(HIDE_DEMO_USERS_ENV, "yes")
    assert hide_demo_users_enabled()


def test_deployment_files_and_web_assets_exist():
    req = (ROOT / "requirements.txt").read_text(encoding="utf-8")
    assert "streamlit>=1.57" in req
    assert "psycopg2-binary>=2.9" in req
    assert "Pillow>=10.0" in req

    sec_ex = ROOT / ".streamlit" / "secrets.toml.example"
    assert sec_ex.exists()
    sec_txt = sec_ex.read_text(encoding="utf-8")
    for key in ("DATABASE_URL", "IDEA_BRIDGE_ADMIN_PASSWORD", "IDEA_BRIDGE_HIDE_DEMO_ADMIN", "GOOGLE_CLIENT_ID"):
        assert key in sec_txt

    gi = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert ".streamlit/secrets.toml" in gi
    assert "private_data/*" in gi

    wf = ROOT / ".github" / "workflows" / "refresh_market.yml"
    assert wf.exists()
    wf_txt = wf.read_text(encoding="utf-8")
    assert "cron:" in wf_txt
    assert "workflow_dispatch:" in wf_txt
    assert "refresh_market_data.py" in wf_txt
    assert "validate_data.py" in wf_txt

    dep = ROOT / "DEPLOYMENT.md"
    assert dep.exists()
    assert "DATABASE_URL" in dep.read_text(encoding="utf-8")

    # Verify optimized web assets are lightweight for smooth page loads
    bg_web = Path(ROOT / "assets" / "campus_bg_web.jpg")
    logo_web = Path(ROOT / "assets" / "logo_web.jpg")
    assert bg_web.exists() and bg_web.stat().st_size < 200_000
    assert logo_web.exists() and logo_web.stat().st_size < 30_000


def test_google_oauth_signed_csrf_state():
    from src.google_auth import make_oauth_state, verify_oauth_state

    cfg = {"client_id": "cid", "client_secret": "super-secret-key", "redirect_uri": "https://app.example.com"}
    st_tok = make_oauth_state(cfg, now=1_700_000_000)
    assert verify_oauth_state(cfg, st_tok, now=1_700_000_120)
    # Expired token (>10 min) must fail
    assert not verify_oauth_state(cfg, st_tok, now=1_700_000_900)
    # Tampered signature or wrong secret must fail
    assert not verify_oauth_state(cfg, st_tok[:-1] + ("0" if st_tok[-1] != "0" else "1"), now=1_700_000_120)
    assert not verify_oauth_state({"client_secret": "other-secret"}, st_tok, now=1_700_000_120)
    assert not verify_oauth_state(cfg, "forged-state", now=1_700_000_120)

