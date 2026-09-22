"""Compile metric marts and descriptive dbt tests from the governed registry."""

from collections.abc import Sequence
from pathlib import Path

import yaml

from packages.contracts.raw import STATES, STATUSES
from packages.metrics import read_metrics


def render_project(root: Path) -> None:
    columns: dict[str, dict[str, list[object]]] = {}

    def add(model: str, column: str, *tests: object) -> None:
        columns.setdefault(model, {}).setdefault(column, []).extend(tests)

    def required(model: str, *names: str) -> None:
        for name in names:
            add(model, name, "not_null")

    def primary(model: str, key: str) -> None:
        add(model, key, "not_null", "unique")

    def relation(model: str, key: str, parent: str, field: str) -> None:
        add(model, key, {"relationships": {"arguments": {"to": f"ref('{parent}')", "field": field}}})

    def accepted(model: str, key: str, values: Sequence[object]) -> None:
        add(model, key, {"accepted_values": {"arguments": {"values": list(values)}}})

    for model, key in {
        "stg_orders": "order_id",
        "stg_customers": "customer_id",
        "stg_products": "product_id",
        "stg_sellers": "seller_id",
        "stg_order_reviews": "review_key",
        "stg_category_translation": "product_category_name",
        "int_order_items": "order_id",
        "int_order_payments": "order_id",
        "int_order_reviews": "order_id",
        "dim_customer": "customer_id",
        "dim_seller": "seller_id",
        "dim_product": "product_id",
        "dim_geo": "zip_code_prefix",
        "dim_date": "date",
        "fact_orders": "order_id",
        "fact_order_items": "item_key",
        "fact_payments": "payment_key",
        "fact_reviews": "review_key",
        "metric_orders": "order_id",
    }.items():
        primary(model, key)
    required(
        "stg_orders",
        "customer_id",
        "order_purchase_timestamp",
        "order_estimated_delivery_date",
        "source_row",
        "quality_rule",
    )
    accepted("stg_orders", "order_status", STATUSES)
    accepted("fact_orders", "order_status", STATUSES)
    for model in ["stg_customers", "dim_customer"]:
        required(model, "customer_unique_id", "customer_zip_code_prefix", "customer_city", "customer_state")
        accepted(model, "customer_state", STATES)
    for model in ["stg_sellers", "dim_seller"]:
        required(model, "seller_zip_code_prefix", "seller_city", "seller_state")
        accepted(model, "seller_state", STATES)
    for model in ["stg_order_items", "fact_order_items"]:
        required(
            model,
            "order_id",
            "order_item_id",
            "product_id",
            "seller_id",
            "price",
            "freight_value",
            "shipping_limit_date",
        )
        add(model, "price", "not_negative")
        add(model, "freight_value", "not_negative")
        relation(model, "order_id", "stg_orders", "order_id")
        relation(model, "seller_id", "dim_seller", "seller_id")
        relation(model, "product_id", "dim_product", "product_id")
    payment_types = ["credit_card", "boleto", "voucher", "debit_card", "not_defined"]
    for model in ["stg_order_payments", "fact_payments"]:
        required(
            model, "order_id", "payment_sequential", "payment_type", "payment_installments", "payment_value"
        )
        accepted(model, "payment_type", payment_types)
        add(model, "payment_value", "not_negative")
        add(model, "payment_installments", "not_negative")
        relation(model, "order_id", "stg_orders", "order_id")
    for model in ["stg_order_reviews", "fact_reviews"]:
        required(
            model, "order_id", "review_id", "review_score", "review_creation_date", "review_answer_timestamp"
        )
        accepted(model, "review_score", [1, 2, 3, 4, 5])
        relation(model, "order_id", "stg_orders", "order_id")
    for model in ["int_order_items", "int_order_payments", "int_order_reviews"]:
        relation(model, "order_id", "stg_orders", "order_id")
    for name in ["item_value", "freight_value", "item_count"]:
        add("int_order_items", name, "not_null", "not_negative")
    add("int_order_payments", "payment_value", "not_null", "not_negative")
    add(
        "int_order_reviews",
        "review_score",
        "not_null",
        {"valid_range": {"arguments": {"minimum": 1, "maximum": 5}}},
    )
    required("dim_product", "category")
    for dim in ["product_weight_g", "product_length_cm", "product_height_cm", "product_width_cm"]:
        add("dim_product", dim, "not_negative")
    required("dim_geo", "latitude", "longitude", "state", "coordinate_samples")
    add("dim_geo", "latitude", {"valid_range": {"arguments": {"minimum": -33.8, "maximum": 5.3}}})
    add("dim_geo", "longitude", {"valid_range": {"arguments": {"minimum": -73.99, "maximum": -34.7}}})
    required(
        "dim_date",
        "week",
        "month",
        "year",
        "month_number",
        "day_of_week",
        "as_of",
        "monthly_orders",
        "month_comparable",
    )
    add("dim_date", "day_of_week", {"valid_range": {"arguments": {"minimum": 0, "maximum": 6}}})
    for model in ["dim_date", "fact_orders"]:
        required(model, "delivery_observed", "review_observed", "repeat_observed")
    required(
        "fact_orders",
        "customer_id",
        "customer_unique_id",
        "purchase_date",
        "purchase_timestamp",
        "estimated_date",
        "customer_state",
        "seller_state",
        "category",
        "payment_type",
        "installments",
    )
    relation("fact_orders", "customer_id", "dim_customer", "customer_id")
    relation("fact_orders", "seller_id", "dim_seller", "seller_id")
    relation("fact_orders", "purchase_date", "dim_date", "date")
    accepted("fact_orders", "customer_state", STATES)
    accepted("fact_orders", "seller_state", STATES + ["unknown"])
    accepted("fact_orders", "payment_type", payment_types)
    for name in [
        "item_value",
        "freight_value",
        "payment_value",
        "item_count",
        "payment_count",
        "review_count",
    ]:
        add("fact_orders", name, "not_null", "not_negative")
    add("fact_orders", "delivery_days", "not_negative")
    add("fact_orders", "review_score", {"valid_range": {"arguments": {"minimum": 1, "maximum": 5}}})
    add("metric_orders", "delivered_gmv", "not_null", "not_negative")
    required("metric_orders", "eligible_order", "delivered_order")
    descriptions = {
        "fact_orders": "One row per accepted order. Items, payments and reviews are each aggregated before joining. Unknown physical features remain null.",
        "metric_orders": "Governed order surface consumed by every question and assistant query. Delivered GMV requires a mature delivery window.",
        "dim_date": "Complete snapshot calendar with independent delivery, review and repeat observation windows and an early sparse-month rule.",
        "fact_reviews": "Review grain is the composite of review ID and order ID. A repeated review identifier alone is not a duplicate.",
    }
    document: dict[str, object] = {
        "version": 2,
        "models": [
            {
                "name": model,
                "description": descriptions.get(model, f"Tested {model.replace('_', ' ')} relation."),
                "columns": [
                    {"name": column, "description": column.replace("_", " "), "data_tests": tests}
                    for column, tests in values.items()
                ],
            }
            for model, values in columns.items()
        ],
    }
    slugs = [
        "business",
        "growth",
        "customers",
        "experience",
        "forecast",
        "logistics",
        "basket",
        "anomalies",
        "sellers",
        "quality",
        "ask",
        "report",
    ]
    document["exposures"] = [
        {
            "name": f"question_{slug}",
            "label": slug.title(),
            "type": "dashboard",
            "maturity": "medium",
            "description": f"Question book {slug} page; generated from governed metrics.",
            "url": f"/{slug}",
            "depends_on": ["ref('metric_orders')", "ref('dim_date')"],
            "owner": {"name": "Northstar analytics"},
        }
        for slug in slugs
    ]
    (root / "warehouse/models/schema.yml").write_text(
        yaml.safe_dump(document, sort_keys=False), encoding="utf-8"
    )
    metrics = read_metrics(root)
    for grain, expression in {
        "daily": "purchase_date",
        "weekly": "date_trunc('week', purchase_date)::date",
        "monthly": "date_trunc('month', purchase_date)::date",
        "state": "customer_state",
    }.items():
        fields = ",\n       ".join(f"{definition['sql']} as {name}" for name, definition in metrics.items())
        sql = (
            "-- Compiled from warehouse/metrics/metrics.yml.\nselect "
            + expression
            + " as period,\n       "
            + fields
            + "\nfrom {{ ref('metric_orders') }}\ngroup by 1\n"
        )
        (root / f"warehouse/models/marts/agg_{grain}.sql").write_text(sql, encoding="utf-8")
