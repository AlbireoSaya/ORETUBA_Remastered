#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OTA native-call closure over the frozen 172 TOB scenes and 15 SOB scripts.

This is a thin read-only CLI.  It reuses the existing frozen source parsers and
the live 809-word native bank; it does not re-decode the engine or re-export the
runtime bundles.

Inputs (defaults are the current frozen paths):
  * 172 TOB scripts under 临时/.../OTA-roundtrip
  * the OTA source manifest (193 files; 172 TOB + 15 SOB + assets)
  * ota_native_bank_bootstrap.tjs (809 handler words)
  * the G OTA / D58 game TJS trees for textual binding cross-references
  * optionally the read-only PE for a SHA/section header

Output:
  * JSON closure with per-handler sites/files/scenes, family, status, gaps
  * Markdown summary for humans

The scan is static.  A site is an aligned opcode-5 word whose handler slot is
either a group-1 bank relocation or a literal handler/index.  It is not a
control-flow reachability claim; unknown semantics remain explicit.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import importlib.util
import json
import pathlib
import re
import sys

sys.dont_write_bytecode = True

ROOT = pathlib.Path(r"E:\ZCode Workspace\Galgame")
ISSUE = ROOT / "子代理工作区" / "ISSUE-20261011-02"
G_OTA = (ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原"
         / "编程组" / "原作忠实层" / "OTA")
TOOLS = ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "编程组" / "工具"
D58_GAME = pathlib.Path(r"D:\E盘暂存\codex借用\临时\ota-audio-completion-production-20261101-58\candidate\game")
DEFAULT_SOURCE = ROOT / "临时" / "ISSUE-20261011-02" / "four-source-preservation-20261025-01" / "OTA-roundtrip"
DEFAULT_MANIFEST = (ISSUE / "r-local-return-and-conditional-20261019"
                    / "real32-new-provider-20261025-01"
                    / "86-v2-ota-source-profile-20261027" / "real-profile-root01"
                    / "source_manifest.json")
DEFAULT_BANK = D58_GAME / "ota_system_probe" / "ota_native_bank_bootstrap.tjs"
DEFAULT_PE = pathlib.Path(r"D:\Gal\[Navel]我们没有翅膀 ~ AfterStory ~(GPT-4o translate)\OT_AFTER_CN.EXE")
DEFAULT_OUT = ISSUE / "dispatch-20261103-thread152-ota-application-abi-closure" / "native-call-closure.json"

