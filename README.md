# Idea Bridge

An AI-assisted academic, career and FYP discovery app for MCS students (semester ML project).
Mobile-friendly Streamlit web app · Python · SQLite · scikit-learn · Sentence-Transformers · NetworkX.

> All courses, student records and faculty profiles in this repository are **synthetic (MCS-like)** until
> replaced with official or approved data. Similarity and alignment scores are **not probabilities** and the app
> makes **no** employment, salary or supervisor-allocation predictions.

## 1. Setup (Windows, Anaconda Prompt)

```bash
cd %USERPROFILE%\Documents\idea-bridge
conda create -n idea_bridge python=3.11 -y
conda activate idea_bridge
pip install -r requirements.txt
```

## 2. Run order

| # | Command | Internet? | What it does |
|---|---|---|---|
| 1 | `python scripts/validate_data.py` | no | Checks every CSV (columns, duplicates, broken references) |
| 2 | `python scripts/init_db.py --reset` | no | Creates `pathfinder.db` with demo users, profiles, skills |
| 3 | `pytest -q` | no | 25 unit tests (degree audit, formula, metrics, access, API fallback) |
| 4 | `python scripts/precompute_embeddings.py` | **yes, once** | Downloads all-MiniLM-L6-v2 and caches embeddings |
| 5 | `python scripts/fetch_arxiv_training_data.py` | **yes** | ~3,200 labelled arXiv abstracts for the classifier |
| 6 | `python scripts/train_domain_classifier.py` | no | Trains/compares 5 models, saves the best + results |
| 7 | `python scripts/prefetch_papers.py` | **yes** | Caches papers for every idea and query (offline demo) |
| 8 | `streamlit run app.py` | no | Starts the app at http://localhost:8501 |
| 9 | `python scripts/make_labelling_sheet.py` | no | Top-5 results per method + blind labelling sheets |
| 10 | `python scripts/compute_metrics.py` | no | Precision@5, mean relevance, NDCG@5, agreement |

## 3. Folder structure

```
idea-bridge/
├── app.py                     Streamlit entry point (all screens + navigation)
├── requirements.txt / README.md / .gitignore / .streamlit/config.toml
├── data/                      Static catalogs (edit in Excel, save as "CSV UTF-8")
│   ├── skills.csv                 95 skills in 14 categories
│   ├── career_roles.csv           20 roles (10 general + 10 EE)
│   ├── role_skill_weights.csv     importance (0-1) of each skill per role
│   ├── courses.csv                EE (full, synthetic) + CS (limited extension)
│   ├── prerequisites.csv          prerequisite -> course edges
│   ├── degree_requirements.csv    core / elective / total credits per program
│   ├── course_skill_map.csv       which course teaches which skill (strength 0-1)
│   ├── fyp_ideas.csv              40 ideas (22 EE, 9 CS, 9 interdisciplinary)
│   ├── faculty_profiles.csv       13 SYNTHETIC placeholders (1 intentionally incomplete)
│   ├── datasets.csv               28 public datasets with licence + limitations
│   ├── demo_users.csv / demo_profiles.csv / demo_student_skills.csv / demo_students.csv
│   ├── eval_queries.csv           18 evaluation queries
│   ├── job_market_skills.csv      EMPTY template - fill only from a licensed, dated dataset
│   ├── salary_ranges.csv          EMPTY template - panel stays hidden while empty
│   └── paper_cache/cached_papers.json
├── src/
│   ├── data_loader.py         paths, disclaimers, safe CSV loading, validation
│   ├── database.py            SQLite tables, demo login, role checks, saved items
│   ├── degree_audit.py        prerequisite graph, progress, eligible/blocked, bottlenecks
│   ├── career_matching.py     weighted alignment formula, missing skills, course suggestions
│   ├── recommender.py         TF-IDF, Sentence-Transformer and hybrid ranking
│   ├── faculty_matching.py    research-interest similarity
│   ├── paper_api.py           Semantic Scholar / arXiv + cache + de-duplication
│   ├── domain_classifier.py   supervised research-domain classifier (arXiv-trained)
│   └── evaluation.py          Precision@k, mean normalised relevance, NDCG@k, kappa
├── scripts/                   one-off steps (see run order)
├── notebooks/                 01 data, 02 TF-IDF, 03 embeddings, 04 classifier
├── tests/                     pytest suite (uses tests/fixtures = frozen synthetic data)
├── models/                    trained classifier + embeddings cache
├── results/                   generated metrics/plots (empty until you run the scripts)
└── private_data/              real data only - git-ignored
```

## 4. Demo accounts

| Username | Tests |
|---|---|
| student_demo1 (EE001) | normal progress, semester 5 in progress |
| student_demo2 (EE002) | failed + repeated courses, blocked courses, missing grade |
| student_demo3 (EE003) | new student, no records (0%) |
| student_demo4 (EE004) | everything completed (100%) |
| student_demo5 (EE005) | invalid course code, withdrawal |
| student_cs_demo (CS001) | CS program filter |
| advisor_demo / admin_demo | role-restricted views |

## 5. Data sources and classes

Public (UCI, Kaggle, PhysioNet, UNB CIC, arXiv, Semantic Scholar), Synthetic (courses, demo students, faculty
placeholders), Cached API data (papers). Every dataset row has a `verified_by_team` column - open each URL,
confirm the licence and change it to `Yes` before the final submission.

## 6. Deployment (optional, safe data only)

Push to a **private** GitHub repo → share.streamlit.io → New app → select `app.py` → Deploy.
If the cloud build is too slow because of PyTorch, remove `sentence-transformers` from requirements.txt for the
cloud copy only: the app automatically falls back to TF-IDF. Never deploy real MCS data.
