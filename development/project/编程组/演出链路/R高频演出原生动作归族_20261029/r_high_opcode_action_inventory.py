#!/usr/bin/env python3
"""Bounded, read-only inventory of nine high-frequency R native actions.

The PE/Capstone setup is reused from the existing factory-registration
disassembler, but only the AST prefix before its graph-walking ``dis`` function
is executed. This tool never executes ORETUBAR.EXE and never follows a CFG.
It emits counts and parameter shapes only; source text and item values are not
copied to the output.
"""

from __future__ import annotations

import ast
import hashlib
import json
import re
import struct
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path


ROOT = next(
    parent for parent in Path(__file__).resolve().parents
    if (parent / "Galgame.md").is_file()
)
MODULE_DIR = Path(__file__).resolve().parent
TARGET_OPCODES = [73, 119, 81, 85, 122, 94, 90, 115, 106]
PE_REL = Path("备份/我们没有翅膀R-安装介质/SET_UP/ORETUBAR.EXE")
EXPECTED_PE_SHA256 = "b26795b15a5b8a1f58102d30dcd60ae2b04cd19a6a936cd7024f55993a8ebf33"
REG_REL = Path("子代理工作区/ISSUE-20261011-02/r-native/r-reg-candidates.json")
COVERAGE_REL = Path("子代理工作区/ISSUE-20261011-02/v2-r-semantic-coverage-20261029/r-scene-semantic-coverage.json")
BUNDLE_ROOT_REL = Path("临时/r-full-scene-bundles-unicode-20261029-01/bundles")
DISASM_HELPER_REL = Path("子代理工作区/ISSUE-20261011-02/v2-effects-backend-20261028/disasm_factory_dynamic_registration.py")
NATIVE_TABLE_REL = Path("子代理工作区/ISSUE-20261011-02/v2-opcode103-product-20261028/out/r_scene_product_native_table.tjs")
DISPATCH_REL = Path("工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/原作忠实层/R/r_live_record_dispatch_high.tjs")

# Existing anchors prove that the 0x4304c0 registration-call ordinal is the
# high-opcode slot ordinal. Values are handler VAs observed in the same PE.
ORDINAL_ANCHORS = {
    12: 0x43FA40,
    16: 0x43FB30,
    18: 0x43FAC0,
    25: 0x43FDA0,
    35: 0x43FFB0,
    60: 0x4406C0,
    64: 0x4407A0,
    80: 0x440A20,
    91: 0x440C60,
    93: 0x440CE0,
    99: 0x440DD0,
    114: 0x4412C0,
    116: 0x441320,
    117: 0x441350,
}

HELPERS_TO_DECODE = [
    0x4304C0,
    0x4381D0,
    0x438150,
    0x4385C0,
    0x438AD0,
    0x434420,
    0x4342E0,
    0x435140,
    0x4355A0,
    0x435880,
    0x432820,
    0x43E220,
    0x43E300,
    0x435480,
    0x435330,
    0x433F00,
    0x432220,
    0x432430,
    0x432730,
    0x43E1C0,
    0x464860,
    0x464BD0,
]
BRANCH_PROBES = [
    0x4305CB,
    0x4381DD,
    0x438803,
    0x440A53,
    0x440B85,
    0x435267,
    0x43526B,
    0x4355CF,
    0x43E25A,
    0x43E26D,
    0x43E30D,
]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_reused_pe_setup():
    """Execute only the trusted AST prefix before the old CFG ``dis`` helper."""
    helper_path = ROOT / DISASM_HELPER_REL
    tree = ast.parse(helper_path.read_text(encoding="utf-8"), filename=str(helper_path))
    cut = next(
        (i for i, node in enumerate(tree.body)
         if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "dis"),
        None,
    )
    if cut is None:
        raise RuntimeError("existing disassembler has no top-level def dis boundary")
    prefix = ast.Module(body=tree.body[:cut], type_ignores=[])
    ast.fix_missing_locations(prefix)
    namespace: dict[str, object] = {"__file__": str(helper_path), "__name__": "_reused_pe_setup"}
    exec(compile(prefix, str(helper_path), "exec"), namespace)
    if hashlib.sha256(namespace["b"]).hexdigest() != EXPECTED_PE_SHA256:
        raise RuntimeError("reused PE setup loaded an unexpected original executable")
    return namespace


