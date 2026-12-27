"""Idea Bridge AI Assistant — Hybrid App-Help & Live MCS Catalog Assistant.

Works 100% out-of-the-box with ZERO external API keys (using grounded app help knowledge +
live lookup across MCS courses, prerequisites, 360 FYP ideas, 53 active MCS supervisors,
and Global & Pakistan market demand data), and seamlessly upgrades to conversational
Google Gemini AI whenever GEMINI_API_KEY is configured in Streamlit Secrets or env vars.
"""
import os
import re
from typing import Optional

import pandas as pd
import requests

from src.data_loader import split_list
from src.faculty_matching import filter_active_faculty, match_faculty
from src.market_engine import score_idea_market

GEMINI_API_KEY_ENV = "GEMINI_API_KEY"
GEMINI_MODELS = ("gemini-2.5-flash", "gemini-2.0-flash")
GEMINI_TIMEOUT = 14

COURSE_CODE_RE = re.compile(
    r"\b(EE|SE|IS|CS|HU|MATH|PHY|EC|ME|MGT|ISL|PAK|CH|NS|AI|DS)[-\s]?(\d{3})\b",
    re.I,
)

# Grounded app-wide help & troubleshooting knowledge base
HELP_KB = [
    {
        "id": "getting_started",
        "title": "Getting Started with Idea Bridge",
        "keywords": {
            "start", "begin", "new", "guide", "tutorial", "how", "use", "work", "overview",
            "what", "features", "website", "webapp", "app", "mcs", "nust", "help", "confused",
        },
        "actions": [("Open My Profile", "My Profile"), ("Open FYP Finder", "FYP Finder")],
        "answer": (
            "Welcome to **Idea Bridge (MCS, NUST)**! Here is the fastest 3-step way to get value right away:\n\n"
            "1. **Set up your Profile** — Click your circular initials icon in the **top-right corner** to choose your "
            "degree (**EE**, **SE**, or **IS**), semester, rate your skills, and mark passed courses/grades.\n"
            "2. **Choose your FYP path on Home:**\n"
            "   - **FYP Finder** — Don't have an idea yet? Match 360 MCS archive & curated FYPs to your record or interests.\n"
            "   - **Market & Idea Check** — Already have an idea? Test its **Global & Pakistan market demand**, check "
            "5-year MCS archive novelty, and open its **Hardware/Software Build Manual**.\n"
            "   - **FYP Blueprint & Mentors** — Get required skills, gap-closing MCS courses, **53 active MCS supervisors** "
            "with editable approach emails, offline research papers, and a downloadable **16-Week Proposal & Viva Pack**."
        ),
    },
    {
        "id": "profile_and_cgpa",
        "title": "Setting Degree, Skills, Courses & Fixing Empty CGPA / 0% Progress",
        "keywords": {
            "cgpa", "gpa", "grade", "grades", "course", "courses", "transcript", "empty", "zero",
            "0.0", "credit", "credits", "profile", "semester", "degree", "switch", "change", "program",
            "progress", "add", "edit", "skill", "skills",
        },
        "actions": [("Open My Profile", "My Profile"), ("Open Degree Audit", "Degree Audit")],
        "answer": (
            "If your **Estimated CGPA shows `—`** or **Degree Progress shows `0.0%`**, it just means you haven't entered "
            "your passed courses yet (new Google/Email accounts start clean for privacy).\n\n"
            "**How to fill it in (takes 1 minute):**\n"
            "1. Click your **circular initials emblem** in the top-right corner to open **My Profile**.\n"
            "2. On **Degree & Semester**, pick your MCS program (**EE**, **SE**, or **IS**) and semester, then click **Save**.\n"
            "3. Open the **Edit Courses & Grades** tab → set each passed course's status to `passed` with your grade (`A`, `B+`, etc.) → click **Save my courses & grades**.\n"
            "4. Open **My Skills** to rate your technical skills (or type any extra skill!).\n\n"
            "Your **Estimated CGPA**, **Degree Audit**, and **FYP Finder** update immediately!"
        ),
    },
    {
        "id": "degree_audit",
        "title": "Degree Audit, Eligible Courses, Blocked Courses & Prerequisite Graph",
        "keywords": {
            "audit", "prerequisite", "prerequisites", "prereq", "blocked", "eligible", "bottleneck",
            "dag", "graph", "136", "graduation", "remaining", "elective", "core",
        },
        "actions": [("Open Degree Audit", "Degree Audit"), ("Open My Profile", "My Profile")],
        "answer": (
            "**Degree Audit** checks your passed courses against the official 136-credit MCS curriculum (**EE**, **SE**, or **IS**):\n\n"
            "- **Eligible Next:** Courses whose prerequisites you have already passed.\n"
            "- **Blocked:** Courses waiting on an uncompleted prerequisite (it shows exactly which prerequisite is missing).\n"
            "- **Bottlenecks:** High-impact courses that unlock the most downstream electives/FYP prerequisites.\n"
            "- **Prerequisite Graph (DAG):** Visual dependency map of your degree.\n\n"
            "*Tip:* If a course shows as blocked even though you passed its prerequisite, open **My Profile → Edit Courses & Grades** "
            "and confirm the prerequisite's status is set to `passed`."
        ),
    },
    {
        "id": "fyp_finder",
        "title": "FYP Finder — Finding the Best Project Idea",
        "keywords": {
            "finder", "find", "choose", "pick", "select", "recommend", "recommendation", "niche",
            "niches", "don't know", "dont know", "no idea", "archive", "360", "tfidf", "semantic",
        },
        "actions": [("Open FYP Finder", "FYP Finder")],
        "answer": (
            "**FYP Finder** helps students who haven't finalized an FYP topic yet. It has two tabs:\n\n"
            "1. **Best Matches For My Record & Skills** — Automatically detects your strongest academic niches from your "
            "passed MCS courses & grades and ranks FYP ideas that fit your strengths + market demand.\n"
            "2. **Search All 360 MCS FYPs by Topic** — Type any topic (e.g. *FPGA drone detection*, *Urdu NLP*, *IoT intrusion detection*), "
            "filter by `Hardware` / `Software` / `Both`, difficulty, or MCS department, and optionally boost high-demand market ideas.\n\n"
            "Click **Build Manual** inside any card or **Open full details** to inspect components, coding steps, professors, and papers."
        ),
    },
    {
        "id": "market_check",
        "title": "Market & Idea Check — Validating Your FYP Idea",
        "keywords": {
            "market", "validate", "check", "success", "rate", "novelty", "overlap", "duplicate",
            "similar", "alternative", "alternatives", "demand", "pakistan", "global", "employers",
            "companies", "own idea", "my idea",
        },
        "actions": [("Open Market & Idea Check", "Check My FYP"), ("Open Market Trends", "Market Trends")],
        "answer": (
            "**Market & Idea Check** evaluates any FYP idea you already have in mind:\n\n"
            "1. Type your title & short description (or pick from the 360 catalog) — Idea Bridge auto-detects required technical skills.\n"
            "2. See **Global Demand**, **Pakistan Demand**, and top **Pakistan & Global employers** hiring for those skills.\n"
            "3. Check **5-Year MCS Archive Overlap** so you know if a similar FYP was already built at MCS and how to differentiate yours.\n"
            "4. Inspect the tailored **Build & Coding Manual**, matched **active MCS professors**, and **Better-Fitting Alternatives**."
        ),
    },
    {
        "id": "build_manual",
        "title": "Hardware, Software & Combined Build & Coding Manuals",
        "keywords": {
            "manual", "hardware", "software", "combined", "both", "coding", "code", "language",
            "languages", "components", "equipment", "folder", "structure", "build", "how to make",
            "steps", "safety", "lab",
        },
        "actions": [("Open Market & Idea Check", "Check My FYP"), ("Open FYP Blueprint & Mentors", "FYP Blueprint & Mentors")],
        "answer": (
            "Every FYP in **FYP Finder**, **Market & Idea Check**, **FYP Idea Detail**, and **FYP Blueprint** generates a tailored **Project Build & Coding Manual**:\n\n"
            "- **Hardware Projects:** Exact components & MCS lab instruments, what each does, how to use it, step-by-step assembly, and lab safety checklist.\n"
            "- **Software Projects:** Recommended programming languages, tech stack by layer, copy-ready folder structure, and coding/testing workflow.\n"
            "- **Combined Hardware + Software:** Both manuals PLUS a dedicated **Hardware ↔ Software Integration Guide** (UART/MQTT/REST/telemetry bridge).\n\n"
            "You can override `Auto-detect` to `Hardware`, `Software`, or `Both` anytime and download the full guide as a `.md` file!"
        ),
    },
    {
        "id": "blueprint_and_proposal",
        "title": "FYP Blueprint, Proposal Pack & Viva Defense Q&A",
        "keywords": {
            "blueprint", "proposal", "viva", "defense", "timeline", "16-week", "16 week", "plan",
            "download", "pack", "roadmap", "execute", "execution", "checklist", "milestone",
        },
        "actions": [("Open FYP Blueprint & Mentors", "FYP Blueprint & Mentors")],
        "answer": (
            "**FYP Blueprint & Mentors** takes your chosen idea from concept to submission-ready plan in 5 steps:\n\n"
            "- **Step 1:** Predicted research domain + skills you have vs skills to learn.\n"
            "- **Step 2:** Complete **Build & Coding Manual** + uncompleted MCS courses that close your skill gaps.\n"
            "- **Step 3:** Top matched **active MCS professors** + editable first-approach email drafts.\n"
            "- **Step 4:** Starter datasets, instant research papers from the **3,191-paper offline cache**, and 5-step Launch Checklist.\n"
            "- **Step 5:** Free downloadable **FYP Proposal & Viva Defense Pack** (16-week milestone table, 5 Viva Q&A frameworks, and full Markdown proposal)."
        ),
    },
    {
        "id": "faculty_supervisors",
        "title": "Matching Active MCS Supervisors & Drafting Approach Emails",
        "keywords": {
            "supervisor", "supervisors", "professor", "professors", "faculty", "mentor", "mentors",
            "teacher", "email", "draft", "approach", "meeting", "contact", "former", "overseas",
        },
        "actions": [("Open Faculty Matching", "Faculty Matching"), ("Open FYP Blueprint & Mentors", "FYP Blueprint & Mentors")],
        "answer": (
            "**Faculty Matching** ranks verified **MCS professors** by similarity between your FYP topic and their public research areas, publications, and past supervised MCS FYPs:\n\n"
            "- By default, **Active on-campus MCS faculty only** is enabled (**53 active MCS professors**), automatically hiding former/overseas faculty.\n"
            "- Expand **Past MCS FYPs supervised** to see their real track record.\n"
            "- Expand **Draft approach email & meeting checklist** to get a polite, editable email template (fill the `[bracketed]` fields before sending!).\n"
            "- Click **Official profile** to verify their `mcs.nust.edu.pk` faculty page.\n\n"
            "*Note:* Similarity scores help you shortlist faculty — final supervision is always confirmed directly with the professor and department."
        ),
    },
    {
        "id": "career_and_roadmap",
        "title": "Career Alignment & 4-Week Skill Roadmap",
        "keywords": {
            "career", "role", "roles", "alignment", "roadmap", "4-week", "4 week", "missing",
            "portfolio", "learn", "study", "plan", "salary", "salaries",
        },
        "actions": [("Open Career Alignment", "Career Alignment"), ("Open Skill Roadmap", "Skill Roadmap")],
        "answer": (
            "- **Career Alignment** computes a transparent weighted alignment score against 20 EE/SE/IS engineering roles, highlights missing skills, recommends gap-closing MCS courses, and shows Global & Pakistan hiring employers.\n"
            "- **Skill Roadmap** turns your highest-priority missing skills (`importance × (1 - your_level)`) into a concrete **4-Week Focus Plan** with portfolio milestones and linked FYP ideas.\n\n"
            "*Note:* Idea Bridge never fabricates salaries — official salary bands are only shown if an authorized dataset is loaded."
        ),
    },
    {
        "id": "job_hunt_and_cv",
        "title": "Job Hunt, Application Tracker & CV Builder",
        "keywords": {
            "job", "jobs", "internship", "internships", "posting", "cv", "resume", "tracker",
            "application", "applications", "apply", "interview",
        },
        "actions": [("Open Job Hunt & CV Builder", "Job Hunt")],
        "answer": (
            "**Job Hunt & CV Builder** gives you 4 private tools (saved permanently to your account):\n\n"
            "1. **Analyze a Job Posting** — Paste any internship/job description to extract required skills, see your overlap %, and find gap-closing courses & FYPs.\n"
            "2. **My Applications** — Private tracker (`Saved`, `Applied`, `Interview`, `Offer`, `Rejected`).\n"
            "3. **CV Builder** — Auto-generates clean Markdown CV sections from your Profile skills, projects, degree progress, and saved FYPs.\n"
            "4. **Demand From My Postings** — Charts which skills appear most across the postings you've saved."
        ),
    },
    {
        "id": "papers_and_datasets",
        "title": "Research Papers (Offline Cache + Live Search) & Curated Datasets",
        "keywords": {
            "paper", "papers", "research", "literature", "arxiv", "semantic scholar", "dataset",
            "datasets", "kaggle", "pdf", "offline", "cache", "citation",
        },
        "actions": [("Open Papers & Datasets", "Papers & Datasets")],
        "answer": (
            "**Papers & Datasets** combines instant offline search with optional live lookup:\n\n"
            "- **Papers tab:** Searches our **3,191-paper offline cache** across 363 FYP topics immediately, or tick **Force a live search** to query **Semantic Scholar / arXiv** for fresh papers.\n"
            "- **Dataset catalog tab:** Browse **28 curated public datasets** filtered by domain and data license, with direct links."
        ),
    },
    {
        "id": "saved_items",
        "title": "Saving & Viewing Bookmarked Ideas, Papers & Professors",
        "keywords": {"save", "saved", "bookmark", "bookmarks", "favorites", "star", "remove"},
        "actions": [("Open Saved Items", "Saved Items")],
        "answer": (
            "Click **Save** on any FYP idea, research paper, or MCS professor to bookmark it permanently to your account. "
            "View or remove all your bookmarks anytime under **My Profile → Projects & Saved** or **Saved Items**."
        ),
    },
    {
        "id": "login_and_google",
        "title": "Google Sign-In, Email Registration & Login Help",
        "keywords": {
            "login", "log in", "sign in", "signin", "signup", "sign up", "register", "google",
            "gmail", "account", "popup", "blocked", "link", "cannot login", "cant login",
        },
        "actions": [],
        "answer": (
            "**Signing in to Idea Bridge:**\n"
            "- **Continue with Google (Recommended):** Click **Continue with Google** → pick your Gmail/Google account in the new tab → Google signs you straight in and links automatically if you previously registered with that same email.\n"
            "- **Register with Email:** Open the **Register with Email** tab, enter your name, email, MCS degree (`EE`/`SE`/`IS`), semester, and a password (min 6 characters).\n\n"
            "**If clicking 'Continue with Google' doesn't open:** Check your browser's address bar for a **popup blocked** icon and allow popups for `idea-bridge-mcs.streamlit.app`, then click again!"
        ),
    },
    {
        "id": "password_and_recovery",
        "title": "Forgot Password, Recovery Codes & Changing Your Password",
        "keywords": {
            "password", "forgot", "reset", "recovery", "code", "locked", "change password",
        },
        "actions": [("Open My Profile", "My Profile")],
        "answer": (
            "**Forgot your password?**\n"
            "- On the **Sign In with Email** tab, open **Forgot password? Reset with your 1-time Recovery Code**, enter your email + the `MCS-XXXX-XXXX` code issued when you registered, and set a new password.\n"
            "- **If you signed up with Gmail**, you can also just click **Continue with Google** anytime — no password needed!\n\n"
            "**Change password while signed in:** Open **My Profile** (top-right initials icon) → **Degree & Semester** → scroll to **Account Security & Password**."
        ),
    },
    {
        "id": "troubleshooting",
        "title": "Troubleshooting Slow Loading, Mobile View & Website Problems",
        "keywords": {
            "bug", "error", "problem", "issue", "broken", "slow", "lag", "lagging", "sleep",
            "sleeping", "mobile", "phone", "stuck", "blank", "crash", "not working", "doesnt work",
            "doesn't work", "fix", "troubleshoot", "wrong", "refresh", "reload",
        },
        "actions": [("Open About & Data", "About & Data")],
        "answer": (
            "**Quick fixes for common website issues:**\n\n"
            "1. **Page takes ~15 seconds on first visit:** Cloud hosting puts idle apps to sleep after inactivity — once awake, all pages run fast (<1s).\n"
            "2. **Google Sign-In tab didn't open:** Allow popups for `idea-bridge-mcs.streamlit.app` or try refreshing once.\n"
            "3. **Can't see all tabs on a mobile phone:** Swipe horizontally left/right across the tab strip — it scrolls smoothly by touch.\n"
            "4. **Wrong degree courses showing:** Open **My Profile** (top-right circle) → change **Degree Program** (`EE` / `SE` / `IS`) → click **Save**.\n"
            "5. **Changes not appearing / page looks stuck:** Press **Refresh** (Ctrl+R / pull-to-refresh on phone). Your saved data stays safe in the cloud PostgreSQL database.\n\n"
            "If you describe the exact screen or message you're seeing, I can walk you through fixing it!"
        ),
    },
    {
        "id": "privacy_and_accuracy",
        "title": "Privacy, Security & How Scores Are Calculated",
        "keywords": {
            "privacy", "private", "safe", "security", "data", "who can see", "other students",
            "admin", "accurate", "real", "official", "free", "cost", "paid",
        },
        "actions": [("Open About & Data", "About & Data")],
        "answer": (
            "- **Private by design:** Your academic analytics use an anonymous ID (`STU###`), passwords are salted PBKDF2-HMAC-SHA256 hashed, and **no other student or admin** can view your individual grades, skills, or job applications.\n"
            "- **Persistent cloud storage:** Everything you save is stored in an encrypted PostgreSQL cloud database.\n"
            "- **Transparent guidance:** FYP similarity, niche scores, and market indices use real MCS catalogs, live job-API snapshots, and documented formulas (see **About & Data**). They are for guidance and never replace official NUST MCS advising or supervisor approval."
        ),
    },
]

