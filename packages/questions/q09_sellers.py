"""Seller inactivity is observed after a complete future quarter."""

from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .common import chart, evidence, question, table
from .evaluation import calibration, classification_metrics, promotion_gates
from .q06_logistics import platt

FEATURES = ["orders", "active_days", "gmv_trend", "late_rate", "review_score", "cancellation_rate"]
SQL = """-- Ranking exposes seller contribution and guardrails without item/payment fan-out.
WITH seller AS (SELECT seller_id,sum(delivered_gmv) delivered_gmv,
avg(is_late::INT) FILTER(WHERE delivered_order) late_rate,
avg(review_score) FILTER(WHERE review_observed) review_score,
avg((order_status='canceled')::INT) FILTER(WHERE eligible_order) cancellation_rate,
count(*) orders FROM metric_orders GROUP BY 1)
SELECT *,dense_rank() OVER(ORDER BY delivered_gmv DESC) gmv_rank FROM seller ORDER BY gmv_rank
"""


def snapshot(
    orders: pd.DataFrame, date: pd.Timestamp, delivery_days: int, review_days: int, with_label: bool = True
) -> pd.DataFrame:
    past = orders[
        (orders.purchase_timestamp <= date) & (orders.purchase_timestamp > date - pd.Timedelta(days=90))
    ]
    current = past.groupby("seller_id").agg(
        orders=("order_id", "count"), active_days=("purchase_date", "nunique")
    )
    mature_end = date - pd.Timedelta(days=delivery_days)
    mature = orders[
        (orders.purchase_timestamp <= mature_end)
        & (orders.purchase_timestamp > mature_end - pd.Timedelta(days=90))
    ]
    completed = mature[(mature.order_status == "delivered") & (mature.delivered_date <= date)]
    recent = (
        completed[completed.purchase_timestamp > mature_end - pd.Timedelta(days=45)]
        .groupby("seller_id")
        .item_value.sum()
    )
    previous = (
        completed[completed.purchase_timestamp <= mature_end - pd.Timedelta(days=45)]
        .groupby("seller_id")
        .item_value.sum()
    )
    current["gmv_trend"] = (
        recent.reindex(current.index).fillna(0) - previous.reindex(current.index).fillna(0)
    ) / (previous.reindex(current.index).fillna(0) + 100)
    current["late_rate"] = completed.groupby("seller_id").is_late.mean().reindex(current.index)
    reviews = mature[mature.purchase_timestamp <= date - pd.Timedelta(days=review_days)]
    current["review_score"] = reviews.groupby("seller_id").review_score.mean().reindex(current.index)
    current["cancellation_rate"] = (
        mature.assign(canceled=(mature.order_status == "canceled").astype(int))
        .groupby("seller_id")
        .canceled.mean()
        .reindex(current.index)
    )
    current["snapshot_date"] = date
    current["label_observable_at"] = date + pd.Timedelta(days=90)
    if with_label:
        future = orders[
            (orders.purchase_timestamp > date) & (orders.purchase_timestamp <= date + pd.Timedelta(days=90))
        ]
        current["inactive"] = (~current.index.isin(future.seller_id)).astype(int)
    return current.reset_index()


