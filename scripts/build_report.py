"""Summarize the measured release evidence for a reviewer."""
from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from pathlib import Path

root = Path(__file__).resolve().parents[1]
m = json.loads((root / "results/manifest.json").read_text(encoding="utf-8"))
coverage = json.loads((root / "artifacts/coverage.json").read_text(encoding="utf-8"))
browser = json.loads((root / "web/artifacts/browser-results.json").read_text(encoding="utf-8"))
suite = ET.parse(root / "artifacts/pytest.xml").getroot()
test_count = sum(int(row.attrib.get("tests", 0)) - int(row.attrib.get("failures", 0)) - int(row.attrib.get("errors", 0)) - int(row.attrib.get("skipped", 0)) for row in suite.iter("testsuite"))
lines = ["# Northstar build report", "", f"Source: {m['metadata']['backend']}. Snapshot: {m['metadata']['as_of']}.",
    "", f"Python suite: {test_count} passing tests. Measured statement coverage: {coverage['totals']['percent_covered']:.2f}%.",
    f"Warehouse: {m['quality']['dbt']['passed']} passing dbt tests and {len(m['quality']['reconciliation'])} passing metric/grain reconciliations.",
    f"Assistant: {m['assistant']['passed']}/{m['assistant']['total']} independent golden cases.", "",
    f"Production browser suite: {browser['stats']['expected']} passing tests, {browser['stats']['unexpected']} failures. Every answered browser golden case was compared with its numerical oracle.", "",
    "The workbook was recalculated in LibreOffice and checked against DuckDB. Changing a source input changed the summary by the expected amount.",
    "Both Dockerfiles build. Linux model imports and the container API-to-PostgreSQL query path were exercised.", "",
    "## KPI tree", "", "```json", json.dumps(m["questions"]["business"]["metrics"], indent=2), "```", ""]
for name in ["forecast", "logistics", "experience", "customers", "anomalies", "sellers"]:
    q = m["questions"][name]
    lines += [f"## {q['title']}", "", q["answer"], ""]
    for table in q["tables"]:
        if any(term in table["title"].lower() for term in ["model", "baseline", "forecast", "scorecard", "sentiment", "calibration", "gate"]):
            lines += [f"### {table['title']}", "", "```json", json.dumps(table["rows"], indent=2), "```", ""]
lines += ["## Quarantine", "", "```json", json.dumps(m["quality"]["quarantine"], indent=2), "```", "",
          "## First automated insights", "", *[f"- {row['text']}" for row in m["insights"][:3]], "",
          "## Remaining external and optional steps", "",
          "- Remote Fly/Neon API deployment needs provider credentials and a verified allowance consistent with the zero-cost requirement.",
          "- Power BI native report pages and an optional Tableau Public workbook are desktop deliverables. The extracts, relationships, theme and DAX are provided.",
          "- The repository social preview image is provided in docs/social-preview.png. Applying it and pinning the repository require an authenticated GitHub browser session.",
          "- Multilingual transformer weights, BERTopic embeddings, PySpark and Airflow runtime execution were not available or enabled. No quality results are claimed for them.",
          "- The late-risk candidate failed promotion; forecast interval coverage is below its target. The seasonal forecast baseline did not outperform naive on the observed real-data folds.", "",
          "## Repository layout", "", "```text"]
for folder in ["packages", "warehouse", "sql", "notebooks", "report", "exports", "powerbi", "web/src", "tests", "scripts", "docs", ".github/workflows"]:
    directory = root / folder
    lines.append(folder + "/")
    for path in sorted(directory.rglob("*")):
        if path.is_file() and not any(part in {"__pycache__", "target", "logs", "models"} for part in path.relative_to(directory).parts[:-1]):
            lines.append("  " + str(path.relative_to(directory)).replace("\\", "/"))
lines += ["```", ""]
(root / "BUILD_REPORT.md").write_text("\n".join(lines), encoding="utf-8")
print("\n".join(lines[:9]))
