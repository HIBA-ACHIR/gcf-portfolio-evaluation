"""Command line interface: `gcfeval download | run | search`."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from gcfeval import clean, dashboard, extract, ingest, ml, powerbi, report, search, validate

RAW = Path("data/raw")
PROCESSED = Path("data/processed")
REPORTS = Path("reports")


def run(raw_dir: Path = RAW, processed_dir: Path = PROCESSED, reports_dir: Path = REPORTS) -> int:
    """Clean, validate, analyse and export. Returns 1 if a blocking check fails."""
    raw = clean.load_raw(raw_dir)
    tables = clean.build_tables(raw)
    checks = validate.validate(raw, tables)

    powerbi = processed_dir / "powerbi"
    powerbi.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        table.to_csv(powerbi / f"{name}.csv", index=False, encoding="utf-8")
    checks.to_csv(processed_dir / "quality_checks.csv", index=False)

    failed = checks[(checks["severity"] == "error") & ~checks["passed"]]
    if not failed.empty:
        logging.error("Blocking data-quality checks failed:\n%s", failed.to_string(index=False))
        return 1

    ml.impute_activities(tables["readiness"]).to_csv(
        processed_dir / "readiness_activity_suggestions.csv", index=False, encoding="utf-8"
    )
    extract.evaluate_extraction(tables)["mismatches"].to_csv(
        processed_dir / "country_extraction_mismatches.csv", index=False, encoding="utf-8"
    )

    manifest = json.loads((raw_dir / "manifest.json").read_text(encoding="utf-8"))
    report.write_figures(tables, reports_dir / "figures")
    report.write_report(tables, checks, manifest["retrieved_at"][:10], reports_dir / "findings.md")
    dashboard.write_dashboard(tables, manifest["retrieved_at"][:10], reports_dir / "dashboard.html")
    logging.info("Wrote %s, %s", reports_dir / "findings.md", processed_dir)
    return 0


def find(query: str, k: int, raw_dir: Path = RAW) -> int:
    tables = clean.build_tables(clean.load_raw(raw_dir))
    projects = tables["projects"].set_index("ref")
    index = search.ProjectIndex(search.project_documents(tables), tables["projects"]["ref"])
    hits = index.search(query, k)
    if not hits:
        print("No matching projects.")
    for ref, score in hits:
        print(f"{score:.3f}  {ref}  {projects.at[ref, 'name']}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="gcfeval", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("download", help="refresh data/raw from HDX")
    commands.add_parser("run", help="build tables, checks, figures and the report")
    commands.add_parser("powerbi", help="regenerate the Power BI project in powerbi/")
    search_parser = commands.add_parser("search", help="search funded activities")
    search_parser.add_argument("query")
    search_parser.add_argument("-k", type=int, default=10)
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    logging.getLogger("matplotlib").setLevel(logging.WARNING)
    # Windows consoles often default to a legacy code page that cannot print every title.
    sys.stdout.reconfigure(errors="replace")

    if args.command == "download":
        manifest = ingest.download(RAW)
        logging.info("Downloaded %d source files", len(manifest["files"]))
        return 0
    if args.command == "powerbi":
        tables = clean.build_tables(clean.load_raw(RAW))
        logging.info("Wrote %d files", len(powerbi.write_project(tables, Path("powerbi"))))
        return 0
    if args.command == "search":
        return find(args.query, args.k)
    return run()


if __name__ == "__main__":
    sys.exit(main())
