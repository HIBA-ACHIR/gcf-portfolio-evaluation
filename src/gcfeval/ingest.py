"""Download the GCF datasets published on the Humanitarian Data Exchange (HDX).

Source: https://data.humdata.org/organization/gcf (licence: CC BY).
"""

from __future__ import annotations

import hashlib
import io
import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

log = logging.getLogger(__name__)

SEARCH_URL = "https://data.humdata.org/api/3/action/package_search"
# Portfolio-wide datasets; every other GCF dataset is a per-country activity list.
PORTFOLIO_DATASETS = {
    "gcf-readiness-programmes": "readiness",
    "gcf-accredited-entities": "entities",
    "gcf-funded-countries": "countries",
}


def fetch(url: str, params: dict | None = None, attempts: int = 6) -> requests.Response:
    """GET with linear backoff, for transient network and server errors."""
    for attempt in range(1, attempts + 1):
        try:
            response = requests.get(url, params=params, timeout=120)
            response.raise_for_status()
            return response
        except requests.RequestException as error:
            client_error = (
                isinstance(error, requests.HTTPError)
                and error.response is not None
                and error.response.status_code < 500
            )
            if client_error or attempt == attempts:
                raise
            log.warning("Attempt %d failed for %s: %s", attempt, url, error)
            time.sleep(2 * attempt)
    raise ValueError("attempts must be at least 1")


def decode(content: bytes) -> str:
    """The source mixes encodings: try UTF-8 first, then Windows-1252."""
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError:
        return content.decode("cp1252", errors="replace")


def read_csv(content: bytes) -> pd.DataFrame:
    # Everything is read as text; typing happens in the cleaning step.
    return pd.read_csv(io.StringIO(decode(content)), dtype=str)


def download(raw_dir: Path) -> dict:
    """Write one CSV per table plus a manifest with a checksum for every source file."""
    packages = fetch(SEARCH_URL, {"fq": "organization:gcf", "rows": 1000}).json()["result"]
    resources = [
        (package["name"], resource["download_url"])
        for package in packages["results"]
        for resource in package["resources"]
        if resource["format"].upper() == "CSV"
    ]
    with ThreadPoolExecutor(max_workers=8) as pool:
        contents = list(pool.map(lambda item: fetch(item[1]).content, resources))

    tables: dict[str, list[pd.DataFrame]] = {}
    files = []
    for (dataset, url), content in sorted(zip(resources, contents, strict=True)):
        table = PORTFOLIO_DATASETS.get(dataset, "activities")
        frame = read_csv(content)
        frame["source_dataset"] = dataset
        tables.setdefault(table, []).append(frame)
        files.append(
            {
                "dataset": dataset,
                "url": url,
                "sha256": hashlib.sha256(content).hexdigest(),
                "rows": len(frame),
            }
        )

    raw_dir.mkdir(parents=True, exist_ok=True)
    for name, frames in tables.items():
        pd.concat(frames, ignore_index=True).to_csv(
            raw_dir / f"{name}.csv", index=False, encoding="utf-8", lineterminator="\n"
        )

    manifest = {
        "retrieved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "https://data.humdata.org/organization/gcf",
        "licence": "Creative Commons Attribution International (CC BY)",
        "files": files,
    }
    (raw_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest
