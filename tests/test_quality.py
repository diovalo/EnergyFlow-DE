import tomllib

import pytest

from energyflow import quality as dq


def test_thresholds():
    assert [dq.classify(n, 2, 4) for n in range(5)] == [
        "pass",
        "pass",
        "warn",
        "warn",
        "fail",
    ]
    with pytest.raises(ValueError):
        dq.classify(0, 5, 4)


def test_rules_configured():
    names = [r[0] for r in dq.rules()]
    cfg = tomllib.loads((dq.ROOT / "config/quality.toml").read_text())
    assert len(set(names)) == len(names)
    assert set(cfg["limits"]) <= set(names)
    for limits in cfg["limits"].values():
        assert dq.classify(0, *limits) == "pass"


@pytest.mark.postgres
def test_rejected_batch_isolated(monkeypatch):
    cfg = {"price_z": 3, "sample_limit": 2, "stale_after_hours": 168, "limits": {}}
    with dq.connect() as db:
        assert db.execute("SELECT to_regclass('quality.runs')").fetchone()[0]
        with db.transaction(force_rollback=True):
            db.execute(
                "INSERT INTO quality.runs(id,status,settings) OVERRIDING SYSTEM VALUE VALUES(-999,'running','{}')"
            )
            db.execute(
                "CREATE TEMP TABLE fixture (start_utc timestamptz,minutes int) ON COMMIT DROP"
            )
            db.execute("""INSERT INTO fixture SELECT t,60 FROM generate_series(
                '2025-10-01 01:00+00'::timestamptz,'2025-10-01 02:00+00','15 minutes') t""")
            rule = next(r for r in dq.rules() if r[0] == "price_duration")
            db.execute(
                "ALTER TABLE fixture ADD COLUMN price_eur_mwh numeric DEFAULT -10"
            )
            monkeypatch.setattr(
                dq,
                "rules",
                lambda: [(*rule[:3], rule[3].replace("dw.fact_price", "fixture"))],
            )
            assert dq.evaluate(db, -999, cfg) == "fail"
            assert db.execute(
                "SELECT issues FROM quality.results WHERE run_id=-999"
            ).fetchone() == (5,)
            assert db.execute(
                "SELECT count(*) FROM quality.samples WHERE run_id=-999"
            ).fetchone() == (2,)
        assert db.execute(
            "SELECT count(*) FROM quality.runs WHERE id=-999"
        ).fetchone() == (0,)


@pytest.mark.historical
def test_known_trade_gaps():
    with dq.connect() as db:
        if not db.execute("SELECT to_regclass('quality.trade_gaps')").fetchone()[0]:
            pytest.skip("Apply quality migrations first")
        assert db.execute(
            "SELECT count(*),sum(missing_quarters) FROM quality.trade_gaps"
        ).fetchone() == (4, 53764)
        assert db.execute(
            "SELECT count(*) FROM quality.latest WHERE rule='unexpected_trade_gap' AND issues=0"
        ).fetchone() == (1,)
