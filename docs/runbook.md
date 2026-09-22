# Runbook

The repository can build on downloaded Olist CSVs or on a seeded fixture. Install
Python with uv, run `uv sync --frozen`, then `uv run python -m packages.pipeline build`.
Use the Makefile on systems with make. The CLI is the native Windows path.

The data stage validates and retains source rows, creates the warehouse through dbt,
executes its tests, generates lineage docs, and reconciles shipped metrics against
an independent source reconstruction. A failure stops the build before publishing.
Question modules then evaluate models; the assistant executes its golden questions;
assembly produces a source-bound manifest. Exports, prose and notebooks follow.

## Serving

Run `uv run uvicorn packages.api.app:app --host 127.0.0.1 --port 8000`. Run `npm ci`
then `npm run dev` in web. The API health endpoint reports warehouse availability
and the audit backend. The browser can query its shipped Parquet bundle without an API.
The user interface explicitly labels browser results and does not claim they entered
the server ledger.

For a deployed API set NORTHSTAR_DATABASE_URL to a Neon PostgreSQL connection string
and set NORTHSTAR_ALLOWED_ORIGINS to the published site origin. The database URL is
read from environment variables, never from the browser bundle. NORTHSTAR_API_TOKEN
can gate query and log requests. Do not put a server token in a public static build.
The default local demo is unauthenticated. The request body and SQL must be treated as
user content; logs retain only a question hash, outcome and audit identifier.

## Recovery

Fix the failed source rule or code and rerun the failed stage followed by its
dependents. Quarantine is evidence, not a deletion queue. Preserve the original
download and provenance fingerprint. Do not manually patch a KPI in the memo or web
bundle; the published-number gate deliberately refuses that drift.

To rebuild derived evidence, run `uv run python scripts/reset_and_rederive.py`.
Close API connections before replacing the warehouse. The script preserves raw files
and the audit database. A real-data manifest will intentionally differ from a seeded
CI manifest; both retain their source label.

## Desktop deliverables

The Excel summary formulas reference monthly data. The exporter also supplies the
order-grain long table. LibreOffice verification works on a disposable converted
copy and compares calculated values against independent DuckDB aggregates.
Power BI imports the extracted star schema, uses the relationships in powerbi/model.md,
and the DAX expressions in powerbi/measures.md. Native report visuals require Power BI
Desktop. Tableau receives an import-ready CSV. No native desktop workbook is claimed
until it has actually been authored and opened.

## Release

GitHub Pages builds the committed real-data bundle with the repository base path.
CI separately rederives the synthetic fixture so the download is not a test dependency.
Both source contexts are identified in their manifests. The API Dockerfile contains a
built warehouse. Configure provider credentials and verify a compatible zero-cost
allowance before using Fly. The static demo remains functional when no API is deployed.
