"""Idea Bridge - AI-assisted academic, career and FYP discovery app (Streamlit entry point).

Run from the project root:   streamlit run app.py
"""
import base64
import html
import importlib.util
import json
import os
import re
import secrets
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

from src import database as db
from src.admin_catalog import (ADMIN_PASSWORD_ENV, ALLOW_CLOUD_DEMOS_ENV, DIFFICULTIES, FACULTY_CONFIDENCE_LEVELS,
                               FACULTY_PROGRAMS, HIDE_DEMO_USERS_ENV, IDEA_PROGRAMS, SW_HW_OPTIONS, add_faculty_record,
                               add_fyp_idea, catalog_quality_summary, configured_admin_password,
                               hide_demo_admin_enabled, hide_demo_users_enabled, should_hide_demo_users,
                               update_faculty_record, update_fyp_idea, upsert_course_catalog, verify_admin_password)
from src.ai_assistant import (GEMINI_API_KEY_ENV, SUGGESTIONS_LOGGED_IN, SUGGESTIONS_LOGGED_OUT, answer_question,
                              assistant_mode_label, gemini_configured)
from src.career_matching import (EVIDENCE_BY_CATEGORY, LEVELS, build_skill_roadmap, compute_alignment,
                                 job_market_panel, level_name, suggest_courses)
from src.custom_fyp_validator import ALT_MODES, EXAMPLE_CUSTOM_IDEAS, extract_custom_idea_skills, validate_custom_idea
from src.data_loader import DISCLAIMERS, PROGRAM_LABELS, PROGRAMS, ROOT, DataError, filter_by_program, load_csv, split_list
from src.degree_audit import blocked_table, build_prerequisite_graph, eligible_table, run_audit
from src.domain_classifier import load_model, predict_domain
from src.faculty_matching import draft_faculty_email, filter_active_faculty, match_faculty, prepare_faculty
from src.google_auth import (build_google_auth_url, exchange_google_code, get_google_oauth_config,
                             google_oauth_configured, make_oauth_state, verify_oauth_state)
from src.icons_3d import GOOGLE_G_DATA_URI, GOOGLE_G_SVG, icon_3d, tab_bar_3d_css
from src.job_hunting import EXAMPLE_POSTINGS, analyze_posting, generate_cv_sections, posting_skill_frequency
from src.paper_api import normalize_title, rank_papers, search_papers
from src.project_manual import build_project_manual
from src.recommender import (METHODS, EmbeddingRanker, TfidfRanker, build_query, idea_text,
                             load_embedding_model, rank, skill_overlap)
from src.skill_mapper import suggest_niche
from src.niche_engine import compute_estimated_gpa, compute_niches
from src.market_engine import precompute_market_lookup, score_idea_market, score_role_market
from src.market_refresh import is_snapshot_stale, refresh_live_market, start_background_refresh_if_stale
from src.proposal_generator import generate_fyp_proposal_pack

ASSETS_DIR = ROOT / "assets"
_LOGO_ICON = str(ASSETS_DIR / "logo.png") if (ASSETS_DIR / "logo.png").exists() else ":material/hub:"

st.set_page_config(
    page_title="Idea Bridge — MCS NUST",
    page_icon=_LOGO_ICON,
    layout="wide",
    initial_sidebar_state="collapsed",
)


@st.cache_data(show_spinner=False)
def _load_asset_b64(filename: str) -> str:
    p = ASSETS_DIR / filename
    if not p.exists():
        return ""
    return base64.b64encode(p.read_bytes()).decode("ascii")


@st.cache_data(show_spinner=False)
def _find_custom_logo() -> tuple:
    """Auto-load optimized web logo (9.6 KB) first, falling back to full assets/logo.(png|jpg|jpeg|webp|svg)."""
    web_p = ASSETS_DIR / "logo_web.jpg"
    if web_p.exists():
        return base64.b64encode(web_p.read_bytes()).decode("ascii"), "image/jpeg"
    for ext, mime in (("png", "image/png"), ("jpg", "image/jpeg"), ("jpeg", "image/jpeg"),
                      ("webp", "image/webp"), ("svg", "image/svg+xml")):
        p = ASSETS_DIR / f"logo.{ext}"
        if p.exists():
            return base64.b64encode(p.read_bytes()).decode("ascii"), mime
    return "", ""


def _logo_markup(size_px: int = 164) -> str:
    b64, mime = _find_custom_logo()
    if b64:
        return (
            f"<img src='data:{mime};base64,{b64}' alt='Idea Bridge Logo' "
            f"style='width:{size_px}px;height:{size_px}px;object-fit:cover;border-radius:50%;"
            f"background:#3A0916;padding:0;display:block;margin:0 auto;"
            f"border:2.5px solid rgba(223,185,124,0.92);"
            f"box-shadow:0 20px 54px rgba(10,4,7,0.58),0 0 0 6px rgba(223,185,124,0.18);'/>"
        )
    # Classy Burgundy + White + Charcoal crest placeholder until custom logo is placed in assets/logo.png
    return f"""
    <div style="width:{size_px}px;height:{size_px}px;margin:0 auto;border-radius:50%;
                background:linear-gradient(145deg,#FFFFFF 0%,#F9F1F3 100%);
                border:3px solid #7A1C2E;box-shadow:0 16px 44px rgba(18,8,12,0.42);
                display:flex;align-items:center;justify-content:center;">
      <svg viewBox="0 0 120 120" width="{int(size_px*0.72)}" height="{int(size_px*0.72)}" xmlns="http://www.w3.org/2000/svg">
        <circle cx="60" cy="60" r="54" fill="none" stroke="#7A1C2E" stroke-width="2.5" stroke-dasharray="4 3"/>
        <path d="M18 76 Q60 30 102 76" fill="none" stroke="#7A1C2E" stroke-width="6" stroke-linecap="round"/>
        <line x1="16" y1="78" x2="104" y2="78" stroke="#1E1E24" stroke-width="4.5" stroke-linecap="round"/>
        <line x1="36" y1="60" x2="36" y2="78" stroke="#7A1C2E" stroke-width="3.2"/>
        <line x1="60" y1="48" x2="60" y2="78" stroke="#7A1C2E" stroke-width="3.2"/>
        <line x1="84" y1="60" x2="84" y2="78" stroke="#7A1C2E" stroke-width="3.2"/>
        <circle cx="60" cy="34" r="6.5" fill="#7A1C2E"/>
        <text x="60" y="99" text-anchor="middle" font-family="Georgia,serif" font-size="13" font-weight="700" fill="#1E1E24" letter-spacing="2">MCS·NUST</text>
      </svg>
    </div>
    """


def _esc(val) -> str:
    """HTML-escape user-supplied or external text before embedding in unsafe_allow_html blocks."""
    return html.escape(str(val if val is not None else ""), quote=True)


def _safe_http_url(url: str) -> str:
    """Return a valid http(s) URL safe for st.link_button, or '' if malformed/unsafe (blocks javascript:)."""
    u = str(url or "").strip()
    if not u:
        return ""
    if re.match(r"^https?://[^\s]+$", u, re.I):
        return u
    if re.match(r"^(?:www\.)?[a-z0-9-]+(?:\.[a-z0-9-]+)+(?:/[^\s]*)?$", u, re.I):
        return "https://" + u
    return ""


@st.cache_data(show_spinner=False, ttl=3600)
def _cached_paper_count() -> int:
    try:
        from src.paper_api import load_cache
        cache = load_cache()
        return sum(len(v.get("papers") or []) for v in cache.values())
    except Exception:
        return 3173


def _user_initials(name: str) -> str:
    parts = [p for p in str(name or "").replace("_", " ").replace(".", " ").split() if p]
    if len(parts) >= 2:
        return (parts[0][0] + parts[1][0]).upper()
    if parts:
        return parts[0][:2].upper()
    return "ME"


def _card_medallion_svg(kind: str, size_px: int = 48) -> str:
    """Luxury 3D-lit Burgundy + Brushed Champagne-Gold glass orb matching the Idea Bridge logo aesthetic."""
    return icon_3d(kind, size_px=size_px)


TAB_ICON_GROUPS = {
    "tabs_auth": ["mail", "register"],
    "tabs_profile": ["grad_cap", "skills", "audit", "courses", "projects"],
    "tabs_audit": ["check_ok", "blocked", "bottleneck", "courses", "dag_graph"],
    "tabs_papers": ["papers", "dataset"],
    "tabs_admin": ["audit", "grad_cap", "idea_bulb", "courses", "health"],
    "tabs_market_check": ["edit_doc", "folder"],
    "tabs_jobhunt": ["jobs", "career", "cv_doc", "trends"],
    "tabs_finder": ["jobs", "search"],
    "tabs_proposal": ["calendar", "grad_cap", "proposal"],
}


@st.cache_resource(show_spinner=False)
def _cached_tab_3d_css() -> str:
    return tab_bar_3d_css(TAB_ICON_GROUPS, size_px=24)


def page_title_3d(icon_name: str, title: str, target=None) -> None:
    """Render a studio-lit 3D metallic icon paired seamlessly with the Playfair Display page heading."""
    box = target if target is not None else st
    box.markdown(
        f"<div class='page-title-3d'>{icon_3d(icon_name, 50)}<h1>{title}</h1></div>",
        unsafe_allow_html=True,
    )


def section_hdr_3d(icon_name: str, title: str, target=None) -> None:
    """Render a crisp 30px 3D metallic icon paired with a section subheading."""
    box = target if target is not None else st
    box.markdown(
        f"<div class='sec-hdr-3d'>{icon_3d(icon_name, 30)}<h3>{title}</h3></div>",
        unsafe_allow_html=True,
    )


def _inline_svg(kind: str, color: str = "#7A1C2E") -> str:
    """Crisp monochrome 14px vector micro-icon for HTML metadata strips and badges."""
    svgs = {
        "market": "<polyline points='3,17 9,11 13,14 21,6'/><polyline points='16,6 21,6 21,11'/>",
        "company": "<rect x='4' y='3' width='10' height='18' rx='1'/><path d='M14 9h6v12h-6'/><line x1='7' y1='7' x2='7.01' y2='7'/><line x1='11' y1='7' x2='11.01' y2='7'/><line x1='7' y1='11' x2='7.01' y2='11'/><line x1='11' y1='11' x2='11.01' y2='11'/>",
        "archive": "<path d='M3 10h18M5 10v9M19 10v9M9 10v9M15 10v9M2 19h20M12 3l9 5H3l9-5z'/>",
        "mentor": "<path d='M22 10L12 5 2 10l10 5 10-5z'/><path d='M6 12v5c0 1.7 2.7 3 6 3s6-1.3 6-3v-5'/>",
        "info": "<circle cx='12' cy='12' r='9'/><line x1='12' y1='16' x2='12' y2='12'/><line x1='12' y1='8' x2='12.01' y2='8'/>",
        "Hardware": "<rect x='6' y='6' width='12' height='12' rx='2'/><path d='M9 1v5M15 1v5M9 18v5M15 18v5M1 9h5M1 15h5M18 9h5M18 15h5'/>",
        "Software": "<polyline points='8,8 3,12 8,16'/><polyline points='16,8 21,12 16,16'/><line x1='13.5' y1='6' x2='10.5' y2='18'/>",
        "Both": "<rect x='3' y='6' width='9' height='12' rx='1.5'/><polyline points='15,9 21,12 15,15'/><line x1='12' y1='12' x2='17' y2='12'/>",
    }
    p = svgs.get(kind, svgs["info"])
    return (
        f"<svg viewBox='0 0 24 24' width='14' height='14' fill='none' stroke='{color}' "
        f"stroke-width='2' stroke-linecap='round' stroke-linejoin='round' "
        f"style='vertical-align:-2px;margin-right:4px;display:inline-block;' xmlns='http://www.w3.org/2000/svg'>{p}</svg>"
    )


def inject_theme(hero_bg: bool = False):
    """Apply Oxford Burgundy + Warm Ivory + Charcoal + Champagne Gold theme, hide sidebar & chrome, paint hero photo."""
    bg_file = "campus_bg_web.jpg" if (ASSETS_DIR / "campus_bg_web.jpg").exists() else "campus_bg.jpg"
    bg_b64 = _load_asset_b64(bg_file) if hero_bg else ""
    if hero_bg and bg_b64:
        app_bg_css = f"""
        .stApp {{
            background: #170E13;
        }}
        .stApp::before {{
            content: "";
            position: fixed;
            inset: 0;
            z-index: 0;
            pointer-events: none;
            transform: translateZ(0);
            will-change: transform;
            background-image:
                linear-gradient(155deg, rgba(18, 14, 17, 0.78) 0%, rgba(86, 16, 33, 0.62) 50%, rgba(16, 16, 22, 0.84) 100%),
                url("data:image/jpeg;base64,{bg_b64}");
            background-size: cover;
            background-position: center center;
        }}
        .stApp > div {{
            position: relative;
            z-index: 1;
        }}
        [class*="st-key-glass_"] {{
            background: rgba(255, 253, 251, 0.96) !important;
            backdrop-filter: blur(10px);
            -webkit-backdrop-filter: blur(10px);
            border: 1px solid rgba(212, 180, 117, 0.45) !important;
            border-top: 4px solid #6E162A !important;
            border-radius: 18px !important;
            padding: 1.45rem 1.45rem 1.35rem 1.45rem !important;
            box-shadow: 0 20px 46px rgba(10, 5, 8, 0.44) !important;
            transition: transform 0.2s ease, box-shadow 0.2s ease;
        }}
        [class*="st-key-glass_"]:hover {{
            transform: translateY(-3px);
            box-shadow: 0 26px 56px rgba(10, 5, 8, 0.52) !important;
        }}
        [class*="st-key-glass_"] h1,
        [class*="st-key-glass_"] h2,
        [class*="st-key-glass_"] h3,
        [class*="st-key-glass_"] h4 {{
            color: #1B1A1F !important;
        }}
        [class*="st-key-glass_"] p,
        [class*="st-key-glass_"] label,
        [class*="st-key-glass_"] span {{
            color: #36333D;
        }}
        div[data-testid="stMetric"] {{
            background: rgba(255, 253, 251, 0.95) !important;
            border: 1px solid rgba(212, 180, 117, 0.42) !important;
            border-left: 4px solid #6E162A !important;
            border-radius: 14px !important;
            box-shadow: 0 12px 26px rgba(10, 5, 8, 0.26);
            padding: 0.8rem 1.0rem;
        }}
        div[data-testid="stMetric"] label,
        div[data-testid="stMetric"] [data-testid="stMetricLabel"] {{
            color: #564E54 !important;
            font-weight: 600 !important;
        }}
        div[data-testid="stMetric"] [data-testid="stMetricValue"] {{
            color: #1B1A1F !important;
            font-weight: 800 !important;
        }}
        div[data-testid="stExpander"] {{
            background: rgba(255, 253, 251, 0.96) !important;
            border-radius: 14px !important;
            border: 1px solid rgba(212, 180, 117, 0.42) !important;
            box-shadow: 0 10px 24px rgba(10, 5, 8, 0.22);
        }}
        """
    else:
        app_bg_css = """
        .stApp {
            background: linear-gradient(180deg, #FAF6F7 0%, #FFFFFF 300px);
        }
        [class*="st-key-glass_"] {
            background: #FFFFFF !important;
            border: 1px solid #E8DCE0 !important;
            border-top: 4px solid #6E162A !important;
            border-radius: 16px !important;
            padding: 1.35rem 1.4rem !important;
            box-shadow: 0 8px 24px rgba(27, 26, 31, 0.06);
        }
        div[data-testid="stMetric"] {
            background: #FFFFFF;
            border: 1px solid #E8DCE0;
            border-left: 3.5px solid #6E162A;
            border-radius: 11px;
            padding: 0.65rem 0.85rem;
        }
        """

    st.markdown(f"""<style>
    @import url('https://fonts.googleapis.com/css2?family=Playfair+Display:wght@600;700;800&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

    /* Hide Streamlit left sidebar and default top/bottom chrome completely */
    [data-testid="stSidebar"],
    [data-testid="collapsedControl"],
    [data-testid="stSidebarCollapsedControl"],
    header[data-testid="stHeader"],
    [data-testid="stToolbar"],
    [data-testid="stDecoration"],
    #MainMenu, footer {{
        display: none !important;
        visibility: hidden !important;
    }}
    html, body, .stApp {{
        scroll-behavior: smooth;
        font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
    }}
    .block-container {{
        padding-top: 1.05rem !important;
        padding-bottom: 2.8rem !important;
        max-width: 1180px;
    }}
    {app_bg_css}
    h1, h2, h3 {{
        font-family: 'Playfair Display', Georgia, serif !important;
        color: #1B1A1F;
        letter-spacing: -0.01em;
    }}
    div.stButton > button {{
        min-height: 2.6rem;
        border-radius: 10px;
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-weight: 600;
        border: 1px solid #DECED3;
        color: #1B1A1F !important;
        background: #FFFDFB;
        transition: all 0.18s ease;
    }}
    div.stButton > button:hover {{
        border-color: #6E162A;
        color: #6E162A !important;
        background: #FDF4F6;
    }}
    div.stButton > button[kind="primary"] {{
        background: linear-gradient(135deg, #7A1C2E 0%, #4E0E1D 100%) !important;
        color: #FFFDFB !important;
        border: 1px solid #4E0E1D !important;
        box-shadow: 0 8px 20px rgba(110, 22, 42, 0.34);
    }}
    div.stButton > button[kind="primary"] p,
    div.stButton > button[kind="primary"] span {{
        color: #FFFDFB !important;
    }}
    div.stButton > button[kind="primary"]:hover {{
        background: linear-gradient(135deg, #912338 0%, #5F1224 100%) !important;
        box-shadow: 0 10px 26px rgba(110, 22, 42, 0.45);
        color: #FFFFFF !important;
    }}
    /* Circular luxury Profile Avatar button in the top-right corner */
    .st-key-nav_profile_btn {{
        display: flex !important;
        justify-content: flex-end !important;
        align-items: center !important;
    }}
    .st-key-nav_profile_btn button {{
        width: 52px !important;
        height: 52px !important;
        min-width: 52px !important;
        min-height: 52px !important;
        padding: 0 !important;
        border-radius: 50% !important;
        background: linear-gradient(145deg, #7A1C2E 0%, #241016 100%) !important;
        color: #FFFDFB !important;
        border: 2.5px solid #D4B475 !important;
        font-size: 0.96rem !important;
        font-weight: 700 !important;
        letter-spacing: 0.05em !important;
        box-shadow: 0 10px 26px rgba(0, 0, 0, 0.38) !important;
    }}
    .st-key-nav_profile_btn button p,
    .st-key-nav_profile_btn button span {{
        color: #FFFDFB !important;
    }}
    .st-key-nav_profile_btn button:hover {{
        transform: scale(1.07);
        border-color: #FFFFFF !important;
        background: linear-gradient(145deg, #96253A 0%, #4E0E1D 100%) !important;
        box-shadow: 0 12px 30px rgba(110, 22, 42, 0.55) !important;
    }}
    /* Subtle frosted back-to-home pill on inner screens */
    .st-key-nav_brand button {{
        border-radius: 999px !important;
        padding: 0.35rem 1.1rem !important;
    }}
    div[data-testid="stLinkButton"] a {{
        border-radius: 10px !important;
        font-weight: 600 !important;
    }}
    .top-brand-lockup {{
        display: flex; align-items: center; gap: 0.65rem; padding-top: 0.35rem;
    }}
    .top-brand-dot {{
        width: 34px; height: 34px; border-radius: 50%;
        background: linear-gradient(145deg, #7A1C2E, #4E0E1D);
        border: 1.5px solid #D4B475;
        display: inline-flex; align-items: center; justify-content: center;
        color: #FFFDFB; font-size: 0.95rem; font-weight: 800;
        box-shadow: 0 4px 12px rgba(0,0,0,0.28);
    }}
    .top-brand-name {{
        font-family: 'Playfair Display', Georgia, serif;
        font-size: 1.32rem; font-weight: 700; letter-spacing: 0.03em;
        color: {'#FFFFFF' if hero_bg else '#1B1A1F'};
        text-shadow: {'0 2px 12px rgba(0,0,0,0.45)' if hero_bg else 'none'};
    }}
    .top-brand-sub {{
        font-size: 0.72rem; font-weight: 700; letter-spacing: 0.14em; text-transform: uppercase;
        color: {'#E6CC96' if hero_bg else '#6E162A'};
        margin-left: 0.35rem;
    }}
    .small {{font-size: 0.86rem; color: #554F59; line-height: 1.48;}}
    .hero-splash {{
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        text-align: center;
        padding: 1.8rem 1rem 0.45rem 1rem;
    }}
    .hero-pill {{
        display: inline-block;
        background: rgba(110, 22, 42, 0.88);
        color: #F7E8C8;
        font-size: 0.72rem;
        font-weight: 700;
        letter-spacing: 0.18em;
        text-transform: uppercase;
        padding: 0.36rem 1.2rem;
        border-radius: 999px;
        margin-top: 1.05rem;
        border: 1px solid rgba(223, 185, 124, 0.6);
        box-shadow: 0 6px 20px rgba(0, 0, 0, 0.35);
    }}
    .hero-title {{
        font-family: 'Playfair Display', Georgia, serif;
        font-size: 3.6rem;
        font-weight: 800;
        color: #FFFFFF !important;
        letter-spacing: 0.06em;
        margin: 0.55rem 0 0.35rem 0;
        text-shadow: 0 8px 30px rgba(0, 0, 0, 0.58);
    }}
    .hero-tagline {{
        font-size: 1.04rem;
        color: rgba(255, 250, 244, 0.92);
        max-width: 660px;
        line-height: 1.62;
        text-shadow: 0 2px 14px rgba(0, 0, 0, 0.52);
        margin-bottom: 0.95rem;
    }}
    @keyframes gentleFloat {{
        0%, 100% {{ transform: translateY(0px); }}
        50% {{ transform: translateY(-6px); }}
    }}
    /* Dead-center luxury floating Sign In / Sign Up bubble */
    .st-key-landing_open_auth {{
        width: 100% !important;
        display: flex !important;
        justify-content: center !important;
        margin: 0.45rem 0 1.85rem 0 !important;
    }}
    .st-key-landing_open_auth > div,
    .st-key-landing_open_auth .stButton {{
        width: 100% !important;
        display: flex !important;
        justify-content: center !important;
    }}
    .st-key-landing_open_auth button {{
        width: auto !important;
        min-width: 268px !important;
        margin: 0 auto !important;
        border-radius: 999px !important;
        padding: 0.82rem 2.4rem !important;
        min-height: 3.4rem !important;
        display: inline-flex !important;
        align-items: center !important;
        justify-content: center !important;
        text-align: center !important;
        font-size: 1.02rem !important;
        font-weight: 700 !important;
        letter-spacing: 0.05em !important;
        background: linear-gradient(135deg, #8F2237 0%, #581121 55%, #240F16 100%) !important;
        color: #FFFDFB !important;
        border: 1.8px solid #DFB97C !important;
        box-shadow: 0 16px 40px rgba(10, 4, 7, 0.62), 0 0 0 5px rgba(223, 185, 124, 0.18), inset 0 1px 0 rgba(255, 255, 255, 0.22) !important;
        animation: gentleFloat 3.4s ease-in-out infinite;
        transition: all 0.24s ease !important;
    }}
    .st-key-landing_open_auth button div,
    .st-key-landing_open_auth button p,
    .st-key-landing_open_auth button span {{
        color: #FFFDFB !important;
        text-align: center !important;
        margin: 0 !important;
    }}
    .st-key-landing_open_auth button span[data-testid="stIconMaterial"] {{
        color: #F5DEC0 !important;
        margin-right: 0.35rem !important;
    }}
    .st-key-landing_open_auth button:hover {{
        animation-play-state: paused;
        transform: translateY(-4px) scale(1.03) !important;
        border-color: #FFF6E6 !important;
        background: linear-gradient(135deg, #A82841 0%, #6B1528 55%, #2E121B 100%) !important;
        box-shadow: 0 22px 50px rgba(122, 28, 46, 0.72), 0 0 0 7px rgba(223, 185, 124, 0.30) !important;
    }}
    .st-key-auth_back_landing button {{
        border-radius: 999px !important;
        padding: 0.38rem 1.2rem !important;
        background: rgba(255, 253, 251, 0.94) !important;
        border: 1.5px solid rgba(212, 180, 117, 0.65) !important;
    }}
    /* Authentic Official Google Identity Sign-In Button (with 4-color Google 'G' mark) */
    .google-oauth-btn {{
        display: flex !important;
        align-items: center;
        justify-content: center;
        gap: 0.7rem;
        width: 100%;
        min-height: 2.85rem;
        background: #FFFFFF !important;
        color: #1F1F1F !important;
        border: 1px solid #DADCE0 !important;
        border-radius: 10px !important;
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: 0.95rem;
        font-weight: 600;
        text-decoration: none !important;
        box-shadow: 0 2px 6px rgba(0, 0, 0, 0.08);
        transition: all 0.18s ease;
    }}
    .google-oauth-btn:hover {{
        background: #F8F9FA !important;
        border-color: #C4C7CC !important;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.13);
        color: #1F1F1F !important;
    }}
    .st-key-btn_google_setup button {{
        background: #FFFFFF !important;
        color: #1F1F1F !important;
        border: 1px solid #DADCE0 !important;
        border-radius: 10px !important;
        min-height: 2.85rem !important;
        font-size: 0.95rem !important;
        font-weight: 600 !important;
        box-shadow: 0 2px 6px rgba(0, 0, 0, 0.08) !important;
        display: inline-flex !important;
        align-items: center !important;
        justify-content: center !important;
        gap: 0.65rem !important;
    }}
    .st-key-btn_google_setup button::before {{
        content: "";
        width: 20px;
        height: 20px;
        display: inline-block;
        flex-shrink: 0;
        background-image: url("{GOOGLE_G_DATA_URI}");
        background-size: contain;
        background-repeat: no-repeat;
        background-position: center;
    }}
    .st-key-btn_google_setup button:hover {{
        background: #F8F9FA !important;
        border-color: #C4C7CC !important;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.14) !important;
        color: #1F1F1F !important;
    }}
    .suite-tile-hdr {{
        display: flex;
        align-items: center;
        gap: 0.65rem;
        margin-bottom: 0.35rem;
    }}
    .suite-tile-title {{
        font-weight: 700;
        font-size: 0.92rem;
        color: #1B1A1F;
        line-height: 1.2;
    }}
    .suite-tile-sub {{
        font-size: 0.74rem;
        color: #5D5660;
        line-height: 1.25;
    }}
    /* Luxury Smoked-Glass Landing Showcase Cards (seamlessly merged with moody burgundy backdrop) */
    .landing-section-eyebrow {{
        text-align: center;
        font-size: 0.74rem;
        font-weight: 700;
        letter-spacing: 0.2em;
        text-transform: uppercase;
        color: #E8CA91;
        margin: 0.2rem 0 0.25rem 0;
        text-shadow: 0 2px 10px rgba(0, 0, 0, 0.6);
    }}
    .landing-section-title {{
        text-align: center;
        font-family: 'Playfair Display', Georgia, serif;
        font-size: 1.65rem;
        font-weight: 700;
        color: #FFFDFB;
        margin: 0 0 1.15rem 0;
        text-shadow: 0 4px 18px rgba(0, 0, 0, 0.58);
    }}
    .landing-about-card {{
        position: relative;
        background: linear-gradient(160deg, rgba(32, 16, 23, 0.86) 0%, rgba(18, 12, 16, 0.92) 100%);
        backdrop-filter: blur(10px);
        -webkit-backdrop-filter: blur(10px);
        border: 1px solid rgba(223, 185, 124, 0.36);
        border-top: 2.5px solid #DFB97C;
        border-radius: 18px;
        padding: 1.35rem 1.35rem 1.25rem 1.35rem;
        min-height: 228px;
        box-shadow: 0 22px 50px rgba(6, 3, 5, 0.58), inset 0 1px 0 rgba(255, 245, 230, 0.08);
        transition: transform 0.24s ease, border-color 0.24s ease, box-shadow 0.24s ease;
    }}
    .landing-about-card:hover {{
        transform: translateY(-5px);
        border-color: rgba(235, 203, 146, 0.82);
        box-shadow: 0 28px 62px rgba(6, 3, 5, 0.72), 0 0 26px rgba(143, 34, 55, 0.36);
    }}
    .landing-card-top {{
        display: flex;
        align-items: center;
        justify-content: space-between;
        margin-bottom: 0.85rem;
    }}
    .landing-step-num {{
        font-family: 'Playfair Display', Georgia, serif;
        font-size: 1.55rem;
        font-weight: 800;
        color: rgba(223, 185, 124, 0.38);
        letter-spacing: 0.06em;
        line-height: 1;
    }}
    .landing-about-title {{
        font-family: 'Playfair Display', Georgia, serif;
        font-size: 1.24rem;
        font-weight: 700;
        color: #FFFDFB;
        margin: 0 0 0.45rem 0;
        letter-spacing: 0.01em;
    }}
    .landing-about-desc {{
        font-size: 0.87rem;
        color: rgba(244, 234, 238, 0.84);
        line-height: 1.55;
        margin: 0 0 0.85rem 0;
    }}
    .landing-feat-list {{
        list-style: none;
        padding: 0.65rem 0 0 0;
        margin: 0;
        border-top: 1px solid rgba(223, 185, 124, 0.18);
    }}
    .landing-feat-list li {{
        font-size: 0.8rem;
        color: #F3DFB8;
        margin-bottom: 0.32rem;
        display: flex;
        align-items: center;
        gap: 0.45rem;
    }}
    .landing-feat-dot {{
        width: 5px;
        height: 5px;
        border-radius: 50%;
        background: #DFB97C;
        display: inline-block;
        flex-shrink: 0;
    }}
    /* Unified Smoked-Glass Verified Stats Strip */
    .landing-metrics-bar {{
        margin-top: 1.35rem;
        background: rgba(18, 11, 15, 0.84);
        backdrop-filter: blur(10px);
        -webkit-backdrop-filter: blur(10px);
        border: 1px solid rgba(223, 185, 124, 0.34);
        border-radius: 16px;
        padding: 0.95rem 1.2rem;
        display: grid;
        grid-template-columns: repeat(4, 1fr);
        gap: 0.5rem;
        box-shadow: 0 18px 40px rgba(6, 3, 5, 0.48);
    }}
    .landing-metric-item {{
        text-align: center;
        padding: 0.15rem 0.5rem;
        border-right: 1px solid rgba(223, 185, 124, 0.22);
    }}
    .landing-metric-item:last-child {{
        border-right: none;
    }}
    .landing-metric-num {{
        font-family: 'Playfair Display', Georgia, serif;
        font-size: 1.52rem;
        font-weight: 800;
        color: #F3DFB8;
        line-height: 1.15;
    }}
    .landing-metric-lbl {{
        font-size: 0.74rem;
        color: rgba(245, 236, 239, 0.82);
        letter-spacing: 0.04em;
        margin-top: 0.18rem;
    }}
    .landing-trust-line {{
        text-align: center;
        font-size: 0.78rem;
        color: rgba(243, 223, 184, 0.75);
        margin-top: 0.85rem;
        letter-spacing: 0.04em;
    }}
    .home-hero-text h2 {{
        font-family: 'Playfair Display', Georgia, serif !important;
        color: #FFFFFF !important;
        font-size: 2.3rem;
        font-weight: 700;
        margin-bottom: 0.25rem;
        text-shadow: 0 4px 20px rgba(0, 0, 0, 0.52);
    }}
    .home-hero-sub {{
        color: rgba(255, 250, 245, 0.93);
        font-size: 1.0rem;
        margin-bottom: 1.25rem;
        text-shadow: 0 2px 12px rgba(0, 0, 0, 0.48);
    }}
    .home-section-hdr {{
        font-family: 'Playfair Display', Georgia, serif;
        color: #FFFDFB !important;
        font-size: 1.38rem;
        font-weight: 700;
        margin: 1.45rem 0 0.75rem 0;
        text-shadow: 0 3px 14px rgba(0, 0, 0, 0.52);
    }}
    .card-tag {{
        display: inline-block;
        font-size: 0.7rem;
        font-weight: 700;
        letter-spacing: 0.1em;
        color: #6E162A !important;
        background: #F8EAEE;
        border: 1px solid rgba(110, 22, 42, 0.16);
        padding: 0.22rem 0.7rem;
        border-radius: 999px;
        margin-bottom: 0.55rem;
    }}
    .card-title-dark {{
        font-family: 'Playfair Display', Georgia, serif;
        font-size: 1.38rem;
        font-weight: 700;
        color: #1B1A1F !important;
        margin: 0.15rem 0 0.55rem 0;
        line-height: 1.25;
        display: flex;
        align-items: center;
        gap: 0.65rem;
    }}
    .card-medallion {{
        width: 40px;
        height: 40px;
        min-width: 40px;
        border-radius: 12px;
        background: linear-gradient(145deg, #7A1C2E 0%, #2C0B14 100%);
        border: 1.5px solid #D4B475;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        box-shadow: 0 6px 16px rgba(110, 22, 42, 0.28);
    }}
    /* Merge native Material Symbols seamlessly into the Oxford Burgundy & Ivory palette */
    h1 span[data-testid="stIconMaterial"],
    h2 span[data-testid="stIconMaterial"],
    h3 span[data-testid="stIconMaterial"],
    div[data-testid="stExpander"] summary span[data-testid="stIconMaterial"],
    button[data-baseweb="tab"] span[data-testid="stIconMaterial"],
    div.stButton > button:not([kind="primary"]) span[data-testid="stIconMaterial"],
    div[data-testid="stDownloadButton"] button span[data-testid="stIconMaterial"],
    div[data-testid="stLinkButton"] a:not([kind="primary"]) span[data-testid="stIconMaterial"] {{
        color: #7A1C2E !important;
    }}
    div.stButton > button[kind="primary"] span[data-testid="stIconMaterial"],
    div[data-testid="stLinkButton"] a[kind="primary"] span[data-testid="stIconMaterial"] {{
        color: #FFFDFB !important;
    }}
    .card-desc {{
        font-size: 0.92rem;
        color: #423E48 !important;
        min-height: 5.2rem;
        line-height: 1.56;
        margin-bottom: 0.85rem;
    }}
    .auth-divider {{
        display: flex; align-items: center; text-align: center;
        color: #766E75; font-size: 0.76rem; font-weight: 700; letter-spacing: 0.1em;
        margin: 0.95rem 0;
    }}
    .auth-divider::before, .auth-divider::after {{
        content: ""; flex: 1; border-bottom: 1px solid #E5D8DC;
    }}
    .auth-divider:not(:empty)::before {{ margin-right: 0.75rem; }}
    .auth-divider:not(:empty)::after {{ margin-left: 0.75rem; }}
    .hero-caption-light {{
        color: rgba(255, 250, 245, 0.86);
        font-size: 0.82rem;
        margin-top: 0.9rem;
        text-shadow: 0 1px 8px rgba(0,0,0,0.5);
    }}
    .page-title-3d {{
        display: flex;
        align-items: center;
        gap: 0.85rem;
        margin: 0.2rem 0 0.72rem 0;
    }}
    .page-title-3d h1 {{
        margin: 0 !important;
        padding: 0 !important;
        font-family: 'Playfair Display', Georgia, serif !important;
        font-size: 2.3rem !important;
        font-weight: 800 !important;
        line-height: 1.15 !important;
        color: #1E1C22 !important;
        letter-spacing: -0.015em;
    }}
    .sec-hdr-3d {{
        display: flex;
        align-items: center;
        gap: 0.58rem;
        margin: 1.05rem 0 0.52rem 0;
    }}
    .sec-hdr-3d h3 {{
        margin: 0 !important;
        padding: 0 !important;
        font-family: 'Playfair Display', Georgia, serif !important;
        font-size: 1.44rem !important;
        font-weight: 700 !important;
        line-height: 1.25 !important;
        color: #241F29 !important;
    }}
    {_cached_tab_3d_css()}
    /* Mobile & Tablet Responsive Polish (clean single/2-col layouts + touch-scrollable tabs) */
    @media (max-width: 768px) {{
        .block-container {{
            padding: 0.7rem 0.75rem 2rem 0.75rem !important;
        }}
        .hero-splash {{
            padding: 1.4rem 0.6rem 0.8rem 0.6rem !important;
        }}
        .hero-title {{
            font-size: 2.15rem !important;
            letter-spacing: 0.03em !important;
        }}
        .hero-tagline {{
            font-size: 0.94rem !important;
            padding: 0 0.25rem;
        }}
        .st-key-landing_open_auth button {{
            max-width: 92vw !important;
            padding: 0.78rem 1.8rem !important;
            font-size: 0.98rem !important;
        }}
        .landing-metrics-bar {{
            grid-template-columns: repeat(2, 1fr) !important;
            gap: 0.65rem !important;
            padding: 0.85rem 0.75rem !important;
        }}
        .landing-metric-item {{
            border-right: none !important;
            border-bottom: 1px solid rgba(223, 185, 124, 0.18);
            padding-bottom: 0.45rem !important;
        }}
        .landing-metric-item:nth-last-child(-n+2) {{
            border-bottom: none !important;
        }}
        .home-hero-text h2 {{
            font-size: 1.65rem !important;
        }}
        .card-desc {{
            min-height: auto !important;
        }}
        .page-title-3d h1 {{
            font-size: 1.55rem !important;
        }}
        .page-title-3d svg {{
            width: 38px !important;
            height: 38px !important;
        }}
        div[data-baseweb="tab-list"] {{
            overflow-x: auto !important;
            flex-wrap: nowrap !important;
            -webkit-overflow-scrolling: touch;
            scrollbar-width: thin;
        }}
        .top-brand-sub {{
            display: none !important;
        }}
        .st-key-ai_assistant_fab {{
            right: 14px !important;
            bottom: 14px !important;
        }}
        .st-key-ai_assistant_fab button {{
            padding: 0.56rem 1.05rem !important;
            font-size: 0.84rem !important;
        }}
    }}
    /* Floating Bottom-Right Idea Bridge AI Assistant Launcher */
    .block-container {{
        padding-bottom: 4.5rem !important;
    }}
    .st-key-ai_assistant_fab {{
        position: fixed !important;
        right: 22px !important;
        bottom: 22px !important;
        z-index: 9999 !important;
        width: auto !important;
    }}
    .st-key-ai_assistant_fab button {{
        border-radius: 999px !important;
        padding: 0.66rem 1.32rem !important;
        background: linear-gradient(135deg, #6E162A 0%, #8E1E36 55%, #4A0C1B 100%) !important;
        color: #FFFDFB !important;
        border: 1.8px solid rgba(223, 185, 124, 0.92) !important;
        box-shadow: 0 12px 28px rgba(20, 5, 10, 0.42), 0 0 0 1px rgba(255, 255, 255, 0.14) inset !important;
        font-family: 'Plus Jakarta Sans', sans-serif !important;
        font-weight: 700 !important;
        font-size: 0.9rem !important;
        letter-spacing: 0.02em !important;
        transition: transform 0.2s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.2s ease, border-color 0.2s ease !important;
    }}
    .st-key-ai_assistant_fab button:hover {{
        transform: translateY(-3px) scale(1.03) !important;
        box-shadow: 0 18px 36px rgba(20, 5, 10, 0.54), 0 0 18px rgba(223, 185, 124, 0.36) !important;
        border-color: #F6DA9C !important;
        color: #FFFDFB !important;
    }}
    .st-key-ai_assistant_fab button span[data-testid="stIconMaterial"] {{
        color: #F6DA9C !important;
    }}
    </style>""", unsafe_allow_html=True)

