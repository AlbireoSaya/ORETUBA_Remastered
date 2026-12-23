"""Read-only OTA original ELG origin overlay for unified-catalog calls."""

from __future__ import annotations

import json
import sqlite3
from copy import deepcopy
from functools import lru_cache
from pathlib import Path
from typing import Any, Mapping


SCHEMA = "ota-original-elg-origin-overlay/1"
R07_CATALOG_SHA256 = "d7c9627a1814d8cd97f7711d4f74325b57911a34f8034acdd2208205f84819b9"
_OVERLAY_PATH = Path(__file__).with_name("origin-overlay.json")


@lru_cache(maxsize=1)
def load_origin_map() -> dict[str, list[int]]:
    """Load the single OTA source-key map; media payloads are not included."""
    doc = json.loads(_OVERLAY_PATH.read_text(encoding="utf-8"))
    if doc.get("schema") != SCHEMA:
        raise ValueError(f"Unexpected origin overlay schema: {doc.get('schema')!r}")
    if doc.get("baseline", {}).get("catalog_sha256") != R07_CATALOG_SHA256:
        raise ValueError("Origin overlay does not target the fixed unified取件-r07 catalog")
    entries = doc.get("entries")
    if not isinstance(entries, dict):
        raise ValueError("Origin overlay entries must be an object keyed by source asset key")
    return {key: value["native_origin"] for key, value in entries.items()}


def compose_geometry(source: str, asset_key: str, geometry: Mapping[str, Any]) -> dict[str, Any]:
    """Return a copied geometry with only an absent OTA native_origin filled.

    Existing non-null origins are preserved. Other sources, unknown keys, the
    OTA LAG animation, and all non-origin geometry fields pass through intact.
    """
    if not isinstance(geometry, Mapping):
        raise TypeError("geometry must be a mapping")
    result = deepcopy(dict(geometry))
    if source != "OTA" or result.get("native_origin") is not None:
        return result
    origin = load_origin_map().get(asset_key)
    if origin is not None:
        result["native_origin"] = list(origin)
    return result


def compose_call_geometry(call: Mapping[str, Any]) -> dict[str, Any]:
    """Compose geometry from an asset_call row (pass dict(row) for sqlite3.Row)."""
    if "geometry" in call and isinstance(call["geometry"], Mapping):
        geometry = call["geometry"]
    elif call.get("geometry_json") is not None:
        geometry = json.loads(call["geometry_json"])
    else:
        raise ValueError("asset_call row has no geometry/geometry_json")
    return compose_geometry(str(call["source"]), str(call["asset_key"]), geometry)


def read_call_geometry(catalog_path: str | Path, use_id: int) -> dict[str, Any]:
    """Read one call from the fixed r07 SQLite catalog without writing to it."""
    catalog = Path(catalog_path).resolve()
    manifest_path = catalog.with_name("manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if (manifest.get("version") != "统一取件-r07" or
            manifest.get("catalog_sha256") != R07_CATALOG_SHA256):
        raise ValueError("catalog manifest is not the fixed unified取件-r07 baseline")
    uri = catalog.as_uri() + "?mode=ro&immutable=1"
    with sqlite3.connect(uri, uri=True) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute(
            "SELECT source, asset_key, geometry_json FROM asset_call WHERE use_id=?",
            (use_id,),
        ).fetchall()
    if len(rows) != 1:
        raise KeyError(f"Expected one asset_call for use_id={use_id}, found {len(rows)}")
    return compose_call_geometry(dict(rows[0]))
