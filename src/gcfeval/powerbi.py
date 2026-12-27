"""Generate a Power BI project (.pbip): semantic model, measures and report pages.

The data is embedded in the Power Query of each table, so the project opens on any
computer without file paths to configure; press "Refresh" once in Power BI Desktop.
"""

from __future__ import annotations

import base64
import json
import re
import shutil
import zlib
from pathlib import Path

import pandas as pd

NAME = "GCFPortfolio"
SCHEMAS = "https://developer.microsoft.com/json-schemas/fabric"

# many side -> one side; the flag marks filters that must flow both ways so that a
# region slicer also filters projects.
RELATIONSHIPS = (
    ("project_countries", "ref", "projects", "ref", True),
    ("project_countries", "iso3", "countries", "iso3", False),
    ("project_result_areas", "ref", "projects", "ref", False),
    ("projects", "entity", "entities", "entity", False),
)


def read_measures(path: Path) -> list[tuple[str, str]]:
    """Parse `Name = expression` blocks, separated by blank lines, from a .dax file."""
    measures = []
    for block in re.split(r"\n\s*\n", path.read_text(encoding="utf-8")):
        lines = [line for line in block.splitlines() if not line.lstrip().startswith("//")]
        if not lines:
            continue
        name, _, expression = "\n".join(lines).partition("=")
        measures.append((name.strip(), expression.strip()))
    return measures


def column_type(series: pd.Series) -> tuple[str, str]:
    """Return the (model, Power Query) types for a column."""
    if pd.api.types.is_datetime64_any_dtype(series):
        return "dateTime", "type date"
    values = series.dropna()
    if pd.api.types.is_bool_dtype(series) or (
        len(values) and values.map(lambda v: isinstance(v, bool)).all()
    ):
        return "boolean", "type logical"
    if pd.api.types.is_numeric_dtype(series):
        if len(values) and (values % 1 == 0).all() and not series.name.endswith("_usd"):
            return "int64", "Int64.Type"
        return "double", "type number"
    return "string", "type text"


def embedded_query(frame: pd.DataFrame) -> str:
    """A Power Query expression holding the table as deflate-compressed CSV."""
    csv = frame.to_csv(index=False, date_format="%Y-%m-%d", lineterminator="\n")
    compressor = zlib.compressobj(9, zlib.DEFLATED, -15)  # raw deflate, no zlib header
    packed = compressor.compress(csv.encode("utf-8")) + compressor.flush()
    types = ", ".join(f'{{"{c}", {column_type(frame[c])[1]}}}' for c in frame.columns)
    return "\n".join(
        [
            "let",
            "    Source = Csv.Document(Binary.Decompress(Binary.FromText("
            f'"{base64.b64encode(packed).decode()}", BinaryEncoding.Base64), '
            "Compression.Deflate), [Delimiter = \",\", Encoding = 65001, "
            "QuoteStyle = QuoteStyle.Csv]),",
            "    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),",
            f'    Typed = Table.TransformColumnTypes(Headers, {{{types}}}, "en-US")',
            "in",
            "    Typed",
        ]
    )


def indent(text: str, tabs: int) -> str:
    return "\n".join("\t" * tabs + line for line in text.splitlines())


def table_tmdl(name: str, frame: pd.DataFrame, measures: list[tuple[str, str]]) -> str:
    out = [f"table {name}", ""]
    for measure, expression in measures:
        out += [f"\tmeasure '{measure}' =", indent(expression, 3)]
        is_ratio = measure.endswith(("Share", "Rate"))
        out += [f"\t\tformatString: {'0.0%' if is_ratio else '#,0'}", ""]
    for column in frame.columns:
        data_type = column_type(frame[column])[0]
        out += [
            f"\tcolumn {column}",
            f"\t\tdataType: {data_type}",
            "\t\tsummarizeBy: none",
            f"\t\tsourceColumn: {column}",
            "",
        ]
    out += [f"\tpartition {name} = m", "\t\tmode: import", "\t\tsource ="]
    out.append(indent(embedded_query(frame), 4))
    return "\n".join(out) + "\n"


def relationships_tmdl() -> str:
    out = []
    for from_table, from_column, to_table, to_column, both in RELATIONSHIPS:
        out.append(f"relationship {from_table}_{to_table}")
        if both:
            out.append("\tcrossFilteringBehavior: bothDirections")
        out += [
            f"\tfromColumn: {from_table}.{from_column}",
            f"\ttoColumn: {to_table}.{to_column}",
            "",
        ]
    return "\n".join(out)


def field(kind: str, table: str, name: str) -> dict:
    return {
        "field": {kind: {"Expression": {"SourceRef": {"Entity": table}}, "Property": name}},
        "queryRef": f"{table}.{name}",
    }


def measure(name: str, table: str = "projects") -> dict:
    return field("Measure", table, name)


def column(table: str, name: str) -> dict:
    return field("Column", table, name)


