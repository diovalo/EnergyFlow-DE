"""Local PostgreSQL access for EnergyFlow DE."""

import os
from pathlib import Path

import psycopg
from dotenv import dotenv_values


def connect():
    settings = {
        **dotenv_values(Path(__file__).resolve().parents[2] / ".env"),
        **os.environ,
    }
    if not settings.get("ENERGYFLOW_PASSWORD"):
        raise ValueError("ENERGYFLOW_PASSWORD is required")
    return psycopg.connect(
        host="127.0.0.1",
        port=int(settings.get("ENERGYFLOW_PORT", 5432)),
        dbname="energyflow",
        user="energyflow_app",
        password=settings["ENERGYFLOW_PASSWORD"],
        connect_timeout=5,
    )


if __name__ == "__main__":
    with connect() as db:
        print("PostgreSQL", db.execute("SHOW server_version").fetchone()[0])
