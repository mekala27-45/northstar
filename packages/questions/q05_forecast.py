"""Temporal model comparison and separated conformal calibration/evaluation."""

import warnings
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from .common import chart, evidence, question, table
from .q01_business import SQL

NAMES = ["naive", "seasonal_naive", "moving_average", "ets", "lightgbm"]


def feature_row(history: Any, t: int) -> list[float]:
    return [history[-lag] for lag in (1, 2, 4, 13)] + [
        np.mean(history[-4:]),
        t,
        np.sin(t * 2 * np.pi / 52),
        np.cos(t * 2 * np.pi / 52),
    ]


def predict(name: str, history: Any, horizon: int) -> np.ndarray[Any, Any]:
    history = np.asarray(history, dtype=float)
    if name == "naive":
        return np.repeat(history[-1], horizon)
    if name == "seasonal_naive":
        period = 52 if len(history) >= 52 else 13
        return np.array([history[len(history) - period + i % period] for i in range(horizon)])
    if name == "moving_average":
        return np.repeat(np.mean(history[-4:]), horizon)
    if name == "ets":
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fitted = ExponentialSmoothing(
                history, trend="add", damped_trend=True, initialization_method="estimated"
            ).fit(optimized=True)
        return np.maximum(0, np.asarray(fitted.forecast(horizon)))
    X = np.asarray([feature_row(history[:t], t) for t in range(13, len(history))])
    model = LGBMRegressor(
        n_estimators=120,
        max_depth=3,
        num_leaves=7,
        min_child_samples=8,
        learning_rate=0.04,
        verbosity=-1,
        random_state=42,
        n_jobs=1,
    )
    model.fit(X, history[13:])
    work = list(history)
    result = []
    for _ in range(horizon):
        value = max(0, float(model.predict(np.asarray([feature_row(work, len(work))]))[0]))
        result.append(value)
        work.append(value)
    return np.asarray(result)


def conformal_quantile(errors: Any, coverage: float = 0.9) -> float:
    values = np.asarray(errors, dtype=float)
    if not len(values):
        raise ValueError("Conformal calibration refuses empty residuals")
    rank = min(len(values), int(np.ceil((len(values) + 1) * coverage)))
    return float(np.sort(values)[rank - 1])


def backtest(values: Any, horizon: int = 4, folds: int = 8) -> tuple[pd.DataFrame, pd.DataFrame]:
    values = np.asarray(values, dtype=float)
    if len(values) - horizon * folds < 26:
        raise ValueError("Insufficient fully observed weeks for temporal backtest")
    scores: list[dict[str, Any]] = []
    predictions: list[dict[str, Any]] = []
    for fold, origin in enumerate(range(len(values) - horizon * folds, len(values), horizon), 1):
        train, truth = values[:origin], values[origin : origin + horizon]
        scale = np.mean(np.abs(np.diff(train)))
        for name in NAMES:
            forecast = predict(name, train, horizon)
            scores.append(
                {
                    "model": name,
                    "fold": fold,
                    "train_weeks": origin,
                    "wape": float(np.abs(truth - forecast).sum() / max(1, np.abs(truth).sum())),
                    "mase": float(np.abs(truth - forecast).mean() / max(1e-9, scale)),
                }
            )
            predictions.extend(
                {
                    "model": name,
                    "fold": fold,
                    "position": origin + i,
                    "actual": float(y),
                    "prediction": float(p),
                    "absolute_error": float(abs(y - p)),
                }
                for i, (y, p) in enumerate(zip(truth, forecast))
            )
    return pd.DataFrame(scores), pd.DataFrame(predictions)


