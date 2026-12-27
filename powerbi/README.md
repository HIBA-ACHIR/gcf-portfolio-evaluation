# Power BI project

[GCFPortfolio.pbip](GCFPortfolio.pbip) contains the data model, relationships, DAX measures
and two report pages (portfolio overview and Readiness programme).

## Open it

1. Install [Power BI Desktop](https://www.microsoft.com/power-platform/products/power-bi/desktop)
   (free, Windows).
2. Double-click `GCFPortfolio.pbip`. If Power BI asks for it, enable
   **Power BI Project (.pbip)** and **enhanced report format (PBIR)** under
   *File > Options > Preview features*, then reopen.
3. Click **Refresh**. The data is embedded in the project, so there are no paths to set.

![Layout preview](../docs/images/powerbi_preview.png)

The image above is a layout preview drawn in Python, not a Power BI screenshot.

## Status

The JSON files are validated against Microsoft's published schemas. The project has not yet
been opened in Power BI Desktop.

## Regenerate

```bash
gcfeval powerbi                        # rebuild the project from data/raw
python docs/make_powerbi_preview.py    # redraw the preview
```

`gcfeval powerbi` overwrites the model and report definitions, so save manual changes in
Power BI Desktop under another name first. Measures are defined in
[measures.dax](measures.dax).
