"""Pandera contracts and named Olist defects.

Raw rows are never overwritten. Quarantine records include the original row and
its source row number. Repairs are explicit; rejected keys cascade to children.
"""

from __future__ import annotations

import json
from collections import defaultdict
from typing import Any

import pandas as pd
import pandera.pandas as pa

STATES = [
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
]
STATUSES = [
    "created",
    "approved",
    "invoiced",
    "processing",
    "shipped",
    "delivered",
    "canceled",
    "unavailable",
]


def schemas() -> dict[str, pa.DataFrameSchema]:
    """A contract for every canonical source table, with coercion disabled."""

    def text(nullable: bool = False) -> pa.Column:
        return pa.Column(str, nullable=nullable)

    def number(nullable: bool = False, positive: bool = False) -> pa.Column:
        return pa.Column(float, pa.Check.ge(0) if positive else None, nullable=nullable)

    def timestamp(nullable: bool = False) -> pa.Column:
        return pa.Column("datetime64[ns]", nullable=nullable)

    return {
        "orders": pa.DataFrameSchema(
            {
                "order_id": text(),
                "customer_id": text(),
                "order_status": pa.Column(str, pa.Check.isin(STATUSES)),
                "order_purchase_timestamp": timestamp(),
                "order_approved_at": timestamp(True),
                "order_delivered_carrier_date": timestamp(True),
                "order_delivered_customer_date": timestamp(True),
                "order_estimated_delivery_date": timestamp(),
            }
        ),
        "customers": pa.DataFrameSchema(
            {
                "customer_id": text(),
                "customer_unique_id": text(),
                "customer_zip_code_prefix": number(),
                "customer_city": text(),
                "customer_state": pa.Column(str, pa.Check.isin(STATES)),
            }
        ),
        "order_items": pa.DataFrameSchema(
            {
                "order_id": text(),
                "order_item_id": number(positive=True),
                "product_id": text(),
                "seller_id": text(),
                "shipping_limit_date": timestamp(),
                "price": number(positive=True),
                "freight_value": number(positive=True),
            }
        ),
        "order_payments": pa.DataFrameSchema(
            {
                "order_id": text(),
                "payment_sequential": number(positive=True),
                "payment_type": pa.Column(
                    str, pa.Check.isin(["credit_card", "boleto", "voucher", "debit_card", "not_defined"])
                ),
                "payment_installments": number(positive=True),
                "payment_value": number(positive=True),
            }
        ),
        "order_reviews": pa.DataFrameSchema(
            {
                "review_id": text(),
                "order_id": text(),
                "review_score": pa.Column(float, pa.Check.in_range(1, 5)),
                "review_comment_title": text(True),
                "review_comment_message": text(True),
                "review_creation_date": timestamp(),
                "review_answer_timestamp": timestamp(),
            }
        ),
        "products": pa.DataFrameSchema(
            {
                "product_id": text(),
                "product_category_name": text(True),
                "product_name_lenght": number(True),
                "product_description_lenght": number(True),
                "product_photos_qty": number(True),
                "product_weight_g": number(True),
                "product_length_cm": number(True),
                "product_height_cm": number(True),
                "product_width_cm": number(True),
            }
        ),
        "sellers": pa.DataFrameSchema(
            {
                "seller_id": text(),
                "seller_zip_code_prefix": number(),
                "seller_city": text(),
                "seller_state": pa.Column(str, pa.Check.isin(STATES)),
            }
        ),
        "geolocation": pa.DataFrameSchema(
            {
                "geolocation_zip_code_prefix": number(),
                "geolocation_lat": number(),
                "geolocation_lng": number(),
                "geolocation_city": text(),
                "geolocation_state": pa.Column(str, pa.Check.isin(STATES)),
            }
        ),
        "category_translation": pa.DataFrameSchema(
            {"product_category_name": text(), "product_category_name_english": text()}
        ),
    }


