"""Build a validated Olist warehouse using dbt, preserving source evidence."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from packages.contracts import apply_contracts
from packages.data.dbt_metadata import render_project
from packages.data.generator import FILES, SEED, generate
from packages.metrics.reconcile import reconcile

CENSORING = {"delivery": 45, "review": 60, "repeat": 90}


def _dbt(root: Path, action: list[str], as_of: str) -> dict[str, Any]:
    executable = Path(sys.executable).parent / ("dbt.exe" if os.name == "nt" else "dbt")
    if not executable.exists():
        located = shutil.which("dbt")
        if located is None:
            raise RuntimeError("dbt executable is unavailable; install the declared dbt-duckdb dependency")
        executable = Path(located)
    environment = os.environ.copy()
    environment["NORTHSTAR_DB_PATH"] = str(root / "data/warehouse.duckdb")
    environment["DBT_SEND_ANONYMOUS_USAGE_STATS"] = "false"
    command = [
        str(executable),
        *action,
        "--project-dir",
        str(root / "warehouse"),
        "--profiles-dir",
        str(root / "warehouse"),
        "--vars",
        json.dumps({"as_of": as_of}),
        "--no-use-colors",
    ]
    process = subprocess.run(
        command, cwd=root, env=environment, text=True, capture_output=True, timeout=600, check=False
    )
    log = root / "results" / ("dbt_" + "_".join(action) + ".log")
    log.write_text(process.stdout + process.stderr, encoding="utf-8")
    if process.returncode:
        raise RuntimeError(
            f"dbt {' '.join(action)} failed; inspect {log}\n{process.stdout[-5000:]}\n{process.stderr[-1000:]}"
        )
    result_path = root / "warehouse/target/run_results.json"
    return json.loads(result_path.read_text(encoding="utf-8")) if result_path.exists() else {}


def build(root: Path, backend: str = "auto") -> dict[str, Any]:
    """Ingest canonical CSVs or generate a separate seeded input, then run dbt."""
    root = root.resolve()
    # The public CLI calls this backend synthetic; retain generator for direct callers.
    if backend == "synthetic":
        backend = "generator"
    (root / "results").mkdir(parents=True, exist_ok=True)
    (root / "data").mkdir(exist_ok=True)
    (root / "web/public/data").mkdir(parents=True, exist_ok=True)
    if backend not in {"auto", "real", "real_olist", "generator", "seeded_generator"}:
        raise ValueError(f"Unknown source backend: {backend}")
    raw_directory = root / "data/raw"
    real_present = all((raw_directory / file).exists() for file in FILES.values())
    # A directory carrying the generator marker never gets mislabeled as real.
    real_present = real_present and not (raw_directory / "generator_manifest.json").exists()
    if backend in {"real", "real_olist"} and not real_present:
        raise FileNotFoundError("The real backend requires all nine canonical Olist CSV files in data/raw")
    use_real = real_present and backend not in {"generator", "seeded_generator"}
    if not use_real:
        raw_directory = root / "data/generated"
        generate(raw_directory)
    selected_backend = "real_olist" if use_real else "seeded_generator"
    raw: dict[str, pd.DataFrame] = {}
    digest = hashlib.sha256()
    for table, file in FILES.items():
        path = raw_directory / file
        digest.update(file.encode())
        with path.open("rb") as stream:
            while chunk := stream.read(1024 * 1024):
                digest.update(chunk)
        raw[table] = pd.read_csv(path, dtype=object)
    clean, quarantine, quarantine_report = apply_contracts(raw)
    as_of = pd.to_datetime(raw["orders"].order_purchase_timestamp).max().date().isoformat()
    quarantine_directory = root / "data/quarantine"
    quarantine_directory.mkdir(exist_ok=True)
    quarantine.to_parquet(quarantine_directory / "rows.parquet", index=False)
    quarantine.to_csv(quarantine_directory / "rows.csv", index=False)
    database = root / "data/warehouse.duckdb"
    with duckdb.connect(str(database)) as connection:
        connection.execute("CREATE SCHEMA IF NOT EXISTS raw")
        for table, frame in clean.items():
            connection.register("input_frame", frame)
            connection.execute(f'CREATE OR REPLACE TABLE raw."{table}" AS SELECT * FROM input_frame')
            connection.unregister("input_frame")
        connection.register("quarantine_input", quarantine)
        connection.execute("CREATE OR REPLACE TABLE quarantine AS SELECT * FROM quarantine_input")
    render_project(root)
    run = _dbt(root, ["run"], as_of)
    run_models = run.get("results", [])
    if not run_models or not all(row["status"] == "success" for row in run_models):
        raise AssertionError("dbt did not execute all warehouse models successfully")
    test = _dbt(root, ["test"], as_of)
    test_results = test.get("results", [])
    passed = sum(row["status"] == "pass" for row in test_results)
    if passed < 100 or passed != len(test_results):
        raise AssertionError(f"Required dbt test floor failed: {passed}/{len(test_results)}")
    (root / "results/dbt_test_results.json").write_text(json.dumps(test, indent=2), encoding="utf-8")
    _dbt(root, ["docs", "generate"], as_of)
    docs_target = root / "web/public/warehouse-docs"
    docs_target.mkdir(parents=True, exist_ok=True)
    for file in ["index.html", "manifest.json", "catalog.json"]:
        shutil.copyfile(root / "warehouse/target" / file, docs_target / file)
    exported = []
    tables = [
        "metric_orders",
        "fact_orders",
        "fact_order_items",
        "fact_payments",
        "fact_reviews",
        "dim_customer",
        "dim_seller",
        "dim_product",
        "dim_geo",
        "dim_date",
        "agg_daily",
        "agg_weekly",
        "agg_monthly",
        "agg_state",
    ]
    with duckdb.connect(str(database)) as connection:
        for table in tables:
            destination = root / f"web/public/data/{table}.parquet"
            escaped = destination.as_posix().replace("'", "''")
            connection.execute(
                f"COPY (SELECT * FROM {table}) TO '{escaped}' (FORMAT PARQUET, COMPRESSION ZSTD)"
            )
            columns = [
                {"name": row[0], "type": row[1]} for row in connection.execute(f"DESCRIBE {table}").fetchall()
            ]
            exported.append(
                {
                    "name": table,
                    "file": f"{table}.parquet",
                    "columns": columns,
                    "rows": connection.execute(f"SELECT count(*) FROM {table}").fetchall()[0][0],
                }
            )
        reconciliation = reconcile(root, connection, clean, as_of)
        calendar = []
        for outcome, days in CENSORING.items():
            row = connection.execute(
                f"SELECT count(*) FILTER (WHERE {outcome}_observed), count(*) FILTER (WHERE NOT {outcome}_observed), max(date) FILTER (WHERE {outcome}_observed) FROM dim_date"
            ).fetchall()[0]
            calendar.append(
                {
                    "metric": outcome,
                    "days": days,
                    "observed_dates": row[0],
                    "censored_dates": row[1],
                    "latest_observed_date": str(row[2]),
                    "rule": f"purchase_date <= as_of minus {days} days",
                }
            )
        censored_orders = connection.execute(
            "SELECT count(*) FROM fact_orders WHERE NOT delivery_observed"
        ).fetchall()[0][0]
        sparse_months = connection.execute(
            "SELECT month, max(monthly_orders) AS orders FROM dim_date WHERE NOT month_comparable GROUP BY 1 ORDER BY 1"
        ).fetchall()
        count = connection.execute("SELECT count(*) FROM fact_orders").fetchall()[0][0]
        quarantine_report.extend(
            [
                {
                    "table": "orders",
                    "rule": "right_censored_delivery",
                    "count": censored_orders,
                    "description": "Purchase within delivery observation window; retained and excluded only from delivery-based metrics",
                    "action": "mark_censored",
                },
                {
                    "table": "orders",
                    "rule": "sparse_month",
                    "count": sum(row[1] for row in sparse_months),
                    "description": "Calendar months with fewer than 100 accepted orders are not comparable",
                    "action": "mark_not_comparable",
                },
            ]
        )
    manifest: dict[str, Any] = {
        "metadata": {
            "backend": selected_backend,
            "as_of": as_of,
            "seed": None if use_real else SEED,
            "generated_at": as_of + "T23:59:59Z",
            "generation_clock": "deterministic source snapshot, not wall clock",
            "raw_rows": {name: len(frame) for name, frame in raw.items()},
            "accepted_rows": {name: len(frame) for name, frame in clean.items()},
            "order_count": count,
            "censoring_days": CENSORING,
            "data_hash": digest.hexdigest(),
            "currency": "BRL",
            "source_url": "https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce"
            if use_real
            else "data/generator/README.md",
            "license": "CC BY-NC-SA 4.0" if use_real else "Synthetic generated fixture; Apache 2.0 code",
        },
        "quality": {
            "quarantine": quarantine_report,
            "quarantined_row_evidence": len(quarantine),
            "reconciliation": reconciliation,
            "dbt": {
                "passed": passed,
                "failed": len(test_results) - passed,
                "total": len(test_results),
                "models_executed": len(run_models),
            },
            "censoring": calendar,
            "sparse_months": [{"month": str(month), "orders": volume} for month, volume in sparse_months],
            "source_partitions_preserved": True,
        },
        "warehouse": {
            "tables": exported,
            "docs": "/warehouse-docs/index.html",
            "schema": "star",
            "metric_registry": "warehouse/metrics/metrics.yml",
        },
    }
    (root / "results/base_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8"
    )
    return manifest
