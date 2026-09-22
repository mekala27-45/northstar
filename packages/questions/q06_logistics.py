"""Purchase-time predictions with temporal calibration and heldout scoring."""

from pathlib import Path
from typing import Any

import duckdb
import joblib
import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier, LGBMRegressor
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, mean_absolute_error
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .common import chart, evidence, question, table
from .evaluation import calibration, classification_metrics, promotion_gates
from .point_in_time import PointInTimeFrame, seller_history
from .q05_forecast import conformal_quantile

SQL = """-- Aggregate only observable delivered outcomes; geography is an order-grain grouping.
SELECT customer_state,count(*) orders,avg(is_late::INT) late_rate,
avg(delivery_days) mean_delivery_days,avg(date_diff('day',estimated_date,delivered_date)) mean_delay_days
FROM metric_orders WHERE delivered_order GROUP BY 1 ORDER BY late_rate DESC
"""
NUMERIC = [
    "distance_km",
    "weight_g",
    "freight_value",
    "purchase_weekday",
    "promised_days",
    "seller_prior_lead_days",
    "seller_prior_completed",
]
CATEGORICAL = ["seller_state", "customer_state", "category"]


def preprocessing(numeric: list[str] = NUMERIC, categorical: list[str] = CATEGORICAL) -> ColumnTransformer:
    return ColumnTransformer(
        [
            ("numeric", make_pipeline(SimpleImputer(strategy="median"), StandardScaler()), numeric),
            (
                "category",
                make_pipeline(
                    SimpleImputer(strategy="most_frequent"),
                    OneHotEncoder(handle_unknown="ignore", sparse_output=True),
                ),
                categorical,
            ),
        ]
    )


def platt(raw_calibration: Any, y_calibration: Any, raw_test: Any) -> tuple[Any, LogisticRegression]:
    def logits(p: Any) -> np.ndarray[Any, Any]:
        return np.asarray(
            np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6))).reshape(-1, 1)
        )

    model = LogisticRegression(C=100, max_iter=1000).fit(logits(raw_calibration), y_calibration)
    return model.predict_proba(logits(raw_test))[:, 1], model


def prepare(orders: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, PointInTimeFrame]:
    orders = orders.sort_values(["purchase_timestamp", "order_id"]).reset_index(drop=True)
    history = seller_history(orders)
    X = orders[NUMERIC[:3] + CATEGORICAL].copy()
    X["purchase_weekday"] = orders.purchase_timestamp.dt.dayofweek
    X["promised_days"] = (orders.estimated_date - orders.purchase_date).dt.days
    X = X.join(history.values)
    return orders, X, history


