"""Build the EnergyFlow Desktop project and local import snapshots."""

import json
import uuid
from pathlib import Path

from energyflow.db import connect

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "powerbi"
R = P / "EnergyFlow.Report"
D = R / "definition"
S = P / "EnergyFlow.SemanticModel"
M = S / "definition"
DATA = ROOT / "data/processed/powerbi"
BASE = "https://developer.microsoft.com/json-schemas/fabric/item/"


def uid(s):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "energyflow-de/" + s))


def write(path, s):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(s + "\n", encoding="utf8")


def js(path, obj):
    write(path, json.dumps(obj, indent=2, ensure_ascii=False))


def schema(name, v):
    return {"$schema": BASE + "report/definition/" + name + "/" + v + "/schema.json"}


def ident(s):
    return uid(s).replace("-", "")[:20]


queries = {
    "Calendar": (
        "Day:d Year Month",
        """select delivery_date as "Day",delivery_year::text as "Year",to_char(delivery_date,'YYYY-MM') as "Month" from dw.dim_date""",
    ),
    "Market": (
        "Day:d Hour Band Generation:n Renewable:n Demand:n Residual:n Price:n Negative:n Temperature:n Wind:n Solar:n",
        """select delivery_date as "Day",lpad(delivery_hour::text,2,'0') as "Hour",band as "Band",generation_mwh as "Generation",renewable_mwh as "Renewable",grid_load_mwh as "Demand",residual_load_mwh as "Residual",price_eur_mwh as "Price",negative_price_minutes as "Negative",sample_mean_temperature_2m_c as "Temperature",sample_mean_wind_100m_m_s as "Wind",sample_mean_solar_w_m2 as "Solar" from analytics.hours""",
    ),
    "Supply": (
        "Day:d Technology Class Output:n ValueEUR:n",
        """select i.delivery_date as "Day",initcap(replace(s.technology,'_',' ')) as "Technology",case when renewable then 'Renewable' else 'Conventional & storage' end as "Class",sum(mwh) as "Output",sum(spot_value_eur) as "ValueEUR" from analytics.source_hour s join dw.dim_interval i using(start_utc) join dw.dim_technology using(technology) group by 1,2,3""",
    ),
    "Flows": (
        "Year Country Exports:n Imports:n Balance:n Observed:n Expected:n",
        """select delivery_year::text as "Year",country as "Country",observed_exports_gwh as "Exports",observed_imports_gwh as "Imports",net_export_gwh as "Balance",observed_quarters as "Observed",quarters as "Expected" from analytics.exchange""",
    ),
    "Closure": (
        "Period Nuclear:n Green:n Price:n",
        """select case period when 'before' then '1 Before' else '2 After' end as "Period",nuclear_twh as "Nuclear",renewable_pct as "Green",mean_price as "Price" from analytics.phaseout""",
    ),
    "Checks": (
        "Rule Category Status Issues:n",
        """select replace(rule,'_',' ') as "Rule",category as "Category",status as "Status",issues as "Issues" from quality.latest""",
    ),
    "History": (
        "Run Complete:n Consistent:n Warnings:n Failures:n",
        """select lpad(id::text,4,'0') as "Run",completeness_pct as "Complete",consistency_pct as "Consistent",warnings as "Warnings",failures as "Failures" from quality.history where status in ('pass','warn','fail')""",
    ),
}
measures = {}


def measure(table, name, expr, fmt="#,0.00"):
    measures[name] = (table, expr, fmt)


def market(name, expr, fmt="#,0.00"):
    measure("Market", name, expr, fmt)


