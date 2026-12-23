from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
from copy import deepcopy
from pathlib import Path


HERE = Path(__file__).resolve().parent
DEFAULT_R07 = HERE.parent / "统一取件-r07"


def canonical_json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def json_sha256(value):
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_library(root):
    path = Path(root) / "service_library.py"
    if not path.is_file():
        raise FileNotFoundError(f"r07 reader is missing: {path}")
    spec = importlib.util.spec_from_file_location("wingless_r07_service_library", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Library(Path(root))


def normalize_call_id(value):
    value = str(value)
    if value.startswith(("index:", "service:")) or ":" in value:
        return value
    return f"index:{value}" if value.isdecimal() else value


def _overlay_geometry(source_geometry, selected_hd_geometry, target_geometry):
    """Reuse HD raster/recipe fields and replace placement with this call's source geometry."""
    result = deepcopy(source_geometry)
    for key in ("base_size", "composition", "coordinate_space", "patch_rect", "raster_size"):
        if key in selected_hd_geometry:
            result[key] = deepcopy(selected_hd_geometry[key])
        else:
            result.pop(key, None)
    for key in ("native_patch_rect", "native_patch_rect_space"):
        if key in target_geometry:
            result[key] = deepcopy(target_geometry[key])
    result["native_size"] = deepcopy(target_geometry["native_size"])
    result["native_origin"] = deepcopy(target_geometry["native_origin"])
    result["native_bindings"] = deepcopy(target_geometry.get("native_bindings", {}))
    raster = result.get("raster_size") or result.get("base_size")
    if raster and result["native_size"]:
        result["texture_scale"] = [r / n for r, n in zip(raster, result["native_size"])]
    else:
        result.pop("texture_scale", None)
    return result


def resolve_call(library, mapping, call_id):
    """Resolve through the accepted r07 Library, then overlay only an exact indexed call."""
    key = normalize_call_id(call_id)
    row = mapping.get("by_original_call_id", {}).get(key)
    current = library.resolve(key)
    if row is None:
        return current

    expected = row["expected_original"]
    if (current.get("original_use_id") != expected["use_id"] or
            current.get("source") != expected["source"] or
            current.get("asset_key") != expected["asset_key"] or
            current.get("status") != "selected_original" or
            current.get("canonical_id") != expected["canonical_id"]):
        raise ValueError(f"original call no longer matches mapping pin: {key}")
    if json_sha256(current.get("original_request_and_gate")) != expected["original_request_and_gate_sha256"]:
        raise ValueError(f"original request/gate changed after mapping: {key}")

    group = mapping["groups_by_id"][row["group_id"]]
    highres = library.resolve(group["highres_reference_call_id"])
    if (highres.get("status") != "selected_hd" or
            highres.get("canonical_id") != group["highres_canonical_id"] or
            highres.get("operation") != group["operation"]):
        raise ValueError(f"selected HD reference no longer matches group pin: {group['group_id']}")

    target_geometry = row["runtime_geometry"]
    geometry = _overlay_geometry(
        target_geometry["source_geometry"], highres.get("geometry", {}), target_geometry
    )
    result = dict(current)
    result.update({
        "status": "selected_hd",
        "canonical_id": group["highres_canonical_id"],
        "geometry": geometry,
        "operation": highres.get("operation"),
        "composition": deepcopy(highres.get("composition", {})),
        "parts": deepcopy(highres.get("parts", [])),
        "shared_hd_mapping": {
            "schema": mapping["schema"],
            "group_id": row["group_id"],
            "source_call_id": key,
            "highres_reference_call_id": group["highres_reference_call_id"],
            "highres_source": group["highres_reference_source"],
            "highres_asset_key": group["highres_reference_asset_key"],
            "native_origin_evidence": row["runtime_geometry"]["native_origin_evidence"],
            "original_status_preserved": expected["original_status"],
            "original_request_and_gate_sha256": expected["original_request_and_gate_sha256"],
        },
    })
    return result


class OverlayLibrary:
    """Thin Library.resolve()-compatible adapter over immutable r07 plus this mapping."""

    def __init__(self, r07_root=DEFAULT_R07, map_path=HERE / "mapping.json"):
        self.library = load_library(r07_root)
        self.mapping = load_json(map_path)
        self.mapping["groups_by_id"] = {g["group_id"]: g for g in self.mapping["groups"]}

    def resolve(self, call_id):
        return resolve_call(self.library, self.mapping, call_id)

    def __getattr__(self, name):
        # Keep source_alias(), field(), packaging_files(), packaging_metadata(), and
        # future public r07 reader methods available without wrapping their semantics.
        library = self.__dict__.get("library")
        if library is None:
            raise AttributeError(name)
        return getattr(library, name)

    def __enter__(self):
        self.library.__enter__()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return self.library.__exit__(exc_type, exc_value, traceback)


def verify_all(overlay):
    mapping = overlay.mapping
    checked = 0
    part_paths = set()
    source_origins = {}
    for call_id, row in mapping["by_original_call_id"].items():
        result = overlay.resolve(call_id)
        if result.get("status") != "selected_hd":
            raise AssertionError(f"overlay did not resolve to selected HD: {call_id}")
        group = mapping["groups_by_id"][row["group_id"]]
        if result.get("canonical_id") != group["highres_canonical_id"]:
            raise AssertionError(f"wrong HD entity for {call_id}")
        if result.get("geometry", {}).get("native_origin") != row["runtime_geometry"]["native_origin"]:
            raise AssertionError(f"source native origin changed for {call_id}")
        if result.get("geometry", {}).get("native_size") != row["runtime_geometry"]["native_size"]:
            raise AssertionError(f"source native size changed for {call_id}")
        if result.get("original_request_and_gate") is None:
            raise AssertionError(f"original gate omitted for {call_id}")
        source_origins[row["source"]] = source_origins.get(row["source"], 0) + 1
        for part in result.get("parts", []):
            path = Path(part["path"])
            if not path.is_file() or path.stat().st_size != part["bytes"]:
                raise AssertionError(f"resolved HD payload is unavailable: {part.get('relative_path')}")
            part_paths.add(part["relative_path"])
        checked += 1
    return {
        "mapped_calls_resolved": checked,
        "unique_payload_paths_read": len(part_paths),
        "calls_by_source": dict(sorted(source_origins.items())),
        "all_source_geometry_and_original_gates_preserved": True,
    }


def main():
    parser = argparse.ArgumentParser(description="Resolve a same-native-image HD alias through the accepted r07 Library.")
    parser.add_argument("--r07", type=Path, default=DEFAULT_R07)
    parser.add_argument("--map", type=Path, default=HERE / "mapping.json")
    parser.add_argument("--call", help="UseID or index:UseID to resolve")
    parser.add_argument("--verify-all", action="store_true", help="Resolve every mapped call and verify payload paths.")
    args = parser.parse_args()
    with OverlayLibrary(args.r07, args.map) as library:
        if args.verify_all:
            print(json.dumps(verify_all(library), ensure_ascii=False, indent=2))
        elif args.call:
            print(json.dumps(library.resolve(args.call), ensure_ascii=False, indent=2, default=str))
        else:
            parser.error("choose --call or --verify-all")


if __name__ == "__main__":
    main()
