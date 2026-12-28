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


def measure_table(name: str) -> str:
    """The table a measure belongs to; visuals must reference it there."""
    return "readiness" if name.startswith("Readiness") else "projects"


def measure(name: str) -> dict:
    return field("Measure", measure_table(name), name)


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


def visual_container(name: str, spec: tuple, order: int) -> dict:
    """One visual in the classic report.json layout, whose settings are JSON strings."""
    kind, title, (x, y, width, height), roles = spec
    fields = {r: measure(v) if isinstance(v, str) else v for r, v in roles.items()}
    sources, selects = [], []
    for item in fields.values():
        ((field_kind, body),) = item["field"].items()
        table = body["Expression"]["SourceRef"]["Entity"]
        sources.append({"Name": table, "Entity": table, "Type": 0})
        selects.append(
            {
                field_kind: {
                    "Expression": {"SourceRef": {"Source": table}},
                    "Property": body["Property"],
                },
                "Name": item["queryRef"],
            }
        )
    text = {"expr": {"Literal": {"Value": f"'{title}'"}}}
    show = {"expr": {"Literal": {"Value": "true"}}}
    position = {"x": x, "y": y, "z": order, "width": width, "height": height}
    config = {
        "name": name,
        "layouts": [{"id": 0, "position": {**position, "tabOrder": order}}],
        "singleVisual": {
            "visualType": kind,
            "projections": {
                role: [{"queryRef": item["queryRef"], "active": True}]
                for role, item in fields.items()
            },
            "prototypeQuery": {"Version": 2, "From": sources, "Select": selects},
            "drillFilterOtherVisuals": True,
            "vcObjects": {"title": [{"properties": {"show": show, "text": text}}]},
        },
    }
    if kind == "slicer":
        # A list slicer this short shows a single value, so use a dropdown.
        mode = {"expr": {"Literal": {"Value": "'Dropdown'"}}}
        config["singleVisual"]["objects"] = {"data": [{"properties": {"mode": mode}}]}
    return {**position, "config": json.dumps(config), "filters": "[]"}


def report_layout() -> dict:
    sections = [
        {
            "name": page,
            "displayName": title,
            "displayOption": 1,
            "ordinal": ordinal,
            "width": 1280,
            "height": 720,
            "config": "{}",
            "filters": "[]",
            "visualContainers": [
                visual_container(f"{page}{order:02d}", spec, order)
                for order, spec in enumerate(visuals)
            ],
        }
        for ordinal, (page, (title, visuals)) in enumerate(PAGES.items())
    ]
    # Power BI fails with "report failed to load" when no base theme is declared.
    theme = {"name": "CY24SU10", "version": "5.61", "type": 2}
    theme_file = {"name": theme["name"], "path": f"BaseThemes/{theme['name']}.json", "type": 202}
    package = {"name": "SharedResources", "type": 2, "disabled": False, "items": [theme_file]}
    config = {"version": "5.43", "themeCollection": {"baseTheme": theme}, "activeSectionIndex": 0}
    return {
        "config": json.dumps(config),
        "resourcePackages": [{"resourcePackage": package}],
        "layoutOptimization": 0,
        "sections": sections,
    }


def project_files(tables: dict[str, pd.DataFrame], measures: list[tuple[str, str]]) -> dict:
    """Every file of the project, keyed by path relative to the .pbip folder."""
    report, model = f"{NAME}.Report", f"{NAME}.SemanticModel"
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
        f"{report}/report.json": report_layout(),
        f"{model}/definition.pbism": {"version": "4.0", "settings": {}},
        f"{model}/definition/database.tmdl": "database\n\tcompatibilityLevel: 1567\n",
        f"{model}/definition/model.tmdl": "model Model\n\tculture: en-US\n"
        "\tdefaultPowerBIDataSourceVersion: powerBI_V3\n\n"
        + "".join(f"ref table {name}\n" for name in tables),
        f"{model}/definition/relationships.tmdl": relationships_tmdl(),
    }

    for name, frame in tables.items():
        owned = [m for m in measures if measure_table(m[0]) == name]
        if name not in ("projects", "readiness"):
            owned = []
        files[f"{model}/definition/tables/{name}.tmdl"] = table_tmdl(name, frame, owned)
    return files


def write_project(tables: dict[str, pd.DataFrame], folder: Path) -> list[Path]:
    measures = read_measures(folder / "measures.dax")
    # The source leaves many activities empty, which charts would show as an unnamed bar.
    readiness = tables["readiness"]
    activity = readiness["activity"].fillna("Not specified")
    tables = {**tables, "readiness": readiness.assign(activity=activity)}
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
