"""Generate and validate the desktop management pack from one read-only snapshot."""

import argparse
from math import isclose
from pathlib import Path
from tempfile import TemporaryDirectory

from energyflow.db import connect
from energyflow.excel_reports import categories, observations

NOTES = {
    "Demand": "Peak hours run from 08:00 to 20:00 on weekdays, Berlin time. Peak and off-peak loads are period averages.",
    "Renewables": "Capture rate divides output-weighted price by market price. Spot value excludes subsidies, contract terms and operating costs.",
    "Weather": "Ten city grid points receive equal weight. Wind speed is measured at 100 m. Radiation is the hourly mean at the surface.",
    "Trade": "Intervals last 15 minutes. Net exports are blank for incomplete partners. A negative balance indicates net imports.",
    "Crisis": "Changes compare 2022 with 2021. Rank covers all 72 months. The two windows do not isolate the effect of plant closures.",
    "Quality": "Up to five recent runs appear newest first. Each rule has its own population, so issue counts are not additive.",
}
REPORTS = [
    "Executive",
    "Generation",
    "Demand",
    "Prices",
    "Renewables",
    "Weather",
    "Trade",
    "Crisis",
    "Quality",
    "Monthly",
]
BASE = [
    "Executive",
    "Monthly",
    "Generation",
    "Prices",
    "Pivots",
    "AnnualData",
    "MonthlyData",
    "MixData",
]

HOME = Path(__file__).resolve().parents[2] / "excel"
OUTPUT = HOME / "outputs" / "01a2b4bb-b767-7da3-aeb9-d6a57be1382b"
YEARS = tuple(range(2020, 2026))
MONTHS = [
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
]
TECH = [
    "wind_onshore",
    "photovoltaics",
    "wind_offshore",
    "biomass",
    "hydropower",
    "other_renewable",
    "lignite",
    "fossil_gas",
    "hard_coal",
    "hydro_pumped_storage",
    "other_conventional",
    "nuclear",
]
QUERIES = (
    """SELECT delivery_year,generation_twh,grid_load_twh,renewable_pct/100.0,
        mean_eur_mwh,volatility_eur_mwh,negative_hours,hours
        FROM analytics.annual ORDER BY delivery_year""",
    """SELECT extract(year from month_start)::int,extract(month from month_start)::int,
        generation_gwh/1000.0,load_gwh/1000.0,renewable_pct/100.0,mean_eur_mwh,
        negative_hours,min_hourly_price,max_hourly_price,volatility_eur_mwh,hours
        FROM analytics.monthly ORDER BY month_start""",
    """SELECT delivery_year,technology,mwh/1000000.0,share_pct/100.0,capture_price,
        market_price,capture_rate_pct/100.0,capture_spread_eur_mwh FROM analytics.mix""",
)


def snapshot():
    with connect() as db:
        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        annual, months, mix = [db.execute(q).fetchall() for q in QUERIES]
        extra = observations(db, YEARS, MONTHS)
    if [r[0] for r in annual] != list(YEARS) or [r[:2] for r in months] != [
        (y, m) for y in YEARS for m in range(1, 13)
    ]:
        raise ValueError("Expected complete annual and monthly history")
    mix.sort(key=lambda r: (r[0], TECH.index(r[1])))
    if [r[:2] for r in mix] != [(y, t) for y in YEARS for t in TECH]:
        raise ValueError("Missing or repeated technology")

    def numbers(row):
        return tuple(float(x) if x is not None else "n.a." for x in row)

    data = (
        [numbers(r) for r in annual],
        [(y, MONTHS[m - 1], *numbers(rest)) for y, m, *rest in months],
        [(y, t.replace("_", " ").title(), *numbers(rest)) for y, t, *rest in mix],
    )
    reconcile(*data)
    return data, extra


def check(actual, expected):
    if len(actual) != len(expected):
        raise ValueError("Unexpected report width")
    for a, b in zip(actual, expected, strict=True):
        if a != b and not (
            isinstance(a, (float, int))
            and isinstance(b, (float, int))
            and isclose(a, b, abs_tol=1e-7)
        ):
            raise ValueError(f"Report mismatch {a!r} vs {b!r}")


