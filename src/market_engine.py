"""Transparent market-standard scoring (Global & Pakistan) grounded in curated public reports
and optional live job-posting API snapshots.

How an FYP idea's market score is computed (rule-based, fully explainable):
1. Each required catalog skill in the idea maps to its skill category in data/skills.csv.
   (Technical categories are used when present; Soft Skills is only used if no technical skill exists.)
2. Global Score   = mean of global_demand_score across the idea's mapped skills (0-100).
3. Pakistan Score = mean of pakistan_demand_score across the idea's mapped skills (0-100).
4. Market Standard = 0.5 * Global Score + 0.5 * Pakistan Score (0-100).
5. Top Pakistani & global companies are aggregated across those domains, prioritizing companies
   that hire across multiple skill areas of the project.

Every score is a relative industry demand index — NEVER a hiring probability or salary prediction.
"""
from collections import Counter

import pandas as pd

from src.data_loader import split_list


def demand_tier(score: float) -> str:
    if score >= 84:
        return "High Demand"
    if score >= 76:
        return "Strong Demand"
    if score >= 68:
        return "Moderate / Growing"
    return "Specialized Niche"


def _top_companies(col_values: list, limit: int = 8) -> list:
    counts = Counter()
    order = []
    for val in col_values:
        for company in split_list(val):
            if company.lower().startswith("all "):
                continue
            if company not in counts:
                order.append(company)
            counts[company] += 1
    order.sort(key=lambda c: -counts[c])
    return order[:limit]


def precompute_market_lookup(
    skills_df: pd.DataFrame,
    market_domains: pd.DataFrame,
    live_skills: pd.DataFrame = None,
) -> dict:
    """Build reusable lookup dicts once so scoring 360 catalog ideas takes ~100 ms instead of 1,900 ms."""
    sk_cat = dict(zip(skills_df.skill_name, skills_df.category))
    md_by_cat = market_domains.set_index("category").to_dict("index")
    live_map = {}
    live_meta = None
    if live_skills is not None and not live_skills.empty:
        for r in live_skills.itertuples():
            live_map[r.skill_name] = (int(r.mention_count), int(r.total_postings), float(r.mention_pct))
        first = live_skills.iloc[0]
        live_meta = dict(
            source_api=str(first.source_api),
            source_url=str(first.source_url),
            region=str(first.region),
            total_postings=int(first.total_postings),
            fetched_at=str(first.fetched_at),
        )
    return dict(sk_cat=sk_cat, md_by_cat=md_by_cat, live_map=live_map, live_meta=live_meta)


def score_idea_market(
    technical_skills: str,
    skills_df: pd.DataFrame,
    market_domains: pd.DataFrame,
    live_skills: pd.DataFrame = None,
    domain_hint: str = "",
    _lookup: dict = None,
) -> dict:
    """Compute transparent Global & Pakistan market-standard metrics for one FYP idea."""
    empty = dict(
        global_score=0.0,
        pakistan_score=0.0,
        combined_score=0.0,
        tier="Unrated",
        pakistan_companies=[],
        global_companies=[],
        pakistan_hubs=[],
        target_roles=[],
        breakdown=pd.DataFrame(),
        live_summary=None,
        sources=[],
        last_updated="",
        message="No mapped catalog skills found for market scoring.",
    )
    if _lookup is None:
        if market_domains is None or market_domains.empty or skills_df is None or skills_df.empty:
            return empty
        _lookup = precompute_market_lookup(skills_df, market_domains, live_skills)

    sk_cat = _lookup["sk_cat"]
    md_by_cat = _lookup["md_by_cat"]
    live_map = _lookup["live_map"]
    live_meta = _lookup["live_meta"]

    skill_list = split_list(technical_skills)
    matched = [(s, sk_cat[s]) for s in skill_list if s in sk_cat and sk_cat[s] in md_by_cat]
    tech_only = [(s, c) for s, c in matched if c != "Soft Skills"]
    used = tech_only or matched

    # Fallback: if an idea had no catalog skills, try matching its domain label to a category
    if not used and domain_hint:
        low = domain_hint.lower()
        for cat in md_by_cat:
            if any(tok in low for tok in cat.lower().replace(",", " ").split() if len(tok) > 3):
                used.append((cat, cat))
    if not used:
        return empty

    rows = []
    g_scores, p_scores = [], []
    pk_lists, gl_lists, hub_lists, role_lists = [], [], [], []
    sources = []
    dates = []

    for sk, cat in used:
        m = md_by_cat[cat]
        gs = float(m["global_demand_score"])
        ps = float(m["pakistan_demand_score"])
        g_scores.append(gs)
        p_scores.append(ps)
        pk_lists.append(m["pakistan_companies"])
        gl_lists.append(m["global_companies"])
        hub_lists.append(m["pakistan_hubs"])
        role_lists.append(m["target_roles"])
        for src in split_list(m["sources"]):
            if src not in sources:
                sources.append(src)
        if m.get("last_updated"):
            dates.append(str(m["last_updated"]))
        lm = live_map.get(sk)
        rows.append(
            dict(
                skill=sk,
                domain=cat,
                global_score=gs,
                global_trend=m["global_trend"],
                pakistan_score=ps,
                pakistan_trend=m["pakistan_trend"],
                live_postings=f"{lm[0]} ({lm[2]}%)" if lm else "-",
                top_pakistan_companies="; ".join(split_list(m["pakistan_companies"])[:4]),
            )
        )

    g_avg = round(sum(g_scores) / len(g_scores), 1)
    p_avg = round(sum(p_scores) / len(p_scores), 1)
    comb = round(0.5 * g_avg + 0.5 * p_avg, 1)

    live_summary = None
    if live_meta:
        hits = [(s, live_map[s][0], live_map[s][2]) for s, _ in used if s in live_map and live_map[s][0] > 0]
        live_summary = dict(live_meta, matched_skills=hits)

    return dict(
        global_score=g_avg,
        pakistan_score=p_avg,
        combined_score=comb,
        tier=demand_tier(comb),
        pakistan_companies=_top_companies(pk_lists, limit=8),
        global_companies=_top_companies(gl_lists, limit=6),
        pakistan_hubs=_top_companies(hub_lists, limit=4),
        target_roles=_top_companies(role_lists, limit=5),
        breakdown=pd.DataFrame(rows),
        live_summary=live_summary,
        sources=sources,
        last_updated=max(dates) if dates else "",
        message="",
    )


