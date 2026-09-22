"""Atomically reserve cumulative spend before contacting a paid provider."""

import math
from typing import Any

from sqlalchemy import Engine, text


class BudgetExceeded(ValueError):
    """A provider call cannot be funded by the remaining durable budget."""


def reserve(engine: Engine, estimate_usd: float, ceiling_usd: float) -> dict[str, Any]:
    """Reserve a rounded-up upper bound. Uncertain failures keep their reservation.

    A conditional UPDATE is atomic on SQLite and Postgres. The ledger is global
    across models and processes using the same audit database. It never resets
    on restart or when the configured model changes.
    """
    if (
        not math.isfinite(estimate_usd)
        or not math.isfinite(ceiling_usd)
        or estimate_usd <= 0
        or ceiling_usd <= 0
    ):
        raise BudgetExceeded("Provider cost and cumulative budget must be finite positive amounts.")
    amount = math.ceil(estimate_usd * 1_000_000)
    ceiling = math.floor(ceiling_usd * 1_000_000)
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO spendbudget (budget_key, reserved_microusd, request_count) VALUES ('assistant_total', 0, 0) ON CONFLICT (budget_key) DO NOTHING"
            )
        )
        update = connection.execute(
            text(
                "UPDATE spendbudget SET reserved_microusd=reserved_microusd+:amount, request_count=request_count+1 WHERE budget_key='assistant_total' AND reserved_microusd+:amount<=:ceiling"
            ),
            {"amount": amount, "ceiling": ceiling},
        )
        if update.rowcount != 1:
            raise BudgetExceeded("The request exceeds the remaining cumulative spend ceiling.")
        row = connection.execute(
            text(
                "SELECT reserved_microusd, request_count FROM spendbudget WHERE budget_key='assistant_total'"
            )
        ).one()
    return {
        "reserved_usd": row[0] / 1_000_000,
        "remaining_usd": (ceiling - row[0]) / 1_000_000,
        "request_count": row[1],
        "reservation_usd": amount / 1_000_000,
        "policy": "Conservative pre-dispatch reservations persist, including uncertain provider failures.",
    }
