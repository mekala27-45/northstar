"""Adversarial temporal, calibration, and analytical contract checks."""

import duckdb
import numpy as np
import pandas as pd
import pytest

from packages.questions.evaluation import classification_metrics, promotion_gates
from packages.questions.point_in_time import PointInTimeFrame, seller_history
from packages.questions.q01_business import SQL as WEEKLY_SQL
from packages.questions.q05_forecast import backtest, conformal_quantile, predict
from packages.questions.q08_anomalies import detect
from packages.questions.q09_sellers import snapshot


def test_point_in_time_recomputes_sampled_purchase_histories() -> None:
    rng = np.random.default_rng(72)
    purchases = pd.date_range("2017-01-01", periods=360, freq="D")
    orders = pd.DataFrame(
        {
            "seller_id": ["seller"] * 360,
            "purchase_timestamp": purchases,
            "delivered_date": purchases + pd.to_timedelta(rng.integers(2, 40, 360), unit="D"),
            "delivery_days": rng.integers(2, 40, 360).astype(float),
        }
    )
    computed = seller_history(orders)
    for index in rng.choice(len(orders), 200, replace=False):
        timestamp = orders.iloc[index].purchase_timestamp
        available = orders.delivered_date + pd.Timedelta(days=1)
        observable = orders[(available < timestamp) & (available >= timestamp - pd.Timedelta(days=90))]
        expected = observable.delivery_days.mean() if len(observable) else 0
        assert computed.values.loc[index, "seller_prior_lead_days"] == pytest.approx(expected)
        assert computed.values.loc[index, "seller_prior_completed"] == len(observable)
    # A future outcome cannot alter any feature at the prior purchase.
    changed = orders.copy()
    changed.loc[changed.delivered_date >= purchases[200], "delivery_days"] = 9000
    pd.testing.assert_series_equal(computed.values.loc[200], seller_history(changed).values.loc[200])


def test_point_in_time_rejects_future_and_empty() -> None:
    time = pd.Series(pd.to_datetime(["2018-01-01"]))
    PointInTimeFrame(pd.DataFrame({"value": [1]}), time, time - pd.Timedelta(days=1)).validate()
    with pytest.raises(ValueError, match="not observable"):
        PointInTimeFrame(pd.DataFrame({"value": [1]}), time, time).validate()
    with pytest.raises(ValueError, match="empty"):
        PointInTimeFrame(pd.DataFrame(), time, time).validate()


GOOD = {"count": 1000, "ece": 0.01, "brier": 0.08, "pr_auc": 0.7}
BASELINE = {"base_rate": 0.2, "brier": 0.16}


def test_promotion_gate_clean_and_empty() -> None:
    assert all(gate["passed"] for gate in promotion_gates(GOOD, BASELINE, True))
    with pytest.raises(ValueError, match="missing"):
        promotion_gates({}, BASELINE, True)


@pytest.mark.parametrize(
    "name,change,pit",
    [
        ("point_in_time", {}, False),
        ("holdout_size", {"count": 1}, True),
        ("calibration", {"ece": 0.9}, True),
        ("brier_vs_base_rate", {"brier": 0.3}, True),
        ("pr_auc_vs_base_rate", {"pr_auc": 0.1}, True),
    ],
)
def test_each_promotion_gate_deliberate_failure(name: str, change: dict, pit: bool) -> None:
    gates = promotion_gates({**GOOD, **change}, BASELINE, pit)
    assert next(gate for gate in gates if gate["name"] == name)["passed"] is False


def test_calibration_scores_are_against_truth() -> None:
    target = np.array([0, 0, 0, 1, 1])
    perfect = classification_metrics(target, target.astype(float))
    wrong = classification_metrics(target, 1 - target.astype(float))
    assert perfect["brier"] == 0
    assert perfect["ece"] == 0
    assert wrong["brier"] == 1
    assert wrong["roc_auc"] == 0


