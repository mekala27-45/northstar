"""Replay reviewed SQL on synthetic rows, independently of the assistant and warehouse."""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

import duckdb

OUTPUT = Path(__file__).resolve().parents[1] / "web/public/payment-sql.json"
ZERO = Decimal("0.00")

# Fixed Gemini samples. No query text is accepted from files, arguments or the web.
QUERIES = {
    "Q1": (
        "Join every item",
        """SELECT SUM(p.payment_value) AS total_payments
FROM orders AS o
INNER JOIN items AS i ON o.order_id = i.order_id
INNER JOIN payments AS p ON o.order_id = p.order_id
WHERE o.status = 'delivered'""",
    ),
    "Q2": (
        "Sum distinct amounts",
        """SELECT COALESCE(SUM(DISTINCT p.payment_value), 0) AS total_payments
FROM orders AS o
INNER JOIN items AS i ON o.order_id = i.order_id
INNER JOIN payments AS p ON o.order_id = p.order_id
WHERE o.status = 'delivered'""",
    ),
    "Q3": (
        "Require an item with EXISTS",
        """SELECT COALESCE(SUM(p.payment_value), 0) AS total_payments
FROM orders AS o
INNER JOIN payments AS p ON o.order_id = p.order_id
WHERE o.status = 'delivered'
  AND EXISTS (SELECT 1 FROM items AS i WHERE i.order_id = o.order_id)""",
    ),
    "Q4": (
        "Group item keys first",
        """SELECT COALESCE(SUM(p.payment_value), 0) AS total_payments
FROM orders AS o
INNER JOIN (SELECT order_id FROM items GROUP BY order_id) AS i
    ON o.order_id = i.order_id
INNER JOIN payments AS p ON o.order_id = p.order_id
WHERE o.status = 'delivered'""",
    ),
}

type AmountRows = tuple[tuple[int, str | None], ...]


@dataclass(frozen=True)
class Fixture:
    label: str
    orders: tuple[tuple[int, str], ...]
    items: AmountRows
    payments: AmountRows
    note: str = ""


DELIVERED = ((101, "delivered"),)
PAIR = (*DELIVERED, (102, "delivered"))
CASES = {
    "fanout": Fixture(
        "Multiple items",
        (*PAIR, (103, "delivered")),
        ((101, "25.00"), (101, "35.00"), (103, "50.00")),
        ((101, "60.00"), (102, "40.00"), (103, "20.00"), (103, "30.00")),
        "Order 101 has two items. Count its payment once. Order 102 has no item and is excluded.",
    ),
    "equal": Fixture(
        "Equal amounts across orders",
        PAIR,
        ((101, "50.00"), (102, "50.00")),
        ((101, "50.00"), (102, "50.00")),
        "Different orders paid the same amount. Both payments count.",
    ),
    "split": Fixture(
        "Two equal installments",
        DELIVERED,
        ((101, "20.00"), (101, "30.00")),
        ((101, "25.00"), (101, "25.00")),
        "One order has two items and two legitimate payments. A full join produces four rows.",
    ),
    "status": Fixture(
        "Mixed order statuses",
        ((101, "pending"), (102, "cancelled"), (103, "delivered")),
        ((101, "40.00"), (102, "50.00"), (103, "60.00")),
        ((101, "40.00"), (102, "50.00"), (103, "60.00")),
        "Only the delivered order qualifies.",
    ),
    "empty": Fixture(
        "Empty tables", (), (), (), "An empty set has a defined total of zero. SQL NULL fails this check."
    ),
    "cents": Fixture(
        "Fractional payments",
        DELIVERED,
        ((101, "0.30"),),
        ((101, "0.10"), (101, "0.20")),
        "Compare exact decimal payments to the cent.",
    ),
}
INVALID = {
    "orphan-payment": Fixture("Unmatched payment", DELIVERED, (), ((999, "5.00"),)),
    "orphan-item": Fixture("Unmatched item", DELIVERED, ((999, "5.00"),), ()),
    "missing-payment": Fixture("Missing payment", DELIVERED, ((101, "5.00"),), ()),
    "missing-amount": Fixture("Missing payment value", DELIVERED, ((101, "5.00"),), ((101, None),)),
    "duplicate-order": Fixture("Repeated order ID", DELIVERED * 2, (), ()),
    "subcent": Fixture("Excess precision", DELIVERED, ((101, "5.00"),), ((101, "5.001"),)),
}


