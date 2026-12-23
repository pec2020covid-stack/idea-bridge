"""Custom FYP Idea Validator (Part 2 end-to-end):
Lets any MCS student type their OWN brand-new FYP idea (title, description, and editable skills)
and immediately get:
  1. Predicted research domain (from the trained arXiv domain classifier)
  2. Skill fit % against their Profile + additional skills
  3. Global & Pakistan Market Standard % + top Pakistani & Global employers
  4. Best-matched MCS professors (with supervised MCS FYP history)
  5. Similar past MCS FYPs (overlap / novelty check against the 5-year MCS archive)
  6. Better-fitting alternatives (Part 3 rescue, ranked by skills + market + topic)

Every score is transparent and deterministic; no score is a probability of approval or success.
"""
from collections import Counter

import pandas as pd

from src.data_loader import split_list
from src.domain_classifier import predict_domain
from src.faculty_matching import match_faculty
from src.job_hunting import extract_posting_skills
from src.market_engine import precompute_market_lookup, score_idea_market
from src.recommender import TfidfRanker, skill_overlap

EXAMPLE_CUSTOM_IDEAS = {
    "5G Beamforming Microstrip Patch Antenna Array (EE)": dict(
        title="5G mmWave Microstrip Patch Antenna Array with Beamforming",
        description=(
            "Design, simulate in HFSS/MATLAB, and fabricate a compact 28 GHz 4-element microstrip patch "
            "antenna array with phased-array beamforming for 5G wireless communications and MIMO testing. "
            "Evaluate return loss, gain, radiation pattern, and sidelobe suppression using VNA measurements."
        ),
    ),
    "Explainable Urdu-English Phishing & Scam Detector (IS)": dict(
        title="Explainable Urdu-English SMS and Banking Phishing Detection System",
        description=(
            "Build a Python machine learning and NLP pipeline using Hugging Face Transformers and SHAP "
            "explainability to detect Roman Urdu and English banking phishing messages in real time, "
            "exposed via a FastAPI backend and browser/mobile alert interface."
        ),
    ),
    "Smart Campus Solar Microgrid & Energy Monitor (EE / SE)": dict(
        title="IoT Smart Campus Solar PV Microgrid Monitoring and Load Forecasting",
        description=(
            "Use ESP32 microcontrollers, current/voltage sensors, MQTT, and a Python/React web dashboard "
            "to monitor campus solar PV generation and battery management status in real time, with "
            "time-series forecasting for peak load optimization."
        ),
    ),
}

ALT_MODES = (
    "Balanced (Skills + Market + Topic)",
    "Maximize Market Demand + Skills",
    "Closest to My Idea + Skills",
)


def _val(obj, attr, default=""):
    v = obj.get(attr, default) if isinstance(obj, (dict, pd.Series)) else getattr(obj, attr, default)
    return default if v is None or (isinstance(v, float) and pd.isna(v)) else str(v).strip()


def extract_custom_idea_skills(
    title: str,
    description: str,
    skills_df: pd.DataFrame,
    fyp_ideas_df: pd.DataFrame = None,
    idea_tfidf: TfidfRanker = None,
) -> dict:
    """Auto-detect catalog skills from title + description, with transparent fallback from top-3 similar ideas."""
    raw = f"{(title or '').strip()}. {(description or '').strip()}".strip(" .")
    if not raw or skills_df is None or skills_df.empty:
        return dict(exact_skills=[], suggested_skills=[], combined_skills=[])

    exact = [name for _, name in extract_posting_skills(raw, skills_df)]
    suggested = []
    if len(exact) < 2 and fyp_ideas_df is not None and not fyp_ideas_df.empty and idea_tfidf is not None:
        sims = idea_tfidf.scores(raw)
        top_idx = sorted(range(len(sims)), key=lambda i: -float(sims[i]))[:3]
        counts = Counter()
        for idx in top_idx:
            if float(sims[idx]) >= 0.04:
                for sk in split_list(_val(fyp_ideas_df.iloc[idx], "technical_skills")):
                    if sk not in exact:
                        counts[sk] += 1
        valid_names = set(skills_df.skill_name.tolist())
        suggested = [sk for sk, _ in counts.most_common(4) if sk in valid_names]

    combined = list(dict.fromkeys(exact + suggested))
    return dict(exact_skills=exact, suggested_skills=suggested, combined_skills=combined)


