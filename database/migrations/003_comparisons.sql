-- Compare 2022 with adjacent years using the same German delivery months.
CREATE VIEW analytics.crisis AS
SELECT extract(month FROM b.month_start)::int AS month_no,
 a.mean_eur_mwh AS price_2021,b.mean_eur_mwh AS price_2022,c.mean_eur_mwh AS price_2023,
 b.mean_eur_mwh-a.mean_eur_mwh AS increase_eur_mwh,
 100*(b.mean_eur_mwh/nullif(a.mean_eur_mwh,0)-1) AS increase_pct,
 b.volatility_eur_mwh AS volatility_2022, b.price_rank
FROM analytics.monthly b
JOIN analytics.monthly a ON a.month_start=b.month_start-interval '1 year'
JOIN analytics.monthly c ON c.month_start=b.month_start+interval '1 year'
WHERE b.month_start BETWEEN DATE '2022-01-01' AND DATE '2022-12-01';

-- Full delivery years on either side of the final operating day.
CREATE VIEW analytics.phaseout AS
WITH nuclear AS (
 SELECT start_utc,mwh FROM analytics.source_hour WHERE technology='nuclear'
)
SELECT CASE WHEN delivery_date<DATE '2023-04-16' THEN 'before' ELSE 'after' END AS period,
 min(delivery_date) AS first_day,max(delivery_date) AS last_day,count(*) AS hours,
 sum(n.mwh)/1e6 AS nuclear_twh, sum(h.generation_mwh)/1e6 AS generation_twh,
 100*sum(h.renewable_mwh)/sum(h.generation_mwh) AS renewable_pct,
 avg(h.price_eur_mwh) AS mean_price, sum(h.reported_net_export_mwh)/1e6 AS observed_net_export_twh,
 count(*) FILTER(WHERE partners_reporting<11) AS incomplete_trade_hours
FROM analytics.hours h JOIN nuclear n USING(start_utc)
WHERE delivery_date BETWEEN DATE '2022-04-16' AND DATE '2024-04-15'
GROUP BY 1;

CREATE VIEW analytics.anomalies AS
SELECT * FROM analytics.daily WHERE abs(price_z)>=3;
