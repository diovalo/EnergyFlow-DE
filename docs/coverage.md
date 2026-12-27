# Extraction coverage, 2020–2025

All validated partitions have unique, consecutive delivery intervals within their own series. Missing cells count unavailable measurements across columns, so one interval can contribute several missing cells.

| Dataset | Files | Rows | Missing cells |
|---|---:|---:|---:|
| generation | 6 | 210,432 | 67,342 |
| trade | 6 | 210,432 | 137,776 |
| load | 6 | 210,432 | 3 |
| price | 6 | 59,235 | 0 |
| weather | 60 | 526,080 | 0 |

Price rows follow the delivery product duration. Weather rows count each location separately. See [data conventions](../DATA_SOURCES.md).

## Missing source measurements

| File | Series | Missing cells |
|---|---|---:|
| trade-2020.csv | Net export | 30,240 |
| trade-2020.csv | Norway (export) | 23,516 |
| trade-2020.csv | Norway (import) | 23,516 |
| trade-2020.csv | Belgium (export) | 30,240 |
| trade-2020.csv | Belgium (import) | 30,240 |
| trade-2021.csv | Net export | 4 |
| trade-2021.csv | Sweden (export) | 4 |
| trade-2021.csv | Sweden (import) | 4 |
| load-2021.csv | Residual load | 3 |
| trade-2022.csv | Net export | 4 |
| trade-2022.csv | Sweden (export) | 4 |
| trade-2022.csv | Sweden (import) | 4 |
| generation-2024.csv | Nuclear | 32,302 |
| generation-2025.csv | Nuclear | 35,040 |
