"""Temporary 2-Minute Demo Preview Timer & Google-Forms-Style Feedback Survey.

Designed to be 100% cleanly removable later:
- Activate via environment variable / Streamlit secret `IDEA_BRIDGE_DEMO_SURVEY_MODE=1`
  OR by sharing a link with `?demo=1`.
- Duration defaults to 120 seconds (2 minutes), overridable via `IDEA_BRIDGE_DEMO_SECONDS`.
- Responses are stored persistently in SQLite / PostgreSQL (`demo_feedback` table)
  AND mirrored automatically to `results/demo_feedback_responses.csv` for Excel / Google Sheets.
- Admin accounts bypass the timer and can view the live Google-Forms-style Responses Dashboard.
"""
import html
import os
import time
from datetime import datetime
from pathlib import Path

import pandas as pd

from src import database as db
from src.data_loader import ROOT

DEMO_MODE_ENV = "IDEA_BRIDGE_DEMO_SURVEY_MODE"
DEMO_SECONDS_ENV = "IDEA_BRIDGE_DEMO_SECONDS"
DEFAULT_DEMO_SECONDS = 120
FEEDBACK_CSV = ROOT / "results" / "demo_feedback_responses.csv"

LIKED_OPTIONS = (
    "Yes, loved it!",
    "Yes, it's good",
    "Somewhat",
    "No",
)

USEFUL_OPTIONS = (
    "Yes, very useful",
    "Yes, useful",
    "Somewhat useful",
    "Not useful",
)

STAR_LABELS = {
    1: "Bad",
    2: "Good",
    3: "Nice",
    4: "Amazing",
    5: "Outstanding",
}

ROLE_OPTIONS = (
    "Student",
    "Friend / Peer",
    "Faculty / Teacher",
    "Other",
)

DEMO_FEEDBACK_SQL = """CREATE TABLE IF NOT EXISTS demo_feedback (
    feedback_id INTEGER PRIMARY KEY AUTOINCREMENT,
    submitted_at TEXT NOT NULL,
    responder_name TEXT DEFAULT '',
    responder_role TEXT DEFAULT '',
    liked_app TEXT NOT NULL,
    is_useful TEXT NOT NULL,
    stars INTEGER NOT NULL CHECK(stars BETWEEN 1 AND 5),
    rating_label TEXT NOT NULL,
    comments TEXT DEFAULT '',
    session_seconds INTEGER DEFAULT 120
)"""


def demo_survey_mode_enabled(secret_override: str = "", query_demo: str = "") -> bool:
    """Return True when 2-minute demo preview + feedback survey mode is active."""
    q = str(query_demo or "").strip().lower()
    if q in ("1", "true", "yes"):
        return True
    val = (secret_override or os.environ.get(DEMO_MODE_ENV, "")).strip().lower()
    return val in ("1", "true", "yes")


def demo_duration_seconds(secret_override: str = "") -> int:
    raw = (secret_override or os.environ.get(DEMO_SECONDS_ENV, "")).strip()
    try:
        secs = int(raw)
        return max(10, min(secs, 3600))
    except (TypeError, ValueError):
        return DEFAULT_DEMO_SECONDS


def star_rating_label(stars: int) -> str:
    s = int(stars)
    if s not in STAR_LABELS:
        raise ValueError("Star rating must be between 1 and 5.")
    return STAR_LABELS[s]


def star_glyphs(stars: int) -> str:
    s = max(1, min(5, int(stars)))
    return ("★" * s) + ("☆" * (5 - s))


def ensure_feedback_table(conn) -> None:
    conn.execute(DEMO_FEEDBACK_SQL)


