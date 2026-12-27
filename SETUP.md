# EnergyFlow DE implementation guide

[Excel workbook](https://github.com/diovalo/EnergyFlow-DE/releases/download/v0.1.0/EnergyFlow.xlsx) · [2025 management PDF](https://github.com/diovalo/EnergyFlow-DE/releases/download/v0.1.0/EnergyFlow-2025.pdf) · [Power BI snapshots](https://github.com/diovalo/EnergyFlow-DE/releases/download/v0.1.0/EnergyFlow-snapshots.zip)

[Open the Power BI snapshot without a database](docs/powerbi.md#open-the-released-snapshot).

German electricity market analytics for 2020–2025. Local extraction and transformation produce validated Parquet datasets. PostgreSQL stores the dimensional warehouse and hourly reporting views.

## First setup on Windows

Use native CPython 3.13 and Docker Desktop in Linux container mode. Run from the repository root in PowerShell.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -c requirements-win-py313.txt -e '.[dev,excel]'
.\.venv\Scripts\python.exe scripts/init_env.py
docker compose up -d --wait
```

The initialization script creates a private local .env and refuses to overwrite it. Keep it out of Git and do not share resolved Compose output. PostgreSQL applies database/init only on first initialization of the named volume. Keep the original credentials when restarting. Changing .env alone does not rotate existing passwords.

## Checks for an existing installation

```powershell
docker compose up -d --wait
.\.venv\Scripts\python.exe -m energyflow.db
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\ruff.exe check src tests scripts
```

Run the full suite after building the warehouse and reports. For an empty checkout, use the [portable checks](docs/ci.md). Stop with `docker compose stop` to preserve the database.

## DBeaver

Use PostgreSQL at 127.0.0.1 on port 5432, database energyflow, role energyflow_app. Use ENERGYFLOW_PASSWORD from the local .env. The application role can create schemas in this database and has no cluster administrator privileges.

## Phase 2 — historical extraction

Run from the root with the project environment. PostgreSQL is not required for extraction.

```powershell
.\.venv\Scripts\python.exe -m energyflow.extract
if ($LASTEXITCODE -eq 0) { .\.venv\Scripts\python.exe -m energyflow.validate }
```

The downloader stores one file per series group or city and delivery year under data/raw. It skips existing files, checks previously validated SHA-256 digests and retries transient failures. The first run also caches SMARD's module configuration. Run one downloader at a time. To request a revised historical partition, move its original file outside data/raw and rerun both commands. The cache does not poll for retroactive source revisions.

Check logs/extract.log for retries. Validation checks expected timestamp sequences, units, annual schemas and Parquet readback. A successful run writes data/raw/manifest.json with row counts, source hashes and null counts per column. Missing measurements are retained. For interrupted runs, use the validation exit code before consuming any partitions.

See [sources and data conventions](DATA_SOURCES.md).

Regenerate the [coverage report](docs/coverage.md) after validation with `.\.venv\Scripts\python.exe scripts/coverage_report.py`.

## Phase 3 — transformation

After successful Phase 2 validation, run `.\.venv\Scripts\python.exe -m energyflow.transform` from the repository root. This rebuilds annual Parquet files under data/processed and the [annual checks](docs/hourly_checks.csv). Wait for a successful exit before loading a batch because replacement is atomic per file only.

| Directory | Row grain and use |
|---|---|
| energy_15min | German technology output, load and repair flags per quarter hour |
| prices | DE-LU EUR/MWh at native delivery duration in minutes |
| trade_15min, trade_hourly | One row per partner per interval. Imports and exports are positive magnitudes. Net export equals exports minus imports. |
| weather_hourly | One row per sampled city per UTC hour |
| market_hourly | One row per UTC hour with German delivery date, local hour and UTC offset |

Join on start_utc. Filter to partners_reporting = 11 for full trade coverage. Observed sums use only available partners. Reported net exports remain null if absent. For complete hours the reported and computed net balances must agree within 0.161 MWh to allow for source rounding.

The [German nuclear shutdown](https://www.smard.de/en/closure-of-the-last-nuclear-power-plants-210572) supports filling missing nuclear output with zero from 16 April 2023 German time. Earlier gaps fail validation. Missing residual load equals grid load less onshore wind, offshore wind and photovoltaics. Preserve published residual load where present. Flags identify both changes and hourly counts record affected quarters.

Renewable share divides biomass, hydropower, both wind types, photovoltaics and other renewable energy by total generation including pumped storage. Recompute from sums across hours. Hourly prices average equal-duration products. Negative hours in the report sum negative delivery minutes divided by 60.

Weather uses the original UTC hour for instantaneous data and shifts preceding-hour radiation and precipitation back one hour using buffered JSON. Sample means give equal weight to all ten cities and should not be interpreted as national estimates.

## Phase 4 — PostgreSQL warehouse

Run `.\.venv\Scripts\python.exe -m energyflow.warehouse` after Phase 3 with Docker running. The loader applies migrations, checks input hashes, bulk loads changed years and reconciles every year. Query `mart.hourly` for one row per delivery hour.

See the [warehouse guide and entity diagram](docs/warehouse.md) and [DBeaver verification queries](database/inspect.sql).

## Phase 5 — SQL analytics

Run `.\.venv\Scripts\python.exe -m energyflow.analytics` with the full warehouse online. The [analytics guide](docs/analytics.md) describes the eleven reports, metric definitions, results and performance comparison. The [SQL report pack](analytics/sql/reports.sql) can also be run in DBeaver after migration.

## Phase 6 — data quality

The full warehouse CLI now runs 36 checks. For an independent check run `.\.venv\Scripts\python.exe -m energyflow.quality`. Review the [operations guide](docs/quality.md), [thresholds](config/quality.toml) and [monitoring queries](analytics/sql/quality.sql). The generated report is in data/processed/quality/report.md.

## Phase 7 — Power BI

Open the [Power BI project](powerbi/EnergyFlow.pbip). The [report guide](docs/powerbi.md) covers the nine main pages, snapshot refresh, optional PostgreSQL imports and validation. Run `.\.venv\Scripts\python.exe scripts/build_powerbi.py` to update snapshots without rebuilding the report.

## Phase 8 — Excel management reporting

Run `.\.venv\Scripts\python.exe -m energyflow.excel` to generate the workbook and PDF. Choose a year in Executive B6. The [refresh guide](excel/README.md) explains how to rebuild both from PostgreSQL.

## Phase 9 — Power Automate Desktop

The [attended reporting flow](power_automate/README.md) runs SQL analytics and quality checks, then refreshes Power BI snapshots and Excel reports. Run `.\.venv\Scripts\python.exe scripts\refresh_reports.py --year 2025` for direct execution.

## Phase 10 — Continuous integration and delivery

The [GitHub Actions workflow](.github/workflows/ci.yml) checks Python on Windows and Linux, tests PostgreSQL migrations in isolation and verifies a source ZIP. See the [CI guide](docs/ci.md) for local commands, test coverage and artifact controls.

## Phase 11 — Portfolio and demonstration

Open [EnergyFlow-DE.html](assets/EnergyFlow-DE.html) directly in a browser. This single file includes nine interactive views, CSV downloads and all nine [original dashboard images](docs/gallery.md). The first seven views use the delivery year selector. The last two retain fixed historical windows and monitoring history. If the browser blocks JavaScript, the six-year table and links to all nine images remain available. See the [five-minute demonstration](docs/demo.md).

For distribution, copy only the finished HTML file. The builder reads its source from `scripts/portfolio.html.in`. The legacy local template URL redirects to the finished page. If you have an earlier copy open, reopen the updated file to load the fix.

To update the gallery, complete the Phase 9 refresh, refresh the model in Desktop, restore all years and export the report to PDF. Check that the PDF has nine pages in the order shown in the gallery. Render them with Poppler using `pdftoppm -scale-to 1800 -png EnergyFlow.pdf assets/screenshots/powerbi`. Inspect the images for errors, review the written findings and captions against the new data, then run `.\.venv\Scripts\python.exe scripts/build_portfolio.py`. The builder combines the analytics and quality exports with monthly summaries from the Market and Supply snapshots and embeds the images. Run `.\.venv\Scripts\python.exe scripts/package_source.py` to rebuild the offline distribution.

## Phase 12 — Local release audit

Follow the [release checklist](docs/release.md) to compare Git and ZIP contents, run tests and verify the checksum. These steps do not stage files or publish anything.
