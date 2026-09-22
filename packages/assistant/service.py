"""Both query backends pass through the same validator and executor."""

from __future__ import annotations

import math
import os
from pathlib import Path
from typing import Any

from sqlalchemy import Engine

from packages.api.store import make_engine
from packages.assistant.budget import BudgetExceeded, reserve
from packages.assistant.grammar import catalog, parse_question
from packages.assistant.safety import UnsafeQuery, execute


def answer(
    root: Path, question: str, backend: str = "grammar", budget_engine: Engine | None = None
) -> dict[str, Any]:
    response: dict[str, Any] = {"backend": backend, "sql": None, "rows": [], "columns": []}
    try:
        parsed = parse_question(root, question)
        # Refusals and ambiguity never reach a paid provider.
        if parsed["status"] != "answered":
            return {**response, **parsed}
        sql = parsed["sql"]
        if backend == "litellm":
            budget = float(os.getenv("NORTHSTAR_LLM_BUDGET_USD", "0"))
            model = os.getenv("NORTHSTAR_MODEL", "")
            if not model or not math.isfinite(budget) or budget <= 0:
                return {
                    **response,
                    "status": "refused",
                    "message": "The paid backend is disabled by its spend ceiling.",
                }
            if not (root / "data/warehouse.duckdb").exists():
                raise FileNotFoundError("Build the warehouse before querying it.")
            try:
                from litellm import completion, cost_per_token
            except ImportError:
                return {
                    **response,
                    "status": "refused",
                    "message": "Install the optional llm dependency to enable this backend.",
                }

            prompt = (
                "Return only a SELECT query over metric_orders. No comments, markdown or CTEs. "
                "Columns: customer_state, seller_state, category, purchase_date, order_status, "
                "item_value, freight_value, payment_value, delivery_observed, review_score, is_late, "
                "customer_unique_id, seller_id, payment_type, delivered_gmv, delivered_order, eligible_order. "
                f"Metric definitions: {catalog(root)}. Question: {question}"
            )
            # Conservative token reserve before dispatch; provider pricing must be known.
            try:
                input_cost, output_cost = cost_per_token(
                    model=model, prompt_tokens=len(prompt.encode("utf-8")) + 64, completion_tokens=350
                )
            except Exception:
                return {
                    **response,
                    "status": "refused",
                    "message": "Provider pricing is unavailable; no request was dispatched.",
                }
            owned_engine = budget_engine is None
            engine = budget_engine or make_engine(
                os.getenv("NORTHSTAR_DATABASE_URL") or f"sqlite:///{root / 'data/audit.db'}"
            )
            try:
                response["spend"] = reserve(engine, float(input_cost + output_cost), budget)
            finally:
                if owned_engine:
                    engine.dispose()
            try:
                result = completion(
                    model=model,
                    messages=[{"role": "user", "content": prompt}],
                    max_tokens=350,
                    temperature=0,
                    timeout=10,
                    num_retries=0,
                )
            except Exception:
                return {
                    **response,
                    "status": "error",
                    "message": "The provider request failed. Its conservative spend reservation remains recorded.",
                }
            sql = str(result.choices[0].message.content)
        elif backend != "grammar":
            raise ValueError("Unknown assistant backend.")
        return {**response, **parsed, **execute(root, sql)}
    except UnsafeQuery as exc:
        return {**response, "status": "rejected", "message": str(exc)}
    except BudgetExceeded as exc:
        return {**response, "status": "refused", "message": str(exc)}
    except (FileNotFoundError, ValueError) as exc:
        return {**response, "status": "error", "message": str(exc)}
