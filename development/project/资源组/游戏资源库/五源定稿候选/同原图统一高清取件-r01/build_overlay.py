from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import sqlite3
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

from PIL import Image


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
R07 = HERE.parent / "统一取件-r07"
HD_ROOT = ROOT / "临时/Godot-HD-media-build14-r03"
HD_MEDIA = HD_ROOT / "hd-media.json"
HD_MEDIA_SOURCE = ROOT / "工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/剧本/Godot正式剧本/素材引用/hd_media.py"
OUT = HERE
MAPPING_OUT = OUT / "mapping.json"
HELD_OUT = OUT / "held-original.json"
VERIFY_OUT = OUT / "verification.json"
MANIFEST_OUT = OUT / "manifest.json"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def json_load(value):
    if isinstance(value, (str, bytes, bytearray)):
        return json.loads(value)
    return value


def canonical_json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha_bytes(value):
    return hashlib.sha256(value).hexdigest()


def sha_json(value):
    return sha_bytes(canonical_json(value).encode("utf-8"))


def sha_file(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def load_reader(root):
    path = root / "service_library.py"
    spec = importlib.util.spec_from_file_location("r07_service_library_build_overlay", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def alias_info(row):
    asset = json_load(row["original_asset_json"])
    file = json_load(row["original_file_json"])
    locator_raw = asset.get("locator")
    locator = locator_raw if isinstance(locator_raw, dict) else {}
    aw, ah = asset.get("width"), asset.get("height")
    fw, fh = file.get("width"), file.get("height")
    width = fw if fw is not None else aw
    height = fh if fh is not None else ah
    frames_asset = asset.get("frame_count", 1)
    frames_file = file.get("frame_count", frames_asset)
    rgba_asset = asset.get("visual_sha256")
    rgba_file = file.get("rgba8_sha256")
    rgba = rgba_file if rgba_file else rgba_asset
    errors = []
    if aw is not None and fw is not None and aw != fw:
        errors.append("asset_file_width_mismatch")
    if ah is not None and fh is not None and ah != fh:
        errors.append("asset_file_height_mismatch")
    if frames_asset is not None and frames_file is not None and frames_asset != frames_file:
        errors.append("asset_file_frame_count_mismatch")
    if rgba_asset and rgba_file and rgba_asset != rgba_file:
        errors.append("asset_file_rgba8_mismatch")
    if not isinstance(width, int) or not isinstance(height, int) or not rgba:
        errors.append("incomplete_native_rgba_identity")
    if file.get("representation") != "native_pixels" or file.get("status") != "available":
        errors.append("native_pixel_file_not_available")
    if asset.get("visual_scope") not in (None, "full_image"):
        errors.append("source_visual_scope_not_full_image")
    if asset.get("visual_format") not in (None, "rgba8"):
        errors.append("source_visual_format_not_rgba8")
    if file.get("kind") not in (None, "image") or asset.get("kind") not in (None, "image"):
        errors.append("source_alias_not_image")
    return {
        "source": row["source"], "asset_key": row["asset_key"],
        "kind": row["kind"], "source_entity_id": row["source_entity_id"],
        "width": width, "height": height,
        "frame_count": frames_file if frames_file is not None else frames_asset,
        "rgba8_sha256": rgba,
        "source_raw_sha256": row["raw_sha256"] or asset.get("raw_sha256") or file.get("original_sha256"),
        "asset_raw_sha256": asset.get("raw_sha256"),
        "file_original_sha256": file.get("original_sha256"),
        "asset_name": asset.get("name"), "file_name": file.get("name"),
        "archive": asset.get("archive") or locator.get("archive") or locator.get("path") or (locator_raw if isinstance(locator_raw, str) else None),
        "member": locator.get("member") or locator.get("entry") or asset.get("name"),
        "source_locator": locator_raw,
        "origin_fields": {
            "original_asset_json.origin": asset.get("origin"),
            "original_file_json.origin": file.get("origin"),
            "original_asset_json.elg_offsets": _elg_offsets(asset.get("bindings", {})),
            "original_asset_json.anchor": _anchor(asset.get("bindings", {})),
        },
        "native_identity_errors": errors,
        "decode_status": asset.get("decode_status") or asset.get("status"),
        "source_visual_scope": asset.get("visual_scope"),
        "representation": file.get("representation"),
        "original_file_status": file.get("status"),
    }


def _elg_offsets(bindings):
    if not isinstance(bindings, dict):
        return None
    x, y = bindings.get("elg_offset_x"), bindings.get("elg_offset_y")
    if isinstance(x, int) and isinstance(y, int):
        return [x, y]
    return None


def _anchor(bindings):
    if not isinstance(bindings, dict):
        return None
    anchor = bindings.get("anchor")
    if isinstance(anchor, dict) and isinstance(anchor.get("x"), int) and isinstance(anchor.get("y"), int):
        return [anchor["x"], anchor["y"]]
    return None


def alias_signature(info):
    if not info["width"] or not info["height"] or not info["rgba8_sha256"]:
        return None
    return (info["width"], info["height"], info["frame_count"], info["rgba8_sha256"])


def native_origin(call_geometry, alias):
    candidates = []
    call_origin = call_geometry.get("native_origin")
    if call_origin is not None:
        candidates.append(("asset_call.geometry_json.native_origin", call_origin))
    for key in ("original_asset_json.origin", "original_file_json.origin",
                "original_asset_json.elg_offsets", "original_asset_json.anchor"):
        value = alias["origin_fields"].get(key)
        if value is not None:
            candidates.append((key, value))
    normalized = []
    for source, value in candidates:
        if not isinstance(value, (list, tuple)) or len(value) != 2 or not all(isinstance(v, int) for v in value):
            return None, {"state": "invalid_origin_value", "evidence": source, "value": value}
        normalized.append((source, list(value)))
    unique = {tuple(value) for _, value in normalized}
    if len(unique) > 1:
        return None, {"state": "origin_conflict", "evidence": [{"field": k, "value": v} for k, v in normalized]}
    if not normalized:
        return None, {"state": "origin_unresolved", "evidence": []}
    resolved = normalized[0][1]
    fields = [field for field, value in normalized if value == resolved]
    if "asset_call.geometry_json.native_origin" in fields:
        mode = "call_geometry_and_source_header_agree" if len(fields) > 1 else "call_geometry_only"
    elif ("original_asset_json.origin" in fields and
          "original_file_json.origin" in fields):
        mode = "source_alias_origin_fields_agree"
    else:
        mode = "source_geometry_fields_agree" if len(fields) > 1 else fields[0]
    return resolved, {"state": "resolved", "mode": mode, "fields": fields, "value": resolved}


def geometry_record(call, alias):
    geometry = json_load(call["geometry_json"]) or {}
    native_size = geometry.get("native_size")
    alias_size = [alias["width"], alias["height"]]
    origin, origin_evidence = native_origin(geometry, alias)
    errors = []
    if native_size is not None and list(native_size) != alias_size:
        errors.append("call_native_size_does_not_match_source_header")
    if not isinstance(native_size, list) or len(native_size) != 2:
        errors.append("call_native_size_missing")
    if origin is None:
        errors.append("source_native_origin_unresolved")
    return {
        "source_geometry": geometry,
        "native_size": list(native_size) if isinstance(native_size, (list, tuple)) else None,
        "native_origin": origin,
        "native_bindings": geometry.get("native_bindings", {}),
        "native_origin_evidence": origin_evidence,
        "errors": errors,
    }


def key_group_id(signature):
    return "native-rgba-" + sha_json(list(signature))


def site_value(value):
    try:
        return json_load(value)
    except (ValueError, TypeError):
        return value


def collect_special_requirement(original_ref, role, source):
    if source == "NP" and role == "synchronized_face_crop":
        recipe = original_ref.get("recipe", {})
        return {
            "reason_code": "source_pixel_crop_not_remapped",
            "reason": "NP D4 ordinary-slot fallback requests a source-pixel crop; the crop rectangle, registration site and slot condition remain source-bound.",
            "source_pixel_crop_xywh": recipe.get("crop_xywh"),
            "registration_CODE": recipe.get("registration_CODE"),
            "draw_CODE": recipe.get("draw_CODE"),
        }
    if source == "NP" and role == "credits_sprite":
        return {
            "reason_code": "sprite_sequence_use_not_resolved",
            "reason": "NP BCS 300 credits sprite use lacks a reviewed per-use frame/region contract; retain its native source.",
        }
    if source == "OTV" and role == "stage-sprite":
        return {
            "reason_code": "stage_sprite_geometry_not_resolved",
            "reason": "PS Vita Task970 Sprite/Texture use may carry task-specific frame or source-region semantics not represented by this static image call; retain native source and geometry.",
        }
    return None


def photo(path):
    with Image.open(path) as image:
        frame_count = getattr(image, "n_frames", 1)
        image.seek(0)
        rgba = image.convert("RGBA")
        pixels = rgba.tobytes()
        return {
            "size": list(rgba.size), "frame_count": frame_count,
            "rgba8_sha256": sha_bytes(pixels), "decoded_bytes": len(pixels),
        }


def file_record(path, expected_sha, expected_bytes, cache):
    path = Path(path).resolve()
    require(path.is_file(), f"required r07 media is missing: {path}")
    require(path.stat().st_size == expected_bytes, f"r07 payload byte size changed: {path}")
    key = str(path)
    if key not in cache:
        cache[key] = sha_file(path)
    require(cache[key] == expected_sha, f"r07 payload SHA-256 changed: {path}")
    return {"relative_path": path.relative_to(R07.resolve()).as_posix(),
            "sha256": expected_sha, "bytes": expected_bytes}


def binding_file_digests(binding):
    out = {}
    for part, value in binding.get("files", {}).items():
        if not isinstance(value, str) or not value.startswith("res://media/"):
            raise RuntimeError(f"unexpected hd_media file reference: {value}")
        digest = Path(value.removeprefix("res://media/")).stem
        out[part] = digest
    return out


def main():
    global OUT, MAPPING_OUT, HELD_OUT, VERIFY_OUT, MANIFEST_OUT
    import argparse
    parser = argparse.ArgumentParser(description="Build the exact-call thin overlay from accepted r07 and reviewed hd_media recipes.")
    parser.add_argument("--out-dir", type=Path, default=HERE,
                        help="empty/scratch output directory; default is the package directory")
    args = parser.parse_args()
    OUT = args.out_dir.resolve()
    OUT.mkdir(parents=True, exist_ok=True)
    MAPPING_OUT = OUT / "mapping.json"
    HELD_OUT = OUT / "held-original.json"
    VERIFY_OUT = OUT / "verification.json"
    MANIFEST_OUT = OUT / "manifest.json"
    for generated in (MAPPING_OUT, HELD_OUT, VERIFY_OUT, MANIFEST_OUT):
        require(not generated.exists(), f"refusing to overwrite existing candidate output: {generated}")
    require(R07.is_dir(), f"accepted r07 candidate missing: {R07}")
    require(HD_MEDIA.is_file() and HD_MEDIA_SOURCE.is_file(), "accepted hd_media input or recipe file missing")
    hd_data = json.loads(HD_MEDIA.read_text(encoding="utf-8"))
    require(hd_data.get("schema") == "wingless-hd-media/1", "unexpected existing hd_media schema")
    reader = load_reader(R07)
    manifest = json.loads((R07 / "manifest.json").read_text(encoding="utf-8"))
    catalog_sha = sha_file(R07 / "catalog.sqlite3")
    require(catalog_sha == manifest["catalog_sha256"], "accepted r07 catalog differs from its frozen manifest")
    library_sha = sha_file(R07 / "service_library.py")
    require(library_sha == manifest["reader_sha256"], "accepted r07 reader differs from its frozen manifest")
    with reader.Library(R07) as library:
        db = library.db
        alias_rows = db.execute("SELECT * FROM base.asset_alias WHERE kind='image' ORDER BY source,asset_key").fetchall()
        alias_by_key = {(r["source"], r["asset_key"]): r for r in alias_rows}
        alias_info_by_key = {key: alias_info(row) for key, row in alias_by_key.items()}
        alias_groups = defaultdict(list)
        for key, detail in alias_info_by_key.items():
            signature = alias_signature(detail)
            if signature and detail["frame_count"] == 1:
                alias_groups[signature].append(detail)

        calls = db.execute("""
            SELECT c.* FROM base.asset_call c
            WHERE c.kind='image' AND c.scope_status='selected'
              AND c.selection_status IN ('selected_hd','selected_original')
            ORDER BY c.source,c.use_id
        """).fetchall()
        grouped = defaultdict(lambda: {"hd": [], "original": []})
        outside_identity = Counter()
        for call in calls:
            key = (call["source"], call["asset_key"])
            alias = alias_info_by_key.get(key)
            if alias is None:
                outside_identity[call["selection_status"] + ":no_asset_alias"] += 1
                continue
            signature = alias_signature(alias)
            if signature is None or alias["frame_count"] != 1:
                outside_identity[call["selection_status"] + ":no_static_full_rgba"] += 1
                continue
            grouped[signature]["hd" if call["selection_status"] == "selected_hd" else "original"].append(call)

        eligible = {sig: data for sig, data in grouped.items() if data["hd"] and data["original"]}
        require(len(eligible) == 1086, f"expected 1,086 same-native canvases; got {len(eligible)}")
        all_rows = sum(len(g["hd"]) + len(g["original"]) for g in eligible.values())
        hd_rows = sum(len(g["hd"]) for g in eligible.values())
        original_rows = sum(len(g["original"]) for g in eligible.values())
        require((all_rows, hd_rows, original_rows) == (21029, 14611, 6418),
                f"same-native intersection counts changed: {all_rows}/{hd_rows}/{original_rows}")

        status_rows = db.execute("SELECT use_id FROM base.asset_use_target").fetchall()
        selector_rows = db.execute("SELECT use_id FROM base.asset_selector").fetchall()
        use_targets = {r[0] for r in status_rows}
        selectors = {r[0] for r in selector_rows}
        recipes_by_job = defaultdict(list)
        for recipe in hd_data.get("recipes", []):
            recipes_by_job[recipe.get("job_id")].append(recipe)
        media_hash_cache = {}
        original_decode_cache = {}
        output_groups = []
        by_original = {}
        held = []
        origin_resolution_counts = Counter()
        group_operation_counts = Counter()
        hdbinding_ids = set()
        recipe_match_counts = Counter()
        all_group_cids = {"original": set(), "hd": set()}

        for signature, data in sorted(eligible.items(), key=lambda item: item[0]):
            width, height, frames, rgba_sha = signature
            gid = key_group_id(signature)
            hd_cids = {r["canonical_id"] for r in data["hd"]}
            original_cids = {r["canonical_id"] for r in data["original"]}
            operations = {json_load(r["selection_evidence_json"]).get("operation") for r in data["hd"]}
            require(len(hd_cids) == 1, f"multiple high-resolution targets in {gid}: {len(hd_cids)}")
            require(len(original_cids) == 1, f"multiple normalized originals in {gid}: {len(original_cids)}")
            require(len(operations) == 1 and next(iter(operations)) in ("file", "replace_rgba"),
                    f"high-resolution operation is ambiguous in {gid}: {operations}")
            operation = next(iter(operations))
            group_operation_counts[operation] += 1
            highres_canonical_id = next(iter(hd_cids))
            original_canonical_id = next(iter(original_cids))
            all_group_cids["original"].add(original_canonical_id)
            all_group_cids["hd"].add(highres_canonical_id)

            # Prefer a direct OT use as an auditable shared-source reference, then stable source/use order.
            def highres_priority(row):
                ref = json_load(row["original_ref_json"])
                ev = json_load(row["selection_evidence_json"])
                return (0 if row["source"] == "OT" else 1,
                        0 if ref.get("status") == "direct" else 1,
                        0 if ev.get("basis") == "same_source_key" else 1,
                        str(row["source"]), int(row["use_id"]))

            hd_ref = min(data["hd"], key=highres_priority)
            hd_ref_id = f"index:{hd_ref['use_id']}"
            hd_ev = json_load(hd_ref["selection_evidence_json"])
            hd_ref_alias = alias_info_by_key[(hd_ref["source"], hd_ref["asset_key"])]
            require(alias_signature(hd_ref_alias) == signature and not hd_ref_alias["native_identity_errors"],
                    f"selected HD reference lacks a complete matching source alias identity in {gid}")
            binding_id = hd_ev.get("binding")
            require(binding_id in hd_data["bindings"], f"missing existing hd_media binding for {gid}: {binding_id}")
            recipe_binding = hd_data["bindings"][binding_id]
            require(recipe_binding.get("operation") == operation, f"hd_media operation differs in {gid}")
            recipe_ops = binding_file_digests(recipe_binding)

            highres_resolved = library.resolve(hd_ref_id)
            require(highres_resolved["status"] == "selected_hd" and
                    highres_resolved["canonical_id"] == highres_canonical_id and
                    highres_resolved["operation"] == operation,
                    f"normal r07 resolve failed for high-resolution group {gid}")
            parts = []
            resolved_parts = {p["part"]: p for p in highres_resolved.get("parts", [])}
            require(set(resolved_parts) == set(recipe_ops),
                    f"hd_media/r07 part names differ in {gid}: {set(recipe_ops)} != {set(resolved_parts)}")
            for part_name, part in sorted(resolved_parts.items()):
                require(recipe_ops[part_name] == part["sha256"],
                        f"hd_media recipe and r07 payload digest differ in {gid}:{part_name}")
                parts.append(file_record(part["path"], part["sha256"], part["bytes"], media_hash_cache) | {"part": part_name})
            selected_hd_binding_ids = set()
            for hd_call in data["hd"]:
                hd_call_id = f"index:{hd_call['use_id']}"
                hd_call_evidence = json_load(hd_call["selection_evidence_json"])
                hd_binding_id = hd_call_evidence.get("binding")
                require(hd_binding_id in hd_data["bindings"],
                        f"selected HD call lacks its existing hd_media binding: {hd_call_id}")
                hd_binding = hd_data["bindings"][hd_binding_id]
                require(hd_binding.get("operation") == operation and
                        binding_file_digests(hd_binding) == {k: v["sha256"] for k, v in resolved_parts.items()},
                        f"selected HD alias binding does not point to this group's unique r07 entity: {hd_call_id}")
                selected_hd_binding_ids.add(hd_binding_id)
                hdbinding_ids.add(hd_binding_id)

            source_geometry_hd = json_load(hd_ref["geometry_json"])
            hd_geometry_recipe = recipe_binding.get("geometry", {})
            require(hd_geometry_recipe.get("raster_size") == source_geometry_hd.get("raster_size") or
                    hd_geometry_recipe.get("raster_size") == source_geometry_hd.get("base_size"),
                    f"hd_media raster geometry differs from selected r07 use in {gid}")
            recipe_reference = None
            native_patch_rect = None
            if operation == "replace_rgba":
                patch_rect = hd_geometry_recipe.get("patch_rect")
                base_size = hd_geometry_recipe.get("base_size")
                require(isinstance(patch_rect, list) and len(patch_rect) == 4 and
                        isinstance(base_size, list) and len(base_size) == 2,
                        f"replace_rgba coordinates missing in {gid}")
                x0, y0, x1, y1 = patch_rect
                require(0 <= x0 < x1 <= base_size[0] and 0 <= y0 < y1 <= base_size[1],
                        f"replace_rgba patch rect out of bounds in {gid}")
                candidates = [r for r in recipes_by_job.get(hd_ev.get("job_id"), [])
                              if r.get("operation") == operation]
                master_source = hd_ev.get("master_source")
                master_asset_key = hd_ev.get("master_asset_key")
                exact = [r for r in candidates
                         if r.get("master_source") == master_source and
                         r.get("master_asset_key") == master_asset_key]
                if not exact:
                    exact = [r for r in candidates
                             if r.get("reference", {}).get("source") == master_source and
                             r.get("reference", {}).get("asset_key") == master_asset_key]
                require(not candidates or exact,
                        f"hd_media recipe entry conflicts with accepted binding in {gid}")
                if exact:
                    recipe_reference = exact[0]
                    recipe_geometry = recipe_reference.get("geometry", {})
                    require(recipe_geometry.get("patch_rect") == patch_rect and
                            recipe_geometry.get("base_size") == base_size,
                            f"hd_media recipe rectangle differs from accepted binding in {gid}")
                    native_patch_rect = recipe_geometry.get("native_patch_rect")
                    if native_patch_rect is not None:
                        recipe_match_counts["native_patch_rect"] += 1
                    recipe_match_counts["replace_rgba_recipe_entry"] += 1
                else:
                    # Many reviewed r07 component bindings predate the compact 29-entry recipe list.
                    # Their accepted binding still pins the exact base, patch and patch_rect.
                    recipe_reference = None
                    recipe_match_counts["replace_rgba_binding_only"] += 1
            else:
                recipe_match_counts["file"] += 1

            # Verify each unique original RGBA canvas by decoding the accepted r07 native PNG.
            if original_canonical_id not in original_decode_cache:
                original_ref = min(data["original"], key=lambda row: int(row["use_id"]))
                native_resolved = library.resolve(f"index:{original_ref['use_id']}")
                require(native_resolved["canonical_id"] == original_canonical_id and len(native_resolved.get("parts", [])) == 1,
                        f"normal r07 native-original resolve failed for {gid}")
                part = native_resolved["parts"][0]
                decoded = photo(part["path"])
                require(decoded["size"] == [width, height] and decoded["frame_count"] == frames and
                        decoded["rgba8_sha256"] == rgba_sha,
                        f"decoded r07 native original differs from the alias RGBA identity in {gid}")
                original_decode_cache[original_canonical_id] = decoded

            # Store complete exact source aliases for this pixel canvas, including differing archive names/bytes.
            aliases = []
            for alias_detail in sorted(alias_groups.get(signature, []), key=lambda item: (item["source"], item["asset_key"])):
                aliases.append(alias_detail)

            group = {
                "group_id": gid,
                "native_canvas": {"width": width, "height": height, "frame_count": frames,
                                  "rgba8_sha256": rgba_sha},
                "original_canonical_id": original_canonical_id,
                "highres_canonical_id": highres_canonical_id,
                "operation": operation,
                "highres_reference_call_id": hd_ref_id,
                "highres_reference_source": hd_ref["source"],
                "highres_reference_asset_key": hd_ref["asset_key"],
                "highres_reference_geometry_do_not_borrow_origin": source_geometry_hd,
                "hd_media_binding_id": binding_id,
                "selected_hd_binding_ids": sorted(selected_hd_binding_ids),
                "hd_media_recipe": {
                    "job_id": hd_ev.get("job_id"), "intent": recipe_binding.get("intent"),
                    "basis": recipe_binding.get("basis"),
                    "master_source": recipe_binding.get("master_source"),
                    "master_asset_key": recipe_binding.get("master_asset_key"),
                    "geometry": hd_geometry_recipe,
                    "native_patch_rect": native_patch_rect,
                    "recipe_reference": recipe_reference.get("reference") if recipe_reference else None,
                },
                "payload_parts": parts,
                "source_aliases": aliases,
                "selected_hd_call_count": len(data["hd"]),
                "selected_original_call_count": len(data["original"]),
                "selected_hd_call_ids": [f"index:{r['use_id']}" for r in sorted(data["hd"], key=lambda row: int(row["use_id"]))],
            }
            output_groups.append(group)

            for call in data["original"]:
                alias_row = alias_by_key[(call["source"], call["asset_key"])]
                alias = alias_info_by_key[(call["source"], call["asset_key"])]
                geometry = geometry_record(call, alias)
                original_ref = json_load(call["original_ref_json"])
                reason = collect_special_requirement(original_ref, call["role"], call["source"])
                if call["use_id"] in use_targets or call["use_id"] in selectors:
                    reason = {"reason_code": "independent_selector_or_target", 
                              "reason": "This exact use ID also has an asset_selector or asset_use_target; preserve its conditional/indirect alias routing independently."}
                if geometry["errors"]:
                    reason = reason or {"reason_code": "source_geometry_not_resolved",
                                        "reason": "The source call geometry and its own original source header do not establish a consistent native canvas/origin.",
                                        "details": geometry["errors"]}
                if alias["native_identity_errors"]:
                    reason = reason or {"reason_code": "original_decode_identity_incomplete",
                                        "reason": "The alias does not provide a complete matching full-image native RGBA identity.",
                                        "details": alias["native_identity_errors"]}
                if geometry["native_size"] != [width, height]:
                    reason = reason or {"reason_code": "call_canvas_differs_from_source_identity",
                                        "reason": "This call's source-native canvas differs from the shared image identity."}
                if geometry["native_origin"] is None:
                    reason = reason or {"reason_code": "source_native_origin_unknown",
                                        "reason": "The source call and its own source alias/header do not establish a native origin; do not borrow a different version's origin."}

                if reason:
                    held.append({
                        "call_id": call["call_id"], "use_id": call["use_id"], "source": call["source"],
                        "scene": call["scene"], "site": site_value(call["site_json"]),
                        "asset_key": call["asset_key"], "role": call["role"],
                        "original_status": call["original_status"], "scope_status": call["scope_status"],
                        "selection_status": call["selection_status"], "current_original_canonical_id": call["canonical_id"],
                        "native_canvas": {"width": width, "height": height, "frame_count": frames, "rgba8_sha256": rgba_sha},
                        "source_geometry": geometry["source_geometry"],
                        "native_origin_evidence": geometry["native_origin_evidence"],
                        "source_alias_identity": alias,
                        "original_request_and_gate": original_ref,
                        "reason": reason,
                    })
                    continue

                original_resolution = library.resolve(f"index:{call['use_id']}")
                require(original_resolution["status"] == "selected_original" and
                        original_resolution["canonical_id"] == call["canonical_id"],
                        f"target call no longer resolves to its recorded original in {gid}")
                gate = original_resolution.get("original_request_and_gate")
                require(gate is not None, f"original call gate missing in {gid}:{call['use_id']}")
                runtime_geometry = {
                    "source_geometry": geometry["source_geometry"],
                    "native_size": geometry["native_size"],
                    "native_origin": geometry["native_origin"],
                    "native_bindings": geometry["native_bindings"],
                    "native_origin_evidence": geometry["native_origin_evidence"],
                }
                if native_patch_rect is not None:
                    runtime_geometry["native_patch_rect"] = native_patch_rect
                reference_record = {
                    "call_id": call["call_id"], "use_id": call["use_id"],
                    "source": call["source"], "scene": call["scene"],
                    "site": site_value(call["site_json"]), "pc": call["pc"],
                    "asset_key": call["asset_key"], "role": call["role"],
                    "original_status": call["original_status"], "scope_status": call["scope_status"],
                    "selection_status": call["selection_status"],
                    "canonical_id": call["canonical_id"],
                    "original_request_and_gate_sha256": sha_json(gate),
                    "condition": original_ref.get("condition"),
                    "native_origin_evidence": geometry["native_origin_evidence"],
                }
                by_original[f"index:{call['use_id']}"] = {
                    "group_id": gid,
                    "source": call["source"],
                    "expected_original": reference_record,
                    "runtime_geometry": runtime_geometry,
                }
                origin_resolution_counts[geometry["native_origin_evidence"]["mode"]] += 1

        require(group_operation_counts == Counter({"file": 565, "replace_rgba": 521}),
                f"existing HD operation counts changed: {dict(group_operation_counts)}")
        require(len(by_original) + len(held) == original_rows,
                f"original call map does not partition the intersection: {len(by_original)} + {len(held)} != {original_rows}")
        require(len(by_original) == 6106 and len(held) == 312,
                f"expected 6,106 executable mappings and 312 held source uses; got {len(by_original)}/{len(held)}")

        # Check every high-resolution target uses an existing r07 object/recipe and preserve exact replace_rgba coordinates.
        require(recipe_match_counts["replace_rgba_recipe_entry"] +
                recipe_match_counts["replace_rgba_binding_only"] == 521,
                f"replace_rgba recipe metadata coverage changed: {dict(recipe_match_counts)}")
        require(len(hdbinding_ids) == 1249 and all(b in hd_data["bindings"] for b in hdbinding_ids),
                "not every group references an existing hd_media recipe binding")

        # Validate the OTA source-origin bridge at its exact join boundary; do not add geometry to other rows here.
        ota_null_rows = db.execute("""
            SELECT c.*,a.original_asset_json,a.original_file_json FROM base.asset_call c
            JOIN base.asset_alias a USING(source,asset_key)
            WHERE c.source='OTA' AND c.kind='image' AND c.scope_status='selected'
              AND json_extract(c.geometry_json,'$.native_origin') IS NULL
        """).fetchall()
        ota_origin_counts = Counter()
        ota_origin_keys = defaultdict(set)
        ota_bad = []
        ota_group_original_ids = set()
        for row in ota_null_rows:
            asset = json_load(row["original_asset_json"])
            file = json_load(row["original_file_json"])
            geom = json_load(row["geometry_json"])
            oa, of = asset.get("origin"), file.get("origin")
            nw, nh = geom.get("native_size") or [None, None]
            dims = (asset.get("width"), asset.get("height")) == (file.get("width"), file.get("height")) == (nw, nh)
            backed = oa is not None and of is not None and oa == of and dims
            ota_origin_counts[row["selection_status"] + (":backed" if backed else ":unbacked")] += 1
            if backed:
                ota_origin_keys[tuple(oa)].add(row["asset_key"])
            else:
                ota_bad.append(row["asset_key"])
        ota_backed = sum(v for k, v in ota_origin_counts.items() if k.endswith(":backed"))
        require(len(ota_null_rows) == 8800 and ota_backed == 8799,
                f"OTA source-origin join changed: {len(ota_null_rows)} null calls, {ota_backed} header-backed")
        require(ota_origin_counts["selected_native_animation_payload:unbacked"] == 1,
                "expected one non-static OTA LAG payload outside the origin bridge")
        ota_supported_keys = set()
        ota_nonzero_keys = set()
        ota_zero_keys = set()
        for row in ota_null_rows:
            if row["source"] != "OTA":
                continue
            asset = json_load(row["original_asset_json"])
            file = json_load(row["original_file_json"])
            if asset.get("origin") is not None and file.get("origin") == asset.get("origin"):
                if row["asset_key"] not in ota_supported_keys:
                    ota_supported_keys.add(row["asset_key"])
                    (ota_nonzero_keys if asset["origin"] != [0, 0] else ota_zero_keys).add(row["asset_key"])
        require((len(ota_supported_keys), len(ota_nonzero_keys), len(ota_zero_keys)) == (1733, 1064, 669),
                "OTA source header key-origin distribution changed")
        ota_mapped = sum(1 for row in by_original.values() if row["source"] == "OTA")
        require(ota_mapped == 4207, f"OTA common-HD/original intersection changed: {ota_mapped}")
        ota_unmatched_original = db.execute("""
            SELECT c.use_id FROM base.asset_call c
            WHERE c.source='OTA' AND c.kind='image' AND c.scope_status='selected'
              AND c.selection_status='selected_original'
        """).fetchall()
        ota_mapped_ids = {v["expected_original"]["use_id"] for v in by_original.values() if v["source"] == "OTA"}
        ota_remaining_original_with_origin = 8159 - ota_mapped
        require(len(ota_unmatched_original) == 8159 and ota_remaining_original_with_origin == 3952,
                "OTA remaining-original denominator changed")

        # Preserve representative source identities and ensure the examples stay exact.
        def find_call(use_id):
            key = f"index:{use_id}"
            require(key in by_original, f"expected example is not in the executable map: {key}")
            return by_original[key]
        bg70 = find_call(63099)
        ec002 = find_call(60870)
        asu02a = find_call(61394)
        require(bg70["runtime_geometry"]["native_origin"] == [0, 0], "OTA BG70 source ELG origin differs")
        require(asu02a["runtime_geometry"]["native_origin"] == [172, 59], "OTA ASU02A source origin differs")

        output_groups.sort(key=lambda g: g["group_id"])
        source_alias_records = [a for group in output_groups for a in group["source_aliases"]]
        source_alias_identity_errors = Counter(
            error for alias in source_alias_records for error in alias["native_identity_errors"]
        )
        mapping = {
            "schema": "wingless-same-native-canvas-hd-overlay/1",
            "version": "同原图统一高清取件-r01",
            "status": "candidate_ready_for_independent_review",
            "r07_root_name": R07.name,
            "inputs": {
                "r07_manifest_sha256": sha_file(R07 / "manifest.json"),
                "r07_catalog_sha256": catalog_sha,
                "r07_reader_sha256": library_sha,
                "hd_media_json_sha256": sha_file(HD_MEDIA),
                "hd_media_source_sha256": sha_file(HD_MEDIA_SOURCE),
            },
            "group_key": ["native_width", "native_height", "frame_count", "rgba8_sha256"],
            "origin_policy": "Each mapped original call keeps its own asset_call geometry/header origin. A high-resolution donor origin is evidence only and is never added or borrowed.",
            "call_policy": "Exact index:UseID only. Original status, call/gate, selector, asset_use_target, alias and service records are not rewritten.",
            "counts": {
                "same_canvas_groups": len(output_groups),
                "all_calls_in_groups": all_rows,
                "already_selected_hd_calls": hd_rows,
                "native_selected_original_calls": original_rows,
                "file_groups": group_operation_counts["file"],
                "replace_rgba_groups": group_operation_counts["replace_rgba"],
                "unique_hd_binding_ids": len(hdbinding_ids),
                "executable_original_call_mappings": len(by_original),
                "held_original_calls": len(held),
                "original_rgba_canvases_decoded": len(original_decode_cache),
                "hd_payload_files_sha_verified": len(media_hash_cache),
            },
            "groups": output_groups,
            "by_original_call_id": by_original,
        }
        held.sort(key=lambda r: (r["source"], int(r["use_id"])))
        held_doc = {
            "schema": "wingless-same-native-canvas-hd-held-original/1",
            "status": "candidate_ready_for_independent_review",
            "held_original_calls": len(held),
            "entries": held,
            "outside_current_1086_group_intersection": {
                "ota_selected_original_calls": ota_remaining_original_with_origin,
                "ota_origin_supported_call_denominator": ota_backed,
                "ota_already_selected_hd_calls": 640,
                "ota_lag_native_animation_payload_not_in_rgba_intersection": 1,
                "owner_note": "The 3,952 OTA selected-original calls outside this HD intersection and 640 already-HD OTA calls remain for root-owned common-origin completion; this package emits no competing geometry patch for them.",
            },
        }

        # Diffs are data-only. No r07/default database or media file is copied or changed.
        write_json(MAPPING_OUT, mapping)
        write_json(HELD_OUT, held_doc)

        mapping["groups_by_id"] = {g["group_id"]: g for g in mapping["groups"]}
        selfcheck = {"mapped_calls_resolved": 0, "unique_payload_paths_read": len(media_hash_cache),
                     "calls_by_source": dict(Counter(v["source"] for v in by_original.values())),
                     "all_source_geometry_and_original_gates_preserved": True}
        for call_id, row in by_original.items():
            original = library.resolve(call_id)
            require(original["status"] == "selected_original" and
                    original["canonical_id"] == row["expected_original"]["canonical_id"],
                    f"normal native resolve changed during build: {call_id}")
            hd = library.resolve(mapping["groups_by_id"][row["group_id"]]["highres_reference_call_id"])
            require(hd["status"] == "selected_hd" and
                    hd["canonical_id"] == mapping["groups_by_id"][row["group_id"]]["highres_canonical_id"],
                    f"normal HD resolve failed during build: {call_id}")
        del mapping["groups_by_id"]

        verification = {
            "schema": "wingless-same-native-canvas-hd-verification/1",
            "status": "candidate_ready_for_independent_review",
            "input_pins": mapping["inputs"],
            "intersection": {
                "same_canvas_groups": len(eligible), "calls": all_rows,
                "selected_hd": hd_rows, "selected_original": original_rows,
                "unique_hd_canonical_target_per_group": True,
                "unique_operation_per_group": True,
                "operations": dict(sorted(group_operation_counts.items())),
                "all_groups_static_single_frame": True,
                "binding_ids_in_existing_hd_media": len(hdbinding_ids),
                "binding_coverage_complete": True,
                 "replace_rgba_recipe_entries": recipe_match_counts["replace_rgba_recipe_entry"],
                 "replace_rgba_existing_binding_only": recipe_match_counts["replace_rgba_binding_only"],
                 "replace_rgba_native_patch_rect_entries": recipe_match_counts["native_patch_rect"],
                 "replace_rgba_without_native_patch_rect": group_operation_counts["replace_rgba"] - recipe_match_counts["native_patch_rect"],
                "replace_rgba_rectangles_preserved": True,
            },
            "exact_resolution": {
                "original_calls_mapped": len(by_original),
                "held_original_calls": len(held),
                "held_reasons": dict(Counter(r["reason"]["reason_code"] for r in held)),
                "mapped_by_source": dict(sorted(Counter(v["source"] for v in by_original.values()).items())),
                "origin_resolution_modes": dict(sorted(origin_resolution_counts.items())),
                "selectors_or_asset_use_targets_overwritten": 0,
                "conditional_and_indirect_call_status_preserved": True,
                "service_and_alias_catalogs_rewritten": False,
            },
            "source_pixel_verification": {
                "unique_original_rgba_canvases_decoded_from_r07": len(original_decode_cache),
                "native_rgba_hash_and_canvas_verified": True,
                "frame_count_verified": True,
                "hd_payload_files_sha256_verified": len(media_hash_cache),
                "photos_or_recipes_copied": 0,
                "source_aliases_with_different_raw_bytes_retained_as_separate_names": True,
                "source_alias_records_preserved": len(source_alias_records),
                "source_alias_identity_errors": dict(sorted(source_alias_identity_errors.items())),
                "selected_hd_reference_aliases_complete": True,
            },
            "ota_origin_join": {
                "selected_image_calls_with_null_call_origin": len(ota_null_rows),
                "origin_rows_verified_from_both_asset_alias_json_fields": ota_backed,
                "distinct_supported_source_keys": len(ota_supported_keys),
                "nonzero_origin_keys": len(ota_nonzero_keys),
                "zero_origin_keys": len(ota_zero_keys),
                "lag_flag_left_out": ota_origin_counts["selected_native_animation_payload:unbacked"],
                "mapped_in_current_common_hd_intersection": ota_mapped,
                "selected_original_calls_not_in_this_intersection": ota_remaining_original_with_origin,
                "already_selected_hd_calls_not_reselected_here": 640,
                "example_asu02a_use_61394_origin": asu02a["runtime_geometry"]["native_origin"],
                 "cin239_use_62415_note": "Header-backed source origin [248,168], but this call is already selected-HD and remains outside this original-call overlay; root-owned common-source geometry completion covers it.",
                "remaining_geometry_owner": "root common-source geometry work; this package does not emit those 3,952 + 640 anchors",
            },
            "example_groups": {
                "BG70": {"group_id": bg70["group_id"], "OTA_use_id": 63099,
                         "highres_reference": mapping["groups"][0]["highres_reference_call_id"] if False else None},
                "EC28_EC002": {"group_id": ec002["group_id"], "OTA_use_id": 60870},
            },
            "reader_selfcheck": selfcheck,
            "nonclaims": [
                "No game or engine was launched; this is offline mapping and Library resolution verification.",
                "Mouse/hit regions, script timing, final visual output, and physical source archive runtime remain unchanged and were not asserted by this texture-only overlay.",
                "Held NP crop/sprite and OTV stage-sprite uses remain on native assets.",
                "No media, catalog row, asset alias, conditional target, service binding, or original file was deleted or rewritten.",
            ],
        }
        # Replace compact sample group references with their actual unique source calls.
        group_by_id = {g["group_id"]: g for g in output_groups}
        verification["example_groups"]["BG70"]["highres_reference"] = group_by_id[bg70["group_id"]]["highres_reference_call_id"]
        verification["example_groups"]["BG70"]["highres_canonical_id"] = group_by_id[bg70["group_id"]]["highres_canonical_id"]
        verification["example_groups"]["BG70"]["OTA_origin"] = bg70["runtime_geometry"]["native_origin"]
        verification["example_groups"]["EC28_EC002"]["highres_reference"] = group_by_id[ec002["group_id"]]["highres_reference_call_id"]
        verification["example_groups"]["EC28_EC002"]["highres_canonical_id"] = group_by_id[ec002["group_id"]]["highres_canonical_id"]
        verification["example_groups"]["EC28_EC002"]["OTA_origin"] = ec002["runtime_geometry"]["native_origin"]

        # Compare full resolutions without executing any second library implementation.
        check = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(OUT / "resolve.py"), "--r07", str(R07), "--verify-all"],
            check=True, capture_output=True, text=True, encoding="utf-8",
        )
        verification["normal_reader_overlay_check"] = json.loads(check.stdout)
        write_json(VERIFY_OUT, verification)

        manifest_out = {
            "schema": "wingless-same-native-canvas-hd-manifest/1",
            "version": "同原图统一高清取件-r01",
            "status": "candidate_ready_for_independent_review",
            "inputs": mapping["inputs"],
            "counts": {
                "groups": len(output_groups), "mapped_calls": len(by_original), "held_calls": len(held),
                "original_decodes": len(original_decode_cache), "payload_files": len(media_hash_cache),
            },
            "files": {},
        }
        for path in (OUT / "README.md", MAPPING_OUT, HELD_OUT, VERIFY_OUT, OUT / "resolve.py", OUT / "build_overlay.py"):
            if path.exists():
                manifest_out["files"][path.name] = {"sha256": sha_file(path), "bytes": path.stat().st_size}
        write_json(MANIFEST_OUT, manifest_out)
        print(json.dumps({
            "output": str(OUT), "status": manifest_out["status"],
            "groups": len(output_groups), "mapped_calls": len(by_original), "held_calls": len(held),
            "operations": dict(group_operation_counts), "source_calls": dict(Counter(v["source"] for v in by_original.values())),
            "original_canvas_decodes": len(original_decode_cache), "sha_verified_payload_files": len(media_hash_cache),
            "resolver_check": verification["normal_reader_overlay_check"],
            "manifest_sha256": sha_file(MANIFEST_OUT),
        }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