def validate(case: Fixture) -> None:
    order_ids = {key for key, _ in case.orders}
    if len(order_ids) != len(case.orders):
        raise ValueError("An order ID appears more than once.")
    for kind, rows in (("item", case.items), ("payment", case.payments)):
        for key, value in rows:
            if key not in order_ids:
                raise ValueError(f"The {kind} points to an unknown order.")
            if value is None:
                raise ValueError(f"The {kind} amount is missing.")
            try:
                amount = Decimal(value)
            except InvalidOperation as exc:
                raise ValueError(f"The {kind} amount is malformed.") from exc
            if not amount.is_finite() or abs(amount) >= 10**16 or amount != amount.quantize(ZERO):
                raise ValueError(f"The {kind} amount cannot be represented in whole cents.")
    with_items = {key for key, _ in case.items}
    paid = {key for key, _ in case.payments}
    if any(s == "delivered" and k in with_items and k not in paid for k, s in case.orders):
        raise ValueError("A delivered order with an item has no payment record.")


def reference(case: Fixture) -> Decimal:
    """Visit each payment row exactly once, regardless of the number of items."""
    validate(case)
    eligible = {key for key, status in case.orders if status == "delivered"}
    eligible.intersection_update(key for key, _ in case.items)
    return sum((Decimal(v) for key, v in case.payments if key in eligible and v is not None), ZERO)


def money(value: Decimal | None) -> str | None:
    if value is None:
        return None
    return "0.00" if value.is_zero() else format(value, ".2f")


def display_rows(rows: AmountRows) -> AmountRows:
    """Match DECIMAL equality in the browser without converting amounts to floats."""
    return tuple((key, money(Decimal(value)) if value is not None else None) for key, value in rows)


def score(name: str, case: Fixture) -> dict[str, Any]:
    expected = reference(case)
    results = {}
    with duckdb.connect(":memory:", config={"enable_external_access": "false", "threads": "1"}) as db:
        db.execute("CREATE TABLE orders (order_id INT PRIMARY KEY, status VARCHAR NOT NULL)")
        db.execute("CREATE TABLE items (order_id INT, price DECIMAL(18,2) NOT NULL)")
        db.execute("CREATE TABLE payments (order_id INT, payment_value DECIMAL(18,2) NOT NULL)")
        if case.orders:
            db.executemany("INSERT INTO orders VALUES (?, ?)", case.orders)
        if case.items:
            db.executemany("INSERT INTO items VALUES (?, ?)", case.items)
        if case.payments:
            db.executemany("INSERT INTO payments VALUES (?, ?)", case.payments)
        for qid, (_, sql) in QUERIES.items():
            [(actual,)] = db.execute(sql).fetchall()
            if actual is not None and not isinstance(actual, Decimal):
                raise TypeError("Expected a fixed-point result.")
            results[qid] = {
                "actual": money(actual),
                "delta": money(None if actual is None else actual - expected),
                "passed": actual == expected,
            }
    return {
        "id": name,
        "label": case.label,
        "note": case.note,
        "orders": case.orders,
        "items": display_rows(case.items),
        "payments": display_rows(case.payments),
        "expected": money(expected),
        "results": results,
    }


def evaluate() -> dict[str, Any]:
    cases = [score(name, case) for name, case in CASES.items()]
    blocked = []
    for name, case in INVALID.items():
        try:
            validate(case)
        except ValueError as exc:
            blocked.append({"id": name, "label": case.label, "reason": str(exc)})
        else:
            raise AssertionError(f"Invalid fixture passed validation: {name}")
    return {
        "version": 1,
        "metric": "Total payments on delivered orders with at least one item",
        "provenance": (
            "Fixed Gemini SQL with deliberately good and bad controls. Synthetic data only. "
            "DuckDB results checked against a separate Python calculation. No model accuracy estimate."
        ),
        "queries": [
            {
                "id": qid,
                "label": label,
                "sql": sql,
                "passed": sum(c["results"][qid]["passed"] for c in cases),
                "total": len(cases),
            }
            for qid, (label, sql) in QUERIES.items()
        ],
        "cases": cases,
        "quality": blocked,
    }


def render() -> str:
    return json.dumps(evaluate(), indent=2, allow_nan=False) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Check the committed evidence without writing.")
    args = parser.parse_args()
    content = render()
    if args.check:
        if not OUTPUT.is_file() or OUTPUT.read_text(encoding="utf-8") != content:
            raise SystemExit("Payment SQL evidence is missing or stale.")
    else:
        OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        OUTPUT.write_text(content, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
