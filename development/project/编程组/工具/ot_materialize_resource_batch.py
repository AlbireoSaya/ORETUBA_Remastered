#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Materialize a frozen OT image plan and restore the seven demand cache rows,
then optionally refresh the public OT binding/consumer layer.

This is the thread-149 canonical batch CLI.  It consumes, read-only:

* a frozen ``apeiria.ot-resource-materialization-plan/1`` plan (the default
  H146 plan contains 1311 rows; verified H plans may declare another count);
* the original ``PIC.LPK`` / ``CHR.LPK`` archives through the installed
  ``资源组\\工具\\lpk_media.py`` reader;
* the installed ``工具\\lucifen\\Lucifen-Tools\\elg2png.py`` ELG decoder;
* the existing ``dispatch-20261101-node6-ot-demand-assets`` external cache for
  the seven demand rows that were already decoded by the older module.

It does not rewrite the archive unpacker, does not copy a game, and does not
use a same-name image from a different version.  Outputs are exact-hash PNGs
``assets/asset_<hash>.png``; an existing target is reused only when its PNG
dimensions equal the archive dimensions.  A conflicting file is never
overwritten.

The refresh step calls the same installed ``ot_cached_resource_binding.py``
used by thread 146, with the materialization report attached.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import re
import shutil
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
RES_TOOLS = ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "资源组" / "工具"
LUCIFEN_TOOLS = ROOT / "工具" / "lucifen" / "Lucifen-Tools"
OT_ROOT = Path(r"D:\Gal\[Navel]我们没有翅膀")
D59_GAME = Path(r"D:\E盘暂存\codex借用\临时\bulk-source-library-production-20261101-59\candidate\ot\game")
H146 = (ROOT / "子代理工作区" / "ISSUE-20261011-02"
        / "dispatch-20261103-thread146-ot-consumer-resource-binding")
DEFAULT_PLAN = H146 / "materialization-plan.json"
DEFAULT_PLAN_SHA = "85633675bc3f80eeb16b55daf8015e4dbfa5bffe1cee55b31091c614d31c0a7b"
DEFAULT_OUT = (ROOT / "子代理工作区" / "ISSUE-20261011-02"
               / "dispatch-20261103-thread149-ot-image-materialization")
DEFAULT_WORK = Path(r"D:\E盘暂存\codex借用\临时\thread149-ot-image-materialization-20261103")
DEFAULT_DEMAND_CACHE = (Path(r"D:\E盘暂存\codex借用\ISSUE-20261011-02")
                        / "dispatch-20261101-node6-ot-demand-assets")
DEFAULT_BASELINE_COUNTS = H146 / "binding-counts.json"

H146_DEMAND_SHA = "cb40b83b4a56056060617d85b9e2085c44d28d98d550726d1ff5e4829ce76e6d"
SCHEMA_SUMMARY = "apeiria.ot-image-materialization-summary/1"
SCHEMA_RESULT = "apeiria.ot-image-materialization-result/1"
SCHEMA_DEMAND = "apeiria.ot-demand-cache-restore/1"
SCHEMA_SOURCE = "apeiria.ot-image-materialization-source-sha/1"

GAME_KEY = "Ore-tachi ni Tsubasa wa Nai"

_WORKER: Dict[str, Any] = {}


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------

def sha_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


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