def bounded_linear(md, image: bytes, off, start: int, limit: int = 0x300, max_insns: int = 160):
    """Decode one bounded linear path; follow only in-window unconditional jumps."""
    result = []
    pc = start
    stop = "byte_limit"
    spent = 0
    seen = set()
    transitions = 0
    for _ in range(max_insns):
        if pc in seen:
            stop = "linear_path_cycle"
            break
        seen.add(pc)
        try:
            file_off = off(pc)
        except Exception:
            stop = "outside_file_backed_section"
            break
        insn = next(md.disasm(image[file_off:file_off + 15], pc, count=1), None)
        if insn is None or insn.size <= 0:
            stop = "decode_failure"
            break
        result.append({
            "va": f"0x{insn.address:08x}",
            "bytes": insn.bytes.hex(),
            "mnemonic": insn.mnemonic,
            "op_str": insn.op_str,
        })
        pc += insn.size
        spent += insn.size
        if insn.mnemonic.startswith("ret"):
            stop = "return"
            break
        if insn.mnemonic in ("int3", "ud2"):
            stop = insn.mnemonic
            break
        if insn.mnemonic == "jmp":
            target = None
            m = re.match(r"^0x([0-9a-fA-F]+)$", insn.op_str.strip())
            if m:
                target = int(m.group(1), 16)
            if target is None or not (start - 0x40 <= target < start + limit):
                stop = "unconditional_jump_outside_window"
                break
            if transitions >= 8:
                stop = "unconditional_jump_limit"
                break
            pc = target
            transitions += 1
        if spent >= limit:
            stop = "byte_limit"
            break
    return {
        "start_va": f"0x{start:08x}",
        "limit_bytes": limit,
        "stop": stop,
        "unconditional_jump_transitions": transitions,
        "instructions": result,
        "conditional_branch_targets_not_followed": sorted({
            f"0x{int(m.group(1), 16):08x}"
            for i in result if i["mnemonic"].startswith("j") and i["mnemonic"] != "jmp"
            for m in [re.search(r"0x([0-9a-fA-F]+)", i["op_str"])] if m
        }),
    }


def direct_calls(disassembly: dict) -> list[str]:
    calls: list[str] = []
    for item in disassembly["instructions"]:
        if item["mnemonic"] == "call":
            m = re.match(r"^0x([0-9a-fA-F]+)$", item["op_str"].strip())
            calls.append(f"0x{int(m.group(1), 16):08x}" if m else "indirect")
    return calls


def read_parameter_shapes(bundle_root: Path) -> dict[int, dict]:
    totals: dict[int, Counter] = defaultdict(Counter)
    slots: dict[int, dict[int, dict[str, Counter]]] = defaultdict(lambda: defaultdict(lambda: defaultdict(Counter)))
    sources: dict[int, set[str]] = defaultdict(set)
    for record_file in bundle_root.glob("*/records.json"):
        data = json.loads(record_file.read_text(encoding="utf-8"))
        source_key = str(data.get("bundle_id", record_file.parent.name))
        for record in data.get("records", []):
            opcode = record.get("opcode")
            if opcode not in TARGET_OPCODES:
                continue
            sources[opcode].add(source_key)
            totals[opcode]["records"] += 1
            totals[opcode]["param_count:" + str(record.get("param_count"))] += 1
            totals[opcode]["param_stride:" + str(record.get("param_stride"))] += 1
            totals[opcode]["parse_status:" + str(record.get("parse_status"))] += 1
            for index, item in enumerate(record.get("items", [])):
                slots[opcode][index]["kind"][str(item.get("kind", "missing"))] += 1
                slots[opcode][index]["tag"][str(item.get("tag", "missing"))] += 1
                slots[opcode][index]["selector"][str(item.get("selector", "missing"))] += 1
                # Length only; never copy actual source strings or values.
                value = item.get("text")
                if isinstance(value, str):
                    slots[opcode][index]["text_length"]["empty" if not value else "nonempty"] += 1
                else:
                    slots[opcode][index]["text_length"]["not_string"] += 1
    result = {}
    for opcode in TARGET_OPCODES:
        result[opcode] = {
            "source_count": len(sources[opcode]),
            "record_count": totals[opcode]["records"],
            "param_count_histogram": {
                k.removeprefix("param_count:"): v for k, v in totals[opcode].items() if k.startswith("param_count:")
            },
            "param_stride_histogram": {
                k.removeprefix("param_stride:"): v for k, v in totals[opcode].items() if k.startswith("param_stride:")
            },
            "parse_status_histogram": {
                k.removeprefix("parse_status:"): v for k, v in totals[opcode].items() if k.startswith("parse_status:")
            },
            "slots": {
                str(index + 1): {kind: dict(counter) for kind, counter in slot_data.items()}
                for index, slot_data in sorted(slots[opcode].items())
            },
        }
    return result


