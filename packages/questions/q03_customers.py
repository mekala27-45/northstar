"""RFM and purchase/value models with an explicit calendar holdout."""

import warnings
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import pandas as pd
from lifetimes import BetaGeoFitter, GammaGammaFitter
from sklearn.metrics import mean_absolute_error

from .common import chart, evidence, question, table

SQL = """-- NTILE uses a stable customer key to break ties and preserve reproducible quintiles.
WITH rfm AS (SELECT customer_unique_id,
date_diff('day',max(purchase_date),(SELECT max(date) FROM dim_date)) recency_days,
count(*) frequency,sum(delivered_gmv) monetary
FROM metric_orders WHERE delivered_order AND repeat_observed GROUP BY 1)
SELECT *,ntile(5) OVER(ORDER BY recency_days DESC,customer_unique_id) r_score,
ntile(5) OVER(ORDER BY frequency,customer_unique_id) f_score,
ntile(5) OVER(ORDER BY monetary,customer_unique_id) m_score
FROM rfm ORDER BY customer_unique_id
"""


def run(root: Path, conn: duckdb.DuckDBPyConnection, metadata: dict[str, Any]) -> dict[str, Any]:
    customers = conn.execute(SQL).df()
    customers["segment"] = np.select(
        [
            (customers.r_score >= 4) & (customers.m_score >= 4) & (customers.frequency > 1),
            (customers.r_score >= 4) & (customers.frequency == 1),
            customers.r_score <= 2,
            customers.frequency > 1,
        ],
        ["Recent high-value repeat", "Recent first purchase", "Lapsed or distant", "Returning"],
        default="Established first purchase",
    )
    segments = (
        customers.groupby("segment")
        .agg(
            customers=("customer_unique_id", "count"),
            average_recency_days=("recency_days", "mean"),
            average_orders=("frequency", "mean"),
            delivered_gmv=("monetary", "sum"),
        )
        .reset_index()
    )
    transactions = conn.execute("""SELECT customer_unique_id,purchase_date,sum(item_value) monetary,max(delivered_date) delivered_date
       FROM metric_orders WHERE delivered_order GROUP BY 1,2 ORDER BY 1,2""").df()
    as_of = pd.Timestamp(metadata["as_of"])
    holdout_end = as_of - pd.Timedelta(days=metadata["censoring_days"]["repeat"])
    cutoff = holdout_end - pd.Timedelta(days=90)
    calibration = transactions[
        (transactions.purchase_date <= cutoff) & (transactions.delivered_date <= cutoff)
    ]
    holdout = transactions[
        (transactions.purchase_date > cutoff) & (transactions.purchase_date <= holdout_end)
    ]
    summary = calibration.groupby("customer_unique_id").agg(
        first=("purchase_date", "min"), last=("purchase_date", "max"), purchases=("purchase_date", "count")
    )
    summary["frequency"] = summary.purchases - 1
    summary["recency"] = (summary["last"] - summary["first"]).dt.days
    summary["T"] = (cutoff - summary["first"]).dt.days
    repeats = calibration[calibration.groupby("customer_unique_id").cumcount() > 0]
    summary["monetary_value"] = (
        repeats.groupby("customer_unique_id").monetary.mean().reindex(summary.index).fillna(0)
    )
    summary["holdout_actual"] = holdout.groupby("customer_unique_id").size().reindex(summary.index).fillna(0)
    model = BetaGeoFitter(penalizer_coef=0.01)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model.fit(summary.frequency, summary.recency, summary["T"])
    summary["predicted_purchases"] = model.conditional_expected_number_of_purchases_up_to_time(
        90, summary.frequency, summary.recency, summary["T"]
    )
    summary["rate_baseline"] = summary.frequency / np.maximum(summary["T"], 30) * 90
    purchase_mae = float(mean_absolute_error(summary.holdout_actual, summary.predicted_purchases))
    baseline_mae = float(mean_absolute_error(summary.holdout_actual, summary.rate_baseline))
    no_repeat_mae = float(summary.holdout_actual.mean())
    gamma_population = summary[(summary.frequency > 0) & (summary.monetary_value > 0)].copy()
    gamma_status = "measured"
    gamma_metrics = {}
    if len(gamma_population) >= 20:
        gamma = GammaGammaFitter(penalizer_coef=0.01)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            gamma.fit(gamma_population.frequency, gamma_population.monetary_value)
        gamma_population["expected_order_value"] = gamma.conditional_expected_average_profit(
            gamma_population.frequency, gamma_population.monetary_value
        )
        gamma_population["predicted_holdout_value"] = (
            gamma_population.predicted_purchases * gamma_population.expected_order_value
        )
        gamma_population["actual_holdout_value"] = (
            holdout.groupby("customer_unique_id").monetary.sum().reindex(gamma_population.index).fillna(0)
        )
        gamma_metrics = {
            "repeat_customers_modeled": len(gamma_population),
            "holdout_value_mae": float(
                mean_absolute_error(
                    gamma_population.actual_holdout_value, gamma_population.predicted_holdout_value
                )
            ),
            "frequency_value_correlation": float(
                gamma_population.frequency.corr(gamma_population.monetary_value)
            ),
        }
    else:
        gamma_status = "insufficient repeat customers"
    summary["calibration_bin"] = (
        pd.qcut(summary.predicted_purchases.rank(method="first"), 10, labels=False) + 1
    )
    bins = (
        summary.groupby("calibration_bin")
        .agg(
            predicted=("predicted_purchases", "mean"),
            actual=("holdout_actual", "mean"),
            customers=("frequency", "size"),
        )
        .reset_index()
    )
    repeat_rate = float((customers.frequency > 1).mean())
    customers.to_parquet(root / "results" / "customer_rfm.parquet", index=False)
    summary.reset_index().to_parquet(root / "results" / "customer_value_holdout.parquet", index=False)
    evidence(root, conn, "q03_customers", SQL)
    return question(
        3,
        "customers",
        "Which customers matter most?",
        f"{repeat_rate:.1%} of mature delivered customers repeat; BG/NBD holdout MAE is {purchase_mae:.3f}, versus {no_repeat_mae:.3f} for predicting no repeat purchase.",
        "RFM ranks customers in reproducible quintiles. BG/NBD fits repeat-day frequency, recency, and exposure before a calendar cutoff and predicts a later mature holdout. Gamma-Gamma estimates monetary value only for customers with repeat purchases. Calibration bins compare predicted and observed return counts; the value estimate is a holdout-period proxy, not lifetime profit.",
        [
            "The repeating minority supplies the purchase model's strongest information; first-time buyers dominate the population.",
            "Frequency quintiles break extensive one-purchase ties by anonymized customer key. Segments therefore use actual repeat counts rather than treating arbitrary frequency ranks as behavior.",
            "Gamma-Gamma assumes frequency and monetary value are independent. Its measured correlation is published, and GMV excludes margin and customer acquisition costs.",
        ],
        "Returning customers can add delivered orders without replacing the full acquisition funnel.",
        [
            chart(
                "rfm-segments",
                "Which customer groups are large enough to act on?",
                "bar",
                segments,
                "segment",
                [("customers", "Customers")],
                f"Only {repeat_rate:.1%} have repeated in the mature delivered cohort.",
                SQL,
            ),
            chart(
                "clv-calibration",
                "Does the purchase model calibrate on later customer behavior?",
                "line",
                bins,
                "calibration_bin",
                [("predicted", "Predicted purchases"), ("actual", "Observed purchases")],
                f"BG/NBD holdout MAE is {purchase_mae:.3f}; the no-repeat baseline is {no_repeat_mae:.3f}.",
                "Customer calendar holdout in packages/questions/q03_customers.py",
            ),
        ],
        SQL,
        {
            "repeat_customer_rate": repeat_rate,
            "customers": len(customers),
            "bgnbd_holdout_mae": purchase_mae,
            "rate_baseline_mae": baseline_mae,
            "no_repeat_baseline_mae": no_repeat_mae,
            "calibration_end": str(cutoff.date()),
            "holdout_end": str(holdout_end.date()),
            "holdout_days": 90,
            "gamma_gamma_status": gamma_status,
            **gamma_metrics,
        },
        [
            table("RFM segment profiles", segments),
            table("Purchase model calibration", bins),
            table("Value-model holdout metrics", pd.DataFrame([gamma_metrics])),
        ],
    )
