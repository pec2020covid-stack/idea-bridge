"""Project Build & Coding Manual Generator (Hardware, Software, and Combined Hardware + Software).

Given ANY FYP idea (from the 360 MCS archive/curated catalog OR a student's own typed idea),
generates a practical, transparent, offline-safe build manual covering:
  - Project type classification: Hardware | Software | Both (Hardware + Software)
  - Hardware Manual (for Hardware / Both): components & lab instruments table (what + how to use),
    6-phase hardware simulation -> breadboard -> PCB -> testing workflow, and mandatory safety checks
  - Software & Coding Manual (for Software / Both): primary programming languages, frameworks/libraries,
    how coding is structured (copy-ready folder tree), 6-phase coding & testing workflow
  - Hardware <-> Software Integration Guide (for Both): communication protocols, data framing, edge vs host split
  - Skills checklist (mapped against the student's Profile) + downloadable Markdown manual

Every recommendation is grounded deterministically in the project's actual skills, tools, and text —
never invents fake pinouts, fake prices, or safety certifications.
"""
import re

import pandas as pd

from src.data_loader import DISCLAIMERS, split_list

HW_SKILLS = {
    "Arduino", "ESP32", "STM32/ARM microcontrollers", "RTOS", "UART/I2C/SPI protocols",
    "Sensor interfacing", "Raspberry Pi and embedded Linux", "Circuit analysis",
    "Analog circuit design (op-amps, filters)", "SPICE/LTspice/Proteus simulation",
    "PCB design (KiCad/Altium)", "Verilog/VHDL", "FPGA toolchains (Vivado/Quartus)",
    "Lab instruments (oscilloscope, multimeter)", "Soldering and hardware debugging",
    "Digital logic design", "Power systems analysis", "Power electronics and converters",
    "Electrical machines and motor control", "Solar PV system design", "Battery management systems",
    "Protection and grid standards", "PID control and tuning", "Robot kinematics",
    "PLC and SCADA basics", "RF and antenna basics", "Software-defined radio",
    "Biomedical signal processing (ECG/EMG)",
}

SW_SKILLS = {
    "Python", "Java", "SQL", "Data preprocessing and cleaning", "Data visualization",
    "Statistics and probability", "Pandas and NumPy", "Big data tools (Spark)",
    "Machine learning (scikit-learn)", "Deep learning (PyTorch/TensorFlow)",
    "Time-series forecasting", "Explainable AI (SHAP/LIME)", "TinyML / edge AI",
    "MLOps and model deployment", "Text preprocessing and tokenization",
    "Transformers and LLMs", "Text classification", "Speech processing",
    "Information retrieval and embeddings", "Image processing (OpenCV)",
    "CNNs for image classification", "Object detection (YOLO)", "Image segmentation",
    "Dataset annotation", "Network security fundamentals", "Intrusion detection",
    "Cryptography basics", "Malware and phishing analysis", "Linux and system administration",
    "Security tools (Wireshark, Nmap)", "TCP/IP networking", "Routing and switching",
    "Network simulation (NS-3/Packet Tracer)", "Web development (HTML/CSS/JS)",
    "Backend APIs (Flask/FastAPI)", "Software testing", "Cloud platforms (AWS/Azure/GCP)",
    "Docker and containers", "CI/CD", "Requirements and UML design", "Mobile app development",
    "MQTT and IoT cloud", "ROS", "MATLAB", "MATLAB/Simulink power modelling", "Simulink control design",
    "Digital filtering", "FFT and spectral analysis", "Audio and vibration analysis", "Signal feature extraction",
}

HW_TEXT_RE = re.compile(
    r"\b(arduino|esp32|esp8266|stm32|microcontroller|fpga|verilog|vhdl|vivado|quartus|pcb|kicad|altium|"
    r"antenna|microstrip|patch antenna|mmwave|mimo|hfss|cst|vna|sdr|usrp|rtl-?sdr|radar|transceiver|"
    r"solar|photovoltaic|inverter|converter|mppt|battery|bms|motor|bldc|drone|uav|quadcopter|robot|arm|rover|"
    r"sensor|lidar|imu|ecg|eeg|emg|oscilloscope|multimeter|proteus|ltspice|raspberry pi|jetson|plc|scada|circuit)\b",
    re.I,
)
SW_TEXT_RE = re.compile(
    r"\b(python|java|javascript|typescript|react|next\.?js|flutter|android|ios|mobile app|web app|website|"
    r"dashboard|fastapi|flask|django|node\.?js|sql|database|cloud|aws|docker|api|blockchain|"
    r"machine learning|deep learning|neural network|pytorch|tensorflow|scikit-learn|cnn|yolo|opencv|"
    r"nlp|llm|transformer|chatbot|rag|classifier|detection|prediction|forecasting|sentiment|phishing|malware|"
    r"intrusion|siem|wireshark|cryptograph\w*|encryption|software|algorithm|matlab|simulink|ros|mqtt)\b",
    re.I,
)
HIGH_HAZARD_RE = re.compile(
    r"\b(mains|220v|230v|high voltage|ac grid|inverter|converter|power electronics|transformer|lipo|lithium|laser|cnc|rf amplifier|transmission line)\b",
    re.I,
)


