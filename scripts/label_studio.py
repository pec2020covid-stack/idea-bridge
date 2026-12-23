"""Local Blind Human Labelling Studio for Idea Bridge (Flaw #4 Helper).

Run via:  start_labelling_studio.bat
     or:  streamlit run scripts/label_studio.py --server.port 8502

Strict academic-integrity design:
  - Reads ONLY results/labelling_sheet_labeller1.csv and results/labelling_sheet_labeller2.csv.
  - NEVER reveals retrieval method (TF-IDF / Embedding / Hybrid) or rank while labelling.
  - NEVER shows the other labeller's scores (only their completion count) so both labellers stay independent.
  - Saves atomically after every single click and unlocks 1-click metric + chart generation once both reach 130/130.
"""
import os
from pathlib import Path

import pandas as pd
import streamlit as st

import _path  # noqa: F401
from scripts.compute_metrics import METHOD_LABELS, run_evaluation_report
from src.data_loader import ROOT

st.set_page_config(page_title="Idea Bridge — Blind Labelling Studio", page_icon="🧪", layout="centered")

RESULTS_DIR = ROOT / "results"
SHEETS = {
    "Labeller 1": RESULTS_DIR / "labelling_sheet_labeller1.csv",
    "Labeller 2": RESULTS_DIR / "labelling_sheet_labeller2.csv",
}

st.markdown("""
<style>
.stApp { background: #FAF7F8; }
.query-box {
    background: linear-gradient(135deg, #6E162A 0%, #4A0D1B 100%);
    color: #FFFFFF;
    padding: 1.15rem 1.35rem;
    border-radius: 14px;
    margin-bottom: 1rem;
    box-shadow: 0 8px 22px rgba(74,13,27,0.18);
}
.query-label { font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.1em; color: #F5DEC0; font-weight: 700; }
.query-text { font-size: 1.35rem; font-weight: 700; margin-top: 0.25rem; line-height: 1.35; }
.idea-box {
    background: #FFFFFF;
    border: 1px solid #E5D6DB;
    border-radius: 14px;
    padding: 1.25rem 1.4rem;
    margin-bottom: 1rem;
    box-shadow: 0 4px 14px rgba(24,18,22,0.06);
}
.idea-title { font-size: 1.18rem; font-weight: 700; color: #1E1E24; margin-bottom: 0.55rem; }
.idea-desc { font-size: 0.96rem; color: #363640; line-height: 1.55; }
</style>
""", unsafe_allow_html=True)


def _load_sheet(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, dtype=str).fillna("")
    return df


def _save_sheet_atomic(df: pd.DataFrame, path: Path) -> None:
    tmp = path.with_suffix(".csv.tmp")
    df.to_csv(tmp, index=False)
    os.replace(tmp, path)


def _filled_mask(df: pd.DataFrame) -> pd.Series:
    return df["label"].astype(str).str.strip().isin(["0", "1", "2"])


def _first_unlabelled(df: pd.DataFrame) -> int:
    unlab = df.index[~_filled_mask(df)].tolist()
    return int(unlab[0]) if unlab else 0


st.title("🧪 Blind Human Evaluation Studio")
st.caption("Independent blind scoring for Idea Bridge FYP Recommender (Flaw #4). "
           "Algorithm names and ranks are hidden; Labeller 1 and Labeller 2 never see each other's scores.")

if not all(p.exists() for p in SHEETS.values()):
    st.error("Labelling sheets not found in `results/`. Run `python scripts/make_labelling_sheet.py` first.")
    st.stop()

# Choose active labeller
top1, top2 = st.columns([1.4, 2.6])
active_labeller = top1.radio("Who is labelling right now?", list(SHEETS), horizontal=True, key="studio_who")
other_labeller = "Labeller 2" if active_labeller == "Labeller 1" else "Labeller 1"

df_active = _load_sheet(SHEETS[active_labeller])
df_other = _load_sheet(SHEETS[other_labeller])
n_total = len(df_active)
n_done = int(_filled_mask(df_active).sum())
n_other_done = int(_filled_mask(df_other).sum())

with top2:
    st.metric(
        f"{active_labeller} progress",
        f"{n_done} / {n_total} ({round(100 * n_done / max(n_total, 1))}%)",
        f"{other_labeller}: {n_other_done} / {n_total} done (scores hidden)",
        delta_color="off",
    )
st.progress(n_done / max(n_total, 1))

# Reset row pointer when switching labellers
if st.session_state.get("studio_last_who") != active_labeller:
    st.session_state.studio_idx = _first_unlabelled(df_active)
    st.session_state.studio_last_who = active_labeller

idx = int(st.session_state.get("studio_idx", 0))
idx = max(0, min(n_total - 1, idx))

# Scoring rubric expander
with st.expander("📋 Scoring Rubric (0 / 1 / 2) — Quick Reference"):
    st.markdown(
        "- **`2` — Clearly Relevant:** Directly matches the student's topic/problem — a great FYP suggestion for this query.\n"
        "- **`1` — Partially Relevant:** Same broader area or useful related technology/skills, but not a direct match to the exact topic.\n"
        "- **`0` — Not Relevant:** Unrelated topic or wrong engineering problem."
    )

