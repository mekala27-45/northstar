# Frontend verification

The canonical Olist static export was tested with `NEXT_PUBLIC_BASE_PATH=/northstar`. The production build passed and reports 119 kB of first-load JavaScript. The SQL parser and DuckDB runtime load on demand for the analyst workspace. Source fonts and runtime files are served locally, including the fonts' license notices.

`npm test` passed all 11 tests. These cover the read-only SQL boundary, the supplied palette requirements, ambiguity handling, and all 60 golden grammar statuses.

`npm run test:browser` passed all 10 Playwright tests against the static export. Checks include all 15 routes, chart series and table toggles, theme persistence and text contrast, the 390-pixel layout, forecast scenario changes, the 27-state geographic join, real Parquet queries, and injection refusals. One browser test executes all 40 answered golden questions and compares every CSV result cell with the independently computed oracle. See `artifacts/browser-results.json` and `artifacts/browser-assistant-evaluation.json`.

The earlier development-only reload failure came from Next's internal manifest loader while its generated files were changing. The production static export passes the same reload test. Playwright uses the static server by default, so run `npm run build` before `npm run test:browser`. To test a configured base path, pass the same `NEXT_PUBLIC_BASE_PATH` to build, server, and tests. Set `PLAYWRIGHT_BASE_URL` only when using an already-running server.

The final overview, chart evidence with KPI equations, question entry, and actual SQL result frames are in `../artifacts/demo`. Light, dark, and mobile screenshots are in `artifacts` and were visually inspected.

## Hosted verification

The same 10 browser tests passed against https://mekala27-45.github.io/northstar/ on 2026-09-22, including all 40 numerical browser execution cases. Hosted evidence is kept separately in `artifacts/hosted-browser-results.json` and `artifacts/hosted-browser-assistant-evaluation.json`; local records and demo frames remain unchanged.

Additional browser checks opened the actual executive memo, all four notebook tabs, and dbt warehouse documentation in their frames. The dbt project tree was expanded through models and marts to the `fact_orders` detail page, where its description, columns, and data tests rendered. No JavaScript errors were observed. Results are in `artifacts/hosted-document-results.json`, with representative hosted screenshots alongside it.

The unmodified dbt documentation bundle makes two transient requests for unresolved Angular icon templates, returning 404 before binding the real image sources. This occurs both locally and on the hosted site and does not prevent rendering. Its body element has zero height because the visible content is absolutely positioned; the verification checks visible headings and model details instead of the body bounding box. The local/hosted comparison is recorded in `artifacts/hosted-dbt-inspection.json`.

## Boundaries

- The static site uses the finite browser grammar when no API URL is configured. Browser questions are not durable API audit entries. The displayed server scorecard is labeled separately from the browser execution evidence.
- SQL is limited to approved tables and functions, 1,000 result rows, and a 12-second execution timeout. This is a browser resource boundary; it is not a general SQL service.
- The forecast scenario changes an explicit demand assumption and its projected interval. It does not retrain the model or change the held-out backtest. The observed interval undercoverage and unpromoted logistics model remain visible.
- The supplied categorical palette passes the brief's numerical requirements. Some pairs fail an additional inherited lightness-or-chroma heuristic, retained as advisory diagnostics. See `PALETTE.md` and `artifacts/palette-validation.json`.
- All analytical values, source dates, chart callouts, and model limits come from generated manifests. The KPI equations are labeled across mature cohorts to distinguish them from the latest comparable weekly hero measure.
