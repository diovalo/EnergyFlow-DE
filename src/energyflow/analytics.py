"""Run the SQL report pack against a consistent snapshot."""

import json
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

from energyflow.warehouse import ROOT, connect, migrate, refresh_analytics, require


def run():
    dest = ROOT / "data/processed/reports"
    dest.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=dest) as tmp:
        export(Path(tmp))
        for file in Path(tmp).iterdir():
            file.replace(dest / file.name)


def export(dest):
    with connect() as db:
        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        require(
            db.execute("SELECT pg_try_advisory_xact_lock(721302)").fetchone()[0],
            "Warehouse is busy",
        )
        migrate(db)
        refresh_analytics(db)
        require(
            db.execute("SELECT count(*) FROM mart.hourly").fetchone()[0] == 52608,
            "Expected full history",
        )
        sql = (ROOT / "analytics/sql/reports.sql").read_text(encoding="utf8")
        for stmt in sql.split(";"):
            if not stmt.strip():
                continue
            name = stmt.split("analytics.")[1].split()[0]
            with (
                db.cursor().copy(f"COPY ({stmt}) TO STDOUT WITH CSV HEADER") as stream,
                (dest / f"{name}.csv").open("wb") as file,
            ):
                for block in stream:
                    file.write(block)
            print(name, flush=True)
        queries = {
            tag: (ROOT / f"analytics/sql/{tag}.sql").read_text(encoding="utf8")
            for tag in ["facts", "cached"]
        }
        require(
            db.execute(queries["facts"]).fetchall()
            == db.execute(queries["cached"]).fetchall(),
            "Benchmark mismatch",
        )
        times = {tag: [] for tag in queries}
        for i in range(5):
            for tag in list(queries) if i % 2 == 0 else list(reversed(queries)):
                plan = db.execute(
                    "EXPLAIN (ANALYZE,BUFFERS,FORMAT JSON) " + queries[tag]
                ).fetchone()[0]
                times[tag].append(plan[0]["Execution Time"])
                (dest / f"{tag}.json").write_text(
                    json.dumps(plan, indent=2), encoding="utf8"
                )
        (dest / "benchmark.json").write_text(
            json.dumps(times, indent=2), encoding="utf8"
        )
        for tag, values in times.items():
            print(tag, median(values), "ms median")


if __name__ == "__main__":
    run()
