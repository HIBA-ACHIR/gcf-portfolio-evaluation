# Methodology and limitations

## Pipeline

1. **Ingest:** download every GCF CSV on HDX, with retries; decode UTF-8 or Windows-1252.
2. **Clean:** normalise whitespace, type dates and amounts, keep one row per project,
   pool country lists, parse result areas against a fixed vocabulary.
3. **Validate:** schema, range and consistency checks, plus reconciliation of project
   funding with the separately published entity and country totals. A failing `error`
   check stops the run.
4. **Analyse, model, report.**

## Choices

- **Multi-country funding** is split equally between countries. Published country totals
  match this rule; actual allocations within a programme may differ.
- **Non-parametric tests**, because project sizes are strongly right-skewed. Holm
  correction is applied over the four tests.
- **Log-linear regression** with HC3 standard errors.
- **Grouped cross-validation**, so repeated Readiness titles cannot leak between folds.

## Limitations

- This is a snapshot of *approved* activities. Rejected or withdrawn proposals are not
  observed, so nothing here speaks to the chances of approval.
- Regression results are associations. Entity capacity, country demand and programme
  design are not observed.
- Project size excludes co-financing, and approval is not disbursement.
- Lapsed, discontinued and completed projects are too few for a model of outcomes.
- Readiness suggestions are trained on short titles and need human review, especially
  the Strategic Framework class and rows flagged `needs_review`.
- The retrieval evaluation uses result-area tags as a proxy for relevance, with eight
  queries written by the author. It is indicative, not a benchmark.
- Country extraction is scored for precision only, because a title need not name every
  country of a project.
- The data contains no interviews or evaluation documents, so qualitative analysis is
  outside the scope of this repository.
