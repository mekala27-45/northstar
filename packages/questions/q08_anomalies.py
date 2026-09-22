"""Robust seasonal residual screening and penalized changepoints."""

import json
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import pandas as pd
import ruptures as rpt
from statsmodels.tsa.seasonal import STL

from .common import chart, evidence, question, table
from .q01_business import SQL as WEEKLY_SQL

SQL = """-- Calendar left join distinguishes a genuine zero from a missing day; maturity is explicit.
WITH daily AS (SELECT purchase_date AS date,count(*) placed_orders,sum(delivered_gmv) delivered_gmv
FROM metric_orders GROUP BY 1)
SELECT d.date::VARCHAR AS date,coalesce(a.placed_orders,0) placed_orders,
CASE WHEN d.delivery_observed THEN coalesce(a.delivered_gmv,0) END delivered_gmv,
NOT d.delivery_observed censored
FROM dim_date d LEFT JOIN daily a USING(date) ORDER BY d.date
"""


def detect(values: Any, threshold: float = 4) -> tuple[Any, Any, Any]:
    values = np.asarray(values, dtype=float)
    if len(values) < 21:
        raise ValueError("Anomaly detection needs multiple seasonal cycles")
    decomposition = STL(np.log1p(values), period=7, seasonal=13, robust=True).fit()
    residual = decomposition.resid
    center = np.median(residual)
    scale = max(1e-6, 1.4826 * np.median(np.abs(residual - center)))
    z = (residual - center) / scale
    return z, np.abs(z) >= threshold, decomposition.trend


def mover_insights(root: Path, conn: duckdb.DuckDBPyConnection) -> list[dict[str, Any]]:
    weekly = conn.execute(WEEKLY_SQL).df()
    current_week = str(weekly.loc[weekly.comparable].iloc[-1].week)
    insights: list[dict[str, Any]] = []
    for dimension, label, slug in (
        ("category", "category", "growth"),
        ("customer_state", "state", "logistics"),
        ("seller_id", "seller", "sellers"),
    ):
        query = f"""WITH grouped AS (SELECT {dimension} dimension,
        sum(delivered_gmv) FILTER(WHERE purchase_date>=DATE '{current_week}') current_gmv,
        sum(delivered_gmv) FILTER(WHERE purchase_date<DATE '{current_week}') prior_gmv
        FROM metric_orders WHERE purchase_date>=DATE '{current_week}'-INTERVAL 7 DAY
        AND purchase_date<DATE '{current_week}'+INTERVAL 7 DAY GROUP BY 1)
        SELECT dimension,coalesce(current_gmv,0) current_gmv,coalesce(prior_gmv,0) prior_gmv,
        coalesce(current_gmv,0)-coalesce(prior_gmv,0) gmv_delta FROM grouped ORDER BY abs(gmv_delta) DESC,dimension LIMIT 1"""
        row = conn.execute(query).df().iloc[0]
        direction = "increased" if row.gmv_delta >= 0 else "decreased"
        insights.append(
            {
                "title": f"Largest {label} movement",
                "text": f"{row.dimension} delivered GMV {direction} by R$ {abs(row.gmv_delta):,.0f} in the mature week beginning {current_week}, from R$ {row.prior_gmv:,.0f} to R$ {row.current_gmv:,.0f}.",
                "slug": slug,
                "query": query,
                "materiality": float(abs(row.gmv_delta)),
                "dimension": label,
                "period": current_week,
            }
        )
    forecast_file = root / "results" / "q05.json"
    if forecast_file.exists():
        forecast = json.loads(forecast_file.read_text(encoding="utf-8"))
        evaluation: list[dict[str, Any]] = next(
            (item["rows"] for item in forecast["tables"] if item["title"] == "Heldout coverage observations"),
            [],
        )
        if evaluation:
            latest_fold = max(row["fold"] for row in evaluation)
            fold = [row for row in evaluation if row["fold"] == latest_fold]
            actual = sum(row["actual"] for row in fold)
            predicted = sum(row["prediction"] for row in fold)
            delta = actual - predicted
            direction = "above" if delta >= 0 else "below"
            insights.append(
                {
                    "title": "Forecast versus heldout actual",
                    "text": f"Delivered GMV was R$ {abs(delta):,.0f} {direction} the selected model in its latest untouched backtest window.",
                    "slug": "forecast",
                    "query": WEEKLY_SQL,
                    "materiality": float(abs(delta)),
                    "dimension": "forecast_gap",
                    "period": current_week,
                }
            )
    return sorted(insights, key=lambda row: (-row["materiality"], row["title"]))


