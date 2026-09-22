"""Fail closed when claims or copied browser evidence drift from the manifest."""

from __future__ import annotations

import json
from pathlib import Path

from packages.render.build import render


def check(root: Path) -> dict[str, int]:
    manifest = json.loads((root / "results/manifest.json").read_text(encoding="utf-8"))
    render(root, manifest, check=True)
    browser = json.loads((root / "web/public/data/manifest.json").read_text(encoding="utf-8"))
    if browser != manifest:
        raise ValueError("The browser evidence differs from the source manifest")
    if not manifest["quality"]["reconciliation"] or any(not row["passed"] for row in manifest["quality"]["reconciliation"]):
        raise ValueError("Reconciliation is missing or failed")
    if manifest["quality"]["dbt"]["failed"] or manifest["quality"]["dbt"]["passed"] < 100:
        raise ValueError("dbt quality gate failed")
    scorecard = manifest["assistant"]["scorecard"]
    if not scorecard or any(row["accuracy"] < (1 if row["category"] in {"injection", "out_of_scope"} else .8) for row in scorecard):
        raise ValueError("Assistant evaluation gate failed")
    if len(manifest["questions"]) != 12 or any(not q["answer"] for q in manifest["questions"].values()):
        raise ValueError("The question book is incomplete")
    for question in manifest["questions"].values():
        for chart in question["charts"]:
            if not chart["data"] or not chart["callout"] or not chart["query"]:
                raise ValueError("A chart has no measured evidence or callout")
    return {"documents": 4, "questions": len(manifest["questions"]), "assistant_cases": manifest["assistant"]["total"]}


if __name__ == "__main__":
    print(check(Path(__file__).resolve().parents[1]))
