"""Validate annual source files and store typed raw Parquet partitions."""

import hashlib
import json

import pandas as pd

from energyflow.extract import BERLIN, CITIES, RAW, VARIABLES, bounds

COUNTS = {"generation": 12, "trade": 23, "load": 2, "price": 1}
UNITS = dict(
    zip(
        VARIABLES.split(","),
        ["°C", "m/s", "m/s", "W/m²", "%", "mm", "%", "hPa"],
        strict=True,
    )
)


def grid(year, minutes):
    a, b = bounds(year)
    return pd.date_range(a, b, freq=f"{minutes}min", inclusive="left").tz_convert("UTC")


def prices(frame):
    early = frame.index < pd.Timestamp("2025-10-01", tz=BERLIN)
    groups = frame.loc[early].groupby(frame.index[early].floor("h"))
    if (groups.nunique(dropna=False) > 1).any().any():
        raise ValueError("Conflicting hourly prices")
    result = frame.loc[~early | (frame.index.minute == 0)].copy()
    result["minutes"] = result.index.map(
        lambda t: 60 if t < pd.Timestamp("2025-10-01", tz=BERLIN) else 15
    )
    return result


def market(path, year, name):
    frame = pd.read_csv(
        path, sep=";", thousands=",", na_values=["-"], encoding="utf-8-sig"
    )
    idx = grid(year, 15)
    for offset, col in zip([0, 15], ["Start date", "End date"]):
        actual = pd.to_datetime(frame.pop(col), format="%b %d, %Y %I:%M %p")
        expected = idx.tz_convert(BERLIN).tz_localize(None) + pd.Timedelta(
            minutes=offset
        )
        if not pd.DatetimeIndex(actual).equals(expected):
            raise ValueError(f"{path.name} {col} mismatch: {len(actual)} rows")
    unit = "€/MWh" if name == "price" else "MWh"
    if len(frame.columns) != COUNTS[name] or not all(f"[{unit}]" in c for c in frame):
        raise ValueError(f"Unexpected columns {path}")
    frame.index = idx
    frame = frame.astype(float)
    if name == "price":
        return prices(frame)
    frame["minutes"] = 15
    return frame


def weather_frame(path, year, city):
    payload = json.loads(path.read_bytes())
    if payload["utc_offset_seconds"] or payload["hourly_units"] != {
        "time": "iso8601",
        **UNITS,
    }:
        raise ValueError("Weather units or timezone changed")
    frame = pd.DataFrame(payload["hourly"])
    frame.index = pd.to_datetime(frame.pop("time"), utc=True)
    idx = grid(year, 60)
    frame = frame.loc[idx[0] : idx[-1]]
    if not frame.index.equals(idx) or set(frame) != set(UNITS):
        raise ValueError(f"Weather gaps or schema change {path}")
    frame = frame.astype(float)
    frame["city"] = city
    frame["latitude"] = payload["latitude"]
    frame["longitude"] = payload["longitude"]
    frame["minutes"] = 60
    return frame


def convert():
    dest = RAW / "parquet"
    dest.mkdir(exist_ok=True)
    report = {}
    schemas = {}
    for year in range(2020, 2026):
        for name in [*COUNTS, *CITIES]:
            path = RAW / f"{name}-{year}.{'csv' if name in COUNTS else 'json'}"
            frame = (market if name in COUNTS else weather_frame)(path, year, name)
            key = name if name in COUNTS else "weather"
            if schemas.setdefault(key, list(frame.columns)) != list(frame.columns):
                raise ValueError(f"Schema drift in {path.name}")
            frame.index.name = "start_utc"
            if not frame.index.is_unique or not frame.index.is_monotonic_increasing:
                raise ValueError(path)
            missing = frame.isna().sum()
            report[path.name] = {
                "rows": len(frame),
                "missing": missing[missing > 0].to_dict(),
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
            target = dest / (path.stem + ".parquet")
            temp = target.with_suffix(".tmp")
            frame.to_parquet(temp, compression="zstd")
            if not pd.read_parquet(temp).equals(frame):
                raise ValueError(f"Failed round trip {path}")
            temp.replace(target)
    manifest = RAW / "manifest.tmp"
    manifest.write_text(json.dumps(report, indent=2), encoding="utf8")
    manifest.replace(RAW / "manifest.json")
    print(
        len(report),
        "partitions verified",
        sum(x["rows"] for x in report.values()),
        "rows",
    )


if __name__ == "__main__":
    convert()
