# Architecture

Northstar routes each business question through a common warehouse and metric layer.
The raw source, quarantine, staging, star schema and outcome calendar precede every
analytical module. Delivery, review and repeat-purchase outcomes have different
maturity windows. A purchase is retained when its outcome is censored; only metrics
that need that outcome are withheld.

Question modules sit above the governed metric layer so the report, dashboard and
workbook share their denominator and maturity definition. The `metric_orders` view
encodes eligible orders, delivered orders and delivered GMV. The YAML catalog defines
the aggregate business metrics. Model-specific calculations use that view and explicit
historical feature windows. They do not join raw payment and item rows and then sum
the multiplied result.

The data pipeline builds the schema through dbt. The source-to-mart path is visible
in generated lineage docs. An independent Python reconstruction compares the real
source facts with daily, weekly, monthly and state aggregate Parquet files. This
check cannot pass merely because the export and dashboard copied the same mistake.

The question map is the main presentation contract: question, answer, method,
limitations, query and annotated chart data. All business prose is computed by
templates. The renderer checks whole generated documents against the source manifest.
The browser receives a byte-equivalent manifest, self-hosted fonts, model evidence and
Parquet marts. DuckDB-WASM powers local exploration. The web app is statically exported.

The FastAPI service contains the same constrained assistant pipeline as the command
evaluation. A SQL parser enforces allowed tables and functions. A read-only DuckDB
connection disables external access, bounds result rows and interrupts slow queries.
PostgreSQL persists API questions and outcomes. SQLite supplies a local development
backend behind the same SQLModel schema. Independent connection and process tests
observe committed records after the request completes.

The Airflow DAG and Makefile share the ordered CLI stages. Docker is a deployment
option, not a local development requirement. Optional external model weights and
paid inference do not influence offline results or published accuracy claims.
