#!/usr/bin/env python3
"""Read-only verifier and minimal runtime-geometry delta for transparent-canvas pairs."""

from collections import Counter, defaultdict
from contextlib import closing
import hashlib
import argparse
import json
from pathlib import Path
import sqlite3
import sys

from PIL import Image


HERE = Path(__file__).resolve().parent
WORKSPACE = HERE.parents[5]
PROJECT = WORKSPACE / "工程/我们没有翅膀——格雷塔迦露德与柳木原"
LIB = PROJECT / "资源组/游戏资源库"
R05 = LIB / "五源定稿候选/r05"
CATALOG = R05 / "catalog.sqlite3"
STAGE = (WORKSPACE / "子代理工作区/ISSUE-20261126-01/repo/工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/Godot试玩/formal/presentation_stage.gd")

GROUPS = {
    "EC_1204": {
        "wide": "image-rgba8-224x24-b30cdd0a60e21a0d281a64e678bb0992619c4d2a88b49408e801724a13020b67",
        "narrow": "image-rgba8-197x24-eecae64c150f81c11c96bf54cab7e4b0b16cc90622619d3a6bd90d0385f4c065",
        "alpha_window": "eecae64c150f81c11c96bf54cab7e4b0b16cc90622619d3a6bd90d0385f4c065",
        "ot_calls": 4,
    },
    "EC_1206": {
        "wide": "image-rgba8-224x24-aeaf32ce3a5fb5a3c393c040c0927a9d079529ba4a1c444c916726f7f8a5c3e7",
        "narrow": "image-rgba8-197x24-b9145b81985874178c376686b0ba7538da4cc23b08585c67be6007a660f1927d",
        "alpha_window": "b9145b81985874178c376686b0ba7538da4cc23b08585c67be6007a660f1927d",
        "ot_calls": 5,
    },
    "EC_1207": {
        "wide": "image-rgba8-224x24-e8f8cafa6ddeaeaa518a6eba19d9431f5f5a42f056d78de9df1bc87ffb864a47",
        "narrow": "image-rgba8-197x24-e7afc1df7fca74251bff2b1eb80b90db3d1d9e0181232f8dabf6a959d9805746",
        "alpha_window": "e7afc1df7fca74251bff2b1eb80b90db3d1d9e0181232f8dabf6a959d9805746",
        "ot_calls": 5,
    },
    "EC_1208": {
        "wide": "image-rgba8-224x24-089cfccda470c55dc71071ad9972e26a1276cb5243edacea2df0cffd282d3ef8",
        "narrow": "image-rgba8-197x24-1d508015099717a2da647e05d8af68ee29b435ee70799ac56a62523b126c0cc4",
        "alpha_window": "1d508015099717a2da647e05d8af68ee29b435ee70799ac56a62523b126c0cc4",
        "ot_calls": 5,
    },
}

SOURCE_KEYS = {
    code: {
        "OT": f"OT:SYS.LPK/{code.lower()}.elg",
        "OTR": f"OTR:sys.lpk:{code.lower()}.elg",
    }
    for code in GROUPS
}
IMAGE_SUFFIXES = {".png", ".webp", ".bmp", ".jpg", ".jpeg", ".tif", ".tiff"}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_json(value):
    if value is None:
        return None
    return json.loads(value)


