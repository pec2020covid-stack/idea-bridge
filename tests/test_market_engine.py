"""Tests for the Global & Pakistan market-standard engine and live skill-mention counter."""
from datetime import datetime, timedelta

import pandas as pd

from src.market_engine import demand_tier, score_idea_market, score_role_market
from src.market_refresh import extract_skill_counts, is_snapshot_stale, refresh_live_market

SKILLS = pd.DataFrame([
    dict(skill_id="S1", skill_name="Python", category="Programming", description=""),
    dict(skill_id="S2", skill_name="Deep learning (PyTorch/TensorFlow)", category="Machine Learning and AI", description=""),
    dict(skill_id="S3", skill_name="Java", category="Programming", description=""),
    dict(skill_id="S4", skill_name="C/C++", category="Programming", description=""),
    dict(skill_id="S5", skill_name="Teamwork", category="Soft Skills", description=""),
])

MARKET = pd.DataFrame([
    dict(category="Programming", global_demand_score=88, global_trend="High Growth",
         pakistan_demand_score=90, pakistan_trend="High Growth",
         pakistan_companies="Systems Limited; 10Pearls", pakistan_hubs="Lahore; Islamabad/Rawalpindi",
         global_companies="Google; Microsoft", target_roles="Software Engineer",
         sources="Stack Overflow 2025", source_url="https://survey.stackoverflow.co/2025/", last_updated="2026-12-07"),
    dict(category="Machine Learning and AI", global_demand_score=94, global_trend="Rapid Growth",
         pakistan_demand_score=86, pakistan_trend="Rapid Growth",
         pakistan_companies="10Pearls; Arbisoft; Motive", pakistan_hubs="Islamabad/Rawalpindi; Lahore",
         global_companies="NVIDIA; OpenAI", target_roles="ML Engineer",
         sources="WEF 2025", source_url="https://www.weforum.org/", last_updated="2026-12-07"),
    dict(category="Soft Skills", global_demand_score=80, global_trend="High Growth",
         pakistan_demand_score=80, pakistan_trend="High Growth",
         pakistan_companies="All major firms", pakistan_hubs="Lahore",
         global_companies="All global firms", target_roles="All",
         sources="WEF 2025", source_url="https://www.weforum.org/", last_updated="2026-12-07"),
])


def test_score_idea_market_worked_example():
    # Python (88, 90) + Deep learning (94, 86); Teamwork (Soft Skills) excluded because technical skills exist.
    # Global = (88 + 94)/2 = 91.0, Pakistan = (90 + 86)/2 = 88.0, Combined = 89.5 -> High Demand
    mk = score_idea_market("Python; Deep learning (PyTorch/TensorFlow); Teamwork", SKILLS, MARKET)
    assert mk["global_score"] == 91.0
    assert mk["pakistan_score"] == 88.0
    assert mk["combined_score"] == 89.5
    assert mk["tier"] == "High Demand"
    # 10Pearls appears in BOTH domains so it ranks #1
    assert mk["pakistan_companies"][0] == "10Pearls"
    assert len(mk["breakdown"]) == 2


def test_score_idea_market_empty_returns_safe_default():
    mk = score_idea_market("", SKILLS, MARKET)
    assert mk["combined_score"] == 0.0 and mk["tier"] == "Unrated" and mk["message"]


def test_score_role_market_weighted():
    rw = pd.DataFrame([
        dict(skill_id="S1", skill_name="Python", importance=1.0),
        dict(skill_id="S2", skill_name="Deep learning (PyTorch/TensorFlow)", importance=1.0),
    ])
    rm = score_role_market(rw, SKILLS, MARKET)
    assert rm["global_score"] == 91.0 and rm["pakistan_score"] == 88.0 and rm["combined_score"] == 89.5
    assert demand_tier(rm["combined_score"]) == "High Demand"


def test_live_skill_extraction_respects_word_boundaries():
    postings = [
        "We need a JavaScript and Python developer with C++ experience.",
        "Hiring Java and PyTorch engineers.",
    ]
    df = extract_skill_counts(postings, SKILLS).set_index("skill_name")
    assert df.loc["Java", "mention_count"] == 1          # NOT matched inside JavaScript!
    assert df.loc["Python", "mention_count"] == 1
    assert df.loc["C/C++", "mention_count"] == 1
    assert df.loc["Deep learning (PyTorch/TensorFlow)", "mention_count"] == 1


def test_snapshot_staleness_and_skip_when_fresh(tmp_path):
    f = tmp_path / "live.csv"
    assert is_snapshot_stale(f) is True
    now = datetime(2026, 12, 7, 10, 0)
    pd.DataFrame([dict(skill_id="S1", skill_name="Python", mention_count=10, total_postings=100,
                       mention_pct=10.0, source_api="Test", source_url="", region="Global",
                       fetched_at=now.strftime("%Y-%m-%d %H:%M"))]).to_csv(f, index=False)
    assert is_snapshot_stale(f, max_age_hours=24, now=now + timedelta(hours=5)) is False
    assert is_snapshot_stale(f, max_age_hours=24, now=now + timedelta(hours=25)) is True
    res = refresh_live_market(force=False, max_age_hours=24 * 3650, out_file=f)
    assert res["ok"] is True and res["updated"] is False
