"""Print the top niches for each demo student. Run from the project root:  python scripts\test_niche_engine.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from src.niche_engine import compute_niches

pd.set_option("display.width", 200)
courses = pd.read_csv("data/courses.csv")
cmap = pd.read_csv("data/course_skill_map.csv")
skills = pd.read_csv("data/skills.csv")
students = pd.read_csv("data/demo_students.csv")
for sid in ["EE001", "EE002", "EE003", "EE004"]:
    print(f"\n=== {sid} ===")
    print(compute_niches(students[students.anon_student_id == sid], courses, cmap, skills, "EE").head(5).to_string(index=False))
