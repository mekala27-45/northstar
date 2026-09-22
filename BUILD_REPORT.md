# Northstar build report

Source: real_olist. Snapshot: 2018-10-17.

Python suite: 104 passing tests. Measured statement coverage: 93.93%.
Warehouse: 202 passing dbt tests and 96 passing metric/grain reconciliations.
Assistant: 60/60 independent golden cases.

Production browser suite: 10 passing tests, 0 failures. Every answered browser golden case was compared with its numerical oracle.

The workbook was recalculated in LibreOffice and checked against DuckDB. Changing a source input changed the summary by the expected amount.
Both Dockerfiles build. Linux model imports and the container API-to-PostgreSQL query path were exercised.

## KPI tree

```json
{
  "delivered_gmv": 13220248.930011733,
  "delivered_orders": 96470.0,
  "delivered_customers": 93350.0,
  "average_order_value": 137.0400013476908,
  "freight_ratio": 0.16627114297447473,
  "cancellation_rate": 0.006095782241759126,
  "on_time_rate": 0.9322690992018244,
  "average_review_score": 4.082742888091345,
  "placed_orders": 99433.0,
  "orders_per_customer": 1.033422603106588,
  "latest_week_gmv": 125412.50000000009,
  "latest_observed_week": "2018-08-20",
  "latest_comparable_week": "2018-08-20",
  "censored_weeks": 7,
  "sparse_month_min_orders": 100,
  "minimum_daily_source_orders": 10,
  "source_sparse_weeks": 21,
  "comparable_weeks": 84
}
```

## Will we hit next quarter?

ets was selected on the early folds; its mean backtest WAPE is 14.9%, with 37.5% measured interval coverage on untouched later folds.

### Forecast comparison

```json
[
  {
    "model": "naive",
    "wape": 0.1352260445,
    "wape_std": 0.0816600992,
    "mase": 1.1680638965,
    "mase_std": 0.7458293721,
    "selected_on_early_folds": false
  },
  {
    "model": "ets",
    "wape": 0.1486629318,
    "wape_std": 0.1099659453,
    "mase": 1.2733575884,
    "mase_std": 0.9697495391,
    "selected_on_early_folds": true
  },
  {
    "model": "moving_average",
    "wape": 0.1622116919,
    "wape_std": 0.097898767,
    "mase": 1.4036782756,
    "mase_std": 0.8868313133,
    "selected_on_early_folds": false
  },
  {
    "model": "lightgbm",
    "wape": 0.1698912269,
    "wape_std": 0.1156649718,
    "mase": 1.4791709058,
    "mase_std": 1.0433357394,
    "selected_on_early_folds": false
  },
  {
    "model": "seasonal_naive",
    "wape": 0.5746179768,
    "wape_std": 0.1196797883,
    "mase": 4.9784255726,
    "mase_std": 1.1623625874,
    "selected_on_early_folds": false
  }
]
```

### Order forecast comparison

```json
[
  {
    "model": "ets",
    "wape": 0.159510868,
    "wape_std": 0.0995941092,
    "mase": 1.4990925753,
    "mase_std": 0.91330879
  },
  {
    "model": "lightgbm",
    "wape": 0.1785664307,
    "wape_std": 0.1171802735,
    "mase": 1.6836483952,
    "mase_std": 1.0867739712
  },
  {
    "model": "moving_average",
    "wape": 0.1588636116,
    "wape_std": 0.1136906539,
    "mase": 1.519546649,
    "mase_std": 1.0970952785
  },
  {
    "model": "naive",
    "wape": 0.1599009838,
    "wape_std": 0.0977506412,
    "mase": 1.5043048548,
    "mase_std": 0.8896386858
  },
  {
    "model": "seasonal_naive",
    "wape": 0.5541058823,
    "wape_std": 0.1535391387,
    "mase": 5.3884011158,
    "mase_std": 1.7239790954
  }
]
```

### Order forecast

