"""Read-only checks on the six-year warehouse and a rollback-only constraint test."""

import psycopg
import pytest

from energyflow.db import connect


@pytest.fixture
def warehouse():
    with connect() as db:
        if not db.execute("SELECT to_regclass('mart.market_hourly')").fetchone()[0]:
            pytest.skip("Run the Phase 4 warehouse loader first")
        yield db
        db.rollback()


@pytest.mark.historical
def test_delivery_calendar(warehouse):
    assert warehouse.execute("""
        SELECT count(*), count(distinct delivery_date), min(delivery_date), max(delivery_date)
        FROM mart.hourly
    """).fetchone()[:2] == (52608, 2192)
    assert warehouse.execute("""
        SELECT hours,count(*) FROM (
            SELECT delivery_date,count(*) hours FROM mart.hourly GROUP BY delivery_date
        ) days GROUP BY hours ORDER BY hours
    """).fetchall() == [(23, 6), (24, 2180), (25, 6)]


@pytest.mark.historical
def test_price_duration(warehouse):
    assert warehouse.execute("""
        SELECT sum(minutes),count(*) FILTER(WHERE minutes=15),
               sum(minutes) FILTER(WHERE price_eur_mwh < 0)
        FROM dw.fact_price
    """).fetchone() == (
        52608 * 60,
        8836,
        round((298 + 139 + 69 + 301 + 457 + 574.75) * 60),
    )


@pytest.mark.historical
def test_source_flags(warehouse):
    assert warehouse.execute("""
        SELECT (SELECT count(*) FROM dw.fact_generation WHERE zero_filled),
               (SELECT count(*) FROM dw.fact_load WHERE residual_derived),
               (SELECT count(*) FROM mart.hourly WHERE reported_net_export_mwh IS NULL)
    """).fetchone() == (67342, 3, 7562)


@pytest.mark.historical
def test_constraints(warehouse):
    with pytest.raises(psycopg.errors.ForeignKeyViolation), warehouse.transaction():
        warehouse.execute(
            "INSERT INTO dw.fact_price VALUES ('1900-01-01 00:00+00',0,60)"
        )
    with pytest.raises(psycopg.errors.UniqueViolation), warehouse.transaction():
        warehouse.execute("INSERT INTO dw.fact_load SELECT * FROM dw.fact_load LIMIT 1")
    assert (
        warehouse.execute("SELECT count(*) FROM dw.fact_load").fetchone()[0] == 210432
    )


def test_snapshot_boundaries(tmp_path, monkeypatch):
    import pandas as pd

    from energyflow import warehouse as loader

    monkeypatch.setattr(loader, "OUT", tmp_path)
    monkeypatch.setattr(loader, "FILES", ["prices"])
    folder = tmp_path / "prices"
    folder.mkdir()
    target = folder / "2020.parquet"
    frame = pd.DataFrame(
        {"start_utc": pd.to_datetime(["2019-12-31T23:00:00Z"]), "price": [1.0]}
    )
    frame.to_parquet(target)
    digest, _ = loader.snapshot(2020)
    frame["price"] = 2.0
    frame.to_parquet(target)
    assert loader.snapshot(2020)[0] != digest
    frame["start_utc"] = pd.Timestamp("2020-12-31T23:00Z")
    frame.to_parquet(target)
    with pytest.raises(ValueError, match="outside"):
        loader.snapshot(2020)
