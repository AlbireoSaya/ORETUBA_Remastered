#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Run the OT operand classification batch over the frozen source_ir.

Consumes the existing ``instructions.jsonl`` (no full IR re-export) and the
existing OT module index / source manifest.  Writes a complete per-operand
classification, a remaining-unknown list, the capability delta and proof files.

Example:
  python -X utf8 -B run_ot_operand_batch.py \
    --instructions <ir-final-01>/instructions.jsonl \
    --ir-manifest <ir-final-01>/manifest.json \
    --module-index <module_index.json> \
    --source-manifest <source_manifest.json> \
    --source-root <OT-roundtrip> \
    --out <new output dir>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

SEMANTICS = Path(__file__).resolve().parents[1] / "原作语义"
sys.path.insert(0, str(SEMANTICS))

import source_ir_operand_classification as opclass  # noqa: E402

SCHEMA = "apeiria.ot-operand-batch/1"
RESOLVED = "resolved_static"
REMAINING = {"remaining_dynamic", "unchanged_known", "unsupported"}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_json(path: Path):
    with path.open("r", encoding="utf-8") as stream:
        return json.load(stream)


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8", newline="\n")


def write_jsonl(path: Path, rows) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True,
                                    separators=(",", ":")) + "\n")
            count += 1
    return count


def collect_call_roots(instructions: Path):
    """First pass: CALL targets per module (same roots as source_ir.link)."""
    roots = defaultdict(set)
    with instructions.open("r", encoding="utf-8") as stream:
        for line in stream:
            if '"op":4' not in line:
                continue
            row = json.loads(line)
            if row.get("op") != 4:
                continue
            target = (row.get("call") or {}).get("target") or {}
            module = target.get("module")
            offset = target.get("codeoffset")
            if isinstance(module, str) and isinstance(offset, int):
                roots[module].add(offset)
    return {k: sorted(v) for k, v in roots.items()}


def load_roles(module_index_path: Path):
    index = read_json(module_index_path)
    roles = {}
    for module, row in index.get("modules", {}).items():
        roles[module] = {
            "role": row.get("role", "unknown"),
            "sha256": row.get("sha256"),
            "unknown_operands": int(row.get("unknown_operands") or 0),
        }
    return index, roles


def load_manifest(ir_manifest_path: Path):
    manifest = read_json(ir_manifest_path)
    files = {}
    for entry in manifest.get("files", []):
        module = entry.get("module")
        if not module:
            continue
        files[module] = {
            "source_path": entry.get("source_path"),
            "header_bytes": int(entry.get("header_bytes") or 0),
            "data_bytes": entry.get("data_bytes"),
            "sha256": entry.get("sha256"),
            "status": entry.get("status"),
            "bytes": entry.get("bytes"),
        }
    return manifest, files


def verify_sources(files, source_manifest_path: Path, source_root: Path):
    source_manifest = read_json(source_manifest_path)
    declared = {}
    for entry in source_manifest.get("code_containers", []):
        module = entry.get("module")
        ref = entry.get("source_ref") or {}
        declared[module] = {
            "sha256": ref.get("sha256"),
            "path": ref.get("path"),
            "container_header": (entry.get("container") or {}).get("header_bytes"),
        }
    for entry in source_manifest.get("declarations", []) or []:
        module = entry.get("module")
        ref = entry.get("source_ref") or {}
        declared[module] = {
            "sha256": ref.get("sha256"),
            "path": ref.get("path"),
            "container_header": None,
        }

    cache = {}
    sha_ok = 0
    declared_ok = 0
    root_compare = {"checked": 0, "identical": 0, "different": []}
    source_root = source_root.resolve()
    for module, entry in sorted(files.items()):
        source_path = Path(entry["source_path"])
        data = source_path.read_bytes()
        cache[module] = data
        digest = hashlib.sha256(data).hexdigest()
        if digest == entry["sha256"]:
            sha_ok += 1
        if module in declared and declared[module].get("sha256"):
            if declared[module]["sha256"] == digest:
                declared_ok += 1
        other = source_root / module
        if other.is_file():
            root_compare["checked"] += 1
            if hashlib.sha256(other.read_bytes()).hexdigest() == digest:
                root_compare["identical"] += 1
            else:
                root_compare["different"].append(module)
    return {
        "files": len(files),
        "code_containers": sum(1 for e in files.values() if e.get("status") == "container_decoded"),
        "ir_manifest_sha256_match": sha_ok,
        "source_manifest_sha256_match": declared_ok,
        "source_root": str(source_root),
        "source_root_compare": root_compare,
        "all_sha_match": sha_ok == len(files),
    }, cache


