# Power BI Desktop report

Open [EnergyFlow.pbip](../powerbi/EnergyFlow.pbip) in Power BI Desktop. Keep the report and semantic model folders beside the project file. The report uses the Nord theme, nine main pages, a Market pulse tooltip and a Year detail drill-through target. Use the tab strip arrows for later pages. The year slicer is page-specific. Right-click a year column on the overview to access Year detail.

## Refresh

The tested path uses the local PostgreSQL warehouse through a Python snapshot export. Run from the repository root with Docker running after completing the warehouse and quality checks.

```powershell
.\.venv\Scripts\python.exe scripts/build_powerbi.py
```

Wait for the export to finish, then use Home → Refresh in Desktop. Save after refresh. The snapshots under data/processed/powerbi and the Desktop model cache stay out of Git. A new clone needs the snapshots before its first refresh. Power Query references the original D:\EnergyFlow-DE workspace. If moving the repository, update the File.Contents paths. The optional --rebuild switch regenerates report and model source files and can overwrite manual edits. Use only in a clean working copy with Desktop closed.

The UseWarehouse parameter defaults to false. Setting it to true selects the PostgreSQL.Database branch of each Power Query import. This requires local database authentication in Desktop and review of the read-only native SQL statements. No passwords are stored in the Power BI definitions. Both modes use Import. The native connector has not been tested end to end.

## How to read the report

| Page | Interpretation |
|---|---|
| Executive overview | Time-weighted hourly price and renewable MWh divided by total generation. Monthly charts scroll horizontally. |
| Generation mix | Production by technology and renewable status. Pumped storage is outside the renewable group. |
| Demand and seasonality | Load and residual demand in GW. Peak covers weekdays from 08:00 to 20:00 Berlin time. |
| Wholesale prices | Hourly means, prior-year comparison and duration below zero using native delivery minutes. |
| Renewable value | Spot value divided by technology output. Capture rate divides that price by mean market price. |
| Weather and energy | Equal-weight means for ten regional grid points. The calendar filters hourly observations and daily output. |
| Cross-border trade | Imports and exports are observed sums. Net balance is deliberately blank for partial coverage. |
| Energy crisis and nuclear exit | Fixed twelve-month windows around the 2023 closure. Descriptive comparison only. |
| Data quality | Current rule results and historical monitoring scores. Issue counts have different populations. |

Calendar filters Market and Supply on delivery day. Flows is annual by country with its own year filter. Closure, Checks and History retain their independent time scopes. See [source attribution](../DATA_SOURCES.md), [SQL definitions](analytics.md) and [monitoring rules](quality.md).

## Desktop checks

Power BI Desktop loaded the snapshot model and showed populated cards on all nine report pages. Filtering the overview to 2025 returned 437.90 TWh production, 465.82 TWh demand, 58.9% renewables and €89.32/MWh. The scope was restored to all years. The two hidden page bindings have structural tests. Their final interactive navigation still needs a clean Desktop session.
