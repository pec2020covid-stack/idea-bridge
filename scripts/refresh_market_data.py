r"""CLI entrypoint to refresh data/market_live_skills.csv via official public JSON job APIs.

Run manually:
    python scripts\refresh_market_data.py             # refreshes if >24h old
    python scripts\refresh_market_data.py --force     # refreshes immediately

Automated daily by Windows Task Scheduler task 'IdeaBridgeMarketRefresh' (and automatically
on app startup when data is >24 hours old).
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.market_refresh import extract_skill_counts, refresh_live_market  # noqa: F401


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="refresh even if snapshot is less than 24h old")
    ap.add_argument("--max-age-hours", type=float, default=24.0, help="hours before snapshot is considered stale")
    args = ap.parse_args()

    res = refresh_live_market(force=args.force, max_age_hours=args.max_age_hours)
    print(res["message"])
    if res.get("warnings"):
        for w in res["warnings"]:
            print("  WARN:", w)
    if res.get("updated") and res.get("df") is not None:
        df = res["df"]
        print("\nTop 10 skills in live postings:")
        print(df[df.mention_count > 0].head(10)[["skill_name", "mention_count", "mention_pct"]].to_string(index=False))


if __name__ == "__main__":
    main()