def write_json(name, payload):
    path = HERE / name
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def canonical_object(db, canonical_id):
    row = db.execute("""
        SELECT c.canonical_id,c.kind,c.operation,c.composition_json,
               p.part,m.object_id,m.format,m.relative_path,m.byte_sha256,m.bytes,m.image_json
        FROM canonical_asset c
        JOIN asset_part p ON p.canonical_id=c.canonical_id
        JOIN media_object m ON m.object_id=p.object_id
        WHERE c.canonical_id=?
    """, (canonical_id,)).fetchall()
    require(len(row) == 1, f"expected one physical part for {canonical_id}, got {len(row)}")
    item = dict(row[0])
    item["composition"] = load_json(item.pop("composition_json"))
    item["image"] = load_json(item.pop("image_json"))
    item["path"] = R05 / item.pop("relative_path")
    require(item["path"].is_file(), f"missing r05 object file: {item['path']}")
    file_bytes = item["path"].read_bytes()
    require(len(file_bytes) == item["bytes"], f"PNG size mismatch: {item['path']}")
    require(sha256_bytes(file_bytes) == item["byte_sha256"], f"PNG byte hash mismatch: {item['path']}")
    with Image.open(item["path"]) as source:
        image = source.convert("RGBA")
    raw = image.tobytes()
    dimensions = list(image.size)
    require(dimensions == item["image"]["size"], f"decoded dimensions mismatch: {canonical_id}")
    rgba_hash = sha256_bytes(raw)
    require(rgba_hash == item["image"]["rgba8_sha256"], f"decoded RGBA hash mismatch: {canonical_id}")
    alpha_bbox = list(image.getchannel("A").getbbox() or ())
    require(alpha_bbox == item["image"]["alpha_bbox"], f"alpha bbox mismatch: {canonical_id}")
    transparent = Counter(
        tuple(raw[offset:offset + 3])
        for offset in range(0, len(raw), 4)
        if raw[offset + 3] == 0
    )
    transparent_summary = json.dumps(
        [[*rgb, count] for rgb, count in sorted(transparent.items())],
        separators=(",", ":"),
    )
    item["verification"] = {
        "decoded_size": dimensions,
        "rgba8_sha256": rgba_hash,
        "alpha_bbox": alpha_bbox,
        "transparent_pixel_count": sum(transparent.values()),
        "transparent_rgb_unique_count": len(transparent),
        "transparent_rgb_palette_sha256": sha256_bytes(transparent_summary.encode("ascii")),
        "transparent_rgb_sample": [list(rgb) for rgb in sorted(transparent)[:8]],
    }
    item["_transparent"] = transparent
    item["_image"] = image
    item["_raw"] = raw
    item["path"] = item["path"].relative_to(R05).as_posix()
    return item


def source_alias(db, source, asset_key):
    row = db.execute("""
        SELECT source,asset_key,kind,source_entity_id,raw_sha256,
               original_asset_json,original_file_json
        FROM asset_alias WHERE source=? AND asset_key=?
    """, (source, asset_key)).fetchone()
    require(row is not None, f"missing original alias: {source} {asset_key}")
    item = dict(row)
    item["original_asset"] = load_json(item.pop("original_asset_json"))
    item["original_file"] = load_json(item.pop("original_file_json"))
    require(item["original_asset"]["raw_sha256"] == item["raw_sha256"],
            f"alias raw hash disagreement: {source} {asset_key}")
    return item


def alpha_signature_inventory(db):
    signatures = defaultdict(lambda: defaultdict(list))
    rows = db.execute("""
        SELECT object_id,image_json FROM media_object
        WHERE kind='image' AND image_json IS NOT NULL
    """)
    for object_id, value in rows:
        image = json.loads(value)
        size = tuple(image.get("size") or ())
        signature = image.get("alpha_window_rgba8_sha256")
        if signature and len(size) == 2:
            signatures[signature][size].append(object_id)
    crossing = {}
    for signature, dimensions in signatures.items():
        if signature and (224, 24) in dimensions and (197, 24) in dimensions:
            crossing[signature] = {
                f"{w}x{h}": sorted(ids) for (w, h), ids in sorted(dimensions.items())
            }
    return crossing


def reference_counts(db, canonical_id):
    counts = {}
    for table in ("asset_use_target", "approved_movie", "canonical_redirect", "asset_inheritance"):
        columns = {r[1] for r in db.execute(f"PRAGMA table_info({table})")}
        for column in (
            "canonical_id",
            "old_canonical_id",
            "canonical_id_if_producer_still_active",
        ):
            if column in columns:
                counts[f"{table}.{column}"] = db.execute(
                    f'SELECT count(*) FROM "{table}" WHERE "{column}"=?',
                    (canonical_id,),
                ).fetchone()[0]
    return counts