CATALOGS = ["skills", "career_roles", "role_skill_weights", "courses", "prerequisites", "degree_requirements",
            "course_skill_map", "fyp_ideas", "faculty_profiles", "datasets", "demo_students", "demo_users",
            "job_market_skills", "salary_ranges", "market_domains", "market_live_skills"]


# ======================================================================= cached resources
@st.cache_data(show_spinner=False, ttl=3600)
def load_catalogs():
    return {name: load_csv(name) for name in CATALOGS}


@st.cache_resource(show_spinner=False)
def auto_refresh_market_once():
    """Kick off a non-blocking background market refresh once per session if data is >24h old."""
    return start_background_refresh_if_stale(max_age_hours=24.0)


def _secret_opt(name: str) -> str:
    try:
        return str(st.secrets.get(name, "") or "").strip()
    except Exception:
        return ""


@st.cache_resource(show_spinner=False)
def _get_conn_for_url(db_url: str):
    db.init_db(database_url=db_url)
    return db.connect(database_url=db_url)


def get_conn():
    db_url = _secret_opt(db.DATABASE_URL_ENV) or os.environ.get(db.DATABASE_URL_ENV, "").strip()
    return _get_conn_for_url(db_url)


@st.cache_resource(show_spinner="Loading the Sentence-Transformer model ...")
def get_embed_model():
    try:
        return load_embedding_model(), None
    except RuntimeError as e:
        return None, str(e)


@st.cache_resource(show_spinner=False)
def get_classifier():
    return load_model()


@st.cache_resource(show_spinner="Preparing text rankers ...")
def idea_rankers(program: str, with_embeddings: bool):
    ideas = C["fyp_ideas"] if program == "ALL" else filter_by_program(C["fyp_ideas"], program)
    texts = ideas.apply(idea_text, axis=1).tolist()
    emb = EmbeddingRanker(texts, model=get_embed_model()[0]) if with_embeddings else None
    return ideas, texts, TfidfRanker(texts), emb


@st.cache_resource(show_spinner=False)
def faculty_rankers(program: str, with_embeddings: bool, active_only: bool = True):
    fac = C["faculty_profiles"] if program == "ALL" else filter_by_program(C["faculty_profiles"], program)
    if active_only:
        fac = filter_active_faculty(fac)
    usable, skipped = prepare_faculty(fac)
    tf = TfidfRanker(usable["text"]) if not usable.empty else None
    emb = EmbeddingRanker(usable["text"].tolist(), model=get_embed_model()[0]) if (with_embeddings and not usable.empty) else None
    return fac, tf, emb


@st.cache_resource(show_spinner=False)
def all_idea_markets() -> dict:
    """Pre-compute market scores for all 360 catalog ideas once in memory (~120 ms cold, <0.001 ms cached)."""
    lookup = precompute_market_lookup(C["skills"], C["market_domains"], C["market_live_skills"])
    out = {}
    for r in C["fyp_ideas"].itertuples():
        out[r.idea_id] = score_idea_market(
            _val(r, "technical_skills"),
            C["skills"],
            C["market_domains"],
            C["market_live_skills"],
            domain_hint=_val(r, "domain"),
            _lookup=lookup,
        )
    return out


@st.cache_resource(show_spinner=False)
def all_idea_top_faculty() -> dict:
    """Pre-compute top-2 TF-IDF MCS professor matches for all 360 ideas in one vectorized matrix op (~15 ms)."""
    import numpy as np
    from sklearn.metrics.pairwise import cosine_similarity

    fac, fac_tf, _ = faculty_rankers("ALL", False)
    if fac_tf is None or fac.empty:
        return {}
    usable, _ = prepare_faculty(fac)
    if usable.empty:
        return {}
    topics = [f"{r.title}. {r.domain}. {r.technical_skills}. {_val(r, 'detailed_skills')}" for r in C["fyp_ideas"].itertuples()]
    sim_mat = cosine_similarity(fac_tf.vectorizer.transform(topics), fac_tf.matrix)
    prof_rows = list(usable.itertuples())
    out = {}
    for idx, r in enumerate(C["fyp_ideas"].itertuples()):
        scores = sim_mat[idx]
        top_idx = np.argsort(-scores)[:2]
        out[r.idea_id] = ", ".join(
            format_prof_compact(prof_rows[i], sim_pct=round(float(np.clip(scores[i], 0.0, 1.0)) * 100, 1))
            for i in top_idx
            if scores[i] > 0
        )
    return out


try:
    C = load_catalogs()
except DataError as e:
    st.error(f"Data problem: {e}")
    st.info("Fix the file, then run `python scripts/validate_data.py` and refresh this page.")
    st.stop()
conn = get_conn()
auto_refresh_market_once()
SKILL_NAME = dict(zip(C["skills"].skill_id, C["skills"].skill_name))


def disclaimer(key):
    st.caption(f":material/info: {DISCLAIMERS[key]}")


def method_picker(key):
    """Fast lazy method picker: never loads PyTorch/MiniLM unless Semantic or Hybrid is chosen."""
    chosen = st.radio("Matching method", list(METHODS), format_func=METHODS.get, horizontal=True, key=key)
    if chosen != "tfidf":
        model, err = get_embed_model()
        if model is None:
            st.info("Semantic matching is unavailable, so TF-IDF is used. " + err)
            return "tfidf"
    return chosen


def go(page, **state):
    """Button callback: switch page (and optionally set state) before the next rerun."""
    for k, v in state.items():
        st.session_state[k] = v
    st.session_state.page = page


def save(item_type, item_id, label):
    added = db.save_item(conn, st.session_state.user["user_id"], item_type, item_id, label)
    st.toast("Saved" if added else "Already in your saved items")


def _handle_google_oauth_callback():
    """Complete Google OAuth 2.0 redirect callback if ?code=... is present in URL."""
    qp = st.query_params
    err = str(qp.get("error", "") or "").strip()
    if err:
        st.warning(f"Google sign-in was cancelled or blocked ({err}). Please try again.")
        st.query_params.clear()
        return
    code = str(qp.get("code", "") or "").strip()
    state = str(qp.get("state", "") or "").strip()
    if not code:
        return
    cfg = get_google_oauth_config(_secret_opt)
    if not google_oauth_configured(cfg):
        return
    if not verify_oauth_state(cfg, state):
        st.error("Google sign-in session expired or state mismatch. Please click 'Continue with Google' again.")
        st.query_params.clear()
        return
    try:
        info = exchange_google_code(cfg, code)
        roles_ee = filter_by_program(C["career_roles"], "EE").role_name.tolist()
        u, is_new = db.find_or_create_google_student(
            conn,
            email=info["email"],
            display_name=info["display_name"],
            google_sub=info["google_sub"],
            program="EE",
            semester=5,
            career_preference=roles_ee[0] if roles_ee else "",
        )
        st.session_state.user = u
        st.session_state.page = "Home"
        if is_new:
            st.session_state.google_welcome_new = True
        st.query_params.clear()
        st.rerun()
    except Exception as e:
        st.error(f"Google sign-in failed: {e}")
        st.query_params.clear()


# ======================================================================= login
def page_login():
    inject_theme(hero_bg=True)
    _handle_google_oauth_callback()

    auth_view = st.session_state.get("auth_view", "landing")

    # ---- VIEW 1: Luxury Welcome & About Showcase (with Dead-Center Floating Sign In / Sign Up Bubble) ----
    if auth_view != "auth":
        st.markdown(f"""
        <div class="hero-splash">
          {_logo_markup(176)}
          <div class="hero-pill">Military College of Signals · NUST</div>
          <div class="hero-title">IDEA BRIDGE</div>
          <div class="hero-tagline">
            Your AI-guided FYP, career &amp; academic companion built exclusively for MCS
            <b>EE</b>, <b>SE</b>, and <b>IS</b> students — turn your courses and skills into
            a market-validated project with the right supervisor and build manual.
          </div>
        </div>
        """, unsafe_allow_html=True)

        # Signature Luxury Floating Bubble CTA — mathematically centered & balanced
        if st.button("Sign In / Sign Up  →", key="landing_open_auth", type="primary"):
            st.session_state.auth_view = "auth"
            st.rerun()

        # Smoked-Glass 3-Pillar Showcase merged seamlessly into the campus backdrop
        st.markdown(
            "<div class='landing-section-eyebrow'>Built For Every Stage Of Your FYP</div>"
            "<div class='landing-section-title'>Everything You Need — In One Unified Workspace</div>",
            unsafe_allow_html=True,
        )
        a1, a2, a3 = st.columns(3, gap="medium")
        with a1:
            st.markdown(
                f"<div class='landing-about-card'>"
                f"<div class='landing-card-top'>{_card_medallion_svg('finder')}<span class='landing-step-num'>01</span></div>"
                f"<div class='landing-about-title'>Discover Your FYP</div>"
                f"<p class='landing-about-desc'>Not sure what to build? Match past MCS theses and curated ideas "
                f"directly to your passed courses, grades, and strongest technical niches.</p>"
                f"<ul class='landing-feat-list'>"
                f"<li><span class='landing-feat-dot'></span>TF-IDF + Semantic AI search across 360 FYPs</li>"
                f"<li><span class='landing-feat-dot'></span>Live 136-credit DAG Audit &amp; Estimated CGPA</li>"
                f"</ul></div>",
                unsafe_allow_html=True,
            )
        with a2:
            st.markdown(
                f"<div class='landing-about-card'>"
                f"<div class='landing-card-top'>{_card_medallion_svg('market')}<span class='landing-step-num'>02</span></div>"
                f"<div class='landing-about-title'>Validate &amp; Build</div>"
                f"<p class='landing-about-desc'>Already have an idea? Test its Global &amp; Pakistan market demand, "
                f"check 5-year MCS archive novelty, and unlock a tailored execution guide.</p>"
                f"<ul class='landing-feat-list'>"
                f"<li><span class='landing-feat-dot'></span>Pakistan &amp; Global hiring demand + employers</li>"
                f"<li><span class='landing-feat-dot'></span>Hardware, Software &amp; Combined Build Manuals</li>"
                f"</ul></div>",
                unsafe_allow_html=True,
            )
        with a3:
            st.markdown(
                f"<div class='landing-about-card'>"
                f"<div class='landing-card-top'>{_card_medallion_svg('blueprint')}<span class='landing-step-num'>03</span></div>"
                f"<div class='landing-about-title'>Connect &amp; Launch</div>"
                f"<p class='landing-about-desc'>Bridge straight to execution with the right MCS supervisors, "
                f"gap-closing courses, curated datasets, and offline-ready research papers.</p>"
                f"<ul class='landing-feat-list'>"
                f"<li><span class='landing-feat-dot'></span>60 MCS professors + editable approach email drafts</li>"
                f"<li><span class='landing-feat-dot'></span>Career alignment, 4-week roadmap &amp; CV builder</li>"
                f"</ul></div>",
                unsafe_allow_html=True,
            )

        paper_cnt_str = f"{_cached_paper_count():,}"
        st.markdown(f"""
        <div class="landing-metrics-bar">
          <div class="landing-metric-item">
            <div class="landing-metric-num">360</div>
            <div class="landing-metric-lbl">MCS Archive &amp; Curated FYPs</div>
          </div>
          <div class="landing-metric-item">
            <div class="landing-metric-num">60</div>
            <div class="landing-metric-lbl">Matched MCS Professors</div>
          </div>
          <div class="landing-metric-item">
            <div class="landing-metric-num">180</div>
            <div class="landing-metric-lbl">Official EE · SE · IS Courses</div>
          </div>
          <div class="landing-metric-item">
            <div class="landing-metric-num">{paper_cnt_str}</div>
            <div class="landing-metric-lbl">Offline Research Papers</div>
          </div>
        </div>
        <div class="landing-trust-line">
          Privacy-First Architecture · Zero Academic PII · Explainable AI &amp; Transparent Formulas
        </div>
        """, unsafe_allow_html=True)
        return

    # ---- VIEW 2: Dedicated Account Sign In / Sign Up Page ----
    top_l, _ = st.columns([1.6, 6.4])
    if top_l.button("← Back to Overview", key="auth_back_landing"):
        st.session_state.auth_view = "landing"
        st.rerun()

    st.markdown(f"""
    <div style="text-align:center;margin:0.2rem 0 1.05rem 0;">
      {_logo_markup(94)}
    </div>
    """, unsafe_allow_html=True)

    _, mid, _ = st.columns([1.0, 2.2, 1.0])
    with mid:
        with st.container(key="glass_login"):
            st.markdown("<h3 style='text-align:center;margin-bottom:0.15rem;color:#6E162A;'>Sign In or Create Account</h3>",
                        unsafe_allow_html=True)
            st.markdown("<p class='small' style='text-align:center;margin-bottom:1.0rem;'>"
                        "Continue with your Google account or register with your email to enter your personalized MCS FYP workspace.</p>",
                        unsafe_allow_html=True)

            # Option 1: Sign in with Google (official 4-color Google 'G' mark + real OAuth 2.0 when configured)
            g_cfg = get_google_oauth_config(_secret_opt)
            if google_oauth_configured(g_cfg):
                oauth_state = make_oauth_state(g_cfg)
                auth_url = build_google_auth_url(g_cfg, oauth_state)
                st.markdown(
                    f"<a class='google-oauth-btn' href='{_esc(auth_url)}' target='_blank' rel='noopener noreferrer'>"
                    f"{GOOGLE_G_SVG}<span>Continue with Google</span></a>",
                    unsafe_allow_html=True,
                )
            else:
                if st.button("Continue with Google", key="btn_google_setup", width="stretch"):
                    st.session_state.show_google_setup = not st.session_state.get("show_google_setup", False)
                if st.session_state.get("show_google_setup"):
                    st.info(
                        "**Connect Real Google Sign-In (2-minute setup):**\n"
                        "1. Open [Google Cloud Console → Credentials](https://console.cloud.google.com/apis/credentials) "
                        "and create an **OAuth 2.0 Web Client ID**.\n"
                        "2. Add Authorized Redirect URI: `http://localhost:8501` (or your deployed HTTPS URL).\n"
                        "3. Paste `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` into `.streamlit/secrets.toml` "
                        "(or environment variables) and refresh — Google accounts will link automatically!",
                        icon=":material/info:",
                    )

            st.markdown("<div class='auth-divider'>OR CONTINUE WITH EMAIL</div>", unsafe_allow_html=True)

            # Option 2: Sign In or Register with Email
            t_in, t_reg = st.tabs(["Sign In with Email", "Register with Email"], key="tabs_auth")

            with t_in:
                with st.form("student_signin_form"):
                    s_user = st.text_input("Email address or username", placeholder="e.g. ali.khan@mcs.edu.pk")
                    s_pass = st.text_input("Password", type="password")
                    if st.form_submit_button("Sign in →", type="primary", width="stretch"):
                        u = db.authenticate_student(conn, s_user, s_pass)
                        if u is None:
                            st.error("Invalid email/username or password.")
                        else:
                            st.session_state.user = u
                            st.session_state.page = "Home"
                            st.rerun()

                with st.expander(":material/key: Forgot password? Reset with your 1-time Recovery Code"):
                    st.caption("Use the 1-time Recovery Code (`MCS-XXXX-XXXX`) issued when you registered to set a new password.")
                    with st.form("student_reset_pw_form", clear_on_submit=True):
                        fu = st.text_input("Email or username *", placeholder="e.g. ali.khan@mcs.edu.pk")
                        fc = st.text_input("Recovery Code *", placeholder="e.g. MCS-4F9A-7C2E")
                        fp1, fp2 = st.columns(2)
                        fn1 = fp1.text_input("New password * (min 6 chars)", type="password")
                        fn2 = fp2.text_input("Confirm new password *", type="password")
                        if st.form_submit_button("Reset password"):
                            if fn1 != fn2:
                                st.error("New passwords do not match.")
                            else:
                                try:
                                    next_code = db.reset_student_password_with_recovery(conn, fu, fc, fn1)
                                    st.success("Password updated! Sign in above with your new password.")
                                    st.warning(f"Your OLD recovery code is void. Save your NEW Recovery Code: **`{next_code}`**")
                                    st.download_button(
                                        ":material/download: Download new Recovery Code (.txt)",
                                        data=f"Idea Bridge Recovery Code\nAccount: {fu.strip().lower()}\nRecovery Code: {next_code}\n",
                                        file_name="idea_bridge_recovery_code.txt",
                                        mime="text/plain",
                                    )
                                except ValueError as e:
                                    st.error(str(e))

            with t_reg:
                st.caption("Create your private MCS student account. Academic analytics use an anonymous ID (`STU###`) "
                           "and your email is used only for account sign-in & Google linking.")
                with st.form("student_register_form"):
                    r_name = st.text_input("Full name / Display name *", placeholder="e.g. Ali Khan")
                    r_email = st.text_input("Email address *", placeholder="e.g. ali.khan@mcs.edu.pk or ali@gmail.com")
                    rc1, rc2, rc3 = st.columns([2.0, 0.9, 1.0])
                    r_prog = rc1.selectbox("Degree Program *", list(PROGRAMS), format_func=PROGRAM_LABELS.get)
                    r_sem = rc2.number_input("Semester", min_value=1, max_value=8, value=5, step=1)
                    r_batch = rc3.text_input("Batch", placeholder="e.g. 2023")
                    rp1, rp2 = st.columns(2)
                    r_pass = rp1.text_input("Password * (min 6 chars)", type="password")
                    r_pass2 = rp2.text_input("Confirm password *", type="password")
                    if st.form_submit_button("Create Account & Enter Idea Bridge →", type="primary", width="stretch"):
                        if not r_email.strip():
                            st.error("Email address is required.")
                        elif r_pass != r_pass2:
                            st.error("Passwords do not match.")
                        else:
                            try:
                                roles_for_prog = filter_by_program(C["career_roles"], r_prog).role_name.tolist()
                                u = db.register_student(
                                    conn,
                                    username="",
                                    password=r_pass,
                                    program=r_prog,
                                    semester=int(r_sem),
                                    batch=r_batch,
                                    career_preference=roles_for_prog[0] if roles_for_prog else "",
                                    email=r_email,
                                    display_name=r_name,
                                )
                                rec_code = u.pop("recovery_code", "")
                                st.session_state.user = u
                                st.session_state.new_recovery_code = rec_code
                                st.session_state.page = "Home"
                                st.toast(f"Welcome {u['display_name']}! Anonymous ID: {u['anon_student_id']}")
                                st.rerun()
                            except ValueError as e:
                                st.error(str(e))

        # Discreet Admin Sign-In (Demo student/advisor accounts auto-hidden on live Cloud PostgreSQL)
        hide_all_demos = should_hide_demo_users(
            _secret_opt(HIDE_DEMO_USERS_ENV),
            is_cloud_pg=db.is_postgres(conn),
            allow_cloud_secret=_secret_opt(ALLOW_CLOUD_DEMOS_ENV),
        )
        hide_admin = hide_demo_admin_enabled(_secret_opt("IDEA_BRIDGE_HIDE_DEMO_ADMIN"))
        has_admin_pw = bool(configured_admin_password(_secret_opt(ADMIN_PASSWORD_ENV)))
        show_admin_form = hide_admin or has_admin_pw or hide_all_demos
        if (not hide_all_demos) or show_admin_form:
            exp_lbl = (
                ":material/admin_panel_settings: Admin Sign-In"
                if hide_all_demos
                else ":material/school: Prototype Demo Accounts & Advisor / Admin Access"
            )
            with st.expander(exp_lbl):
                if not hide_all_demos:
                    users = db.list_demo_users(conn)
                    if hide_admin:
                        users = users[users["role"] != "admin"].reset_index(drop=True)
                    labels = {r.username: f"{r.username}  ({r.role}{', ' + r.anon_student_id if r.anon_student_id else ''})"
                              for r in users.itertuples()}
                    names = list(labels)
                    if names:
                        choice = st.selectbox("Choose a 1-click demo account", names, format_func=labels.get,
                                              index=names.index("student_demo1") if "student_demo1" in names else 0,
                                              key="demo_account_select")
                        if st.button("Enter with Demo Account", key="btn_demo_login", width="stretch"):
                            st.session_state.user = db.get_user(conn, choice)
                            st.session_state.page = None
                            st.rerun()
                if show_admin_form:
                    with st.form("admin_signin_form"):
                        apw = st.text_input("Admin password", type="password")
                        if st.form_submit_button("Sign in as Admin"):
                            ok, msg = verify_admin_password(apw, _secret_opt(ADMIN_PASSWORD_ENV))
                            if ok:
                                st.session_state.user = db.get_user(conn, "admin_demo")
                                st.session_state.admin_unlocked = True
                                st.session_state.page = None
                                st.rerun()
                            else:
                                st.error(msg)
                if not hide_all_demos:
                    st.caption(DISCLAIMERS["synthetic"])


