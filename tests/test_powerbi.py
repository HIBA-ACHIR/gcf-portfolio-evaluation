import base64
import re
import shutil
import zlib
from pathlib import Path

import pandas as pd

from gcfeval import clean, powerbi

ROOT = Path(__file__).resolve().parents[1]


def test_measures_are_parsed():
    names = [name for name, _ in powerbi.read_measures(ROOT / "powerbi" / "measures.dax")]
    assert "GCF Funding" in names and "Readiness Cancellation Rate" in names


def test_embedded_data_round_trips():
    frame = pd.DataFrame({"name": ["Côte d’Ivoire, west"], "financing_usd": [1.5]})
    packed = re.search(r'FromText\("([^"]+)"', powerbi.embedded_query(frame)).group(1)
    text = zlib.decompress(base64.b64decode(packed), -15).decode("utf-8")
    assert text == 'name,financing_usd\n"Côte d’Ivoire, west",1.5\n'


def test_report_only_uses_fields_that_exist(tmp_path):
    shutil.copy(ROOT / "powerbi" / "measures.dax", tmp_path)
    tables = clean.build_tables(clean.load_raw(ROOT / "data" / "raw"))
    measures = {name for name, _ in powerbi.read_measures(tmp_path / "measures.dax")}
    assert powerbi.write_project(tables, tmp_path)
    for _, visuals in powerbi.PAGES.values():
        for *_, roles in visuals:
            for value in roles.values():
                if isinstance(value, str):
                    assert value in measures
                else:
                    table, name = value["queryRef"].split(".")
                    assert name in tables[table].columns
