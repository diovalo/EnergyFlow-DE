# EnergyFlow DE 0.1.0 release

[Excel workbook](https://github.com/diovalo/EnergyFlow-DE/releases/download/v0.1.0/EnergyFlow.xlsx) · [2025 management PDF](https://github.com/diovalo/EnergyFlow-DE/releases/download/v0.1.0/EnergyFlow-2025.pdf) · [Power BI snapshots](https://github.com/diovalo/EnergyFlow-DE/releases/download/v0.1.0/EnergyFlow-snapshots.zip)

The [source archive](https://github.com/diovalo/EnergyFlow-DE/releases/download/v0.1.0/EnergyFlow-source.zip) and [SHA-256 checksums](https://github.com/diovalo/EnergyFlow-DE/releases/download/v0.1.0/SHA256SUMS.txt) accompany these downloads. The workbook omits printer settings and PivotTable refresh identities. The seven CSVs are a frozen export for [Power BI Desktop](powerbi.md#open-the-released-snapshot). The downloads use the [project data attribution](../DATA_SOURCES.md).

This source package covers German electricity delivery years 2020–2025. Extract the ZIP, open the [offline explorer](../assets/EnergyFlow-DE.html) in a browser and follow the [five-minute demo](demo.md). See the [setup guide](../SETUP.md) to reproduce the pipeline.

| Included | Outside the source archive |
|---|---|
| Source code, SQL migrations and Docker Compose configuration | PostgreSQL data volume and local credentials |
| Excel template and reporting automation | Generated workbook and management PDF |
| Power BI project and nine page images | Desktop model cache and seven CSV import files |
| Offline explorer with aggregated observations | Downloaded inputs, Parquet partitions and run logs |

## Verify a candidate

Run from the root with the development environment ready. The full historical suite needs a populated local warehouse. The [CI guide](ci.md) covers the subsets available on a clean checkout.

~~~powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m ruff check src scripts tests
.\.venv\Scripts\python.exe -m ruff format --check src scripts tests
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts/ci_postgres.py
.\.venv\Scripts\python.exe scripts/package_source.py
~~~

Stop on an error. In a Git working tree the [packager](../scripts/package_source.py) compares the selected files against tracked and non-ignored untracked paths, excluding directory placeholders. Review discrepancies with `git status --short --untracked-files=all`. Update the selection rules only for intentional source additions.

The [audit](../scripts/release_audit.py) checks for duplicate names, unexpected locations, unsafe paths, changed source bytes, personal directory paths and common credential patterns. It reads XML inside the Excel template. Automated checks cannot identify all secrets or inspect pixels. Review screenshot contents, embedded data and author metadata before sharing. Packaging uses working files. Review any staged differences separately.

The packager runs portable tests from the extracted ZIP before replacing the output. Fixed entry timestamps, permissions and ordering enable repeatable builds from identical input bytes on the same toolchain. The neighboring checksum file detects accidental changes.

~~~powershell
$expected = (Get-Content dist/EnergyFlow-source.zip.sha256 -Raw).Split(' ')[0]
$actual = (Get-FileHash dist/EnergyFlow-source.zip -Algorithm SHA256).Hash
if ($actual -ne $expected) { throw 'Source archive checksum mismatch' }
~~~

## Public portfolio and future updates

- The original code uses the [MIT License](../LICENSE). Keep the [data attribution terms](../DATA_SOURCES.md) with the underlying observations and derived reports.
- Review the [Power BI path configuration](powerbi.md) and [attended flow](../power_automate/README.md). Their default working directory is D:\EnergyFlow-DE. The explorer works independently of these desktop applications.
- Review the [hosted checks](https://github.com/diovalo/EnergyFlow-DE/actions/workflows/ci.yml) for the intended commit. The [first hosted run](https://github.com/diovalo/EnergyFlow-DE/actions/runs/52168854465) passed on Windows and Ubuntu, including the PostgreSQL and packaging job.
- The [public explorer](https://diovalo.github.io/EnergyFlow-DE/) serves only the self-contained HTML from the root of the gh-pages branch. Changes to main do not automatically update the website. For each authorized site update, publish the verified assets/EnergyFlow-DE.html as index.html with an empty .nojekyll, then compare the deployed response with the source file.
- Preserve the five monitoring warnings in the presentation of run 4. They concern missing trade intervals, incomplete trade hours, nuclear and residual-load repairs, and unusual prices. No quality rule failed. Check the newest run before packaging a later snapshot.

A concise GitHub description is “German electricity market analysis for 2020–2025 using Python, PostgreSQL, Power BI, Excel and Power Automate.” Suggested topics include `energy-markets`, `power-bi`, `postgresql`, `python`, `data-quality` and `business-intelligence`.
