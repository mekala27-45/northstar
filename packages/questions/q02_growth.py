"""Acquisition, repeat activity, and censor-aware cumulative return cohorts."""

from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from .common import chart, evidence, question, table

SQL = """-- Row-number marks the first order once; the cumulative window traces seller concentration.
WITH sequenced AS (SELECT *,row_number() OVER(PARTITION BY customer_unique_id ORDER BY purchase_timestamp,order_id) purchase_number
FROM metric_orders)
SELECT strftime(purchase_date,'%Y-%m') AS month,
count(*) FILTER(WHERE purchase_number=1) new_orders,
count(*) FILTER(WHERE purchase_number>1) repeat_orders,
sum(delivered_gmv) delivered_gmv,NOT bool_and(delivery_observed) censored
FROM sequenced GROUP BY 1 ORDER BY 1
"""


def run(root: Path, conn: duckdb.DuckDBPyConnection, metadata: dict[str, Any]) -> dict[str, Any]:
    monthly = conn.execute(SQL).df()
    customers = conn.execute("""SELECT customer_unique_id,min(purchase_date) first_date,
    count(*) order_count FROM metric_orders WHERE repeat_observed GROUP BY 1""").df()
    repeat = float((customers.order_count > 1).mean())
    orders = conn.execute(
        "SELECT customer_unique_id,purchase_date FROM metric_orders ORDER BY purchase_date"
    ).df()
    dates = orders.groupby("customer_unique_id").purchase_date.apply(list)
    as_of = pd.Timestamp(metadata["as_of"])
    rows = []
    for cohort, group in customers.assign(cohort=customers.first_date.dt.to_period("M").astype(str)).groupby(
        "cohort"
    ):
        first = pd.Period(str(cohort), "M").end_time.normalize()
        for age in range(0, min(13, int((as_of - first).days // 30) + 1)):
            end = first + pd.DateOffset(months=age)
            if end > as_of - pd.Timedelta(days=metadata["censoring_days"]["repeat"]):
                continue
            # Survival of first return is monotone. Active-month retention is a separate metric.
            not_returned = 0
            for customer_id in group.customer_unique_id:
                history = dates[customer_id]
                not_returned += len(history) < 2 or history[1] > end
            rows.append(
                {
                    "cohort": cohort,
                    "age": age,
                    "not_yet_returned": not_returned / len(group),
                    "cohort_size": len(group),
                }
            )
    cohorts = pd.DataFrame(rows)
    activity = conn.execute("""WITH firsts AS (SELECT customer_unique_id,min(purchase_date) first_date FROM metric_orders GROUP BY 1)
      SELECT strftime(f.first_date,'%Y-%m') cohort,date_diff('month',f.first_date,o.purchase_date) age,
      count(DISTINCT o.customer_unique_id) active_customers FROM metric_orders o JOIN firsts f USING(customer_unique_id)
      WHERE o.repeat_observed GROUP BY 1,2""").df()
    active_cohorts = cohorts[["cohort", "age", "cohort_size"]].merge(
        activity, on=["cohort", "age"], how="left"
    )
    active_cohorts["active_retention"] = (
        active_cohorts.active_customers.fillna(0) / active_cohorts.cohort_size
    )
    active_wide = active_cohorts.pivot(index="cohort", columns="age", values="active_retention").reset_index()
    active_wide.columns = [str(column) for column in active_wide.columns]
    pareto = conn.execute("""WITH s AS (SELECT seller_id,sum(delivered_gmv) gmv FROM metric_orders GROUP BY 1),
    ranked AS (SELECT *,row_number() OVER(ORDER BY gmv DESC,seller_id) rn,count(*) OVER() n,
    sum(gmv) OVER(ORDER BY gmv DESC,seller_id ROWS UNBOUNDED PRECEDING)/sum(gmv) OVER() cumulative_gmv FROM s)
    SELECT seller_id,gmv,rn::DOUBLE/n seller_share,cumulative_gmv FROM ranked ORDER BY rn""").df()
    top_twenty = float(pareto[pareto.seller_share <= 0.2].cumulative_gmv.max())
    mix = conn.execute(
        """SELECT category,sum(delivered_gmv) delivered_gmv FROM metric_orders GROUP BY 1 ORDER BY 2 DESC"""
    ).df()
    state_mix = conn.execute("""SELECT strftime(purchase_date,'%Y-%m') AS month,customer_state,sum(delivered_gmv) delivered_gmv,
    NOT bool_and(delivery_observed) censored FROM metric_orders GROUP BY 1,2 ORDER BY 1,2""").df()
    category_mix = conn.execute("""SELECT strftime(purchase_date,'%Y-%m') AS month,category,sum(delivered_gmv) delivered_gmv,
    NOT bool_and(delivery_observed) censored FROM metric_orders GROUP BY 1,2 ORDER BY 1,2""").df()
    cohort_wide = cohorts.pivot(index="cohort", columns="age", values="not_yet_returned").reset_index()
    cohort_wide.columns = [str(c) for c in cohort_wide.columns]
    evidence(root, conn, "q02_growth", SQL)
    return question(
        2,
        "growth",
        "Where does growth come from?",
        f"{repeat:.1%} of mature customers have repeated; the largest fifth of sellers accounts for {top_twenty:.1%} of delivered GMV.",
        "First purchase is sequenced across all placed orders. Repeat rate uses customers with a mature repeat observation window. Cohorts show the survival share still waiting for a second purchase, which decreases with age; they do not force monthly active retention to decrease.",
        [
            "Customer-month activity retention can rise and fall. The monotone cohort chart instead measures no-return survival.",
            "Category and state tables mark incomplete delivery months; compare only complete months. Customer identity is anonymized.",
        ],
        "Growing first-time demand and returning demand expands delivered orders.",
        [
            chart(
                "cohort-retention",
                "How many customers are active at each cohort age?",
                "heatmap",
                active_wide,
                "cohort",
                [(str(c), f"Month {c}") for c in active_wide.columns if c != "cohort"],
                "Activity retention uses actual purchase months; late cohort ages remain unobserved.",
                "Active cohort SQL in packages/questions/q02_growth.py",
                "percent",
            ),
            chart(
                "new-repeat",
                "Does growth come from new or repeat orders?",
                "bar",
                monthly,
                "month",
                [("new_orders", "New customer orders"), ("repeat_orders", "Repeat customer orders")],
                f"Only {repeat:.1%} of mature customers have repeated.",
                SQL,
            ),
            chart(
                "cohort-survival",
                "How many customers still await a second purchase?",
                "heatmap",
                cohort_wide,
                "cohort",
                [(c, f"Month {c}") for c in cohort_wide.columns if c != "cohort"],
                "Each row ends where its return observation window becomes incomplete.",
                "Cohort survival computation: packages/questions/q02_growth.py",
                "percent",
            ),
            chart(
                "category-mix",
                "Which categories contribute delivered value?",
                "bar",
                mix,
                "category",
                [("delivered_gmv", "Delivered GMV")],
                f"The leading category is {mix.iloc[0].category}, measured on mature delivery outcomes.",
                "SELECT category,sum(delivered_gmv) delivered_gmv FROM metric_orders GROUP BY 1 ORDER BY 2 DESC",
                "BRL",
            ),
            chart(
                "seller-pareto",
                "How concentrated is seller contribution?",
                "line",
                pareto,
                "seller_share",
                [("cumulative_gmv", "Cumulative GMV share")],
                f"The largest fifth supplies {top_twenty:.1%} of mature GMV.",
                "Seller cumulative window in packages/questions/q02_growth.py",
                "percent",
            ),
        ],
        SQL,
        {
            "repeat_customer_rate": repeat,
            "mature_customers": len(customers),
            "top_twenty_seller_gmv_share": top_twenty,
        },
        [
            table("Cohort no-return survival", cohorts),
            table("Monthly active cohort retention", active_cohorts),
            table("Category mix over time", category_mix),
            table("State mix over time", state_mix),
        ],
    )
