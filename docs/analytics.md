# German electricity market analysis, 2020–2025

## Findings

In 2025, solar supplied 16.85% of measured generation. Its output-weighted day-ahead price was €45.96/MWh, or 51.45% of the €89.32/MWh time-weighted average. Onshore wind captured 86.56% and offshore wind 95.76%. This measures exposure to low-price production hours. It cannot isolate how much generation itself depressed prices or establish producers' realized revenue.

August 2022 had the highest monthly mean in the six-year sample at €465.18/MWh, compared with €82.70 in August 2021 and €94.32 in August 2023. The longest of 354 negative-price spells ran for 36 hours from 00:00 UTC on 24 December 2023 to noon UTC on 25 December.

Across the twelve months before and after the [final German nuclear shutdown](https://www.smard.de/en/closure-of-the-last-nuclear-power-plants-210572), nuclear generation fell from 29.55 TWh to zero. The renewable share rose from 47.09% to 58.46%. The windows have 8,760 and 8,784 hours respectively. One hour of reported trade is missing before closure. Many factors changed across these windows, so the comparison does not estimate a causal effect.

## Reproduce

After Phase 4, run `.\.venv\Scripts\python.exe -m energyflow.analytics` from the repository root. This applies numbered migrations, refreshes the 631,296-row technology-hour materialized view, executes the [SQL pack](../analytics/sql/reports.sql) and exports CSV files and JSON plans to data/processed/reports. The warehouse loader also refreshes source_hour within each changed year's transaction. A refresh takes an exclusive lock on the materialized view. Rerun the report command after updates to regenerate local exports.

## Report guide

Each name is a PostgreSQL view in analytics and a matching CSV filename.

| View | Grain and use |
|---|---|
| annual | Delivery year. Generation-weighted renewable share, hourly price population standard deviation and p95, prior-year changes. Net exports are null for incomplete years. |
| monthly | Calendar month. Price level, cross-month rank and changes in EUR/MWh. |
| daily | Local day. Seven-day trailing mean uses available history. Next-day change uses future data and must be excluded from forecasts. |
| anomalies | Daily price at least three population standard deviations from the preceding 30 complete daily means. This is a screening rule. |
| negative_events | Contiguous native products below zero. End timestamps are exclusive. Events can cross calendar boundaries. Use annual for duration within years. |
| demand | Year, month and load band. Peak means Monday through Friday from 08:00 to 20:00 Berlin time, including weekday holidays. Hourly MWh divided by one hour gives mean MW. |
| mix | Year and technology. Each quarter's MWh times its applicable price gives spot value. Divide total value by total MWh for capture price, then divide by the annual time-weighted price for capture rate. Zero output has no capture price. |
| weather | Annual Pearson correlations across hourly pairs. Ten equally weighted cities proxy regional conditions. Seasonality and time of day are uncontrolled. |
| exchange | Year and partner. Observed directional volumes include available quarters only. Net export requires full coverage. |
| crisis | Matched calendar months in 2021, 2022 and 2023. |
| phaseout | Twelve calendar months on each side of 16 April 2023. |

## Performance

The [fact query](../analytics/sql/facts.sql) and [materialized query](../analytics/sql/cached.sql) produced identical 2025 generation sums for all 12 technologies. In the local reporting run associated with quality run 4, five alternating EXPLAIN ANALYZE runs after a warm-up gave median execution times of 92.91 ms and 47.86 ms. These timings exclude refresh time and apply to this query only. Each new run replaces benchmark.json and the plans with the latest measurements.

Data attribution and transformations are documented in [Data sources](../DATA_SOURCES.md). Electricity data © Bundesnetzagentur | SMARD.de. Weather by Open-Meteo using ECMWF ERA5. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
