"""Verify the offline handoff without Office, a browser or local SQL exports."""

import json
import re
from base64 import b64decode
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"


def test_document_links():
    for path in [
        *ROOT.glob("*.md"),
        *ROOT.glob("docs/*.md"),
        ROOT / "excel/README.md",
        ROOT / "power_automate/README.md",
    ]:
        for target in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
            if "://" in target or target.startswith("#"):
                continue
            assert (path.parent / target.split("#")[0]).exists(), (path.name, target)


def test_portfolio_snapshot():
    html = (ASSETS / "EnergyFlow-DE.html").read_text(encoding="utf-8")
    values, pages = re.search(r"const data=(.+?), pages=(.+);", html).groups()
    images = re.findall(r'<img [^>]*src="(data:image/png;base64,[^"]+)"', html)
    assert not re.search(r"__[A-Z_]+__", html)
    assert all(
        f'href="#report-{i}"' in html and f'id="report-{i}"' in html
        for i in range(1, 10)
    )
    prices = json.loads(values)
    assert list(prices) == [str(y) for y in range(2020, 2026)]
    assert all(len(row) == 4 for row in prices.values())
    market, solar, _, _ = prices["2025"]
    assert solar / market * 100 == pytest.approx(51.45, abs=0.005)
    assert (market - solar) * 73.78383032 / 1000 == pytest.approx(3.20, abs=0.005)
    assert len(json.loads(pages)) == len(images) == 9
    for i, src in enumerate(images, 1):
        png = b64decode(src.removeprefix("data:image/png;base64,"), validate=True)
        assert png.startswith(b"\x89PNG")
        assert png == (ASSETS / f"screenshots/powerbi-{i}.png").read_bytes()


def test_explorer_tables():
    html = (ASSETS / "EnergyFlow-DE.html").read_text(encoding="utf-8")
    tables = json.loads(re.search(r"const db=(.+);", html).group(1))
    for row in tables["annual"]:
        year = row["delivery_year"]
        months = [m for m in tables["monthly"] if m["month_start"].startswith(year)]
        tech = [r for r in tables["mix"] if r["delivery_year"] == year]
        assert len(months) == len(tech) == 12
        assert sum(float(m["negative_hours"]) for m in months) == pytest.approx(
            float(row["negative_hours"])
        )
        for field, sources in [
            ("pv", {"photovoltaics"}),
            ("wind", {"wind_onshore", "wind_offshore"}),
        ]:
            expected = sum(float(r["mwh"]) for r in tech if r["technology"] in sources)
            assert sum(m[field] for m in months) * 1e6 == pytest.approx(expected)
        assert sum(r["delivery_year"] == year for r in tables["exchange"]) == 11
    assert len(tables["latest"]) == int(tables["history"][-1]["checks"])
    assert {r["run_id"] for r in tables["latest"]} == {tables["history"][-1]["id"]}