def save_demo_feedback(
    conn,
    liked_app: str,
    is_useful: str,
    stars: int,
    responder_name: str = "",
    responder_role: str = "",
    comments: str = "",
    session_seconds: int = DEFAULT_DEMO_SECONDS,
    csv_path: Path = FEEDBACK_CSV,
) -> dict:
    """Validate and save one feedback response to DB + mirror to CSV."""
    liked = str(liked_app or "").strip()
    useful = str(is_useful or "").strip()
    if liked not in LIKED_OPTIONS:
        raise ValueError("Please answer Question 1 (Did you like the app?).")
    if useful not in USEFUL_OPTIONS:
        raise ValueError("Please answer Question 2 (Is this useful?).")
    try:
        stars_int = int(stars)
    except (TypeError, ValueError) as exc:
        raise ValueError("Please select a star rating from 1 to 5 stars.") from exc
    label = star_rating_label(stars_int)

    name_clean = str(responder_name or "").strip()[:80] or "Anonymous"
    role_clean = str(responder_role or "").strip()[:40] or "Student"
    notes_clean = str(comments or "").strip()[:1000]
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    ensure_feedback_table(conn)
    conn.execute(
        "INSERT INTO demo_feedback (submitted_at, responder_name, responder_role, liked_app, is_useful, "
        "stars, rating_label, comments, session_seconds) VALUES (?,?,?,?,?,?,?,?,?)",
        (now, name_clean, role_clean, liked, useful, stars_int, label, notes_clean, int(session_seconds)),
    )
    conn.commit()

    if csv_path is not None:
        try:
            df = list_demo_feedback(conn)
            p = Path(csv_path)
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_suffix(".csv.tmp")
            df.to_csv(tmp, index=False, encoding="utf-8-sig")
            os.replace(tmp, p)
        except Exception:
            pass

    return dict(
        submitted_at=now,
        responder_name=name_clean,
        responder_role=role_clean,
        liked_app=liked,
        is_useful=useful,
        stars=stars_int,
        rating_label=label,
        comments=notes_clean,
    )


def list_demo_feedback(conn) -> pd.DataFrame:
    """Return all demo feedback responses newest-first."""
    ensure_feedback_table(conn)
    return db._read_df(
        conn,
        "SELECT feedback_id, submitted_at, responder_name, responder_role, liked_app, is_useful, "
        "stars, rating_label, comments, session_seconds FROM demo_feedback ORDER BY feedback_id DESC",
    )


def clear_demo_feedback(conn, csv_path: Path = FEEDBACK_CSV) -> None:
    """Delete all stored demo feedback rows (e.g., to clear owner's own test rows before sharing)."""
    ensure_feedback_table(conn)
    conn.execute("DELETE FROM demo_feedback")
    conn.commit()
    if csv_path is not None and Path(csv_path).exists():
        try:
            Path(csv_path).unlink()
        except Exception:
            pass


def summarize_demo_feedback(df: pd.DataFrame) -> dict:
    """Compute Google-Forms-style summary metrics and ordered breakdown tables."""
    if df is None or df.empty:
        return dict(
            total=0,
            avg_stars=0.0,
            liked_yes_pct=0.0,
            useful_yes_pct=0.0,
            liked_counts=pd.DataFrame(columns=["Answer", "Responses", "Share %"]),
            useful_counts=pd.DataFrame(columns=["Answer", "Responses", "Share %"]),
            star_counts=pd.DataFrame(columns=["Rating", "Responses", "Share %"]),
        )

    total = len(df)
    avg_stars = round(float(pd.to_numeric(df["stars"], errors="coerce").mean()), 2)
    liked_yes = int(df["liked_app"].isin(["Yes, loved it!", "Yes, it's good"]).sum())
    useful_yes = int(df["is_useful"].isin(["Yes, very useful", "Yes, useful"]).sum())

    def _dist(series, ordered_vals, label_col="Answer"):
        vc = series.value_counts().to_dict()
        rows = []
        for val in ordered_vals:
            cnt = int(vc.get(val, 0))
            rows.append({label_col: val, "Responses": cnt, "Share %": round(100.0 * cnt / total, 1)})
        return pd.DataFrame(rows)

    star_vc = pd.to_numeric(df["stars"], errors="coerce").value_counts().to_dict()
    star_rows = []
    for s in (5, 4, 3, 2, 1):
        cnt = int(star_vc.get(s, 0))
        star_rows.append({
            "Rating": f"{s}★ — {STAR_LABELS[s]}",
            "Responses": cnt,
            "Share %": round(100.0 * cnt / total, 1),
        })

    return dict(
        total=total,
        avg_stars=avg_stars,
        liked_yes_pct=round(100.0 * liked_yes / total, 1),
        useful_yes_pct=round(100.0 * useful_yes / total, 1),
        liked_counts=_dist(df["liked_app"], LIKED_OPTIONS),
        useful_counts=_dist(df["is_useful"], USEFUL_OPTIONS),
        star_counts=pd.DataFrame(star_rows),
    )