# ======================================================================= helpers for students
def current_student():
    u = st.session_state.user
    return u["anon_student_id"], db.get_profile(conn, u["anon_student_id"])

def skill_names_for(sid):
    """Catalog skill names plus the student's additional skills (typed text and its matched catalog skill)."""
    names = {SKILL_NAME[s] for s in db.get_skills(conn, sid)}
    for r in db.list_custom_skills(conn, sid).itertuples():
        names.add(r.skill_text)
        if r.matched_skill_id in SKILL_NAME:
            names.add(SKILL_NAME[r.matched_skill_id])
    return sorted(names)



def student_audit(sid, program, requesting_user):
    records = db.get_effective_student_records(conn, requesting_user, sid, C["demo_students"], program=program)
    courses = filter_by_program(C["courses"], program, shared=())
    prereqs = filter_by_program(C["prerequisites"], program, shared=())
    req = C["degree_requirements"].set_index("program").loc[program]
    return run_audit(records, courses, prereqs, req, program), courses, prereqs


# ======================================================================= pages
def page_home():
    sid, prof = current_student()
    u = st.session_state.user
    auth_meta = db.get_auth_meta(conn, u["username"])
    disp_name = u.get("display_name") or auth_meta.get("display_name") or u["username"]
    prog = prof["program"]
    prog_full = PROGRAM_LABELS.get(prog, prog)
    records = db.get_effective_student_records(conn, u, sid, C["demo_students"], program=prog)
    res, _, _ = student_audit(sid, prog, u)
    gpa_info = compute_estimated_gpa(records, C["courses"], prog)
    levels = db.get_skills(conn, sid)
    custom_n = len(db.list_custom_skills(conn, sid))
    saved_n = len(db.list_saved(conn, u["user_id"]))

    if st.session_state.get("new_recovery_code"):
        rc_val = st.session_state.new_recovery_code
        with st.container(key="glass_rc"):
            st.warning(
                f":material/key: **Save your 1-time Recovery Code now:** **`{rc_val}`** — keep this safe to reset a forgotten password."
            )
            rb1, rb2, _ = st.columns([1.8, 1.8, 2.4])
            rb1.download_button(
                ":material/download: Download Recovery Code (.txt)",
                data=f"Idea Bridge Recovery Code\nAccount: {auth_meta.get('email') or u['username']}\nAnonymous ID: {sid}\nRecovery Code: {rc_val}\n",
                file_name=f"idea_bridge_recovery_{sid}.txt",
                mime="text/plain",
            )
            if rb2.button(":material/check_circle: I saved my recovery code", key="home_dismiss_rc"):
                st.session_state.pop("new_recovery_code", None)
                st.rerun()

    if st.session_state.get("google_welcome_new"):
        with st.container(key="glass_gwelcome"):
            st.info(
                ":material/verified: **Welcome to Idea Bridge!** Your Google account is linked permanently. "
                "Your profile starts on **EE · Semester 5** by default — pick your exact MCS degree (**EE / SE / IS**), "
                "semester, and skills so FYP Finder and Degree Audit personalize for you."
            )
            gw1, gw2, _ = st.columns([2.0, 1.5, 2.5])
            gw1.button(":material/person: Set My Degree & Semester →", key="home_gwelcome_prof", type="primary",
                       on_click=go, args=("My Profile",))
            if gw2.button("Dismiss", key="home_gwelcome_dismiss"):
                st.session_state.pop("google_welcome_new", None)
                st.rerun()

    st.markdown(
        f"<div class='home-hero-text'><h2>Welcome back, {_esc(disp_name)}</h2>"
        f"<div class='home-hero-sub'>{_esc(prog_full)} · Semester <b>{int(prof['semester'])}</b> · "
        f"Click your circular <b>Profile</b> emblem in the top-right corner anytime for your degree, semester, "
        f"skills, CGPA &amp; Degree Audit.</div></div>",
        unsafe_allow_html=True,
    )

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Degree Progress", f"{res.progress_pct}%", f"{res.completed_credits:.0f}/{res.required_credits:.0f} credits",
              delta_color="off")
    k2.metric("Estimated CGPA", f"{gpa_info['gpa']:.2f} / 4.00" if gpa_info["gpa"] is not None else "—",
              f"{gpa_info['graded_courses']} graded courses" if gpa_info["gpa"] is not None else "Add grades in Profile",
              delta_color="off")
    k3.metric("Skills Rated", f"{len(levels) + custom_n}", f"{len(levels)} catalog · {custom_n} custom", delta_color="off")
    k4.metric("Saved Items", saved_n, "Ideas, papers & faculty", delta_color="off")

    st.markdown("<div class='home-section-hdr'>Choose Your FYP Journey</div>", unsafe_allow_html=True)
    c1, c2, c3 = st.columns(3, gap="medium")

    with c1:
        with st.container(key="glass_card_1"):
            st.markdown("<span class='card-tag'>01 · EXPLORE</span>", unsafe_allow_html=True)
            st.markdown(f"<div class='card-title-dark'>{_card_medallion_svg('finder')}<span>FYP Finder</span></div>", unsafe_allow_html=True)
            st.markdown(
                "<p class='card-desc'>Not sure what to choose or build for your FYP? Discover the best MCS projects "
                "matched to your courses, grades, skills, market demand — with full Hardware/Software build manuals.</p>",
                unsafe_allow_html=True,
            )
            st.button("Explore FYP Finder →", key="home_card_finder", type="primary", width="stretch",
                      on_click=go, args=("FYP Finder",))

    with c2:
        with st.container(key="glass_card_2"):
            st.markdown("<span class='card-tag'>02 · VALIDATE</span>", unsafe_allow_html=True)
            st.markdown(f"<div class='card-title-dark'>{_card_medallion_svg('market')}<span>Market &amp; Idea Check</span></div>", unsafe_allow_html=True)
            st.markdown(
                "<p class='card-desc'>Already have an FYP idea? Check Global &amp; Pakistan Market Standard, "
                "archive overlap, skill fit, Hardware/Software build &amp; coding manual, and stronger alternatives.</p>",
                unsafe_allow_html=True,
            )
            st.button("Check Market & Fit →", key="home_card_market_check", type="primary", width="stretch",
                      on_click=go, args=("Check My FYP",))

    with c3:
        with st.container(key="glass_card_3"):
            st.markdown("<span class='card-tag'>03 · EXECUTE</span>", unsafe_allow_html=True)
            st.markdown(f"<div class='card-title-dark'>{_card_medallion_svg('blueprint')}<span>FYP Blueprint &amp; Mentors</span></div>", unsafe_allow_html=True)
            st.markdown(
                "<p class='card-desc'>Have an idea but not sure how to build it? Get a step-by-step Hardware/Coding "
                "manual, required skills, gap-closing courses, MCS professors with email drafts, datasets &amp; papers.</p>",
                unsafe_allow_html=True,
            )
            st.button("Build Your Blueprint →", key="home_card_blueprint", type="primary", width="stretch",
                      on_click=go, args=("FYP Blueprint & Mentors",))

    st.markdown("<div style='height: 0.9rem;'></div>", unsafe_allow_html=True)
    with st.container(key="glass_tools"):
        st.markdown("<div class='card-title-dark' style='font-size:1.18rem;margin-bottom:0.85rem;'>"
                    "Career, Market &amp; Research Suite</div>", unsafe_allow_html=True)
        suite_items = [
            ("career", "Career Alignment", "Role match & skill gaps", "home_tool_career", "Career Alignment"),
            ("roadmap", "4-Week Skill Roadmap", "Prioritized study plan", "home_tool_road", "Skill Roadmap"),
            ("jobs", "Job Hunt & CV Builder", "Posting match & tracker", "home_tool_jobs", "Job Hunt"),
            ("trends", "Market Trends", "Global & Pakistan demand", "home_tool_mkt", "Market Trends"),
            ("papers", "Papers & Datasets", f"{_cached_paper_count():,} cached offline", "home_tool_papers", "Papers & Datasets"),
            ("about", "About & Verification", "ML F1, methods & ethics", "home_tool_about", "About & Data"),
        ]
        for row_idx in (0, 3):
            cols = st.columns(3, gap="medium")
            for col, (ico, title, sub, bkey, target_page) in zip(cols, suite_items[row_idx:row_idx + 3]):
                with col:
                    st.markdown(
                        f"<div class='suite-tile-hdr'>{icon_3d(ico, 38)}"
                        f"<div><div class='suite-tile-title'>{title}</div>"
                        f"<div class='suite-tile-sub'>{sub}</div></div></div>",
                        unsafe_allow_html=True,
                    )
                    st.button(f"Open {title} →", key=bkey, width="stretch", on_click=go, args=(target_page,))
            if row_idx == 0:
                st.markdown("<div style='height:0.55rem;'></div>", unsafe_allow_html=True)

    exp_niche = st.expander(
        "Quick glimpse: My strongest academic niches (from courses & grades)",
        key="exp_home_niches",
        icon=":material/trending_up:",
        on_change="rerun",
    )
    if exp_niche.open:
        with exp_niche:
            nich = compute_niches(records, C["courses"], C["course_skill_map"], C["skills"], prog)
            if nich.empty or nich.courses_counted.sum() == 0:
                st.info("No completed courses entered yet. Click **Profile → Edit Courses & Grades** in the top-right corner to unlock your personal niches.", icon=":material/person:")
                st.button("Open My Profile", key="home_open_prof", icon=":material/person:", on_click=go, args=("My Profile",))
            else:
                st.bar_chart(nich.head(5).set_index("niche").score_pct)
    st.markdown(f"<p class='hero-caption-light'>{_inline_svg('info', '#E6CC96')}{DISCLAIMERS['synthetic']}</p>", unsafe_allow_html=True)


def page_profile():
    sid, prof = current_student()
    u = st.session_state.user
    prog = prof["program"]
    records = db.get_effective_student_records(conn, u, sid, C["demo_students"], program=prog)
    res_audit, prog_courses_audit, _ = student_audit(sid, prog, u)
    gpa_info = compute_estimated_gpa(records, C["courses"], prog)
    current = db.get_skills(conn, sid)
    custom_df = db.list_custom_skills(conn, sid)

    page_title_3d("profile", "My Profile &amp; Academic Hub")
    st.caption(f"Username **{u['username']}** · Anonymous ID **{sid}** · {PROGRAM_LABELS.get(prog, prog)} · "
               f"Semester **{prof['semester']}** · Batch **{prof.get('batch') or '-'}**")

    p1, p2, p3, p4 = st.columns(4)
    p1.metric("Degree & Semester", f"{prog} · Sem {prof['semester']}", f"Batch {prof.get('batch') or '-'}", delta_color="off")
    p2.metric("Estimated CGPA", f"{gpa_info['gpa']:.2f} / 4.00" if gpa_info["gpa"] is not None else "—",
              f"{gpa_info['graded_credits']:.0f} graded credits" if gpa_info["gpa"] is not None else "No grades yet",
              delta_color="off")
    p3.metric("Degree Progress", f"{res_audit.progress_pct}%",
              f"{res_audit.completed_credits:.0f}/{res_audit.required_credits:.0f} credits", delta_color="off")
    p4.metric("Skills Rated", f"{len(current) + len(custom_df)}",
              f"{len(current)} catalog · {len(custom_df)} custom", delta_color="off")

    if st.session_state.get("new_recovery_code"):
        rc_val = st.session_state.new_recovery_code
        st.warning(
            f":material/key: **Save your 1-time Recovery Code now:** **`{rc_val}`**  \n"
            "Idea Bridge does not send automated password-reset emails yet — keep this 1-time Recovery Code safe as your instant way to reset a forgotten password."
        )
        rb1, rb2, _ = st.columns([1.8, 1.8, 2.4])
        rb1.download_button(
            ":material/download: Download Recovery Code (.txt)",
            data=f"Idea Bridge Recovery Code\nUsername: {u['username']}\nAnonymous ID: {sid}\nRecovery Code: {rc_val}\n",
            file_name=f"idea_bridge_recovery_{sid}.txt",
            mime="text/plain",
        )
        if rb2.button(":material/check_circle: I saved my recovery code", key="btn_dismiss_rc"):
            st.session_state.pop("new_recovery_code", None)
            st.rerun()

    t_info, t_skills, t_audit, t_courses, t_proj = st.tabs([
        "Degree & Semester",
        "My Skills",
        "GPA & Degree Audit",
        "Edit Courses & Grades",
        "Projects & Saved",
    ], key="tabs_profile", on_change="rerun")

    if t_info.open:
        with t_info:
            with st.form("profile"):
                c1, c2, c3, c4 = st.columns([1.5, 1.6, 0.8, 0.8])
                program = c1.selectbox("Degree Program", list(PROGRAMS),
                                       index=list(PROGRAMS).index(prog) if prog in PROGRAMS else 0,
                                       format_func=PROGRAM_LABELS.get,
                                       help="Selects official MCS courses, prerequisites, roles, FYP ideas and faculty.")
                roles = filter_by_program(C["career_roles"], program).role_name.tolist()
                pref = c2.selectbox("Career preference", roles,
                                    index=roles.index(prof["career_preference"]) if prof["career_preference"] in roles else 0)
                sem_val = int(prof.get("semester") or 5)
                semester = c3.number_input("Semester", min_value=1, max_value=8, value=max(1, min(8, sem_val)), step=1)
                batch = c4.text_input("Batch", value=str(prof.get("batch") or ""))
                interests = st.text_input("Interests (comma separated)", prof["interests"] or "")
                if st.form_submit_button(":material/save: Save degree & profile", type="primary"):
                    valid_roles = filter_by_program(C["career_roles"], program).role_name.tolist()
                    safe_pref = pref if pref in valid_roles else (valid_roles[0] if valid_roles else pref)
                    db.update_profile(conn, sid, program, interests, safe_pref, semester=int(semester), batch=batch)
                    st.success("Profile saved.")
                    st.rerun()

            st.divider()
            with st.expander(":material/lock: Account Security (Change Password & Recovery Code)"):
                uname_now = u["username"]
                am = db.get_auth_meta(conn, uname_now)
                if am.get("auth_provider") == "google":
                    st.success(f":material/verified: Signed in via Google (**{am.get('email') or uname_now}**). Password management is handled by your Google account.")
                elif db.is_real_account(conn, uname_now):
                    with st.form("change_pw_form", clear_on_submit=True):
                        cp1 = st.text_input("Current password *", type="password")
                        cp2, cp3 = st.columns(2)
                        np1 = cp2.text_input("New password * (min 6 characters)", type="password")
                        np2 = cp3.text_input("Confirm new password *", type="password")
                        if st.form_submit_button("Update password"):
                            if np1 != np2:
                                st.error("New passwords do not match.")
                            else:
                                try:
                                    db.change_student_password(conn, uname_now, cp1, np1)
                                    st.success("Password updated successfully.")
                                except ValueError as e:
                                    st.error(str(e))
                    st.markdown("**Regenerate 1-time Recovery Code**")
                    with st.form("regen_rc_form", clear_on_submit=True):
                        rp_cur = st.text_input("Confirm current password to generate a new code *", type="password")
                        if st.form_submit_button(":material/key: Generate new Recovery Code"):
                            try:
                                new_rc = db.regenerate_recovery_code(conn, uname_now, rp_cur)
                                st.session_state.new_recovery_code = new_rc
                                st.success(f"Generated new Recovery Code: `{new_rc}` (old code is now void).")
                                st.rerun()
                            except ValueError as e:
                                st.error(str(e))
                else:
                    st.info("You are signed in with a 1-click demo account (no password). Create a real student account "
                            "on the login screen to use password-protected login and a recovery code.")

    if t_skills.open:
        with t_skills:
            st.subheader("Technical & Soft Skills (five self-rating levels)")
            st.caption("Grades are not proof of practical skill. Choose 'Project/certificate evidence' only if you can show it.")
            new_levels = {}
            level_list = list(LEVELS)
            for cat, grp in C["skills"].groupby("category", sort=False):
                ids = grp.skill_id.tolist()
                chosen_now = [s for s in ids if s in current]
                with st.expander(f"{cat}  ({len(chosen_now)} selected)"):
                    chosen = st.multiselect("Select skills", ids, default=chosen_now, format_func=SKILL_NAME.get,
                                            key=f"ms_{cat}")
                    for s in chosen:
                        default = level_name(current.get(s, 0.25))
                        lv = st.select_slider(SKILL_NAME[s], level_list[1:],
                                              value=default if default in level_list[1:] else "Beginner", key=f"lv_{s}")
                        new_levels[s] = LEVELS[lv]
            if st.button(":material/save: Save skills", type="primary"):
                db.set_skills(conn, sid, new_levels)
                st.success(f"Saved {len(new_levels)} skills.")

            st.subheader("Additional skills")
            st.caption("Can't find your skill above? Type it here. The system suggests which skill area it belongs "
                       "to, and you can change that before adding. These are self-reported.")
            area_options = C["skills"].category.drop_duplicates().tolist() + ["Uncategorized"]
            extra_txt = st.text_input("Your skill", key="extra_txt",
                                      placeholder="e.g. TensorFlow, Docker, AutoCAD, public speaking")
            if st.button(":material/search: Suggest skill area"):
                if not extra_txt.strip():
                    st.warning("Type a skill name first before suggesting a skill area.")
                else:
                    emb_mod = get_embed_model()[0] if "sentence_transformers" in sys.modules else None
                    found = suggest_niche(extra_txt, C["skills"], emb_mod)
                    st.session_state.extra_found = dict(found, text=extra_txt.strip())
                    st.session_state.extra_cat = found["category"]
            found = st.session_state.get("extra_found")
            if found and found["text"] and found["text"] == extra_txt.strip():
                if found["matched_skill_name"]:
                    st.info(f"This looks like **{found['matched_skill_name']}**, which is already in the list above "
                            f"(similarity {found['score']}, {found['method']}). You can still add it in your own words.")
                else:
                    st.info(f"Suggested skill area: **{found['category']}** "
                            f"(similarity {found['score']}, {found['method']}).")
                st.selectbox("Skill area", area_options, key="extra_cat")
                st.select_slider("Your level", level_list[1:], value="Beginner", key="extra_lv")

                def add_extra():
                    db.add_custom_skill(conn, sid, found["text"], st.session_state.extra_cat,
                                        found["matched_skill_id"], LEVELS[st.session_state.extra_lv])
                    st.session_state.extra_txt = ""
                    st.session_state.pop("extra_found", None)
                    st.toast("Skill added.")

                st.button(":material/add: Add this skill", on_click=add_extra)
            if custom_df.empty:
                st.caption("No additional skills yet.")
            else:
                for cat, grp in custom_df.groupby("category"):
                    st.markdown(f"**{cat}:** " + ", ".join(f"{r.skill_text} ({level_name(r.level)})"
                                                            for r in grp.itertuples()))
                remove = st.selectbox("Remove an additional skill", [""] + custom_df.skill_text.tolist(), key="extra_rm")
                if remove and st.button(":material/delete: Remove"):
                    db.delete_custom_skill(conn, sid, remove)
                    st.rerun()

    if t_audit.open:
        with t_audit:
            st.subheader("Estimated CGPA & Academic Standing")
            gpa_str = f"{gpa_info['gpa']:.2f} / 4.00" if gpa_info["gpa"] is not None else "Not yet calculated"
            st.info(f"**Estimated CGPA:** **{gpa_str}** — {gpa_info['note']}")
            nich_p = compute_niches(records, C["courses"], C["course_skill_map"], C["skills"], prog)
            if not nich_p.empty and nich_p.courses_counted.sum() > 0:
                st.markdown("**My strongest niches (from passed courses & grades):**")
                st.bar_chart(nich_p.head(5).set_index("niche").score_pct)
            st.subheader("Degree Audit")
            show_audit(res_audit, prog_courses_audit)

    if t_courses.open:
        with t_courses:
            prog_courses = filter_by_program(C["courses"], prog, shared=()).sort_values(
                ["semester_offered", "course_code"]
            ).reset_index(drop=True)
            eff = records
            has_custom = db.has_custom_course_records(conn, sid, program=prog)
            is_real = db.is_real_student_id(conn, sid)

            if has_custom:
                st.success(f"Using your saved personal course record (**{len(eff)}** entry/entries). "
                           "Changes here immediately update Estimated CGPA, Degree Audit, and FYP Finder.")
            elif is_real:
                st.info("You haven't entered your courses yet. Mark the courses you have passed or are currently taking below "
                        "and click **Save my courses & grades** — your Estimated CGPA, Degree Audit, and FYP Finder update immediately.")
            else:
                st.info(f"Currently showing the seeded demo transcript (**{len(eff)}** entries). "
                        "Edit below and click **Save my courses & grades** to test with your own courses, or reset anytime.")

            latest_by_code = {}
            if not eff.empty:
                tmp_eff = eff.copy()
                tmp_eff["attempt_num"] = pd.to_numeric(tmp_eff["attempt"], errors="coerce").fillna(1)
                for code, grp in tmp_eff.groupby("course_code"):
                    latest_by_code[str(code)] = grp.sort_values("attempt_num").iloc[-1]

            editor_rows = []
            for r in prog_courses.itertuples():
                rec = latest_by_code.get(r.course_code)
                st_val = str(rec["status"]) if rec is not None else "not_taken"
                gr_val = "" if rec is None or pd.isna(rec["grade"]) else str(rec["grade"]).strip()
                att_val = int(float(rec["attempt"])) if rec is not None and pd.notna(rec["attempt"]) else 1
                editor_rows.append(dict(
                    course_code=r.course_code,
                    course_title=r.course_title,
                    credits=float(r.credits),
                    semester=int(r.semester_offered),
                    type=r.type,
                    status=st_val if st_val in db.COURSE_STATUSES else "not_taken",
                    grade=gr_val if gr_val in db.COURSE_GRADES else "",
                    attempt=max(1, min(4, att_val)),
                ))
            ed_df = pd.DataFrame(editor_rows)
            st.caption(f"Set **status** and **grade** for your {prog} courses (leave untaken courses as `not_taken`).")
            edited = st.data_editor(
                ed_df,
                hide_index=True,
                width="stretch",
                key=f"course_editor_{sid}_{prog}",
                disabled=["course_code", "course_title", "credits", "semester", "type"],
                column_config={
                    "course_code": st.column_config.TextColumn("Code", width="small"),
                    "course_title": st.column_config.TextColumn("Course Title", width="large"),
                    "credits": st.column_config.NumberColumn("Cr", format="%.0f", width="small"),
                    "semester": st.column_config.NumberColumn("Sem", format="%d", width="small"),
                    "type": st.column_config.TextColumn("Type", width="small"),
                    "status": st.column_config.SelectboxColumn(
                        "Status", options=["not_taken"] + list(db.COURSE_STATUSES), required=True, width="small"
                    ),
                    "grade": st.column_config.SelectboxColumn(
                        "Grade", options=list(db.COURSE_GRADES), required=False, width="small"
                    ),
                    "attempt": st.column_config.NumberColumn("Attempt", min_value=1, max_value=4, step=1, width="small"),
                },
            )
            cb1, cb2, cb3 = st.columns([1.8, 1.8, 2.4])
            if cb1.button(":material/save: Save my courses & grades", type="primary", key="btn_save_courses"):
                to_save = []
                for r in edited.itertuples():
                    if r.status != "not_taken":
                        to_save.append(dict(
                            course_code=r.course_code,
                            status=r.status,
                            grade="" if pd.isna(r.grade) else str(r.grade),
                            attempt=int(r.attempt) if pd.notna(r.attempt) else 1,
                            semester_taken=int(r.semester),
                        ))
                try:
                    n_saved = db.replace_course_records(conn, sid, prog, to_save)
                    st.success(f"Saved {n_saved} course record(s). CGPA, Degree Audit, and FYP Finder are updated!")
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))
            if has_custom and not is_real:
                if cb2.button(":material/undo: Reset to demo transcript", key="btn_reset_courses"):
                    db.clear_course_records(conn, sid, program=prog)
                    st.toast("Reverted to seeded demo transcript.")
                    st.rerun()
            elif has_custom:
                if cb2.button(":material/delete: Clear all courses", key="btn_clear_courses"):
                    db.clear_course_records(conn, sid, program=prog)
                    st.toast(f"{prog} course records cleared.")
                    st.rerun()
            cb3.button(":material/explore: Go to FYP Finder", key="btn_go_finder", on_click=go, args=("FYP Finder",))

            with st.expander(":material/add: Add / update a single course or repeat attempt"):
                with st.form("single_course_form", clear_on_submit=True):
                    sc1, sc2, sc3, sc4, sc5 = st.columns([2, 1.2, 1, 0.9, 0.9])
                    code_opts = prog_courses.course_code.tolist()
                    title_map = dict(zip(prog_courses.course_code, prog_courses.course_title))
                    sel_code = sc1.selectbox("Course", code_opts, format_func=lambda c: f"{c} — {title_map.get(c, '')}")
                    sel_status = sc2.selectbox("Status", list(db.COURSE_STATUSES))
                    sel_grade = sc3.selectbox("Grade", list(db.COURSE_GRADES), index=2)
                    sel_att = sc4.number_input("Attempt", min_value=1, max_value=4, value=1, step=1)
                    sel_sem = sc5.number_input("Sem taken", min_value=1, max_value=8, value=int(prof.get("semester") or 1), step=1)
                    if st.form_submit_button("Save course entry"):
                        try:
                            if not has_custom and not is_real and not eff.empty:
                                db.replace_course_records(conn, sid, prog, eff.to_dict("records"))
                            db.upsert_course_record(conn, sid, prog, sel_code, sel_status, sel_grade, int(sel_att), int(sel_sem))
                            st.success(f"Saved {sel_code} (attempt {int(sel_att)}, {sel_status}).")
                            st.rerun()
                        except ValueError as e:
                            st.error(str(e))

            with st.expander(":material/upload: Import courses from CSV (bulk upload)"):
                st.caption("Upload a CSV with columns: `course_code,status,grade,attempt,semester_taken` "
                           "(valid statuses: passed, in_progress, failed, withdrawn).")
                sample_codes = prog_courses.course_code.tolist()[:2] or ["EE-111", "CS-114"]
                template_csv = (
                    "course_code,status,grade,attempt,semester_taken\n"
                    f"{sample_codes[0]},passed,A,1,1\n"
                    f"{sample_codes[-1]},passed,B+,1,1\n"
                )
                st.download_button(":material/download: Download CSV template", data=template_csv,
                                   file_name=f"courses_template_{prog}.csv", mime="text/csv")
                up = st.file_uploader("Upload transcript CSV", type=["csv"], key="up_courses_csv")
                if up is not None and st.button("Import uploaded CSV", key="btn_import_csv"):
                    try:
                        up_df = pd.read_csv(up, dtype=str).fillna("")
                        req_cols = {"course_code", "status"}
                        if not req_cols.issubset(set(up_df.columns)):
                            st.error("CSV must include at least `course_code` and `status` columns.")
                        else:
                            rows_in = []
                            for r in up_df.to_dict("records"):
                                rows_in.append(dict(
                                    course_code=r.get("course_code", ""),
                                    status=r.get("status", "passed"),
                                    grade=r.get("grade", ""),
                                    attempt=int(r.get("attempt") or 1),
                                    semester_taken=int(r.get("semester_taken") or 1),
                                ))
                            n_imp = db.replace_course_records(conn, sid, prog, rows_in)
                            st.success(f"Imported {n_imp} course row(s).")
                            st.rerun()
                    except Exception as e:
                        st.error(f"Could not import CSV: {e}")

            st.caption(":material/info: Course lists for EE, SE, and IS reflect NUST MCS public curricula (mcs.nust.edu.pk) — "
                       "verify batch-specific electives/prerequisites with your MCS handbook.")

    if t_proj.open:
        with t_proj:
            st.subheader("Projects and certificates (optional evidence)")
            with st.form("proj", clear_on_submit=True):
                t = st.text_input("Project or certificate title *")
                d = st.text_area("Short description")
                c1, c2 = st.columns(2)
                tech = c1.text_input("Technologies used")
                url = c2.text_input("Link (GitHub / certificate URL)")
                demo = st.multiselect("Skills demonstrated", C["skills"].skill_id.tolist(), format_func=SKILL_NAME.get)
                if st.form_submit_button("Add"):
                    if not t.strip():
                        st.warning("Title is required.")
                    else:
                        db.add_project(conn, sid, title=t, description=d, technologies=tech, url=url,
                                       skills_demonstrated="; ".join(SKILL_NAME[x] for x in demo), confidence="self-reported")
                        st.success("Added.")
            projects = db.list_projects(conn, sid)
            if projects.empty:
                st.caption("No projects or certificates added yet - that is fine, this section is optional.")
            else:
                st.dataframe(
                    projects[["title", "technologies", "skills_demonstrated", "url"]],
                    hide_index=True,
                    column_config={"url": st.column_config.LinkColumn("Link")},
                )
                proj_opts = {int(r.project_id): f"{r.title} ({r.technologies or 'no tech listed'})" for r in projects.itertuples()}
                rm_c1, rm_c2 = st.columns([3.5, 1.3], vertical_alignment="bottom")
                rm_pid = rm_c1.selectbox(
                    "Remove a project / certificate",
                    [None] + list(proj_opts.keys()),
                    format_func=lambda pid: "Select a project to remove..." if pid is None else proj_opts[pid],
                    key="prof_rm_proj_sel",
                )
                if rm_pid is not None and rm_c2.button(":material/delete: Delete project", key="prof_rm_proj_btn", width="stretch"):
                    db.delete_project(conn, int(rm_pid), sid)
                    st.toast("Project deleted.")
                    st.rerun()

            st.divider()
            section_hdr_3d("star", "Saved Items (Ideas, Papers &amp; Faculty)")
            sv_all = db.list_saved(conn, u["user_id"])
            if sv_all.empty:
                st.caption("Nothing saved yet. Click Save on any FYP idea, paper, or MCS professor.")
            else:
                for t_item, label in (("idea", "FYP ideas"), ("paper", "Papers"), ("faculty", "Faculty")):
                    sub = sv_all[sv_all.item_type == t_item]
                    if not sub.empty:
                        st.markdown(f"**{label} ({len(sub)})**")
                        for r in sub.itertuples():
                            sc1, sc2 = st.columns([5, 1])
                            sc1.write(f"{r.item_label} · saved {r.saved_at}")
                            if sc2.button("Remove", key=f"prof_rm_{t_item}_{r.item_id}"):
                                db.delete_saved(conn, u["user_id"], t_item, r.item_id)
                                st.rerun()