market("Generation TWh", "SUM(Market[Generation])/1000000")
market("Demand TWh", "SUM(Market[Demand])/1000000")
market(
    "Renewable share", "DIVIDE(SUM(Market[Renewable]),SUM(Market[Generation]))", "0.0%"
)
market("Mean price", "AVERAGE(Market[Price])")
market("Peak GW", "MAX(Market[Demand])/1000")
market("Load GW", "AVERAGE(Market[Demand])/1000")
market("Residual GW", "AVERAGE(Market[Residual])/1000")
market("Negative hours", "SUM(Market[Negative])/60")
market("Price volatility", "STDEV.P(Market[Price])")
market("Highest price", "MAX(Market[Price])")
market("Price prior year", "CALCULATE([Mean price],DATEADD('Calendar'[Day],-1,YEAR))")
market("Price change", "[Mean price]-[Price prior year]")
market(
    "Price 30 days",
    "CALCULATE([Mean price],DATESINPERIOD('Calendar'[Day],MAX('Calendar'[Day]),-30,DAY))",
)
for k in ["Temperature", "Solar", "Wind"]:
    market("Mean " + k.lower(), f"AVERAGE(Market[{k}])")
for k, e in {
    "Output TWh": "SUM(Supply[Output])/1000000",
    "Capture price": "DIVIDE(SUM(Supply[ValueEUR]),SUM(Supply[Output]))",
    "Capture rate": "DIVIDE([Capture price],[Mean price])",
    "Solar TWh": """CALCULATE([Output TWh],Supply[Technology]="Photovoltaics")""",
    "Wind TWh": """CALCULATE([Output TWh],Supply[Technology] IN {"Wind Offshore","Wind Onshore"})""",
    "Nuclear TWh": """CALCULATE([Output TWh],Supply[Technology]="Nuclear")""",
}.items():
    measure("Supply", k, e, "0.0%" if k == "Capture rate" else "#,0.00")
for k, e in {
    "Export TWh": "SUM(Flows[Exports])/1000",
    "Import TWh": "SUM(Flows[Imports])/1000",
    "Coverage": "DIVIDE(SUM(Flows[Observed]),SUM(Flows[Expected]))",
    "Net TWh": "IF([Coverage]=1,SUM(Flows[Balance])/1000)",
}.items():
    measure("Flows", k, e, "0.00%" if k == "Coverage" else "#,0.00")
measure(
    "Supply",
    "Solar capture price",
    'CALCULATE([Capture price], Supply[Technology]="Photovoltaics")',
)
measure(
    "Supply",
    "Renewable capture price",
    'CALCULATE([Capture price], KEEPFILTERS(Supply[Class]="Renewable"))',
)
measure(
    "Supply",
    "Renewable capture rate",
    "DIVIDE([Renewable capture price],[Mean price])",
    "0.0%",
)
measure(
    "Flows",
    "Net balance card",
    'IF(ISBLANK([Net TWh]), "Incomplete data", FORMAT([Net TWh], "#,0.00"))',
    None,
)
for k in ["Nuclear", "Green", "Price"]:
    measure("Closure", "Window " + k.lower(), f"AVERAGE(Closure[{k}])")
measure("Checks", "Check count", "COUNTROWS(Checks)", "0")
measure("Checks", "Issue count", "SUM(Checks[Issues])", "#,0")
for k in ["Complete", "Consistent", "Warnings", "Failures"]:
    measure(
        "History",
        "Latest " + k.lower(),
        f"CALCULATE(MAX('History'[{k}]),LASTNONBLANK('History'[Run],1))",
        "0.00" if k in ["Complete", "Consistent"] else "0",
    )


