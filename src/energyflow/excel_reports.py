"""Additional management views and monitoring results from the same transaction."""

from decimal import Decimal

SQL = {
    "Demand": """SELECT delivery_year,month_no,avg(grid_load_mwh)/1000,max(grid_load_mwh)/1000,
avg(residual_load_mwh)/1000,avg(grid_load_mwh) filter(where band='peak')/1000,
avg(grid_load_mwh) filter(where band='off_peak')/1000,
avg(price_eur_mwh) filter(where band='peak'),avg(price_eur_mwh) filter(where band='off_peak')
FROM analytics.hours GROUP BY 1,2 ORDER BY 1,2""",
    "Weather": """WITH supply AS (
 SELECT start_utc,sum(mwh) filter(where technology in ('wind_onshore','wind_offshore')) AS wind,
 sum(mwh) filter(where technology='photovoltaics') AS solar
 FROM analytics.source_hour GROUP BY start_utc)
SELECT delivery_year,month_no,avg(sample_mean_temperature_2m_c),avg(sample_mean_wind_100m_m_s),
avg(sample_mean_solar_w_m2),sum(wind)/1e6,sum(solar)/1e6,sum(grid_load_mwh)/1e6,avg(price_eur_mwh)
FROM analytics.hours JOIN supply USING(start_utc) GROUP BY 1,2 ORDER BY 1,2""",
    "Trade": """SELECT delivery_year,country,observed_exports_gwh/1000,observed_imports_gwh/1000,
net_export_gwh/1000,observed_quarters,quarters,observed_quarters::float/quarters,partner
FROM analytics.exchange ORDER BY delivery_year,partner""",
    "Crisis": """SELECT month_no,price_2021,price_2022,price_2023,increase_eur_mwh,
increase_pct/100,volatility_2022,price_rank FROM analytics.crisis ORDER BY month_no""",
    "Closure": """SELECT initcap(period),first_day::text,last_day::text,hours,nuclear_twh,
generation_twh,renewable_pct/100,mean_price FROM analytics.phaseout ORDER BY first_day""",
    "Checks": """SELECT replace(rule,'_',' '),category,status,issues FROM quality.latest ORDER BY
case status when 'fail' then 0 when 'warn' then 1 else 2 end,rule""",
    "History": """SELECT id,status,completeness_pct/100,consistency_pct/100,warnings,failures
FROM quality.history WHERE status IN ('pass','warn','fail') ORDER BY id""",
}


def observations(db, years, months):
    data = {
        name: [
            tuple(float(x) if isinstance(x, Decimal) else x for x in row)
            for row in db.execute(sql)
        ]
        for name, sql in SQL.items()
    }
    for name in ("Demand", "Weather"):
        if [r[:2] for r in data[name]] != [(y, m) for y in years for m in range(1, 13)]:
            raise ValueError(f"Incomplete {name} series")
        data[name] = [(y, months[m - 1], *rest) for y, m, *rest in data[name]]
    codes = sorted({r[-1] for r in data["Trade"]})
    if len(codes) != 11 or [(r[0], r[-1]) for r in data["Trade"]] != [
        (y, c) for y in years for c in codes
    ]:
        raise ValueError("Incomplete country series")
    for row in data["Trade"]:
        if (row[4] is None) != (row[5] != row[6]):
            raise ValueError("Invalid trade coverage")
    if [r[0] for r in data["Crisis"]] != list(range(1, 13)) or len(
        data["Closure"]
    ) != 2:
        raise ValueError("Missing historical comparison")
    data["Crisis"] = [(months[m - 1], *rest) for m, *rest in data["Crisis"]]
    if not data["Checks"] or not data["History"]:
        raise ValueError("Run energyflow.quality first")
    return data


def categories(rows):
    results = []
    for category in sorted({r[1] for r in rows}):
        statuses = [r[2] for r in rows if r[1] == category]
        counts = [statuses.count(x) for x in ("pass", "warn", "fail")]
        if sum(counts) != len(statuses):
            raise ValueError("Unknown rule status")
        results.append((category.title(), len(statuses), *counts))
    if len(results) > 8:
        raise ValueError("Expand quality dashboard for additional categories")
    return results
