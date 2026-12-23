"""Step: check every CSV for missing columns, duplicates and broken references.

Run from the project root:   python scripts/validate_data.py
"""
import _path  # noqa: F401
from src.data_loader import REQUIRED_COLUMNS, load_csv, validate_catalogs

print("Checking data/ ...\n")
for name in REQUIRED_COLUMNS:
    try:
        df = load_csv(name)
        print(f"  OK  {name + '.csv':28s} {len(df):5d} rows")
    except Exception as e:
        print(f"  !!  {name + '.csv':28s} {e}")
problems = validate_catalogs()
print()
if problems:
    print(f"Found {len(problems)} problem(s):")
    for p in problems:
        print("  -", p)
    raise SystemExit(1)
print("All catalogs passed validation.")
