# Observation windows and source coverage

The outcome calendar is derived from the source snapshot, not today's wall clock.
Delivery, review and repeat purchasing receive separate maturity flags. Data end dates
and calendar parameters are written to the manifest. Recent rows stay in the warehouse,
with their specific outcome flag determining which metrics can include them.

An observed outcome and adequate source coverage are different claims. Olist's purchase
records become sparse near the end of the download. A later isolated purchase does not
prove that the preceding weeks form a complete operational reporting feed. The weekly
and monthly comparison queries therefore also require a complete calendar period and
the declared minimum daily purchase count. This threshold is an explicit analytical
assumption, not proof that the original system captured every order.

The dashboard retains source-sparse periods and delivery-censored periods separately.
Tables expose observed_gmv, comparable, source_sparse and the comparability reason.
Forecast folds and automated weekly movers use the same comparable series. Historical
model features still require that their individual observations existed before the
prediction time, regardless of whether today's snapshot contains the eventual outcome.
