# GCF Portfolio Evaluation Analytics

A reproducible data-science pipeline on the public Green Climate Fund (GCF) portfolio:
from raw files to validated tables, statistics, machine-learning text classification,
retrieval, a findings report and a Power BI model.

> Independent personal project using public data. It is not affiliated with or endorsed
> by the Green Climate Fund or its Independent Evaluation Unit.

**Read the results: [reports/findings.md](reports/findings.md)**

![Funding by region](reports/figures/funding_by_region.png)

## Highlights

Snapshot retrieved on 27 December 2026 (372 funded activities, USD 21.38 billion,
875 Readiness grants):

- Project, entity and country totals reconcile; all 14 blocking quality checks pass.
- Projects of direct access entities are smaller than those of international entities
  (median USD 25.0m against 36.2m; Holm-adjusted p < 0.001). The regression, which
  adjusts for theme, sector, number of countries and year, puts the gap at about 23%.
- 325 Readiness grants have no activity label. A TF-IDF classifier reaches 0.80 macro-F1
  in grouped cross-validation (keyword rules: 0.71) and flags uncertain suggestions.
- Title search reaches a mean precision@10 of 0.85 (random ranking: 0.34).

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
| `powerbi/` | Model relationships and DAX measures |
| `docs/` | [Data dictionary](docs/data_dictionary.md), [methodology and limitations](docs/methodology.md) |
| `data/raw/` | Committed data snapshot and manifest |
| `data/processed/` | Generated, not committed |

## Data and licence

Data: [Green Climate Fund on HDX](https://data.humdata.org/organization/gcf), Creative
Commons Attribution (CC BY). Files in `data/raw/` are the published CSVs, combined by
table and re-encoded as UTF-8. Code: MIT, see [LICENSE](LICENSE).