def verify_operand_bytes(rows, files, cache):
    checked = 0
    bad = []
    for row in rows:
        module = row["module"]
        entry = files.get(module)
        if not entry or module not in cache:
            bad.append({"module": module, "reason": "manifest_or_source_missing"})
            continue
        offset = entry["header_bytes"] + int(row["operand_codeoffset"])
        data = cache[module]
        if offset < 0 or offset + 4 > len(data):
            bad.append({"module": module, "offset": offset, "reason": "out_of_range"})
            continue
        raw = int.from_bytes(data[offset:offset + 4], "little")
        if raw != (int(row["raw"]) & 0xFFFFFFFF):
            bad.append({"module": module, "offset": offset, "raw": raw,
                        "row_raw": row["raw"]})
            continue
        checked += 1
    return {"checked": checked, "bad": bad, "all_match": not bad}


def aggregate(module_results, roles):
    by_class = Counter()
    by_resolution = Counter()
    by_role_class = Counter()
    by_op_pos = Counter()
    by_root = Counter()
    by_role_root = Counter()
    pointer_offsets = []
    by_module = {}
    for result in module_results:
        module = result["module"]
        role = result["role"]
        row = {
            "module": module,
            "role": role,
            "instruction_count": result["instruction_count"],
            "reachable_instruction_count": result["reachable_instruction_count"],
            "unreachable_instruction_count": result["unreachable_instruction_count"],
            "operator_total": len(result["operands"]),
            "folded_jz": result["folded_jz_count"],
            "dynamic_jz": result["dynamic_jz_count"],
            "total_jz": result["total_jz"],
            "by_classification": {},
            "by_resolution": {},
        }
        local_class = Counter()
        local_res = Counter()
        for operand in result["operands"]:
            local_class[operand["classification"]] += 1
            local_res[operand["resolution"]] += 1
            by_class[operand["classification"]] += 1
            by_resolution[operand["resolution"]] += 1
            by_role_class[(role, operand["classification"])] += 1
            by_op_pos[(operand["op"], operand["operand_index"], operand["classification"])] += 1
            if operand["classification"] == "dynamic_local_store":
                root = (operand.get("store") or {}).get("root") or {}
                kind = root.get("kind") or "unknown"
                by_root[kind] += 1
                by_role_root[(role, kind)] += 1
            if operand["classification"] == "resolved_module_buffer_pointer":
                pointer_offsets.append(operand.get("buffer_offset"))
        row["by_classification"] = dict(sorted(local_class.items()))
        row["by_resolution"] = dict(sorted(local_res.items()))
        by_module[module] = row
    offsets = sorted(x for x in pointer_offsets if isinstance(x, int))
    return {
        "by_classification": dict(sorted(by_class.items())),
        "by_resolution": dict(sorted(by_resolution.items())),
        "by_role_classification": {f"{r}:{c}": v for (r, c), v in sorted(by_role_class.items())},
        "by_op_pos_classification": {f"{o}:{p}:{c}": v for (o, p, c), v in sorted(by_op_pos.items())},
        "dynamic_roots": dict(sorted(by_root.items())),
        "dynamic_roots_by_role": {f"{r}:{k}": v for (r, k), v in sorted(by_role_root.items())},
        "module_buffer_pointer_offsets": {
            "count": len(offsets),
            "distinct": len(set(offsets)),
            "min": offsets[0] if offsets else None,
            "max": offsets[-1] if offsets else None,
            "top": Counter(offsets).most_common(10),
        },
        "by_module": by_module,
    }