def run(root: Path, conn: duckdb.DuckDBPyConnection, metadata: dict[str, Any]) -> dict[str, Any]:
    orders = conn.execute("SELECT * FROM metric_orders ORDER BY purchase_timestamp").df()
    as_of = pd.Timestamp(metadata["as_of"])
    start = orders.purchase_timestamp.min() + pd.Timedelta(days=150)
    snapshots = pd.date_range(start, as_of - pd.Timedelta(days=90), freq="ME")
    rows = pd.concat(
        [
            snapshot(
                orders, date, metadata["censoring_days"]["delivery"], metadata["censoring_days"]["review"]
            )
            for date in snapshots
        ],
        ignore_index=True,
    )
    distinct = sorted(rows.snapshot_date.unique())
    cal_start, test_start = (
        pd.Timestamp(distinct[int(len(distinct) * 0.50)]),
        pd.Timestamp(distinct[int(len(distinct) * 0.8)]),
    )
    train = rows.label_observable_at < cal_start
    cal = (rows.snapshot_date >= cal_start) & (rows.label_observable_at < test_start)
    test = rows.snapshot_date >= test_start
    class_variation = (
        min(
            rows.loc[train, "inactive"].nunique(),
            rows.loc[cal, "inactive"].nunique(),
            rows.loc[test, "inactive"].nunique(),
        )
        >= 2
    )
    transform = make_pipeline(SimpleImputer(strategy="median"), StandardScaler())
    Xtrain = transform.fit_transform(rows.loc[train, FEATURES])
    Xcal, Xtest = transform.transform(rows.loc[cal, FEATURES]), transform.transform(rows.loc[test, FEATURES])
    ytrain, ycal, ytest = rows.loc[train, "inactive"], rows.loc[cal, "inactive"], rows.loc[test, "inactive"]
    base_rate = float(ytrain.mean())
    scores = [{"model": "base_rate", **classification_metrics(ytest, np.repeat(base_rate, len(ytest)))}]
    models = {
        "logistic": LogisticRegression(C=0.2, max_iter=1000),
        "lightgbm": LGBMClassifier(
            n_estimators=120, num_leaves=12, min_child_samples=35, verbosity=-1, n_jobs=1, random_state=42
        ),
    }
    if not class_variation:
        models = {}
    probabilities = {"base_rate": np.repeat(base_rate, len(ytest))}
    selection, calibrators = {}, {}
    for name, model in models.items():
        model.fit(Xtrain, ytrain)
        raw_cal = model.predict_proba(Xcal)[:, 1]
        probability, calibrator = platt(raw_cal, ycal, model.predict_proba(Xtest)[:, 1])
        probabilities[name] = probability
        selection[name] = brier_score_loss(ycal, raw_cal)
        calibrators[name] = calibrator
        scores.append({"model": name, **classification_metrics(ytest, probability)})
    winner = min(selection, key=lambda key: selection[key]) if selection else "base_rate"
    selected = next(row for row in scores if row["model"] == winner)
    gates = promotion_gates(selected, scores[0], True)
    gates.append(
        {
            "name": "trainable_outcomes",
            "passed": class_variation,
            "threshold": "Both outcome classes in every temporal partition",
        }
    )
    curve, _ = calibration(ytest, probabilities[winner])
    latest = snapshot(
        orders, as_of, metadata["censoring_days"]["delivery"], metadata["censoring_days"]["review"], False
    )
    if winner == "base_rate":
        latest["inactivity_probability"] = base_rate
    else:
        raw = models[winner].predict_proba(transform.transform(latest[FEATURES]))[:, 1]
        logits = np.log(np.clip(raw, 1e-6, 1 - 1e-6) / (1 - np.clip(raw, 1e-6, 1 - 1e-6))).reshape(-1, 1)
        latest["inactivity_probability"] = calibrators[winner].predict_proba(logits)[:, 1]
    latest["health_score"] = 100 * (
        0.4 * (1 - latest.inactivity_probability)
        + 0.25 * (1 - latest.late_rate.fillna(base_rate))
        + 0.2 * (latest.review_score.fillna(3) / 5)
        + 0.15 * (1 - latest.cancellation_rate.fillna(0))
    )
    ranking = latest.sort_values(["inactivity_probability", "orders"], ascending=False).head(30)
    latest.to_parquet(root / "results" / "seller_risk.parquet", index=False)
    rows.to_parquet(root / "results" / "seller_snapshots.parquet", index=False)
    evidence(root, conn, "q09_sellers", SQL)
    candidate_status = (
        "Candidates measured on temporal holdout."
        if class_variation
        else "Candidate models unavailable: an early temporal partition contains only one outcome class; only the base rate is measured."
    )
    return question(
        9,
        "sellers",
        "Which sellers are at risk?",
        f"The selected {winner} inactivity model has heldout PR AUC {selected['pr_auc']:.3f} and calibration error {selected['ece']:.1%}; {len(latest):,} recently active sellers receive a current scorecard.",
        "Monthly snapshots predict no orders in the following quarter among sellers active in the preceding quarter. Features are calculated from information available at each snapshot. Delivery and review guardrails require their historical maturity windows. Training labels arrive before calibration starts, and calibration labels arrive before test starts. The final holdout measures calibrated base-rate, logistic and LightGBM predictions.",
        [
            "Inactivity can reflect supply changes, seasonality, or platform exit; this model does not infer a seller's intent.",
            "Repeated snapshots from the same seller are correlated. Temporal holdout is stricter than random row splitting, but does not measure new-seller generalization.",
            "Health-score weights are an explicit operational preference, not a learned causal objective. Current risk has no future outcome yet.",
            candidate_status,
        ],
        "Retaining reliable supply protects the sellers who can turn demand into delivered GMV.",
        [
            chart(
                "seller-risk",
                "Which active sellers merit a closer review?",
                "bar",
                ranking.head(15),
                "seller_id",
                [("inactivity_probability", "Quarter inactivity risk")],
                f"Current ranking covers {len(latest):,} active sellers; investigate causes before intervention.",
                SQL,
                "percent",
            ),
            chart(
                "seller-calibration",
                "Does seller risk match later inactivity?",
                "line",
                curve,
                "predicted",
                [("observed", "Observed inactivity")],
                f"Heldout expected calibration error is {selected['ece']:.1%}.",
                "Seller temporal holdout in packages/questions/q09_sellers.py",
                "percent",
            ),
        ],
        SQL,
        {
            "winner": winner,
            "candidate_status": candidate_status,
            "selected_metrics": selected,
            "scorecard": scores,
            "promotion_gates": gates,
            "promoted": all(g["passed"] for g in gates),
            "active_sellers": len(latest),
            "train_snapshots": int(train.sum()),
            "calibration_snapshots": int(cal.sum()),
            "test_snapshots": int(test.sum()),
            "calibration_start": str(cal_start),
            "test_start": str(test_start),
            "label_horizon_days": 90,
        },
        [
            table("Seller health and predicted risk", ranking),
            table("Seller heldout scorecard", pd.DataFrame(scores)),
            table("Seller promotion gates", pd.DataFrame(gates)),
        ],
    )