def detect_project_type(
    title: str,
    description: str = "",
    required_skills=None,
    tools: str = "",
    explicit_type: str = "",
) -> str:
    """Return 'Hardware', 'Software', or 'Both' (Hardware + Software)."""
    exp = str(explicit_type or "").strip().lower()
    if exp in ("hardware", "hw"):
        return "Hardware"
    if exp in ("software", "sw"):
        return "Software"
    if exp in ("both", "hybrid", "hardware+software", "hardware + software"):
        return "Both"

    skills = set(required_skills or [])
    text = f"{title} {description} {tools}"
    has_hw = bool(skills & HW_SKILLS) or bool(HW_TEXT_RE.search(text))
    has_sw = bool(skills & SW_SKILLS) or bool(SW_TEXT_RE.search(text))

    if has_hw and has_sw:
        return "Both"
    if has_hw:
        return "Hardware"
    return "Software"


def _hardware_components(skills: set, text: str) -> list:
    """Build tailored list of hardware modules, instruments, and usage instructions."""
    items = []
    seen = set()

    def add(part: str, purpose: str, how: str):
        if part not in seen:
            seen.add(part)
            items.append(dict(component=part, purpose=purpose, how_to_use=how))

    tl = text.lower()
    if "ESP32" in skills or "esp32" in tl or "esp8266" in tl:
        add("ESP32 Development Board (+ USB data cable)",
            "Main microcontroller with built-in Wi-Fi & BLE for edge sensing and IoT telemetry",
            "Program in C/C++ (ESP-IDF or Arduino IDE) via USB-UART; regulate supply to clean 3.3V/5V and use 3.3V-safe logic on all GPIOs.")
    if "STM32/ARM microcontrollers" in skills or "stm32" in tl or "arm cortex" in tl:
        add("STM32 Nucleo / Discovery Board + ST-Link Debugger",
            "Deterministic real-time ARM Cortex-M controller for precision timing, DSP, or motor control",
            "Configure clocks, ADC, timers, and UART/SPI/I2C pins in STM32CubeMX; write HAL/FreeRTOS firmware in STM32CubeIDE and step-debug via ST-Link.")
    if "Arduino" in skills or "arduino" in tl:
        add("Arduino Uno / Mega / Nano Microcontroller",
            "Rapid hardware prototyping controller for sensors, relays, and actuators",
            "Prototype on breadboard first; upload modular C++ sketches and verify pin voltage levels (5V vs 3.3V peripherals).")
    if "Raspberry Pi and embedded Linux" in skills or "raspberry pi" in tl or "jetson" in tl:
        add("Raspberry Pi 4/5 or NVIDIA Jetson Nano/Orin + MicroSD + Dedicated PSU",
            "Embedded Linux edge computer for on-device computer vision, ROS, or local web dashboard",
            "Flash Raspberry Pi OS / JetPack, enable SSH/I2C/CSI camera, run Python/OpenCV/ONNX models locally, and use a rated 5V/3A+ power supply.")
    if "FPGA toolchains (Vivado/Quartus)" in skills or "Verilog/VHDL" in skills or re.search(r"\b(fpga|verilog|vhdl|risc-?v|vivado|quartus)\b", tl):
        add("FPGA Development Board (Xilinx Artix-7 / Zynq / Intel Cyclone)",
            "Reconfigurable digital hardware target for RTL, DSP filters, accelerators, or RISC-V cores",
            "Write synthesizable Verilog/VHDL + testbench, verify waveforms in Vivado/Quartus simulator, map pin constraints (.xdc/.qsf), synthesize, and program bitstream via JTAG.")
    if "RF and antenna basics" in skills or re.search(r"\b(antenna|microstrip|patch|mmwave|mimo|hfss|radar|metasurface|ris)\b", tl):
        add("RF Substrate (FR-4 / Rogers RT/duroid) + 50-Ohm SMA Connectors + VNA Access",
            "Physical antenna / microwave circuit fabrication and S-parameter characterization",
            "Simulate geometry and parametric sweeps in ANSYS HFSS / CST Studio first -> export Gerber -> fabricate PCB -> solder SMA feed -> measure S11, bandwidth, and radiation pattern on MCS VNA/anechoic setup.")
    if "Software-defined radio" in skills or re.search(r"\b(sdr|usrp|rtl-?sdr|gnu radio|plutosdr|ofdm)\b", tl):
        add("SDR Transceiver / Receiver (RTL-SDR, ADALM-Pluto, or NI USRP) + Band-Matched Antenna",
            "RF front-end converting live radio signals to baseband I/Q samples over USB/Ethernet",
            "Connect antenna BEFORE powering TX (never transmit into an open port); build demodulation/DSP blocks in GNU Radio Companion or MATLAB/Python.")
    if "Sensor interfacing" in skills or "UART/I2C/SPI protocols" in skills or re.search(r"\b(sensor|imu|gps|lidar|ultrasonic|dht|mq-|current sensor|voltage sensor)\b", tl):
        add("Application Sensors + Pull-up/Level-Shifter Module",
            "Acquire physical measurements (temperature, current/voltage, IMU, gas, distance, or bio-signals)",
            "Wire VCC/GND first, attach SDA/SCL (I2C with 4.7k pull-ups) or TX/RX (UART) or analog ADC channel; calibrate sensor readings against a known lab reference instrument.")
    if "Biomedical signal processing (ECG/EMG)" in skills or re.search(r"\b(ecg|eeg|emg|heart rate|spo2|biomedical)\b", tl):
        add("Biomedical Front-End Module (e.g. AD8232 ECG / EMG sensor) + Battery-Only Power",
            "Capture low-amplitude physiological signals safely with analog filtering",
            "Power strictly from an isolated battery (NEVER mains-connected laptop charger during human contact); follow ethical/supervisor rules — prototype for academic analysis only, never medical diagnosis.")
    if "Power electronics and converters" in skills or "Solar PV system design" in skills or "Battery management systems" in skills or re.search(r"\b(solar|pv|mppt|inverter|buck|boost|bms|battery|microgrid)\b", tl):
        add("Power Stage (Solar PV Panel / DC-DC Converter / MOSFET Driver / Current & Voltage Sensors)",
            "Energy generation, power conversion, MPPT tracking, or cell monitoring & protection",
            "Model converter and control loop in MATLAB/Simulink or LTspice first -> test at low safe DC voltage with current-limited lab bench supply -> verify gate waveforms on oscilloscope before scaling load.")
    if "Electrical machines and motor control" in skills or "Robot kinematics" in skills or "PID control and tuning" in skills or re.search(r"\b(motor|bldc|servo|drone|uav|robot|rover|arm)\b", tl):
        add("Actuators / Motors + Motor Driver (L298N / ESC / H-Bridge) + Separate Motor Battery",
            "Drive wheels, robotic joints, or propellers with closed-loop feedback",
            "Keep motor power rails separate from logic/MCU rails (common ground only) with flyback diodes/capacitors; tune PID gains incrementally with emergency stop ready.")
    if "Wireless protocols (Wi-Fi/BLE/LoRa/Zigbee)" in skills or re.search(r"\b(lora|lorawan|zigbee|nrf24|ble|bluetooth|gsm|sim800)\b", tl):
        add("Wireless Transceiver Module (LoRa SX1278/RFM95, BLE, Zigbee, or Wi-Fi/Cellular)",
            "Transmit telemetry/control packets reliably over short or long campus range",
            "Attach matched antenna, verify SPI/UART register handshake, test RSSI/packet-loss at 10m -> 100m -> target range, and add packet sequence IDs.")
    if "PCB design (KiCad/Altium)" in skills or "Analog circuit design (op-amps, filters)" in skills or "Circuit analysis" in skills or "pcb" in tl:
        add("Custom PCB (KiCad / Altium Schematic & 2-Layer Layout) + Passives & Headers",
            "Convert fragile breadboard wiring into a reliable, noise-resistant final hardware prototype",
            "Capture schematic -> run Electrical Rules Check (ERC) -> route thick power traces & solid ground plane -> run DRC -> fabricate, solder, and continuity-test before powering.")
    if "PLC and SCADA basics" in skills or re.search(r"\b(plc|scada|modbus)\b", tl):
        add("PLC Trainer Kit / Relay I/O Module + Modbus/RS-485 Interface",
            "Industrial discrete control and supervisory telemetry",
            "Map digital/analog I/O addresses first, write modular ladder logic with interlocks, simulate before connecting actuators.")

    # Always include standard MCS lab test equipment for every hardware project
    add("MCS Lab Test Bench (Digital Oscilloscope, Multimeter, Bench Power Supply)",
        "Verify supply rails, inspect signals/PWM/UART waveforms, and debug hardware faults safely",
        "Always check continuity and short circuits with a multimeter BEFORE power-on; use a current-limited bench supply on first bring-up.")
    return items


