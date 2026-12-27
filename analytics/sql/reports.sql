-- Read-only analysis pack. Execute as a script in DBeaver.
SELECT * FROM analytics.annual ORDER BY delivery_year;
SELECT * FROM analytics.monthly ORDER BY month_start;
SELECT * FROM analytics.daily ORDER BY delivery_date;
SELECT * FROM analytics.anomalies ORDER BY abs(price_z) DESC;
SELECT * FROM analytics.negative_events ORDER BY hours DESC,start_utc;
SELECT * FROM analytics.demand ORDER BY delivery_year,month_no,band;
SELECT * FROM analytics.mix ORDER BY delivery_year,generation_rank,technology;
SELECT * FROM analytics.weather ORDER BY delivery_year;
SELECT * FROM analytics.exchange ORDER BY delivery_year,partner;
SELECT * FROM analytics.crisis ORDER BY month_no;
SELECT * FROM analytics.phaseout ORDER BY first_day;
