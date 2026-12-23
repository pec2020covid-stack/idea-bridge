from pathlib import Path

import pandas as pd
import pytest

from src import database as db
from src.data_loader import DataError, load_csv, validate_catalogs


def test_catalogs_are_valid():
    """Checks YOUR current data/ folder - if this fails, run scripts/validate_data.py to see why."""
    assert validate_catalogs() == []


def test_missing_and_empty_csv_give_clear_errors(tmp_path):
    with pytest.raises(DataError, match="Missing file"):
        load_csv("skills", tmp_path)
    (tmp_path / "skills.csv").write_text("")
    with pytest.raises(DataError, match="empty"):
        load_csv("skills", tmp_path)
    (tmp_path / "skills.csv").write_text("skill_id,skill_name,category,description\n")
    with pytest.raises(DataError, match="no rows"):
        load_csv("skills", tmp_path)


def test_role_restrictions():
    student = dict(role="student", anon_student_id="EE001")
    db.check_access(student, "EE001")
    with pytest.raises(db.AccessDenied):
        db.check_access(student, "EE002")
    db.check_access(dict(role="advisor", anon_student_id=""), "EE002")
    with pytest.raises(db.AccessDenied):
        db.check_access(dict(role="admin", anon_student_id=""), "EE001")


def test_saved_items_persist_after_reconnect(tmp_path):
    p = tmp_path / "t.db"
    db.init_db(p, data_dir=Path(__file__).resolve().parent / "fixtures")
    c = db.connect(p)
    assert db.save_item(c, "U01", "idea", "F01", "x") is True
    assert db.save_item(c, "U01", "idea", "F01", "x") is False   # no duplicates
    c.close()
    assert len(db.list_saved(db.connect(p), "U01")) == 1
