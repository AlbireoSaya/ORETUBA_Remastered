#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Complete an R VM module manifest with existing formal r_vm_*.tjs modules.

The tool is a manifest adapter, not an instruction implementation:

* it reads one existing module manifest;
* it scans the formal R directory for r_vm_*.tjs and r_u32.tjs;
* it excludes fixture/test/verify files;
* it adds only targets absent from entries and/or load_order;
* it keeps every original field, entry, load_order item and their order;
* new VM implementation modules are inserted before their aggregate dispatcher
  when that dispatcher is already present, otherwise after r_u32.tjs.

It never copies, edits or executes TJS sources.  It writes only --output and
--report (and, in --selfcheck mode, an ephemeral case directory under
--selfcheck-dir).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import time
import uuid
from pathlib import Path


TOOL_VERSION = "1.0.0"
EXCLUDE_TOKENS = frozenset({"fixture", "test", "tests", "verify", "verification"})
EXPECTED_MEM_OPS = (27, 28, 29, 33, 34, 35, 36, 37, 38, 39)

MEM_RE = re.compile(r"^r_vm_mem_(\d+)\.tjs$", re.IGNORECASE)
CTRL_RE = re.compile(r"^r_vm_ctrl_(\d+)\.tjs$", re.IGNORECASE)
DIV_RE = re.compile(r"^r_vm_div_(\d+)\.tjs$", re.IGNORECASE)
VALUE_EXTRA_RE = re.compile(r"^r_value_extra_.+\.tjs$", re.IGNORECASE)
FIXTURE_RE = re.compile(r"^r_vm_native_dispatch_.*_fixture\.tjs$", re.IGNORECASE)


class ToolError(Exception):
    pass


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_manifest(path: Path):
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise ToolError("cannot read input manifest: %s" % exc)
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ToolError("input manifest is not valid UTF-8: %s" % exc)
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ToolError("input manifest is not valid JSON: %s" % exc)
    if not isinstance(data, dict):
        raise ToolError("input manifest root must be an object")
    if not isinstance(data.get("entries"), list):
        raise ToolError("input manifest.entries must be an array")
    if not isinstance(data.get("load_order"), list):
        raise ToolError("input manifest.load_order must be an array")
    return data, hashlib.sha256(raw).hexdigest()