def verify_registration(image: bytes, row: dict, group_target: int) -> dict:
    push_off = row["push_fileoffset"]
    call_off = row["call_fileoffset"]
    push_va = row["push_va"]
    call_va = row["call_va"]
    handler_va = row["handler_va"]
    if image[push_off] != 0x68 or struct.unpack_from("<I", image, push_off + 1)[0] != handler_va:
        raise RuntimeError(f"registration push does not encode handler {handler_va:#x}")
    if image[call_off] != 0xE8:
        raise RuntimeError(f"registration call is not rel32 CALL at {call_va:#x}")
    rel = struct.unpack_from("<i", image, call_off + 1)[0]
    call_target = call_va + 5 + rel
    if call_target != group_target:
        raise RuntimeError(f"registration call target mismatch at {call_va:#x}: {call_target:#x}")
    return {
        "push_va": f"0x{push_va:08x}",
        "push_file_offset": f"0x{push_off:x}",
        "push_bytes": image[push_off:push_off + 5].hex(),
        "handler_va": f"0x{handler_va:08x}",
        "call_va": f"0x{call_va:08x}",
        "call_file_offset": f"0x{call_off:x}",
        "call_bytes": image[call_off:call_off + 5].hex(),
        "registration_target_va": f"0x{call_target:08x}",
        "proof": "original PE bytes: push imm32 handler followed by rel32 call to shared registration target",
    }