def score_role_market(
    role_weights: pd.DataFrame,
    skills_df: pd.DataFrame,
    market_domains: pd.DataFrame,
    live_skills: pd.DataFrame = None,
) -> dict:
    """Importance-weighted Global & Pakistan market demand + hiring companies for one career role."""
    if role_weights is None or role_weights.empty or market_domains is None or market_domains.empty:
        return dict(global_score=0.0, pakistan_score=0.0, combined_score=0.0, tier="Unrated",
                    pakistan_companies=[], global_companies=[], sources=[], last_updated="", live_hits=[])

    sk_cat = dict(zip(skills_df.skill_id, skills_df.category))
    md_by_cat = market_domains.set_index("category").to_dict("index")
    g_num = p_num = den = 0.0
    pk_lists, gl_lists, sources, dates = [], [], [], []
    for r in role_weights.itertuples():
        cat = sk_cat.get(r.skill_id)
        if not cat or cat not in md_by_cat:
            continue
        w = float(r.importance)
        m = md_by_cat[cat]
        g_num += w * float(m["global_demand_score"])
        p_num += w * float(m["pakistan_demand_score"])
        den += w
        if w >= 0.6 and cat != "Soft Skills":
            pk_lists.append(m["pakistan_companies"])
            gl_lists.append(m["global_companies"])
        for src in split_list(m["sources"]):
            if src not in sources:
                sources.append(src)
        if m.get("last_updated"):
            dates.append(str(m["last_updated"]))
    if den == 0:
        return dict(global_score=0.0, pakistan_score=0.0, combined_score=0.0, tier="Unrated",
                    pakistan_companies=[], global_companies=[], sources=[], last_updated="", live_hits=[])

    g_avg = round(g_num / den, 1)
    p_avg = round(p_num / den, 1)
    comb = round(0.5 * g_avg + 0.5 * p_avg, 1)

    live_hits = []
    if live_skills is not None and not live_skills.empty:
        lmap = {r.skill_name: (int(r.mention_count), float(r.mention_pct)) for r in live_skills.itertuples()}
        for r in role_weights.itertuples():
            if r.skill_name in lmap and lmap[r.skill_name][0] > 0:
                live_hits.append((r.skill_name, lmap[r.skill_name][0], lmap[r.skill_name][1]))
        live_hits.sort(key=lambda x: -x[1])

    return dict(
        global_score=g_avg,
        pakistan_score=p_avg,
        combined_score=comb,
        tier=demand_tier(comb),
        pakistan_companies=_top_companies(pk_lists, limit=8),
        global_companies=_top_companies(gl_lists, limit=6),
        sources=sources,
        last_updated=max(dates) if dates else "",
        live_hits=live_hits,
    )