def test_conformal_quantile_is_finite_sample_and_refuses_empty() -> None:
    assert conformal_quantile(np.arange(1, 10), 0.9) == 9
    with pytest.raises(ValueError, match="empty"):
        conformal_quantile([])


def test_forecast_backtest_has_temporal_origins_and_baselines() -> None:
    values = 500 + np.sin(np.arange(104) * 2 * np.pi / 52) * 100 + np.arange(104) * 2
    scores, predictions = backtest(values)
    assert scores.fold.nunique() == 8
    assert set(scores.model) == {"naive", "seasonal_naive", "moving_average", "ets", "lightgbm"}
    for fold in scores.fold.unique():
        origin = scores.loc[scores.fold == fold, "train_weeks"].iloc[0]
        assert predictions[predictions.fold == fold].position.min() == origin
    assert np.isfinite(scores[["wape", "mase"]]).all().all()
    assert np.allclose(predict("naive", values[:-4], 4), values[-5])
    with pytest.raises(ValueError, match="Insufficient"):
        backtest(np.arange(12))


def test_anomaly_rule_discovers_injected_spike_without_date_knowledge() -> None:
    values = 100 + np.sin(np.arange(210) * 2 * np.pi / 7) * 10
    values[132] = 1300
    z, flags, _ = detect(values)
    assert flags[132]
    assert z[132] > 4
    with pytest.raises(ValueError, match="multiple"):
        detect([1, 2])


def test_seller_snapshot_features_ignore_future_orders() -> None:
    date = pd.Timestamp("2018-03-31")
    orders = pd.DataFrame(
        {
            "seller_id": ["a", "a", "a"],
            "order_id": ["a1", "a2", "a3"],
            "purchase_timestamp": pd.to_datetime(["2018-01-02", "2018-02-02", "2018-04-02"]),
            "purchase_date": pd.to_datetime(["2018-01-02", "2018-02-02", "2018-04-02"]),
            "delivered_date": pd.to_datetime(["2018-01-12", "2018-02-12", "2018-04-12"]),
            "order_status": ["delivered"] * 3,
            "item_value": [100.0, 200.0, 300.0],
            "is_late": [False, True, True],
            "review_score": [5.0, 2.0, 1.0],
        }
    )
    before = snapshot(orders, date, 45, 60)
    changed = orders.copy()
    changed.loc[2, ["item_value", "review_score"]] = [999999.0, 5.0]
    after = snapshot(changed, date, 45, 60)
    pd.testing.assert_frame_equal(before, after)
    assert before.iloc[0].inactive == 0
    assert before.iloc[0].label_observable_at > date


def test_source_coverage_is_separate_from_delivery_censoring() -> None:
    dates = pd.date_range("2018-01-01", periods=28, freq="D")
    calendar = pd.DataFrame({"date": dates, "delivery_observed": [True] * 21 + [False] * 7})
    rows = []
    for index, date in enumerate(dates):
        # A source hole, a below-threshold day, a complete mature week, and a censored week.
        count = 0 if index == 2 else 9 if index == 10 else 10
        rows.extend({"purchase_date": date, "delivered_gmv": 100.0} for _ in range(count))
    orders = pd.DataFrame(rows)
    with duckdb.connect() as connection:
        connection.register("dim_date", calendar)
        connection.register("metric_orders", orders)
        weekly = connection.execute(WEEKLY_SQL).df()
    assert weekly.comparable.tolist() == [False, False, True, False]
    assert weekly.censored.tolist() == [False, False, False, True]
    assert weekly.source_sparse.tolist() == [True, True, False, False]
    assert weekly.iloc[0].comparability_reason == "sparse_source_coverage"
    assert weekly.iloc[0].observed_gmv == 6000
    assert pd.isna(weekly.iloc[0].delivered_gmv)
    assert weekly.iloc[2].delivered_gmv == 7000
    assert pd.isna(weekly.iloc[3].observed_gmv)
