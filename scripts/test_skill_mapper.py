"""Quick check of the skill-to-niche mapper. Run from the project root:  python scripts\test_skill_mapper.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from src.recommender import load_embedding_model
from src.skill_mapper import suggest_niche

skills = pd.read_csv("data/skills.csv")
model = load_embedding_model()
for text in ["TensorFlow", "Docker", "AutoCAD", "public speaking", "Python", "Excel", "PyTorch", "Arduino"]:
    r = suggest_niche(text, skills, model)
    print(f"{text:18} -> {r['category']:32} score={r['score']:<5} same-as={r['matched_skill_name']}")