SUGGESTIONS_LOGGED_IN = [
    "How do I pick an FYP?",
    "Why is my CGPA showing —?",
    "Find MCS supervisors for AI / Cyber / 5G",
    "How do I get a Build Manual & Proposal?",
    "Top skills in demand in Pakistan",
    "Website troubleshooting & help",
]

SUGGESTIONS_LOGGED_OUT = [
    "How do I sign in with Google?",
    "What can Idea Bridge do for MCS students?",
    "I forgot my password",
    "Is my data private and safe?",
]


def configured_gemini_key(secret_override: str = "") -> str:
    return (secret_override or os.environ.get(GEMINI_API_KEY_ENV, "")).strip()


def gemini_configured(secret_override: str = "") -> bool:
    return bool(configured_gemini_key(secret_override))


def assistant_mode_label(secret_override: str = "") -> str:
    return (
        "Gemini AI + Live MCS Brain"
        if gemini_configured(secret_override)
        else "Idea Bridge Built-in Smart AI"
    )


def _tokens(text: str) -> set:
    return set(re.findall(r"[a-z0-9+#.-]{2,}", (text or "").lower()))


def _lookup_courses(question: str, catalogs: dict, program: str = "") -> tuple:
    """Look up any explicitly mentioned MCS course code(s) with prerequisites and unlocked courses."""
    courses = catalogs.get("courses")
    prereqs = catalogs.get("prerequisites")
    if courses is None or courses.empty:
        return "", []
    matches = COURSE_CODE_RE.findall(question or "")
    if not matches:
        return "", []

    codes = []
    for dept, num in matches:
        norm = f"{dept.upper()}-{num}"
        if norm not in codes:
            codes.append(norm)

    lines = []
    for code in codes[:3]:
        sub = courses[courses["course_code"].str.upper() == code]
        if program and not sub[sub["program"] == program].empty:
            sub = sub[sub["program"] == program]
        if sub.empty:
            continue
        for r in sub.head(2).itertuples():
            req_list = []
            unlocks = []
            if prereqs is not None and not prereqs.empty:
                p_prog = prereqs[prereqs["program"] == r.program]
                req_list = p_prog[p_prog["course_code"].str.upper() == code]["prerequisite_code"].tolist()
                unlocks = p_prog[p_prog["prerequisite_code"].str.upper() == code]["course_code"].tolist()
            lines.append(
                f"- **{r.course_code} — {r.course_title}** ({r.program}, Sem {int(r.semester_offered)}, "
                f"{int(r.credits) if float(r.credits).is_integer() else r.credits} cr, {r.type})  \n"
                f"  Prerequisites: **{', '.join(req_list) or 'None'}** · Unlocks: **{', '.join(unlocks[:6]) or 'None'}**"
            )
    if not lines:
        return "", []
    return "**MCS Course & Prerequisite Lookup:**\n" + "\n".join(lines), [("Open Degree Audit", "Degree Audit")]


