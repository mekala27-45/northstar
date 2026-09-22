"""The KPI tree preserves the outcome-observation calendar."""

from pathlib import Path
from typing import Any

import duckdb

from .common import chart, evidence, question, table

MIN_DAILY_ORDERS = 10
SQL = f"""-- Source coverage is separate from outcome maturity. Every day must meet the fixed count floor.
WITH amounts AS (SELECT purchase_date AS date,count(*) placed_orders,sum(delivered_gmv) delivered_gmv
 FROM metric_orders GROUP BY 1), weekly AS (
 SELECT date_trunc('week', d.date)::DATE AS week,
 bool_and(d.delivery_observed) fully_observed,count(*)=7 calendar_complete,
 min(coalesce(a.placed_orders,0)) minimum_daily_orders,sum(coalesce(a.placed_orders,0)) placed_orders,
 sum(coalesce(a.delivered_gmv,0)) observed_gmv
 FROM dim_date d LEFT JOIN amounts a USING(date) GROUP BY 1), flags AS (
 SELECT *,fully_observed AND calendar_complete AND minimum_daily_orders>={MIN_DAILY_ORDERS} comparable
 FROM weekly)
SELECT week::VARCHAR AS week,CASE WHEN comparable THEN observed_gmv END delivered_gmv,
 CASE WHEN fully_observed THEN observed_gmv END observed_gmv,placed_orders,minimum_daily_orders,
 NOT fully_observed censored,minimum_daily_orders<{MIN_DAILY_ORDERS} source_sparse,calendar_complete,comparable,
 CASE WHEN NOT fully_observed THEN 'delivery_censored' WHEN NOT calendar_complete THEN 'partial_calendar'
 WHEN minimum_daily_orders<{MIN_DAILY_ORDERS} THEN 'sparse_source_coverage' ELSE 'comparable' END comparability_reason
FROM flags ORDER BY week
"""

MONTHLY_SQL = f"""-- Monthly growth requires complete daily source coverage as well as mature outcomes.
WITH daily AS (SELECT purchase_date AS date,count(*) orders,sum(delivered_gmv) gmv FROM metric_orders GROUP BY 1),
m AS (SELECT date_trunc('month',d.date)::DATE AS month,sum(coalesce(a.gmv,0)) gmv,
 sum(coalesce(a.orders,0)) placed_orders,bool_and(d.delivery_observed) observed,
 min(coalesce(a.orders,0))<{MIN_DAILY_ORDERS} source_sparse,
 count(*)=day(last_day(min(d.date))) calendar_complete
 FROM dim_date d LEFT JOIN daily a USING(date) GROUP BY 1),flags AS (
 SELECT *,observed AND NOT source_sparse AND calendar_complete AND placed_orders>=100 comparable FROM m),
ranked AS (SELECT *,lag(gmv) OVER(ORDER BY month) previous_gmv,lag(comparable) OVER(ORDER BY month) previous_comparable,
 lag(gmv,12) OVER(ORDER BY month) year_ago_gmv,lag(comparable,12) OVER(ORDER BY month) year_ago_comparable FROM flags)
SELECT month::VARCHAR AS month,CASE WHEN comparable THEN gmv END delivered_gmv,
 CASE WHEN observed THEN gmv END observed_gmv,placed_orders,NOT observed censored,source_sparse,comparable,
 CASE WHEN comparable AND previous_comparable THEN gmv/nullif(previous_gmv,0)-1 END mom_growth,
 CASE WHEN comparable AND year_ago_comparable THEN gmv/nullif(year_ago_gmv,0)-1 END yoy_growth
FROM ranked ORDER BY month
"""


