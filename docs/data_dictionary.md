# Data dictionary

Source: [GCF datasets on HDX](https://data.humdata.org/organization/gcf), licensed
CC BY. `data/raw/manifest.json` records the retrieval date and a SHA-256 checksum per file.

## projects (one row per funded activity)

| Column | Type | Meaning |
| --- | --- | --- |
| ref | text, key | GCF reference (FP = funding proposal, SAP = simplified approval) |
| modality | FP, SAP | Approval process |
| name | text | Project title |
| entity | text | Accredited entity (short name) |
| board_meeting | text | Board meeting that approved it |
| sector | Public, Private | |
| theme | Adaptation, Mitigation, Cross-cutting | |
| size | Micro, Small, Medium, Large | GCF size category |
| approval_date, completion_date | date | Completion may be planned, and may be missing |
| ess_category | text | Environmental and social safeguards category |
| financing_usd | number | GCF funding (FA financing), USD; excludes co-financing |
| result_areas | text | As published |
| status | text | Implementation status |
| url | text | Project page |
| approval_year | integer | Derived |
| planned_years | number | Derived: completion minus approval |
| n_countries | integer | Derived: distinct ISO3 codes |
| direct_access | boolean | Derived from the entity table |
| entity_type | National, Regional, International | Derived from the entity table |

## Other tables

| Table | Grain | Columns |
| --- | --- | --- |
| project_countries | project and country | ref, iso3 |
| project_result_areas | project and result area | ref, result_area |
| countries | country | iso3, country, region, ldc, sids, reported_financing_usd, reported_projects |
| entities | accredited entity with approvals | entity, entity_name, direct_access, entity_type, sector, reported_projects, reported_financing_usd |
| readiness | Readiness grant record | ref, activity, title, country, delivery_partner, region, status, approval_date, financing_usd |

`readiness.ref` is not unique in the source, so it must not be used as a key.
