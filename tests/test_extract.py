import pandas as pd
import pytest

from energyflow.extract import BERLIN, SMARD, fetch
from energyflow.validate import grid, prices


def test_six_years():
    assert sum(len(grid(y, 15)) for y in range(2020, 2026)) == 210432


def test_dst():
    index = grid(2024, 15)
    assert index.is_unique
    sizes = pd.Series(1, index=index.tz_convert(BERLIN)).resample("D").sum()
    assert sizes.loc["2024-03-31"] == 92
    assert sizes.loc["2024-10-27"] == 100


def test_cutover_and_negative_prices():
    index = pd.date_range(
        "2025-09-30 23:00", periods=8, freq="15min", tz=BERLIN
    ).tz_convert("UTC")
    frame = pd.DataFrame({"price": [-3] * 4 + [0, 1, 2, 3]}, index=index)
    result = prices(frame)
    assert result.price.tolist() == [-3, 0, 1, 2, 3]
    assert result.minutes.tolist() == [60, 15, 15, 15, 15]
    frame.iloc[1, 0] = 2
    with pytest.raises(ValueError, match="Conflicting"):
        prices(frame)


def test_cached_file(tmp_path, monkeypatch):
    from energyflow import extract

    path = tmp_path / "test.csv"
    path.write_bytes(b"existing")
    monkeypatch.setattr(extract, "RAW", tmp_path)
    monkeypatch.setattr(
        extract.session,
        "request",
        lambda *a, **k: pytest.fail("Unexpected network request"),
    )
    fetch(path, SMARD)
    assert path.read_bytes() == b"existing"


def test_corrupt_cache_replaced(tmp_path, monkeypatch):
    from energyflow import extract

    path = tmp_path / "test.csv"
    path.write_bytes(b"bad")
    (tmp_path / "manifest.json").write_text('{"test.csv":{"sha256":"mismatch"}}')
    monkeypatch.setattr(extract, "RAW", tmp_path)
    monkeypatch.setattr(extract.time, "sleep", lambda delay: None)

    class Response:
        status_code = 200
        ok = True
        content = b"Start date;End date;test"

    monkeypatch.setattr(extract.session, "request", lambda *a, **k: Response())
    fetch(path, SMARD)
    assert path.read_bytes() == Response.content
    assert not path.with_suffix(".part").exists()