```json
[
  {
    "week": "2018-08-27",
    "orders_forecast": 1201.9738570262
  },
  {
    "week": "2018-09-03",
    "orders_forecast": 1204.5862478063
  },
  {
    "week": "2018-09-10",
    "orders_forecast": 1207.1159448112
  },
  {
    "week": "2018-09-17",
    "orders_forecast": 1209.5655656663
  },
  {
    "week": "2018-09-24",
    "orders_forecast": 1211.9376451376
  },
  {
    "week": "2018-10-01",
    "orders_forecast": 1214.2346377545
  },
  {
    "week": "2018-10-08",
    "orders_forecast": 1216.4589203493
  },
  {
    "week": "2018-10-15",
    "orders_forecast": 1218.6127945175
  }
]
```

## What should we fix in logistics?

lightgbm estimates late risk with heldout PR AUC 0.088 and calibration error 5.2%; 4 of 5 promotion gates pass.

### Heldout classifier scorecard

```json
[
  {
    "model": "base_rate",
    "roc_auc": 0.5,
    "pr_auc": 0.0349331398,
    "brier": 0.0339591592,
    "ece": 0.0156953389,
    "count": 19294,
    "base_rate": 0.0349331398
  },
  {
    "model": "logistic",
    "roc_auc": 0.7145759163,
    "pr_auc": 0.0719102548,
    "brier": 0.0375470225,
    "ece": 0.0488187809,
    "count": 19294,
    "base_rate": 0.0349331398
  },
  {
    "model": "lightgbm",
    "roc_auc": 0.7416468922,
    "pr_auc": 0.0876916275,
    "brier": 0.0364528932,
    "ece": 0.0518099526,
    "count": 19294,
    "base_rate": 0.0349331398
  }
]
```

### Promotion gates

```json
[
  {
    "name": "point_in_time",
    "passed": true,
    "threshold": "Every historical outcome predates the purchase",
    "actual": null
  },
  {
    "name": "holdout_size",
    "passed": true,
    "threshold": 100,
    "actual": 19294.0
  },
  {
    "name": "calibration",
    "passed": true,
    "threshold": 0.08,
    "actual": 0.0518099526
  },
  {
    "name": "brier_vs_base_rate",
    "passed": false,
    "threshold": 0.0339591592,
    "actual": 0.0364528932
  },
  {
    "name": "pr_auc_vs_base_rate",
    "passed": true,
    "threshold": 0.0349331398,
    "actual": 0.0876916275
  }
]
```

## Why are customers unhappy?

Late delivery is associated with -1.99 review stars after weighting; Portuguese text predicts the exact star rating with heldout macro F1 0.424.

### Sentiment scorecard by path

```json
[
  {
    "path": "majority_star",
    "status": "measured",
    "accuracy": 0.5251553714,
    "macro_f1": 0.1377316387,
    "holdout_reviews": 6758
  },
  {
    "path": "tfidf_logistic",
    "status": "measured",
    "accuracy": 0.6885173128,
    "macro_f1": 0.4244632452,
    "holdout_reviews": 6758
  },
  {
    "path": "multilingual_local",
    "status": "unavailable: no configured local model weights",
    "accuracy": null,
    "macro_f1": null,
    "holdout_reviews": 0
  }
]
```

## Which customers matter most?

3.0% of mature delivered customers repeat; BG/NBD holdout MAE is 0.013, versus 0.006 for predicting no repeat purchase.

### Purchase model calibration

```json
[
  {
    "calibration_bin": 1,
    "predicted": 0.0026531715,
    "actual": 0.0035965598,
    "customers": 6395
  },
  {
    "calibration_bin": 2,
    "predicted": 0.0031471867,
    "actual": 0.004535502,
    "customers": 6394
  },
  {
    "calibration_bin": 3,
    "predicted": 0.0036555902,
    "actual": 0.0051610885,
    "customers": 6394
  },
  {
    "calibration_bin": 4,
    "predicted": 0.0042371703,
    "actual": 0.0059421423,
    "customers": 6395
  },
  {
    "calibration_bin": 5,
    "predicted": 0.0049824025,
    "actual": 0.0062558649,
    "customers": 6394
  },
  {
    "calibration_bin": 6,
    "predicted": 0.0056231255,
    "actual": 0.0037535189,
    "customers": 6394
  },
  {
    "calibration_bin": 7,
    "predicted": 0.0064963149,
    "actual": 0.0068803753,
    "customers": 6395
  },
  {
    "calibration_bin": 8,
    "predicted": 0.0076593758,
    "actual": 0.005786675,
    "customers": 6394
  },
  {
    "calibration_bin": 9,
    "predicted": 0.0092154957,
    "actual": 0.0075070378,
    "customers": 6394
  },
  {
    "calibration_bin": 10,
    "predicted": 0.0219500386,
    "actual": 0.0140734949,
    "customers": 6395
  }
]
```

