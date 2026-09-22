"""One pipeline order shared by the CLI, Makefile and optional Airflow DAG."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
STAGES = ("data", "questions", "assistant", "assemble", "exports", "render", "notebooks", "verify")


def read(root: Path, filename: str) -> dict[str, Any]:
    value = json.loads((root / filename).read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Expected an evidence object: {filename}")
    return value


def assemble(root: Path) -> dict[str, Any]:
    base = read(root, "results/base_manifest.json")
    questions = read(root, "results/questions.json")
    assistant = read(root, "results/assistant_evaluation.json")
    quality = base["quality"]
    failures = sum(not row["passed"] for row in quality["reconciliation"])
    common = {"charts": [], "metrics": {}, "north_star_link": "Trustworthy decisions require a consistent delivered-GMV denominator."}
    questions["quality"] = {**common, "id": 10, "slug": "quality", "title": "Is the data right?",
        "answer": f"The warehouse passes {quality['dbt']['passed']} dbt tests; {failures} metric reconciliation comparisons failed.",
        "method": "Preserve source defects with named quarantine reasons, apply outcome-specific maturity flags, and compare independent aggregates at each grain.",
        "limitations": ["Passing contracts does not prove that the original source recorded every real marketplace event."],
        "query": "SELECT * FROM dim_date ORDER BY date",
        "tables": [{"title": "Quarantine rules", "columns": ["rule", "table", "count", "description"], "rows": quality["quarantine"]},
                   {"title": "Outcome calendar", "columns": ["metric", "days", "observed_dates", "censored_dates", "latest_observed_date"], "rows": quality["censoring"]}]}
    questions["ask"] = {**common, "id": 11, "slug": "ask", "title": "Can I ask my own question?",
        "answer": f"The offline grammar matched {assistant['passed']} of {assistant['total']} independently authored execution cases.",
        "method": "Parse a supported metric question, validate an allow-listed SELECT, cap rows, execute read-only, and record the API outcome in a separate durable ledger.",
        "limitations": ["The grammar has a finite vocabulary. Paid-provider accuracy is unmeasured. Browser-only requests have no server audit record."],
        "query": "SELECT SUM(delivered_gmv) AS value FROM metric_orders",
        "tables": [{"title": "Execution scorecard", "columns": ["category", "backend", "passed", "total", "accuracy"], "rows": assistant["scorecard"]}]}
    questions["report"] = {**common, "id": 12, "slug": "report", "title": "What should we do?",
        "answer": "Pilot delivery-reliability interventions before broad cross-sell spending; obtain operating costs and randomized evidence before scaling.",
        "method": "A fixed memo template draws every measured claim from the question manifest and lists its source queries.",
        "limitations": ["Operating costs and causal intervention effects are absent from this historical dataset."],
        "query": questions["logistics"]["query"], "tables": []}
    import duckdb

    from packages.questions.common import evidence
    auxiliary_queries = {
        "quality": """-- Lag locates the exact point where outcome maturity changes.
WITH changes AS (SELECT date,delivery_observed,review_observed,repeat_observed,
LAG(delivery_observed) OVER (ORDER BY date) AS prior_delivery,
LAG(review_observed) OVER (ORDER BY date) AS prior_review,
LAG(repeat_observed) OVER (ORDER BY date) AS prior_repeat FROM dim_date)
SELECT * FROM changes WHERE delivery_observed IS DISTINCT FROM prior_delivery
OR review_observed IS DISTINCT FROM prior_review OR repeat_observed IS DISTINCT FROM prior_repeat ORDER BY date""",
        "ask": """-- Ranking after governed aggregation preserves order grain.
WITH state_value AS (SELECT customer_state,SUM(delivered_gmv) AS value FROM metric_orders GROUP BY 1)
SELECT *,DENSE_RANK() OVER (ORDER BY value DESC) AS value_rank FROM state_value ORDER BY value_rank""",
        "report": """-- Prioritize descriptive late-order burden without deploying an unpromoted model.