def show_audit(res, courses):
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Progress", f"{res.progress_pct}%")
    c2.metric("Completed credits", f"{res.completed_credits:.0f} / {res.required_credits:.0f}")
    c3.metric("Remaining credits", f"{res.remaining_credits:.0f}")
    c4.metric("Electives remaining", f"{res.elective_credits_remaining:.0f} Cr")
    st.progress(int(res.progress_pct))
    st.caption(f"Progress = completed credits / required credits × 100 = {res.completed_credits:.0f} / "
               f"{res.required_credits:.0f} × 100. Electives above the requirement are not counted.")
    for m in res.messages:
        st.warning(m)
    title = courses.set_index("course_code").course_title
    name = lambda codes: [f"{c} {title.get(c, '')}" for c in codes]
    t1, t2, t3, t4, t5 = st.tabs(["Eligible next", "Blocked", "Bottlenecks", "History", "Prerequisite graph"], key="tabs_audit")
    with t1:
        e = eligible_table(res, courses)
        if e.empty:
            st.info("No eligible courses.")
        else:
            st.dataframe(e, hide_index=True)
    with t2:
        b = blocked_table(res, courses)
        if b.empty:
            st.success("Nothing is blocked.")
        else:
            st.dataframe(b, hide_index=True)
    with t3:
        if res.bottlenecks:
            st.write("Incomplete courses that unlock the most other incomplete courses (graph descendants):")
            st.dataframe(pd.DataFrame([(c, title[c], n) for c, n in res.bottlenecks],
                                      columns=["course_code", "title", "courses it unlocks"]), hide_index=True)
        else:
            st.info("No bottlenecks - nothing remaining depends on an incomplete course.")
    with t4:
        cols = st.columns(2)
        cols[0].markdown("**Completed:** " + (", ".join(name(sorted(res.completed))) or "none"))
        cols[0].markdown("**In progress:** " + (", ".join(name(res.in_progress)) or "none"))
        cols[1].markdown("**Failed (latest attempt):** " + (", ".join(name(res.failed_current)) or "none"))
        cols[1].markdown("**Repeated:** " + (", ".join(name(res.repeated)) or "none"))
        cols[1].markdown("**Withdrawn:** " + (", ".join(name(res.withdrawn)) or "none"))
        st.markdown("**Remaining core courses:** " + (", ".join(name(res.remaining_core)) or "none"))
    with t5:
        g = build_prerequisite_graph(courses, filter_by_program(C["prerequisites"], res.program, shared=()))
        colour = {c: "#b7e4c7" for c in res.completed}
        colour.update({c: "#ffe8a3" for c in res.in_progress})
        colour.update({c: "#a9d6f5" for c in res.eligible})
        colour.update({c: "#f7b2b2" for c in res.blocked})
        dot = ["digraph G { rankdir=LR; node [shape=box, style=filled, fontsize=10];"]
        for n in g.nodes:
            if g.degree(n) == 0:
                continue
            dot.append(f'"{n}" [fillcolor="{colour.get(n, "#eeeeee")}", tooltip="{title.get(n, "")}"];')
        dot += [f'"{a}" -> "{b}";' for a, b in g.edges]
        st.graphviz_chart("\n".join(dot) + "}")
        st.caption("Green = completed · Yellow = in progress · Blue = eligible · Red = blocked. Isolated courses hidden.")
    disclaimer("academic")


def page_audit():
    sid, prof = current_student()
    h1, h2 = st.columns([4, 1.4])
    page_title_3d("grad_cap", "Degree Audit", target=h1)
    h2.button(":material/edit: Edit my courses & grades", on_click=go, args=("My Profile",), key="audit_edit_courses")
    res, courses, _ = student_audit(sid, prof["program"], st.session_state.user)
    show_audit(res, courses)
    with st.expander("Privacy check (demo of role restrictions)"):
        other = st.selectbox("Try to open another student's record",
                             ["EE001", "EE002", "EE003", "EE004", "EE005", "SE001", "IS001", "CS001"])
        if st.button("Check access"):
            try:
                db.check_access(st.session_state.user, other)
                st.success(f"Allowed: {other} is your own record.")
            except db.AccessDenied as e:
                st.error(str(e))


def page_career():
    sid, prof = current_student()
    page_title_3d("career", "Career and Job-Market Alignment")
    levels = db.get_skills(conn, sid)
    roles = filter_by_program(C["career_roles"], prof["program"])
    names = roles.role_name.tolist()
    default = names.index(prof["career_preference"]) if prof["career_preference"] in names else 0
    role_name = st.selectbox("Career role", names, index=default)
    role = roles[roles.role_name == role_name].iloc[0]
    w = C["role_skill_weights"][C["role_skill_weights"].role_id == role.role_id]
    a = compute_alignment(w, levels)
    if a.get("message"):
        st.warning(a["message"])
    c1, c2 = st.columns([1, 2])
    c1.metric("Role alignment", f"{a['score']}%")
    c1.progress(int(a["score"]))
    c2.markdown(f"**{role_name}** - {role.description}")
    st.latex(r"\text{Alignment}=\frac{\sum(\text{importance}\times\text{student score})}{\sum\text{importance}}\times100"
             + rf"=\frac{{{a['numerator']}}}{{{a['denominator']}}}\times100={a['score']}\%")
    st.dataframe(a["table"][["skill_name", "importance", "student_level", "student_score", "contribution", "status"]],
                 hide_index=True)
    m1, m2 = st.columns(2)
    m1.markdown("**:material/check_circle: Matched skills:** " + (", ".join(a["matched"]) or "none yet"))
    m2.markdown("**:material/error: Missing important skills:** " + (", ".join(a["missing"]) or "none"))
    st.caption("Missing = importance ≥ 0.6 and your level below 'Comfortable' (0.60). Thresholds are set in "
               "src/career_matching.py.")
    res, courses, _ = student_audit(sid, prof["program"], st.session_state.user)
    sc = suggest_courses(a.get("missing_ids", []), filter_by_program(C["course_skill_map"], prof["program"], shared=()),
                         courses, set(res.completed))
    st.subheader("Suggested courses for missing skills")
    if sc.empty:
        st.caption("No course suggestions (no missing skills or no mapped course).")
    else:
        st.dataframe(sc, hide_index=True)
    st.subheader("Suggested portfolio projects")
    for p in split_list(role.suggested_projects):
        st.markdown(f"- {p}")
    st.subheader("Market Standard & Hiring Landscape (Global & Pakistan)")
    rm = score_role_market(w, C["skills"], C["market_domains"], C["market_live_skills"])
    if rm["combined_score"] > 0:
        mc1, mc2, mc3 = st.columns(3)
        mc1.metric("Market standard", f"{rm['combined_score']}%", rm["tier"], delta_color="off")
        mc2.metric("Global demand", f"{rm['global_score']}%")
        mc3.metric("Pakistan demand", f"{rm['pakistan_score']}%")
        st.markdown(f"**:material/business: Top employers in Pakistan:** {', '.join(rm['pakistan_companies']) or '-'}")
        st.markdown(f"**:material/public: Global benchmark companies:** {', '.join(rm['global_companies']) or '-'}")
        if rm["live_hits"]:
            hits_str = ", ".join(f"{s} ({n} postings / {pct}%)" for s, n, pct in rm["live_hits"][:6])
            st.caption(f"Live public job-API snapshot mentions: {hits_str}")
        st.caption(f"Sources: {'; '.join(rm['sources'])} · Updated {rm['last_updated']}")
        disclaimer("market")
    jm = job_market_panel(role.role_id, C["job_market_skills"], C["salary_ranges"])
    if jm["skills"] is not None or jm["salary"] is not None:
        st.subheader("Historical job-market & salary archives")
        if jm["skills"] is not None:
            st.dataframe(jm["skills"], hide_index=True)
        if jm["salary"] is not None:
            st.dataframe(jm["salary"], hide_index=True)
    else:
        st.caption(":material/info: Role-level salary ranges are intentionally omitted until an authorized "
                   "Pakistan/NUST compensation dataset is loaded — Idea Bridge never fabricates salaries.")
    st.caption(f"Role-skill source: {role.source}. {('O*NET reference: ' + role.onet_reference) if role.onet_reference else ''}")
    with st.expander("Compare all roles"):
        all_scores = [(r.role_name, compute_alignment(C["role_skill_weights"][C["role_skill_weights"].role_id == r.role_id],
                                                      levels)["score"]) for r in roles.itertuples()]
        all_scores.sort(key=lambda x: -x[1])
        st.dataframe(pd.DataFrame(all_scores, columns=["Role", "Alignment %"]), hide_index=True,
                     column_config={"Alignment %": st.column_config.ProgressColumn(format="%.1f%%", min_value=0,
                                                                                     max_value=100)})
    disclaimer("career")


def program_for_user():
    u = st.session_state.user
    if u["role"] == "student":
        return db.get_profile(conn, u["anon_student_id"])["program"]
    return st.session_state.get("adv_program", "EE")


def _val(obj, attr, default=""):
    """Safely read an optional column from a Series, dict or namedtuple as a trimmed string."""
    v = obj.get(attr, default) if isinstance(obj, (dict, pd.Series)) else getattr(obj, attr, default)
    return default if v is None or (isinstance(v, float) and pd.isna(v)) else str(v).strip()


def format_prof_compact(p, sim_pct=None) -> str:
    cnt = _val(p, "supervised_count")
    conf = _val(p, "data_confidence")
    avail = _val(p, "availability")
    extra = f", {cnt} FYPs" if cnt and cnt != "0" else ""
    note = " †" if conf == "Medium" else ""
    if "former" in avail.lower() or "leave" in avail.lower() or "sharjah" in avail.lower():
        note += " [verify campus status]"
    pct = p.similarity_pct if sim_pct is None else sim_pct
    return f"{p.faculty_name}{note} ({pct}%{extra})"


def format_prof_heading(p) -> str:
    desig = _val(p, "designation")
    cnt = _val(p, "supervised_count")
    conf = _val(p, "data_confidence")
    avail = _val(p, "availability")
    bits = []
    if desig:
        bits.append(desig)
    if cnt and cnt != "0":
        bits.append(f"{cnt} MCS FYP{'s' if cnt != '1' else ''}")
    head = f"**{p.faculty_name}**"
    if bits:
        head += f" ({', '.join(bits)})"
    if conf == "Medium":
        head += " · *profile details inferred — verify*"
    elif avail and not avail.startswith("Not modelled"):
        head += f" · *{avail}*"
    return head


def idea_meta_line(r) -> str:
    parts = [_val(r, "idea_id"), _val(r, "mcs_program") or _val(r, "program")]
    origin = _val(r, "origin")
    if origin:
        parts.append(origin)
    code = _val(r, "archive_code")
    yr = _val(r, "year")
    if code:
        parts.append(f"{code} ({yr})" if yr else code)
    elif yr:
        parts.append(yr)
    for col in ("domain", "difficulty", "software_hardware"):
        v = _val(r, col)
        if v:
            parts.append(v)
    return " · ".join(parts)


def archived_sup_line(r) -> str:
    sup = _val(r, "supervisor")
    cos = _val(r, "co_supervisor")
    if not sup and not cos:
        return ""
    bits = []
    if sup:
        bits.append(f"Supervisor: {sup}")
    if cos:
        bits.append(f"Co-Supervisor: {cos}")
    return "Archived MCS record — " + " · ".join(bits)


def idea_market(r) -> dict:
    iid = _val(r, "idea_id")
    cached = all_idea_markets().get(iid) if iid else None
    if cached is not None:
        return cached
    return score_idea_market(_val(r, "technical_skills"), C["skills"], C["market_domains"],
                             C["market_live_skills"], domain_hint=_val(r, "domain"))


def render_market_inline(mk: dict):
    if mk["combined_score"] <= 0:
        return
    pk_co = ", ".join(mk["pakistan_companies"][:4])
    st.markdown(
        f"<span class='small'>{_inline_svg('market')}Market standard: <b>{mk['tier']} ({mk['combined_score']}%)</b> — "
        f"Global {mk['global_score']}% · Pakistan {mk['pakistan_score']}%<br>"
        f"{_inline_svg('company')}Top Pakistan employers: {pk_co or '-'}</span>",
        unsafe_allow_html=True,
    )


def render_market_section(mk: dict, key_prefix: str = "mk"):
    section_hdr_3d("market", "Market Standard &amp; Hiring Landscape (Global &amp; Pakistan)")
    if mk["combined_score"] <= 0:
        st.info(mk.get("message") or "No market benchmark mapped for this idea yet.")
        return
    c1, c2, c3 = st.columns(3)
    c1.metric("Market standard", f"{mk['combined_score']}%", mk["tier"], delta_color="off")
    c2.metric("Global demand", f"{mk['global_score']}%")
    c3.metric("Pakistan demand", f"{mk['pakistan_score']}%")
    st.caption("Market standard = 50% Global Demand + 50% Pakistan Demand averaged over this project's mapped skills.")
    p1, p2 = st.columns(2)
    p1.markdown("**:material/business: Top companies hiring in Pakistan**  \n" + (", ".join(mk["pakistan_companies"]) or "-"))
    if mk["pakistan_hubs"]:
        p1.caption("Key Pakistan hubs: " + ", ".join(mk["pakistan_hubs"]))
    p2.markdown("**:material/public: Global benchmark companies**  \n" + (", ".join(mk["global_companies"]) or "-"))
    if mk["target_roles"]:
        p2.caption("Target career roles: " + ", ".join(mk["target_roles"]))
    live = mk.get("live_summary")
    if live and live.get("matched_skills"):
        hits = ", ".join(f"{s} ({n} postings / {pct}%)" for s, n, pct in live["matched_skills"][:6])
        st.info(f"**Live job-API snapshot** ({live['source_api']}, {live['total_postings']} postings, "
                f"refreshed {live['fetched_at']}): {hits}")
    if not mk["breakdown"].empty:
        with st.expander("Skill-by-skill market breakdown & sources"):
            st.dataframe(mk["breakdown"], hide_index=True)
            st.caption(f"Sources: {'; '.join(mk['sources'])} · Updated {mk['last_updated']}")
    disclaimer("market")


PROJECT_TYPE_OPTIONS = {
    "Auto-detect": "",
    "Hardware only": "Hardware",
    "Software only": "Software",
    "Hardware + Software": "Both",
}


def manual_for_idea_row(r, student_skills) -> dict:
    """Build a Hardware / Software / Combined Build & Coding Manual for any catalog or archive FYP row."""
    desc = " ".join(
        x for x in (_val(r, "abstract"), _val(r, "description"), _val(r, "problem_statement")) if x
    )
    req_skills = split_list(_val(r, "technical_skills"))
    det_skills = split_list(_val(r, "detailed_skills"))
    tools_all = "; ".join(x for x in (_val(r, "tools"), "; ".join(det_skills[:6])) if x)
    return build_project_manual(
        title=_val(r, "title"),
        description=desc,
        required_skills=req_skills,
        student_skill_names=student_skills,
        tools=tools_all,
        domain=_val(r, "domain"),
        explicit_type=_val(r, "software_hardware"),
        safety_note=_val(r, "safety_note"),
        deliverables=_val(r, "deliverables"),
        evaluation_metrics=_val(r, "evaluation_metrics"),
    )


def render_project_manual(manual: dict, key_prefix: str, compact: bool = False):
    """Render a Hardware, Software, or Combined Hardware+Software Build & Coding Manual cleanly."""
    ptype = manual["project_type"]
    scope_hint = {
        "Hardware": "Hardware components, lab instruments, step-by-step assembly & safety guide.",
        "Software": "Programming languages, frameworks, copy-ready folder structure & coding workflow.",
        "Both": "Full Hardware components manual + Software coding manual + Hardware ↔ Software integration bridge.",
    }[ptype]

    if not compact:
        section_hdr_3d("courses", "Project Build &amp; Coding Manual")
    st.markdown(
        f"<div style='display:flex;align-items:center;gap:0.65rem;flex-wrap:wrap;margin:0.3rem 0 0.65rem 0;'>"
        f"{icon_3d(ptype, 36)}"
        f"<span style='display:inline-flex;align-items:center;padding:0.26rem 0.85rem;border-radius:999px;"
        f"background:#F9ECEF;border:1px solid #DFB9C1;color:#6E162A;font-weight:700;font-size:0.86rem;'>"
        f"{manual['type_badge']}</span>"
        f"<span class='small'>{scope_hint}</span></div>",
        unsafe_allow_html=True,
    )

    if manual["have_skills"] or manual["need_skills"] or manual["listed_tools"]:
        sk_parts = []
        if manual["have_skills"]:
            sk_parts.append(f"**:material/check_circle: Skills you have:** {', '.join(manual['have_skills'])}")
        if manual["need_skills"]:
            sk_parts.append(f"**:material/push_pin: Skills to learn:** {', '.join(manual['need_skills'])}")
        if manual["listed_tools"] and not compact:
            sk_parts.append(f"**:material/handyman: Listed tools:** {', '.join(manual['listed_tools'][:10])}")
        st.markdown("  \n".join(sk_parts))

    # --- HARDWARE MANUAL (Hardware or Both) ---
    hw_df = manual["hardware_components"]
    if ptype in ("Hardware", "Both") and not hw_df.empty:
        st.markdown("#### :material/memory: Hardware Components, Lab Equipment & How to Use Them")
        st.dataframe(
            hw_df.rename(columns={
                "component": "Component / Equipment",
                "purpose": "What It Does",
                "how_to_use": "How to Use It",
            }),
            hide_index=True,
            width="stretch",
        )
        st.markdown("**Step-by-Step Hardware Build & Lab Testing Manual**")
        for step in manual["hardware_steps"]:
            st.markdown(f"- {step}")
        if manual["safety_text"]:
            st.warning(f"**Hardware Safety:** {manual['safety_text']}", icon=":material/warning:")

    # --- SOFTWARE & CODING MANUAL (Software or Both) ---
    sw = manual["software"]
    if ptype in ("Software", "Both") and sw:
        st.markdown("#### :material/code: Software & Coding Manual — Languages, Stack & Workflow")
        st.info("**Recommended Programming Languages:** " + " · ".join(sw["languages"]), icon=":material/code:")
        layers_df = pd.DataFrame(sw["layers"]).rename(columns={
            "layer": "Layer",
            "technology": "Language / Framework / Tools",
            "how_to_use": "How Coding Is Done",
        })
        st.dataframe(layers_df, hide_index=True, width="stretch")
        if compact:
            st.markdown("**Recommended Code Folder Structure**")
            st.code(sw["folder_tree"], language="text")
            st.markdown("**Step-by-Step Coding & Verification Workflow**")
            for step in sw["steps"]:
                st.markdown(f"- {step}")
        else:
            c_tree, c_steps = st.columns([1.05, 1.35])
            with c_tree:
                st.markdown("**Recommended Code Folder Structure**")
                st.code(sw["folder_tree"], language="text")
            with c_steps:
                st.markdown("**Step-by-Step Coding & Verification Workflow**")
                for step in sw["steps"]:
                    st.markdown(f"- {step}")

    # --- INTEGRATION GUIDE (Both only) ---
    if ptype == "Both" and manual["integration"]:
        st.markdown("#### :material/hub: Hardware ↔ Software Integration Guide")
        for heading, detail in manual["integration"]:
            st.markdown(f"- **{heading}:** {detail}")

    safe_slug = "".join(ch if ch.isalnum() or ch in ("_", "-") else "_" for ch in key_prefix)[:48]
    st.download_button(
        "Download Build & Coding Manual (.md)",
        data=manual["markdown"],
        file_name=f"fyp_build_manual_{safe_slug}.md",
        mime="text/markdown",
        icon=":material/download:",
        key=f"{key_prefix}_dl_manual",
    )


def render_proposal_pack_section(
    title: str,
    description: str,
    manual: dict,
    market: dict,
    domain: str,
    professors: list,
    required_skills: list,
    have_skills: list,
    need_skills: list,
    key_prefix: str,
) -> None:
    """Render the Submission-Ready FYP Proposal & Viva Defense Pack (16-week plan + 5 Viva Q&As)."""
    section_hdr_3d("proposal", "Submission-Ready FYP Proposal &amp; Viva Defense Pack")
    u = st.session_state.get("user", {})
    prog = program_for_user()
    sem = 7
    disp = u.get("display_name") or u.get("username") or "[Your Full Name]"
    if u.get("role") == "student":
        _, prof = current_student()
        sem = int(prof.get("semester") or 7)
    pack = generate_fyp_proposal_pack(
        title=title,
        description=description,
        manual=manual,
        market=market,
        domain=domain,
        program=prog,
        semester=sem,
        student_name=disp,
        professors=professors,
        required_skills=required_skills,
        have_skills=have_skills,
        need_skills=need_skills,
    )
    t_sched, t_viva, t_doc = st.tabs(["16-Week Timeline", "5 Viva Defense Q&A", "Full Proposal Preview"], key="tabs_proposal")
    with t_sched:
        st.dataframe(pd.DataFrame(pack["timeline"], columns=["Phase", "Milestone", "Expected Deliverable"]), hide_index=True, width="stretch")
    with t_viva:
        for idx, (q, a) in enumerate(pack["viva_qa"], 1):
            st.markdown(f"**Q{idx}. {q}**  \n*Framework:* {a}")
    with t_doc:
        st.markdown(pack["markdown"])
    slug = "".join(ch if ch.isalnum() or ch in ("_", "-") else "_" for ch in key_prefix)[:42]
    st.download_button(
        "Download FYP Proposal & Viva Pack (.md)",
        data=pack["markdown"],
        file_name=f"FYP_Proposal_Pack_{slug}.md",
        mime="text/markdown",
        icon=":material/download:",
        type="primary",
        key=f"{key_prefix}_dl_prop",
    )


