# Northstar implementation contract

All project work is confined to this directory. Python package imports use `packages` from the repository root. Python entry point is `python -m packages.pipeline <command>`.

## Pipeline interfaces

- `packages.data.pipeline.build(root: Path, backend: str = "auto") -> dict` ingests raw CSVs (Olist if present, otherwise seeded), builds dbt DuckDB warehouse at `data/warehouse.duckdb`, writes `results/base_manifest.json` and exports Parquet marts to `web/public/data/`. Return base manifest.
- `packages.questions.build.build(root: Path) -> dict` queries the warehouse and returns the question map. Write `results/questions.json` and per-question Parquet. Base source metadata is read from `results/base_manifest.json`.
- Root integration merges base manifest, questions, assistant evaluation, and verification into `results/manifest.json` then copies to `web/public/data/manifest.json`.

## Warehouse columns

`fact_orders`: order_id, customer_id, customer_unique_id, purchase_date DATE, purchase_timestamp TIMESTAMP, delivered_date DATE nullable, estimated_date DATE, order_status, customer_state, seller_state, category, item_value DOUBLE, freight_value DOUBLE, payment_value DOUBLE, review_score DOUBLE nullable, review_text VARCHAR nullable, delivery_days DOUBLE nullable, is_late BOOLEAN nullable, delivery_observed BOOLEAN, review_observed BOOLEAN, repeat_observed BOOLEAN, weight_g DOUBLE, distance_km DOUBLE, seller_id, payment_type, installments INTEGER.

All monetary amounts are BRL. `item_value` sums order-item prices once at order grain. No joining payments/reviews to items before aggregation. Analysis of delivered GMV uses `delivery_observed AND order_status='delivered'`. Per-date `dim_date` includes date, delivery_observed, review_observed, repeat_observed. `fact_order_items` has order_id, order_item_id, product_id, seller_id, category, price, freight_value. Other star marts follow Olist source names.

`metric_orders` view aliases the governed `fact_orders` with the same columns and adds `delivered_gmv` (item_value when mature and delivered, otherwise zero), `eligible_order` (delivery_observed), `delivered_order` (delivery_observed and delivered). Models and charts use this governed view. Base manifest `metadata`: backend, as_of, seed, generated_at, raw_rows, order_count, censoring_days (delivery/review/repeat), data_hash. Base `quality`: quarantine list of {rule,table,count,description}, reconciliation list of {metric,grain,expected,actual,difference,passed}, dbt {passed,failed,total}, censoring list.

## Question and chart schema

Questions map keyed by `business`, `growth`, `customers`, `experience`, `forecast`, `logistics`, `basket`, `anomalies`, `sellers`, `quality`, `ask`, `report`. Each: {id,slug,title,answer,method,limitations: string[],north_star_link,charts: Chart[],tables?: Table[],metrics?: object,query: string}. All facts in prose must be generated from computed values, no prewritten sample numbers.

Chart: {id,title,type: 'line'|'bar'|'heatmap'|'scatter'|'area',x: string,series: [{key,label}],data: Record<string,string|number|boolean|null>[],callout,query,unit?: 'BRL'|'percent'|'number'|'days',censored_key?: string}. Table: {title,columns: string[],rows: object[]}.

Final manifest: {metadata,quality,questions,kpis: [{key,label,value,unit,detail}],insights: [{title,text,slug,query,materiality}],assistant: {scorecard,examples,...},capabilities: object}. Frontend must fetch `/data/manifest.json` relative to configured basePath. Do not hardcode analytical numbers.

## Collaboration ownership

- Warehouse agent: packages/data, packages/contracts, packages/metrics, data, warehouse, its own warehouse tests.
- Questions agent: packages/questions, SQL examples, model docs, analytical tests.
- Web agent: web except web/public/data generated outputs; browser UI tests.
- Root: scaffold/env, assistant, API, pipeline integration, exports, render/templates, orchestration, CI, documentation, deployment, final verification.

Agents must not change shared pyproject.toml or commit another agent's files. Send required dependencies to root. Use no em dash. Be candid about unsupported model paths; never invent test scores, reversals, measurements, history, or model availability.
