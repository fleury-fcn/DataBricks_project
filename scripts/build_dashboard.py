"""Write dashboards/taxi.lvdash.json from a short description of each chart.

The JSON format of Databricks dashboards is verbose and repeats itself. Editing this file is easier, and a
review shows what really changed. Run: python scripts/build_dashboard.py
Tables have no catalog in the queries: the bundle gives it, so dev and prod share the same dashboard.
"""

import json
from pathlib import Path

BLUE, ORANGE, GREY = "#257de0", "#f47230", "#9c9c9c"

DATASETS = {
    "totals": """
SELECT sum(trips) AS trips, sum(revenue) AS revenue, sum(revenue) / sum(trips) AS average_ticket,
       (SELECT 1 - (SELECT count(*) FROM silver.trips) / sum(n)
        FROM (SELECT DISTINCT source_month, bronze_rows AS n FROM gold.quality_by_month)) AS rejected_share
FROM gold.kpi_daily""",
    "monthly": """
SELECT to_date(date_trunc('MONTH', pickup_date)) AS month, sum(trips) / count(*) AS trips_per_day
FROM gold.kpi_daily GROUP BY 1""",
    "top_zones": """
SELECT z.zone_name, sum(d.trips) AS trips FROM gold.demand_zone_hour d
JOIN gold.dim_zone z ON z.zone_id = d.pickup_zone_id GROUP BY z.zone_name ORDER BY trips DESC LIMIT 10""",
    "week": """
SELECT concat(c.iso_weekday, ' ', left(c.weekday_name, 3)) AS weekday, d.pickup_hour,
       sum(d.trips) / count(DISTINCT d.pickup_date) AS trips_per_hour
FROM gold.demand_zone_hour d JOIN gold.dim_date c ON c.date_key = d.pickup_date GROUP BY ALL""",
    "impact": """
SELECT make_date(year, month, 1) AS month,
       CASE WHEN touches_congestion_zone THEN 'Trips touching the zone' ELSE 'All other trips' END AS trip_group,
       trips_change, speed_change, ticket_change, median_speed_mph, median_speed_mph_year_before
FROM gold.congestion_impact""",
    "quality": """
SELECT to_date(source_month || '-01') AS month, rule, rejected_share FROM gold.quality_by_month""",
    "forecast": """
SELECT p.day, s.series, sum(CASE s.series WHEN 'Observed' THEN f.trips ELSE p.predicted_trips END) AS trips
FROM ml.predictions_zone_hour p JOIN ml.features_zone_hour f USING (pickup_zone_id, day, hour)
CROSS JOIN (VALUES ('Observed'), ('Forecast')) AS s(series)
WHERE f.trips IS NOT NULL GROUP BY ALL""",
    "scores": """
SELECT CASE forecast WHEN 'model' THEN 'Our model' WHEN 'same_hour_last_week' THEN 'Same hour last week'
       ELSE 'Average of the last 4 weeks' END AS forecast, wape
FROM ml.forecast_scores WHERE scored_at = (SELECT max(scored_at) FROM ml.forecast_scores)""",
}

NUMBER = {"type": "number", "abbreviation": "compact", "decimalPlaces": {"type": "max", "places": 1}}
MONEY = {"type": "number-currency", "currencyCode": "USD", "abbreviation": "compact"}
TICKET = {"type": "number-currency", "currencyCode": "USD", "decimalPlaces": {"type": "fixed", "places": 2}}
PERCENT = {"type": "number-percent", "decimalPlaces": {"type": "fixed", "places": 1}}


def widget(name, dataset, fields, kind, version, encodings, title, note=None, **extra):
    frame = {"showTitle": True, "title": title}
    if note:
        frame |= {"showDescription": True, "description": note}
    return {
        "name": name,
        "queries": [
            {
                "name": "main_query",
                "query": {
                    "datasetName": dataset,
                    "fields": [{"name": f, "expression": f"`{f}`"} for f in fields],
                    "disaggregated": True,
                },
            }
        ],
        "spec": {"version": version, "widgetType": kind, "encodings": encodings, "frame": frame, **extra},
    }


def axis(field, kind, title, fmt=None, **scale):
    out = {"fieldName": field, "displayName": title, "scale": {"type": kind, **scale}, "axis": {"title": title}}
    if fmt:
        out["format"] = fmt
    return out


def counter(field, title, fmt):
    value = {"fieldName": field, "displayName": title, "format": fmt}
    return widget(f"kpi_{field}", "totals", [field], "counter", 2, {"value": value}, title)


def groups(field, colours):
    mappings = [{"value": value, "color": colour} for value, colour in colours.items()]
    return {"fieldName": field, "displayName": " ", "scale": {"type": "categorical", "mappings": mappings}}


def impact(field, title, note=None):
    colours = {"Trips touching the zone": BLUE, "All other trips": ORANGE}
    encodings = {
        "x": axis("month", "temporal", "Month"),
        "y": axis(field, "quantitative", "Change over one year", PERCENT),
        "color": groups("trip_group", colours),
    }
    return widget(f"impact_{field}", "impact", ["month", field, "trip_group"], "line", 3, encodings, title, note)


def text(name, *lines):
    return {"name": name, "multilineTextboxSpec": {"lines": [f"{line}\n" for line in lines]}}