def model():
    js(
        P / "EnergyFlow.pbip",
        {
            "$schema": BASE.replace("/item/", "/pbip/")
            + "pbipProperties/1.0.0/schema.json",
            "version": "1.0",
            "artifacts": [{"report": {"path": R.name}}],
            "settings": {"enableAutoRecovery": True},
        },
    )
    js(
        R / "definition.pbir",
        {
            "$schema": BASE + "report/definitionProperties/2.0.0/schema.json",
            "version": "4.0",
            "datasetReference": {"byPath": {"path": "../" + S.name}},
        },
    )
    js(
        S / "definition.pbism",
        {
            "$schema": BASE + "semanticModel/definitionProperties/1.0.0/schema.json",
            "version": "4.0",
            "settings": {},
        },
    )
    write(M / "database.tmdl", "database\n\tcompatibilityLevel: 1600")
    write(
        M / "model.tmdl",
        "model Model\n\tculture: en-US\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n\tsourceQueryCulture: en-US\n\tannotation __PBI_TimeIntelligenceEnabled = 0\n\n"
        + "\n".join(f"ref table '{t}'" for t in queries),
    )
    write(
        M / "expressions.tmdl",
        'expression UseWarehouse = false meta [IsParameterQuery=true, Type="Logical", IsParameterQueryRequired=true]\n\n'
        r'expression SnapshotFolder = "D:\EnergyFlow-DE\data\processed\powerbi" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]',
    )
    write(
        M / "relationships.tmdl",
        "\n\n".join(
            f"relationship {uid(t)}\n\tfromColumn: {t}.Day\n\ttoColumn: 'Calendar'.Day"
            for t in ("Market", "Supply")
        ),
    )
    definitions()


def snapshots(destination=DATA):
    destination.mkdir(exist_ok=True, parents=True)
    with connect() as db:
        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        for t, (spec, sql) in queries.items():
            path = destination / (t + ".csv")
            with (
                db.cursor().copy(f"COPY ({sql}) TO STDOUT WITH CSV HEADER") as stream,
                path.open("wb") as file,
            ):
                for block in stream:
                    file.write(block)


def definitions():
    for t, (spec, sql) in queries.items():
        body = [f"table '{t}'", f"\tlineageTag: {uid(t + 'table')}"]
        for name, (home, expr, fmt) in measures.items():
            if home == t:
                body.append(
                    f"\n\tmeasure '{name}' = {expr}"
                    + (f"\n\t\tformatString: {fmt}" if fmt else "")
                    + f"\n\t\tlineageTag: {uid('m' + name)}"
                )
        types = []
        for field in spec.split():
            col, _, kind = field.partition(":")
            typ, mtype = {
                "": ("string", "text"),
                "n": ("double", "number"),
                "d": ("dateTime", "date"),
            }[kind]
            if t == "Calendar" and col == "Month":
                typ = "dateTime"
            types.append('{"' + col + '", type ' + mtype + "}")
            body.append(
                f"\n\tcolumn '{col}'\n\t\tdataType: {typ}\n\t\tlineageTag: {uid(t + col)}\n\t\tsummarizeBy: none\n\t\tsourceColumn: {col}"
            )
            if t == "Calendar" and col == "Month":
                body[-1] += (
                    "\n\t\tformatString: MMM yyyy\n\n\t\tannotation UnderlyingDateTimeDataType = Date"
                )
        display_transform = {
            "Calendar": 'Table.TransformColumns(Typed, {{"Month", each Date.FromText(_ & "-01", [Format="yyyy-MM-dd", Culture="en-US"]), type date}})',
            "Market": 'Table.TransformColumns(Typed, {{"Band", each if _ = "off_peak" then "Off-peak" else if _ = "peak" then "Peak" else _, type text}})',
        }.get(t, "Typed")
        code = f'''let
    Local = Table.PromoteHeaders(Csv.Document(File.Contents(Text.TrimEnd(SnapshotFolder, {{"\\", "/"}}) & "\\{t}.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv])),
    Source = if UseWarehouse then PostgreSQL.Database("127.0.0.1:5432", "energyflow", [Query="{sql.replace('"', '""')}"]) else Local,
    Typed = Table.TransformColumnTypes(Source, {{{", ".join(types)}}}, "en-US")
in
    {display_transform}'''
        body.append(
            f"\n\tpartition '{t}' = m\n\t\tmode: import\n\t\tsource =\n"
            + "\n".join("\t\t\t" + l for l in code.splitlines())
        )
        write(M / "tables" / (t + ".tmdl"), "\n".join(body))


def lit(x):
    v = (
        ("'" + x.replace("'", "''") + "'")
        if isinstance(x, str)
        else str(x).lower()
        if isinstance(x, bool)
        else str(x) + "D"
    )
    return {"expr": {"Literal": {"Value": v}}}


