# PostgreSQL warehouse

The warehouse uses PostgreSQL 17 in the EnergyFlow Compose project. Timestamps identify interval starts. German delivery dates use Europe/Berlin, so a January partition begins at 23:00 UTC on 31 December. Keep the UTC key when displaying the repeated October hour.

## Entity relationships

```mermaid
erDiagram
    DIM_DATE ||--|{ DIM_INTERVAL : contains
    DIM_INTERVAL ||--|{ FACT_GENERATION : records
    DIM_TECHNOLOGY ||--o{ FACT_GENERATION : classifies
    DIM_INTERVAL ||--|| FACT_LOAD : measures
    DIM_INTERVAL ||--o| FACT_PRICE : starts
    DIM_INTERVAL ||--|{ FACT_TRADE : records
    DIM_PARTNER ||--o{ FACT_TRADE : trades
    DIM_INTERVAL ||--o{ FACT_WEATHER : samples
    DIM_LOCATION ||--o{ FACT_WEATHER : locates
    DIM_INTERVAL ||--o| MARKET_HOURLY : starts
    RUNS ||--o{ LOADS : audits

    DIM_DATE {
        date delivery_date PK
        int delivery_year
        int month_no
        int iso_week
        int weekday_no
    }
    DIM_INTERVAL {
        timestamptz start_utc PK
        date delivery_date FK
        int delivery_hour
        int minute_no
        int utc_offset_hours
    }
    DIM_TECHNOLOGY {
        text technology PK
        boolean renewable
    }
    DIM_LOCATION {
        text city PK
        float latitude
        float longitude
    }
    DIM_PARTNER {
        text partner PK
        text country
    }
    FACT_GENERATION {
        timestamptz start_utc PK,FK
        text technology PK,FK
        numeric generation_mwh
        boolean zero_filled
    }
    FACT_LOAD {
        timestamptz start_utc PK,FK
        numeric grid_load_mwh
        numeric residual_load_mwh
        boolean residual_derived
    }
    FACT_PRICE {
        timestamptz start_utc PK,FK
        numeric price_eur_mwh
        int minutes
    }
    FACT_TRADE {
        timestamptz start_utc PK,FK
        text partner PK,FK
        numeric export_mwh
        numeric import_mwh
        numeric net_export_mwh
    }
    FACT_WEATHER {
        timestamptz start_utc PK,FK
        text city PK,FK
        float temperature_2m_c
        float wind_100m_m_s
        float solar_w_m2
    }
    MARKET_HOURLY {
        timestamptz start_utc PK,FK
        float generation_mwh
        float renewable_mwh
        float grid_load_mwh
        float price_eur_mwh
        int partners_reporting
    }
    RUNS {
        bigint id PK
        text status
    }
    LOADS {
        bigint run_id PK,FK
        int delivery_year PK
        text digest
        text action
    }
```

The diagram shows selected measures. The [migration](../database/migrations/001_star.sql) contains all columns and constraints. The five dimensions and five facts live in dw. The reporting table and two views live in mart. Run logs and applied migrations live in audit.

## Query grains

| Object | Grain | Interpretation |
|---|---|---|
| dw.fact_generation | Quarter hour and technology | MWh, including flags for inferred nuclear zeroes |
| dw.fact_load | Quarter hour | Grid and residual energy in MWh |
| dw.fact_price | DE-LU delivery product | EUR/MWh, duration in minutes |
| dw.fact_trade | Quarter hour and partner | Positive directional MWh and generated net export |
| dw.fact_weather | Hour and city | Ten ERA5 grid samples |
| mart.trade_hourly | Hour and partner | Derived from quarter hours to avoid storing another copy |
| mart.hourly | Hour | Integrated reporting view with delivery calendar |

Aggregate facts to a common grain before joining them. A direct join between generation and trade multiplies each quarter by twelve technologies and eleven partners. Use mart.hourly for cross-domain totals. Divide summed renewable MWh by summed generation MWh for a multi-hour share. Use reported_net_export_mwh only with coverage disclosure. Observed totals include available partners. For negative price hours, sum negative_price_minutes and divide by 60.

## Rebuild and recovery

1. Complete Phase 3 and keep the six annual file groups stable during loading.
2. Run `docker compose up -d --wait` and `.\.venv\Scripts\python.exe -m energyflow.warehouse` from the repository root.
3. Review [the verification queries](../database/inspect.sql) and run `.\.venv\Scripts\python.exe -m pytest -q`.

The loader acquires a session advisory lock. Numbered SQL migrations run in order with stored SHA-256 digests. Add a new file to evolve the schema. Each year has its own transaction and input digest. A changed year replaces only that delivery year's facts and hourly table via PostgreSQL COPY and a temporary generation staging table. An unchanged year still runs checks. Failed years roll back while completed years stay committed. Rerun after correcting the source. Use `--year 2024` to check one year or add `--force` to rebuild it even with unchanged inputs. A forced rebuild replaces any hand edits to that year's fact and reporting rows. Use this after changing loader logic. The migration and digest history require the same project volume.

Each run verifies row counts and annual totals against Parquet. [Hourly SQL checks](../database/reconcile.sql) independently recompute energy, duration-weighted prices, negative minutes, trade coverage and sample means. A mismatch fails the year. The audit row count includes the stored reporting table, excludes views and dimensions, and records verified rows even on a skipped year.

## Desktop clients

Use PostgreSQL at 127.0.0.1, the port in .env (default 5432), database energyflow and user energyflow_app. DBeaver can use the PostgreSQL JDBC driver. Keep the password in the local .env and out of shared settings and SQL files. The local JDBC smoke test uses Java 21 and a verified driver in the ignored data/interim folder. It does not create a saved DBeaver connection.

```powershell
java -cp data/interim/postgresql-42.7.8.jar scripts/CheckJdbc.java
```

The optional driver is available from [PostgreSQL JDBC](https://jdbc.postgresql.org/download/postgresql-42.7.8.jar). Its SHA-256 is `2a32a9dcbc42d67a50ad3a0de5efd102c8d2be46720045f2cbd6689f160ab7c7`.