### Value-model holdout metrics

```json
[
  {
    "repeat_customers_modeled": 1183,
    "holdout_value_mae": 12.8792638304,
    "frequency_value_correlation": -0.0052758259
  }
]
```

## What is unusual this week?

The residual rule flags 79 daily metric observations; the largest materiality score occurs on 2017-11-24 in placed orders.

## Which sellers are at risk?

The selected logistic inactivity model has heldout PR AUC 0.505 and calibration error 4.1%; 1,485 recently active sellers receive a current scorecard.

### Seller heldout scorecard

```json
[
  {
    "model": "base_rate",
    "roc_auc": 0.5,
    "pr_auc": 0.2580539657,
    "brier": 0.1915122029,
    "ece": 0.0070771787,
    "count": 6115,
    "base_rate": 0.2580539657
  },
  {
    "model": "logistic",
    "roc_auc": 0.7765200116,
    "pr_auc": 0.5047288795,
    "brier": 0.1602721678,
    "ece": 0.0407250068,
    "count": 6115,
    "base_rate": 0.2580539657
  },
  {
    "model": "lightgbm",
    "roc_auc": 0.7753450505,
    "pr_auc": 0.50878531,
    "brier": 0.1598223946,
    "ece": 0.0419647259,
    "count": 6115,
    "base_rate": 0.2580539657
  }
]
```

### Seller promotion gates

```json
[
  {
    "name": "point_in_time",
    "passed": true,
    "threshold": "Every historical outcome predates the purchase",
    "actual": null
  },
  {
    "name": "holdout_size",
    "passed": true,
    "threshold": 100,
    "actual": 6115.0
  },
  {
    "name": "calibration",
    "passed": true,
    "threshold": 0.08,
    "actual": 0.0407250068
  },
  {
    "name": "brier_vs_base_rate",
    "passed": true,
    "threshold": 0.1915122029,
    "actual": 0.1602721678
  },
  {
    "name": "pr_auc_vs_base_rate",
    "passed": true,
    "threshold": 0.2580539657,
    "actual": 0.5047288795
  },
  {
    "name": "trainable_outcomes",
    "passed": true,
    "threshold": "Both outcome classes in every temporal partition",
    "actual": null
  }
]
```

## Quarantine

