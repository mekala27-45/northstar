"""Parse SQL before opening a read-only, network-disabled warehouse connection."""

from __future__ import annotations

import math
import re
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from threading import Timer
from typing import Any

import duckdb
import sqlglot
from sqlglot import exp

TABLES = frozenset(
    {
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
    }
)
FUNCTIONS = frozenset(
    {
        "SUM",
        "COUNT",
        "AVG",
        "MIN",
        "MAX",
        "ROUND",
        "COALESCE",
        "NULLIF",
        "ABS",
        "DATE_TRUNC",
        "TIMESTAMP_TRUNC",
        "EXTRACT",
        "CAST",
        "TRY_CAST",
        "LOWER",
        "UPPER",
        "LENGTH",
        "SUBSTRING",
        "ROW_NUMBER",
        "RANK",
        "DENSE_RANK",
        "LAG",
        "LEAD",
        "PERCENTILE_CONT",
        "QUANTILE_CONT",
        "MEDIAN",
        "STDDEV",
        "STDDEV_SAMP",
        "IF",
        "CASE",
        "DATE",
        "STRFTIME",
        "TIME_TO_STR",
        "DATE_DIFF",
        "DATEDIFF",
        "GREATEST",
        "LEAST",
        "BOOL_AND",
        "BOOL_OR",
        "AND",
        "OR",
    }
)


class UnsafeQuery(ValueError):
    """A query falls outside the published analytical interface."""


def validate_sql(sql: str, limit: int = 200) -> str:
    if not sql.strip() or len(sql) > 12_000:
        raise UnsafeQuery("Provide one bounded SELECT query.")
    try:
        statements = sqlglot.parse(sql, read="duckdb")
    except sqlglot.errors.ParseError as exc:
        raise UnsafeQuery("SQL could not be parsed.") from exc
    if len(statements) != 1 or not isinstance(statements[0], exp.Select):
        raise UnsafeQuery("Only one SELECT statement is allowed.")
    tree = statements[0]
    if (
        tree.find(exp.With)
        or tree.find(exp.Into)
        or any(select.args.get("locks") for select in tree.find_all(exp.Select))
    ):
        raise UnsafeQuery("CTEs, exports and locks are outside the query interface.")
    tables = list(tree.find_all(exp.Table))
    if not tables:
        raise UnsafeQuery("A query must read an allowed mart.")
    for table in tables:
        if not isinstance(table.this, exp.Identifier) or table.name.lower() not in TABLES:
            raise UnsafeQuery("The query references a table outside the allow list.")
        if table.db or table.catalog:
            raise UnsafeQuery("Cross-database and schema references are not allowed.")
    if len(list(tree.find_all(exp.Join))) > 3:
        raise UnsafeQuery("The query has too many joins.")
    for func in tree.find_all(exp.Func):
        name = func.name.upper() if isinstance(func, exp.Anonymous) else func.sql_name().upper()
        if name not in FUNCTIONS:
            raise UnsafeQuery(f"Function {name} is outside the analytical allow list.")
    if any(
        isinstance(node, (exp.Command, exp.Insert, exp.Update, exp.Delete, exp.Create, exp.Drop))
        for node in tree.walk()
    ):
        raise UnsafeQuery("Only read-only analytical expressions are allowed.")
    existing = tree.args.get("limit")
    if existing is not None:
        expression = existing.expression
        if (
            not isinstance(expression, exp.Literal)
            or not expression.is_number
            or not re.fullmatch(r"[0-9]+", expression.this)
        ):
            raise UnsafeQuery("The row limit must be a positive integer.")
        if int(expression.this) <= 0:
            raise UnsafeQuery("The row limit must be a positive integer.")
        limit = min(limit, int(expression.this))
    tree = tree.limit(min(max(limit, 1), 200))
    return tree.sql(dialect="duckdb")


def scalar(value: Any) -> Any:
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def execute(root: Path, sql: str, timeout: float = 4.0) -> dict[str, Any]:
    checked = validate_sql(sql)
    db = root / "data/warehouse.duckdb"
    if not db.exists():
        raise FileNotFoundError("Build the warehouse before querying it.")
    con = duckdb.connect(
        str(db),
        read_only=True,
        config={"enable_external_access": "false", "threads": "2", "memory_limit": "256MB"},
    )
    timer = Timer(timeout, con.interrupt)
    try:
        timer.start()
        result = con.execute(checked)
        columns = [column[0] for column in result.description]
        if len(columns) != len(set(columns)):
            raise UnsafeQuery("Give result columns distinct aliases.")
        rows = [
            {key: scalar(value) for key, value in zip(columns, row, strict=True)} for row in result.fetchall()
        ]
        return {"sql": checked, "columns": columns, "rows": rows}
    finally:
        timer.cancel()
        timer.join()
        con.close()