def _hardware_steps(skills: set, text: str) -> list:
    tl = text.lower()
    if re.search(r"\b(antenna|microstrip|patch|mmwave|metasurface|ris)\b", tl):
        return [
            "1. Specifications & Link Budget: Define target center frequency, bandwidth, gain, and return loss (S11 < -10 dB).",
            "2. EM Simulation: Model substrate and geometry in HFSS / CST Studio; run parametric sweeps until S11, VSWR, and radiation pattern meet specs.",
            "3. Fabrication File Prep: Export verified Gerber/DXF layout with SMA feed footprint and double-check substrate permittivity & thickness.",
            "4. Fabrication & Soldering: Etch/mill the PCB prototype and cleanly solder 50-Ohm SMA connectors without excess solder blobs.",
            "5. VNA & Radiation Testing: Calibrate MCS VNA (SOLT), measure S11/S21, compare measured vs simulated curves, and document discrepancies.",
            "6. Final Enclosure & Viva Demo: Mount securely on non-conductive support and prepare simulated vs measured comparison plots.",
        ]
    if re.search(r"\b(fpga|verilog|vhdl|risc-?v|vivado|quartus)\b", tl):
        return [
            "1. Block-Level Architecture: Draw datapath, FSM states, clock domains, and memory/IO interfaces before writing RTL.",
            "2. Modular RTL Coding: Write clean synthesizable Verilog/VHDL modules with synchronous resets and clear bit widths.",
            "3. Functional Verification: Build self-checking testbenches; inspect timing waveforms in Vivado/ModelSim and compare against a Python/MATLAB golden reference.",
            "4. Synthesis & Timing Closure: Run synthesis & implementation; inspect LUT/BRAM/DSP utilization and fix any negative setup/hold slack.",
            "5. On-Board Hardware Validation: Assign board pin constraints (.xdc), generate bitstream, flash FPGA, and verify outputs via UART/ILA/oscilloscope.",
            "6. Benchmarking: Report resource utilization, max clock frequency (MHz), latency, and speedup vs software baseline.",
        ]
    return [
        "1. System Block Diagram & Simulation: Draw power, sensor, controller, and actuator blocks; simulate critical circuits/control loops in Proteus, LTspice, or MATLAB/Simulink first.",
        "2. Component Verification & Power Budget: Calculate total current draw (especially peaks for Wi-Fi/motors), check voltage compatibility (3.3V vs 5V), and continuity-test before power-on.",
        "3. Single-Module Bring-Up (Breadboard): Test each sensor, display, or radio module in its own tiny standalone test sketch before wiring everything together.",
        "4. Firmware & Control Implementation: Combine verified drivers cleanly (state machine or FreeRTOS tasks), add serial debug logs, and calibrate sensor thresholds.",
        "5. Final Hardware Integration (PCB / Perfboard & Enclosure): Move stable wiring onto a KiCad/Altium PCB or clean perfboard with labeled connectors and strain relief.",
        "6. Lab Characterization & Viva Evidence: Capture oscilloscope waveforms, accuracy/error tables, and a short backup demo video in case a hardware cable loosens during viva.",
    ]


