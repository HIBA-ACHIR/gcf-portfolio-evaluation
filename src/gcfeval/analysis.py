"""Descriptive statistics, hypothesis tests and regression on the project table."""

from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats
from statsmodels.stats.diagnostic import het_breuschpagan
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.outliers_influence import variance_inflation_factor


def composition(projects: pd.DataFrame, by: str) -> pd.DataFrame:
    """Projects, funding and their portfolio shares for each value of `by`."""
    out = projects.groupby(by)["financing_usd"].agg(
        projects="size", financing_usd="sum", median_usd="median"
    )
    out["share_of_projects"] = out["projects"] / out["projects"].sum()
    out["share_of_financing"] = out["financing_usd"] / out["financing_usd"].sum()
    return out.sort_values("financing_usd", ascending=False)


def by_region(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Funding by region, splitting each project equally between its countries."""
    projects = tables["projects"][["ref", "financing_usd", "n_countries"]]
    links = tables["project_countries"].merge(projects, on="ref")
    links["share"] = links["financing_usd"] / links["n_countries"]
    links = links.merge(tables["countries"][["iso3", "region"]], on="iso3")
    out = links.groupby("region").agg(financing_usd=("share", "sum"), projects=("ref", "nunique"))
    out["share_of_financing"] = out["financing_usd"] / out["financing_usd"].sum()
    return out.sort_values("financing_usd", ascending=False)


def mann_whitney(a: pd.Series, b: pd.Series) -> dict:
    """Two-sided Mann-Whitney U with the rank-biserial correlation as effect size."""
    result = stats.mannwhitneyu(a, b, alternative="two-sided")
    return {
        "n_a": len(a),
        "n_b": len(b),
        "median_a": float(a.median()),
        "median_b": float(b.median()),
        "effect": float(2 * result.statistic / (len(a) * len(b)) - 1),
        "p_value": float(result.pvalue),
    }


def chi_square(frame: pd.DataFrame, row: str, column: str) -> dict:
    """Chi-square test of independence with Cramer's V."""
    table = pd.crosstab(frame[row], frame[column])
    statistic, p_value, dof, expected = stats.chi2_contingency(table)
    cramers_v = np.sqrt(statistic / (table.to_numpy().sum() * (min(table.shape) - 1)))
    return {
        "effect": float(cramers_v),
        "p_value": float(p_value),
        "dof": int(dof),
        "min_expected": float(expected.min()),
    }


def hypothesis_tests(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Four tests of access and country groups, with Holm correction across the family."""
    projects = tables["projects"].dropna(subset=["direct_access", "financing_usd"]).copy()
    projects["direct_access"] = projects["direct_access"].astype(bool)
    usd = projects["financing_usd"]

    single = tables["project_countries"].merge(projects, on="ref").query("n_countries == 1")
    single = single.merge(tables["countries"][["iso3", "ldc", "sids"]], on="iso3")

    rows = [
        {
            "question": "Do direct access and international entities differ in project size?",
            "test": "Mann-Whitney U",
            **mann_whitney(usd[projects["direct_access"]], usd[~projects["direct_access"]]),
        },
        {
            "question": "Is theme independent of the access modality?",
            "test": "Chi-square",
            **chi_square(projects, "theme", "direct_access"),
        },
    ]
    for flag, label in (("ldc", "LDC"), ("sids", "SIDS")):
        rows.append(
            {
                "question": f"Do single-country projects differ in size between {label} "
                "and other countries?",
                "test": "Mann-Whitney U",
                **mann_whitney(
                    single.loc[single[flag], "financing_usd"],
                    single.loc[~single[flag], "financing_usd"],
                ),
            }
        )
    out = pd.DataFrame(rows)
    out["p_holm"] = multipletests(out["p_value"], method="holm")[1]
    return out


def size_regression(projects: pd.DataFrame):
    """OLS on log funding with heteroskedasticity-robust (HC3) standard errors."""
    data = projects.dropna(subset=["direct_access", "financing_usd", "approval_year"]).copy()
    data["direct_access"] = data["direct_access"].astype(int)
    data["private"] = (data["sector"] == "Private").astype(int)
    data["log_financing"] = np.log(data["financing_usd"])
    data["log_countries"] = np.log(data["n_countries"].clip(lower=1))
    data["years_since_2015"] = data["approval_year"] - 2015
    formula = (
        "log_financing ~ direct_access + private + C(theme) + log_countries + years_since_2015"
    )
    return smf.ols(formula, data=data).fit(cov_type="HC3")


def regression_table(model) -> pd.DataFrame:
    """Coefficients with 95% intervals and the implied percentage change in funding."""
    interval = model.conf_int()
    out = pd.DataFrame(
        {
            "coefficient": model.params,
            "ci_low": interval[0],
            "ci_high": interval[1],
            "p_value": model.pvalues,
            "percent_change": (np.exp(model.params) - 1) * 100,
        }
    )
    out.loc["Intercept", "percent_change"] = np.nan  # a baseline level, not a change
    return out


def access_trend(projects: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Direct-access share of approvals per year, with a rank test for a time trend."""
    data = projects.dropna(subset=["direct_access", "approval_year"])
    data = data.assign(direct=data["direct_access"].astype(bool).astype(int))
    yearly = data.groupby("approval_year").agg(projects=("ref", "size"), direct=("direct", "sum"))
    yearly["direct_share"] = yearly["direct"] / yearly["projects"]
    tau, p_value = stats.kendalltau(data["approval_year"], data["direct"])
    return yearly, {"tau": float(tau), "p_value": float(p_value)}


def readiness_summary(readiness: pd.DataFrame, by: str) -> pd.DataFrame:
    """Readiness grants, funding and cancellation rate for each value of `by`."""
    data = readiness.assign(cancelled=readiness["status"] == "Cancelled")
    out = data.groupby(by).agg(
        grants=("status", "size"),
        financing_usd=("financing_usd", "sum"),
        median_usd=("financing_usd", "median"),
        cancellation_rate=("cancelled", "mean"),
    )
    return out.sort_values("financing_usd", ascending=False)


def median_difference_ci(
    a: pd.Series, b: pd.Series, draws: int = 5000, seed: int = 42
) -> tuple[float, float, float]:
    """Median of `a` minus median of `b`, with a 95% percentile bootstrap interval."""
    rng = np.random.default_rng(seed)
    first = rng.choice(a.to_numpy(), size=(draws, len(a)))
    second = rng.choice(b.to_numpy(), size=(draws, len(b)))
    differences = np.median(first, axis=1) - np.median(second, axis=1)
    low, high = np.percentile(differences, [2.5, 97.5])
    return float(a.median() - b.median()), float(low), float(high)


def regression_diagnostics(model) -> pd.DataFrame:
    """Checks on the assumptions behind the size regression."""
    exog, names = model.model.exog, model.model.exog_names
    worst_vif = max(
        variance_inflation_factor(exog, i) for i, name in enumerate(names) if name != "Intercept"
    )
    return pd.DataFrame(
        [
            ("Breusch-Pagan p-value (constant variance)", het_breuschpagan(model.resid, exog)[1]),
            ("Jarque-Bera p-value (normal residuals)", stats.jarque_bera(model.resid).pvalue),
            ("Largest variance inflation factor", worst_vif),
        ],
        columns=["diagnostic", "value"],
    )