def render_demo_countdown_bar(duration_sec: int, on_finish_early_cb=None) -> bool:
    """Render a sleek non-blocking 2-minute live countdown banner via st.fragment.

    Returns True if the 2-minute demo window has already expired (caller should render the survey).
    """
    import streamlit as st

    if "demo_started_at" not in st.session_state:
        st.session_state.demo_started_at = time.time()

    if st.session_state.get("demo_survey_open") or st.session_state.get("demo_feedback_submitted"):
        return True

    elapsed_now = time.time() - float(st.session_state.demo_started_at)
    if elapsed_now >= duration_sec:
        st.session_state.demo_survey_open = True
        return True

    @st.fragment(run_every=2)
    def _live_timer_strip():
        elapsed = time.time() - float(st.session_state.get("demo_started_at", time.time()))
        rem = max(0, int(round(duration_sec - elapsed)))
        if rem <= 0:
            st.session_state.demo_survey_open = True
            st.rerun(scope="app")
            return
        mins, secs = divmod(rem, 60)
        pct = min(100, int(100 * elapsed / max(duration_sec, 1)))
        urgent = rem <= 20
        accent = "#FDE047" if urgent else "#F5D99B"
        b1, b2 = st.columns([5.2, 1.5])
        b1.markdown(
            f"<div style='display:flex;align-items:center;justify-content:space-between;gap:1rem;"
            f"background:linear-gradient(90deg,rgba(45,10,19,0.95),rgba(110,22,42,0.94));"
            f"border:1px solid rgba(226,191,126,0.55);border-radius:12px;padding:0.46rem 0.95rem;"
            f"color:#FFF8F2;box-shadow:0 6px 18px rgba(15,4,8,0.22);margin-bottom:0.35rem;'>"
            f"<span style='font-size:0.84rem;font-weight:600;letter-spacing:0.01em;'>"
            f"Live Demo Preview · Explore Idea Bridge freely — feedback survey opens automatically when timer ends</span>"
            f"<span style='font-family:monospace;font-size:0.95rem;font-weight:800;color:{accent};"
            f"background:rgba(15,4,8,0.42);padding:0.18rem 0.68rem;border-radius:999px;"
            f"border:1px solid rgba(226,191,126,0.48);white-space:nowrap;'>"
            f"TIME LEFT {mins:02d}:{secs:02d}</span></div>"
            f"<div style='height:3px;width:100%;background:rgba(110,22,42,0.16);border-radius:999px;overflow:hidden;margin-bottom:0.45rem;'>"
            f"<div style='height:100%;width:{pct}%;background:linear-gradient(90deg,#7A1C2E,#E2BF7E);transition:width 1s linear;'></div></div>",
            unsafe_allow_html=True,
        )
        if b2.button("Give Feedback →", key="demo_early_feedback_btn", width="stretch"):
            st.session_state.demo_survey_open = True
            if on_finish_early_cb:
                on_finish_early_cb()
            st.rerun(scope="app")

    _live_timer_strip()
    return False


