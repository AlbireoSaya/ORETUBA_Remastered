#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Offline, read-only recheck for the fixed 78-point OTA media cohort.

Only writes the JSON outputs beside this script. It reads source LPK members
into memory; it never extracts or copies media files.
"""
from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import shutil
import sqlite3
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def find_project_root(script: Path) -> Path:
    for parent in script.resolve().parents:
        if (parent / "AGENTS.md").is_file() and (parent / "Galgame.md").is_file():
            return parent
    raise RuntimeError("Could not locate Galgame project root from this script")


def walk_dicts(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from walk_dicts(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk_dicts(child)


def load_local_media_helpers(root: Path):
    community = root / "工具" / "lucifen" / "Lucifen-Tools"
    lpk_path = root / "工程" / "我们没有翅膀R" / "工具" / "lpk_media.py"
    elg_path = community / "elg2png.py"
    sys.path.insert(0, str(community))
    spec = importlib.util.spec_from_file_location("ota_gap_lpk_media", lpk_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load local LPK helper: {lpk_path}")
    lpk = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lpk)
    lpk.KEYS = str(community / "LPK-Keys.json")
    lpk.GAME = "Ore-tachi ni Tsubasa wa Nai AfterStory"
    elg_spec = importlib.util.spec_from_file_location("ota_gap_elg2png", elg_path)
    if elg_spec is None or elg_spec.loader is None:
        raise RuntimeError(f"Could not load local ELG helper: {elg_path}")
    elg = importlib.util.module_from_spec(elg_spec)
    elg_spec.loader.exec_module(elg)
    return lpk, elg.Reader, lpk_path, elg_path


def decode_image_bytes(raw: bytes, reader_type):
    header = reader_type(raw)
    header.read_header()
    meta = {
        "elg_type": int(header.type),
        "bpp": int(header.bpp),
        "size": [int(header.w), int(header.h)],
        "origin": [int(header.offset_x), int(header.offset_y)],
    }
    image = reader_type(raw).decode().convert("RGBA")
    rgba = image.tobytes()
    meta["rgba8_sha256"] = sha256_bytes(rgba)
    meta["rgba8_bytes"] = len(rgba)
    return meta, image.size, rgba


def decoded_ogg(raw: bytes, channels: int, sample_rate: int, ffmpeg: str):
    command = [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        "pipe:0",
        "-map",
        "0:a:0",
        "-ac",
        str(channels),
        "-ar",
        str(sample_rate),
        "-f",
        "s32le",
        "-acodec",
        "pcm_s32le",
        "pipe:1",
    ]
    proc = subprocess.run(command, input=raw, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
    if proc.returncode:
        raise RuntimeError(f"ffmpeg decode failed ({proc.returncode}): {proc.stderr[:300]!r}")
    pcm = proc.stdout
    frame_bytes = channels * 4
    if not pcm or len(pcm) % frame_bytes:
        raise RuntimeError(f"Unexpected s32le PCM length: {len(pcm)}")
    return {
        "pcm_format": "s32le",
        "pcm_sha256": sha256_bytes(pcm),
        "pcm_bytes": len(pcm),
        "samples_per_channel": len(pcm) // frame_bytes,
    }


def source_member(lpk, archive_handles, archive_path: str, entry: str):
    p = str(Path(archive_path))
    if p not in archive_handles:
        archive_handles[p] = lpk.load(p)
    return lpk.read(archive_handles[p], entry)


def index_dataset(label: str, formal_root: Path, uses: dict[int, dict], r07_scene_root: Path):
    index_path = formal_root / "presentation-media-index-visual-v2.json"
    result = {
        "label": label,
        "formal_root": str(formal_root),
        "index_path": str(index_path),
        "index_present": index_path.is_file(),
        "uses": {},
        "exact_default_step_use_ids": [],
        "exact_native_control_use_ids": [],
        "manifest": None,
    }
    if not index_path.is_file():
        result["uses"] = {str(uid): {"index_entry": None} for uid in uses}
        return result

    index = read_json(index_path)
    result["index_sha256"] = sha256_file(index_path)
    result["index_assets"] = index.get("assets")
    scene_files = {(x.get("source"), x.get("scene")): x.get("file") for x in index.get("scenes", [])}
    scene_shards = {}
    matches = defaultdict(list)
    for uid, row in uses.items():
        ref = row["action"]["reference"]
        scene_key = (ref["source"], ref["scene"])
        rel = scene_files.get(scene_key)
        if rel is None:
            continue
        if scene_key not in scene_shards:
            shard_path = formal_root / rel
            scene_shards[scene_key] = read_json(shard_path) if shard_path.is_file() else []
        for item in scene_shards[scene_key]:
            if (item.get("reference") or {}).get("use_id") == uid:
                matches[uid].append(item)

    for uid, row in uses.items():
        items = matches.get(uid, [])
        entry = {"entry_count": len(items), "index_entry": None}
        if items:
            item = items[0]
            files = {}
            for part, uri in (item.get("files") or {}).items():
                rel = uri[6:] if isinstance(uri, str) and uri.startswith("res://") else uri
                file_path = formal_root / rel if isinstance(rel, str) else None
                files[part] = {
                    "uri": uri,
                    "present": bool(file_path and file_path.is_file()),
                    "sha256": sha256_file(file_path) if file_path and file_path.is_file() else None,
                }
            entry["index_entry"] = {
                "status": item.get("status"),
                "reason": item.get("reason"),
                "reference": item.get("reference"),
                "geometry": item.get("geometry"),
                "native_dependency": item.get("native_dependency"),
                "runtime_binding": item.get("runtime_binding"),
                "files": files,
            }
        result["uses"][str(uid)] = entry

    manifest_path = formal_root / "执行稿" / "r07" / "manifest.json"
    if manifest_path.is_file():
        manifest = read_json(manifest_path)
        result["manifest"] = {
            "path": str(manifest_path),
            "sha256": sha256_file(manifest_path),
            "scene_count": len(manifest.get("scenes", [])),
        }
        manifest_scenes = {(x.get("source"), x.get("scene")): x.get("file") for x in manifest.get("scenes", [])}
        exact_steps = []
        exact_controls = []
        checked_scenes = {}
        for uid, row in uses.items():
            ref = row["action"]["reference"]
            key = (ref["source"], ref["scene"])
            rel = manifest_scenes.get(key)
            if not rel:
                continue
            if key not in checked_scenes:
                scene_path = manifest_path.parent / rel
                checked_scenes[key] = read_json(scene_path) if scene_path.is_file() else {}
            scene_data = checked_scenes[key]
            expected = f"ota:{ref['scene']}:{ref['pc']}"
            if any(isinstance(s, dict) and s.get("id") == expected for s in scene_data.get("steps", [])):
                exact_steps.append(uid)
            found_control = False
            for control in scene_data.get("native_controls", []):
                if not isinstance(control, dict):
                    continue
                step = control.get("step") or {}
                media = step.get("media") or {}
                origin_site = (step.get("origin") or {}).get("site") or {}
                if media.get("use_id") == uid or (
                    step.get("source_record") == f"ota:{ref['scene']}:{ref['pc']}:tob_record"
                    and origin_site.get("offset") == ref["pc"]
                ):
                    found_control = True
                    break
            if found_control:
                exact_controls.append(uid)
        result["exact_default_step_use_ids"] = sorted(exact_steps)
        result["exact_native_control_use_ids"] = sorted(exact_controls)

    return result


def main():
    script_path = Path(__file__).resolve()
    packet = script_path.parent
    root = find_project_root(script_path)
    acceptance = root / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "资源组" / "游戏资源库" / "验收" / "未链接正文媒体原位-r01"
    candidate_path = acceptance / "可采用原生用点.jsonl"
    old_receipt_path = acceptance / "量化回执.json"
    catalog_path = root / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "资源组" / "游戏资源库" / "五源定稿候选" / "r05" / "catalog.sqlite3"
    catalog_dir = catalog_path.parent
    source_r05 = root / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "资源组" / "剧本" / "Godot正式剧本" / "逐场演出" / "OTA" / "ota-source-r05" / "各场"
    service_receipt_path = root / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "资源组" / "游戏资源库" / "五源定稿候选" / "r06-services-r02" / "source-receipt.json"
    service_freeze_path = service_receipt_path.parent / "冻结清单.json"
    stage_rules_path = root / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "资源组" / "剧本" / "Godot正式剧本" / "逐场演出" / "OTA" / "ota-stage-r03" / "规则.json"
    current_formal = root / "成品" / "我们没有翅膀_Godot试玩" / "formal_data"
    r05_candidate_formal = root / "临时" / "Godot-build16-五源r05-整批候选-r01" / "formal_data"
    r05_portable_formal = root / "临时" / "Godot-build16-五源r05-整批候选-r01" / "windows-portable-r04" / "formal_data"

    if not candidate_path.is_file() or not catalog_path.is_file():
        raise FileNotFoundError("Fixed 78-point candidate or r05 catalog missing")
    raw_lines = candidate_path.read_text(encoding="utf-8").splitlines()
    rows = [json.loads(line) for line in raw_lines if line.strip()]
    uses = {int(row["action"]["reference"]["use_id"]): row for row in rows}
    if len(uses) != 78:
        raise RuntimeError(f"Expected the fixed 78 use points, got {len(uses)} unique IDs")

    old_receipt = read_json(old_receipt_path)
    conn = sqlite3.connect(catalog_path)
    conn.row_factory = sqlite3.Row
    lpk, Reader, lpk_helper_path, elg_helper_path = load_local_media_helpers(root)
    archive_handles = {}
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg was not found on PATH")

    source_scene_cache = {}
    source_images = {}
    source_audio = {}
    hd_provenance_paths = set()
    use_results = []
    counters = Counter()
    unique_canonical = set()
    unique_object = set()
    unique_alias = set()
    operations = Counter()
    image_coordinate_groups = Counter()
    package_media_rows = {}

    datasets = [
        ("current_installed", current_formal),
        ("r05_build_candidate", r05_candidate_formal),
        ("r05_portable_r04", r05_portable_formal),
    ]
    dataset_results = [index_dataset(label, path, uses, path / "执行稿" / "r07" / "scenes") for label, path in datasets]
    for ds in dataset_results:
        package_media_rows[ds["label"]] = ds["uses"]

    for uid in sorted(uses):
        row = uses[uid]
        action = row["action"]
        ref = action["reference"]
        kind = action["kind"]
        asset_key = ref["asset_key"]
        use_id = int(uid)
        operations[action["original"]["operation"]] += 1
        unique_canonical.add(action.get("canonical_id"))

        call = conn.execute(
            "SELECT * FROM asset_call WHERE source=? AND use_id=?",
            (ref["source"], use_id),
        ).fetchone()
        alias = conn.execute(
            "SELECT * FROM asset_alias WHERE source=? AND asset_key=?",
            (ref["source"], asset_key),
        ).fetchone()
        if call is None or alias is None:
            raise RuntimeError(f"Missing r05 catalog row for use_id {use_id}")
        unique_alias.add((ref["source"], asset_key))

        call_checks = {
            "source": call["source"] == ref["source"],
            "scene": call["scene"] == ref["scene"],
            "pc": call["pc"] == ref["pc"],
            "asset_key": call["asset_key"] == asset_key,
            "kind": call["kind"] == kind,
            "role": call["role"] == action.get("role"),
            "canonical_id": call["canonical_id"] == action.get("canonical_id"),
            "selection_status_matches_candidate": call["selection_status"] == action.get("selection_status"),
        }
        if not all(call_checks.values()):
            raise RuntimeError(f"Catalog identity mismatch for use_id {use_id}: {call_checks}")

        original_asset = json.loads(alias["original_asset_json"])
        locator = original_asset["locator"]
        archive = locator["archive"]
        entry_name = locator["entry"]
        original_bytes = source_member(lpk, archive_handles, archive, entry_name)
        original_byte_sha = sha256_bytes(original_bytes)
        source_sha_ok = original_byte_sha == alias["raw_sha256"] == original_asset.get("raw_sha256")
        if not source_sha_ok:
            raise RuntimeError(f"Original LPK payload hash mismatch at use_id {use_id}")

        canonical_id = call["canonical_id"]
        object_rows = conn.execute(
            "SELECT mo.* FROM asset_part ap JOIN media_object mo ON mo.object_id=ap.object_id WHERE ap.canonical_id=? ORDER BY ap.part",
            (canonical_id,),
        ).fetchall()
        if not object_rows:
            raise RuntimeError(f"No r05 object rows for use_id {use_id}")
        canonical_objects = []
        point_parts = {p["object_id"]: p for p in action.get("parts", [])}
        for obj in object_rows:
            unique_object.add(obj["object_id"])
            part = point_parts.get(obj["object_id"])
            object_path = catalog_dir / obj["relative_path"]
            if not object_path.is_file():
                raise RuntimeError(f"r05 object missing for use_id {use_id}: {obj['relative_path']}")
            object_bytes = object_path.read_bytes()
            object_byte_sha = sha256_bytes(object_bytes)
            byte_ok = object_byte_sha == obj["byte_sha256"] and part is not None and object_byte_sha == part["byte_sha256"]
            if not byte_ok:
                raise RuntimeError(f"r05 object byte mismatch for use_id {use_id}")
            image_info = json.loads(obj["image_json"]) if obj["image_json"] else None
            provenance = conn.execute(
                "SELECT input_path,input_byte_sha256 FROM object_provenance WHERE object_id=?",
                (obj["object_id"],),
            ).fetchone()
            object_details = {
                "part": part["part"] if part else None,
                "object_id": obj["object_id"],
                "relative_path": obj["relative_path"],
                "format": obj["format"],
                "byte_sha256": object_byte_sha,
                "selection_status": call["selection_status"],
            }
            if kind == "image":
                png = __import__("PIL.Image", fromlist=["Image"]).open(io.BytesIO(object_bytes)).convert("RGBA")
                png_rgba = png.tobytes()
                png_rgba_sha = sha256_bytes(png_rgba)
                if asset_key not in source_images:
                    decoded, _, _ = decode_image_bytes(original_bytes, Reader)
                    source_images[asset_key] = decoded
                decoded = source_images[asset_key]
                expected_image = (image_info or {}).get("rgba8_sha256")
                if call["selection_status"] == "selected_original":
                    image_ok = (
                        list(png.size) == decoded["size"]
                        and png_rgba_sha == decoded["rgba8_sha256"]
                        and png_rgba_sha == expected_image
                        and list(decoded["size"]) == (image_info or {}).get("size")
                    )
                    if not image_ok:
                        raise RuntimeError(f"Original ELG-to-r05 RGBA mismatch for use_id {use_id}")
                    counters["selected_original_image_rgba_equalities"] += 1
                    object_details["image_selection"] = {
                        "source_elg_rgba_equals_r05": True,
                        "r05_geometry": json.loads(call["geometry_json"] or "{}"),
                    }
                elif call["selection_status"] == "selected_hd":
                    if provenance is None:
                        raise RuntimeError(f"Missing HD object provenance for use_id {use_id}")
                    provenance_path = root / provenance["input_path"]
                    hd_provenance_paths.add(provenance_path)
                    provenance_sha = sha256_file(provenance_path) if provenance_path.is_file() else None
                    geometry = json.loads(call["geometry_json"] or "{}")
                    native_size = geometry.get("native_size")
                    raster_size = geometry.get("raster_size")
                    scale = geometry.get("texture_scale")
                    geometry_maps_original = bool(
                        native_size == decoded["size"]
                        and raster_size == list(png.size)
                        and scale
                        and [round(native_size[i] * scale[i]) for i in range(2)] == list(png.size)
                        and geometry.get("native_anchor_policy") == "original_use_context"
                    )
                    image_ok = (
                        png_rgba_sha == expected_image
                        and provenance_sha == provenance["input_byte_sha256"] == object_byte_sha
                        and geometry_maps_original
                    )
                    if not image_ok:
                        raise RuntimeError(f"HD object/provenance/geometry mismatch for use_id {use_id}")
                    counters["selected_hd_object_provenance_matches"] += 1
                    object_details["image_selection"] = {
                        "source_elg_rgba_equals_r05": False,
                        "r05_object_matches_pinned_hd_provenance": True,
                        "provenance_path": provenance["input_path"],
                        "provenance_sha256": provenance_sha,
                        "geometry_maps_original_canvas_and_anchor_policy": True,
                        "r05_geometry": geometry,
                    }
                else:
                    raise RuntimeError(f"Unexpected image selection status {call['selection_status']!r} for use_id {use_id}")
                object_details["image"] = {
                    "size": list(png.size),
                    "rgba8_sha256": png_rgba_sha,
                    "rgba8_sha256_matches_r05_metadata": png_rgba_sha == expected_image,
                }
                object_details["source_elg_header"] = decoded
            else:
                raw_payload_matches = object_byte_sha == original_byte_sha
                if not raw_payload_matches:
                    raise RuntimeError(f"r05 Ogg object differs from original LPK payload for use_id {use_id}")
                object_details["audio"] = {"raw_payload_matches_original_ogg": raw_payload_matches}
            canonical_objects.append(object_details)

        if kind == "image":
            if asset_key not in source_images:
                decoded, _, _ = decode_image_bytes(original_bytes, Reader)
                source_images[asset_key] = decoded
            header = source_images[asset_key]
            geometry_json = json.loads(call["geometry_json"] or "{}")
            group = action["original"]["operation"]
            image_coordinate_groups[group] += 1
            point_geometry = {
                "catalog_native_origin_is_blank": geometry_json.get("native_origin") is None,
                "original_elg_header_origin": header["origin"],
                "original_elg_header_size": header["size"],
                "coordinate_semantics": (
                    "resource_anchor_known; display position follows character-row state and subsequent stage/motion calls"
                    if group == "ota.op.73"
                    else "resource_anchor_known; op102 replaces the selected row and crossfades a pre-drawn scene"
                ),
                "runtime_screen_vertex_from_header_alone": False,
            }
        else:
            expected_channels = int(original_asset.get("channels", 1))
            expected_rate = int(original_asset.get("sample_rate", 44100))
            pcm = decoded_ogg(original_bytes, expected_channels, expected_rate, ffmpeg)
            if pcm["pcm_sha256"] != original_asset.get("pcm_sha256"):
                raise RuntimeError(f"Decoded PCM hash mismatch for use_id {use_id}")
            if pcm["samples_per_channel"] != original_asset.get("samples"):
                raise RuntimeError(f"Decoded PCM sample count mismatch for use_id {use_id}")
            source_audio[asset_key] = {
                "raw_sha256": original_byte_sha,
                "pcm": pcm,
                "channels": expected_channels,
                "sample_rate": expected_rate,
                "codec": original_asset.get("codec"),
            }
            point_geometry = None

        # Reuse the reviewed source-R05 event as operation/argument evidence.
        source_scene_key = ref["scene"]
        if source_scene_key not in source_scene_cache:
            source_path = source_r05 / f"{source_scene_key}.json"
            source_scene_cache[source_scene_key] = read_json(source_path) if source_path.is_file() else {}
        source_scene = source_scene_cache[source_scene_key]
        source_event = None
        source_event_by_offset = {}
        for event in source_scene.get("events", []):
            event_offset = (event.get("site") or {}).get("offset")
            if event_offset is not None:
                source_event_by_offset[int(event_offset)] = event
            if any(int(resource.get("use_id", -1)) == use_id for resource in event.get("resources", [])):
                source_event = event
        if source_event is None:
            raise RuntimeError(f"Missing OTA source-r05 event for use_id {use_id}")
        next_offset = ((source_event.get("next") or {}).get("lexical") or {}).get("offset")
        successor_event = source_event_by_offset.get(int(next_offset)) if next_offset is not None else None

        def concise_event(event):
            if not event:
                return None
            return {
                "site": event.get("site"),
                "label": event.get("label"),
                "operation": event.get("operation"),
                "parameters": event.get("parameters"),
                "performance": event.get("performance"),
            }

        package_status = {}
        for ds in dataset_results:
            entry = package_media_rows[ds["label"]][str(use_id)]
            hit = entry.get("index_entry")
            package_status[ds["label"]] = {
                "index_entry_count": entry.get("entry_count", 0),
                "status": hit.get("status") if hit else None,
                "runtime_binding_present": bool(hit and hit.get("runtime_binding")),
                "native_dependency_present": bool(hit and hit.get("native_dependency")),
                "geometry": hit.get("geometry") if hit else None,
                "files": hit.get("files") if hit else None,
            }

        result = {
            "use_id": use_id,
            "source": ref["source"],
            "scene": ref["scene"],
            "pc": ref["pc"],
            "asset_key": asset_key,
            "kind": kind,
            "role": action.get("role"),
            "original_operation": action["original"]["operation"],
            "original_record_sha256": action["original"]["record_sha256"],
            "condition": action["original"].get("condition"),
            "original_archive": archive,
            "original_entry": entry_name,
            "original_member_sha256": original_byte_sha,
            "r05_asset_alias_raw_sha256": alias["raw_sha256"],
            "r05_catalog_call_checks": call_checks,
            "canonical_id": canonical_id,
            "canonical_objects": canonical_objects,
            "source_event": {
                "call": concise_event(source_event),
                "immediate_successor": concise_event(successor_event),
            },
            "geometry": point_geometry,
            "audio_decode": source_audio.get(asset_key) if kind == "audio" else None,
            "package": package_status,
        }
        use_results.append(result)

    # r06-services-r02 is an approved service-index delta, not a body-media package.
    service_receipt = read_json(service_receipt_path)
    service_ids = sorted(int(x["original_use_id"]) for x in service_receipt.get("corrected_rows", []))
    service_overlap = sorted(set(service_ids) & set(uses))

    dataset_summaries = []
    for ds in dataset_results:
        entries = [v for v in ds["uses"].values()]
        hit_entries = [v.get("index_entry") for v in entries if v.get("index_entry")]
        dataset_summaries.append({
            "label": ds["label"],
            "formal_root": ds["formal_root"],
            "index_present": ds["index_present"],
            "index_sha256": ds.get("index_sha256"),
            "index_assets": ds.get("index_assets"),
            "indexed_use_points": sum(int(v.get("entry_count", 0) > 0) for v in entries),
            "active_runtime_bindings": sum(bool(x.get("runtime_binding")) for x in hit_entries),
            "staged_entries": sum(x.get("status") == "staged" for x in hit_entries),
            "exact_default_step_use_ids": ds["exact_default_step_use_ids"],
            "exact_native_control_use_ids": ds["exact_native_control_use_ids"],
            "manifest": ds["manifest"],
        })

    summary = {
        "schema": "ota-unlinked-body-media-r06-review/1",
        "cohort": {
            "candidate_path": str(candidate_path),
            "candidate_sha256": sha256_file(candidate_path),
            "count": len(use_results),
            "source_counts": dict(Counter(x["source"] for x in use_results)),
            "kind_counts": dict(Counter(x["kind"] for x in use_results)),
            "operation_counts": dict(operations),
            "unique_asset_keys": len(unique_alias),
            "unique_canonical_ids": len(unique_canonical),
            "unique_object_ids": len(unique_object),
        },
        "baseline_not_rerun": {
            "quantification_receipt_path": str(old_receipt_path),
            "quantification_receipt_sha256": sha256_file(old_receipt_path),
            "legacy_cohort_rows": old_receipt.get("cohort", {}).get("rows"),
            "old_ota_native_image_uses": old_receipt.get("counts", {}).get("ota_native_image_uses"),
            "old_ota_native_voice_uses": old_receipt.get("counts", {}).get("ota_native_voice_uses"),
            "note": "The 1366-row legacy audit was not rerun; this packet recalculates only its fixed 78 OTA candidates.",
        },
        "semantic_geometry": {
            "catalog_native_origin_blank_image_uses": sum(x["geometry"]["catalog_native_origin_is_blank"] for x in use_results if x["kind"] == "image"),
            "source_elg_header_origin_verified_unique_images": len(source_images),
            "image_call_coordinate_groups": dict(image_coordinate_groups),
            "rule": "An ELG header origin is a resource anchor. It does not by itself establish a rendered screen vertex; op73 is row/stateful and op102 is row-replacement/crossfade.",
        },
        "original_media_integrity": {
            "r05_catalog_path": str(catalog_path),
            "r05_catalog_sha256": sha256_file(catalog_path),
            "catalog_calls_exact": len(use_results),
            "original_lpk_member_sha_matches": len(use_results),
            "image_use_count": sum(x["kind"] == "image" for x in use_results),
            "selected_original_image_rgba_equalities": counters["selected_original_image_rgba_equalities"],
            "selected_hd_object_provenance_matches": counters["selected_hd_object_provenance_matches"],
            "unique_source_image_headers_verified": len(source_images),
            "audio_use_count": sum(x["kind"] == "audio" for x in use_results),
            "audio_full_stream_pcm_hashes_verified": sum(x["kind"] == "audio" for x in use_results),
            "audio_was_listened_to": False,
        },
        "current_and_candidate_indexes": dataset_summaries,
        "r06_services_delta": {
            "path": str(service_receipt_path),
            "sha256": sha256_file(service_receipt_path),
            "schema": service_receipt.get("schema"),
            "corrected_use_count": len(service_ids),
            "media_payload_bytes_copied": service_receipt.get("media_payload_bytes_copied"),
            "new_source_calls_allocated": service_receipt.get("new_source_calls_allocated"),
            "body_candidate_overlap": service_overlap,
        },
        "scope_and_limits": [
            "Offline metadata and byte/pixel/PCM verification only; no original game was launched.",
            "No media was copied, extracted to disk, or added to a package.",
            "This is a mapping and source-integrity audit, not a Godot runtime binding or scene-playback acceptance.",
            "An unknown runtime screen vertex remains unclaimed where only source asset anchor and operation semantics are available.",
        ],
    }

    detail_path = packet / "逐用点.jsonl"
    summary_path = packet / "摘要.json"
    detail_path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in use_results), encoding="utf-8")
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    input_paths = [candidate_path, old_receipt_path, catalog_path, service_receipt_path, lpk_helper_path, elg_helper_path, stage_rules_path]
    if service_freeze_path.is_file():
        input_paths.append(service_freeze_path)
    input_paths.extend(source_r05 / f"{scene}.json" for scene in sorted(source_scene_cache))
    input_paths.extend(hd_provenance_paths)
    input_paths.extend(
        Path(ds["manifest"]["path"])
        for ds in dataset_results
        if ds.get("manifest") and ds["manifest"].get("path")
    )
    input_paths += [root / "成品" / "我们没有翅膀_Godot试玩" / "formal_data" / "presentation-media-index-visual-v2.json"]
    input_paths += [root / "临时" / "Godot-build16-五源r05-整批候选-r01" / "formal_data" / "presentation-media-index-visual-v2.json"]
    input_paths += [root / "临时" / "Godot-build16-五源r05-整批候选-r01" / "windows-portable-r04" / "formal_data" / "presentation-media-index-visual-v2.json"]
    for ds in dataset_results:
        formal_root = Path(ds["formal_root"])
        for use_entry in ds["uses"].values():
            item = use_entry.get("index_entry") or {}
            for file_info in (item.get("files") or {}).values():
                uri = file_info.get("uri")
                if isinstance(uri, str) and uri.startswith("res://"):
                    file_path = formal_root / uri[6:]
                    if file_path.is_file():
                        input_paths.append(file_path)
    frozen = {
        "schema": "ota-unlinked-body-media-review-freeze/1",
        "generated_local_time": "2026-11-28 Asia/Shanghai",
        "script_path": str(script_path),
        "script_sha256": sha256_file(script_path),
        "inputs": [
            {"path": str(path), "sha256": sha256_file(path)}
            for path in input_paths
            if path.is_file()
        ],
        "outputs": {
            detail_path.name: {"sha256": sha256_file(detail_path), "bytes": detail_path.stat().st_size},
            summary_path.name: {"sha256": sha256_file(summary_path), "bytes": summary_path.stat().st_size},
        },
        "status": "frozen_for_independent_review",
    }
    freeze_path = packet / "冻结清单.json"
    freeze_path.write_text(json.dumps(frozen, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    for handle in archive_handles.values():
        handle["mm"].close()
        handle["f"].close()
    conn.close()
    print(json.dumps({
        "uses": len(use_results),
        "summary": str(summary_path),
        "detail": str(detail_path),
        "freeze": str(freeze_path),
        "cohort": summary["cohort"],
        "semantic_geometry": summary["semantic_geometry"],
        "datasets": dataset_summaries,
        "r06_services_delta": summary["r06_services_delta"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
