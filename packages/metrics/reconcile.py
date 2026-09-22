"""Independent raw-grain reconstruction compared with shipped aggregate marts."""

from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import pandas as pd

from .registry import read_metrics


def reconstruct_order_grain(clean: dict[str, pd.DataFrame], as_of: str) -> pd.DataFrame:
    """Reconstruct in pandas without selecting any dbt model or shipped parquet."""
    orders = clean["orders"].copy()
    orders = orders.merge(
        clean["customers"][["customer_id", "customer_unique_id", "customer_state"]],
        on="customer_id",
        validate="many_to_one",
    )
    items = (
        clean["order_items"]
        .groupby("order_id", as_index=False)
        .agg(item_value=("price", "sum"), freight_value=("freight_value", "sum"))
    )
    payments = (
        clean["order_payments"]
        .groupby("order_id", as_index=False)
        .agg(payment_value=("payment_value", "sum"))
    )
    payment_details = (
        clean["order_payments"]
        .sort_values(["order_id", "payment_value", "payment_sequential"], ascending=[True, False, True])
        .drop_duplicates("order_id")
    )
    payments = payments.merge(
        payment_details[["order_id", "payment_type", "payment_installments"]],
        on="order_id",
        validate="one_to_one",
    )
    reviews = (
        clean["order_reviews"].groupby("order_id", as_index=False).agg(review_score=("review_score", "mean"))
    )
    for table in [items, payments, reviews]:
        orders = orders.merge(table, on="order_id", how="left", validate="one_to_one")
    orders["purchase_date"] = orders.order_purchase_timestamp.dt.normalize()
    snapshot = pd.Timestamp(as_of)
    for kind, window in {"delivery": 45, "review": 60, "repeat": 90}.items():
        orders[f"{kind}_observed"] = orders.purchase_date <= snapshot - pd.Timedelta(window, unit="D")
    orders["delivered_order"] = orders.delivery_observed & orders.order_status.eq("delivered")
    orders["eligible_order"] = orders.delivery_observed
    orders["is_late"] = (
        orders.order_delivered_customer_date.dt.normalize()
        > orders.order_estimated_delivery_date.dt.normalize()
    ).astype("boolean")
    orders.loc[
        ~orders.order_status.eq("delivered") | orders.order_delivered_customer_date.isna(), "is_late"
    ] = pd.NA
    orders["delivery_days"] = (
        orders.order_delivered_customer_date - orders.order_purchase_timestamp
    ).dt.total_seconds() / 86400
    for money in ["item_value", "freight_value", "payment_value"]:
        orders[money] = orders[money].fillna(0.0)
    orders["delivered_gmv"] = np.where(orders.delivered_order, orders.item_value, 0.0)
    orders["payment_type"] = orders.payment_type.fillna("not_defined")
    orders["installments"] = orders.payment_installments.fillna(0)
    return orders


def reconcile(
    root: Path, connection: duckdb.DuckDBPyConnection, clean: dict[str, pd.DataFrame], as_of: str
) -> list[dict[str, Any]]:
    expected_orders = reconstruct_order_grain(clean, as_of)
    connection.register("independent_orders", expected_orders)
    metrics = read_metrics(root)
    report = []
    for grain, group in {
        "daily": "purchase_date::date",
        "weekly": "date_trunc('week', purchase_date)::date",
        "monthly": "date_trunc('month', purchase_date)::date",
        "state": "customer_state",
    }.items():
        expressions = ", ".join(f"{metric['sql']} AS {name}" for name, metric in metrics.items())
        expected = connection.execute(
            f"SELECT {group} AS period, {expressions} FROM independent_orders GROUP BY 1 ORDER BY 1"
        ).fetchdf()
        # Read the exported parquet, not the dbt source table, to verify the shipped copy.
        file = (root / f"web/public/data/agg_{grain}.parquet").as_posix().replace("'", "''")
        actual = connection.execute(f"SELECT * FROM read_parquet('{file}') ORDER BY period").fetchdf()
        expected = expected.set_index("period")
        actual = actual.set_index("period")
        if not expected.index.equals(actual.index):
            raise AssertionError(f"Reconciliation dimension mismatch at {grain}")
        for name in metrics:
            left, right = expected[name], actual[name]
            missing_equal = left.isna().equals(right.isna())
            differences = (left.fillna(0) - right.fillna(0)).abs()
            maximum = float(differences.max())
            passed = bool(
                missing_equal and np.allclose(left.fillna(0), right.fillna(0), rtol=1e-10, atol=1e-6)
            )
            report.append(
                {
                    "metric": name,
                    "grain": grain,
                    "expected": float(left.sum()),
                    "actual": float(right.sum()),
                    "difference": maximum,
                    "passed": passed,
                    "groups": len(expected),
                    "comparison": "Independent pandas order reconstruction versus exported dbt aggregate parquet; expected/actual summarize group values and difference is max group error.",
                }
            )
    connection.unregister("independent_orders")
    if not all(row["passed"] for row in report):
        failed = [f"{row['metric']}:{row['grain']}" for row in report if not row["passed"]]
        raise AssertionError(f"Metric reconciliation failed: {failed}")
    return report
