#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OT cached/source resource -> target hash catalog/dims/loader binding.

Thread 146.  This is the batch replacement for the per-image
``OTK10_ASSET_UNMAPPED`` row-by-row loop.

It reuses, read-only:

* the frozen OT bulk ``source_map.jsonl`` / ``native_sites.jsonl`` maps;
* the existing H139 single-scene ``resource_lookahead.scan_scene`` helper
  (including its func_lib helper-offset table and name-hash validation);
* the existing ``source_ir`` SOB decoder;
* the existing ``lpk_media`` archive index reader and ``elg2png`` ELG header
  reader;
* the existing OT asset catalog, demand catalog and candidate PNG cache.

It separates four layers explicitly:

1. source/archive presence (entry exists in PIC/CHR/SYS/...);
2. cache presence (a real PNG/OGG file exists in the candidate);
3. catalog/dims binding (a target hash row with dimensions);
4. runtime consumable (cache file + dimensions; only this is marked usable).

Source-only assets are never marked runtime-consumable.  A materialized cache
file will be picked up by the loader's exact-hash fallback without a new
catalog row.

Outputs go to the thread H by default.  ``--apply`` writes the four authorized
G TJS files and deploys the same four files to the D59 candidate when the
current D59 files are still the known pre-change copies.  It never decodes or
rewrites original assets, never copies a game, and never starts the engine.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

ROOT = Path(r"E:\ZCode Workspace\Galgame")
G = ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "编程组"
OT = G / "原作忠实层" / "OT"
TOOLS = G / "工具"
SEM = G / "原作语义"
RES_TOOLS = ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "资源组" / "工具"
LUCIFEN_TOOLS = ROOT / "工具" / "lucifen" / "Lucifen-Tools"
READINESS = (ROOT / "子代理工作区" / "ISSUE-20261011-02"
             / "dispatch-20261103-thread130-ot-handler491501-public"
             / "readiness-after" / "current-readiness.json")
