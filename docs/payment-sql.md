# When a correct-looking payment total is wrong

A delivered order can have several items and several payments. If a report joins
both tables directly to the order, every item gets a copy of every payment.
Summing distinct amounts can make that example pass. Try two customers who each
paid the same amount and the apparent fix drops a real payment.

## What counts

Count each payment row once when its order has delivered status and at least one
item at the time of the snapshot. An empty set contributes zero. An order with
no item is outside the metric even if a payment exists. A qualifying order
without a payment record makes the fixture incomplete. No order maturity model,
currency conversion, refunds or inference about repeated transactions applies.
The fixtures assume one currency and distinct payment events.

## How the check works

```mermaid
flowchart TD
    A[Synthetic orders, items and payments] --> B{Input checks}
    B -->|Invalid| C[Record the reason and skip scoring]
    B -->|Valid| D[Python sums eligible payment rows]
    B -->|Valid| E[DuckDB runs fixed SQL in memory]
    D --> F[Compare exact decimal totals]
    E --> F
    F --> G[Publish replayable JSON]
```

The [evaluator](../scripts/evaluate_payment_sql.py) checks parent keys, missing
payments, duplicate order IDs and monetary values before opening DuckDB. A
missing order differs from a known order with no items. Both an unmatched
item and an unmatched payment stop the check. An invalid fixture must fail
validation to appear in the quality section.

The reference counts eligible payment rows in Python without joining tables.
DuckDB runs each reviewed query on the same inputs with external access
disabled. A result passes only when the total equals the reference exactly.
The signed difference is the query result minus the reference. A null result
fails and has no numeric difference. Invalid fixtures are excluded from every
query denominator.

The replay compares the displayed amounts as strings. The scorer writes
validated prices and payments with two decimal places, so `1.0` and `1.00`
share one value for `SUM(DISTINCT ...)`. Both signed zeroes appear as `0.00`.
Keeping amounts as decimal strings also preserves adjacent cents near the
limit of `DECIMAL(18,2)`. The reference still counts both payment rows.

## Read the evidence

Open the [generated report](../web/public/payment-sql.json). The first fixture
isolates item multiplication. Compare the equal-payment and split-payment
fixtures before deciding whether distinct amounts solve it. The alternative
queries use an existence check or group the item keys before joining. The
status, empty and fractional cases check the metric boundary.

Gemini was explicitly prompted for both flawed and corrected SQL examples,
plus synthetic cases. Codex formatted the fixed queries, added edge cases,
implemented the independent calculation and ran the replay. These examples
demonstrate specific failure modes. The pass counts cannot estimate a
provider's accuracy on new questions.

## Reproduce offline

From the repository root in the existing Python 3.12 development environment
with DuckDB installed, run the following commands.

```sh
python scripts/evaluate_payment_sql.py --check
python -m unittest discover -s tests -p test_payment_sql.py -v
```

To rebuild the evidence after a reviewed fixture or SQL change, run
`python scripts/evaluate_payment_sql.py` and inspect the JSON diff. The
[tests](../tests/test_payment_sql.py) check the expected totals, the effect of
changing item count, the known query failures, rejected inputs and the
published report. The check command fails on missing or stale evidence.

## Release notes

This addition runs locally with no credentials or model requests. It accepts
no user SQL, uses no Olist records and leaves the [question interface](assistant.md),
its safety checks and its existing scorecard unchanged. The browser displays
stored results. It does not run model output.
