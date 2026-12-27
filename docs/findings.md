# German electricity market findings

## Solar production and the price it captured

Solar plants supplied 73.78 TWh in 2025, or 16.85% of measured German generation. The DE-LU day-ahead price averaged €89.32/MWh across time. It averaged €45.96/MWh when each interval received a weight proportional to solar production.

| Valuation of the same 2025 solar output | Calculation | Value |
|---|---|---:|
| Annual average benchmark | Annual solar MWh × time-weighted mean price | €6.59 billion |
| Production-time spot value | Sum of solar MWh × applicable price for each quarter | €3.39 billion |
| Difference | Benchmark less production-time value | €3.20 billion |

The benchmark assigns the same price to every MWh. Solar produced more electricity in lower-priced periods, so that shortcut overstates the historical spot value. The difference does **not** measure lost revenue, foregone profit or the potential return from storage. Actual receipts depend on contracts, support schemes and hedges. Assessing storage would require dispatch constraints, losses and costs.

| Technology | Output | Capture price | Share of annual average price |
|---|---:|---:|---:|
| Solar | 73.78 TWh | €45.96/MWh | 51.45% |
| Onshore wind | 106.77 TWh | €77.32/MWh | 86.56% |
| Offshore wind | 26.19 TWh | €85.53/MWh | 95.76% |

For a first estimate of generation value, match the expected output profile to a price series at the same delivery resolution. Use the annual mean as a comparison. The table uses rounded values. The SQL below uses full precision.

```sql
SELECT technology, mwh / 1e6 AS output_twh, capture_price, capture_rate_pct,
       mwh * market_price / 1e9 AS benchmark_eur_bn,
       mwh * capture_price / 1e9 AS spot_eur_bn,
       mwh * (market_price - capture_price) / 1e9 AS difference_eur_bn
FROM analytics.mix
WHERE delivery_year = 2025
  AND technology IN ('photovoltaics', 'wind_onshore', 'wind_offshore')
ORDER BY capture_price;
```

## Prices rose while negative periods grew longer

| German delivery year | Generation | Renewable share | DE-LU mean price | Time below zero |
|---|---:|---:|---:|---:|
| 2020 | 503.63 TWh | 46.32% | €30.47/MWh | 298 h |
| 2021 | 511.30 TWh | 41.93% | €96.85/MWh | 139 h |
| 2022 | 499.98 TWh | 46.66% | €235.45/MWh | 69 h |
| 2023 | 453.55 TWh | 55.47% | €95.18/MWh | 301 h |
| 2024 | 437.65 TWh | 58.54% | €78.51/MWh | 457 h |
| 2025 | 437.90 TWh | 58.86% | €89.32/MWh | 574 h 45 min |

The mean rose €10.81/MWh in 2025 while the time below zero increased by 117 hours and 45 minutes. A flexible consumer could examine June first. It accounted for 141 negative hours. Whether shifting load would save money depends on tariff exposure and operating constraints.

Count negative delivery minutes and divide by 60. Counting rows would overstate durations after day-ahead products moved to 15 minutes on 1 October 2025.

## When a blank is the correct answer

Germany recorded 76.69 TWh of imports and 54.77 TWh of exports across 11 partners in 2025. All partners reported every interval. Net imports fell from 28.33 TWh in 2024 to 21.92 TWh in 2025. For 2020–2022, missing intervals prevent a complete annual net balance. The dashboard still displays observed directional sums. Differences in domestic generation and load do not substitute for measured cross-border trade.

[SQL report definitions](analytics.md) · [Power BI gallery](gallery.md) · [Data attribution and licence](../DATA_SOURCES.md)

Electricity data © Bundesnetzagentur | SMARD.de under CC BY 4.0. EnergyFlow DE aligned delivery intervals, converted units and calculated all comparisons.
