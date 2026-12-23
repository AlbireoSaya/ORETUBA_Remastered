#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Prepare only the explicitly selected OT assets and build a resolver catalog.

Reuses the frozen 21,552-reference ledger, existing 40D exports and the
existing lpk_media/elg2png tools.  It never extracts the full archive, never
copies a complete game and never invents an alias for an unresolved identity.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import struct
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

H = Path(__file__).resolve().parent
D_DEFAULT = Path(r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261101-node6-ot-demand-assets")
FROZEN_BULK = Path(r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261031-node6-ot-bulk")
FROZEN_MAPS = FROZEN_BULK / "maps" / "ot-bulk-20261101-01"
EXISTING_GAME = Path(r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261031-node5-ot-scene2-continuity\candidate\game")
RES_TOOLS = Path(r"E:\ZCode Workspace\Galgame\工程\我们没有翅膀——格雷塔迦露德与柳木原\资源组\工具")
OT_ROOT = Path(r"D:\Gal\[Navel]我们没有翅膀")
GAME_KEY = "Ore-tachi ni Tsubasa wa Nai"

SCHEMA_SELECTION = "ot-demand-asset-selection/1"
SCHEMA_CATALOG = "ot-demand-asset-catalog/1"
SCHEMA_MANIFEST = "ot-demand-asset-manifest/1"


def sha_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as stream:
        return json.load(stream)


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8", newline="\n")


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


def tjs_value(value: Any) -> str:
    if value is None:
        return "void"
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, int):
        if value > 0x7FFFFFFF:
            value -= 0x100000000
        return str(value)
    if isinstance(value, float):
        return repr(value)
    if isinstance(value, str):
        return tjs_quote(value)
    raise TypeError(type(value).__name__)


def png_dims(path: Path) -> Optional[Tuple[int, int]]:
    try:
        data = path.read_bytes()
        if data[:8] != b"\x89PNG\r\n\x1a\n":
            return None
        return struct.unpack(">II", data[16:24])
    except OSError:
        return None


def load_archives() -> Dict[str, Any]:
    sys.path.insert(0, str(RES_TOOLS))
    import lpk_media as media
    archives: Dict[str, Any] = {}
    for archive_name in ("PIC.LPK", "SYS.LPK", "SE.LPK", "VOICE.LPK", "CHR.LPK", "BGM.LPK"):
        path = OT_ROOT / archive_name
        if path.is_file():
            archives[archive_name] = media.load(str(path), game=GAME_KEY)
    return archives


def find_frozen_ref(refs: Dict[str, Any], item: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    request = item.get("request")
    key = str(item.get("key", ""))
    if item["kind"] == "voice":
        for row in refs.get("voice_refs", []):
            if str(row.get("token")).upper() == key.upper():
                return row
        return None
    for row in refs.get("static_refs", []):
        if row.get("path") == request:
            return row
    return None


def find_export_map(refs: Dict[str, Any], item: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    kind = item["kind"]
    key = str(item.get("key") or item.get("request_hash") or "")
    for row in refs.get("existing_export_map", []):
        if str(row.get("key")) == key:
            if kind in ("image", "chr") and row.get("kind") in ("assets", "chr_base"):
                return row
            if kind == "voice" and row.get("kind") == "voice":
                return row
            if kind == "bgm" and row.get("kind") == "bgm":
                return row
    return None


def prepare_item(item: Dict[str, Any], archives: Dict[str, Any], refs: Dict[str, Any],
                 out_root: Path, existing_game: Path, check_only: bool) -> Dict[str, Any]:
    sys.path.insert(0, str(RES_TOOLS))
    import lpk_media as media
    item_id = item["id"]
    kind = item["kind"]
    key = str(item.get("key") or item.get("request_hash") or "")
    entry = {
        "selection_id": item_id,
        "kind": kind,
        "key": key,
        "request": item.get("request"),
        "source": item.get("source"),
        "archive": item.get("archive"),
        "entry": item.get("entry"),
        "status": "unknown",
        "path": "",
        "resolver_usable": 0,
        "identity_status": "unknown",
        "reason": None,
    }
    frozen = find_frozen_ref(refs, item)
    if frozen is not None:
        entry["frozen_ref_status"] = frozen.get("status")
        if item.get("archive") and frozen.get("archive") and item["archive"] != frozen["archive"]:
            entry.update({"status": "selection_mismatch", "reason": "archive differs from frozen ledger"})
            return entry
        if item.get("entry") and frozen.get("entry") and item["entry"] != frozen["entry"]:
            entry.update({"status": "selection_mismatch", "reason": "entry differs from frozen ledger"})
            return entry
        for field in ("entry_offset", "entry_stored_bytes", "entry_plain_bytes"):
            expected = (item.get("expected") or {}).get(field)
            if expected is not None and frozen.get(field) is not None and expected != frozen[field]:
                entry.update({"status": "selection_mismatch",
                              "reason": "%s differs from frozen ledger" % field})
                return entry
    # Resolve archive entry identity even for reused files.
    archive_name = item.get("archive")
    entry_name = item.get("entry")
    archive = archives.get(archive_name)
    info = None
    if archive is not None and entry_name:
        info = media.info(archive, entry_name)
    if info is None and item.get("status") not in ("dynamic_pattern", "format_fragment", "non_archive"):
        if item.get("status") == "archive_missing":
            entry.update({"status": "archive_missing",
                          "identity_status": "missing",
                          "reason": item.get("reason", "archive entry missing")})
            return entry
        entry.update({"status": "archive_missing",
                      "identity_status": "missing",
                      "reason": "archive entry not found while preparing"})
        return entry
    if info is not None:
        entry.update({
            "entry_offset": info.get("off"),
            "entry_stored_bytes": info.get("sc"),
            "entry_plain_bytes": info.get("so"),
            "entry_flags": info.get("eflags"),
        })

    reuse = item.get("reuse")
    if reuse:
        rel = reuse["relative_path"]
        path = existing_game / rel
        if not path.is_file():
            entry.update({"status": "reuse_missing", "reason": "existing export missing: " + rel})
            return entry
        actual_sha = sha_file(path)
        if actual_sha != reuse.get("sha256"):
            entry.update({"status": "reuse_hash_mismatch", "reason": "existing export SHA differs"})
            return entry
        entry.update({
            "status": "ready_existing",
            "path": rel,
            "resolver_usable": 1,
            "identity_status": "resolved",
            "origin": "existing_40d_export",
            "output_sha256": actual_sha,
            "output_bytes": path.stat().st_size,
        })
        dims = png_dims(path)
        if dims:
            entry["width"], entry["height"] = dims
        return entry

    if item.get("status") in ("ambiguous_identity", "archive_missing", "dynamic_pattern",
                              "format_fragment", "non_archive"):
        entry.update({
            "status": item["status"],
            "identity_status": ("ambiguous" if item["status"] == "ambiguous_identity" else
                                "missing" if item["status"] == "archive_missing" else "unresolved"),
            "reason": item.get("reason"),
        })
        if item.get("existing_hint"):
            entry["existing_hint"] = item["existing_hint"]
        return entry

    output_rel = item.get("output")
    if not output_rel:
        entry.update({"status": "selection_mismatch", "reason": "no output or reuse specified"})
        return entry
    output_path = out_root / "assets" / output_rel
    if check_only:
        if output_path.is_file():
            entry.update({"status": "ready_prepared", "path": "assets/" + output_rel,
                          "resolver_usable": 1, "identity_status": "resolved",
                          "output_sha256": sha_file(output_path),
                          "output_bytes": output_path.stat().st_size,
                          "check_only": True})
            dims = png_dims(output_path)
            if dims:
                entry["width"], entry["height"] = dims
        else:
            entry.update({"status": "check_missing_output", "reason": "prepared output missing"})
        return entry
    if output_path.is_file():
        entry.update({
            "status": "ready_prepared",
            "path": "assets/" + output_rel,
            "resolver_usable": 1,
            "identity_status": "resolved",
            "origin": "prepared_cache",
            "output_sha256": sha_file(output_path),
            "output_bytes": output_path.stat().st_size,
            "reused_prepared": 1,
        })
        try:
            payload = media.read(archive, entry_name)
            entry["entry_sha256"] = sha_bytes(payload)
            entry["decode"] = "elg2png" if entry_name.lower().endswith(".elg") else "raw"
        except Exception:
            pass
        dims = png_dims(output_path)
        if dims:
            entry["width"], entry["height"] = dims
        return entry
    payload = media.read(archive, entry_name)
    # lpk_media returns the archive-level prefix (ELG/OggS header fragment)
    # plus the entry payload; compare against so/sc + prefix, not so/sc alone.
    prefix_len = len(archive.get("prefix", b""))
    expected_lengths = {int(info.get("so") or 0) + prefix_len,
                        int(info.get("sc") or 0) + prefix_len}
    if len(payload) not in expected_lengths:
        entry.update({"status": "entry_size_mismatch",
                      "reason": "archive payload length %d not in %s" % (len(payload), sorted(expected_lengths))})
        return entry
    output_path.parent.mkdir(parents=True, exist_ok=True)
    source_name = Path(entry_name).name
    if source_name.lower().endswith(".elg"):
        import elg2png
        tmp = out_root / "fixture" / "tmp" / (item_id + ".elg")
        tmp.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_bytes(payload)
        try:
            elg2png.convert_one(str(tmp), str(output_path))
        finally:
            try:
                tmp.unlink()
            except OSError:
                pass
        reader = elg2png.Reader(payload)
        reader.read_header()
        entry["width"] = reader.w
        entry["height"] = reader.h
        entry["decode"] = "elg2png"
    else:
        output_path.write_bytes(payload)
        entry["decode"] = "raw"
    entry.update({
        "status": "ready_prepared",
        "path": "assets/" + output_rel,
        "resolver_usable": 1,
        "identity_status": "resolved",
        "origin": "archive_extract",
        "entry_sha256": sha_bytes(payload),
        "output_sha256": sha_file(output_path),
        "output_bytes": output_path.stat().st_size,
    })
    if output_path.suffix.lower() == ".png" and "width" not in entry:
        dims = png_dims(output_path)
        if dims:
            entry["width"], entry["height"] = dims
    return entry


def catalog_tjs(catalog: Dict[str, Any]) -> str:
    lines = [
        "// Generated by prepare_ot_assets.py; data-only demand resolver catalog.",
        "var OTK10DemandAssetCatalog = %[];",
        "var OTK10DemandAssetMeta = %[];",
    ]
    for key in sorted(catalog["entries"]):
        entry = catalog["entries"][key]
        fields = [
            "kind:" + tjs_quote(entry["kind"]),
            "key:" + tjs_quote(entry["key"]),
            "status:" + tjs_quote(entry["status"]),
            "path:" + tjs_quote(entry.get("path", "")),
            "resolver_usable:" + ("1" if entry.get("resolver_usable") else "0"),
            "identity_status:" + tjs_quote(entry.get("identity_status", "unknown")),
        ]
        for field in ("archive", "entry", "origin", "reason"):
            if entry.get(field) is not None:
                fields.append(field + ":" + tjs_quote(str(entry[field])))
        for field in ("entry_offset", "entry_stored_bytes", "entry_plain_bytes",
                      "output_bytes", "width", "height"):
            if entry.get(field) is not None:
                fields.append(field + ":" + str(int(entry[field])))
        if entry.get("output_sha256"):
            fields.append("output_sha256:" + tjs_quote(str(entry["output_sha256"])))
        lines.append("OTK10DemandAssetCatalog[%s] = %%[%s];" % (
            tjs_quote(key), ",".join(fields)))
    counts = catalog["counts"]
    lines.append("OTK10DemandAssetMeta = %%[selection_id:%s,run_id:%s,entries:%d,ready_existing:%d,ready_prepared:%d,ambiguous:%d,missing:%d,dynamic:%d,fragment:%d,non_archive:%d];" % (
        tjs_quote(catalog["selection_id"]), tjs_quote(catalog["run_id"]), counts["entries"],
        counts["ready_existing"], counts["ready_prepared"], counts["ambiguous"],
        counts["missing"], counts["dynamic"], counts["fragment"], counts["non_archive"]))
    lines.append("global.OTK10DemandAssetCatalog = OTK10DemandAssetCatalog;")
    lines.append("global.OTK10DemandAssetMeta = OTK10DemandAssetMeta;")
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Prepare selected OT assets")
    parser.add_argument("--selection", type=Path, default=H / "asset_selection.json")
    parser.add_argument("--out", type=Path, default=D_DEFAULT)
    parser.add_argument("--maps", type=Path, default=FROZEN_MAPS)
    parser.add_argument("--existing", type=Path, default=EXISTING_GAME)
    parser.add_argument("--catalog-json", type=Path, default=D_DEFAULT / "catalog" / "ot_demand_asset_catalog.json")
    parser.add_argument("--catalog-tjs", type=Path, default=H / "ot_demand_asset_catalog.tjs")
    parser.add_argument("--manifest", type=Path, default=H / "asset_manifest.json")
    parser.add_argument("--check-only", action="store_true",
                        help="do not write; report whether every prepared output/reuse is present")
    parser.add_argument("--summary-out", type=Path, default=None)
    args = parser.parse_args(argv)
    selection = read_json(args.selection)
    refs = read_json(args.maps / "resource_refs.json")
    archives = load_archives()
    items: List[Dict[str, Any]] = []
    for item in selection["items"]:
        items.append(prepare_item(item, archives, refs, args.out, args.existing, args.check_only))
    entries: Dict[str, Dict[str, Any]] = {}
    counts = {"entries": 0, "ready_existing": 0, "ready_prepared": 0, "reused_prepared": 0,
              "ambiguous": 0, "missing": 0, "dynamic": 0, "fragment": 0,
              "non_archive": 0, "other": 0}
    for entry in items:
        key = "%s:%s" % (entry["kind"], entry["key"])
        entries[key] = entry
        counts["entries"] += 1
        status = entry["status"]
        if status == "ready_existing":
            counts["ready_existing"] += 1
        elif status == "ready_prepared":
            counts["ready_prepared"] += 1
            counts["reused_prepared"] += 1 if entry.get("reused_prepared") else 0
        elif status == "ambiguous_identity":
            counts["ambiguous"] += 1
        elif status == "archive_missing":
            counts["missing"] += 1
        elif status == "dynamic_pattern":
            counts["dynamic"] += 1
        elif status == "format_fragment":
            counts["fragment"] += 1
        elif status == "non_archive":
            counts["non_archive"] += 1
        else:
            counts["other"] += 1
    catalog = {
        "schema": SCHEMA_CATALOG,
        "selection_id": selection["selection_id"],
        "run_id": selection["run_id"],
        "generated_at_unix": int(time.time()),
        "source_freeze": selection.get("source_freeze"),
        "counts": counts,
        "entries": entries,
    }
    manifest = {
        "schema": SCHEMA_MANIFEST,
        "selection_id": selection["selection_id"],
        "run_id": selection["run_id"],
        "generated_at_unix": int(time.time()),
        "selection": str(args.selection),
        "counts": counts,
        "bytes": {
            "prepared_new": sum(int(e.get("output_bytes") or 0) for e in entries.values()
                                if e["status"] == "ready_prepared" and not e.get("reused_prepared")),
            "prepared_total": sum(int(e.get("output_bytes") or 0) for e in entries.values()
                                  if e["status"] == "ready_prepared"),
            "reused_existing": sum(int(e.get("output_bytes") or 0) for e in entries.values()
                                   if e["status"] == "ready_existing"),
        },
        "items": items,
        "support_scope": {
            "selected": len(items),
            "full_reference_ledger": 21552,
            "full_ledger_note": "21,552 references are not all assets prepared; this is an explicit representative demand set",
            "not_extracted": ["full VOICE.LPK", "full PIC.LPK", "full SE.LPK", "movies", "full game"],
        },
        "no_copy_policy": {
            "existing_exports_copied": 0,
            "reused_in_place": counts["ready_existing"],
            "payload_extracted_only_for_selection": True,
        },
        "gaps": [dict(entry) for entry in items if entry["status"] not in ("ready_existing", "ready_prepared")],
    }
    summary = {"counts": counts, "bytes": manifest["bytes"],
               "statuses": {entry["selection_id"]: entry["status"] for entry in items}}
    if args.check_only:
        print(json.dumps(summary, ensure_ascii=False))
        if args.summary_out:
            write_json(args.summary_out, summary)
        missing = [entry["selection_id"] for entry in items
                   if entry["status"] in ("check_missing_output", "reuse_missing")]
        return 1 if missing else 0
    write_json(args.catalog_json, catalog)
    write_text(args.catalog_tjs, catalog_tjs(catalog))
    write_json(args.manifest, manifest)
    if args.summary_out:
        write_json(args.summary_out, summary)
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