def _lookup_faculty(question: str, catalogs: dict) -> tuple:
    """Look up active MCS professors by name or research topic when asked."""
    fac = catalogs.get("faculty_profiles")
    if fac is None or fac.empty:
        return "", []
    q_low = (question or "").lower()
    active = filter_active_faculty(fac)

    # 1. Direct faculty name mention?
    direct_hits = []
    for r in active.itertuples():
        name_parts = [p for p in re.findall(r"[a-z]{4,}", str(r.faculty_name).lower()) if p not in ("dr", "brig", "prof", "muhammad", "syed", "khan", "ahmed", "ahmad", "ali")]
        if len(name_parts) >= 2 and all(p in q_low for p in name_parts[:2]):
            direct_hits.append(r)
        elif str(r.faculty_name).lower().replace("dr. ", "").replace("brig. ", "") in q_low:
            direct_hits.append(r)

    wants_prof = bool(direct_hits) or any(
        w in q_low for w in ("supervisor", "professor", "prof ", "faculty", "mentor", "who supervises", "who teaches")
    )
    if not wants_prof:
        return "", []

    # Strip generic intent words to extract the actual research topic
    cleaned_topic = re.sub(
        r"\b(find|best|top|mcs|nust|supervisor|supervisors|professor|professors|faculty|mentor|mentors|for|my|fyp|topic|who|supervises|in|on|about|the|a|an|me|please|suggest|recommend)\b",
        " ",
        q_low,
    ).strip()

    lines = []
    if direct_hits:
        for r in direct_hits[:3]:
            url_txt = f" ([Official MCS Profile]({r.official_profile_url}))" if str(getattr(r, "official_profile_url", "")).startswith("http") else ""
            lines.append(
                f"- **{r.faculty_name}** ({r.designation}, {r.department}){url_txt}  \n"
                f"  *Research areas:* {r.research_areas}"
            )
    elif len(cleaned_topic) >= 2:
        out = match_faculty(active, cleaned_topic, method="tfidf", top_k=3, active_only=False)
        res = out.get("results", pd.DataFrame())
        if not res.empty:
            for r in res.itertuples():
                if float(r.similarity_pct) <= 0:
                    continue
                cnt = getattr(r, "supervised_count", "")
                cnt_txt = f" · {cnt} MCS FYPs" if cnt and str(cnt) != "0" else ""
                lines.append(
                    f"- **{r.faculty_name}** ({r.department}, match **{r.similarity_pct}%**{cnt_txt})  \n"
                    f"  *Research areas:* {r.research_areas}"
                )
    if not lines:
        return "", []
    header = f"**Matched Active On-Campus MCS Professors ({len(active)} active verified):**\n"
    footer = "\n\n*Open **Faculty Matching** or **FYP Blueprint & Mentors** to view their past supervised FYPs and generate an approach email draft.*"
    return header + "\n".join(lines) + footer, [
        ("Open Faculty Matching", "Faculty Matching"),
        ("Open FYP Blueprint & Mentors", "FYP Blueprint & Mentors"),
    ]


