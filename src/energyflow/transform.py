"""Build cleaned German delivery-year partitions and hourly reporting tables."""

import json

import numpy as np
import pandas as pd

from energyflow.extract import BERLIN, CITIES, RAW, ROOT
from energyflow.validate import grid

OUT = ROOT / "data/processed"
RENEW = [
    "biomass",
    "hydropower",
    "wind_offshore",
    "wind_onshore",
    "photovoltaics",
    "other_renewable",
]
TECH = RENEW + [
    "nuclear",
    "lignite",
    "hard_coal",
    "fossil_gas",
    "hydro_pumped_storage",
    "other_conventional",
]
PARTNERS = {
    "Netherlands": "NL",
    "Switzerland": "CH",
    "Denmark": "DK",
    "Czech Republic": "CZ",
    "Luxembourg": "LU",
    "Sweden": "SE",
    "Austria": "AT",
    "France": "FR",
    "Poland": "PL",
    "Norway": "NO",
    "Belgium": "BE",
}
WEATHER = {
    "temperature_2m": "temperature_2m_c",
    "wind_speed_10m": "wind_10m_m_s",
    "wind_speed_100m": "wind_100m_m_s",
    "shortwave_radiation": "solar_w_m2",
    "precipitation": "precipitation_mm",
    "surface_pressure": "pressure_hpa",
    "cloud_cover": "cloud_pct",
    "relative_humidity_2m": "humidity_pct",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(name, year, minutes):
    f = pd.read_parquet(RAW / "parquet" / f"{name}-{year}.parquet")
    if minutes:
        require(
            f.index.equals(grid(year, minutes)) and f.pop("minutes").eq(minutes).all(),
            name + " grid",
        )
    f.columns = f.columns.str.split(" [", regex=False).str[0]
    return f


def repair(g, l):
    g = g.copy()
    l = l.copy()
    missing = g.nuclear.isna()
    require(
        not (missing & (g.index < pd.Timestamp("2023-04-16", tz=BERLIN))).any(),
        "Unexpected nuclear gap",
    )
    g.loc[missing, "nuclear"] = 0
    require(g.notna().all().all() and (g >= 0).all().all(), "generation")
    residual = l.grid_load - g[["wind_offshore", "wind_onshore", "photovoltaics"]].sum(
        axis=1
    )
    flags = pd.DataFrame(
        {"nuclear_zero_filled": missing, "residual_derived": l.residual_load.isna()}
    )
    l["residual_load"] = l.residual_load.fillna(residual)
    require(l.notna().all().all() and l.grid_load.gt(0).all(), "load")
    return pd.concat([g, l], axis=1).add_suffix("_mwh").join(flags)


def price_hours(p, year):
    expected = grid(year, 15)
    cutoff = pd.Timestamp("2025-10-01", tz=BERLIN)
    expected = expected[(expected >= cutoff) | (expected.minute == 0)]
    require(
        p.index.equals(expected)
        and (p.minutes == np.where(expected < cutoff, 60, 15)).all(),
        "price grid",
    )
    require(np.isfinite(p.price_eur_mwh).all(), "missing price")
    group = p.groupby(p.index.floor("h"))
    require(group.minutes.sum().eq(60).all(), "delivery coverage")
    return (
        p.assign(negative_price_minutes=p.minutes.where(p.price_eur_mwh < 0, 0))
        .resample("h")
        .agg({"price_eur_mwh": "mean", "negative_price_minutes": "sum"})
    )


def trade(t):
    parts = []
    for name, code in PARTNERS.items():
        exp = t[f"{name} (export)"]
        imp = -t[f"{name} (import)"]
        require(not ((exp < 0) | (imp < 0)).any(), "trade direction")
        parts.append(
            pd.DataFrame(
                {
                    "partner": code,
                    "export_mwh": exp,
                    "import_mwh": imp,
                    "net_export_mwh": exp - imp,
                }
            )
        )
    detail = pd.concat(parts)
    counts = detail.groupby(["partner", pd.Grouper(freq="h")]).count()
    require(
        counts.isin([0, 4]).all().all() and counts.nunique(axis=1).eq(1).all(),
        "partial trade hour",
    )
    hourly = (
        detail.groupby(["partner", pd.Grouper(freq="h")])
        .sum(min_count=4)
        .reset_index("partner")
    )
    require(
        np.isclose(detail.net_export_mwh.sum(), hourly.net_export_mwh.sum()),
        "partial trade hour",
    )
    sums = (
        hourly.groupby(level=0)
        .sum(numeric_only=True, min_count=1)
        .add_prefix("observed_")
    )
    sums["partners_reporting"] = hourly.net_export_mwh.groupby(level=0).count()
    sums["reported_net_export_mwh"] = t["Net export"].resample("h").sum(min_count=4)
    diff = sums.reported_net_export_mwh - sums.observed_net_export_mwh
    require(diff.dropna().abs().le(0.161).all(), "trade mismatch")
    require(
        sums.reported_net_export_mwh.notna().equals(
            sums.partners_reporting.eq(len(PARTNERS))
        ),
        "trade coverage",
    )
    return detail, hourly, sums


def weather(year):
    frames = []
    for city in CITIES:
        w = read(city, year, 60)
        require(w.city.eq(city).all(), "city")
        # The buffered original response includes the final hour's end label.
        payload = json.loads((RAW / f"{city}-{year}.json").read_bytes())["hourly"]
        end = pd.DataFrame(payload)
        end.index = pd.to_datetime(end.pop("time"), utc=True) - pd.Timedelta(hours=1)
        for col in ["shortwave_radiation", "precipitation"]:
            w[col] = end.loc[w.index, col]
        require(w.notna().all().all(), "weather gap")
        for col in ["cloud_cover", "relative_humidity_2m"]:
            require(w[col].between(0, 100).all(), col)
        frames.append(w.rename(columns=WEATHER))
    return pd.concat(frames)


def transform(year):
    g = read("generation", year, 15)
    l = read("load", year, 15)
    for f in [g, l]:
        f.columns = f.columns.str.lower().str.replace(" ", "_")
    require(set(g) == set(TECH), "technology mapping")
    energy = repair(g, l)
    p = read("price", year, None).rename(
        columns={"Germany/Luxembourg": "price_eur_mwh"}
    )
    trades, partners, totals = trade(read("trade", year, 15))
    w = weather(year)
    h = energy.resample("h").sum(min_count=4)
    h = h.rename(
        columns={
            "nuclear_zero_filled": "nuclear_fills",
            "residual_derived": "residual_fills",
        }
    )
    h["generation_mwh"] = h[[c + "_mwh" for c in TECH]].sum(axis=1)
    h["renewable_mwh"] = h[[c + "_mwh" for c in RENEW]].sum(axis=1)
    h["renewable_share_pct"] = 100 * h.renewable_mwh / h.generation_mwh
    require(h.renewable_share_pct.between(0, 100).all(), "share")
    require(
        np.allclose(
            h[energy.columns[:-2]].sum(), energy.iloc[:, :-2].sum(), rtol=1e-12
        ),
        "energy conservation",
    )
    h = h.join(price_hours(p, year)).join(totals)
    h = h.join(
        w.groupby(level=0)[list(WEATHER.values())].mean().add_prefix("sample_mean_")
    )
    require(
        h.index.equals(grid(year, 60))
        and h.drop(columns="reported_net_export_mwh").notna().all().all(),
        "hourly gaps",
    )
    local = h.index.tz_convert(BERLIN)
    h["delivery_date"] = local.date
    h["delivery_hour"] = local.hour
    h["utc_offset_hours"] = (
        local.tz_localize(None) - h.index.tz_localize(None)
    ).total_seconds() / 3600
    return {
        "energy_15min": energy,
        "prices": p,
        "trade_15min": trades,
        "trade_hourly": partners,
        "weather_hourly": w,
        "market_hourly": h,
    }


def run():
    OUT.mkdir(exist_ok=True, parents=True)
    rows = []
    for year in range(2020, 2026):
        tables = transform(year)
        for name, frame in tables.items():
            frame = frame.rename_axis("start_utc").reset_index()
            keys = ["start_utc"] + [k for k in ("partner", "city") if k in frame]
            require(not frame.duplicated(keys).any(), name + " duplicates")
            folder = OUT / name
            folder.mkdir(exist_ok=True)
            temp = folder / f"{year}.tmp"
            frame.to_parquet(temp, index=False, compression="zstd")
            require(pd.read_parquet(temp).equals(frame), name + " readback")
            temp.replace(folder / f"{year}.parquet")
        h = tables["market_hourly"]
        rows.append(
            [
                year,
                len(h),
                h.generation_mwh.sum() / 1e6,
                h.grid_load_mwh.sum() / 1e6,
                100 * h.renewable_mwh.sum() / h.generation_mwh.sum(),
                h.price_eur_mwh.mean(),
                h.negative_price_minutes.sum() / 60,
                h.reported_net_export_mwh.isna().sum(),
                h.nuclear_fills.sum(),
                h.residual_fills.sum(),
            ]
        )
        print(year, {n: len(f) for n, f in tables.items()})
    report = pd.DataFrame(
        rows,
        columns=[
            "year",
            "hours",
            "generation_twh",
            "grid_load_twh",
            "renewable_pct",
            "mean_eur_mwh",
            "negative_hours",
            "incomplete_trade_hours",
            "nuclear_fills",
            "residual_fills",
        ],
    )
    report.to_csv(ROOT / "docs/hourly_checks.csv", index=False, float_format="%.4f")


if __name__ == "__main__":
    run()
