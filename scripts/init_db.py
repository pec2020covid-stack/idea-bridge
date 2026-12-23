"""Step: create pathfinder.db (SQLite) and load the demo users, profiles and skills.

Run from the project root:   python scripts/init_db.py          (keeps existing saved items)
                             python scripts/init_db.py --reset  (deletes and rebuilds the database)
"""
import sys

import _path  # noqa: F401
from src.data_loader import DB_PATH
from src.database import connect, init_db, list_users

init_db(reset="--reset" in sys.argv)
conn = connect()
print(f"Database ready at {DB_PATH}")
print(list_users(conn).to_string(index=False))