def _lookup_fyp_ideas(question: str, catalogs: dict, program: str = "") -> tuple:
    """Suggest matching FYP ideas from the 360 catalog when the student asks for ideas on a topic."""
    ideas = catalogs.get("fyp_ideas")
    if ideas is None or ideas.empty:
        return "", []
    q_low = (question or "").lower()
    # Trigger only when student asks for ideas/projects/suggestions on a concrete topic
    wants_ideas = any(
        phrase in q_low
        for phrase in (
            "suggest fyp", "suggest an fyp", "fyp idea", "fyp ideas", "project idea", "project ideas",
            "recommend fyp", "recommend an fyp", "ideas for", "ideas in", "ideas on", "ideas about",
            "give me fyp", "find fyp", "find an fyp", "projects on", "projects in", "projects about",
        )
    )
    if not wants_ideas:
        return "", []

    topic = re.sub(
        r"\b(suggest|recommend|give|me|some|best|good|top|an|a|the|fyp|project|projects|idea|ideas|for|in|on|about|mcs|nust|my|degree|please|find)\b",
        " ",
        q_low,
    ).strip()
    if len(topic) < 2 and program:
        topic = program

    q_toks = _tokens(topic)
    scored = []
    for r in ideas.itertuples():
        blob = f"{r.title} {r.domain} {r.technical_skills} {getattr(r, 'problem_statement', '')}".lower()
        hits = sum(1 for t in q_toks if t in blob)
        if hits > 0 or (len(topic) < 3 and program and str(r.program) in (program, "All", "Interdisciplinary")):
            prog_bonus = 0.5 if (program and str(r.program) in (program, "All")) else 0.0
            scored.append((hits + prog_bonus, r))
    scored.sort(key=lambda x: -x[0])
    top = [r for _, r in scored[:3]]
    if not top:
        return "", []

    skills_df = catalogs.get("skills")
    md_df = catalogs.get("market_domains")
    live_df = catalogs.get("market_live_skills")
    lines = []
    for r in top:
        mk_txt = ""
        if skills_df is not None and md_df is not None and live_df is not None:
            mk = score_idea_market(str(r.technical_skills), skills_df, md_df, live_df, domain_hint=str(r.domain))
            if mk["combined_score"] > 0:
                mk_txt = f" · Market **{mk['combined_score']}%** (PK {mk['pakistan_score']}%)"
        lines.append(
            f"- **{r.title}** (`{r.idea_id}` · {r.software_hardware} · {r.domain}{mk_txt})  \n"
            f"  *Key skills:* {', '.join(split_list(r.technical_skills)[:5]) or '-'}"
        )
    return (
        "**Matching MCS FYP Ideas from our 360-Project Catalog:**\n"
        + "\n".join(lines)
        + "\n\n*Open **FYP Finder** to filter all 360 ideas, inspect full Hardware/Software Build Manuals, and save favorites.*"
    ), [("Open FYP Finder", "FYP Finder"), ("Open Market & Idea Check", "Check My FYP")]


