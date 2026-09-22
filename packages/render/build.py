from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

TARGETS = {"README.md.j2": "README.md", "RESULTS.md.j2": "RESULTS.md",
           "memo.md.j2": "report/memo.md", "memo.html.j2": "report/memo.html"}


def outputs(root: Path, manifest: dict[str, Any]) -> dict[str, str]:
    if not manifest.get("questions") or not manifest.get("metadata", {}).get("data_hash"):
        raise ValueError("A nonempty, source-bound manifest is required before rendering.")
    env = Environment(loader=FileSystemLoader(root / "report/templates"), undefined=StrictUndefined,
                      autoescape=select_autoescape(["html", "html.j2"]), keep_trailing_newline=True)
    env.filters["number"] = lambda x: f"{x:,.0f}" if x is not None else "unavailable"
    env.filters["percent"] = lambda x: f"{x:.1%}" if x is not None else "unavailable"
    env.filters["decimal"] = lambda x: f"{x:.3f}" if isinstance(x, (int, float)) else str(x)
    return {target: env.get_template(template).render(m=manifest) for template, target in TARGETS.items()}


def render(root: Path, manifest: dict[str, Any] | None = None, check: bool = False) -> list[str]:
    if manifest is None:
        manifest = json.loads((root / "results/manifest.json").read_text(encoding="utf-8"))
    changed = []
    for target, content in outputs(root, manifest).items():
        path = root / target
        if check:
            if not path.exists() or path.read_text(encoding="utf-8") != content:
                changed.append(target)
        else:
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_text(content, encoding="utf-8")
    if check and changed:
        raise ValueError("Published-number gate differs: " + ", ".join(changed))
    return list(TARGETS.values())
