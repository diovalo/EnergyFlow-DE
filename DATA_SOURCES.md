# Data sources and interval conventions

## German electricity

[Bundesnetzagentur | SMARD.de](https://www.smard.de/en/downloadcenter/download-market-data/) · [Data use](https://www.smard.de/en/datennutzung) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

The downloader uses the portal's CSV export service and its public module configuration. These website interfaces can change. Region DE supplies actual generation by technology, grid and residual load, commercial exchange with signed imports and exports, and DE-LU day-ahead prices. Electricity is measured in MWh per interval and prices in EUR/MWh. Commercial exchange is distinct from physical power flow.

SMARD labels intervals in Europe/Berlin local time. Each local delivery year is matched in order against a continuous UTC grid. The export's end labels add 15 wall-clock minutes even across clock transitions. Never deduplicate local clock labels. The Parquet index start_utc and minutes define the actual interval.

Before the [October 2025 price change](https://www.smard.de/en/15-minute-wholesale-prices-available-218078), the export repeats hourly prices four times. Validation requires matching values before collapsing each group. From 1 October 2025 local time all quarter-hourly prices are preserved, including consecutive equal or negative observations. Do not sum prices.

## Historical weather

[Weather data by Open-Meteo](https://open-meteo.com/) · [Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

Contains modified Copernicus Climate Change Service information (ERA5 reanalysis, ECMWF) for 2019–2025. Requests include a UTC date buffer and are trimmed to German delivery years. Ten city grid points are regional samples, not national averages. The free endpoint is intended for noncommercial use.

Temperatures use °C, winds m/s, radiation W/m², humidity and cloud cover percent, precipitation mm and surface pressure hPa. Weather timestamps are the original UTC observation labels. Radiation and precipitation describe the preceding hour. Account for that offset before joining to electricity interval starts.

## Changes and reuse

Original CSV and JSON files stay local. Derived Parquet files use numeric fields, UTC timestamps, explicit durations and nulls for unavailable measurements. Keep attribution and licence links with redistributed data and identify further changes. OPSD is reserved for optional validation of the overlapping 2020 period.
