"""Render source evidence from the downloaded files, never copied statistics."""

import hashlib
import json
from pathlib import Path

from packages.data.generator import FILES


def render(root: Path) -> None:
    manifest = json.loads((root / "results/base_manifest.json").read_text(encoding="utf-8"))
    metadata = manifest["metadata"]
    source = "data/raw" if metadata["backend"] == "real_olist" else "data/generated"
    lines = [
        "# Data provenance",
        "",
        "This file is rendered by `packages/data/provenance.py` from source bytes and the pipeline manifest.",
        "",
        f"The canonical backend is `{metadata['backend']}`. The source snapshot is `{metadata['as_of']}`, defined as the maximum purchase timestamp's date. It is an observation convention, not a claim that purchase collection continued uniformly through the date.",
        "",
        "Olist, Brazilian E-Commerce Public Dataset, is available from [the publisher's Kaggle page](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce). The source archive was downloaded through Kaggle's public dataset download endpoint on 2026-09-22. See `data/LICENSE` for source and derivative restrictions.",
        "",
        f"The ingestion fingerprint is `{metadata['data_hash']}`. It hashes each canonical filename followed by its original CSV bytes in the order declared by the loader. Raw CSVs remain unchanged; accepted partitions and quarantine are derived copies.",
        "",
        "| Source CSV | Raw rows | SHA-256 |",
        "| --- | ---: | --- |",
    ]
    for name, file in FILES.items():
        digest = hashlib.sha256((root / source / file).read_bytes()).hexdigest()
        lines.append(f"| `{file}` | {metadata['raw_rows'][name]} | `{digest}` |")
    archive = root / "data/raw/olist.zip"
    if archive.exists():
        lines.extend(
            ["", f"The downloaded archive SHA-256 is `{hashlib.sha256(archive.read_bytes()).hexdigest()}`."]
        )
    lines.extend(
        [
            "",
            "Anonymized customer and seller identifiers are source keys. The pipeline does not add names, email addresses, or other identifying fields. Raw review text is used as published by Olist.",
            "",
            "Order-item value is aggregated before payments and reviews are joined. A review ID reused across orders is preserved using a composite review/order key. Invalid timestamp rows and orphan children remain in quarantine; missing dimensions become null with the repair rule recorded.",
            "",
            "The generator is an independent synthetic backend for reproducible tests. Its distributions, phrase-library limitations, and injected defect patterns are documented in `data/generator/README.md` and its per-run manifest. Synthetic figures must retain their backend label.",
        ]
    )
    geo_path = root / "data/geo/source.json"
    if geo_path.exists():
        geo = json.loads(geo_path.read_text(encoding="utf-8"))
        lines.extend(
            [
                "",
                "## Geography",
                "",
                f"The Brazil polygons are extracted from [Natural Earth's admin-1 source]({geo['url']}), retrieved on `{geo['retrieved_on']}`. Source SHA-256: `{geo['sha256']}`.",
                "",
                f"Filtering `adm0_a3='BRA'` retains {geo['filtered_features']} states including the Federal District. Polygon coordinates and rings are unchanged. The `uf` property is copied from the official ISO subdivision code and used to join warehouse state abbreviations. No shapes were invented or simplified.",
                "",
                "Natural Earth declares its map data [public domain](https://www.naturalearthdata.com/about/terms-of-use/). The normalized extract is saved in `data/geo/brazil-states.geojson` and copied to the browser bundle.",
            ]
        )
    (root / "data/PROVENANCE.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
