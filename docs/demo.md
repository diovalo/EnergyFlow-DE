# Five-minute EnergyFlow DE demonstration

Start with the [live interactive portfolio](https://diovalo.github.io/EnergyFlow-DE/). The hosted and offline versions use the same self-contained snapshot.

Open the [offline explorer](../assets/EnergyFlow-DE.html) in a browser. It starts on 2025. Choose dashboards in the top navigation or the menu above the title on narrow screens. Choose **View Power BI** for the original all-year export, then close it to use the interactive tables. For the live version, open the refreshed [Power BI project](../powerbi/EnergyFlow.pbip) and the workbook created by [Excel reporting](../excel/README.md). Power BI year slicers are specific to each page.

| Time | Show | Talking point |
|---|---|---|
| 0:00–0:40 | Executive overview | “The six-year price average is €104.25/MWh. Would that price describe the electricity a solar generator actually produced?” |
| 0:40–1:40 | Renewable value, 2025 | “The market averaged €89.32/MWh in 2025. Weighting each interval by solar production gives €45.96/MWh. The same calculation gives €85.53/MWh for offshore wind.” |
| 1:40–2:25 | Wholesale prices | “Negative prices lasted 574 hours and 45 minutes. I sum negative delivery minutes because the last quarter of 2025 uses 15-minute products.” |
| 2:25–3:10 | Cross-border trade | “The all-year card shows incomplete data because some partner intervals are missing. Select 2025 in Desktop. All partners reported, so the report can show net exports of −21.92 TWh.” |
| 3:10–4:00 | Data quality | “Run 4 completed with five warnings and no failures. Repairs remain visible. A failed rule prevents the report files from being replaced.” |
| 4:00–5:00 | Excel and the architecture diagram | “Changing the gold cell updates the annual views. Python checks the workbook against PostgreSQL for every year. Power Automate starts the reporting job, then an analyst refreshes the Power BI model.” |

## Technical follow-up

- **Can the figures be reproduced?** Run the [valuation query](findings.md) and compare the unrounded figures with Excel’s Renewables sheet. Capture rate divides the technology price by the time-weighted market price.
- **How does the pipeline handle daylight saving?** Show [the interval key](warehouse.md). UTC distinguishes the repeated local hour, while Berlin dates group deliveries for reporting.
- **What happens when an output is locked?** The job stages and verifies the files first, then attempts rollback if a replacement fails. Close Excel before demonstrating a refresh.
- **What runs in CI?** Show [the workflow](../.github/workflows/ci.yml) and [hosted results](https://github.com/diovalo/EnergyFlow-DE/actions/workflows/ci.yml). Tests with synthetic inputs and a temporary PostgreSQL database run separately from local historical checks.

## Optional live refresh

Use the [attended flow](../power_automate/README.md) with the database running and generated reports closed. Allow about two minutes based on the local run. Check the newest JSON log under logs/automation for exit code zero. In Desktop, choose **Home → Refresh**, check that History shows the same run ID, save, then return to the overview. A new run changes monitoring history. The [gallery](gallery.md) records the verified run 4 snapshot.