def render_idea_card(r, student_skills, key_prefix):
    with st.container(border=True):
        ptype_raw = _val(r, "software_hardware") or "Software"
        ptype_lbl = {"Hardware": "Hardware Project", "Software": "Software Project", "Both": "Combined Hardware + Software Project"}.get(ptype_raw, ptype_raw)
        c1, c2 = st.columns([4, 1])
        c1.markdown(
            f"**{r.title}**  \n"
            f"<span class='small'>{_inline_svg(ptype_raw)}{ptype_lbl} · {idea_meta_line(r)}</span>",
            unsafe_allow_html=True,
        )
        c2.metric("Similarity", f"{r.similarity_pct}%")
        st.progress(min(int(r.similarity_pct), 100))
        st.write(r.problem_statement)
        have, need = skill_overlap(r.technical_skills, student_skills)
        st.markdown(f"<span class='small'>Matched terms: <i>{_esc(r.matched_terms or '-')}</i><br>"
                    f"Skills you have: {_esc(', '.join(have) or '-')} · Skills to learn: {_esc(', '.join(need) or '-')}</span>",
                    unsafe_allow_html=True)
        render_market_inline(idea_market(r))
        sup_line = archived_sup_line(r)
        if sup_line:
            st.markdown(f"<span class='small'>{_inline_svg('archive')}{sup_line}</span>", unsafe_allow_html=True)
        names = all_idea_top_faculty().get(_val(r, "idea_id"), "")
        if names:
            st.markdown(f"<span class='small'>{_inline_svg('mentor')}Best MCS professor match: {names}</span>",
                        unsafe_allow_html=True)

        exp_man = st.expander(f"Build & Coding Manual ({ptype_lbl})", key=f"exp_card_{key_prefix}_{r.idea_id}", icon=":material/menu_book:", on_change="rerun")
        if exp_man.open:
            with exp_man:
                render_project_manual(manual_for_idea_row(r, student_skills), key_prefix=f"{key_prefix}_man_{r.idea_id}", compact=True)

        b1, b2, _ = st.columns([1.2, 1.0, 2.8])
        b1.button("Open details", key=f"{key_prefix}_open_{r.idea_id}", icon=":material/description:", on_click=go,
                  args=("FYP Idea Detail",), kwargs={"selected_idea": r.idea_id})
        if b2.button("Save", key=f"{key_prefix}_save_{r.idea_id}", icon=":material/bookmark_border:"):
            save("idea", r.idea_id, r.title)


def page_fyp(embedded: bool = False):
    if not embedded:
        page_title_3d("idea_bulb", "FYP Idea Discovery")
    program = program_for_user()
    u = st.session_state.user
    student_skill_names = []
    interests = ""
    if u["role"] == "student":
        _, prof = current_student()
        student_skill_names = skill_names_for(u["anon_student_id"])

        interests = prof["interests"] or ""
    topic = st.text_input("Describe your FYP interest", key="fyp_topic",
                          placeholder="e.g. Explainable Urdu-English phishing detection")
    c1, c2 = st.columns(2)
    use_skills = c1.checkbox("Add my skills and interests to the query", value=False,
                             help="Off = rank by the topic only (this is what the evaluation uses).")
    boost_market = c2.checkbox("Blend ranking with Market Demand (70% relevance + 30% market)", value=False,
                               help="Re-ranks matching ideas to favour higher Global + Pakistan market demand.")
    method = method_picker("fyp_method")
    all_ideas_df = C["fyp_ideas"]
    avail_origins = sorted(x for x in all_ideas_df.get("origin", pd.Series(dtype=str)).unique() if x)
    avail_years = sorted((x for x in all_ideas_df.get("year", pd.Series(dtype=str)).unique() if x), reverse=True)
    avail_depts = sorted(x for x in all_ideas_df.get("mcs_program", pd.Series(dtype=str)).unique() if x)
    with st.expander("Filters"):
        f1, f2, f3 = st.columns(3)
        diff = f1.multiselect("Difficulty", ["Beginner", "Intermediate", "Advanced"])
        hw = f2.multiselect("Software / hardware", ["Software", "Hardware", "Both"])
        top_k = f3.slider("Number of results", 3, 15, 8)
        g1, g2, g3 = st.columns(3)
        origins = g1.multiselect("Source", avail_origins) if avail_origins else []
        years = g2.multiselect("MCS Archive year", avail_years) if avail_years else []
        mcs_depts = g3.multiselect("MCS department (EE/SE/IS)", avail_depts) if avail_depts else []
        all_programs = st.checkbox("Include ideas from all programs (EE, SE, IS, CS and interdisciplinary)", value=True)
    compare = st.toggle("Compare TF-IDF vs semantic side by side", value=False) if method != "tfidf" else False

    model, _ = get_classifier()
    if not topic.strip():
        st.info("Please enter a topic or interest to get ranked ideas. Example: *smart energy monitoring* or *5G MIMO antenna*.")
        disclaimer("fyp")
        return
    query = build_query(topic, interests if use_skills else "", student_skill_names if use_skills else [])
    if model is not None:
        preds = predict_domain(model, topic)
        st.markdown("**Predicted research domain (trained classifier):** " +
                    " · ".join(f"{d} ({p}%)" for d, p in preds))
        st.caption("The classifier always chooses one of its trained domains; a low top score means the topic may be "
                   "outside them. It is a model confidence, not a guarantee.")
    ideas, texts, tf, emb = idea_rankers("ALL" if all_programs else program, with_embeddings=(method != "tfidf"))

    def ranked(m):
        res, warn = rank(ideas, texts, query, m, tf, emb, top_k=len(ideas))
        if diff:
            res = res[res.difficulty.isin(diff)]
        if hw:
            res = res[res.software_hardware.isin(hw)]
        if origins and "origin" in res.columns:
            res = res[res.origin.isin(origins)]
        if years and "year" in res.columns:
            res = res[res.year.isin(years)]
        if mcs_depts and "mcs_program" in res.columns:
            res = res[res.mcs_program.isin(mcs_depts)]
        if boost_market and not res.empty:
            max_sim = max(float(res.similarity_pct.max()), 1.0)
            res = res.copy()
            res["_mk"] = [idea_market(row)["combined_score"] for row in res.itertuples()]
            res["_blend"] = 0.7 * (100.0 * res.similarity_pct / max_sim) + 0.3 * res["_mk"]
            res = res.sort_values("_blend", ascending=False).drop(columns=["_mk", "_blend"])
        return res.head(top_k), warn

    if compare:
        cols = st.columns(2)
        for col, m in zip(cols, ["tfidf", "embedding"]):
            with col:
                st.subheader(METHODS[m])
                res, warn = ranked(m)
                if warn:
                    st.warning(warn)
                for r in res.itertuples():
                    render_idea_card(r, student_skill_names, m)
    else:
        res, warn = ranked(method)
        scope = "all MCS programs" if all_programs else f"the {program} + interdisciplinary catalog"
        has_inferred = (C["faculty_profiles"].get("data_confidence", pd.Series("", index=C["faculty_profiles"].index)) == "Medium").any()
        inf_note = " · † professor profile details inferred, verify" if has_inferred else ""
        st.caption(f"Method used: **{METHODS[method]}** · {len(ideas)} ideas searched in {scope}{inf_note}")
        if warn:
            st.warning(warn)
        if res.empty and not warn:
            st.info("No ideas match these filters.")
        for r in res.itertuples():
            render_idea_card(r, student_skill_names, "main")
    disclaimer("fyp")


@st.cache_data(show_spinner=False, ttl=1800)
def _cached_paper_search(query: str, limit: int, fallback_query: str, cache_only: bool) -> dict:
    return search_papers(query, limit=limit, force_refresh=False, fallback_query=fallback_query, cache_only=cache_only)


def show_papers(query, key, limit=8, refresh=False, fallback_query="", cache_only=False):
    if refresh:
        with st.spinner("Searching live Semantic Scholar / arXiv ..."):
            out = search_papers(query, limit=limit, force_refresh=True, fallback_query=fallback_query, cache_only=False)
    else:
        out = _cached_paper_search(query, limit, fallback_query, cache_only)
    if out["message"]:
        if out["papers"]:
            st.info(out["message"])
        else:
            st.warning(out["message"])
    if not out["papers"]:
        return
    if not out["from_cache"]:
        db.cache_paper_result(conn, query, out["source"], out["papers"])
    df = rank_papers(out["papers"], query)
    for i, p in df.iterrows():
        with st.container(border=True):
            st.markdown(f"**{_esc(p.title)}**  \n<span class='small'>{_esc(p.authors)} · {_esc(p.year or 'n.d.')} · {_esc(p.venue)} · "
                        f"citations: {p.citations if pd.notna(p.citations) else 'n/a'} · source: {_esc(p.source_api)}</span>",
                        unsafe_allow_html=True)
            st.caption(f"Similarity to your topic: {p.similarity_pct}%")
            with st.expander("Abstract"):
                st.write(p.abstract)
            c1, c2, c3 = st.columns([1, 1, 2])
            p_url = _safe_http_url(p.url) if isinstance(p.url, str) else ""
            p_oa = _safe_http_url(p.open_access_url) if isinstance(p.open_access_url, str) else ""
            if p_url:
                c1.link_button("Open paper", p_url)
            if p_oa:
                c2.link_button("Open-access PDF", p_oa)
            if c3.button("Save paper", key=f"{key}_p{i}"):
                save("paper", p.doi if isinstance(p.doi, str) and p.doi else normalize_title(p.title)[:80], p.title)


def page_detail():
    page_title_3d("edit_doc", "FYP Idea Detail")
    ideas = C["fyp_ideas"]
    ids = ideas.idea_id.tolist()
    title_by_id = dict(zip(ideas.idea_id, ideas.title))
    code_by_id = dict(zip(ideas.idea_id, ideas.get("archive_code", pd.Series("", index=ideas.index))))
    sel = st.session_state.get("selected_idea", ids[0])
    idea_id = st.selectbox("Idea", ids, index=ids.index(sel) if sel in ids else 0,
                           format_func=lambda i: f"{i} ({code_by_id[i]}) - {title_by_id[i]}" if code_by_id.get(i) else f"{i} - {title_by_id[i]}")
    st.session_state.selected_idea = idea_id
    r = ideas.set_index("idea_id").loc[idea_id]
    st.header(r.title)
    st.caption(f"{idea_meta_line(r)} · duration {r.expected_duration or '2 semesters'} · last reviewed {r.last_reviewed}")
    sup_line = archived_sup_line(r)
    if sup_line:
        st.info(sup_line)
    if st.button(":material/star: Save this idea"):
        save("idea", idea_id, r.title)
    abstract = _val(r, "abstract")
    if abstract:
        st.markdown(f"**Abstract**  \n{abstract}")
    c1, c2 = st.columns(2)
    c1.markdown(f"**Problem statement**  \n{r.problem_statement}")
    c1.markdown(f"**Target users**  \n{r.target_users}")
    c1.markdown(f"**Description**  \n{r.description}")
    c2.markdown(f"**Catalog skills (used for matching)**  \n{r.technical_skills or '-'}")
    detailed_sk = _val(r, "detailed_skills")
    if detailed_sk:
        c2.markdown(f"**Detailed MCS thesis skills**  \n{detailed_sk}")
    if _val(r, "soft_skills"):
        c2.markdown(f"**Soft skills**  \n{r.soft_skills}")
    c2.markdown(f"**Tools**  \n{r.tools or '-'}")
    c2.markdown(f"**Deliverables**  \n{r.deliverables or '-'}")
    c2.markdown(f"**Evaluation metrics**  \n{r.evaluation_metrics or '-'}")
    if _val(r, "ethics_privacy"):
        st.markdown(f"**Ethics and privacy:** {r.ethics_privacy}")
    if r.hardware_cost_band and r.hardware_cost_band != "None":
        st.markdown(f"**Hardware cost band (estimate):** {r.hardware_cost_band}")
        st.caption("Low = basic microcontroller and sensors; Medium = several modules or an FPGA/SDR board. "
                   "Prices change - get current quotes before planning.")
    if r.safety_note:
        st.warning(f":material/warning: {r.safety_note}. {DISCLAIMERS['hardware']}")

    render_market_section(idea_market(r), key_prefix=f"det_{idea_id}")

    det_skills_cur = skill_names_for(st.session_state.user["anon_student_id"]) if st.session_state.user["role"] == "student" else []
    det_manual = manual_for_idea_row(r, det_skills_cur)
    render_project_manual(det_manual, key_prefix=f"det_man_{idea_id}", compact=False)

    st.subheader("Best-matched MCS professors")
    fac, fac_tf, _ = faculty_rankers("ALL", False)
    prof_out = match_faculty(fac, f"{r.title}. {r.domain}. {r.technical_skills}. {detailed_sk}", "tfidf",
                             tfidf_ranker=fac_tf, top_k=3)
    det_prof_names = [p.faculty_name for p in prof_out["results"].itertuples()]
    det_have, det_need = skill_overlap(_val(r, "technical_skills"), det_skills_cur)
    render_proposal_pack_section(
        title=_val(r, "title"),
        description=_val(r, "abstract") or _val(r, "description") or _val(r, "problem_statement"),
        manual=det_manual,
        market=idea_market(r),
        domain=_val(r, "domain"),
        professors=det_prof_names,
        required_skills=split_list(_val(r, "technical_skills")),
        have_skills=det_have,
        need_skills=det_need,
        key_prefix=f"det_{idea_id}",
    )
    strong_skills = []
    if st.session_state.user["role"] == "student":
        _sid, _ = current_student()
        _lv = db.get_skills(conn, _sid)
        strong_skills = [SKILL_NAME[k] for k, _ in sorted(_lv.items(), key=lambda x: -float(x[1])) if k in SKILL_NAME][:5]
    for p in prof_out["results"].itertuples():
        st.markdown(f"{format_prof_heading(p)} — {p.department} · similarity **{p.similarity_pct}%**  \n"
                    f"<span class='small'>Research areas: {p.research_areas}</span>", unsafe_allow_html=True)
        st.caption(f"Matched terms: {p.matched_terms or '-'}")
        past = split_list(_val(p, "supervised_fyp_titles"))
        if past:
            with st.expander(f"Past MCS FYPs supervised by {p.faculty_name} ({len(past)})"):
                for title in past:
                    st.markdown(f"- {title}")
        with st.expander(f":material/mail: Draft approach email to {p.faculty_name}"):
            draft = draft_faculty_email(p, r.title, p.matched_terms, strong_skills, program=program_for_user())
            st.text_input("Subject", value=draft["subject"], key=f"det_subj_{idea_id}_{p.faculty_id}")
            st.text_area("Editable email draft (fill all [bracketed] placeholders before sending)",
                         value=draft["body"], height=230, key=f"det_body_{idea_id}_{p.faculty_id}")
            st.caption("Review and rewrite in your own words. This email asks for a brief discussion — never assumes approval.")
    disclaimer("faculty")

    st.caption(f"Source: {r.source}")

    st.subheader("Preparation checklist")
    for item in ["Read 5 related papers and write a one-page literature summary",
                 "Confirm the dataset licence (or plan how to collect data ethically)",
                 "Rate yourself on every required technical skill on My Profile",
                 "List required hardware and check lab availability" if r.software_hardware != "Software"
                 else "Set up the software environment and run a baseline",
                 "Prepare 3 questions to discuss with a potential supervisor"]:
        st.checkbox(item, key=f"chk_{idea_id}_{item[:15]}")

    st.subheader("Datasets")
    dids = split_list(r.datasets)
    ds_notes = _val(r, "dataset_notes")
    if dids:
        d = C["datasets"][C["datasets"].dataset_id.isin(dids)]
        st.dataframe(d[["dataset_id", "name", "source", "url", "license", "limitations", "data_class"]], hide_index=True,
                     column_config={"url": st.column_config.LinkColumn("url")})
    elif ds_notes:
        st.info(f"**Archived thesis dataset / data source note:** {ds_notes}")
    else:
        st.info("No dataset is listed in the catalog for this idea yet. Search Kaggle, UCI, Papers with Code or "
                "plan your own ethical data collection.")
    st.subheader("Related papers")
    kw = split_list(r.paper_keywords.replace(",", ";"))
    q = st.selectbox("Search keyword", kw or [r.title])
    show_papers(q, key=f"detail_{idea_id}", limit=5, fallback_query=r.domain)
    disclaimer("papers")


def page_papers():
    page_title_3d("papers", "Papers and Datasets")
    t1, t2 = st.tabs(["Papers", "Dataset catalog"], key="tabs_papers")
    with t1:
        q = st.text_input("Search topic", key="paper_q", placeholder="e.g. LoRa sensor network agriculture")
        refresh = st.checkbox("Force a live search (ignore cache)")
        if q.strip():
            show_papers(q, key="papers", limit=10, refresh=refresh)
        else:
            st.info("Enter a topic. Cached topics work offline.")
    with t2:
        d = C["datasets"]
        c1, c2 = st.columns(2)
        dom = c1.multiselect("Domain", sorted(d.domain.unique()))
        cls = c2.multiselect("Data class", sorted(d.data_class.unique()))
        if dom:
            d = d[d.domain.isin(dom)]
        if cls:
            d = d[d.data_class.isin(cls)]
        st.dataframe(d.drop(columns=["last_reviewed"]), hide_index=True,
                     column_config={"url": st.column_config.LinkColumn("url")})
    disclaimer("papers")


def page_faculty():
    page_title_3d("grad_cap", "Research-Interest-Based Faculty Matching")
    program = program_for_user()
    strong_skills = []
    if st.session_state.user["role"] == "student":
        _sid, _ = current_student()
        _lv = db.get_skills(conn, _sid)
        strong_skills = [SKILL_NAME[k] for k, _ in sorted(_lv.items(), key=lambda x: -float(x[1])) if k in SKILL_NAME][:5]
    topic = st.text_input("Your FYP topic", key="fac_topic",
                          placeholder="e.g. Explainable machine learning for network intrusion detection")
    method = method_picker("fac_method")
    c_f1, c_f2 = st.columns(2)
    all_programs = c_f1.checkbox("Include faculty from all MCS departments", value=True)
    active_only = c_f2.checkbox(
        "Active on-campus MCS faculty only (hide former/overseas)",
        value=True,
        help="Uncheck to include former MCS / overseas collaborators who supervised past archived FYPs.",
    )
    if not topic.strip():
        st.info("Enter your FYP topic to see MCS faculty matched by their public research interests and past supervised FYPs.")
        disclaimer("faculty")
        return
    fac, tf, emb = faculty_rankers("ALL" if all_programs else program, with_embeddings=(method != "tfidf"), active_only=active_only)
    out = match_faculty(fac, topic, method, emb_ranker=emb, tfidf_ranker=tf, top_k=5)
    for m in out["messages"]:
        st.caption(m)
    if out["warning"]:
        st.warning(out["warning"])
    for r in out["results"].itertuples():
        with st.container(border=True):
            c1, c2 = st.columns([4, 1])
            c1.markdown(f"{format_prof_heading(r)} — {r.department}  \n{r.research_areas}  \n"
                        f"<span class='small'>Keywords: {r.keywords[:260]}{'...' if len(str(r.keywords)) > 260 else ''} · "
                        f"Data class: {r.data_class}</span>",
                        unsafe_allow_html=True)
            c2.metric("Research-interest similarity", f"{r.similarity_pct}%")
            st.caption(f"Matched terms: {r.matched_terms or '-'} · Availability: {r.availability}")
            past = split_list(_val(r, "supervised_fyp_titles"))
            if past:
                with st.expander(f"Past MCS FYPs supervised ({len(past)})"):
                    for title in past:
                        st.markdown(f"- {title}")
            with st.expander(":material/mail: Draft approach email & meeting checklist"):
                draft = draft_faculty_email(r, topic, r.matched_terms, strong_skills, program=program)
                st.text_input("Subject", value=draft["subject"], key=f"fac_subj_{r.faculty_id}")
                st.text_area("Editable first-approach email (fill every [bracketed] placeholder and rewrite in your own words)",
                             value=draft["body"], height=250, key=f"fac_body_{r.faculty_id}")
                st.markdown("**Before your meeting — preparation checklist**")
                for idx, item in enumerate(draft["checklist"]):
                    st.checkbox(item, key=f"fac_chk_{r.faculty_id}_{idx}")
            b1, b2, _ = st.columns([1.2, 1, 3])
            fac_url = _safe_http_url(r.official_profile_url)
            if fac_url:
                b1.link_button("Official profile", fac_url)
            if b2.button("Save", key=f"fac_{r.faculty_id}"):
                save("faculty", r.faculty_id, r.faculty_name)
    disclaimer("faculty")


def page_saved():
    page_title_3d("star", "Saved Items")
    u = st.session_state.user
    s = db.list_saved(conn, u["user_id"])
    if s.empty:
        st.info("Nothing saved yet. Use the Save buttons on ideas, papers and faculty.")
        return
    for t, label in (("idea", "FYP ideas"), ("paper", "Papers"), ("faculty", "Faculty")):
        sub = s[s.item_type == t]
        st.subheader(f"{label} ({len(sub)})")
        for r in sub.itertuples():
            c1, c2 = st.columns([5, 1])
            c1.write(f"{r.item_label}  ·  saved {r.saved_at}")
            if c2.button("Remove", key=f"rm_{t}_{r.item_id}"):
                db.delete_saved(conn, u["user_id"], t, r.item_id)
                st.rerun()


def page_advisor():
    page_title_3d("finder", "Advisor View")
    st.caption("Shows only authorized demo students in this prototype (private self-registered student accounts are never exposed).")
    users = db.list_demo_users(conn)
    students = users[users.role == "student"]
    sid = st.selectbox("Student", students.anon_student_id.tolist())
    prof = db.get_profile(conn, sid)
    st.write(f"Program **{prof['program']}** · Semester **{prof['semester']}** · Interests: {prof['interests']} · "
             f"Career preference: {prof['career_preference']}")
    res, courses, _ = student_audit(sid, prof["program"], st.session_state.user)
    show_audit(res, courses)
    st.subheader("Skills")
    sk = db.get_skills(conn, sid)
    if sk:
        st.dataframe(pd.DataFrame([(SKILL_NAME[k], level_name(v)) for k, v in sk.items()], columns=["Skill", "Level"]),
                     hide_index=True)
    else:
        st.caption("No skills recorded.")
    st.subheader("Saved items (discussion points)")
    uid = students[students.anon_student_id == sid].user_id.iloc[0]
    sv = db.list_saved(conn, uid)
    if sv.empty:
        st.caption("None saved.")
    else:
        st.dataframe(sv[["item_type", "item_label", "saved_at"]], hide_index=True)