def reconcile(annual, months, mix):
    for i, (year, output, load, share, mean, sd, negative, hours) in enumerate(annual):
        block = slice(i * 12, i * 12 + 12)
        m = months[block]
        g = mix[block]
        check(
            [
                sum(r[2] for r in m),
                sum(r[3] for r in m),
                sum(r[6] for r in m),
                sum(r[10] for r in m),
                sum(r[5] * r[10] for r in m) / hours,
                sum(r[2] for r in g),
                sum(r[2] for r in g[:6]) / output,
            ],
            [output, load, negative, hours, mean, output, share],
        )


TEAL = 0x787E00
NAVY = 0x4B3615
ORANGE = 0x3D87EC


def chart(sheet, box, title, labels, series, kind=51):
    area = sheet.Range(box)
    obj = sheet.ChartObjects().Add(area.Left, area.Top, area.Width, area.Height)
    c = obj.Chart
    c.ChartType = kind
    while c.SeriesCollection().Count:
        c.SeriesCollection(1).Delete()
    for name, address, color in series:
        line = c.SeriesCollection().NewSeries()
        line.Name = name
        line.Values = sheet.Range(address)
        line.XValues = sheet.Range(labels)
        if kind == 4:
            line.Format.Line.ForeColor.RGB = color
            line.Format.Line.Weight = 2.5
        else:
            line.Format.Fill.ForeColor.RGB = color
    c.HasLegend = len(series) > 1
    if c.HasLegend:
        c.Legend.Position = -4107
    c.HasTitle = True
    c.ChartTitle.Text = title
    c.ChartTitle.Font.Size = 12
    c.ChartTitle.Font.Color = NAVY
    c.Axes(2).TickLabels.NumberFormat = "0"
    if kind == 51:
        c.Axes(2).MinimumScale = 0
    c.Axes(1).TickLabelPosition = -4134
    c.Axes(1).TickLabelSpacing = 1
    c.ChartArea.Format.Line.Visible = 0


def pivot(book, src, rows, label, place, title):
    sheet = book.Worksheets("Pivots")
    cache = book.PivotCaches().Create(1, f"'{src}'!R5C2:R77C{rows}")
    table = cache.CreatePivotTable(sheet.Range(place), title)
    table.PivotFields(label).Orientation = 1
    table.PivotFields("Year").Orientation = 2
    field = table.AddDataField(
        table.PivotFields(book.Worksheets(src).Range("D5").Value2),
        "Output (TWh)",
        -4157,
    )
    field.NumberFormat = "0.00"
    table.TableStyle2 = "PivotStyleMedium9"
    if not table.RefreshTable():
        raise ValueError(title)


