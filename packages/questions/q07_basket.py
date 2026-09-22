"""Sparse category baskets and descriptive association rules."""

from pathlib import Path
from typing import Any

import duckdb
import pandas as pd
from mlxtend.frequent_patterns import apriori, association_rules
from mlxtend.preprocessing import TransactionEncoder

from .common import chart, evidence, question, table

SQL = """-- Distinct categories avoid counting repeated products as independent basket evidence.
SELECT i.order_id,list(DISTINCT i.category ORDER BY i.category) categories,count(*) items
FROM fact_order_items i JOIN metric_orders o USING(order_id)
WHERE o.delivered_order GROUP BY i.order_id ORDER BY i.order_id
"""


def run(root: Path, conn: duckdb.DuckDBPyConnection, metadata: dict[str, Any]) -> dict[str, Any]:
    baskets = conn.execute(SQL).df()
    transactions = [list(categories) for categories in baskets.categories]
    encoder = TransactionEncoder()
    encoded = encoder.fit(transactions).transform(transactions, sparse=True)
    matrix = pd.DataFrame(encoded.toarray(), columns=encoder.columns_, dtype=bool)
    minimum_support = max(5 / len(baskets), 0.0001)
    frequent = apriori(matrix, min_support=minimum_support, use_colnames=True, max_len=2)
    if any(frequent.itemsets.map(len) > 1):
        rules = association_rules(frequent, metric="confidence", min_threshold=0.01)
        rules = rules[
            (rules.lift > 1) & (rules.antecedents.map(len) == 1) & (rules.consequents.map(len) == 1)
        ].sort_values(["support", "lift"], ascending=False)
        rules = rules[["antecedents", "consequents", "support", "confidence", "lift"]].head(30)
        rules["antecedents"] = rules.antecedents.map(lambda v: ", ".join(sorted(v)))
        rules["consequents"] = rules.consequents.map(lambda v: ", ".join(sorted(v)))
        rules["supporting_orders"] = (rules.support * len(baskets)).round().astype(int)
    else:
        rules = pd.DataFrame(
            columns=["antecedents", "consequents", "support", "confidence", "lift", "supporting_orders"]
        )
    distribution = (
        baskets.assign(distinct_categories=baskets.categories.map(len))
        .groupby("distinct_categories")
        .size()
        .rename("orders")
        .reset_index()
    )
    single_item = float((baskets["items"] == 1).mean())
    single_category = float((baskets.categories.map(len) == 1).mean())
    evidence(root, conn, "q07_basket", SQL)
    return question(
        7,
        "basket",
        "What sells together?",
        f"{single_item:.1%} of delivered baskets have one item and {single_category:.1%} contain one category; the rule screen retains {len(rules)} candidates for testing.",
        "Apriori mines distinct category sets per mature delivered order. Rules require a minimum observed support, positive lift above independence, and directional confidence. Candidates are descriptive associations, not evidence that displaying a recommendation increases sales.",
        [
            "Thin multi-category support limits what this dataset can say about cross-sell. Single-category multi-item baskets do not supply cross-category rules.",
            "Rules are discovery results without multiplicity-adjusted significance or a holdout experiment. Validate conversion and customer value before shipping recommendations.",
        ],
        "Cross-sell could raise delivered order value, but sparse basket evidence favors testing repeat-purchase ideas too.",
        [
            chart(
                "basket-size",
                "How much cross-category evidence exists?",
                "bar",
                distribution,
                "distinct_categories",
                [("orders", "Delivered orders")],
                f"{single_category:.1%} of baskets contain only one category.",
                SQL,
            )
        ],
        SQL,
        {
            "single_item_share": single_item,
            "single_category_share": single_category,
            "rule_count": len(rules),
            "minimum_support": minimum_support,
            "baskets": len(baskets),
        },
        [table("Cross-sell candidates, not validated recommendations", rules)],
    )
