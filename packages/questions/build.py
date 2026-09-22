"""Build every analytical answer from one immutable warehouse snapshot."""

import json
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from . import (
    q01_business,
    q02_growth,
    q03_customers,
    q04_experience,
    q05_forecast,
    q06_logistics,
    q07_basket,
    q08_anomalies,
    q09_sellers,
)
from .common import clean

MODULES = [
    q01_business,
    q02_growth,
    q03_customers,
    q04_experience,
    q05_forecast,
    q06_logistics,
    q07_basket,
    q08_anomalies,
    q09_sellers,
]


def build(root: Path) -> dict[str, Any]:
    results = root / "results"
    results.mkdir(exist_ok=True)
    metadata = json.loads((results / "base_manifest.json").read_text(encoding="utf-8"))["metadata"]
    questions = {}
    with duckdb.connect(str(root / "data" / "warehouse.duckdb"), read_only=True) as conn:
        for module in MODULES:
            answer = module.run(root, conn, metadata)
            answer["source"] = {"backend": metadata["backend"], "as_of": metadata["as_of"]}
            for figure in answer["charts"]:
                figure["source_backend"] = metadata["backend"]
                figure["as_of"] = metadata["as_of"]
                pd.DataFrame(figure["data"]).to_parquet(
                    results / f"q{answer['id']:02d}_{figure['id']}.parquet", index=False
                )
            questions[answer["slug"]] = answer
            (results / f"q{answer['id']:02d}.json").write_text(
                json.dumps(clean(answer), ensure_ascii=False, indent=2), encoding="utf-8"
            )
    (results / "questions.json").write_text(
        json.dumps(clean(questions), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return questions
