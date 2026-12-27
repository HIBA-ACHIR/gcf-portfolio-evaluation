"""Gazetteer extraction of country names from free-text titles."""

from __future__ import annotations

import re
import unicodedata

import pandas as pd


def normalise(text: str) -> str:
    """Lower-case, strip accents and treat apostrophe variants alike."""
    decomposed = unicodedata.normalize("NFKD", text.replace("\u2019", "'"))
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).lower()


def build_gazetteer(countries: pd.DataFrame) -> dict[str, str]:
    """Map each searchable name to its ISO3 code."""
    gazetteer = {}
    for iso3, name in zip(countries["iso3"], countries["country"], strict=True):
        short = re.sub(r"\s*\(.*?\)", "", name).strip()
        gazetteer[normalise(short)] = iso3
    return gazetteer


def extract_countries(text: str, gazetteer: dict[str, str]) -> set[str]:
    """Match longest names first, so "Guinea-Bissau" is not also read as "Guinea"."""
    remaining = normalise(text)
    found = set()
    for name in sorted(gazetteer, key=len, reverse=True):
        pattern = rf"(?<![\w-]){re.escape(name)}(?![\w-])"
        remaining, matches = re.subn(pattern, " ", remaining)
        if matches:
            found.add(gazetteer[name])
    return found


def evaluate_extraction(tables: dict[str, pd.DataFrame]) -> dict:
    """Compare countries named in project titles with the recorded country list."""
    gazetteer = build_gazetteer(tables["countries"])
    actual = tables["project_countries"].groupby("ref")["iso3"].agg(set)
    mentioned = correct = titles_with_mention = 0
    mismatches = []
    for ref, name in zip(tables["projects"]["ref"], tables["projects"]["name"], strict=True):
        found = extract_countries(name, gazetteer)
        if not found:
            continue
        titles_with_mention += 1
        mentioned += len(found)
        correct += len(found & actual.get(ref, set()))
        for iso3 in sorted(found - actual.get(ref, set())):
            mismatches.append({"ref": ref, "extracted_iso3": iso3, "title": name})
    return {
        "titles_with_mention": titles_with_mention,
        "n_titles": len(tables["projects"]),
        "precision": correct / mentioned if mentioned else float("nan"),
        "mismatches": pd.DataFrame(mismatches, columns=["ref", "extracted_iso3", "title"]),
    }