def write_jsonl(path: Path, rows: Iterable[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")


def png_dims(path: Path) -> Optional[Tuple[int, int]]:
    try:
        with path.open("rb") as stream:
            head = stream.read(24)
    except OSError:
        return None
    if len(head) < 24 or head[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return struct.unpack(">II", head[16:24])


def png_alpha_nonzero(path: Path) -> Optional[int]:
    """Return the number of non-zero alpha bytes for RGBA PNGs, else None."""
    try:
        from PIL import Image  # type: ignore
        with Image.open(path) as image:
            if image.mode != "RGBA":
                return None
            alpha = image.getchannel("A")
            return int(sum(alpha.histogram()[1:]))
    except Exception:  # noqa: BLE001 - evidence only
        return None


def tjs_unquote(value: str) -> str:
    value = value.replace("\\\\", "\\")
    value = re.sub(r"\\x([0-9a-fA-F]{4})",
                   lambda match: chr(int(match.group(1), 16)), value)
    value = value.replace('\\"', '"')
    value = value.replace("\\n", "\n").replace("\\r", "\r").replace("\\t", "\t")
    return value


def quote_tjs(value: str) -> str:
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


def disk_free(path: Path) -> int:
    return int(shutil.disk_usage(str(path)).free)


def init_paths() -> None:
    for path in (TOOLS, RES_TOOLS, LUCIFEN_TOOLS):
        text = str(path)
        if text not in sys.path:
            sys.path.insert(0, text)


def load_tools():
    init_paths()
    import lpk_media  # type: ignore
    import elg2png  # type: ignore
    return lpk_media, elg2png


# ---------------------------------------------------------------------------
# worker process
# ---------------------------------------------------------------------------

def _worker_init(archive_root: str, game_key: str) -> None:
    init_paths()
    import lpk_media  # type: ignore
    import elg2png  # type: ignore
    _WORKER.clear()
    _WORKER.update({"root": Path(archive_root), "game": game_key,
                    "lpk_media": lpk_media, "elg2png": elg2png, "archives": {}})


def _worker_archive(name: str):
    if name not in _WORKER["archives"]:
        _WORKER["archives"][name] = _WORKER["lpk_media"].load(
            str(_WORKER["root"] / name), game=_WORKER["game"])
    return _WORKER["archives"][name]


def _worker_task(task: Dict[str, Any]) -> Dict[str, Any]:
    row = task["row"]
    target = Path(task["target"])
    tmp = Path(task["tmp"])
    force = bool(task.get("force"))
    started = time.time()
    base = {
        "schema": SCHEMA_RESULT,
        "request": row["request"],
        "hash": int(row["hash"]),
        "archive": row["archive"],
        "entry": row["entry"],
        "width": int(row["width"]),
        "height": int(row["height"]),
        "target_path": row["target_path"],
        "target": str(target),
        "worker_pid": os.getpid(),
    }
    try:
        if target.is_file() and not force:
            dims = png_dims(target)
            if dims == (int(row["width"]), int(row["height"])):
                base.update({"status": task.get("reuse_status", "reused_existing"),
                             "png_dims": list(dims),
                             "bytes": target.stat().st_size,
                             "png_sha256": sha_file(target),
                             "elapsed_ms": int((time.time() - started) * 1000)})
                return base
            base.update({"status": "conflict_existing",
                         "png_dims": list(dims) if dims else None,
                         "bytes": target.stat().st_size,
                         "error": "existing target has different PNG dimensions; not overwritten",
                         "elapsed_ms": int((time.time() - started) * 1000)})
            return base
        if tmp.is_file() and not force and png_dims(tmp) == (int(row["width"]), int(row["height"])):
            if target.is_file():
                if png_dims(target) == (int(row["width"]), int(row["height"])):
                    base.update({"status": "reused_existing",
                                 "png_dims": list(png_dims(target)),
                                 "bytes": target.stat().st_size,
                                 "png_sha256": sha_file(target),
                                 "elapsed_ms": int((time.time() - started) * 1000)})
                    return base
                base.update({"status": "conflict_existing",
                             "error": "target appeared with different dimensions",
                             "elapsed_ms": int((time.time() - started) * 1000)})
                return base
            os.replace(tmp, target)
            base.update({"status": "reused_temp",
                         "png_dims": list(png_dims(target)),
                         "bytes": target.stat().st_size,
                         "png_sha256": sha_file(target),
                         "elapsed_ms": int((time.time() - started) * 1000)})
            return base

        lp = _worker_archive(row["archive"])
        info = _WORKER["lpk_media"].info(lp, row["entry"])
        if info is None:
            base.update({"status": "failed_archive", "error": "entry not found",
                         "elapsed_ms": int((time.time() - started) * 1000)})
            return base
        if (int(info["off"]), int(info["sc"]), int(info["so"])) != (
                int(row["entry_offset"]), int(row["entry_stored_bytes"]),
                int(row["entry_plain_bytes"])):
            base.update({"status": "failed_archive",
                         "error": "archive metadata differs from frozen plan",
                         "archive_metadata": {"off": info["off"], "sc": info["sc"],
                                              "so": info["so"]},
                         "elapsed_ms": int((time.time() - started) * 1000)})
            return base
        payload = _WORKER["lpk_media"].read(lp, row["entry"])
        prefix_len = len(lp.get("prefix") or b"")
        plain_bytes = int(row["entry_plain_bytes"])
        if len(payload) not in (plain_bytes, plain_bytes + prefix_len):
            base.update({"status": "failed_archive",
                         "error": "plain byte length differs from frozen plan/prefix variants",
                         "entry_plain_bytes_actual": len(payload),
                         "entry_plain_bytes_plan": plain_bytes,
                         "archive_prefix_bytes": prefix_len,
                         "elapsed_ms": int((time.time() - started) * 1000)})
            return base
        payload_read_mode = ("prefix_prepended" if len(payload) == plain_bytes + prefix_len
                             else "prefix_already_in_plain")
        reader = _WORKER["elg2png"].Reader(payload)
        reader.read_header()
        if (int(reader.w), int(reader.h)) != (int(row["width"]), int(row["height"])):
            base.update({"status": "failed_dims",
                         "error": "ELG header dimensions differ from frozen plan",
                         "elg_dims": [int(reader.w), int(reader.h)],
                         "elapsed_ms": int((time.time() - started) * 1000)})
            return base
        image = reader.decode()
        decoded_dims = list(image.size)
        if image.size != (int(row["width"]), int(row["height"])):
            image.close()
            base.update({"status": "failed_dims",
                         "error": "decoded image dimensions differ from frozen plan",
                         "decoded_dims": decoded_dims,
                         "elapsed_ms": int((time.time() - started) * 1000)})
            return base
        tmp.parent.mkdir(parents=True, exist_ok=True)
        image.save(tmp, format="PNG", compress_level=6)
        mode = image.mode
        image.close()
        dims = png_dims(tmp)
        if dims != (int(row["width"]), int(row["height"])):
            base.update({"status": "failed_io",
                         "error": "encoded PNG dimensions differ from frozen plan",
                         "png_dims": list(dims) if dims else None,
                         "elapsed_ms": int((time.time() - started) * 1000)})
            return base
        if target.is_file() and not force:
            if png_dims(target) == dims:
                tmp.unlink(missing_ok=True)
                base.update({"status": "reused_existing",
                             "png_dims": list(dims),
                             "bytes": target.stat().st_size,
                             "png_sha256": sha_file(target),
                             "elapsed_ms": int((time.time() - started) * 1000)})
                return base
            base.update({"status": "conflict_existing",
                         "error": "target appeared with different dimensions during decode",
                         "elapsed_ms": int((time.time() - started) * 1000)})
            return base
        os.replace(tmp, target)
        base.update({"status": "materialized_new",
                     "png_dims": list(dims),
                     "bytes": target.stat().st_size,
                     "png_sha256": sha_file(target),
                     "elg_bpp": int(reader.bpp),
                     "png_mode": mode,
                     "payload_read_mode": payload_read_mode,
                     "elapsed_ms": int((time.time() - started) * 1000)})
        return base
    except Exception as exc:  # noqa: BLE001 - row-level failure is recorded
        base.update({"status": "failed_decode",
                     "error": ("%s: %s" % (type(exc).__name__, exc))[:500],
                     "elapsed_ms": int((time.time() - started) * 1000)})
        return base


# ---------------------------------------------------------------------------
# plan / baseline
# ---------------------------------------------------------------------------

def verify_plan(plan_path: Path, expected_sha: str) -> Dict[str, Any]:
    if not plan_path.is_file():
        raise SystemExit("plan missing: %s" % plan_path)
    raw = plan_path.read_bytes()
    actual_sha = sha_bytes(raw)
    if expected_sha and actual_sha != expected_sha:
        raise SystemExit("plan SHA mismatch: %s != %s" % (actual_sha, expected_sha))
    plan = json.loads(raw.decode("utf-8"))
    rows = plan.get("rows")
    if plan.get("schema") != "apeiria.ot-resource-materialization-plan/1":
        raise SystemExit("unexpected plan schema: %r" % plan.get("schema"))
    if not isinstance(rows, list):
        raise SystemExit("plan rows must be a JSON array")
    declared_count = plan.get("row_count")
    if declared_count is None:
        expected_count = 1311 if plan_path.resolve() == DEFAULT_PLAN.resolve() else len(rows)
    elif isinstance(declared_count, bool) or not isinstance(declared_count, int) or declared_count < 0:
        raise SystemExit("plan row_count must be a non-negative integer")
    else:
        expected_count = declared_count
    if len(rows) != expected_count:
        raise SystemExit("plan row count %d != declared %d" % (len(rows), expected_count))
    if plan_path.resolve() == DEFAULT_PLAN.resolve() and len(rows) != 1311:
        raise SystemExit("default H146 plan row count %d != 1311" % len(rows))
    required = {"request", "hash", "archive", "entry", "entry_offset",
                "entry_stored_bytes", "entry_plain_bytes", "width", "height",
                "target_path"}
    hashes = set()
    targets = set()
    for index, row in enumerate(rows):
        missing = required - set(row)
        if missing:
            raise SystemExit("row %d missing fields %s" % (index, sorted(missing)))
        if row["hash"] in hashes:
            raise SystemExit("duplicate hash at row %d: %s" % (index, row["hash"]))
        if row["target_path"] in targets:
            raise SystemExit("duplicate target at row %d: %s" % (index, row["target_path"]))
        hashes.add(row["hash"])
        targets.add(row["target_path"])
    return {"plan": plan, "path": str(plan_path.resolve()), "rows": rows,
            "sha256": actual_sha, "bytes": len(raw),
            "archives": dict(Counter(row["archive"] for row in rows))}


def write_baseline(out: Path) -> Dict[str, Any]:
    before = out / "before"
    before.mkdir(parents=True, exist_ok=True)
    names = ("ot_resource_assets.tjs", "ot_demand_asset_catalog.tjs",
             "ot_demand_asset_resolver.tjs", "ot_resource_presentation.tjs")
    files = {}
    for name in names:
        source = OT / name
        target = before / name
        if not target.is_file():
            target.write_bytes(source.read_bytes())
        files[name] = {"sha256": sha_file(target), "bytes": target.stat().st_size}
    baseline_path = before / "baseline.json"
    if not baseline_path.is_file():
        write_json(baseline_path, {
            "captured_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "files": files,
            "scene_bridge_sha256": sha_file(OT / "ot_scene_bridge.tjs"),
        })
    return read_json(baseline_path)


# ---------------------------------------------------------------------------
# seven demand cache rows
# ---------------------------------------------------------------------------

DEMAND_RE = re.compile(r'OTK10DemandAssetCatalog\["([^"]+)"\]\s*=\s*%\[(.*?)\];', re.S)


def demand_field(body: str, field: str) -> Optional[str]:
    match = re.search(r'\b%s:("(?:[^"\\]|\\.)*"|-?\d+|void)' % re.escape(field), body)
    return match.group(1) if match else None


def replace_demand_string(body: str, field: str, value: str) -> str:
    pattern = re.compile(r'(\b%s:)"(?:[^"\\]|\\.)*"' % re.escape(field))
    return pattern.sub(lambda m: m.group(1) + quote_tjs(value), body, count=1)


def replace_demand_number(body: str, field: str, value: int) -> str:
    pattern = re.compile(r"(\b%s:)-?\d+" % re.escape(field))
    return pattern.sub(lambda m: m.group(1) + str(value), body, count=1)


def remove_demand_field(body: str, field: str) -> str:
    pattern = re.compile(r',\s*%s:"(?:[^"\\]|\\.)*"' % re.escape(field))
    return pattern.sub("", body, count=1)


def restore_demand_cache(candidate: Path, demand_cache: Path, out: Path,
                         plan_rows: Sequence[Dict[str, Any]],
                         apply: bool = True) -> Dict[str, Any]:
    catalog_path = OT / "ot_demand_asset_catalog.tjs"
    text = catalog_path.read_text(encoding="utf-8", errors="replace")
    current_sha = sha_file(catalog_path)
    baseline_sha = sha_file(out / "before" / "ot_demand_asset_catalog.tjs")
    prior = out / "demand-restore.json"
    allowed = {H146_DEMAND_SHA, baseline_sha}
    if prior.is_file():
        try:
            allowed.add(read_json(prior).get("after_sha256") or "")
        except Exception:  # noqa: BLE001
            pass
    if current_sha not in allowed:
        raise RuntimeError("demand catalog SHA %s is not the H146/own baseline; "
                           "refusing to overwrite another writer's file" % current_sha)
    plan_by_hash = {int(row["hash"]): row for row in plan_rows}
    records: List[Dict[str, Any]] = []
    updated = 0

    def replace(match: re.Match) -> str:
        nonlocal updated
        key = match.group(1)
        body = match.group(2)
        status = (demand_field(body, "status") or "").strip('"')
        external = demand_field(body, "external_cache_path")
        if status != "cache_missing" or not external:
            return match.group(0)
        source = Path(tjs_unquote(external.strip('"')))
        if not source.is_file():
            records.append({"key": key, "status": "external_missing",
                            "external": str(source)})
            return match.group(0)
        expected_sha = (demand_field(body, "output_sha256") or "").strip('"')
        actual_sha = sha_file(source)
        if expected_sha and actual_sha != expected_sha:
            records.append({"key": key, "status": "external_sha_mismatch",
                            "external": str(source), "expected": expected_sha,
                            "actual": actual_sha})
            return match.group(0)
        kind = (demand_field(body, "kind") or "").strip('"')
        entry = (demand_field(body, "entry") or "").strip('"')
        hash_value = (demand_field(body, "key") or "").strip('"')
        width = int((demand_field(body, "width") or "0").strip('"') or 0)
        height = int((demand_field(body, "height") or "0").strip('"') or 0)
        target_rel: str
        if kind == "image":
            plan_row = plan_by_hash.get(int(hash_value)) if hash_value.isdigit() else None
            if plan_row is not None:
                target_rel = plan_row["target_path"]
            else:
                target_rel = "assets/demand/images/asset_%s.png" % hash_value
            dims = png_dims(source)
            if dims != (width, height):
                records.append({"key": key, "status": "external_dims_mismatch",
                                "external": str(source), "expected": [width, height],
                                "actual": list(dims) if dims else None})
                return match.group(0)
        else:
            target_rel = "assets/demand/audio/" + entry
        target = candidate / target_rel
        if target.is_file():
            if sha_file(target) != actual_sha:
                records.append({"key": key, "status": "target_sha_conflict",
                                "target": str(target), "target_sha256": sha_file(target),
                                "expected": actual_sha})
                return match.group(0)
            target_status = "reused"
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            if sha_file(target) != actual_sha:
                records.append({"key": key, "status": "copy_sha_mismatch",
                                "target": str(target)})
                return match.group(0)
            target_status = "copied"
        new_body = replace_demand_string(body, "status", "ready_prepared")
        new_body = replace_demand_string(new_body, "path", target_rel)
        new_body = replace_demand_number(new_body, "resolver_usable", 1)
        new_body = replace_demand_string(new_body, "identity_status", "resolved")
        new_body = remove_demand_field(new_body, "reason")
        new_body = remove_demand_field(new_body, "external_cache_path")
        records.append({"key": key, "status": target_status,
                        "kind": kind, "target_path": target_rel,
                        "source": str(source), "source_sha256": actual_sha,
                        "target_bytes": target.stat().st_size})
        updated += 1
        return 'OTK10DemandAssetCatalog[%s] = %%[%s];' % (quote_tjs(key), new_body)

    new_text = DEMAND_RE.sub(replace, text)
    wrote = False
    if updated and apply:
        catalog_path.write_text(new_text, encoding="utf-8", newline="\n")
        wrote = True
    result = {
        "schema": SCHEMA_DEMAND,
        "thread": "Apeiria thread 149",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "catalog": str(catalog_path),
        "before_sha256": current_sha,
        "after_sha256": sha_file(catalog_path) if wrote else current_sha,
        "wrote": wrote,
        "updated": updated,
        "records": records,
        "counts": dict(Counter(record["status"] for record in records)),
        "not_decoded": True,
    }
    write_json(out / "demand-restore.json", result)
    return result


# ---------------------------------------------------------------------------
# materialization
# ---------------------------------------------------------------------------

def pre_scan(rows: Sequence[Dict[str, Any]], candidate: Path, work: Path,
             demand_hashes: set, force: bool
             ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    tasks: List[Dict[str, Any]] = []
    done: List[Dict[str, Any]] = []
    for row in rows:
        target = candidate / row["target_path"]
        expected = (int(row["width"]), int(row["height"]))
        if target.is_file() and not force:
            dims = png_dims(target)
            status = "reused_demand_cache" if int(row["hash"]) in demand_hashes else "reused_existing"
            if dims == expected:
                done.append({
                    "schema": SCHEMA_RESULT,
                    "request": row["request"], "hash": int(row["hash"]),
                    "archive": row["archive"], "entry": row["entry"],
                    "width": expected[0], "height": expected[1],
                    "target_path": row["target_path"], "target": str(target),
                    "status": status, "png_dims": list(dims),
                    "bytes": target.stat().st_size,
                    "png_sha256": sha_file(target), "elapsed_ms": 0,
                    "pre_scanned": True,
                })
            else:
                done.append({
                    "schema": SCHEMA_RESULT,
                    "request": row["request"], "hash": int(row["hash"]),
                    "archive": row["archive"], "entry": row["entry"],
                    "width": expected[0], "height": expected[1],
                    "target_path": row["target_path"], "target": str(target),
                    "status": "conflict_existing",
                    "png_dims": list(dims) if dims else None,
                    "error": "existing target has different PNG dimensions",
                    "elapsed_ms": 0, "pre_scanned": True,
                })
        else:
            tasks.append({
                "row": row,
                "target": str(target),
                "tmp": str(work / "tmp" / ("asset_%s.png" % row["hash"])),
                "force": force,
                "reuse_status": "reused_demand_cache" if int(row["hash"]) in demand_hashes else "reused_existing",
            })
    return tasks, done


def materialize(tasks: Sequence[Dict[str, Any]], workers: int,
                archive_root: Path, out: Path,
                results_path: Path) -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = []
    if not tasks:
        results_path.write_text("", encoding="utf-8")
        return results
    workers = max(1, min(int(workers), 12))
    with results_path.open("w", encoding="utf-8", newline="\n") as stream:
        with concurrent.futures.ProcessPoolExecutor(
                max_workers=workers, initializer=_worker_init,
                initargs=(str(archive_root), GAME_KEY)) as executor:
            futures = {executor.submit(_worker_task, task): task for task in tasks}
            for index, future in enumerate(concurrent.futures.as_completed(futures), 1):
                task = futures[future]
                try:
                    result = future.result()
                except Exception as exc:  # noqa: BLE001
                    row = task["row"]
                    result = {
                        "schema": SCHEMA_RESULT,
                        "request": row["request"], "hash": int(row["hash"]),
                        "archive": row["archive"], "entry": row["entry"],
                        "width": int(row["width"]), "height": int(row["height"]),
                        "target_path": row["target_path"], "target": task["target"],
                        "status": "failed_worker",
                        "error": ("%s: %s" % (type(exc).__name__, exc))[:500],
                        "elapsed_ms": 0,
                    }
                results.append(result)
                stream.write(json.dumps(result, ensure_ascii=False) + "\n")
                if index % 20 == 0 or index == len(tasks):
                    stream.flush()
                    print("materialize %d/%d %s" % (index, len(tasks), result["status"]),
                          flush=True)
    return results


def summarize(results: Sequence[Dict[str, Any]], rows: Sequence[Dict[str, Any]],
              candidate: Path, plan_info: Dict[str, Any], out: Path,
              work: Path, demand: Dict[str, Any], workers: int,
              disk_before: int, elapsed: float, thread_label: str) -> Dict[str, Any]:
    counts = Counter(result["status"] for result in results)
    failures = [result for result in results
                if result["status"].startswith("failed_") or result["status"] == "conflict_existing"]
    by_archive: Dict[str, Dict[str, int]] = defaultdict(lambda: {"new": 0, "reused": 0, "failed": 0})
    new_bytes = 0
    total_bytes = 0
    for result in results:
        archived = result["archive"]
        if result["status"] == "materialized_new":
            by_archive[archived]["new"] += 1
            new_bytes += int(result.get("bytes") or 0)
        elif result["status"].startswith("reused"):
            by_archive[archived]["reused"] += 1
        elif result["status"] in ("failed_decode", "failed_archive", "failed_dims",
                                  "failed_io", "failed_worker", "conflict_existing"):
            by_archive[archived]["failed"] += 1
        total_bytes += int(result.get("bytes") or 0)
    targets_ok = 0
    targets_missing = 0
    targets_bad_dims = 0
    for row in rows:
        target = candidate / row["target_path"]
        if not target.is_file():
            targets_missing += 1
            continue
        dims = png_dims(target)
        if dims == (int(row["width"]), int(row["height"])):
            targets_ok += 1
        else:
            targets_bad_dims += 1
    assets_root = candidate / "assets"
    try:
        physical = str(assets_root.resolve())
    except OSError:
        physical = str(assets_root)
    asset_files = [path for path in assets_root.glob("asset_*.png") if path.is_file()]
    summary = {
        "schema": SCHEMA_SUMMARY,
        "thread": thread_label,
        "issue": "ISSUE-20261011-02",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "scope": "OT archive-only image materialization from verified plan",
        "selection_scope": plan_info["plan"].get("scope"),
        "plan": {
            "path": plan_info["path"],
            "sha256": plan_info["sha256"],
            "bytes": plan_info["bytes"],
            "rows": len(rows),
            "archives": plan_info["archives"],
        },
        "target_root": str(candidate),
        "physical_assets_root": physical,
        "work_root": str(work),
        "workers": workers,
        "counts": {
            "rows": len(rows),
            "materialized_new": counts.get("materialized_new", 0),
            "reused_existing": counts.get("reused_existing", 0),
            "reused_demand_cache": counts.get("reused_demand_cache", 0),
            "reused_temp": counts.get("reused_temp", 0),
            "failed_decode": counts.get("failed_decode", 0),
            "failed_archive": counts.get("failed_archive", 0),
            "failed_dims": counts.get("failed_dims", 0),
            "failed_io": counts.get("failed_io", 0),
            "failed_worker": counts.get("failed_worker", 0),
            "conflict_existing": counts.get("conflict_existing", 0),
            "completed": sum(counts.get(key, 0) for key in
                             ("materialized_new", "reused_existing",
                              "reused_demand_cache", "reused_temp")),
            "failed": len(failures),
        },
        "by_archive": dict(by_archive),
        "bytes": {
            "new": new_bytes,
            "result_total": total_bytes,
            "asset_png_files": len(asset_files),
            "asset_png_bytes": sum(path.stat().st_size for path in asset_files),
        },
        "targets": {
            "ok": targets_ok,
            "missing": targets_missing,
            "bad_dims": targets_bad_dims,
        },
        "disk": {
            "free_before": disk_before,
            "free_after": disk_free(candidate),
            "delta": disk_free(candidate) - disk_before,
        },
        "demand_restore": {
            "updated": demand.get("updated", 0),
            "counts": demand.get("counts", {}),
            "records": demand.get("records", []),
            "catalog_sha256": demand.get("after_sha256"),
        },
        "failures": failures,
        "elapsed_seconds": round(elapsed, 3),
        "not_claimed": [
            "OT 388-scene runtime pass",
            "choice/AV pass",
            "format_candidate / missing_archive / dynamic alias resolution",
            "audio playback",
            "same-name image substitution",
        ],
    }
    write_json(out / "materialization-summary.json", summary)
    write_jsonl(out / "materialization-results.jsonl", results)
    return summary


def source_sha(out: Path, materializer: Path, plan_info: Dict[str, Any],
               thread_label: str) -> Dict[str, Any]:
    names = ("ot_resource_assets.tjs", "ot_demand_asset_catalog.tjs",
             "ot_demand_asset_resolver.tjs", "ot_resource_presentation.tjs")
    path = out / "source-sha.json"
    data = read_json(path) if path.is_file() else {}
    data.setdefault("schema", SCHEMA_SOURCE)
    data["thread"] = thread_label
    data["generated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    for key in ("tools", "data", "g", "d59", "archives"):
        data.setdefault(key, {})
    tool_paths = {
        "ot_materialize_resource_batch.py": materializer,
        "ot_cached_resource_binding.py": TOOLS / "ot_cached_resource_binding.py",
        "lpk_media.py": RES_TOOLS / "lpk_media.py",
        "elg2png.py": LUCIFEN_TOOLS / "elg2png.py",
        "private_runner.py": (ROOT / "子代理工作区" / "ISSUE-20261011-02"
                              / "dispatch-20261031-node5-ot-scene2-presentation"
                              / "native-work" / "private_runner.py"),
    }
    for name, tool_path in tool_paths.items():
        if tool_path.is_file():
            data["tools"][name] = {"path": str(tool_path),
                                   "bytes": tool_path.stat().st_size,
                                   "sha256": sha_file(tool_path)}
    data["data"]["materialization-plan.frozen.json"] = {
        "path": str(out / "materialization-plan.frozen.json"),
        "bytes": (out / "materialization-plan.frozen.json").stat().st_size,
        "sha256": sha_file(out / "materialization-plan.frozen.json"),
    }
    for name in ("resource-binding-delta.json", "representative-resolution.json"):
        path = H146 / name
        if not path.is_file() and name == "representative-resolution.json":
            path = H146 / "evidence" / name
        if path.is_file():
            data["data"][name] = {"path": str(path), "bytes": path.stat().st_size,
                                  "sha256": sha_file(path)}
    for name in names:
        path = OT / name
        data["g"][name] = {"sha256": sha_file(path), "bytes": path.stat().st_size}
        dpath = D59_GAME / name
        if dpath.is_file():
            data["d59"][name] = {"sha256": sha_file(dpath), "bytes": dpath.stat().st_size}
    for archive in plan_info["archives"]:
        path = OT_ROOT / archive
        if path.is_file():
            data["archives"][archive] = {"path": str(path),
                                         "bytes": path.stat().st_size,
                                         "sha256": sha_file(path)}
    write_json(out / "source-sha.json", data)
    return data


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Materialize a verified frozen OT image plan and refresh the "
                    "public cache/catalog/consumer layer.")
    parser.add_argument("--plan", type=Path, default=DEFAULT_PLAN,
                        help="frozen OT materialization plan")
    parser.add_argument("--plan-sha", default=DEFAULT_PLAN_SHA,
                        help="expected plan SHA-256 (empty to skip)")
    parser.add_argument("--candidate", type=Path, default=D59_GAME,
                        help="D59 OT candidate game directory")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT,
                        help="thread 149 H output directory")
    parser.add_argument("--work", type=Path, default=DEFAULT_WORK,
                        help="D temporary work/log root")
    parser.add_argument("--demand-cache", type=Path, default=DEFAULT_DEMAND_CACHE,
                        help="existing demand cache root (read-only source)")
    parser.add_argument("--workers", type=int, default=6,
                        help="decode process count (1..12; default 6)")
    parser.add_argument("--thread-label", default="Apeiria thread 149",
                        help="thread identity written to result manifests")
    parser.add_argument("--limit", type=int, default=0,
                        help="smoke-test only: first N plan rows (0 = all declared rows)")
    parser.add_argument("--force", action="store_true",
                        help="re-decode/rewrite existing targets (not used for the delivery run)")
    parser.add_argument("--skip-demand", action="store_true",
                        help="do not restore the seven existing demand cache rows")
    parser.add_argument("--refresh", action="store_true",
                        help="after materialization, run ot_cached_resource_binding.py --apply")
    parser.add_argument("--refresh-dry-run", action="store_true",
                        help="with --refresh, analyze/write reports but do not write TJS")
    parser.add_argument("--baseline-counts", type=Path, default=DEFAULT_BASELINE_COUNTS,
                        help="H146 binding-counts.json for before/after")
    parser.add_argument("--json", action="store_true",
                        help="print the summary JSON")
    args = parser.parse_args(argv)

    started = time.time()
    out = args.out
    work = args.work
    out.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    (out / "logs").mkdir(parents=True, exist_ok=True)
    (work / "logs").mkdir(parents=True, exist_ok=True)
    materializer = Path(__file__).resolve()
    init_paths()

    plan_info = verify_plan(args.plan, args.plan_sha)
    rows = plan_info["rows"]
    if args.limit:
        rows = rows[:args.limit]
    if not (args.candidate / "assets").is_dir():
        raise SystemExit("candidate assets missing: %s" % (args.candidate / "assets"))
    if not (OT_ROOT / "PIC.LPK").is_file() or not (OT_ROOT / "CHR.LPK").is_file():
        raise SystemExit("source archives missing under %s" % OT_ROOT)
    if not (out / "materialization-plan.frozen.json").is_file():
        shutil.copy2(args.plan, out / "materialization-plan.frozen.json")
    # Keep an exact byte copy of the consumed plan under its public name.  The
    # refresh tool writes any remaining rows to remaining-materialization-plan.
    shutil.copy2(args.plan, out / "materialization-plan.json")
    if sha_file(out / "materialization-plan.json") != plan_info["sha256"]:
        raise SystemExit("copied materialization plan SHA mismatch")

    baseline = write_baseline(out)

    disk_before = disk_free(args.candidate)
    demand = {"updated": 0, "counts": {}, "records": [],
              "after_sha256": sha_file(OT / "ot_demand_asset_catalog.tjs")}
    if not args.skip_demand:
        demand = restore_demand_cache(args.candidate, args.demand_cache, out, rows)
    demand_hashes = set()
    for record in demand.get("records", []):
        if record.get("status") not in ("copied", "reused"):
            continue
        if str(record.get("kind")) != "image":
            continue
        key = str(record.get("key", ""))
        hash_text = key.split(":", 1)[1] if ":" in key else key
        if hash_text.isdigit():
            demand_hashes.add(int(hash_text))

    tasks, done = pre_scan(rows, args.candidate, work, demand_hashes, args.force)
    print("plan rows=%d workers=%d existing=%d tasks=%d demand_updated=%d"
          % (len(rows), args.workers, len(done), len(tasks), demand.get("updated", 0)),
          flush=True)
    results = done + materialize(tasks, args.workers, OT_ROOT, out,
                                 out / "materialization-results.jsonl")
    results.sort(key=lambda item: int(item["hash"]))
    summary = summarize(results, rows, args.candidate, plan_info, out, work,
                        demand, args.workers, disk_before,
                        time.time() - started, args.thread_label)

    refresh_rc = None
    if args.refresh:
        import ot_cached_resource_binding as binding  # type: ignore
        refresh_args = [
            "--candidate", str(args.candidate),
            "--out", str(out),
            "--materialization-report", str(out / "materialization-summary.json"),
            "--baseline-counts", str(args.baseline_counts),
        ]
        if not args.refresh_dry_run:
            refresh_args.append("--apply")
        refresh_args.append("--check")
        print("refresh: %s" % " ".join(refresh_args), flush=True)
        refresh_rc = binding.main(refresh_args)
        summary["refresh"] = {"returncode": refresh_rc,
                              "applied": not args.refresh_dry_run,
                              "out": str(out)}
        write_json(out / "materialization-summary.json", summary)

    source_sha(out, materializer, plan_info, args.thread_label)

    failed = summary["counts"]["failed"]
    targets_bad = summary["targets"]["missing"] + summary["targets"]["bad_dims"]
    ok = failed == 0 and targets_bad == 0 and (refresh_rc in (None, 0))
    print(json.dumps({
        "status": "ok" if ok else "failed",
        "counts": summary["counts"],
        "targets": summary["targets"],
        "demand": summary["demand_restore"]["counts"],
        "refresh_rc": refresh_rc,
        "out": str(out),
        "elapsed_seconds": summary["elapsed_seconds"],
    }, ensure_ascii=False, indent=2))
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
