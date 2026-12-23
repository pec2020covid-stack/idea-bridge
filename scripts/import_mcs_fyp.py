"""Import the MCS FYP archive and matched MCS faculty profiles into the app's catalogs.

Run from the project root. Preview first (changes nothing in data/), then install:
    python scripts\import_mcs_fyp.py            # preview -> private_data\import_preview\
    python scripts\import_mcs_fyp.py --write    # install into data\ (originals are backed up first)

Optional flags:
    --all-teaching   Also include teaching-rank faculty who had no archived FYPs in this 5-year file
    --map-min 0.50   Semantic similarity cutoff for mapping free-text thesis skills to catalog skills

Inputs (private_data\):
    MCS_FYP_320.csv              320 archived MCS FYPs (2022-2026)
    facultyprofiles_final.csv    98 MCS faculty profiles
    supervisor_overrides.csv     optional manual overrides: raw_name,faculty_id (NONE = reject match)

Outputs:
    data\fyp_ideas.csv                        40 curated ideas + 320 MCS archive FYPs
    data\faculty_profiles.csv                 MCS professors matched from the archive (with supervised FYP titles)
    private_data\supervisor_match_report.csv  audit trail of every supervisor name found in the archive
"""
import argparse
import re
import shutil
import sys
from datetime import date
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from src.data_loader import DATA_DIR, ROOT, load_csv, validate_catalogs
from src.recommender import EmbeddingRanker, load_embedding_model

PRIVATE = ROOT / "private_data"
FYP_FILE = PRIVATE / "MCS_FYP_320.csv"
FAC_FILE = PRIVATE / "facultyprofiles_final.csv"
OVERRIDES_FILE = PRIVATE / "supervisor_overrides.csv"
REPORT_FILE = PRIVATE / "supervisor_match_report.csv"
PREVIEW_DIR = PRIVATE / "import_preview"
BACKUP_DIR = DATA_DIR / "backup_before_mcs_import"

PROGRAM_MAP = {"EE": "EE", "SE": "CS", "IS": "CS"}  # app uses two program filters: EE and CS (SE & IS map to CS)
TEACHING_RANKS = {
    "Professor", "Associate Professor", "Assistant Professor",
    "Senior Lecturer", "Lecturer", "Professor of Practice",
}
NONE_LIKE = {"", "none", "n/a", "na", "nil", "-", "not applicable", "no"}
ACCEPTED = {"exact", "fuzzy", "subset", "superset", "override"}
RANK_WORDS = set(
    "dr prof professor asst assistant assoc associate ap engr eng lt col colonel brig brigadier "
    "maj major capt captain gen general cdr cdre mr mrs ms miss sir madam maam lec lecturer hod "
    "retd ret rtd r phd ext ind mentor sup cosup".split()
)