CATALOG = {
    0x421740: ("eyecatch_script_mode", "implemented_prior", "ota_native_arguments.tjs",
               "mode1 + lstrcpyA + return 0"),
    0x421760: ("eyecatch_script_mode", "implemented_prior", "ota_native_arguments.tjs",
               "mode2 + lstrcpyA + return 0"),
    0x421780: ("eyecatch_script_mode", "implemented_prior", "ota_native_arguments.tjs",
               "mode3, no copy, return 0"),
    0x41EA60: ("system_state_input", "implemented_partial", "ota_system_state_input_native.tjs",
               "case9 subop3 bound; other cases explicit"),
    0x418C90: ("system_string", "implemented_prior", "ota_dispatch_hooks.tjs",
               "USER32!wvsprintfA wrapper"),
    0x418920: ("app_thread_priority", "implemented_batch152", "ota_application_abi_native.tjs",
               "jmp 0x413230; enter nesting count; host failure branch returns 2"),
    0x418930: ("app_thread_priority", "implemented_batch152", "ota_application_abi_native.tjs",
               "jmp 0x4132C0; leave returns pre-decrement count"),
    0x424760: ("app_task_list", "implemented_prior", "ota_dispatch_hooks.tjs",
               "vtable+0x14 contains over app+0x1A20 list"),
    0x4247A0: ("app_task_list", "implemented_batch152", "ota_application_abi_native.tjs",
               "vtable+0x0C cancel-by-type; reuses R manager 0x41E3E0"),
    0x42AF60: ("system_manager", "bound_system_module", "ota_system_manager_native.tjs",
               "task object field/mode"),
    0x42AF80: ("system_manager", "bound_system_module", "ota_system_manager_native.tjs",
               "task object field/mode with two args"),
    0x42ADA0: ("system_manager", "bound_system_module", "ota_system_manager_native.tjs",
               "task source/object binding"),
    0x42A630: ("system_manager", "bound_system_module", "ota_system_manager_native.tjs",
               "task source binding"),
    0x42B250: ("object_constructor", "bound_system_module", "ota_object_constructor_native.tjs",
               "0x68 motion object constructor"),
    0x42B0E0: ("object_constructor", "bound_system_module", "ota_object_constructor_native.tjs",
               "0x68 motion string constructor"),
    0x426F70: ("system_manager", "bound_system_module", "ota_system_manager_native.tjs",
               "object rect helper"),
    0x42A610: ("app_object_table_remove", "partial_typed_gap",
               "ota_application_abi_native.tjs",
               "app+0x9C0 list +0x200: null returns 1; absent exact non-null identity returns 2 without clearing; found-object owner/destructor remains typed gap"),
    0x424CD0: ("app_object_table_remove", "partial_typed_gap",
               "ota_application_abi_native.tjs",
               "app+0x9C0 list +0x1D8: null returns 1; absent exact non-null identity returns 2 without clearing; found-object owner/destructor remains typed gap"),
    0x42C820: ("unclassified", "unknown_gap", "",
               "declared 0x42C820 remains unclaimed; 0x529DD0 is script-VM +0x14C, not this app vector"),
    0x42C840: ("app_object_table_finish", "partial_typed_gap",
               "ota_application_abi_native.tjs",
               "script-VM +0x14C vector: invalid index returns 1; cleared entry finish is typed; live child release remains gap"),
    0x42C860: ("app_object_table_dispose", "partial_typed_gap",
               "ota_application_abi_native.tjs",
               "script-VM +0x14C vector: invalid index returns 1; cleared entry dispose is typed; child/COM release remains gap"),
    0x41A210: ("uistory_selector", "implemented_batch155",
                "ota_uistorywin_selector_native.tjs",
                "0x529BC8 string-table resize (PE 0x4AE980)"),
    0x41A230: ("uistory_selector", "implemented_batch155",
                "ota_uistorywin_selector_native.tjs",
                "0x529BC8 string-table select (PE 0x4AEAA0 vtable+4)"),
    0x41A250: ("uistory_selector", "implemented_batch155",
                "ota_uistorywin_selector_native.tjs",
                "0x529BC8 string-table length (PE 0x4AEAD0 vtable+8)"),
    0x41A270: ("uistory_selector", "implemented_batch155",
                "ota_uistorywin_selector_native.tjs",
                "0x529BC8 string-table trim (PE 0x4AEB00 vtable+0xC)"),
    0x41A290: ("uistory_selector", "implemented_batch155",
                "ota_uistorywin_selector_native.tjs",
                "0x529BC8 string-table addref (PE 0x4AEB30 vtable+0x10)"),
    0x41A2B0: ("uistory_selector", "implemented_batch155",
                "ota_uistorywin_selector_native.tjs",
                "0x529BC8 string-table release (PE 0x4AEB60 vtable+0x14)"),
    0x41A2D0: ("uistory_selector", "implemented_batch155",
                "ota_uistorywin_selector_native.tjs",
                "0x529BC8 string-table addref-all (PE 0x4AEB90)"),
    0x41A2E0: ("uistory_selector", "implemented_batch155",
                "ota_uistorywin_selector_native.tjs",
                "0x529BC8 string-table release-all (PE 0x4AEBD0)"),
}

MODULE_FAMILY = (
    ("ota_native_arguments", "eyecatch_script_mode"),
    ("ota_system_state_input", "system_state_input"),
    ("ota_system_manager", "system_manager"),
    ("ota_object_constructor", "object_constructor"),
    ("ota_object_manager", "object_manager"),
    ("ota_scene_control_family", "scene_control"),
    ("ota_object_presentation_family", "object_presentation"),
    ("ota_bitmap_source", "bitmap_source"),
    ("r_scene_system_resource", "system_resource"),
    ("r_scene_system_eyecatch", "system_eyecatch"),
    ("r_scene_system_config", "system_config"),
    ("r_scene_system_string", "system_string"),
    ("r_scene_system_input", "system_input"),
    ("r_scene_system_event", "system_event"),
    ("r_scene_system_source", "system_source"),
    ("r_scene_system_manager", "system_manager"),
    ("r_scene_system_timer", "system_timer"),
    ("r_scene_system_lifecycle", "system_lifecycle"),
    ("r_scene_system_resume", "system_resume"),
    ("r_scene_system_424110", "system_424110"),
    ("ota_application_abi", "app_application_abi"),
    ("ota_uistorywin_selector", "uistory_selector"),
)


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha_file(path: pathlib.Path) -> str:
    return sha_bytes(path.read_bytes())


