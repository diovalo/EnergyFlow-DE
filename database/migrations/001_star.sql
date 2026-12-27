CREATE SCHEMA dw;
CREATE SCHEMA mart;
CREATE TABLE audit.runs (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 started_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 finished_at timestamptz, status text NOT NULL CHECK(status IN ('running','success','failed')),
 error_type text
);
CREATE TABLE audit.loads (
 run_id bigint REFERENCES audit.runs, delivery_year int,
 digest text NOT NULL, action text NOT NULL CHECK(action IN ('loaded','skipped')),
 fact_rows bigint NOT NULL, checked_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(run_id,delivery_year)
);
CREATE TABLE dw.dim_date (
 delivery_date date PRIMARY KEY, delivery_year smallint NOT NULL,
 month_no smallint NOT NULL, iso_week smallint NOT NULL, weekday_no smallint NOT NULL
);
CREATE TABLE dw.dim_interval (
 start_utc timestamptz PRIMARY KEY,
 delivery_date date NOT NULL REFERENCES dw.dim_date,
 delivery_hour smallint NOT NULL, minute_no smallint NOT NULL,
 utc_offset_hours smallint NOT NULL,
 UNIQUE(delivery_date,delivery_hour,minute_no,utc_offset_hours)
);
CREATE TABLE dw.dim_technology (technology text PRIMARY KEY, renewable boolean NOT NULL);
CREATE TABLE dw.dim_partner (partner text PRIMARY KEY, country text UNIQUE NOT NULL);
CREATE TABLE dw.dim_location (city text PRIMARY KEY, latitude float8 NOT NULL, longitude float8 NOT NULL);
CREATE TABLE dw.fact_generation (
 start_utc timestamptz REFERENCES dw.dim_interval,
 technology text REFERENCES dw.dim_technology,
 generation_mwh numeric(14,3) NOT NULL CHECK(generation_mwh>=0),
 zero_filled boolean NOT NULL,
 PRIMARY KEY(start_utc,technology)
);
CREATE TABLE dw.fact_load (
 start_utc timestamptz PRIMARY KEY REFERENCES dw.dim_interval,
 grid_load_mwh numeric(14,3) NOT NULL CHECK(grid_load_mwh>0),
 residual_load_mwh numeric(14,3) NOT NULL, residual_derived boolean NOT NULL
);
CREATE TABLE dw.fact_price (
 start_utc timestamptz PRIMARY KEY REFERENCES dw.dim_interval,
 price_eur_mwh numeric(12,4) NOT NULL, minutes smallint NOT NULL CHECK(minutes IN (15,60))
);
CREATE TABLE dw.fact_trade (
 start_utc timestamptz REFERENCES dw.dim_interval, partner text REFERENCES dw.dim_partner,
 export_mwh numeric(14,3) CHECK(export_mwh>=0), import_mwh numeric(14,3) CHECK(import_mwh>=0),
 net_export_mwh numeric(14,3) GENERATED ALWAYS AS (export_mwh-import_mwh) STORED,
 CHECK((export_mwh IS NULL)=(import_mwh IS NULL)), PRIMARY KEY(start_utc,partner)
);
CREATE TABLE dw.fact_weather (
 start_utc timestamptz REFERENCES dw.dim_interval, city text REFERENCES dw.dim_location,
 temperature_2m_c float8 NOT NULL,wind_10m_m_s float8 NOT NULL,wind_100m_m_s float8 NOT NULL,
 solar_w_m2 float8 NOT NULL,cloud_pct float8 NOT NULL,precipitation_mm float8 NOT NULL,
 humidity_pct float8 NOT NULL,pressure_hpa float8 NOT NULL, PRIMARY KEY(start_utc,city)
);
CREATE TABLE mart.market_hourly (
 start_utc timestamptz PRIMARY KEY REFERENCES dw.dim_interval,
 generation_mwh float8 NOT NULL, renewable_mwh float8 NOT NULL,
 renewable_share_pct float8 NOT NULL CHECK(renewable_share_pct BETWEEN 0 AND 100),
 grid_load_mwh float8 NOT NULL,residual_load_mwh float8 NOT NULL,
 price_eur_mwh float8 NOT NULL,negative_price_minutes smallint NOT NULL,
 observed_export_mwh float8 NOT NULL,observed_import_mwh float8 NOT NULL,
 partners_reporting smallint NOT NULL,reported_net_export_mwh float8,
 sample_mean_temperature_2m_c float8 NOT NULL,sample_mean_wind_100m_m_s float8 NOT NULL,
 sample_mean_solar_w_m2 float8 NOT NULL,
 CHECK((partners_reporting=11)=(reported_net_export_mwh IS NOT NULL))
);
CREATE VIEW mart.hourly AS
 SELECT i.delivery_date,i.delivery_hour,i.utc_offset_hours,h.*
 FROM mart.market_hourly h JOIN dw.dim_interval i USING(start_utc);
CREATE VIEW mart.trade_hourly AS
 SELECT date_trunc('hour',start_utc,'UTC') AS start_utc,partner,
 sum(export_mwh) AS export_mwh,sum(import_mwh) AS import_mwh,sum(net_export_mwh) AS net_export_mwh
 FROM dw.fact_trade GROUP BY 1,2;
CREATE INDEX generation_by_source ON dw.fact_generation(technology,start_utc);
CREATE INDEX trade_by_partner ON dw.fact_trade(partner,start_utc);
CREATE INDEX weather_by_city ON dw.fact_weather(city,start_utc);
