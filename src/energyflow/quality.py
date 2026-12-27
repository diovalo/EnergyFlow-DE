"""Quality gates for the fixed 2020â€“2025 delivery archive."""

import tomllib

from psycopg.types.json import Jsonb

from energyflow.extract import bounds
from energyflow.warehouse import ROOT, connect, migrate, require

H = 52608
Q = 4 * H
A = bounds(2020)[0]
B = bounds(2025)[1]
TABLES = {
    "dw.fact_generation": ("technology", "dw.dim_technology", 12, Q),
    "dw.fact_trade": ("partner", "dw.dim_partner", 11, Q),
    "dw.fact_weather": ("city", "dw.dim_location", 10, H),
    "dw.fact_load": ("", "", 1, Q),
    "dw.fact_price": ("", "", 1, 59235),
    "mart.market_hourly": ("", "", 1, H),
}


def classify(count, warn, fail):
    require(0 < warn <= fail, "Invalid issue thresholds")
    return "fail" if count >= fail else "warn" if count >= warn else "pass"


def rules():
    yield (
        "calendar",
        "completeness",
        Q,
        """SELECT coalesce(ts,start_utc) AS stamp
 FROM generate_series(%(a)s::timestamptz,%(b)s::timestamptz-interval '15 minutes',interval '15 minutes') ts
 FULL JOIN dw.dim_interval ON start_utc=ts
 WHERE ts IS NULL OR start_utc IS NULL""",
    )
    yield (
        "delivery_time",
        "consistency",
        Q,
        """SELECT i.* FROM dw.dim_interval i
 LEFT JOIN dw.dim_date d USING(delivery_date)
 CROSS JOIN LATERAL (SELECT start_utc AT TIME ZONE 'Europe/Berlin' AS local_ts) l
 WHERE d.delivery_date IS NULL OR i.delivery_date<>local_ts::date OR i.delivery_hour<>extract(hour FROM local_ts)
 OR minute_no<>extract(minute FROM local_ts) OR utc_offset_hours<>extract(epoch FROM local_ts-(start_utc AT TIME ZONE 'UTC'))/3600
 OR d.delivery_year<>extract(year FROM local_ts) OR d.month_no<>extract(month FROM local_ts)
 OR d.weekday_no<>extract(isodow FROM local_ts) OR d.iso_week<>extract(week FROM local_ts)""",
    )
    for table, (key, dim, width, periods) in TABLES.items():
        name = table.split(".")[1]
        keys = "start_utc" + ("," + key if key else "")
        expected = "true"
        if periods == H:
            expected = "minute_no=0"
        if table == "dw.fact_price":
            expected = "minute_no=0 OR start_utc>=timestamptz '2025-09-30 22:00+00'"
        yield (
            name + "_coverage",
            "completeness",
            periods,
            f"""SELECT start_utc,n FROM
   (SELECT start_utc FROM dw.dim_interval WHERE {expected}) a FULL JOIN
   (SELECT start_utc,count(*) n FROM {table} GROUP BY 1) b USING(start_utc)
   WHERE a.start_utc IS NULL OR n IS DISTINCT FROM {width}::bigint""",
        )
        yield (
            name + "_duplicates",
            "integrity",
            periods * width,
            f"SELECT {keys},count(*) FROM {table} GROUP BY {keys} HAVING count(*)>1",
        )
        extra = f" LEFT JOIN {dim} d USING({key})" if key else ""
        missing = f" OR d.{key} IS NULL" if key else ""
        yield (
            name + "_orphans",
            "integrity",
            periods * width,
            f"SELECT t.* FROM {table} t LEFT JOIN dw.dim_interval i USING(start_utc){extra} WHERE i.start_utc IS NULL{missing}",
        )
    yield (
        "trade_missing",
        "completeness",
        Q * 11,
        "SELECT start_utc,partner FROM dw.fact_trade WHERE export_mwh IS NULL OR import_mwh IS NULL",
    )
    yield (
        "trade_incomplete_hours",
        "completeness",
        H,
        "SELECT start_utc,partners_reporting FROM mart.market_hourly WHERE partners_reporting<11",
    )
    yield (
        "nuclear_repairs",
        "lineage",
        Q,
        "SELECT start_utc FROM dw.fact_generation WHERE zero_filled",
    )
    yield (
        "residual_repairs",
        "lineage",
        Q,
        "SELECT start_utc FROM dw.fact_load WHERE residual_derived",
    )
    yield (
        "generation_rules",
        "consistency",
        Q * 12,
        """SELECT * FROM dw.fact_generation WHERE generation_mwh<0 OR
 (zero_filled AND (technology<>'nuclear' OR start_utc<timestamptz '2023-04-15 22:00+00' OR generation_mwh<>0))
 OR (technology='nuclear' AND start_utc>=timestamptz '2023-04-15 22:00+00' AND generation_mwh<>0)""",
    )
    yield (
        "residual_formula",
        "consistency",
        Q,
        """SELECT start_utc,grid_load_mwh,residual_load_mwh,v FROM dw.fact_load
 JOIN (SELECT start_utc,sum(generation_mwh) v FROM dw.fact_generation
 WHERE technology IN ('wind_onshore','wind_offshore','photovoltaics') GROUP BY 1) g USING(start_utc)
 WHERE grid_load_mwh<=0 OR abs(grid_load_mwh-v-residual_load_mwh)>CASE WHEN residual_derived THEN 0.001 ELSE 1.5 END""",
    )
    yield (
        "price_duration",
        "consistency",
        59235,
        """SELECT * FROM dw.fact_price WHERE minutes<>CASE WHEN
 start_utc<timestamptz '2025-09-30 22:00+00' THEN 60 ELSE 15 END OR price_eur_mwh::text IN ('NaN','Infinity','-Infinity')""",
    )
    yield (
        "weather_ranges",
        "consistency",
        H * 10,
        """SELECT * FROM dw.fact_weather WHERE
 humidity_pct NOT BETWEEN 0 AND 100 OR cloud_pct NOT BETWEEN 0 AND 100 OR wind_10m_m_s<0 OR wind_100m_m_s<0
 OR precipitation_mm<0 OR solar_w_m2<0 OR pressure_hpa<=0 OR temperature_2m_c NOT BETWEEN -90 AND 65""",
    )
    yield (
        "price_outliers",
        "review",
        2192 - 30,
        "SELECT delivery_date,price,price_z FROM analytics.daily WHERE abs(price_z)>=%(z)s",
    )
    yield (
        "hourly_reconciliation",
        "consistency",
        H,
        (ROOT / "database/reconcile.sql").read_text().rstrip().removesuffix("LIMIT 1"),
    )
    yield (
        "archive_end",
        "freshness",
        1,
        "SELECT max(start_utc) AS last_hour FROM mart.market_hourly HAVING max(start_utc) IS DISTINCT FROM %(b)s::timestamptz-interval '1 hour'",
    )
    yield (
        "pipeline_status",
        "operations",
        1,
        "SELECT id,status,error_type FROM (SELECT * FROM audit.runs ORDER BY id DESC LIMIT 1) r WHERE status<>'success'",
    )
    yield (
        "pipeline_age",
        "freshness",
        1,
        """SELECT max(finished_at) AS last_success FROM audit.runs WHERE status='success'
 HAVING max(finished_at) IS NULL OR max(finished_at)<now()-make_interval(hours=>%(age)s)""",
    )
    yield (
        "load_history",
        "operations",
        6,
        """SELECT y FROM generate_series(2020,2025) y WHERE NOT EXISTS
 (SELECT 1 FROM audit.loads l JOIN audit.runs r ON r.id=l.run_id WHERE delivery_year=y AND status='success')""",
    )

    yield (
        "unexpected_trade_gap",
        "integrity",
        Q * 11,
        """SELECT partner,start_utc FROM dw.fact_trade
 WHERE (export_mwh IS NULL OR import_mwh IS NULL) AND NOT (
 (partner='BE' AND start_utc<timestamptz '2020-11-10 23:00+00') OR
 (partner='NO' AND start_utc<timestamptz '2020-09-01 22:00+00') OR
 (partner='SE' AND date_trunc('hour',start_utc,'UTC') IN
 (timestamptz '2021-12-09 18:00+00',timestamptz '2022-10-30 00:00+00')))""",
    )
    yield (
        "source_hour_coverage",
        "integrity",
        H,
        """SELECT start_utc,n FROM
 (SELECT start_utc FROM mart.market_hourly) h FULL JOIN
 (SELECT start_utc,count(*) n,min(priced_quarters) lo,max(priced_quarters) hi FROM analytics.source_hour GROUP BY 1) g
 USING(start_utc) WHERE h.start_utc IS NULL OR n IS DISTINCT FROM 12 OR lo<>4 OR hi<>4""",
    )