def decorate(book, data):
    data, extra = data
    main, monthly, green, prices, pivots, years, months, mix = [
        book.Worksheets(i) for i in BASE
    ]
    for s, area, values in zip(
        (years, months, mix), ("B6:I11", "B6:L77", "B6:I77"), data, strict=True
    ):
        s.Range(area).Value2 = tuple(values)
        s.Range(area).NumberFormat = "#,##0.00"
        s.Range("B6:B77").NumberFormat = "0"
        s.Range("B5:L5").RowHeight = 36
        s.Range("B5:L5").Font.Bold = True
        s.Range("B:L").ColumnWidth = 16
    mix.Range("C:C").ColumnWidth = 30
    months.Range("F6:F77").NumberFormat = "0.00%"
    for s in (years, mix):
        s.Range("E6:E77").NumberFormat = "0.00%"
    mix.Range("H6:H77").NumberFormat = "0.00%"
    years.Hyperlinks.Add(
        years.Range("B14"),
        "https://www.smard.de/en/datennutzung",
        "",
        "SMARD",
        "Bundesnetzagentur | SMARD.de · CC BY 4.0",
    )
    main.Range("B6").Validation.Add(3, 1, 1, ",".join(map(str, YEARS)))
    main.Range("B6").Validation.IgnoreBlank = False
    main.Range("B6").Validation.ShowError = True
    book.Application.CalculateFullRebuild()
    pivot(book, "MonthlyData", 12, "Month", "B5", "MonthlyOutput")
    pivot(book, "MixData", 9, "Technology", "B24", "TechnologyOutput")
    pivots.Range("B:J").ColumnWidth = 16
    pivots.Range("B:B").ColumnWidth = 30
    book.RefreshAll()
    for s, end, note in [
        *((book.Worksheets(name), 17, note) for name, note in NOTES.items()),
        (
            main,
            15,
            "Price SD measures the spread of hourly prices. Negative hours count delivery minutes below €0/MWh divided by 60.",
        ),
        (
            monthly,
            17,
            "Load less output compares grid load with domestic generation. It does not measure cross-border flows.",
        ),
        (
            green,
            17,
            "Capture price weights hourly prices by output. Spread equals capture price less market price. No output means no capture price.",
        ),
        (
            prices,
            17,
            "Minimum, maximum and standard deviation use hourly prices. Negative share measures the fraction of delivery time below zero.",
        ),
    ]:
        s.Range("B2:I2").Borders(9).Color = TEAL
        s.Range("B2:I2").Borders(9).Weight = 3
        s.Range("B5:I17").VerticalAlignment = -4108
        s.Range("C6:I17").NumberFormat = "#,##0.00"
        s.Range("I6:I17").NumberFormat = "#,##0"
        s.Range("B6:B17").HorizontalAlignment = -4108
        for row in range(7, end + 1, 2):
            if s.Name != "Executive" or row >= 10:
                s.Range(f"B{row}:I{row}").Interior.Color = 0xFAF6F1
        s.Range("B30").Value2 = note
        s.Range("B30").Font.Size = 10
        s.Range(
            "B31"
        ).Value2 = "Source  /  Bundesnetzagentur | SMARD.de   ·   CC BY 4.0     /     EnergyFlow DE calculations   ·   German delivery time"
        s.Range("B31").Font.Color = TEAL
        s.Range("B31").Font.Size = 9
        setup = s.PageSetup
        setup.Orientation = 2
        setup.PaperSize = 9
        setup.PrintArea = "$B$2:$I$31"
        setup.Zoom = False
        setup.FitToPagesWide = 1
        setup.FitToPagesTall = 1
        setup.CenterHorizontally = True
        setup.TopMargin = setup.BottomMargin = 24
        setup.LeftMargin = setup.RightMargin = 28
        if s.Name != "Executive":
            s.Range("I2").Font.Size = 17
            s.Range("I2").Font.Color = TEAL
            s.Range("I2").Font.Bold = True
    green.Range("C6:I17").NumberFormat = "#,##0.00"
    green.Range("B6:B17").HorizontalAlignment = -4131
    green.Range("B6:B11").Font.Color = TEAL
    green.Range("B6:B11").Font.Bold = True
    green.Range("H5").Copy(green.Range("I5"))
    green.Range("I5").Value2 = "Source group"
    green.Range("I6:I17").HorizontalAlignment = -4108
    green.Range("E6:H17").HorizontalAlignment = -4152
    main.Range("B8").HorizontalAlignment = -4131
    main.Range(
        "B8"
    ).Value2 = "Annual comparison     /     In Excel, select a year in the gold cell to update the report."
    main.Range(
        "B16"
    ).Formula = '=IF(B6=B10,"First year in the series", "Change from prior year     /     Mean price "&TEXT(F6-INDEX(F10:F15,MATCH(B6,B10:B15,0)-1),"+0.00;-0.00;0.00")&" €/MWh     •     Renewable share "&TEXT((E6-INDEX(E10:E15,MATCH(B6,B10:B15,0)-1))*100,"+0.0;-0.0;0.0")&" percentage points")'
    monthly.Range(
        "B18"
    ).Formula = '="Highest renewable share     /     "&INDEX(B6:B17,MATCH(MAX(E6:E17),E6:E17,0))&" at "&TEXT(MAX(E6:E17),"0.0%")&" of monthly generation"'
    green.Range(
        "B18"
    ).Formula = '="Wind and solar     /     "&TEXT(SUM(C6:C8),"0.0")&" TWh, or "&TEXT(SUM(D6:D8),"0.0%")&" of total generation"'
    prices.Range(
        "B18"
    ).Formula = '="Most time below zero     /     "&INDEX(B6:B17,MATCH(MAX(G6:G17),G6:G17,0))&" with "&TEXT(MAX(G6:G17),"0.00")&" negative hours"'
    for area in (
        main.Range("B16"),
        monthly.Range("B18"),
        green.Range("B18"),
        prices.Range("B18"),
    ):
        area.Font.Bold = True
        area.Font.Color = TEAL
        area.RowHeight = 25
        area.HorizontalAlignment = -4131
    green.Range("I6:I11").Value2 = "Renewable"
    green.Range("I12:I17").Value2 = "Other"
    for s, area in [
        (main, "E6:E15"),
        (green, "D6:D17"),
        (green, "G6:G17"),
        (monthly, "E6:E17"),
        (prices, "H6:H17"),
    ]:
        s.Range(area).NumberFormat = "0.0%"
    for s, area, color in [
        (main, "F10:F15", ORANGE),
        (monthly, "E6:E17", TEAL),
        (green, "D6:D17", TEAL),
        (prices, "G6:G17", ORANGE),
    ]:
        bar = s.Range(area).FormatConditions.AddDatabar()
        bar.BarColor.Color = color
    chart(
        main,
        "B17:E29",
        "Output and grid load (TWh)",
        "B10:B15",
        [("Output", "C10:C15", TEAL), ("Load", "D10:D15", NAVY)],
    )
    chart(
        main,
        "F17:I29",
        "Mean day-ahead price (€/MWh)",
        "B10:B15",
        [("Price", "F10:F15", ORANGE)],
        4,
    )
    chart(
        monthly,
        "B19:I29",
        "Monthly grid load and output (TWh)",
        "B6:B17",
        [("Load", "D6:D17", NAVY), ("Output", "C6:C17", TEAL)],
    )
    chart(
        green,
        "B19:I29",
        "Renewable output by source (TWh)",
        "B6:B11",
        [("Output", "C6:C11", TEAL)],
        57,
    )
    chart(
        prices,
        "B19:I29",
        "Price and volatility (€/MWh)",
        "B6:B17",
        [("Mean", "C6:C17", NAVY), ("Standard deviation", "F6:F17", ORANGE)],
        4,
    )
    populate(book, extra)
    main.Activate()


