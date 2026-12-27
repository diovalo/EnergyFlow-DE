import csv

import pytest

from energyflow.warehouse import ROOT, connect

pytestmark = pytest.mark.historical


@pytest.fixture
def sql():
    with connect() as db:
        if not db.execute("SELECT to_regclass('analytics.source_hour')").fetchone()[0]:
            pytest.skip("Run Phase 5 first")
        yield db


def test_annual(sql):
    actual = sql.execute("""SELECT delivery_year,hours,generation_twh,grid_load_twh,renewable_pct,
        mean_eur_mwh,negative_hours,incomplete_trade_hours FROM analytics.annual ORDER BY 1""").fetchall()
    with (ROOT / "docs/hourly_checks.csv").open() as f:
        baseline = list(csv.reader(f))[1:]
    assert len(actual) == len(baseline) == 6
    for row, ref in zip(actual, baseline, strict=True):
        assert list(map(float, row)) == pytest.approx(
            list(map(float, ref[:8])), abs=0.000051, rel=0
        )


def test_native_prices(sql):
    assert sql.execute("""SELECT (SELECT sum(hours)*60 FROM analytics.negative_events)
        = (SELECT sum(minutes) FROM dw.fact_price WHERE price_eur_mwh<0)""").fetchone()[
        0
    ]
    assert (
        sql.execute("""SELECT count(*) FROM analytics.negative_events n
        JOIN analytics.negative_events m ON n.end_utc=m.start_utc""").fetchone()[0]
        == 0
    )
    assert sql.execute("""SELECT bool_and(abs(p-v)<0.00001) FROM (
       SELECT date_trunc('hour',start_utc,'UTC') AS h,sum(spot_value_eur) AS v
       FROM analytics.source_hour WHERE technology='photovoltaics' GROUP BY 1
    ) a JOIN (
       SELECT date_trunc('hour',g.start_utc,'UTC') AS h,sum(g.generation_mwh*f.price_eur_mwh) AS p
       FROM dw.fact_generation g JOIN dw.fact_price f ON f.start_utc=CASE
         WHEN g.start_utc < TIMESTAMPTZ '2025-09-30 22:00:00+00' THEN date_trunc('hour',g.start_utc,'UTC')
         ELSE g.start_utc END WHERE technology='photovoltaics' GROUP BY 1
    ) b USING(h)""").fetchone()[0]


def test_coverage(sql):
    assert sql.execute(
        """SELECT count(*),sum(hours) FROM analytics.demand"""
    ).fetchone() == (144, 52608)
    assert (
        sql.execute("""SELECT count(*) FROM analytics.exchange WHERE
        (net_export_gwh IS NULL)<>(observed_quarters<quarters)""").fetchone()[0]
        == 0
    )
    assert sql.execute(
        """SELECT count(*),sum(hours) FROM analytics.monthly"""
    ).fetchone() == (72, 52608)
    assert (
        sql.execute(
            """SELECT count(*) FROM analytics.daily WHERE history_days<30 AND price_z IS NOT NULL"""
        ).fetchone()[0]
        == 0
    )
    assert (
        sql.execute(
            """SELECT max(abs(s-100)) FROM (SELECT sum(share_pct) s FROM analytics.mix GROUP BY delivery_year) a"""
        ).fetchone()[0]
        < 0.00001
    )