def run(root: Path, conn: duckdb.DuckDBPyConnection, metadata: dict[str, Any]) -> dict[str, Any]:
    all_orders = conn.execute("SELECT * FROM metric_orders ORDER BY purchase_timestamp,order_id").df()
    all_orders, X, history = prepare(all_orders)
    eligible = all_orders.delivered_order & all_orders.is_late.notna()
    dates = all_orders.loc[eligible, "purchase_timestamp"]
    calibration_start, test_start = dates.quantile([0.6, 0.8]).tolist()
    train = (
        eligible
        & (all_orders.purchase_timestamp < calibration_start)
        & (all_orders.delivered_date < calibration_start)
    )
    calibrate = (
        eligible
        & (all_orders.purchase_timestamp >= calibration_start)
        & (all_orders.purchase_timestamp < test_start)
        & (all_orders.delivered_date < test_start)
    )
    test = eligible & (all_orders.purchase_timestamp >= test_start)
    y = all_orders.is_late.fillna(False).astype(int)
    if min(y[train].nunique(), y[calibrate].nunique(), y[test].nunique()) < 2:
        raise ValueError("Late delivery temporal partitions need both outcome classes")
    transformer = preprocessing()
    train_X = transformer.fit_transform(X[train])
    cal_X, test_X = transformer.transform(X[calibrate]), transformer.transform(X[test])
    models = {
        "logistic": LogisticRegression(max_iter=2000, C=0.3),
        "lightgbm": LGBMClassifier(
            n_estimators=170,
            max_depth=5,
            num_leaves=20,
            min_child_samples=70,
            learning_rate=0.04,
            verbosity=-1,
            random_state=42,
            n_jobs=1,
        ),
    }
    base = np.repeat(y[train].mean(), test.sum())
    scores = [{"model": "base_rate", **classification_metrics(y[test], base)}]
    predictions, calibrators, selection = {}, {}, {}
    for name, model in models.items():
        model.fit(train_X, y[train])
        raw_cal = model.predict_proba(cal_X)[:, 1]
        raw_test = model.predict_proba(test_X)[:, 1]
        probability, calibrator = platt(raw_cal, y[calibrate], raw_test)
        predictions[name] = probability
        calibrators[name] = calibrator
        # Selection uses raw calibration Brier, never the later test labels.
        selection[name] = brier_score_loss(y[calibrate], raw_cal)
        scores.append({"model": name, **classification_metrics(y[test], probability)})
    winner = min(selection, key=lambda key: selection[key])
    selected = next(row for row in scores if row["model"] == winner)
    gates = promotion_gates(selected, scores[0], True)
    curve, _ = calibration(y[test], predictions[winner])
    model_dir = root / "results" / "models"
    model_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "preprocessor": transformer,
            "model": models[winner],
            "calibrator": calibrators[winner],
            "features": NUMERIC + CATEGORICAL,
            "gates": gates,
        },
        model_dir / "late_delivery.joblib",
    )
    regression = LGBMRegressor(
        n_estimators=150, num_leaves=15, min_child_samples=70, verbosity=-1, random_state=42, n_jobs=1
    )
    regression.fit(train_X, all_orders.loc[train, "delivery_days"])
    cal_error = np.abs(regression.predict(cal_X) - all_orders.loc[calibrate, "delivery_days"].to_numpy())
    width = conformal_quantile(cal_error)
    reg_test = np.asarray(regression.predict(test_X))
    target = all_orders.loc[test, "delivery_days"].to_numpy()
    reg_metrics = {
        "mae": float(mean_absolute_error(target, reg_test)),
        "median_baseline_mae": float(
            mean_absolute_error(
                target, np.repeat(all_orders.loc[train, "delivery_days"].median(), len(target))
            )
        ),
        "interval_half_width_days": width,
        "interval_coverage": float((np.abs(target - reg_test) <= width).mean()),
        "nominal_coverage": 0.9,
    }
    names = transformer.get_feature_names_out()
    # LightGBM's pred_contrib is exact TreeSHAP in the raw log-odds space.
    sample_X = test_X[: min(300, test_X.shape[0])]
    contributions = models["lightgbm"].booster_.predict(sample_X, pred_contrib=True)
    if hasattr(contributions, "toarray"):
        contributions = contributions.toarray()
    global_shap = pd.DataFrame(
        {"feature": names, "mean_absolute_shap": np.abs(contributions[:, :-1]).mean(axis=0)}
    ).nlargest(15, "mean_absolute_shap")
    per_order = pd.DataFrame({"feature": names, "shap_log_odds": contributions[0, :-1]})
    per_order = per_order.loc[per_order.shap_log_odds.abs().nlargest(12).index]
    state = conn.execute(SQL).df()
    matrix = conn.execute("""SELECT seller_state,customer_state,avg(is_late::INT) late_rate,count(*) orders
        FROM metric_orders WHERE delivered_order GROUP BY 1,2 HAVING count(*)>=10 ORDER BY 1,2""").df()
    matrix_chart = matrix.pivot(
        index="seller_state", columns="customer_state", values="late_rate"
    ).reset_index()
    seller = conn.execute("""WITH s AS (SELECT seller_id,count(*) orders,sum(is_late::INT) late_orders,avg(delivery_days) lead_days,
    avg(is_late::INT) late_rate FROM metric_orders WHERE delivered_order GROUP BY 1), ranked AS
    (SELECT *,sum(late_orders) OVER(ORDER BY late_orders DESC,seller_id)/nullif(sum(late_orders) OVER(),0) cumulative_late_share FROM s)
    SELECT * FROM ranked WHERE orders>=20 ORDER BY late_orders DESC LIMIT 30""").df()
    scored = all_orders.loc[test, ["order_id", "purchase_date", "customer_state", "seller_id"]].copy()
    scored["late_probability"] = predictions[winner]
    scored["actual_late"] = y[test].to_numpy()
    scored["predicted_delivery_days"] = reg_test
    scored["delivery_lower"] = np.maximum(0, reg_test - width)
    scored["delivery_upper"] = reg_test + width
    scored.to_parquet(root / "results" / "logistics_predictions.parquet", index=False)
    evidence(root, conn, "q06_logistics", SQL)
    return question(
        6,
        "logistics",
        "What should we fix in logistics?",
        f"{winner} estimates late risk with heldout PR AUC {selected['pr_auc']:.3f} and calibration error {selected['ece']:.1%}; {sum(g['passed'] for g in gates)} of {len(gates)} promotion gates pass.",
        "Base rate, logistic regression, and LightGBM use chronological training, calibration, and test periods. Outcome labels must have arrived before the next partition starts. Seller history includes only prior completed deliveries. Platt scaling uses the calibration partition. Candidate selection uses calibration Brier; reported quality comes from the final partition. TreeSHAP explains the LightGBM candidate in raw log-odds space.",
        [
            "State rates use mature delivered orders. Predictions are associations, not proof that warning customers improves satisfaction.",
            "Order-grain dominant seller/category approximates multi-seller baskets. The model uses distance, weight and promise length; product dimensions are not present in the model contract.",
            "TreeSHAP explanations are for the LightGBM candidate even when logistic regression is selected. Calibration can change as logistics policy changes.",
        ],
        "Prioritize preventable failed delivery experiences so placed orders become delivered value.",
        [
            chart(
                "late-model-comparison",
                "Does purchase-time information improve late-risk estimates?",
                "bar",
                pd.DataFrame(scores),
                "model",
                [("brier", "Brier score")],
                f"The selected {winner} has Brier {selected['brier']:.4f}; lower is better.",
                "Temporal evaluation in packages/questions/q06_logistics.py",
            ),
            chart(
                "late-calibration",
                "Can operations trust the risk probabilities?",
                "line",
                curve,
                "predicted",
                [("observed", "Observed late rate")],
                f"Expected calibration error on the final period is {selected['ece']:.1%}.",
                "Heldout calibration bins in packages/questions/evaluation.py",
                "percent",
            ),
            chart(
                "state-late-rates",
                "Where are delivered orders most often late?",
                "bar",
                state,
                "customer_state",
                [("late_rate", "Late rate")],
                f"{state.iloc[0].customer_state} has the largest observed state late rate, {state.iloc[0].late_rate:.1%}.",
                SQL,
                "percent",
            ),
            chart(
                "route-matrix",
                "Which seller-to-customer routes need attention?",
                "heatmap",
                matrix_chart,
                "seller_state",
                [(str(c), str(c)) for c in matrix_chart if c != "seller_state"],
                "Routes with fewer than ten mature delivered orders are suppressed.",
                "Route matrix query in packages/questions/q06_logistics.py",
                "percent",
            ),
            chart(
                "global-shap",
                "Which signals move the candidate model?",
                "bar",
                global_shap,
                "feature",
                [("mean_absolute_shap", "Mean absolute TreeSHAP")],
                f"{global_shap.iloc[0].feature} has the largest average contribution among the sampled heldout orders.",
                "LightGBM exact pred_contrib over heldout purchases",
            ),
        ],
        SQL,
        {
            "winner": winner,
            "scorecard": scores,
            "selected_metrics": selected,
            "promotion_gates": gates,
            "promoted": all(g["passed"] for g in gates),
            "regression": reg_metrics,
            "train_orders": int(train.sum()),
            "calibration_orders": int(calibrate.sum()),
            "test_orders": int(test.sum()),
            "calibration_start": str(calibration_start),
            "test_start": str(test_start),
            "point_in_time_valid": True,
            "explanation_order_id": str(scored.iloc[0].order_id),
            "shap_expected_log_odds": float(contributions[0, -1]),
        },
        [
            table("Heldout classifier scorecard", pd.DataFrame(scores)),
            table("Promotion gates", pd.DataFrame(gates)),
            table("Delivery regression", pd.DataFrame([reg_metrics])),
            table("State map data", state),
            table("Seller late-order concentration", seller),
            table("One order TreeSHAP explanation", per_order),
        ],
    )
