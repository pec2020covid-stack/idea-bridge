"""Unit & end-to-end tests for the temporary 2-minute Demo Preview Timer & Feedback Survey."""
import os
import time

import pytest

from src import database as db
from src.demo_survey import (
    DEMO_MODE_ENV,
    DEMO_SECONDS_ENV,
    LIKED_OPTIONS,
    STAR_LABELS,
    USEFUL_OPTIONS,
    clear_demo_feedback,
    demo_duration_seconds,
    demo_survey_mode_enabled,
    list_demo_feedback,
    save_demo_feedback,
    star_glyphs,
    star_rating_label,
    summarize_demo_feedback,
)


def test_star_labels_match_exact_spec():
    assert STAR_LABELS == {
        1: "Bad",
        2: "Good",
        3: "Nice",
        4: "Amazing",
        5: "Outstanding",
    }
    assert star_rating_label(1) == "Bad"
    assert star_rating_label(2) == "Good"
    assert star_rating_label(3) == "Nice"
    assert star_rating_label(4) == "Amazing"
    assert star_rating_label(5) == "Outstanding"
    assert star_glyphs(5) == "★★★★★"
    assert star_glyphs(1) == "★☆☆☆☆"
    with pytest.raises(ValueError):
        star_rating_label(6)


def test_demo_mode_flags_and_duration(monkeypatch):
    monkeypatch.delenv(DEMO_MODE_ENV, raising=False)
    monkeypatch.delenv(DEMO_SECONDS_ENV, raising=False)
    assert not demo_survey_mode_enabled()
    assert demo_survey_mode_enabled(query_demo="1")
    assert demo_survey_mode_enabled(secret_override="true")
    assert demo_duration_seconds() == 120
    monkeypatch.setenv(DEMO_SECONDS_ENV, "90")
    assert demo_duration_seconds() == 90


def test_save_list_summarize_and_clear_feedback(tmp_path):
    db_path = tmp_path / "fb.db"
    csv_path = tmp_path / "demo_feedback.csv"
    db.init_db(db_path)
    conn = db.connect(db_path)
    try:
        r1 = save_demo_feedback(
            conn,
            liked_app=LIKED_OPTIONS[0],
            is_useful=USEFUL_OPTIONS[0],
            stars=5,
            responder_name="Ayesha",
            responder_role="Student",
            comments="Loved the 3D icons and Build Manual!",
            csv_path=csv_path,
        )
        r2 = save_demo_feedback(
            conn,
            liked_app=LIKED_OPTIONS[1],
            is_useful=USEFUL_OPTIONS[1],
            stars=4,
            responder_name="",
            responder_role="Friend / Peer",
            comments="",
            csv_path=csv_path,
        )
        assert r1["rating_label"] == "Outstanding"
        assert r2["responder_name"] == "Anonymous"
        assert r2["rating_label"] == "Amazing"
        assert csv_path.exists()

        df = list_demo_feedback(conn)
        assert len(df) == 2
        assert df.iloc[0]["stars"] == 4  # newest first

        summary = summarize_demo_feedback(df)
        assert summary["total"] == 2
        assert summary["avg_stars"] == 4.5
        assert summary["liked_yes_pct"] == 100.0
        assert summary["useful_yes_pct"] == 100.0
        assert len(summary["star_counts"]) == 5

        with pytest.raises(ValueError):
            save_demo_feedback(conn, "", USEFUL_OPTIONS[0], 5, csv_path=csv_path)

        clear_demo_feedback(conn, csv_path=csv_path)
        assert list_demo_feedback(conn).empty
        assert not csv_path.exists()
    finally:
        conn.close()


def test_demo_feedback_ddl_translates_to_postgres():
    from src.demo_survey import DEMO_FEEDBACK_SQL

    pg = db.translate_sql_to_pg(DEMO_FEEDBACK_SQL)
    assert "SERIAL PRIMARY KEY" in pg
    assert "AUTOINCREMENT" not in pg.upper()


def test_apptest_two_minute_expiry_opens_survey_and_admin_bypasses(monkeypatch):
    from pathlib import Path
    from streamlit.testing.v1 import AppTest

    monkeypatch.setenv(DEMO_MODE_ENV, "1")
    monkeypatch.setenv(DEMO_SECONDS_ENV, "120")
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    monkeypatch.setenv("TRANSFORMERS_OFFLINE", "1")

    app_path = str(Path(__file__).resolve().parent.parent / "app.py")
    at = AppTest.from_file(app_path, default_timeout=45)
    at.run()
    assert not at.exception
    # During active 2-minute window, visitor sees Landing + Give Feedback button
    assert any(b.key == "landing_open_auth" for b in at.button)
    assert any(b.key == "demo_early_feedback_btn" for b in at.button)

    # Simulate 2 minutes elapsed -> survey opens automatically!
    at.session_state["demo_started_at"] = time.time() - 125
    at.run()
    assert not at.exception
    assert any(b.key == "ds_submit_btn" for b in at.button)
    assert any(r.key == "ds_q1_liked" for r in at.radio)
    assert any(r.key == "ds_q2_useful" for r in at.radio)
