"""Step: download REAL labelled training data for the domain classifier from the arXiv API.

Each paper's label = its arXiv primary category (e.g. cs.CR -> Cybersecurity).
Run from the project root WITH internet:   python scripts/fetch_arxiv_training_data.py
Default: 400 papers per category x 8 categories (~3,200 abstracts, about 3-5 minutes).
"""
import sys
import time

import pandas as pd
import requests

import _path  # noqa: F401
from src.domain_classifier import ARXIV_CATEGORIES, TRAINING_FILE
from src.paper_api import ARXIV_URL, parse_arxiv_atom

PER_CATEGORY = int(sys.argv[1]) if len(sys.argv) > 1 else 400
PAGE = 100
rows = []
s = requests.Session()
for cat, domain in ARXIV_CATEGORIES.items():
    got = []
    for start in range(0, PER_CATEGORY * 2, PAGE):   # fetch extra because cross-listed papers are dropped
        try:
            r = s.get(ARXIV_URL, params={"search_query": f"cat:{cat}", "start": start, "max_results": PAGE,
                                         "sortBy": "submittedDate", "sortOrder": "descending"}, timeout=30)
            r.raise_for_status()
            papers = parse_arxiv_atom(r.text)
        except Exception as e:
            print(f"  {cat} page {start}: {type(e).__name__} - retrying once in 10s")
            time.sleep(10)
            continue
        if not papers:
            break
        # keep only papers whose PRIMARY category is this one (avoids ambiguous labels)
        got += [p for p in papers if p.get("category") == cat and p["abstract"] != "Abstract not available"]
        print(f"  {cat}: {len(got)} kept so far")
        time.sleep(3.1)  # arXiv API etiquette
        if len(got) >= PER_CATEGORY:
            break
    for p in got[:PER_CATEGORY]:
        rows.append(dict(arxiv_url=p["url"], title=p["title"], abstract=p["abstract"], year=p["year"],
                         category=cat, domain=domain))
    print(f"{cat} ({domain}): {min(len(got), PER_CATEGORY)} papers")

df = pd.DataFrame(rows).drop_duplicates("arxiv_url")
TRAINING_FILE.parent.mkdir(parents=True, exist_ok=True)
df.to_csv(TRAINING_FILE, index=False)
print(f"\nSaved {len(df)} labelled abstracts to {TRAINING_FILE}")
print(df.domain.value_counts().to_string())