def page_admin():
    page_title_3d("projects", "Admin Overview &amp; Catalog Management")
    st.caption("Admins view aggregate student metrics only (individual student records stay locked) and can verify/edit "
               "MCS faculty profiles, FYP catalogs, and batch courses with automatic validation.")
    t_over, t_fac, t_fyp, t_crs, t_health = st.tabs([
        "Overview (Aggregates)",
        "Verify & Edit Faculty",
        "Manage FYP Ideas",
        "Manage MCS Courses",
        "Catalog Health",
    ], key="tabs_admin", on_change="rerun")

    def _refresh_app_catalogs():
        load_catalogs.clear()
        idea_rankers.clear()
        faculty_rankers.clear()
        all_idea_markets.clear()
        all_idea_top_faculty.clear()

    def _admin_write_gate(tab_key: str) -> bool:
        """Protect CSV catalog edits behind IDEA_BRIDGE_ADMIN_PASSWORD (or explicit local-mode opt-in)."""
        secret_pw = _secret_opt(ADMIN_PASSWORD_ENV)
        has_pw = bool(configured_admin_password(secret_pw))
        if st.session_state.get("admin_unlocked"):
            g1, g2 = st.columns([4, 1.3])
            g1.success(":material/lock_open: Catalog editing unlocked for this session."
                       + (" (Password verified)" if has_pw else " (Local demo session)"))
            if g2.button(":material/lock: Lock editing", key=f"adm_lock_{tab_key}"):
                st.session_state.admin_unlocked = False
                st.rerun()
            return True

        if has_pw:
            st.warning(":material/lock: Catalog write controls are locked. Enter the configured admin password to edit catalogs.")
            with st.form(f"adm_unlock_form_{tab_key}"):
                pw_in = st.text_input("Admin password", type="password")
                if st.form_submit_button(":material/lock_open: Unlock catalog editing", type="primary"):
                    ok, msg = verify_admin_password(pw_in, secret_pw)
                    if ok:
                        st.session_state.admin_unlocked = True
                        st.rerun()
                    else:
                        st.error(msg)
            return False

        st.warning(":material/lock: **Admin Write Lock (Local Mode):** `IDEA_BRIDGE_ADMIN_PASSWORD` is not set yet. "
                   "Set it as an environment variable or Streamlit Secret before deploying online so public visitors "
                   "cannot modify catalogs.")
        if st.button(":material/lock_open: Enable local catalog editing for this session", key=f"adm_local_unlock_{tab_key}"):
            st.session_state.admin_unlocked = True
            st.rerun()
        return False

    if t_over.open:
        with t_over:
            # Daily System Health Check for owner monitoring
            st.subheader("Daily System Health Check")
            try:
                conn.execute("SELECT 1").fetchone()
                db_ping_ok, db_ping_msg = True, "Online"
            except Exception as e:
                db_ping_ok, db_ping_msg = False, f"Error: {e}"
            g_ok = google_oauth_configured(get_google_oauth_config(_secret_opt))
            demos_hidden = should_hide_demo_users(
                _secret_opt(HIDE_DEMO_USERS_ENV),
                is_cloud_pg=db.is_postgres(conn),
                allow_cloud_secret=_secret_opt(ALLOW_CLOUD_DEMOS_ENV),
            )
            ai_lbl = assistant_mode_label(_secret_opt(GEMINI_API_KEY_ENV))
            live_df = C.get("market_live_skills", pd.DataFrame())
            mkt_ts = str(live_df["fetched_at"].iloc[0]) if (not live_df.empty and "fetched_at" in live_df.columns) else "Not fetched"
            mkt_posts = int(pd.to_numeric(live_df["total_postings"], errors="coerce").max()) if (not live_df.empty and "total_postings" in live_df.columns) else 0
            hq_quick = catalog_quality_summary()

            hs1, hs2, hs3, hs4 = st.columns(4)
            hs1.metric("Database", "PostgreSQL" if db.is_postgres(conn) else "SQLite", db_ping_msg, delta_color="normal" if db_ping_ok else "inverse")
            hs2.metric("Google Sign-In", "Active" if g_ok else "Off", "OAuth 2.0" if g_ok else "Not configured", delta_color="off")
            hs3.metric("Demo Accounts", "Hidden" if demos_hidden else "Visible", "Admin stays active", delta_color="off")
            hs4.metric("Catalogs", "19/19 OK" if not hq_quick["problems"] else f"{len(hq_quick['problems'])} issues", f"Market {mkt_ts} ({mkt_posts} posts)", delta_color="off")
            st.caption(f":material/auto_awesome: AI Assistant Engine: **{ai_lbl}** · "
                       f":material/database: Backend: **{db.database_backend_label(conn)}** · "
                       f":material/menu_book: Offline Papers: **{hq_quick['cached_papers_total']:,}**")
            if not db_ping_ok:
                st.error(f"Database ping failed: {db_ping_msg}")
            elif hq_quick["problems"]:
                st.error("Catalog validation errors detected: " + "; ".join(hq_quick["problems"]))
            else:
                st.success(":material/check_circle: All core services (Database, Catalogs, AI Assistant, Live Market Data) are healthy.")

            st.divider()
            st.subheader("Student Activity & Aggregate Metrics")
            a = db.aggregates(conn)
            c1, c2, c3, c4, c5 = st.columns(5)
            c1.metric("Students", a["students"], f"{a['registered_students']} registered · {a['demo_students']} demo", delta_color="off")
            c2.metric("Saved items", a["saved_items"])
            c3.metric("Projects added", a["projects"])
            c4.metric("Job applications", a["job_applications"])
            c5.metric("Custom course rows", a["custom_course_entries"])
            st.caption(f"Average catalog skills per student: **{a['avg_skills']}** · "
                       f"Active database backend: **{db.database_backend_label(conn)}**")
            if not db.is_postgres(conn):
                st.info("Running on local SQLite (`pathfinder.db`). For public cloud hosting, set `DATABASE_URL` "
                        "to a free Neon/Supabase PostgreSQL connection string so student accounts persist across restarts.")
            if not a["saved_by_type"].empty:
                st.bar_chart(a["saved_by_type"].set_index("item_type"))
            st.subheader("Catalog sizes")
            st.dataframe(pd.DataFrame([(k, len(v)) for k, v in C.items()], columns=["catalog", "rows"]), hide_index=True)
            try:
                db.check_access(st.session_state.user, "EE001")
            except db.AccessDenied as e:
                st.info(f"Individual records: {e}")

    if t_fac.open:
        with t_fac:
            fac_df = C["faculty_profiles"].copy()
            can_edit_fac = _admin_write_gate("fac")
            fc1, fc2 = st.columns([1.8, 2.2])
            f_filter = fc1.selectbox(
                "Filter faculty list",
                ["All faculty", "Medium confidence (inferred †)", "Missing official URL", "Needs campus status check"],
                key="adm_fac_filter",
            )
            f_search = fc2.text_input("Search by name or department", key="adm_fac_search", placeholder="e.g. Saifullah, Shahzaib")

            view_f = fac_df
            if f_filter == "Medium confidence (inferred †)" and "data_confidence" in view_f.columns:
                view_f = view_f[view_f["data_confidence"] == "Medium"]
            elif f_filter == "Missing official URL":
                view_f = view_f[view_f["official_profile_url"].str.strip() == ""]
            elif f_filter == "Needs campus status check":
                view_f = view_f[view_f["availability"].str.contains("former|leave|sharjah|verify", case=False, na=False)]
            if f_search.strip():
                q = f_search.strip()
                view_f = view_f[
                    view_f["faculty_name"].str.contains(q, case=False, na=False)
                    | view_f["department"].str.contains(q, case=False, na=False)
                ]

            st.caption(f"Showing **{len(view_f)}** of **{len(fac_df)}** MCS faculty profiles.")
            if not can_edit_fac:
                st.dataframe(
                    view_f[["faculty_id", "faculty_name", "department", "data_confidence", "official_profile_url", "availability"]],
                    hide_index=True,
                )
            elif view_f.empty:
                st.info("No faculty profiles match this filter.")
            else:
                f_ids = view_f["faculty_id"].tolist()
                f_labels = {
                    r.faculty_id: f"{r.faculty_id} — {r.faculty_name} ({_val(r, 'department')}, {_val(r, 'data_confidence') or 'n/a'})"
                    for r in view_f.itertuples()
                }
                sel_fid = st.selectbox("Select faculty profile to verify / edit", f_ids, format_func=f_labels.get, key="adm_fac_pick")
                row_f = fac_df[fac_df["faculty_id"] == sel_fid].iloc[0]
                with st.form(f"adm_edit_fac_{sel_fid}"):
                    e1, e2, e3 = st.columns([2, 1.4, 1.1])
                    f_name = e1.text_input("Full name *", value=_val(row_f, "faculty_name"))
                    f_desig = e2.text_input("Designation", value=_val(row_f, "designation"))
                    prog_cur = _val(row_f, "program") or "All"
                    f_prog = e3.selectbox("Program", list(FACULTY_PROGRAMS),
                                          index=list(FACULTY_PROGRAMS).index(prog_cur) if prog_cur in FACULTY_PROGRAMS else 4)
                    e4, e5 = st.columns([2, 1.2])
                    f_dept = e4.text_input("Department", value=_val(row_f, "department"))
                    conf_cur = _val(row_f, "data_confidence") or "High"
                    conf_opts = list(dict.fromkeys([conf_cur, *FACULTY_CONFIDENCE_LEVELS]))
                    f_conf = e5.selectbox("Data confidence", conf_opts, index=0)
                    f_areas = st.text_area("Research areas *", value=_val(row_f, "research_areas"), height=75)
                    f_kws = st.text_area("Keywords *", value=_val(row_f, "keywords"), height=75)
                    f_url = st.text_input("Official profile URL (https://mcs.nust.edu.pk/...)", value=_val(row_f, "official_profile_url"))
                    f_avail = st.text_input("Availability / campus status note", value=_val(row_f, "availability"))
                    f_src = st.text_input("Source citation", value=_val(row_f, "source"))
                    if st.form_submit_button(":material/save: Save & Sync Faculty Profile", type="primary"):
                        try:
                            update_faculty_record(sel_fid, dict(
                                faculty_name=f_name, designation=f_desig, department=f_dept, program=f_prog,
                                research_areas=f_areas, keywords=f_kws, official_profile_url=f_url,
                                availability=f_avail, data_confidence=f_conf, source=f_src,
                            ), conn=conn)
                            _refresh_app_catalogs()
                            st.success(f"Updated {sel_fid} ({f_name}) and validated all catalogs.")
                            st.rerun()
                        except ValueError as e:
                            st.error(str(e))

            if can_edit_fac:
                with st.expander(":material/add: Add New MCS Faculty Member"):
                    with st.form("adm_add_fac_form", clear_on_submit=True):
                        a1, a2, a3 = st.columns([2, 1.4, 1.1])
                        n_name = a1.text_input("Full name *")
                        n_desig = a2.text_input("Designation", placeholder="e.g. Assistant Professor")
                        n_prog = a3.selectbox("Program", list(FACULTY_PROGRAMS), index=4)
                        n_dept = st.text_input("Department", value="Department of Electrical Engineering MCS")
                        n_areas = st.text_area("Research areas *", height=70)
                        n_kws = st.text_area("Keywords *", height=70)
                        n_url = st.text_input("Official profile URL (optional)")
                        if st.form_submit_button("Add faculty member"):
                            try:
                                new_fid = add_faculty_record(dict(
                                    faculty_name=n_name, designation=n_desig, department=n_dept, program=n_prog,
                                    research_areas=n_areas, keywords=n_kws, official_profile_url=n_url,
                                ), conn=conn)
                                _refresh_app_catalogs()
                                st.success(f"Added faculty profile {new_fid} ({n_name}).")
                                st.rerun()
                            except ValueError as e:
                                st.error(str(e))

    if t_fyp.open:
        with t_fyp:
            ideas_df = C["fyp_ideas"].copy()
            can_edit_fyp = _admin_write_gate("fyp")
            all_sk_names = sorted(C["skills"]["skill_name"].tolist())
            q_idea = st.text_input("Search FYP ideas by ID, title, or supervisor", key="adm_idea_search",
                                   placeholder="e.g. F01, antenna, phishing, MCS2025")
            view_i = ideas_df
            if q_idea.strip():
                qi = q_idea.strip()
                view_i = view_i[
                    view_i["idea_id"].str.contains(qi, case=False, na=False)
                    | view_i["title"].str.contains(qi, case=False, na=False)
                    | view_i.get("supervisor", pd.Series("", index=view_i.index)).str.contains(qi, case=False, na=False)
                ]
            st.caption(f"Showing **{len(view_i)}** of **{len(ideas_df)}** FYP ideas.")
            if not can_edit_fyp:
                cols_show = [c for c in ("idea_id", "title", "mcs_program", "domain", "origin", "supervisor") if c in view_i.columns]
                st.dataframe(view_i[cols_show].head(100), hide_index=True)
            elif not view_i.empty:
                i_ids = view_i["idea_id"].tolist()[:100]
                i_labels = {r.idea_id: f"{r.idea_id} — {r.title[:80]}" for r in view_i.head(100).itertuples()}
                sel_iid = st.selectbox("Select an FYP idea to edit", i_ids, format_func=i_labels.get, key="adm_idea_pick")
                row_i = ideas_df[ideas_df["idea_id"] == sel_iid].iloc[0]
                cur_sk = [s for s in split_list(_val(row_i, "technical_skills")) if s in all_sk_names]
                with st.form(f"adm_edit_idea_{sel_iid}"):
                    it1, it2 = st.columns([3, 1.2])
                    i_title = it1.text_input("Title *", value=_val(row_i, "title"))
                    i_dom = it2.text_input("Domain *", value=_val(row_i, "domain"))
                    ip1, ip2, ip3, ip4 = st.columns(4)
                    p_cur = _val(row_i, "program") or "All"
                    i_prog = ip1.selectbox("Catalog Program", list(IDEA_PROGRAMS),
                                           index=list(IDEA_PROGRAMS).index(p_cur) if p_cur in IDEA_PROGRAMS else 4)
                    i_mcs = ip2.text_input("MCS Dept (EE/SE/IS)", value=_val(row_i, "mcs_program"))
                    d_cur = _val(row_i, "difficulty") or "Intermediate"
                    i_diff = ip3.selectbox("Difficulty", list(DIFFICULTIES),
                                           index=list(DIFFICULTIES).index(d_cur) if d_cur in DIFFICULTIES else 1)
                    sh_cur = _val(row_i, "software_hardware") or "Software"
                    i_swhw = ip4.selectbox("Type", list(SW_HW_OPTIONS),
                                           index=list(SW_HW_OPTIONS).index(sh_cur) if sh_cur in SW_HW_OPTIONS else 0)
                    i_prob = st.text_area("Problem statement *", value=_val(row_i, "problem_statement"), height=80)
                    i_skills = st.multiselect("Catalog technical skills *", all_sk_names, default=cur_sk)
                    i_sup = st.text_input("Archived / suggested supervisor", value=_val(row_i, "supervisor"))
                    if st.form_submit_button(":material/save: Save & Sync FYP Idea", type="primary"):
                        try:
                            update_fyp_idea(sel_iid, dict(
                                title=i_title, domain=i_dom, program=i_prog, mcs_program=i_mcs,
                                difficulty=i_diff, software_hardware=i_swhw, problem_statement=i_prob,
                                technical_skills=i_skills, supervisor=i_sup,
                            ), conn=conn)
                            _refresh_app_catalogs()
                            st.success(f"Updated {sel_iid} and validated all catalogs.")
                            st.rerun()
                        except ValueError as e:
                            st.error(str(e))

            if can_edit_fyp:
                with st.expander(":material/add: Add New Curated FYP Idea"):
                    with st.form("adm_add_idea_form", clear_on_submit=True):
                        ni1, ni2 = st.columns([3, 1.3])
                        n_title = ni1.text_input("Idea title *")
                        n_dom = ni2.text_input("Domain *", placeholder="e.g. Cybersecurity, Signal Processing")
                        np1, np2, np3 = st.columns(3)
                        n_prog = np1.selectbox("Program", list(IDEA_PROGRAMS), index=0)
                        n_diff = np2.selectbox("Difficulty", list(DIFFICULTIES), index=1)
                        n_swhw = np3.selectbox("Software / Hardware", list(SW_HW_OPTIONS), index=0)
                        n_prob = st.text_area("Problem statement *", height=80)
                        n_sk = st.multiselect("Technical skills *", all_sk_names)
                        n_tools = st.text_input("Tools (optional)", placeholder="e.g. Python; PyTorch; ESP32")
                        if st.form_submit_button("Add curated FYP idea"):
                            try:
                                new_iid = add_fyp_idea(dict(
                                    title=n_title, domain=n_dom, program=n_prog, mcs_program=n_prog,
                                    difficulty=n_diff, software_hardware=n_swhw, problem_statement=n_prob,
                                    technical_skills=n_sk, tools=n_tools,
                                ), conn=conn)
                                _refresh_app_catalogs()
                                st.success(f"Added curated FYP idea {new_iid} ({n_title}).")
                                st.rerun()
                            except ValueError as e:
                                st.error(str(e))

    if t_crs.open:
        with t_crs:
            st.caption("Fine-tune batch-specific MCS courses, credits, prerequisites (cycle-checked), and skill mappings "
                       "for any intake scheme without touching CSV files.")
            can_edit_crs = _admin_write_gate("crs")
            c_prog = st.selectbox("Select MCS Program", list(PROGRAMS), format_func=PROGRAM_LABELS.get, key="adm_crs_prog")
            p_courses = filter_by_program(C["courses"], c_prog, shared=()).sort_values(["semester_offered", "course_code"])
            st.dataframe(p_courses[["course_code", "course_title", "credits", "type", "semester_offered", "source"]],
                         hide_index=True)
            if can_edit_crs:
                with st.form("adm_upsert_course_form"):
                    st.markdown(f"**Add or update a {c_prog} course (batch-specific customization)**")
                    cc1, cc2, cc3, cc4, cc5 = st.columns([1.2, 2.5, 0.8, 1.0, 0.8])
                    in_code = cc1.text_input("Course code *", placeholder="e.g. EE-445")
                    in_title = cc2.text_input("Course title *", placeholder="e.g. 5G Wireless Networks")
                    in_cr = cc3.number_input("Credits", min_value=1, max_value=6, value=3, step=1)
                    in_type = cc4.selectbox("Type", ["elective", "core"])
                    in_sem = cc5.number_input("Sem", min_value=1, max_value=8, value=7, step=1)
                    avail_codes = p_courses["course_code"].tolist()
                    in_pre = st.multiselect("Prerequisites (optional — DAG cycle-checked)", avail_codes)
                    in_sk = st.multiselect("Skills taught (optional — updates Niche Engine)",
                                           C["skills"]["skill_id"].tolist(), format_func=SKILL_NAME.get)
                    in_src = st.text_input("Batch / handbook source note", value=f"MCS {c_prog} official batch handbook")
                    if st.form_submit_button(":material/save: Save & Validate Course", type="primary"):
                        try:
                            action = upsert_course_catalog(
                                program=c_prog, course_code=in_code, course_title=in_title, credits=int(in_cr),
                                course_type=in_type, semester_offered=int(in_sem), source=in_src,
                                prerequisite_codes=in_pre, skill_ids=in_sk,
                            )
                            _refresh_app_catalogs()
                            st.success(f"Course {in_code.strip().upper()} ({c_prog}) {action} and validated.")
                            st.rerun()
                        except ValueError as e:
                            st.error(str(e))

    if t_health.open:
        with t_health:
            hq = catalog_quality_summary()
            if not hq["problems"]:
                st.success("All 19 data catalogs passed integrity validation (0 errors).")
            else:
                st.error("Catalog issues detected:\n- " + "\n- ".join(hq["problems"]))
            h1, h2, h3, h4 = st.columns(4)
            inf_delta = f"{hq['faculty_inferred']} inferred (†)" if hq["faculty_inferred"] else "All verified (0 inferred)"
            h1.metric("MCS Faculty", hq["faculty_total"], inf_delta, delta_color="off")
            h2.metric("Missing Faculty URLs", hq["faculty_missing_url"], f"{hq['faculty_verify_status']} campus-status checks", delta_color="off")
            h3.metric("FYP Ideas", hq["ideas_total"], f"{hq['ideas_archive']} archive · {hq['ideas_curated']} curated", delta_color="off")
            h4.metric("Offline Paper Cache", f"{hq['cached_paper_topics']} topics", f"{hq['cached_papers_total']} papers saved", delta_color="off")
            st.subheader("Courses loaded per MCS program")
            st.dataframe(
                pd.DataFrame([(p, PROGRAM_LABELS.get(p, p), n) for p, n in sorted(hq["courses_by_program"].items())],
                             columns=["Code", "Program", "Courses"]),
                hide_index=True,
            )


def page_about():
    page_title_3d("about", "About, Methods and Data Sources")
    st.markdown("""
| Feature | Method |
|---|---|
| Degree progress, eligibility, bottlenecks | Rules + prerequisite graph (NetworkX) |
| Academic niche detection | Weighted formula (credits × grade weight × course-skill strength) |
| Career alignment & Skill Roadmap | Transparent weighted formulas (`Priority = importance × (1 - score)`) |
| Market standard (Global & Pakistan) | Curated public reports + automated daily public job-API skill snapshot |
| FYP / faculty ranking | TF-IDF baseline vs Sentence-Transformer embeddings + supervised MCS FYP history |
| Research-domain tagging | Supervised classifier trained on labelled arXiv abstracts |
| Job Hunt (posting analysis & CV) | Custom word-boundary skill extraction + overlap + private SQLite / PostgreSQL tracker |
| Papers | Semantic Scholar / arXiv APIs + JSON cache |
| Academic-risk prediction | Future work - needs authorized, anonymized MCS data |
""")
    st.caption(f":material/database: Active database backend: **{db.database_backend_label(conn)}**")
    model, meta = get_classifier()
    if model is not None:
        st.success(f"Domain classifier: {meta.get('model')} · trained on {meta.get('n_samples')} arXiv abstracts · "
                   f"held-out macro-F1 {meta.get('test_macro_f1')} · trained {meta.get('trained_on')}")
        cm_path = ROOT / "results" / "confusion_matrix.png"
        if cm_path.exists():
            with st.expander(":material/bar_chart: Domain Classifier Confusion Matrix (Held-Out Test Set)"):
                st.image(str(cm_path), caption="TF-IDF + Logistic Regression on 8 arXiv domains (84.44% test macro-F1)")
    else:
        st.info("Domain classifier not trained yet (run scripts/fetch_arxiv_training_data.py then "
                "scripts/train_domain_classifier.py).")
    if "sentence_transformers" in sys.modules:
        st.write("Semantic model: **all-MiniLM-L6-v2** loaded")
    elif importlib.util.find_spec("sentence_transformers") is not None:
        st.write("Semantic model: **all-MiniLM-L6-v2** installed (loads on demand when Semantic/Hybrid search is selected)")
    else:
        st.write("Semantic model: **TF-IDF fast mode** active (install `requirements-semantic.txt` for Sentence-Transformer search)")

    section_hdr_3d("science", "Blind Human Recommender Evaluation (Precision@5 · NDCG@5 · Cohen's κ)")
    res_dir = ROOT / "results"
    sum_path = res_dir / "eval_summary.csv"
    ag_path = res_dir / "eval_agreement.json"
    chart_path = res_dir / "eval_comparison.png"
    if sum_path.exists():
        if ag_path.exists():
            ag = json.loads(ag_path.read_text(encoding="utf-8"))
            e1, e2, e3 = st.columns(3)
            e1.metric("Blind Pairs Judged", ag.get("n_pairs", 0), f"{ag.get('n_queries', 0)} queries", delta_color="off")
            e2.metric("Exact Agreement", f"{ag.get('exact_agreement', 0.0):.3f}")
            e3.metric("Cohen's κ (Weighted)", f"{ag.get('cohen_kappa_weighted', 0.0):.3f}",
                      ag.get("kappa_interpretation", ""), delta_color="off")
        st.dataframe(pd.read_csv(sum_path), hide_index=True, width="stretch")
        if chart_path.exists():
            st.image(str(chart_path), caption="TF-IDF vs Semantic Embeddings vs Hybrid — blind human evaluation")
    else:
        l1_p = res_dir / "labelling_sheet_labeller1.csv"
        l2_p = res_dir / "labelling_sheet_labeller2.csv"
        if l1_p.exists() and l2_p.exists():
            d1 = pd.read_csv(l1_p, dtype=str).fillna("")
            d2 = pd.read_csv(l2_p, dtype=str).fillna("")
            c1_n = int(d1["label"].str.strip().isin(["0", "1", "2"]).sum())
            c2_n = int(d2["label"].str.strip().isin(["0", "1", "2"]).sum())
            st.info(
                f"Blind human labelling in progress — **Labeller 1: {c1_n}/{len(d1)}**, "
                f"**Labeller 2: {c2_n}/{len(d2)}**. Launch **`start_labelling_studio.bat`** to score each pair "
                f"independently (0/1/2), then click **Compute Official Metrics** to populate this section with real results."
            )
        else:
            st.info("Evaluation sheets not generated yet (run `python scripts/make_labelling_sheet.py`).")

    st.subheader("Loaded catalogs")
    n_arch = int((C["fyp_ideas"].get("origin", pd.Series(dtype=str)) == "MCS archive").sum())
    n_cur = len(C["fyp_ideas"]) - n_arch
    n_fac = len(C["faculty_profiles"])
    n_med = int((C["faculty_profiles"].get("data_confidence", pd.Series(dtype=str)) == "Medium").sum())
    c1, c2, c3 = st.columns(3)
    c1.metric("FYP ideas", len(C["fyp_ideas"]), f"{n_arch} MCS archive + {n_cur} curated", delta_color="off")
    c2.metric("MCS faculty profiles", n_fac, f"{n_med} with inferred details (flagged)", delta_color="off")
    c3.metric("Catalog skills", len(C["skills"]))
    st.subheader("Data classes")
    st.dataframe(C["datasets"].groupby("data_class").size().rename("datasets").reset_index(), hide_index=True)
    for k in ("synthetic", "career", "academic", "faculty", "papers", "market", "job_hunt"):
        disclaimer(k)


