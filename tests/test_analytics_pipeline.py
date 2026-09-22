"""Execute all statistical modules on generated sources, then inspect independent artifacts."""

import json
import shutil
from pathlib import Path

import duckdb
import pandas as pd
import pytest

from packages.data.pipeline import build as build_warehouse
from packages.questions.build import build as build_questions


@pytest.mark.slow
def test_all_questions_rederive_with_observed_model_evidence(tmp_path: Path) -> None:
    source = Path(__file__).resolve().parents[1]
    shutil.copytree(
        source / "warehouse",
        tmp_path / "warehouse",
        ignore=shutil.ignore_patterns("target", "logs", "dbt_packages"),
    )
    base = build_warehouse(tmp_path, backend="generator")
    questions = build_questions(tmp_path)
    assert set(questions) == {
        "business",
        "growth",
        "customers",
        "experience",
        "forecast",
        "logistics",
        "basket",
        "anomalies",
        "sellers",
    }
    # A newly opened reader observes persisted Parquet and JSON, not in-process values.
    persisted = json.loads((tmp_path / "results" / "questions.json").read_text(encoding="utf-8"))
    assert persisted.keys() == questions.keys()
    for name, item in persisted.items():
        assert item["source"]["backend"] == base["metadata"]["backend"]
        assert item["charts"] and item["limitations"] and item["answer"]
        for chart in item["charts"]:
            assert chart["callout"] and chart["query"]
            frame = pd.read_parquet(tmp_path / "results" / f"q{item['id']:02d}_{chart['id']}.parquet")
            assert len(frame) == len(chart["data"])
        assert (tmp_path / "sql" / f"q{item['id']:02d}_{name}.explain.txt").exists()
    forecast = persisted["forecast"]
    assert forecast["metrics"]["folds"] >= 8
    assert forecast["metrics"]["selection_folds"][-1] < forecast["metrics"]["coverage_folds"][0]
    assert 0 <= forecast["metrics"]["interval_coverage"] <= 1
    full_folds = next(t["rows"] for t in forecast["tables"] if t["title"] == "All rolling folds")
    assert len(full_folds) == 40
    assert len({round(row["wape"], 6) for row in full_folds}) > 10
    weekly = persisted["business"]["charts"][0]["data"]
    assert any(row["censored"] for row in weekly)
    assert all(row["delivered_gmv"] is None for row in weekly if row["censored"])
    assert forecast["metrics"]["eligible_weeks"] == sum(row["comparable"] for row in weekly)
    logistic = persisted["logistics"]["metrics"]
    assert logistic["test_orders"] > 100
    assert logistic["promoted"] == all(gate["passed"] for gate in logistic["promotion_gates"])
    assert logistic["selected_metrics"]["count"] == logistic["test_orders"]
    assert persisted["customers"]["metrics"]["no_repeat_baseline_mae"] >= 0
    rfm = pd.read_parquet(tmp_path / "results" / "customer_rfm.parquet")
    for key in ["r_score", "f_score", "m_score"]:
        assert set(rfm[key]) == {1, 2, 3, 4, 5}
        assert rfm[key].value_counts().max() - rfm[key].value_counts().min() <= 1
    survival = pd.DataFrame(
        next(t["rows"] for t in persisted["growth"]["tables"] if t["title"] == "Cohort no-return survival")
    )
    assert (
        survival.sort_values(["cohort", "age"]).groupby("cohort").not_yet_returned.diff().dropna() <= 1e-10
    ).all()
    assert persisted["experience"]["metrics"]["text_test_reviews"] > 0
    assert persisted["experience"]["metrics"]["sentiment_path"] == "tfidf_logistic"
    anomalies = pd.DataFrame(persisted["anomalies"]["tables"][0]["rows"])
    assert "2017-11-24" in set(anomalies.date)
    insights = persisted["anomalies"]["metrics"]["insights"]
    assert [row["materiality"] for row in insights] == sorted(
        [row["materiality"] for row in insights], reverse=True
    )
    with duckdb.connect(str(tmp_path / "data" / "warehouse.duckdb"), read_only=True) as independent:
        expected = independent.execute("SELECT sum(delivered_gmv) FROM metric_orders").fetchone()
    assert expected is not None
    assert persisted["business"]["metrics"]["delivered_gmv"] == pytest.approx(expected[0])