def export(db, rid):
    out = ROOT / "data/processed/quality"
    out.mkdir(parents=True, exist_ok=True)
    for view, order in {
        "history": "id",
        "latest": "rule",
        "investigation": "run_id,rule,sample_no",
        "trends": "run_id,rule",
        "pipeline": "id",
        "trade_gaps": "first_missing_utc,partner",
    }.items():
        tmp = out / f"{view}.tmp"
        with (
            db.cursor().copy(
                f"COPY (SELECT * FROM quality.{view} ORDER BY {order}) TO STDOUT WITH CSV HEADER"
            ) as stream,
            tmp.open("wb") as file,
        ):
            for block in stream:
                file.write(block)
        tmp.replace(out / f"{view}.csv")
    status, n, w, f, comp, cons = db.execute(
        "SELECT status,checks,warnings,failures,completeness_pct,consistency_pct FROM quality.history WHERE id=%s",
        (rid,),
    ).fetchone()
    lines = [
        f"# Quality run {rid} — {status.upper()}",
        "",
        f"{n} checks, {w} warnings and {f} failures. Completeness {comp}%. Consistency {cons}%.",
        "",
        "| Rule | Status | Issues | Population |",
        "|---|---|---:|---:|",
    ]
    for rule, state, count, total in db.execute(
        "SELECT rule,status,issues,population FROM quality.latest ORDER BY issues DESC,rule"
    ):
        lines.append(f"| {rule} | {state} | {count:,} | {total:,} |")
    lines.extend(
        [
            "",
            "[Sample records](investigation.csv) · [Trade gaps](trade_gaps.csv) · [Run history](history.csv) · [Rule trends](trends.csv)",
            "",
        ]
    )
    (out / "report.md").write_text("\n".join(lines), encoding="utf8")