def main() -> None:
    pe_path = ROOT / PE_REL
    image = pe_path.read_bytes()
    pe_hash = sha256(pe_path)
    if pe_hash != EXPECTED_PE_SHA256:
        raise SystemExit(f"pinned original EXE SHA-256 mismatch: {pe_hash}")

    pe = load_reused_pe_setup()
    md = pe["md"]
    off = pe["off"]
    reg = json.loads((ROOT / REG_REL).read_text(encoding="utf-8"))
    coverage = json.loads((ROOT / COVERAGE_REL).read_text(encoding="utf-8"))
    groups = [g for g in reg["groups"] if g.get("target_va") == 0x4304C0]
    if len(groups) != 1:
        raise RuntimeError(f"expected one static registration group to 0x4304c0, found {len(groups)}")
    rows = groups[0]["rows"]
    if len(rows) != 129:
        raise RuntimeError(f"expected 129 ordered callsites for high opcode table, found {len(rows)}")
    if len({r["handler_va"] for r in rows}) != 102:
        raise RuntimeError("unexpected unique high handler count in registration group")
    for opcode, expected in ORDINAL_ANCHORS.items():
        if rows[opcode]["handler_va"] != expected:
            raise RuntimeError(f"registration ordinal anchor mismatch at opcode {opcode}")
    anchor_registration_checks = {
        str(opcode): verify_registration(image, rows[opcode], 0x4304C0)
        for opcode in ORDINAL_ANCHORS
    }

    coverage_rows = {entry["opcode"]: entry for entry in coverage["opcodes"]}
    shapes = read_parameter_shapes(ROOT / BUNDLE_ROOT_REL)
    handler_data = {}
    for opcode in TARGET_OPCODES:
        row = rows[opcode]
        registration = verify_registration(image, row, 0x4304C0)
        target = row["handler_va"]
        dis = bounded_linear(md, image, off, target, limit=0x500)
        handler_data[opcode] = {
            "handler_va": f"0x{target:08x}",
            "registration": registration,
            "source_record_shape": shapes[opcode],
            "coverage_counts": {
                "record_count": coverage_rows[opcode]["record_count"],
                "source_count": coverage_rows[opcode]["source_count"],
                "classification": coverage_rows[opcode]["classification"],
                "execution_status": coverage_rows[opcode]["execution_status"],
            },
            "bounded_linear_disassembly": dis,
            "direct_call_targets": direct_calls(dis),
        }

    helper_data = {}
    for target in HELPERS_TO_DECODE:
        helper_data[f"0x{target:08x}"] = bounded_linear(md, image, off, target, limit=0x300)

    branch_probe_data = {
        f"0x{target:08x}": bounded_linear(md, image, off, target, limit=0x120)
        for target in BRANCH_PROBES
    }

    call_members: dict[str, list[int]] = defaultdict(list)
    for opcode, entry in handler_data.items():
        for target in set(entry["direct_call_targets"]):
            if target != "indirect":
                call_members[target].append(opcode)
    shared_calls = {
        target: sorted(members)
        for target, members in sorted(call_members.items())
        if len(members) > 1
    }
    call_closure = {}
    closure_members: dict[str, list[int]] = defaultdict(list)
    for opcode, entry in handler_data.items():
        seen_targets = set(entry["direct_call_targets"])
        frontier = set(t for t in seen_targets if t != "indirect")
        # One helper-call layer is sufficient to identify common native helpers;
        # no recursive CFG or whole-image call graph is built.
        for target in list(frontier):
            helper = helper_data.get(target)
            if helper:
                seen_targets.update(t for t in direct_calls(helper) if t != "indirect")
        call_closure[str(opcode)] = sorted(seen_targets)
        for target in seen_targets:
            closure_members[target].append(opcode)
    shared_call_closure = {
        target: sorted(set(members))
        for target, members in sorted(closure_members.items())
        if len(set(members)) > 1
    }

    summary = {
        "schema": "r-high-opcode-action-inventory/1",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "original_executable": {
            "path": PE_REL.as_posix(),
            "sha256": pe_hash,
            "identity": "read-only original ORETUBAR.EXE; FileVersion 1.0.0.0 recorded from Windows version metadata",
            "native_execution": False,
        },
        "reused_registration_evidence": {
            "candidate_file": REG_REL.as_posix(),
            "candidate_sha256": sha256(ROOT / REG_REL),
            "static_registration_target_va": "0x004304c0",
            "registration_callsite_count": len(rows),
            "unique_handler_count": len({r["handler_va"] for r in rows}),
            "ordinal_slot_anchor_count": len(ORDINAL_ANCHORS),
            "ordinal_slot_anchors_verified": True,
            "ordinal_slot_anchor_push_call_bytes_verified": len(anchor_registration_checks),
            "ordinal_slot_anchor_registrations": anchor_registration_checks,
            "registration_callee_linear_disassembly": bounded_linear(md, image, off, 0x4304C0, limit=0x500),
        },
        "dispatch_contract": {
            "source": DISPATCH_REL.as_posix(),
            "source_line": 12,
            "table_context_offset": "0x653c",
            "index_rule": "handler = read32(table_base + opcode * 4)",
            "call_rule": "invoke(handler, ctx, record.param_base)",
            "original_table_product_source": NATIVE_TABLE_REL.as_posix(),
        },
        "inputs": {
            "scene_coverage": COVERAGE_REL.as_posix(),
            "scene_coverage_sha256": sha256(ROOT / COVERAGE_REL),
            "bundle_records_root": BUNDLE_ROOT_REL.as_posix(),
            "record_policy": "counts, parameter count/stride, item kind/tag/selector and text emptiness only; no source values or dialogue",
            "disassembler_setup": DISASM_HELPER_REL.as_posix(),
            "disassembler_execution_boundary": "AST prefix before top-level def dis; old CFG dis() function is not executed",
        },
        "target_opcode_order": TARGET_OPCODES,
        "opcodes": {str(k): handler_data[k] for k in TARGET_OPCODES},
        "helper_disassembly": helper_data,
        "one_hop_branch_target_probes": branch_probe_data,
        "shared_direct_call_targets_across_selected_handlers": shared_calls,
        "per_opcode_one_helper_layer_call_closure": call_closure,
        "shared_targets_within_one_helper_layer": shared_call_closure,
        "method": {
            "disassembly": "bounded linear x86-32 Capstone path, maximum 0x500 bytes per handler and 0x300 bytes per helper; follows only in-window unconditional jumps and decodes a fixed, one-hop list of branch target probes; no recursive CFG traversal, no native execution",
            "limits": [
                "branch targets are not traversed; a basic-block split can make later reachable instructions absent",
                "parameter slot meaning is not inferred from machine register names alone",
                "common helper use establishes a shared low-level path, not automatically the same business operation",
                "runtime rendering, audio, resource selection and user-visible effects remain unverified here",
            ],
        },
        "self_check": {
            "target_opcode_count": len(handler_data),
            "registration_push_call_bytes_verified": len(handler_data),
            "ordinal_anchor_push_call_bytes_verified": len(anchor_registration_checks),
            "record_shape_counts_match_coverage": all(
                shapes[k]["record_count"] == coverage_rows[k]["record_count"]
                and shapes[k]["source_count"] == coverage_rows[k]["source_count"]
                for k in TARGET_OPCODES
            ),
            "all_record_shapes_parse_complete": all(
                shapes[k]["parse_status_histogram"] == {"complete": shapes[k]["record_count"]}
                for k in TARGET_OPCODES
            ),
            "all_handler_linear_paths_reached_return": all(
                handler_data[k]["bounded_linear_disassembly"]["stop"] == "return"
                for k in TARGET_OPCODES
            ),
            "no_source_item_values_emitted": True,
        },
    }

    output_path = MODULE_DIR / "r-high-opcode-native-inventory.json"
    output_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {output_path.relative_to(ROOT).as_posix()}")
    print(f"opcodes={len(handler_data)} registration_calls_verified={len(handler_data)} records={sum(shapes[o]['record_count'] for o in TARGET_OPCODES)}")
    print(f"record_shape_counts_match_coverage={summary['self_check']['record_shape_counts_match_coverage']}")
    print("shared_direct_call_targets=" + json.dumps(shared_calls, sort_keys=True))


if __name__ == "__main__":
    main()
