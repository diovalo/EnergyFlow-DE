-- Read-only SQL for DBeaver or psql.
SELECT r.id, r.status, r.started_at, r.finished_at, l.delivery_year, l.action, l.fact_rows
FROM audit.runs r LEFT JOIN audit.loads l ON r.id=l.run_id
ORDER BY r.id DESC, l.delivery_year;

SELECT extract(year FROM delivery_date) AS delivery_year,
       count(*) AS hours, sum(generation_mwh)/1e6 AS generation_twh,
       sum(grid_load_mwh)/1e6 AS load_twh,
       100*sum(renewable_mwh)/sum(generation_mwh) AS renewable_pct,
       avg(price_eur_mwh) AS mean_price,
       sum(negative_price_minutes)/60.0 AS negative_hours,
       count(*) FILTER(WHERE partners_reporting<11) AS incomplete_trade_hours
FROM mart.hourly GROUP BY 1 ORDER BY 1;

SELECT * FROM mart.hourly ORDER BY start_utc DESC LIMIT 24;
