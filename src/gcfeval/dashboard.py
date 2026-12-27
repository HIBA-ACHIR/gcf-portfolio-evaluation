"""A self-contained, filterable HTML dashboard (no server, no external scripts)."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def dashboard_records(tables: dict[str, pd.DataFrame]) -> list[dict]:
    """One record per project, with the share of its countries lying in each region."""
    links = tables["project_countries"].merge(tables["countries"][["iso3", "region"]], on="iso3")
    shares = links.groupby("ref")["region"].value_counts(normalize=True)
    regions: dict[str, dict[str, float]] = {}
    for (ref, region), share in shares.items():
        regions.setdefault(ref, {})[region] = round(float(share), 6)

    records = []
    for row in tables["projects"].itertuples():
        access = None
        if pd.notna(row.direct_access):
            access = "Direct access" if row.direct_access else "International"
        records.append(
            {
                "ref": row.ref,
                "name": row.name,
                "entity": row.entity,
                "theme": row.theme,
                "access": access,
                "year": int(row.approval_year),
                "usd": float(row.financing_usd),
                "regions": regions.get(row.ref, {}),
            }
        )
    return records


def write_dashboard(tables: dict[str, pd.DataFrame], retrieved_at: str, path: Path) -> None:
    template = (Path(__file__).parent / "dashboard.html").read_text(encoding="utf-8")
    # "<\/" keeps a title containing "</script>" from ending the script block.
    data = json.dumps(dashboard_records(tables), ensure_ascii=False).replace("</", "<\\/")
    page = template.replace("__RETRIEVED__", retrieved_at).replace("__DATA__", data)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(page, encoding="utf-8", newline="\n")
