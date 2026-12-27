import json
import re
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "powerbi"
R = P / "EnergyFlow.Report/definition/pages"
M = P / "EnergyFlow.SemanticModel/definition"


def read(path):
    return json.loads(path.read_bytes())


def test_pages_and_visuals():
    pages = read(R / "pages.json")
    assert len(set(pages["pageOrder"])) == 11
    assert pages["activePageName"] == pages["pageOrder"][0]
    for i, name in enumerate(pages["pageOrder"]):
        page = read(R / name / "page.json")
        assert (page.get("visibility") == "HiddenInViewMode") == (i >= 9)
        visuals = list((R / name / "visuals").glob("*/visual.json"))
        assert len(visuals) >= (3 if i == 9 else 12)
        for visual in visuals:
            v = read(visual)
            pos = v["position"]
            assert 0 <= pos["x"] <= page["width"] - pos["width"]
            assert 0 <= pos["y"] <= page["height"] - pos["height"]
            assert v["name"] == visual.parent.name


def test_bindings():
    tables = {
        p.stem: p.read_text(encoding="utf-8-sig") for p in (M / "tables").glob("*.tmdl")
    }
    assert len(tables) == 7
    for v in R.glob("*/visuals/*/visual.json"):
        for role in read(v)["visual"].get("query", {}).get("queryState", {}).values():
            for item in role["projections"]:
                kind, field = next(iter(item["field"].items()))
                table = tables[field["Expression"]["SourceRef"]["Entity"]]
                assert re.search(
                    r"(?m)^\s*"
                    + kind.lower()
                    + r" '?"
                    + re.escape(field["Property"])
                    + r"'?(?: =|\s*$)",
                    table,
                ), v


@pytest.mark.historical
def test_snapshot():
    data = ROOT / "data/processed/powerbi"
    if not (data / "Market.csv").exists():
        pytest.skip("Generate local snapshots first")
    f = pd.read_csv(data / "Market.csv")
    assert len(f) == 52608
    assert f.Price.mean() == pytest.approx(104.250555, abs=0.00001)
    assert f.Renewable.sum() / f.Generation.sum() == pytest.approx(
        0.508597, abs=0.00001
    )
    s = pd.read_csv(data / "Supply.csv")
    assert s.Output.sum() == pytest.approx(f.Generation.sum())
    assert len(pd.read_csv(data / "Calendar.csv")) == 2192


def test_drillthrough_and_tooltip():
    pages = [read(p) for p in (R).glob("*/page.json")]
    detail = next(page for page in pages if page.get("type") == "Drillthrough")
    tip = next(page for page in pages if page.get("type") == "Tooltip")
    param = detail["pageBinding"]["parameters"][0]
    target = detail["filterConfig"]["filters"][0]
    assert param["boundFilter"] == target["name"]
    assert param["fieldExpr"] == target["field"]
    assert target["field"]["Column"]["Property"] == "Year"
    assert target["field"]["Column"]["Expression"]["SourceRef"]["Entity"] == "Calendar"
    linked = []
    for path in R.glob("*/visuals/*/visual.json"):
        objects = read(path)["visual"].get("visualContainerObjects", {})
        for binding in objects.get("visualTooltip", []):
            linked.append(binding["properties"]["section"]["expr"]["Literal"]["Value"])
    assert set(linked) == {"'" + tip["name"] + "'"}


def test_snapshot_parameter_and_calendar():
    parameters = (M / "expressions.tmdl").read_text(encoding="utf-8-sig")
    assert "expression SnapshotFolder =" in parameters
    assert "expression UseWarehouse = false" in parameters
    for path in (M / "tables").glob("*.tmdl"):
        source = path.read_text(encoding="utf-8-sig")
        assert "File.Contents(Text.TrimEnd(SnapshotFolder" in source
        assert f"{path.stem}.csv" in source
        if path.stem == "Calendar":
            assert "Date.FromText" in source
            assert re.search(r"column '?Month'?\s+dataType: dateTime", source)
        if path.stem == "Market":
            assert 'if _ = "off_peak" then "Off-peak"' in source
            assert 'if _ = "peak" then "Peak"' in source


def test_month_axes_and_card_units():
    axes = cards = footers = 0
    for path in R.glob("*/visuals/*/visual.json"):
        definition = read(path)
        visual = definition["visual"]
        objects = visual.get("objects", {})
        pos = definition["position"]
        if visual["visualType"] == "textbox" and pos["y"] >= 750:
            assert pos["height"] >= 44
            assert pos["y"] + pos["height"] <= 802
            footers += 1
        if "Category" in visual.get("query", {}).get("queryState", {}):
            for axis_name in ("categoryAxis", "valueAxis"):
                axis = objects[axis_name][0]["properties"]
                assert axis["showAxisTitle"]["expr"]["Literal"]["Value"] == "false"
        if visual["visualType"] == "card":
            labels = objects["labels"][0]["properties"]
            assert labels["labelDisplayUnits"]["expr"]["Literal"]["Value"] == "1D"
            cards += 1
        if "Calendar.Month" in json.dumps(visual.get("query", {})):
            axis = objects["categoryAxis"][0]["properties"]
            assert axis["axisType"]["expr"]["Literal"]["Value"] == "'Scalar'"
            axes += 1
    assert axes >= 12 and cards >= 36 and footers >= 9


def test_filtered_rankings_and_incomplete_trade():
    pages = read(R / "pages.json")["pageOrder"]

    def measures_on(page):
        return {
            entry["field"]["Measure"]["Property"]
            for path in (R / pages[page - 1] / "visuals").glob("*/visual.json")
            for role in read(path)["visual"]
            .get("query", {})
            .get("queryState", {})
            .values()
            for entry in role["projections"]
            if "Measure" in entry["field"]
        }

    ranking = measures_on(5)
    assert {
        "Renewable capture rate",
        "Renewable capture price",
        "Solar capture price",
    } <= ranking
    assert not ranking.intersection({"Capture rate", "Capture price"})
    assert {"Net balance card", "Net TWh"} <= measures_on(7)
    supply = (M / "tables/Supply.tmdl").read_text(encoding="utf-8-sig")
    assert 'KEEPFILTERS(Supply[Class]="Renewable")' in supply
    flows = (M / "tables/Flows.tmdl").read_text(encoding="utf-8-sig")
    assert 'IF(ISBLANK([Net TWh]), "Incomplete data"' in flows
    assert "IF([Coverage]=1,SUM(Flows[Balance])/1000)" in flows
