#!/usr/bin/env python3
"""Map H19 text-path resource references onto the existing decoded R asset catalog.

This module deliberately reuses the already-generated asset catalog/assets:
  - ``elg_assets/asset_catalog.json`` and ``elg_assets/images``
  - ``r_scene_audio_catalog.tjs`` and ``audio_assets/se``
It does not unpack archives, decode images/audio again, or introduce a second
resource IR.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import struct
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

AUDIO_ROW_RE = re.compile(
    r"%\[key:'([^']+)', asset_id:'([^']*)', category:'([^']*)', archive:'([^']*)', "
    r"entry:'([^']*)', path:'([^']*)', bytes:(\d+), source_bytes:(\d+), "
    r"content_hash:'([^']*)', origin:'([^']*)', bare_key:'([^']*)'\]"
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8-sig") as stream:
        value = json.load(stream)
    if not isinstance(value, dict):
        raise ValueError("expected JSON object: %s" % path)
    return value


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def tjs_quote(value: str) -> str:
    text = str(value).replace("\\", "\\\\").replace("'", "\\'")
    text = text.replace("\r", "\\r").replace("\n", "\\n").replace("\t", "\\t")
    return "'" + text + "'"


def norm_ref(reference: str) -> str:
    return reference.replace("\\", "/").strip().lower()


def load_elg_rows(catalog_json: Path) -> Dict[str, Dict[str, Any]]:
    doc = read_json(catalog_json)
    rows = doc.get("assets")
    if not isinstance(rows, list):
        raise ValueError("asset catalog has no assets array: %s" % catalog_json)
    result: Dict[str, Dict[str, Any]] = {}
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("key"), str):
            raise ValueError("invalid asset catalog row")
        result[row["key"].lower()] = row
    return result


def load_audio_rows(catalog_tjs: Path) -> Dict[str, Dict[str, Any]]:
    text = catalog_tjs.read_text(encoding="utf-8-sig", errors="replace")
    result: Dict[str, Dict[str, Any]] = {}
    for match in AUDIO_ROW_RE.finditer(text):
        row = {
            "key": match.group(1),
            "asset_id": match.group(2),
            "category": match.group(3),
            "archive": match.group(4),
            "entry": match.group(5),
            "path": match.group(6),
            "bytes": int(match.group(7)),
            "source_bytes": int(match.group(8)),
            "content_hash": match.group(9),
            "origin": match.group(10),
            "bare_key": match.group(11),
        }
        result[row["key"].lower()] = row
    if not result:
        raise ValueError("no audio rows parsed from %s" % catalog_tjs)
    return result


def png_facts(path: Path) -> Dict[str, Any]:
    data = path.read_bytes()
    if len(data) < 33 or data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG signature")
    if data[12:16] != b"IHDR" or struct.unpack(">I", data[8:12])[0] != 13:
        raise ValueError("PNG IHDR missing")
    width, height = struct.unpack(">II", data[16:24])
    bit_depth, color_type = data[24], data[25]
    modes = {0: "Gray", 2: "RGB", 3: "Palette", 4: "GrayAlpha", 6: "RGBA"}
    return {
        "png_width": int(width),
        "png_height": int(height),
        "bit_depth": int(bit_depth),
        "color_type": int(color_type),
        "png_mode": modes.get(color_type, "ColorType%d" % color_type),
        "png_signature": data[:8].hex(),
        "png_bytes": len(data),
    }


def ogg_facts(path: Path) -> Dict[str, Any]:
    data = path.read_bytes()
    if len(data) < 28 or data[:4] != b"OggS":
        raise ValueError("not an OGG page")
    segment_count = data[26]
    if len(data) < 27 + segment_count:
        raise ValueError("truncated OGG segment table")
    packet_len = sum(data[27:27 + segment_count])
    packet_start = 27 + segment_count
    packet = data[packet_start:packet_start + packet_len]
    if packet.startswith(b"\x01vorbis"):
        codec = "vorbis"
    elif packet.startswith(b"OpusHead"):
        codec = "opus"
    elif packet.startswith(b"\x7fFLAC"):
        codec = "flac"
    else:
        codec = "unknown"
    return {
        "ogg_signature": data[:4].decode("ascii"),
        "ogg_version": data[4],
        "ogg_segments": int(segment_count),
        "ogg_first_packet_bytes": int(packet_len),
        "codec": codec,
        "audio_bytes": len(data),
    }


def cache_relative(row: Dict[str, Any], kind: str) -> str:
    path = str(row.get("path", ""))
    if kind == "image":
        if not path.startswith("elg_assets/images/"):
            raise ValueError("unexpected image catalog path: %s" % path)
    elif kind == "audio":
        if not path.startswith("audio_assets/"):
            raise ValueError("unexpected audio catalog path: %s" % path)
    else:
        raise ValueError("unexpected kind: %s" % kind)
    return path.replace("\\", "/")


def install_asset(source: Path, cache_root: Path, relative: str) -> Path:
    target = cache_root / Path(relative)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
    return target


def validate_image(source: Path, row: Dict[str, Any]) -> Dict[str, Any]:
    facts = png_facts(source)
    if int(row.get("w", -1)) != facts["png_width"] or int(row.get("h", -1)) != facts["png_height"]:
        raise ValueError("PNG dimensions differ from catalog: catalog=%sx%s png=%sx%s"
                         % (row.get("w"), row.get("h"), facts["png_width"], facts["png_height"]))
    digest = sha256_file(source)
    if digest != row.get("content_hash"):
        raise ValueError("PNG SHA-256 differs from catalog")
    facts["sha256"] = digest
    facts["content_hash_verified"] = True
    facts["catalog_w"] = int(row.get("w", 0))
    facts["catalog_h"] = int(row.get("h", 0))
    return facts


def validate_audio(source: Path, row: Dict[str, Any]) -> Dict[str, Any]:
    facts = ogg_facts(source)
    digest = sha256_file(source)
    if digest != row.get("content_hash"):
        raise ValueError("OGG SHA-256 differs from catalog")
    if source.stat().st_size != int(row.get("bytes", -1)):
        raise ValueError("OGG size differs from catalog")
    facts["sha256"] = digest
    facts["content_hash_verified"] = True
    facts["catalog_bytes"] = int(row.get("bytes", 0))
    return facts


def _family_note(key: str) -> str:
    stem = key.rsplit("/", 1)[-1].split(".", 1)[0]
    if stem in ("bg06", "bg06a", "bg06b", "bg07", "bg07a", "bg07b"):
        return ("PIC.LPK has no exact base ELG for this key; prior read-only static report "
                "records the corresponding _0.._7 frame family. Base-to-frame selection, "
                "duration and loop are not proven, so no frame is substituted.")
    return ""


def build_binding(
    plan: Dict[str, Any],
    asset_root: Path,
    cache_root: Path,
    catalog_dir: Path,
    export_report: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    elg_json = asset_root / "elg_assets" / "asset_catalog.json"
    audio_tjs = asset_root / "r_scene_audio_catalog.tjs"
    elg_rows = load_elg_rows(elg_json)
    audio_rows = load_audio_rows(audio_tjs)
    prior_errors: Dict[str, Dict[str, str]] = {}
    if export_report:
        for error in export_report.get("errors", []) or []:
            if isinstance(error, dict) and isinstance(error.get("key"), str):
                prior_errors[error["key"].lower()] = error
    references = plan.get("references")
    if not isinstance(references, list):
        raise ValueError("resource plan has no references array")

    resolved: List[Dict[str, Any]] = []
    unresolved: List[Dict[str, Any]] = []
    image_catalog_rows: List[Dict[str, Any]] = []
    audio_catalog_rows: List[Dict[str, Any]] = []
    cache_manifest: List[Dict[str, Any]] = []
    total_sites = 0
    for ref in references:
        if not isinstance(ref, dict):
            raise ValueError("invalid reference row")
        reference = str(ref.get("reference", ""))
        kind = str(ref.get("kind", ""))
        key = norm_ref(reference)
        sites = ref.get("sites", []) or []
        total_sites += len(sites)
        sites_summary = [{
            "source": str(site.get("source", "")),
            "ordinal": site.get("ordinal"),
            "start": site.get("start"),
        } for site in sites if isinstance(site, dict)]
        source_names = sorted({item["source"] for item in sites_summary if item["source"]})
        row: Optional[Dict[str, Any]] = elg_rows.get(key) if kind == "image" else audio_rows.get(key) if kind == "audio" else None
        if row is None:
            prior = prior_errors.get(key, {})
            reason = prior.get("code") or ("NOT_IN_EXISTING_ELG_ASSET_CATALOG" if kind == "image"
                                           else "NOT_IN_EXISTING_AUDIO_CATALOG")
            entry = {
                "reference": reference,
                "kind": kind,
                "status": "unresolved",
                "resolver_key": key,
                "sites_count": len(sites_summary),
                "source_count": len(source_names),
                "sources": source_names,
                "resolution": "",
                "reason": reason,
                "detail": prior.get("detail", ""),
                "family_note": _family_note(key) if kind == "image" else "",
                "sites": sites_summary,
            }
            unresolved.append(entry)
            continue
        source_rel = str(row.get("path", ""))
        source = asset_root / Path(source_rel)
        if not source.is_file():
            unresolved.append({
                "reference": reference,
                "kind": kind,
                "status": "unresolved",
                "resolver_key": key,
                "sites_count": len(sites_summary),
                "source_count": len(source_names),
                "sources": source_names,
                "resolution": "",
                "reason": "SOURCE_FILE_MISSING",
                "detail": source_rel,
                "family_note": _family_note(key) if kind == "image" else "",
                "sites": sites_summary,
            })
            continue
        try:
            facts = validate_image(source, row) if kind == "image" else validate_audio(source, row)
        except Exception as error:
            unresolved.append({
                "reference": reference,
                "kind": kind,
                "status": "unresolved",
                "resolver_key": key,
                "sites_count": len(sites_summary),
                "source_count": len(source_names),
                "sources": source_names,
                "resolution": "",
                "reason": "SOURCE_VALIDATION_FAILED",
                "detail": str(error),
                "family_note": _family_note(key) if kind == "image" else "",
                "sites": sites_summary,
            })
            continue
        rel = cache_relative(row, kind)
        try:
            target = install_asset(source, cache_root, rel)
        except Exception as error:
            unresolved.append({
                "reference": reference,
                "kind": kind,
                "status": "unresolved",
                "resolver_key": key,
                "sites_count": len(sites_summary),
                "source_count": len(source_names),
                "sources": source_names,
                "resolution": "",
                "reason": "CACHE_COPY_FAILED",
                "detail": str(error),
                "family_note": _family_note(key) if kind == "image" else "",
                "sites": sites_summary,
            })
            continue
        entry = {
            "reference": reference,
            "kind": kind,
            "status": "resolved",
            "resolver_key": key,
            "sites_count": len(sites_summary),
            "source_count": len(source_names),
            "sources": source_names,
            "resolution": rel,
            "absolute_path": str(target).replace("\\", "/"),
            "asset_id": row.get("asset_id", reference),
            "archive": row.get("archive", ""),
            "entry": row.get("entry", ""),
            "content_hash": row.get("content_hash", ""),
            "source_hash": row.get("source_hash", ""),
            "bytes": int(target.stat().st_size),
            "sites": sites_summary,
            "validation": facts,
        }
        resolved.append(entry)
        cache_manifest.append({
            "reference": reference,
            "kind": kind,
            "cache_path": rel,
            "absolute_path": str(target).replace("\\", "/"),
            "bytes": int(target.stat().st_size),
            "sha256": facts["sha256"],
            "source_catalog_path": source_rel,
        })
        if kind == "image":
            image_catalog_rows.append({
                "key": key,
                "original_name": row.get("original_name", reference),
                "archive": row.get("archive", ""),
                "entry": row.get("entry", ""),
                "png_rel": row.get("png_rel", ""),
                "path": rel,
                "path_candidates": [rel, str(target).replace("\\", "/")],
                "w": int(row.get("w", 0)),
                "h": int(row.get("h", 0)),
                "offset_x": int(row.get("offset_x", 0)),
                "offset_y": int(row.get("offset_y", 0)),
                "content_hash": row.get("content_hash", ""),
                "source_hash": row.get("source_hash", ""),
                "origin": row.get("origin", ""),
                "mode": row.get("mode", facts.get("png_mode", "")),
                "png_bytes": int(row.get("png_bytes", 0)),
                "source_bytes": int(row.get("source_bytes", 0)),
            })
        else:
            audio_catalog_rows.append({
                "key": key,
                "asset_id": row.get("asset_id", reference),
                "category": row.get("category", "se"),
                "archive": row.get("archive", ""),
                "entry": row.get("entry", ""),
                "path": rel,
                "deploy_path": rel,
                "absolute_path": str(target).replace("\\", "/"),
                "bytes": int(row.get("bytes", 0)),
                "source_bytes": int(row.get("source_bytes", 0)),
                "content_hash": row.get("content_hash", ""),
                "origin": row.get("origin", ""),
                "bare_key": row.get("bare_key", ""),
                "codec": facts.get("codec", "unknown"),
            })

    image_catalog_rows.sort(key=lambda item: item["key"])
    audio_catalog_rows.sort(key=lambda item: item["key"])
    by_kind = {}
    for item in resolved:
        by_kind[item["kind"]] = by_kind.get(item["kind"], 0) + 1
    unresolved_reasons: Dict[str, int] = {}
    for item in unresolved:
        reason = str(item.get("reason", "UNKNOWN"))
        unresolved_reasons[reason] = unresolved_reasons.get(reason, 0) + 1
    summary = {
        "schema": "r-batch-resource-binding/1",
        "plan_schema": plan.get("schema"),
        "plan_sha256": plan.get("batch_manifest_sha256", ""),
        "reference_sites": total_sites,
        "unique_references": len(resolved) + len(unresolved),
        "resolved_unique_references": len(resolved),
        "unresolved_unique_references": len(unresolved),
        "resolved_sites": sum(item["sites_count"] for item in resolved),
        "unresolved_sites": sum(item["sites_count"] for item in unresolved),
        "resolved_by_kind": dict(sorted(by_kind.items())),
        "unresolved_by_kind": {
            kind: sum(1 for item in unresolved if item["kind"] == kind)
            for kind in sorted({item["kind"] for item in unresolved})
        },
        "unresolved_by_reason": dict(sorted(unresolved_reasons.items())),
        "catalog_image_rows": len(image_catalog_rows),
        "catalog_audio_rows": len(audio_catalog_rows),
        "cache_files": len(cache_manifest),
        "cache_bytes": sum(item["bytes"] for item in cache_manifest),
        "binding_status": "resolved_text_paths_only",
        "semantic_pass": False,
        "scene_execution": "not_run",
        "scope_note": ("H19 text-item path scan denominator only; undecoded expressions and "
                       "dynamic resource construction are not covered."),
    }
    return {
        "summary": summary,
        "resolved": resolved,
        "unresolved": unresolved,
        "image_catalog_rows": image_catalog_rows,
        "audio_catalog_rows": audio_catalog_rows,
        "cache_manifest": cache_manifest,
        "asset_root": str(asset_root),
        "cache_root": str(cache_root),
        "catalog_dir": str(catalog_dir),
    }


def write_elg_catalog(path: Path, rows: Iterable[Dict[str, Any]], plan_sha: str, cache_root: Path) -> None:
    lines = [
        "// r_scene_elg_catalog.tjs",
        "// Generated from H19 text-path references and the existing decoded R asset catalog.",
        "// Only resolved CHR/PIC references are present; no placeholder rows.",
        "// path is relative to the resource-cache/game root; path_candidates keeps the absolute",
        "// verification-cache path as a fallback.",
        "// plan_sha256:" + plan_sha,
        "var RSceneELGAssetCatalog = [",
    ]
    for row in rows:
        lines.append(
            "    %%[key:%s, original_name:%s, archive:%s, entry:%s, png_rel:%s, path:%s, "
            "path_candidates:[%s, %s], w:%d, h:%d, offset_x:%d, offset_y:%d, "
            "content_hash:%s, source_hash:%s, origin:%s, mode:%s, png_bytes:%d, source_bytes:%d],"
            % (
                tjs_quote(row["key"]), tjs_quote(row["original_name"]), tjs_quote(row["archive"]),
                tjs_quote(row["entry"]), tjs_quote(row["png_rel"]), tjs_quote(row["path"]),
                tjs_quote(row["path"]), tjs_quote(row["path_candidates"][1]),
                row["w"], row["h"], row["offset_x"], row["offset_y"],
                tjs_quote(row["content_hash"]), tjs_quote(row["source_hash"]),
                tjs_quote(row["origin"]), tjs_quote(row["mode"]),
                row["png_bytes"], row["source_bytes"],
            )
        )
    lines.append("];")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def write_audio_catalog(path: Path, rows: Iterable[Dict[str, Any]], plan_sha: str) -> None:
    rows = list(rows)
    lines = [
        "// r_scene_audio_catalog.tjs",
        "// Generated from H19 text-path SE references and the existing R audio catalog.",
        "// Only resolved SE references are present; no placeholder rows.",
        "// path is relative to the resource-cache/game root; deploy_path is the same path.",
        "// plan_sha256:" + plan_sha,
        "var RSceneAudioAssetCatalog = %[",
        "    format:'r-scene-audio-catalog/1',",
        "    storage_prefix:'audio_assets',",
        "    scope:'H19 text-path SE references; decoded/reused bytes only',",
        "    selection_mode:'referenced-se',",
        "    count:%d," % len(rows),
        "    bgm_number_count:0,",
        "    assets:[",
    ]
    for row in rows:
        lines.append(
            "        %%[key:%s, asset_id:%s, category:%s, archive:%s, entry:%s, path:%s, "
            "deploy_path:%s, absolute_path:%s, bytes:%d, source_bytes:%d, content_hash:%s, "
            "origin:%s, bare_key:%s, codec:%s],"
            % (
                tjs_quote(row["key"]), tjs_quote(row["asset_id"]), tjs_quote(row["category"]),
                tjs_quote(row["archive"]), tjs_quote(row["entry"]), tjs_quote(row["path"]),
                tjs_quote(row["deploy_path"]), tjs_quote(row["absolute_path"]),
                row["bytes"], row["source_bytes"], tjs_quote(row["content_hash"]),
                tjs_quote(row["origin"]), tjs_quote(row["bare_key"]), tjs_quote(row["codec"]),
            )
        )
    lines.extend(["    ]", "];"])
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
