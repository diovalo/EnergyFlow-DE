"""Transactional, content-addressed warehouse loads for German delivery years."""

import argparse
import hashlib
from io import BytesIO

import pandas as pd

from energyflow.db import connect
from energyflow.extract import bounds
from energyflow.transform import OUT, PARTNERS, RENEW, ROOT, TECH, require

FILES = [
    "energy_15min",
    "prices",
    "trade_15min",
    "trade_hourly",
    "weather_hourly",
    "market_hourly",
]
TABLES = [
    "dw.fact_generation",
    "dw.fact_load",
    "dw.fact_price",
    "dw.fact_trade",
    "dw.fact_weather",
    "mart.market_hourly",
]


def migrate(c):
    c.execute("CREATE SCHEMA IF NOT EXISTS audit")
    c.execute(
        "CREATE TABLE IF NOT EXISTS audit.migrations(name text PRIMARY KEY, digest text NOT NULL, applied_at timestamptz DEFAULT now())"
    )
    for file in sorted((ROOT / "database/migrations").glob("*.sql")):
        sql = file.read_text(encoding="utf8")
        digest = hashlib.sha256(sql.encode()).hexdigest()
        old = c.execute(
            "SELECT digest FROM audit.migrations WHERE name=%s", (file.name,)
        ).fetchone()
        if old:
            require(old[0] == digest, "Applied migration edited: " + file.name)
        else:
            c.execute(sql)
            c.execute(
                "INSERT INTO audit.migrations(name,digest) VALUES(%s,%s)",
                (file.name, digest),
            )
    c.cursor().executemany(
        "INSERT INTO dw.dim_technology VALUES(%s,%s) ON CONFLICT DO NOTHING",
        [(t, t in RENEW) for t in TECH],
    )
    c.cursor().executemany(
        "INSERT INTO dw.dim_partner VALUES(%s,%s) ON CONFLICT DO NOTHING",
        [(code, name) for name, code in PARTNERS.items()],
    )


def copy(c, table, f):
    from psycopg import sql

    cmd = sql.SQL("COPY {} ({}) FROM STDIN WITH (FORMAT CSV)").format(
        sql.Identifier(*table.split(".")),
        sql.SQL(",").join(map(sql.Identifier, f.columns)),
    )
    with c.cursor().copy(cmd) as stream:
        for n in range(0, len(f), 50000):
            stream.write(
                f.iloc[n : n + 50000].to_csv(
                    index=False, header=False, date_format="%Y-%m-%d %H:%M:%S%z"
                )
            )


def load(c, frames, year):
    e, p, t, _th, w, h = frames
    a, b = bounds(year)
    for table in TABLES:
        c.execute(
            f"DELETE FROM {table} WHERE start_utc >= %s AND start_utc < %s", (a, b)
        )
    c.execute(
        """INSERT INTO dw.dim_date SELECT d::date,extract(year from d),extract(month from d),extract(week from d),extract(isodow from d)
 FROM generate_series(%s::timestamp,%s::timestamp-interval '1 day','1 day') d ON CONFLICT DO NOTHING""",
        (a.date(), b.date()),
    )
    c.execute(
        """INSERT INTO dw.dim_interval SELECT ts,local_ts::date,extract(hour from local_ts),extract(minute from local_ts),
 extract(epoch from local_ts-(ts AT TIME ZONE 'UTC'))/3600
 FROM (SELECT ts,ts AT TIME ZONE 'Europe/Berlin' local_ts FROM generate_series(%s::timestamptz,%s::timestamptz-interval '15 minutes','15 minutes') ts) s
 ON CONFLICT DO NOTHING""",
        (a, b),
    )
    for city, lat, lon in (
        w[["city", "latitude", "longitude"]]
        .drop_duplicates()
        .itertuples(index=False, name=None)
    ):
        c.execute(
            "INSERT INTO dw.dim_location VALUES(%s,%s,%s) ON CONFLICT DO NOTHING",
            (city, lat, lon),
        )
        require(
            c.execute(
                "SELECT latitude,longitude FROM dw.dim_location WHERE city=%s", (city,)
            ).fetchone()
            == (lat, lon),
            "location changed",
        )
    cols = ",".join(x + "_mwh numeric" for x in TECH)
    c.execute(
        f"CREATE TEMP TABLE gen(start_utc timestamptz,nuclear_zero_filled boolean,{cols}) ON COMMIT DROP"
    )
    copy(c, "gen", e[["start_utc", "nuclear_zero_filled"] + [x + "_mwh" for x in TECH]])
    values = ",".join(f"('{x}',g.{x}_mwh)" for x in TECH)
    c.execute(f"""INSERT INTO dw.fact_generation SELECT start_utc,tech,mwh,tech='nuclear' AND nuclear_zero_filled
 FROM gen g CROSS JOIN LATERAL (VALUES {values}) v(tech,mwh)""")
    copy(
        c,
        TABLES[1],
        e[["start_utc", "grid_load_mwh", "residual_load_mwh", "residual_derived"]],
    )
    copy(c, TABLES[2], p)
    copy(c, TABLES[3], t.drop(columns="net_export_mwh"))
    copy(c, TABLES[4], w.drop(columns=["latitude", "longitude"]))
    cols = [
        x.name
        for x in c.execute("SELECT * FROM mart.market_hourly LIMIT 0").description
    ]
    copy(c, TABLES[5], h[cols])


