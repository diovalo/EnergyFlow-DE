# Five-minute EnergyFlow DE demonstration

Start with the [live interactive portfolio](https://diovalo.github.io/EnergyFlow-DE/). The hosted and offline versions use the same self-contained snapshot.

Open the [offline explorer](../assets/EnergyFlow-DE.html) in a browser. It starts on 2025. Choose dashboards in the top navigation or the menu above the title on narrow screens. Choose **View Power BI** for the original all-year export, then close it to use the interactive tables. For the live version, open the refreshed [Power BI project](../powerbi/EnergyFlow.pbip) and the workbook created by [Excel reporting](../excel/README.md). Power BI year slicers are specific to each page.

## Explore the dashboards

| View | What to check |
| --- | --- |
| Executive overview | Compare the six-year average of €104.25/MWh with the average for a single delivery year. |
| Renewable value | Select 2025. Compare the market average of €89.32/MWh with the generation-weighted prices for solar (€45.96/MWh) and offshore wind (€85.53/MWh). |
| Wholesale prices | Check the 2025 negative-price duration of 574 hours and 45 minutes. The final quarter includes 15-minute products. |
| Cross-border trade | Compare the incomplete all-year total with 2025 in Power BI Desktop. Complete partner coverage in 2025 allows the report to show net exports of −21.92 TWh. |
| Data quality | Inspect the five warnings and zero failures in the run 4 snapshot. Follow the repair records back to the affected intervals. |
| Excel | Change the delivery year in the gold cell. Compare the Renewables sheet with the [valuation query](findings.md) using unrounded values. |

## Verify the outputs

Review the [warehouse interval key](warehouse.md) and [pipeline checks](../.github/workflows/ci.yml). The [hosted tests](https://github.com/diovalo/EnergyFlow-DE/actions/workflows/ci.yml) use synthetic inputs and a temporary PostgreSQL database. Historical comparisons run locally.

## Optional live refresh

Use the [attended flow](../power_automate/README.md) with the database running and generated reports closed. Allow about two minutes based on the local run. Check the newest JSON log under logs/automation for exit code zero. In Desktop, choose **Home → Refresh**, check that History shows the same run ID, save, then return to the overview. A new run changes monitoring history. The [gallery](gallery.md) records the verified run 4 snapshot.