def render_demo_survey_page(conn, logo_markup_fn, admin_unlock_fn=None) -> None:
    """Render the full Google-Forms-style Idea Bridge Demo Feedback Survey."""
    import streamlit as st

    st.markdown(
        """<style>
        .survey-hdr-card {
            background: linear-gradient(135deg, #4B0C1C 0%, #7A1C2E 58%, #340814 100%);
            border: 1.5px solid rgba(226, 191, 126, 0.72);
            border-radius: 20px 20px 8px 8px;
            padding: 1.75rem 1.8rem 1.45rem 1.8rem;
            text-align: center;
            color: #FFFBF8;
            box-shadow: 0 18px 42px rgba(15, 4, 8, 0.34);
            margin-bottom: 0.75rem;
        }
        .survey-hdr-card h2 {
            font-family: 'Playfair Display', Georgia, serif !important;
            color: #FFFBF8 !important;
            margin: 0.65rem 0 0.35rem 0 !important;
            font-size: 1.85rem !important;
        }
        .survey-hdr-card p {
            color: rgba(255, 245, 236, 0.9) !important;
            font-size: 0.94rem;
            margin: 0 auto;
            max-width: 560px;
            line-height: 1.55;
        }
        .survey-q-card {
            background: rgba(255, 253, 251, 0.98);
            border: 1px solid #E7D6DB;
            border-left: 4.5px solid #7A1C2E;
            border-radius: 14px;
            padding: 0.95rem 1.2rem 0.65rem 1.2rem;
            margin-bottom: 0.75rem;
            box-shadow: 0 6px 18px rgba(15, 4, 8, 0.08);
        }
        .survey-q-title {
            font-size: 1.04rem;
            font-weight: 700;
            color: #1F1B24;
            margin-bottom: 0.15rem;
        }
        .survey-req { color: #B91C1C; font-weight: 800; }
        .star-pill {
            display: inline-flex; align-items: center; gap: 0.55rem;
            background: linear-gradient(135deg, #561022, #7A1C2E);
            color: #FFF9EC;
            border: 1.2px solid rgba(226, 191, 126, 0.85);
            border-radius: 999px;
            padding: 0.34rem 1.05rem;
            font-weight: 700;
            font-size: 0.94rem;
            margin-top: 0.35rem;
            box-shadow: 0 6px 16px rgba(110, 22, 42, 0.28);
        }
        .star-gold { color: #F7D488; letter-spacing: 0.08em; font-size: 1.08rem; }
        .star-legend {
            display: flex; flex-wrap: wrap; gap: 0.45rem;
            margin-top: 0.45rem; font-size: 0.79rem; color: #574B53;
        }
        .star-legend span {
            background: #FBF5F7; border: 1px solid #EBDCE0;
            border-radius: 999px; padding: 0.16rem 0.62rem; font-weight: 600;
        }
        </style>""",
        unsafe_allow_html=True,
    )

    _, mid, _ = st.columns([0.85, 2.5, 0.85])
    with mid:
        st.markdown(
            f"<div class='survey-hdr-card'>"
            f"{logo_markup_fn(86)}"
            f"<h2>Idea Bridge — Quick Demo Feedback</h2>"
            f"<p>Thank you for trying the 2-minute live preview of <b>Idea Bridge (MCS, NUST)</b>! "
            f"Your honest answers below take 20 seconds and directly help us polish the app before full launch.</p>"
            f"</div>",
            unsafe_allow_html=True,
        )

        # Submitted Thank-You Screen
        submitted = st.session_state.get("demo_feedback_result")
        if submitted:
            stars_n = int(submitted["stars"])
            st.markdown(
                f"<div class='survey-q-card' style='border-left-color:#059669;text-align:center;padding:1.6rem 1.4rem;'>"
                f"<div style='font-size:2rem;color:#059669;margin-bottom:0.35rem;'>✓</div>"
                f"<h3 style='margin:0 0 0.4rem 0;color:#1F1B24;'>Response Recorded — Thank You, {html.escape(submitted['responder_name'])}!</h3>"
                f"<p style='color:#4B4249;margin:0 0 0.9rem 0;'>Your feedback has been saved live.</p>"
                f"<div class='star-pill'><span class='star-gold'>{star_glyphs(stars_n)}</span>"
                f"<span>{stars_n} Star{'s' if stars_n > 1 else ''} — {html.escape(submitted['rating_label'])}</span></div>"
                f"<p style='color:#5A4F57;font-size:0.88rem;margin:0.95rem 0 0 0;'>"
                f"<b>Did you like the app?</b> {html.escape(submitted['liked_app'])} &nbsp;·&nbsp; "
                f"<b>Is this useful?</b> {html.escape(submitted['is_useful'])}</p>"
                f"</div>",
                unsafe_allow_html=True,
            )
            st.caption("You may close this tab now — thank you for testing Idea Bridge!")
        else:
            with st.container(key="glass_survey_body"):
                # Optional Name & Role
                st.markdown(
                    "<div class='survey-q-card'><div class='survey-q-title'>About You (Optional)</div></div>",
                    unsafe_allow_html=True,
                )
                nc1, nc2 = st.columns([1.4, 1.0])
                r_name = nc1.text_input("Your Name (optional)", placeholder="Leave blank for Anonymous", key="ds_name")
                r_role = nc2.selectbox("You are a...", list(ROLE_OPTIONS), key="ds_role")

                # Question 1: Did you like the app?
                st.markdown(
                    "<div class='survey-q-card'><div class='survey-q-title'>"
                    "1. Did you like the app? <span class='survey-req'>*</span></div></div>",
                    unsafe_allow_html=True,
                )
                q1 = st.radio(
                    "Did you like the app?",
                    list(LIKED_OPTIONS),
                    index=None,
                    key="ds_q1_liked",
                    label_visibility="collapsed",
                )

                # Question 2: Is this useful?
                st.markdown(
                    "<div class='survey-q-card'><div class='survey-q-title'>"
                    "2. Is this useful? <span class='survey-req'>*</span></div></div>",
                    unsafe_allow_html=True,
                )
                q2 = st.radio(
                    "Is this useful?",
                    list(USEFUL_OPTIONS),
                    index=None,
                    key="ds_q2_useful",
                    label_visibility="collapsed",
                )

                # Question 3: 5-Star Rating System with exact labels
                st.markdown(
                    "<div class='survey-q-card'><div class='survey-q-title'>"
                    "3. Overall Rating (Tap 1 to 5 Stars) <span class='survey-req'>*</span></div>"
                    "<div class='star-legend'>"
                    "<span>1★ Bad</span><span>2★ Good</span><span>3★ Nice</span>"
                    "<span>4★ Amazing</span><span>5★ Outstanding</span></div></div>",
                    unsafe_allow_html=True,
                )
                star_idx = st.feedback("stars", key="ds_q3_stars")
                selected_stars = (int(star_idx) + 1) if star_idx is not None else None
                if selected_stars is not None:
                    lbl = STAR_LABELS[selected_stars]
                    st.markdown(
                        f"<div class='star-pill'><span class='star-gold'>{star_glyphs(selected_stars)}</span>"
                        f"<span>{selected_stars} Star{'s' if selected_stars > 1 else ''} — {lbl}</span></div>",
                        unsafe_allow_html=True,
                    )
                else:
                    st.caption("Tap a star above to rate from 1 Star (Bad) to 5 Stars (Outstanding).")

                # Optional comments
                st.markdown(
                    "<div class='survey-q-card' style='margin-top:0.7rem;'><div class='survey-q-title'>"
                    "4. Any suggestions or what did you like most? (Optional)</div></div>",
                    unsafe_allow_html=True,
                )
                notes = st.text_area(
                    "Suggestions",
                    height=90,
                    placeholder="Share anything we can improve or add before full launch ...",
                    key="ds_notes",
                    label_visibility="collapsed",
                )

                if st.button("Submit Feedback →", key="ds_submit_btn", type="primary", width="stretch"):
                    if not q1:
                        st.error("Please answer Question 1: Did you like the app?")
                    elif not q2:
                        st.error("Please answer Question 2: Is this useful?")
                    elif selected_stars is None:
                        st.error("Please tap 1 to 5 stars to give your rating.")
                    else:
                        elapsed = int(time.time() - float(st.session_state.get("demo_started_at", time.time())))
                        res = save_demo_feedback(
                            conn,
                            liked_app=q1,
                            is_useful=q2,
                            stars=selected_stars,
                            responder_name=r_name,
                            responder_role=r_role,
                            comments=notes,
                            session_seconds=elapsed,
                        )
                        st.session_state.demo_feedback_submitted = True
                        st.session_state.demo_feedback_result = res
                        st.rerun()

        # Discreet owner-only escape hatch so the app owner can always view live responses even after 2 mins
        if admin_unlock_fn is not None:
            with st.expander(":material/admin_panel_settings: App Owner — View Live Feedback Responses"):
                admin_unlock_fn()


