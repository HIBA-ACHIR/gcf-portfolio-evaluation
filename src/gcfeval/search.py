"""TF-IDF retrieval over project records, with a small relevance evaluation."""

from __future__ import annotations

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import linear_kernel

# Plain-language queries for each result area. A project is relevant to a query
# if GCF tagged it with that area.
EVALUATION_QUERIES = {
    "Energy generation and access": "renewable energy solar power electricity",
    "Transport": "transport mobility bus rail electric vehicles",
    "Buildings, cities, industries, and appliances": "energy efficiency buildings cities industry",
    "Forest and land use": "forest REDD+ deforestation land restoration",
    "Livelihoods of people and communities": "livelihoods communities smallholder farmers",
    "Health, food, and water security": "water security food health agriculture drought",
    "Infrastructure and built environment": "resilient infrastructure flood coastal protection",
    "Ecosystems and ecosystem services": "ecosystem conservation biodiversity mangroves",
}


class ProjectIndex:
    def __init__(self, documents: pd.Series, refs: pd.Series):
        self.refs = refs.reset_index(drop=True)
        self.vectorizer = TfidfVectorizer(
            stop_words="english", ngram_range=(1, 2), sublinear_tf=True, strip_accents="unicode"
        )
        self.matrix = self.vectorizer.fit_transform(documents.fillna(""))

    def search(self, query: str, k: int = 10) -> list[tuple[str, float]]:
        """Up to `k` (ref, score) pairs; records sharing no term with the query are left out."""
        scores = linear_kernel(self.vectorizer.transform([query]), self.matrix)[0]
        ranked = scores.argsort(kind="stable")[::-1][:k]
        return [(self.refs[i], float(scores[i])) for i in ranked if scores[i] > 0]


def project_documents(tables: dict[str, pd.DataFrame]) -> pd.Series:
    """Searchable text per project: title, entity and countries."""
    projects = tables["projects"]
    names = tables["project_countries"].merge(tables["countries"][["iso3", "country"]], on="iso3")
    countries = projects["ref"].map(names.groupby("ref")["country"].agg(" ".join)).fillna("")
    return projects["name"].fillna("") + " " + projects["entity"].fillna("") + " " + countries


def evaluate_retrieval(tables: dict[str, pd.DataFrame], k: int = 10) -> pd.DataFrame:
    """Precision@k over titles only, against the share a random ranking would get."""
    projects = tables["projects"]
    index = ProjectIndex(projects["name"], projects["ref"])
    areas = tables["project_result_areas"]
    rows = []
    for area, query in EVALUATION_QUERIES.items():
        relevant = set(areas.loc[areas["result_area"] == area, "ref"])
        hits = [ref for ref, _ in index.search(query, k)]
        rows.append(
            {
                "result_area": area,
                "precision_at_k": sum(ref in relevant for ref in hits) / k,
                "random_baseline": len(relevant) / len(projects),
            }
        )
    return pd.DataFrame(rows)
