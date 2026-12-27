import pandas as pd
import pytest
import requests

from gcfeval import analysis, extract, ingest, ml, search


def test_composition_shares_sum_to_one():
    frame = pd.DataFrame({"theme": ["A", "A", "B"], "financing_usd": [1.0, 2.0, 7.0]})
    out = analysis.composition(frame, "theme")
    assert out["share_of_projects"].sum() == pytest.approx(1)
    assert out.loc["B", "share_of_financing"] == pytest.approx(0.7)


def test_mann_whitney_effect_direction():
    result = analysis.mann_whitney(pd.Series([10, 11, 12]), pd.Series([1, 2, 3]))
    assert result["effect"] == pytest.approx(1)


def test_longest_country_name_wins():
    gazetteer = extract.build_gazetteer(
        pd.DataFrame({"iso3": ["GIN", "GNB"], "country": ["Guinea", "Guinea-Bissau"]})
    )
    assert extract.extract_countries("Resilience in Guinea-Bissau", gazetteer) == {"GNB"}


def test_country_accents_and_apostrophes():
    gazetteer = extract.build_gazetteer(
        pd.DataFrame({"iso3": ["CIV"], "country": ["Côte d'Ivoire"]})
    )
    assert extract.extract_countries("Forests of Cote d’Ivoire", gazetteer) == {"CIV"}


def test_keyword_baseline():
    titles = pd.Series(["NAP process", "Direct Access Entity Support", "NDA support", "Other"])
    assert ml.keyword_baseline(titles) == [ml.AP, ml.ES, ml.NDA, ml.SF]


def test_repeated_titles_share_a_fold():
    groups = ml.title_groups(pd.Series(["Adaptation Planning", "adaptation  planning "]))
    assert groups.nunique() == 1


def test_search_ranks_the_matching_record_first_and_drops_unrelated_ones():
    index = search.ProjectIndex(
        pd.Series(["solar power in Mali", "mangrove restoration"]), pd.Series(["A", "B"])
    )
    assert [ref for ref, _ in index.search("solar energy")] == ["A"]
    assert index.search("zzz") == []


def test_fetch_retries_transient_errors(monkeypatch):
    calls = []

    class Response:
        def raise_for_status(self):
            pass

    def flaky_get(*args, **kwargs):
        calls.append(1)
        if len(calls) < 3:
            raise requests.ConnectionError("temporary")
        return Response()

    monkeypatch.setattr(ingest.requests, "get", flaky_get)
    monkeypatch.setattr(ingest.time, "sleep", lambda seconds: None)
    assert isinstance(ingest.fetch("https://example.invalid"), Response)
    assert len(calls) == 3


def test_access_trend_detects_a_rising_share():
    projects = pd.DataFrame(
        {
            "ref": list("abcdef"),
            "approval_year": [2016, 2016, 2017, 2017, 2018, 2018],
            "direct_access": [False, False, False, True, True, True],
        }
    )
    yearly, trend = analysis.access_trend(projects)
    assert yearly["direct_share"].tolist() == [0.0, 0.5, 1.0]
    assert trend["tau"] > 0


def test_readiness_summary_cancellation_rate():
    readiness = pd.DataFrame(
        {
            "region": ["A", "A"],
            "status": ["Cancelled", "Completed"],
            "financing_usd": [1.0, 3.0],
        }
    )
    row = analysis.readiness_summary(readiness, "region").loc["A"]
    assert row["cancellation_rate"] == 0.5
    assert row["financing_usd"] == 4.0


def test_bootstrap_interval_contains_the_estimate():
    difference, low, high = analysis.median_difference_ci(
        pd.Series(range(10, 30)), pd.Series(range(0, 20)), draws=500
    )
    assert difference == 10
    assert low <= difference <= high