def page_check_fyp():
    page_title_3d("market", "Market &amp; Idea Check")
    st.caption("Already have an FYP idea? Type your own idea OR pick any of the 360 MCS archive & curated projects — "
               "see Global & Pakistan Market Standard, top hiring companies, past MCS archive overlap, skill fit, "
               "matched MCS professors, and stronger alternatives.")
    program = program_for_user()
    skill_names = []
    strong_skills = []
    if st.session_state.user["role"] == "student":
        sid, _ = current_student()
        skill_names = skill_names_for(sid)
        _lv = db.get_skills(conn, sid)
        strong_skills = [SKILL_NAME[k] for k, _ in sorted(_lv.items(), key=lambda x: -float(x[1])) if k in SKILL_NAME][:5]

    if not skill_names:
        st.info("You have not selected any skills yet. Add them on **My Profile** to get a meaningful skill fit.")

    tab_custom, tab_catalog = st.tabs(
        ["Validate my own FYP idea", "Pick from catalog (360 ideas)"],
        key="tabs_market_check",
        on_change="rerun",
    )

    # ---------- TAB 1: Validate My Own Custom FYP Idea (Part 2 end-to-end) ----------
    if tab_custom.open:
        with tab_custom:
            st.caption("Type any brand-new FYP idea you want to build. Idea Bridge predicts its research domain, detects "
                       "technical skills (you can edit them), checks past MCS archive overlap, scores Global & Pakistan "
                       "market standard, matches MCS professors with an approach email draft, and suggests better alternatives.")
            ex_c1, ex_c2 = st.columns([3.4, 1.2])
            ex_pick = ex_c1.selectbox("Try an MCS sample idea (optional)", ["(type my own)"] + list(EXAMPLE_CUSTOM_IDEAS),
                                      key="cust_ex_pick")

            def _load_custom_example():
                chosen = st.session_state.get("cust_ex_pick")
                if chosen in EXAMPLE_CUSTOM_IDEAS:
                    st.session_state.cust_title = EXAMPLE_CUSTOM_IDEAS[chosen]["title"]
                    st.session_state.cust_desc = EXAMPLE_CUSTOM_IDEAS[chosen]["description"]
                    st.session_state.pop("cust_last_sig", None)

            ex_c2.button("Load example", key="cust_load_ex", on_click=_load_custom_example)

            cust_title = st.text_input(
                "Your FYP idea title *",
                key="cust_title",
                placeholder="e.g. Smart Solar Microgrid Fault Detection using STM32 and TinyML",
            )
            cust_desc = st.text_area(
                "Describe what you want to build (problem, hardware/software stack, deliverables)",
                height=120,
                key="cust_desc",
                placeholder="Describe your methodology, sensors/frameworks, datasets, or target users ...",
            )

            all_ideas, _, all_tf, _ = idea_rankers("ALL", False)
            fac_all, fac_tf, _ = faculty_rankers("ALL", False)
            all_skill_names = sorted(C["skills"].skill_name.tolist())

            sig = f"{cust_title.strip()}||{cust_desc.strip()}"
            detected = extract_custom_idea_skills(cust_title, cust_desc, C["skills"], all_ideas, all_tf)
            if st.session_state.get("cust_last_sig") != sig:
                st.session_state.cust_skills = [s for s in detected["combined_skills"] if s in all_skill_names]
                st.session_state.cust_last_sig = sig

            if detected["exact_skills"]:
                st.caption("Auto-detected skills from your text: **" + ", ".join(detected["exact_skills"]) + "**")
            if detected["suggested_skills"]:
                st.caption("Suggested from closest catalog FYPs (edit freely below): *" + ", ".join(detected["suggested_skills"]) + "*")

            chosen_req_skills = st.multiselect(
                "Required technical skills for your idea (adjust freely)",
                all_skill_names,
                key="cust_skills",
            )
            opt_c1, opt_c2 = st.columns([1.3, 1.0])
            cust_alt_mode = opt_c1.radio(
                "Alternative ranking priority",
                list(ALT_MODES),
                horizontal=True,
                key="cust_alt_mode",
            )
            cust_type_choice = opt_c2.selectbox(
                "Project type for Build & Coding Manual",
                list(PROJECT_TYPE_OPTIONS),
                key="cust_proj_type",
                help="Auto-detect inspects your title, description & skills — or override manually.",
            )

            if not cust_title.strip():
                st.info("Enter your FYP title above (or click **Load example**) to run the full validation check.")
            else:
                model, _ = get_classifier()
                val = validate_custom_idea(
                    title=cust_title,
                    description=cust_desc,
                    required_skills=chosen_req_skills,
                    student_skill_names=skill_names,
                    skills_df=C["skills"],
                    market_domains_df=C["market_domains"],
                    market_live_skills_df=C["market_live_skills"],
                    fyp_ideas_df=all_ideas,
                    idea_tfidf=all_tf,
                    faculty_df=fac_all,
                    faculty_tfidf=fac_tf,
                    domain_model=model,
                    alt_mode=cust_alt_mode,
                    precomputed_markets=all_idea_markets(),
                )
                st.header(val["title"])
                if val["domain_preds"]:
                    st.markdown("**Predicted research domain (trained classifier):** " +
                                " · ".join(f"{d} ({p}%)" for d, p in val["domain_preds"]))
                    st.caption("Model confidence across the 8 trained arXiv domains — not a guarantee.")

                mk_c = val["market"]
                m1, m2, m3, m4 = st.columns(4)
                m1.metric("Skill fit", f"{val['skill_fit_pct']}%",
                          f"{len(val['have'])} of {len(val['have']) + len(val['need'])} skills", delta_color="off")
                m2.metric("Market standard", f"{mk_c['combined_score']}%", mk_c["tier"], delta_color="off")
                m3.metric("Global demand", f"{mk_c['global_score']}%")
                m4.metric("Pakistan demand", f"{mk_c['pakistan_score']}%")
                st.progress(min(int(val["skill_fit_pct"]), 100))
                st.markdown(f"**You have:** {', '.join(val['have']) or '-'}  \n**To learn:** {', '.join(val['need']) or '-'}")
                st.caption("Skill fit = share of your idea's required skills that you selected on My Profile. "
                           "It is not a prediction of approval or success.")

                # Quick cross-screen links to Blueprint & Papers for this custom idea
                qa1, qa2, _ = st.columns([2.2, 2.2, 1.6])
                qa1.button(":material/architecture: Open Blueprint & Mentors for this idea", key="cust_go_bp", type="primary",
                           on_click=go, args=("FYP Blueprint & Mentors",),
                           kwargs={"bp_title": val["title"], "bp_desc": val["description"], "bp_last_sig": None})
                qa2.button(":material/menu_book: Search related research papers", key="cust_go_papers",
                           on_click=go, args=("Papers & Datasets",), kwargs={"paper_q": val["title"]})

                # Complete Build & Coding Manual for the student's typed FYP idea
                cust_domain_top = val["domain_preds"][0][0] if val["domain_preds"] else ""
                cust_manual = build_project_manual(
                    title=val["title"],
                    description=val["description"],
                    required_skills=chosen_req_skills,
                    student_skill_names=skill_names,
                    domain=cust_domain_top,
                    explicit_type=PROJECT_TYPE_OPTIONS[cust_type_choice],
                )
                render_project_manual(cust_manual, key_prefix="cust_man", compact=False)

                # Overlap / Novelty check against past MCS archive FYPs
                section_hdr_3d("archive", "Similar Past MCS FYPs (Overlap &amp; Novelty Check)")
                if val["max_archive_sim"] >= 40.0:
                    st.warning(f"Closest past MCS archive FYP has **{val['max_archive_sim']}%** lexical similarity — "
                               "review it below and clearly define your novel contribution before pitching.")
                elif val["max_archive_sim"] >= 20.0:
                    st.info(f"Moderate overlap with past MCS archive (**{val['max_archive_sim']}%** max similarity) — "
                            "compare scope and methodology below.")
                else:
                    st.success(f"Low overlap with the 5-year MCS archive (**{val['max_archive_sim']}%** max similarity) — "
                               "looks like a distinct angle.")

                if val["similar_ideas"].empty:
                    st.caption("No closely matching ideas found in the catalog.")
                else:
                    for sr in val["similar_ideas"].itertuples():
                        with st.container(border=True):
                            sc1, sc2 = st.columns([4, 1])
                            tag = f"{sr.archive_code} ({sr.year})" if sr.archive_code and sr.year else (sr.origin or sr.mcs_program)
                            sup_txt = f" · Supervisor: {sr.supervisor}" if sr.supervisor else ""
                            sc1.markdown(f"**{sr.title}**  \n<span class='small'>{sr.idea_id} · {sr.mcs_program} · {tag}"
                                         f"{sup_txt} · <i>{sr.overlap_hint}</i></span>", unsafe_allow_html=True)
                            sc2.metric("Similarity", f"{sr.similarity_pct}%")
                            st.button("Open details", key=f"cust_sim_{sr.idea_id}", on_click=go,
                                      args=("FYP Idea Detail",), kwargs={"selected_idea": sr.idea_id})

                render_market_section(mk_c, key_prefix="cust_mk")

                section_hdr_3d("grad_cap", "Best-Matched MCS Professors for Your Idea")
                if val["professors"].empty:
                    st.info("Add more technical keywords or skills above to match MCS professors.")
                else:
                    for p in val["professors"].itertuples():
                        st.markdown(f"{format_prof_heading(p)} — {p.department} · similarity **{p.similarity_pct}%**  \n"
                                    f"<span class='small'>Research areas: {p.research_areas}</span>", unsafe_allow_html=True)
                        st.caption(f"Matched terms: {p.matched_terms or '-'}")
                        past = split_list(_val(p, "supervised_fyp_titles"))
                        if past:
                            with st.expander(f"Past MCS FYPs supervised by {p.faculty_name} ({len(past)})"):
                                for t_item in past:
                                    st.markdown(f"- {t_item}")
                        with st.expander(f":material/mail: Draft approach email to {p.faculty_name}"):
                            draft = draft_faculty_email(p, val["title"], p.matched_terms, strong_skills, program=program)
                            st.text_input("Subject", value=draft["subject"], key=f"cust_subj_{p.faculty_id}")
                            st.text_area("Editable approach email (fill all [bracketed] placeholders before sending)",
                                         value=draft["body"], height=230, key=f"cust_body_{p.faculty_id}")
                            st.markdown("**Before your meeting — preparation checklist**")
                            for idx, item in enumerate(draft["checklist"]):
                                st.checkbox(item, key=f"cust_chk_{p.faculty_id}_{idx}")
                disclaimer("faculty")

                section_hdr_3d("sync", "Better-Fitting Alternatives (by your skills + market demand)")
                if not val["alternatives"]:
                    st.success("Your custom idea already matches or beats every catalog alternative on both skill fit and market standard.")
                for alt in val["alternatives"]:
                    row_a = alt["row"]
                    mk_i = alt["market"]
                    with st.container(border=True):
                        st.markdown(f"**{alt['title']}**  \n<span class='small'>{idea_meta_line(row_a)}</span>",
                                    unsafe_allow_html=True)
                        a, b, c, d = st.columns(4)
                        a.metric("Skill fit", f"{alt['skill_fit_pct']}%", f"{alt['fit_delta']:+.1f}% vs your idea")
                        b.metric("Market standard", f"{alt['market_score']}%", f"{alt['market_delta']:+.1f}% vs your idea")
                        c.metric("Pakistan demand", f"{mk_i['pakistan_score']}%")
                        d.metric("Topic similarity", f"{alt['topic_similarity_pct']}%")
                        if mk_i["pakistan_companies"]:
                            st.caption(":material/business: Top Pakistan employers: " + ", ".join(mk_i["pakistan_companies"][:5]))
                        alt_sup = archived_sup_line(row_a)
                        if alt_sup:
                            st.caption(alt_sup)
                        if not alt["professors"].empty:
                            names = ", ".join(format_prof_compact(p) for p in alt["professors"].itertuples())
                            st.caption(f":material/school: Best MCS professor match: {names}")
                        st.button("Open details", key=f"cust_alt_{alt['idea_id']}", on_click=go,
                                  args=("FYP Idea Detail",), kwargs={"selected_idea": alt["idea_id"]})
                st.caption("† Professor profile details inferred from public MCS info — verify with faculty.")
                disclaimer("market")

    # ---------- TAB 2: Pick from Catalog (360 ideas) ----------
    if tab_catalog.open:
        with tab_catalog:
            c_f1, c_f2 = st.columns(2)
            all_progs = c_f1.checkbox("Include all MCS programs (EE, SE, IS, CS)", value=True, key="check_all_progs")
            src_filter = c_f2.selectbox("Catalog filter", ["All", "MCS archive", "Curated idea"], key="check_src")
            ideas, texts, tf, _ = idea_rankers("ALL" if all_progs else program, False)
            ideas = ideas.reset_index(drop=True)
            visible_idx = [i for i in range(len(ideas))
                           if src_filter == "All" or _val(ideas.iloc[i], "origin") == src_filter]
            if not visible_idx:
                st.info("No ideas match this filter.")
                return

            def fit_of(i):
                have, need = skill_overlap(ideas.technical_skills[i], skill_names)
                total = len(have) + len(need)
                return have, need, (round(100 * len(have) / total, 1) if total else 0.0)

            def professors(i, k):
                fac, fac_tf_l, _ = faculty_rankers("ALL", False)
                det = _val(ideas.iloc[i], "detailed_skills")
                topic = f"{ideas.title[i]}. {ideas.domain[i]}. {ideas.technical_skills[i]}. {det}"
                return match_faculty(fac, topic, "tfidf", tfidf_ranker=fac_tf_l, top_k=k)["results"]

            def pick_label(i):
                code = _val(ideas.iloc[i], "archive_code")
                yr = _val(ideas.iloc[i], "year")
                tag = f"{code}, {yr}" if code and yr else (code or _val(ideas.iloc[i], "origin"))
                return f"{ideas.idea_id[i]} [{tag}] - {ideas.title[i]}" if tag else f"{ideas.idea_id[i]} - {ideas.title[i]}"

            pick = st.selectbox("Pick the FYP idea you are thinking about", visible_idx, key="check_pick",
                                format_func=pick_label)
            row_pick = ideas.iloc[pick]
            have, need, fit = fit_of(pick)
            mk_pick = idea_market(row_pick)
            st.header(ideas.title[pick])
            st.caption(idea_meta_line(row_pick))
            sup_line = archived_sup_line(row_pick)
            if sup_line:
                st.info(sup_line)
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Skill fit", f"{fit}%", f"{len(have)} of {len(have) + len(need)} skills", delta_color="off")
            c2.metric("Market standard", f"{mk_pick['combined_score']}%", mk_pick["tier"], delta_color="off")
            c3.metric("Global demand", f"{mk_pick['global_score']}%")
            c4.metric("Pakistan demand", f"{mk_pick['pakistan_score']}%")
            st.progress(min(int(fit), 100))
            st.markdown(f"**You have:** {', '.join(have) or '-'}  \n**To learn:** {', '.join(need) or '-'}")
            st.caption("Skill fit = share of this idea's required skills that you selected on My Profile. "
                       "It is not a prediction of success.")

            render_market_section(mk_pick, key_prefix=f"chk_{ideas.idea_id[pick]}")

            pick_manual = manual_for_idea_row(row_pick, skill_names)
            render_project_manual(pick_manual, key_prefix=f"chk_man_{ideas.idea_id[pick]}", compact=False)

            st.subheader("Best-matched MCS professors")
            for p in professors(pick, 3).itertuples():
                st.markdown(f"{format_prof_heading(p)} — {p.department} · similarity **{p.similarity_pct}%**  \n"
                            f"<span class='small'>{p.research_areas}</span>", unsafe_allow_html=True)
                with st.expander(f":material/mail: Draft approach email to {p.faculty_name}"):
                    draft = draft_faculty_email(p, ideas.title[pick], p.matched_terms, strong_skills, program=program)
                    st.text_input("Subject", value=draft["subject"], key=f"cat_subj_{ideas.idea_id[pick]}_{p.faculty_id}")
                    st.text_area("Editable email draft", value=draft["body"], height=220,
                                 key=f"cat_body_{ideas.idea_id[pick]}_{p.faculty_id}")
            disclaimer("faculty")

            st.subheader("Better alternatives (by your skills + market demand)")
            alt_mode = st.radio(
                "Alternative ranking priority",
                ["Balanced (Skills + Market + Topic)", "Maximize Market Demand + Skills", "Closest to My Pick + Skills"],
                horizontal=True, key="alt_mode",
            )
            sims = tf.scores(texts[pick])
            rows = []
            for i in range(len(ideas)):
                if i == pick:
                    continue
                _, _, f = fit_of(i)
                mk_i = idea_market(ideas.iloc[i])
                rows.append((i, f, mk_i["combined_score"], mk_i, round(float(sims[i]) * 100, 1)))
            max_s = max([x[4] for x in rows] + [0.1])

            def alt_rank_key(x):
                _, f, mk_sc, _, s = x
                s_norm = 100.0 * s / max_s
                if alt_mode == "Maximize Market Demand + Skills":
                    return -(0.45 * f + 0.45 * mk_sc + 0.10 * s_norm)
                if alt_mode == "Closest to My Pick + Skills":
                    return -(0.50 * f + 0.50 * s_norm)
                return -(0.40 * f + 0.30 * mk_sc + 0.30 * s_norm)

            rows.sort(key=alt_rank_key)
            better = [x for x in rows if (x[1] > fit) or (x[1] >= fit and x[2] > mk_pick["combined_score"])][:4]
            if not better:
                st.success("Your picked idea already matches or beats every alternative on both skill fit and market standard.")
            for i, f, mk_sc, mk_i, s in better:
                with st.container(border=True):
                    st.markdown(f"**{ideas.title[i]}**  \n<span class='small'>{idea_meta_line(ideas.iloc[i])}</span>",
                                unsafe_allow_html=True)
                    a, b, c, d = st.columns(4)
                    a.metric("Skill fit", f"{f}%", f"{f - fit:+.1f}% vs pick")
                    b.metric("Market standard", f"{mk_sc}%", f"{mk_sc - mk_pick['combined_score']:+.1f}% vs pick")
                    c.metric("Pakistan demand", f"{mk_i['pakistan_score']}%")
                    d.metric("Topic similarity", f"{s}%")
                    if mk_i["pakistan_companies"]:
                        st.caption(":material/business: Top Pakistan employers: " + ", ".join(mk_i["pakistan_companies"][:5]))
                    alt_sup = archived_sup_line(ideas.iloc[i])
                    if alt_sup:
                        st.caption(alt_sup)
                    top = professors(i, 2)
                    if not top.empty:
                        names = ", ".join(format_prof_compact(p) for p in top.itertuples())
                        st.caption(f":material/school: Best MCS professor match: {names}")
                    st.button("Open details", key=f"alt_{ideas.idea_id[i]}", on_click=go,
                              args=("FYP Idea Detail",), kwargs={"selected_idea": ideas.idea_id[i]})
            st.caption("† Professor profile details inferred from public MCS info — verify with faculty.")
            disclaimer("market")


def page_recommend(embedded: bool = False):
    if not embedded:
        page_title_3d("jobs", "Recommend From My Record")
    st.caption("Ideas ranked by your strongest niches (from your courses, credit hours and grades), "
               "your Profile skills, and Global + Pakistan market demand.")
    u = st.session_state.user
    if u["role"] != "student":
        st.info("This screen is for student accounts.")
        return
    sid, prof = current_student()
    program = prof["program"]
    records = db.get_effective_student_records(conn, u, sid, C["demo_students"], program=program)
    niches = compute_niches(records, C["courses"], C["course_skill_map"], C["skills"], program)
    if niches.empty or niches.courses_counted.sum() == 0:
        st.info("No completed courses are on your record yet, so there is no niche to work from. "
                "Add your completed courses & grades on **My Profile → Edit Courses & Grades**, or search all 360 FYPs.")
        st.button(":material/menu_book: Enter my courses & grades", on_click=go, args=("My Profile",))
        return
    st.subheader("Your strongest niches")
    top = niches.head(6)
    st.bar_chart(top.set_index("niche").score_pct)
    st.dataframe(top.rename(columns={"niche": "Niche", "score_pct": "Score %", "courses_counted": "Courses passed",
                                     "avg_grade_pts": "Avg grade points"})[
        ["Niche", "Score %", "Courses passed", "Avg grade points"]], hide_index=True)
    st.caption("Score = credits x grade weight x course-skill strength of the courses you passed, divided by the "
               "maximum for that niche. Grades are not proof of practical skill. In-progress courses are not counted.")

    skill_names = skill_names_for(sid)
    skill_cat = dict(zip(C["skills"].skill_name, C["skills"].category))
    niche_pct = dict(zip(niches.niche, niches.score_pct))
    ideas, _, _, _ = idea_rankers(program, False)
    fac, fac_tf, _ = faculty_rankers("ALL", False)
    rf1, rf2 = st.columns(2)
    src_filter = rf1.selectbox("Filter recommendations by source", ["All", "MCS archive", "Curated idea"], key="rec_src")
    use_market = rf2.checkbox("Include Market Demand in Overall Fit (40% record + 35% skills + 25% market)",
                              value=True, key="rec_use_mkt")
    rows = []
    for r in ideas.itertuples():
        if src_filter != "All" and _val(r, "origin") != src_filter:
            continue
        cats = [skill_cat[s] for s in split_list(r.technical_skills) if s in skill_cat]
        rec = sum(niche_pct.get(c, 0.0) for c in cats) / len(cats) if cats else 0.0
        have, need = skill_overlap(r.technical_skills, skill_names)
        total = len(have) + len(need)
        sk = 100 * len(have) / total if total else 0.0
        mk = idea_market(r)
        comb = (0.40 * rec + 0.35 * sk + 0.25 * mk["combined_score"]) if use_market else (0.50 * rec + 0.50 * sk)
        rows.append((r, round(rec, 1), round(sk, 1), mk, round(comb, 1), have, need))
    rows.sort(key=lambda x: -x[4])

    st.subheader("Recommended FYP ideas")
    top_k = st.slider("Number of ideas", 3, 15, 8, key="rec_k")
    for r, rec, sk, mk, comb, have, need in rows[:top_k]:
        with st.container(border=True):
            ptype_raw = _val(r, "software_hardware") or "Software"
            ptype_lbl = {"Hardware": "Hardware Project", "Software": "Software Project", "Both": "Combined Hardware + Software Project"}.get(ptype_raw, ptype_raw)
            c1, c2 = st.columns([4, 1])
            c1.markdown(
                f"**{r.title}**  \n"
                f"<span class='small'>{_inline_svg(ptype_raw)}{ptype_lbl} · {idea_meta_line(r)}</span>",
                unsafe_allow_html=True,
            )
            c2.metric("Overall fit", f"{comb}%")
            a, b, c = st.columns(3)
            a.metric("Record fit", f"{rec}%")
            b.metric("Skill fit", f"{sk}%")
            c.metric("Market standard", f"{mk['combined_score']}%", mk["tier"], delta_color="off")
            st.markdown(f"<span class='small'>Skills you have: {_esc(', '.join(have) or '-')} · "
                        f"Skills to learn: {_esc(', '.join(need) or '-')}</span>", unsafe_allow_html=True)
            if mk["pakistan_companies"]:
                st.markdown(f"<span class='small'>{_inline_svg('company')}Top Pakistan employers: {', '.join(mk['pakistan_companies'][:5])} "
                            f"(Global {mk['global_score']}% · Pakistan {mk['pakistan_score']}%)</span>",
                            unsafe_allow_html=True)
            sup_line = archived_sup_line(r)
            if sup_line:
                st.markdown(f"<span class='small'>{_inline_svg('archive')}{sup_line}</span>", unsafe_allow_html=True)
            names = all_idea_top_faculty().get(_val(r, "idea_id"), "")
            if names:
                st.markdown(f"<span class='small'>{_inline_svg('mentor')}Best MCS professor match: {names}</span>",
                            unsafe_allow_html=True)
            exp_rec = st.expander(f"Build & Coding Manual ({ptype_lbl})", key=f"exp_rec_{r.idea_id}", icon=":material/menu_book:", on_change="rerun")
            if exp_rec.open:
                with exp_rec:
                    render_project_manual(manual_for_idea_row(r, skill_names), key_prefix=f"rec_man_{r.idea_id}", compact=True)
            st.button("Open details", key=f"rec_open_{r.idea_id}", on_click=go,
                      args=("FYP Idea Detail",), kwargs={"selected_idea": r.idea_id})
    st.caption("† Professor profile details inferred from public MCS info — verify with faculty.")
    disclaimer("market")
    disclaimer("fyp")


def page_market():
    page_title_3d("trends", "Global &amp; Pakistan Market Trends")
    st.caption("Curated demand benchmarks across all engineering & computing niches, top employers hiring in "
               "Pakistan and globally, and optional live job-API skill snapshots.")
    md = C["market_domains"]
    tech = md[md.category != "Soft Skills"].sort_values("pakistan_demand_score", ascending=False).reset_index(drop=True)
    st.subheader("Global vs Pakistan Demand Index by Niche")
    chart_df = tech.set_index("category")[["global_demand_score", "pakistan_demand_score"]].rename(
        columns={"global_demand_score": "Global Demand", "pakistan_demand_score": "Pakistan Demand"}
    )
    st.bar_chart(chart_df)

    st.subheader("Pakistan & Global Companies Directory")
    f1, f2 = st.columns(2)
    trend_f = f1.multiselect("Filter by Pakistan trend", sorted(md.pakistan_trend.unique()))
    hub_f = f2.selectbox("Filter by Pakistan hub", ["All", "Islamabad/Rawalpindi", "Lahore", "Karachi", "Haripur"])
    view = md.copy()
    if trend_f:
        view = view[view.pakistan_trend.isin(trend_f)]
    if hub_f != "All":
        view = view[view.pakistan_hubs.str.contains(hub_f, case=False, na=False)]
    for r in view.itertuples():
        with st.container(border=True):
            c1, c2, c3 = st.columns([3, 1, 1])
            c1.markdown(f"**{r.category}**  \n<span class='small'>{r.market_notes}</span>", unsafe_allow_html=True)
            c2.metric("Global", f"{r.global_demand_score:.0f}%", r.global_trend, delta_color="off")
            c3.metric("Pakistan", f"{r.pakistan_demand_score:.0f}%", r.pakistan_trend, delta_color="off")
            st.markdown(f"**:material/business: Pakistan employers ({r.pakistan_hubs}):** {r.pakistan_companies}  \n"
                        f"**:material/public: Global benchmarks:** {r.global_companies}  \n"
                        f"<span class='small'>Target roles: {r.target_roles} · Sources: {r.sources} ({r.last_updated})</span>",
                        unsafe_allow_html=True)

    st.subheader("Live Public Job-API Skill Snapshot (Automated Daily Refresh)")
    st.caption("Auto-refresh is active: updates automatically every day via GitHub Actions (`.github/workflows/refresh_market.yml` in the cloud) "
               "and Windows Task Scheduler (`IdeaBridgeMarketRefresh` locally), plus checks on app startup whenever data is older than 24 hours.")
    live = C["market_live_skills"]
    b_col, s_col = st.columns([1.4, 3.6])
    if b_col.button(":material/sync: Refresh live data now", key="btn_refresh_mkt"):
        with st.spinner("Fetching live postings from public job APIs ..."):
            res = refresh_live_market(force=True)
        if res["ok"] and res["updated"]:
            load_catalogs.clear()
            all_idea_markets.clear()
            all_idea_top_faculty.clear()
            st.toast(res["message"])
            st.rerun()
        else:
            st.warning(res["message"])
    if live.empty:
        s_col.info("No live job-API snapshot downloaded yet. Click **Refresh live data now** (requires internet).")
    else:
        first = live.iloc[0]
        stale_note = " (refresh queued in background)" if is_snapshot_stale() else " (up to date)"
        s_col.success(f"Last refreshed **{first.fetched_at}**{stale_note} · **{int(first.total_postings)}** live postings "
                      f"analyzed from **{first.source_api}** ({first.region})")
        top_live = live[live.mention_count > 0].sort_values("mention_count", ascending=False).head(25)
        st.dataframe(top_live[["skill_name", "mention_count", "mention_pct", "source_api", "fetched_at"]],
                     hide_index=True)
    disclaimer("market")


def page_roadmap():
    page_title_3d("roadmap", "Skill Roadmap &amp; 4-Week Focus Plan")
    st.caption("Pick up to 3 target roles. Skills are ranked by Priority = sum of (importance × (1 − your level)), "
               "hiding skills you already rated Strong (0.85) or higher.")
    sid, prof = current_student()
    program = prof["program"]
    roles = filter_by_program(C["career_roles"], program)
    role_names = roles.role_name.tolist()
    default_role = [prof["career_preference"]] if prof["career_preference"] in role_names else role_names[:1]
    chosen_names = st.multiselect("Choose 1 to 3 target roles", role_names, default=default_role, max_selections=3,
                                  key="rm_roles")
    if not chosen_names:
        st.info("Select at least one target role to generate your prioritized learning roadmap.")
        return

    role_ids = roles[roles.role_name.isin(chosen_names)].role_id.tolist()
    levels = db.get_skills(conn, sid)
    res_audit, courses, _ = student_audit(sid, program, st.session_state.user)
    cmap = filter_by_program(C["course_skill_map"], program, shared=())
    ideas = filter_by_program(C["fyp_ideas"], program)

    out = build_skill_roadmap(
        role_ids=role_ids,
        role_weights=C["role_skill_weights"],
        student_levels=levels,
        skills_df=C["skills"],
        course_skill_map=cmap,
        courses=courses,
        fyp_ideas=ideas,
        completed=set(res_audit.completed),
    )
    st.latex(r"\text{Priority}(\text{skill}) = \sum_{\text{chosen roles}} \text{importance} \times (1 - \text{student score})")
    if out["message"]:
        st.success(out["message"])
        return

    section_hdr_3d("calendar", "Your 4-Week Focus Plan (Top 4 Priority Skills)")
    plan = out["four_week_plan"]
    cols = st.columns(2)
    for idx, r in enumerate(plan.itertuples()):
        with cols[idx % 2]:
            with st.container(border=True):
                st.markdown(f"**{r.week}: {r.skill_name}**  \n"
                            f"<span class='small'>{r.category} · Priority **{r.priority}** · "
                            f"Needed by {r.roles_needing} chosen role(s)</span>", unsafe_allow_html=True)
                st.write(f"Level: **{r.current_level}** → Target: **{r.next_target}**")
                st.markdown(f"**Best next course:** {r.best_course}  \n"
                            f"**Evidence to build:** {r.evidence_to_show}  \n"
                            f"<span class='small'>FYP ideas using this skill: {r.fyp_ideas}</span>",
                            unsafe_allow_html=True)

    st.subheader("Full prioritized skill backlog")
    rm = out["roadmap"]
    st.dataframe(
        rm[["skill_name", "category", "priority", "current_level", "next_target", "best_course", "evidence_to_show"]],
        hide_index=True,
    )
    disclaimer("career")


def page_job_hunt():
    page_title_3d("jobs", "Job Hunt, Posting Analyzer &amp; CV Builder")
    st.caption("Paste any job posting to check skill overlap, see gap-closing courses and FYP ideas, track "
               "your applications privately, and generate CV sections from your profile.")
    sid, prof = current_student()
    program = prof["program"]
    levels = db.get_skills(conn, sid)
    custom_df = db.list_custom_skills(conn, sid)
    custom_names = custom_df.skill_text.tolist() if not custom_df.empty else []
    res_audit, courses, _ = student_audit(sid, program, st.session_state.user)
    cmap = filter_by_program(C["course_skill_map"], program, shared=())
    ideas = filter_by_program(C["fyp_ideas"], program)
    roles = filter_by_program(C["career_roles"], program)

    t1, t2, t3, t4 = st.tabs(["Match a posting", "My applications (private)", "CV builder", "Demand in my saved postings"], key="tabs_jobhunt")

    with t1:
        ec1, ec2 = st.columns([3, 1])
        ex_choice = ec1.selectbox("Load a sample posting (optional)", ["(paste my own)"] + list(EXAMPLE_POSTINGS),
                                  key="jh_ex_choice")
        if ec2.button("Load sample", key="jh_load_ex") and ex_choice in EXAMPLE_POSTINGS:
            st.session_state.jh_posting = EXAMPLE_POSTINGS[ex_choice]
        posting = st.text_area("Paste the job posting text here (no scraping — paste directly)",
                               height=180, key="jh_posting",
                               placeholder="Paste the responsibilities and required skills from any job ad ...")
        out = analyze_posting(
            posting_text=posting,
            skills_df=C["skills"],
            student_levels=levels,
            role_weights=C["role_skill_weights"],
            career_roles=roles,
            course_skill_map=cmap,
            courses=courses,
            fyp_ideas=ideas,
            completed=set(res_audit.completed),
            custom_skill_names=custom_names,
        )
        if out["message"]:
            st.info(out["message"])
        else:
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Skill overlap", f"{out['overlap_pct']}%")
            m2.metric("Have (≥0.60)", len(out["have"]))
            m3.metric("Partial", len(out["partial"]))
            m4.metric("Missing", len(out["missing"]))
            st.progress(min(int(out["overlap_pct"]), 100))
            st.dataframe(out["table"][["skill_name", "student_level", "student_score", "status"]], hide_index=True)

            rc1, rc2 = st.columns(2)
            with rc1:
                st.markdown("**Closest career roles to this posting**")
                if out["closest_roles"].empty:
                    st.caption("No mapped career roles matched.")
                else:
                    st.dataframe(out["closest_roles"][["role_name", "posting_match_pct", "matched_role_skills"]],
                                 hide_index=True)
            with rc2:
                st.markdown("**Gap-closing courses (not yet completed)**")
                if out["gap_courses"].empty:
                    st.caption("No remaining courses mapped for missing skills.")
                else:
                    st.dataframe(out["gap_courses"][["course_code", "course_title", "covers"]], hide_index=True)

            st.markdown("**Gap-closing FYP ideas (build the missing skills)**")
            if out["gap_ideas"].empty:
                st.caption("No missing skills to close — or no matching catalog idea found.")
            else:
                fac, fac_tf, _ = faculty_rankers("ALL", False)
                for row in out["gap_ideas"].itertuples():
                    with st.container(border=True):
                        ic1, ic2 = st.columns([4, 1])
                        ic1.markdown(f"**{row.title}**  \n<span class='small'>{row.idea_id} · {row.domain} · "
                                     f"Covers {row.missing_skills_built} missing skill(s): {row.skills_covered}</span>",
                                     unsafe_allow_html=True)
                        pro = match_faculty(fac, f"{row.title}. {row.domain}. {row.skills_covered}", "tfidf",
                                            tfidf_ranker=fac_tf, top_k=1)["results"]
                        if not pro.empty:
                            ic1.caption(f":material/school: Best MCS professor match: {format_prof_compact(pro.iloc[0])}")
                        ic2.button("Open details", key=f"jh_open_{row.idea_id}", on_click=go,
                                   args=("FYP Idea Detail",), kwargs={"selected_idea": row.idea_id})

            st.markdown("**Save this posting to My Applications**")
            with st.form("jh_save_posting", clear_on_submit=True):
                sc1, sc2, sc3 = st.columns(3)
                comp = sc1.text_input("Company *")
                rtitle = sc2.text_input("Role title *")
                stat = sc3.selectbox("Status", list(db.JOB_APP_STATUSES))
                lnk = st.text_input("Job link (optional)")
                nts = st.text_input("Notes (optional)")
                if st.form_submit_button(":material/save: Save to tracker"):
                    try:
                        db.add_job_application(
                            conn, sid, comp, rtitle, status=stat, link=lnk, notes=nts,
                            posting_text=posting,
                            extracted_skills="; ".join(s for _, s in out["extracted"]),
                            overlap_pct=out["overlap_pct"],
                        )
                        st.success("Saved to your private application tracker.")
                    except ValueError as e:
                        st.error(str(e))
        disclaimer("job_hunt")

    with t2:
        st.caption(f"Private tracker for **{sid}** — other student accounts cannot see these entries.")
        with st.expander(":material/add: Add an application manually"):
            with st.form("jh_add_manual", clear_on_submit=True):
                ac1, ac2, ac3 = st.columns(3)
                m_comp = ac1.text_input("Company *")
                m_role = ac2.text_input("Role title *")
                m_stat = ac3.selectbox("Status", list(db.JOB_APP_STATUSES))
                m_link = st.text_input("Posting URL (optional)")
                m_notes = st.text_input("Notes (optional)")
                if st.form_submit_button("Add application"):
                    try:
                        db.add_job_application(conn, sid, m_comp, m_role, status=m_stat, link=m_link, notes=m_notes)
                        st.success("Application added.")
                        st.rerun()
                    except ValueError as e:
                        st.error(str(e))

        apps = db.list_job_applications(conn, sid)
        if apps.empty:
            st.info("No applications saved yet. Analyze a posting on the first tab or add one above.")
        else:
            for r in apps.itertuples():
                with st.container(border=True):
                    c1, c2, c3 = st.columns([3, 1.4, 0.8])
                    ov = f" · Overlap {r.overlap_pct}%" if pd.notna(r.overlap_pct) else ""
                    notes_html = f" · Notes: {_esc(r.notes)}" if r.notes else ""
                    c1.markdown(
                        f"**{_esc(r.company)} — {_esc(r.role_title)}**{ov}  \n"
                        f"<span class='small'>Updated {_esc(r.updated_at)} · Skills: {_esc(r.extracted_skills or '-')}"
                        f"{notes_html}</span>",
                        unsafe_allow_html=True,
                    )
                    safe_link = _safe_http_url(r.link)
                    if safe_link:
                        c1.link_button("Open posting", safe_link)
                    elif r.link:
                        c1.caption(f"Link saved (add https:// to make clickable): {r.link}")
                    new_st = c2.selectbox("Status", list(db.JOB_APP_STATUSES),
                                          index=list(db.JOB_APP_STATUSES).index(r.status) if r.status in db.JOB_APP_STATUSES else 0,
                                          key=f"app_st_{r.app_id}", label_visibility="collapsed")
                    if new_st != r.status:
                        db.update_job_application(conn, r.app_id, sid, new_st)
                        st.rerun()
                    if c3.button(":material/delete:", key=f"app_del_{r.app_id}", help="Delete application"):
                        db.delete_job_application(conn, r.app_id, sid)
                        st.rerun()

    with t3:
        st.caption("Generated directly from your My Profile skills, projects, degree progress, and saved FYP ideas.")
        projects_df = db.list_projects(conn, sid)
        saved_df = db.list_saved(conn, st.session_state.user["user_id"])
        saved_ideas = saved_df[saved_df.item_type == "idea"] if not saved_df.empty else pd.DataFrame()
        cv = generate_cv_sections(prof, levels, C["skills"], custom_df, projects_df,
                                  progress_pct=res_audit.progress_pct, saved_ideas=saved_ideas)
        st.markdown(cv["full_markdown"])
        st.download_button(":material/download: Download CV sections (.md)", data=cv["full_markdown"],
                           file_name=f"CV_{sid}.md", mime="text/markdown")
        with st.expander("Copy raw Markdown"):
            st.code(cv["full_markdown"], language="markdown")

    with t4:
        apps = db.list_job_applications(conn, sid)
        freq = posting_skill_frequency(apps, C["skills"])
        if freq.empty:
            st.info("Save at least one analyzed job posting in your tracker to see skill demand across your own postings.")
        else:
            st.caption(f"Based strictly on your own saved postings sample ({len(apps)} tracked application(s)).")
            st.bar_chart(freq.head(12).set_index("skill_name").share_pct)
            st.dataframe(freq, hide_index=True)
        disclaimer("job_hunt")


