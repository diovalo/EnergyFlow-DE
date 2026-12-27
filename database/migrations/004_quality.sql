CREATE SCHEMA quality;
CREATE TABLE quality.runs (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    started_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    finished_at timestamptz,
    pipeline_id bigint REFERENCES audit.runs,
    status text NOT NULL CHECK(status IN ('running','pass','warn','fail','error')),
    settings jsonb NOT NULL,
    error_type text
);
CREATE TABLE quality.results (
    run_id bigint REFERENCES quality.runs,
    rule text, category text NOT NULL,
    population bigint NOT NULL CHECK(population>0),
    issues bigint NOT NULL CHECK(issues>=0),
    warn_at bigint NOT NULL, fail_at bigint NOT NULL,
    status text NOT NULL CHECK(status IN ('pass','warn','fail')),
    PRIMARY KEY(run_id,rule)
);
CREATE TABLE quality.samples (
    run_id bigint, rule text, sample_no int, detail jsonb NOT NULL,
    PRIMARY KEY(run_id,rule,sample_no),
    FOREIGN KEY(run_id,rule) REFERENCES quality.results
);
CREATE VIEW quality.history AS
SELECT r.id,r.started_at,r.finished_at,r.pipeline_id,r.status,r.error_type,
 count(x.rule) AS checks,
 count(*) FILTER(WHERE x.status='warn') AS warnings,
 count(*) FILTER(WHERE x.status='fail') AS failures,
 round(100*avg(greatest(0,1-x.issues::numeric/x.population))
    FILTER(WHERE category='completeness'),4) AS completeness_pct,
 round(100*avg(greatest(0,1-x.issues::numeric/x.population))
    FILTER(WHERE category='consistency'),4) AS consistency_pct
FROM quality.runs r LEFT JOIN quality.results x ON x.run_id=r.id GROUP BY r.id;
CREATE VIEW quality.latest AS
SELECT x.*,r.finished_at,r.status AS run_status FROM quality.results x
JOIN quality.runs r ON r.id=x.run_id
WHERE x.run_id=(SELECT max(id) FROM quality.runs WHERE status IN ('pass','warn','fail'));
CREATE VIEW quality.investigation AS
SELECT s.run_id,s.rule,s.sample_no,x.status,s.detail::text AS record_detail
FROM quality.samples s JOIN quality.results x USING(run_id,rule);
CREATE VIEW quality.pipeline AS
SELECT r.id,r.started_at,r.finished_at,r.status,r.error_type,
 extract(epoch FROM coalesce(r.finished_at,now())-r.started_at) AS duration_seconds,
 count(l.delivery_year) AS years_checked,
 count(*) FILTER(WHERE l.action='loaded') AS years_loaded,
 sum(l.fact_rows) AS rows_checked
FROM audit.runs r LEFT JOIN audit.loads l ON l.run_id=r.id GROUP BY r.id;