# (type, title, (x, y, width, height), roles)
PAGES = {
    "overview": (
        "Portfolio overview",
        [
            ("slicer", "Region", (20, 20, 400, 80), {"Values": column("countries", "region")}),
            ("slicer", "Theme", (440, 20, 400, 80), {"Values": column("projects", "theme")}),
            (
                "slicer",
                "Direct access",
                (860, 20, 400, 80),
                {"Values": column("projects", "direct_access")},
            ),
            ("card", "GCF funding (USD)", (20, 120, 295, 120), {"Values": "Allocated Funding"}),
            ("card", "Projects", (335, 120, 295, 120), {"Values": "Projects"}),
            (
                "card",
                "Median project size (USD)",
                (650, 120, 295, 120),
                {"Values": "Median Project Size"},
            ),
            (
                "card",
                "Direct access share",
                (965, 120, 295, 120),
                {"Values": "Direct Access Share"},
            ),
            (
                "clusteredBarChart",
                "Funding by region",
                (20, 260, 610, 210),
                {"Category": column("countries", "region"), "Y": "Allocated Funding"},
            ),
            (
                "clusteredBarChart",
                "Funding by theme",
                (650, 260, 610, 210),
                {"Category": column("projects", "theme"), "Y": "Allocated Funding"},
            ),
            (
                "clusteredColumnChart",
                "Approvals by year",
                (20, 490, 1240, 210),
                {"Category": column("projects", "approval_year"), "Y": "Projects"},
            ),
        ],
    ),
    "readiness": (
        "Readiness programme",
        [
            (
                "card",
                "Readiness funding (USD)",
                (20, 20, 610, 130),
                {"Values": "Readiness Funding"},
            ),
            (
                "card",
                "Cancellation rate",
                (650, 20, 610, 130),
                {"Values": "Readiness Cancellation Rate"},
            ),
            (
                "clusteredBarChart",
                "Funding by region",
                (20, 170, 610, 530),
                {"Category": column("readiness", "region"), "Y": "Readiness Funding"},
            ),
            (
                "clusteredBarChart",
                "Funding by activity",
                (650, 170, 610, 530),
                {"Category": column("readiness", "activity"), "Y": "Readiness Funding"},
            ),
        ],
    ),
}


def visual_json(name: str, spec: tuple, order: int) -> dict:
    kind, title, (x, y, width, height), roles = spec
    query = {
        role: {"projections": [measure(value) if isinstance(value, str) else value]}
        for role, value in roles.items()
    }
    text = {"expr": {"Literal": {"Value": f"'{title}'"}}}
    show = {"expr": {"Literal": {"Value": "true"}}}
    return {
        "$schema": f"{SCHEMAS}/item/report/definition/visualContainer/1.0.0/schema.json",
        "name": name,
        "position": {
            "x": x,
            "y": y,
            "z": order,
            "width": width,
            "height": height,
            "tabOrder": order,
        },
        "visual": {
            "visualType": kind,
            "query": {"queryState": query},
            "visualContainerObjects": {"title": [{"properties": {"show": show, "text": text}}]},
            "drillFilterOtherVisuals": True,
        },
    }


def project_files(tables: dict[str, pd.DataFrame], measures: list[tuple[str, str]]) -> dict:
    """Every file of the project, keyed by path relative to the .pbip folder."""
    report, model = f"{NAME}.Report", f"{NAME}.SemanticModel"
    definition = f"{SCHEMAS}/item/report/definition"
    files: dict[str, object] = {
        f"{NAME}.pbip": {
            "$schema": f"{SCHEMAS}/pbip/pbipProperties/1.0.0/schema.json",
            "version": "1.0",
            "artifacts": [{"report": {"path": report}}],
            "settings": {"enableAutoRecovery": True},
        },
        f"{report}/definition.pbir": {
            "$schema": f"{SCHEMAS}/item/report/definitionProperties/1.0.0/schema.json",
            "version": "4.0",
            "datasetReference": {"byPath": {"path": f"../{model}"}},
        },
        f"{report}/definition/version.json": {
            "$schema": f"{definition}/versionMetadata/1.0.0/schema.json",
            "version": "1.0.0",
        },
        f"{report}/definition/report.json": {
            "$schema": f"{definition}/report/1.0.0/schema.json",
            "themeCollection": {},
            "layoutOptimization": "None",
        },
        f"{report}/definition/pages/pages.json": {
            "$schema": f"{definition}/pagesMetadata/1.0.0/schema.json",
            "pageOrder": list(PAGES),
            "activePageName": next(iter(PAGES)),
        },
        f"{model}/definition.pbism": {"version": "4.0", "settings": {}},
        f"{model}/definition/database.tmdl": "database\n\tcompatibilityLevel: 1567\n",
        f"{model}/definition/model.tmdl": "model Model\n\tculture: en-US\n"
        "\tdefaultPowerBIDataSourceVersion: powerBI_V3\n\n"
        + "".join(f"ref table {name}\n" for name in tables),
        f"{model}/definition/relationships.tmdl": relationships_tmdl(),
    }
    for page, (title, visuals) in PAGES.items():
        folder = f"{report}/definition/pages/{page}"
        files[f"{folder}/page.json"] = {
            "$schema": f"{definition}/page/1.0.0/schema.json",
            "name": page,
            "displayName": title,
            "displayOption": "FitToPage",
            "height": 720,
            "width": 1280,
        }
        for order, spec in enumerate(visuals):
            name = f"{page}{order:02d}"
            files[f"{folder}/visuals/{name}/visual.json"] = visual_json(name, spec, order)

    for name, frame in tables.items():
        owned = [m for m in measures if m[0].startswith("Readiness") == (name == "readiness")]
        if name not in ("projects", "readiness"):
            owned = []
        files[f"{model}/definition/tables/{name}.tmdl"] = table_tmdl(name, frame, owned)
    return files


def write_project(tables: dict[str, pd.DataFrame], folder: Path) -> list[Path]:
    measures = read_measures(folder / "measures.dax")
    # Regenerate from scratch so removed pages or tables do not linger.
    for item in (f"{NAME}.Report/definition", f"{NAME}.SemanticModel/definition"):
        shutil.rmtree(folder / item, ignore_errors=True)
    written = []
    for relative, content in project_files(tables, measures).items():
        path = folder / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        if not isinstance(content, str):
            content = json.dumps(content, indent=2) + "\n"
        path.write_text(content, encoding="utf-8", newline="\n")
        written.append(path)
    return written