# Unambiguous keyword patterns linking MCS thesis skills/tools to exact skill_name values in data/skills.csv.
# Uses custom word boundaries so 'Java' does not match 'JavaScript' and 'C++' matches cleanly.
SKILL_KEYWORDS = {
    "Python": [r"python"],
    "C/C++": [r"c\+\+", r"c/c\+\+", r"embedded c"],
    "Java": [r"java"],
    "MATLAB": [r"matlab"],
    "Git and version control": [r"git", r"github"],
    "SQL": [r"sql", r"mysql", r"postgresql", r"postgres", r"sqlite", r"mssql"],
    "Data preprocessing and cleaning": [r"data preprocessing", r"data cleaning", r"etl"],
    "Data visualization": [r"data visualization", r"dashboard", r"grafana", r"matplotlib", r"plotly", r"power bi"],
    "Statistics and probability": [r"statistical testing", r"statistical analysis", r"hypothesis testing", r"probability", r"monte carlo"],
    "Pandas and NumPy": [r"pandas", r"numpy"],
    "Big data tools (Spark)": [r"spark", r"hadoop", r"kafka"],
    "Machine learning (scikit-learn)": [
        r"scikit-learn", r"sklearn", r"random forest", r"xgboost", r"lightgbm", r"svm",
        r"support vector", r"machine learning", r"k-means", r"decision tree",
    ],
    "Deep learning (PyTorch/TensorFlow)": [
        r"pytorch", r"tensorflow", r"keras", r"deep learning", r"neural network", r"lstm", r"gru", r"gan",
    ],
    "Time-series forecasting": [r"time-?series", r"forecasting"],
    "Explainable AI (SHAP/LIME)": [r"shap", r"lime", r"grad-?cam", r"explainable ai", r"xai"],
    "TinyML / edge AI": [r"tinyml", r"edge ai", r"tflite", r"tensorflow lite", r"tensorrt", r"onnx"],
    "MLOps and model deployment": [r"mlops", r"mlflow", r"model deployment"],
    "Transformers and LLMs": [
        r"llm", r"llms", r"large language model", r"transformer", r"transformers", r"bert", r"roberta",
        r"gpt", r"llama", r"rag", r"langchain", r"hugging\s*face", r"gemini", r"openai",
    ],
    "Text classification": [r"sentiment analysis", r"text classification", r"nlp"],
    "Speech processing": [r"whisper", r"speech-?to-?text", r"text-?to-?speech", r"asr", r"tts", r"diarization", r"speaker"],
    "Information retrieval and embeddings": [r"vector database", r"faiss", r"chromadb", r"semantic search", r"embeddings"],
    "Image processing (OpenCV)": [r"opencv", r"image processing", r"computer vision", r"mediapipe"],
    "CNNs for image classification": [r"cnn", r"resnet", r"vgg", r"mobilenet", r"efficientnet", r"image classification"],
    "Object detection (YOLO)": [r"yolo", r"yolov\d+", r"object detection", r"faster r-?cnn"],
    "Image segmentation": [r"u-?net", r"segmentation", r"mask r-?cnn"],
    "Network security fundamentals": [
        r"cybersecurity", r"network security", r"owasp", r"penetration testing", r"pentest",
        r"vulnerability", r"security operations", r"soc incident", r"soc analyst", r"firewall", r"zero trust", r"siem", r"wazuh",
    ],
    "Intrusion detection": [r"intrusion detection", r"ids", r"ips", r"snort", r"suricata", r"anomaly detection"],
    "Cryptography basics": [
        r"cryptograph\w*", r"encryption", r"aes", r"rsa", r"trng", r"drbg", r"blockchain",
        r"post-?quantum", r"steganography", r"pki", r"hashing",
    ],
    "Malware and phishing analysis": [r"malware", r"phishing", r"ransomware", r"forensics", r"threat intelligence"],
    "Linux and system administration": [r"linux", r"ubuntu", r"kali", r"bash", r"shell"],
    "Security tools (Wireshark, Nmap)": [r"wireshark", r"nmap", r"metasploit", r"burp suite", r"nessus"],
    "TCP/IP networking": [r"tcp/ip", r"networking", r"sdn", r"bgp", r"routing"],
    "Wireless protocols (Wi-Fi/BLE/LoRa/Zigbee)": [r"lora", r"lorawan", r"zigbee", r"ble", r"bluetooth", r"wi-?fi", r"5g", r"lte"],
    "Modulation and communication theory": [r"ofdm", r"mimo", r"modulation", r"qam", r"bpsk", r"channel estimation"],
    "Software-defined radio": [r"sdr", r"software-?defined radio", r"gnu radio", r"usrp", r"adalm", r"pluto"],
    "RF and antenna basics": [
        r"antenna", r"microstrip", r"cst microwave", r"hfss", r"keysight ads", r"vna",
        r"s-?parameter", r"vswr", r"mmwave", r"radar", r"rf circuit", r"rf design",
    ],
    "Network simulation (NS-3/Packet Tracer)": [r"ns-?3", r"packet tracer", r"mininet", r"omnet"],
    "Web development (HTML/CSS/JS)": [
        r"react", r"next\.?js", r"angular", r"vue", r"html", r"css", r"javascript", r"typescript",
        r"tailwind", r"web app", r"web platform", r"frontend",
    ],
    "Backend APIs (Flask/FastAPI)": [
        r"flask", r"fastapi", r"django", r"node\.?js", r"express", r"rest api", r"graphql", r"backend",
    ],
    "Software testing": [r"pytest", r"jest", r"selenium", r"unit testing", r"software testing"],
    "Cloud platforms (AWS/Azure/GCP)": [r"aws", r"azure", r"gcp", r"google cloud", r"firebase", r"supabase", r"cloud"],
    "Docker and containers": [r"docker", r"kubernetes", r"container"],
    "CI/CD": [r"ci/cd", r"github actions", r"jenkins"],
    "Requirements and UML design": [r"uml", r"dfd", r"requirements engineering"],
    "Mobile app development": [r"flutter", r"react native", r"android", r"kotlin", r"ios", r"swift", r"mobile app"],
    "Arduino": [r"arduino"],
    "ESP32": [r"esp32", r"esp8266"],
    "STM32/ARM microcontrollers": [r"stm32", r"arm cortex"],
    "RTOS": [r"rtos", r"freertos"],
    "UART/I2C/SPI protocols": [r"uart", r"i2c", r"spi", r"can bus", r"serial telemetry"],
    "Sensor interfacing": [r"sensor", r"ultrasonic", r"lidar", r"imu", r"gps", r"dht11", r"mpu6050"],
    "MQTT and IoT cloud": [r"mqtt", r"blynk", r"thingspeak", r"iot cloud", r"iot broker", r"iot platform", r"coap"],
    "Raspberry Pi and embedded Linux": [r"raspberry pi", r"jetson", r"embedded linux"],
    "PCB design (KiCad/Altium)": [r"pcb", r"kicad", r"altium", r"eagle"],
    "Verilog/VHDL": [r"verilog", r"systemverilog", r"vhdl", r"rtl"],
    "FPGA toolchains (Vivado/Quartus)": [r"fpga", r"vivado", r"quartus", r"xilinx", r"zynq", r"cora z7", r"risc-?v"],
    "Digital logic design": [r"digital logic", r"ring oscillator", r"cmos", r"asic"],
    "SPICE/LTspice/Proteus simulation": [r"ltspice", r"proteus", r"multisim", r"pspice"],
    "Power electronics and converters": [r"dc-?dc", r"buck converter", r"boost converter", r"power inverter", r"solar inverter", r"power electronics", r"mppt", r"rectifier"],
    "Solar PV system design": [r"solar", r"photovoltaic", r"pv panel", r"pv system"],
    "Battery management systems": [r"battery management", r"bms", r"state of charge"],
    "MATLAB/Simulink power modelling": [r"simulink"],
    "PID control and tuning": [r"pid", r"lqr", r"mpc", r"control system"],
    "ROS": [r"ros", r"ros2", r"gazebo"],
    "Robot kinematics": [r"robot", r"drone", r"uav", r"quadcopter", r"kinematics", r"autonomous vehicle"],
    "Digital filtering": [r"digital filter", r"kalman", r"fir", r"iir", r"dsp"],
    "FFT and spectral analysis": [r"fft", r"spectrogram", r"wavelet", r"spectral"],
    "Biomedical signal processing (ECG/EMG)": [r"ecg", r"eeg", r"emg", r"ppg", r"mri", r"ct scan", r"biomedical"],
    "Audio and vibration analysis": [r"librosa", r"mfcc", r"audio", r"acoustic", r"vibration"],
}