def block(addr, rows):
    return (
        f"{addr}:{chr(ord(addr[0]) + len(rows[0]) - 1)}{int(addr[1:]) + len(rows) - 1}"
    )


def populate(book, extra):
    def write(sheet, addr, rows):
        sheet.Range(block(addr, rows)).Value2 = tuple(rows)

    for name in ("Demand", "Weather", "Trade", "Checks", "History"):
        sheet = book.Worksheets(
            name + "Data" if name in ("Demand", "Weather", "Trade") else name
        )
        sheet.Range("B:J").ColumnWidth = 18
        sheet.Range("B3").Value2 = (
            "ENERGYFLOW DE     /     " + name.upper() + "     /     SOURCE DATA"
        )
        write(sheet, "B6", extra[name])
        if name in ("Demand", "Weather", "Trade"):
            sheet.Range("D6:J77").NumberFormat = "#,##0.00"
    book.Worksheets("TradeData").Range("G6:H71").NumberFormat = "#,##0"
    book.Worksheets("TradeData").Range("I6:I71").NumberFormat = "0.0%"
    book.Worksheets("History").Range("D:E").NumberFormat = "0.0000%"
    checks = book.Worksheets("Checks")
    checks.Range("B:B").ColumnWidth = 56
    checks.Range("C:C").ColumnWidth = 24
    checks.Range("E6:E500").NumberFormat = "#,##0"
    for i, r in enumerate(extra["Checks"], 6):
        if r[2] != "pass":
            checks.Range(f"B{i}:E{i}").Interior.Color = 0xAFE4FF
    demand, value, weather, trade, crisis, quality = [book.Worksheets(n) for n in NOTES]
    for s in (demand, value, weather, trade, crisis, quality):
        s.Range("C6:I17").NumberFormat = "#,##0.00"
        s.Range("B18").Font.Color = TEAL
        s.Range("B18").Font.Bold = True
        s.Range("B18").RowHeight = 24
    demand.Range(
        "B18"
    ).Formula = '="Highest hourly load     /     "&INDEX(B6:B17,MATCH(MAX(D6:D17),D6:D17,0))&" at "&TEXT(MAX(D6:D17),"0.00")&" GW"'
    chart(
        demand,
        "B19:I29",
        "Average demand by delivery period (GW)",
        "B6:B17",
        [
            ("Peak", "F6:F17", NAVY),
            ("Off-peak", "G6:G17", TEAL),
            ("Residual", "E6:E17", ORANGE),
        ],
        4,
    )
    value.Range("B:B").ColumnWidth = 24
    value.Range("D6:D11").NumberFormat = value.Range("G6:G11").NumberFormat = "0.0%"
    value.Range("B6:B11").HorizontalAlignment = -4131
    value.Range("B12:I12").Interior.Color = 0xEFF3DD
    value.Range("B12").Value2 = "All renewables"
    value.Range("C12:I12").Formula = (
        (
            "=SUM(C6:C11)",
            "=SUM(D6:D11)",
            "=I12/C12",
            "=F6",
            "=E12/F12",
            "=E12-F12",
            "=SUM(I6:I11)",
        ),
    )
    value.Range("G12").NumberFormat = value.Range("D12").NumberFormat = "0.0%"
    value.Range("B12:I12").Font.Bold = True
    value.Range(
        "B14"
    ).Formula = '="Revenue at spot prices     /     €"&TEXT(I12/1000,"0.00")&" billion across six renewable sources"'
    value.Range("B14").Font.Color = TEAL
    value.Range("B14").HorizontalAlignment = -4131
    value.Range("B14").Font.Bold = True
    chart(
        value,
        "B16:I29",
        "Capture price versus market average (€/MWh)",
        "B6:B11",
        [("Capture", "E6:E11", TEAL), ("Market", "F6:F11", NAVY)],
    )
    weather.Range(
        "B18"
    ).Formula = '="Wind and solar output     /     "&TEXT(SUM(F6:G17),"0.0")&" TWh"'
    weather.Range(
        "B31"
    ).Value2 = "SMARD.de and Open-Meteo  ·  CC BY 4.0  /  Contains modified Copernicus Climate Change Service information (ERA5, ECMWF)."
    chart(
        weather, "B19:E29", "Temperature (°C)", "B6:B17", [("Air", "C6:C17", ORANGE)], 4
    )
    chart(
        weather,
        "F19:I29",
        "Generation (TWh)",
        "B6:B17",
        [("Wind", "F6:F17", NAVY), ("Solar", "G6:G17", ORANGE)],
        4,
    )
    trade.Range("B:B").ColumnWidth = 21
    trade.Range("F6:G16").NumberFormat = "#,##0"
    trade.Range("H6:H16").NumberFormat = "0.00%"
    trade.Range("I6:I16").HorizontalAlignment = -4108
    trade.Range("B6:B16").HorizontalAlignment = -4131
    trade.Range(
        "B18"
    ).Formula = '="Fully reported partners     /     "&COUNT(E6:E16)&" of 11     •     Observed exports "&TEXT(SUM(C6:C16),"0.00")&" TWh     •     Imports "&TEXT(SUM(D6:D16),"0.00")&" TWh"'
    chart(
        trade,
        "B19:I29",
        "Observed flows by partner (TWh)",
        "I6:I16",
        [("Exports", "C6:C16", TEAL), ("Imports", "D6:D16", NAVY)],
    )
    write(crisis, "B6", extra["Crisis"])
    crisis.Range("C27:D28").NumberFormat = "@"
    write(crisis, "B27", extra["Closure"])
    crisis.Range("E27:E28").NumberFormat = "#,##0"
    crisis.Range("F27:I28").NumberFormat = "0.00"
    crisis.Range("H27:H28").NumberFormat = crisis.Range("G6:G17").NumberFormat = "0.0%"
    crisis.Range("I6:I17").NumberFormat = "0"
    crisis.Range(
        "B3"
    ).Value2 = (
        "ENERGYFLOW DE     /     2021–2023 PRICES     /     FIXED HISTORICAL COMPARISON"
    )
    crisis.Range(
        "B25"
    ).Value2 = "Twelve months before and after the nuclear exit on 16 April 2023"
    crisis.Range("B25").Font.Bold = True
    chart(
        crisis,
        "B18:I24",
        "Monthly price (€/MWh)",
        "B6:B17",
        [
            ("2021", "C6:C17", TEAL),
            ("2022", "D6:D17", ORANGE),
            ("2023", "E6:E17", NAVY),
        ],
        4,
    )
    quality.Range(
        "B3"
    ).Value2 = (
        "ENERGYFLOW DE     /     LATEST RULE RESULTS AND COMPLETED MONITORING RUNS"
    )
    quality.Range("B:B").ColumnWidth = 22
    quality.Range("B6:B17").HorizontalAlignment = -4131
    quality.Range("C6:G29").NumberFormat = "0"
    summary = categories(extra["Checks"])
    write(quality, "B6", summary)
    quality.Range("B14").Value2 = "All rules"
    quality.Range("C14:F14").Formula = (
        tuple(f"=SUM({col}6:{col}13)" for col in "CDEF"),
    )
    quality.Range("B14:F14").Font.Bold = True
    quality.Range("B14:F14").Interior.Color = 0xEFF3DD
    write(quality, "B17", extra["History"][-5:][::-1])
    quality.Range("B17:C21").HorizontalAlignment = -4108
    quality.Range(
        "B23"
    ).Value2 = "Latest exceptions     /     First five rules with failures or warnings"
    quality.Range("B23").Font.Bold = True
    quality.Range("B23").Font.Color = TEAL
    for i, (rule, category, status, issues) in enumerate(extra["Checks"][:5], 24):
        if status == "pass":
            break
        quality.Range(f"B{i}").Value2 = rule.capitalize()
        quality.Range(f"E{i}:G{i}").Value2 = ((category.title(), status, issues),)
        quality.Range(f"E{i}:F{i}").HorizontalAlignment = -4108
        quality.Range(f"G{i}").NumberFormat = '#,##0 "issues"'
        quality.Range(f"B{i}:G{i}").Interior.Color = (
            0xFAF6F1 if i % 2 == 0 else 0xFFFFFF
        )
    quality.Range("D17:E28").NumberFormat = "0.0000%"
    quality.Range(
        "B31"
    ).Value2 = "Source  /  EnergyFlow DE warehouse monitoring     •     See Checks for individual rules and History for all runs."
    end = 5 + len(summary)
    chart(
        quality,
        "G5:I14",
        "Checks by category",
        f"B6:B{end}",
        [("Rules", f"C6:C{end}", TEAL)],
        57,
    )
    for s, addr in [
        (demand, "D6:D17"),
        (weather, "G6:G17"),
        (trade, "C6:C16"),
        (value, "G6:G11"),
        (crisis, "D6:D17"),
        (quality, "E6:E13"),
    ]:
        s.Range(addr).FormatConditions.AddDatabar().BarColor.Color = ORANGE