def run(root: Path, conn: duckdb.DuckDBPyConnection, metadata: dict[str, Any]) -> dict[str, Any]:
    weekly = conn.execute(SQL).df()
    eligible = weekly.loc[weekly.comparable].copy()
    scores, predictions = backtest(eligible.delivered_gmv.to_numpy())
    # Only the first half of folds selects the model and calibrates its interval.
    selection = scores[scores.fold <= 4].groupby("model").wape.mean()
    winner = str(selection.idxmin())
    residuals = predictions[(predictions.model == winner) & (predictions.fold <= 4)].absolute_error
    width = conformal_quantile(residuals)
    evaluation = predictions[(predictions.model == winner) & (predictions.fold > 4)]
    measured_coverage = float((evaluation.absolute_error <= width).mean())
    comparison = (
        scores.groupby("model")
        .agg(wape=("wape", "mean"), wape_std=("wape", "std"), mase=("mase", "mean"), mase_std=("mase", "std"))
        .reset_index()
        .sort_values("wape")
    )
    comparison["selected_on_early_folds"] = comparison.model == winner
    future = predict(winner, eligible.delivered_gmv.to_numpy(), 8)
    origin = pd.Timestamp(eligible.iloc[-1].week)
    future_rows = [
        {
            "week": str((origin + pd.Timedelta(weeks=i + 1)).date()),
            "forecast": p,
            "lower": max(0, p - width),
            "upper": p + width,
            "actual": None,
        }
        for i, p in enumerate(future)
    ]
    history_rows = [
        {"week": row.week, "actual": row.delivered_gmv, "forecast": None, "lower": None, "upper": None}
        for row in eligible.tail(20).itertuples()
    ]
    future_frame = pd.DataFrame(history_rows + future_rows)
    orders_scores, _ = backtest(eligible.placed_orders.to_numpy())
    orders_comparison = (
        orders_scores.groupby("model")
        .agg(wape=("wape", "mean"), wape_std=("wape", "std"), mase=("mase", "mean"), mase_std=("mase", "std"))
        .reset_index()
    )
    order_winner = str(orders_scores[orders_scores.fold <= 4].groupby("model").wape.mean().idxmin())
    orders_forecast = pd.DataFrame(
        {
            "week": [row["week"] for row in future_rows],
            "orders_forecast": predict(order_winner, eligible.placed_orders.to_numpy(), 8),
        }
    )
    pivot = scores.pivot(index="fold", columns="model", values="wape")
    score = float(comparison.loc[comparison.model == winner, "wape"].iloc[0])
    evidence(root, conn, "q05_forecast", SQL)
    return question(
        5,
        "forecast",
        "Will we hit next quarter?",
        f"{winner.replace('_', ' ')} was selected on the early folds; its mean backtest WAPE is {score:.1%}, with {measured_coverage:.1%} measured interval coverage on untouched later folds.",
        "Weekly GMV and order forecasts compare naive, seasonal naive, moving average, damped ETS, and a recursive LightGBM model over eight rolling origins. Each origin predicts four weeks. The first half selects the model and calibrates absolute residual intervals; later folds measure coverage. Only complete, delivery-mature calendar weeks meeting the minimum daily source-coverage rule enter training.",
        [
            "Nominal interval coverage is ninety percent. Temporal dependence means empirical coverage can miss this target.",
            "The forecast starts after the last observable delivery week, not after the snapshot date. Some predictions cover the censored tail.",
            "A short marketplace history cannot identify durable seasonality; forecast values are GMV, not revenue. Scenario controls are arithmetic assumptions.",
        ],
        "Expected delivered value connects the present order stream to capacity planning.",
        [
            chart(
                "gmv-forecast",
                "What range of delivered value should we plan for?",
                "line",
                future_frame,
                "week",
                [
                    ("actual", "Observed GMV"),
                    ("forecast", "Forecast"),
                    ("lower", "Lower interval"),
                    ("upper", "Upper interval"),
                ],
                f"Measured coverage is {measured_coverage:.1%}; the planning range is calibrated on earlier forecast errors.",
                SQL,
                "BRL",
            ),
            chart(
                "forecast-comparison",
                "Which method earns its complexity?",
                "bar",
                comparison,
                "model",
                [("wape", "Mean WAPE")],
                f"{winner} is selected using only the early folds; lower WAPE is better.",
                "Backtest: packages/questions/q05_forecast.py",
                "percent",
            ),
        ],
        SQL,
        {
            "winner": winner,
            "wape": score,
            "interval_coverage": measured_coverage,
            "nominal_coverage": 0.9,
            "interval_half_width": width,
            "folds": 8,
            "horizon_weeks": 8,
            "eligible_weeks": len(eligible),
            "excluded_censored_weeks": int(weekly.censored.sum()),
            "excluded_source_sparse_weeks": int((weekly.source_sparse & ~weekly.censored).sum()),
            "minimum_daily_source_orders": 10,
            "selection_folds": [1, 2, 3, 4],
            "coverage_folds": [5, 6, 7, 8],
            "seasonal_beats_naive_some_fold": bool((pivot.seasonal_naive < pivot.naive).any()),
            "orders_winner": order_winner,
            "next_eight_weeks_gmv": float(future.sum()),
        },
        [
            table("Forecast comparison", comparison),
            table("All rolling folds", scores),
            table("Heldout coverage observations", evaluation),
            table("Order forecast comparison", orders_comparison),
            table("Order forecast", orders_forecast),
        ],
    )