def _lookup_market_demand(question: str, catalogs: dict) -> tuple:
    """Answer market demand / top skills / Pakistan employers queries directly from live catalog."""
    md = catalogs.get("market_domains")
    if md is None or md.empty:
        return "", []
    q_low = (question or "").lower()
    wants_mkt = any(
        w in q_low
        for w in ("pakistan demand", "top skills", "in demand", "market demand", "hiring", "employers", "companies", "trending", "market trends")
    )
    if not wants_mkt:
        return "", []

    df = md.copy()
    df["combined"] = 0.5 * pd.to_numeric(df["global_demand_score"], errors="coerce").fillna(0) + 0.5 * pd.to_numeric(df["pakistan_demand_score"], errors="coerce").fillna(0)
    top = df.sort_values("pakistan_demand_score", ascending=False).head(5)
    lines = []
    for r in top.itertuples():
        pk_cos = ", ".join(split_list(r.pakistan_companies)[:4])
        lines.append(
            f"- **{r.category}** — Pakistan Demand **{int(r.pakistan_demand_score)}%** ({r.pakistan_trend}) · "
            f"Global **{int(r.global_demand_score)}%**  \n"
            f"  *Top Pakistan employers:* {pk_cos or '-'}"
        )
    return (
        "**Top Skill Domains in Demand (Pakistan & Global Benchmarks):**\n"
        + "\n".join(lines)
        + "\n\n*Explore interactive charts and live job-API skill snapshots on **Market Trends**.*"
    ), [("Open Market Trends", "Market Trends"), ("Open Market & Idea Check", "Check My FYP")]


