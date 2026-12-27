import importlib
from pathlib import Path


def test_delivery_contents(monkeypatch):
    root = Path(__file__).resolve().parents[1]
    monkeypatch.syspath_prepend(str(root / "scripts"))
    package = importlib.import_module("package_source")
    paths = {p.as_posix() for p in package.sources(root)}
    assert {
        "LICENSE",
        ".github/workflows/ci.yml",
        "database/init/01-role.sql",
        "powerbi/EnergyFlow.Report/StaticResources/RegisteredResources/Nord.json",
        "powerbi/EnergyFlow.SemanticModel/definition.pbism",
        "powerbi/EnergyFlow.Report/definition.pbir",
        "power_automate/EnergyFlow.robin",
        "excel/template.xlsx",
        "assets/EnergyFlow-DE.html",
        "scripts/portfolio.html.in",
        "src/energyflow/db.py",
    } <= paths
    assert "assets/portfolio.template.html" not in paths
    assert {p.name for p in (root / "database/migrations").glob("*.sql")}
    assert not any(
        p.startswith(("data/", "logs/", "excel/outputs/", ".venv/"))
        or "/.pbi/" in p
        or p == ".env"
        for p in paths
    )


def test_no_local_state_in_package(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    package = importlib.import_module("package_source")
    for name in (
        ".env",
        ".env.example",
        "logs/debug.log",
        "powerbi/test/.pbi/localSettings.json",
        "data/raw/input.csv",
        "excel/outputs/report.xlsx",
    ):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    assert list(package.sources(tmp_path)) == [Path(".env.example")]
