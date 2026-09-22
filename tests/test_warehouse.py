"""Independent warehouse evidence, source defect checks, and mutation tests."""

import hashlib
import json
import shutil
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd
import pytest
import yaml

from packages.contracts import apply_contracts, schemas
from packages.contracts.raw import STATES
from packages.data.generator import FILES, generate
from packages.data.geography import publish
from packages.data.pipeline import build
from packages.data.provenance import render
from packages.metrics import read_metrics
from packages.metrics.reconcile import reconcile, reconstruct_order_grain

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def seeded_warehouse(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, dict[str, Any]]:
    root = tmp_path_factory.mktemp("seeded-warehouse")
    shutil.copytree(
        ROOT / "warehouse",
        root / "warehouse",
        ignore=shutil.ignore_patterns("target", "logs", "dbt_packages"),
    )
    return root, build(root, backend="generator")


@pytest.fixture(scope="module")
def raw(seed: tuple[Path, dict[str, Any]]) -> dict[str, pd.DataFrame]:
    return {
        table: pd.read_csv(seed[0] / "data/generated" / file, dtype=object) for table, file in FILES.items()
    }


@pytest.fixture(scope="module")
def seed(seeded_warehouse: tuple[Path, dict[str, Any]]) -> tuple[Path, dict[str, Any]]:
    return seeded_warehouse


def test_all_source_contracts_are_real_and_typed(raw: dict[str, pd.DataFrame]) -> None:
    assert set(schemas()) == set(FILES)
    clean, _, _ = apply_contracts(raw)
    for table, schema in schemas().items():
        schema.validate(clean[table], lazy=True)


def test_generator_reproduces_bytes(seed: tuple[Path, dict[str, Any]], tmp_path: Path) -> None:
    generate(tmp_path)
    for file in FILES.values():
        assert (
            hashlib.sha256((tmp_path / file).read_bytes()).hexdigest()
            == hashlib.sha256((seed[0] / "data/generated" / file).read_bytes()).hexdigest()
        )


def test_seed_labels_and_every_designed_defect(seed: tuple[Path, dict[str, Any]]) -> None:
    manifest = seed[1]
    assert manifest["metadata"]["backend"] == "seeded_generator"
    counts: dict[str, int] = {}
    for row in manifest["quality"]["quarantine"]:
        counts[row["rule"]] = counts.get(row["rule"], 0) + row["count"]
    for rule in [
        "delivered_without_timestamp",
        "delivery_before_purchase",
        "coordinates_outside_brazil",
        "invalid_product_dimensions",
        "review_id_reused",
        "duplicate_source_key",
        "right_censored_delivery",
        "sparse_month",
    ]:
        assert counts[rule] > 0, rule


def test_quarantine_preserves_original_rows(raw: dict[str, pd.DataFrame]) -> None:
    clean, quarantine, report = apply_contracts(raw)
    for entry in quarantine.sample(min(100, len(quarantine)), random_state=4).to_dict("records"):
        source = raw[entry["table_name"]].iloc[int(entry["source_row"]) - 2].to_dict()
        assert json.loads(entry["original_row_json"]) == json.loads(json.dumps(source, default=str))
    for table in FILES:
        rejected = quarantine[
            (quarantine.table_name == table) & (quarantine.action == "reject")
        ].source_row.nunique()
        assert len(raw[table]) == len(clean[table]) + rejected
    assert any(row["action"] == "repair_null" for row in report)


def test_reviews_have_a_composite_key(raw: dict[str, pd.DataFrame]) -> None:
    clean, _, _ = apply_contracts(raw)
    reviews = clean["order_reviews"]
    assert reviews.review_id.duplicated().any()
    assert not reviews.duplicated(["review_id", "order_id"]).any()


def test_contract_rejects_schema_violation_without_losing_evidence(raw: dict[str, pd.DataFrame]) -> None:
    modified = {name: table.copy() for name, table in raw.items()}
    modified["order_items"].loc[5, "price"] = "-12"
    clean, quarantine, _ = apply_contracts(modified)
    assert clean["order_items"].price.ge(0).all()
    assert (
        (quarantine.rule == "schema_violation")
        & (quarantine.table_name == "order_items")
        & (quarantine.source_row == 7)
    ).any()


def test_contract_refuses_missing_columns(raw: dict[str, pd.DataFrame]) -> None:
    modified = dict(raw)
    modified["orders"] = raw["orders"].drop(columns="order_id")
    with pytest.raises(ValueError, match="missing required columns"):
        apply_contracts(modified)


def test_contract_refuses_empty_population(raw: dict[str, pd.DataFrame]) -> None:
    with pytest.raises(ValueError, match="empty order population"):
        apply_contracts({name: frame.iloc[:0] for name, frame in raw.items()})


def test_dbt_really_executed_models_and_test_nodes(seed: tuple[Path, dict[str, Any]]) -> None:
    result = json.loads((seed[0] / "results/dbt_test_results.json").read_text(encoding="utf-8"))
    assert len(result["results"]) >= 100
    assert all(row["status"] == "pass" and row["execution_time"] > 0 for row in result["results"])
    assert seed[1]["quality"]["dbt"]["models_executed"] >= 20
    graph = json.loads((seed[0] / "warehouse/target/manifest.json").read_text(encoding="utf-8"))
    assert len(graph["exposures"]) == 12
    assert (seed[0] / "web/public/warehouse-docs/catalog.json").exists()