def verify(c, frames, year):
    e, p, t, th, w, h = frames
    a, b = bounds(year)
    counts = [
        c.execute(
            f"SELECT count(*) FROM {table} WHERE start_utc >= %s AND start_utc < %s",
            (a, b),
        ).fetchone()[0]
        for table in TABLES
    ]
    expected = [len(e) * len(TECH), len(e), len(p), len(t), len(w), len(h)]
    require(
        counts == expected
        and len(h) == (b.date() - a.date()).days * 24
        and len(e) == len(h) * 4
        and len(w) == 10 * len(h)
        and len(t) == 11 * len(e),
        "row counts",
    )
    checks = [
        ("dw.fact_generation", "generation_mwh", h.generation_mwh),
        ("dw.fact_load", "grid_load_mwh", h.grid_load_mwh),
        ("dw.fact_trade", "net_export_mwh", th.net_export_mwh),
        ("dw.fact_price", "price_eur_mwh*minutes/60", h.price_eur_mwh),
        ("dw.fact_weather", "temperature_2m_c", w.temperature_2m_c),
        ("mart.market_hourly", "renewable_mwh", h.renewable_mwh),
    ]
    for table, expr, s in checks:
        total = c.execute(
            f"SELECT sum({expr}) FROM {table} WHERE start_utc >= %s AND start_utc < %s",
            (a, b),
        ).fetchone()[0]
        require(abs(float(total) - s.sum()) < 0.001, table + " reconciliation")
    check = (ROOT / "database/reconcile.sql").read_text(encoding="utf8")
    mismatch = c.execute(check, {"a": a, "b": b}).fetchone()
    require(mismatch is None, f"Hourly mismatch {mismatch}")
    return sum(counts)


def snapshot(year):
    # Hash the exact bytes parsed, even if the transformation job replaces a file.
    fingerprint = hashlib.sha256()
    frames = []
    start, end = bounds(year)
    for name in FILES:
        data = (OUT / name / f"{year}.parquet").read_bytes()
        fingerprint.update(hashlib.sha256(data).digest())
        frame = pd.read_parquet(BytesIO(data))
        require(
            frame.start_utc.between(start, end, inclusive="left").all(),
            f"{name} outside {year}",
        )
        frames.append(frame)
    return fingerprint.hexdigest(), frames


def process(c, run_id, year, force):
    digest, frames = snapshot(year)
    previous = c.execute(
        "SELECT digest FROM audit.loads WHERE delivery_year=%s ORDER BY run_id DESC LIMIT 1",
        (year,),
    ).fetchone()
    action = "skipped"
    if force or previous != (digest,):
        load(c, frames, year)
        action = "loaded"
    rows = verify(c, frames, year)
    c.execute(
        "INSERT INTO audit.loads(run_id,delivery_year,digest,action,fact_rows) VALUES(%s,%s,%s,%s,%s)",
        (run_id, year, digest, action, rows),
    )
    return action, rows


def refresh_analytics(c):
    c.execute("REFRESH MATERIALIZED VIEW analytics.source_hour")
    require(
        c.execute("""SELECT count(*)=12*(SELECT count(*) FROM mart.market_hourly)
        AND coalesce(bool_and(priced_quarters=4),true) FROM analytics.source_hour""").fetchone()[
            0
        ],
        "Incomplete generation or price coverage",
    )
    c.execute("ANALYZE analytics.source_hour")


def run(years, force=False):
    with connect() as c:
        c.autocommit = True
        require(
            c.execute("SELECT pg_try_advisory_lock(721302)").fetchone()[0],
            "Warehouse already running",
        )
        with c.transaction():
            migrate(c)
        rid = c.execute(
            "INSERT INTO audit.runs(status) VALUES('running') RETURNING id"
        ).fetchone()[0]
        try:
            for year in years:
                with c.transaction():
                    result = process(c, rid, year, force)
                    if (
                        result[0] == "loaded"
                        or not c.execute(
                            "SELECT relispopulated FROM pg_class WHERE oid='analytics.source_hour'::regclass"
                        ).fetchone()[0]
                    ):
                        refresh_analytics(c)
                print(year, *result, flush=True)
            c.execute(
                "UPDATE audit.runs SET status='success',finished_at=clock_timestamp() WHERE id=%s",
                (rid,),
            )
        except BaseException as exc:
            c.execute(
                "UPDATE audit.runs SET status='failed',finished_at=clock_timestamp(),error_type=%s WHERE id=%s",
                (type(exc).__name__, rid),
            )
            raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--year", type=int, choices=range(2020, 2026))
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    run([args.year] if args.year else range(2020, 2026), args.force)

    if args.year is None:
        from energyflow.quality import run as monitor

        raise SystemExit(1 if monitor() == "fail" else 0)
