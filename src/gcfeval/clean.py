"""Turn the raw text extracts into typed, de-duplicated analysis tables."""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

# The source joins result areas with commas, and several names contain commas
# themselves, so they are matched against this list instead of being split.
RESULT_AREAS = (
    "Energy generation and access",
    "Transport",
    "Buildings, cities, industries, and appliances",
    "Forest and land use",
    "Livelihoods of people and communities",
    "Health, food, and water security",
    "Infrastructure and built environment",
    "Ecosystems and ecosystem services",
)

PROJECT_COLUMNS = {
    "Ref #": "ref",
    "Modality": "modality",
    "Project Name": "name",
    "Entity": "entity",
    "Board Meeting": "board_meeting",
    "Sector": "sector",
    "Theme": "theme",
    "Project Size": "size",
    "Approval Date": "approval_date",
    "Completion Date": "completion_date",
    "ESS Category": "ess_category",
    "FA Financing": "financing_usd",
    "Result Areas": "result_areas",
    "Status": "status",
    "Project URL": "url",
}


def load_raw(raw_dir: Path) -> dict[str, pd.DataFrame]:
    return {
        name: pd.read_csv(raw_dir / f"{name}.csv", dtype=str)
        for name in ("activities", "readiness", "entities", "countries")
    }


def tidy_text(frame: pd.DataFrame) -> pd.DataFrame:
    """Collapse repeated and non-breaking whitespace; turn empty strings into NA."""
    out = frame.copy()
    for column in out.columns:
        text = out[column].str.replace(r"\s+", " ", regex=True).str.strip()
        out[column] = text.replace("", pd.NA)
    return out


def parse_date(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, format="%B %d, %Y", errors="coerce")


def split_result_areas(value: object) -> tuple[list[str], str]:
    """Return the known result areas found in `value` and any unrecognised remainder."""
    if not isinstance(value, str):
        return [], ""
    found, rest = [], value
    for area in RESULT_AREAS:
        if area in rest:
            found.append(area)
            rest = rest.replace(area, "")
    return found, re.sub(r"[,\s]+", " ", rest).strip()


def project_countries(activities: pd.DataFrame) -> pd.DataFrame:
    """One row per project and country, pooling the lists from every duplicate row."""
    rows = activities[["Ref #", "Country Codes"]].dropna()
    rows = rows.assign(iso3=rows["Country Codes"].str.split(",")).explode("iso3")
    rows["iso3"] = rows["iso3"].str.strip()
    rows = rows[rows["iso3"] != ""][["Ref #", "iso3"]].rename(columns={"Ref #": "ref"})
    return rows.drop_duplicates().sort_values(["ref", "iso3"], ignore_index=True)


def build_projects(activities: pd.DataFrame, entities: pd.DataFrame) -> pd.DataFrame:
    projects = (
        activities.drop_duplicates("Ref #")[list(PROJECT_COLUMNS)]
        .rename(columns=PROJECT_COLUMNS)
        .sort_values("ref", ignore_index=True)
    )
    projects["financing_usd"] = pd.to_numeric(projects["financing_usd"], errors="coerce")
    for column in ("approval_date", "completion_date"):
        projects[column] = parse_date(projects[column])
    projects["approval_year"] = projects["approval_date"].dt.year
    projects["planned_years"] = (
        projects["completion_date"] - projects["approval_date"]
    ).dt.days / 365.25

    countries = project_countries(activities)
    projects["n_countries"] = projects["ref"].map(countries.groupby("ref").size()).fillna(0)
    projects["n_countries"] = projects["n_countries"].astype(int)

    access = entities.set_index("Entity")
    projects["direct_access"] = projects["entity"].map(access["DAE"].str.upper() == "TRUE")
    projects["entity_type"] = projects["entity"].map(access["Type"])
    return projects


def build_tables(raw: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    raw = {name: tidy_text(frame) for name, frame in raw.items()}
    projects = build_projects(raw["activities"], raw["entities"])

    areas = projects[["ref"]].assign(
        result_area=projects["result_areas"].map(lambda value: split_result_areas(value)[0])
    )
    areas = areas.explode("result_area").dropna().reset_index(drop=True)

    countries = raw["countries"].rename(
        columns={
            "ISO3": "iso3",
            "Country Name": "country",
            "Region": "region",
            "LDCs": "ldc",
            "SIDS": "sids",
            "FA Financing": "reported_financing_usd",
            "# FA": "reported_projects",
        }
    )
    for column in ("ldc", "sids"):
        countries[column] = countries[column].str.upper() == "TRUE"
    for column in ("reported_financing_usd", "reported_projects"):
        countries[column] = pd.to_numeric(countries[column], errors="coerce")

    entities = raw["entities"].rename(
        columns={
            "Entity": "entity",
            "Name": "entity_name",
            "DAE": "direct_access",
            "Type": "entity_type",
            "Sector": "sector",
            "# Approved": "reported_projects",
            "FA Financing": "reported_financing_usd",
        }
    )
    entities["direct_access"] = entities["direct_access"].str.upper() == "TRUE"
    for column in ("reported_financing_usd", "reported_projects"):
        entities[column] = pd.to_numeric(entities[column], errors="coerce")

    readiness = raw["readiness"].rename(
        columns={
            "Ref #": "ref",
            "Activity": "activity",
            "Project Title": "title",
            "Country": "country",
            "Delivery Partner": "delivery_partner",
            "Region": "region",
            "Status": "status",
            "Approval Date": "approval_date",
            "Financing": "financing_usd",
        }
    )
    readiness["approval_date"] = parse_date(readiness["approval_date"])
    readiness["financing_usd"] = pd.to_numeric(readiness["financing_usd"], errors="coerce")

    drop = ["source_dataset"]
    return {
        "projects": projects,
        "project_countries": project_countries(raw["activities"]),
        "project_result_areas": areas,
        "countries": countries.drop(columns=drop + ["Approval Date"], errors="ignore"),
        "entities": entities.drop(columns=drop + ["Approval Date"], errors="ignore"),
        "readiness": readiness.drop(columns=drop, errors="ignore"),
    }
