"""Data-quality checks. `error` checks must pass; `warning` checks are reported."""

from __future__ import annotations

import pandas as pd

from gcfeval.clean import split_result_areas, tidy_text

ALLOWED = {
    "theme": {"Adaptation", "Mitigation", "Cross-cutting"},
    "sector": {"Public", "Private"},
    "modality": {"FP", "SAP"},
    "size": {"Micro", "Small", "Medium", "Large"},
}
TOLERANCE_USD = 1.0


def check(name: str, severity: str, failing: int, detail: str = "") -> dict:
    return {
        "check": name,
        "severity": severity,
        "failing": int(failing),
        "passed": failing == 0,
        "detail": detail,
    }


def conflicting_duplicates(activities: pd.DataFrame) -> int:
    """Projects whose repeated rows disagree on anything other than the country list."""
    frame = tidy_text(activities).drop(
        columns=["Countries", "Country Codes", "source_dataset"], errors="ignore"
    )
    return int((frame.groupby("Ref #").nunique() > 1).any(axis=1).sum())


def validate(raw: dict[str, pd.DataFrame], tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    projects = tables["projects"]
    readiness = tables["readiness"]
    links = tables["project_countries"]
    countries = tables["countries"]
    entities = tables["entities"].set_index("entity")

    results = [
        check("project_ref_unique", "error", projects["ref"].duplicated().sum()),
        check("duplicate_rows_agree", "error", conflicting_duplicates(raw["activities"])),
        check("financing_positive", "error", (~(projects["financing_usd"] > 0)).sum()),
        check("approval_date_parsed", "error", projects["approval_date"].isna().sum()),
        check(
            "completion_after_approval",
            "error",
            (projects["completion_date"] < projects["approval_date"]).sum(),
        ),
        check("entity_known", "error", (~projects["entity"].isin(entities.index)).sum()),
        check("country_known", "error", (~links["iso3"].isin(countries["iso3"])).sum()),
        check(
            "result_areas_recognised",
            "error",
            projects["result_areas"].map(lambda v: bool(split_result_areas(v)[1])).sum(),
        ),
    ]
    for column, allowed in ALLOWED.items():
        results.append(
            check(f"{column}_allowed", "error", (~projects[column].isin(allowed)).sum())
        )

    # Reconciliation against the portfolio totals the source publishes separately.
    by_entity = projects.groupby("entity")["financing_usd"].agg(["sum", "size"])
    by_entity = by_entity.reindex(entities.index, fill_value=0)
    results.append(
        check(
            "entity_financing_reconciles",
            "error",
            ((by_entity["sum"] - entities["reported_financing_usd"]).abs() > TOLERANCE_USD).sum(),
        )
    )
    results.append(
        check(
            "entity_count_reconciles",
            "error",
            (by_entity["size"] != entities["reported_projects"]).sum(),
        )
    )

    shares = links.merge(projects[["ref", "financing_usd", "n_countries"]], on="ref")
    shares["share"] = shares["financing_usd"] / shares["n_countries"]
    by_country = shares.groupby("iso3")["share"].sum()
    reported = countries.set_index("iso3")["reported_financing_usd"]
    gap = (by_country.reindex(reported.index, fill_value=0) - reported).abs()
    results.append(
        check(
            "country_financing_matches_equal_split",
            "warning",
            (gap > TOLERANCE_USD).sum(),
            "Published country totals compared with an equal split of multi-country funding",
        )
    )

    results += [
        check("readiness_activity_present", "warning", readiness["activity"].isna().sum()),
        check(
            "readiness_approval_date_present",
            "warning",
            readiness["approval_date"].isna().sum(),
        ),
        check("readiness_ref_unique", "warning", readiness["ref"].duplicated().sum()),
        check(
            "readiness_financing_plausible",
            "warning",
            (~(readiness["financing_usd"] >= 1000)).sum(),
            "Missing amounts or amounts under USD 1,000",
        ),
        check(
            "readiness_title_has_spaces",
            "warning",
            readiness["title"].fillna("").str.contains(r"^\S{30,}$").sum(),
            "Titles whose words were run together",
        ),
    ]
    return pd.DataFrame(results)