def page(name, title, *rows):
    """Each row is (height, [(width, widget), ...]) on a 12-column grid."""
    layout, y = [], 0
    for height, cells in rows:
        x = 0
        for width, content in cells:
            layout.append({"widget": content, "position": {"x": x, "y": y, "width": width, "height": height}})
            x += width
        assert x == 12, f"{name}: a row is {x} columns wide"
        y += height
    return {
        "name": name,
        "displayName": title,
        "pageType": "PAGE_TYPE_CANVAS",
        "layoutVersion": "GRID_V1",
        "layout": layout,
    }


one_colour = {"mark": {"colors": [BLUE]}}
PAGES = [
    page(
        "overview",
        "Demand",
        (
            2,
            [
                (
                    12,
                    text(
                        "t1", "## New York yellow taxis", "Valid trips only. Source: NYC Taxi & Limousine Commission."
                    ),
                )
            ],
        ),
        (
            3,
            [
                (3, counter("trips", "Trips", NUMBER)),
                (3, counter("revenue", "Revenue (USD)", MONEY)),
                (3, counter("average_ticket", "Average ticket (USD)", TICKET)),
                (3, counter("rejected_share", "Source rows rejected", PERCENT)),
            ],
        ),
        (
            6,
            [
                (
                    6,
                    widget(
                        "monthly_trips",
                        "monthly",
                        ["month", "trips_per_day"],
                        "line",
                        3,
                        {
                            "x": axis("month", "temporal", "Month"),
                            "y": axis("trips_per_day", "quantitative", "Trips per day", NUMBER),
                        },
                        "Trips per day, by month",
                        **one_colour,
                    ),
                ),
                (
                    6,
                    widget(
                        "top_zones",
                        "top_zones",
                        ["zone_name", "trips"],
                        "bar",
                        3,
                        {
                            "x": axis("trips", "quantitative", "Trips", NUMBER),
                            "y": axis("zone_name", "categorical", "Pickup zone", sort={"by": "x-reversed"}),
                        },
                        "The ten busiest pickup zones",
                        **one_colour,
                    ),
                ),
            ],
        ),
        (
            6,
            [
                (
                    12,
                    widget(
                        "week",
                        "week",
                        ["pickup_hour", "weekday", "trips_per_hour"],
                        "heatmap",
                        3,
                        {
                            "x": axis("pickup_hour", "categorical", "Hour of pickup"),
                            "y": axis("weekday", "categorical", "Day"),
                            "color": {
                                "fieldName": "trips_per_hour",
                                "displayName": "Trips per hour",
                                "scale": {"type": "quantitative", "colorRamp": {"mode": "scheme", "scheme": "blues"}},
                            },
                        },
                        "When people take a taxi",
                    ),
                )
            ],
        ),
    ),
    page(
        "congestion",
        "Congestion charge",
        (
            3,
            [
                (
                    12,
                    text(
                        "t2",
                        "## What changed after 5 January 2025",
                        "Each month is compared with the same month one year before. Trips that never touch the zone "
                        "show what changed everywhere. This is a comparison, not a proof of cause.",
                    ),
                )
            ],
        ),
        (6, [(12, impact("trips_change", "Trips per day"))]),
        (
            6,
            [
                (6, impact("speed_change", "Median speed")),
                (6, impact("ticket_change", "Median amount paid", "Includes the charge itself, 0.75 USD per trip")),
            ],
        ),
    ),
    page(
        "trust",
        "Quality and forecast",
        (
            6,
            [
                (
                    12,
                    widget(
                        "quality",
                        "quality",
                        ["month", "rule", "rejected_share"],
                        "line",
                        3,
                        {
                            "x": axis("month", "temporal", "Month"),
                            "y": axis("rejected_share", "quantitative", "Share of source rows", PERCENT),
                            "color": {
                                "fieldName": "rule",
                                "displayName": "Broken rule",
                                "scale": {"type": "categorical"},
                            },
                        },
                        "Rows sent to quarantine, by broken rule",
                    ),
                )
            ],
        ),
        (
            6,
            [
                (
                    8,
                    widget(
                        "forecast",
                        "forecast",
                        ["day", "series", "trips"],
                        "line",
                        3,
                        {
                            "x": axis("day", "temporal", "Day"),
                            "y": axis("trips", "quantitative", "Trips", NUMBER),
                            "color": groups("series", {"Observed": BLUE, "Forecast": ORANGE}),
                        },
                        "Day-ahead forecast on days the model never saw",
                        "Total of the 50 busiest zones",
                    ),
                ),
                (
                    4,
                    widget(
                        "scores",
                        "scores",
                        ["forecast", "wape"],
                        "bar",
                        3,
                        {
                            "x": axis("wape", "quantitative", "Total error / total demand", PERCENT),
                            "y": axis("forecast", "categorical", " ", sort={"by": "x"}),
                        },
                        "Forecast error (lower is better)",
                        **one_colour,
                    ),
                ),
            ],
        ),
    ),
]


def build() -> dict:
    datasets = [
        {"name": name, "displayName": name, "queryLines": [f"{line}\n" for line in sql.strip().splitlines()]}
        for name, sql in DATASETS.items()
    ]
    return {"datasets": datasets, "pages": PAGES}


if __name__ == "__main__":
    target = Path(__file__).parent.parent / "dashboards" / "taxi.lvdash.json"
    target.write_text(json.dumps(build(), indent=2) + "\n")
    print(f"Wrote {target.name}")