def load_module(path: pathlib.Path, name: str):
    spec = importlib.util.spec_from_file_location(name, str(path))
    if spec is None or spec.loader is None:
        raise SystemExit("cannot import " + str(path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_bank(path: pathlib.Path) -> list[int]:
    text = path.read_text(encoding="utf-8-sig")
    match = re.search(r"OTANativeBankBootstrapGroup1Words\s*=\s*\[(.*?)\];", text, re.S)
    if match is None:
        raise SystemExit("bank array not found: " + str(path))
    return [int(value, 16) for value in re.findall(r"0x[0-9A-Fa-f]+", match.group(1))]


def scene_id(source_ref: str) -> str:
    return pathlib.PurePosixPath(source_ref).stem


def classify_va(va: int, binding: dict[int, list[dict]]) -> dict:
    if va in CATALOG:
        family, status, module, note = CATALOG[va]
        return {"family": family, "status": status, "module": module, "note": note}
    hits = binding.get(va, [])
    if hits:
        modules = sorted({row["module"] for row in hits})
        family = "unclassified"
        for token, fam in MODULE_FAMILY:
            if any(token in module for module in modules):
                family = fam
                break
        return {"family": family, "status": "bound_reference", "module": modules[0],
                "note": "textual host binding in " + ",".join(modules[:4])}
    return {"family": "unclassified", "status": "unclassified", "module": "",
            "note": "no textual host binding found; static site only"}


def build_binding_index(roots: list[pathlib.Path]) -> dict[int, list[dict]]:
    index: dict[int, list[dict]] = collections.defaultdict(list)
    skip_names = {"ota_native_bank_bootstrap.tjs", "ota_system_sob_bundles.tjs"}
    pattern = re.compile(r"0x([0-9A-Fa-f]{5,8})")
    for root in roots:
        if not root.is_dir():
            continue
        for path in root.rglob("*.tjs"):
            if path.name in skip_names:
                continue
            try:
                lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
            except OSError:
                continue
            for line_no, line in enumerate(lines, 1):
                for match in pattern.finditer(line):
                    value = int(match.group(1), 16)
                    if 0x400000 <= value <= 0x600000:
                        index[value].append({
                            "module": path.name,
                            "path": str(path),
                            "line": line_no,
                        })
    # Deduplicate per module/line.
    out: dict[int, list[dict]] = {}
    for value, rows in index.items():
        seen = set()
        unique = []
        for row in rows:
            key = (row["path"], row["line"])
            if key in seen:
                continue
            seen.add(key)
            unique.append(row)
        out[value] = unique
    return out


def scan_tob(source_root: pathlib.Path, exporter, inline_ref, bank: list[int],
             manifest: dict) -> dict:
    tob_rows = [row for row in manifest.get("files", [])
                if str(row.get("relative_path", "")).lower().endswith(".tob")]
    by_ref = {row["relative_path"]: row for row in tob_rows}
    files = sorted(path for path in source_root.glob("*.tob"))
    sites = []
    standalone = 0
    parse_errors = []
    seen_refs = set()
    for path in files:
        rel = "OTA-roundtrip/" + path.name
        seen_refs.add(rel)
        data = path.read_bytes()
        try:
            header = exporter.parse_header(data)
        except Exception as exc:
            parse_errors.append({"file": path.name, "error": type(exc).__name__ + ": " + str(exc)})
            continue
        if not header.get("valid"):
            parse_errors.append({"file": path.name, "error": "TOB header invalid"})
            continue
        body = int(header.get("body_offset") or 0)
        i = body
        while i < len(data) - 6:
            if data[i:i + 2] != b"[s":
                i += 1
                continue
            try:
                expr = inline_ref.parse_inline_expression(data, i)
            except Exception:
                i += 1
                continue
            standalone += 1
            code_start = int(expr["code_start"])
            code_size = int(expr["code_size"])
            code = data[code_start:code_start + code_size]
            relocs = {(int(row["group"]), int(row["slot_offset"])): int(row["index"])
                      for row in expr.get("relocations", [])}
            for k in range(0, max(0, code_size - 3), 4):
                if int.from_bytes(code[k:k + 4], "little") != 5:
                    continue
                slot = k + 4
                literal = int.from_bytes(code[slot:slot + 4], "little")
                index = relocs.get((1, slot), literal)
                va = None
                if (1, slot) in relocs and 0 <= index < len(bank):
                    va = bank[index]
                elif 0x400000 <= literal <= 0x600000:
                    va = literal
                elif 0 <= literal < len(bank):
                    va = bank[literal]
                if va is None:
                    continue
                sites.append({
                    "source": "tob",
                    "scene": scene_id(rel),
                    "file": rel,
                    "expression_offset": int(expr["start"]),
                    "op5_code_offset": k,
                    "handler_slot": slot,
                    "handler_index": index,
                    "handler_va": va,
                    "relocated_group1": 1 if (1, slot) in relocs else 0,
                    "confidence": "static_aligned_word",
                })
            i = int(expr["end"])
    return {
        "files": len(files),
        "source_manifest_tob": len(tob_rows),
        "manifest_refs_seen": len(seen_refs),
        "standalone_expressions": standalone,
        "sites": sites,
        "parse_errors": parse_errors,
        "missing_manifest_refs": sorted(set(by_ref) - seen_refs),
    }


def scan_sob(source_root: pathlib.Path, loader, bank: list[int], manifest: dict) -> dict:
    sob_rows = [row for row in manifest.get("files", [])
                if str(row.get("relative_path", "")).lower().endswith(".sob")]
    files = sorted(path for path in source_root.glob("*.sob"))
    sites = []
    declarations = []
    parse_errors = []
    for path in files:
        data = path.read_bytes()
        try:
            container = loader.parse_container(data, path.name)
        except loader.NonContainer:
            declarations.append(path.name)
            continue
        except Exception as exc:
            parse_errors.append({"file": path.name, "error": type(exc).__name__ + ": " + str(exc)})
            continue
        words = container["cells"]
        maps = container["maps"]
        ss = int(container["ss"])
        for k in range(0, max(0, ss - 3), 4):
            if int(words[k // 4]) != 5:
                continue
            slot = k + 4
            kind = "literal"
            index = int(words[k // 4 + 1])
            va = None
            for table in range(5):
                if slot in maps[table]:
                    index = int(maps[table][slot])
                    if table == 1:
                        kind = "group1"
                        if 0 <= index < len(bank):
                            va = bank[index]
                    else:
                        kind = "group%d" % table
                    break
            if kind == "literal":
                if 0x400000 <= index <= 0x600000:
                    va = index
                elif 0 <= index < len(bank):
                    va = bank[index]
            row = {
                "source": "sob",
                "file": path.name,
                "code_offset": k,
                "handler_slot": slot,
                "handler_index": index,
                "handler_va": va,
                "relocation": kind,
                "confidence": "static_aligned_word",
            }
            if va is None:
                row["class"] = "virtual_or_non_native"
            sites.append(row)
    return {
        "files": len(files),
        "source_manifest_sob": len(sob_rows),
        "declaration_only": declarations,
        "sites": sites,
        "parse_errors": parse_errors,
    }


def summarize(sites: list[dict], binding: dict[int, list[dict]]) -> list[dict]:
    grouped: dict[int, list[dict]] = collections.defaultdict(list)
    for site in sites:
        va = site.get("handler_va")
        if isinstance(va, int):
            grouped[va].append(site)
    rows = []
    for va, items in grouped.items():
        meta = classify_va(va, binding)
        tob_items = [item for item in items if item["source"] == "tob"]
        sob_items = [item for item in items if item["source"] == "sob"]
        rows.append({
            "handler_va": va,
            "handler_hex": "0x%08X" % va,
            "family": meta["family"],
            "status": meta["status"],
            "module": meta["module"],
            "note": meta["note"],
            "site_count": len(items),
            "tob_sites": len(tob_items),
            "sob_sites": len(sob_items),
            "tob_files": sorted({item["file"] for item in tob_items}),
            "tob_scenes": sorted({item["scene"] for item in tob_items}),
            "sob_files": sorted({item["file"] for item in sob_items}),
            "binding_hits": binding.get(va, [])[:8],
        })
    rows.sort(key=lambda row: (-row["site_count"], row["handler_va"]))
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="OTA native-call closure (read-only)")
    parser.add_argument("--source-root", default=str(DEFAULT_SOURCE))
    parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    parser.add_argument("--bank", default=str(DEFAULT_BANK))
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--md", default="")
    parser.add_argument("--pe", default=str(DEFAULT_PE) if DEFAULT_PE.is_file() else "")
    parser.add_argument("--binding-root", action="append", default=[])
    args = parser.parse_args(argv)

    source_root = pathlib.Path(args.source_root)
    manifest_path = pathlib.Path(args.manifest)
    bank_path = pathlib.Path(args.bank)
    out_path = pathlib.Path(args.out)
    if not source_root.is_dir():
        raise SystemExit("source root missing: " + str(source_root))
    if not manifest_path.is_file():
        raise SystemExit("manifest missing: " + str(manifest_path))
    if not bank_path.is_file():
        raise SystemExit("bank missing: " + str(bank_path))

    exporter = load_module(TOOLS / "export_r_scene_bundle.py", "ota_closure_exporter")
    inline_ref = load_module(TOOLS / "lucifen_inline_expression_reference.py", "ota_closure_inline")
    loader = load_module(TOOLS / "lucifen_sob_loader.py", "ota_closure_sob")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    bank = read_bank(bank_path)
    binding_roots = [G_OTA, D58_GAME] + [pathlib.Path(p) for p in args.binding_root]
    binding = build_binding_index(binding_roots)

    tob = scan_tob(source_root, exporter, inline_ref, bank, manifest)
    sob = scan_sob(source_root, loader, bank, manifest)
    all_sites = tob["sites"] + [site for site in sob["sites"] if site.get("handler_va")]
    handlers = summarize(all_sites, binding)
    tob_handlers = [row for row in handlers if row["tob_sites"] > 0]
    eyecatch_handlers = [row for row in handlers if "eyecatch.sob" in row["sob_files"]]

    counts = collections.Counter()
    families = collections.Counter()
    statuses = collections.Counter()
    for row in handlers:
        counts[row["status"]] += 1
        families[row["family"]] += 1
        statuses[row["status"]] += 1
    gap_statuses = {"unknown_gap", "partial_typed_gap"}
    application_gaps = [row for row in tob_handlers if row["status"] in gap_statuses]
    eyecatch_gaps = [row for row in eyecatch_handlers if row["status"] in gap_statuses]
    current_gap_ids = {row["handler_va"] for row in application_gaps + eyecatch_gaps}
    declared_family_gaps = [0x42A610, 0x424CD0, 0x42C820, 0x42C840, 0x42C860]
    gaps = [row for row in handlers if row["handler_va"] in current_gap_ids]
    system_inventory_unclassified = [
        row for row in handlers
        if row["status"] == "unclassified" and row["sob_sites"] > 0
        and row["handler_va"] not in current_gap_ids
    ]
    implemented = [row for row in handlers if row["status"].startswith("implemented")]

    pe_info = {"path": args.pe, "exists": bool(args.pe and pathlib.Path(args.pe).is_file())}
    if pe_info["exists"]:
        pe_path = pathlib.Path(args.pe)
        pe_info["sha256"] = sha_file(pe_path)
        pe_info["bytes"] = pe_path.stat().st_size

    result = {
        "schema": "ota-native-call-closure/1",
        "generated_at": __import__("datetime").datetime.now(
            __import__("datetime").timezone(__import__("datetime").timedelta(hours=8))
        ).isoformat(timespec="seconds"),
        "inputs": {
            "source_root": str(source_root),
            "manifest": str(manifest_path),
            "manifest_sha256": sha_file(manifest_path),
            "bank": str(bank_path),
            "bank_sha256": sha_file(bank_path),
            "bank_words": len(bank),
            "binding_roots": [str(path) for path in binding_roots],
            "pe": pe_info,
        },
        "denominators": {
            "tob_files": tob["files"],
            "tob_manifest_files": tob["source_manifest_tob"],
            "tob_standalone_expressions": tob["standalone_expressions"],
            "tob_sites": len(tob["sites"]),
            "tob_files_with_sites": len({site["file"] for site in tob["sites"]}),
            "tob_unique_handlers": len(tob_handlers),
            "tob_scenes_with_sites": len({site["scene"] for site in tob["sites"]}),
            "sob_files": sob["files"],
            "sob_manifest_files": sob["source_manifest_sob"],
            "sob_declaration_only": sob["declaration_only"],
            "sob_native_sites": len([site for site in sob["sites"] if site.get("handler_va")]),
            "sob_non_native_sites": len([site for site in sob["sites"] if not site.get("handler_va")]),
            "sob_unique_handlers": len([row for row in handlers if row["sob_sites"] > 0]),
            "all_unique_handlers": len(handlers),
        },
        "application_closure": {
            "policy": "172 TOB standalone native sites; this is the application-visible set",
            "handlers": tob_handlers,
            "sites": tob["sites"],
        },
        "system_closure": {
            "policy": "15 SOB scripts; aligned opcode-5 words with a group-1 bank relocation or literal handler",
            "eyecatch_handlers": eyecatch_handlers,
            "handlers": [row for row in handlers if row["sob_sites"] > 0],
            "sites": sob["sites"],
        },
        "families": dict(sorted(families.items())),
        "status_summary": dict(sorted(statuses.items())),
        "implemented_handlers": implemented,
        "gaps": gaps,
        "gap_scopes": {
            "application_172": application_gaps,
            "eyecatch_current_representative": eyecatch_gaps,
            "observed_in_current_scope": sorted(row["handler_hex"] for row in application_gaps + eyecatch_gaps),
            "current_module_gap_count": len(current_gap_ids),
            "declared_family_gap_count": len(declared_family_gaps),
            "declared_family_gaps": ["0x%08X" % va for va in declared_family_gaps],
            "declared_but_not_observed_in_172_or_eyecatch": [
                "0x%08X" % va for va in declared_family_gaps if va not in current_gap_ids],
            "system_inventory_outside_current_module": {
                "count": len(system_inventory_unclassified),
                "policy": "inventory only; no textual host binding found; not claimed as pass or as current-module gap",
                "handlers": system_inventory_unclassified,
            },
        },
        "parse_errors": {
            "tob": tob["parse_errors"],
            "sob": sob["parse_errors"],
            "tob_missing_manifest_refs": tob["missing_manifest_refs"],
        },
        "claims": {
            "static_only": True,
            "runtime_executed": False,
            "control_flow_reachability": "not claimed; aligned opcode scan",
            "unknown_returns_are_not_zero": True,
            "tob_standalone_matches_manifest": tob["standalone_expressions"] == int(
                manifest.get("counts", {}).get("standalone_expression_total", -1)),
            "tob_files_match_manifest": tob["files"] == int(
                manifest.get("counts", {}).get("tob_candidate_count", -1)),
            "source_files_read_only": True,
        },
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8", newline="\n")

    md_path = pathlib.Path(args.md) if args.md else out_path.with_suffix(".md")
    lines = [
        "# OTA native-call closure",
        "",
        "- Schema: `ota-native-call-closure/1`",
        "- 172 TOB: %d files, %d standalone expressions, %d opcode-5 sites, %d files with sites, %d unique handlers."
        % (tob["files"], tob["standalone_expressions"], len(tob["sites"]),
           result["denominators"]["tob_files_with_sites"], len(tob_handlers)),
        "- 15 SOB: %d containers, %d native sites, %d unique handlers (plus %d declaration-only)."
        % (sob["files"], result["denominators"]["sob_native_sites"],
           result["denominators"]["sob_unique_handlers"], len(sob["declaration_only"])),
        "- Static scan only; no runtime/control-flow reachability claim.",
        "",
        "## 172 application closure",
        "",
        "| handler | family | status | module | sites | files | scenes |",
        "| --- | --- | --- | --- | ---: | ---: | ---: |",
    ]
    for row in tob_handlers:
        lines.append("| `%s` | %s | %s | %s | %d | %d | %d |" % (
            row["handler_hex"], row["family"], row["status"], row["module"],
            row["tob_sites"], len(row["tob_files"]), len(row["tob_scenes"])))
    lines += ["", "## eyecatch system closure", "",
              "| handler | family | status | module | sites |",
              "| --- | --- | --- | --- | ---: |"]
    for row in eyecatch_handlers:
        lines.append("| `%s` | %s | %s | %s | %d |" % (
            row["handler_hex"], row["family"], row["status"], row["module"], row["sob_sites"]))
    lines += ["", "## current-module gaps", ""]
    for row in gaps:
        lines.append("- `%s` %s: %s (%d TOB sites, %d SOB sites)" % (
            row["handler_hex"], row["family"], row["note"], row["tob_sites"], row["sob_sites"]))
    lines += ["", "- System inventory outside the current module: %d handlers with no textual host binding; inventory only, not claimed."
              % len(system_inventory_unclassified)]
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    print(json.dumps({
        "out": str(out_path),
        "out_sha256": sha_file(out_path),
        "md": str(md_path),
        "tob_files": tob["files"],
        "tob_standalone": tob["standalone_expressions"],
        "tob_sites": len(tob["sites"]),
        "tob_handlers": len(tob_handlers),
        "sob_files": sob["files"],
        "sob_native_sites": result["denominators"]["sob_native_sites"],
        "sob_handlers": result["denominators"]["sob_unique_handlers"],
        "status": result["status_summary"],
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