def render_live_feedback_dashboard(conn) -> None:
    """Google-Forms-style live Responses & Analytics dashboard inside Admin Console."""
    import streamlit as st

    df = list_demo_feedback(conn)
    summary = summarize_demo_feedback(df)

    top1, top2, top3 = st.columns([2.4, 1.3, 1.5])
    top1.caption(
        f"Live responses auto-save to database + `results/demo_feedback_responses.csv` "
        f"(openable in Excel or Google Sheets)."
    )
    if top2.button(":material/sync: Refresh Live", key="fb_refresh_btn", type="primary", width="stretch"):
        st.rerun()
    if not df.empty:
        csv_bytes = df.to_csv(index=False).encode("utf-8-sig")
        top3.download_button(
            ":material/download: Download CSV",
            data=csv_bytes,
            file_name="idea_bridge_demo_feedback.csv",
            mime="text/csv",
            width="stretch",
            key="fb_dl_csv",
        )

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Total Responses", summary["total"])
    k2.metric(
        "Average Rating",
        f"{summary['avg_stars']:.2f} / 5.0" if summary["total"] else "—",
        star_glyphs(round(summary["avg_stars"])) if summary["total"] else "Waiting for responses",
        delta_color="off",
    )
    k3.metric("Liked the App", f"{summary['liked_yes_pct']}%" if summary["total"] else "—")
    k4.metric("Found It Useful", f"{summary['useful_yes_pct']}%" if summary["total"] else "—")

    if df.empty:
        st.info("No feedback responses submitted yet. Share your live demo link and click **Refresh Live** as testers respond!")
        return

    st.subheader("Google-Forms-Style Summary Charts")
    ch1, ch2, ch3 = st.columns(3)
    with ch1:
        with st.container(border=True):
            st.markdown("**1. Did you like the app?**")
            st.bar_chart(summary["liked_counts"].set_index("Answer")["Responses"])
            st.dataframe(summary["liked_counts"], hide_index=True)
    with ch2:
        with st.container(border=True):
            st.markdown("**2. Is this useful?**")
            st.bar_chart(summary["useful_counts"].set_index("Answer")["Responses"])
            st.dataframe(summary["useful_counts"], hide_index=True)
    with ch3:
        with st.container(border=True):
            st.markdown("**3. 5-Star Rating Breakdown**")
            st.bar_chart(summary["star_counts"].set_index("Rating")["Responses"])
            st.dataframe(summary["star_counts"], hide_index=True)

    st.subheader(f"Individual Responses ({len(df)})")
    for r in df.itertuples():
        with st.container(border=True):
            s_n = int(r.stars)
            st.markdown(
                f"**{html.escape(str(r.responder_name))}** ({html.escape(str(r.responder_role))}) "
                f"· `{r.submitted_at}` &nbsp;—&nbsp; "
                f"**{star_glyphs(s_n)} {s_n}★ {html.escape(str(r.rating_label))}**  \n"
                f"Liked app: **{html.escape(str(r.liked_app))}** · Useful: **{html.escape(str(r.is_useful))}**"
                + (f"  \n*Comment:* {html.escape(str(r.comments))}" if str(r.comments or "").strip() else ""),
            )

    with st.expander("Full Responses Spreadsheet Table"):
        st.dataframe(df, hide_index=True, width="stretch")

    with st.expander(":material/delete: Clear Test Responses"):
        confirm = st.checkbox("Yes, delete all demo feedback responses (cannot be undone)", key="fb_confirm_clear")
        if confirm and st.button("Clear all feedback responses", key="fb_do_clear"):
            clear_demo_feedback(conn)
            st.success("All demo feedback responses cleared.")
            st.rerun()
