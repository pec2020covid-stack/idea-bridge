"""Step: train and compare supervised classifiers that predict a topic's research domain.

Run from the project root (after fetch_arxiv_training_data.py):
    python scripts/train_domain_classifier.py            (all models, including embeddings if installed)
    python scripts/train_domain_classifier.py --no-emb   (skip the slower embedding model)

Method (write this in the report):
  1. Text = title + abstract; label = arXiv primary category mapped to a domain.
  2. Stratified 80/20 train/test split (random_state=42). The test set is NOT used for model selection.
  3. Each model is scored with stratified 5-fold cross-validation on the training set (macro F1).
  4. The best CV model is evaluated once on the held-out test set: accuracy, macro F1,
     per-class report and confusion matrix.
  5. The chosen model is refitted on all data and saved to models/domain_classifier.joblib for the app.
Outputs: results/classifier_cv_results.csv, results/classifier_test_report.txt,
         results/confusion_matrix.png, results/fyp_domain_predictions.csv
"""
import json
import sys
import time

import joblib
import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from sklearn.calibration import CalibratedClassifierCV  # noqa: E402
from sklearn.dummy import DummyClassifier  # noqa: E402
from sklearn.feature_extraction.text import TfidfVectorizer  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import (ConfusionMatrixDisplay, accuracy_score, classification_report,  # noqa: E402
                             f1_score)
from sklearn.model_selection import StratifiedKFold, cross_validate, train_test_split  # noqa: E402
from sklearn.naive_bayes import MultinomialNB  # noqa: E402
from sklearn.pipeline import Pipeline  # noqa: E402
from sklearn.svm import LinearSVC  # noqa: E402

import _path  # noqa: F401,E402
from src.data_loader import ROOT, load_csv  # noqa: E402
from src.domain_classifier import (META_FILE, MODEL_FILE, TRAINING_FILE, EmbeddingFeatures,  # noqa: E402
                                   predict_domain)
from src.recommender import idea_text  # noqa: E402

RESULTS = ROOT / "results"
RESULTS.mkdir(exist_ok=True)
SEED = 42

if not TRAINING_FILE.exists():
    raise SystemExit(f"{TRAINING_FILE} not found. Run: python scripts/fetch_arxiv_training_data.py (needs internet)")
df = pd.read_csv(TRAINING_FILE).dropna(subset=["abstract", "domain"])
X = np.array((df["title"].fillna("") + ". " + df["abstract"]).tolist(), dtype=object)
y = np.array(df["domain"].tolist(), dtype=object)
print(f"{len(df)} labelled abstracts, {df.domain.nunique()} classes")
print(df.domain.value_counts().to_string(), "\n")

X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, stratify=y, random_state=SEED)


def tfidf():
    return TfidfVectorizer(stop_words="english", ngram_range=(1, 2), min_df=2, max_df=0.9, sublinear_tf=True)


models = {
    "Majority-class baseline": Pipeline([("tfidf", tfidf()), ("clf", DummyClassifier(strategy="most_frequent"))]),
    "TF-IDF + Multinomial Naive Bayes": Pipeline([("tfidf", tfidf()), ("clf", MultinomialNB(alpha=0.1))]),
    "TF-IDF + Logistic Regression": Pipeline([("tfidf", tfidf()),
                                              ("clf", LogisticRegression(C=5, max_iter=3000))]),
    "TF-IDF + Linear SVM (calibrated)": Pipeline([("tfidf", tfidf()),
                                                  ("clf", CalibratedClassifierCV(LinearSVC(C=0.5), cv=3))]),
}
if "--no-emb" not in sys.argv:
    try:
        import sentence_transformers  # noqa: F401
        models["Sentence embeddings + Logistic Regression"] = Pipeline(
            [("emb", EmbeddingFeatures()), ("clf", LogisticRegression(C=5, max_iter=3000))])
    except ImportError:
        print("sentence-transformers not installed: skipping the embedding model.\n")

cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
rows = []
for name, pipe in models.items():
    t0 = time.time()
    s = cross_validate(pipe, X_tr, y_tr, cv=cv, scoring=["accuracy", "f1_macro"], n_jobs=1)
    rows.append(dict(model=name, cv_accuracy_mean=s["test_accuracy"].mean(), cv_accuracy_std=s["test_accuracy"].std(),
                     cv_macro_f1_mean=s["test_f1_macro"].mean(), cv_macro_f1_std=s["test_f1_macro"].std(),
                     seconds=time.time() - t0))
    print(f"{name:45s} CV macro-F1 = {rows[-1]['cv_macro_f1_mean']:.3f} +/- {rows[-1]['cv_macro_f1_std']:.3f}")

cv_res = pd.DataFrame(rows).round(4)
# test-set score for every model (reported for comparison; selection used CV only)
for name, pipe in models.items():
    pipe.fit(X_tr, y_tr)
    pred = pipe.predict(X_te)
    cv_res.loc[cv_res.model == name, "test_accuracy"] = round(accuracy_score(y_te, pred), 4)
    cv_res.loc[cv_res.model == name, "test_macro_f1"] = round(f1_score(y_te, pred, average="macro"), 4)
cv_res.to_csv(RESULTS / "classifier_cv_results.csv", index=False)

best_name = cv_res.sort_values("cv_macro_f1_mean", ascending=False).iloc[0].model
best = models[best_name]
pred = best.predict(X_te)
report = classification_report(y_te, pred, digits=3)
(RESULTS / "classifier_test_report.txt").write_text(
    f"Selected by 5-fold CV macro-F1: {best_name}\nTrain size {len(X_tr)}, test size {len(X_te)}\n\n{report}")
print(f"\nBest (by CV): {best_name}\n{report}")

fig, ax = plt.subplots(figsize=(9, 8))
ConfusionMatrixDisplay.from_predictions(y_te, pred, ax=ax, xticks_rotation=45, colorbar=False, cmap="Blues")
ax.set_title(f"Confusion matrix - {best_name} (held-out test set)")
plt.tight_layout()
plt.savefig(RESULTS / "confusion_matrix.png", dpi=150)

# refit on all data for the app
best.fit(X, y)
MODEL_FILE.parent.mkdir(exist_ok=True)
joblib.dump(best, MODEL_FILE)
META_FILE.write_text(json.dumps(dict(model=best_name, n_samples=int(len(df)), classes=sorted(set(y)),
                                     test_macro_f1=float(cv_res.loc[cv_res.model == best_name, "test_macro_f1"].iloc[0]),
                                     trained_on=time.strftime("%Y-%m-%d"),
                                     data="arXiv abstracts labelled by primary category"), indent=2))

# qualitative check on our own FYP catalog (no ground truth - for discussion only)
ideas = load_csv("fyp_ideas")
preds = [predict_domain(best, idea_text(r), 1)[0] for _, r in ideas.iterrows()]
pd.DataFrame(dict(idea_id=ideas.idea_id, title=ideas.title, catalog_domain=ideas.domain,
                  predicted_domain=[p[0] for p in preds], confidence_pct=[p[1] for p in preds])
             ).to_csv(RESULTS / "fyp_domain_predictions.csv", index=False)
print(f"Saved model to {MODEL_FILE} and results to {RESULTS}/")
print(cv_res.to_string(index=False))