def _software_stack(skills: set, text: str, tools: str) -> dict:
    """Determine recommended programming languages, frameworks, and copy-ready project structure."""
    tl = f"{text} {tools}".lower()
    layers = []
    languages = []

    def add_lang(lang: str):
        if lang not in languages:
            languages.append(lang)

    def add_layer(layer: str, tech: str, how: str):
        layers.append(dict(layer=layer, technology=tech, how_to_use=how))

    is_ml = bool(skills & {
        "Machine learning (scikit-learn)", "Deep learning (PyTorch/TensorFlow)", "Transformers and LLMs",
        "Text classification", "Image processing (OpenCV)", "CNNs for image classification",
        "Object detection (YOLO)", "Image segmentation", "Time-series forecasting", "Explainable AI (SHAP/LIME)",
        "Speech processing", "Information retrieval and embeddings", "TinyML / edge AI",
    }) or bool(re.search(r"\b(machine learning|deep learning|pytorch|tensorflow|yolo|nlp|llm|ai|cnn|classifier|detection|forecasting)\b", tl))
    is_cv = bool(skills & {"Image processing (OpenCV)", "CNNs for image classification", "Object detection (YOLO)", "Image segmentation"}) or bool(re.search(r"\b(opencv|yolo|computer vision|image|segmentation|ocr|face|camera)\b", tl))
    is_nlp = bool(skills & {"Transformers and LLMs", "Text classification", "Text preprocessing and tokenization", "Information retrieval and embeddings"}) or bool(re.search(r"\b(nlp|llm|rag|transformer|urdu|chatbot|phishing|sentiment|text)\b", tl))
    is_cyber = bool(skills & {"Network security fundamentals", "Intrusion detection", "Cryptography basics", "Malware and phishing analysis", "Security tools (Wireshark, Nmap)"}) or bool(re.search(r"\b(cyber|intrusion|malware|phishing|cryptograph|siem|wireshark|nmap|firewall|pentest|forensics|blockchain)\b", tl))
    is_web = bool(skills & {"Web development (HTML/CSS/JS)", "Backend APIs (Flask/FastAPI)"}) or bool(re.search(r"\b(web|react|next\.?js|dashboard|portal|fastapi|flask|django|node\.?js|html|frontend|full-?stack)\b", tl))
    is_mobile = "Mobile app development" in skills or bool(re.search(r"\b(flutter|android|ios|mobile app|react native|kotlin)\b", tl))
    is_embedded_sw = bool(skills & {"Arduino", "ESP32", "STM32/ARM microcontrollers", "RTOS", "C/C++"}) or bool(re.search(r"\b(stm32|esp32|arduino|freertos|firmware|embedded c)\b", tl))
    is_matlab = bool(skills & {"MATLAB", "MATLAB/Simulink power modelling", "Simulink control design"}) or bool(re.search(r"\b(matlab|simulink)\b", tl))
    is_ros = "ROS" in skills or bool(re.search(r"\b(ros|ros2|gazebo)\b", tl))
    is_sql = "SQL" in skills or bool(re.search(r"\b(sql|postgres|mysql|sqlite|database|mongodb|firebase)\b", tl))
    is_dsp = bool(skills & {
        "Digital filtering", "FFT and spectral analysis", "Audio and vibration analysis",
        "Signal feature extraction", "Software-defined radio", "Biomedical signal processing (ECG/EMG)",
    }) or bool(re.search(r"\b(dsp|fft|ofdm|mimo|beamforming|modulation|sdr|gnu radio|signal processing|audio|speech|radar|channel estimation)\b", tl))
    is_net_cloud = bool(skills & {
        "TCP/IP networking", "Routing and switching", "Network simulation (NS-3/Packet Tracer)",
        "Cloud platforms (AWS/Azure/GCP)", "Docker and containers", "CI/CD", "MQTT and IoT cloud",
    }) or bool(re.search(r"\b(ns-?3|packet tracer|mininet|sdn|docker|kubernetes|cloud|aws|azure|gcp|mqtt|iot|vanet|manet|5g|6g)\b", tl))

    # Languages + Layers
    if is_embedded_sw:
        add_lang("C / C++ (Embedded Firmware)")
        add_layer("Embedded Firmware", "C / C++ (ESP-IDF / STM32CubeIDE / PlatformIO / FreeRTOS)",
                  "Structure firmware into separate driver files (`sensors.c`, `comms.c`, `control.c`) with non-blocking timers or FreeRTOS tasks.")
    if is_ml or is_cv or is_nlp or is_cyber or is_dsp or is_net_cloud or (not is_embedded_sw and not is_matlab and not is_mobile):
        add_lang("Python 3.11+")
    if is_matlab:
        add_lang("MATLAB / Simulink")
        add_layer("Engineering Simulation & DSP", "MATLAB / Simulink",
                  "Keep simulation parameters in a single config script, plot SNR/BER/step-response curves, and export clean CSV data for thesis figures.")
    if is_web:
        add_lang("JavaScript / TypeScript (HTML/CSS)" if re.search(r"\b(react|next|vue|angular|javascript|typescript|web)\b", tl) else "Python + HTML/CSS")
    if is_mobile:
        add_lang("Dart (Flutter) or Kotlin (Android)")
    if is_sql:
        add_lang("SQL (PostgreSQL / SQLite)")
    if "Java" in skills and not is_mobile:
        add_lang("Java")

    if is_ml:
        ml_libs = ["Python (NumPy, Pandas, scikit-learn)"]
        if is_cv:
            ml_libs.append("OpenCV + PyTorch / Ultralytics YOLO")
        if is_nlp:
            ml_libs.append("Hugging Face Transformers / Sentence-Transformers")
        if "Explainable AI (SHAP/LIME)" in skills or "explainable" in tl or "shap" in tl:
            ml_libs.append("SHAP / LIME explainability")
        if "TinyML / edge AI" in skills or "tinyml" in tl or "tflite" in tl:
            ml_libs.append("TensorFlow Lite / ONNX Runtime (INT8 quantization)")
        add_layer("AI / ML Modeling", " · ".join(ml_libs),
                  "Split data BEFORE any preprocessing (avoid leakage), start with a fast baseline (TF-IDF/LogReg or small CNN), track 5-fold CV + held-out test metrics, and save trained artifacts with joblib/ONNX.")

    if is_dsp and not is_matlab:
        add_layer("Signal Processing & Simulation", "Python (SciPy, NumPy, Matplotlib) / GNU Radio / MATLAB",
                  "Implement filtering, FFT/spectral analysis, and modulation/demodulation in modular functions; validate against synthetic test signals and plot SNR/BER/frequency-response figures.")

    if is_net_cloud:
        add_layer("Networking, IoT & Cloud Services", "NS-3 / Mininet / MQTT (Mosquitto) / Docker + Cloud (AWS/Azure/GCP)",
                  "Reproduce network topologies or containerized services cleanly via config/Dockerfiles; log throughput, latency, packet loss, and reliability under load.")

    if is_cyber:
        add_layer("Security Analysis & Networking", "Python (Scapy / PyShark / cryptography) + Wireshark / Suricata / Nmap (isolated lab only)",
                  "Run all packet capture, intrusion detection, or malware experiments strictly inside an isolated VM/home lab; parse PCAP/logs into feature tables for rule + ML detection.")

    if is_ros:
        add_layer("Robotics Middleware", "ROS 2 (Python rclpy / C++ rclcpp) + Gazebo / RViz",
                  "Simulate robot URDF, sensors, and SLAM/navigation in Gazebo first before deploying identical ROS 2 nodes to real hardware.")

    if is_web:
        fe = "React / Next.js (TypeScript + Tailwind CSS)" if re.search(r"\b(react|next|typescript|full-?stack)\b", tl) else "Streamlit or HTML/CSS/JS"
        be = "FastAPI / Flask (Python REST API)" if "Python 3.11+" in languages else "Node.js (Express) / FastAPI"
        add_layer("Backend API & Business Logic", be,
                  "Expose clean JSON endpoints (`/predict`, `/telemetry`, `/items`) with input validation (Pydantic), error handling, and Swagger docs.")
        add_layer("Frontend / Dashboard UI", fe,
                  "Connect UI cleanly to backend API endpoints; show live loading states, clear explanations, and responsive mobile/desktop layout.")
    elif is_ml or is_cyber:
        add_layer("Demo Interface / API", "FastAPI + Streamlit (or CLI + clean web demo)",
                  "Wrap your trained model or analyzer in a clean interface so examiners can type live test inputs during viva without touching notebooks.")

    if is_mobile:
        add_layer("Mobile Application", "Flutter (Dart — single codebase for Android & iOS) or Android Kotlin",
                  "Separate UI screens from API/model service calls; for on-device AI export lightweight `.tflite` / ONNX models.")

    if is_sql:
        add_layer("Database & Persistence", "SQLite (prototype) -> PostgreSQL / Supabase (production)",
                  "Define normalized tables with primary/foreign keys, parameterized SQL queries (zero SQL injection), and hashed passwords for any user accounts.")

    if not layers:
        primary_tech = ", ".join(languages) if languages else "Python 3.11+"
        add_layer("Core Application & Algorithm Logic", primary_tech,
                  "Break your core workflow into clean, testable modules (`src/`) with clear input/output schemas and reproducible configuration files.")
        add_layer("User Interface & Viva Demo", "Streamlit / Web UI or documented CLI",
                  "Provide an interactive screen or single-command demo with sample inputs so examiners can verify outputs live during viva.")

    add_layer("Testing, Git & Packaging", "Git + GitHub · pytest (unit tests) · requirements.txt / Docker",
              "Keep a clean `README.md`, pin dependencies, write unit tests for core functions, and never commit API keys or raw private data.")

    # Copy-ready recommended folder structure
    if is_embedded_sw and (is_ml or is_web):
        tree = (
            "project-root/\n"
            "├── firmware/             # C/C++ MCU code (sensors, comms, control)\n"
            "├── hardware/             # KiCad/Altium schematics, PCB Gerbers, BOM\n"
            "├── backend/              # Python FastAPI / MQTT ingest + ML inference\n"
            "├── frontend/             # Web/Mobile dashboard (React / Streamlit / Flutter)\n"
            "├── notebooks/            # Data exploration & model training experiments\n"
            "├── tests/                # Unit & integration tests (pytest)\n"
            "└── README.md             # Setup, wiring diagram & viva demo steps"
        )
    elif is_ml:
        tree = (
            "project-root/\n"
            "├── data/                 # Raw & cleaned datasets (cite licenses; no PII)\n"
            "├── src/                  # Reusable preprocessing, features, model & inference code\n"
            "├── scripts/              # train.py, evaluate.py, prefetch/prepare scripts\n"
            "├── models/               # Saved model weights & metadata (.joblib / .pt / .onnx)\n"
            "├── app/                  # FastAPI API + Web UI (Streamlit / React)\n"
            "├── results/              # Confusion matrix, metrics CSV & comparison plots\n"
            "├── tests/                # pytest unit tests (preprocessing, leakage, API)\n"
            "└── requirements.txt"
        )
    else:
        tree = (
            "project-root/\n"
            "├── src/                  # Core application modules & business logic\n"
            "├── api/                  # REST API routes & input validation schemas\n"
            "├── ui/                   # Frontend pages / components\n"
            "├── data/                 # Schema migrations, seed catalogs & sample fixtures\n"
            "├── tests/                # Automated unit & end-to-end tests\n"
            "├── .env.example          # Required environment variables (no real secrets)\n"
            "└── README.md"
        )

    steps = [
        "1. Project Setup & Git Workflow: Create a clean virtual environment (`conda` or `venv`), initialize Git with `.gitignore`, and set up the folder structure above.",
        "2. Data & Input Specification: Confirm your exact inputs/outputs, dataset license (for ML/AI), or database schema (for Web/Software) before writing features.",
        "3. Build the Simplest Working Baseline First: Code an end-to-end vertical slice (1 working model or 1 working API+screen) in Week 1-2 before adding advanced features.",
        "4. Iterate & Benchmark Objectively: Compare your improved method against the baseline using domain metrics (Macro-F1 / mAP / latency / accuracy / unit test coverage).",
        "5. Integrate Clean UI & Error Handling: Build a responsive interface that handles empty, invalid, and offline inputs gracefully without crashing.",
        "6. Automated Tests, Docs & Viva Rehearsal: Run `pytest`, document setup steps in `README.md`, and keep a local offline cache/sample inputs ready for viva.",
    ]
    return dict(languages=languages, layers=layers, folder_tree=tree, steps=steps)


