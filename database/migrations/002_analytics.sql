CREATE SCHEMA analytics;

-- Expand each product to its delivery quarters before valuing generation.
CREATE MATERIALIZED VIEW analytics.source_hour AS
WITH quarters AS (
    SELECT start_utc + n * interval '15 minutes' AS ts, price_eur_mwh
    FROM dw.fact_price CROSS JOIN LATERAL generate_series(0,minutes/15-1) n
)
SELECT date_trunc('hour',g.start_utc,'UTC') AS start_utc,g.technology,
       sum(g.generation_mwh) AS mwh,
       sum(g.generation_mwh*q.price_eur_mwh) AS spot_value_eur,
       count(q.ts) AS priced_quarters
FROM dw.fact_generation g LEFT JOIN quarters q ON q.ts=g.start_utc
GROUP BY 1,2 WITH NO DATA;
CREATE UNIQUE INDEX source_hour_pk ON analytics.source_hour(start_utc,technology);
CREATE INDEX source_hour_tech ON analytics.source_hour(technology,start_utc);

CREATE VIEW analytics.hours AS
SELECT h.*, d.delivery_year, d.month_no, d.weekday_no,
       date_trunc('month',h.delivery_date::timestamp)::date AS month_start,
       CASE WHEN d.weekday_no<=5 AND h.delivery_hour BETWEEN 8 AND 19
            THEN 'peak' ELSE 'off_peak' END AS band
FROM mart.hourly h JOIN dw.dim_date d USING(delivery_date);

CREATE VIEW analytics.annual AS
WITH k AS (
 SELECT delivery_year, count(*) AS hours,
    sum(generation_mwh)/1e6 AS generation_twh,sum(grid_load_mwh)/1e6 AS grid_load_twh,
    100*sum(renewable_mwh)/sum(generation_mwh) AS renewable_pct,
    avg(price_eur_mwh) AS mean_eur_mwh,stddev_pop(price_eur_mwh) AS volatility_eur_mwh,
    percentile_cont(0.95) WITHIN GROUP (ORDER BY price_eur_mwh) AS p95_eur_mwh,
    sum(negative_price_minutes)/60.0 AS negative_hours,
    count(*) FILTER(WHERE partners_reporting<11) AS incomplete_trade_hours,
    CASE WHEN bool_and(partners_reporting=11) THEN sum(reported_net_export_mwh)/1e6 END AS net_export_twh
 FROM analytics.hours GROUP BY 1
)
SELECT k.*,mean_eur_mwh-lag(mean_eur_mwh) OVER w AS price_yoy_eur_mwh,
 renewable_pct-lag(renewable_pct) OVER w AS renewable_yoy_pp,
 100*(grid_load_twh/nullif(lag(grid_load_twh) OVER w,0)-1) AS load_yoy_pct
FROM k WINDOW w AS (ORDER BY delivery_year);

CREATE VIEW analytics.monthly AS
WITH k AS (
 SELECT month_start, count(*) AS hours, avg(price_eur_mwh) AS mean_eur_mwh,
 min(price_eur_mwh) AS min_hourly_price, max(price_eur_mwh) AS max_hourly_price,
 stddev_pop(price_eur_mwh) AS volatility_eur_mwh,
 percentile_cont(0.5) WITHIN GROUP (ORDER BY price_eur_mwh) AS median_eur_mwh,
 sum(negative_price_minutes)/60.0 AS negative_hours,
 sum(grid_load_mwh)/1000 AS load_gwh, sum(generation_mwh)/1000 AS generation_gwh,
 100*sum(renewable_mwh)/sum(generation_mwh) AS renewable_pct
 FROM analytics.hours GROUP BY 1
)
SELECT k.*,mean_eur_mwh-lag(mean_eur_mwh) OVER w AS price_mom_eur_mwh,
 mean_eur_mwh-lag(mean_eur_mwh,12) OVER w AS price_yoy_eur_mwh,
 dense_rank() OVER (ORDER BY mean_eur_mwh DESC) AS price_rank
FROM k WINDOW w AS (ORDER BY month_start);

