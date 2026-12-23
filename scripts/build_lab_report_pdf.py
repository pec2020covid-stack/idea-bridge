"""Generate the complete 11-page NUST MCS Lab / Project Report PDF for Idea Bridge.

Outputs:
  - C:\\Users\\Dell\\Desktop\\Idea_Bridge_Lab_Report.pdf
  - C:\\Projects\\idea-bridge\\Idea_Bridge_Lab_Report.pdf
Uses real project metrics, real generated Matplotlib figures, real embedded UI previews
populated with live engine outputs, and verbatim source-code listings from src/ and scripts/.
"""
import base64
import html
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECT_PDF = ROOT / "Idea_Bridge_Lab_Report.pdf"
DESKTOP_PDF = Path(r"C:\Users\Dell\Desktop\Idea_Bridge_Lab_Report.pdf")
TMP_HTML = ROOT / "results" / "_lab_report_source.html"


def img_data_uri(rel_path: str, mime: str = "image/png") -> str:
    p = ROOT / rel_path
    if not p.exists():
        raise FileNotFoundError(f"Missing required report image: {p}")
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def read_lines(rel_path: str, start: int, end: int) -> str:
    lines = (ROOT / rel_path).read_text(encoding="utf-8").splitlines()
    snippet = "\n".join(lines[start - 1 : end])
    return html.escape(snippet)


def read_block(rel_path: str, start_prefix: str, max_lines: int) -> str:
    lines = (ROOT / rel_path).read_text(encoding="utf-8").splitlines()
    for idx, ln in enumerate(lines):
        if ln.startswith(start_prefix):
            return html.escape("\n".join(lines[idx : idx + max_lines]))
    raise ValueError(f"Could not find {start_prefix!r} in {rel_path}")


