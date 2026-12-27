from xml.etree import ElementTree
from zipfile import ZipFile

import pytest

from energyflow.excel import HOME, REPORTS, block, check, reconcile
from energyflow.excel_reports import categories


def test_template_sheet_contract():
    with ZipFile(HOME / "template.xlsx") as book:
        root = ElementTree.fromstring(book.read("xl/workbook.xml"))
        assert [s.get("name") for s in root.findall(".//{*}sheet")] == [
            *REPORTS,
            "Pivots",
            "AnnualData",
            "MonthlyData",
            "MixData",
            "DemandData",
            "WeatherData",
            "TradeData",
            "Checks",
            "History",
        ]
        for n in (1, 2, 3, 4, 5, 6, 7, 10):
            page = ElementTree.fromstring(book.read(f"xl/worksheets/sheet{n}.xml"))
            assert len(page.findall(".//{*}f")) >= 49


def test_monitoring_counts_rules_once():
    rows = [
        ("a", "sample", "pass", 0),
        ("b", "sample", "warn", 500),
        ("c", "sample", "fail", 3),
    ]
    assert categories(rows) == [("Sample", 3, 1, 1, 1)]
    assert block("B17", rows) == "B17:E19"
    with pytest.raises(ValueError, match="status"):
        categories([("a", "sample", "pending", 0)])


def test_weighted_price_and_fractional_delivery_hours():
    years = [(2025, 12, 24, 0.5, 1060 / 36, 1, 1.25, 36)]
    months = [(2025, "Jan", 1, 2, 0.5, 10, 1.25, 0, 50, 1, 4)]
    months.extend([(2025, "Feb", 1, 2, 0.5, 30, 0, 0, 50, 1, 3)] * 10)
    months.append((2025, "Dec", 1, 2, 0.5, 60, 0, 0, 60, 1, 2))

    mix = [(2025, "Source", 1)] * 12

    reconcile(years, months, mix)
    with pytest.raises(ValueError, match="mismatch"):
        reconcile(years, months, mix[:-1])


def test_blank_is_not_zero():
    with pytest.raises(ValueError, match="mismatch"):
        check([0], ["n.a."])
