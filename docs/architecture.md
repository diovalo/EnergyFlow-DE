# EnergyFlow DE architecture

The warehouse separates delivery time, energy volume and price duration. This lets a single query value output on both sides of the October 2025 change to quarter-hour day-ahead prices.

## From delivery intervals to market value

```mermaid
flowchart TB
    A["SMARD CSV files"] --> B["Validated Parquet by German delivery year"]
    C["Open-Meteo JSON"] --> B
    B --> D["Date and interval dimensions"]
    D --> G["Generation by technology every 15 minutes"]
    D --> P["Price products lasting 60 or 15 minutes"]
    D --> L["Load and trade every 15 minutes"]
    D --> W["Weather by city and hour"]
    P --> J["Match price to each generation quarter"]
    G --> J
    J --> S["analytics.source_hour<br/>MWh and spot value by technology"]
    G --> M["mart.hourly<br/>52,608 UTC hours"]
    P --> M
    L --> M
    W --> M
    M --> V["SQL reports and Power BI inputs"]
    S --> V
```

The [entity diagram](warehouse.md) describes the keys. The [SQL migration](../database/migrations/002_analytics.sql) expands each hourly price to four quarters for valuation. It leaves quarter-hour prices at their original duration. Aggregate spot value and output separately, then divide. A technology with zero output has no capture price.

## Attended refresh

```mermaid
sequenceDiagram
    actor Analyst
    participant PAD as Power Automate
    participant Job as Python
    participant DB as PostgreSQL
    participant Files as Local reports
    Analyst->>PAD: Run EnergyFlow DE reporting
    PAD->>Job: Start refresh for selected year
    Job->>DB: Refresh analytics and evaluate rules
    DB-->>Job: Record monitoring status
    alt Quality failure
        Job-->>PAD: Stop before replacing report files
    else Pass or warning
        Job->>DB: Acquire lock and confirm current run
        Job->>Files: Stage seven CSVs, workbook and PDF
        Job->>Job: Check schemas, totals, workbook and page count
        alt Verification succeeds
            Job->>Files: Replace report files
            Job-->>PAD: Return run ID and warning count
            Analyst->>Files: Refresh and save in Power BI Desktop
        else Verification fails
            Job-->>PAD: Stop and record the failing stage
        end
    end
```

The [refresh command](../scripts/refresh_reports.py) reads an existing warehouse. Source extraction and warehouse loading run separately. PostgreSQL retains quality history even when the report job stops. The [operations guide](../power_automate/README.md) describes rollback limits and exit codes.

## Test boundaries

The [CI workflow](ci.md) runs portable tests and a temporary PostgreSQL instance. The six-year reconciliation suite requires the local archive. Excel COM, the attended desktop flow and Power BI refresh require a Windows desktop. The Power BI snapshots and Excel workbook share SQL definitions but refresh through separate applications.