def _integration_guide(skills: set, text: str) -> list:
    """Explain how Hardware and Software connect reliably for combined ('Both') FYPs."""
    tl = text.lower()
    points = []
    if "MQTT and IoT cloud" in skills or re.search(r"\b(mqtt|iot|esp32|wi-?fi|cloud|dashboard)\b", tl):
        points.append(("Communication Bridge (IoT / Telemetry)",
                       "Publish compact JSON sensor payloads from ESP32/Raspberry Pi over **MQTT** (Mosquitto/HiveMQ) or **HTTP POST (FastAPI)** every 1-5 seconds with device ID + ISO timestamp."))
    if "UART/I2C/SPI protocols" in skills or re.search(r"\b(arduino|stm32|serial|uart|ble|bluetooth)\b", tl):
        points.append(("Local Serial / BLE Link",
                       "Stream newline-delimited CSV/JSON packets over **USB UART (115200 baud)** or **BLE GATT** into Python (`pyserial` / `bleak`) with a simple checksum to drop corrupted frames."))
    if "ROS" in skills or re.search(r"\b(ros|ros2|drone|uav|robot|lidar)\b", tl):
        points.append(("Robotics Bridge (ROS 2 / MAVLink)",
                       "Bridge low-level microcontroller motor/IMU loops to high-level Python/C++ perception nodes via **micro-ROS**, **ROS 2 Topics**, or **MAVLink** (for UAVs)."))
    if "TinyML / edge AI" in skills or re.search(r"\b(tinyml|edge ai|tflite|jetson|raspberry pi)\b", tl):
        points.append(("Edge vs Host Compute Split",
                       "Train models on PC/Colab in PyTorch/TensorFlow -> export quantized **INT8 TFLite / ONNX** -> deploy on ESP32/STM32/Raspberry Pi for real-time low-latency inference without internet."))
    if not points:
        points.append(("Hardware-to-Software Data Link",
                       "Define one clean interface contract between hardware and software (UART/USB Serial, Wi-Fi REST API, or MQTT JSON) and log raw hardware packets to CSV so software can be tested offline without hardware attached."))
    points.append(("Integration Testing Rule (Saves Weeks!)",
                   "Build a tiny **software mock generator** that replays recorded hardware packets so the software/ML teammate can code & test independently while hardware is still on the breadboard."))
    return points


