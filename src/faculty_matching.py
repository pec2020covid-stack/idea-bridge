"""Research-Interest-Based Faculty Matching (never 'supervisor allocation').

Faculty text = research areas + keywords + approved paper titles.
Uses the same TF-IDF / embedding rankers as the FYP recommender.
"""
import pandas as pd

from src.recommender import TfidfRanker, faculty_text, rank


FORMER_OR_OFFCAMPUS_MARKERS = (
    "former mcs",
    "former/visiting",
    "former nust",
    "university of sharjah",
    "sunway university",
    "bahria university",
    "university of glasgow",
    "king faisal university",
)


def is_former_or_offcampus(availability: str, designation: str = "") -> bool:
    """Return True when a faculty profile is explicitly flagged as former MCS or relocated overseas."""
    text = f"{availability or ''} {designation or ''}".lower()
    if "tenured mcs faculty" in text:
        return False
    return any(marker in text for marker in FORMER_OR_OFFCAMPUS_MARKERS)


def filter_active_faculty(faculty: pd.DataFrame) -> pd.DataFrame:
    """Exclude confirmed former/overseas MCS faculty while preserving active on-campus professors."""
    if faculty.empty:
        return faculty.copy()
    avail = faculty["availability"] if "availability" in faculty.columns else pd.Series("", index=faculty.index)
    desig = faculty["designation"] if "designation" in faculty.columns else pd.Series("", index=faculty.index)
    keep = [not is_former_or_offcampus(a, d) for a, d in zip(avail, desig)]
    return faculty.loc[keep].reset_index(drop=True)


def prepare_faculty(faculty: pd.DataFrame, active_only: bool = False) -> tuple:
    """Split into usable profiles and skipped (incomplete) profiles."""
    f = filter_active_faculty(faculty) if active_only else faculty.copy()
    f["text"] = f.apply(faculty_text, axis=1)
    usable = f[f["text"].str.strip() != ""].reset_index(drop=True)
    skipped = f[f["text"].str.strip() == ""].faculty_name.tolist()
    return usable, skipped


def match_faculty(faculty: pd.DataFrame, topic: str, method: str = "tfidf", emb_ranker=None,
                  tfidf_ranker: TfidfRanker = None, top_k: int = 5, active_only: bool = False) -> dict:
    usable, skipped = prepare_faculty(faculty, active_only=active_only)
    msgs = []
    if skipped:
        msgs.append(f"Skipped {len(skipped)} profile(s) with no research information: {', '.join(skipped)}.")
    if usable.empty:
        return dict(results=pd.DataFrame(), warning="No faculty profiles with research information are loaded.",
                    messages=msgs)
    tf = tfidf_ranker or TfidfRanker(usable["text"])
    res, warning = rank(usable, usable["text"], topic, method, tf, emb_ranker, top_k=top_k)
    return dict(results=res, warning=warning, messages=msgs)


MEETING_CHECKLIST = [
    "Review 2–3 recent publications or past MCS FYPs supervised by this faculty member.",
    "Prepare a crisp 1-page topic summary (problem statement, expected scope, and potential dataset/hardware).",
    "List the technical skills your team already has and the gaps you plan to close before Semester 7.",
    "Check departmental FYP eligibility, team size limits, and any lab/hardware availability rules.",
    "Bring 3 focused questions to ask during the meeting — and confirm whether they have supervision slots open.",
]


def draft_faculty_email(
    faculty_row,
    topic: str,
    matched_terms: str = "",
    student_skills=None,
    program: str = "EE",
) -> dict:
    """Draft an editable first-approach email (FR20, Proposal Section 13.9).

    Polite and transparent: asks to discuss the topic (never assumes approval or allocation)
    and leaves [bracketed] placeholders the student must fill in and rewrite in their own words.
    """
    get = (lambda k, d="": faculty_row.get(k, d)) if isinstance(faculty_row, dict) else (
        lambda k, d="": getattr(faculty_row, k, d)
    )
    name = str(get("faculty_name", "[Faculty Name]")).strip()
    areas = str(get("research_areas", "")).strip() or "[faculty research areas]"
    terms = str(matched_terms or get("matched_terms", "")).strip()
    topic_clean = (topic or "").strip() or "[your FYP topic]"
    strong = [str(s).strip() for s in (student_skills or []) if str(s).strip()][:5]

    salutation = f"Dear {name}," if name.lower().startswith(("dr", "prof", "brig", "col", "maj", "lt")) else f"Dear Sir/Madam {name},"
    overlap_line = (
        f"In particular, my topic overlaps with {terms} in your public research areas ({areas})."
        if terms
        else f"My topic aligns closely with your public research areas ({areas})."
    )
    skills_line = (
        f"My current background includes {', '.join(strong)}, along with [mention 1–2 relevant courses or mini-projects]."
        if strong
        else "My current background includes [list your 3–4 strongest skills and 1–2 relevant courses or projects]."
    )

    subject = f"Request for Brief Meeting to Discuss Potential FYP Topic: {topic_clean[:70]}"
    body = (
        f"{salutation}\n\n"
        f"I hope you are doing well. I am [Your Full Name], a Semester [Your Semester] {program} student "
        f"at the Military College of Signals (MCS), NUST (Reg. No. [Your Registration Number]).\n\n"
        f"I am currently exploring Final Year Project ideas around \"{topic_clean}\" and would like to ask "
        f"if I could schedule a brief 10–15 minute meeting to discuss whether this direction is feasible and "
        f"aligned with your ongoing work. {overlap_line}\n\n"
        f"{skills_line}\n\n"
        f"I have attached a brief one-page outline ([attach 1-page summary before sending]) and would be "
        f"grateful for any feedback or guidance at your convenience during your office hours on "
        f"[propose 2 preferred days/times].\n\n"
        f"Thank you very much for your time and consideration.\n\n"
        f"Best regards,\n"
        f"[Your Full Name]\n"
        f"Semester [Your Semester], {program} | MCS, NUST\n"
        f"[Your Official NUST Email] | [Your Contact Number]"
    )
    return dict(subject=subject, body=body, checklist=list(MEETING_CHECKLIST))