def _match_help_kb(question: str, is_logged_in: bool) -> list:
    """Rank relevant HELP_KB articles by keyword and phrase overlap."""
    q_low = (question or "").lower()
    q_toks = _tokens(q_low)
    scored = []
    for entry in HELP_KB:
        # Boost login/password articles when user isn't logged in
        score = 0.0
        for kw in entry["keywords"]:
            if " " in kw:
                if kw in q_low:
                    score += 3.0
            elif kw in q_toks:
                score += 1.6
            elif len(kw) >= 5 and kw in q_low:
                score += 0.8
        if not is_logged_in and entry["id"] in ("login_and_google", "password_and_recovery", "getting_started", "privacy_and_accuracy"):
            score += 0.35
        if score > 0:
            scored.append((score, entry))
    scored.sort(key=lambda x: -x[0])
    return [e for _, e in scored[:3]]


def _personal_status_hint(user_ctx: Optional[dict]) -> str:
    if not user_ctx or not user_ctx.get("logged_in"):
        return ""
    bits = []
    if user_ctx.get("program"):
        bits.append(f"Program: **{user_ctx['program']}** (Semester {user_ctx.get('semester', '?')})")
    if user_ctx.get("current_page"):
        bits.append(f"Current screen: **{user_ctx['current_page']}**")
    if user_ctx.get("skills_count") is not None:
        bits.append(f"Skills rated: **{user_ctx['skills_count']}**")
    if user_ctx.get("progress_pct") is not None:
        bits.append(f"Degree progress: **{user_ctx['progress_pct']}%**")
    if user_ctx.get("gpa") is not None:
        bits.append(f"Estimated CGPA: **{user_ctx['gpa']:.2f}**")
    return " · ".join(bits)


