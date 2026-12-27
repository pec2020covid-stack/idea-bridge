"""Submission-Ready FYP Proposal & Viva Defense Pack Generator (Idea Bridge Pro).

Generates a structured, editable FYP Proposal outline + 16-week two-semester schedule +
5 realistic Proposal Defense / Viva committee questions grounded strictly in the project's
Build & Coding Manual, Market Standard benchmarks, and matched MCS/University faculty.
Zero fabricated metrics or invented citations.
"""
from datetime import datetime

from src.data_loader import DISCLAIMERS, PROGRAM_LABELS


def _timeline_rows(project_type: str) -> list:
    """Return a realistic 16-week (FYP-I + FYP-II) engineering milestone table."""
    if project_type == "Hardware":
        return [
            ("FYP-I · Weeks 1–2", "Literature Review & System Specification", "IEEE/arXiv survey, target specs, power & frequency budget"),
            ("FYP-I · Weeks 3–4", "Schematic, Circuit & EM/MATLAB Simulation", "Validated simulation model, component BOM & datasheet check"),
            ("FYP-I · Weeks 5–6", "Breadboard / Dev-Kit Prototyping", "Bench-tested subsystem proof of concept with lab instruments"),
            ("FYP-I · Weeks 7–8", "PCB Layout, Enclosure Design & FYP-I Defense", "Gerber files, safety check, FYP-I mid-evaluation report"),
            ("FYP-II · Weeks 9–11", "Fabrication, Soldering & Firmware Bring-Up", "Assembled hardware prototype + basic self-test firmware"),
            ("FYP-II · Weeks 12–13", "Full Lab Calibration & Stress Testing", "Oscilloscope / VNA / multimeter logs vs simulation benchmarks"),
            ("FYP-II · Weeks 14–15", "Field Validation & Edge-Case Hardening", "Measured accuracy, thermal/power efficiency & enclosure finish"),
            ("FYP-II · Week 16", "Final Thesis Report, Demo & Viva Defense", "Complete FYP thesis, demo video, reproducible schematic archive"),
        ]
    if project_type == "Both":
        return [
            ("FYP-I · Weeks 1–2", "Literature Review & End-to-End Architecture", "System block diagram spanning hardware node, protocol & software app"),
            ("FYP-I · Weeks 3–4", "Hardware BOM Selection & Software Baseline", "Verified component list + working synthetic-data software prototype"),
            ("FYP-I · Weeks 5–6", "Sensor/MCU Bring-Up & Telemetry Link", "Live sensor readout streaming reliably over UART / Wi-Fi / MQTT"),
            ("FYP-I · Weeks 7–8", "Integrated Sub-Prototype & FYP-I Defense", "Working end-to-end vertical slice + FYP-I proposal defense"),
            ("FYP-II · Weeks 9–11", "PCB / Hardware Polish + ML/Backend Pipeline", "Finalized hardware enclosure + trained model / API / database"),
            ("FYP-II · Weeks 12–13", "Full Hardware ↔ Software Integration Testing", "Latency, packet-loss, fault-recovery & power benchmarks"),
            ("FYP-II · Weeks 14–15", "User Testing, Security Audit & Optimization", "Clean UI dashboard, automated tests & safety verification"),
            ("FYP-II · Week 16", "Final Thesis, Live Prototype Demo & Viva", "Complete thesis, GitHub repo, schematics & live hardware+software demo"),
        ]
    return [
        ("FYP-I · Weeks 1–2", "Literature Review & Problem Formulation", "Survey of 15–20 peer-reviewed papers, clear research gap & SRS"),
        ("FYP-I · Weeks 3–4", "Dataset Preparation & System Architecture", "Cleaned dataset (with verified licence) + modular system design"),
        ("FYP-I · Weeks 5–6", "Baseline Implementation & Unit Tests", "Working baseline model / backend + reproducible evaluation script"),
        ("FYP-I · Weeks 7–8", "Improved Method & FYP-I Defense", "Core algorithmic/architectural improvement + FYP-I evaluation"),
        ("FYP-II · Weeks 9–11", "Full Application, API & Frontend Integration", "End-to-end web/mobile interface connected to validated core engine"),
        ("FYP-II · Weeks 12–13", "Ablation Study, Benchmarking & Security Check", "Quantitative comparison vs baseline + edge-case & load testing"),
        ("FYP-II · Weeks 14–15", "Usability Testing & Cloud Deployment", "Deployed live demo, clean documentation & reproducible Docker/env"),
        ("FYP-II · Week 16", "Final Thesis, Code Handoff & Viva Defense", "Polished thesis, presentation deck & live demo"),
    ]


