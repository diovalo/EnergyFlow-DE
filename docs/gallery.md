# Power BI dashboard gallery

These nine images come from the Power BI Desktop PDF export with all years selected. Open an image for a larger view. The captions include year-specific findings from [SQL analytics](analytics.md). In Desktop, filters apply to the current page. The monthly charts span all six years. Some category lists scroll in Desktop.

## 1. Executive overview

The six-year average day-ahead price was €104.25/MWh. Renewables supplied 50.9% of measured output over that period. Select 2025 in Desktop to compare the latest year.

[![Executive overview dashboard](../assets/screenshots/powerbi-1.png)](../assets/screenshots/powerbi-1.png)

## 2. Generation mix

Onshore wind supplied 106.77 TWh in 2025, ahead of solar at 73.78 TWh. The annual nuclear series drops to zero after 2023.

[![Generation mix dashboard](../assets/screenshots/powerbi-2.png)](../assets/screenshots/powerbi-2.png)

## 3. Demand and seasonality

Demand reached 81.32 GW at its highest hour across the six years. Compare the hourly load curve with residual load after subtracting wind and solar.

[![Demand and seasonality dashboard](../assets/screenshots/powerbi-3.png)](../assets/screenshots/powerbi-3.png)

## 4. Wholesale prices

Negative prices lasted 574 hours and 45 minutes in 2025. June alone accounted for 141 hours. The measure sums delivery minutes so quarter-hour products count correctly.

[![Wholesale prices dashboard](../assets/screenshots/powerbi-4.png)](../assets/screenshots/powerbi-4.png)

## 5. Renewable value

The all-year solar capture price was €80.28/MWh. In 2025 it was €45.96/MWh. That year, solar captured 51.45% of the market price and offshore wind captured 95.76%. The calculation weights prices by each technology’s generation.

[![Renewable value dashboard](../assets/screenshots/powerbi-5.png)](../assets/screenshots/powerbi-5.png)

## 6. Weather and energy

Across 2025 hours, wind speed and wind generation had a correlation of 0.94. Weather represents ten equally weighted locations. Seasonal patterns can influence the relationship.

[![Weather and energy dashboard](../assets/screenshots/powerbi-6.png)](../assets/screenshots/powerbi-6.png)

## 7. Cross-border trade

The six-year card shows “Incomplete data” because some intervals are missing. With complete coverage in 2025, imports exceeded exports by 21.92 TWh.

[![Cross-border trade dashboard](../assets/screenshots/powerbi-7.png)](../assets/screenshots/powerbi-7.png)

## 8. Energy crisis and nuclear exit

August 2022 had the highest monthly mean price at €465.18/MWh. The lower charts compare fixed twelve-month windows around the nuclear exit. They cannot establish its effect on prices.

[![Energy crisis and nuclear exit dashboard](../assets/screenshots/powerbi-8.png)](../assets/screenshots/powerbi-8.png)

## 9. Data quality

Monitoring run 4 recorded 31 passes, five warnings and zero failures. Repair counts, price flags and trade gaps refer to different populations. Adding them would overstate the number of affected records.

[![Data quality dashboard](../assets/screenshots/powerbi-9.png)](../assets/screenshots/powerbi-9.png)

[Source credits and changes](../DATA_SOURCES.md) · [Guided demonstration](demo.md) · [Project overview](../README.md)
