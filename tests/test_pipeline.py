"""End-to-end test on the committed data snapshot (no network needed)."""

from pathlib import Path

import pytest

from gcfeval import clean, cli, validate

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"


@pytest.fixture(scope="module")
def raw():
    return clean.load_raw(RAW)


def test_blocking_quality_checks_pass(raw):
    checks = validate.validate(raw, clean.build_tables(raw))
    failed = checks[(checks["severity"] == "error") & ~checks["passed"]]
    assert failed.empty, failed.to_string()


def test_a_corrupted_amount_is_caught(raw):
    broken = {name: frame.copy() for name, frame in raw.items()}
    ref = broken["activities"].loc[0, "Ref #"]
    broken["activities"].loc[broken["activities"]["Ref #"] == ref, "FA Financing"] = "-1"
    checks = validate.validate(broken, clean.build_tables(broken)).set_index("check")
    assert not checks.loc["financing_positive", "passed"]
    assert not checks.loc["entity_financing_reconciles", "passed"]


def test_run_writes_every_output(tmp_path):
    assert cli.run(RAW, tmp_path / "processed", tmp_path / "reports") == 0
    for relative in (
        "reports/findings.md",
        "reports/dashboard.html",
        "reports/figures/funding_by_region.png",
        "processed/powerbi/projects.csv",
        "processed/readiness_activity_suggestions.csv",
    ):
        assert (tmp_path / relative).stat().st_size > 0
