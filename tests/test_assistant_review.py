"""Regression evidence for independent assistant and API review findings."""

import json
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import duckdb
import pytest
from fastapi.testclient import TestClient

from packages.api.app import create_app
from packages.api.store import make_engine
from packages.assistant.budget import BudgetExceeded, reserve
from packages.assistant.grammar import parse_question
from packages.assistant.safety import UnsafeQuery, execute, validate_sql
from packages.assistant.service import answer

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    "question",
    [
        "orders by state and by month",
        "orders 999",
        "orders in SP and in RJ",
        "orders by state in 2017 and 2018",
        "top 0 orders by state",
        "top 201 orders by state",
        "top 5 bottom 2 orders by state",
        "orders by category for SP for MG",
    ],
)
def test_grammar_never_silently_ignores_filters(question: str) -> None:
    assert parse_question(ROOT, question)["status"] == "clarification"


def test_state_dimension_and_filter_are_independent() -> None:
    parsed = parse_question(ROOT, "orders by state in SP")
    assert parsed["status"] == "answered"
    assert "customer_state = 'SP'" in parsed["sql"]
    assert "customer_state AS state" in parsed["sql"]


def test_seller_state_dimension_does_not_consume_in_filter() -> None:
    parsed = parse_question(ROOT, "orders by seller state in SP")
    assert parsed["status"] == "answered"
    assert "seller_state AS seller_state" in parsed["sql"]
    assert "customer_state = 'SP'" in parsed["sql"]


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM fact_orders LIMIT 0",
        "SELECT * FROM fact_orders LIMIT 2.5",
        "SELECT * FROM (WITH fact_orders AS (SELECT * FROM metric_orders) SELECT * FROM fact_orders)",
    ],
)
def test_nested_sql_controls_and_invalid_limits_are_rejected(sql: str) -> None:
    with pytest.raises(UnsafeQuery):
        validate_sql(sql)


def test_duplicate_columns_cannot_silently_overwrite_results(tmp_path: Path) -> None:
    (tmp_path / "data").mkdir()
    with duckdb.connect(str(tmp_path / "data/warehouse.duckdb")) as con:
        con.execute("CREATE TABLE fact_orders AS SELECT 1 AS n")
    with pytest.raises(UnsafeQuery, match="distinct aliases"):
        execute(tmp_path, "SELECT n AS value, n+1 AS value FROM fact_orders")


def test_public_audit_does_not_expose_raw_user_text(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("NORTHSTAR_API_TOKEN", raising=False)
    private = "Show customer email private@example.test"
    with TestClient(create_app(tmp_path, f"sqlite:///{tmp_path / 'audit.db'}")) as client:
        assert client.post("/ask", json={"question": private}).status_code == 200
        result = client.get("/audit").json()
        assert private not in json.dumps(result)
        assert "question" not in result["rows"][0]
        assert "sql" not in result["rows"][0]
        assert "question_hash" in result["rows"][0]


def test_budget_is_cumulative_and_observed_by_independent_process(tmp_path: Path) -> None:
    url = f"sqlite:///{tmp_path / 'audit.db'}"
    engine = make_engine(url)
    assert reserve(engine, 0.6, 1)["remaining_usd"] == pytest.approx(0.4)
    engine.dispose()
    script = "from packages.api.store import make_engine; from packages.assistant.budget import reserve,BudgetExceeded; import sys; e=make_engine(sys.argv[1]);\ntry: reserve(e,.6,1)\nexcept BudgetExceeded: print('refused')\nelse: print('overran')\ne.dispose()"
    result = subprocess.check_output([sys.executable, "-c", script, url], text=True)
    assert result.strip() == "refused"


def test_concurrent_requests_cannot_overdraw_budget(tmp_path: Path) -> None:
    engine = make_engine(f"sqlite:///{tmp_path / 'concurrent.db'}")

    def attempt(_: int) -> bool:
        try:
            reserve(engine, 0.6, 1)
            return True
        except BudgetExceeded:
            return False

    with ThreadPoolExecutor(max_workers=8) as pool:
        successes = list(pool.map(attempt, range(8)))
    assert sum(successes) == 1
    engine.dispose()


@pytest.mark.parametrize(
    "estimate,ceiling", [(0, 1), (-1, 1), (0.1, 0), (float("nan"), 1), (0.1, float("inf"))]
)
def test_budget_refuses_unverifiable_amounts(tmp_path: Path, estimate: float, ceiling: float) -> None:
    engine = make_engine(f"sqlite:///{tmp_path / 'invalid.db'}")
    with pytest.raises(BudgetExceeded):
        reserve(engine, estimate, ceiling)
    engine.dispose()


@pytest.fixture
def paid_fixture(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, list[dict[str, Any]]]:
    (tmp_path / "data").mkdir()
    with duckdb.connect(str(tmp_path / "data/warehouse.duckdb")) as con:
        con.execute("CREATE TABLE metric_orders AS SELECT 1 AS n")
    shutil.copytree(ROOT / "warehouse/metrics", tmp_path / "warehouse/metrics")
    monkeypatch.setenv("NORTHSTAR_LLM_BUDGET_USD", "1")
    monkeypatch.setenv("NORTHSTAR_MODEL", "mock-provider")
    monkeypatch.delenv("NORTHSTAR_DATABASE_URL", raising=False)
    calls: list[dict[str, Any]] = []

    def completion(**kwargs: Any) -> Any:
        calls.append(kwargs)
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content="SELECT COUNT(*) AS value FROM metric_orders")
                )
            ]
        )

    monkeypatch.setitem(
        sys.modules, "litellm", SimpleNamespace(completion=completion, cost_per_token=lambda **_: (0.3, 0.3))
    )
    return tmp_path, calls


def test_paid_service_reserves_before_dispatch_and_refuses_second_call(
    paid_fixture: tuple[Path, list[dict[str, Any]]],
) -> None:
    root, calls = paid_fixture
    first = answer(root, "orders", backend="litellm")
    assert first["status"] == "answered"
    assert first["rows"] == [{"value": 1}]
    assert first["spend"]["reserved_usd"] == pytest.approx(0.6)
    second = answer(root, "orders", backend="litellm")
    assert second["status"] == "refused"
    assert len(calls) == 1


def test_paid_failure_keeps_reservation(
    paid_fixture: tuple[Path, list[dict[str, Any]]], monkeypatch: pytest.MonkeyPatch
) -> None:
    root, _ = paid_fixture

    def failure(**kwargs: Any) -> None:
        raise RuntimeError("a private provider diagnostic")

    monkeypatch.setitem(
        sys.modules, "litellm", SimpleNamespace(completion=failure, cost_per_token=lambda **_: (0.3, 0.3))
    )
    first = answer(root, "orders", backend="litellm")
    assert first["status"] == "error"
    assert "private provider diagnostic" not in json.dumps(first)
    assert answer(root, "orders", backend="litellm")["status"] == "refused"