def validate_extra(book, extra, i, mix):
    for name, n in (("Demand", 12), ("Weather", 12), ("Trade", 11)):
        rows = book.Worksheets(name).Range(f"B6:I{5 + n}").Value2
        for row, expected in zip(rows, extra[name][i * n : (i + 1) * n], strict=True):
            check(row, ["" if x is None else x for x in expected[1:]])
    values = book.Worksheets("Renewables").Range("B6:I12").Value2
    for j, row in enumerate(values[:6]):
        item = mix[i * 12 + j]
        check(row, (*item[1:], item[2] * item[4]))
    check([values[-1][-1]], [sum(r[1] * r[3] for r in values[:6])])


def verify(book, data, year):
    data, extra = data
    for name, addr, rows in [
        ("Crisis", "B6", extra["Crisis"]),
        ("Crisis", "B27", extra["Closure"]),
        ("Quality", "B6", categories(extra["Checks"])),
        ("Quality", "B17", extra["History"][-5:][::-1]),
        ("Checks", "B6", extra["Checks"]),
        ("History", "B6", extra["History"]),
    ]:
        actual = book.Worksheets(name).Range(block(addr, rows)).Value2
        for a, b in zip(actual, rows, strict=True):
            check(a, b)
    for name in REPORTS:
        if not book.Worksheets(name).ChartObjects().Count:
            raise ValueError(f"Missing chart on {name}")
    main, monthly, green, prices, pivots = [book.Worksheets(i) for i in BASE[:5]]
    if pivots.PivotTables().Count != 2:
        raise ValueError("Pivot tables missing")
    annual, months, mix = data
    for index in (1, 2):
        totals = pivots.PivotTables(index).DataBodyRange.Value2[-1]
        check(totals[:6], [r[1] for r in annual])
    for y in [*YEARS, year]:
        main.Range("B6").Value2 = y
        book.Application.CalculateFullRebuild()
        i = YEARS.index(y)
        validate_extra(book, extra, i, mix)
        check(main.Range("B6:I6").Value2[0], annual[i])
        for summary in (
            main.Range("B16"),
            monthly.Range("B18"),
            green.Range("B18"),
            prices.Range("B18"),
        ):
            if not isinstance(summary.Value2, str):
                raise TypeError("Invalid commentary")
        for j, (m, g, p) in enumerate(
            zip(
                monthly.Range("B6:I17").Value2,
                green.Range("B6:H17").Value2,
                prices.Range("B6:I17").Value2,
                strict=True,
            )
        ):
            k = i * 12 + j
            _, name, out, load, share, mean, neg, low, high, sd, h = months[k]
            check(m, [name, out, load, share, mean, load - out, neg, h])
            check(g, mix[k][1:])
            check(p, [name, mean, low, high, sd, neg, neg / h, h])


