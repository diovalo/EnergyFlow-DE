from pathlib import Path
from secrets import token_hex

target = Path(__file__).resolve().parents[1] / ".env"
with target.open("x", encoding="ascii") as output:
    for key in ("POSTGRES_PASSWORD", "ENERGYFLOW_PASSWORD"):
        output.write(f"{key}={token_hex(32)}\n")
    output.write("ENERGYFLOW_PORT=5432\n")