def apply_contracts(
    raw: dict[str, pd.DataFrame],
) -> tuple[dict[str, pd.DataFrame], pd.DataFrame, list[dict[str, Any]]]:
    """Return accepted typed rows, lossless quarantine evidence, and summaries."""
    if raw["orders"].empty:
        raise ValueError("Source contracts refuse an empty order population")
    clean: dict[str, pd.DataFrame] = {}
    evidence: list[dict[str, Any]] = []
    counts: dict[tuple[str, str, str, str], int] = defaultdict(int)

    def record(
        table: str, frame: pd.DataFrame, mask: pd.Series, rule: str, description: str, action: str
    ) -> None:
        affected = frame.loc[mask]
        counts[(table, rule, description, action)] += len(affected)
        for index in affected.index:
            original = raw[table].loc[index].to_dict()
            evidence.append(
                {
                    "table_name": table,
                    "source_row": int(index) + 2,
                    "rule": rule,
                    "description": description,
                    "action": action,
                    "original_row_json": json.dumps(original, default=str, ensure_ascii=False),
                }
            )

    for table, schema in schemas().items():
        frame = raw[table].copy()
        missing = set(schema.columns) - set(frame.columns)
        if missing:
            raise ValueError(f"{table}: missing required columns {sorted(missing)}")
        for column, spec in schema.columns.items():
            dtype = str(spec.dtype)
            if "datetime" in dtype:
                frame[column] = pd.to_datetime(frame[column], errors="coerce")
            elif dtype == "float64":
                frame[column] = pd.to_numeric(frame[column], errors="coerce").astype(float)
        frame["source_row"] = frame.index + 2
        frame["quality_rule"] = "accepted"
        try:
            schema.validate(frame, lazy=True)
        except pa.errors.SchemaErrors as exc:
            failures = exc.failure_cases
            indices = failures["index"].dropna().tolist()
            if not indices:
                raise ValueError(f"{table}: structural schema failure") from exc
            schema_mask = frame.index.isin(indices)
            record(
                table,
                frame,
                pd.Series(schema_mask, index=frame.index),
                "schema_violation",
                "Failed typed source contract",
                "reject",
            )
            frame = frame.loc[~schema_mask].copy()
            schema.validate(frame, lazy=True)
        keys = {
            "orders": ["order_id"],
            "customers": ["customer_id"],
            "products": ["product_id"],
            "sellers": ["seller_id"],
            "order_items": ["order_id", "order_item_id"],
            "order_payments": ["order_id", "payment_sequential"],
            "order_reviews": ["review_id", "order_id"],
            "category_translation": ["product_category_name"],
        }.get(table)
        if keys:
            duplicate = frame.duplicated(keys, keep="first")
            record(
                table,
                frame,
                duplicate,
                "duplicate_source_key",
                f"Duplicate key on {', '.join(keys)}; retain first source row",
                "reject",
            )
            frame = frame.loc[~duplicate].copy()
        clean[table] = frame

    orders = clean["orders"]
    missing_delivery = orders.order_status.eq("delivered") & orders.order_delivered_customer_date.isna()
    before_purchase = orders.order_delivered_customer_date < orders.order_purchase_timestamp
    record(
        "orders",
        orders,
        missing_delivery,
        "delivered_without_timestamp",
        "Delivered status requires delivery timestamp",
        "reject",
    )
    record(
        "orders",
        orders,
        before_purchase,
        "delivery_before_purchase",
        "Delivery timestamp precedes purchase",
        "reject",
    )
    clean["orders"] = orders.loc[~(missing_delivery | before_purchase)].copy()
    geo = clean["geolocation"]
    outside = ~geo.geolocation_lat.between(-33.8, 5.3) | ~geo.geolocation_lng.between(-73.99, -34.7)
    record(
        "geolocation",
        geo,
        outside,
        "coordinates_outside_brazil",
        "Latitude [-33.8,5.3], longitude [-73.99,-34.7]",
        "reject",
    )
    clean["geolocation"] = geo.loc[~outside].copy()
    products = clean["products"]
    dims = ["product_weight_g", "product_length_cm", "product_height_cm", "product_width_cm"]
    invalid = products[dims].isna().any(axis=1) | products[dims].le(0).any(axis=1)
    record(
        "products",
        products,
        invalid,
        "invalid_product_dimensions",
        "Missing or nonpositive weight or dimensions are unknown, never zero",
        "repair_null",
    )
    products.loc[invalid, "quality_rule"] = "invalid_dimensions_to_null"
    for dimension in dims:
        products.loc[products[dimension].le(0), dimension] = float("nan")
    reviews = clean["order_reviews"]
    reused = reviews.review_id.duplicated(keep=False)
    record(
        "order_reviews",
        reviews,
        reused,
        "review_id_reused",
        "Review ID is not globally unique; use (review_id,order_id)",
        "retain_composite_key",
    )
    reviews.loc[reused, "quality_rule"] = "review_id_scoped_to_order"
    # Reject orphan rows through the same lossless evidence path.
    for child, column, parent, parent_column in [
        ("orders", "customer_id", "customers", "customer_id"),
        ("order_items", "order_id", "orders", "order_id"),
        ("order_items", "product_id", "products", "product_id"),
        ("order_items", "seller_id", "sellers", "seller_id"),
        ("order_payments", "order_id", "orders", "order_id"),
        ("order_reviews", "order_id", "orders", "order_id"),
    ]:
        frame = clean[child]
        mask = ~frame[column].isin(clean[parent][parent_column])
        record(
            child,
            frame,
            mask,
            f"orphan_{column}",
            f"No accepted parent in {parent}.{parent_column}",
            "reject",
        )
        clean[child] = frame.loc[~mask].copy()
    summary = [
        {"table": table, "rule": rule, "count": count, "description": description, "action": action}
        for (table, rule, description, action), count in sorted(counts.items())
    ]
    quarantine = pd.DataFrame(
        evidence, columns=["table_name", "source_row", "rule", "description", "action", "original_row_json"]
    )
    return clean, quarantine, summary
