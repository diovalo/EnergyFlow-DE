# Excel management reports

[Excel workbook](https://github.com/diovalo/EnergyFlow-DE/releases/download/v0.1.0/EnergyFlow.xlsx) · [2025 management PDF](https://github.com/diovalo/EnergyFlow-DE/releases/download/v0.1.0/EnergyFlow-2025.pdf) · [Power BI snapshots](https://github.com/diovalo/EnergyFlow-DE/releases/download/v0.1.0/EnergyFlow-snapshots.zip)

[Open the Power BI snapshot without a database](../docs/powerbi.md#open-the-released-snapshot).

Choose 2020 through 2025 in the gold cell on Executive (B6). The workbook and PDF follow the nine Power BI topics in order. Monthly remains a tenth page for detailed comparisons.

| Page | Scope |
|---|---|
| Executive | Selected year and six-year comparison |
| Generation | Output, market share and capture prices for 12 sources |
| Demand | Monthly peak, off-peak and residual demand |
| Prices | Hourly price extremes, volatility and negative delivery time |
| Renewables | Capture rates and spot value across six sources |
| Weather | Ten-city weather sample, wind and solar production |
| Trade | Observed flows and reporting coverage for 11 partners |
| Crisis | Fixed 2021–2023 price comparison and twelve-month windows around the nuclear exit |
| Quality | Latest rules, up to five recent runs and five exceptions, independent of delivery year |
| Monthly | Selected year's generation, load and market prices |

Pivots shows all six years side by side. Keep the data tabs in their original row order because formulas use positional lookups. Checks lists the individual rules with exceptions first. History contains every completed monitoring run.

## Refresh from PostgreSQL

Use Windows desktop Excel with the project's pywin32 dependency, Phase 5 analytics views and at least one completed Phase 6 monitoring run. Close the output files and run this command from the project root.

```powershell
.\.venv\Scripts\python.exe -m energyflow.excel --year 2025
```

The default year is 2025. Each run replaces the generated workbook and the selected year's PDF under outputs. Save any custom edits separately. Excel’s Refresh All updates PivotTables from the embedded data. Run the command above to retrieve a new warehouse snapshot. No database credentials are embedded in Excel.

The generator reads the warehouse in a single read-only transaction. It reconciles generation, load, renewable share, delivery hours, negative hours and the duration-weighted mean price, then builds two PivotTables and twelve charts in a separate Excel process. It validates every year and the fixed reports before and after reopening the workbook. The PDF excludes the supporting data and PivotTables.

The bundled template.xlsx is an empty input for the generator. Its formulas require the warehouse rows supplied by Python. To rebuild the template after a layout change, run `node excel/template.mjs` from the project root with @oai/artifact-tool available to Node. Routine refreshes use only Python and Excel.

## Definitions

Weather data by [Open-Meteo](https://open-meteo.com/) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Contains modified Copernicus Climate Change Service information (ERA5 reanalysis, ECMWF). The ten locations are regional samples. See [source notes](../DATA_SOURCES.md).

Prices cover the DE-LU day-ahead market. Generation and load cover Germany. The first six technologies in Renewables make up the renewable subtotal. Capture rate divides the technology's generation-weighted price by the market mean. A technology with no output has no capture price. Negative delivery minutes divided by 60 preserve fractional hours after the market moved to quarter-hour products.

EnergyFlow DE aggregates and converts [Bundesnetzagentur | SMARD.de](https://www.smard.de/en/datennutzung) data under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See [SQL analytics](../docs/analytics.md) for calculation details.