```json
[
  {
    "table": "category_translation",
    "rule": "duplicate_source_key",
    "count": 0,
    "description": "Duplicate key on product_category_name; retain first source row",
    "action": "reject"
  },
  {
    "table": "customers",
    "rule": "duplicate_source_key",
    "count": 0,
    "description": "Duplicate key on customer_id; retain first source row",
    "action": "reject"
  },
  {
    "table": "geolocation",
    "rule": "coordinates_outside_brazil",
    "count": 42,
    "description": "Latitude [-33.8,5.3], longitude [-73.99,-34.7]",
    "action": "reject"
  },
  {
    "table": "order_items",
    "rule": "duplicate_source_key",
    "count": 0,
    "description": "Duplicate key on order_id, order_item_id; retain first source row",
    "action": "reject"
  },
  {
    "table": "order_items",
    "rule": "orphan_order_id",
    "count": 8,
    "description": "No accepted parent in orders.order_id",
    "action": "reject"
  },
  {
    "table": "order_items",
    "rule": "orphan_product_id",
    "count": 0,
    "description": "No accepted parent in products.product_id",
    "action": "reject"
  },
  {
    "table": "order_items",
    "rule": "orphan_seller_id",
    "count": 0,
    "description": "No accepted parent in sellers.seller_id",
    "action": "reject"
  },
  {
    "table": "order_payments",
    "rule": "duplicate_source_key",
    "count": 0,
    "description": "Duplicate key on order_id, payment_sequential; retain first source row",
    "action": "reject"
  },
  {
    "table": "order_payments",
    "rule": "orphan_order_id",
    "count": 8,
    "description": "No accepted parent in orders.order_id",
    "action": "reject"
  },
  {
    "table": "order_reviews",
    "rule": "duplicate_source_key",
    "count": 0,
    "description": "Duplicate key on review_id, order_id; retain first source row",
    "action": "reject"
  },
  {
    "table": "order_reviews",
    "rule": "orphan_order_id",
    "count": 8,
    "description": "No accepted parent in orders.order_id",
    "action": "reject"
  },
  {
    "table": "order_reviews",
    "rule": "review_id_reused",
    "count": 1603,
    "description": "Review ID is not globally unique; use (review_id,order_id)",
    "action": "retain_composite_key"
  },
  {
    "table": "orders",
    "rule": "delivered_without_timestamp",
    "count": 8,
    "description": "Delivered status requires delivery timestamp",
    "action": "reject"
  },
  {
    "table": "orders",
    "rule": "delivery_before_purchase",
    "count": 0,
    "description": "Delivery timestamp precedes purchase",
    "action": "reject"
  },
  {
    "table": "orders",
    "rule": "duplicate_source_key",
    "count": 0,
    "description": "Duplicate key on order_id; retain first source row",
    "action": "reject"
  },
  {
    "table": "orders",
    "rule": "orphan_customer_id",
    "count": 0,
    "description": "No accepted parent in customers.customer_id",
    "action": "reject"
  },
  {
    "table": "products",
    "rule": "duplicate_source_key",
    "count": 0,
    "description": "Duplicate key on product_id; retain first source row",
    "action": "reject"
  },
  {
    "table": "products",
    "rule": "invalid_product_dimensions",
    "count": 6,
    "description": "Missing or nonpositive weight or dimensions are unknown, never zero",
    "action": "repair_null"
  },
  {
    "table": "sellers",
    "rule": "duplicate_source_key",
    "count": 0,
    "description": "Duplicate key on seller_id; retain first source row",
    "action": "reject"
  },
  {
    "table": "orders",
    "rule": "right_censored_delivery",
    "count": 20,
    "description": "Purchase within delivery observation window; retained and excluded only from delivery-based metrics",
    "action": "mark_censored"
  },
  {
    "table": "orders",
    "rule": "sparse_month",
    "count": 25,
    "description": "Calendar months with fewer than 100 accepted orders are not comparable",
    "action": "mark_not_comparable"
  }
]
```

## First automated insights

- Delivered GMV was R$ 71,026 above the selected model in its latest untouched backtest window.
- SP delivered GMV decreased by R$ 43,136 in the mature week beginning 2018-08-20, from R$ 113,939 to R$ 70,803.
- auto delivered GMV decreased by R$ 13,180 in the mature week beginning 2018-08-20, from R$ 18,156 to R$ 4,976.

## Remaining external and optional steps

- Remote Fly/Neon API deployment needs provider credentials and a verified allowance consistent with the zero-cost requirement.
- Power BI native report pages and an optional Tableau Public workbook are desktop deliverables. The extracts, relationships, theme and DAX are provided.
- The repository social preview image is provided in docs/social-preview.png. Applying it and pinning the repository require an authenticated GitHub browser session.
- Multilingual transformer weights, BERTopic embeddings, PySpark and Airflow runtime execution were not available or enabled. No quality results are claimed for them.
- The late-risk candidate failed promotion; forecast interval coverage is below its target. The seasonal forecast baseline did not outperform naive on the observed real-data folds.

## Repository layout

