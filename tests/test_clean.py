import pandas as pd

from gcfeval.clean import RESULT_AREAS, project_countries, split_result_areas, tidy_text
from gcfeval.ingest import decode


def test_result_areas_containing_commas_stay_whole():
    value = "Health, food, and water security, Transport"
    found, rest = split_result_areas(value)
    assert found == ["Transport", "Health, food, and water security"]
    assert rest == ""


def test_unknown_result_area_is_reported():
    found, rest = split_result_areas(f"{RESULT_AREAS[1]}, Space travel")
    assert found == ["Transport"]
    assert rest == "Space travel"


def test_missing_result_area():
    assert split_result_areas(pd.NA) == ([], "")


def test_countries_are_pooled_across_duplicate_rows():
    activities = pd.DataFrame({"Ref #": ["FP1", "FP1"], "Country Codes": ["KEN, MAR", "MAR, SEN"]})
    assert project_countries(activities)["iso3"].tolist() == ["KEN", "MAR", "SEN"]


def test_tidy_text_normalises_whitespace():
    out = tidy_text(pd.DataFrame({"a": ["  two\u00a0 words ", "   "]}))
    assert out.loc[0, "a"] == "two words"
    assert pd.isna(out.loc[1, "a"])


def test_decode_handles_both_encodings():
    for encoding in ("utf-8", "cp1252"):
        assert decode("Côte d’Ivoire".encode(encoding)) == "Côte d’Ivoire"
