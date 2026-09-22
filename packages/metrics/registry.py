"""Read and validate published business metric definitions."""

from pathlib import Path
from typing import Any

import yaml


def read_metrics(root: Path) -> dict[str, dict[str, Any]]:
    document = yaml.safe_load((root / "warehouse/metrics/metrics.yml").read_text(encoding="utf-8"))
    metrics = document.get("metrics", [])
    if not metrics:
        raise ValueError("The metric registry is empty")
    required = {"name", "sql", "grain", "direction", "censoring_rule", "description"}
    names = [metric["name"] for metric in metrics]
    if len(names) != len(set(names)):
        raise ValueError("Metric names must be unique")
    for metric in metrics:
        if not required.issubset(metric):
            raise ValueError(f"Incomplete metric definition: {metric}")
    return {metric["name"]: metric for metric in metrics}