SOURCE_DIR = ROOT / "临时" / "ISSUE-20261011-02" / "four-source-preservation-20261025-01" / "OT-roundtrip"
MAPS = Path(r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261031-node6-ot-bulk\maps\ot-bulk-20261101-01")
D59 = Path(r"D:\E盘暂存\codex借用\临时\bulk-source-library-production-20261101-59")
D59_GAME = D59 / "candidate" / "ot" / "game"
OT_ROOT = Path(r"D:\Gal\[Navel]我们没有翅膀")
H_DEFAULT = (ROOT / "子代理工作区" / "ISSUE-20261011-02"
             / "dispatch-20261103-thread146-ot-consumer-resource-binding")

ASSETS_TJS = OT / "ot_resource_assets.tjs"
DEMAND_TJS = OT / "ot_demand_asset_catalog.tjs"
RESOLVER_TJS = OT / "ot_demand_asset_resolver.tjs"
PRESENTATION_TJS = OT / "ot_resource_presentation.tjs"
SCENE_BRIDGE_TJS = OT / "ot_scene_bridge.tjs"

SCHEMA_DELTA = "apeiria.ot-resource-binding-delta/1"
SCHEMA_BINDING = "ot-asset-binding/1"
SCHEMA_MANIFEST = "apeiria.ot-resource-binding-manifest/1"
SCHEMA_RECEIPT = "apeiria.ot-resource-binding-receipt/1"
SCHEMA_FREEZE = "apeiria.ot-resource-binding-freeze/1"
SCHEMA_INDEXDELTA = "galgame-index-delta/1"

BINDING_BEGIN = "// --- thread146 batch binding begin ---"
BINDING_END = "// --- thread146 batch binding end ---"
CATALOG_BEGIN = "// --- thread149 materialized catalog begin ---"
CATALOG_END = "// --- thread149 materialized catalog end ---"

KNOWN_G_SHA = {
    "ot_resource_assets.tjs": "6fdf14e2c0aac30b2ff209b3c6853f3aa4a53e20dc736563500bce4dacd9512a",
    "ot_resource_presentation.tjs": "c9dbde6094cec60d31fc61324d65199c77696f363f1bfdcc6566f2953c115e25",
    "ot_demand_asset_catalog.tjs": "e0bb0f69a56803740db7572e2c68c5eb3237b56a7c4373ee9d5c357fad3d175d",
    "ot_demand_asset_resolver.tjs": "f36a5cf75558828a6cd1e8e2c2446e0d01a52ba04efa74e9de3918e47c1147c8",
}
KNOWN_BRIDGE_SHA = "2c45c6a239d75dc8c6f6d78b9626463e88dc72298d44fccbd2e57e843648bdac"

IMAGE_PREFIX_ARCHIVE = {"PIC": "PIC.LPK", "CHR": "CHR.LPK", "SYS": "SYS.LPK"}
AUDIO_KINDS = ("bgm", "se", "voice")
TJS_FILES = ("ot_resource_assets.tjs", "ot_demand_asset_catalog.tjs",
             "ot_demand_asset_resolver.tjs", "ot_resource_presentation.tjs")


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------

def sha_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as stream:
        return json.load(stream)


def write_json(path: Path, value: Any, compact: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if compact:
        text = json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n"
    else:
        text = json.dumps(value, ensure_ascii=False, indent=2) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def tjs_quote(value: str) -> str:
    out = ['"']
    for ch in value:
        code = ord(ch)
        if ch == '"':
            out.append('\\"')
        elif ch == "\\":
            out.append("\\\\")
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        elif 32 <= code <= 126:
            out.append(ch)
        elif code <= 0xFFFF:
            out.append("\\x%04x" % code)
        else:
            code -= 0x10000
            out.append("\\x%04x" % (0xD800 + (code >> 10)))
            out.append("\\x%04x" % (0xDC00 + (code & 0x3FF)))
    out.append('"')
    return "".join(out)


def name_hash(name: str) -> int:
    """Lucifen name hash: A-Z folded, only 0-9/a-z contribute."""
    value = 0
    for ch in name:
        code = ord(ch)
        if 65 <= code <= 90:
            code += 32
        if 48 <= code <= 57 or 97 <= code <= 122:
            value = ((value * 131) + code) & 0xFFFFFFFF
    return value


def png_dims(path: Path) -> Optional[Tuple[int, int]]:
    try:
        with path.open("rb") as stream:
            head = stream.read(24)
    except OSError:
        return None
    if len(head) < 24 or head[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return struct.unpack(">II", head[16:24])


def elg_dims(payload: bytes) -> Optional[Tuple[int, int]]:
    try:
        for path in (RES_TOOLS, LUCIFEN_TOOLS):
            text = str(path)
            if text not in sys.path:
                sys.path.insert(0, text)
        import elg2png  # type: ignore
        reader = elg2png.Reader(payload)
        reader.read_header()
        return (int(reader.w), int(reader.h))
    except Exception:  # noqa: BLE001 - header parse only; failure means unknown
        return None

# ---------------------------------------------------------------------------
# archive index (read-only, same contract as H139 resource_lookahead)
# ---------------------------------------------------------------------------

class ArchiveIndex:
    def __init__(self, path: Path, prefix: str):
        sys.path.insert(0, str(RES_TOOLS))
        import lpk_media as media  # type: ignore
        self.media = media
        self.path = path
        self.prefix = prefix
        self.lp = media.load(str(path), game="Ore-tachi ni Tsubasa wa Nai")
        self.names = media.names(self.lp)
        self.by_lower = {name.lower(): name for name in self.names}
        self._by_hash: Optional[Dict[int, List[Tuple[str, str]]]] = None
        self._info: Dict[str, Dict[str, Any]] = {}

    def by_hash(self, target: int) -> List[Tuple[str, str]]:
        if self._by_hash is None:
            mapping: Dict[int, List[Tuple[str, str]]] = defaultdict(list)
            for entry in self.names:
                for variant in {entry, self.prefix + "\\" + entry,
                                self.prefix + "/" + entry}:
                    mapping[name_hash(variant)].append((entry, variant))
            self._by_hash = mapping
        return self._by_hash.get(target, [])

    def info(self, entry: str) -> Dict[str, Any]:
        if entry not in self._info:
            try:
                self._info[entry] = self.media.info(self.lp, entry) or {}
            except Exception:  # noqa: BLE001
                self._info[entry] = {}
        return self._info[entry]

    def dims(self, entry: str) -> Optional[Tuple[int, int]]:
        try:
            return elg_dims(self.media.read(self.lp, entry))
        except Exception:  # noqa: BLE001
            return None


_ARCHIVES: Dict[str, ArchiveIndex] = {}


def archive_for(archive_name: str) -> ArchiveIndex:
    if archive_name not in _ARCHIVES:
        _ARCHIVES[archive_name] = ArchiveIndex(OT_ROOT / archive_name,
                                               archive_name.split(".")[0])
    return _ARCHIVES[archive_name]


# ---------------------------------------------------------------------------
# catalog parsing / generation
# ---------------------------------------------------------------------------

def strip_catalog_block(text: str) -> str:
    start = text.find(CATALOG_BEGIN)
    if start < 0:
        return text
    end = text.find(CATALOG_END, start)
    if end < 0:
        return text[:start].rstrip() + "\n"
    end += len(CATALOG_END)
    while end < len(text) and text[end] in "\r\n":
        end += 1
    return (text[:start].rstrip() + "\n" + text[end:]).rstrip() + "\n"


def catalog_block(rows: Sequence[Dict[str, Any]], existing: Dict[int, str],
                  existing_dims: Dict[int, Tuple[int, int]]) -> str:
    lines = [CATALOG_BEGIN,
             "// Generated by ot_cached_resource_binding.py (thread 149).",
             "// Adds exact-hash catalog rows for materialized assets; existing",
             "// rows are preserved and are not rewritten here."]
    added = 0
    for row in sorted(rows, key=lambda item: int(item["hash"])):
        if row.get("status") != "cache_bound":
            continue
        digest = int(row["hash"])
        path = row.get("catalog_path") or row.get("target_path") or ""
        width = int(row.get("width") or 0)
        height = int(row.get("height") or 0)
        if not path or width <= 0 or height <= 0:
            continue
        if digest in existing and existing_dims.get(digest) == (width, height):
            continue
        lines.append('OTK10AssetCatalog["%d"] = %s;' % (digest, tjs_quote(path)))
        lines.append('OTK10AssetDims["%d"] = [%d, %d];' % (digest, width, height))
        added += 1
    lines.append(CATALOG_END)
    lines.append("")
    return "\n".join(lines) if added else ""


def parse_assets(text: str) -> Tuple[Dict[int, str], Dict[int, Tuple[int, int]]]:
    catalog = {int(k): v for k, v in
               re.findall(r'OTK10AssetCatalog\["(\d+)"\]\s*=\s*"([^"]*)"', text)}
    dims = {int(k): (int(w), int(h)) for k, w, h in
            re.findall(r'OTK10AssetDims\["(\d+)"\]\s*=\s*\[(\d+),\s*(\d+)\]', text)}
    return catalog, dims


def strip_binding_block(text: str) -> str:
    start = text.find(BINDING_BEGIN)
    if start < 0:
        return text.rstrip() + "\n"
    end = text.find(BINDING_END, start)
    if end < 0:
        return text[:start].rstrip() + "\n"
    end += len(BINDING_END)
    while end < len(text) and text[end] in "\r\n":
        end += 1
    return (text[:start].rstrip() + "\n" + text[end:]).rstrip() + "\n"


def tjs_unquote(value: str) -> str:
    value = value.replace("\\\\", "\\")
    value = re.sub(r"\\x([0-9a-fA-F]{4})",
                   lambda match: chr(int(match.group(1), 16)), value)
    value = value.replace('\\"', '"')
    value = value.replace("\\n", "\n").replace("\\r", "\r").replace("\\t", "\t")
    return value


def parse_demand_entries(text: str) -> Dict[str, str]:
    """Return key -> full original assignment line (without trailing newline)."""
    entries: Dict[str, str] = {}
    for match in re.finditer(r'OTK10DemandAssetCatalog\["([^"]+)"\]\s*=\s*%\[(.*?)\];',
                             text, re.S):
        entries[tjs_unquote(match.group(1))] = match.group(0)
    return entries


def demand_body(line: str) -> str:
    match = re.search(r"%\[(.*)\];\s*$", line, re.S)
    return match.group(1) if match else ""


def demand_field(body: str, field: str) -> Optional[str]:
    match = re.search(r'\b%s:("(?:[^"\\]|\\.)*"|-?\d+|void)' % re.escape(field), body)
    return match.group(1) if match else None


def demand_has_field(body: str, field: str) -> bool:
    return re.search(r"\b%s:" % re.escape(field), body) is not None


def replace_demand_string(body: str, field: str, value: str) -> str:
    pattern = re.compile(r'(\b%s:)"(?:[^"\\]|\\.)*"' % re.escape(field))
    return pattern.sub(lambda m: m.group(1) + tjs_quote(value), body, count=1)


def replace_demand_number(body: str, field: str, value: int) -> str:
    pattern = re.compile(r"(\b%s:)-?\d+" % re.escape(field))
    return pattern.sub(lambda m: m.group(1) + str(value), body, count=1)


def add_demand_reason(body: str, reason: str) -> str:
    if demand_has_field(body, "reason"):
        return replace_demand_string(body, "reason", reason)
    return body.rstrip() + ",reason:" + tjs_quote(reason)


# ---------------------------------------------------------------------------
# scene scan
# ---------------------------------------------------------------------------

def scan_scenes(scene_rows: Sequence[Dict[str, Any]]) -> Tuple[Dict[str, Dict[str, Any]],
                                                               Dict[str, List[str]],
                                                               List[Dict[str, str]]]:
    """Scan all 388 scenes with the existing H139 helper scanner.

    Returns (request_rows, scene_images, errors).  request_rows is keyed by
    ``image:<NAME>`` and carries the modules that request it.
    """
    sys.path.insert(0, str(SEM))
    sys.path.insert(0, str(TOOLS / "ot_ota_readiness"))
    import source_ir  # type: ignore
    import resource_lookahead as lookahead  # type: ignore

    modules = [row["structural"]["evidence"]["source_ref"] for row in scene_rows]
    module_set = set(modules)
    call_targets: Dict[str, Dict[int, Any]] = {}
    with (MAPS / "source_map.jsonl").open("r", encoding="utf-8") as stream:
        for line in stream:
            if '"m":"s' not in line:
                continue
            item = json.loads(line)
            module = item.get("m")
            if module in module_set and item.get("ct"):
                call_targets.setdefault(module, {})[item["co"]] = item["ct"]

    requests: Dict[str, Dict[str, Any]] = {}
    scene_images: Dict[str, List[str]] = {}
    errors: List[Dict[str, str]] = []
    for module in modules:
        try:
            data = (SOURCE_DIR / module).read_bytes()
            container = source_ir.parse_container(data, module)
            items = source_ir.decode(container)
            lookahead.SCENE_MODULE = module
            scene_requests = lookahead.Requests()
            scene_rows_map = [{"co": co, "ct": ct}
                              for co, ct in call_targets.get(module, {}).items()]
            static_paths, _events = lookahead.scan_scene(
                items, data, container["header"], scene_requests, scene_rows_map)
            lookahead.add_static_paths(scene_requests, static_paths)
            names: List[str] = []
            for (kind, name), row in scene_requests.rows.items():
                if kind != "image":
                    continue
                key = "image:" + name.upper()
                entry = requests.setdefault(key, {
                    "kind": "image",
                    "request": name.upper(),
                    "hash": name_hash(name),
                    "modules": set(),
                    "origins": set(),
                })
                entry["modules"].add(module)
                for evidence in row.get("evidence") or []:
                    entry["origins"].add(evidence)
                names.append(name.upper())
            scene_images[module] = sorted(set(names))
        except Exception as exc:  # noqa: BLE001
            errors.append({"module": module, "error": str(exc)[:240]})
    return requests, scene_images, errors


# ---------------------------------------------------------------------------
# resolution
# ---------------------------------------------------------------------------

def resolve_image(name: str, catalog: Dict[int, str], dims: Dict[int, Tuple[int, int]],
                  game: Path) -> Dict[str, Any]:
    """Resolve one image request through archive -> cache -> catalog."""
    upper = name.upper()
    digest = name_hash(upper)
    prefix = upper.split("\\", 1)[0] if "\\" in upper else ""
    archive_name = IMAGE_PREFIX_ARCHIVE.get(prefix, "")
    entry = upper.split("\\", 1)[1].lower() if "\\" in upper else upper.lower()
    archive: Dict[str, Any] = {
        "archive": archive_name, "entry": entry, "status": "archive_missing",
        "entry_offset": None, "entry_stored_bytes": None, "entry_plain_bytes": None,
        "dims": None, "match_basis": "none",
    }
    if archive_name:
        index = archive_for(archive_name)
        found = index.by_lower.get(entry)
        basis = "exact_name"
        if found is None:
            hits = index.by_hash(digest)
            unique = sorted({hit[0] for hit in hits})
            if len(unique) == 1:
                found = unique[0]
                basis = "name_hash_variant"
            elif len(unique) > 1:
                archive["status"] = "ambiguous_archive_entry"
                archive["candidates"] = unique
                archive["match_basis"] = "name_hash_variant"
                found = None
        if found is not None:
            info = index.info(found)
            archive.update({
                "entry": found,
                "status": "archive_entry",
                "match_basis": basis,
                "entry_offset": info.get("off"),
                "entry_stored_bytes": info.get("sc"),
                "entry_plain_bytes": info.get("so"),
                "entry_flags": info.get("eflags"),
            })
            archive["dims"] = index.dims(found)

    cache_path = game / "assets" / ("asset_%d.png" % digest)
    cache_dims = png_dims(cache_path) if cache_path.is_file() else None
    catalog_path = catalog.get(digest)
    catalog_file = (game / catalog_path) if catalog_path else None
    catalog_file_exists = bool(catalog_file and catalog_file.is_file())
    catalog_dims = dims.get(digest)
    materialized_exact_hash = False
    if catalog_file_exists and catalog_dims is None:
        catalog_dims = png_dims(catalog_file)
    if catalog_file_exists and catalog_dims and cache_dims is None:
        cache_dims = catalog_dims

    # A materialized exact-hash PNG may exist before the catalog block is
    # regenerated.  Treat it as cache-bound only when its PNG dimensions equal
    # the archive-entry dimensions; this is the same identity, not an alias.
    if cache_dims is not None and not catalog_path:
        archive_dims = archive.get("dims")
        if archive_dims and tuple(cache_dims) != tuple(archive_dims):
            return {
                "kind": "image", "request": upper, "hash": digest,
                "status": "cache_dims_mismatch", "runtime_usable": 0,
                "reason": "cache_png_dims_differ_from_archive",
                "archive": archive.get("archive") or "",
                "entry": archive.get("entry") or "",
                "entry_offset": archive.get("entry_offset") or 0,
                "entry_stored_bytes": archive.get("entry_stored_bytes") or 0,
                "entry_plain_bytes": archive.get("entry_plain_bytes") or 0,
                "match_basis": archive.get("match_basis") or "none",
                "width": int(cache_dims[0]), "height": int(cache_dims[1]),
                "target_path": "assets/asset_%d.png" % digest,
                "catalog_path": "", "cache_path": "assets/asset_%d.png" % digest,
                "modules": [],
            }
        catalog_path = "assets/asset_%d.png" % digest
        catalog_file = cache_path
        catalog_file_exists = True
        catalog_dims = cache_dims
        materialized_exact_hash = True
    elif catalog_path and not catalog_file_exists and cache_dims is not None:
        archive_dims = archive.get("dims")
        if not archive_dims or tuple(cache_dims) == tuple(archive_dims):
            catalog_path = "assets/asset_%d.png" % digest
            catalog_file = cache_path
            catalog_file_exists = True
            catalog_dims = cache_dims
            materialized_exact_hash = True

    if cache_dims is not None:
        status = "cache_bound"
        runtime_usable = 1
        reason = ("cache_file_and_dims_present" if not materialized_exact_hash
                  else "materialized_exact_hash_and_dims")
        if not catalog_path:
            status = "cache_no_catalog"
            runtime_usable = 0
            reason = "cache_present_catalog_row_missing"
        elif not catalog_file_exists:
            status = "catalog_file_missing"
            runtime_usable = 0
            reason = "catalog_path_not_present"
        elif catalog_dims is None:
            status = "cache_no_dims"
            runtime_usable = 0
            reason = "cache_present_dims_missing"
        else:
            cache_dims = catalog_dims
    elif catalog_path and not catalog_file_exists:
        status = "catalog_file_missing"
        runtime_usable = 0
        reason = "catalog_path_not_present"
    elif archive["status"] == "archive_entry":
        status = "archive_only"
        runtime_usable = 0
        reason = "cache_missing"
    elif archive["status"] == "ambiguous_archive_entry":
        status = "ambiguous_archive_entry"
        runtime_usable = 0
        reason = "multiple_archive_entries"
    elif "%" in upper:
        status = "dynamic"
        runtime_usable = 0
        reason = "printf_style_runtime_name"
    else:
        status = "missing_archive"
        runtime_usable = 0
        reason = "archive_entry_missing"

    row = {
        "kind": "image",
        "request": upper,
        "hash": digest,
        "status": status,
        "runtime_usable": runtime_usable,
        "reason": reason,
        "archive": archive.get("archive") or "",
        "entry": archive.get("entry") or "",
        "entry_offset": archive.get("entry_offset") or 0,
        "entry_stored_bytes": archive.get("entry_stored_bytes") or 0,
        "entry_plain_bytes": archive.get("entry_plain_bytes") or 0,
        "match_basis": archive.get("match_basis") or "none",
        "width": 0,
        "height": 0,
        "target_path": "assets/asset_%d.png" % digest,
        "catalog_path": catalog_path or "",
        "cache_path": ("assets/asset_%d.png" % digest) if cache_dims is not None else "",
    }
    chosen_dims = cache_dims or archive.get("dims") or catalog_dims
    if chosen_dims:
        row["width"], row["height"] = int(chosen_dims[0]), int(chosen_dims[1])

    # A missing literal name with an existing zero-padded archive entry is a
    # format candidate, not an alias.  Keep runtime_usable=0 and record the
    # candidate so the next batch can prove the formatter instead of guessing.
    if status == "missing_archive" and archive_name:
        stem = entry.rsplit(".", 1)[0].upper()
        match = re.fullmatch(r"BG(\d+)([A-Z]*)", stem)
        if match:
            number, suffix = int(match.group(1)), match.group(2).lower()
            index = archive_for(archive_name)
            candidates = [("bg%02d%s.elg" % (number, suffix),
                           "archive_naming_zero_padded")]
            candidates += [("bg%02d%s_%d.elg" % (number, suffix, i),
                            "archive_naming_underscore_variant") for i in range(8)]
            for candidate, basis in candidates:
                found = index.by_lower.get(candidate)
                if found is None or found == entry:
                    continue
                row["status"] = "format_candidate"
                row["reason"] = "literal_name_absent_candidate_archive_entry_present"
                row["candidate_entry"] = found
                row["candidate_basis"] = basis
                row["candidate_evidence"] = (
                    "func_lib.sob string table uses zero-padded BG names "
                    "(BG09C..BG02) and _0.._7 variants; the scanner's BG%d "
                    "form is not proven at runtime, so this is a candidate, "
                    "not an alias")
                info = index.info(found)
                row["candidate_entry_offset"] = info.get("off") or 0
                row["candidate_entry_stored_bytes"] = info.get("sc") or 0
                row["candidate_entry_plain_bytes"] = info.get("so") or 0
                cand_dims = index.dims(found)
                if cand_dims:
                    row["candidate_width"], row["candidate_height"] = cand_dims
                break
    return row


# ---------------------------------------------------------------------------
# TJS generation
# ---------------------------------------------------------------------------

def binding_row_tjs(row: Dict[str, Any], scene_count: int) -> str:
    """Emit only the fields the runtime resolver/loader needs.

    The full archive offsets/sizes/scene lists stay in
    ``resource-binding-delta.json`` and ``materialization-plan.json``.
    """
    fields = [
        "status:" + tjs_quote(row["status"]),
        "archive:" + tjs_quote(row.get("archive", "")),
        "entry:" + tjs_quote(row.get("entry", "")),
        "width:" + str(int(row.get("width") or 0)),
        "height:" + str(int(row.get("height") or 0)),
        "target_path:" + tjs_quote(row.get("target_path", "")),
        "catalog_path:" + tjs_quote(row.get("catalog_path", "")),
        "runtime_usable:" + ("1" if row.get("runtime_usable") else "0"),
        "reason:" + tjs_quote(row.get("reason", "")),
    ]
    if row.get("candidate_entry"):
        fields.append("candidate_entry:" + tjs_quote(row["candidate_entry"]))
    return 'OTK10AssetBinding["image:%d"] = %%[%s];' % (row["hash"], ",".join(fields))


def binding_block(rows: Sequence[Dict[str, Any]], scene_counts: Dict[int, int],
                  meta: Dict[str, Any]) -> str:
    lines = [BINDING_BEGIN,
             "// Generated by ot_cached_resource_binding.py (thread 146).",
             "// Source/cache/catalog/dims/runtime_usable are separate layers.",
             "var OTK10AssetBinding = %[];",
             "var OTK10AssetBindingMeta = %[];"]
    for row in sorted(rows, key=lambda item: (item["kind"], item["hash"])):
        lines.append(binding_row_tjs(row, scene_counts.get(row["hash"], 0)))
    meta_fields = [
        "schema:" + tjs_quote(meta["schema"]),
        "generated:" + tjs_quote(meta["generated"]),
        "scenes:" + str(meta["scenes"]),
        "unique_images:" + str(meta["unique_images"]),
        "image_occurrences:" + str(meta["image_occurrences"]),
        "cache_bound:" + str(meta["cache_bound"]),
        "archive_only:" + str(meta["archive_only"]),
        "format_candidate:" + str(meta["format_candidate"]),
        "missing_archive:" + str(meta["missing_archive"]),
        "dynamic:" + str(meta["dynamic"]),
        "dims_bound:" + str(meta["dims_bound"]),
        "runtime_usable:" + str(meta["runtime_usable"]),
        "catalog_entries:" + str(meta["catalog_entries"]),
        "binding_rows:" + str(meta["binding_rows"]),
    ]
    lines.append("OTK10AssetBindingMeta = %%[%s];" % ",".join(meta_fields))
    lines.append("global.OTK10AssetBinding = OTK10AssetBinding;")
    lines.append("global.OTK10AssetBindingMeta = OTK10AssetBindingMeta;")
    lines.append(BINDING_END)
    lines.append("")
    return "\n".join(lines)


def regenerate_demand(text: str, game: Path, demand_cache_root: Path,
                      dynamic_names: Sequence[str]) -> Tuple[str, Dict[str, Any]]:
    entries = parse_demand_entries(text)
    counts: Counter = Counter()
    corrections: List[Dict[str, Any]] = []
    for key, line in list(entries.items()):
        body = demand_body(line)
        status = (demand_field(body, "status") or "").strip('"')
        usable = demand_field(body, "resolver_usable")
        path = (demand_field(body, "path") or "").strip('"')
        if status == "ready_prepared" and usable == "1" and path:
            target = game / path
            if not target.is_file():
                external = demand_cache_root / path
                body = replace_demand_string(body, "status", "cache_missing")
                body = replace_demand_string(body, "path", "")
                body = replace_demand_number(body, "resolver_usable", 0)
                body = replace_demand_string(body, "identity_status", "cache_missing")
                body = add_demand_reason(body, "catalog path not present in candidate")
                if external.is_file():
                    body = body.rstrip() + ",external_cache_path:" + tjs_quote(str(external))
                line = 'OTK10DemandAssetCatalog[%s] = %%[%s];' % (tjs_quote(key), body)
                entries[key] = line
                corrections.append({"key": key, "path": path,
                                    "external_cache_exists": external.is_file(),
                                    "external_cache_path": str(external) if external.is_file() else ""})
                status = "cache_missing"
        counts[status or "unknown"] += 1

    added_dynamic = []
    for name in dynamic_names:
        key = "image:" + name
        if key in entries:
            continue
        body = ",".join([
            "kind:" + tjs_quote("image"),
            "key:" + tjs_quote(name),
            "status:" + tjs_quote("dynamic_pattern"),
            "path:" + tjs_quote(""),
            "resolver_usable:0",
            "identity_status:" + tjs_quote("unresolved"),
            "reason:" + tjs_quote("printf-style runtime name; no static entry/hash identity"),
        ])
        entries[key] = 'OTK10DemandAssetCatalog[%s] = %%[%s];' % (tjs_quote(key), body)
        added_dynamic.append(key)
        counts["dynamic_pattern"] += 1

    lines = [
        "// Generated by prepare_ot_assets.py; data-only demand resolver catalog.",
        "// thread146: stale ready_prepared rows are downgraded to cache_missing",
        "// when the catalog path is absent from the candidate; dynamic patterns",
        "// remain unresolved and are never aliased to a concrete entry.",
        "var OTK10DemandAssetCatalog = %[];",
        "var OTK10DemandAssetMeta = %[];",
    ]
    for key in sorted(entries):
        lines.append(entries[key])
    meta = {
        "entries": len(entries),
        "ready_existing": counts.get("ready_existing", 0),
        "ready_prepared": counts.get("ready_prepared", 0),
        "cache_missing": counts.get("cache_missing", 0),
        "ambiguous": counts.get("ambiguous_identity", 0),
        "missing": counts.get("archive_missing", 0),
        "dynamic": counts.get("dynamic_pattern", 0) + counts.get("dynamic_pattern", 0),
        "fragment": counts.get("format_fragment", 0),
        "non_archive": counts.get("non_archive", 0),
    }
    # Preserve the historical field name "dynamic" for the old rows.
    meta["dynamic"] = sum(1 for line in entries.values()
                          if (demand_field(demand_body(line), "status") or "").strip('"')
                          == "dynamic_pattern")
    lines.append(
        "OTK10DemandAssetMeta = %%[selection_id:%s,run_id:%s,entries:%d,ready_existing:%d,ready_prepared:%d,cache_missing:%d,ambiguous:%d,missing:%d,dynamic:%d,fragment:%d,non_archive:%d];"
        % (tjs_quote("ot-demand-20261101-01"), tjs_quote("asset-run-20261101-01"),
           meta["entries"], meta["ready_existing"], meta["ready_prepared"],
           meta["cache_missing"], meta["ambiguous"], meta["missing"],
           meta["dynamic"], meta["fragment"], meta["non_archive"]))
    lines.append("global.OTK10DemandAssetCatalog = OTK10DemandAssetCatalog;")
    lines.append("global.OTK10DemandAssetMeta = OTK10DemandAssetMeta;")
    lines.append("")
    return "\n".join(lines), {"corrections": corrections,
                              "added_dynamic": added_dynamic,
                              "counts": dict(counts),
                              "meta": meta}


RESOLVER_TEXT = '''// ot_demand_asset_resolver.tjs
// Data-only lookup helper for the explicit OT demand asset catalog and the
// thread146 batch binding index.  It never loads or decodes a resource and
// never aliases an unresolved key.  The 39/40 runtime remains the owner of
// actual Bitmap/Layer/WaveSoundBuffer use.

function OTK10DemandMissing(value)
{
    var kind = typeof value;
    return (kind == "void" || kind == "undefined" || kind == "Undefined" || value === null);
}

function OTK10DemandAssetLookup(kind, key)
{
    var entry = void;
    try
    {
        entry = OTK10DemandAssetCatalog["" + kind + ":" + key];
    }
    catch (eCatalog)
    {
        entry = void;
    }
    if (OTK10DemandMissing(entry))
    {
        // Batch binding rows are the single source of truth for image hashes
        // that have a source archive entry but no cache/catalog row yet.
        var binding = void;
        try
        {
            binding = OTK10AssetBinding["" + kind + ":" + key];
        }
        catch (eBinding)
        {
            binding = void;
        }
        if (!OTK10DemandMissing(binding))
        {
            return %[kind: "" + kind, key: "" + key, status: binding.status,
                     path: (binding.runtime_usable == 1 ? binding.catalog_path : ""),
                     resolver_usable: binding.runtime_usable,
                     identity_status: (binding.runtime_usable == 1 ? "resolved" : binding.status),
                     archive: binding.archive, entry: binding.entry,
                     width: binding.width, height: binding.height,
                     reason: binding.reason];
        }
        return %[kind: "" + kind, key: "" + key, status: "unknown",
                 path: "", resolver_usable: 0, identity_status: "unknown"];
    }
    return entry;
}

function OTK10DemandAssetPath(kind, key)
{
    var entry = OTK10DemandAssetLookup(kind, key);
    if (entry.resolver_usable != 1) return "";
    return entry.path;
}

function OTK10DemandAssetStatus(kind, key)
{
    var entry = OTK10DemandAssetLookup(kind, key);
    return entry.status;
}

function OTK10DemandAssetRequire(kind, key)
{
    var entry = OTK10DemandAssetLookup(kind, key);
    if (entry.resolver_usable != 1 || entry.path == "")
    {
        throw new Exception("OTK10_DEMAND_ASSET_UNAVAILABLE:" + kind + ":" + key +
                            ":" + entry.status);
    }
    return entry.path;
}
'''


H228_TEXT = '''function OTK10H228Real(framePtr)
{
    var source = OTK10Read32(framePtr);
    var bytes = OTK10CopyCString(OTK10ScratchBase, source, OTK10ScratchSize);
    var hash = OTK10NameHash(OTK10ScratchBase, bytes);
    var path = OTK10AssetCatalog["" + hash];
    var dims = OTK10AssetDims["" + hash];
    var binding = void;
    try { binding = OTK10AssetBinding["image:" + hash]; } catch (eBinding) { binding = void; }
    if (OTK10Missing(path) || OTK10Missing(dims))
    {
        // Exact-hash cache fallback: a materialized asset may exist before the
        // generated catalog row is regenerated.  This is the same contract as
        // the existing BGM exact-hash fallback and never guesses an alias.
        if (OTK10Missing(path))
        {
            var localImage = "assets/asset_" + hash + ".png";
            try
            {
                if (Storages.isExistentStorage(localImage)) path = localImage;
            }
            catch (eLocalImage) { }
        }
        // The batch binding index carries the archive-entry dimensions even
        // when the cache file is absent, so the failure names the real layer.
        if (OTK10Missing(dims) && !OTK10Missing(binding) &&
            binding.width > 0 && binding.height > 0)
        {
            dims = [binding.width, binding.height];
        }
        if (OTK10Missing(path) || OTK10Missing(dims))
        {
            var demand = void;
            try { demand = OTK10DemandAssetLookup("image", hash); } catch (eDemand) { demand = void; }
            if (!OTK10Missing(demand) && demand.resolver_usable == 1 && demand.path != "")
            {
                path = demand.path;
                dims = [demand.width, demand.height];
                OTK10Log("DEMAND_ASSET_FALLBACK", "kind=image hash=" + hash);
            }
            else if (OTK10ProbeSoftAssets == 1)
            {
                OTK10Log("ASSET_UNMAPPED_SOFT", "hash=" + hash);
                path = "";
                dims = [1, 1];
            }
            else
            {
                var status = "unmapped";
                var archive = "";
                var entry = "";
                if (!OTK10Missing(binding))
                {
                    status = binding.status;
                    archive = binding.archive;
                    entry = binding.entry;
                }
                else if (!OTK10Missing(demand))
                {
                    status = demand.status;
                    archive = demand.archive;
                    entry = demand.entry;
                }
                throw new Exception("OTK10_ASSET_UNBOUND:" + hash + ":" + status +
                                    ":" + archive + ":" + entry);
            }
        }
    }
    if (path != "")
    {
        var present = 0;
        try { present = Storages.isExistentStorage(path) ? 1 : 0; } catch (eStorage) { present = 0; }
        if (present != 1)
            throw new Exception("OTK10_ASSET_CACHE_MISSING:" + hash + ":" + path);
    }
    var firstResource = (OTK10ResObjectCount == 0) ? 1 : 0;
    var loaded = void;
    if (firstResource == 1 && path != "")
        loaded = OTK10ResourceLoadBackground(path);
    else
        loaded = %[w: dims[0], h: dims[1]];
    var obj = OTK10ResObjBase + OTK10ResObjectCount * OTK10ResObjStride;
    if (OTK10ResObjectCount >= 128)
        throw new Exception("OTK10_RES_OBJECT_LIMIT");
    OTK10ResObjectCount = OTK10ResObjectCount + 1;
    OTK10Write32(obj, OTK10ResObjVtable);
    for (var off = 4; off < OTK10ResObjStride; off = off + 4)
        OTK10Write32(obj + off, 0);
    OTK10Write32(obj + 0x0C, hash);
    OTK10Write32(obj + 0x10, loaded.w);
    OTK10Write32(obj + 0x14, loaded.h);
    OTK10ResObjects["" + obj] = %[hash: hash, path: path,
                                  w: loaded.w, h: loaded.h, obj: obj];
    OTK10ResLastHash = hash;
    OTK10ResLastPath = path;
    OTK10ResLastW = loaded.w;
    OTK10ResLastH = loaded.h;
    if (OTK10ActiveScene == 2 && firstResource == 1)
        OTK10Scene2ImageLoaded = 1;
    OTK10Log(firstResource == 1 ? "H228_LOAD" : "H228_STAGED",
             "obj=" + obj + " hash=" + hash + " bytes=" + bytes +
             " w=" + loaded.w + " h=" + loaded.h +
             " path_len=" + path.length +
             " binding=" + (OTK10Missing(binding) ? "none" : binding.status));
    return obj;
}

'''


def patch_presentation(text: str) -> Tuple[str, Dict[str, Any]]:
    start = text.find("function OTK10H228Real(framePtr)")
    end = text.find("function OTK10H413Real(framePtr)")
    if start < 0 or end < 0 or end <= start:
        raise RuntimeError("OTK10H228Real/OTK10H413Real boundary not found")
    old = text[start:end]
    if old.strip() == H228_TEXT.strip():
        return text, {"changed": False, "old_sha256": hashlib.sha256(old.encode()).hexdigest()}
    new_text = text[:start] + H228_TEXT + text[end:]
    return new_text, {"changed": True,
                      "old_sha256": hashlib.sha256(old.encode()).hexdigest(),
                      "new_sha256": hashlib.sha256(H228_TEXT.encode()).hexdigest()}


# ---------------------------------------------------------------------------
# analysis
# ---------------------------------------------------------------------------

def analyze(scene_rows: Sequence[Dict[str, Any]], game: Path) -> Dict[str, Any]:
    assets_text = ASSETS_TJS.read_text(encoding="utf-8", errors="replace")
    catalog, dims = parse_assets(assets_text)
    demand_text = DEMAND_TJS.read_text(encoding="utf-8", errors="replace")
    demand_entries = parse_demand_entries(demand_text)

    requests, scene_images, scan_errors = scan_scenes(scene_rows)
    rows: List[Dict[str, Any]] = []
    for key in sorted(requests):
        row = resolve_image(requests[key]["request"], catalog, dims, game)
        row["modules"] = sorted(requests[key]["modules"])
        rows.append(row)

    # Static printf patterns are not concrete requests.  Keep them as named
    # dynamic unknowns so they are never silently treated as missing assets.
    seen = {row["request"] for row in rows}
    refs = read_json(MAPS / "resource_refs.json")
    for ref in refs.get("static_refs") or []:
        name = ref.get("path") or ""
        upper = name.upper()
        if "%" not in upper:
            continue
        if not upper.startswith(("PIC\\", "CHR\\", "SYS\\")):
            continue
        if upper in seen:
            continue
        rows.append({
            "kind": "image",
            "request": name,
            "hash": name_hash(name),
            "status": "dynamic",
            "runtime_usable": 0,
            "reason": "printf_style_runtime_name",
            "archive": "",
            "entry": "",
            "entry_offset": 0,
            "entry_stored_bytes": 0,
            "entry_plain_bytes": 0,
            "match_basis": "none",
            "width": 0,
            "height": 0,
            "target_path": "",
            "catalog_path": "",
            "cache_path": "",
            "modules": [],
        })
        seen.add(upper)

    scene_counts: Counter = Counter()
    for row in rows:
        for module in row["modules"]:
            scene_counts[row["hash"]] += 1

    status_counts = Counter(row["status"] for row in rows)
    runtime_usable = sum(1 for row in rows if row["runtime_usable"] == 1)
    dims_bound = sum(1 for row in rows if row["width"] > 0 and row["height"] > 0)
    archive_present = sum(1 for row in rows if row["status"] in
                          ("cache_bound", "archive_only", "catalog_file_missing",
                           "cache_no_catalog", "cache_no_dims"))
    unique = len(rows)
    occurrences = sum(len(row["modules"]) for row in rows)

    demand_ready_missing = []
    for key, line in demand_entries.items():
        body = demand_body(line)
        status = (demand_field(body, "status") or "").strip('"')
        usable = demand_field(body, "resolver_usable")
        path = (demand_field(body, "path") or "").strip('"')
        if status == "ready_prepared" and usable == "1" and path and not (game / path).is_file():
            demand_ready_missing.append({"key": key, "path": path})

    per_scene: List[Dict[str, Any]] = []
    for scene in scene_rows:
        scene_id = scene["scene_id"]
        module = scene["structural"]["evidence"]["source_ref"]
        names = scene_images.get(module, [])
        by_status = Counter()
        for name in names:
            row = next((r for r in rows if r["request"] == name), None)
            by_status[row["status"] if row else "unknown"] += 1
        unbound = [name for name in names
                   if not (next((r for r in rows if r["request"] == name), {}) or {}).get("runtime_usable")]
        per_scene.append({
            "scene_id": scene_id,
            "module": module,
            "image_refs": len(names),
            "image_status": dict(by_status),
            "runtime_usable": len(names) - len(unbound),
            "unbound_images": unbound,
            "status": ("no_image_refs" if not names else
                       "image_bound" if not unbound else
                       "image_partial" if len(unbound) < len(names) else
                       "image_unbound"),
        })

    return {
        "rows": rows,
        "scene_counts": scene_counts,
        "per_scene": per_scene,
        "scan_errors": scan_errors,
        "catalog": catalog,
        "dims": dims,
        "demand_entries": demand_entries,
        "demand_ready_missing": demand_ready_missing,
        "counts": {
            "scenes": len(scene_rows),
            "scenes_with_image_refs": sum(1 for s in per_scene if s["image_refs"]),
            "unique_images": unique,
            "image_occurrences": occurrences,
            "cache_bound": status_counts.get("cache_bound", 0),
            "cache_no_catalog": status_counts.get("cache_no_catalog", 0),
            "cache_no_dims": status_counts.get("cache_no_dims", 0),
            "cache_dims_mismatch": status_counts.get("cache_dims_mismatch", 0),
            "catalog_file_missing": status_counts.get("catalog_file_missing", 0),
            "archive_only": status_counts.get("archive_only", 0),
            "format_candidate": status_counts.get("format_candidate", 0),
            "missing_archive": status_counts.get("missing_archive", 0),
            "dynamic": status_counts.get("dynamic", 0),
            "ambiguous_archive_entry": status_counts.get("ambiguous_archive_entry", 0),
            "runtime_usable": runtime_usable,
            "dims_bound": dims_bound,
            "archive_present": archive_present,
            "catalog_entries": len(catalog),
            "catalog_dims": len(dims),
            "demand_entries": len(demand_entries),
            "demand_ready_missing": len(demand_ready_missing),
        },
    }


# ---------------------------------------------------------------------------
# apply / deploy
# ---------------------------------------------------------------------------

def apply_changes(analysis: Dict[str, Any], game: Path, demand_cache_root: Path,
                  apply: bool, out: Path) -> Dict[str, Any]:
    assets_text = ASSETS_TJS.read_text(encoding="utf-8", errors="replace")
    base_text = strip_catalog_block(strip_binding_block(assets_text))
    catalog, catalog_dims = parse_assets(base_text)
    try:
        generated = read_json(READINESS).get("generated_at") or ""
    except Exception:  # noqa: BLE001
        generated = ""
    new_catalog = catalog_block(analysis["rows"], catalog, catalog_dims)
    added_catalog, _added_dims = (parse_assets(new_catalog) if new_catalog
                                  else ({}, {}))
    meta = {
        "schema": SCHEMA_BINDING,
        "generated": generated or "2026-11-03T05:05:43+0800",
        "scenes": analysis["counts"]["scenes"],
        "unique_images": analysis["counts"]["unique_images"],
        "image_occurrences": analysis["counts"]["image_occurrences"],
        "cache_bound": analysis["counts"]["cache_bound"],
        "archive_only": analysis["counts"]["archive_only"],
        "format_candidate": analysis["counts"]["format_candidate"],
        "missing_archive": analysis["counts"]["missing_archive"],
        "dynamic": analysis["counts"]["dynamic"],
        "dims_bound": analysis["counts"]["dims_bound"],
        "runtime_usable": analysis["counts"]["runtime_usable"],
        "catalog_entries": len(catalog) + len(added_catalog),
        "catalog_dims": len(catalog) + len(added_catalog),
        "binding_rows": len(analysis["rows"]),
    }
    block = binding_block(analysis["rows"], analysis["scene_counts"], meta)
    new_assets = base_text.rstrip() + "\n\n"
    if new_catalog:
        new_assets += new_catalog.rstrip() + "\n\n"
    new_assets += block

    dynamic_names = sorted({row["request"] for row in analysis["rows"]
                            if row["status"] == "dynamic"})
    # Always regenerate from the current demand catalog.  Thread 149 restores
    # seven already-decoded demand rows into it before this refresh; using the
    # pre-change baseline would silently drop that restoration.  The generator
    # is key-based and idempotent, so repeated runs do not accumulate entries.
    demand_source = DEMAND_TJS
    new_demand, demand_info = regenerate_demand(
        demand_source.read_text(encoding="utf-8", errors="replace"),
        game, demand_cache_root, dynamic_names)
    new_resolver = RESOLVER_TEXT
    presentation_text = PRESENTATION_TJS.read_text(encoding="utf-8", errors="replace")
    new_presentation, presentation_info = patch_presentation(presentation_text)

    changes = {
        "ot_resource_assets.tjs": new_assets,
        "ot_demand_asset_catalog.tjs": new_demand,
        "ot_demand_asset_resolver.tjs": new_resolver,
        "ot_resource_presentation.tjs": new_presentation,
    }
    current_before: Dict[str, Any] = {}
    after: Dict[str, Any] = {}
    for name in TJS_FILES:
        path = OT / name
        current_before[name] = {"sha256": sha_file(path), "bytes": path.stat().st_size}
        after[name] = {"sha256": hashlib.sha256(changes[name].encode("utf-8")).hexdigest(),
                       "bytes": len(changes[name].encode("utf-8"))}

    before_dir = out / "before"
    baseline_path = before_dir / "baseline.json"
    if baseline_path.is_file():
        before = read_json(baseline_path).get("files", current_before)
    else:
        before = dict(current_before)

    if not apply:
        return {"applied": False, "before": before, "after": after,
                "demand": demand_info, "presentation": presentation_info,
                "catalog": {"before": len(catalog), "added": len(added_catalog),
                            "after": len(catalog) + len(added_catalog)}}

    before_dir.mkdir(parents=True, exist_ok=True)
    for name in TJS_FILES:
        target = before_dir / name
        if not target.is_file():
            target.write_bytes((OT / name).read_bytes())
    if not baseline_path.is_file():
        write_json(baseline_path, {
            "captured_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "files": {name: before[name] for name in TJS_FILES},
            "scene_bridge_sha256": sha_file(SCENE_BRIDGE_TJS),
        })

    for name in TJS_FILES:
        write_text(OT / name, changes[name])

    # D59 deployment: only overwrite when the current file is still the known
    # pre-change copy (or already our generated copy).  Never touch a dirty or
    # foreign candidate file.
    deployment = {}
    if D59_GAME.is_dir():
        for name in TJS_FILES:
            src = OT / name
            dst = D59_GAME / name
            if not dst.is_file():
                deployment[name] = {"status": "skipped_missing_target"}
                continue
            current = sha_file(dst)
            allowed = {before[name]["sha256"], current_before[name]["sha256"],
                       after[name]["sha256"]}
            if current in allowed:
                dst.write_bytes(src.read_bytes())
                deployment[name] = {"status": "deployed", "sha256": sha_file(dst),
                                    "previous_sha256": current}
            else:
                deployment[name] = {"status": "skipped_foreign_content",
                                    "sha256": current,
                                    "expected_one_of": sorted(allowed)}
    else:
        deployment["_"] = {"status": "skipped_no_candidate"}
    return {"applied": True, "before": before, "after": after,
            "demand": demand_info, "presentation": presentation_info,
            "deployment": deployment,
            "catalog": {"before": len(catalog), "added": len(added_catalog),
                        "after": len(catalog) + len(added_catalog)}}


# ---------------------------------------------------------------------------
# outputs / verification
# ---------------------------------------------------------------------------

def baseline_demand_counts(out: Path) -> Dict[str, Any]:
    """Count the pre-change demand catalog from <out>/before when available."""
    baseline_dir = out / "before"
    path = baseline_dir / "ot_demand_asset_catalog.tjs"
    if not path.is_file():
        return {"entries": None, "ready_file_missing": None}
    entries = parse_demand_entries(path.read_text(encoding="utf-8", errors="replace"))
    missing = []
    for key, line in entries.items():
        body = demand_body(line)
        status = (demand_field(body, "status") or "").strip('"')
        usable = demand_field(body, "resolver_usable")
        rel = (demand_field(body, "path") or "").strip('"')
        if status == "ready_prepared" and usable == "1" and rel and not (D59_GAME / rel).is_file():
            missing.append(key)
    return {"entries": len(entries), "ready_file_missing": len(missing)}


def build_delta(analysis: Dict[str, Any], apply_info: Dict[str, Any],
                out: Path, materialization: Optional[Dict[str, Any]] = None,
                baseline_counts: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    rows = analysis["rows"]
    counts = dict(analysis["counts"])
    catalog_info = apply_info.get("catalog") or {}
    after_catalog = int(catalog_info.get("after") or counts["catalog_entries"])
    counts["catalog_entries"] = after_catalog
    counts["catalog_dims"] = after_catalog
    demand_meta = (apply_info.get("demand") or {}).get("meta") or {}
    if demand_meta.get("entries") is not None:
        counts["demand_entries"] = int(demand_meta["entries"])
        counts["demand_ready_missing"] = 0
    baseline = dict(baseline_counts or {})
    baseline_demand = baseline_demand_counts(out)
    scenes = Counter(scene["status"] for scene in analysis["per_scene"])
    gaps = {
        "archive_only": [{"request": row["request"], "hash": row["hash"],
                          "archive": row["archive"], "entry": row["entry"],
                          "width": row["width"], "height": row["height"],
                          "target_path": row["target_path"],
                          "entry_plain_bytes": row["entry_plain_bytes"]}
                         for row in rows if row["status"] == "archive_only"],
        "format_candidate": [{"request": row["request"], "hash": row["hash"],
                              "archive": row["archive"], "entry": row["entry"],
                              "candidate_entry": row.get("candidate_entry"),
                              "candidate_basis": row.get("candidate_basis"),
                              "candidate_evidence": row.get("candidate_evidence"),
                              "width": row["width"], "height": row["height"]}
                             for row in rows if row["status"] == "format_candidate"],
        "missing_archive": [{"request": row["request"], "hash": row["hash"]}
                            for row in rows if row["status"] == "missing_archive"],
        "dynamic": [{"request": row["request"], "hash": row["hash"]}
                    for row in rows if row["status"] == "dynamic"],
        "cache_dims_mismatch": [{"request": row["request"], "hash": row["hash"],
                                 "width": row["width"], "height": row["height"],
                                 "target_path": row["target_path"]}
                                for row in rows if row["status"] == "cache_dims_mismatch"],
        "demand_catalog_ready_file_missing": analysis["demand_ready_missing"],
    }
    material_counts = (materialization or {}).get("counts") or {}
    material_bytes = (materialization or {}).get("bytes") or {}
    material_targets = (materialization or {}).get("targets") or {}
    material_demand = (materialization or {}).get("demand_restore") or {}
    before = {
        "catalog_entries": int(baseline.get("catalog_entries", counts["catalog_entries"])),
        "catalog_dims": int(baseline.get("catalog_dims", counts["catalog_dims"])),
        "demand_entries": (baseline_demand["entries"]
                           if baseline_demand["entries"] is not None
                           else int(baseline.get("demand_entries", counts["demand_entries"]))),
        "demand_ready_file_missing": int(baseline.get("demand_ready_missing",
                                                      baseline.get("demand_ready_file_missing", 0))),
        "image_cache_bound": int(baseline.get("cache_bound", counts["cache_bound"])),
        "image_archive_only": int(baseline.get("archive_only", counts["archive_only"])),
        "image_format_candidate": int(baseline.get("format_candidate", counts["format_candidate"])),
        "image_missing_archive": int(baseline.get("missing_archive", counts["missing_archive"])),
        "image_dynamic": int(baseline.get("dynamic", counts["dynamic"])),
        "image_runtime_usable": int(baseline.get("runtime_usable", counts["runtime_usable"])),
    }
    after = {
        "binding_rows": len(rows),
        "cache_bound": counts["cache_bound"],
        "catalog_entries": after_catalog,
        "catalog_dims": after_catalog,
        "catalog_dims_bound": counts["dims_bound"],
        "runtime_usable": counts["runtime_usable"],
        "archive_only": counts["archive_only"],
        "format_candidate": counts["format_candidate"],
        "missing_archive": counts["missing_archive"],
        "dynamic": counts["dynamic"],
        "cache_dims_mismatch": counts.get("cache_dims_mismatch", 0),
        "demand_entries": counts["demand_entries"],
        "demand_ready_file_missing": 0,
        "demand_corrections": apply_info.get("demand", {}).get("corrections", []),
        "materialized_new": int(material_counts.get("materialized_new", 0)),
        "reused_existing": int(material_counts.get("reused_existing", 0)),
        "reused_demand_cache": int(material_counts.get("reused_demand_cache", 0)),
        "materialization_failed": int(material_counts.get("failed", 0)),
        "materialization_targets_ok": int(material_targets.get("ok", 0)),
        "materialization_targets_missing": int(material_targets.get("missing", 0)),
        "materialization_targets_bad_dims": int(material_targets.get("bad_dims", 0)),
        "materialization_new_bytes": int(material_bytes.get("new", 0)),
        "demand_restored": int(material_demand.get("updated", 0)),
    }
    return {
        "schema": SCHEMA_DELTA,
        "thread": "Apeiria thread 149",
        "issue": "ISSUE-20261011-02",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "scope": "OT 388 scenes: source/archive -> materialized exact-hash PNG -> catalog/dims/consumer binding",
        "denominators": {
            "scenes": counts["scenes"],
            "scenes_with_image_refs": counts["scenes_with_image_refs"],
            "unique_image_requests": counts["unique_images"],
            "image_request_occurrences": counts["image_occurrences"],
            "static_refs_image": 726,
            "helper_scan": "H139 resource_lookahead.scan_scene over all 388 scene modules",
        },
        "layers": {
            "source_archive_present": counts["archive_present"],
            "cache_present": counts["cache_bound"],
            "catalog_entries_before": int(baseline.get("catalog_entries", 290)),
            "catalog_entries_after": after_catalog,
            "scene_image_requests_with_dims_before": int(baseline.get("cache_bound", 129)),
            "scene_image_requests_with_dims_after": counts["dims_bound"],
            "runtime_consumable_before": int(baseline.get("runtime_usable", 129)),
            "runtime_consumable_after": counts["runtime_usable"],
            "runtime_not_verified": True,
            "materialized_new": int(material_counts.get("materialized_new", 0)),
            "reused_existing": int(material_counts.get("reused_existing", 0)),
            "reused_demand_cache": int(material_counts.get("reused_demand_cache", 0)),
            "materialization_failed": int(material_counts.get("failed", 0)),
        },
        "before": before,
        "after": after,
        "scenes": {
            "image_bound": scenes.get("image_bound", 0),
            "image_partial": scenes.get("image_partial", 0),
            "image_unbound": scenes.get("image_unbound", 0),
            "no_image_refs": scenes.get("no_image_refs", 0),
        },
        "counts_scope": "current_after_apply",
        "scanner_delta": {
            "h139_single_scene_literal_missing": 39,
            "thread146_format_candidates": counts["format_candidate"],
            "remaining_missing": counts["missing_archive"],
            "basis": "func_lib.sob string table uses zero-padded BG names "
                     "(BG09C..BG02) and _0.._7 variants; candidates are named "
                     "but not bound or aliased",
        },
        "counts": counts,
        "per_scene": analysis["per_scene"],
        "images": rows,
        "gaps": gaps,
        "materialization": {
            "plan": (materialization or {}).get("plan"),
            "counts": material_counts,
            "bytes": material_bytes,
            "disk": (materialization or {}).get("disk"),
            "targets": material_targets,
            "demand_restore": {
                "updated": material_demand.get("updated", 0),
                "counts": material_demand.get("counts", {}),
                "records": material_demand.get("records", []),
                "catalog_sha256": material_demand.get("catalog_sha256"),
            },
            "not_claimed": (materialization or {}).get("not_claimed", []),
        },
        "scan_errors": analysis["scan_errors"],
        "apply": {key: apply_info.get(key) for key in
                  ("applied", "before", "after", "deployment", "catalog")},
    }


def build_capability_delta(delta: Dict[str, Any]) -> Dict[str, Any]:
    counts = delta["counts"]
    unique = counts["unique_images"]
    return {
        "schema": "apeiria.ot-consumer-binding-capability-delta/1",
        "thread": "Apeiria thread 149",
        "issue": "ISSUE-20261011-02",
        "generated_at": delta["generated_at"],
        "denominator": {
            "scenes": counts["scenes"],
            "scenes_with_image_refs": counts["scenes_with_image_refs"],
            "unique_image_requests": unique,
            "image_request_occurrences": counts["image_occurrences"],
        },
        "layers": {
            "source_archive": {
                "ready": counts["archive_present"], "total": unique,
                "status": "ready_for_archive_present_requests",
                "note": "archive entry + dims proven; not a runtime load claim",
            },
            "cache": {
                "ready": counts["cache_bound"], "total": unique,
                "status": "materialized" if counts["archive_only"] == 0 else "partial",
                "note": "real PNG + dims in the candidate",
            },
            "catalog_dims": {
                "ready": counts["dims_bound"], "total": unique,
                "status": "ready_for_dims_known_requests",
                "note": "target hash + archive/entry + dims + target path",
            },
            "consumer_binding": {
                "ready": counts["runtime_usable"], "total": unique,
                "status": "cache_and_catalog_bound" if counts["archive_only"] == 0 else "partial",
                "note": "cache file + catalog path + dims; only this is runtime-consumable",
            },
        },
        "scenes": delta["scenes"],
        "gaps": {
            "archive_only": len(delta["gaps"]["archive_only"]),
            "format_candidate": len(delta["gaps"]["format_candidate"]),
            "missing_archive": len(delta["gaps"]["missing_archive"]),
            "dynamic": len(delta["gaps"]["dynamic"]),
            "cache_dims_mismatch": len(delta["gaps"]["cache_dims_mismatch"]),
            "demand_catalog_ready_file_missing": len(
                delta["gaps"]["demand_catalog_ready_file_missing"]),
        },
        "materialization": delta.get("materialization", {}).get("counts", {}),
        "not_claimed": [
            "OT 388 scenes runtime pass",
            "choice/AV pass",
            "format_candidate / missing_archive / dynamic alias resolution",
            "audio playback",
        ],
    }


def build_current_readiness(analysis: Dict[str, Any],
                            delta: Dict[str, Any]) -> Dict[str, Any]:
    counts = delta["counts"]
    return {
        "schema": "apeiria.ot-image-current-readiness/1",
        "thread": "Apeiria thread 149",
        "issue": "ISSUE-20261011-02",
        "generated_at": delta["generated_at"],
        "denominators": delta["denominators"],
        "layers": delta["layers"],
        "scenes": analysis["per_scene"],
        "totals": {
            "scenes": counts["scenes"],
            "scenes_with_image_refs": counts["scenes_with_image_refs"],
            "unique_image_requests": counts["unique_images"],
            "image_request_occurrences": counts["image_occurrences"],
            "cache_bound": counts["cache_bound"],
            "catalog_entries": counts["catalog_entries"],
            "dims_bound": counts["dims_bound"],
            "runtime_usable": counts["runtime_usable"],
            "archive_only": counts["archive_only"],
            "format_candidate": counts["format_candidate"],
            "missing_archive": counts["missing_archive"],
            "dynamic": counts["dynamic"],
            "cache_dims_mismatch": counts.get("cache_dims_mismatch", 0),
            "scenes_image_bound": delta["scenes"]["image_bound"],
            "scenes_image_partial": delta["scenes"]["image_partial"],
            "scenes_image_unbound": delta["scenes"]["image_unbound"],
            "scenes_no_image_refs": delta["scenes"]["no_image_refs"],
        },
        "materialization": delta.get("materialization", {}).get("counts", {}),
        "not_claimed": [
            "scene runtime pass",
            "AV pass",
            "format/dynamic/missing resolution",
        ],
    }


def write_outputs(analysis: Dict[str, Any], apply_info: Dict[str, Any],
                  out: Path, materialization: Optional[Dict[str, Any]] = None,
                  baseline_counts: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    out.mkdir(parents=True, exist_ok=True)
    delta = build_delta(analysis, apply_info, out, materialization, baseline_counts)
    write_json(out / "resource-binding-delta.json", delta)
    plan = {
        "schema": "apeiria.ot-resource-materialization-plan/1",
        "thread": "Apeiria thread 149",
        "generated_at": delta["generated_at"],
        "scope": "remaining archive-present, cache-absent image requests; no decode performed",
        "target_root": str(D59_GAME),
        "rows": [
            {"request": row["request"], "hash": row["hash"],
             "archive": row["archive"], "entry": row["entry"],
             "entry_offset": row["entry_offset"],
             "entry_stored_bytes": row["entry_stored_bytes"],
             "entry_plain_bytes": row["entry_plain_bytes"],
             "width": row["width"], "height": row["height"],
             "target_path": row["target_path"]}
            for row in analysis["rows"] if row["status"] == "archive_only"
        ],
    }
    plan_name = ("remaining-materialization-plan.json"
                 if (out / "materialization-plan.json").is_file()
                 else "materialization-plan.json")
    write_json(out / plan_name, plan)
    write_json(out / "binding-counts.json", delta["counts"])
    write_json(out / "capability-delta.json", build_capability_delta(delta))
    write_json(out / "current-readiness.json", build_current_readiness(analysis, delta))
    return delta


def verify(analysis: Dict[str, Any], apply_info: Dict[str, Any],
           out: Path, materialization: Optional[Dict[str, Any]] = None,
           baseline_counts: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    checks: List[Dict[str, Any]] = []

    def check(name: str, passed: bool, detail: Any = None) -> None:
        checks.append({"name": name, "passed": bool(passed), "detail": detail})

    rows = analysis["rows"]
    by_hash = {row["hash"]: row for row in rows}
    bg67 = by_hash.get(1011695244)
    check("bg67_present", bg67 is not None,
          {"request": bg67["request"] if bg67 else None})
    check("bg67_archive_identity",
          bool(bg67 and bg67["archive"] == "PIC.LPK" and bg67["entry"] == "bg67.elg"),
          {"archive": bg67["archive"] if bg67 else None,
           "entry": bg67["entry"] if bg67 else None})
    check("bg67_dims_800x600",
          bool(bg67 and bg67["width"] == 800 and bg67["height"] == 600),
          {"width": bg67["width"] if bg67 else None,
           "height": bg67["height"] if bg67 else None})
    check("bg67_cache_bound",
          bool(bg67 and bg67["status"] == "cache_bound" and bg67["runtime_usable"] == 1
               and bg67["catalog_path"]
               and (D59_GAME / bg67["catalog_path"]).is_file()),
          {"status": bg67["status"] if bg67 else None,
           "catalog_path": bg67["catalog_path"] if bg67 else None,
           "runtime_usable": bg67["runtime_usable"] if bg67 else None})

    bg72 = by_hash.get(1294954710)
    check("bg72_cache_bound",
          bool(bg72 and bg72["status"] == "cache_bound" and bg72["runtime_usable"] == 1
               and (D59_GAME / bg72["catalog_path"]).is_file()),
          {"status": bg72["status"] if bg72 else None,
           "catalog_path": bg72["catalog_path"] if bg72 else None})

    usable_bad = [row for row in rows
                  if row["runtime_usable"] == 1
                  and not (row["catalog_path"] and (D59_GAME / row["catalog_path"]).is_file())]
    check("usable_rows_have_real_files", not usable_bad,
          {"bad": len(usable_bad), "sample": usable_bad[:3]})

    material = materialization or {}
    material_counts = material.get("counts") or {}
    material_targets = material.get("targets") or {}
    if material_counts:
        accounted = (int(material_counts.get("materialized_new", 0))
                     + int(material_counts.get("reused_existing", 0))
                     + int(material_counts.get("reused_demand_cache", 0))
                     + int(material_counts.get("reused_temp", 0))
                     + int(material_counts.get("failed", 0)))
        check("materialization_1311_accounted", accounted == 1311,
              {"accounted": accounted, "counts": material_counts})
        check("materialization_targets_all_present",
              int(material_targets.get("ok", 0)) == 1311
              and int(material_targets.get("missing", 0)) == 0
              and int(material_targets.get("bad_dims", 0)) == 0,
              material_targets)
        check("materialization_no_failures",
              int(material_counts.get("failed", 0)) == 0,
              {"failed": material_counts.get("failed", 0),
               "failures": (material.get("failures") or [])[:5]})
        check("materialization_plan_sha",
              (material.get("plan") or {}).get("sha256")
              == "85633675bc3f80eeb16b55daf8015e4dbfa5bffe1cee55b31091c614d31c0a7b",
              {"sha256": (material.get("plan") or {}).get("sha256")})
        check("archive_only_matches_failures",
              analysis["counts"]["archive_only"] == int(material_counts.get("failed", 0)),
              {"archive_only": analysis["counts"]["archive_only"],
               "failed": material_counts.get("failed", 0)})
        demand_records = (material.get("demand_restore") or {}).get("records") or []
        restored = [record for record in demand_records
                    if record.get("status") in ("copied", "reused")]
        check("demand_cache_restored_7", len(restored) == 7,
              {"restored": len(restored),
               "counts": (material.get("demand_restore") or {}).get("counts")})
        check("demand_restored_targets_exist",
              all((D59_GAME / str(record.get("target_path"))).is_file()
                  for record in restored),
              {"missing": [record.get("target_path") for record in restored
                           if not (D59_GAME / str(record.get("target_path"))).is_file()]})

    check("all_388_scenes_present", len(analysis["per_scene"]) == 388,
          {"scenes": len(analysis["per_scene"])})
    check("all_unique_images_accounted",
          len(rows) == analysis["counts"]["unique_images"],
          {"rows": len(rows), "unique": analysis["counts"]["unique_images"]})
    check("no_scan_errors", not analysis["scan_errors"],
          {"errors": analysis["scan_errors"][:3]})
    check("gap_counts_preserved_28_11_8",
          analysis["counts"]["format_candidate"] == 28
          and analysis["counts"]["missing_archive"] == 11
          and analysis["counts"]["dynamic"] == 8,
          {"format_candidate": analysis["counts"]["format_candidate"],
           "missing_archive": analysis["counts"]["missing_archive"],
           "dynamic": analysis["counts"]["dynamic"]})
    gap_alias = [row for row in rows
                 if row["status"] in ("format_candidate", "missing_archive", "dynamic")
                 and row["runtime_usable"] == 1]
    check("gaps_not_aliased", not gap_alias,
          {"bad": len(gap_alias), "sample": gap_alias[:3]})

    # Existing catalog rows must survive the append.
    assets_text = ASSETS_TJS.read_text(encoding="utf-8", errors="replace")
    catalog, dims = parse_assets(assets_text)
    check("existing_catalog_preserved", len(catalog) >= 290 and len(dims) >= 290,
          {"catalog": len(catalog), "dims": len(dims)})
    check("binding_block_present", BINDING_BEGIN in assets_text,
          {"begin": BINDING_BEGIN})
    check("binding_meta_present", "OTK10AssetBindingMeta" in assets_text, None)
    catalog_missing = []
    for row in rows:
        if row["runtime_usable"] != 1:
            continue
        digest = int(row["hash"])
        if catalog.get(digest) != row.get("catalog_path"):
            catalog_missing.append({"hash": digest, "catalog": catalog.get(digest),
                                    "row": row.get("catalog_path")})
        elif dims.get(digest) != (int(row["width"]), int(row["height"])):
            catalog_missing.append({"hash": digest, "dims": dims.get(digest),
                                    "row": [row["width"], row["height"]]})
    check("catalog_covers_all_usable_rows", not catalog_missing,
          {"missing": len(catalog_missing), "sample": catalog_missing[:5]})
    if int((apply_info.get("catalog") or {}).get("added", 0)) > 0:
        check("materialized_catalog_block_present", CATALOG_BEGIN in assets_text,
              {"begin": CATALOG_BEGIN})

    # Choice block and scene bridge must be untouched.
    before_dir = out / "before"
    choice_sha_before = None
    choice_sha_after = None
    if (before_dir / "ot_resource_presentation.tjs").is_file():
        before_text = (before_dir / "ot_resource_presentation.tjs").read_text(
            encoding="utf-8", errors="replace")
        after_text = PRESENTATION_TJS.read_text(encoding="utf-8", errors="replace")
        marker = "// Generated by gen_choice_491_501.py"
        choice_sha_before = hashlib.sha256(
            before_text[before_text.find(marker):].encode()).hexdigest()
        choice_sha_after = hashlib.sha256(
            after_text[after_text.find(marker):].encode()).hexdigest()
    check("choice_block_unchanged", choice_sha_before == choice_sha_after,
          {"before": choice_sha_before, "after": choice_sha_after})
    check("scene_bridge_unchanged", sha_file(SCENE_BRIDGE_TJS) == KNOWN_BRIDGE_SHA,
          {"sha256": sha_file(SCENE_BRIDGE_TJS)})

    # Demand catalog: no stale ready_prepared row remains.
    demand_text = DEMAND_TJS.read_text(encoding="utf-8", errors="replace")
    stale = []
    for key, line in parse_demand_entries(demand_text).items():
        body = demand_body(line)
        status = (demand_field(body, "status") or "").strip('"')
        usable = demand_field(body, "resolver_usable")
        path = (demand_field(body, "path") or "").strip('"')
        if status == "ready_prepared" and usable == "1" and path and not (D59_GAME / path).is_file():
            stale.append(key)
    check("demand_stale_ready_corrected", not stale, {"stale": stale})
    external_left = []
    for key, line in parse_demand_entries(demand_text).items():
        body = demand_body(line)
        if demand_field(body, "external_cache_path") and \
                (demand_field(body, "status") or "").strip('"') == "cache_missing":
            external_left.append(key)
    check("demand_external_cache_rows_restored", not external_left,
          {"left": external_left})

    passed = all(item["passed"] for item in checks)
    return {"schema": "apeiria.ot-resource-binding-check/1",
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "passed": passed, "checks": checks}


def build_receipt(delta: Dict[str, Any], apply_info: Dict[str, Any],
                  verification: Dict[str, Any], out: Path) -> Dict[str, Any]:
    artifacts = []
    for name in ("materialization-plan.json", "materialization-summary.json",
                 "materialization-results.jsonl", "demand-restore.json",
                 "resource-binding-delta.json", "capability-delta.json",
                 "current-readiness.json", "binding-counts.json",
                 "source-sha.json", "self-check.json", "engine-load.json",
                 "evidence/materialized-asset-audit.json",
                 "freeze.json", "manifest.json"):
        path = out / name
        if path.is_file():
            artifacts.append({"path": str(path), "bytes": path.stat().st_size,
                              "sha256": sha_file(path)})
    material = delta.get("materialization") or {}
    material_counts = material.get("counts") or {}
    engine = read_json(out / "engine-load.json") if (out / "engine-load.json").is_file() else None
    passed = bool(verification["passed"]
                  and int(material_counts.get("failed", 0)) == 0
                  and int((material.get("targets") or {}).get("ok", 0)) == 1311)
    return {
        "schema": SCHEMA_RECEIPT,
        "thread": "Apeiria thread 149",
        "issue": "ISSUE-20261011-02",
        "status": ("delivered_1311_materialized_consumer_refreshed"
                   if passed else "delivered_with_gaps"),
        "scope": "OT 388 scenes source/archive -> 1311 exact-hash PNGs -> catalog/dims/consumer binding",
        "counts": delta["counts"],
        "layers": delta["layers"],
        "scenes": delta["scenes"],
        "before_after": {"before": delta["before"], "after": delta["after"]},
        "materialization": {
            "counts": material_counts,
            "targets": material.get("targets"),
            "bytes": material.get("bytes"),
            "disk": material.get("disk"),
            "demand_restore": material.get("demand_restore"),
        },
        "verification": {"passed": verification["passed"],
                         "checks": len(verification["checks"]),
                         "failed": [check["name"] for check in verification["checks"]
                                    if not check["passed"]]},
        "engine_representative": engine,
        "apply": apply_info.get("applied", False),
        "deployment": apply_info.get("deployment", {}),
        "not_claimed": [
            "OT 388 scenes runtime pass",
            "choice/AV pass",
            "format_candidate / missing_archive / dynamic alias resolution",
            "audio playback",
            "full natural story scene",
        ],
        "git": "no branch switch/stage/commit/merge by thread 149",
        "artifacts": artifacts,
    }


def build_manifest(out: Path) -> Dict[str, Any]:
    files = []
    for path in sorted(out.rglob("*")):
        if path.is_file() and path.name != "manifest.json":
            files.append({"path": str(path.relative_to(out)),
                          "bytes": path.stat().st_size,
                          "sha256": sha_file(path)})
    return {
        "schema": SCHEMA_MANIFEST,
        "thread": "Apeiria thread 149",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "root": str(out),
        "files": files,
    }


def build_source_sha(out: Path) -> Dict[str, Any]:
    path = out / "source-sha.json"
    data = read_json(path) if path.is_file() else {
        "schema": "apeiria.ot-resource-binding-source-sha/1",
        "thread": "Apeiria thread 149",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "tools": {}, "data": {}, "g": {}, "d59": {}, "archives": {},
    }
    data["thread"] = "Apeiria thread 149"
    data["generated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    tool_paths = {
        "ot_cached_resource_binding.py": Path(__file__).resolve(),
        "ot_materialize_resource_batch.py": TOOLS / "ot_materialize_resource_batch.py",
        "lpk_media.py": RES_TOOLS / "lpk_media.py",
        "elg2png.py": LUCIFEN_TOOLS / "elg2png.py",
        "private_runner.py": (ROOT / "子代理工作区" / "ISSUE-20261011-02"
                              / "dispatch-20261031-node5-ot-scene2-presentation"
                              / "native-work" / "private_runner.py"),
    }
    data.setdefault("tools", {})
    for name, tool_path in tool_paths.items():
        if tool_path.is_file():
            data["tools"][name] = {"path": str(tool_path),
                                   "bytes": tool_path.stat().st_size,
                                   "sha256": sha_file(tool_path)}
    data.setdefault("data", {})
    for name in ("materialization-plan.frozen.json", "materialization-summary.json",
                 "demand-restore.json", "capability-delta.json",
                 "current-readiness.json", "engine-load.json",
                 "evidence/materialized-asset-audit.json"):
        item = out / name
        if item.is_file():
            data["data"][name] = {"path": str(item), "bytes": item.stat().st_size,
                                  "sha256": sha_file(item)}
    data.setdefault("g", {})
    data.setdefault("d59", {})
    for name in TJS_FILES:
        item = OT / name
        data["g"][name] = {"sha256": sha_file(item), "bytes": item.stat().st_size}
        ditem = D59_GAME / name
        if ditem.is_file():
            data["d59"][name] = {"sha256": sha_file(ditem),
                                 "bytes": ditem.stat().st_size}
    write_json(path, data)
    return data


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: Optional[Sequence[str]] = None) -> int:
    global MAPS
    parser = argparse.ArgumentParser(
        description="OT 388-scene source/archive -> materialized cache -> catalog/dims/consumer binding")
    parser.add_argument("--maps", type=Path, default=MAPS,
                        help="frozen OT bulk map directory")
    parser.add_argument("--candidate", type=Path, default=D59_GAME,
                        help="OT candidate game directory")
    parser.add_argument("--readiness", type=Path, default=READINESS,
                        help="139 current-readiness.json (388 scenes)")
    parser.add_argument("--out", type=Path, default=H_DEFAULT,
                        help="thread H output directory")
    parser.add_argument("--demand-cache", type=Path,
                        default=Path(r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261101-node6-ot-demand-assets"),
                        help="existing demand cache root (read-only)")
    parser.add_argument("--materialization-report", type=Path, default=None,
                        help="thread 149 materialization-summary.json")
    parser.add_argument("--baseline-counts", type=Path, default=None,
                        help="H146 binding-counts.json for before/after")
    parser.add_argument("--apply", action="store_true",
                        help="write the four G TJS files and deploy to D59 when safe")
    parser.add_argument("--check", action="store_true",
                        help="verify the current catalogs and write self-check.json")
    parser.add_argument("--json", action="store_true",
                        help="print the delta JSON to stdout")
    args = parser.parse_args(argv)

    if not (args.readiness.is_file() and SOURCE_DIR.is_dir()):
        parser.error("readiness or source directory missing")

    MAPS = args.maps
    materialization = read_json(args.materialization_report) if (
        args.materialization_report and args.materialization_report.is_file()) else None
    baseline_counts = read_json(args.baseline_counts) if (
        args.baseline_counts and args.baseline_counts.is_file()) else None
    scene_rows = read_json(args.readiness)["scenes"]
    analysis = analyze(scene_rows, args.candidate)
    apply_info = apply_changes(analysis, args.candidate, args.demand_cache,
                               args.apply, args.out)
    delta = write_outputs(analysis, apply_info, args.out, materialization,
                          baseline_counts)
    verification = verify(analysis, apply_info, args.out, materialization,
                          baseline_counts)
    write_json(args.out / "self-check.json", verification)
    receipt = build_receipt(delta, apply_info, verification, args.out)
    write_json(args.out / "receipt.json", receipt)
    freeze = {
        "schema": SCHEMA_FREEZE,
        "thread": "Apeiria thread 149",
        "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "g": {name: {"sha256": sha_file(OT / name),
                     "bytes": (OT / name).stat().st_size} for name in TJS_FILES},
        "d59": {name: {"sha256": sha_file(D59_GAME / name),
                       "bytes": (D59_GAME / name).stat().st_size}
                for name in TJS_FILES if (D59_GAME / name).is_file()},
        "scene_bridge_sha256": sha_file(SCENE_BRIDGE_TJS),
        "apply": apply_info.get("applied", False),
        "deployment": apply_info.get("deployment", {}),
        "counts": delta["counts"],
        "scenes": delta["scenes"],
        "materialization": {
            "plan_sha256": (materialization or {}).get("plan", {}).get("sha256"),
            "counts": (materialization or {}).get("counts"),
            "targets": (materialization or {}).get("targets"),
            "bytes": (materialization or {}).get("bytes"),
            "demand_restore": (materialization or {}).get("demand_restore"),
        },
        "catalog": apply_info.get("catalog"),
    }
    write_json(args.out / "freeze.json", freeze)
    write_json(args.out / "indexdelta.json", {
        "schema": SCHEMA_INDEXDELTA,
        "thread": "Apeiria thread 149",
        "issue": "ISSUE-20261011-02",
        "index": "Galgame.md",
        "status": "no_change",
        "reason": "thread 149 is an OT image materialization/consumer module; "
                  "Galgame.md is excluded from this dispatch's write scope",
        "related_record": "2026-11-03_对于OT全批图像物化与消费者接通149的修改.md",
    })
    build_source_sha(args.out)
    # Refresh manifest after receipt/freeze/indexdelta/source-sha exist.
    manifest = build_manifest(args.out)
    write_json(args.out / "manifest.json", manifest)

    summary = {
        "status": "ok" if verification["passed"] else "check_failed",
        "applied": apply_info.get("applied", False),
        "counts": delta["counts"],
        "scenes": delta["scenes"],
        "layers": delta["layers"],
        "materialization": (materialization or {}).get("counts"),
        "verification": verification["passed"],
        "out": str(args.out),
    }
    if args.json:
        print(json.dumps(delta, ensure_ascii=False, indent=2))
    else:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if verification["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
