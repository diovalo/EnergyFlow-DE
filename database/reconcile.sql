-- Every row returned is a failure. UTC hour boundaries also work on clock changes.
WITH generation AS (
    SELECT date_trunc('hour',start_utc,'UTC') AS start_utc,
           count(*) AS n, sum(generation_mwh) AS total,
           sum(generation_mwh) FILTER (WHERE renewable) AS green
    FROM dw.fact_generation JOIN dw.dim_technology USING (technology)
    WHERE start_utc >= %(a)s AND start_utc < %(b)s GROUP BY 1
), demand AS (
    SELECT date_trunc('hour',start_utc,'UTC') AS start_utc, count(*) AS n,
           sum(grid_load_mwh) AS demand, sum(residual_load_mwh) AS residual
    FROM dw.fact_load WHERE start_utc >= %(a)s AND start_utc < %(b)s GROUP BY 1
), prices AS (
    SELECT date_trunc('hour',start_utc,'UTC') AS start_utc, sum(minutes) AS duration,
           sum(price_eur_mwh*minutes)/60 AS price,
           sum(CASE WHEN price_eur_mwh < 0 THEN minutes ELSE 0 END) AS negative_minutes
    FROM dw.fact_price WHERE start_utc >= %(a)s AND start_utc < %(b)s GROUP BY 1
), trade AS (
    SELECT date_trunc('hour',start_utc,'UTC') AS start_utc,
           count(*) AS n, count(export_mwh) AS observed,
           sum(export_mwh) AS exports, sum(import_mwh) AS imports
    FROM dw.fact_trade WHERE start_utc >= %(a)s AND start_utc < %(b)s GROUP BY 1
), weather AS (
    SELECT start_utc, count(*) AS n, avg(temperature_2m_c) AS temp,
           avg(wind_100m_m_s) AS wind, avg(solar_w_m2) AS solar
    FROM dw.fact_weather WHERE start_utc >= %(a)s AND start_utc < %(b)s GROUP BY 1
)
SELECT expected.start_utc
FROM generate_series(%(a)s::timestamptz, %(b)s::timestamptz - interval '1 hour', interval '1 hour') expected(start_utc)
LEFT JOIN mart.market_hourly h USING(start_utc)
LEFT JOIN generation g USING(start_utc)
LEFT JOIN demand d USING(start_utc)
LEFT JOIN prices p USING(start_utc)
LEFT JOIN trade t USING(start_utc)
LEFT JOIN weather w USING(start_utc)
WHERE (
    g.n=48 AND d.n=4 AND p.duration=60 AND t.n=44 AND w.n=10
    AND abs(h.generation_mwh-g.total)<0.00001
    AND abs(h.renewable_mwh-g.green)<0.00001
    AND abs(h.renewable_share_pct-100*g.green/nullif(g.total,0))<0.00001
    AND abs(h.grid_load_mwh-d.demand)<0.00001
    AND abs(h.residual_load_mwh-d.residual)<0.00001
    AND abs(h.price_eur_mwh-p.price)<0.00001
    AND h.negative_price_minutes=p.negative_minutes
    AND h.partners_reporting*4=t.observed
    AND abs(h.observed_export_mwh-t.exports)<0.00001
    AND abs(h.observed_import_mwh-t.imports)<0.00001
    AND (h.reported_net_export_mwh IS NULL OR abs(h.reported_net_export_mwh-t.exports+t.imports)<=0.161)
    AND abs(h.sample_mean_temperature_2m_c-w.temp)<0.00001
    AND abs(h.sample_mean_wind_100m_m_s-w.wind)<0.00001
    AND abs(h.sample_mean_solar_w_m2-w.solar)<0.00001
) IS NOT TRUE
LIMIT 1