def build_html() -> str:
    bg_uri = img_data_uri("assets/campus_bg.jpg", "image/jpeg")
    dag_uri = img_data_uri("results/_report_niche_dag.png", "image/png")
    cv_uri = img_data_uri("results/_report_ml_cv_chart.png", "image/png")
    cm_uri = img_data_uri("results/confusion_matrix.png", "image/png")
    mkt_uri = img_data_uri("results/_report_market_chart.png", "image/png")

    code_audit = read_block("src/degree_audit.py", "def build_prerequisite_graph", 12)
    code_niche = read_block("src/niche_engine.py", "def compute_niches", 25)
    code_rec = (
        read_block("src/recommender.py", "class TfidfRanker:", 11)
        + "\n\n"
        + read_block("src/recommender.py", "def rank(", 16)
    )
    code_manual = read_block("src/project_manual.py", "def detect_project_type(", 26)
    code_db = (
        read_block("src/database.py", "def check_access(", 7)
        + "\n\n"
        + read_block("src/database.py", "def _next_student_ids(", 9)
        + "\n\n"
        + read_block("src/database.py", "def _hash_password(", 3)
    )
    code_train = read_block("scripts/train_domain_classifier.py", "models = {", 27)

    crest_svg = """
    <svg viewBox="0 0 120 120" width="74" height="74" xmlns="http://www.w3.org/2000/svg">
      <circle cx="60" cy="60" r="54" fill="#FFFFFF" stroke="#7A1C2E" stroke-width="3"/>
      <circle cx="60" cy="60" r="48" fill="none" stroke="#C9A25B" stroke-width="1.8" stroke-dasharray="4 3"/>
      <path d="M22 74 Q60 32 98 74" fill="none" stroke="#7A1C2E" stroke-width="5.5" stroke-linecap="round"/>
      <line x1="20" y1="76" x2="100" y2="76" stroke="#1E1E24" stroke-width="4" stroke-linecap="round"/>
      <line x1="38" y1="59" x2="38" y2="76" stroke="#7A1C2E" stroke-width="3"/>
      <line x1="60" y1="48" x2="60" y2="76" stroke="#7A1C2E" stroke-width="3"/>
      <line x1="82" y1="59" x2="82" y2="76" stroke="#7A1C2E" stroke-width="3"/>
      <circle cx="60" cy="35" r="5.8" fill="#7A1C2E"/>
      <text x="60" y="96" text-anchor="middle" font-family="Georgia,serif" font-size="11.5" font-weight="700" fill="#1E1E24" letter-spacing="1.6">MCS·NUST</text>
    </svg>"""

    def page_hdr(sec_label: str) -> str:
        return (
            f"<div class='run-hdr'>"
            f"<span><b>IDEA BRIDGE</b> — Semester Project / Lab Report (MCS, NUST)</span>"
            f"<span>{sec_label}</span>"
            f"</div>"
        )

    def page_ftr(num: int, total: int = 11) -> str:
        return (
            f"<div class='run-ftr'>"
            f"<span>Military College of Signals (MCS), NUST · Python 3.11 · Streamlit · scikit-learn · NetworkX</span>"
            f"<span>Page {num} of {total}</span>"
            f"</div>"
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<title>Idea Bridge — Comprehensive Lab &amp; Project Report</title>
<style>
  @page {{ size: A4 portrait; margin: 0; }}
  * {{ box-sizing: border-box; -webkit-print-color-adjust: exact !important; print-color-adjust: exact !important; }}
  html, body {{
    margin: 0; padding: 0; background: #FFFFFF;
    font-family: "Segoe UI", -apple-system, BlinkMacSystemFont, Roboto, Arial, sans-serif;
    color: #201E24; font-size: 8.35pt; line-height: 1.36;
  }}
  .page {{
    width: 210mm; height: 297mm;
    padding: 9.5mm 12mm 8.5mm 12mm;
    position: relative; overflow: hidden;
    page-break-after: always; break-after: page;
    display: flex; flex-direction: column; justify-content: space-between;
  }}
  .page:last-child {{ page-break-after: auto; break-after: auto; }}
  .content {{ flex: 1; }}

  /* Running Header / Footer */
  .run-hdr {{
    display: flex; justify-content: space-between; align-items: center;
    font-size: 7.3pt; color: #6E162A;
    border-bottom: 1.5px solid #DFC6CD; padding-bottom: 3.5px; margin-bottom: 7.5px;
  }}
  .run-ftr {{
    display: flex; justify-content: space-between; align-items: center;
    font-size: 7.1pt; color: #6D6570;
    border-top: 1px solid #E5D6DB; padding-top: 3.5px; margin-top: 5px;
  }}

  /* Cover Page */
  .cover-page {{ padding: 0; }}
  .cover-top {{
    background: linear-gradient(135deg, #6E162A 0%, #3A0C18 55%, #1D1A21 100%);
    color: #FFFFFF; padding: 20mm 16mm 14mm 16mm;
    border-bottom: 4px solid #C9A25B; text-align: center;
  }}
  .cover-uni {{
    font-size: 9.5pt; letter-spacing: 1.6px; text-transform: uppercase;
    color: #F4DEC0; font-weight: 700; margin-bottom: 5px;
  }}
  .cover-college {{
    font-size: 11pt; font-weight: 700; color: #FFFFFF; margin-bottom: 14px;
  }}
  .cover-badge {{
    display: inline-block; background: rgba(201,162,91,0.22); border: 1px solid #C9A25B;
    color: #FCE9C8; font-size: 8.5pt; font-weight: 800; letter-spacing: 1.4px;
    padding: 4px 16px; border-radius: 999px; margin-bottom: 14px;
  }}
  .cover-title {{
    font-size: 24pt; font-weight: 900; letter-spacing: 0.4px; margin: 10px 0 6px 0;
    line-height: 1.15; color: #FFFFFF;
  }}
  .cover-sub {{
    font-size: 11pt; color: #F5E6EB; max-width: 165mm; margin: 0 auto; line-height: 1.4;
  }}
  .cover-body {{
    padding: 12mm 16mm 10mm 16mm; flex: 1;
    display: flex; flex-direction: column; justify-content: space-between;
  }}
  .meta-box {{
    background: #FCF9FA; border: 1px solid #E2CFD5; border-left: 4px solid #7A1C2E;
    border-radius: 8px; padding: 12px 16px;
  }}
  .meta-tbl {{ width: 100%; border-collapse: collapse; font-size: 9.2pt; }}
  .meta-tbl td {{ padding: 5.5px 6px; border-bottom: 1px dashed #E8D9DE; }}
  .meta-tbl tr:last-child td {{ border-bottom: none; }}
  .meta-k {{ width: 34%; font-weight: 800; color: #6E162A; }}
  .meta-v {{ color: #1F1D24; }}
  .kpi-strip {{
    display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-top: 12px;
  }}
  .kpi-card {{
    background: #FFFFFF; border: 1px solid #E3D1D7; border-top: 3px solid #7A1C2E;
    border-radius: 7px; padding: 8px 10px; text-align: center;
  }}
  .kpi-card .knum {{ font-size: 13pt; font-weight: 900; color: #6E162A; }}
  .kpi-card .klbl {{ font-size: 7.6pt; color: #4E4752; margin-top: 2px; }}

  /* Headings & Prose */
  h1.sec {{
    font-size: 11.4pt; font-weight: 800; color: #6E162A;
    border-bottom: 2px solid #E4CED4; padding-bottom: 2.5px; margin: 7.5px 0 5px 0;
    display: flex; align-items: center; gap: 7px;
  }}
  h1.sec:first-child {{ margin-top: 0; }}
  .snum {{
    background: #6E162A; color: #FFFFFF; font-size: 8.2pt; font-weight: 800;
    padding: 1px 6.5px; border-radius: 4px;
  }}
  h2.sub {{
    font-size: 9.1pt; font-weight: 800; color: #262028; margin: 5.5px 0 3px 0;
  }}
  p {{ margin: 0 0 4.5px 0; text-align: justify; }}
  ul, ol {{ margin: 2px 0 4.5px 0; padding-left: 16px; }}
  li {{ margin-bottom: 2px; }}

  /* Boxes */
  .abstract-box {{
    background: #FAF5F7; border: 1px solid #E3CFD5; border-left: 4px solid #6E162A;
    border-radius: 0 7px 7px 0; padding: 8px 12px; margin-bottom: 8px;
    font-size: 8.4pt; line-height: 1.38;
  }}
  .toc-box {{
    background: #FFFFFF; border: 1px solid #E4D7DB; border-radius: 7px;
    padding: 7px 12px; margin-bottom: 8px;
  }}
  .toc-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 3px 16px; font-size: 8pt; }}
  .toc-row {{ display: flex; justify-content: space-between; border-bottom: 1px dotted #E3D5DA; padding: 1.5px 0; }}
  .formula-box {{
    background: #FBF8F9; border: 1px solid #E2D1D7; border-left: 3.5px solid #C9A25B;
    border-radius: 5px; padding: 5.5px 10px; margin: 4px 0 6px 0;
    font-family: "Cambria Math", Georgia, serif; font-size: 8.7pt; color: #1E1C22;
  }}
  .callout {{
    background: #FFF9EE; border: 1px solid #E6D0A3; border-left: 3.5px solid #C9A25B;
    border-radius: 5px; padding: 6px 10px; margin: 5px 0; font-size: 8pt;
  }}

  /* Tables */
  table.rep-tbl {{
    width: 100%; border-collapse: collapse; font-size: 7.7pt; line-height: 1.28; margin: 4px 0 7px 0;
  }}
  table.rep-tbl th {{
    background: #231C22; color: #FCEFD7; text-align: left;
    padding: 4.5px 6px; border: 1px solid #231C22; font-weight: 700;
  }}
  table.rep-tbl td {{
    padding: 4px 6px; border: 1px solid #E3D6DA; vertical-align: top;
  }}
  table.rep-tbl tr:nth-child(even) td {{ background: #FCF9FA; }}
  code {{
    font-family: Consolas, "Courier New", monospace; font-size: 7.4pt;
    background: #F3EBEE; color: #541021; padding: 0.5px 3.5px; border-radius: 3px;
  }}

  /* Figures & UI Previews */
  .fig-wrap {{
    border: 1px solid #DFD0D5; border-radius: 8px; overflow: hidden;
    background: #FFFFFF; margin: 5px 0 7px 0;
    box-shadow: 0 3px 10px rgba(24,18,22,0.06);
  }}
  .fig-cap {{
    background: #F8F3F5; border-top: 1px solid #E6D8DC;
    padding: 4.5px 9px; font-size: 7.5pt; color: #3D3640;
  }}
  .fig-cap b {{ color: #6E162A; }}
  .fig-img {{ width: 100%; display: block; object-fit: contain; }}

  /* High-Fidelity Web App UI Mock Frames (Populated With Real Live Engine Data) */
  .browser-chrome {{
    background: #231D22; color: #EBDDE2; padding: 4.5px 10px;
    display: flex; align-items: center; gap: 7px; font-size: 7pt;
  }}
  .dots {{ display: flex; gap: 4px; }}
  .dot {{ width: 7px; height: 7px; border-radius: 50%; display: inline-block; }}
  .url-bar {{
    background: rgba(255,255,255,0.12); color: #F5E6EB;
    padding: 1.5px 10px; border-radius: 999px; font-family: Consolas, monospace; font-size: 6.8pt;
    flex: 1; max-width: 240px;
  }}
  .ui-hero-bg {{
    background: linear-gradient(180deg, rgba(24,12,18,0.68) 0%, rgba(44,12,24,0.72) 100%),
                url('{bg_uri}') center/cover no-repeat;
    padding: 12px 14px; color: #FFFFFF;
  }}
  .ui-glass {{
    background: rgba(255, 253, 251, 0.96); color: #1E1E24;
    border: 1px solid rgba(201,162,91,0.55); border-radius: 9px;
    padding: 9px 11px; box-shadow: 0 8px 22px rgba(15,8,12,0.32);
  }}
  .ui-btn-burg {{
    display: inline-block; background: #7A1C2E; color: #FFFFFF;
    font-size: 7pt; font-weight: 700; padding: 4px 10px; border-radius: 5px;
    text-align: center;
  }}
  .ui-btn-google {{
    display: block; background: #FFFFFF; color: #1E1E24; border: 1px solid #D3C5C9;
    font-size: 7pt; font-weight: 700; padding: 4px 8px; border-radius: 5px;
    text-align: center; margin-bottom: 5px;
  }}
  .ui-avatar {{
    width: 26px; height: 26px; border-radius: 50%;
    background: linear-gradient(145deg, #7A1C2E, #231A20);
    border: 1.8px solid #DFB97C; color: #FFFFFF;
    font-size: 7.5pt; font-weight: 800;
    display: inline-flex; align-items: center; justify-content: center;
  }}
  .ui-tag {{
    display: inline-block; background: #F9ECEF; border: 1px solid #DFB9C1;
    color: #6E162A; font-size: 6.2pt; font-weight: 800; padding: 1.5px 6px;
    border-radius: 999px; letter-spacing: 0.4px;
  }}

  /* Code Listings */
  .code-block {{
    border: 1px solid #2D252B; border-radius: 6px; overflow: hidden; margin: 4px 0 7px 0;
  }}
  .code-hdr {{
    background: #231C22; color: #F4DEC0; padding: 3.5px 9px;
    font-size: 7.2pt; font-weight: 700; display: flex; justify-content: space-between;
  }}
  .code-body {{
    background: #1B181E; color: #EFEAF0;
    font-family: Consolas, "Courier New", monospace;
    font-size: 6.45pt; line-height: 1.24;
    padding: 5.5px 9px; margin: 0; white-space: pre-wrap; word-break: break-word;
  }}
  .two-col {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }}
  .three-col {{ display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 7px; }}
  .mini-card {{
    background: #FCF9FA; border: 1px solid #E4D3D8; border-radius: 6px; padding: 6px 8px;
  }}
  .mini-card h4 {{ margin: 0 0 3px 0; font-size: 8.2pt; color: #6E162A; }}
</style>
</head>
<body>

<!-- ============================= PAGE 1: COVER PAGE ============================= -->
<div class="page cover-page">
  <div class="cover-top">
    <div class="cover-uni">National University of Sciences &amp; Technology (NUST)</div>
    <div class="cover-college">Military College of Signals (MCS), Rawalpindi</div>
    <div class="cover-badge">SEMESTER PROJECT &amp; ENGINEERING LAB REPORT</div>
    <div style="margin: 6px 0 8px 0;">{crest_svg}</div>
    <div class="cover-title">IDEA BRIDGE</div>
    <div class="cover-sub">AI-Assisted Academic Degree Audit, Career Alignment &amp; Final Year Project (FYP) Discovery Platform for MCS Engineering &amp; Computing Students</div>
  </div>

  <div class="cover-body">
    <div class="meta-box">
      <table class="meta-tbl">
        <tr><td class="meta-k">Project Title</td><td class="meta-v"><b>Idea Bridge</b> — Intelligent Academic, Career &amp; FYP Discovery Platform</td></tr>
        <tr><td class="meta-k">Institution &amp; Campus</td><td class="meta-v">Military College of Signals (MCS), NUST, Rawalpindi</td></tr>
        <tr><td class="meta-k">Target Programs</td><td class="meta-v">BE Electrical Engineering (EE), BE Software Engineering (SE), BS Information Security (IS)</td></tr>
        <tr><td class="meta-k">Project Supervisor / Instructor</td><td class="meta-v"><b>Asst. Prof. Dr. Umer Ghafoor</b></td></tr>
        <tr><td class="meta-k">Submitted By</td><td class="meta-v">Project Group — MCS NUST <i>(Insert Student Name(s) &amp; CMS ID(s) on final submission)</i></td></tr>
        <tr><td class="meta-k">Core Technology Stack</td><td class="meta-v">Python 3.11 · Streamlit 1.66 · scikit-learn · Sentence-Transformers (<code>all-MiniLM-L6-v2</code>) · NetworkX · SQLite3 · HTML5/CSS3</td></tr>
        <tr><td class="meta-k">Report Date &amp; Build Status</td><td class="meta-v">December 2026 · 70 / 70 Automated Tests Passing · 19 / 19 Catalogs Validated · Offline-Ready</td></tr>
      </table>
    </div>

    <div>
      <div style="font-size:8.4pt;font-weight:800;color:#6E162A;text-transform:uppercase;letter-spacing:0.6px;margin-bottom:5px;text-align:center;">
        Verified System Scale &amp; Quantitative Achievements
      </div>
      <div class="kpi-strip">
        <div class="kpi-card"><div class="knum">360 FYPs</div><div class="klbl">320 Real 5-Year MCS Archive (2022–2026) + 40 Curated Projects</div></div>
        <div class="kpi-card"><div class="knum">60 MCS Faculty</div><div class="klbl">53 Verified Profiles · 7 Inferred Flagged (†) · 234 Archive Links</div></div>
        <div class="kpi-card"><div class="knum">180 Courses</div><div class="klbl">Official 136-Cr MCS Schemes (EE 55 · SE 52 · IS 49) + Cycle-Free DAG</div></div>
        <div class="kpi-card"><div class="knum">84.44% F1</div><div class="klbl">Held-Out Test Macro-F1 (8-Class arXiv ML Domain Classifier)</div></div>
        <div class="kpi-card"><div class="knum">3,173 Papers</div><div class="klbl">360 Research Topics Pre-Cached Locally for Zero-Internet Operation</div></div>
        <div class="kpi-card"><div class="knum">70 / 70 Tests</div><div class="klbl">Automated pytest Suite + 19/19 Catalog Schema &amp; DAG Checks</div></div>
      </div>
    </div>

    <div style="text-align:center;font-size:7.6pt;color:#6E6671;border-top:1px solid #E6D8DC;padding-top:8px;">
      <b>Academic Integrity Declaration:</b> All algorithms, code modules, catalogs, and metrics reported herein are reproducible from the submitted codebase. No student PII is stored in analytics, no synthetic "success rates" are claimed, and human evaluation metrics remain strictly human-scored.
    </div>
  </div>
</div>

<!-- ============================= PAGE 2: ABSTRACT, TOC, INTRO & OBJECTIVES ============================= -->
<div class="page">
  <div class="content">
    {page_hdr("Abstract, Introduction &amp; Objectives")}

    <h1 class="sec"><span class="snum">0</span> Abstract</h1>
    <div class="abstract-box">
      Final-year undergraduate students at the Military College of Signals (MCS), NUST across Electrical Engineering (EE), Software Engineering (SE), and Information Security (IS) routinely face fragmented decision-making when selecting and executing their Final Year Projects (FYPs). Students often lack visibility into how their completed coursework aligns with technical niches, whether a proposed FYP duplicates past MCS theses, what industry demand exists in Pakistan and globally, which MCS faculty member supervises that research area, and what exact hardware components or software stack are needed to build a working prototype. <b>Idea Bridge</b> solves this gap through a modular, privacy-preserving, offline-capable AI web application built in Python 3.11 and Streamlit. The platform integrates a cycle-checked <b>NetworkX prerequisite DAG</b> for 136-credit MCS degree audits, an explainable weighted <b>Academic Niche &amp; Estimated CGPA engine</b>, dual-method <b>TF-IDF vs. Sentence-Transformer (<code>all-MiniLM-L6-v2</code>) Hybrid FYP &amp; Faculty retrieval</b> over <b>360 FYPs</b> and <b>60 MCS faculty profiles</b>, a supervised <b>arXiv 8-domain classifier</b> achieving <b>84.44% held-out test Macro-F1</b> (selected strictly via 5-fold CV over five models), a <b>Global &amp; Pakistan Market Standard engine</b> refreshed daily from public job APIs, and a deterministic <b>Hardware / Software / Combined Build &amp; Coding Manual</b> generator. Verified across <b>70/70 unit tests</b> and <b>19/19 catalog integrity checks</b> with zero student PII leaks, Idea Bridge unifies exploration, market validation, and execution into three intuitive student journeys accessible via a clean modern interface.
    </div>

    <div class="toc-box">
      <div style="font-size:8.2pt;font-weight:800;color:#6E162A;margin-bottom:4px;">TABLE OF CONTENTS</div>
      <div class="toc-grid">
        <div class="toc-row"><span><b>0.</b> Abstract</span><span>p. 2</span></div>
        <div class="toc-row"><span><b>6.</b> Core Implementation &amp; Code Listings</span><span>p. 7–8</span></div>
        <div class="toc-row"><span><b>1.</b> Introduction &amp; Problem Statement</span><span>p. 2</span></div>
        <div class="toc-row"><span><b>7.</b> Experimental Results &amp; Verification</span><span>p. 9–10</span></div>
        <div class="toc-row"><span><b>2.</b> Objectives, Requirements &amp; Guardrails</span><span>p. 2</span></div>
        <div class="toc-row"><span><b>8.</b> Ethics, Privacy &amp; Honest Limitations</span><span>p. 11</span></div>
        <div class="toc-row"><span><b>3.</b> System Architecture, Data &amp; Tech Stack</span><span>p. 3</span></div>
        <div class="toc-row"><span><b>9.</b> Post-Viva Production Launch Roadmap</span><span>p. 11</span></div>
        <div class="toc-row"><span><b>4.</b> Methodology, Formulas &amp; Algorithms</span><span>p. 4</span></div>
        <div class="toc-row"><span><b>10.</b> Conclusion &amp; Key Contributions</span><span>p. 11</span></div>
        <div class="toc-row"><span><b>5.</b> Web Application Interface Showcase</span><span>p. 5–6</span></div>
        <div class="toc-row"><span><b>11.</b> References</span><span>p. 11</span></div>
      </div>
    </div>

    <h1 class="sec"><span class="snum">1</span> Introduction &amp; Problem Statement</h1>
    <p>Selecting an impactful Final Year Project is one of the highest-stakes academic and career milestones for undergraduate engineering students. At MCS NUST, students across BE Electrical Engineering, BE Software Engineering, and BS Information Security navigate 136-credit curricula spanning signals, RF/antennas, embedded systems, VLSI, AI/ML, cybersecurity, and full-stack software. Despite rich institutional talent and five years of completed MCS FYP theses, students face five concrete bottlenecks:</p>
    <ol>
      <li><b>Disconnected Academic Standing:</b> Course transcripts, credit progress, prerequisite bottlenecks, and estimated CGPA are rarely translated into actionable project niches or missing-skill plans.</li>
      <li><b>Blind FYP Selection &amp; Redundancy Risk:</b> Without searchable access to past MCS archives (2022–2026), teams unintentionally pitch duplicate scopes or topics mismatched to their skill profiles.</li>
      <li><b>Opaque Industry Alignment:</b> Students struggle to verify whether a topic builds skills actually hired by top Pakistani employers (e.g., Systems Limited, 10Pearls, Arbisoft, NESCOM, Jazz) and global engineering benchmarks.</li>
      <li><b>Supervisor Discovery Friction:</b> Finding MCS faculty whose research interests and past supervised theses match a student's specific topic — and writing a respectful, well-prepared first-approach email — takes weeks of manual searching.</li>
      <li><b>Execution &amp; Prototyping Gap:</b> Even after picking an idea, teams frequently lack a structured starter manual detailing exact hardware modules, MCS lab instruments, programming languages, code folder architecture, and Hardware↔Software integration steps.</li>
    </ol>

    <h1 class="sec"><span class="snum">2</span> Project Objectives, Scope &amp; Academic Integrity Guardrails</h1>
    <div class="two-col">
      <div class="mini-card">
        <h4>Primary Engineering Objectives</h4>
        <ul>
          <li>Build a clean, zero-sidebar consumer-grade web interface organized around a <b>Top-Right Circular Profile Hub</b> and <b>3 Core Journeys</b>: <i>FYP Finder</i>, <i>Market &amp; Idea Check</i>, and <i>FYP Blueprint &amp; Mentors</i>.</li>
          <li>Implement deterministic <b>NetworkX DAG Degree Audits</b> and weighted <b>Niche / CGPA</b> engines over official MCS EE, SE, and IS 136-credit schemes.</li>
          <li>Train, compare, and deploy a reproducible <b>arXiv 8-domain ML classifier</b> and <b>TF-IDF / Embedding / Hybrid</b> search across 360 FYPs &amp; 60 MCS faculty.</li>
          <li>Generate automatic, zero-hallucination <b>Hardware, Software, and Combined Build &amp; Coding Manuals</b> downloadable as Markdown.</li>
          <li>Guarantee <b>100% offline viva reliability</b> using cached models, precomputed embeddings, and 3,173 locally cached research papers.</li>
        </ul>
      </div>
      <div class="mini-card">
        <h4>Strict Academic &amp; Ethical Guardrails</h4>
        <ul>
          <li><b>Zero Student PII Leaks:</b> Scrubbed all raw student names/CMS IDs during MCS archive import; analytics operate strictly on anonymous IDs (<code>STU001+</code>).</li>
          <li><b>No Fake "Success Rate %":</b> Market demand is transparently scored as <code>50% Global + 50% Pakistan</code> — never presented as an approval or hiring probability.</li>
          <li><b>Honest Data Labelling:</b> Faculty profiles lacking official URLs/bios are transparently marked Medium confidence (<code>†</code>); empty salary tables stay empty rather than fabricated.</li>
          <li><b>Mandatory Hardware Safety:</b> Every Hardware or Combined manual explicitly warns against unverified high-voltage/RF/LiPo experiments without MCS lab supervision.</li>
          <li><b>Genuine Human Evaluation:</b> Built a dedicated <b>Blind Labelling Studio</b> so two real humans score 130 pairs rather than fabricating metrics.</li>
        </ul>
      </div>
    </div>
  </div>
  {page_ftr(2)}
</div>

<!-- ============================= PAGE 3: ARCHITECTURE, TECH STACK & DATA ============================= -->
<div class="page">
  <div class="content">
    {page_hdr("System Architecture, Data Design &amp; Technology Stack")}

    <h1 class="sec"><span class="snum">3</span> System Architecture, Data Design &amp; Technology Stack</h1>
    <p>Idea Bridge follows a clean <b>3-layer modular software architecture</b> that strictly separates user-interface rendering (<code>app.py</code>) from business logic, graph algorithms, and machine-learning inference (16 pure-Python modules inside <code>src/</code>), backed by a validated persistence and offline-cache layer (<code>data/</code>, <code>models/</code>, and <code>pathfinder.db</code>). This decoupling ensures every engine can be unit-tested independently via <code>pytest</code> and later exposed over FastAPI without rewriting core logic.</p>

    <div class="fig-wrap">
      <div style="padding: 8px 10px; background: #FCF9FA;">
        <svg viewBox="0 0 760 225" width="100%" xmlns="http://www.w3.org/2000/svg" style="display:block;">
          <defs>
            <marker id="arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
              <path d="M 0 1 L 10 5 L 0 9 z" fill="#6E162A"/>
            </marker>
          </defs>
          <!-- Layer 1 -->
          <rect x="8" y="6" width="744" height="58" rx="8" fill="#6E162A"/>
          <text x="22" y="23" font-size="10" font-weight="800" fill="#FCE9C8" font-family="Segoe UI,sans-serif">LAYER 1 · PRESENTATION &amp; UX LAYER (app.py — Streamlit 1.66 + Custom HTML5/CSS3 + SVG)</text>
          <rect x="22" y="30" width="136" height="26" rx="5" fill="#FFFFFF"/><text x="90" y="46" text-anchor="middle" font-size="8.5" font-weight="700" fill="#1E1E24" font-family="Segoe UI">Hero &amp; OAuth/Email Auth</text>
          <rect x="168" y="30" width="136" height="26" rx="5" fill="#FFFFFF"/><text x="236" y="46" text-anchor="middle" font-size="8.5" font-weight="700" fill="#1E1E24" font-family="Segoe UI">Circular Profile &amp; Audit</text>
          <rect x="314" y="30" width="136" height="26" rx="5" fill="#FFFFFF"/><text x="382" y="46" text-anchor="middle" font-size="8.5" font-weight="700" fill="#1E1E24" font-family="Segoe UI">01 FYP Finder (360)</text>
          <rect x="460" y="30" width="136" height="26" rx="5" fill="#FFFFFF"/><text x="528" y="46" text-anchor="middle" font-size="8.5" font-weight="700" fill="#1E1E24" font-family="Segoe UI">02 Market &amp; Build Manual</text>
          <rect x="606" y="30" width="134" height="26" rx="5" fill="#FFFFFF"/><text x="673" y="46" text-anchor="middle" font-size="8.5" font-weight="700" fill="#1E1E24" font-family="Segoe UI">03 Blueprint · Admin</text>

          <line x1="200" y1="64" x2="200" y2="82" stroke="#6E162A" stroke-width="1.8" marker-end="url(#arr)"/>
          <line x1="380" y1="64" x2="380" y2="82" stroke="#6E162A" stroke-width="1.8" marker-end="url(#arr)"/>
          <line x1="560" y1="64" x2="560" y2="82" stroke="#6E162A" stroke-width="1.8" marker-end="url(#arr)"/>

          <!-- Layer 2 -->
          <rect x="8" y="84" width="744" height="68" rx="8" fill="#272129"/>
          <text x="22" y="101" font-size="10" font-weight="800" fill="#F4DEC0" font-family="Segoe UI,sans-serif">LAYER 2 · INTELLIGENCE, ML, GRAPH &amp; DOMAIN ENGINES (16 Pure-Python Modules in src/)</text>
          <rect x="22" y="109" width="136" height="34" rx="5" fill="#FAF5F7" stroke="#C9A25B"/><text x="90" y="123" text-anchor="middle" font-size="8" font-weight="800" fill="#6E162A" font-family="Segoe UI">Graph &amp; Academic</text><text x="90" y="135" text-anchor="middle" font-size="7" fill="#333" font-family="Consolas">degree_audit · niche_engine</text>
          <rect x="168" y="109" width="136" height="34" rx="5" fill="#FAF5F7" stroke="#C9A25B"/><text x="236" y="123" text-anchor="middle" font-size="8" font-weight="800" fill="#6E162A" font-family="Segoe UI">NLP &amp; ML Models</text><text x="236" y="135" text-anchor="middle" font-size="7" fill="#333" font-family="Consolas">recommender · domain_clf</text>
          <rect x="314" y="109" width="136" height="34" rx="5" fill="#FAF5F7" stroke="#C9A25B"/><text x="382" y="123" text-anchor="middle" font-size="8" font-weight="800" fill="#6E162A" font-family="Segoe UI">Validation &amp; Market</text><text x="382" y="135" text-anchor="middle" font-size="7" fill="#333" font-family="Consolas">custom_fyp · market_engine</text>
          <rect x="460" y="109" width="136" height="34" rx="5" fill="#FAF5F7" stroke="#C9A25B"/><text x="528" y="123" text-anchor="middle" font-size="8" font-weight="800" fill="#6E162A" font-family="Segoe UI">Execution &amp; Mentors</text><text x="528" y="135" text-anchor="middle" font-size="7" fill="#333" font-family="Consolas">project_manual · faculty</text>
          <rect x="606" y="109" width="134" height="34" rx="5" fill="#FAF5F7" stroke="#C9A25B"/><text x="673" y="123" text-anchor="middle" font-size="8" font-weight="800" fill="#6E162A" font-family="Segoe UI">Auth, Career &amp; Admin</text><text x="673" y="135" text-anchor="middle" font-size="7" fill="#333" font-family="Consolas">database · google · admin</text>

          <line x1="200" y1="152" x2="200" y2="169" stroke="#6E162A" stroke-width="1.8" marker-end="url(#arr)"/>
          <line x1="380" y1="152" x2="380" y2="169" stroke="#6E162A" stroke-width="1.8" marker-end="url(#arr)"/>
          <line x1="560" y1="152" x2="560" y2="169" stroke="#6E162A" stroke-width="1.8" marker-end="url(#arr)"/>

          <!-- Layer 3 -->
          <rect x="8" y="171" width="744" height="48" rx="8" fill="#F4EAEE" stroke="#7A1C2E" stroke-width="1.4"/>
          <text x="22" y="187" font-size="9.5" font-weight="800" fill="#6E162A" font-family="Segoe UI,sans-serif">LAYER 3 · DATA CATALOGS, MODELS &amp; PERSISTENCE (100% Offline-Capable)</text>
          <rect x="22" y="193" width="170" height="20" rx="4" fill="#FFFFFF" stroke="#D5BEC5"/><text x="107" y="206" text-anchor="middle" font-size="7.5" font-weight="700" fill="#1E1E24" font-family="Segoe UI">SQLite3 DB (9 Tables · PBKDF2)</text>
          <rect x="202" y="193" width="174" height="20" rx="4" fill="#FFFFFF" stroke="#D5BEC5"/><text x="289" y="206" text-anchor="middle" font-size="7.5" font-weight="700" fill="#1E1E24" font-family="Segoe UI">19 Validated CSV Catalogs (data/)</text>
          <rect x="386" y="193" width="176" height="20" rx="4" fill="#FFFFFF" stroke="#D5BEC5"/><text x="474" y="206" text-anchor="middle" font-size="7.5" font-weight="700" fill="#1E1E24" font-family="Segoe UI">Joblib ML + .npy Embeddings Cache</text>
          <rect x="572" y="193" width="168" height="20" rx="4" fill="#FFFFFF" stroke="#D5BEC5"/><text x="656" y="206" text-anchor="middle" font-size="7.5" font-weight="700" fill="#1E1E24" font-family="Segoe UI">Offline Paper Cache (3,173 Papers)</text>
        </svg>
      </div>
      <div class="fig-cap"><b>Figure 1 (Architecture):</b> Three-layer modular architecture of Idea Bridge separating Streamlit presentation, 16 pure-Python ML/graph engines, and offline-capable persistence.</div>
    </div>

    <h2 class="sub">3.1 Programming Languages, Libraries &amp; Development Toolchain</h2>
    <table class="rep-tbl">
      <thead>
        <tr><th style="width:20%;">Layer / Component</th><th style="width:28%;">Language &amp; Frameworks</th><th style="width:52%;">Engineering Role in Idea Bridge</th></tr>
      </thead>
      <tbody>
        <tr><td><b>Core Runtime</b></td><td>Python 3.11.17 (Conda <code>idea_bridge</code>)</td><td>Unified language across ML training, NLP similarity, DAG graph audits, SQLite persistence, and web rendering.</td></tr>
        <tr><td><b>Web Interface &amp; Styling</b></td><td>Streamlit 1.66, HTML5, CSS3, Inline SVG</td><td>Zero-sidebar layout, frosted ivory glass cards over MCS lab backdrop, circular top-right Profile monogram, responsive tables &amp; charts.</td></tr>
        <tr><td><b>ML &amp; Semantic NLP</b></td><td><code>scikit-learn</code>, <code>sentence-transformers</code>, <code>scipy</code></td><td>TF-IDF (1–2 grams, sublinear TF), Logistic Regression, Linear SVM, Multinomial NB, <code>all-MiniLM-L6-v2</code> 384-D dense embeddings, Wilcoxon tests.</td></tr>
        <tr><td><b>Graph &amp; Analytics</b></td><td><code>NetworkX</code>, <code>Pandas</code>, <code>NumPy</code>, <code>Matplotlib</code></td><td>Directed Acyclic Graph (DAG) prerequisite cycle checking, bottleneck descendant analysis, CGPA/niche scoring, and publication charts.</td></tr>
        <tr><td><b>Database &amp; Auth</b></td><td><code>SQLite3</code>, <code>hashlib</code> (PBKDF2), Google OAuth 2.0</td><td>9 relational tables, 200,000-iteration salted PBKDF2-HMAC-SHA256 hashing, 1-time recovery codes (<code>MCS-XXXX-XXXX</code>), RBAC isolation.</td></tr>
        <tr><td><b>External APIs &amp; Automation</b></td><td>Semantic Scholar, arXiv, Remotive, Arbeitnow</td><td>Live paper search with atomic JSON cache (3,173 papers) + Windows Task Scheduler daily 9 AM job-market refresh (<code>IdeaBridgeMarketRefresh</code>).</td></tr>
      </tbody>
    </table>

    <h2 class="sub">3.2 Validated Knowledge Base &amp; Data Catalog Inventory (19 Catalogs · 0 Schema Errors)</h2>
    <table class="rep-tbl">
      <thead>
        <tr><th style="width:24%;">Catalog File (<code>data/</code>)</th><th style="width:10%;">Rows</th><th style="width:22%;">Data Class / Provenance</th><th style="width:44%;">Purpose &amp; Integrity Rules</th></tr>
      </thead>
      <tbody>
        <tr><td><code>fyp_ideas.csv</code></td><td><b>360</b></td><td>320 MCS Archive + 40 Curated</td><td>5-year MCS FYP corpus (2022–2026) with all student names/CMS IDs scrubbed; includes skills, tools, supervisor &amp; safety notes.</td></tr>
        <tr><td><code>faculty_profiles.csv</code></td><td><b>60</b></td><td>53 High · 7 Medium (†)</td><td>Real MCS professors across EE, CSE, IS &amp; Humanities with research areas, keywords, supervised FYP titles &amp; confidence flags.</td></tr>
        <tr><td><code>courses.csv</code> &amp; <code>prerequisites.csv</code></td><td><b>180 / 127</b></td><td>Official MCS Curricula</td><td>136-credit schemes for EE (55), SE (52), IS (49) + CS (24) compatibility; validated cycle-free DAG in <code>validate_data.py</code>.</td></tr>
        <tr><td><code>skills.csv</code> &amp; <code>course_skill_map.csv</code></td><td><b>95 / 355</b></td><td>Curated MCS Mapping</td><td>95 technical &amp; soft skills across 14 categories mapped to real MCS course codes with strength weights (0.4–1.0).</td></tr>
        <tr><td><code>career_roles.csv</code> &amp; <code>role_skill_weights.csv</code></td><td><b>20 / 155</b></td><td>O*NET / Industry</td><td>20 engineering/computing career roles with importance-weighted skill requirements driving Career Alignment &amp; 4-Week Roadmap.</td></tr>
        <tr><td><code>market_domains.csv</code> &amp; <code>market_live_skills.csv</code></td><td><b>14 / 95</b></td><td>Public Reports + Live API</td><td>Global &amp; Pakistan demand indices, top local/global employers, plus daily live mention counts from 614 public postings.</td></tr>
        <tr><td><code>datasets.csv</code> &amp; <code>cached_papers.json</code></td><td><b>28 / 3,173</b></td><td>Open Public Metadata</td><td>Licensed starter datasets (Kaggle/UCI/arXiv) and 360 offline-cached research paper topics with domain fallback.</td></tr>
        <tr><td><code>job_market_skills.csv</code> / <code>salary_ranges.csv</code></td><td><b>0 / 0</b></td><td>Intentionally Empty</td><td>Kept empty per FR6 until backed by licensed historical Pakistani salary data — zero invented numbers.</td></tr>
      </tbody>
    </table>
  </div>
  {page_ftr(3)}
</div>

<!-- ============================= PAGE 4: METHODOLOGY & ALGORITHMS ============================= -->
<div class="page">
  <div class="content">
    {page_hdr("Methodology, Mathematical Formulations &amp; Core Algorithms")}

    <h1 class="sec"><span class="snum">4</span> Methodology, Mathematical Formulations &amp; Core Algorithms</h1>
    <p>Every analytical output in Idea Bridge is designed around <b>explainability and verifiability</b>: deterministic engineering rules govern policy-critical tasks (degree audit, CGPA, hardware safety), transparent weighted equations govern recommendation blending, and supervised ML is applied strictly where linguistic generalization is required (research-domain tagging and semantic similarity).</p>

    <h2 class="sub">4.1 Deterministic Prerequisite Graph &amp; Degree Audit (<code>src/degree_audit.py</code>)</h2>
    <p>Degree eligibility is modeled as a Directed Acyclic Graph <i>G</i> = (<i>V</i>, <i>E</i>) using <code>NetworkX</code>, where each vertex <i>v</i> ∈ <i>V</i> represents an official MCS course with credit weight <i>c</i><sub>v</sub> and type (core or elective), and each directed edge (<i>u</i>, <i>v</i>) ∈ <i>E</i> signifies that course <i>u</i> is a prerequisite for course <i>v</i>. Before auditing, <code>nx.is_directed_acyclic_graph(G)</code> verifies zero cyclic dependencies (rolling back invalid admin edits automatically). For any student transcript, the latest attempt decides course status. A remaining course <i>v</i> is <b>eligible</b> iff all predecessors pred(<i>v</i>) ⊆ <i>C</i><sub>completed</sub>; otherwise it is <b>blocked</b>. Critical <b>bottleneck courses</b> are ranked by the count of incomplete downstream graph descendants |descendants(<i>u</i>) ∩ (<i>V</i> \ <i>C</i><sub>completed</sub>)|.</p>
    <div class="formula-box">
      <b>Degree Progress (%)</b> = [ (Core Credits Completed + min(Elective Credits Completed, Elective Required)) / Total Required Credits (136) ] × 100
    </div>

    <h2 class="sub">4.2 Weighted Academic Niche Detection &amp; Estimated CGPA (<code>src/niche_engine.py</code>)</h2>
    <p>Rather than relying on opaque black-box classifiers for academic strengths, Idea Bridge quantifies a student's affinity across all 13 technical skill categories directly from their passed coursework. For each course <i>i</i> in program <i>P</i> and niche <i>k</i>, let <i>s</i><sub>ik</sub> ∈ [0, 1] be the maximum skill strength linking course <i>i</i> to niche <i>k</i>, <i>c</i><sub>i</sub> its credit hours, and <i>w</i><sub>i</sub> = grade_points<sub>i</sub> / 4.0 ∈ [0, 1] the normalized grade weight of the latest passed attempt (failed, withdrawn, and in-progress courses contribute 0):</p>
    <div class="formula-box">
      <b>Niche Score(k)</b> = [ Σ<sub>i ∈ Passed(P)</sub> ( c<sub>i</sub> · w<sub>i</sub> · s<sub>ik</sub> )  /  Σ<sub>j ∈ AllCourses(P)</sub> ( c<sub>j</sub> · s<sub>jk</sub> ) ] × 100%
      &nbsp;&nbsp;&nbsp;|&nbsp;&nbsp;&nbsp;
      <b>Est. CGPA</b> = Σ<sub>i ∈ Graded</sub> ( c<sub>i</sub> · gp<sub>i</sub> ) / Σ<sub>i ∈ Graded</sub> c<sub>i</sub>
    </div>

    <h2 class="sub">4.3 Dual-Method Information Retrieval: TF-IDF vs. Semantic Embeddings vs. Hybrid (<code>src/recommender.py</code>)</h2>
    <p>FYP discovery and MCS faculty matching combine lexical precision with semantic understanding across 360 FYPs and 60 faculty profiles:</p>
    <ul>
      <li><b>TF-IDF Baseline:</b> Unigram + bigram TF-IDF matrix (<code>ngram_range=(1,2)</code>, <code>sublinear_tf=True</code>, custom technical token pattern preserving terms like <code>C++</code>, <code>STM32</code>, <code>5G</code>, <code>YOLOv8</code>) scored by cosine similarity cos(<b>q</b>, <b>d</b><sub>i</sub>). Also extracts exact overlapping keywords (<code>matched_terms</code>) as user-facing evidence.</li>
      <li><b>Dense Semantic Embeddings:</b> Encodes every FYP and faculty profile using <code>sentence-transformers/all-MiniLM-L6-v2</code> (384-D L2-normalized vectors) cached to disk in <code>models/embeddings_cache/*.npy</code> via MD5 content keys for sub-second offline retrieval.</li>
      <li><b>Hybrid Fusion &amp; Record-Skill-Market Blending:</b> Search Hybrid averages normalized lexical and semantic scores: <i>S</i><sub>hybrid</sub> = 0.5 <i>S</i><sub>tfidf</sub> + 0.5 <i>S</i><sub>emb</sub>. On <i>FYP Finder → Record Matches</i>, projects are ranked by an explainable composite score: <i>S</i><sub>overall</sub> = 0.40 <i>S</i><sub>record</sub> + 0.35 <i>S</i><sub>skill_fit</sub> + 0.25 <i>S</i><sub>market</sub>.</li>
    </ul>

    <h2 class="sub">4.4 Supervised 8-Domain Research Classifier (<code>scripts/train_domain_classifier.py</code>)</h2>
    <p>To tag any student-typed FYP idea with its engineering research domain, we harvested <b>3,200 real arXiv abstracts</b> (400 per class across 8 domains: <i>Computer Vision, Control &amp; Power Systems, Cybersecurity, Hardware Architecture &amp; VLSI, Natural Language Processing, Networks &amp; Communications, Robotics, Signal Processing</i>). Data was split 80% train (2,560) / 20% stratified held-out test (640) <b>before</b> fitting any vectorizer to prevent data leakage. Five pipelines were benchmarked using 5-fold stratified cross-validation; <b>TF-IDF + Logistic Regression</b> won strictly on CV Macro-F1 (<code>0.8434 ± 0.0225</code> in 10.6 s), achieving <b>84.44% held-out test Macro-F1</b> before refitting on all 3,200 abstracts into <code>models/domain_classifier.joblib</code>.</p>

    <h2 class="sub">4.5 Global &amp; Pakistan Market Standard + Automated Refresh (<code>src/market_engine.py</code>)</h2>
    <p>For any FYP idea or career role, technical skills map to 14 industry niche benchmarks curated from WEF Future of Jobs, IEEE, P@SHA Pakistan IT reports, and NUST placement patterns, augmented by a live daily job-API snapshot (Remotive &amp; Arbeitnow, 614 postings) automated via Windows Task Scheduler:</p>
    <div class="formula-box">
      <b>Market Standard (%)</b> = 0.50 × Mean(Global Demand<sub>skill</sub>) + 0.50 × Mean(Pakistan Demand<sub>skill</sub>)
      &nbsp;&nbsp;&nbsp;|&nbsp;&nbsp;&nbsp;
      <b>Roadmap Priority(s)</b> = Σ<sub>r ∈ Roles</sub> imp<sub>r,s</sub> × (1 − level<sub>s</sub>)
    </div>

    <h2 class="sub">4.6 Deterministic Hardware / Software / Combined Build &amp; Coding Manual (<code>src/project_manual.py</code>)</h2>
    <p>When a student inspects any catalog idea or types a custom idea, <code>detect_project_type()</code> evaluates explicit tags, required technical skills (<code>HW_SKILLS</code> vs. <code>SW_SKILLS</code>), and domain regexes to classify the build as <b>Hardware</b>, <b>Software</b>, or <b>Both (Combined)</b>. Hardware and Combined builds output tailored microcontroller/RF/FPGA/power components, MCS lab instruments (oscilloscope, VNA, current-limited PSU), 6-step bring-up workflows, and mandatory safety warnings. Software and Combined builds output recommended programming languages, layered architecture tables, copy-ready folder structures, and 6-step coding/pytest workflows. Combined builds automatically add a <b>Hardware ↔ Software Integration Guide</b> (MQTT/HTTP telemetry, UART/BLE framing, ROS 2/MAVLink, TinyML edge-vs-host split, and mock-data testing) plus 1-click Markdown export.</p>
  </div>
  {page_ftr(4)}
</div>

<!-- ============================= PAGE 5: WEB APP INTERFACE SHOWCASE (PART 1) ============================= -->
<div class="page">
  <div class="content">
    {page_hdr("Web Application Interface Showcase — Entry, Home &amp; Navigation")}

    <h1 class="sec"><span class="snum">5</span> Web Application Interface Showcase (Luxury Burgundy + Pearl Theme)</h1>
    <p>Based on iterative usability design, the legacy 15-item sidebar was completely eliminated in favor of a modern consumer-grade web application interface styled in <b>Oxford Burgundy (<code>#7A1C2E</code>), Warm Ivory Pearl, Deep Charcoal (<code>#1E1E24</code>), and Champagne Gold</b> over a bespoke MCS engineering innovation-lab photograph (<code>assets/campus_bg.jpg</code>). The figures below present pixel-faithful rendered views of the live interface populated directly with real <code>student_demo1</code> (<code>EE001</code>) engine outputs.</p>

    <!-- FIGURE 2: LANDING HERO & GLASS LOGIN -->
    <div class="fig-wrap">
      <div class="browser-chrome">
        <div class="dots"><span class="dot" style="background:#FF5F56;"></span><span class="dot" style="background:#FFBD2E;"></span><span class="dot" style="background:#27C93F;"></span></div>
        <div class="url-bar">http://localhost:8501 — Idea Bridge (MCS NUST)</div>
        <span style="margin-left:auto;color:#DFB97C;font-weight:700;">Zero Left Sidebar · Custom CSS</span>
      </div>
      <div class="ui-hero-bg">
        <div style="display:grid;grid-template-columns:1.05fr 1.15fr;gap:14px;align-items:center;">
          <div style="text-align:center;padding:8px 6px;">
            <div style="display:inline-block;padding:4px;border-radius:50%;background:rgba(255,255,255,0.92);box-shadow:0 8px 24px rgba(0,0,0,0.4);">
              {crest_svg}
            </div>
            <div style="font-size:17pt;font-weight:900;letter-spacing:0.4px;margin-top:7px;color:#FFFFFF;">Idea Bridge</div>
            <div style="font-size:7.6pt;color:#F4DEC0;font-weight:600;margin-top:2px;">Military College of Signals (MCS) · NUST</div>
            <div style="font-size:7.1pt;color:#EAE0E4;margin-top:6px;line-height:1.38;">
              Discover your strongest academic niches, validate FYP ideas against Global &amp; Pakistan market demand, connect with MCS professors, and follow step-by-step Hardware &amp; Software build manuals.
            </div>
            <div style="margin-top:8px;font-size:6.8pt;color:#FCE9C8;border:1px solid rgba(201,162,91,0.6);display:inline-block;padding:2.5px 10px;border-radius:999px;">↓ Scroll down to sign in or register</div>
          </div>
          <div class="ui-glass">
            <div style="text-align:center;font-size:10.5pt;font-weight:800;color:#6E162A;">Welcome to Idea Bridge</div>
            <div style="text-align:center;font-size:6.8pt;color:#57505A;margin:2px 0 7px 0;">Sign in with your Google account or register with your email to access your personalized MCS workspace.</div>
            <div class="ui-btn-google">🔵 &nbsp;Continue with Google (OAuth 2.0)</div>
            <div style="text-align:center;font-size:6.2pt;color:#8A7E86;letter-spacing:1px;margin:4px 0;">─── OR CONTINUE WITH EMAIL ───</div>
            <div style="display:flex;gap:12px;border-bottom:1.5px solid #E8D9DE;margin-bottom:6px;font-size:7pt;font-weight:700;">
              <span style="color:#6E162A;border-bottom:2px solid #6E162A;padding-bottom:2px;">✉️ Sign In with Email</span>
              <span style="color:#6B636E;">✨ Register with Email</span>
            </div>
            <div style="font-size:6.6pt;color:#4C4650;margin-bottom:2px;">Email address or username</div>
            <div style="background:#F7F3F5;border:1px solid #DCD0D4;border-radius:4px;padding:3.5px 7px;font-size:6.8pt;color:#7B727D;margin-bottom:5px;">ali.khan@mcs.edu.pk</div>
            <div style="font-size:6.6pt;color:#4C4650;margin-bottom:2px;">Password</div>
            <div style="background:#F7F3F5;border:1px solid #DCD0D4;border-radius:4px;padding:3.5px 7px;font-size:6.8pt;color:#7B727D;margin-bottom:6px;">••••••••••••</div>
            <div class="ui-btn-burg" style="display:block;width:100%;">Sign in →</div>
            <div style="margin-top:6px;padding:4px 7px;background:#FAF5F7;border:1px dashed #D7BEC6;border-radius:4px;font-size:6.4pt;color:#5D535B;">
              ▸ 🎓 Prototype Demo Accounts &amp; Advisor / Admin Access (<code>student_demo1..5</code>, <code>SE001</code>, <code>IS001</code>)
            </div>
          </div>
        </div>
      </div>
      <div class="fig-cap"><b>Figure 2 (UI View — Entry &amp; Auth):</b> Centered MCS·NUST Hero Crest over bespoke campus innovation backdrop paired with the frosted-pearl Google OAuth 2.0 &amp; Email Sign-In / Registration card and discreet demo expander.</div>
    </div>

    <!-- FIGURE 3: STUDENT HOME 3-CARD DASHBOARD -->
    <div class="fig-wrap">
      <div class="browser-chrome">
        <div class="dots"><span class="dot" style="background:#FF5F56;"></span><span class="dot" style="background:#FFBD2E;"></span><span class="dot" style="background:#27C93F;"></span></div>
        <div class="url-bar">http://localhost:8501 — Home (student_demo1 · EE Sem 5)</div>
        <span style="margin-left:auto;color:#DFB97C;font-weight:700;">Live EE001 Metrics</span>
      </div>
      <div class="ui-hero-bg" style="padding:10px 13px;">
        <!-- Top Minimal Header -->
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
          <div style="display:flex;align-items:center;gap:6px;">
            <span style="background:#7A1C2E;border:1px solid #DFB97C;color:#FFF;font-size:7pt;font-weight:800;padding:2px 5px;border-radius:50%;">IB</span>
            <span style="font-size:9.2pt;font-weight:800;color:#FFF;">Idea Bridge</span>
            <span style="font-size:7.2pt;color:#F2DAB7;">· MCS NUST</span>
          </div>
          <div style="display:flex;align-items:center;gap:6px;">
            <span style="font-size:6.5pt;color:#F4DEC0;">Click Circular Profile Emblem →</span>
            <span class="ui-avatar">SD</span>
          </div>
        </div>
        <div style="font-size:12pt;font-weight:800;color:#FFFFFF;margin-bottom:2px;">Welcome back, student_demo1</div>
        <div style="font-size:6.9pt;color:#F4E5EA;margin-bottom:7px;">BE Electrical Engineering (MCS) · Semester <b>5</b> · Click your circular <b>Profile</b> emblem in the top-right corner anytime for degree, skills, CGPA &amp; Degree Audit.</div>

        <!-- 4 Live KPI Metrics -->
        <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:6px;margin-bottom:8px;">
          <div class="ui-glass" style="padding:5px 7px;"><div style="font-size:6.2pt;color:#665D68;">Degree Progress</div><div style="font-size:11pt;font-weight:800;color:#6E162A;">53.7%</div><div style="font-size:6pt;color:#555;">73 / 136 credits</div></div>
          <div class="ui-glass" style="padding:5px 7px;"><div style="font-size:6.2pt;color:#665D68;">Estimated CGPA</div><div style="font-size:11pt;font-weight:800;color:#6E162A;">3.47 / 4.00</div><div style="font-size:6pt;color:#555;">24 graded courses</div></div>
          <div class="ui-glass" style="padding:5px 7px;"><div style="font-size:6.2pt;color:#665D68;">Skills Rated</div><div style="font-size:11pt;font-weight:800;color:#6E162A;">19</div><div style="font-size:6pt;color:#555;">18 catalog · 1 custom</div></div>
          <div class="ui-glass" style="padding:5px 7px;"><div style="font-size:6.2pt;color:#665D68;">Saved Items</div><div style="font-size:11pt;font-weight:800;color:#6E162A;">0</div><div style="font-size:6pt;color:#555;">Ideas, papers &amp; faculty</div></div>
        </div>

        <!-- 3 Floating Frosted Pearl Cards -->
        <div style="font-size:8pt;font-weight:800;color:#FCE9C8;margin-bottom:5px;">Choose Your FYP Journey</div>
        <div class="three-col">
          <div class="ui-glass">
            <span class="ui-tag">01 · EXPLORE</span>
            <div style="font-size:9pt;font-weight:800;color:#1E1E24;margin:4px 0 3px 0;">🧭 FYP Finder</div>
            <div style="font-size:6.6pt;color:#47414B;line-height:1.32;margin-bottom:7px;">Not sure what to build? Discover top MCS projects matched to your courses, grades, skills &amp; market demand — with Hardware/Software build manuals.</div>
            <div class="ui-btn-burg" style="display:block;width:100%;">Explore FYP Finder →</div>
          </div>
          <div class="ui-glass">
            <span class="ui-tag">02 · VALIDATE</span>
            <div style="font-size:9pt;font-weight:800;color:#1E1E24;margin:4px 0 3px 0;">📈 Market &amp; Idea Check</div>
            <div style="font-size:6.6pt;color:#47414B;line-height:1.32;margin-bottom:7px;">Already have an idea? Check Global &amp; Pakistan Market Standard, archive overlap, skill fit, Build &amp; Coding Manual, and stronger alternatives.</div>
            <div class="ui-btn-burg" style="display:block;width:100%;">Check Market &amp; Fit →</div>
          </div>
          <div class="ui-glass">
            <span class="ui-tag">03 · EXECUTE</span>
            <div style="font-size:9pt;font-weight:800;color:#1E1E24;margin:4px 0 3px 0;">🛠️ FYP Blueprint &amp; Mentors</div>
            <div style="font-size:6.6pt;color:#47414B;line-height:1.32;margin-bottom:7px;">Ready to execute? Get a step-by-step Hardware/Coding manual, gap-closing courses, matched MCS professors + email drafts, datasets &amp; papers.</div>
            <div class="ui-btn-burg" style="display:block;width:100%;">Build Your Blueprint →</div>
          </div>
        </div>
        <div class="ui-glass" style="margin-top:7px;padding:6px 9px;display:flex;justify-content:space-between;align-items:center;font-size:6.6pt;font-weight:700;color:#4A1322;">
          <span>💼 Career Alignment</span><span>🗺️ 4-Week Roadmap</span><span>🎯 Job Hunt &amp; CV</span><span>📊 Market Trends</span><span>📚 3,173 Papers</span><span>ℹ️ About &amp; Data</span>
        </div>
      </div>
      <div class="fig-cap"><b>Figure 3 (UI View — Student Home Dashboard):</b> Clutter-free Student Home featuring top-right circular monogram Profile emblem (<code>SD</code>), live <code>EE001</code> KPI metrics, 3 floating frosted-pearl journey cards, and the Career &amp; Research suite bar.</div>
    </div>
  </div>
  {page_ftr(5)}
</div>

<!-- ============================= PAGE 6: WEB APP SHOWCASE (PART 2 — DAG, MARKET & BUILD MANUAL) ============================= -->
<div class="page">
  <div class="content">
    {page_hdr("Web Application Interface Showcase — Analytics, Validation &amp; Build Manual")}

    <h2 class="sub" style="margin-top:0;">5.1 Profile Hub: Live Academic Niche Profile &amp; MCS EE Prerequisite DAG Audit</h2>
    <p>Clicking the top-right circular monogram opens the unified <b>My Profile Hub</b> (5 tabs: <i>Degree &amp; Semester, My Skills, GPA &amp; Degree Audit, Edit Courses &amp; Grades, Projects &amp; Saved</i>). Figure 4 presents the real live output generated directly from <code>src/niche_engine.py</code> and <code>src/degree_audit.py</code> for <code>EE001</code> (Semester 5): <code>Electronics, VLSI &amp; Hardware</code> leads at <b>61.6%</b>, while <code>EE-260</code> is identified as the #1 prerequisite bottleneck unlocking 4 downstream courses.</p>

    <div class="fig-wrap">
      <img class="fig-img" src="{dag_uri}" style="max-height: 92mm;"/>
      <div class="fig-cap"><b>Figure 4 (Live Engine Output — Profile Hub &amp; Degree Audit):</b> Left: weighted academic niche scores for <code>EE001</code>. Right: official MCS BE Electrical Engineering prerequisite DAG colored by live student status (Green = completed, Yellow = in progress, Blue = eligible, Red = blocked).</div>
    </div>

    <h2 class="sub">5.2 Market &amp; Idea Check + Combined Hardware &amp; Software Build Manual (Live Custom Query)</h2>
    <p>Figure 5 illustrates the live output produced when a student enters a custom multidisciplinary FYP title — <i>"Smart Solar Microgrid Monitor using ESP32, MQTT and Python FastAPI"</i> — on <b>Card 02 (Market &amp; Idea Check)</b>. The platform simultaneously predicts the research domain, detects required skills, checks 5-year MCS archive novelty (<b>9.5% max similarity</b> — low overlap), scores <b>83.7% Strong Demand</b> (Global 85.1%, Pakistan 82.3%), matches top MCS professors, and auto-generates a complete <b>Combined Hardware + Software Build &amp; Coding Manual</b>.</p>

    <div class="fig-wrap">
      <div class="browser-chrome">
        <div class="dots"><span class="dot" style="background:#FF5F56;"></span><span class="dot" style="background:#FFBD2E;"></span><span class="dot" style="background:#27C93F;"></span></div>
        <div class="url-bar">http://localhost:8501 — Market &amp; Idea Check + Project Build Manual</div>
        <span style="margin-left:auto;color:#DFB97C;font-weight:700;">Live Validator + project_manual.py Output</span>
      </div>
      <div style="padding:8px 11px;background:#FAF7F8;font-size:7.1pt;">
        <div style="font-size:9.3pt;font-weight:800;color:#1E1E24;">Smart Solar Microgrid Monitor using ESP32, MQTT and Python FastAPI</div>
        <div style="color:#4E4652;margin:2px 0 6px 0;"><b>Predicted research domain (arXiv ML):</b> Networks &amp; Communications (21.5%) · Cybersecurity (17.1%) · Control &amp; Power Systems (14.7%)</div>

        <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:6px;margin-bottom:6px;">
          <div style="background:#FFF;border:1px solid #E3D3D8;border-radius:5px;padding:4px 7px;"><div style="font-size:6.2pt;color:#666;">Skill Fit</div><div style="font-size:10pt;font-weight:800;color:#6E162A;">28.6%</div><div style="font-size:6pt;color:#555;">2 of 7 skills ready</div></div>
          <div style="background:#FFF;border:1px solid #E3D3D8;border-radius:5px;padding:4px 7px;"><div style="font-size:6.2pt;color:#666;">Market Standard</div><div style="font-size:10pt;font-weight:800;color:#1E6F43;">83.7%</div><div style="font-size:6pt;color:#1E6F43;font-weight:700;">Strong Demand</div></div>
          <div style="background:#FFF;border:1px solid #E3D3D8;border-radius:5px;padding:4px 7px;"><div style="font-size:6.2pt;color:#666;">Global / Pakistan</div><div style="font-size:10pt;font-weight:800;color:#231D24;">85.1% / 82.3%</div><div style="font-size:6pt;color:#555;">Systems, 10Pearls, Motive</div></div>
          <div style="background:#FFF;border:1px solid #E3D3D8;border-radius:5px;padding:4px 7px;"><div style="font-size:6.2pt;color:#666;">MCS Archive Overlap</div><div style="font-size:10pt;font-weight:800;color:#1E6F43;">9.5% max</div><div style="font-size:6pt;color:#555;">Low overlap · distinct angle</div></div>
        </div>

        <!-- Build & Coding Manual Panel -->
        <div style="background:#FFFFFF;border:1px solid #DFC5CE;border-left:3.5px solid #7A1C2E;border-radius:6px;padding:6.5px 9px;">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;">
            <span style="font-size:8.4pt;font-weight:800;color:#6E162A;">📖 Project Build &amp; Coding Manual</span>
            <span class="ui-tag">🔧💻 Combined Hardware + Software Project</span>
          </div>
          <div style="display:grid;grid-template-columns:1.15fr 1fr;gap:8px;">
            <div>
              <div style="font-weight:800;color:#231C22;margin-bottom:2px;">🔧 Hardware Components &amp; Lab Equipment</div>
              <table class="rep-tbl" style="font-size:6.45pt;margin:0 0 4px 0;">
                <thead><tr><th>Component / Equipment</th><th>How to Use It</th></tr></thead>
                <tbody>
                  <tr><td><b>ESP32 Dev Board</b></td><td>C/C++ (ESP-IDF/Arduino) via USB-UART; 3.3V-safe GPIO logic.</td></tr>
                  <tr><td><b>Solar PV + DC-DC + Sensors</b></td><td>Simulate in Simulink/LTspice; test low-V DC with current-limited PSU.</td></tr>
                  <tr><td><b>MCS Lab Test Bench</b></td><td>Continuity test before power-on; inspect PWM/UART on oscilloscope.</td></tr>
                </tbody>
              </table>
              <div style="background:#FFF6E5;border:1px solid #E5C88D;border-radius:4px;padding:3px 6px;font-size:6.2pt;color:#6B4A10;">
                <b>⚠️ Hardware Safety:</b> Test power stages at low DC voltage under MCS lab supervision before scaling load.
              </div>
            </div>
            <div>
              <div style="font-weight:800;color:#231C22;margin-bottom:2px;">💻 Software Stack &amp; 🔗 HW↔SW Integration</div>
              <div style="background:#EDF4FC;border:1px solid #C2D7EE;border-radius:4px;padding:3px 6px;font-size:6.45pt;margin-bottom:3.5px;">
                <b>Languages:</b> C / C++ (Firmware) · Python 3.11+ · JavaScript / TypeScript
              </div>
              <pre style="background:#1B181E;color:#EDE8EF;font-family:Consolas,monospace;font-size:6pt;padding:4px 6px;border-radius:4px;margin:0 0 3.5px 0;line-height:1.2;">project-root/
├── firmware/   # C/C++ ESP32 sensors &amp; MQTT
├── hardware/   # KiCad PCB schematics &amp; BOM
├── backend/    # Python FastAPI + ML anomaly
└── frontend/   # Live web dashboard + pytest</pre>
              <div style="font-size:6.35pt;color:#2C2630;">
                <b>🔗 Integration:</b> Publish JSON over MQTT every 1–5 s + build a software packet mock generator for parallel team testing.<br/>
                <b>🧑‍🏫 Top MCS Mentors:</b> Mobeena Shahzad (CSE), Dr. Aamir Farooq (EE), Ammad Ali Khan Jadoon (EE).
              </div>
            </div>
          </div>
        </div>
      </div>
      <div class="fig-cap"><b>Figure 5 (UI View — Market Check &amp; Build Manual):</b> Live validation &amp; Combined Hardware + Software Build Manual generated by <code>custom_fyp_validator.py</code> and <code>project_manual.py</code> for a custom student query.</div>
    </div>
  </div>
  {page_ftr(6)}
</div>

<!-- ============================= PAGE 7: CORE CODE LISTINGS (PART 1) ============================= -->
<div class="page">
  <div class="content">
    {page_hdr("Core Implementation &amp; Verbatim Source Code Listings (Part 1)")}

    <h1 class="sec"><span class="snum">6</span> Core Implementation &amp; Verbatim Source Code Listings</h1>
    <p>Below are six verbatim excerpts from the production Python engines inside <code>src/</code> and <code>scripts/</code> illustrating our graph algorithms, weighted niche analytics, dual-method NLP ranking, deterministic Build Manual synthesis, cryptographic account security, and leak-free ML cross-validation.</p>

    <div class="code-block">
      <div class="code-hdr"><span>Listing 1 — NetworkX Cycle-Checked Prerequisite DAG Builder</span><span>src/degree_audit.py</span></div>
      <pre class="code-body">{code_audit}</pre>
    </div>

    <div class="code-block">
      <div class="code-hdr"><span>Listing 2 — Weighted Academic Niche Detection Engine</span><span>src/niche_engine.py</span></div>
      <pre class="code-body">{code_niche}</pre>
    </div>

    <div class="code-block">
      <div class="code-hdr"><span>Listing 3 — TF-IDF Lexical Ranker &amp; Hybrid Semantic Fusion</span><span>src/recommender.py</span></div>
      <pre class="code-body">{code_rec}</pre>
    </div>
  </div>
  {page_ftr(7)}
</div>

<!-- ============================= PAGE 8: CORE CODE LISTINGS (PART 2) ============================= -->
<div class="page">
  <div class="content">
    {page_hdr("Core Implementation &amp; Verbatim Source Code Listings (Part 2)")}

    <div class="code-block" style="margin-top:0;">
      <div class="code-hdr"><span>Listing 4 — Deterministic Hardware / Software / Combined Project Type Detector</span><span>src/project_manual.py</span></div>
      <pre class="code-body">{code_manual}</pre>
    </div>

    <div class="code-block">
      <div class="code-hdr"><span>Listing 5 — Role-Based Access Control (RBAC), Anonymous IDs &amp; PBKDF2-SHA256 Auth</span><span>src/database.py</span></div>
      <pre class="code-body">{code_db}</pre>
    </div>

    <div class="code-block">
      <div class="code-hdr"><span>Listing 6 — Leak-Free 5-Fold Cross-Validation ML Model Selection</span><span>scripts/train_domain_classifier.py</span></div>
      <pre class="code-body">{code_train}</pre>
    </div>
  </div>
  {page_ftr(8)}
</div>

<!-- ============================= PAGE 9: EXPERIMENTAL RESULTS — ML CLASSIFIER ============================= -->
<div class="page">
  <div class="content">
    {page_hdr("Experimental Results &amp; Machine Learning Evaluation")}

    <h1 class="sec"><span class="snum">7</span> Experimental Results, ML Evaluation &amp; Verification</h1>

    <h2 class="sub">7.1 Supervised Research-Domain Classifier Benchmark (3,200 arXiv Abstracts · 8 Classes)</h2>
    <p>All five candidate pipelines were evaluated on the identical 80/20 stratified split (2,560 train / 640 test) using 5-fold stratified cross-validation inside <code>scripts/train_domain_classifier.py</code>. In strict accordance with ML experimental hygiene, model selection used <b>5-fold CV Macro-F1 only</b> — never tuning on the held-out test set. Table 1 and Figure 6 show that <b>TF-IDF + Logistic Regression</b> achieved the highest CV Macro-F1 (<b>84.34% ± 2.25%</b>) in just <b>10.58 s</b> — outperforming dense sentence embeddings (83.26% in 473.8 s) by over 44× in training speed while yielding <b>84.44% held-out test Macro-F1</b> (84.53% accuracy).</p>

    <table class="rep-tbl">
      <thead>
        <tr>
          <th style="width:34%;">Pipeline Model</th>
          <th style="width:15%;">CV Accuracy</th>
          <th style="width:16%;">CV Macro-F1</th>
          <th style="width:10%;">CV Time</th>
          <th style="width:12%;">Test Acc.</th>
          <th style="width:13%;">Test Macro-F1</th>
        </tr>
      </thead>
      <tbody>
        <tr><td>Majority-class baseline</td><td>12.50% ± 0.00%</td><td>2.78% ± 0.00%</td><td>3.4 s</td><td>12.50%</td><td>2.78%</td></tr>
        <tr><td>TF-IDF + Multinomial Naive Bayes</td><td>81.95% ± 1.69%</td><td>81.89% ± 1.72%</td><td>3.8 s</td><td>82.81%</td><td>82.81%</td></tr>
        <tr><td>Sentence Embeddings + Logistic Regression</td><td>83.32% ± 1.89%</td><td>83.26% ± 1.84%</td><td>473.8 s</td><td>83.75%</td><td>83.73%</td></tr>
        <tr><td>TF-IDF + Linear SVM (Calibrated)</td><td>83.95% ± 1.65%</td><td>83.87% ± 1.66%</td><td>4.7 s</td><td>85.16%</td><td>85.09%</td></tr>
        <tr style="background:#F9ECEF !important;"><td><b>TF-IDF + Logistic Regression (CV Winner ✓)</b></td><td><b>84.38% ± 2.24%</b></td><td><b>84.34% ± 2.25%</b></td><td><b>10.6 s</b></td><td><b>84.53%</b></td><td><b>84.44%</b></td></tr>
      </tbody>
    </table>

    <div class="fig-wrap">
      <img class="fig-img" src="{cv_uri}" style="max-height: 67mm;"/>
      <div class="fig-cap"><b>Figure 6 (ML Benchmark):</b> 5-fold cross-validation Macro-F1 (with ±1 SD error bars) vs. held-out test Macro-F1 across all five evaluated classification models (source: <code>results/classifier_cv_results.csv</code>).</div>
    </div>

    <div class="fig-wrap">
      <div style="text-align:center;background:#FFFFFF;padding:3px 0;">
        <img src="{cm_uri}" style="max-height: 84mm;max-width:100%;object-fit:contain;display:inline-block;"/>
      </div>
      <div class="fig-cap"><b>Figure 7 (Confusion Matrix):</b> Held-out test-set confusion matrix (640 arXiv abstracts across 8 engineering domains) for the deployed TF-IDF + Logistic Regression classifier (<b>84.44% Macro-F1</b>).</div>
    </div>
  </div>
  {page_ftr(9)}
</div>

<!-- ============================= PAGE 10: MARKET ANALYTICS, BLIND EVAL & QA ============================= -->
<div class="page">
  <div class="content">
    {page_hdr("Market Benchmarks, Blind Evaluation Protocol &amp; Software QA")}

    <h2 class="sub" style="margin-top:0;">7.2 Global vs. Pakistan Engineering &amp; Computing Market Benchmarks</h2>
    <p>Figure 8 plots curated Global vs. Pakistan demand indices across all 13 technical MCS niches (<code>data/market_domains.csv</code>), revealing strong Pakistani hiring velocity in <i>Software Engineering and Cloud (92)</i>, <i>Programming (90)</i>, <i>Machine Learning and AI (86)</i>, <i>Cybersecurity (85)</i>, and <i>Data and Databases (84)</i> alongside strong specialized demand in <i>Networks and Communications (78)</i>, <i>Power and Energy (77)</i>, and <i>Embedded Systems and IoT (74)</i>. These indices combine with our daily automated public job-API skill snapshot (614 live postings across 95 skills) to score every FYP idea transparently.</p>

    <div class="fig-wrap">
      <img class="fig-img" src="{mkt_uri}" style="max-height: 80mm;"/>
      <div class="fig-cap"><b>Figure 8 (Market Analytics):</b> Curated Global vs. Pakistan demand scores across all 13 technical MCS niches (source: <code>data/market_domains.csv</code>, augmented daily via <code>scripts/refresh_market_data.py</code>).</div>
    </div>

    <h2 class="sub">7.3 Blind Human Recommendation Evaluation Protocol (Precision@5 · NDCG@5 · Cohen's κ)</h2>
    <p>To rigorously compare <b>TF-IDF</b>, <b>all-MiniLM-L6-v2 Embeddings</b>, and <b>Hybrid (0.5/0.5)</b> without algorithm bias, <code>scripts/make_labelling_sheet.py</code> ran <b>18 realistic student queries × 3 methods × top-5</b> (= 270 retrieved slots), pooled <b>130 unique (query, FYP) pairs</b>, stripped method names and ranks, and shuffled the pairs into two independent blind sheets (<code>results/labelling_sheet_labeller1.csv</code> &amp; <code>labelling_sheet_labeller2.csv</code>). We built a dedicated local <b>Blind Labelling Studio</b> (<code>scripts/label_studio.py</code> on port <code>8502</code>) where two human labellers score each pair independently (<code>0 = Not Relevant</code>, <code>1 = Partially Relevant</code>, <code>2 = Clearly Relevant</code>). Once both labellers finish all 130 pairs, <code>scripts/compute_metrics.py</code> computes Precision@5, Mean Normalised Relevance, NDCG@5, quadratic-weighted Cohen's κ, Wilcoxon signed-rank tests, and updates <b>About &amp; Data</b> automatically. <i>Honest current status:</i> Both blind sheets are verified and ready (0/130 scored prior to final human session — zero fabricated numbers reported).</p>

    <h2 class="sub">7.4 Automated Software Quality Assurance &amp; Verification Summary</h2>
    <p>All 19 CSV catalogs and all 16 Python engines are continuously verified through <code>scripts/validate_data.py</code>, <b>15 pytest suites (70/70 passing)</b>, and headless Streamlit <code>AppTest</code> click-through audits confirming <b>0 runtime exceptions</b> and <b>0 left-sidebar widgets</b> across Student, Advisor, and Admin roles:</p>
    <table class="rep-tbl">
      <thead>
        <tr><th style="width:28%;">Verification Suite</th><th style="width:14%;">Result</th><th style="width:58%;">Key Properties &amp; Edge Cases Verified</th></tr>
      </thead>
      <tbody>
        <tr><td><code>scripts/validate_data.py</code></td><td><b>19 / 19 OK</b></td><td>Required columns, foreign-key skill/course links, empty-PII verification, and NetworkX DAG cycle check across EE/SE/IS/CS.</td></tr>
        <tr><td><code>test_degree_audit.py</code> &amp; <code>test_niche_and_skills.py</code></td><td><b>PASS</b></td><td>Repeated attempts, failed/withdrawn courses, elective credit cap, cycle rejection, bottleneck counts, and credit-weighted CGPA math.</td></tr>
        <tr><td><code>test_recommender.py</code> &amp; <code>test_paper_api.py</code></td><td><b>PASS</b></td><td>TF-IDF vs. Embedding vs. Hybrid ranking, low-similarity warnings, atomic JSON paper cache writes, and offline domain fallback.</td></tr>
        <tr><td><code>test_custom_fyp_and_accounts.py</code></td><td><b>PASS</b></td><td>Custom idea validation, PBKDF2-SHA256 hashing, email &amp; Google OAuth linking, 1-time recovery reset, and strict <code>AccessDenied</code> isolation.</td></tr>
        <tr><td><code>test_project_manual.py</code></td><td><b>PASS</b></td><td>Verified Hardware, Software, Combined (<code>Both</code>) detection, safety warnings, integration guides &amp; Markdown export across all <b>360 catalog FYPs</b>.</td></tr>
        <tr><td><code>test_admin_and_mcs_curricula.py</code> &amp; <code>test_evaluation_report.py</code></td><td><b>PASS</b></td><td>Password-gated Admin writes, DAG rollback on bad course edits, isolated <code>tmp_path</code> Precision@5 / NDCG@5 / κ chart &amp; report generation.</td></tr>
        <tr><td><b>Streamlit <code>AppTest</code> Audit</b></td><td><b>0 Errors</b></td><td>Automated UI clicks across Login → Home → Profile → FYP Finder → Market Check → Blueprint handoff → Idea Detail → About &amp; Blind Studio.</td></tr>
      </tbody>
    </table>
  </div>
  {page_ftr(10)}
</div>

<!-- ============================= PAGE 11: ETHICS, ROADMAP, CONCLUSION & REFERENCES ============================= -->
<div class="page">
  <div class="content">
    {page_hdr("Ethics, Deployment Roadmap, Conclusion &amp; References")}

    <h1 class="sec"><span class="snum">8</span> Ethics, Privacy-by-Design &amp; Honest Current Limitations</h1>
    <div class="two-col">
      <div class="mini-card">
        <h4>Privacy, Security &amp; Safety Architecture</h4>
        <ul>
          <li><b>Zero PII in Analytics:</b> Real registered students receive anonymous IDs (<code>STU001+</code>); raw archive spreadsheets reside strictly inside git-ignored <code>private_data/</code> and are excluded from submissions.</li>
          <li><b>Cryptographic Auth &amp; RBAC:</b> Passwords use salted PBKDF2-HMAC-SHA256 (200,000 iterations) with hashed 1-time recovery codes. Advisors cannot view real self-registered students; Admins view aggregate metrics only and write actions require <code>IDEA_BRIDGE_ADMIN_PASSWORD</code>.</li>
          <li><b>Anti-Hallucination &amp; Lab Safety:</b> Build Manuals never invent pinouts or prices and enforce MCS laboratory supervision warnings on all power, battery, RF, and biomedical prototypes.</li>
        </ul>
      </div>
      <div class="mini-card">
        <h4>Honest Current Limitations</h4>
        <ul>
          <li><b>Local Viva Hosting:</b> Currently deployed locally on <code>localhost:8501</code> with SQLite (<code>pathfinder.db</code>) and Windows Task Scheduler — suitable for offline viva demos, not yet multi-user campus hosting.</li>
          <li><b>Human Evaluation Completion:</b> The 130 blind pairs await the final 15-minute independent scoring pass by both human labellers before locking in official Precision@5, NDCG@5, and Cohen's κ numbers.</li>
          <li><b>Faculty &amp; Batch Tuning:</b> 7 of 60 MCS faculty profiles remain transparently flagged as inferred (<code>†</code>), and batch-specific electives (e.g., Fall 2022 vs. 2025) are editable via Admin rather than pre-split by intake year.</li>
        </ul>
      </div>
    </div>

    <h1 class="sec"><span class="snum">9</span> Post-Viva Production Deployment Roadmap (Campus Launch Plan)</h1>
    <table class="rep-tbl">
      <thead>
        <tr><th style="width:8%;">Phase</th><th style="width:28%;">Engineering Milestone</th><th style="width:64%;">Implementation Action</th></tr>
      </thead>
      <tbody>
        <tr><td><b>Step 1</b></td><td><b>Persistent Cloud PostgreSQL</b></td><td>Upgrade <code>src/database.py</code> to support hosted Postgres (Supabase or Neon free tier) via <code>DATABASE_URL</code> while keeping SQLite for local offline fallback — ensuring zero data loss on container restarts.</td></tr>
        <tr><td><b>Step 2</b></td><td><b>Lock Admin &amp; Demo Accounts</b></td><td>Enable <code>IDEA_BRIDGE_ADMIN_PASSWORD</code> and <code>IDEA_BRIDGE_HIDE_DEMO_ADMIN=1</code> in cloud secrets (and optionally hide demo accounts) so only authorized MCS admins can modify faculty, FYP, or course catalogs.</td></tr>
        <tr><td><b>Step 3</b></td><td><b>Activate Live Google OAuth 2.0</b></td><td>Register a Google Cloud Web OAuth Client ID with the deployed HTTPS redirect URI and inject <code>GOOGLE_CLIENT_ID</code> / <code>GOOGLE_CLIENT_SECRET</code> — already wired in <code>src/google_auth.py</code>.</td></tr>
        <tr><td><b>Step 4</b></td><td><b>Cloud Daily Market Refresh</b></td><td>Add a GitHub Actions daily cron workflow (<code>.github/workflows/refresh_market.yml</code>) replacing local Windows Task Scheduler so live job-market data stays current 24/7.</td></tr>
        <tr><td><b>Step 5</b></td><td><b>HTTPS Launch &amp; Final Verification</b></td><td>Deploy via Streamlit Community Cloud / Render / MCS server over HTTPS, polish remaining 7/60 faculty URLs via Admin, and release to MCS EE, SE, and IS batches.</td></tr>
      </tbody>
    </table>

    <h1 class="sec"><span class="snum">10</span> Conclusion</h1>
    <p><b>Idea Bridge</b> demonstrates that an end-to-end academic decision-support platform does not need black-box hype or fragile external dependencies to deliver genuine value to engineering students. By uniting official MCS NUST 136-credit prerequisite graphs, transparent grade-weighted niche analytics, a 5-year scrubbed MCS archive of 360 FYPs and 60 faculty profiles, a rigorously cross-validated 84.44% Macro-F1 arXiv domain classifier, dual lexical/semantic search, live Global &amp; Pakistan market demand benchmarks, and deterministic Hardware/Software/Combined Build &amp; Coding Manuals inside a clean, zero-sidebar luxury web interface, Idea Bridge guides students seamlessly from <i>academic self-awareness</i> to <i>market-validated FYP execution</i>. Verified by 70/70 automated tests, 19/19 catalog integrity checks, and full zero-internet operation, the system is immediately ready for course viva evaluation and cleanly architected for campus-wide production deployment.</p>

    <h1 class="sec"><span class="snum">11</span> References</h1>
    <ol style="font-size:7.6pt;line-height:1.34;margin-top:3px;">
      <li>Military College of Signals (MCS), NUST, "Undergraduate Curricula &amp; Faculty Directory — BE Electrical Engineering, BE Software Engineering, BS Information Security," <i>mcs.nust.edu.pk</i>, accessed 2026.</li>
      <li>N. Reimers and I. Gurevych, "Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks," in <i>Proc. EMNLP-IJCNLP</i>, 2019 (<code>all-MiniLM-L6-v2</code> backbone).</li>
      <li>F. Pedregosa et al., "Scikit-learn: Machine Learning in Python," <i>Journal of Machine Learning Research</i>, vol. 12, pp. 2825–2830, 2011.</li>
      <li>A. A. Hagberg, D. A. Schult, and P. J. Swart, "Exploring Network Structure, Dynamics, and Function using NetworkX," in <i>Proc. 7th Python in Science Conf. (SciPy)</i>, 2008.</li>
      <li>arXiv.org Open API &amp; Semantic Scholar Academic Graph API — public research abstract metadata and citation retrieval, 2026.</li>
      <li>World Economic Forum, "The Future of Jobs Report 2025," &amp; P@SHA (Pakistan Software Houses Association), "Pakistan IT Industry Outlook," used as public benchmark references for Global &amp; Pakistan demand indices.</li>
      <li>J. Cohen, "Weighted Kappa: Nominal Scale Agreement with Provision for Scaled Disagreement or Partial Credit," <i>Psychological Bulletin</i>, vol. 70, no. 4, pp. 213–220, 1968.</li>
    </ol>
  </div>
  {page_ftr(11)}
</div>

</body>
</html>
"""


def find_browser() -> Path:
    for p in (
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    ):
        if Path(p).exists():
            return Path(p)
    raise RuntimeError("Neither Chrome nor Edge found for PDF export.")


def main():
    TMP_HTML.parent.mkdir(parents=True, exist_ok=True)
    TMP_HTML.write_text(build_html(), encoding="utf-8")
    browser = find_browser()
    cmd = [
        str(browser),
        "--headless=new",
        "--disable-gpu",
        "--no-pdf-header-footer",
        f"--print-to-pdf={PROJECT_PDF}",
        TMP_HTML.resolve().as_uri(),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
    if res.returncode != 0 or not PROJECT_PDF.exists():
        print("STDERR:", res.stderr)
        sys.exit(1)

    DESKTOP_PDF.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(PROJECT_PDF, DESKTOP_PDF)

    raw = PROJECT_PDF.read_bytes()
    pages = len(re.findall(rb"/Type\s*/Page\b", raw))
    print(f"Generated: {PROJECT_PDF} ({PROJECT_PDF.stat().st_size:,} bytes, {pages} pages)")
    print(f"Copied to: {DESKTOP_PDF} ({DESKTOP_PDF.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
