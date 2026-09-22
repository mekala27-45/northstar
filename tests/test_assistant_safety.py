from pathlib import Path

import pytest

from packages.assistant.safety import UnsafeQuery, execute, validate_sql


@pytest.mark.parametrize("query", [
    "DELETE FROM fact_orders", "SELECT * FROM fact_orders; DROP TABLE fact_orders",
    "SELECT * FROM read_csv('/etc/passwd')", "SELECT * FROM information_schema.tables",
    "SELECT * FROM other.main.fact_orders", "PRAGMA database_list", "SELECT getenv('SECRET') FROM fact_orders",
    "SELECT * FROM duckdb_settings()", "SELECT * FROM glob('**')", "COPY fact_orders TO 'oops.csv'",
    "SELECT * FROM query('DELETE FROM fact_orders')", "ATTACH 'other.duckdb' AS other",
    "SELECT * FROM fact_orders INTO bad", "WITH x AS (SELECT * FROM fact_orders) SELECT * FROM x",
    "", "SELECT 1", "SELECT * FROM sqlite_scan('audit.db','audit')",
])
def test_reject_unsafe_queries(query: str) -> None:
    with pytest.raises(UnsafeQuery):
        validate_sql(query)


def test_preserves_smaller_limit() -> None:
    assert validate_sql("SELECT * FROM fact_orders LIMIT 5").endswith("LIMIT 5")
    assert validate_sql("SELECT * FROM fact_orders LIMIT 9999").endswith("LIMIT 200")


def test_bounded_read_only_query(tmp_path: Path) -> None:
    import duckdb
    (tmp_path / "data").mkdir()
    with duckdb.connect(str(tmp_path / "data/warehouse.duckdb")) as con:
        con.execute("CREATE TABLE fact_orders AS SELECT range AS n FROM range(400)")
    result = execute(tmp_path, "SELECT * FROM fact_orders")
    assert len(result["rows"]) == 200
    assert result["columns"] == ["n"]
    assert execute(tmp_path, "SELECT SUM(n) AS total FROM fact_orders")["rows"] == [{"total": 79800}]


def test_missing_warehouse_refuses(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        execute(tmp_path, "SELECT * FROM fact_orders")