# Navigation controls
nav1, nav2, nav3, nav4 = st.columns([1.0, 1.0, 1.6, 1.4])
if nav1.button("← Prev", width="stretch", disabled=(idx == 0)):
    st.session_state.studio_idx = idx - 1
    st.rerun()
if nav2.button("Next →", width="stretch", disabled=(idx >= n_total - 1)):
    st.session_state.studio_idx = idx + 1
    st.rerun()
if nav3.button("⏭ Jump to next unlabelled", width="stretch"):
    st.session_state.studio_idx = _first_unlabelled(df_active)
    st.rerun()

jump_num = nav4.number_input(
    "Go to pair #", min_value=1, max_value=n_total, value=idx + 1, step=1, label_visibility="collapsed"
)
if int(jump_num) - 1 != idx:
    st.session_state.studio_idx = int(jump_num) - 1
    st.rerun()

row = df_active.iloc[idx]
cur_label = str(row["label"]).strip()
cur_badge = {
    "0": "Current score: **0 — Not Relevant**",
    "1": "Current score: **1 — Partially Relevant**",
    "2": "Current score: **2 — Clearly Relevant**",
}.get(cur_label, "Current score: *Not labelled yet*")

st.markdown(
    f"<div class='query-box'>"
    f"<div class='query-label'>Pair #{idx + 1} of {n_total} · Query {row['query_id']} (Blind — Method Hidden)</div>"
    f"<div class='query-text'>{row['query_text']}</div>"
    f"</div>",
    unsafe_allow_html=True,
)

st.markdown(
    f"<div class='idea-box'>"
    f"<div class='idea-title'>{row['title']}</div>"
    f"<div class='idea-desc'>{row['description']}</div>"
    f"</div>",
    unsafe_allow_html=True,
)
st.caption(f"Candidate ID: `{row['item_id']}` · {cur_badge}")


def _record_score(val: str):
    df_now = _load_sheet(SHEETS[active_labeller])
    df_now.at[idx, "label"] = val
    _save_sheet_atomic(df_now, SHEETS[active_labeller])
    # Advance to the next unlabelled pair after current index (or wrap to first unlabelled)
    remaining_after = [i for i in range(idx + 1, len(df_now)) if str(df_now.at[i, "label"]).strip() not in ("0", "1", "2")]
    if remaining_after:
        st.session_state.studio_idx = remaining_after[0]
    else:
        st.session_state.studio_idx = _first_unlabelled(df_now) if not _filled_mask(df_now).all() else min(idx + 1, len(df_now) - 1)


b0, b1, b2 = st.columns(3, gap="medium")
if b0.button("❌  0 — Not Relevant", key=f"btn_0_{idx}", width="stretch",
             type="primary" if cur_label == "0" else "secondary"):
    _record_score("0")
    st.rerun()
if b1.button("🟡  1 — Partially Relevant", key=f"btn_1_{idx}", width="stretch",
             type="primary" if cur_label == "1" else "secondary"):
    _record_score("1")
    st.rerun()
if b2.button("✅  2 — Clearly Relevant", key=f"btn_2_{idx}", width="stretch",
             type="primary" if cur_label == "2" else "secondary"):
    _record_score("2")
    st.rerun()

st.divider()
st.subheader("📊 Official Metrics & Viva Charts")
if n_done == n_total and n_other_done == n_total:
    st.success(f"Both **Labeller 1** and **Labeller 2** have completed all **{n_total} / {n_total}** blind pairs!")
    if st.button("🚀 Compute Official Precision@5, NDCG@5, Cohen's κ & Viva Chart", type="primary", width="stretch"):
        try:
            res = run_evaluation_report(RESULTS_DIR)
            st.session_state.eval_computed = res
            st.toast("Saved eval_summary.csv, eval_comparison.png, and eval_report.md!")
        except Exception as e:
            st.error(str(e))
    if st.session_state.get("eval_computed"):
        res = st.session_state.eval_computed
        ag = res["agreement"]
        m1, m2, m3 = st.columns(3)
        m1.metric("Pairs Judged", ag["n_pairs"])
        m2.metric("Exact Agreement", f"{ag['exact_agreement']:.3f}")
        m3.metric("Cohen's κ (Weighted)", f"{ag['cohen_kappa_weighted']:.3f}", ag["kappa_interpretation"], delta_color="off")
        st.dataframe(res["summary"], hide_index=True, width="stretch")
        if Path(res["chart_path"]).exists():
            st.image(str(res["chart_path"]), caption="Saved to results/eval_comparison.png — ready for your viva slides!")
        st.download_button("⬇️ Download Viva Evaluation Report (.md)", data=res["report_md"],
                           file_name="idea_bridge_eval_report.md", mime="text/markdown")
else:
    st.info(
        f"Waiting for both labellers to reach **{n_total} / {n_total}** before computing official metrics "
        f"(Labeller 1: **{int(_filled_mask(_load_sheet(SHEETS['Labeller 1'])).sum())}/{n_total}**, "
        f"Labeller 2: **{int(_filled_mask(_load_sheet(SHEETS['Labeller 2'])).sum())}/{n_total}**).  \n"
        "Remember: keep your scores completely independent until both finish!"
    )
