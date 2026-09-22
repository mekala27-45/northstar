# Northstar

How should a marketplace grow without hiding delivery failures? The latest comparable week, beginning 2018-08-20, delivered R$ 125,413; sparse source coverage and unobserved delivery outcomes are marked separately.

[Open the dashboard](https://mekala27-45.github.io/northstar/) | [Read the memo](report/memo.md) | [Measured results](RESULTS.md)

![Northstar overview and a real browser warehouse query](docs/demo.gif)

Source: **real_olist**, as of **2018-10-17**. The warehouse contains 99,433 accepted orders. Every dashboard, workbook and recommendation reads the governed order metrics.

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
| Spark | Optional scale path; not implemented or claimed as evaluated in this release. |

## Run locally

```sh
uv sync --frozen
uv run python -m packages.pipeline build
uv run uvicorn packages.api.app:app --host 127.0.0.1 --port 8000
cd web
npm ci
npm run dev
```

Open the web app at http://localhost:3007. The bundled site needs no key. The assistant can query the browser warehouse while the API is unavailable; local browser questions are not claimed as durable API audit rows. Set NEXT_PUBLIC_API_URL before building to connect the live API.

Use `uv run python -m packages.pipeline data --backend synthetic` only in an empty working copy to generate reproducible demo data. The canonical build uses downloaded Olist CSVs under data/raw. Source rows and quarantine records stay local; governed aggregates and anonymized marts ship with the site.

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

The dbt run measured 202 passing tests and 0 failures. The grammar assistant matched 60 of 60 independently authored cases. See RESULTS for the full scorecard and specific model limits.

## Boundaries

Delivery requires 45 days of outcome maturity. Recent purchase cohorts remain visible as censored. GMV means merchandise item value, not marketplace fees or profit. Models describe historical marketplace behavior, with no claim of causal intervention uplift. The optional paid language and external NLP paths are unavailable unless configured and evaluated. Kafka, Kubernetes and real-time streaming are outside this daily batch project's scope. The model does not invent customer-level personal attributes.

## License

Code: [Apache License](LICENSE). Olist data and derived extracts: [CC BY-NC-SA](data/LICENSE), with [provenance and attribution](data/PROVENANCE.md). Data redistribution is noncommercial and retains attribution and share-alike terms.
