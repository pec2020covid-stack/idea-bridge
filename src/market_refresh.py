"""Automatic live market-skill refresh via official public JSON job APIs.

Zero scraping: pulls public JSON postings from Remotive + Arbeitnow (no API key required)
and optionally Adzuna when ADZUNA_APP_ID / ADZUNA_APP_KEY environment variables are set.
Writes atomically so network failures or offline runs never corrupt data/market_live_skills.csv.
"""
import os
import re
import threading
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import requests

from src.data_loader import DATA_DIR, ROOT, load_csv

LIVE_FILE = DATA_DIR / "market_live_skills.csv"
LOG_FILE = ROOT / "results" / "market_refresh.log"
TIMEOUT = 15
_LOCK = threading.Lock()

# Unambiguous keyword patterns linking job-posting text to catalog skills (word-boundary safe).
SKILL_KEYWORDS = {
    "Python": [r"python"],
    "C/C++": [r"c\+\+", r"c/c\+\+", r"embedded c"],
    "Java": [r"java"],
    "MATLAB": [r"matlab"],
    "Git and version control": [r"git", r"github", r"gitlab"],
    "SQL": [r"sql", r"mysql", r"postgresql", r"postgres", r"sqlite", r"mssql"],
    "Data preprocessing and cleaning": [r"data preprocessing", r"data cleaning", r"etl", r"data pipeline"],
    "Data visualization": [r"data visualization", r"dashboard", r"grafana", r"matplotlib", r"plotly", r"power bi", r"tableau"],
    "Statistics and probability": [r"statistical analysis", r"hypothesis testing", r"probability", r"a/b testing"],
    "Pandas and NumPy": [r"pandas", r"numpy"],
    "Big data tools (Spark)": [r"spark", r"hadoop", r"kafka", r"databricks", r"snowflake"],
    "Machine learning (scikit-learn)": [
        r"scikit-learn", r"sklearn", r"random forest", r"xgboost", r"lightgbm",
        r"machine learning", r"ml engineer",
    ],
    "Deep learning (PyTorch/TensorFlow)": [
        r"pytorch", r"tensorflow", r"keras", r"deep learning", r"neural network",
    ],
    "Time-series forecasting": [r"time-?series", r"forecasting"],
    "Explainable AI (SHAP/LIME)": [r"shap", r"lime", r"explainable ai", r"xai"],
    "TinyML / edge AI": [r"tinyml", r"edge ai", r"tflite", r"tensorrt", r"onnx"],
    "MLOps and model deployment": [r"mlops", r"mlflow", r"kubeflow", r"model deployment"],
    "Transformers and LLMs": [
        r"llm", r"llms", r"large language model", r"transformer", r"rag", r"langchain",
        r"hugging\s*face", r"openai", r"generative ai", r"genai",
    ],
    "Text classification": [r"sentiment analysis", r"text classification", r"nlp"],
    "Speech processing": [r"whisper", r"speech-?to-?text", r"text-?to-?speech", r"asr", r"tts"],
    "Information retrieval and embeddings": [r"vector database", r"faiss", r"chromadb", r"semantic search", r"embeddings"],
    "Image processing (OpenCV)": [r"opencv", r"image processing", r"computer vision"],
    "CNNs for image classification": [r"cnn", r"resnet", r"image classification"],
    "Object detection (YOLO)": [r"yolo", r"object detection"],
    "Image segmentation": [r"u-?net", r"image segmentation", r"semantic segmentation"],
    "Network security fundamentals": [
        r"cybersecurity", r"network security", r"owasp", r"penetration testing", r"pentest",
        r"vulnerability", r"security operations", r"soc analyst", r"firewall", r"zero trust", r"siem", r"wazuh",
    ],
    "Intrusion detection": [r"intrusion detection", r"ids/ips", r"snort", r"suricata", r"anomaly detection"],
    "Cryptography basics": [r"cryptograph\w*", r"encryption", r"aes", r"rsa", r"blockchain", r"pki"],
    "Malware and phishing analysis": [r"malware", r"phishing", r"ransomware", r"digital forensics", r"threat intelligence"],
    "Linux and system administration": [r"linux", r"ubuntu", r"kali", r"bash", r"shell scripting"],
    "Security tools (Wireshark, Nmap)": [r"wireshark", r"nmap", r"metasploit", r"burp suite"],
    "TCP/IP networking": [r"tcp/ip", r"networking", r"sdn", r"bgp", r"routing"],
    "Wireless protocols (Wi-Fi/BLE/LoRa/Zigbee)": [r"lora", r"lorawan", r"zigbee", r"ble", r"bluetooth", r"wi-?fi", r"5g", r"lte"],
    "Modulation and communication theory": [r"ofdm", r"mimo", r"modulation"],
    "Software-defined radio": [r"sdr", r"software-?defined radio", r"gnu radio", r"usrp"],
    "RF and antenna basics": [r"antenna", r"microstrip", r"hfss", r"mmwave", r"radar", r"rf circuit", r"rf design"],
    "Network simulation (NS-3/Packet Tracer)": [r"ns-?3", r"packet tracer", r"mininet"],
    "Web development (HTML/CSS/JS)": [
        r"react", r"next\.?js", r"angular", r"vue", r"html", r"css", r"javascript", r"typescript",
        r"tailwind", r"frontend", r"full-?stack",
    ],
    "Backend APIs (Flask/FastAPI)": [
        r"flask", r"fastapi", r"django", r"node\.?js", r"express", r"rest api", r"graphql", r"backend",
    ],
    "Software testing": [r"pytest", r"jest", r"selenium", r"playwright", r"unit testing", r"qa automation"],
    "Cloud platforms (AWS/Azure/GCP)": [r"aws", r"azure", r"gcp", r"google cloud", r"firebase", r"supabase", r"cloud"],
    "Docker and containers": [r"docker", r"kubernetes", r"k8s", r"container"],
    "CI/CD": [r"ci/cd", r"github actions", r"jenkins", r"gitlab ci", r"terraform"],
    "Requirements and UML design": [r"uml", r"requirements engineering", r"system architecture"],
    "Mobile app development": [r"flutter", r"react native", r"android", r"kotlin", r"ios", r"swift", r"mobile app"],
    "Arduino": [r"arduino"],
    "ESP32": [r"esp32", r"esp8266"],
    "STM32/ARM microcontrollers": [r"stm32", r"arm cortex"],
    "RTOS": [r"rtos", r"freertos", r"zephyr"],
    "UART/I2C/SPI protocols": [r"uart", r"i2c", r"spi", r"can bus"],
    "Sensor interfacing": [r"sensor", r"lidar", r"imu", r"gps"],
    "MQTT and IoT cloud": [r"mqtt", r"iot cloud", r"iot platform", r"coap"],
    "Raspberry Pi and embedded Linux": [r"raspberry pi", r"jetson", r"embedded linux", r"yocto"],
    "PCB design (KiCad/Altium)": [r"pcb", r"kicad", r"altium"],
    "Verilog/VHDL": [r"verilog", r"systemverilog", r"vhdl", r"rtl"],
    "FPGA toolchains (Vivado/Quartus)": [r"fpga", r"vivado", r"quartus", r"xilinx", r"zynq", r"risc-?v"],
    "Digital logic design": [r"digital logic", r"cmos", r"asic"],
    "SPICE/LTspice/Proteus simulation": [r"ltspice", r"proteus", r"pspice"],
    "Power electronics and converters": [r"dc-?dc", r"power electronics", r"mppt", r"power inverter"],
    "Solar PV system design": [r"solar", r"photovoltaic", r"pv system"],
    "Battery management systems": [r"battery management", r"bms"],
    "MATLAB/Simulink power modelling": [r"simulink"],
    "PID control and tuning": [r"pid control", r"lqr", r"mpc", r"control system"],
    "ROS": [r"ros", r"ros2", r"gazebo"],
    "Robot kinematics": [r"robotics", r"drone", r"uav", r"kinematics", r"autonomous vehicle"],
    "Digital filtering": [r"digital filter", r"kalman", r"dsp"],
    "FFT and spectral analysis": [r"fft", r"spectrogram", r"wavelet"],
    "Biomedical signal processing (ECG/EMG)": [r"ecg", r"eeg", r"emg", r"biomedical"],
    "Audio and vibration analysis": [r"librosa", r"mfcc", r"audio processing", r"acoustic"],
}