def scene_metrics(module_results, roles):
    before_by_module = {m: r["unknown_operands"] for m, r in roles.items()}
    after_by_module = {}
    for result in module_results:
        after_by_module[result["module"]] = sum(
            1 for operand in result["operands"] if operand["resolution"] != RESOLVED)
    story = {}
    for module, info in roles.items():
        if info["role"] != "scene":
            continue
        before = before_by_module.get(module, 0)
        after = after_by_module.get(module, 0)
        story[module] = {
            "before_unknown": before,
            "after_unknown": after,
            "resolved_static": before - after,
            "affected_before": before > 0,
            "affected_after": after > 0,
            "cleared": before > 0 and after == 0,
        }
    totals = {
        "story_scenes": len(story),
        "story_unknown_before": sum(v["before_unknown"] for v in story.values()),
        "story_unknown_after": sum(v["after_unknown"] for v in story.values()),
        "story_resolved_static": sum(v["resolved_static"] for v in story.values()),
        "affected_scenes_before": sum(1 for v in story.values() if v["affected_before"]),
        "affected_scenes_after": sum(1 for v in story.values() if v["affected_after"]),
        "cleared_scenes": sum(1 for v in story.values() if v["cleared"]),
    }
    story_resolved = Counter()
    story_roots = Counter()
    for result in module_results:
        if result["role"] != "scene":
            continue
        for operand in result["operands"]:
            if operand["resolution"] == RESOLVED:
                story_resolved[operand["classification"]] += 1
            elif operand["classification"] == "dynamic_local_store":
                root = (operand.get("store") or {}).get("root") or {}
                story_roots[root.get("kind") or "unknown"] += 1
    totals["story_resolved_by_kind"] = dict(sorted(story_resolved.items()))
    totals["story_dynamic_roots"] = dict(sorted(story_roots.items()))
    return totals, story


