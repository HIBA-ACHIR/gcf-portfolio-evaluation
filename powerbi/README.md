# Power BI model

Run `gcfeval run`, then in Power BI Desktop use **Get data > Text/CSV** (encoding UTF-8)
for each file in `data/processed/powerbi/`.

## Relationships

| From (many) | To (one) |
| --- | --- |
| `project_countries[ref]` | `projects[ref]` |
| `project_countries[iso3]` | `countries[iso3]` |
| `project_result_areas[ref]` | `projects[ref]` |
| `projects[entity]` | `entities[entity]` |

`readiness` stands alone: it names countries rather than using ISO3 codes.

Then add the measures in [measures.dax](measures.dax).

## Suggested pages

1. **Portfolio overview:** cards for funding, projects and median size; funding by theme;
   approvals by year.
2. **Geography:** map of `countries[iso3]` with *Allocated Funding*; slicers for LDC and SIDS.
3. **Access:** *Direct Access Share* by region and theme; entity table.
4. **Readiness:** funding and cancellation rate by region and activity.

To group countries by region in visuals, use `countries[region]`.
