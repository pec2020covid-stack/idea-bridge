"""Unit tests for Hardware, Software, and Combined Build & Coding Manual generator."""
from src.data_loader import DISCLAIMERS, load_csv, split_list
from src.project_manual import build_project_manual, detect_project_type


def test_detect_project_type_auto_and_explicit():
    assert detect_project_type("28 GHz 5G Microstrip Patch Antenna Design using HFSS") == "Hardware"
    assert detect_project_type("RISC-V Pipelined Core on Xilinx Artix-7 FPGA in Verilog") == "Hardware"
    assert detect_project_type("Explainable Urdu-English Phishing Detector Web App in Python and FastAPI") == "Software"
    assert detect_project_type(
        "Smart Campus Solar Microgrid Monitor using ESP32, Current Sensors, MQTT and React Dashboard"
    ) == "Both"

    # Explicit overrides win
    assert detect_project_type("My Custom Idea", explicit_type="Hardware") == "Hardware"
    assert detect_project_type("My Custom Idea", explicit_type="Software") == "Software"
    assert detect_project_type("My Custom Idea", explicit_type="Both") == "Both"
    assert detect_project_type("My Custom Idea", explicit_type="Hardware + Software") == "Both"


def test_hardware_only_manual_antenna_and_fpga():
    ant = build_project_manual(
        title="28 GHz 5G Microstrip Patch Antenna Array",
        description="Simulate and fabricate a microstrip patch antenna array on Rogers substrate and measure S11 on VNA.",
        required_skills=["RF and antenna basics", "Lab instruments (oscilloscope, multimeter)"],
        student_skill_names=["Lab instruments (oscilloscope, multimeter)"],
        explicit_type="Hardware",
    )
    assert ant["project_type"] == "Hardware"
    assert not ant["hardware_components"].empty
    assert list(ant["hardware_components"].columns) == ["component", "purpose", "how_to_use"]
    assert any("SMA" in c or "VNA" in c for c in ant["hardware_components"]["component"])
    assert any("HFSS" in s or "VNA" in s for s in ant["hardware_steps"])
    assert ant["software"] is None
    assert ant["integration"] == []
    assert DISCLAIMERS["hardware"] in ant["safety_text"]
    assert ant["have_skills"] == ["Lab instruments (oscilloscope, multimeter)"]
    assert ant["need_skills"] == ["RF and antenna basics"]
    assert "Hardware Components" in ant["markdown"]

    fpga = build_project_manual(
        title="Hardware AES-256 Accelerator on FPGA",
        description="RTL implementation in Verilog synthesized in Vivado.",
        required_skills=["Verilog/VHDL", "FPGA toolchains (Vivado/Quartus)"],
        explicit_type="Hardware",
    )
    assert fpga["project_type"] == "Hardware"
    assert any("FPGA" in c for c in fpga["hardware_components"]["component"])
    assert any("RTL" in s or "Vivado" in s for s in fpga["hardware_steps"])


def test_software_only_manual_ml_web_cyber():
    sw = build_project_manual(
        title="Explainable Urdu-English Phishing Detection Platform",
        description="FastAPI REST backend + React dashboard + Hugging Face Transformer classifier with SHAP explanations.",
        required_skills=[
            "Python",
            "Transformers and LLMs",
            "Explainable AI (SHAP/LIME)",
            "Backend APIs (Flask/FastAPI)",
            "Web development (HTML/CSS/JS)",
            "Malware and phishing analysis",
        ],
        student_skill_names=["Python", "SQL"],
    )
    assert sw["project_type"] == "Software"
    assert sw["hardware_components"].empty
    assert sw["hardware_steps"] == []
    assert sw["safety_text"] == ""
    assert sw["integration"] == []
    assert sw["software"] is not None
    assert "Python 3.11+" in sw["software"]["languages"]
    assert any("JavaScript" in lg for lg in sw["software"]["languages"])
    assert len(sw["software"]["layers"]) >= 4
    assert "project-root/" in sw["software"]["folder_tree"]
    assert len(sw["software"]["steps"]) == 6
    assert sw["have_skills"] == ["Python"]
    assert "Transformers and LLMs" in sw["need_skills"]
    assert "Software & Coding Manual" in sw["markdown"]


def test_combined_hardware_and_software_manual():
    both = build_project_manual(
        title="Smart Solar PV Microgrid Fault Monitor with ESP32, TinyML & Flutter App",
        description="ESP32 reads solar voltage/current sensors, runs quantized TinyML fault detection, publishes via MQTT to FastAPI & Flutter dashboard.",
        required_skills=[
            "ESP32",
            "Solar PV system design",
            "Sensor interfacing",
            "TinyML / edge AI",
            "MQTT and IoT cloud",
            "Python",
            "Mobile app development",
        ],
        student_skill_names=["ESP32", "Python"],
    )
    assert both["project_type"] == "Both"
    assert not both["hardware_components"].empty
    assert len(both["hardware_steps"]) == 6
    assert DISCLAIMERS["hardware"] in both["safety_text"]
    assert both["software"] is not None
    assert any("C / C++" in lg for lg in both["software"]["languages"])
    assert "Python 3.11+" in both["software"]["languages"]
    assert any("Flutter" in lg for lg in both["software"]["languages"])
    assert len(both["integration"]) >= 2
    assert any("MQTT" in h or "MQTT" in d for h, d in both["integration"])
    assert "Hardware ↔ Software Integration Guide" in both["markdown"]


def test_all_360_catalog_ideas_build_manuals_cleanly():
    ideas = load_csv("fyp_ideas")
    assert len(ideas) >= 350
    for r in ideas.itertuples():
        manual = build_project_manual(
            title=r.title,
            description=getattr(r, "problem_statement", ""),
            required_skills=split_list(r.technical_skills),
            tools=getattr(r, "tools", ""),
            domain=getattr(r, "domain", ""),
            explicit_type=getattr(r, "software_hardware", ""),
            safety_note=getattr(r, "safety_note", ""),
        )
        assert manual["project_type"] in ("Hardware", "Software", "Both")
        assert manual["markdown"]
        if manual["project_type"] in ("Hardware", "Both"):
            assert not manual["hardware_components"].empty
            assert len(manual["hardware_steps"]) >= 5
            assert DISCLAIMERS["hardware"] in manual["safety_text"]
        if manual["project_type"] in ("Software", "Both"):
            assert manual["software"] is not None
            assert len(manual["software"]["languages"]) >= 1
            assert len(manual["software"]["layers"]) >= 2
            assert len(manual["software"]["steps"]) >= 5
        if manual["project_type"] == "Both":
            assert len(manual["integration"]) >= 1