def clean(v) -> str:
    v = str(v).strip()
    return "" if v.lower() in NONE_LIKE else v


# ------------------------------------------------------------------ source text
def parse_source(src: str) -> dict:
    """Parse archive metadata & supervisors out of source text while stripping all student names."""
    m = re.search(r"\((.*)\)\s*$", src.strip())
    parts = [p.strip() for p in (m.group(1) if m else "").split(";")]
    code_date = parts[0] if parts else ""

    sups, cosups = [], []
    sup_idx = None
    for i, p in enumerate(parts):
        if re.match(r"(?i)(?:co-?sup|ext\.?\s*sup|ind\.?\s*sup|sup)\.?", p):
            if sup_idx is None:
                sup_idx = i
            segs = re.split(r"(?i),?\s*(?=(?:co-?sup|ext\.?\s*sup|ind\.?\s*sup|mentor)\b\.?)", p)
            for seg in segs:
                seg = seg.strip(" ,;")
                is_co = bool(re.match(r"(?i)(?:co-?sup|ext\.?\s*sup|ind\.?\s*sup|mentor)\b", seg))
                seg = re.sub(r"(?i)^(?:co-?sup|ext\.?\s*sup|ind\.?\s*sup|sup|mentor)\.?\s*", "", seg).strip(" ,;")
                seg = re.sub(r"(?i),\s*ph\.?d\.?", "", seg)          # keep 'Lecturer X, PhD' as one name
                seg = re.sub(r"(?i)\ba\s*/\s*p\b", "AP", seg)        # keep 'A/P Name' together
                for name in re.split(r"\s*(?:,|&|/|\band\b)\s*", seg):
                    name = name.strip(" ,.")
                    if name:
                        (cosups if is_co else sups).append(name)

    students = []
    if sup_idx is not None and sup_idx > 1:
        students = [s.strip() for p in parts[1:sup_idx] for s in p.split(",") if s.strip()]
    elif sup_idx is None and len(parts) > 1:
        students = [s.strip() for p in parts[1:] for s in p.split(",") if s.strip()]

    year = re.search(r"(20\d{2})", code_date)
    when = code_date.split(",", 1)[1].strip() if "," in code_date else ""
    return dict(
        year=year.group(1) if year else "",
        when=when,
        supervisors=sups,
        co_supervisors=cosups,
        supervisor="; ".join(sups),
        co_supervisor="; ".join(cosups),
        students=students,
    )