def evaluate(db, rid, cfg):
    params = {
        "a": A,
        "b": B,
        "z": cfg["price_z"],
        "age": cfg["stale_after_hours"],
        "limit": cfg["sample_limit"],
    }
    checks = list(rules())
    require(set(cfg["limits"]) <= {x[0] for x in checks}, "Unknown threshold")
    require(
        1 <= params["limit"] <= 100 and params["z"] > 0 and params["age"] > 0,
        "Invalid quality settings",
    )
    statuses = set()
    for name, category, size, query in checks:
        rows = db.execute(
            f"""SELECT count(*) OVER(),to_jsonb(bad) FROM ({query}) bad
     ORDER BY to_jsonb(bad)::text LIMIT %(limit)s""",
            params,
        ).fetchall()
        count = rows[0][0] if rows else 0
        warn, fail = cfg["limits"].get(name, [1, 1])
        status = classify(count, warn, fail)
        statuses.add(status)
        db.execute(
            "INSERT INTO quality.results VALUES(%s,%s,%s,%s,%s,%s,%s,%s)",
            (rid, name, category, size, count, warn, fail, status),
        )
        for i, (_, detail) in enumerate(rows, 1):
            db.execute(
                "INSERT INTO quality.samples VALUES(%s,%s,%s,%s)",
                (rid, name, i, Jsonb(detail)),
            )
        if count:
            print(name, count, status, flush=True)
    return "fail" if "fail" in statuses else "warn" if "warn" in statuses else "pass"


def run():
    cfg = tomllib.loads((ROOT / "config/quality.toml").read_text())
    with connect() as db:
        db.autocommit = True
        require(
            db.execute("SELECT pg_try_advisory_lock(721302)").fetchone()[0],
            "Warehouse is busy",
        )
        with db.transaction():
            migrate(db)
        rid = db.execute(
            "INSERT INTO quality.runs(status,settings,pipeline_id) VALUES('running',%s,(SELECT max(id) FROM audit.runs)) RETURNING id",
            (Jsonb(cfg),),
        ).fetchone()[0]
        try:
            with db.transaction():
                db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
                status = evaluate(db, rid, cfg)
                db.execute(
                    "UPDATE quality.runs SET status=%s,finished_at=clock_timestamp() WHERE id=%s",
                    (status, rid),
                )
        except BaseException as exc:
            db.execute(
                "UPDATE quality.runs SET status='error',error_type=%s,finished_at=clock_timestamp() WHERE id=%s",
                (type(exc).__name__, rid),
            )
            raise
        print(
            db.execute("SELECT * FROM quality.history WHERE id=%s", (rid,)).fetchone()
        )
        export(db, rid)
        return status


if __name__ == "__main__":
    raise SystemExit(1 if run() == "fail" else 0)