def run(root: Path, conn: duckdb.DuckDBPyConnection, metadata: dict[str, Any]) -> dict[str, Any]:
    weekly = conn.execute(SQL).df()
    raw_metrics = (
        conn.execute("""SELECT sum(delivered_gmv) delivered_gmv,
    count(*) FILTER(WHERE delivered_order) delivered_orders,
    count(DISTINCT customer_unique_id) FILTER(WHERE delivered_order) delivered_customers,
    avg(item_value) FILTER(WHERE delivered_order) average_order_value,
    sum(freight_value) FILTER(WHERE delivered_order)/nullif(sum(item_value) FILTER(WHERE delivered_order),0) freight_ratio,
    avg((order_status='canceled')::INT) FILTER(WHERE eligible_order) cancellation_rate,
    avg((NOT is_late)::INT) FILTER(WHERE delivered_order) on_time_rate,
    avg(review_score) FILTER(WHERE review_observed) average_review_score,
    count(*) placed_orders FROM metric_orders""")
        .df()
        .iloc[0]
        .to_dict()
    )
    metrics: dict[str, Any] = {str(key): value for key, value in raw_metrics.items()}
    metrics["orders_per_customer"] = metrics["delivered_orders"] / max(1, metrics["delivered_customers"])
    monthly = conn.execute(MONTHLY_SQL).df()
    mature = weekly[weekly.comparable]
    last = mature.iloc[-1]
    metrics["latest_week_gmv"] = float(last.delivered_gmv)
    metrics["latest_observed_week"] = last.week
    metrics["latest_comparable_week"] = last.week
    metrics["censored_weeks"] = int(weekly.censored.sum())
    metrics["sparse_month_min_orders"] = 100
    metrics["minimum_daily_source_orders"] = MIN_DAILY_ORDERS
    metrics["source_sparse_weeks"] = int((weekly.source_sparse & ~weekly.censored).sum())
    metrics["comparable_weeks"] = int(weekly.comparable.sum())
    evidence(root, conn, "q01_business", SQL)
    return question(
        1,
        "business",
        "How is the business doing?",
        f"The latest comparable week, beginning {last.week}, delivered R$ {last.delivered_gmv:,.0f}; sparse source coverage and unobserved delivery outcomes are marked separately.",
        f"Delivered GMV equals delivered orders times average item value, at order grain. Weekly comparisons require a full calendar week, mature delivery outcomes, and at least {MIN_DAILY_ORDERS} accepted purchases on every day. Monthly comparisons apply the same daily coverage rule and require at least one hundred orders in both periods. Excluded periods retain observed values and named reasons in the table.",
        [
            f"Delivery outcomes use a {metadata['censoring_days']['delivery']}-day maturity rule; review scores use their separate maturity rule.",
            "GMV is item value, not marketplace revenue, profit, or cash collected. Partial boundary weeks are not comparable.",
            "Source-sparse periods can reflect collection coverage or genuinely low demand. The rule cannot establish which; their declines are not evidence of a business collapse.",
        ],
        "This is the north star: item value on orders with an observable delivered outcome.",
        [
            chart(
                "weekly-gmv",
                "What is the observed weekly value?",
                "line",
                weekly,
                "week",
                [("delivered_gmv", "Delivered GMV")],
                f"R$ {last.delivered_gmv:,.0f} is the latest comparable week. Blank periods retain separate source-coverage and delivery-censoring flags.",
                SQL,
                "BRL",
                "censored",
            ),
            chart(
                "monthly-gmv",
                "How has monthly delivered value changed?",
                "bar",
                monthly,
                "month",
                [("delivered_gmv", "Delivered GMV")],
                f"Comparisons require at least {MIN_DAILY_ORDERS} purchases each day, mature outcomes, and complete months.",
                MONTHLY_SQL,
                "BRL",
                "censored",
            ),
        ],
        SQL,
        metrics,
        [
            table(
                "KPI tree",
                conn.execute("""SELECT 'Delivered GMV' metric,sum(delivered_gmv) AS value FROM metric_orders
        UNION ALL SELECT 'Delivered orders',count(*) FROM metric_orders WHERE delivered_order
        UNION ALL SELECT 'Average order value',avg(item_value) FROM metric_orders WHERE delivered_order""").df(),
            ),
            table("Monthly comparisons", monthly),
        ],
    )
