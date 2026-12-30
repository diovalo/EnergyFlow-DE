# EnergyFlow DE

**German Electricity Market Analytics & Business Intelligence Platform**

**[Open the live dashboards](https://diovalo.github.io/EnergyFlow-DE/)** · [GitHub Actions](https://github.com/diovalo/EnergyFlow-DE/actions/workflows/ci.yml) · [MIT License](LICENSE)

What was a megawatt-hour of German solar generation worth in 2025? The German–Luxembourg day-ahead market averaged **€89.32/MWh**. Weighting each price by the electricity solar plants produced during that interval gives **€45.96/MWh**. The difference matters when estimating the spot value of a generation portfolio.

EnergyFlow DE connects six years of German electricity and weather data to a PostgreSQL warehouse, nine Power BI dashboards and automated Excel reports. The analysis covers **52,608 delivery hours** from 2020 through 2025.

[Excel workbook](https://github.com/diovalo/EnergyFlow-DE/releases/download/v0.1.0/EnergyFlow.xlsx) · [2025 management PDF](https://github.com/diovalo/EnergyFlow-DE/releases/download/v0.1.0/EnergyFlow-2025.pdf) · [Power BI snapshots](https://github.com/diovalo/EnergyFlow-DE/releases/download/v0.1.0/EnergyFlow-snapshots.zip)

[Power BI gallery](docs/gallery.md) · [Read the market analysis](docs/findings.md) · [Run the demo](docs/demo.md) · [Set up the project](SETUP.md)

[![Power BI executive overview showing six years of output, demand, renewable share and prices](assets/screenshots/powerbi-1.png)](https://diovalo.github.io/EnergyFlow-DE/)

*Power BI Desktop, all six delivery years. The dashboard shows total output and demand across the selected period.*

## Three results worth investigating

| Question | Finding | Why it matters |
|---|---|---|
| How much does production timing matter? | Solar captured 51.45% of the 2025 average price. Onshore wind captured 86.56% and offshore wind 95.76%. | Use each technology’s production profile when estimating spot value. |
| Can prices rise while more intervals go negative? | The annual mean rose from €78.51 to €89.32/MWh between 2024 and 2025. Negative prices lasted 117 hours and 45 minutes longer. | An annual average hides the periods when flexible demand might benefit. |
| Can the trade balance be trusted? | Germany imported a net 21.92 TWh in 2025 across 11 partners. Some earlier years lack complete records. | The report leaves net trade blank when any required interval is missing. |

## Design decisions

- **Store interval keys in UTC.** The two occurrences of the same local hour in autumn have distinct keys. Berlin calendar dates still determine the reporting year.
- **Weight prices by delivered energy.** A generator earns the prices in effect when it produces electricity. Weighting each interval by output captures that difference from the market average.
- **Preserve gaps in cross-border data.** Missing partner readings can distort net exports. The dashboard flags incomplete coverage instead of assuming zero flow.

## How the system works

```mermaid
flowchart LR
    S["SMARD electricity"] --> P["Python ETL"]
    W["Open-Meteo weather"] --> P
    P --> A["Validated Parquet"]
    A --> D["PostgreSQL 17"]
    D --> V["11 SQL reports"]
    V --> Q{"36 quality checks"}
    Q -->|Pass or warn| B["Power BI snapshots"]
    Q -->|Pass or warn| E["Excel and PDF"]
    Q -->|Fail| H["Keep previous reports"]
    B -->|Desktop refresh| R["Power BI report"]
```

[Architecture and refresh sequence](docs/architecture.md) · [Warehouse entity diagram](docs/warehouse.md) · [Data sources and licences](DATA_SOURCES.md)

| Engineering decision | Implementation |
|---|---|
| Preserve the repeated autumn hour | [Python transformations](src/energyflow/transform.py) join on UTC and retain the Berlin delivery date, local hour and offset. |
| Value every delivery interval at the applicable price | [PostgreSQL analytics](database/migrations/002_analytics.sql) match quarter-hour output to hourly or quarter-hour products before aggregation. |
| Keep repairs traceable | [Quality monitoring](docs/quality.md) records repair flags, exceptions, thresholds and run history. |
| Reconcile reports before replacing files | [Reporting automation](scripts/refresh_reports.py) stages seven Power BI inputs, an Excel workbook and a ten-page PDF. |
| Test on a clean checkout | [GitHub Actions](.github/workflows/ci.yml) defines Windows and Linux checks, an isolated PostgreSQL job and optional source delivery. |

## Explore or reproduce

- **Without desktop software**, download [the offline portfolio](assets/EnergyFlow-DE.html) and open it in a browser. Choose from nine dashboards, change delivery years, and download the tables as CSV. Renewable value compares solar and wind capture prices. **View Power BI** opens the original static exports. GitHub displays the HTML source in its file viewer.
- **For Power BI Desktop**, [use the seven CSVs](docs/powerbi.md#open-the-released-snapshot) to explore the nine report pages and 39 DAX measures without a local database.
- **For analysts**, see the [SQL analysis](docs/analytics.md), [Power BI model](docs/powerbi.md), [Excel reporting guide](excel/README.md) and [Power Automate flow](power_automate/README.md).
- **For developers**, follow the [Windows setup and build sequence](SETUP.md) and [test guide](docs/ci.md). The source package omits local credentials, raw archives and desktop caches.

The [release checklist](docs/release.md) covers packaging and verification. The local suite covers 48 tests, including delivery-time edge cases, report reconciliation and the offline portfolio. [GitHub Actions](https://github.com/diovalo/EnergyFlow-DE/actions/workflows/ci.yml) runs the portable checks on Windows and Ubuntu, then tests a fresh PostgreSQL instance and the extracted ZIP on Ubuntu. Power Automate runs an attended refresh. Power BI Desktop loads the refreshed files through **Home → Refresh**.

## Sources and scope

The original project code is available under the [MIT License](LICENSE). Third-party data retains the [source-specific licences and attribution requirements](DATA_SOURCES.md).

Electricity data © [Bundesnetzagentur | SMARD.de](https://www.smard.de/en/datennutzung). Weather data by [Open-Meteo](https://open-meteo.com/), including modified Copernicus Climate Change Service information (ECMWF ERA5). EnergyFlow DE converts units, aligns intervals, flags repairs and aggregates observations under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Weather comparisons use ten locations. Capture prices exclude subsidies, hedges and contract terms.