def _call_gemini(
    question: str,
    grounded_context: str,
    user_ctx: Optional[dict],
    history: list,
    api_key: str,
    session=None,
) -> Optional[str]:
    """Call Google Gemini REST API with strict Idea Bridge grounding (zero extra pip deps)."""
    if not api_key:
        return None
    sess = session or requests.Session()
    status_line = _personal_status_hint(user_ctx) or "Visitor on Sign-In / Landing page"
    system_prompt = (
        "You are the official Idea Bridge AI Assistant for NUST Military College of Signals (MCS) students "
        "(BE Electrical Engineering, Software Engineering, Information Security). "
        "Your job is to help students use every feature of the Idea Bridge web app, troubleshoot website issues, "
        "and answer questions about MCS courses, FYP ideas, build manuals, market demand, and active MCS supervisors.\n"
        "Strict rules:\n"
        "1. Be warm, concise, and practical (short bullet steps when guiding clicks).\n"
        "2. Ground every specific MCS course, professor, FYP idea, or market fact in the LIVE CONTEXT below — "
        "NEVER invent fake professor names, fake course codes, or fake salaries.\n"
        "3. Remind students when appropriate that scores and matches are guidance (not official NUST advising or approval).\n\n"
        f"CURRENT USER STATUS: {status_line}\n\n"
        f"LIVE IDEA BRIDGE CONTEXT:\n{grounded_context[:6500]}"
    )

    contents = []
    for msg in (history or [])[-4:]:
        role = "model" if msg.get("role") == "assistant" else "user"
        txt = str(msg.get("content") or "").strip()
        if txt:
            contents.append({"role": role, "parts": [{"text": txt[:1200]}]})
    contents.append({"role": "user", "parts": [{"text": question.strip()[:1500]}]})

    payload = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": contents,
        "generationConfig": {"temperature": 0.35, "maxOutputTokens": 650},
    }

    for model_name in GEMINI_MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
        try:
            resp = sess.post(url, json=payload, timeout=GEMINI_TIMEOUT)
            if resp.status_code != 200:
                continue
            data = resp.json() or {}
            cands = data.get("candidates") or []
            if not cands:
                continue
            parts = ((cands[0].get("content") or {}).get("parts")) or []
            text = "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
            if text:
                return text
        except Exception:
            continue
    return None