def test_marts_persist_across_independent_connection(seed: tuple[Path, dict[str, Any]]) -> None:
    with duckdb.connect(str(seed[0] / "data/warehouse.duckdb"), read_only=True) as conn:
        count = conn.execute("SELECT count(*) FROM metric_orders").fetchall()[0][0]
        assert count == seed[1]["metadata"]["order_count"]
        assert (
            conn.execute(
                "SELECT count(*) FROM metric_orders WHERE NOT delivery_observed AND delivered_gmv<>0"
            ).fetchall()[0][0]
            == 0
        )
        assert conn.execute("SELECT count(*) FROM fact_orders WHERE delivery_days<0").fetchall()[0][0] == 0


def test_metric_registry_and_all_grains_reconcile(seed: tuple[Path, dict[str, Any]]) -> None:
    metrics = read_metrics(seed[0])
    assert len(metrics) >= 20
    comparisons = seed[1]["quality"]["reconciliation"]
    assert len(comparisons) == len(metrics) * 4
    assert {row["grain"] for row in comparisons} == {"daily", "weekly", "monthly", "state"}
    assert all(row["passed"] and row["groups"] > 0 for row in comparisons)


@pytest.mark.parametrize("grain", ["daily", "weekly", "monthly", "state"])
def test_reconciliation_catches_a_changed_shipped_value(
    seed: tuple[Path, dict[str, Any]], raw: dict[str, pd.DataFrame], grain: str
) -> None:
    root = seed[0]
    clean, _, _ = apply_contracts(raw)
    path = root / f"web/public/data/agg_{grain}.parquet"
    original = path.read_bytes()
    altered = pd.read_parquet(path)
    altered.loc[0, "delivered_gmv"] += 25
    altered.to_parquet(path, index=False)
    try:
        with duckdb.connect(str(root / "data/warehouse.duckdb"), read_only=True) as conn:
            with pytest.raises(AssertionError, match="Metric reconciliation failed"):
                reconcile(root, conn, clean, seed[1]["metadata"]["as_of"])
    finally:
        path.write_bytes(original)


def test_independent_reconstruction_is_at_order_grain(raw: dict[str, pd.DataFrame]) -> None:
    clean, _, _ = apply_contracts(raw)
    expected = reconstruct_order_grain(clean, "2018-10-17")
    assert len(expected) == len(clean["orders"])
    assert not expected.order_id.duplicated().any()
    assert expected.payment_value.sum() == pytest.approx(clean["order_payments"].payment_value.sum())
    assert expected.item_value.sum() == pytest.approx(clean["order_items"].price.sum())


def test_censoring_crosses_boundary_and_preserves_tail(seed: tuple[Path, dict[str, Any]]) -> None:
    with duckdb.connect(str(seed[0] / "data/warehouse.duckdb"), read_only=True) as conn:
        calendar = conn.execute("SELECT * FROM dim_date ORDER BY date").fetchdf()
        snapshot = pd.Timestamp(seed[1]["metadata"]["as_of"])
        for outcome, days in seed[1]["metadata"]["censoring_days"].items():
            expected = calendar.date <= snapshot - pd.Timedelta(days, unit="D")
            assert (calendar[f"{outcome}_observed"] == expected).all()
            assert expected.any() and (~expected).any()
        assert calendar.date.max() == snapshot
        assert (
            conn.execute("SELECT count(*) FROM metric_orders WHERE NOT delivery_observed").fetchall()[0][0]
            > 0
        )


@pytest.mark.parametrize("content", [{"metrics": []}, {"metrics": [{"name": "x"}]}])
def test_metric_registry_refuses_empty_or_incomplete(tmp_path: Path, content: dict[str, Any]) -> None:
    directory = tmp_path / "warehouse/metrics"
    directory.mkdir(parents=True)
    (directory / "metrics.yml").write_text(yaml.safe_dump(content), encoding="utf-8")
    with pytest.raises(ValueError):
        read_metrics(tmp_path)


def test_backend_validation_and_real_source_refusal(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="Unknown source backend"):
        build(tmp_path, backend="imagined")
    with pytest.raises(FileNotFoundError, match="nine canonical"):
        build(tmp_path, backend="real")


def test_geography_is_real_complete_and_publishes(tmp_path: Path) -> None:
    shutil.copytree(ROOT / "data/geo", tmp_path / "data/geo")
    result = publish(tmp_path)
    assert result["features"] == 27
    original = json.loads((ROOT / "data/geo/brazil-states.geojson").read_text(encoding="utf-8"))
    delivered = json.loads((tmp_path / "web/public/data/brazil-states.geojson").read_text(encoding="utf-8"))
    assert [row["geometry"] for row in original["features"]] == [
        row["geometry"] for row in delivered["features"]
    ]
    assert {row["properties"]["uf"] for row in delivered["features"]} == set(STATES)


@pytest.mark.parametrize("mutation", ["empty", "foreign", "missing_state"])
def test_geography_rejects_invalid_source(tmp_path: Path, mutation: str) -> None:
    shutil.copytree(ROOT / "data/geo", tmp_path / "data/geo")
    path = tmp_path / "data/geo/brazil-states.geojson"
    document = json.loads(path.read_text(encoding="utf-8"))
    if mutation == "empty":
        document["features"] = []
    elif mutation == "foreign":
        document["features"][0]["properties"]["adm0_a3"] = "ARG"
    else:
        document["features"].pop()
    path.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(ValueError):
        publish(tmp_path)


def test_provenance_renders_from_source_evidence(seed: tuple[Path, dict[str, Any]]) -> None:
    root, manifest = seed
    shutil.copytree(ROOT / "data/geo", root / "data/geo", dirs_exist_ok=True)
    render(root)
    text = (root / "data/PROVENANCE.md").read_text(encoding="utf-8")
    assert manifest["metadata"]["data_hash"] in text
    assert "Natural Earth" in text
    assert all(file in text for file in FILES.values())
