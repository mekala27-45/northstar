"""Execute compact notebooks against the canonical pipeline evidence."""
# mypy: disable-error-code=no-untyped-call

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import nbformat
from nbconvert import HTMLExporter
from nbconvert.preprocessors import ExecutePreprocessor

SPECS = [
    ("01_eda", "The boundary in the business calendar", "business", "growth"),
    ("02_reviews", "What survives adjustment in customer reviews?", "experience", "experience"),
    ("03_forecast_selection", "A forecast earns its place against a baseline", "forecast", "forecast"),
    ("04_late_delivery_model", "Calibrated logistics risk at purchase time", "logistics", "sellers"),
]


def build(root: Path) -> list[str]:
    source = root / "notebooks"
    target = root / "web/public/notebooks"
    source.mkdir(exist_ok=True)
    target.mkdir(exist_ok=True, parents=True)
    outputs = []
    for filename, title, slug, secondary in SPECS:
        notebook = nbformat.v4.new_notebook()
        notebook.metadata.kernelspec = {"display_name": "Python 3", "language": "python", "name": "python3"}
        cells: list[Any] = [nbformat.v4.new_markdown_cell(f"# {title}\n\nThis notebook reads the source-bound evidence produced by the tested pipeline. It does not contain a second business definition."),
            nbformat.v4.new_code_cell("from pathlib import Path\nimport json\nimport pandas as pd\nroot = Path.cwd()\nif not (root / 'results/manifest.json').exists(): root = root.parent\nm = json.loads((root / 'results/manifest.json').read_text(encoding='utf-8'))\nprint(m['metadata']['backend'], m['metadata']['as_of'], m['metadata']['data_hash'])"),
            nbformat.v4.new_code_cell(f"q = m['questions']['{slug}']\nprint(q['answer'])\nprint(q['method'])\nfor item in q['limitations']: print(item)"),
            nbformat.v4.new_code_cell("for item in q['tables']:\n    print(item['title'])\n    display(pd.DataFrame(item['rows']).head(12))"),
            nbformat.v4.new_markdown_cell("## A dead end, retained with its result")]
        if slug == "business":
            code = "import duckdb\nwith duckdb.connect(str(root / 'data/warehouse.duckdb'), read_only=True) as con:\n    naive = con.execute(\"SELECT strftime(purchase_date, '%Y-%m') AS month, SUM(CASE WHEN order_status='delivered' THEN item_value ELSE 0 END) naive_gmv, bool_and(delivery_observed) mature FROM metric_orders GROUP BY 1 ORDER BY 1\").df()\ndisplay(naive.tail())\nprint('Dead end: compare the incomplete tail directly. Its missing maturity flag makes that trend uninterpretable; it was excluded from period comparisons by rule.')"
        else:
            code = "for item in q['tables']:\n    title = item['title'].lower()\n    if any(token in title for token in ['baseline','model','comparison','score','calibration']):\n        print(item['title'])\n        display(pd.DataFrame(item['rows']))\nprint('Dead end under evaluation: accept a complex model because it fits the training data. The held-out comparison above decides what is retained; the baseline remains in the evidence.')"
        cells += [nbformat.v4.new_code_cell(code),
                  nbformat.v4.new_code_cell(f"print(m['questions']['{secondary}']['answer'])"),
                  nbformat.v4.new_markdown_cell("## What moved into the pipeline and what did not\n\nThe governed maturity flags, independently evaluated comparisons and selected results are in the question module. The naive in-sample selection rule did not become a published model-quality claim. The tables above retain every evaluated baseline.")]
        notebook.cells = cells
        ExecutePreprocessor(timeout=180, kernel_name="python3").preprocess(notebook, {"metadata": {"path": str(root)}})
        nbformat.write(notebook, source / f"{filename}.ipynb")
        html, _ = HTMLExporter(template_name="lab").from_notebook_node(notebook)
        (target / f"{filename}.html").write_text(html, encoding="utf-8")
        outputs.append(filename)
    (root / "results/notebook_execution.json").write_text(json.dumps({"executed": outputs, "count": len(outputs)}, indent=2) + "\n", encoding="utf-8")
    return outputs