WITH burden AS (SELECT seller_id,COUNT(*) FILTER (WHERE is_late) AS late_orders,
COUNT(*) AS delivered_orders,AVG(review_score) AS mean_review FROM metric_orders
WHERE delivered_order GROUP BY 1 HAVING COUNT(*) >= 30)
SELECT *,SUM(late_orders) OVER (ORDER BY late_orders DESC,seller_id ROWS UNBOUNDED PRECEDING)
/NULLIF(SUM(late_orders) OVER (),0) AS cumulative_late_share FROM burden
ORDER BY late_orders DESC,seller_id LIMIT 20""",
    }
    with duckdb.connect(str(root / "data/warehouse.duckdb"), read_only=True) as con:
        for slug, query in auxiliary_queries.items():
            questions[slug]["query"] = query
            evidence(root, con, f"q{questions[slug]['id']:02d}_{slug}", query)
    metrics = questions["business"]["metrics"]
    kpis = [{"key": key, "label": label, "value": metrics[key], "unit": unit, "detail": detail} for key, label, unit, detail in [
        ("latest_week_gmv", "Weekly delivered GMV", "BRL", "Latest comparable week: " + str(metrics["latest_observed_week"])),
        ("delivered_orders", "Delivered orders", "number", "All mature purchase cohorts"),
        ("average_order_value", "Average order value", "BRL", "Mature delivered merchandise"),
        ("on_time_rate", "On-time delivery", "percent", "Mature delivered orders"),
        ("average_review_score", "Review score", "number", "Review-mature purchases"),
    ]]
    insights: list[dict[str, Any]] = []
    for slug in ["logistics", "growth", "experience", "anomalies", "basket", "sellers"]:
        question = questions[slug]
        insights.append({"title": question["title"], "text": question["answer"], "slug": slug,
                         "query": question["query"], "materiality": len(insights)})
    measured_insights = questions["anomalies"]["metrics"].get("insights")
    if measured_insights:
        insights = measured_insights
    deployment_path = root / "artifacts/deployment.json"
    deployment = read(root, "artifacts/deployment.json") if deployment_path.exists() else {"site_url": None, "api_url": None, "status": "local"}
    manifest = {**base, "questions": questions, "kpis": kpis, "insights": insights, "assistant": assistant,
                "reconciliation_failures": failures, "deployment": deployment,
                "capabilities": {"warehouse": "Executed dbt with labeled source data and independent metric reconciliation",
                  "api": "FastAPI with PostgreSQL and SQLite persistence tests", "assistant": "Offline grammar evaluated; paid path disabled",
                  "nlp": "Held-out TF-IDF baseline and NMF topics; external model weights not downloaded",
                  "powerbi": "Star schema extracts, DAX and theme; native desktop report not created",
                  "tableau": "CSV extract only", "airflow": "DAG provided; native Windows execution unavailable",
                  "spark": "Optional scale path not installed", "hosting": deployment["status"]}}
    write_manifest(root, manifest)
    return manifest


def write_manifest(root: Path, manifest: dict[str, Any]) -> None:
    from packages.assistant.grammar import ALIASES, DIMENSIONS, catalog
    manifest["assistant"]["metric_catalog"] = catalog(root)
    text = json.dumps(manifest, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    for path in [root / "results/manifest.json", root / "web/public/data/manifest.json"]:
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(text, encoding="utf-8")
    grammar = {"metrics": catalog(root), "aliases": ALIASES, "dimensions": DIMENSIONS}
    (root / "web/public/data/grammar.json").write_text(json.dumps(grammar, indent=2) + "\n", encoding="utf-8")


def run_stage(stage: str, root: Path = ROOT, backend: str = "auto") -> Any:
    print(f"Northstar: {stage}", flush=True)
    if stage == "data":
        from packages.data.pipeline import build as build_data
        return build_data(root, backend)
    if stage == "questions":
        from packages.questions.build import build as build_questions
        return build_questions(root)
    if stage == "assistant":
        from packages.assistant.evaluate import evaluate
        return evaluate(root)
    if stage == "assemble":
        return assemble(root)
    if stage == "exports":
        from packages.data.geography import publish
        from packages.data.provenance import render as render_provenance
        from packages.exports.build import build as build_exports
        publish(root)
        render_provenance(root)
        manifest = read(root, "results/manifest.json")
        manifest["exports"] = build_exports(root, manifest)
        write_manifest(root, manifest)
        public = root / "web/public/exports"
        public.mkdir(exist_ok=True)
        shutil.copyfile(root / "exports/northstar-executive.xlsx", public / "northstar-executive.xlsx")
        return manifest["exports"]
    if stage == "render":
        from packages.render.build import render
        result = render(root)
        public = root / "web/public/report"
        public.mkdir(exist_ok=True)
        shutil.copyfile(root / "report/memo.html", public / "memo.html")
        return result
    if stage == "notebooks":
        from scripts.build_notebooks import build as build_notebooks
        return build_notebooks(root)
    if stage == "verify":
        from scripts.check_published_numbers import check
        return check(root)
    raise ValueError(f"Unknown pipeline stage: {stage}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=[*STAGES, "build"])
    parser.add_argument("--backend", default="auto", choices=["auto", "real", "synthetic"])
    args = parser.parse_args()
    for stage in STAGES if args.command == "build" else [args.command]:
        run_stage(stage, ROOT, args.backend)
    if args.command == "build":
        manifest = read(ROOT, "results/manifest.json")
        print(json.dumps({"kpi_tree": manifest["questions"]["business"]["metrics"],
            "forecast": manifest["questions"]["forecast"]["metrics"],
            "logistics": manifest["questions"]["logistics"]["metrics"],
            "sentiment": manifest["questions"]["experience"]["metrics"],
            "assistant": manifest["assistant"]["scorecard"], "quarantine": manifest["quality"]["quarantine"],
            "insights": manifest["insights"][:3], "availability": manifest["capabilities"]}, indent=2))


if __name__ == "__main__":
    main()