def _viva_questions(title: str, project_type: str, domain: str, need_skills: list) -> list:
    """Return 5 realistic FYP Proposal Defense / Viva questions + structured answer frameworks."""
    dom = domain or "your engineering domain"
    gap_hint = ", ".join(need_skills[:3]) if need_skills else "system integration and empirical evaluation"
    qs = [
        (
            "What is the exact novel contribution of this project compared to existing solutions or past FYPs?",
            "State (a) the specific limitation in current tools/past theses, (b) the concrete technical mechanism you "
            f"introduce in '{title}', and (c) the measurable metric you will use to prove improvement.",
        ),
        (
            "How will you evaluate success quantitatively rather than just showing a demo?",
            "Present your exact baseline vs proposed comparison plan: specify dataset/testbed conditions, quantitative "
            "KPIs (e.g., F1/accuracy/latency/power/SNR/throughput), and failure-mode tests.",
        ),
        (
            f"Your profile shows skill gaps in {gap_hint} — how will your team de-risk the timeline?",
            "Point to your Weeks 1–4 baseline milestone, the gap-closing courses/mini-prototypes in your Blueprint, "
            "and a clear fallback scope if a secondary feature slips.",
        ),
    ]
    if project_type in ("Hardware", "Both"):
        qs.append((
            "What happens if a key sensor, RF module, or microcontroller is unavailable locally or fails before defense?",
            "Name your verified local drop-in alternative component, show your simulation benchmark (MATLAB/SPICE/HFSS) "
            "as early validation, and keep spare modules budgeted before Week 8.",
        ))
        qs.append((
            "What electrical, RF, thermal, or human-safety precautions are built into your prototype?",
            "Detail current-limiting/fusing, galvanic isolation where applicable, lab supervisor sign-off prior to "
            "power-on, and safe operating limits verified on oscilloscope/multimeter.",
        ))
    else:
        qs.append((
            f"What are the main scalability, data-privacy, or deployment constraints in {dom}?",
            "Explain your data-privacy policy (no raw PII, licensed datasets), compute/RAM budget, and how your "
            "architecture handles bad inputs, offline fallbacks, or real-world traffic spikes.",
        ))
        qs.append((
            "Why did you choose this software stack over simpler alternatives?",
            "Justify each language/framework by reproducibility, ecosystem support, latency/memory profile, and "
            "maintainability — avoiding unnecessary complexity.",
        ))
    return qs