def answer_question(
    question: str,
    catalogs: dict,
    user_ctx: Optional[dict] = None,
    history: Optional[list] = None,
    api_key: str = "",
    session=None,
) -> dict:
    """Answer any student question about Idea Bridge, troubleshooting, or live MCS data.

    Returns:
      dict(reply=str, actions=list[(label, page_name)], mode=str)
    """
    q = (question or "").strip()
    is_logged_in = bool(user_ctx and user_ctx.get("logged_in"))
    program = (user_ctx or {}).get("program", "")
    key = configured_gemini_key(api_key)

    if not q:
        return dict(
            reply="Ask me anything about **Idea Bridge** — picking an FYP, finding active MCS supervisors, checking course prerequisites, fixing an empty CGPA, or troubleshooting any issue on the site!",
            actions=[("Open FYP Finder", "FYP Finder")] if is_logged_in else [],
            mode=assistant_mode_label(key),
        )

    q_low = q.lower().strip(" ?!.,")
    if q_low in ("hi", "hello", "hey", "salam", "assalam", "assalamualaikum", "aoa", "thanks", "thank you"):
        if q_low in ("thanks", "thank you"):
            return dict(
                reply="You're very welcome! Let me know anytime you need help with your FYP, courses, supervisors, or anything on Idea Bridge.",
                actions=[],
                mode=assistant_mode_label(key),
            )
        status = _personal_status_hint(user_ctx)
        greeting = (
            f"Hello! I'm your **Idea Bridge AI Assistant** for MCS NUST.\n\n"
            + (f"*Your current workspace:* {status}\n\n" if status else "")
            + "I can help you:\n"
            "- **Navigate the app** or fix any issue (empty CGPA, blocked courses, Google Sign-In, downloads)\n"
            "- **Suggest FYP ideas** from our 360 MCS archive & curated catalog\n"
            "- **Find active MCS supervisors** for any research topic\n"
            "- **Check MCS course prerequisites** (just type a code like `EE-351` or `SE-210`)\n"
            "- **Check Pakistan & Global skill demand**\n\n"
            "What can I help you with?"
        )
        return dict(
            reply=greeting,
            actions=[("Open My Profile", "My Profile"), ("Open FYP Finder", "FYP Finder")] if is_logged_in else [],
            mode=assistant_mode_label(key),
        )

    # 1. Gather live grounded sections + navigation actions
    sections = []
    actions = []
    seen_pages = set()

    def _add_actions(items):
        if not is_logged_in:
            return
        for lbl, pg in items:
            if pg not in seen_pages:
                seen_pages.add(pg)
                actions.append((lbl, pg))

    for lookup_fn in (
        lambda: _lookup_courses(q, catalogs, program=program),
        lambda: _lookup_faculty(q, catalogs),
        lambda: _lookup_fyp_ideas(q, catalogs, program=program),
        lambda: _lookup_market_demand(q, catalogs),
    ):
        txt, acts = lookup_fn()
        if txt:
            sections.append(txt)
            _add_actions(acts)

    kb_hits = _match_help_kb(q, is_logged_in=is_logged_in)
    if kb_hits:
        # Include top help guide when no live lookup answered everything, or as complementary guidance
        top_kb = kb_hits[0]
        if not sections or any(w in q_low for w in ("how", "where", "why", "fix", "error", "problem", "help", "can't", "cant", "not working", "empty", "forgot", "cgpa", "gpa", "manual", "proposal")):
            sections.insert(0, f"**{top_kb['title']}**\n\n{top_kb['answer']}")
            _add_actions(top_kb["actions"])

    # Personalized diagnostic if logged-in student asks why CGPA/progress is empty
    if is_logged_in and any(w in q_low for w in ("cgpa", "gpa", "0.0", "empty", "progress")):
        if user_ctx.get("gpa") is None or float(user_ctx.get("progress_pct") or 0) == 0.0:
            sections.insert(
                0,
                f":material/info: **Live check on your account ({program} Sem {user_ctx.get('semester', '?')}):** "
                f"You currently have **0 passed courses** saved and **{user_ctx.get('skills_count', 0)} skills** rated — "
                f"follow the steps below to populate your CGPA & Degree Audit in 1 minute!",
            )

    grounded_blob = "\n\n---\n\n".join(sections) if sections else "\n\n".join(
        f"### {e['title']}\n{e['answer']}" for e in HELP_KB[:6]
    )

    # 2. If Gemini API key is configured, generate a natural conversational answer grounded in live context
    if key:
        gem_reply = _call_gemini(q, grounded_blob, user_ctx, history or [], key, session=session)
        if gem_reply:
            return dict(reply=gem_reply, actions=actions[:3], mode="Gemini AI + Live MCS Brain")

    # 3. Instant Built-in Smart Assistant fallback (100% free, zero-latency, grounded)
    if sections:
        return dict(
            reply="\n\n".join(sections[:2]),
            actions=actions[:3],
            mode="Idea Bridge Built-in Smart AI",
        )

    # Helpful default fallback if query is completely outside known patterns
    fallback = (
        "I want to make sure I give you accurate MCS NUST guidance! Here are the things I can answer directly right now:\n\n"
        "- **Website help & troubleshooting:** Ask *'Why is my CGPA empty?'*, *'How do I download my Build Manual / Proposal?'*, *'Google Sign-In help'*, or *'How do I reset my password?'*\n"
        "- **Live MCS course lookup:** Type any course code like **`EE-351`** or **`SE-210`** to see prerequisites & unlocked courses\n"
        "- **Active MCS supervisors:** Ask *'Find MCS supervisors for cybersecurity / 5G antennas / NLP / FPGA'*\n"
        "- **FYP ideas & market demand:** Ask *'Suggest FYP ideas in IoT'* or *'Top skills in demand in Pakistan'*\n\n"
        "Try rephrasing with a topic, course code, or the page name you need help with!"
    )
    return dict(
        reply=fallback,
        actions=[("Open FYP Finder", "FYP Finder"), ("Open My Profile", "My Profile")] if is_logged_in else [],
        mode="Idea Bridge Built-in Smart AI",
    )