def color(x):
    return {"solid": {"color": lit(x)}}


def props(**kwargs):
    return [{"properties": kwargs}]


navy = "#122D42"
teal = "#007E78"


def field(key):
    if "." in key:
        t, n = key.split(".")
        typ = "Column"
    else:
        t, n, typ = measures[key][0], key, "Measure"
    return {
        "field": {typ: {"Expression": {"SourceRef": {"Entity": t}}, "Property": n}},
        "queryRef": t + "." + n,
        "nativeQueryRef": n,
    }


def report():
    js(D / "version.json", {**schema("versionMetadata", "1.0.0"), "version": "2.0.0"})
    theme = {
        "name": "Nord",
        "dataColors": [
            teal,
            "#EC873D",
            "#4578C6",
            "#AA5587",
            "#8EB54E",
            "#615FB3",
            "#30B5C8",
            "#EEB637",
            "#5C6B7D",
            "#A65B39",
            "#78BE9D",
            "#315481",
        ],
        "background": "#FFFFFF",
        "foreground": navy,
        "tableAccent": teal,
    }
    js(R / "StaticResources/RegisteredResources/Nord.json", theme)
    js(
        D / "report.json",
        {
            **schema("report", "2.0.0"),
            "themeCollection": {
                "baseTheme": {
                    "name": "CY24SU10",
                    "reportVersionAtImport": "5.59",
                    "type": "SharedResources",
                },
                "customTheme": {
                    "name": "Nord.json",
                    "reportVersionAtImport": "5.59",
                    "type": "RegisteredResources",
                },
            },
            "resourcePackages": [
                {
                    "name": "RegisteredResources",
                    "type": "RegisteredResources",
                    "items": [
                        {
                            "name": "Nord.json",
                            "path": "Nord.json",
                            "type": "CustomTheme",
                        }
                    ],
                }
            ],
        },
    )
    pages = []

    def page(i, title, filterkey, cards, charts):
        pid = ident("page" + str(i))
        pages.append(pid)
        folder = D / "pages" / pid
        meta = {
            **schema("page", "2.0.0"),
            "name": pid,
            "displayName": f"{i:02}  {title}",
            "displayOption": "FitToPage",
            "width": 1440,
            "height": 810,
            "objects": {
                "background": props(color=color("#EDF2F5"), transparency=lit(0))
            },
        }
        if i == 10:
            meta.update(
                visibility="HiddenInViewMode",
                width=380,
                height=260,
                displayName="Market pulse",
                type="Tooltip",
                pageBinding={"name": ident("tt"), "type": "Tooltip", "parameters": []},
            )
        if i == 11:
            meta.update(
                visibility="HiddenInViewMode",
                displayName="Year detail",
                type="Drillthrough",
                pageBinding={
                    "name": ident("drill"),
                    "type": "Drillthrough",
                    "parameters": [
                        {
                            "name": ident("yr"),
                            "fieldExpr": field("Calendar.Year")["field"],
                            "boundFilter": ident("filter"),
                        }
                    ],
                },
                filterConfig={
                    "filters": [
                        {
                            "name": ident("filter"),
                            "field": field("Calendar.Year")["field"],
                            "type": "Categorical",
                            "howCreated": "Drillthrough",
                        }
                    ]
                },
            )
        js(folder / "page.json", meta)

        def visual(
            k,
            typ,
            x,
            y,
            w,
            h,
            title="",
            roles=None,
            objects=None,
            bg="#FFFFFF",
            tip=False,
        ):
            vid = ident(pid + str(k))
            container = {
                "background": props(
                    show=lit(True), color=color(bg), transparency=lit(0)
                ),
                "border": props(show=lit(True), color=color(bg), radius=lit(8)),
            }
            if title:
                container["title"] = props(
                    show=lit(True),
                    text=lit(title),
                    fontColor=color(navy),
                    fontSize=lit(12),
                    bold=lit(True),
                    alignment=lit("center") if typ == "card" else lit("left"),
                )
            if tip:
                container["visualTooltip"] = props(
                    show=lit(True), type=lit("ReportPage"), section=lit(ident("page10"))
                )
            v = {
                "visualType": typ,
                "visualContainerObjects": container,
                "drillFilterOtherVisuals": True,
            }
            if roles:
                v["query"] = {
                    "queryState": {
                        r: {"projections": [field(z) for z in keys]}
                        for r, keys in roles.items()
                    }
                }
                if "Category" in roles:
                    sortkey = (
                        roles["Y"][0]
                        if typ == "clusteredBarChart"
                        else roles["Category"][0]
                    )
                    v["query"]["sortDefinition"] = {
                        "sort": [
                            {
                                "field": field(sortkey)["field"],
                                "direction": "Descending"
                                if typ == "clusteredBarChart"
                                else "Ascending",
                            }
                        ]
                    }
            if roles and "Category" in roles:
                # Chart headings and legends already identify the metrics and units.
                category = {"showAxisTitle": lit(False)}
                if roles["Category"] == ["Calendar.Month"]:
                    category["axisType"] = lit("Scalar")
                objects = {
                    **(objects or {}),
                    "categoryAxis": props(**category),
                    "valueAxis": props(showAxisTitle=lit(False)),
                }
            if objects:
                v["objects"] = objects
            js(
                folder / "visuals" / vid / "visual.json",
                {
                    **schema("visualContainer", "2.1.0"),
                    "name": vid,
                    "position": {
                        "x": x,
                        "y": y,
                        "width": w,
                        "height": h,
                        "z": k * 1000,
                        "tabOrder": k * 1000,
                    },
                    "visual": v,
                },
            )

        def text(k, x, y, w, h, label, size, ink, bg):
            visual(
                k,
                "textbox",
                x,
                y,
                w,
                h,
                objects={
                    "general": props(
                        paragraphs=[
                            {
                                "textRuns": [
                                    {
                                        "value": label,
                                        "textStyle": {
                                            "fontSize": str(size) + "pt",
                                            "fontFamily": "Segoe UI Semibold",
                                            "color": ink,
                                        },
                                    }
                                ]
                            }
                        ]
                    )
                },
                bg=bg,
            )

        if i == 10:
            for j, (n, label) in enumerate(cards):
                visual(
                    1 + j,
                    "card",
                    8,
                    8 + 84 * j,
                    364,
                    78,
                    label,
                    {"Values": [n]},
                    {
                        "categoryLabels": props(show=lit(False)),
                        "labels": props(fontSize=lit(17), labelDisplayUnits=lit(1)),
                    },
                )
            return
        text(1, 24, 16, 243, 65, "  EnergyFlow  DE", 20, "#FFFFFF", teal)
        text(2, 280, 16, 866, 65, f"  {i:02}    /    {title}", 20, "#FFFFFF", navy)
        if filterkey:
            visual(
                3,
                "slicer",
                1160,
                16,
                256,
                65,
                roles={"Values": [filterkey]},
                objects={"data": props(mode=lit("Dropdown"))},
            )
        else:
            text(3, 1160, 16, 256, 65, "  2020   –   2025", 17, navy, "#FFFFFF")
        for j, (n, label) in enumerate(cards):
            visual(
                4 + j,
                "card",
                24 + 351 * j,
                96,
                339,
                110,
                label,
                {"Values": [n]},
                {
                    "categoryLabels": props(show=lit(False)),
                    "labels": props(
                        fontSize=lit(20 if n == "Net balance card" else 27),
                        color=color(teal if j != 2 else navy),
                        labelDisplayUnits=lit(1),
                    ),
                },
            )
        for j, (kind, axis, ys, chart_title) in enumerate(charts):
            x, y, w, h = [
                (24, 222, 826, 284),
                (864, 222, 552, 284),
                (24, 520, 690, 230),
                (728, 520, 688, 230),
            ][j]
            visual(
                8 + j,
                {
                    "L": "lineChart",
                    "C": "clusteredColumnChart",
                    "B": "clusteredBarChart",
                }[kind],
                x,
                y,
                w,
                h,
                chart_title,
                {"Category": [axis], "Y": ys},
                tip=axis.startswith("Calendar.") and i in [1, 3, 4, 6],
            )
        text(
            12,
            24,
            756,
            1392,
            46,
            notes.get(
                i,
                "DE   /   DE–LU      •      German delivery time      •      Bundesnetzagentur | SMARD.de     +     Open-Meteo   /   ERA5      •      2020–2025",
            ),
            10,
            "#425B6B",
            "#EDF2F5",
        )

    notes = {
        7: "Observed volumes only.   Net exports require complete partner coverage.     •     Commercial trade, SMARD.de",
        8: "Windows run from 16 April to 15 April around the 2023 closure.    •    Descriptive comparison only.    •    SMARD.de",
        9: "Warnings include known gaps, flagged repairs and unusual price days.    •    Completeness is a composite score.",
        11: "Delivery year detail     •     Return using the report tabs below.",
    }
    Y = "Calendar.Year"
    T = "Calendar.Month"
    H = "Market.Hour"
    G = "Supply.Technology"
    gen = ("Generation TWh", "Generation · TWh")
    load = ("Demand TWh", "Grid load · TWh")
    share = ("Renewable share", "Renewable share")
    price = ("Mean price", "Day-ahead · €/MWh")
    neg = ("Negative hours", "Negative hours")
    sol = ("Solar TWh", "Solar · TWh")
    wind = ("Wind TWh", "Wind · TWh")
    overview = [gen, load, share, price]
    page(
        1,
        "Executive overview",
        Y,
        overview,
        [
            ("L", T, ["Mean price"], "Monthly day-ahead price  /  €/MWh"),
            ("C", Y, ["Renewable share"], "Renewable share of generation"),
            ("C", Y, ["Generation TWh", "Demand TWh"], "Supply and grid load  /  TWh"),
            ("B", G, ["Output TWh"], "Generation by technology  /  TWh"),
        ],
    )
    page(
        2,
        "Generation mix",
        Y,
        [gen, sol, wind, ("Nuclear TWh", "Nuclear · TWh")],
        [
            ("B", G, ["Output TWh"], "Technology ranking  /  TWh"),
            ("C", "Supply.Class", ["Output TWh"], "Generation mix  /  TWh"),
            ("L", T, ["Solar TWh", "Wind TWh"], "Wind and solar  /  TWh"),
            ("C", Y, ["Nuclear TWh"], "Nuclear output  /  TWh"),
        ],
    )
    page(
        3,
        "Demand and seasonality",
        Y,
        [
            load,
            ("Load GW", "Average · GW"),
            ("Peak GW", "Hourly peak · GW"),
            ("Residual GW", "Residual · GW"),
        ],
        [
            ("L", H, ["Load GW", "Residual GW"], "German delivery hour  /  GW"),
            ("C", "Market.Band", ["Load GW"], "Weekday peak vs off-peak  /  GW"),
            ("L", T, ["Demand TWh"], "Seasonal grid load  /  TWh"),
            ("C", Y, ["Peak GW"], "Annual hourly peak  /  GW"),
        ],
    )
    page(
        4,
        "Wholesale prices",
        Y,
        [
            price,
            neg,
            ("Price volatility", "Volatility · €/MWh"),
            ("Highest price", "Hourly high · €/MWh"),
        ],
        [
            (
                "L",
                T,
                ["Mean price", "Price prior year"],
                "Monthly mean price vs prior year  /  €/MWh",
            ),
            ("C", Y, ["Negative hours"], "Negative price duration  /  hours"),
            ("L", H, ["Mean price"], "Mean price by delivery hour  /  €/MWh"),
            ("C", T, ["Price volatility"], "Monthly volatility  /  €/MWh"),
        ],
    )
    page(
        5,
        "Renewable value",
        Y,
        [share, ("Solar capture price", "Solar capture · €/MWh"), wind, price],
        [
            ("L", T, ["Renewable share"], "Renewable generation share"),
            ("B", G, ["Renewable capture rate"], "Capture rate by technology"),
            ("C", Y, ["Solar TWh", "Wind TWh"], "Renewable production  /  TWh"),
            ("B", G, ["Renewable capture price"], "Output-weighted price  /  €/MWh"),
        ],
    )
    page(
        6,
        "Weather and energy",
        Y,
        [
            ("Mean temperature", "Temperature · °C"),
            ("Mean wind", "100 m wind · m/s"),
            ("Mean solar", "Radiation · W/m²"),
            share,
        ],
        [
            ("L", T, ["Mean temperature"], "Ten-city temperature  /  °C"),
            ("L", T, ["Load GW"], "Grid load  /  GW"),
            ("L", T, ["Mean solar"], "Solar radiation  /  W/m²"),
            ("L", T, ["Solar TWh"], "Solar output  /  TWh"),
        ],
    )
    page(
        7,
        "Cross-border trade",
        "Flows.Year",
        [
            (k, v)
            for k, v in zip(
                ["Import TWh", "Export TWh", "Coverage", "Net balance card"],
                [
                    "Imports · TWh",
                    "Exports · TWh",
                    "Partner coverage",
                    "Net exports · TWh",
                ],
                strict=True,
            )
        ],
        [
            (
                "B",
                "Flows.Country",
                ["Import TWh", "Export TWh"],
                "Trade by partner  /  TWh",
            ),
            ("C", "Flows.Year", ["Coverage"], "Share of reported quarter-hours"),
            ("C", "Flows.Year", ["Import TWh", "Export TWh"], "Observed flows  /  TWh"),
            ("B", "Flows.Country", ["Net TWh"], "Net exports  /  TWh"),
        ],
    )
    page(
        8,
        "Energy crisis and nuclear exit",
        None,
        [price, neg, ("Nuclear TWh", "Nuclear · TWh"), share],
        [
            ("L", T, ["Mean price"], "Price across the crisis  /  €/MWh"),
            ("C", Y, ["Nuclear TWh"], "Nuclear generation  /  TWh"),
            ("C", "Closure.Period", ["Window price"], "Twelve-month price  /  €/MWh"),
            (
                "C",
                "Closure.Period",
                ["Window green"],
                "Twelve-month renewable share  /  %",
            ),
        ],
    )
    page(
        9,
        "Data quality",
        None,
        [
            ("Latest complete", "Completeness · %"),
            ("Latest consistent", "Consistency · %"),
            ("Latest warnings", "Warnings"),
            ("Latest failures", "Failures"),
        ],
        [
            ("B", "Checks.Category", ["Check count"], "Checks by category"),
            ("C", "Checks.Status", ["Check count"], "Latest status"),
            (
                "L",
                "History.Run",
                ["Latest complete", "Latest consistent"],
                "Scores by monitoring run  /  %",
            ),
            ("B", "Checks.Rule", ["Issue count"], "Observations by rule"),
        ],
    )
    page(10, "Tooltip", None, [price, share, load], [])
    page(
        11,
        "Delivery year detail",
        Y,
        overview,
        [
            ("C", T, ["Negative hours"], "Negative hours"),
            ("C", T, ["Demand TWh"], "Grid load  /  TWh"),
            ("L", T, ["Mean price"], "Price  /  €/MWh"),
            ("C", T, ["Renewable share"], "Renewable share"),
        ],
    )
    js(
        D / "pages/pages.json",
        {
            **schema("pagesMetadata", "1.0.0"),
            "pageOrder": pages,
            "activePageName": pages[0],
        },
    )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--rebuild",
        action="store_true",
        help="Overwrite generated Power BI definitions as well as snapshots",
    )
    snapshots()
    if parser.parse_args().rebuild:
        model()
        report()
