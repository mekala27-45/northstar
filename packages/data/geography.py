"""Validate and publish a genuine Natural Earth Brazil state extract."""

import json
import shutil
from pathlib import Path
from typing import Any

from packages.contracts.raw import STATES


def publish(root: Path) -> dict[str, Any]:
    path = root / "data/geo/brazil-states.geojson"
    document = json.loads(path.read_text(encoding="utf-8"))
    if document.get("type") != "FeatureCollection" or not document.get("features"):
        raise ValueError("Brazil geography must contain real polygon features")
    features = document["features"]
    for feature in features:
        props = feature["properties"]
        if props.get("adm0_a3") != "BRA":
            raise ValueError("Non-Brazil state in published geography")
        uf = props["iso_3166_2"].split("-")[-1]
        if uf not in STATES or feature["geometry"]["type"] not in {"Polygon", "MultiPolygon"}:
            raise ValueError("Invalid state code or polygon geometry")
        props["uf"] = uf
    if {feature["properties"]["uf"] for feature in features} != set(STATES) or len(features) != len(STATES):
        raise ValueError("Brazil state coverage is incomplete or duplicated")
    features.sort(key=lambda feature: feature["properties"]["uf"])
    path.write_text(json.dumps(document, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    destination = root / "web/public/data/brazil-states.geojson"
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(path, destination)
    return {
        "features": len(features),
        "bytes": destination.stat().st_size,
        "join_property": "uf",
        "license": "Public domain",
    }