```text
packages/
  __init__.py
  api/__init__.py
  api/app.py
  api/store.py
  assistant/__init__.py
  assistant/budget.py
  assistant/evaluate.py
  assistant/golden.json
  assistant/grammar.py
  assistant/safety.py
  assistant/service.py
  contracts/__init__.py
  contracts/raw.py
  data/__init__.py
  data/dbt_metadata.py
  data/generator.py
  data/geography.py
  data/pipeline.py
  data/provenance.py
  exports/__init__.py
  exports/build.py
  metrics/__init__.py
  metrics/reconcile.py
  metrics/registry.py
  pipeline.py
  questions/__init__.py
  questions/build.py
  questions/common.py
  questions/evaluation.py
  questions/point_in_time.py
  questions/q01_business.py
  questions/q02_growth.py
  questions/q03_customers.py
  questions/q04_experience.py
  questions/q05_forecast.py
  questions/q06_logistics.py
  questions/q07_basket.py
  questions/q08_anomalies.py
  questions/q09_sellers.py
  render/__init__.py
  render/build.py
warehouse/
  dbt_project.yml
  macros/test_not_negative.sql
  macros/test_valid_range.sql
  metrics/metrics.yml
  profiles.yml
  tests/calendar_contiguous.sql
  tests/censoring_boundary.sql
  tests/delivery_metrics_exclude_censored.sql
  tests/delivery_timestamp_consistency.sql
  tests/nonempty_warehouse.sql
  tests/order_item_value_reconciles.sql
  tests/orders_no_fanout.sql
  tests/payment_value_reconciles.sql
  tests/review_score_reconciles.sql
  tests/snapshot_freshness.sql
sql/
  q01_business.explain.txt
  q01_business.sql
  q02_growth.explain.txt
  q02_growth.sql
  q03_customers.explain.txt
  q03_customers.sql
  q04_experience.explain.txt
  q04_experience.sql
  q05_forecast.explain.txt
  q05_forecast.sql
  q06_logistics.explain.txt
  q06_logistics.sql
  q07_basket.explain.txt
  q07_basket.sql
  q08_anomalies.explain.txt
  q08_anomalies.sql
  q09_sellers.explain.txt
  q09_sellers.sql
  q10_quality.explain.txt
  q10_quality.sql
  q11_ask.explain.txt
  q11_ask.sql
  q12_report.explain.txt
  q12_report.sql
notebooks/
  01_eda.ipynb
  02_reviews.ipynb
  03_forecast_selection.ipynb
  04_late_delivery_model.ipynb
report/
  memo.html
  memo.md
  templates/memo.html.j2
  templates/memo.md.j2
  templates/README.md.j2
  templates/RESULTS.md.j2
exports/
  northstar-executive.xlsx
  tableau/metric_orders.csv
  workbook_expected.json
powerbi/
  dim_customer.csv
  dim_customer.parquet
  dim_date.csv
  dim_date.parquet
  dim_geo.csv
  dim_geo.parquet
  dim_product.csv
  dim_product.parquet
  dim_seller.csv
  dim_seller.parquet
  fact_order_items.csv
  fact_order_items.parquet
  fact_orders.csv
  fact_orders.parquet
  fact_payments.csv
  fact_payments.parquet
  fact_reviews.csv
  fact_reviews.parquet
  measures.md
  metric_orders.csv
  metric_orders.parquet
  model.md
  theme.json
web/src/
  app/[slug]/page.tsx
  app/globals.css
  app/icon.svg
  app/layout.tsx
  app/page.tsx
  components/charts.tsx
  components/dashboard.tsx
  components/shell.tsx
  components/state-map.tsx
  components/workspace.tsx
  lib/duckdb-browser.d.ts
  lib/grammar.ts
  lib/sql.ts
  lib/types.ts
  lib/warehouse.ts
tests/
  test_analytics.py
  test_analytics_pipeline.py
  test_api_persistence.py
  test_assistant_review.py
  test_assistant_safety.py
  test_ci_contract.py
  test_integrated_outputs.py
  test_publication_gates.py
  test_warehouse.py
scripts/
  __init__.py
  build_demo_gif.py
  build_notebooks.py
  build_report.py
  check_no_em_dash.py
  check_published_numbers.py
  check_vocabulary.py
  reset_and_rederive.py
  validate_palette.js
docs/
  assistant.md
  censoring.md
  demo.gif
  metrics.md
  models.md
  releases/v0.1.0.md
  runbook.md
  social-preview.png
.github/workflows/
  ci.yml
  pages.yml
  release.yml
```
