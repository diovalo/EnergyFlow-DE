import pytest

from energyflow import db


def test_local_configuration(monkeypatch):
    monkeypatch.setattr(db, "dotenv_values", lambda path: {})
    monkeypatch.setenv("ENERGYFLOW_PASSWORD", "test-only")
    monkeypatch.delenv("ENERGYFLOW_PORT", raising=False)
    monkeypatch.setattr(db.psycopg, "connect", lambda **kwargs: kwargs)
    options = db.connect()
    assert options["host"] == "127.0.0.1"
    assert options["port"] == 5432


@pytest.mark.postgres
def test_database_round_trip():
    with db.connect() as conn:
        assert conn.execute(
            "SELECT current_database(), current_user, current_setting('TimeZone'), "
            "current_setting('is_superuser')"
        ).fetchone() == ("energyflow", "energyflow_app", "UTC", "off")
        conn.execute("CREATE TEMP TABLE probe (mwh numeric)")
        conn.execute("INSERT INTO probe VALUES (12.5), (7.5)")
        assert conn.execute("SELECT sum(mwh) FROM probe").fetchone()[0] == 20
        conn.rollback()
        assert conn.execute("SELECT to_regclass('pg_temp.probe')").fetchone()[0] is None
