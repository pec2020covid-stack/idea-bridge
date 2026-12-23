"""Supervised ML component: research-domain classifier trained on real arXiv abstracts.

Labels come from each paper's arXiv PRIMARY category (assigned by authors/moderators), so the
training data is real and labelled - no invented labels. The trained model predicts the research
domain of a student's FYP topic; the app uses it to tag the topic and focus paper/idea searches.

Train with:  python scripts/fetch_arxiv_training_data.py   (needs internet, ~3 minutes)
             python scripts/train_domain_classifier.py
"""
import json
from pathlib import Path

from sklearn.base import BaseEstimator, TransformerMixin

from src.data_loader import DATA_DIR, MODELS_DIR

ARXIV_CATEGORIES = {
    "cs.CR": "Cybersecurity",
    "cs.CV": "Computer Vision",
    "cs.CL": "Natural Language Processing",
    "cs.NI": "Networks and Communications",
    "cs.RO": "Robotics",
    "eess.SP": "Signal Processing",
    "eess.SY": "Control and Power Systems",
    "cs.AR": "Hardware Architecture and VLSI",
}
TRAINING_FILE = DATA_DIR / "arxiv_training" / "arxiv_abstracts.csv"
MODEL_FILE = MODELS_DIR / "domain_classifier.joblib"
META_FILE = MODELS_DIR / "domain_classifier_meta.json"


class EmbeddingFeatures(BaseEstimator, TransformerMixin):
    """scikit-learn transformer: text -> Sentence-Transformer embedding (used inside a Pipeline)."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        self.model_name = model_name

    def fit(self, X, y=None):
        return self

    def transform(self, X):
        if getattr(self, "_model", None) is None:
            from src.recommender import load_embedding_model
            self._model = load_embedding_model(self.model_name)
        return self._model.encode(list(X), normalize_embeddings=True, show_progress_bar=False, batch_size=64)

    def __getstate__(self):  # do not pickle the heavy model; it reloads from the local cache
        state = super().__getstate__()
        state["_model"] = None
        return state


def load_model(path: Path = MODEL_FILE):
    """Return (pipeline, metadata) or (None, None) if the model has not been trained yet."""
    if not Path(path).exists():
        return None, None
    import joblib
    model = joblib.load(path)
    meta = json.loads(META_FILE.read_text()) if META_FILE.exists() else {}
    return model, meta


def predict_domain(model, text: str, top_n: int = 3) -> list:
    """[(domain, confidence_pct), ...] sorted high to low. Confidence = model's class score, not certainty."""
    if model is None or not text or not text.strip():
        return []
    if hasattr(model, "predict_proba"):
        probs = model.predict_proba([text])[0]
    else:  # fall back to decision function scaled with softmax
        import numpy as np
        d = model.decision_function([text])[0]
        e = np.exp(d - d.max())
        probs = e / e.sum()
    classes = list(model.classes_)
    ranked = sorted(zip(classes, probs), key=lambda x: -x[1])[:top_n]
    return [(c, round(float(p) * 100, 1)) for c, p in ranked]