def run(year, output=OUTPUT):
    from win32com.client import DispatchEx

    output.mkdir(parents=True, exist_ok=True)
    data = snapshot()
    with TemporaryDirectory(dir=output) as temp:
        path = Path(temp) / "EnergyFlow.xlsx"
        pdf = Path(temp) / f"EnergyFlow-{year}.pdf"
        app = DispatchEx("Excel.Application")
        book = None
        try:
            app.Visible = False
            app.DisplayAlerts = False
            app.ScreenUpdating = False
            app.AutomationSecurity = 3
            book = app.Workbooks.Open(str(HOME / "template.xlsx"), 0, True)
            decorate(book, data)
            verify(book, data, year)
            book.RemovePersonalInformation = True
            book.SaveAs(str(path), 51)
            book.Close(False)
            book = None
            book = app.Workbooks.Open(str(path), 0, True)
            check(
                book.Worksheets(1).Range("B6:I6").Value2[0],
                data[0][0][YEARS.index(year)],
            )
            verify(book, data, year)
            for i in range(len(REPORTS) + 1, book.Worksheets.Count + 1):
                book.Worksheets(i).Visible = 0
            book.ExportAsFixedFormat(0, str(pdf), 0, False, False)
            print(f"Excel {app.Version} verified 2020–2025")
        finally:
            try:
                if book is not None:
                    book.Close(False)
            finally:
                app.Quit()
        for file in (path, pdf):
            file.replace(output / file.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--year", type=int, choices=YEARS, default=2025)
    run(parser.parse_args().year)
