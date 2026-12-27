-- Read-only dashboard and investigation queries.
SELECT * FROM quality.history ORDER BY id DESC;
SELECT * FROM quality.latest ORDER BY issues DESC,rule;
SELECT * FROM quality.trends WHERE change_in_issues<>0 ORDER BY run_id DESC;
SELECT * FROM quality.investigation WHERE run_id=(SELECT max(run_id) FROM quality.latest)
ORDER BY rule,sample_no;
SELECT * FROM quality.trade_gaps ORDER BY first_missing_utc,partner;
SELECT * FROM quality.pipeline ORDER BY id DESC;
