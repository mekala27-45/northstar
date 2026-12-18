# Northstar

**Is delivery getting worse, or have the newest orders simply had less time to arrive?** Northstar keeps recent purchases visible and gives each order 45 days before including it in delivery comparisons.

The warehouse covers **99,433 accepted orders** from `real_olist` as of 2018-10-17. The latest comparable week, beginning 2018-08-20, delivered R$ 125,413. Sparse source coverage and unobserved delivery outcomes are marked separately.

[**Open the dashboard**](https://mekala27-45.github.io/northstar/) · [Test AI-generated SQL](https://mekala27-45.github.io/northstar/sql-check/) · [Executive memo](report/memo.md) · [Results](RESULTS.md) · [Architecture](ARCHITECTURE.md) · [Reproduce the analysis](#run-locally)

[![Northstar dashboard showing the marketplace overview](web/artifacts/hosted-demo/01-overview.png)](https://mekala27-45.github.io/northstar/)

## Try two questions

Ask for **delivered GMV by state**. Inspect the SQL and compare it with the [metric definitions](warehouse/metrics/metrics.yml). Then ask **What is the profit?** The dataset records merchandise value but lacks the costs needed to calculate profit. The [query assistant](docs/assistant.md) should decline that question.

<details>
<summary>Watch the dashboard and a browser query</summary>

![Northstar overview and a warehouse query running in the browser](docs/demo.gif)

</details>

## Can a payment query pass by accident?

[Compare four Gemini queries](https://mekala27-45.github.io/northstar/sql-check/) on the same synthetic orders. A join that counts each payment once per item overstates the total. Using `SUM(DISTINCT ...)` seems to fix it until two customers pay the same amount.

Try the first query, then choose a case with repeated payments. DuckDB results are checked against an independent Python calculation. The [method and reproduction steps](docs/payment-sql.md) explain which records fail data-quality checks before scoring. The examples include deliberately incorrect queries and use no customer data.

## How it works

```mermaid
flowchart TD
    A["Order, item and payment files"] --> B["Python validation and quarantine"]
    B --> C["dbt staging and order facts"]
    C --> D["Metric definitions and outcome windows"]
    D --> E["DuckDB browser dashboard"]
    D --> F["Excel workbook and executive memo"]
    A --> G["Independent Python totals"]
    D --> H["Aggregate exports"]
    G --> I["Reconciliation checks"]
    H --> I
```

Joining raw items to payments can count the same purchase more than once. Northstar calculates metrics at the order level, then independently rebuilds totals from the source to catch mistakes shared by the dashboard and exports.

## Skills and evidence

| Skill | Implemented evidence |
| --- | --- |
| SQL and analytics engineering | [Warehouse](warehouse/models), [metric definitions](warehouse/metrics/metrics.yml), [query plans](sql) |
| Python and data contracts | [Pipeline](packages/data/pipeline.py), [contracts](packages/contracts/raw.py), [tests](tests) |
| Statistics | [Adjusted review drivers](packages/questions/q04_experience.py), [temporal evaluation](packages/questions/evaluation.py) |
| Machine learning and explanation | [Logistics](packages/questions/q06_logistics.py), [point-in-time guard](packages/questions/point_in_time.py) |
| Forecasting | [Backtest and selection](packages/questions/q05_forecast.py) |
| NLP | [Held-out Portuguese text model and topics](packages/questions/q04_experience.py) |
| Evaluated language interface | [Grammar, SQL safety and execution scorecard](packages/assistant), [independent evaluation](results/assistant_evaluation.json) |
| Orchestration | [Command pipeline](packages/pipeline.py), [Airflow DAG](dags/northstar.py), [Makefile](Makefile) |
| Quality and reconciliation | [dbt tests](warehouse/tests), [published evidence](results/base_manifest.json) |
| API and persistence | [FastAPI](packages/api/app.py), [independent process test](tests/test_api_persistence.py) |
| Excel | [Formula-driven executive workbook](exports/northstar-executive.xlsx), [exporter](packages/exports/build.py) |
| Power BI | [Star extracts, model and DAX](powerbi). Native report construction remains a desktop step. |
| Tableau | [Import-ready CSV](exports/tableau/metric_orders.csv). No published workbook is claimed. |
| Notebooks | [Executed analyses](notebooks) |
| Cloud and containers | [Workflows](.github/workflows), [API container](Dockerfile.api), [deployment record](artifacts/deployment.json) |
| Business communication | [Chief executive memo](report/memo.md), [decision log](DECISIONS.md) |
| Spark | Outside the current release. |

## Run locally

```sh
uv sync --frozen
uv run python -m packages.pipeline build
uv run uvicorn packages.api.app:app --host 127.0.0.1 --port 8000
cd web
npm ci
npm run dev
```

Open the web app at http://localhost:3007. The bundled site needs no key. The assistant can query the browser warehouse offline. Only questions sent to the API enter its durable audit log. Set NEXT_PUBLIC_API_URL before building to connect the live API.

Use `uv run python -m packages.pipeline data --backend synthetic` only in an empty working copy to generate reproducible demo data. The canonical build uses downloaded Olist CSVs under data/raw. Source rows and quarantine records stay local. The site includes governed aggregates and anonymized marts.

## Verification

```sh
uv run pytest --cov=packages
uv run ruff check packages tests scripts
uv run mypy packages
uv run python -m packages.pipeline verify
cd web
npm run typecheck
npm run build
npm test
```

The dbt run measured 202 passing tests and 0 failures. The grammar assistant matched 60 of 60 independently authored cases. See the [scorecard](RESULTS.md) for model limits and the [evaluation cases](results/assistant_evaluation.json) for expected and observed answers.

## Boundaries

Delivery requires 45 days of outcome maturity. Recent purchase cohorts remain visible as censored. GMV means merchandise item value, not marketplace fees or profit. Models describe historical marketplace behavior, with no claim of causal intervention uplift. The optional paid language and external NLP paths are unavailable unless configured and evaluated. Kafka, Kubernetes and real-time streaming are outside this daily batch project's scope. The model does not invent customer-level personal attributes.

## License

The code uses the [Apache License](LICENSE). Olist data and derived extracts use [CC BY-NC-SA](data/LICENSE), with [provenance and attribution](data/PROVENANCE.md). Data redistribution is noncommercial and retains attribution and share-alike terms.