def compile_patterns(skills_df: pd.DataFrame) -> list:
    rules = []
    for r in skills_df.itertuples():
        pats = list(SKILL_KEYWORDS.get(r.skill_name, []))
        clean_name = re.sub(r"\s*\(.*?\)", "", r.skill_name).strip()
        if len(clean_name) >= 3:
            pats.append(re.escape(clean_name))
        if not pats:
            continue
        pat = re.compile(r"(?<![A-Za-z0-9_])(?:" + "|".join(dict.fromkeys(pats)) + r")(?![A-Za-z0-9_])", re.I)
        rules.append((r.skill_id, r.skill_name, pat))
    return rules


def extract_skill_counts(postings: list, skills_df: pd.DataFrame) -> pd.DataFrame:
    """Count in how many distinct postings each catalog skill appears."""
    rules = compile_patterns(skills_df)
    total = len(postings)
    counts = {sid: 0 for sid, _, _ in rules}
    for text in postings:
        blob = str(text or "")
        for sid, _, pat in rules:
            if pat.search(blob):
                counts[sid] += 1
    rows = [
        dict(
            skill_id=sid,
            skill_name=sname,
            mention_count=counts[sid],
            total_postings=total,
            mention_pct=round(100.0 * counts[sid] / total, 1) if total else 0.0,
        )
        for sid, sname, _ in rules
    ]
    return pd.DataFrame(rows).sort_values(["mention_count", "skill_name"], ascending=[False, True]).reset_index(drop=True)