def run(root: Path, conn: duckdb.DuckDBPyConnection, metadata: dict[str, Any]) -> dict[str, Any]:
    daily = conn.execute(SQL).df()
    weekly_flags = conn.execute(WEEKLY_SQL).df()
    comparable_weeks = set(weekly_flags.loc[weekly_flags.comparable, "week"])
    daily["comparable_week"] = (
        pd.to_datetime(daily.date)
        .dt.to_period("W-SUN")
        .dt.start_time.dt.strftime("%Y-%m-%d")
        .isin(comparable_weeks)
    )
    daily["source_sparse"] = ~daily.comparable_week & ~daily.censored
    average_order_value = float(
        conn.execute("SELECT avg(item_value) aov FROM metric_orders WHERE delivered_order").df().iloc[0].aov
    )
    points = []
    for metric in ("placed_orders", "delivered_gmv"):
        observed = daily[daily[metric].notna()].copy()
        z, flags, trend = detect(observed[metric])
        for idx in np.where(flags)[0]:
            row = observed.iloc[idx]
            if not row.comparable_week:
                continue
            points.append(
                {
                    "date": row.date,
                    "metric": metric,
                    "value": float(row[metric]),
                    "residual_z": float(z[idx]),
                    "materiality": float(
                        abs(row[metric] - np.expm1(trend[idx]))
                        * (average_order_value if metric == "placed_orders" else 1)
                    ),
                    "query": SQL,
                }
            )
        daily.loc[observed.index, metric + "_trend"] = np.expm1(trend)
    anomalies = pd.DataFrame(points).sort_values("materiality", ascending=False).reset_index(drop=True)
    transformed = np.log1p(daily.placed_orders.to_numpy()).reshape(-1, 1)
    penalty = float(3 * np.log(len(transformed)) * np.var(transformed))
    changes = rpt.Pelt(model="l2", min_size=14, jump=1).fit(transformed).predict(pen=penalty)
    changepoints = pd.DataFrame(
        [
            {"date": daily.iloc[index].date, "index": index, "penalty": penalty}
            for index in changes
            if index < len(daily)
        ]
    )
    highest = anomalies.iloc[0]
    insights = mover_insights(root, conn)
    latest_mature = daily.loc[daily.comparable_week, "date"].iloc[-1]
    recent_anomalies = anomalies[
        (anomalies.metric == "delivered_gmv")
        & (anomalies.date >= str((pd.Timestamp(latest_mature) - pd.Timedelta(days=6)).date()))
    ]
    for flagged in recent_anomalies.head(1).itertuples():
        trend = float(daily.loc[daily.date == flagged.date, "delivered_gmv_trend"].iloc[0])
        insights.append(
            {
                "title": "Recent delivered-value anomaly",
                "text": f"Delivered GMV on {flagged.date} differs from its seasonal trend by R$ {abs(float(str(flagged.value)) - trend):,.0f}, with residual score {flagged.residual_z:.1f}.",
                "slug": "anomalies",
                "query": SQL,
                "materiality": float(abs(float(str(flagged.value)) - trend)),
                "dimension": "anomaly",
                "period": flagged.date,
            }
        )
    insights.sort(key=lambda row: (-row["materiality"], row["title"]))
    evidence(root, conn, "q08_anomalies", SQL)
    return question(
        8,
        "anomalies",
        "What is unusual this week?",
        f"The residual rule flags {len(anomalies)} daily metric observations; the largest materiality score occurs on {highest.date} in {highest.metric.replace('_', ' ')}.",
        "Robust STL separates weekly seasonality on log-transformed daily series. Median absolute deviation standardizes residuals; an absolute residual score of four flags candidates. Published anomaly candidates must belong to a complete, delivery-mature week meeting the daily source-coverage rule. PELT detects level shifts using an explicit variance-scaled penalty. Each flag retains its source query; materiality is absolute BRL deviation, with order deviations valued at observed average order value.",
        [
            "Flags are retrospective screens, not causal explanations or automatically verified incidents. The residual score is not a calibrated p-value.",
            "STL uses the full observed series, so historical flags can change when more data arrives. The early sparse period can generate genuine structural shifts.",
        ],
        "Unusual demand and delivery value can identify events that require operational investigation.",
        [
            chart(
                "daily-orders",
                "Which demand movements exceed normal weekly seasonality?",
                "line",
                daily,
                "date",
                [("placed_orders", "Placed orders"), ("placed_orders_trend", "STL trend")],
                f"The largest ranked anomaly is {highest.date}; dates are selected by the rule, not a holiday list.",
                SQL,
            ),
            chart(
                "daily-delivered-gmv",
                "Where is delivered value unusual after maturity filtering?",
                "line",
                daily,
                "date",
                [("delivered_gmv", "Delivered GMV"), ("delivered_gmv_trend", "STL trend")],
                "The visible blank tail reflects unobserved delivery outcomes.",
                SQL,
                "BRL",
                "censored",
            ),
        ],
        SQL,
        {
            "anomaly_count": len(anomalies),
            "threshold": 4,
            "changepoint_count": len(changepoints),
            "pelt_penalty": penalty,
            "largest_anomaly_date": highest.date,
            "largest_anomaly_metric": highest.metric,
            "insights": insights,
        },
        [table("Ranked anomaly candidates", anomalies.head(40)), table("PELT changepoints", changepoints)],
    )
