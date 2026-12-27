"""Exercise migrations and database tests in a disposable Compose project."""

import os
import subprocess
import sys
from pathlib import Path
from secrets import token_hex

ROOT = Path(__file__).resolve().parents[1]


def main():
    project = "energyflow-ci-" + token_hex(8)
    env = dict(os.environ)
    env.update(
        POSTGRES_PASSWORD=token_hex(32),
        ENERGYFLOW_PASSWORD=token_hex(32),
        ENERGYFLOW_PORT="0",
        COMPOSE_DISABLE_ENV_FILE="1",
    )
    compose = ["docker", "compose", "-f", "compose.yaml", "-p", project]

    def run(*args, capture=False):
        return subprocess.run(
            args,
            cwd=ROOT,
            env=env,
            check=True,
            text=True,
            stdout=subprocess.PIPE if capture else None,
        ).stdout

    try:
        run(*compose, "up", "-d", "--wait", "--wait-timeout", "90", "db")
        address = run(*compose, "port", "db", "5432", capture=True).strip()
        host, port = address.rsplit(":", 1)
        if host != "127.0.0.1" or not 1 <= int(port) <= 65535:
            raise RuntimeError("Expected an isolated loopback port")
        env["ENERGYFLOW_PORT"] = port
        run(
            sys.executable,
            "-c",
            "from energyflow.warehouse import connect,migrate\n"
            "with connect() as db:\n    migrate(db)\n    migrate(db)",
        )
        run(sys.executable, "-m", "pytest", "-q", "-m", "postgres")
    finally:
        run(*compose, "down", "--volumes")


if __name__ == "__main__":
    main()