def last_refresh_time(path: Path = LIVE_FILE):
    """Return datetime of last successful live market snapshot, or None if empty/missing."""
    path = Path(path)
    if not path.exists():
        return None
    try:
        df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
        if df.empty or "fetched_at" not in df.columns or not str(df.iloc[0]["fetched_at"]).strip():
            return None
        return datetime.strptime(str(df.iloc[0]["fetched_at"]).strip()[:16], "%Y-%m-%d %H:%M")
    except Exception:
        return None


def is_snapshot_stale(path: Path = LIVE_FILE, max_age_hours: float = 24.0, now: datetime = None) -> bool:
    ts = last_refresh_time(path)
    if ts is None:
        return True
    now = now or datetime.now()
    return (now - ts) >= timedelta(hours=max_age_hours)


def _fetch_remotive(limit: int = 200) -> list:
    r = requests.get("https://remotive.com/api/remote-jobs", params={"limit": limit}, timeout=TIMEOUT)
    r.raise_for_status()
    return [
        f"{j.get('title', '')} {' '.join(j.get('tags', []))} {re.sub(r'<[^>]+>', ' ', j.get('description', ''))}"
        for j in r.json().get("jobs", [])
    ]


def _fetch_arbeitnow(pages: int = 2) -> list:
    texts = []
    for page in range(1, pages + 1):
        r = requests.get("https://www.arbeitnow.com/api/job-board-api", params={"page": page}, timeout=TIMEOUT)
        r.raise_for_status()
        for j in r.json().get("data", []):
            texts.append(
                f"{j.get('title', '')} {' '.join(j.get('tags', []))} {re.sub(r'<[^>]+>', ' ', j.get('description', ''))}"
            )
    return texts


