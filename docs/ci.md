# Continuous integration and source delivery

The [workflow](../.github/workflows/ci.yml) starts on pushes, pull requests and manual dispatch. The Windows and Ubuntu jobs use Python 3.13 and the editable development install. They check dependencies, lint, formatting and portable tests. After both succeed, Ubuntu starts an isolated PostgreSQL 17 project, verifies schema and query behavior, then builds and tests the source archive.

## Reproduce the checks

From the repository root with the development environment ready, run these commands in PowerShell.

~~~powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m ruff check src scripts tests
.\.venv\Scripts\python.exe -m ruff format --check src scripts tests
.\.venv\Scripts\python.exe -m pytest -q -m "not postgres and not historical"
.\.venv\Scripts\python.exe scripts/ci_postgres.py
.\.venv\Scripts\python.exe scripts/package_source.py
~~~

| Suite | Coverage | Inputs |
|---|---|---|
| Portable | DST, prices, weather alignment, cache handling, workbook structure, Power BI bindings, reporting error handling and archive contents | Source files and synthetic examples. The Windows lock test runs on Windows only. |
| postgres | Application role, migration inventory, seed counts, missing trade values, net balances and rejection of an invalid price batch | Docker Compose with a fresh PostgreSQL 17 database |
| historical | Six-year totals, constraints, hourly prices, expected reporting gaps and Power BI snapshots | Populated local warehouse, analytics exports and snapshots |

The database job uses a unique Compose project name, generated credentials and a Docker-assigned loopback port. It runs migrations twice to check repeatability. Cleanup targets only that project's containers and volumes. If the job is interrupted, check Docker for the project name printed at startup before removing any stale resources.

For the full local suite, complete the warehouse, quality and reporting phases and run `.\.venv\Scripts\python.exe -m pytest -q`. Check the skip count when verifying local coverage. Hosted jobs do not fetch historical datasets, automate Office or run desktop flows.

## Source archive

The archive includes the offline case study, aggregate price comparisons and nine Power BI page images. It excludes the generated Excel workbook, management PDF, private desktop state and raw observations.

The [package script](../scripts/package_source.py) selects project source, SQL, report definitions, the Excel template, documentation and tests. It reruns portable tests from an extracted copy before replacing `dist/EnergyFlow-source.zip`. Rebuild local reports after extraction. Database volumes, local settings, logs and credentials are excluded. The default Power BI and desktop flow paths assume D:\EnergyFlow-DE.

The workflow has read-only repository permissions. For optional delivery in GitHub Actions, manually dispatch with **keep_bundle** checked. Only that run retains the ZIP and SHA-256 checksum as an artifact for seven days. Ordinary runs discard it. No deployment, release, email or Power BI publication is configured.
