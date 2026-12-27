"""Small rollback-only SQL examples that also work on the populated warehouse."""

import pytest

from energyflow.warehouse import ROOT, connect

pytestmark = pytest.mark.postgres


def test_schema_contract():
    with connect() as db:
        applied = db.execute(
            "select name from audit.migrations order by name"
        ).fetchall()
        assert [r[0] for r in applied] == sorted(
            p.name for p in (ROOT / "database/migrations").glob("*.sql")
        )
        assert db.execute(
            "select count(*),count(*) filter(where renewable) from dw.dim_technology"
        ).fetchone() == (12, 6)
        assert db.execute("select count(*) from dw.dim_partner").fetchone() == (11,)
        for name in (
            "analytics.monthly",
            "analytics.phaseout",
            "quality.history",
            "mart.hourly",
        ):
            assert db.execute("select to_regclass(%s)", (name,)).fetchone()[0]


def test_trade_balance_and_missing_pair():
    with connect() as db, db.transaction(force_rollback=True):
        db.execute("INSERT INTO dw.dim_date VALUES ('2030-01-01',2030,1,1,2)")
        db.execute(
            "INSERT INTO dw.dim_interval VALUES ('2030-01-01 00:00+00','2030-01-01',1,0,1)"
        )
        db.execute("""INSERT INTO dw.fact_trade(start_utc,partner,export_mwh,import_mwh)
            VALUES ('2030-01-01 00:00+00','AT',12.25,15.75),
                   ('2030-01-01 00:00+00','BE',NULL,NULL)""")
        assert db.execute("""SELECT net_export_mwh FROM dw.fact_trade
            WHERE start_utc='2030-01-01 00:00+00' ORDER BY partner""").fetchall() == [
            (-3.5,),
            (None,),
        ]
