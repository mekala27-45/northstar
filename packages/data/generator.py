"""Deterministic synthetic Olist source tables, including auditable defects.

Distributions are deliberately simple. This is a platform demonstration, not
a statistical replica of Olist. The random stream and snapshot are fixed.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 20260922
AS_OF = pd.Timestamp("2018-10-17")
FILES = {
    "orders": "olist_orders_dataset.csv",
    "customers": "olist_customers_dataset.csv",
    "order_items": "olist_order_items_dataset.csv",
    "order_payments": "olist_order_payments_dataset.csv",
    "order_reviews": "olist_order_reviews_dataset.csv",
    "products": "olist_products_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "geolocation": "olist_geolocation_dataset.csv",
    "category_translation": "product_category_name_translation.csv",
}
STATES = {
    "AC": (-9.97, -67.81),
    "AL": (-9.65, -35.74),
    "AP": (0.03, -51.07),
    "AM": (-3.12, -60.02),
    "BA": (-12.97, -38.50),
    "CE": (-3.73, -38.52),
    "DF": (-15.79, -47.88),
    "ES": (-20.32, -40.34),
    "GO": (-16.68, -49.25),
    "MA": (-2.53, -44.30),
    "MT": (-15.60, -56.10),
    "MS": (-20.45, -54.62),
    "MG": (-19.92, -43.94),
    "PA": (-1.45, -48.49),
    "PB": (-7.12, -34.86),
    "PR": (-25.43, -49.27),
    "PE": (-8.05, -34.88),
    "PI": (-5.09, -42.80),
    "RJ": (-22.91, -43.17),
    "RN": (-5.79, -35.21),
    "RS": (-30.03, -51.23),
    "RO": (-8.76, -63.90),
    "RR": (2.82, -60.67),
    "SC": (-27.60, -48.55),
    "SP": (-23.55, -46.63),
    "SE": (-10.91, -37.07),
    "TO": (-10.18, -48.33),
}
CATEGORIES = {
    "cama_mesa_banho": "bed_bath_table",
    "beleza_saude": "health_beauty",
    "esporte_lazer": "sports_leisure",
    "moveis_decoracao": "furniture_decor",
    "informatica_acessorios": "computers_accessories",
    "utilidades_domesticas": "housewares",
    "relogios_presentes": "watches_gifts",
    "telefonia": "telephony",
    "brinquedos": "toys",
    "automotivo": "auto",
}


def generate(directory: Path, seed: int = SEED) -> dict[str, object]:
    """Write the real CSV schema and record designed and measured defect rates."""
    directory.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    state_names = list(STATES)
    state_weights = np.array(
        [12 if s == "SP" else 5 if s in ("RJ", "MG", "RS") else 1 for s in state_names], float
    )
    state_weights /= state_weights.sum()
    categories = list(CATEGORIES)
    geo = []
    for i, (state, (lat, lng)) in enumerate(STATES.items()):
        for j in range(4):
            geo.append(
                {
                    "geolocation_zip_code_prefix": 10000 + i * 100 + j,
                    "geolocation_lat": lat + rng.normal(0, 0.1),
                    "geolocation_lng": lng + rng.normal(0, 0.1),
                    "geolocation_city": f"city_{state.lower()}_{j}",
                    "geolocation_state": state,
                }
            )
    for i in (3, 43, 90):
        geo[i]["geolocation_lat"] = 48.0
    products = []
    for i in range(300):
        products.append(
            {
                "product_id": f"p{i:031x}",
                "product_category_name": categories[i % len(categories)],
                "product_name_lenght": int(rng.integers(15, 70)),
                "product_description_lenght": int(rng.integers(100, 1200)),
                "product_photos_qty": int(rng.integers(1, 6)),
                "product_weight_g": float(rng.uniform(100, 8000)),
                "product_length_cm": float(rng.uniform(8, 60)),
                "product_height_cm": float(rng.uniform(2, 50)),
                "product_width_cm": float(rng.uniform(8, 60)),
            }
        )
    for i in range(0, 300, 20):
        products[i]["product_weight_g"] = 0 if i % 40 else None
    sellers = []
    for i in range(100):
        state = str(rng.choice(state_names, p=state_weights))
        sellers.append(
            {
                "seller_id": f"s{i:031x}",
                "seller_zip_code_prefix": 10000 + state_names.index(state) * 100 + 1,
                "seller_city": f"city_{state.lower()}_1",
                "seller_state": state,
            }
        )
    rows: dict[str, list[dict[str, object]]] = {name: [] for name in FILES}
    rows["geolocation"] = geo
    rows["products"] = products
    rows["sellers"] = sellers
    rows["category_translation"] = [
        {"product_category_name": k, "product_category_name_english": v} for k, v in CATEGORIES.items()
    ]
    existing_customers: list[tuple[str, str]] = []
    order_num = 0
    for day in pd.date_range("2016-09-04", AS_OF):
        elapsed = (day - pd.Timestamp("2016-09-04")).days
        # The first two months intentionally fail the monthly minimum volume rule.
        intensity = 1.4 if elapsed < 58 else 34 + elapsed * 0.035
        intensity *= (1 + 0.27 * np.sin(2 * np.pi * elapsed / 28)) * (1.15 if day.dayofweek < 5 else 0.78)
        if day == pd.Timestamp("2017-11-24"):
            intensity *= 7
        for _ in range(int(rng.poisson(intensity))):
            oid, cid = f"o{order_num:031x}", f"c{order_num:031x}"
            if existing_customers and rng.random() < 0.08:
                unique_id, state = existing_customers[int(rng.integers(len(existing_customers)))]
            else:
                unique_id = f"u{order_num:031x}"
                state = str(rng.choice(state_names, p=state_weights))
                existing_customers.append((unique_id, state))
            purchase = day + pd.Timedelta(int(rng.integers(0, 1440)), unit="m")
            seller_index = int(rng.integers(100))
            # Staggered seller exits give seller inactivity a meaningful target.
            if seller_index < 20 and elapsed > 390 + seller_index * 12:
                seller_index = 20 + seller_index
            seller = sellers[seller_index]
            seller_state = str(seller["seller_state"])
            distance = float(
                np.hypot(
                    STATES[state][0] - STATES[seller_state][0], STATES[state][1] - STATES[seller_state][1]
                )
                * 106
            )
            lead_days = max(2, int(5 + distance / 220 + (seller_index % 9) * 1.6 + rng.normal(0, 4)))
            estimated = day + pd.Timedelta(int(rng.integers(15, 26)), unit="D")
            delivery = day + pd.Timedelta(lead_days, unit="D")
            status = (
                "canceled" if rng.random() < 0.025 else "unavailable" if rng.random() < 0.005 else "delivered"
            )
            if status == "delivered" and delivery > AS_OF:
                status = str(rng.choice(["shipped", "processing", "invoiced"]))
            delivery_value = delivery if status == "delivered" else pd.NaT
            if order_num % 211 == 0 and status == "delivered":
                delivery_value = pd.NaT
            elif order_num % 337 == 0 and status == "delivered":
                delivery_value = day - pd.Timedelta(1, unit="D")
            rows["orders"].append(
                {
                    "order_id": oid,
                    "customer_id": cid,
                    "order_status": status,
                    "order_purchase_timestamp": purchase,
                    "order_approved_at": purchase + pd.Timedelta(2, unit="h"),
                    "order_delivered_carrier_date": day + pd.Timedelta(2, unit="D")
                    if status == "delivered"
                    else pd.NaT,
                    "order_delivered_customer_date": delivery_value,
                    "order_estimated_delivery_date": estimated,
                }
            )
            rows["customers"].append(
                {
                    "customer_id": cid,
                    "customer_unique_id": unique_id,
                    "customer_zip_code_prefix": 10000 + state_names.index(state) * 100 + 2,
                    "customer_city": f"city_{state.lower()}_2",
                    "customer_state": state,
                }
            )
            n_items = 1 + int(rng.random() < 0.16) + int(rng.random() < 0.025)
            first_product = int(rng.integers(300))
            total = 0.0
            for k in range(n_items):
                product_index = first_product if k == 0 else int(rng.integers(300))
                # Furnishing orders have a modest housewares pairing pattern.
                if k and first_product % 10 == 3 and rng.random() < 0.55:
                    product_index = 5 + int(rng.integers(30)) * 10
                price = round(float(rng.lognormal(4.5 + (product_index % 10) * 0.04, 0.55)), 2)
                freight = round(8 + distance / 220 + rng.uniform(1, 12), 2)
                total += price + freight
                rows["order_items"].append(
                    {
                        "order_id": oid,
                        "order_item_id": k + 1,
                        "product_id": products[product_index]["product_id"],
                        "seller_id": seller["seller_id"],
                        "shipping_limit_date": day + pd.Timedelta(4, unit="D"),
                        "price": price,
                        "freight_value": freight,
                    }
                )
            parts = 2 if rng.random() < 0.03 else 1
            first_amount = round(total * 0.6, 2) if parts == 2 else round(total, 2)
            for part in range(parts):
                rows["order_payments"].append(
                    {
                        "order_id": oid,
                        "payment_sequential": part + 1,
                        "payment_type": "voucher"
                        if part
                        else str(rng.choice(["credit_card", "boleto", "debit_card"], p=[0.76, 0.2, 0.04])),
                        "payment_installments": int(rng.integers(1, 8)),
                        "payment_value": first_amount if part == 0 else round(total - first_amount, 2),
                    }
                )
            if (
                status == "delivered"
                and delivery + pd.Timedelta(5, unit="D") <= AS_OF
                and rng.random() < 0.84
            ):
                late = delivery > estimated
                score = int(
                    rng.choice(
                        [1, 2, 3, 4, 5],
                        p=[0.38, 0.22, 0.2, 0.1, 0.1] if late else [0.025, 0.025, 0.1, 0.23, 0.62],
                    )
                )
                phrases = {
                    1: [
                        "produto nao chegou no prazo muito atrasado",
                        "recebi produto quebrado embalagem danificada",
                    ],
                    2: ["entrega atrasada atendimento ruim", "produto diferente da foto qualidade ruim"],
                    3: ["produto bom mas entrega demorou", "qualidade regular poderia melhorar"],
                    4: ["produto bom entrega correta recomendo", "gostei da compra chegou bem"],
                    5: [
                        "excelente produto chegou rapido antes do prazo",
                        "otima qualidade muito satisfeito recomendo",
                    ],
                }
                rid = f"r{max(0, order_num - 1) if order_num % 157 == 0 else order_num:031x}"
                rows["order_reviews"].append(
                    {
                        "review_id": rid,
                        "order_id": oid,
                        "review_score": score,
                        "review_comment_title": "minha compra" if rng.random() < 0.35 else None,
                        "review_comment_message": str(rng.choice(phrases[score]))
                        if rng.random() < 0.75
                        else None,
                        "review_creation_date": delivery + pd.Timedelta(1, unit="D"),
                        "review_answer_timestamp": delivery + pd.Timedelta(5, unit="D"),
                    }
                )
            order_num += 1
    # An exact duplicate is distinct from the legitimate non-unique review ID.
    if rows["order_reviews"]:
        rows["order_reviews"].append(dict(rows["order_reviews"][12]))
    for name, records in rows.items():
        pd.DataFrame(records).to_csv(directory / FILES[name], index=False, date_format="%Y-%m-%d %H:%M:%S")
    manifest: dict[str, object] = {
        "backend": "seeded_generator",
        "seed": seed,
        "as_of": AS_OF.date().isoformat(),
        "description": "Simple daily Poisson order volumes with growth, four-week seasonality, a promotion spike, sparse opening months, repeated customers, and staggered seller exits.",
        "designed_defects": {
            "delivered_missing_timestamp": "every 211th eligible order",
            "delivery_before_purchase": "every 337th eligible order",
            "invalid_product_dimensions": "every 20th product",
            "nonunique_review_id": "every 157th eligible review reuses previous order index",
            "invalid_geolocation": "3 coordinates outside Brazil bounds",
            "exact_duplicate_review": "one repeated raw row",
            "sparse_months": "first 58 days use mean 1.4 orders per day",
            "right_censoring": "outcomes beyond the snapshot are unobserved",
        },
        "rows": {name: len(records) for name, records in rows.items()},
    }
    (directory / "generator_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest
