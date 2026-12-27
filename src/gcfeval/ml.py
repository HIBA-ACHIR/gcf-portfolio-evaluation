"""Text classification: fill in missing Readiness activity labels.

Many titles are repeated word for word ("Adaptation Planning"), so the folds are
grouped by title: the same text never appears in both training and testing.
"""

from __future__ import annotations

import re

import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, f1_score
from sklearn.model_selection import StratifiedGroupKFold, cross_val_predict
from sklearn.pipeline import make_pipeline, make_union

SEED = 42
REVIEW_THRESHOLD = 0.6

NDA = "NDA Strengthening, including country programming (SP, NDA, CP)"
SF = "Strategic Framework (SF)"
AP = "Adaptation Planning (AP)"
ES = "Support for direct access entities (ES)"

# Checked in order; anything unmatched falls through to the Strategic Framework.
KEYWORD_RULES = (
    (AP, r"adaptation plan|\bnap\b"),
    (ES, r"direct access|accredit|\bdae\b"),
    (NDA, r"\bnda\b|country program"),
)


def keyword_baseline(titles: pd.Series) -> list[str]:
    def label(title: str) -> str:
        for activity, pattern in KEYWORD_RULES:
            if re.search(pattern, title, flags=re.IGNORECASE):
                return activity
        return SF

    return [label(title) for title in titles]


def make_model():
    # Character n-grams cope with titles whose words were run together.
    features = make_union(
        TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True),
        TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True),
    )
    return make_pipeline(features, LogisticRegression(max_iter=5000, C=5.0, random_state=SEED))


def title_groups(titles: pd.Series) -> pd.Series:
    return titles.str.lower().str.replace(r"[^a-z]+", "", regex=True)


def evaluate(readiness: pd.DataFrame, folds: int = 5) -> dict:
    labelled = readiness.dropna(subset=["activity", "title"])
    x, y = labelled["title"], labelled["activity"]
    splitter = StratifiedGroupKFold(n_splits=folds, shuffle=True, random_state=SEED)
    groups = title_groups(x)

    predictions = {
        "majority class": cross_val_predict(
            DummyClassifier(), x, y, cv=splitter, groups=groups
        ),
        "keyword rules": keyword_baseline(x),
        "tf-idf + logistic regression": cross_val_predict(
            make_model(), x, y, cv=splitter, groups=groups
        ),
    }
    scores = pd.DataFrame(
        [
            {
                "model": name,
                "accuracy": accuracy_score(y, predicted),
                "macro_f1": f1_score(y, predicted, average="macro", zero_division=0),
            }
            for name, predicted in predictions.items()
        ]
    )
    report = classification_report(
        y, predictions["tf-idf + logistic regression"], output_dict=True, zero_division=0
    )
    per_class = pd.DataFrame(report).T.loc[sorted(y.unique())]
    return {
        "scores": scores,
        "per_class": per_class,
        "n_labelled": len(labelled),
        "n_unique_titles": int(groups.nunique()),
    }


def impute_activities(readiness: pd.DataFrame) -> pd.DataFrame:
    """Suggest labels for unlabelled grants, marking low-confidence ones for review."""
    labelled = readiness.dropna(subset=["activity", "title"])
    unlabelled = readiness[readiness["activity"].isna() & readiness["title"].notna()]
    model = make_model().fit(labelled["title"], labelled["activity"])
    probabilities = model.predict_proba(unlabelled["title"])
    out = unlabelled[["ref", "country", "title"]].copy()
    out["suggested_activity"] = model.classes_[np.argmax(probabilities, axis=1)]
    out["confidence"] = probabilities.max(axis=1).round(3)
    out["needs_review"] = out["confidence"] < REVIEW_THRESHOLD
    return out.reset_index(drop=True)