# ------------------------------------------------------------------ name matching
def norm_name(s: str) -> str:
    s = re.sub(r"\(.*?\)", " ", str(s).lower())
    s = re.sub(r"\ba\s*/\s*p\b", " ", s)
    s = re.sub(r"ma['\u2019]am", " ", s)
    s = re.sub(r"\bat\s+ncdc\b.*", " ", s)
    s = re.sub(r"[^a-z\s]", " ", s)
    return " ".join(t for t in s.split() if t not in RANK_WORDS)


def sim(a: str, b: str) -> float:
    """Compare raw order AND sorted-token order so swapped first/last names match without breaking spelling edits."""
    r1 = SequenceMatcher(None, a, b).ratio()
    r2 = SequenceMatcher(None, " ".join(sorted(a.split())), " ".join(sorted(b.split()))).ratio()
    return max(r1, r2)


def match_name(raw: str, fac_norm: dict, overrides: dict) -> tuple:
    """Return (faculty_id, status, score, candidate_id)."""
    if raw in overrides:
        fid = overrides[raw]
        return ("", "rejected", 0.0, "") if fid.upper() == "NONE" else (fid, "override", 1.0, fid)
    n = norm_name(raw)
    if not n:
        return "", "empty", 0.0, ""
    exact = [f for f, fn in fac_norm.items() if fn == n]
    if exact:
        return exact[0], "exact", 1.0, exact[0]
    # Check exact token subset/superset BEFORE fuzzy matching so 'Zeeshan Zahid' maps to
    # 'Muhammad Zeeshan Zahid' rather than fuzzy-matching 'Zeeshan Shahid'.
    nt = set(n.split())
    if len(nt) >= 2:
        sub = [f for f, fn in fac_norm.items() if nt < set(fn.split())]
        if len(sub) == 1:
            return sub[0], "subset", round(sim(n, fac_norm[sub[0]]), 2), sub[0]
        sup = [f for f, fn in fac_norm.items() if len(fn.split()) >= 2 and set(fn.split()) < nt]
        if len(sup) == 1:
            return sup[0], "superset", round(sim(n, fac_norm[sup[0]]), 2), sup[0]
    scores = {f: sim(n, fn) for f, fn in fac_norm.items()}
    best = max(scores, key=scores.get)
    if scores[best] >= 0.86:
        return best, "fuzzy", round(scores[best], 2), best
    if scores[best] >= 0.72:
        return "", "review", round(scores[best], 2), best
    return "", "unmatched", round(scores[best], 2), best


# ------------------------------------------------------------------ hybrid skill mapping
def _compile_skill_regex(valid_names: set) -> list:
    compiled = []
    for name, pats in SKILL_KEYWORDS.items():
        if name not in valid_names:
            continue
        pat = re.compile(r"(?<![A-Za-z0-9_])(?:" + "|".join(pats) + r")(?![A-Za-z0-9_])", re.I)
        compiled.append((name, pat))
    return compiled