def build_project_manual(
    title: str,
    description: str = "",
    required_skills=None,
    student_skill_names=None,
    tools: str = "",
    domain: str = "",
    explicit_type: str = "",
    safety_note: str = "",
    deliverables: str = "",
    evaluation_metrics: str = "",
) -> dict:
    """Generate a complete Hardware / Software / Combined Build & Coding Manual for any FYP idea."""
    req_list = list(dict.fromkeys(str(s).strip() for s in (required_skills or []) if str(s).strip()))
    req_set = set(req_list)
    stu_lower = {str(s).strip().lower() for s in (student_skill_names or []) if str(s).strip()}
    have = [s for s in req_list if s.lower() in stu_lower]
    need = [s for s in req_list if s.lower() not in stu_lower]

    full_text = f"{title}. {description}. {domain}. {tools}. {'; '.join(req_list)}"
    proj_type = detect_project_type(title, description, req_list, tools, explicit_type)

    hw_components = _hardware_components(req_set, full_text) if proj_type in ("Hardware", "Both") else []
    hw_steps = _hardware_steps(req_set, full_text) if proj_type in ("Hardware", "Both") else []
    sw_guide = _software_stack(req_set, full_text, tools) if proj_type in ("Software", "Both") else None
    integration = _integration_guide(req_set, full_text) if proj_type == "Both" else []

    high_hazard = bool(safety_note) or bool(HIGH_HAZARD_RE.search(full_text))
    safety_text = ""
    if proj_type in ("Hardware", "Both"):
        bits = []
        if safety_note:
            bits.append(str(safety_note).strip())
        elif high_hazard:
            bits.append("Involves power electronics, batteries, RF, or mechanical actuation — test at low voltage with current-limited supply under MCS lab supervision.")
        bits.append(DISCLAIMERS["hardware"])
        safety_text = " ".join(bits)

    type_badge = {
        "Hardware": "Hardware Project",
        "Software": "Software Project",
        "Both": "Combined Hardware + Software Project",
    }[proj_type]

    # Build clean downloadable Markdown version of the manual
    md = [
        f"# FYP Build & Coding Manual — {title}",
        f"**Project Type:** {type_badge}" + (f"  \n**Domain:** {domain}" if domain else ""),
        f"**Skills You Have:** {', '.join(have) or '-'}  \n**Skills To Learn:** {', '.join(need) or '-'}",
    ]
    if tools:
        md.append(f"**Listed Tools:** {tools}")
    if deliverables:
        md.append(f"**Expected Deliverables:** {deliverables}")
    if evaluation_metrics:
        md.append(f"**Evaluation Metrics:** {evaluation_metrics}")

    if hw_components:
        md.append("\n## Hardware Components, Lab Equipment & How to Use Them")
        for c in hw_components:
            md.append(f"- **{c['component']}** — *{c['purpose']}*  \n  How to use: {c['how_to_use']}")
        md.append("\n### Step-by-Step Hardware Build Manual")
        md.extend(f"- {s}" for s in hw_steps)
        if safety_text:
            md.append(f"\n> **Safety Note:** {safety_text}")

    if sw_guide:
        md.append("\n## Software & Coding Manual")
        md.append(f"**Recommended Programming Languages:** {', '.join(sw_guide['languages'])}")
        for lyr in sw_guide["layers"]:
            md.append(f"- **{lyr['layer']} ({lyr['technology']}):** {lyr['how_to_use']}")
        md.append("\n### Recommended Code Folder Structure\n```text\n" + sw_guide["folder_tree"] + "\n```")
        md.append("\n### Step-by-Step Coding Workflow")
        md.extend(f"- {s}" for s in sw_guide["steps"])

    if integration:
        md.append("\n## Hardware ↔ Software Integration Guide")
        for head, desc in integration:
            md.append(f"- **{head}:** {desc}")

    return dict(
        project_type=proj_type,
        type_badge=type_badge,
        have_skills=have,
        need_skills=need,
        listed_tools=split_list(tools.replace(",", ";")) if tools else [],
        hardware_components=pd.DataFrame(hw_components) if hw_components else pd.DataFrame(),
        hardware_steps=hw_steps,
        safety_text=safety_text,
        software=sw_guide,
        integration=integration,
        deliverables=deliverables,
        evaluation_metrics=evaluation_metrics,
        markdown="\n\n".join(md),
    )
