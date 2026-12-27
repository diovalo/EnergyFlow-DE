"""Download annual partitions for German delivery years."""

import hashlib
import json
import logging
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from tenacity import before_sleep_log, retry, stop_after_attempt, wait_exponential

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw"
BERLIN = ZoneInfo("Europe/Berlin")
CITIES = {
    "hamburg": (53.55, 9.99),
    "bremen": (53.08, 8.80),
    "kiel": (54.32, 10.12),
    "berlin": (52.52, 13.41),
    "leipzig": (51.34, 12.37),
    "hanover": (52.38, 9.73),
    "duesseldorf": (51.23, 6.77),
    "frankfurt": (50.11, 8.68),
    "stuttgart": (48.78, 9.18),
    "munich": (48.14, 11.58),
}
VARIABLES = "temperature_2m,wind_speed_10m,wind_speed_100m,shortwave_radiation,cloud_cover,precipitation,relative_humidity_2m,surface_pressure"
SMARD = "https://www.smard.de/nip-download-manager/nip/download/market-data"
ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
LOG = logging.getLogger(__name__)
session = requests.Session()
session.headers["User-Agent"] = "EnergyFlow-DE/0.1 (noncommercial research)"


def bounds(year):
    return tuple(datetime(y, 1, 1, tzinfo=BERLIN) for y in (year, year + 1))


@retry(
    stop=stop_after_attempt(4),
    wait=wait_exponential(multiplier=3),
    before_sleep=before_sleep_log(LOG, logging.WARNING),
    reraise=True,
)
def fetch(path, url, **kwargs):
    manifest = RAW / "manifest.json"
    if path.exists():
        known = (
            json.loads(manifest.read_bytes()).get(path.name)
            if manifest.exists()
            else None
        )
        if (
            not known
            or hashlib.sha256(path.read_bytes()).hexdigest() == known["sha256"]
        ):
            return
        LOG.warning("Repairing changed cache file %s", path.name)
    time.sleep(2.3 if url == ARCHIVE else 0.6)
    r = session.request(
        "POST" if "json" in kwargs else "GET", url, timeout=(10, 100), **kwargs
    )
    if r.status_code == 429:
        time.sleep(65)
    if not r.ok:
        raise ValueError((r.status_code, r.content[:160]))
    if path.suffix == ".csv":
        if not r.content.decode("utf-8-sig").startswith("Start date;End date;"):
            raise ValueError(r.content[:80])
    elif url == ARCHIVE and not r.json()["hourly"]["time"]:
        raise ValueError("Empty weather")
    else:
        r.json()
    temp = path.with_suffix(".part")
    temp.write_bytes(r.content)
    temp.replace(path)
    LOG.info("%s %d bytes", path.name, len(r.content))


def download():
    RAW.mkdir(exist_ok=True, parents=True)
    cfg = RAW / "config.json"
    fetch(
        cfg,
        "https://www.smard.de/app/chart_configuration/market_data_configuration.json",
    )
    groups = {
        s["id"]: [
            x["id"] for g in s["module"].values() for x in g if "DE" in x["region"]
        ]
        for m in json.loads(cfg.read_bytes())["main"]
        for s in m["sub"]
    }
    for year in range(2020, 2026):
        a, b = bounds(year)
        for name, ids in {
            "generation": groups[1],
            "load": [5000410, 5004359],
            "price": [8004169],
            "trade": groups[22],
        }.items():
            form = {
                "format": "CSV",
                "moduleIds": ids,
                "region": "DE",
                "timestamp_from": int(a.timestamp() * 1000),
                "timestamp_to": int(b.timestamp() * 1000) - 1,
                "type": "discrete",
                "language": "en",
            }
            fetch(RAW / f"{name}-{year}.csv", SMARD, json={"request_form": [form]})
    for year in range(2020, 2026):
        weather(year)


def weather(year):
    for city, (lat, lon) in CITIES.items():
        params = {
            "latitude": lat,
            "longitude": lon,
            "start_date": f"{year - 1}-12-31",
            "end_date": f"{year}-12-31",
            "hourly": VARIABLES,
            "models": "era5",
            "timezone": "GMT",
            "wind_speed_unit": "ms",
        }
        fetch(RAW / f"{city}-{year}.json", ARCHIVE, params=params)


if __name__ == "__main__":
    (ROOT / "logs").mkdir(exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(message)s",
        handlers=[
            logging.FileHandler(ROOT / "logs/extract.log"),
            logging.StreamHandler(),
        ],
    )
    download()