def generate_fyp_proposal_pack(
    title: str,
    description: str,
    manual: dict,
    market: dict = None,
    domain: str = "",
    program: str = "EE",
    semester: int = 7,
    student_name: str = "[Your Full Name]",
    professors: list = None,
    required_skills: list = None,
    have_skills: list = None,
    need_skills: list = None,
) -> dict:
    """Build a complete submission-ready FYP Proposal & Viva Defense Pack (dict + Markdown)."""
    title_c = (title or "Untitled FYP Proposal").strip()
    desc_c = (description or "").strip() or (
        f"Design, implement, and rigorously evaluate '{title_c}' with reproducible benchmarks and clear engineering deliverables."
    )
    ptype = (manual or {}).get("project_type", "Software")
    type_badge = (manual or {}).get("type_badge", ptype)
    prog_label = PROGRAM_LABELS.get(program, program)
    today = datetime.now().strftime("%Y-%m-%d")

    req_sk = list(required_skills or [])
    have_sk = list(have_skills or (manual or {}).get("have_skills") or [])
    need_sk = list(need_skills or (manual or {}).get("need_skills") or [])
    profs = list(professors or [])

    mk = market or {}
    mk_comb = mk.get("combined_score", 0)
    mk_glob = mk.get("global_score", 0)
    mk_pk = mk.get("pakistan_score", 0)
    mk_tier = mk.get("tier", "Not rated")
    pk_cos = ", ".join((mk.get("pakistan_companies") or [])[:6]) or "[Add target local industry employers]"
    gl_cos = ", ".join((mk.get("global_companies") or [])[:5]) or "[Add global benchmark companies]"

    timeline = _timeline_rows(ptype)
    viva_qa = _viva_questions(title_c, ptype, domain, need_sk)

    lines = [
        f"# Final Year Project (FYP) Proposal & Defense Pack",
        f"## {title_c}",
        "",
        "| Field | Details |",
        "|---|---|",
        f"| **Prepared By** | {student_name} (Reg. No: `[Your Reg. No.]`) |",
        f"| **Degree Program** | {prog_label} · Semester {semester} |",
        f"| **Research Domain** | {domain or 'Engineering & Computing'} |",
        f"| **Project Category** | {type_badge} |",
        f"| **Industry Market Index** | {mk_comb}% ({mk_tier} · Global {mk_glob}% / Pakistan {mk_pk}%) |" if mk_comb else "| **Industry Market Index** | Curated / Custom Scope |",
        f"| **Suggested Supervisor(s)** | {', '.join(profs[:3]) if profs else '[Verify availability with department faculty]'} |",
        f"| **Date Drafted** | {today} |",
        "",
        "---",
        "",
        "## 1. Problem Statement & Motivation",
        desc_c,
        "",
        "### Industry & Local Relevance (Pakistan + Global)",
        f"- **Target Employers in Pakistan:** {pk_cos}",
        f"- **Global Industry Benchmarks:** {gl_cos}",
        "- *(Note: Market scores reflect relative demand indices from public industry reports, not a guarantee of hiring or approval.)*",
        "",
        "## 2. Core Project Objectives",
        f"1. Conduct a structured literature review (15–20 recent IEEE/ACM/arXiv papers) establishing the technical gap for **{title_c}**.",
        f"2. Design a modular, reproducible **{type_badge}** architecture with clear quantitative performance targets.",
        "3. Implement an end-to-end working prototype validated against an established baseline under realistic test conditions.",
        "4. Document complete experimental results, limitations, ethics/safety considerations, and reproducible artifacts.",
        "",
        "## 3. Technical Stack, Components & Methodology",
        f"- **Required Technical Skills:** {', '.join(req_sk) if req_sk else 'See methodology below'}",
        f"- **Current Team Readiness:** Have ({', '.join(have_sk) or 'none listed yet'}) · To build ({', '.join(need_sk) or 'all covered'})",
        "",
    ]

    hw_df = (manual or {}).get("hardware_components")
    hw_steps = (manual or {}).get("hardware_steps") or []
    if ptype in ("Hardware", "Both") and (hw_df is not None and not hw_df.empty):
        lines.append("### 3A. Hardware Architecture, Components & Lab Instruments")
        lines.append("| Component / Equipment | What It Does | How to Use It |")
        lines.append("|---|---|---|")
        for row in hw_df.itertuples():
            lines.append(f"| {row.component} | {row.purpose} | {row.how_to_use} |")
        if hw_steps:
            lines.append("\n**Hardware Build & Lab Testing Phases:**")
            for idx, step in enumerate(hw_steps, 1):
                lines.append(f"{idx}. {step}")
        lines.append("")

    sw = (manual or {}).get("software")
    if ptype in ("Software", "Both") and sw:
        lines.append("### 3B. Software Stack, Architecture & Folder Structure")
        if sw.get("languages"):
            lines.append("- **Programming Languages:** " + ", ".join(sw["languages"]))
        if sw.get("layers"):
            lines.append("\n| Layer | Language / Framework / Tools | How Coding Is Done |")
            lines.append("|---|---|---|")
            for lay in sw["layers"]:
                lines.append(f"| {lay.get('layer', '')} | {lay.get('technology', '')} | {lay.get('how_to_use', '')} |")
        if sw.get("folder_tree"):
            lines.append("\n```text\n" + sw["folder_tree"] + "\n```")
        if sw.get("steps"):
            lines.append("\n**Software Engineering & Verification Phases:**")
            for idx, step in enumerate(sw["steps"], 1):
                lines.append(f"{idx}. {step}")
        lines.append("")

    if ptype == "Both" and (manual or {}).get("integration"):
        lines.append("### 3C. Hardware ↔ Software Integration Bridge")
        for heading, detail in manual["integration"]:
            lines.append(f"- **{heading}:** {detail}")
        lines.append("")

    lines.extend([
        "## 4. Two-Semester Execution Timeline (16 Weeks)",
        "| Phase | Milestone | Expected Output / Artifact |",
        "|---|---|---|",
    ])
    for phase, ms, out_txt in timeline:
        lines.append(f"| {phase} | {ms} | {out_txt} |")

    lines.extend([
        "",
        "## 5. Evaluation Plan, Ethics & Safety Compliance",
        "- **Quantitative Benchmarking:** Compare your final system against a simple baseline across accuracy/error, latency/runtime, resource/power cost, and edge-case robustness.",
        "- **Data & Academic Integrity:** Use only licensed or ethically collected datasets; disclose every open-source library and pre-trained model clearly.",
    ])
    if ptype in ("Hardware", "Both"):
        lines.append(f"- **Hardware & Lab Safety Notice:** {DISCLAIMERS['hardware']}")

    lines.extend([
        "",
        "## 6. Proposal Defense / Viva Committee Q&A Preparation",
    ])
    for idx, (q, a) in enumerate(viva_qa, 1):
        lines.append(f"**Q{idx}. {q}**  \n*How to answer:* {a}\n")

    lines.extend([
        "---",
        "*Draft generated by Idea Bridge Pro (MCS, NUST). Review, customize all `[bracketed]` fields, and verify final scope with your FYP supervisor.*",
    ])

    md_text = "\n".join(lines)
    return dict(
        title=title_c,
        project_type=ptype,
        timeline=timeline,
        viva_qa=viva_qa,
        markdown=md_text,
    )
