CREATE VIEW quality.trends AS
WITH measured AS (
 SELECT r.id AS run_id,r.started_at,x.rule,x.category,x.issues,x.population,x.status,
        lag(x.issues) OVER(PARTITION BY x.rule ORDER BY r.id) AS previous_issues
 FROM quality.runs r JOIN quality.results x ON r.id=x.run_id
)
SELECT *,issues-previous_issues AS change_in_issues,
       round(100.0*issues/population,5) AS issue_pct FROM measured;

CREATE VIEW quality.trade_gaps AS
WITH gaps AS (
 SELECT partner,start_utc,start_utc-interval '15 minutes'*
        row_number() OVER(PARTITION BY partner ORDER BY start_utc) AS island
 FROM dw.fact_trade WHERE export_mwh IS NULL OR import_mwh IS NULL
)
SELECT partner,min(start_utc) AS first_missing_utc,
       max(start_utc)+interval '15 minutes' AS end_exclusive_utc,
       count(*) AS missing_quarters
FROM gaps GROUP BY partner,island;