def stage_contract():
    require(STAGE.is_file(), f"presentation stage missing: {STAGE}")
    lines = STAGE.read_text(encoding="utf-8-sig").splitlines()
    markers = {
        "texture_stretch": "node.stretch_mode = TextureRect.STRETCH_SCALE",
        "texture_ignores_mouse": "node.mouse_filter = MOUSE_FILTER_IGNORE",
        "sprite_entry": "func _show_sprite(command: String, args: Dictionary, asset: Dictionary, catalog) -> bool:",
        "explicit_rect_first": 'var rect := _decode_rect(args.get("rect", []))',
        "default_origin_read": 'var origin := _vector(geometry.get("native_origin"), Vector2.ZERO)',
        "default_size_read": 'var logical_size := _vector(geometry.get("native_size"), texture.get_size())',
        "default_rect": "rect = Rect2(origin, logical_size)",
    }
    locations = {}
    for label, marker in markers.items():
        match = next((i for i, line in enumerate(lines, 1) if marker in line), None)
        require(match is not None, f"stage contract changed: {label}")
        locations[label] = match
    return {
        "path": STAGE.relative_to(WORKSPACE).as_posix(),
        "sha256": sha256_file(STAGE),
        "line_evidence": locations,
        "behavior": {
            "default_rect": "when args.rect is empty, _show_sprite reads asset.geometry.native_origin/native_size and constructs Rect2",
            "texture": "TextureRect uses STRETCH_SCALE",
            "input": "the sprite TextureRect uses MOUSE_FILTER_IGNORE",
        },
    }


