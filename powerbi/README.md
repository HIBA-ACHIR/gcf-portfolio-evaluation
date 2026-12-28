# Power BI project

[GCFPortfolio.pbip](GCFPortfolio.pbip) contains the data model, relationships, DAX measures
and two report pages (portfolio overview and Readiness programme).

## Open it

1. Install [Power BI Desktop](https://www.microsoft.com/power-platform/products/power-bi/desktop)
   (free, Windows).
2. Double-click `GCFPortfolio.pbip`. If Power BI asks for it, enable
   **Power BI Project (.pbip)** under *File > Options > Preview features*, then reopen.
3. Click **Refresh** on the *Home* tab. The data is embedded in the project, so there are no
   paths to set. Visuals stay empty until the refresh finishes.

## Pages

![Portfolio overview](../docs/images/powerbi_overview.png)

![Readiness programme](../docs/images/powerbi_readiness.png)

Screenshots from Power BI Desktop 2.161 (French locale: *Md* is billion, *Tout* is All).
Many Readiness activities are empty in the source and appear as *Not specified*.

## Regenerate

```bash
gcfeval powerbi    # rebuild the project from data/raw
```

This overwrites the model and report definitions, so save manual changes in Power BI Desktop
under another name first. Measures are defined in [measures.dax](measures.dax).
