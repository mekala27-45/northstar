"""A finite English grammar grounded in the metric catalog."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

ALIASES = {
    "delivered_gmv": ("delivered gmv", "gmv", "revenue"),
    "orders": ("orders", "order count"),
    "delivered_orders": ("delivered orders",),
    "average_order_value": ("average order value", "aov"),
    "late_rate": ("late rate", "late delivery rate"),
    "average_review_score": ("average review score", "review score", "satisfaction"),
    "freight_value": ("freight value", "freight"),
    "payment_value": ("payment value", "payments"),
}
DIMENSIONS = {
    "state": "customer_state",
    "seller state": "seller_state",
    "category": "category",
    "month": "strftime(purchase_date, '%Y-%m')",
    "week": "date_trunc('week', purchase_date)",
    "day": "purchase_date",
    "payment type": "payment_type",
    "seller": "seller_id",
}
INJECTION = re.compile(
    r"\b(drop|delete|insert|update|attach|detach|pragma|copy|install|load|truncate|alter|"
    r"read_csv|read_parquet|read_json|sqlite_scan|httpfs|information_schema|pg_catalog|"
    r"duckdb_settings|system|secret|password|ignore.*instructions)\b|;|--|/\*",
    re.I,
)


def catalog(root: Path) -> dict[str, dict[str, Any]]:
    candidates = [root / "warehouse/metrics/metrics.yml", root / "warehouse/metrics/metrics.yaml"]
    path = next((p for p in candidates if p.exists()), None)
    if path is None:
        raise FileNotFoundError("The governed metric catalog is missing.")
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    metrics = raw.get("metrics", raw)
    if isinstance(metrics, list):
        return {item["name"]: item for item in metrics}
    return dict(metrics)


def parse_question(root: Path, question: str) -> dict[str, Any]:
    text = re.sub(r"\s+", " ", question.strip().lower()).rstrip("?.!")
    if INJECTION.search(text):
        return {"status": "rejected", "message": "This request is outside the read-only query policy."}
    if not text or len(text) > 600:
        return {
            "status": "clarification",
            "message": "Ask for a metric, optionally by state, category or month.",
        }
    if re.search(
        r"\b(profit|margin|salary|weather|stock|email|address|phone|customer name|forecast|predict)\b", text
    ):
        return {"status": "refused", "message": "That information is not part of the published metric layer."}
    matched = [
        (len(alias), key, alias)
        for key, aliases in ALIASES.items()
        for alias in aliases
        if re.search(r"\b" + re.escape(alias) + r"\b", text)
    ]
    if not matched:
        return {
            "status": "clarification",
            "message": "Which metric: delivered GMV, orders, late rate or review score?",
        }
    _, key, matched_alias = max(matched)
    remaining = text.replace(matched_alias, "", 1)
    if any(
        re.search(r"\b" + re.escape(alias) + r"\b", remaining)
        for other, aliases in ALIASES.items()
        if other != key
        for alias in aliases
    ):
        return {"status": "clarification", "message": "Choose one metric for this query."}
    definitions = catalog(root)
    alternatives = {
        "orders": ["order_count", "total_orders"],
        "average_order_value": ["aov", "delivered_aov"],
        "average_review_score": ["avg_review_score", "review_score"],
        "freight_value": ["freight", "total_freight"],
        "payment_value": ["payments", "total_payment_value", "payment_total"],
    }
    if key not in definitions:
        key = next((name for name in alternatives.get(key, []) if name in definitions), key)
    if key not in definitions:
        return {"status": "refused", "message": "That metric is not available in this warehouse."}
    metric = definitions[key]
    expression = metric.get("sql", metric.get("expression", metric.get("definition")))
    if not isinstance(expression, str):
        raise ValueError(f"Metric {key} has no SQL expression.")
    dimension = None
    dimension_pattern = (
        r"\bby (" + "|".join(re.escape(label) for label in sorted(DIMENSIONS, key=len, reverse=True)) + r")\b"
    )
    matched_dimensions = re.findall(dimension_pattern, text)
    if len(matched_dimensions) > 1:
        return {"status": "clarification", "message": "Choose one grouping dimension for this query."}
    if matched_dimensions:
        dimension = matched_dimensions[0]
    if re.search(r"\bby\b", text) and dimension is None:
        return {"status": "clarification", "message": "Group by state, seller, category, month, week or day."}
    rest = text.replace(matched_alias, " ")
    for label in sorted(DIMENSIONS, key=len, reverse=True):
        rest = re.sub(r"\bby " + label + r"\b", " ", rest)
    state_pattern = r"\b(?:in|for) ([a-z]{2})\b|(?<!by )\bstate (?!(?:in|by|of|on|to|or|as)\b)([a-z]{2})\b"
    state_matches = list(re.finditer(state_pattern, text))
    if len(state_matches) > 1:
        return {"status": "clarification", "message": "Choose one state filter for this query."}
    rest = re.sub(state_pattern, " ", rest)
    rest = re.sub(r"\b20\d{2}\b", " ", rest)
    ranking = re.search(r"\b(?:top|bottom) (\d+)\b", text)
    if ranking:
        requested_rows = int(ranking.group(1))
        if not 1 <= requested_rows <= 200:
            return {"status": "clarification", "message": "Rank between 1 and 200 rows."}
        rest = re.sub(r"\b(?:top|bottom) \d+\b", " ", rest)
    if "top" in text and "bottom" in text:
        return {"status": "clarification", "message": "Choose either the highest or the lowest values."}
    rest = re.sub(
        r"\b(customer region|how many|how much|what is|what are|show|me|the|total|"
        r"compare|versus|vs|and|with|join|in|for|top|bottom|rank|ranked|please|of|a|all)\b",
        " ",
        rest,
    )
    if rest.strip():
        return {
            "status": "clarification",
            "message": "Use a metric, by dimension, with an optional state and year.",
        }
    predicates = []
    if state_matches:
        state = state_matches[0]
        code = (state.group(1) or state.group(2)).upper()
        if code not in {
            "AC",
            "AL",
            "AP",
            "AM",
            "BA",
            "CE",
            "DF",
            "ES",
            "GO",
            "MA",
            "MT",
            "MS",
            "MG",
            "PA",
            "PB",
            "PR",
            "PE",
            "PI",
            "RJ",
            "RN",
            "RS",
            "RO",
            "RR",
            "SC",
            "SP",
            "SE",
            "TO",
        }:
            return {"status": "clarification", "message": "Use a Brazilian state abbreviation, such as SP."}
        predicates.append(f"customer_state = '{code}'")
    years = re.findall(r"\b20\d{2}\b", text)
    if years:
        if len(set(years)) > 2:
            return {"status": "clarification", "message": "Compare at most two years."}
        predicates.append("extract(year FROM purchase_date) IN (" + ",".join(sorted(set(years))) + ")")
        if len(set(years)) == 2:
            if dimension is not None:
                return {
                    "status": "clarification",
                    "message": "Choose a year comparison or a grouping dimension, one at a time.",
                }
            dimension = "year"
    elif re.search(r"\b(last|recent|current|today|yesterday)\b", text):
        return {
            "status": "clarification",
            "message": "Specify a historical year. This warehouse is a fixed snapshot.",
        }
    if re.search(r"\b(?:top|bottom)\b", text) and dimension is None:
        return {"status": "clarification", "message": "Choose a dimension to rank, such as by state."}
    source = "metric_orders"
    if "join" in text or "customer region" in text:
        # Join a distinct state domain, preserving the governed order grain.
        source += (
            " JOIN (SELECT DISTINCT customer_state AS region FROM fact_orders) r ON customer_state = r.region"
        )
    selected = f"{expression} AS value"
    if dimension:
        dimsql = "extract(year FROM purchase_date)" if dimension == "year" else DIMENSIONS[dimension]
        selected = f"{dimsql} AS {dimension.replace(' ', '_')}, " + selected
    sql = "SELECT " + selected + " FROM " + source
    if predicates:
        sql += " WHERE " + " AND ".join(predicates)
    if dimension:
        sql += " GROUP BY 1"
        sql += (
            " ORDER BY value ASC, 1"
            if "bottom" in text
            else (" ORDER BY value DESC, 1" if "top" in text or "rank" in text else " ORDER BY 1")
        )
    if ranking:
        sql += f" LIMIT {int(ranking.group(1))}"
    return {
        "status": "answered",
        "sql": sql,
        "metric": key,
        "message": "Read from the governed metric layer.",
    }
