"""Attended EnergyFlow reporting job for Power Automate Desktop."""

import argparse
import csv
import json
import re
import shutil
import sys
from contextlib import redirect_stdout
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import build_powerbi

from energyflow import analytics, excel, quality
from energyflow.db import connect

ROOT = Path(__file__).resolve().parents[1]
LOGS = ROOT / "logs/automation"


def stamp():
    return datetime.now(UTC).isoformat()


def publish(pairs, backup):
    """Restore previous files if Excel or another reader locks a destination."""
    changed = []
    try:
        for i, (src, dst) in enumerate(pairs):
            dst.parent.mkdir(exist_ok=True, parents=True)
            saved = backup / str(i) if dst.exists() else None
            if saved:
                shutil.copy2(dst, saved)
            src.replace(dst)
            changed.append((dst, saved))
    except BaseException:
        for dst, saved in reversed(changed):
            if saved:
                saved.replace(dst)
            else:
                dst.unlink()
        raise


def validate(folder, year, run_id):
    for name in build_powerbi.queries:
        with (folder / f"{name}.csv").open(encoding="utf-8", newline="") as f:
            rows = csv.reader(f)
            header = next(rows)
            if header != [
                c.split(":")[0] for c in build_powerbi.queries[name][0].split()
            ]:
                raise ValueError(f"{name} schema")
            count = 0
            found = False
            for row in rows:
                count += 1
                if len(row) != len(header):
                    raise ValueError(f"{name} row")
                if name == "History" and int(row[0]) == run_id:
                    found = True
            if (
                not count
                or (name == "History" and not found)
                or (name == "Market" and count != 52608)
            ):
                raise ValueError(f"{name} coverage")
    with ZipFile(folder / "EnergyFlow.xlsx") as book:
        if book.testzip() or any(
            b't="e"' in book.read(n)
            for n in book.namelist()
            if n.startswith("xl/worksheets/sheet")
        ):
            raise ValueError("Invalid workbook")
    pdf = (folder / f"EnergyFlow-{year}.pdf").read_bytes()
    if not pdf.startswith(b"%PDF-") or len(re.findall(rb"/Type\s*/Page\b", pdf)) != len(
        excel.REPORTS
    ):
        raise ValueError("Invalid PDF page count")


def refresh(year, log):
    def stage(name):
        log["stage"] = name
        log["events"].append([stamp(), name])
        save(log)

    stage("analytics")
    analytics.run()
    stage("quality")
    status = quality.run()
    log["quality"] = status
    if status not in {"pass", "warn"}:
        return 2
    stage("snapshot lock")
    with connect() as db, TemporaryDirectory(dir=LOGS) as tmp:
        db.autocommit = True
        if not db.execute("SELECT pg_try_advisory_lock(721302)").fetchone()[0]:
            raise RuntimeError("Warehouse busy")
        run_id, state, warnings, current = db.execute("""
            SELECT id,status,warnings,pipeline_id=(SELECT max(id) FROM audit.runs)
            FROM quality.history ORDER BY id DESC LIMIT 1""").fetchone()
        if not current or state != status:
            raise RuntimeError("Quality result superseded")
        log.update(run_id=run_id, warnings=warnings)
        folder = Path(tmp)
        stage("Power BI snapshots")
        build_powerbi.snapshots(destination=folder)
        stage("Excel and PDF")
        excel.run(year, folder)
        stage("verification")
        validate(folder, year, run_id)
        files = [
            (f, (build_powerbi.DATA if f.suffix == ".csv" else excel.OUTPUT) / f.name)
            for f in sorted(folder.iterdir())
        ]
        log["files"] = [str(dst.relative_to(ROOT)) for _, dst in files]
        stage("replace reports")
        publish(files, folder)
    stage("complete")
    return 0


def save(log):
    path = LOGS / (log["job"] + ".json")
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(log, indent=2), encoding="utf-8")
    tmp.replace(path)


def main(year):
    import msvcrt

    LOGS.mkdir(parents=True, exist_ok=True)
    job = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    log = {"job": job, "year": year, "stage": "startup", "events": []}
    with (LOGS / "refresh.lock").open("a+b") as lock:
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            print(
                "A reporting refresh is already running or the job lock is unavailable."
            )
            return 3
        try:
            with redirect_stdout(None):
                result = refresh(year, log)
        except Exception as exc:  # noqa: BLE001 - never expose database errors to PAD
            log["error"] = type(exc).__name__
            result = 1
        log.update(exit_code=result, finished=stamp())
        save(log)
        if result == 0:
            print(
                f"Reports refreshed for {year}. Quality run {log['run_id']}: {log['quality']} ({log['warnings']} warnings)."
            )
        else:
            print(f"Stopped at {log['stage']}. See logs/automation/{job}.json")
        return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--year", type=int, choices=excel.YEARS, default=2025)
    sys.exit(main(parser.parse_args().year))
