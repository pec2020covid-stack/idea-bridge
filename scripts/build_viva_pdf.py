"""Generate the strictly 2-page Idea Bridge Viva & Presentation Guide PDF.

Outputs:
  C:\\Projects\\idea-bridge\\Idea_Bridge_Viva_Presentation_Guide.pdf
Uses headless Chrome/Edge print-to-PDF with exact A4 2-page CSS layout.
"""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
OUT_PDF = ROOT / "Idea_Bridge_Viva_Presentation_Guide.pdf"
TMP_HTML = ROOT / "results" / "_viva_guide_source.html"

HTML_CONTENT = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>Idea Bridge — Viva & Presentation Guide (2 Pages)</title>
<style>
  @page {
    size: A4 portrait;
    margin: 0;
  }
  * {
    box-sizing: border-box;
    -webkit-print-color-adjust: exact !important;
    print-color-adjust: exact !important;
  }
  html, body {
    margin: 0;
    padding: 0;
    background: #FFFFFF;
    font-family: "Segoe UI", -apple-system, BlinkMacSystemFont, Roboto, Arial, sans-serif;
    color: #1F1D22;
    font-size: 7.8pt;
    line-height: 1.26;
  }
  .page {
    width: 210mm;
    height: 297mm;
    padding: 7.5mm 10mm 7mm 10mm;
    position: relative;
    overflow: hidden;
    page-break-after: always;
    break-after: page;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }
  .page:last-child {
    page-break-after: auto;
    break-after: auto;
  }

  /* Header Banner */
  .banner {
    background: linear-gradient(135deg, #6E162A 0%, #3E0E1A 55%, #1E1C22 100%);
    color: #FFFFFF;
    padding: 7.5px 13px;
    border-radius: 8px;
    border-bottom: 2.5px solid #C9A25B;
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 5.5px;
  }
  .banner-left h1 {
    margin: 0;
    font-size: 13pt;
    font-weight: 800;
    letter-spacing: 0.3px;
    color: #FFFFFF;
  }
  .banner-left .sub {
    font-size: 7.4pt;
    color: #F4DEC0;
    margin-top: 1.5px;
  }
  .page-pill {
    background: rgba(201, 162, 91, 0.22);
    border: 1px solid #C9A25B;
    color: #FCE9C8;
    font-size: 7.2pt;
    font-weight: 700;
    padding: 2.5px 9px;
    border-radius: 999px;
    white-space: nowrap;
  }

  /* KPI Strip */
  .kpi-row {
    display: grid;
    grid-template-columns: repeat(5, 1fr);
    gap: 5.5px;
    margin-bottom: 5.5px;
  }
  .kpi {
    background: #FBF7F8;
    border: 1px solid #E4D2D7;
    border-top: 2.5px solid #7A1C2E;
    border-radius: 6px;
    padding: 4px 5px;
    text-align: center;
  }
  .kpi .num {
    font-size: 10pt;
    font-weight: 800;
    color: #6E162A;
    line-height: 1.1;
  }
  .kpi .lbl {
    font-size: 6.5pt;
    color: #4A444D;
    margin-top: 1px;
  }

  /* Section Headings */
  .sec-title {
    font-size: 8.7pt;
    font-weight: 800;
    color: #6E162A;
    text-transform: uppercase;
    letter-spacing: 0.4px;
    border-bottom: 1.5px solid #E5CFD5;
    padding-bottom: 1.5px;
    margin: 4.5px 0 4.5px 0;
    display: flex;
    align-items: center;
    gap: 5px;
  }
  .sec-num {
    background: #6E162A;
    color: #FFFFFF;
    font-size: 6.8pt;
    font-weight: 800;
    padding: 1px 5px;
    border-radius: 3px;
  }

  /* Pitch box */
  .pitch-box {
    background: #FCF9FA;
    border-left: 3.5px solid #7A1C2E;
    border-top: 1px solid #ECE0E4;
    border-right: 1px solid #ECE0E4;
    border-bottom: 1px solid #ECE0E4;
    border-radius: 0 6px 6px 0;
    padding: 5px 9px;
    margin-bottom: 4.5px;
  }
  .pitch-box ul {
    margin: 0;
    padding-left: 13px;
  }
  .pitch-box li {
    margin-bottom: 2px;
  }
  .pitch-box li:last-child { margin-bottom: 0; }

  /* Two-column cards */
  .two-col {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 7px;
    margin-bottom: 4.5px;
  }
  .card {
    background: #FFFFFF;
    border: 1px solid #E3D6DA;
    border-radius: 6px;
    padding: 5.5px 8px;
  }
  .card h3 {
    margin: 0 0 3px 0;
    font-size: 8.1pt;
    color: #231D24;
    border-bottom: 1px dashed #DFCFD4;
    padding-bottom: 1.5px;
  }
  .card ul {
    margin: 0;
    padding-left: 12px;
  }
  .card li {
    margin-bottom: 2px;
  }
  .card li:last-child { margin-bottom: 0; }

  /* Q&A Grid */
  .qa-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 5px;
  }
  .qa {
    background: #FAF7F8;
    border: 1px solid #E6D8DC;
    border-radius: 6px;
    padding: 4.8px 7.5px;
  }
  .qa .q {
    font-weight: 800;
    color: #6E162A;
    font-size: 7.45pt;
    margin-bottom: 1.5px;
    line-height: 1.22;
  }
  .qa .a {
    font-size: 7.25pt;
    color: #2B2830;
    line-height: 1.24;
  }

  /* Page 2 Flow Strip */
  .flow-strip {
    display: grid;
    grid-template-columns: repeat(5, 1fr);
    gap: 5px;
    margin-bottom: 6px;
  }
  .flow-step {
    background: #F9EFF2;
    border: 1px solid #DFC1C9;
    border-radius: 6px;
    padding: 4.5px 6px;
    text-align: center;
  }
  .flow-step .f-num {
    font-size: 6.8pt;
    font-weight: 800;
    color: #6E162A;
    text-transform: uppercase;
  }
  .flow-step .f-name {
    font-size: 7.7pt;
    font-weight: 700;
    color: #1F1D22;
    margin-top: 1px;
  }

  /* Page 2 Mapping Table */
  table.map-tbl {
    width: 100%;
    border-collapse: collapse;
    font-size: 7.35pt;
    line-height: 1.26;
    margin-bottom: 6px;
  }
  table.map-tbl th {
    background: #231C22;
    color: #FCEFD7;
    text-align: left;
    padding: 5px 6px;
    font-size: 7.4pt;
    font-weight: 700;
    border: 1px solid #231C22;
  }
  table.map-tbl td {
    padding: 4.4px 6px;
    border: 1px solid #E3D7DB;
    vertical-align: top;
  }
  table.map-tbl tr:nth-child(even) td {
    background: #FCF9FA;
  }
  .sec-badge {
    display: inline-block;
    font-weight: 800;
    color: #6E162A;
    font-size: 7.5pt;
  }
  .sub-tag {
    display: block;
    font-size: 6.7pt;
    color: #635B66;
    margin-top: 1px;
  }
  code {
    font-family: Consolas, "Courier New", monospace;
    font-size: 6.9pt;
    background: #F2EAED;
    color: #4F1020;
    padding: 0.5px 3px;
    border-radius: 3px;
  }

  /* Bottom Demo Script Box on Page 2 */
  .demo-box {
    background: linear-gradient(135deg, #241C23 0%, #3E1220 100%);
    color: #FFFFFF;
    border-radius: 7px;
    padding: 7px 11px;
    border-left: 4px solid #C9A25B;
  }
  .demo-box .d-title {
    font-size: 8.1pt;
    font-weight: 800;
    color: #F6DCAC;
    margin-bottom: 3px;
    text-transform: uppercase;
    letter-spacing: 0.4px;
  }
  .demo-grid {
    display: grid;
    grid-template-columns: 1.55fr 1fr;
    gap: 10px;
    font-size: 7.35pt;
    line-height: 1.3;
  }
  .demo-box code {
    background: rgba(255,255,255,0.14);
    color: #FCE9C8;
  }

  /* Footer */
  .footer {
    display: flex;
    justify-content: space-between;
    font-size: 6.8pt;
    color: #6C6470;
    border-top: 1px solid #E6DADF;
    padding-top: 3px;
    margin-top: 4px;
  }
</style>
</head>
<body>

<!-- ============================ PAGE 1 ============================ -->
<div class="page">
  <div>
    <div class="banner">
      <div class="banner-left">
        <h1>IDEA BRIDGE — Presentation &amp; Viva Master Sheet</h1>
        <div class="sub">AI-Assisted Academic, Career &amp; FYP Discovery Platform · Military College of Signals (MCS), NUST (EE · SE · IS)</div>
      </div>
      <div class="page-pill">PAGE 1 OF 2 · BUILD &amp; VIVA Q&amp;A</div>
    </div>

    <div class="kpi-row">
      <div class="kpi"><div class="num">360 FYPs</div><div class="lbl">320 MCS Archive + 40 Curated</div></div>
      <div class="kpi"><div class="num">60 Faculty</div><div class="lbl">53 Verified · 7 Flagged (†)</div></div>
      <div class="kpi"><div class="num">180 Courses</div><div class="lbl">EE 55 · SE 52 · IS 49 · 136 Cr</div></div>
      <div class="kpi"><div class="num">84.44% F1</div><div class="lbl">arXiv 8-Domain ML Classifier</div></div>
      <div class="kpi"><div class="num">3,173 Papers</div><div class="lbl">360 Topics Cached Offline</div></div>
    </div>

    <div class="sec-title"><span class="sec-num">1</span> 60-Second Opening Pitch (What to Say First in Your Presentation)</div>
    <div class="pitch-box">
      <ul>
        <li><b>The Real MCS Problem:</b> Final-year students at MCS (EE, SE, IS) routinely waste months picking FYPs blindly — unaware of which projects match their passed courses &amp; grades, whether a similar FYP already exists in the MCS archive, what Pakistan/Global employers actually hire for, which professor supervises that domain, or what hardware/coding stack is needed.</li>
        <li><b>Our Solution (Idea Bridge):</b> A unified, offline-safe AI web platform built specifically for MCS with a clean modern layout: a <b>Top-Right Circular Profile Hub</b> (degree, semester, skills, estimated CGPA &amp; prerequisite audit) and <b>3 Core Journeys</b>: <b>(1) FYP Finder</b>, <b>(2) Market &amp; Idea Check</b>, and <b>(3) FYP Blueprint &amp; Mentors</b> — complete with automatic Hardware/Software Build &amp; Coding Manuals.</li>
        <li><b>Academic Integrity First:</b> Every score uses transparent formulas or reproducible ML (zero black-box hype), never claims a fake "success rate %", never leaks student PII (anonymous IDs <code>STU###</code>), and passes <b>70/70 automated pytest tests</b> &amp; <b>19/19 catalog integrity checks</b>.</li>
      </ul>
    </div>

    <div class="sec-title"><span class="sec-num">2</span> How We Built &amp; Scripted Idea Bridge (Languages, Tools &amp; Architecture)</div>
    <div class="two-col">
      <div class="card">
        <h3>Languages, Frameworks &amp; Core Tech Stack</h3>
        <ul>
          <li><b>Core Language — Python 3.11</b> (Conda env <code>idea_bridge</code>): Chosen so ML training, NLP retrieval, graph algorithms, SQLite DB, and UI share one clean codebase.</li>
          <li><b>Frontend UI — Streamlit 1.66 + HTML5 / CSS3 + SVG:</b> Custom Luxury Burgundy/Ivory/Charcoal theme, zero left sidebar, floating frosted cards, top-right circular monogram Profile button, and embedded <code>assets/campus_bg.jpg</code>.</li>
          <li><b>ML &amp; NLP Engines:</b> <code>scikit-learn</code> (TF-IDF, Logistic Regression, Linear SVM, Naive Bayes), <code>sentence-transformers</code> (<code>all-MiniLM-L6-v2</code> dense embeddings), <code>scipy</code> (Wilcoxon tests).</li>
          <li><b>Graph &amp; Data Libraries:</b> <code>NetworkX</code> (cycle-free prerequisite DAG &amp; bottleneck detection), <code>Pandas</code>, <code>NumPy</code>, <code>Matplotlib</code> (charts &amp; confusion matrix).</li>
          <li><b>Database &amp; Security:</b> <code>SQLite3</code> (<code>pathfinder.db</code>, 9 tables), salted <code>PBKDF2-HMAC-SHA256</code> (200k iterations), 1-time Recovery Codes, <b>Google OAuth 2.0</b>, and strict Role-Based Access Control (<code>student</code>/<code>advisor</code>/<code>admin</code>).</li>
        </ul>
      </div>
      <div class="card">
        <h3>How We Scripted &amp; Engineered the System</h3>
        <ul>
          <li><b>Clean 3-Layer Modular Architecture:</b> <code>app.py</code> handles UI rendering only; <b>16 pure-Python engines</b> live in <code>src/</code> (recommender, niche, audit, validator, market, build manual, faculty, career, job hunt, paper API, DB, admin); <b>19 structured CSVs</b> live in <code>data/</code>.</li>
          <li><b>Automated Data &amp; ML Pipeline Scripts (<code>scripts/</code>):</b>
            <code>import_mcs_fyp.py</code> (ingested 5-yr MCS 2022–2026 archive &amp; scrubbed all student PII),
            <code>build_mcs_curricula.py</code> (built official 136-Cr EE/SE/IS schemes + DAG checks),
            <code>enrich_faculty_and_sync_skills.py</code> (verified 25 MCS faculty profiles).</li>
          <li><b>Training &amp; Caching Scripts:</b> <code>fetch_arxiv_training_data.py</code> + <code>train_domain_classifier.py</code> (3,200 arXiv abstracts, 5-fold CV across 5 models), <code>precompute_embeddings.py</code> (instant <code>.npy</code> lookup), <code>prefetch_papers.py</code> (3,173 real papers cached offline), <code>refresh_market_data.py</code> (daily Remotive/Arbeitnow job-API snapshot via Windows Task Scheduler).</li>
          <li><b>Automated QA (<code>tests/</code>):</b> <code>validate_data.py</code> (schema + DAG cycle check) + <b>70 pytest tests</b> + Streamlit <code>AppTest</code> end-to-end click-throughs.</li>
        </ul>
      </div>
    </div>

    <div class="sec-title"><span class="sec-num">3</span> Top 8 Questions Examiners Ask in Viva — and Exact Winning Answers</div>
    <div class="qa-grid">
      <div class="qa">
        <div class="q">Q1. Why did you choose TF-IDF + Logistic Regression over Neural Embeddings for the Domain Classifier?</div>
        <div class="a">We compared <b>5 models using 5-fold CV</b> on 3,200 arXiv abstracts (8 domains): Majority (2.8%), Naive Bayes (81.9%), Embeddings+LogReg (83.3%, 474s), Linear SVM (84.0%), and <b>TF-IDF+LogReg (84.34% CV F1, 10.6s)</b>. We chose the winner strictly on CV — never peeking at the test set — scoring <b>84.44% held-out test Macro-F1</b> with instant offline inference.</div>
      </div>
      <div class="qa">
        <div class="q">Q2. Why keep BOTH TF-IDF and Sentence-Transformer Embeddings in FYP &amp; Faculty Search?</div>
        <div class="a"><b>TF-IDF</b> nails exact engineering acronyms (<code>MPPT</code>, <code>STM32</code>, <code>OFDM</code>, <code>LoRa</code>), while <b>all-MiniLM-L6-v2</b> captures semantics/paraphrases (<i>"appliances wasting power"</i> ↔ <i>"energy monitoring"</i>). <b>Hybrid (0.5/0.5)</b> blends both, and we evaluate all 3 blindly with 2 human labellers (130 pairs: <code>Precision@5</code>, <code>NDCG@5</code>, <code>Cohen's κ</code>).</div>
      </div>
      <div class="qa">
        <div class="q">Q3. How do Degree Audit and Strongest Niche Detection actually work?</div>
        <div class="a"><b>Degree Audit</b> builds a <b>NetworkX DAG</b> from official MCS EE/SE/IS prerequisites (cycle-checked) to compute credit progress, eligible/blocked courses, and bottleneck courses (most downstream descendants). <b>Niche Score</b> uses an explainable weighted formula: <code>sum(credits × grade_weight × skill_strength) / max_possible</code>.</div>
      </div>
      <div class="qa">
        <div class="q">Q4. Is "Market Standard %" predicting a student's FYP success or hiring probability?</div>
        <div class="a"><b>No — intentionally not.</b> Predicting approval or hiring without institutional outcome data would be dishonest. Market Standard is transparently <b>50% Global + 50% Pakistan</b> demand averaged over the project's skills using curated public reports + a live daily snapshot of 614 public job postings.</div>
      </div>
      <div class="qa">
        <div class="q">Q5. How does the Hardware / Software / Combined Build Manual avoid AI hallucinations?</div>
        <div class="a"><code>src/project_manual.py</code> is <b>100% deterministic</b>: it maps verified technical skills, tools, and keywords to real controllers/RF/FPGA/lab instruments, programming languages, folder trees, and Hardware↔Software bridges — never inventing fake pinouts or prices, and always showing MCS lab safety warnings.</div>
      </div>
      <div class="qa">
        <div class="q">Q6. How did you protect student privacy &amp; security?</div>
        <div class="a">Zero student names, roll numbers, or emails exist in the archive or analytics — registered students get anonymous IDs (<code>STU001+</code>), salted PBKDF2-SHA256 password hashes, 1-time Recovery Codes, and strict <code>AccessDenied</code> guards so advisors/admins cannot open private student records; Admin writes are password-gated.</div>
      </div>
      <div class="qa">
        <div class="q">Q7. Why Streamlit instead of React + Node.js? Can it scale?</div>
        <div class="a">Streamlit let us ship a polished, custom-CSS web app directly on top of Python ML/graph stacks in weeks instead of months. Because all business &amp; ML logic lives cleanly inside <code>src/</code> (zero UI coupling), migrating to FastAPI + React or cloud Postgres later requires zero rewrite of our core engines.</div>
      </div>
      <div class="qa">
        <div class="q">Q8. What are the honest remaining limitations and post-viva launch steps?</div>
        <div class="a">For viva we run locally with SQLite, 1-click demos, and offline caches. To launch live for MCS campus right after viva: (1) migrate SQLite → hosted <b>Postgres</b> (Supabase/Neon), (2) lock/hide demo &amp; Admin behind <code>IDEA_BRIDGE_ADMIN_PASSWORD</code>, (3) add Google OAuth credentials, and (4) run daily market refresh on <b>GitHub Actions</b>.</div>
      </div>
    </div>
  </div>

  <div class="footer">
    <span><b>Idea Bridge</b> · MCS NUST · Built with Python 3.11, Streamlit, scikit-learn, Sentence-Transformers, NetworkX &amp; SQLite</span>
    <span>70/70 pytest Passing · 19/19 Catalogs Valid · 100% Offline Viva-Ready · Page 1 of 2</span>
  </div>
</div>

<!-- ============================ PAGE 2 ============================ -->
<div class="page">
  <div>
    <div class="banner">
      <div class="banner-left">
        <h1>IDEA BRIDGE — Web App Sections ↔ Talking Points Map</h1>
        <div class="sub">Exact connection between every visible screen on http://localhost:8501, the problem it solves, and the Python code behind it</div>
      </div>
      <div class="page-pill">PAGE 2 OF 2 · LIVE DEMO MAP</div>
    </div>

    <div class="flow-strip">
      <div class="flow-step"><div class="f-num">Step 1 · Entry</div><div class="f-name">Hero &amp; Sign-In</div></div>
      <div class="flow-step"><div class="f-num">Step 2 · Top-Right</div><div class="f-name">Circular Profile Hub</div></div>
      <div class="flow-step"><div class="f-num">Step 3 · Card 01</div><div class="f-name">FYP Finder</div></div>
      <div class="flow-step"><div class="f-num">Step 4 · Card 02</div><div class="f-name">Market &amp; Idea Check</div></div>
      <div class="flow-step"><div class="f-num">Step 5 · Card 03</div><div class="f-name">Blueprint &amp; Mentors</div></div>
    </div>

    <div class="sec-title"><span class="sec-num">4</span> Which Section of the Web App Connects to Which Feature, Code &amp; Viva Point</div>

    <table class="map-tbl">
      <thead>
        <tr>
          <th style="width: 21%;">Web App Section / Button</th>
          <th style="width: 22%;">Connected Purpose / Proposal Goal</th>
          <th style="width: 25%;">Backend Script, Algorithm &amp; Data</th>
          <th style="width: 32%;">Exact 1-Line Point to Say During Demo</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td><span class="sec-badge">1. Hero Screen &amp; Auth Card</span><span class="sub-tag">Google · Email · Demo Expander</span></td>
          <td>Clean campus onboarding, privacy &amp; role separation (Student / Advisor / Admin).</td>
          <td><code>src/database.py</code> (PBKDF2-SHA256, <code>STU###</code>, Recovery Codes), <code>src/google_auth.py</code> (OAuth 2.0), <code>assets/campus_bg.jpg</code>.</td>
          <td><i>"Students sign in with Google or Email; analytics use anonymous IDs (<code>STU###</code>) and demo accounts stay neatly tucked away for viva."</i></td>
        </tr>
        <tr>
          <td><span class="sec-badge">2. Top-Right Circular Profile</span><span class="sub-tag">Degree · Skills · GPA · Audit · Courses</span></td>
          <td>Know your academic standing, CGPA, skills &amp; blocked courses before choosing an FYP.</td>
          <td><code>src/degree_audit.py</code> (NetworkX DAG), <code>src/niche_engine.py</code> (Estimated CGPA), <code>src/skill_mapper.py</code>, <code>courses.csv</code> (180 EE/SE/IS).</td>
          <td><i>"Clicking our monogram opens the student's full hub: 136-credit MCS degree progress, DAG prerequisite bottlenecks, estimated CGPA, and editable courses &amp; skills."</i></td>
        </tr>
        <tr>
          <td><span class="sec-badge">3. Main Home (3 Cards)</span><span class="sub-tag">Explore · Validate · Execute</span></td>
          <td>Simple, zero-clutter consumer-grade UX (replaced complex 15-item sidebar).</td>
          <td><code>app.py</code> (<code>page_home</code>, custom CSS glass cards, KPI strip from live audit + skills + saved DB).</td>
          <td><i>"Home removes all clutter and guides every student directly into the 3 real FYP situations: no idea yet, checking an idea, or building an idea."</i></td>
        </tr>
        <tr>
          <td><span class="sec-badge">4. Card 01: FYP Finder</span><span class="sub-tag">Tab 1: Best Matches For My Record</span></td>
          <td><b>Part 1 (Explore):</b> Recommends FYPs automatically from passed courses, grades &amp; skills.</td>
          <td><code>src/niche_engine.py</code> (credits×grade×strength), <code>src/market_engine.py</code> (40% record + 35% skill + 25% market), <code>fyp_ideas.csv</code>.</td>
          <td><i>"Students who don't know what to build immediately see their strongest academic niches and top MCS projects ranked by record fit, skills, and market demand."</i></td>
        </tr>
        <tr>
          <td><span class="sec-badge">5. Card 01: FYP Finder</span><span class="sub-tag">Tab 2: Search All 360 MCS FYPs</span></td>
          <td><b>Part 1 (Search):</b> Explore 5-year MCS archive (2022–2026) + curated ideas by any topic.</td>
          <td><code>src/recommender.py</code> (TF-IDF vs <code>all-MiniLM-L6-v2</code> vs Hybrid), <code>src/domain_classifier.py</code> (84.44% F1), side-by-side compare.</td>
          <td><i>"Students search all 360 MCS projects by topic, compare TF-IDF vs Semantic search side-by-side, see the predicted arXiv domain, and filter by EE/SE/IS or year."</i></td>
        </tr>
        <tr>
          <td><span class="sec-badge">6. Card 02: Market &amp; Idea Check</span><span class="sub-tag">Custom Typed Idea + 360 Catalog</span></td>
          <td><b>Part 2 &amp; 3 (Validate &amp; Rescue):</b> Check market demand, past MCS overlap &amp; better alternatives.</td>
          <td><code>src/custom_fyp_validator.py</code> (skill extraction + novelty overlap), <code>src/market_engine.py</code> (14 niches + 614 live job postings).</td>
          <td><i>"Type any brand-new FYP idea: it checks 5-year MCS archive overlap for novelty, scores Global &amp; Pakistan hiring demand, and rescues weak fits with better alternatives."</i></td>
        </tr>
        <tr>
          <td><span class="sec-badge">7. Build &amp; Coding Manual</span><span class="sub-tag">Inside Finder, Check, Detail &amp; Blueprint</span></td>
          <td>Practical execution guide for <b>Hardware</b>, <b>Software</b>, or <b>Combined (Both)</b> FYPs.</td>
          <td><code>src/project_manual.py</code> (deterministic type detector, hardware BOM/lab guide, languages, folder tree, HW↔SW bridge, <code>.md</code> export).</td>
          <td><i>"Auto-detects Hardware, Software, or Both: lists exact components &amp; MCS lab instruments, programming languages, folder structure, integration bridge, and safety warnings."</i></td>
        </tr>
        <tr>
          <td><span class="sec-badge">8. Card 03: Blueprint &amp; Mentors</span><span class="sub-tag">4-Step Execution &amp; Supervisor Match</span></td>
          <td><b>Execute:</b> Connect students to right MCS professors, courses, datasets &amp; papers.</td>
          <td><code>src/faculty_matching.py</code> (60 MCS profs, past FYPs, editable email draft &amp; checklist), <code>src/paper_api.py</code> (3,173 cached papers), <code>datasets.csv</code>.</td>
          <td><i>"Turns any idea into a 4-step launch plan: gap-closing MCS courses, top matched professors with past supervised FYPs &amp; polite approach email drafts, datasets, and offline papers."</i></td>
        </tr>
        <tr>
          <td><span class="sec-badge">9. Career, Roadmap &amp; Job Hunt</span><span class="sub-tag">Suite Strip Below Home Cards</span></td>
          <td><b>Proposal FR17–FR20:</b> Connect FYP skills to real career roles, 4-week study plan &amp; CV.</td>
          <td><code>src/career_matching.py</code> (<code>Priority = imp × (1−score)</code>), <code>src/job_hunting.py</code> (paste job ad → overlap, gap FYPs, private tracker &amp; CV <code>.md</code>).</td>
          <td><i>"Beyond FYPs, students get a weighted 4-week skill roadmap, paste any real job posting for skill overlap, track applications privately, and generate a Markdown CV."</i></td>
        </tr>
        <tr>
          <td><span class="sec-badge">10. About &amp; Blind Studio (<code>:8502</code>)</span><span class="sub-tag">Methods · ML Evidence · Evaluation</span></td>
          <td>Transparent methodology, arXiv confusion matrix &amp; blind human recommender evaluation.</td>
          <td><code>scripts/train_domain_classifier.py</code>, <code>scripts/label_studio.py</code>, <code>scripts/compute_metrics.py</code>, <code>src/evaluation.py</code> (<code>P@5</code>, <code>NDCG@5</code>, <code>κ</code>).</td>
          <td><i>"Everything is verifiable: 84.44% F1 confusion matrix, honest disclaimers, and our blind 2-labeller evaluation studio (130 pairs) with zero fabricated scores."</i></td>
        </tr>
        <tr>
          <td><span class="sec-badge">11. Advisor &amp; Admin Console</span><span class="sub-tag">Faculty Verify · FYP &amp; Course Editor</span></td>
          <td>Safe long-term campus administration without touching CSV files or breaking integrity.</td>
          <td><code>src/admin_catalog.py</code> (<code>IDEA_BRIDGE_ADMIN_PASSWORD</code> write-lock, DAG cycle rollback, aggregate-only metrics, auto <code>validate_data.py</code>).</td>
          <td><i>"Admins see aggregate stats only (never private student records) and can verify faculty bios, add FYPs, or tune batch courses behind a password lock."</i></td>
        </tr>
      </tbody>
    </table>

    <div class="demo-box">
      <div class="d-title">Recommended 3-Minute Live Viva Demo Script &amp; Offline Launch Commands</div>
      <div class="demo-grid">
        <div>
          <b>Exact Click Sequence (Zero Awkward Pauses):</b><br/>
          <b>0:00</b> Scroll Login Hero → expand Demo → open <code>student_demo1</code> (EE Sem 5).<br/>
          <b>0:25</b> Click <b>Top-Right Circle Profile</b> → show CGPA, Degree Audit &amp; DAG Graph → Back to Home.<br/>
          <b>0:55</b> Open <b>Card 01 FYP Finder</b> → show Record Niches + expand 1 <b>Build &amp; Coding Manual</b>.<br/>
          <b>1:30</b> Open <b>Card 02 Market &amp; Idea Check</b> → type <i>"Smart Solar Monitor with ESP32, MQTT &amp; Python"</i> → show Market Standard, MCS Overlap, &amp; Combined HW+SW Manual.<br/>
          <b>2:15</b> Click <b>"Open Blueprint &amp; Mentors"</b> → show Matched MCS Professors + Approach Email Draft + Offline Papers → end on <b>About &amp; Data</b> (84.44% F1 Matrix).
        </div>
        <div>
          <b>Instant Zero-Internet Launch (Anaconda Prompt):</b><br/>
          <code>cd /d C:\Projects\idea-bridge</code><br/>
          <code>conda activate idea_bridge</code><br/>
          <code>set HF_HUB_OFFLINE=1</code><br/>
          <code>set TRANSFORMERS_OFFLINE=1</code><br/>
          <code>streamlit run app.py</code><br/>
          Chrome URL: <code>http://localhost:8501</code><br/>
          Blind Studio: <code>http://localhost:8502</code>
        </div>
      </div>
    </div>
  </div>

  <div class="footer">
    <span><b>Idea Bridge</b> · Live Demo Reference Map · All 11 Sections Mapped to Code &amp; Proposal Requirements</span>
    <span>Honest · Explainable · Privacy-Safe · Offline-Capable · Page 2 of 2</span>
  </div>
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
    TMP_HTML.write_text(HTML_CONTENT, encoding="utf-8")
    browser = find_browser()
    file_url = TMP_HTML.resolve().as_uri()
    cmd = [
        str(browser),
        "--headless=new",
        "--disable-gpu",
        "--no-pdf-header-footer",
        f"--print-to-pdf={OUT_PDF}",
        file_url,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if res.returncode != 0 or not OUT_PDF.exists():
        print("STDERR:", res.stderr)
        sys.exit(1)
    # Count exact pages in generated PDF via /Type /Page pattern
    raw = OUT_PDF.read_bytes()
    import re
    pages = len(re.findall(rb"/Type\s*/Page\b", raw))
    print(f"Generated: {OUT_PDF} ({OUT_PDF.stat().st_size:,} bytes, {pages} page(s))")


if __name__ == "__main__":
    main()
