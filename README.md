# GCF Portfolio Evaluation Analytics

A reproducible data-science pipeline on the public Green Climate Fund (GCF) portfolio:
from raw files to validated tables, statistics, machine-learning text classification,
retrieval, a findings report and a Power BI model.

> Independent personal project using public data. It is not affiliated with or endorsed
> by the Green Climate Fund or its Independent Evaluation Unit.

[![CI](https://github.com/HIBA-ACHIR/gcf-portfolio-evaluation/actions/workflows/ci.yml/badge.svg)](https://github.com/HIBA-ACHIR/gcf-portfolio-evaluation/actions/workflows/ci.yml)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
![Licence: MIT](https://img.shields.io/badge/code-MIT-green)
![Data: CC BY](https://img.shields.io/badge/data-CC%20BY-lightgrey)

**Read the full results: [reports/findings.md](reports/findings.md)**

```mermaid
flowchart LR
    A[HDX: GCF datasets] --> B[Ingest] --> C[Clean] --> D{Quality checks}
    D --> E[Statistics]
    D --> F[Text classifier]
    D --> G[Search and extraction]
    D --> H[Power BI tables]
    E & F & G --> I[Findings report]
```

## Highlights

Snapshot retrieved on 27 December 2026 (372 funded activities, USD 21.38 billion,
875 Readiness grants):

- Project, entity and country totals reconcile; all 14 blocking quality checks pass.
- Projects of direct access entities are smaller than those of international entities
  (median USD 25.0m against 36.2m; Holm-adjusted p < 0.001). The regression, which
  adjusts for theme, sector, number of countries and year, puts the gap at about 23%.
- 325 Readiness grants have no activity label. A TF-IDF classifier reaches 0.80 macro-F1
  in grouped cross-validation (keyword rules: 0.71) and flags uncertain suggestions.
- Accepting only suggestions with at least 70% confidence gives 93% accuracy and covers
  63% of grants, so the rest can go to human review.
- The direct access share of approvals rose in recent years, but the trend over the whole
  period is not significant at the 5% level (Kendall's tau 0.09, p = 0.055).
- Title search reaches a mean precision@10 of 0.85 (random ranking: 0.34).

## Interactive dashboard

[reports/dashboard.html](reports/dashboard.html) filters the portfolio by region, theme and
access modality. Download it and open it in a browser; it needs no server.

![Dashboard](docs/images/dashboard.png)

## Power BI

A ready-made [Power BI project](powerbi/README.md) with the data model, measures and two
report pages.

![Power BI layout preview](docs/images/powerbi_preview.png)

_Layout preview drawn in Python from the project data, not a Power BI screenshot._

## Portfolio at a glance

| Funding by region | Funding by theme |
| --- | --- |
| ![Funding by region](reports/figures/funding_by_region.png) | ![Funding by theme](reports/figures/funding_by_theme.png) |
| **Approvals by year** | **Result areas** |
| ![Projects by approval year](reports/figures/projects_by_year.png) | ![Result areas](reports/figures/result_areas.png) |

## Machine learning

![Classifier comparison](reports/figures/classifier_comparison.png)

## Direct access over time

![Direct access trend](reports/figures/direct_access_trend.png)

## Screenshots

Images of real command output, regenerated with `python docs/make_screenshots.py`.

### Searching funded activities

![Output of gcfeval search](docs/images/search.png)

### Test suite

![Output of pytest](docs/images/tests.png)

## Quick start

Python 3.10 or later.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

gcfeval run                        # tables, checks, figures, report (works offline)
gcfeval search "solar irrigation"  # search funded activities
gcfeval download                   # optional: refresh the data snapshot
pytest
ruff check .
```

## Layout

| Path | Content |
| --- | --- |
| `src/gcfeval/ingest.py` | Download with retries, encoding handling, checksums |
| `src/gcfeval/clean.py` | Cleaning, de-duplication, reshaping |
| `src/gcfeval/validate.py` | Data-quality and reconciliation checks |
| `src/gcfeval/analysis.py` | Composition, hypothesis tests, regression |
| `src/gcfeval/ml.py` | Readiness activity classifier with baselines |
| `src/gcfeval/search.py` | Retrieval and its evaluation |
| `src/gcfeval/extract.py` | Country extraction from titles and its evaluation |
| `src/gcfeval/dashboard.py` | Self-contained interactive dashboard |
| `powerbi/` | Power BI project (.pbip) and DAX measures |
| `docs/` | [Data dictionary](docs/data_dictionary.md), [methodology and limitations](docs/methodology.md) |
| `data/raw/` | Committed data snapshot and manifest |
| `data/processed/` | Generated, not committed |

## Data and licence

Data: [Green Climate Fund on HDX](https://data.humdata.org/organization/gcf), Creative
Commons Attribution (CC BY). Files in `data/raw/` are the published CSVs, combined by
table and re-encoded as UTF-8. Code: MIT, see [LICENSE](LICENSE).