CREATE VIEW analytics.daily AS
WITH d AS (
 SELECT delivery_date, avg(price_eur_mwh) AS price, sum(grid_load_mwh)/1000 AS load_gwh,
        sum(negative_price_minutes)/60.0 AS negative_hours
 FROM mart.hourly GROUP BY 1
), r AS (
 SELECT d.*,lead(price) OVER (ORDER BY delivery_date)-price AS next_day_change,
 avg(price) OVER (ORDER BY delivery_date ROWS BETWEEN 6 PRECEDING AND CURRENT ROW) AS trailing_price_7d,
 count(*) OVER w AS history_days,avg(price) OVER w AS prior_price_30d,stddev_pop(price) OVER w AS prior_sd
 FROM d WINDOW w AS (ORDER BY delivery_date ROWS BETWEEN 30 PRECEDING AND 1 PRECEDING)
)
SELECT r.*,CASE WHEN history_days=30 THEN (price-prior_price_30d)/nullif(prior_sd,0) END AS price_z
FROM r;

CREATE VIEW analytics.negative_events AS
WITH spans AS (
 SELECT start_utc AS ts,start_utc+minutes*interval '1 minute' AS finish,minutes,price_eur_mwh
 FROM dw.fact_price WHERE price_eur_mwh<0
), edges AS (
 SELECT *,lag(finish) OVER (ORDER BY ts) IS DISTINCT FROM ts AS first_slot FROM spans
), grouped AS (
 SELECT *,sum(first_slot::int) OVER (ORDER BY ts) AS event_id FROM edges
)
SELECT min(ts) AS start_utc,max(finish) AS end_utc,sum(minutes)/60.0 AS hours,
 min(price_eur_mwh) AS minimum_price,sum(minutes*price_eur_mwh)/sum(minutes) AS mean_price
FROM grouped GROUP BY event_id;

CREATE VIEW analytics.demand AS
SELECT delivery_year,month_no,band,count(*) AS hours,
 avg(grid_load_mwh) AS mean_load_mw,max(grid_load_mwh) AS max_hourly_mw,
 avg(price_eur_mwh) AS mean_price,avg(residual_load_mwh) AS mean_residual_mw
FROM analytics.hours GROUP BY 1,2,3;

CREATE VIEW analytics.mix AS
WITH k AS (
 SELECT h.delivery_year,s.technology,sum(s.mwh) AS mwh,
 sum(s.spot_value_eur)/nullif(sum(s.mwh),0) AS capture_price,
 avg(h.price_eur_mwh) AS market_price
 FROM analytics.source_hour s JOIN analytics.hours h USING(start_utc) GROUP BY 1,2
)
SELECT k.*,100*mwh/sum(mwh) OVER (PARTITION BY delivery_year) AS share_pct,
 100*capture_price/nullif(market_price,0) AS capture_rate_pct,
 capture_price-market_price AS capture_spread_eur_mwh,
 dense_rank() OVER (PARTITION BY delivery_year ORDER BY mwh DESC) AS generation_rank
FROM k;

CREATE VIEW analytics.weather AS
WITH g AS (
 SELECT start_utc,sum(mwh) FILTER(WHERE technology LIKE 'wind_%') AS wind,
 sum(mwh) FILTER(WHERE technology='photovoltaics') AS solar
 FROM analytics.source_hour GROUP BY 1
)
SELECT delivery_year,count(*) AS hours,
 corr(sample_mean_temperature_2m_c,grid_load_mwh) AS temperature_load_r,
 corr(sample_mean_wind_100m_m_s,wind) AS wind_generation_r,
 corr(sample_mean_solar_w_m2,solar) AS solar_generation_r,
 corr(sample_mean_wind_100m_m_s,price_eur_mwh) AS wind_price_r,
 corr(sample_mean_solar_w_m2,price_eur_mwh) AS solar_price_r
FROM analytics.hours JOIN g USING(start_utc) GROUP BY 1;

CREATE VIEW analytics.exchange AS
SELECT d.delivery_year,t.partner,p.country,count(*) AS quarters,
 count(t.net_export_mwh) AS observed_quarters,
 sum(t.export_mwh)/1000 AS observed_exports_gwh,sum(t.import_mwh)/1000 AS observed_imports_gwh,
 CASE WHEN count(t.net_export_mwh)=count(*) THEN sum(t.net_export_mwh)/1000 END AS net_export_gwh
FROM dw.fact_trade t JOIN dw.dim_partner p USING(partner)
JOIN dw.dim_interval i USING(start_utc) JOIN dw.dim_date d USING(delivery_date)
GROUP BY 1,2,3;
