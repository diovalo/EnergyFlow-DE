import json

import numpy as np
import pandas as pd
import pytest

from energyflow import transform as tr


def test_repair_only_missing():
    idx = pd.date_range("2024-01-01", periods=2, freq="15min", tz="UTC")
    g = pd.DataFrame(1.0, index=idx, columns=tr.TECH)
    g["nuclear"] = [np.nan, 0.0]
    l = pd.DataFrame(
        {"grid_load": [12.0, 12.0], "residual_load": [np.nan, 8.0]}, index=idx
    )
    fixed = tr.repair(g, l)
    assert fixed.residual_load_mwh.tolist() == [9, 8]
    assert fixed.nuclear_mwh.tolist() == [0, 0]
    assert (
        fixed.nuclear_zero_filled.tolist()
        == fixed.residual_derived.tolist()
        == [True, False]
    )
    g.index = l.index = idx - pd.Timedelta(days=365)
    with pytest.raises(ValueError, match="nuclear"):
        tr.repair(g, l)


def test_partial_trade():
    idx = pd.date_range("2020-01-01", periods=4, freq="15min", tz="UTC")
    t = pd.DataFrame(index=idx)
    for country in tr.PARTNERS:
        t[f"{country} (import)"] = -3.0
        t[f"{country} (export)"] = 2.0
    t["Net export"] = np.nan
    t["Norway (import)"] = t["Norway (export)"] = np.nan
    _, _, s = tr.trade(t)
    assert s.partners_reporting.iloc[0] == 10
    assert s.observed_net_export_mwh.iloc[0] == -40
    assert pd.isna(s.reported_net_export_mwh.iloc[0])
    t.loc[idx[0], "Norway (import)"] = 0
    with pytest.raises(ValueError, match="partial"):
        tr.trade(t)


def test_price_hours():
    idx = tr.grid(2025, 15)
    cut = pd.Timestamp("2025-10-01", tz=tr.BERLIN)
    idx = idx[(idx >= cut) | (idx.minute == 0)]
    p = pd.DataFrame(
        {"price_eur_mwh": 10.0, "minutes": np.where(idx < cut, 60, 15)}, index=idx
    )
    p.loc[cut, "price_eur_mwh"] = -2
    h = tr.price_hours(p, 2025)
    assert h.loc[cut].tolist() == [7, 15]
    assert len(h) == 8760


def test_weather_buffer(tmp_path, monkeypatch):
    idx = pd.date_range("2025-12-31 21:00", periods=2, freq="h", tz="UTC")
    w = pd.DataFrame(
        {
            "city": "sample",
            "cloud_cover": 0,
            "relative_humidity_2m": 50,
            "temperature_2m": [5, 7],
        },
        index=idx,
    )
    monkeypatch.setattr(tr, "RAW", tmp_path)
    monkeypatch.setattr(tr, "read", lambda *args: w)
    monkeypatch.setattr(tr, "CITIES", ["sample"])
    payload = {
        "time": ["2025-12-31T22:00", "2025-12-31T23:00"],
        "shortwave_radiation": [0, 1],
        "precipitation": [3, 4],
    }
    (tmp_path / "sample-2025.json").write_text(json.dumps({"hourly": payload}))
    out = tr.weather(2025)
    assert out.precipitation_mm.tolist() == [3, 4]
    assert out.temperature_2m_c.tolist() == [5, 7]