def page_fyp_finder():
    page_title_3d("finder", "FYP Finder")
    st.caption("Not sure what to build? Start with ideas matched automatically to your MCS courses, grades, and skills — "
               "or search all 360 MCS archive & curated FYPs by any topic or interest.")
    t_rec, t_search = st.tabs(
        ["Best Matches For My Record & Skills", "Search All 360 MCS FYPs by Topic"],
        key="tabs_finder",
        on_change="rerun",
    )
    if t_rec.open:
        with t_rec:
            page_recommend(embedded=True)
    if t_search.open:
        with t_search:
            page_fyp(embedded=True)


def page_blueprint():
    page_title_3d("blueprint", "FYP Blueprint &amp; Supervisor Match")
    st.caption("Have an FYP idea but not sure how to execute it? Enter your idea (or pick one from the catalog) to get "
               "required skills, gap-closing MCS courses, matched MCS professors with approach email drafts, starter "
               "datasets, offline research papers, and a step-by-step launch checklist.")
    sid, prof = current_student()
    program = prof["program"]
    levels = db.get_skills(conn, sid)
    skill_names = skill_names_for(sid)
    strong_skills = [SKILL_NAME[k] for k, _ in sorted(levels.items(), key=lambda x: -float(x[1])) if k in SKILL_NAME][:5]
    res_audit, courses_df, _ = student_audit(sid, program, st.session_state.user)
    cmap = filter_by_program(C["course_skill_map"], program, shared=())

    all_ideas, _, all_tf, _ = idea_rankers("ALL", False)
    all_skill_names = sorted(C["skills"].skill_name.tolist())
    skill_id_by_name = dict(zip(C["skills"].skill_name, C["skills"].skill_id))
    skill_cat_by_name = dict(zip(C["skills"].skill_name, C["skills"].category))

    src_mode = st.radio(
        "Choose how to enter your idea",
        [":material/edit_note: Type my own FYP idea", ":material/folder_open: Pick from 360 catalog / MCS archive ideas"],
        horizontal=True,
        key="bp_mode",
    )

    bp_title = ""
    bp_desc = ""
    bp_req_skills = []
    bp_explicit_type = ""
    picked_row = None

    if src_mode == ":material/edit_note: Type my own FYP idea":
        ex1, ex2 = st.columns([3.4, 1.2])
        ex1.selectbox("Load an MCS sample idea (optional)", ["(type my own)"] + list(EXAMPLE_CUSTOM_IDEAS), key="bp_ex_pick")

        def _load_bp_example():
            chosen = st.session_state.get("bp_ex_pick")
            if chosen in EXAMPLE_CUSTOM_IDEAS:
                st.session_state.bp_title = EXAMPLE_CUSTOM_IDEAS[chosen]["title"]
                st.session_state.bp_desc = EXAMPLE_CUSTOM_IDEAS[chosen]["description"]
                st.session_state.pop("bp_last_sig", None)

        ex2.button("Load example", key="bp_load_ex", on_click=_load_bp_example)
        bp_title = st.text_input("Your FYP idea title *", key="bp_title",
                                 placeholder="e.g. AI-Based Intrusion Detection System for Campus IoT Networks")
        bp_desc = st.text_area("Short description (what you want to build, tools, hardware/software)", height=110,
                               key="bp_desc", placeholder="Describe the problem, expected prototype, or technology stack ...")

        sig = f"{bp_title.strip()}||{bp_desc.strip()}"
        det = extract_custom_idea_skills(bp_title, bp_desc, C["skills"], all_ideas, all_tf)
        if st.session_state.get("bp_last_sig") != sig:
            st.session_state.bp_skills = [s for s in det["combined_skills"] if s in all_skill_names]
            st.session_state.bp_last_sig = sig
        bp_c1, bp_c2 = st.columns([2.2, 1.0])
        bp_req_skills = bp_c1.multiselect("Skills needed for this FYP (auto-detected — adjust freely)",
                                          all_skill_names, key="bp_skills")
        bp_type_lbl = bp_c2.selectbox("Project type for Build Manual", list(PROJECT_TYPE_OPTIONS), key="bp_proj_type")
        bp_explicit_type = PROJECT_TYPE_OPTIONS[bp_type_lbl]
    else:
        ids = all_ideas["idea_id"].tolist()
        t_map = dict(zip(all_ideas.idea_id, all_ideas.title))
        sel_id = st.selectbox("Pick an idea from the MCS archive or curated catalog", ids,
                              format_func=lambda i: f"{i} — {t_map.get(i, '')}", key="bp_cat_pick")
        picked_row = all_ideas[all_ideas.idea_id == sel_id].iloc[0]
        bp_title = _val(picked_row, "title")
        bp_desc = _val(picked_row, "abstract") or _val(picked_row, "description") or _val(picked_row, "problem_statement")
        bp_req_skills = [s for s in split_list(_val(picked_row, "technical_skills")) if s in all_skill_names]
        bp_explicit_type = _val(picked_row, "software_hardware")
        st.caption(idea_meta_line(picked_row))

    if not bp_title.strip():
        st.info("Enter your FYP title above (or click **Load example** / switch to the catalog picker) to generate "
                "your complete skills, courses, MCS supervisor, dataset, and paper blueprint.")
        return

    # -------- STEP 1: Domain & Required Skills Breakdown --------
    st.divider()
    st.subheader("Step 1 · Domain & Required Skills Breakdown")
    model, _ = get_classifier()
    preds = predict_domain(model, f"{bp_title}. {bp_desc}", top_n=3) if model is not None else []
    top_domain = preds[0][0] if preds else (_val(picked_row, "domain") if picked_row is not None else "")
    if preds:
        st.markdown("**Predicted research domain (trained classifier):** " +
                    " · ".join(f"{d} ({p}%)" for d, p in preds))

    have, need = skill_overlap("; ".join(bp_req_skills), skill_names)
    total_sk = len(have) + len(need)
    fit_pct = round(100.0 * len(have) / total_sk, 1) if total_sk else 0.0
    mk_bp = score_idea_market("; ".join(bp_req_skills), C["skills"], C["market_domains"],
                              C["market_live_skills"], domain_hint=top_domain)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Skills ready", f"{fit_pct}%", f"{len(have)} of {total_sk} skills", delta_color="off")
    m2.metric("Skills to learn", len(need))
    m3.metric("Market standard", f"{mk_bp['combined_score']}%", mk_bp["tier"], delta_color="off")
    m4.metric("Pakistan demand", f"{mk_bp['pakistan_score']}%")
    s1, s2 = st.columns(2)
    s1.success("**:material/check_circle: Skills you already have:** " + (", ".join(have) or "None yet — add skills in :material/person: Profile"))
    s2.warning("**:material/push_pin: Skills you need to build:** " + (", ".join(need) or "You already cover every listed skill!"))

    # -------- STEP 2: Project Build & Coding Manual + Gap-Closing MCS Courses --------
    st.divider()
    st.subheader("Step 2 · Project Build & Coding Manual + Gap-Closing MCS Courses")
    bp_manual = (
        manual_for_idea_row(picked_row, skill_names)
        if picked_row is not None
        else build_project_manual(
            title=bp_title,
            description=bp_desc,
            required_skills=bp_req_skills,
            student_skill_names=skill_names,
            domain=top_domain,
            explicit_type=bp_explicit_type,
        )
    )
    render_project_manual(bp_manual, key_prefix="bp_man", compact=True)

    st.markdown("#### :material/menu_book: Gap-Closing MCS Courses & Skill Milestones")
    missing_ids = [skill_id_by_name[s] for s in need if s in skill_id_by_name]
    if not need:
        st.success("Your profile already covers every required skill for this FYP — focus directly on prototype execution & literature review.")
    else:
        gc = suggest_courses(missing_ids, cmap, courses_df, completed=set(res_audit.completed), top_n=6)
        c_left, c_right = st.columns([1.2, 1.3])
        with c_left:
            st.markdown(f"**Uncompleted {program} courses teaching your missing skills**")
            if gc.empty:
                st.caption("No remaining mapped courses found in your program — use self-study + practical evidence on the right.")
            else:
                st.dataframe(gc[["course_code", "course_title", "covers"]], hide_index=True)
        with c_right:
            st.markdown("**Concrete mini-milestones to build each missing skill**")
            action_rows = []
            for sk_name in need[:8]:
                cat = skill_cat_by_name.get(sk_name, "")
                ev = EVIDENCE_BY_CATEGORY.get(cat, "Build a small working prototype and document your results on GitHub.")
                action_rows.append(dict(Skill=sk_name, Area=cat, Milestone=ev))
            st.dataframe(pd.DataFrame(action_rows), hide_index=True)

    # -------- STEP 3: Connect With Best-Matched MCS Professors --------
    st.divider()
    st.subheader("Step 3 · Connect With Best-Matched MCS Professors")
    bp_method = method_picker("bp_fac_method")
    fac_df, fac_tf, fac_emb = faculty_rankers("ALL", with_embeddings=(bp_method != "tfidf"))
    query_prof = f"{bp_title}. {top_domain}. {bp_desc}. {'; '.join(bp_req_skills)}"
    prof_res = match_faculty(fac_df, query_prof, bp_method, emb_ranker=fac_emb, tfidf_ranker=fac_tf, top_k=4)
    if prof_res["warning"]:
        st.warning(prof_res["warning"])
    for p in prof_res["results"].itertuples():
        with st.container(border=True):
            pc1, pc2 = st.columns([4, 1])
            pc1.markdown(f"{format_prof_heading(p)} — {p.department}  \n"
                         f"{p.research_areas}  \n"
                         f"<span class='small'>Matched terms: {p.matched_terms or '-'} · Availability: {p.availability}</span>",
                         unsafe_allow_html=True)
            pc2.metric("Match", f"{p.similarity_pct}%")
            past = split_list(_val(p, "supervised_fyp_titles"))
            if past:
                with st.expander(f"Past MCS FYPs supervised by {p.faculty_name} ({len(past)})"):
                    for pt in past:
                        st.markdown(f"- {pt}")
            with st.expander(f":material/mail: Draft first-approach email & meeting checklist for {p.faculty_name}"):
                draft = draft_faculty_email(p, bp_title, p.matched_terms, strong_skills, program=program)
                st.text_input("Subject", value=draft["subject"], key=f"bp_subj_{p.faculty_id}")
                st.text_area("Editable email draft (fill all [bracketed] placeholders before sending)",
                             value=draft["body"], height=230, key=f"bp_body_{p.faculty_id}")
                st.markdown("**Before your supervisor meeting — checklist**")
                for idx, item in enumerate(draft["checklist"]):
                    st.checkbox(item, key=f"bp_mchk_{p.faculty_id}_{idx}")
            pb1, pb2, _ = st.columns([1.3, 1.1, 3])
            bp_fac_url = _safe_http_url(_val(p, "official_profile_url"))
            if bp_fac_url:
                pb1.link_button("Official profile", bp_fac_url)
            if pb2.button(":material/star: Save professor", key=f"bp_save_fac_{p.faculty_id}"):
                save("faculty", p.faculty_id, p.faculty_name)
    disclaimer("faculty")

    # -------- STEP 4: Starter Datasets, Offline Research Papers & Execution Checklist --------
    st.divider()
    st.subheader("Step 4 · Starter Datasets, Research Papers & Execution Checklist")
    ds_df = C["datasets"]
    ds_hits = pd.DataFrame()
    if picked_row is not None and split_list(_val(picked_row, "datasets")):
        ds_hits = ds_df[ds_df.dataset_id.isin(split_list(_val(picked_row, "datasets")))]
    elif top_domain:
        tok = top_domain.split()[0]
        ds_hits = ds_df[ds_df.domain.str.contains(tok, case=False, na=False)].head(5)
    st.markdown("**Suggested starter datasets**")
    if ds_hits.empty:
        st.caption("Explore all 28 curated datasets on **Papers & Datasets**, or search Kaggle / UCI / Papers with Code.")
    else:
        st.dataframe(ds_hits[["dataset_id", "name", "domain", "license", "url"]], hide_index=True,
                     column_config={"url": st.column_config.LinkColumn("url")})

    st.markdown(f"**Related research papers (instant from your {_cached_paper_count():,}-paper offline cache)**")
    paper_query = (split_list(_val(picked_row, "paper_keywords").replace(",", ";"))[0]
                   if picked_row is not None and _val(picked_row, "paper_keywords") else bp_title)
    live_bp_papers = st.toggle("Fetch fresh live papers from Semantic Scholar / arXiv", value=False, key="bp_live_papers")
    show_papers(paper_query, key="bp_papers", limit=5, refresh=live_bp_papers, fallback_query=top_domain, cache_only=not live_bp_papers)

    st.markdown("**5-Step FYP Launch Checklist**")
    for idx, step_txt in enumerate([
        "Read 5 related papers above and write a 1-page problem gap summary",
        "Confirm required hardware/lab access or cloud GPU needs with your department",
        "Complete the top 2 missing skills from Step 2 with small working demos",
        "Check past MCS archive overlap on Market & Idea Check to sharpen your novel contribution",
        "Email your top 2 matched MCS professors above using the drafted message to request a 15-min meeting",
    ]):
        st.checkbox(step_txt, key=f"bp_launch_{idx}")
    disclaimer("papers")

    # -------- STEP 5: Submission-Ready FYP Proposal & Viva Defense Pack --------
    st.divider()
    bp_prof_names = [p.faculty_name for p in prof_res["results"].itertuples()]
    render_proposal_pack_section(
        title=bp_title,
        description=bp_desc,
        manual=bp_manual,
        market=mk_bp,
        domain=top_domain,
        professors=bp_prof_names,
        required_skills=bp_req_skills,
        have_skills=have,
        need_skills=need,
        key_prefix="bp_prop",
    )


def render_top_navbar(user_obj: dict):
    """Minimal classy header — Brand / Back-to-Home on left, circular Profile emblem in top-right corner."""
    role = user_obj["role"]
    cur_page = st.session_state.get("page")

    if role == "student":
        sid, prof = current_student()
        auth_meta = db.get_auth_meta(conn, user_obj["username"])
        disp = user_obj.get("display_name") or auth_meta.get("display_name") or user_obj["username"]
        initials = _user_initials(disp)

        if cur_page == "Home":
            # Clean uncluttered top bar: refined Brand + real logo on left, iconic circular Profile emblem in top-right corner
            c_left, c_right = st.columns([7.5, 1.0])
            b64_nav, mime_nav = _find_custom_logo()
            nav_emblem = (
                f"<img src='data:{mime_nav};base64,{b64_nav}' alt='Idea Bridge' "
                f"style='width:42px;height:42px;border-radius:50%;object-fit:cover;"
                f"border:1.8px solid rgba(223,185,124,0.9);box-shadow:0 6px 18px rgba(10,4,7,0.45);'/>"
                if b64_nav
                else "<span class='top-brand-dot'>IB</span>"
            )
            c_left.markdown(
                f"<div class='top-brand-lockup'>"
                f"{nav_emblem}"
                f"<span class='top-brand-name'>Idea Bridge</span>"
                f"<span class='top-brand-sub'>· MCS NUST</span>"
                f"</div>",
                unsafe_allow_html=True,
            )
            with c_right:
                st.button(
                    initials,
                    key="nav_profile_btn",
                    help=f"My Profile ({disp} · {prof['program']} Sem {prof['semester']}) — Degree, Skills, CGPA & Degree Audit",
                    on_click=go,
                    args=("My Profile",),
                )
        elif cur_page == "My Profile":
            # Inside Profile: Back to Home on left + Sign Out cleanly on right
            c_back, c_sp, c_out = st.columns([1.6, 5.4, 1.4])
            c_back.button("← Back to Home", key="nav_brand", width="stretch", on_click=go, args=("Home",))
            if c_out.button("Sign out", key="nav_logout_btn", width="stretch"):
                st.session_state.clear()
                st.rerun()
        else:
            # Inner student screens: clean Back to Home on left + circular Profile emblem on top-right
            c_back, c_sp, c_right = st.columns([1.6, 6.0, 1.0])
            c_back.button("← Back to Home", key="nav_brand", width="stretch", on_click=go, args=("Home",))
            with c_right:
                st.button(
                    initials,
                    key="nav_profile_btn",
                    help=f"My Profile ({disp} · {prof['program']} Sem {prof['semester']})",
                    on_click=go,
                    args=("My Profile",),
                )
    elif role == "advisor":
        c_brand, c1, c2, c3, c4, c_prog, c_out = st.columns([1.4, 1.2, 1.2, 1.2, 1.2, 1.3, 0.8])
        c_brand.button(":material/hub: Idea Bridge", key="nav_brand", width="stretch",
                       type="primary" if cur_page == "Advisor View" else "secondary",
                       on_click=go, args=("Advisor View",))
        c1.button(":material/explore: Advisor", key="nav_adv", width="stretch",
                  type="primary" if cur_page == "Advisor View" else "secondary",
                  on_click=go, args=("Advisor View",))
        c2.button(":material/lightbulb: FYPs", key="nav_adv_fyp", width="stretch",
                  type="primary" if cur_page == "FYP Discovery" else "secondary",
                  on_click=go, args=("FYP Discovery",))
        c3.button(":material/school: Faculty", key="nav_adv_fac", width="stretch",
                  type="primary" if cur_page == "Faculty Matching" else "secondary",
                  on_click=go, args=("Faculty Matching",))
        c4.button(":material/bar_chart: Market", key="nav_adv_mkt", width="stretch",
                  type="primary" if cur_page == "Market Trends" else "secondary",
                  on_click=go, args=("Market Trends",))
        c_prog.selectbox("Program", list(PROGRAMS), key="adv_program", label_visibility="collapsed")
        if c_out.button("Sign out", key="nav_logout_btn", width="stretch"):
            st.session_state.clear()
            st.rerun()
    else:
        c_brand, c1, c2, c3, c_info, c_out = st.columns([1.5, 1.4, 1.3, 1.2, 1.5, 0.9])
        c_brand.button(":material/hub: Idea Bridge", key="nav_brand", width="stretch",
                       type="primary" if cur_page == "Admin Overview" else "secondary",
                       on_click=go, args=("Admin Overview",))
        c1.button(":material/architecture: Admin Panel", key="nav_adm", width="stretch",
                  type="primary" if cur_page == "Admin Overview" else "secondary",
                  on_click=go, args=("Admin Overview",))
        c2.button(":material/bar_chart: Market Trends", key="nav_adm_mkt", width="stretch",
                  type="primary" if cur_page == "Market Trends" else "secondary",
                  on_click=go, args=("Market Trends",))
        c3.button(":material/info: About", key="nav_adm_abt", width="stretch",
                  type="primary" if cur_page == "About & Data" else "secondary",
                  on_click=go, args=("About & Data",))
        c_info.button(f":material/shield: {user_obj['username']}", key="nav_role_badge", width="stretch", disabled=True)
        if c_out.button("Sign out", key="nav_logout_btn", width="stretch"):
            st.session_state.clear()
            st.rerun()
    if not (role == "student" and cur_page == "Home"):
        st.markdown("<hr style='margin: 0.35rem 0 0.95rem 0; border: none; border-top: 1px solid rgba(110,22,42,0.16);'>",
                    unsafe_allow_html=True)


# ======================================================================= floating AI assistant
def _build_ai_user_context() -> dict:
    u = st.session_state.get("user")
    if not u:
        return dict(logged_in=False, current_page="Landing / Sign-In")
    ctx = dict(
        logged_in=True,
        role=u.get("role", "student"),
        current_page=st.session_state.get("page", "Home"),
    )
    if u.get("role") == "student":
        try:
            sid, prof = current_student()
            prog = prof["program"]
            records = db.get_effective_student_records(conn, u, sid, C["demo_students"], program=prog)
            res, _, _ = student_audit(sid, prog, u)
            gpa_info = compute_estimated_gpa(records, C["courses"], prog)
            skills_n = len(db.get_skills(conn, sid)) + len(db.list_custom_skills(conn, sid))
            ctx.update(
                program=prog,
                semester=int(prof.get("semester") or 5),
                progress_pct=res.progress_pct,
                gpa=gpa_info.get("gpa"),
                skills_count=skills_n,
            )
        except Exception:
            pass
    return ctx


@st.dialog("Idea Bridge AI Assistant", width="large")
def _open_ai_assistant_dialog():
    gem_key = _secret_opt(GEMINI_API_KEY_ENV)
    ctx = _build_ai_user_context()
    is_logged_in = bool(ctx.get("logged_in"))
    if "ai_chat_history" not in st.session_state:
        st.session_state.ai_chat_history = []

    h1, h2 = st.columns([4.2, 1.0], vertical_alignment="center")
    h1.caption(":material/auto_awesome: **Idea Bridge AI** · Ask anything about Idea Bridge, FYPs, MCS courses, supervisors, or any issue on the site.")
    if h2.button(":material/refresh: New chat", key="ai_clear_btn", width="stretch"):
        st.session_state.ai_chat_history = []
        st.session_state.pop("ai_quick_pills", None)

    # Reserve chat transcript container above the input so new replies render in one single pass (zero flicker)
    chat_box = st.container(height=360, border=True)

    # Quick-start suggestion chips (shown while chat is empty, cleared immediately on pick or typed message)
    sugg_slot = st.empty()
    picked_q = None
    if not st.session_state.ai_chat_history:
        sugg_list = SUGGESTIONS_LOGGED_IN if is_logged_in else SUGGESTIONS_LOGGED_OUT
        picked_q = sugg_slot.pills(
            "Quick questions",
            sugg_list,
            selection_mode="single",
            key="ai_quick_pills",
            label_visibility="collapsed",
        )

    typed_q = st.chat_input(
        "Ask about Idea Bridge, FYPs, courses (e.g. EE-351), supervisors, or website help...",
        key="ai_dialog_input",
    )
    prompt = typed_q or picked_q
    if prompt:
        sugg_slot.empty()
        history_before = list(st.session_state.ai_chat_history)
        st.session_state.ai_chat_history.append({"role": "user", "content": prompt})
        ans = answer_question(
            prompt,
            C,
            user_ctx=ctx,
            history=history_before,
            api_key=gem_key,
        )
        st.session_state.ai_chat_history.append(
            {"role": "assistant", "content": ans["reply"], "actions": ans["actions"]}
        )
        if len(st.session_state.ai_chat_history) > 24:
            st.session_state.ai_chat_history = st.session_state.ai_chat_history[-24:]

    with chat_box:
        if not st.session_state.ai_chat_history:
            with st.chat_message("assistant", avatar=":material/auto_awesome:"):
                st.markdown(
                    "Hi! I'm your **Idea Bridge AI Assistant** for MCS, NUST. "
                    "Ask me how to use any feature, report or troubleshoot a problem, look up any MCS course code "
                    "(like `EE-351` or `SE-210`), find active MCS supervisors, or get FYP ideas!"
                )
        for idx, msg in enumerate(st.session_state.ai_chat_history):
            av = ":material/auto_awesome:" if msg["role"] == "assistant" else ":material/person:"
            with st.chat_message(msg["role"], avatar=av):
                st.markdown(msg["content"])
                acts = msg.get("actions") or []
                if acts and is_logged_in:
                    cols = st.columns(len(acts))
                    for a_i, (lbl, pg) in enumerate(acts):
                        if cols[a_i].button(
                            f"{lbl} →",
                            key=f"ai_act_{idx}_{a_i}_{pg}",
                            width="stretch",
                        ):
                            st.session_state.page = pg
                            st.rerun()


def render_ai_assistant_launcher():
    """Render the persistent floating bottom-right AI Assistant button on student & landing screens."""
    if st.button("AI Assistant", icon=":material/auto_awesome:", key="ai_assistant_fab", help="Ask the Idea Bridge AI Assistant for help with anything on the website"):
        _open_ai_assistant_dialog()


# ======================================================================= navigation
PAGES = {
    "student": {
        "Home": page_home,
        "FYP Finder": page_fyp_finder,
        "Check My FYP": page_check_fyp,
        "FYP Blueprint & Mentors": page_blueprint,
        "My Profile": page_profile,
        "Degree Audit": page_audit,
        "Recommend From My Record": page_recommend,
        "FYP Discovery": page_fyp,
        "FYP Idea Detail": page_detail,
        "Market Trends": page_market,
        "Career Alignment": page_career,
        "Skill Roadmap": page_roadmap,
        "Job Hunt": page_job_hunt,
        "Papers & Datasets": page_papers,
        "Faculty Matching": page_faculty,
        "Saved Items": page_saved,
        "About & Data": page_about,
    },
    "advisor": {"Advisor View": page_advisor, "FYP Discovery": page_fyp, "FYP Idea Detail": page_detail,
                "Market Trends": page_market, "Papers & Datasets": page_papers,
                "Faculty Matching": page_faculty, "Saved Items": page_saved, "About & Data": page_about},
    "admin": {"Admin Overview": page_admin, "Market Trends": page_market, "About & Data": page_about},
}

if "user" not in st.session_state:
    page_login()
    render_ai_assistant_launcher()
    st.stop()

user = st.session_state.user
pages = PAGES[user["role"]]
if st.session_state.get("page") not in pages:
    st.session_state.page = next(iter(pages))

inject_theme(hero_bg=(user["role"] == "student" and st.session_state.page == "Home"))
render_top_navbar(user)
pages[st.session_state.page]()
if user["role"] == "student":
    render_ai_assistant_launcher()