def _fetch_adzuna(country: str = "gb", pages: int = 2) -> list:
    app_id = os.environ.get("ADZUNA_APP_ID", "").strip()
    app_key = os.environ.get("ADZUNA_APP_KEY", "").strip()
    if not app_id or not app_key:
        return []
    texts = []
    for page in range(1, pages + 1):
        url = f"https://api.adzuna.com/v1/api/jobs/{country}/search/{page}"
        r = requests.get(
            url,
            params={"app_id": app_id, "app_key": app_key, "results_per_page": 50,
                    "what": "software OR engineer OR AI OR cybersecurity"},
            timeout=TIMEOUT,
        )
        r.raise_for_status()
        for j in r.json().get("results", []):
            texts.append(f"{j.get('title', '')} {j.get('description', '')}")
    return texts


def _log(msg: str) -> None:
    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with LOG_FILE.open("a", encoding="utf-8") as f:
            f.write(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}\n")
    except Exception:
        pass


def refresh_live_market(
    force: bool = False,
    max_age_hours: float = 24.0,
    out_file: Path = LIVE_FILE,
    data_dir: Path = DATA_DIR,
) -> dict:
    """Refresh live skill counts if stale or forced. Never overwrites existing data on network failure."""
    out_file = Path(out_file)
    if not force and not is_snapshot_stale(out_file, max_age_hours=max_age_hours):
        ts = last_refresh_time(out_file)
        return dict(ok=True, updated=False, postings=0, sources=[],
                    message=f"Already fresh (last updated {ts.strftime('%Y-%m-%d %H:%M')}).")

    with _LOCK:
        skills = load_csv("skills", data_dir)
        postings, sources_used, urls_used, warnings = [], [], [], []
        for label, url, fn in [
            ("Remotive Public Jobs API", "https://remotive.com/api/remote-jobs", _fetch_remotive),
            ("Arbeitnow Public Jobs API", "https://www.arbeitnow.com/api/job-board-api", _fetch_arbeitnow),
            ("Adzuna Jobs API", "https://developer.adzuna.com/", _fetch_adzuna),
        ]:
            try:
                got = fn()
                if got:
                    postings.extend(got)
                    sources_used.append(label)
                    urls_used.append(url)
            except Exception as e:
                warnings.append(f"{label}: {e}")

        if not postings:
            msg = "Could not reach public job APIs (offline or rate-limited). Previous snapshot preserved."
            _log(f"WARN {msg} ({'; '.join(warnings)})")
            return dict(ok=False, updated=False, postings=0, sources=[], warnings=warnings, message=msg)

        df = extract_skill_counts(postings, skills)
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        df["source_api"] = " + ".join(sources_used)
        df["source_url"] = "; ".join(urls_used)
        df["region"] = "Global / Remote"
        df["fetched_at"] = now

        # Atomic write so readers never see a half-written CSV
        tmp = out_file.with_suffix(".csv.tmp")
        df.to_csv(tmp, index=False, encoding="utf-8-sig")
        tmp.replace(out_file)
        msg = f"Refreshed {len(df)} skills from {len(postings)} live postings ({' + '.join(sources_used)})."
        _log(f"OK   {msg}")
        return dict(ok=True, updated=True, postings=len(postings), sources=sources_used,
                    warnings=warnings, fetched_at=now, message=msg, df=df)


def start_background_refresh_if_stale(max_age_hours: float = 24.0) -> bool:
    """Kick off a non-blocking daemon thread when the app starts if the snapshot is >24h old."""
    if not is_snapshot_stale(LIVE_FILE, max_age_hours=max_age_hours):
        return False

    def _worker():
        try:
            refresh_live_market(force=True, max_age_hours=max_age_hours)
        except Exception as e:
            _log(f"ERR  Background refresh failed: {e}")

    threading.Thread(target=_worker, name="market_refresh", daemon=True).start()
    return True
