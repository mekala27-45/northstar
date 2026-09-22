# The metric we steer by

Weekly delivered GMV is the north star because it records merchandise value only
after an order reaches a delivered outcome. Placed orders alone can reward activity
that never reaches the customer. GMV is not platform revenue or profit: the dataset
does not supply take rates, unit economics or operating expenses. Freight, cancellation,
on-time delivery and reviews remain separate guardrails.

The warehouse catalog in warehouse/metrics/metrics.yml is the aggregate definition
registry. The metric_orders view supplies consistent outcome flags and delivered
merchandise value at one row per accepted order. Independent reconciliation checks
daily, weekly, monthly and state aggregates against reconstructed source facts.

Comparability is stricter than outcome maturity. A complete calendar period also needs
sufficient daily purchase coverage. The business module declares and tests its daily
count floor. Rows outside it remain available with their observed value and an explicit
source-sparsity flag. They do not become evidence that business demand collapsed.

The all-history KPI tree and latest comparable weekly hero use different periods.
The interface labels both: the tree decomposes all mature purchase cohorts, while the
hero identifies its precise comparable week. The Excel summary gives all mature
cohorts and its comparison chart uses the same eligible months as the question module.