def map_skills(fyp: pd.DataFrame, skills: pd.DataFrame, map_min: float, fallback_min: float = 0.35,
               max_skills: int = 7) -> list:
    """Combine unambiguous keyword extraction (skills + tools + title) with Sentence-Transformer matching."""
    valid_names = set(skills.skill_name)
    kw_rules = _compile_skill_regex(valid_names)

    model = load_embedding_model()
    docs = (skills.skill_name + ". " + skills.description.fillna("")).tolist()
    doc_emb = EmbeddingRanker(docs, model=model).doc_emb

    # Embed both each skill item and its shorter pre-parenthesis head so long descriptions aren't diluted.
    phrases = set()
    for v in fyp.skills:
        for item in v.split(";"):
            item = item.strip()
            if not item:
                continue
            phrases.add(item)
            head = re.sub(r"\(.*?\)", "", item).strip()
            if head and head != item:
                phrases.add(head)
    distinct = sorted(phrases)
    print(f"Mapping {len(distinct)} skill phrases to {len(skills)} catalog skills ...")
    sims = model.encode(distinct, normalize_embeddings=True, show_progress_bar=False, batch_size=64) @ doc_emb.T
    lookup = {s: (skills.skill_name.iloc[int(r.argmax())], float(r.max())) for s, r in zip(distinct, sims)}

    out = []
    for r in fyp.itertuples():
        blob = f"{r.title} . {r.skills} . {r.tools}"
        picked = []
        # 1. Exact keyword matches (high precision)
        for name, pat in kw_rules:
            if pat.search(blob) and name not in picked:
                picked.append(name)
        # 2. Semantic matches from thesis skills
        items = [s.strip() for s in r.skills.split(";") if s.strip()]
        sem_candidates = []
        for s in items:
            head = re.sub(r"\(.*?\)", "", s).strip()
            best_pair = max((lookup[p] for p in (s, head) if p in lookup), key=lambda t: t[1])
            sem_candidates.append(best_pair)
        for name, sc in sorted(sem_candidates, key=lambda t: -t[1]):
            if sc >= map_min and name not in picked:
                picked.append(name)
        if not picked and sem_candidates:
            name, sc = max(sem_candidates, key=lambda t: t[1])
            if sc >= fallback_min:
                picked.append(name)
        out.append("; ".join(picked[:max_skills]))
    return out


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true", help="install into data/ (default: preview only)")
    ap.add_argument("--all-teaching", action="store_true",
                    help="also load teaching-rank professors who never supervised an archived FYP")
    ap.add_argument("--map-min", type=float, default=0.50, help="similarity needed to map a skill to the catalog")
    args = ap.parse_args()

    fyp = pd.read_csv(FYP_FILE, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    fac = pd.read_csv(FAC_FILE, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    skills = load_csv("skills")
    base = BACKUP_DIR if (BACKUP_DIR / "fyp_ideas.csv").exists() else DATA_DIR  # safe to re-run
    old_ideas = load_csv("fyp_ideas", base)
    print(f"FYP archive: {len(fyp)} rows | faculty file: {len(fac)} rows | curated ideas kept: {len(old_ideas)}")
    clash = set(old_ideas.idea_id) & set(fyp.idea_id)
    if clash:
        sys.exit(f"STOP: idea_id already used by the curated ideas: {sorted(clash)[:5]}")

    # 1. Parse source -> year & supervisors (student names dropped)
    parsed = [parse_source(s) for s in fyp.source]
    student_names = {n for p in parsed for n in p["students"]}

    # 2. Match supervisor & co-supervisor names against facultyprofiles_final.csv
    overrides = {}
    if OVERRIDES_FILE.exists():
        o = pd.read_csv(OVERRIDES_FILE, dtype=str, keep_default_na=False, encoding="utf-8-sig")
        overrides = dict(zip(o.raw_name.str.strip(), o.faculty_id.str.strip()))
    fac_norm = {r.faculty_id: norm_name(r.full_name) for r in fac.itertuples()}
    raw_names = sorted({n for p in parsed for n in p["supervisors"] + p["co_supervisors"]})
    results = {n: match_name(n, fac_norm, overrides) for n in raw_names}
    id_to_name = dict(zip(fac.faculty_id, fac.full_name))
    count = {n: sum(n in (p["supervisors"] + p["co_supervisors"]) for p in parsed) for n in raw_names}
    report = pd.DataFrame([
        dict(
            raw_name=n,
            projects=count[n],
            status=results[n][1],
            score=results[n][2],
            matched_faculty_id=results[n][0] or results[n][3],
            matched_faculty_name=id_to_name.get(results[n][0] or results[n][3], ""),
            used_in_app="yes" if results[n][1] in ACCEPTED else "NO",
        )
        for n in raw_names
    ]).sort_values(["used_in_app", "status", "projects", "raw_name"], ascending=[True, True, False, True])
    report.to_csv(REPORT_FILE, index=False, encoding="utf-8-sig")

    def ids_for(names: list) -> list:
        seen = []
        for n in names:
            fid, st, _, _ = results[n]
            if st in ACCEPTED and fid and fid not in seen:
                seen.append(fid)
        return seen

    # 3. Build fyp_ideas.csv (40 curated + 320 MCS archive)
    mapped = map_skills(fyp, skills, args.map_min)
    cost = [("None" if t == "Software" else clean(c) or "None") for t, c in zip(fyp.type, fyp.cost_band)]

    def fmt_source(code, when):
        return f"MCS FYP Archive {code} ({when})" if when else f"MCS FYP Archive {code}"

    new = pd.DataFrame({
        "idea_id": fyp.idea_id,
        "program": fyp.program.map(PROGRAM_MAP),
        "title": fyp.title.str.strip(),
        "domain": fyp.domain,
        "problem_statement": fyp.problem,
        "target_users": fyp.target_users,
        "description": fyp.description,
        "technical_skills": mapped,
        "soft_skills": "",
        "tools": fyp.tools,
        "datasets": "",
        "paper_keywords": fyp.paper_keywords,
        "difficulty": fyp.level.replace({"Low": "Beginner"}),
        "expected_duration": "2 semesters",
        "software_hardware": fyp.type,
        "deliverables": fyp.deliverables,
        "evaluation_metrics": fyp.evaluation_metrics,
        "ethics_privacy": fyp.ethics.map(clean),
        "hardware_cost_band": cost,
        "safety_note": fyp.safety_note.map(clean),
        "source": [fmt_source(c, p["when"]) for c, p in zip(fyp.archive_code, parsed)],
        "last_reviewed": date.today().isoformat(),
        "mcs_program": fyp.program,
        "archive_code": fyp.archive_code,
        "year": [p["year"] for p in parsed],
        "supervisor": [p["supervisor"] for p in parsed],
        "co_supervisor": [p["co_supervisor"] for p in parsed],
        "supervisor_ids": ["; ".join(ids_for(p["supervisors"])) for p in parsed],
        "co_supervisor_ids": ["; ".join(ids_for(p["co_supervisors"])) for p in parsed],
        "abstract": fyp.abstract,
        "detailed_skills": fyp.skills,
        "dataset_notes": fyp.datasets.map(clean),
        "origin": "MCS archive",
    })
    old = old_ideas.copy()
    old["origin"] = "Curated idea"
    ideas = pd.concat([old, new], ignore_index=True).fillna("")

    # 4. Build faculty_profiles.csv from matched MCS professors (with supervised FYP titles & programs)
    sup_titles = {}
    sup_progs = {}
    for r in new.itertuples():
        for fid in (r.supervisor_ids + ";" + r.co_supervisor_ids).split(";"):
            fid = fid.strip()
            if fid:
                sup_titles.setdefault(fid, [])
                if r.title not in sup_titles[fid]:
                    sup_titles[fid].append(r.title)
                sup_progs.setdefault(fid, set()).add(r.program)

    chosen = set(sup_titles)
    if args.all_teaching:
        chosen |= set(fac[fac.designation.isin(TEACHING_RANKS)].faculty_id)
    f = fac[fac.faculty_id.isin(chosen)].copy()

    def join_cols(*cols):
        return f[list(cols)].apply(
            lambda row: "; ".join(dict.fromkeys(x.strip() for c in row for x in str(c).split(";") if x.strip())),
            axis=1,
        )

    def program_of(fid, dep):
        progs = sup_progs.get(fid, set())
        if len(progs) > 1:
            return "All"   # supervises across both EE and CS/SE/IS
        if "Electrical" in dep:
            return "EE"
        if "Software" in dep or "Information Security" in dep:
            return "CS"
        return next(iter(progs)) if progs else "All"

    faculty = pd.DataFrame({
        "faculty_id": f.faculty_id,
        "program": [program_of(i, d) for i, d in zip(f.faculty_id, f.department)],
        "faculty_name": f.full_name,
        "department": f.department,
        "research_areas": join_cols("primary_research_areas", "secondary_research_areas"),
        "keywords": join_cols("research_keywords", "technical_skills", "tools_and_software"),
        "approved_paper_titles": f.publication_titles_for_matching,
        "supervised_fyp_titles": ["; ".join(sup_titles.get(i, [])) for i in f.faculty_id],
        "official_profile_url": f.official_profile_url,
        "lab_group": "",
        "availability": [n if n.strip() else "Not modelled (shown only if officially supplied)" for n in f.notes],
        "data_class": f.data_class,
        "designation": f.designation,
        "data_confidence": f.data_confidence,
        "supervised_count": [len(sup_titles.get(i, [])) for i in f.faculty_id],
    }).fillna("")
    faculty = faculty.sort_values(["supervised_count", "faculty_name"], ascending=[False, True]).reset_index(drop=True)

    # 5. Write preview or real data/ (backing up originals once)
    if args.write:
        out = DATA_DIR
        BACKUP_DIR.mkdir(exist_ok=True)
        for name in ("fyp_ideas.csv", "faculty_profiles.csv"):
            if not (BACKUP_DIR / name).exists():
                shutil.copy2(DATA_DIR / name, BACKUP_DIR / name)
    else:
        out = PREVIEW_DIR
        if out.exists():
            shutil.rmtree(out)
        shutil.copytree(DATA_DIR, out, ignore=shutil.ignore_patterns("backup_*"))
    ideas.to_csv(out / "fyp_ideas.csv", index=False, encoding="utf-8-sig")
    faculty.to_csv(out / "faculty_profiles.csv", index=False, encoding="utf-8-sig")

    # 6. Checks & summary
    problems = validate_catalogs(out)
    # Check that stripped student names do not leak into source/description/problem/title
    safe_cols = ["title", "problem_statement", "description", "source"]
    safe_blob = ideas[safe_cols].astype(str).agg(" ".join, axis=1).str.cat(sep=" ").lower()
    leaked = sorted(n for n in student_names if len(n) >= 8 and n.lower() in safe_blob)
    acc = report[report.used_in_app == "yes"]
    any_matched = (new.supervisor_ids != "") | (new.co_supervisor_ids != "")
    print("\n=== SUMMARY ===")
    print(f"Ideas written: {len(ideas)}  ({len(old)} curated + {len(new)} archive)   -> {out / 'fyp_ideas.csv'}")
    print(f"Archive ideas: with year={(new.year != '').sum()} | with supervisor={(new.supervisor != '').sum()} | "
          f"matched supervisor/co-sup={any_matched.sum()}")
    avg_sk = new.technical_skills.str.count(";").add(1).where(new.technical_skills != "").mean()
    print(f"Archive ideas with >=1 catalog skill: {(new.technical_skills != '').sum()} of {len(new)} "
          f"(average {avg_sk:.1f} skills/idea)")
    print(f"Supervisor strings found: {len(report)} | matched: {len(acc)} | unmatched/review: {len(report) - len(acc)}")
    print("Status breakdown:", report.status.value_counts().to_dict())
    print(f"Matched MCS professors written: {len(faculty)}  -> {out / 'faculty_profiles.csv'}")
    print(f"Student PII check in title/description/source: {len(leaked)} leaks {leaked[:5]}")
    print("Catalog validation:", "OK" if not problems else problems[:5])
    print(f"Audit report: {REPORT_FILE}")
    if not args.write:
        print("\nPREVIEW ONLY. Nothing in data\\ changed. Run with --write to install.")


if __name__ == "__main__":
    main()
