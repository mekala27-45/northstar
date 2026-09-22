"""Shared analytical output contracts and finite JSON serialization."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, cast

import duckdb
import numpy as np
import pandas as pd


def records(frame: pd.DataFrame) -> list[dict[str, Any]]:
    return cast(list[dict[str, Any]], json.loads(frame.to_json(orient="records", date_format="iso")))


def clean(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(k): clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, np.ndarray)):
        return [clean(v) for v in value]
    if isinstance(value, (np.integer, np.bool_)):
        return value.item()
    if isinstance(value, (np.floating, float)):
        return float(value) if np.isfinite(value) else None
    if isinstance(value, (pd.Timestamp, Path)):
        return str(value)
    return value


def chart(
    id: str,
    title: str,
    kind: str,
    frame: pd.DataFrame,
    x: str,
    series: list[tuple[str, str]],
    callout: str,
    query: str,
    unit: str = "number",
    censored_key: str | None = None,
) -> dict[str, Any]:
    result = {
        "id": id,
        "title": title,
        "type": kind,
        "x": x,
        "series": [{"key": key, "label": label} for key, label in series],
        "data": records(frame),
        "callout": callout,
        "query": query,
        "unit": unit,
    }
    if censored_key:
        result["censored_key"] = censored_key
    return result


def table(title: str, frame: pd.DataFrame) -> dict[str, Any]:
    return {"title": title, "columns": list(frame.columns), "rows": records(frame)}


def question(
    number: int,
    slug: str,
    title: str,
    answer: str,
    method: str,
    limitations: list[str],
    link: str,
    charts: list[dict[str, Any]],
    query: str,
    metrics: dict[str, Any] | None = None,
    tables: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    for figure in charts:
        if not re.search(r"\bSELECT\b", figure["query"], re.IGNORECASE):
            figure["transformation"] = figure["query"]
            figure["query"] = (
                "-- Source query. Model or chart transformation: " + figure["transformation"] + "\n" + query
            )
    return cast(
        dict[str, Any],
        clean(
            {
                "id": number,
                "slug": slug,
                "title": title,
                "answer": answer,
                "method": method,
                "limitations": limitations,
                "north_star_link": link,
                "charts": charts,
                "query": query,
                "metrics": metrics or {},
                "tables": tables or [],
            }
        ),
    )


def evidence(root: Path, conn: duckdb.DuckDBPyConnection, name: str, sql: str) -> None:
    directory = root / "sql"
    directory.mkdir(exist_ok=True)
    (directory / f"{name}.sql").write_text(sql.strip() + "\n", encoding="utf-8")
    plan = conn.execute("EXPLAIN " + sql).fetchall()
    (directory / f"{name}.explain.txt").write_text(
        "\n".join(str(row[-1]) for row in plan) + "\n", encoding="utf-8"
    )


def safe_rate(numerator: float, denominator: float) -> float:
    return numerator / denominator if denominator else 0.0
