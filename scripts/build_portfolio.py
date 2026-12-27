"""Build the offline case study from local SQL exports and Power BI page renders."""

import csv
import json
import re
from base64 import b64encode
from collections import defaultdict
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
REPORTS = ROOT / "data/processed/reports"


def prices():
    with (REPORTS / "mix.csv").open(newline="", encoding="utf-8") as file:
        rows = {
            (int(r["delivery_year"]), r["technology"]): r for r in csv.DictReader(file)
        }
    result = {}
    for year in range(2020, 2026):
        group = [
            rows[year, tech]
            for tech in ("photovoltaics", "wind_onshore", "wind_offshore")
        ]
        result[year] = [
            float(group[0]["market_price"]),
            *[float(r["capture_price"]) for r in group],
        ]
    return result


def records(name):
    with (REPORTS.parent / f"{name}.csv").open(
        newline="", encoding="utf-8-sig"
    ) as file:
        return list(csv.DictReader(file))


def report_data():
    tables = {
        name: records("reports/" + name)
        for name in (
            "annual",
            "monthly",
            "mix",
            "demand",
            "weather",
            "exchange",
            "crisis",
            "phaseout",
        )
    }
    for name in ("latest", "history"):
        tables[name] = [
            {
                k: v
                for k, v in row.items()
                if k not in {"started_at", "finished_at", "error_type", "pipeline_id"}
            }
            for row in records("quality/" + name)
        ]
    samples = defaultdict(list)
    for row in records("powerbi/Market"):
        samples[row["Day"][:7]].append(row)
    generation = defaultdict(float)
    for row in records("powerbi/Supply"):
        tech = row["Technology"]
        if tech in ("Wind Onshore", "Wind Offshore", "Photovoltaics"):
            generation[row["Day"][:7], "pv" if tech == "Photovoltaics" else "wind"] += (
                float(row["Output"])
            )
    for month in tables["monthly"]:
        key = month["month_start"][:7]
        hours = samples[key]
        if len(hours) != int(month["hours"]):
            raise ValueError(f"Missing Power BI observations for {key}")
        for field in ("Temperature", "Wind", "Solar", "Residual"):
            month[field] = sum(float(r[field]) for r in hours) / len(hours)
        for tech in ("pv", "wind"):
            month[tech] = generation[key, tech] / 1e6
    for year in range(2020, 2026):
        y = str(year)
        for name, count in (
            ("annual", 1),
            ("weather", 1),
            ("mix", 12),
            ("exchange", 11),
            ("demand", 24),
        ):
            if sum(r["delivery_year"] == y for r in tables[name]) != count:
                raise ValueError(f"Incomplete {name} for {year}")
        if sum(r["month_start"].startswith(y) for r in tables["monthly"]) != 12:
            raise ValueError(f"Incomplete monthly data for {year}")
    return tables


def static_reports(pages, images, annual):
    """Keep useful content and ordinary links when the script cannot start."""
    links = []
    articles = []
    for i, ((title, caption), image) in enumerate(zip(pages, images, strict=True), 1):
        label = f"{i}. {escape(title)}"
        links.append(f'<a href="#report-{i}">{label}</a>')
        articles.append(
            f'<article class="box" id="report-{i}"><h2>{label}</h2>'
            f'<p>{escape(caption)}</p><img alt="{label}" src="{image}">'
            '<a href="#reports">Back to dashboard list</a></article>'
        )
    fields = {
        "generation_twh": "Generation (TWh)",
        "grid_load_twh": "Grid load (TWh)",
        "renewable_pct": "Renewables (%)",
        "mean_eur_mwh": "Price (€/MWh)",
        "negative_hours": "Negative hours",
    }
    headings = "".join(f"<th>{label}</th>" for label in fields.values())
    rows = []
    for year in annual:
        cells = "".join(
            f'<td data-label="{label}">{float(year[key]):,.2f}</td>'
            for key, label in fields.items()
        )
        rows.append(f"<tr><td>{int(year['delivery_year'])}</td>{cells}</tr>")
    return (
        '<div class="links">' + "".join(links) + "</div>"
        '<div class="box scroll"><table><thead><tr><th>Year</th>'
        + headings
        + "</tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table></div>"
        + "".join(articles)
    )


def build():
    gallery = (ROOT / "docs/gallery.md").read_text(encoding="utf-8")
    pages = re.findall(r"^## [1-9]\. (.+)\n\n([^\n]+)", gallery, re.MULTILINE)
    if len(pages) != 9:
        raise ValueError("Nine report captions required")
    images = []
    for i in range(1, 10):
        png = (ASSETS / f"screenshots/powerbi-{i}.png").read_bytes()
        images.append("data:image/png;base64," + b64encode(png).decode())
    tables = report_data()
    html = (ROOT / "scripts/portfolio.html.in").read_text(encoding="utf-8")
    html = html.replace(
        "__STATIC_REPORTS__", static_reports(pages, images, tables["annual"])
    )
    for marker, values in [
        ("__VALUES__", prices()),
        ("__PAGES__", pages),
        ("__REPORTS__", tables),
    ]:
        html = html.replace(
            marker, json.dumps(values, allow_nan=False).replace("</", "<\\/")
        )
    if re.search(r"__[A-Z_]+__", html):
        raise ValueError("Unresolved portfolio template marker")
    target = ASSETS / "EnergyFlow-DE.html"
    temp = target.with_suffix(".tmp")
    temp.write_bytes(html.encode())
    temp.replace(target)


if __name__ == "__main__":
    build()