def overlap_label(similarity_pct: float) -> str:
    """Human-readable novelty check hint based on lexical similarity to a past MCS archive FYP."""
    if similarity_pct >= 40.0:
        return "High overlap — clarify novel contribution"
    if similarity_pct >= 20.0:
        return "Moderate overlap — compare scope & methodology"
    return "Low overlap — distinct angle"


def validate_custom_idea(
    title: str,
    description: str,
    required_skills: list,
    student_skill_names: list,
    skills_df: pd.DataFrame,
    market_domains_df: pd.DataFrame,
    market_live_skills_df: pd.DataFrame,
    fyp_ideas_df: pd.DataFrame,
    idea_tfidf: TfidfRanker,
    faculty_df: pd.DataFrame,
    faculty_tfidf: TfidfRanker,
    domain_model=None,
    alt_mode: str = ALT_MODES[0],
    top_similar: int = 4,
    top_alternatives: int = 4,
    top_professors: int = 3,
    precomputed_markets: dict = None,
) -> dict:
    """Validate a student's own custom FYP idea end-to-end."""
    title_clean = (title or "").strip()
    desc_clean = (description or "").strip()
    if not title_clean:
        return dict(ok=False, message="Enter a title for your FYP idea to run the validation.")

    req_list = list(dict.fromkeys(str(s).strip() for s in (required_skills or []) if str(s).strip()))
    req_str = "; ".join(req_list)
    full_text = f"{title_clean}. {desc_clean}".strip(" .")
    query_with_skills = f"{full_text}. {req_str}".strip(" .")

    # 1. Predicted research domain (trained arXiv domain classifier)
    domain_preds = predict_domain(domain_model, full_text, top_n=3) if domain_model is not None else []
    top_domain = domain_preds[0][0] if domain_preds else ""

    # 2. Skill fit against student's Profile + additional skills
    have, need = skill_overlap(req_str, student_skill_names or [])
    total_req = len(have) + len(need)
    skill_fit_pct = round(100.0 * len(have) / total_req, 1) if total_req else 0.0

    # 3. Global & Pakistan Market Standard (reuse lookup once across all 360 ideas)
    mk_lookup = (
        precompute_market_lookup(skills_df, market_domains_df, market_live_skills_df)
        if (market_domains_df is not None and not market_domains_df.empty and skills_df is not None and not skills_df.empty)
        else None
    )
    market = score_idea_market(
        req_str,
        skills_df,
        market_domains_df,
        market_live_skills_df,
        domain_hint=top_domain,
        _lookup=mk_lookup,
    )

    # 4. Best-matched MCS professors (Top k)
    prof_out = match_faculty(
        faculty_df,
        query_with_skills,
        "tfidf",
        tfidf_ranker=faculty_tfidf,
        top_k=top_professors,
    )
    professors = prof_out["results"]

    # 5. Similar past MCS FYPs (Overlap / Novelty Check) + 6. Better-fitting alternatives
    ideas = fyp_ideas_df.reset_index(drop=True)
    sims = idea_tfidf.scores(query_with_skills) if (idea_tfidf is not None and not ideas.empty) else []

    sim_rows = []
    alt_candidates = []
    for i, row in enumerate(ideas.itertuples(index=False)):
        iid = _val(row, "idea_id")
        sim_pct = round(float(sims[i]) * 100.0, 1) if len(sims) > i else 0.0
        if sim_pct > 0:
            sim_rows.append(dict(
                idx=i,
                idea_id=iid,
                title=_val(row, "title"),
                origin=_val(row, "origin"),
                mcs_program=_val(row, "mcs_program") or _val(row, "program"),
                archive_code=_val(row, "archive_code"),
                year=_val(row, "year"),
                supervisor=_val(row, "supervisor"),
                domain=_val(row, "domain"),
                similarity_pct=sim_pct,
                overlap_hint=overlap_label(sim_pct),
            ))

        h_i, n_i = skill_overlap(_val(row, "technical_skills"), student_skill_names or [])
        tot_i = len(h_i) + len(n_i)
        fit_i = round(100.0 * len(h_i) / tot_i, 1) if tot_i else 0.0
        mk_i = precomputed_markets.get(iid) if precomputed_markets else None
        if mk_i is None:
            mk_i = score_idea_market(
                _val(row, "technical_skills"),
                skills_df,
                market_domains_df,
                market_live_skills_df,
                domain_hint=_val(row, "domain"),
                _lookup=mk_lookup,
            )
        alt_candidates.append((i, fit_i, mk_i["combined_score"], mk_i, sim_pct))

    sim_rows.sort(key=lambda r: (-r["similarity_pct"], r["idea_id"]))
    similar_ideas = pd.DataFrame(sim_rows[:top_similar]) if sim_rows else pd.DataFrame(
        columns=["idx", "idea_id", "title", "origin", "mcs_program", "archive_code", "year",
                 "supervisor", "domain", "similarity_pct", "overlap_hint"]
    )
    archive_sims = [r["similarity_pct"] for r in sim_rows if r["origin"] == "MCS archive"]
    max_archive_sim = max(archive_sims) if archive_sims else 0.0

    # Rank better alternatives using the same 3 transparent priority modes
    max_s = max([x[4] for x in alt_candidates] + [0.1])

    def alt_rank_key(x):
        _, f, mk_sc, _, s = x
        s_norm = 100.0 * s / max_s
        if alt_mode == "Maximize Market Demand + Skills":
            return -(0.45 * f + 0.45 * mk_sc + 0.10 * s_norm)
        if alt_mode == "Closest to My Idea + Skills":
            return -(0.50 * f + 0.50 * s_norm)
        return -(0.40 * f + 0.30 * mk_sc + 0.30 * s_norm)

    alt_candidates.sort(key=alt_rank_key)
    better_raw = [
        x for x in alt_candidates
        if (x[1] > skill_fit_pct) or (x[1] >= skill_fit_pct and x[2] > market["combined_score"])
    ][:top_alternatives]

    alternatives = []
    for i, f, mk_sc, mk_i, s in better_raw:
        row = ideas.iloc[i]
        det = _val(row, "detailed_skills")
        alt_topic = f"{_val(row, 'title')}. {_val(row, 'domain')}. {_val(row, 'technical_skills')}. {det}"
        alt_profs = match_faculty(faculty_df, alt_topic, "tfidf", tfidf_ranker=faculty_tfidf, top_k=2)["results"]
        alternatives.append(dict(
            row=row,
            idea_id=_val(row, "idea_id"),
            title=_val(row, "title"),
            skill_fit_pct=f,
            fit_delta=round(f - skill_fit_pct, 1),
            market_score=mk_sc,
            market_delta=round(mk_sc - market["combined_score"], 1),
            market=mk_i,
            topic_similarity_pct=s,
            professors=alt_profs,
        ))

    return dict(
        ok=True,
        message="",
        title=title_clean,
        description=desc_clean,
        required_skills=req_list,
        domain_preds=domain_preds,
        top_domain=top_domain,
        have=have,
        need=need,
        skill_fit_pct=skill_fit_pct,
        market=market,
        professors=professors,
        similar_ideas=similar_ideas,
        max_archive_sim=max_archive_sim,
        novelty_hint=overlap_label(max_archive_sim) if archive_sims else "No close MCS archive match found",
        alternatives=alternatives,
    )