def role_metrics(module_results, roles):
    out = {}
    for role in ("scene", "system", "library"):
        before = sum(info["unknown_operands"] for info in roles.values() if info["role"] == role)
        after = 0
        resolved = 0
        for result in module_results:
            if result["role"] != role:
                continue
            for operand in result["operands"]:
                if operand["resolution"] == RESOLVED:
                    resolved += 1
                else:
                    after += 1
        out[role] = {"before_unknown": before, "after_unknown": after,
                     "resolved_static": resolved}
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--instructions", type=Path, required=True)
    parser.add_argument("--ir-manifest", type=Path, required=True)
    parser.add_argument("--module-index", type=Path, required=True)
    parser.add_argument("--source-manifest", type=Path, required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--expect-unknown", type=int, default=6860)
    parser.add_argument("--run-id", default=None)
    args = parser.parse_args()

    started = time.time()
    out = args.out
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"output directory already exists and is not empty: {out}")
    out.mkdir(parents=True, exist_ok=True)
    run_id = args.run_id or out.name
    log_lines = [f"run_id={run_id}", f"started={time.strftime('%Y-%m-%dT%H:%M:%S%z')}"]

    print("[1/6] loading module index / IR manifest", flush=True)
    module_index, roles = load_roles(args.module_index)
    ir_manifest, files = load_manifest(args.ir_manifest)

    print("[2/6] verifying source file hashes", flush=True)
    source_verify, source_cache = verify_sources(files, args.source_manifest, args.source_root)
    if not source_verify["all_sha_match"]:
        raise SystemExit("source file SHA mismatch against the frozen IR manifest")
    log_lines.append(f"source_files={source_verify['files']} sha_match={source_verify['ir_manifest_sha256_match']}")

    print("[3/6] collecting CALL roots", flush=True)
    call_roots = collect_call_roots(args.instructions)
    log_lines.append(f"call_root_modules={len(call_roots)}")

    print("[4/6] streaming instructions and classifying", flush=True)
    module_results = []
    all_rows = []
    current_module = None
    current_items = []

    def flush_module(module, items):
        if not module:
            return
        role = (roles.get(module) or {}).get("role", "unknown")
        data_bytes = (files.get(module) or {}).get("data_bytes")
        result = opclass.classify_module(module, items, call_roots.get(module, ()), role,
                                         module_data_bytes=data_bytes)
        module_results.append(result)
        all_rows.extend(result["operands"])

    with args.instructions.open("r", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            module = row.get("module")
            if module != current_module:
                flush_module(current_module, current_items)
                current_module, current_items = module, []
            current_items.append(row)
    flush_module(current_module, current_items)

    if len(all_rows) != args.expect_unknown:
        raise SystemExit(f"unknown denominator mismatch: got {len(all_rows)}, expected {args.expect_unknown}")
    if len(module_results) != 412:
        raise SystemExit(f"module denominator mismatch: got {len(module_results)}, expected 412")
    log_lines.append(f"modules={len(module_results)} operands={len(all_rows)}")

    print("[5/6] verifying operand raw bytes against the source files", flush=True)
    byte_verify = verify_operand_bytes(all_rows, files, source_cache)
    if not byte_verify["all_match"]:
        raise SystemExit(f"operand raw byte mismatch: {byte_verify['bad'][:5]}")
    log_lines.append(f"operand_bytes_checked={byte_verify['checked']} all_match=true")

    bad_pointers = [
        row for row in all_rows
        if row["classification"] == "resolved_module_buffer_pointer"
        and not row.get("in_buffer_range")
    ]
    if bad_pointers:
        raise SystemExit(f"module-buffer pointer out of range: {bad_pointers[:5]}")
    pointer_check = {
        "count": sum(1 for row in all_rows
                     if row["classification"] == "resolved_module_buffer_pointer"),
        "all_in_buffer_range": not bad_pointers,
    }
    log_lines.append(f"module_buffer_pointers={pointer_check['count']} all_in_range=true")

    all_rows.sort(key=lambda r: (r["module"], r["codeoffset"], r["operand_index"]))
    write_jsonl(out / "complete_classification.jsonl", all_rows)
    write_jsonl(out / "proof" / "folded_jz.jsonl",
                (row for result in module_results for row in result["folded_jz"]))
    write_json(out / "proof" / "source_verify.json",
               {"source": source_verify, "operand_bytes": byte_verify})

    print("[6/6] aggregating outputs", flush=True)
    agg = aggregate(module_results, roles)
    scene_totals, scene_rows = scene_metrics(module_results, roles)
    role_totals = role_metrics(module_results, roles)
    before_total = sum(info["unknown_operands"] for info in roles.values())
    after_total = sum(1 for row in all_rows if row["resolution"] != RESOLVED)
    resolved_total = sum(1 for row in all_rows if row["resolution"] == RESOLVED)
    remaining_dynamic = sum(1 for row in all_rows if row["resolution"] == "remaining_dynamic")
    unchanged_known = sum(1 for row in all_rows if row["resolution"] == "unchanged_known")
    unsupported = sum(1 for row in all_rows if row["resolution"] == "unsupported")
    constant_local = sum(1 for row in all_rows if row["classification"] == "constant_local_store")
    unreachable = sum(1 for row in all_rows if row["classification"] == "statically_unreachable")
    pointer_resolved = sum(1 for row in all_rows if row["classification"] == "resolved_module_buffer_pointer")
    resolved_by_kind = {
        "statically_unreachable": unreachable,
        "resolved_module_buffer_pointer": pointer_resolved,
        "constant_local_store": constant_local,
    }

    summary = {
        "schema": SCHEMA,
        "run_id": run_id,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "source": "OT",
        "denominators": {
            "modules": len(module_results),
            "story_scenes": scene_totals["story_scenes"],
            "system_modules": sum(1 for i in roles.values() if i["role"] == "system"),
            "library_modules": sum(1 for i in roles.values() if i["role"] == "library"),
            "instructions": sum(r["instruction_count"] for r in module_results),
            "unknown_operands": len(all_rows),
        },
        "classification": agg["by_classification"],
        "resolution": agg["by_resolution"],
        "before": {
            "unknown_operands": before_total,
            "story_unknown_operands": scene_totals["story_unknown_before"],
            "affected_scenes": scene_totals["affected_scenes_before"],
        },
        "after": {
            "resolved_static": resolved_total,
            "resolved_by_kind": resolved_by_kind,
            "resolved_breakdown": {
                "statically_unreachable_reclassified": unreachable,
                "resolved_module_buffer_pointer_new": pointer_resolved,
                "constant_local_store": constant_local,
            },
            "remaining_dynamic": remaining_dynamic,
            "unchanged_known": unchanged_known,
            "unsupported": unsupported,
            "unknown_operands": after_total,
            "story_unknown_operands": scene_totals["story_unknown_after"],
            "affected_scenes": scene_totals["affected_scenes_after"],
            "cleared_scenes": scene_totals["cleared_scenes"],
        },
        "breakdown": {
            "resolved_by_kind": resolved_by_kind,
            "dynamic_roots": agg["dynamic_roots"],
            "dynamic_roots_by_role": agg["dynamic_roots_by_role"],
            "module_buffer_pointer_offsets": agg["module_buffer_pointer_offsets"],
            "story_resolved_by_kind": scene_totals["story_resolved_by_kind"],
            "story_dynamic_roots": scene_totals["story_dynamic_roots"],
            "by_role": role_totals,
            "by_role_classification": agg["by_role_classification"],
            "by_op_pos_classification": agg["by_op_pos_classification"],
            "scenes": scene_rows,
        },
        "boundary": [
            "static classification only; no scene was run",
            "statically_unreachable is a constant-branch-pruned CFG result, not runtime proof",
            "dynamic remains unknown; no target value was inferred",
            "null jump-table entries are unchanged-known",
            "table-2 named-symbol relocations are known relocations but unsupported as R operands",
        ],
    }
    write_json(out / "summary.json", summary)

    remaining_rows = [row for row in all_rows if row["resolution"] != RESOLVED]
    remaining = {
        "schema": SCHEMA,
        "run_id": run_id,
        "counts": {
            "total": len(remaining_rows),
            "remaining_dynamic": remaining_dynamic,
            "unchanged_known": unchanged_known,
            "unsupported": unsupported,
        },
        "by_module": {
            module: sum(1 for row in remaining_rows if row["module"] == module)
            for module in sorted({row["module"] for row in remaining_rows})
        },
        "rows": remaining_rows,
        "note": "Dynamic entries are not inferred; null entries are documented; "
                "table-2 entries are a known named-symbol space outside the R spec.",
    }
    write_json(out / "remaining_unknown.json", remaining)

    delta = {
        "schema": "apeiria.capability-delta/1",
        "version": "OT",
        "root_cause": "static_operand_unknown",
        "source": {
            "instructions": str(args.instructions),
            "instructions_sha256": sha256_file(args.instructions),
            "instructions_bytes": args.instructions.stat().st_size,
            "module_index": str(args.module_index),
            "module_index_sha256": sha256_file(args.module_index),
            "ir_manifest": str(args.ir_manifest),
            "ir_manifest_sha256": sha256_file(args.ir_manifest),
            "source_manifest": str(args.source_manifest),
            "source_manifest_sha256": sha256_file(args.source_manifest),
        },
        "before": {
            "unknown_operands": before_total,
            "story_unknown_operands": scene_totals["story_unknown_before"],
            "affected_scenes": scene_totals["affected_scenes_before"],
            "by_role": {role: role_totals[role]["before_unknown"]
                        for role in ("scene", "system", "library")},
        },
        "after": {
            "resolved_static": resolved_total,
            "resolved_by_kind": resolved_by_kind,
            "resolved_breakdown": {
                "statically_unreachable_reclassified": unreachable,
                "resolved_module_buffer_pointer_new": pointer_resolved,
                "constant_local_store": constant_local,
            },
            "resolved_breakdown_note": "The static_unreachable operands were already marked "
                                        "static_unreachable by the frozen IR reachability bucket; "
                                        "the readiness report counted them as unknown. "
                                        "resolved_module_buffer_pointer is the newly derived static resolution.",
            "remaining_dynamic": remaining_dynamic,
            "dynamic_roots": agg["dynamic_roots"],
            "story_dynamic_roots": scene_totals["story_dynamic_roots"],
            "module_buffer_pointer_offsets": agg["module_buffer_pointer_offsets"],
            "unchanged_known": unchanged_known,
            "unsupported": unsupported,
            "unknown_operands": after_total,
            "story_unknown_operands": scene_totals["story_unknown_after"],
            "affected_scenes": scene_totals["affected_scenes_after"],
            "cleared_scenes": scene_totals["cleared_scenes"],
            "by_role": {role: role_totals[role]["after_unknown"]
                        for role in ("scene", "system", "library")},
        },
        "delta": {
            "unknown_operands_reduced": before_total - after_total,
            "story_unknown_operands_reduced": scene_totals["story_unknown_before"] - scene_totals["story_unknown_after"],
            "affected_scenes_reduced": scene_totals["affected_scenes_before"] - scene_totals["affected_scenes_after"],
        },
        "classification_contract": {
            "schema": opclass.SCHEMA,
            "classifications": {
                "constant_local_store": "resolved_static",
                "resolved_module_buffer_pointer": "resolved_static",
                "dynamic_local_store": "remaining_dynamic",
                "statically_unreachable": "resolved_static",
                "null_jump_table_entry": "unchanged_known",
                "named_symbol_relocation": "unsupported",
                "unresolved_no_local_store": "remaining_dynamic",
            },
            "pointer_semantics": "resolved_module_buffer_pointer.value is a module-buffer "
                                 "offset; the runtime address is module_base + offset. "
                                 "It is not an absolute process address.",
        },
        "boundary": summary["boundary"],
    }
    write_json(out / "capability-delta.json", delta)

    proof = {
        "schema": SCHEMA,
        "run_id": run_id,
        "generated_at": summary["generated_at"],
        "inputs": delta["source"],
        "scope": {
            "source_version": "OT",
            "source_files": 413,
            "code_containers": 412,
            "declarations": 1,
            "story_scenes": 388,
            "system_modules": 23,
            "library_modules": 1,
            "instructions": summary["denominators"]["instructions"],
            "unknown_operands": len(all_rows),
        },
        "reconciliation": {
            "ir_unknown_operands": len(all_rows),
            "module_index_unknown_operands": before_total,
            "reported_unknown_operands": args.expect_unknown,
            "all_equal": len(all_rows) == before_total == args.expect_unknown,
            "per_module_equal": all(
                agg["by_module"].get(module, {}).get("operator_total", 0)
                == info["unknown_operands"]
                for module, info in roles.items()
            ),
        },
        "reachability": {
            "roots": "0 for non-library; all CALL targets for func_lib.sob",
            "jz_total": sum(r["total_jz"] for r in module_results),
            "jz_folded_constant": sum(r["folded_jz_count"] for r in module_results),
            "jz_dynamic": sum(r["dynamic_jz_count"] for r in module_results),
            "reachable_instructions": sum(r["reachable_instruction_count"] for r in module_results),
            "unreachable_instructions": sum(r["unreachable_instruction_count"] for r in module_results),
        },
        "source_verification": source_verify,
        "operand_byte_verification": byte_verify,
        "pointer_offset_check": pointer_check,
        "limitations": [
            "No game, GUI, RNI or ffmpeg was started.",
            "No runtime receipt is claimed; the 388/after scene counts are static.",
            "Constant-branch pruning models direct module-buffer operand-word stores; "
            "double-indirect stores are not used to fold a condition.",
            "A folded JZ condition is accepted only when its condition word has a "
            "local constant store with untainted operands, or is a never-written immediate.",
            "Native handlers can mutate memory; address-taken operand words are not "
            "treated as immediates.",
        ],
    }
    write_json(out / "proof" / "proof.json", proof)

    metadata = {
        "schema": opclass.SCHEMA,
        "batch_schema": SCHEMA,
        "version": opclass.VERSION,
        "run_id": run_id,
        "generated_at": summary["generated_at"],
        "role": "derived operand classification; raw source_ir layer unchanged",
        "source_ir": str(SEMANTICS / "source_ir.py"),
        "classifier": str(SEMANTICS / "source_ir_operand_classification.py"),
        "inputs": delta["source"],
        "outputs": {
            "complete_classification": "complete_classification.jsonl",
            "remaining_unknown": "remaining_unknown.json",
            "capability_delta": "capability-delta.json",
            "summary": "summary.json",
            "proof": "proof/proof.json",
            "folded_jz": "proof/folded_jz.jsonl",
        },
        "contract": {
            "operand_row_key": ["module", "codeoffset", "operand_index"],
            "raw_fields_preserved": ["module_sha256", "codeoffset", "fileoffset",
                                     "operand_codeoffset", "raw", "relocations"],
            "resolution_buckets": ["resolved_static", "remaining_dynamic",
                                   "unchanged_known", "unsupported"],
        },
    }
    write_json(out / "metadata.json", metadata)

    indexdelta = {
        "schema": "apeiria.indexdelta/1",
        "version": "OT",
        "root_cause": "static_operand_unknown",
        "run_id": run_id,
        "generated_at": summary["generated_at"],
        "consume": {
            "replace_field": "OT.root_causes[static_operand_unknown].counts.OT",
            "before": delta["before"],
            "after": delta["after"],
            "delta": delta["delta"],
            "source_delta": "capability-delta.json",
            "per_operand": "complete_classification.jsonl",
            "remaining": "remaining_unknown.json",
        },
        "not_claimed": ["runtime pass", "scene completion", "AV pass", "native handler coverage"],
    }
    write_json(out / "indexdelta.json", indexdelta)

    files_for_freeze = [
        "complete_classification.jsonl", "remaining_unknown.json",
        "capability-delta.json", "summary.json", "metadata.json",
        "indexdelta.json", "proof/proof.json", "proof/source_verify.json",
        "proof/folded_jz.jsonl",
    ]
    freeze = {
        "schema": "apeiria.freeze/1",
        "run_id": run_id,
        "generated_at": summary["generated_at"],
        "files": {
            name: {
                "bytes": (out / name).stat().st_size,
                "sha256": sha256_file(out / name),
            }
            for name in files_for_freeze
        },
    }
    write_json(out / "freeze.json", freeze)

    finished = time.time()
    receipt = {
        "schema": "apeiria.receipt/1",
        "run_id": run_id,
        "command": " ".join(sys.argv),
        "started_at": summary["generated_at"],
        "elapsed_seconds": round(finished - started, 3),
        "exit_code": 0,
        "counts": {
            "modules": len(module_results),
            "instructions": summary["denominators"]["instructions"],
            "unknown_operands": len(all_rows),
            "resolved_static": resolved_total,
            "remaining_dynamic": remaining_dynamic,
            "unchanged_known": unchanged_known,
            "unsupported": unsupported,
        },
        "checks": {
            "unknown_denominator": len(all_rows) == args.expect_unknown,
            "module_denominator": len(module_results) == 412,
            "source_sha": source_verify["all_sha_match"],
            "operand_bytes": byte_verify["all_match"],
            "pointer_offsets": pointer_check["all_in_buffer_range"],
            "per_module_reconciliation": proof["reconciliation"]["per_module_equal"],
        },
        "outputs": str(out),
    }
    write_json(out / "receipt.json", receipt)

    log_lines.append(f"resolved_static={resolved_total} remaining_dynamic={remaining_dynamic} "
                     f"unchanged_known={unchanged_known} unsupported={unsupported}")
    log_lines.append(f"story_unknown_before={scene_totals['story_unknown_before']} "
                     f"story_unknown_after={scene_totals['story_unknown_after']} "
                     f"affected_before={scene_totals['affected_scenes_before']} "
                     f"affected_after={scene_totals['affected_scenes_after']}")
    log_lines.append(f"elapsed_seconds={round(finished - started, 3)}")
    (out / "运行日志.txt").write_text("\n".join(log_lines) + "\n", encoding="utf-8", newline="\n")

    print(json.dumps({
        "run_id": run_id,
        "unknown_operands": len(all_rows),
        "resolved_static": resolved_total,
        "remaining_dynamic": remaining_dynamic,
        "unchanged_known": unchanged_known,
        "unsupported": unsupported,
        "story_unknown_before": scene_totals["story_unknown_before"],
        "story_unknown_after": scene_totals["story_unknown_after"],
        "affected_scenes_before": scene_totals["affected_scenes_before"],
        "affected_scenes_after": scene_totals["affected_scenes_after"],
        "cleared_scenes": scene_totals["cleared_scenes"],
        "out": str(out),
        "elapsed_seconds": round(finished - started, 3),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