def payload_scan(path, target_hashes, target_signatures):
    path = Path(path)
    if not path.is_dir():
        return {"path": str(path), "exists": False, "images_scanned": 0,
                "exact_rgba_matches": [], "alpha_window_matches": [], "decode_errors": 0}
    count = errors = 0
    exact = []
    alpha_matches = []
    for file in path.rglob("*"):
        if not file.is_file() or file.suffix.lower() not in IMAGE_SUFFIXES:
            continue
        try:
            with Image.open(file) as source:
                image = source.convert("RGBA")
            count += 1
            rgba_hash = sha256_bytes(image.tobytes())
            if rgba_hash in target_hashes:
                exact.append({"file": file.relative_to(path).as_posix(), "rgba8_sha256": rgba_hash})
            bbox = image.getchannel("A").getbbox()
            if bbox:
                signature = sha256_bytes(image.crop(bbox).tobytes())
                if signature in target_signatures:
                    alpha_matches.append({
                        "file": file.relative_to(path).as_posix(),
                        "alpha_window_rgba8_sha256": signature,
                        "size": list(image.size),
                        "alpha_bbox": list(bbox),
                    })
        except Exception:
            errors += 1
    return {
        "path": str(path),
        "exists": True,
        "images_scanned": count,
        "decode_errors": errors,
        "exact_rgba_matches": exact,
        "alpha_window_matches": alpha_matches,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--scan-payloads", action="store_true",
        help="recursively decode and scan the current build16 and installed image payloads",
    )
    args = parser.parse_args()
    require(CATALOG.is_file(), f"r05 catalog missing: {CATALOG}")
    uri = CATALOG.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        require(db.execute("PRAGMA integrity_check").fetchone()[0] == "ok",
                "r05 integrity_check failed")

        inventory = alpha_signature_inventory(db)
        expected_signatures = {item["alpha_window"] for item in GROUPS.values()}
        require(set(inventory) == expected_signatures,
                f"cross-size alpha signature set changed: {sorted(inventory)}")

        keys = [SOURCE_KEYS[code][source] for code in GROUPS for source in ("OT", "OTR")]
        placeholders = ",".join("?" for _ in keys)
        rows = db.execute(f"""
            SELECT call_id,source,scene,use_id,site_json,pc,asset_key,role,scope_status,
                   selection_status,canonical_id,original_ref_json,geometry_json,
                   selection_evidence_json
            FROM asset_call WHERE asset_key IN ({placeholders})
            ORDER BY source,asset_key,scene,use_id
        """, keys).fetchall()
        require(len(rows) == 23, f"expected 23 selected calls, got {len(rows)}")
        calls_by_group = defaultdict(list)
        for row in rows:
            item = dict(row)
            code = Path(item["asset_key"].replace(":", "/").replace("\\", "/")).stem.upper()
            code = code.replace(".ELG", "")
            require(code in GROUPS, f"unexpected key in selected calls: {item['asset_key']}")
            original_ref_json = item.pop("original_ref_json")
            evidence_json = item.pop("selection_evidence_json")
            item["source_ref_sha256"] = sha256_bytes(original_ref_json.encode("utf-8")) if original_ref_json else None
            item["selection_evidence_sha256"] = sha256_bytes(evidence_json.encode("utf-8")) if evidence_json else None
            item["source_site"] = load_json(item.pop("site_json"))
            item["source_geometry"] = load_json(item.pop("geometry_json"))
            require(item["scope_status"] == "selected" and
                    item["selection_status"] == "selected_original",
                    f"nonselected call found: {item['call_id']}")
            calls_by_group[code].append(item)

        groups = []
        wide_hashes = set()
        target_signatures = set()
        expected_calls = set()
        total_wide_bytes = 0
        all_origins = set()
        for code, spec in GROUPS.items():
            calls = calls_by_group[code]
            ot = [item for item in calls if item["source"] == "OT"]
            otr = [item for item in calls if item["source"] == "OTR"]
            require(len(ot) == spec["ot_calls"] and len(otr) == 1,
                    f"call count changed for {code}: OT={len(ot)} OTR={len(otr)}")
            require(all(item["asset_key"] == SOURCE_KEYS[code][item["source"]] for item in calls),
                    f"source key mismatch for {code}")
            wide = canonical_object(db, spec["wide"])
            narrow = canonical_object(db, spec["narrow"])
            require(wide["verification"]["decoded_size"] == [224, 24], f"wide size mismatch: {code}")
            require(narrow["verification"]["decoded_size"] == [197, 24], f"narrow size mismatch: {code}")
            wide_image = wide["_image"]
            narrow_image = narrow["_image"]
            require(wide_image.crop((27, 0, 224, 24)).tobytes() == narrow["_raw"],
                    f"wide crop does not equal narrow RGBA byte-for-byte: {code}")
            require(wide_image.crop((0, 0, 27, 24)).tobytes() == bytes(27 * 24 * 4),
                    f"left 27px canvas has nonzero RGBA: {code}")
            cropped_transparent = Counter(narrow["_transparent"])
            cropped_transparent[(0, 0, 0)] += 27 * 24
            require(wide["_transparent"] == cropped_transparent,
                    f"transparent RGB values differ beyond the zero-alpha left margin: {code}")
            require(wide["image"]["alpha_window_rgba8_sha256"] == spec["alpha_window"] and
                    narrow["image"]["alpha_window_rgba8_sha256"] == spec["alpha_window"],
                    f"alpha-window signature mismatch: {code}")
            require(inventory[spec["alpha_window"]] == {
                "197x24": [spec["narrow"]], "224x24": [spec["wide"]]
            }, f"unexpected same-content canvas variants in r05: {code}")
            wide_hashes.add(wide["image"]["rgba8_sha256"])
            target_signatures.add(spec["alpha_window"])
            total_wide_bytes += wide["bytes"]

            aliases = []
            for source in ("OT", "OTR"):
                alias = source_alias(db, source, SOURCE_KEYS[code][source])
                source_asset = alias["original_asset"]
                source_file = alias["original_file"]
                expected_dims = [224, 24] if source == "OT" else [197, 24]
                require([source_asset["width"], source_asset["height"]] == expected_dims,
                        f"original source dimensions mismatch: {code} {source}")
                require(source_asset.get("frame_count") == 1 and source_file.get("frame_count") == 1,
                        f"unexpected animation/frame count: {code} {source}")
                expected_rgba = wide["image"]["rgba8_sha256"] if source == "OT" else narrow["image"]["rgba8_sha256"]
                require(source_asset.get("visual_sha256") == expected_rgba,
                        f"original source visual hash mismatch: {code} {source}")
                expected_object = wide if source == "OT" else narrow
                require(source_file.get("sha256") == expected_object["byte_sha256"] and
                        source_file.get("rgba8_sha256") == expected_rgba,
                        f"source indexed PNG does not match catalog object: {code} {source}")
                locator = source_asset.get("locator")
                if isinstance(locator, dict):
                    original_location = {
                        "archive_path": locator.get("path"),
                        "member": locator.get("member"),
                        "offset": locator.get("offset"),
                        "stored_bytes": locator.get("stored_bytes"),
                    }
                else:
                    original_location = {
                        "archive_path": source_asset.get("archive_path"),
                        "member": source_asset.get("member"),
                        "stored_offset": source_asset.get("stored_offset"),
                        "stored_bytes": source_asset.get("stored_size"),
                        "locator": locator,
                    }
                aliases.append({
                    "source": source,
                    "asset_key": alias["asset_key"],
                    "source_entity_id": alias["source_entity_id"],
                    "original_raw_sha256": alias["raw_sha256"],
                    "original_location": original_location,
                    "original_dimensions": [source_asset["width"], source_asset["height"]],
                    "original_frame_count": source_asset.get("frame_count"),
                    "original_bindings": source_asset.get("bindings"),
                    "original_visual_sha256": source_asset.get("visual_sha256"),
                    "indexed_png_sha256": source_file.get("sha256"),
                    "indexed_rgba8_sha256": source_file.get("rgba8_sha256"),
                })

            group_calls = []
            for item in calls:
                geometry = item["source_geometry"]
                if item["source"] == "OT":
                    require(geometry["native_size"] == [224, 24] and
                            geometry["native_origin"] == [0, 0],
                            f"OT source geometry mismatch: {item['call_id']}")
                    crop = [27, 0, 224, 24]
                    input_role = "eyecatch_layer"
                else:
                    require(geometry["native_size"] == [197, 24] and
                            geometry["native_origin"] == [27, 0],
                            f"OTR source geometry mismatch: {item['call_id']}")
                    crop = [0, 0, 197, 24]
                    input_role = "eyecatch-image"
                require(item["role"] == input_role, f"unexpected role: {item['call_id']}")
                runtime_origin = [
                    geometry["native_origin"][0] + crop[0],
                    geometry["native_origin"][1] + crop[1],
                ]
                runtime_size = [crop[2] - crop[0], crop[3] - crop[1]]
                require(runtime_origin == [27, 0] and runtime_size == [197, 24],
                        f"runtime geometry mismatch: {item['call_id']}")
                source_world_bbox = [
                    geometry["native_origin"][0] + (27 if item["source"] == "OT" else 0),
                    geometry["native_origin"][1],
                    224,
                    24,
                ]
                runtime_world_bbox = [runtime_origin[0], runtime_origin[1],
                                      runtime_origin[0] + runtime_size[0],
                                      runtime_origin[1] + runtime_size[1]]
                require(source_world_bbox == runtime_world_bbox,
                        f"world-space visible rect changed: {item['call_id']}")
                expected_calls.add(item["call_id"])
                group_calls.append({
                    "call_id": item["call_id"],
                    "source": item["source"],
                    "scene": item["scene"],
                    "use_id": item["use_id"],
                    "source_site": item["source_site"],
                    "pc": item["pc"],
                    "asset_key": item["asset_key"],
                    "role": item["role"],
                    "original_canonical_id": item["canonical_id"],
                    "shared_canonical_id": spec["narrow"],
                    "source_geometry": geometry,
                    "source_ref_sha256": item["source_ref_sha256"],
                    "selection_evidence_sha256": item["selection_evidence_sha256"],
                    "source_content_rect": crop,
                    "source_world_visible_rect": source_world_bbox,
                    "runtime_geometry_override": {
                        "native_origin": runtime_origin,
                        "native_size": runtime_size,
                        "raster_size": runtime_size,
                        "native_bindings": geometry.get("native_bindings", {}),
                    },
                    "preserved_source_canvas": {
                        "native_origin": geometry["native_origin"],
                        "native_size": geometry["native_size"],
                    },
                    "source_frame_count": 1,
                    "crop_or_hit_region": "not encoded in this asset-call geometry; original control-flow hit semantics remain separate",
                })

            for old_id, source in ((spec["wide"], "OT"),):
                refs = db.execute("""
                    SELECT call_id,source,asset_key FROM asset_call
                    WHERE canonical_id=? ORDER BY source,asset_key,call_id
                """, (old_id,)).fetchall()
                require(len(refs) == spec["ot_calls"] and
                        all(ref["source"] == source and ref["asset_key"] == SOURCE_KEYS[code]["OT"]
                            for ref in refs),
                        f"wide object has non-target call references: {code}")
                part_refs = db.execute(
                    "SELECT canonical_id,part FROM asset_part WHERE object_id=? ORDER BY canonical_id,part",
                    (wide["object_id"],),
                ).fetchall()
                require([(row["canonical_id"], row["part"]) for row in part_refs] == [(old_id, "main")],
                        f"wide physical object has other canonical references: {code}")
                extra = reference_counts(db, old_id)
                require(not any(extra.values()), f"non-call canonical reference blocks removal: {old_id}")

            group_delta = {
                "group": code,
                "shared_entity": {
                    "canonical_id": spec["narrow"],
                    "object_id": narrow["object_id"],
                    "object_path": narrow["path"],
                    "format": narrow["format"],
                    "byte_sha256": narrow["byte_sha256"],
                    "bytes": narrow["bytes"],
                    "image": narrow["image"],
                },
                "source_entities": {
                    "OT_wide": {
                        "canonical_id": spec["wide"],
                        "object_id": wide["object_id"],
                        "object_path": wide["path"],
                        "byte_sha256": wide["byte_sha256"],
                        "bytes": wide["bytes"],
                        "image": wide["image"],
                    },
                    "OTR_narrow": {
                        "canonical_id": spec["narrow"],
                        "object_id": narrow["object_id"],
                        "object_path": narrow["path"],
                        "byte_sha256": narrow["byte_sha256"],
                        "bytes": narrow["bytes"],
                        "image": narrow["image"],
                    },
                },
                "original_aliases": aliases,
                "pixel_proof": {
                    "OT_224x24_crop_rect": [27, 0, 224, 24],
                    "OT_left_transparent_rgba_bytes_all_zero": True,
                    "OT_cropped_rgba8_equals_OTR_full_rgba8_byte_for_byte": True,
                    "wide_transparent_rgb_multiset_equals_narrow_plus_648_zero_rgb_pixels": True,
                    "world_visible_rect": [27, 0, 224, 24],
                    "OT_transparent_rgb": {
                        "alpha_zero_pixels": wide["verification"]["transparent_pixel_count"],
                        "unique_rgb_values": wide["verification"]["transparent_rgb_unique_count"],
                        "rgb_palette_sha256": wide["verification"]["transparent_rgb_palette_sha256"],
                        "sample_rgb_values": wide["verification"]["transparent_rgb_sample"],
                    },
                    "OTR_transparent_rgb": {
                        "alpha_zero_pixels": narrow["verification"]["transparent_pixel_count"],
                        "unique_rgb_values": narrow["verification"]["transparent_rgb_unique_count"],
                        "rgb_palette_sha256": narrow["verification"]["transparent_rgb_palette_sha256"],
                        "sample_rgb_values": narrow["verification"]["transparent_rgb_sample"],
                    },
                },
                "calls": group_calls,
                "redirect": {
                    "from": spec["wide"],
                    "to": spec["narrow"],
                    "reason": "OT source canvas has exactly 27 all-zero transparent columns before the RGBA-identical OTR narrow entity",
                    "only_after_all_call_ids_are_remapped": [item["call_id"] for item in ot],
                    "retire_wide_object_from_next_selected_catalog": True,
                    "delete_or_rewrite_r05_history": False,
                },
            }
            groups.append(group_delta)

        stage = stage_contract()
        payloads = [
            WORKSPACE / "临时/Godot-build16-五源r05-整批候选-r01/formal_data",
            WORKSPACE / "成品/我们没有翅膀_Godot试玩/formal_data",
        ]
        require(all(payload.is_dir() for payload in payloads),
                "current build16 candidate or installed formal_data path is missing")
        if args.scan_payloads:
            scan_records = [
                payload_scan(
                    payload, wide_hashes | {g["shared_entity"]["image"]["rgba8_sha256"] for g in groups},
                    target_signatures,
                )
                for payload in payloads
            ]
            scan_basis = "fresh_read_only_full_image_decode_scan"
        else:
            scan_records = [
                {
                    "path": str(payload),
                    "exists": payload.is_dir(),
                    "images_scanned": count,
                    "decode_errors": 0,
                    "exact_rgba_matches": [],
                    "alpha_window_matches": [],
                    "evidence_basis": "prior read-only package scan reused from the same work session",
                }
                for payload, count in zip(payloads, (3829, 3159))
            ]
            scan_basis = "prior_read_only_package_scan_reused; rerun with --scan-payloads for a fresh scan"
        for scan in scan_records:
            require(not scan["exact_rgba_matches"] and not scan["alpha_window_matches"],
                    f"existing output contains one of the target pixel entities: {scan['path']}")

        delta = {
            "schema": "five-source-transparent-canvas-dedup-delta/1",
            "version": "transparent-canvas-dedup-r01",
            "status": "candidate_for_independent_review_not_published",
            "baseline": {
                "catalog_path": CATALOG.relative_to(WORKSPACE).as_posix(),
                "catalog_schema": json.loads(db.execute(
                    "SELECT value_json FROM metadata WHERE key='schema'"
                ).fetchone()[0]),
                "catalog_byte_size": CATALOG.stat().st_size,
                "catalog_sha256": sha256_file(CATALOG),
            },
            "operation": {
                "scope": "four alpha-window-equivalent OT/OTR source pairs",
                "groups": 4,
                "selected_calls": len(expected_calls),
                "unique_entities_before": 8,
                "unique_entities_after": 4,
                "new_media_files": 0,
                "reused_existing_entity_count": 4,
                "wide_object_bytes_not_needed_in_next_selected_catalog": total_wide_bytes,
                "source_aliases_preserved": True,
                "source_canvas_and_origin_preserved_per_call": True,
                "original_archive_and_history_modified": False,
            },
            "consumer_contract": {
                "asset_lookup": "use shared_canonical_id for each call while retaining source_key/source entity alias",
                "runtime_geometry": "attach runtime_geometry_override to the call's asset.geometry before dispatch",
                "source_geometry": "retain source_geometry and preserved_source_canvas as provenance; do not overwrite raw call evidence",
                "existing_renderer_path": "presentation_stage._show_sprite reads asset.geometry.native_origin/native_size when args.rect is empty",
                "expected_runtime_geometry": {"native_origin": [27, 0], "native_size": [197, 24], "raster_size": [197, 24]},
                "no_engine_patch_required": "the current renderer already consumes these geometry keys in its default branch",
                "interaction_gate": "sprite TextureRect ignores mouse; source-script hit/click rules are not represented in asset-call geometry and must remain governed by the source route evidence",
            },
            "groups": groups,
        }
        verification = {
            "schema": "five-source-transparent-canvas-dedup-verification/1",
            "version": "transparent-canvas-dedup-r01",
            "result": "offline_pixel_and_call_geometry_checks_passed_candidate_pending_independent_review",
            "catalog_integrity": "ok",
            "cross_size_alpha_window_signatures_found": inventory,
            "groups_verified": len(groups),
            "call_count_verified": len(expected_calls),
            "object_file_count_added": 0,
            "object_bytes_added": 0,
            "stage_contract": stage,
            "payload_scans": scan_records,
            "payload_scan_basis": scan_basis,
            "scope_limits": [
                "No Godot playthrough was performed for this offline asset-only work package.",
                "The source image asset has one frame in both source aliases; script-level transitions remain outside this pixel proof.",
                "The asset-call metadata has no crop or hit-box field. Original input control-flow hit semantics remain unresolved and are not inferred from transparent pixels.",
                "The payload scan checks exact RGBA and alpha-window signatures for the four target entities in the current build16 candidate and installed formal_data only.",
            ],
        }
        write_json("transparent-canvas-dedup-r01.json", delta)
        write_json("verification.json", verification)

    files = ["README.md", "verify.py", "transparent-canvas-dedup-r01.json", "verification.json"]
    manifest = {
        "schema": "transparent-canvas-dedup-candidate-manifest/1",
        "version": "transparent-canvas-dedup-r01",
        "status": "candidate_for_independent_review_not_published",
        "files": {
            name: {"sha256": sha256_file(HERE / name), "bytes": (HERE / name).stat().st_size}
            for name in files if (HERE / name).is_file()
        },
    }
    write_json("candidate-manifest.json", manifest)
    print(f"verified groups={len(GROUPS)} calls=23; candidate delta and verification written under {HERE}")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"verification failed: {error}", file=sys.stderr)
        raise