def write_json(path: Path, value, force: bool = False) -> None:
    if path.exists() and not force:
        raise ToolError("refusing to overwrite existing file without --force: %s" % path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(value, ensure_ascii=False, indent=2) + "\n"
    with path.open("w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def target_name(raw) -> str:
    if not isinstance(raw, str):
        return ""
    text = raw.strip().replace("\\", "/")
    if not text:
        return ""
    return text.rstrip("/").split("/")[-1]


def entry_name(entry) -> str:
    if not isinstance(entry, dict):
        return ""
    name = target_name(entry.get("target"))
    if name:
        return name
    return target_name(entry.get("source"))


def natural_key(text: str):
    parts = re.split(r"(\d+)", text.lower())
    return tuple(int(p) if p.isdigit() else p for p in parts)


def discover_formal_modules(module_dir: Path):
    if not module_dir.is_dir():
        raise ToolError("--module-dir is not a directory: %s" % module_dir)
    formal = []
    excluded = []
    for p in sorted(module_dir.iterdir(), key=lambda q: natural_key(q.name)):
        if not p.is_file():
            continue
        name = p.name
        low = name.lower()
        if not low.endswith(".tjs"):
            continue
        if low == "r_u32.tjs":
            formal.append((p, "r_u32"))
            continue
        if not low.startswith("r_vm_"):
            continue
        stem = low[:-4]
        tokens = set(t for t in re.split(r"[_\-.]+", stem) if t)
        bad = sorted(tokens & EXCLUDE_TOKENS)
        if bad:
            excluded.append({"target": name, "reason": "excluded_token:" + ",".join(bad)})
            continue
        formal.append((p, "r_vm"))
    return formal, excluded


def dispatcher_for(name: str) -> str:
    low = name.lower()
    if MEM_RE.match(low):
        return "r_vm_extra_memory.tjs"
    if CTRL_RE.match(low):
        return "r_vm_extra_control.tjs"
    if DIV_RE.match(low):
        return "r_vm_extra_division.tjs"
    if low == "r_vm_extra_operands.tjs":
        return "r_vm_extra_value.tjs"
    if VALUE_EXTRA_RE.match(low):
        return "r_vm_extra_value.tjs"
    return ""


def addition_sort_key(name: str):
    low = name.lower()
    m = MEM_RE.match(low)
    if m:
        return (10, int(m.group(1)), natural_key(low))
    m = CTRL_RE.match(low)
    if m:
        return (11, int(m.group(1)), natural_key(low))
    m = DIV_RE.match(low)
    if m:
        return (12, int(m.group(1)), natural_key(low))
    if low == "r_vm_extra_operands.tjs":
        return (20, 0, natural_key(low))
    if VALUE_EXTRA_RE.match(low):
        return (21, 0, natural_key(low))
    if low in ("r_vm_extra_udiv.tjs", "r_vm_extra_idiv.tjs"):
        return (22, 0, natural_key(low))
    if low == "r_vm_extra_memory.tjs":
        return (30, 0, natural_key(low))
    if low == "r_vm_extra_control.tjs":
        return (31, 0, natural_key(low))
    if low == "r_vm_extra_division.tjs":
        return (32, 0, natural_key(low))
    if low == "r_vm_extra_value.tjs":
        return (33, 0, natural_key(low))
    if low == "r_u32.tjs":
        return (-10, 0, natural_key(low))
    return (40, 0, natural_key(low))


def inject_additions(original, additions, name_of, payload_of):
    """Return a new list with additions inserted before their dispatcher."""
    index_by_name = {}
    for i, item in enumerate(original):
        name = name_of(item)
        if name and name.lower() not in index_by_name:
            index_by_name[name.lower()] = i

    groups = {}
    head = []
    for add in additions:
        anchor = dispatcher_for(add["target"])
        if anchor and anchor.lower() in index_by_name:
            groups.setdefault(index_by_name[anchor.lower()], []).append(add)
        else:
            head.append(add)

    for idx in groups:
        groups[idx].sort(key=lambda a: addition_sort_key(a["target"]))
    head.sort(key=lambda a: addition_sort_key(a["target"]))

    result = []
    head_done = False
    ru32_index = index_by_name.get("r_u32.tjs")

    for i, item in enumerate(original):
        if i in groups:
            result.extend(payload_of(a) for a in groups[i])
        result.append(item)
        if not head_done and ru32_index is not None and i == ru32_index:
            result.extend(payload_of(a) for a in head)
            head_done = True

    if not head_done:
        result = [payload_of(a) for a in head] + result
    return result


def complete_manifest(input_path: Path, module_dir: Path):
    data, input_sha = read_manifest(input_path)
    entries = data["entries"]
    order = data["load_order"]
    original_entries = list(entries)
    original_order = list(order)

    formal, excluded = discover_formal_modules(module_dir)

    entry_names = {}
    for i, e in enumerate(entries):
        n = entry_name(e).lower()
        if n and n not in entry_names:
            entry_names[n] = i
    order_names = {}
    for i, o in enumerate(order):
        n = target_name(o).lower()
        if n and n not in order_names:
            order_names[n] = i

    additions = []
    skipped = []
    for path, _kind in formal:
        name = path.name
        key = name.lower()
        need_entry = key not in entry_names
        need_order = key not in order_names
        if not need_entry and not need_order:
            skipped.append(name)
            continue
        additions.append({
            "target": name,
            "source": path.as_posix(),
            "need_entry": need_entry,
            "need_order": need_order,
        })

    entry_additions = [a for a in additions if a["need_entry"]]
    order_additions = [a for a in additions if a["need_order"]]

    new_entries = inject_additions(
        entries,
        entry_additions,
        entry_name,
        lambda a: {"source": a["source"], "target": a["target"]},
    )
    new_order = inject_additions(
        order,
        order_additions,
        target_name,
        lambda a: a["target"],
    )

    data["entries"] = new_entries
    data["load_order"] = new_order

    return data, {
        "formal": formal,
        "excluded": excluded,
        "skipped": skipped,
        "additions": additions,
        "original_entries": original_entries,
        "original_order": original_order,
        "input_sha256": input_sha,
    }


def is_subsequence(original, new, key_func) -> bool:
    pos = 0
    for item in original:
        wanted = key_func(item)
        while pos < len(new) and key_func(new[pos]) != wanted:
            pos += 1
        if pos >= len(new):
            return False
        pos += 1
    return True


def build_report(input_path: Path, module_dir: Path, output_path: Path, data: dict, info: dict) -> dict:
    original_entries = info["original_entries"]
    original_order = info["original_order"]
    new_entries = data["entries"]
    new_order = data["load_order"]

    entry_names_new = []
    entry_index = {}
    for i, e in enumerate(new_entries):
        n = entry_name(e).lower()
        if n:
            entry_names_new.append(n)
            if n not in entry_index:
                entry_index[n] = i

    order_names_new = []
    order_index = {}
    for i, o in enumerate(new_order):
        n = target_name(o).lower()
        if n:
            order_names_new.append(n)
            if n not in order_index:
                order_index[n] = i

    existing_entries_preserved = is_subsequence(
        original_entries, new_entries, lambda e: entry_name(e).lower()
    )
    existing_order_preserved = is_subsequence(
        original_order, new_order, lambda o: target_name(o).lower()
    )

    present_mem = set()
    for n in order_names_new:
        m = MEM_RE.match(n)
        if m:
            present_mem.add(int(m.group(1)))
    expected_mem = set(EXPECTED_MEM_OPS)
    missing_mem = sorted(expected_mem - present_mem)
    extra_mem = sorted(present_mem - expected_mem)

    fixture_targets = sorted(set(
        [n for n in order_names_new if FIXTURE_RE.match(n)]
        + [n for n in entry_names_new if FIXTURE_RE.match(n)]
    ))

    tail_target = target_name(original_order[-1]).lower() if original_order else ""
    tail_preserved = True
    if original_order:
        tail_preserved = bool(new_order) and target_name(new_order[-1]).lower() == tail_target

    no_duplicate_entries = len(entry_names_new) == len(set(entry_names_new))
    no_duplicate_order = len(order_names_new) == len(set(order_names_new))

    formal_names = [p.name for p, _ in info["formal"]]
    formal_lower = set(n.lower() for n in formal_names)
    missing_formal = sorted(formal_lower - set(order_names_new))
    all_formal_present = not missing_formal

    added_records = []
    for a in info["additions"]:
        key = a["target"].lower()
        target_idx = order_index.get(key, -1)
        anchor_name = dispatcher_for(a["target"])
        anchor_idx = order_index.get(anchor_name.lower(), -1) if anchor_name else -1
        if not a["need_order"]:
            effective_anchor = "existing_load_order_position"
        elif target_idx >= 0 and anchor_idx >= 0 and target_idx < anchor_idx:
            effective_anchor = anchor_name
        else:
            effective_anchor = "head_after_r_u32"
        added_records.append({
            "target": a["target"],
            "source": a["source"],
            "declared_anchor": anchor_name,
            "anchor": effective_anchor,
            "entries_added": bool(a["need_entry"]),
            "load_order_added": bool(a["need_order"]),
            "entries_index": entry_index.get(key, -1),
            "load_order_index": target_idx,
        })
    added_records.sort(key=lambda r: (
        r["load_order_index"] if r["load_order_index"] >= 0 else 10 ** 9,
        natural_key(r["target"]),
    ))

    added_entries = sum(1 for a in info["additions"] if a["need_entry"])
    added_order = sum(1 for a in info["additions"] if a["need_order"])

    input_sha_after = sha256_file(input_path)
    input_unchanged = info.get("input_sha256") == input_sha_after

    return {
        "module": "complete_r_vm_module_manifest.py",
        "version": TOOL_VERSION,
        "mode": "complete",
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "input": {
            "path": str(input_path),
            "sha256": info.get("input_sha256", ""),
            "sha256_after_write": input_sha_after,
            "unchanged": input_unchanged,
        },
        "module_dir": {
            "path": str(module_dir),
            "discovered_formal_modules": len(formal_names),
        },
        "output": {
            "path": str(output_path),
            "sha256": sha256_file(output_path),
        },
        "counts": {
            "original_entries": len(original_entries),
            "original_load_order": len(original_order),
            "added_targets": len(info["additions"]),
            "added_entries": added_entries,
            "added_load_order": added_order,
            "skipped_existing": len(info["skipped"]),
            "excluded": len(info["excluded"]),
        },
        "added": added_records,
        "skipped_existing": info["skipped"],
        "excluded": info["excluded"],
        "checks": {
            "mem_27_28_29_33_39_present": {
                "expected": list(EXPECTED_MEM_OPS),
                "present": sorted(present_mem),
                "missing": missing_mem,
                "extra": extra_mem,
                "pass": not missing_mem,
            },
            "fixture_excluded": {
                "fixture_targets_in_output": fixture_targets,
                "pass": not fixture_targets,
            },
            "existing_entries_preserved": existing_entries_preserved,
            "existing_load_order_preserved": existing_order_preserved,
            "tail_installer_preserved": {
                "tail_target": tail_target,
                "pass": tail_preserved,
            },
            "no_duplicate_targets": {
                "entries": no_duplicate_entries,
                "load_order": no_duplicate_order,
                "pass": no_duplicate_entries and no_duplicate_order,
            },
            "all_discovered_formal_modules_present": {
                "discovered": sorted(formal_names),
                "missing": missing_formal,
                "pass": all_formal_present,
            },
            "input_unchanged": input_unchanged,
            "output_is_not_input": True,
        },
        "unknowns": [
            "TJS file contents and runtime semantics are not parsed or executed; only formal filenames and manifest placement are handled.",
            "The presence of every r_vm_mem_*.tjs is reported from the actual --module-dir scan; absent files are listed under checks.mem_27_28_29_33_39_present.missing.",
            "Scene10 execution, first-block offset, AV acceptance and full-scene completion are not performed by this tool.",
            "If the input manifest is edited concurrently, this output corresponds only to the recorded input sha256.",
        ],
    }


def run_complete(args) -> int:
    input_path = Path(args.input).expanduser().resolve()
    module_dir = Path(args.module_dir).expanduser().resolve()
    output_path = Path(args.output).expanduser().resolve()
    report_path = Path(args.report).expanduser().resolve()

    if not input_path.is_file():
        raise ToolError("--input is not a file: %s" % input_path)
    if not module_dir.is_dir():
        raise ToolError("--module-dir is not a directory: %s" % module_dir)
    if output_path == input_path:
        raise ToolError("--output must not equal --input")
    if report_path == input_path:
        raise ToolError("--report must not equal --input")
    if output_path == report_path:
        raise ToolError("--output and --report must be different files")
    for label, path in (("--output", output_path), ("--report", report_path)):
        if path.exists() and not args.force:
            raise ToolError("%s already exists; use a fresh path or --force: %s" % (label, path))

    data, info = complete_manifest(input_path, module_dir)
    write_json(output_path, data, force=args.force)
    report = build_report(input_path, module_dir, output_path, data, info)
    write_json(report_path, report, force=args.force)

    print(json.dumps({
        "status": "completed",
        "output": str(output_path),
        "report": str(report_path),
        "added_count": len(info["additions"]),
        "added": [a["target"] for a in info["additions"]],
        "mem_family_pass": report["checks"]["mem_27_28_29_33_39_present"]["pass"],
        "fixture_excluded": report["checks"]["fixture_excluded"]["pass"],
        "existing_preserved": (
            report["checks"]["existing_entries_preserved"]
            and report["checks"]["existing_load_order_preserved"]
        ),
        "tail_installer_preserved": report["checks"]["tail_installer_preserved"]["pass"],
        "input_unchanged": report["checks"]["input_unchanged"],
    }, ensure_ascii=False, indent=2))
    return 0


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def _mem_dispatcher_text() -> str:
    lines = [
        "function RVMExtraMemoryStep(rd, wr, ctx, op, p) {",
        "    switch (op) {",
    ]
    for n in EXPECTED_MEM_OPS:
        lines.append("    case %d:" % n)
        lines.append("        return global.RVMExtraMem%d(rd, wr, ctx, p);" % n)
    lines.extend([
        "    default:",
        '        throw new global.Exception("UNSUPPORTED_EXTRA_MEMORY_OPCODE");',
        "    }",
        "}",
        "",
    ])
    return "\n".join(lines)


def _check(checks, name, passed, detail=""):
    checks.append({"name": name, "pass": bool(passed), "detail": detail})


def run_selfcheck(args) -> int:
    base = Path(args.selfcheck_dir).expanduser().resolve()
    base.mkdir(parents=True, exist_ok=True)
    root = base / ("_selfcheck_%s_%s" % (time.strftime("%Y%m%d_%H%M%S"), uuid.uuid4().hex[:8]))
    modules = root / "modules"
    out_dir = root / "out"
    modules.mkdir(parents=True)
    out_dir.mkdir(parents=True)

    try:
        # Small real-file case: the aggregate memory dispatcher is already
        # listed, all mem implementations except mem34 are listed, and the
        # formal module dir contains mem34 plus fixture/test/verify files.
        for n in EXPECTED_MEM_OPS:
            _write_text(
                modules / ("r_vm_mem_%d.tjs" % n),
                "function RVMExtraMem%d(rd, wr, ctx, p) {\n    return %d;\n}\n" % (n, n),
            )
        _write_text(modules / "r_vm_extra_memory.tjs", _mem_dispatcher_text())
        _write_text(
            modules / "r_vm_extra_control.tjs",
            "function RVMExtraControlStep(rd, wr, ctx, op, p) {\n"
            "    if (op == 2) return global.RVMExtraCtrl2(rd, wr, ctx, p);\n"
            "    throw new global.Exception(\"UNSUPPORTED_EXTRA_CONTROL_OPCODE\");\n"
            "}\n",
        )
        _write_text(
            modules / "r_vm_ctrl_2.tjs",
            "function RVMExtraCtrl2(rd, wr, ctx, p) {\n    return 2;\n}\n",
        )
        _write_text(
            modules / "r_u32.tjs",
            "function RU32(v) {\n    return v & 0xFFFFFFFF;\n}\n",
        )
        _write_text(
            modules / "r_vm_value.tjs",
            "function RVMValueStep(rd, wr, ctx, op, p) {\n    return 0;\n}\n",
        )
        _write_text(modules / "r_scene_product_session.tjs", "// selfcheck session fixture\n")
        _write_text(
            modules / "k09_system_app_config_install.tjs",
            "// selfcheck tail app installer fixture\n",
        )
        for name in (
            "r_vm_native_dispatch_99_fixture.tjs",
            "r_vm_native_dispatch_98_test.tjs",
            "r_vm_native_dispatch_97_verify.tjs",
        ):
            _write_text(modules / name, "// excluded selfcheck fixture\n")

        fixture_order = ["r_u32.tjs", "r_vm_value.tjs"]
        fixture_order.extend("r_vm_mem_%d.tjs" % n for n in EXPECTED_MEM_OPS if n != 34)
        fixture_order.extend([
            "r_vm_extra_memory.tjs",
            "r_vm_extra_control.tjs",
            "r_vm_ctrl_2.tjs",
            "r_scene_product_session.tjs",
            "k09_system_app_config_install.tjs",
        ])
        input_manifest = {
            "session": "selfcheck_complete_r_vm_module_manifest.tjs",
            "fixture_marker": {"keep": True},
            "entries": [
                {"source": (modules / name).as_posix(), "target": name}
                for name in fixture_order
            ],
            "load_order": list(fixture_order),
        }
        input_path = root / "input-manifest.json"
        write_json(input_path, input_manifest, force=True)

        out1 = out_dir / "manifest-1.json"
        data1, info1 = complete_manifest(input_path, modules)
        write_json(out1, data1, force=True)
        report1 = build_report(input_path, modules, out1, data1, info1)

        out2 = out_dir / "manifest-2.json"
        data2, info2 = complete_manifest(out1, modules)
        write_json(out2, data2, force=True)
        report2 = build_report(out1, modules, out2, data2, info2)

        checks1 = []
        added1 = [a["target"] for a in info1["additions"]]
        _check(checks1, "missing_mem34_added", "r_vm_mem_34.tjs" in added1, str(added1))
        _check(checks1, "only_mem34_added", added1 == ["r_vm_mem_34.tjs"], str(added1))
        order1 = [target_name(o) for o in data1["load_order"]]
        mem34_index = order1.index("r_vm_mem_34.tjs") if "r_vm_mem_34.tjs" in order1 else -1
        dispatcher_index = order1.index("r_vm_extra_memory.tjs") if "r_vm_extra_memory.tjs" in order1 else -1
        _check(
            checks1,
            "mem34_before_memory_dispatcher",
            mem34_index >= 0 and dispatcher_index >= 0 and mem34_index < dispatcher_index,
            "mem34=%d dispatcher=%d" % (mem34_index, dispatcher_index),
        )
        expected_mem_targets = {"r_vm_mem_%d.tjs" % n for n in EXPECTED_MEM_OPS}
        _check(
            checks1,
            "mem_family_present",
            expected_mem_targets.issubset(set(order1)),
            "missing=%s" % sorted(expected_mem_targets - set(order1)),
        )
        _check(
            checks1,
            "fixture_excluded",
            not any(FIXTURE_RE.match(n.lower()) for n in order1),
            str([n for n in order1 if FIXTURE_RE.match(n.lower())]),
        )
        _check(
            checks1,
            "test_verify_excluded",
            not any(("_test." in n.lower() or "_verify." in n.lower()) for n in order1),
            str(order1),
        )
        _check(
            checks1,
            "existing_load_order_preserved",
            is_subsequence(fixture_order, data1["load_order"], lambda x: target_name(x).lower()),
            "",
        )
        _check(
            checks1,
            "existing_entries_preserved",
            is_subsequence(input_manifest["entries"], data1["entries"], lambda e: entry_name(e).lower()),
            "",
        )
        _check(
            checks1,
            "tail_installer_preserved",
            data1["load_order"]
            and target_name(data1["load_order"][-1]) == "k09_system_app_config_install.tjs",
            target_name(data1["load_order"][-1]) if data1["load_order"] else "",
        )
        _check(
            checks1,
            "entry_count_plus_one",
            len(data1["entries"]) == len(input_manifest["entries"]) + 1,
            "%d -> %d" % (len(input_manifest["entries"]), len(data1["entries"])),
        )
        _check(
            checks1,
            "load_order_count_plus_one",
            len(data1["load_order"]) == len(fixture_order) + 1,
            "%d -> %d" % (len(fixture_order), len(data1["load_order"])),
        )
        _check(
            checks1,
            "custom_fields_preserved",
            data1.get("fixture_marker") == {"keep": True}
            and data1.get("session") == input_manifest["session"],
            "",
        )
        _check(
            checks1,
            "report_mem_check_pass",
            report1["checks"]["mem_27_28_29_33_39_present"]["pass"],
            "",
        )

        checks2 = []
        _check(checks2, "second_run_added_zero", info2["additions"] == [], str(info2["additions"]))
        _check(checks2, "manifest_byte_identical", out1.read_bytes() == out2.read_bytes(), "")
        _check(checks2, "load_order_identical", data2["load_order"] == data1["load_order"], "")
        _check(checks2, "entries_identical", data2["entries"] == data1["entries"], "")
        _check(
            checks2,
            "fixture_still_excluded",
            not any(FIXTURE_RE.match(target_name(o).lower()) for o in data2["load_order"]),
            "",
        )

        case1_pass = all(c["pass"] for c in checks1)
        case2_pass = all(c["pass"] for c in checks2)
        overall = case1_pass and case2_pass

        summary = {
            "module": "complete_r_vm_module_manifest.py",
            "version": TOOL_VERSION,
            "mode": "selfcheck",
            "selfcheck_case_kind": "materialized_small_files",
            "selfcheck_dir": str(base),
            "case_root": str(root),
            "cases": [
                {"name": "small_missing_mem34", "pass": case1_pass, "checks": checks1},
                {"name": "closed_state_idempotent", "pass": case2_pass, "checks": checks2},
            ],
            "pass": overall,
            "cleaned": not args.keep_selfcheck,
        }
        if args.report:
            report_path = Path(args.report).expanduser().resolve()
            write_json(report_path, summary, force=args.force)
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0 if overall else 1
    finally:
        if not args.keep_selfcheck:
            shutil.rmtree(root, ignore_errors=True)


def parse_args(argv=None):
    ap = argparse.ArgumentParser(
        description="Complete an R VM module manifest with existing formal r_vm_*.tjs modules",
        allow_abbrev=False,
    )
    ap.add_argument("--input", default="", help="existing module manifest JSON")
    ap.add_argument("--module-dir", default="", help="formal R directory containing r_vm_*.tjs")
    ap.add_argument("--output", default="", help="new manifest JSON to write")
    ap.add_argument("--report", default="", help="new JSON report to write")
    ap.add_argument("--selfcheck", action="store_true",
                    help="run the small missing-mem34 and idempotency checks")
    ap.add_argument("--selfcheck-dir", default="",
                    help="project-internal directory for ephemeral selfcheck cases")
    ap.add_argument("--keep-selfcheck", action="store_true",
                    help="keep the ephemeral selfcheck case directory")
    ap.add_argument("--force", action="store_true",
                    help="allow overwriting an existing output/report")
    return ap.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    try:
        if args.selfcheck:
            if not args.selfcheck_dir:
                raise ToolError("--selfcheck requires --selfcheck-dir")
            return run_selfcheck(args)
        missing = []
        for name in ("input", "module_dir", "output", "report"):
            if not getattr(args, name):
                missing.append("--" + name.replace("_", "-"))
        if missing:
            raise ToolError("missing required argument(s): " + ", ".join(missing))
        return run_complete(args)
    except ToolError as exc:
        print("[ERROR] %s" % exc, file=sys.stderr)
        return 2
    except OSError as exc:
        print("[ERROR] filesystem error: %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
