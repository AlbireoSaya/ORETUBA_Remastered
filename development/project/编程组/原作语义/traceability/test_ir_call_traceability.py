#!/usr/bin/env python3
"""Synthetic unit tests for ir_call_traceability.py.

No original game input, EXE, SCRIPT, dialogue, asset, or runtime trace is used.
The tests build a two-module source-IR fixture and invoke the real production
exporter.  They are intentionally not an execution claim; the report records
that editor-easy did not run them.
"""
from __future__ import annotations

import hashlib
import io
import json
from collections import Counter
from contextlib import redirect_stdout
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import ir_call_traceability as trace  # noqa: E402

SOURCE_SCHEMA = "lucifen-source-ir/1"
EXPORT_SCHEMA = "lucifen-ir-call-traceability/1"
RELOCATION_SPACES = (
    "user_variable_record",
    "native_vector",
    "named_symbol_record",
    "func_lib_buffer",
    "module_buffer",
    "unsupported_table5",
)


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
                    encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True,
                                    separators=(",", ":")) + "\n")


def _read_jsonl(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def _hit(table: int, value: int) -> dict:
    return {"table": table, "space": RELOCATION_SPACES[table], "value": value}


def _operand(header: int, codeoffset: int, raw: int, hits: list[dict],
             expected_class: str, class_status: str) -> dict:
    return {
        "codeoffset": codeoffset,
        "fileoffset": header + codeoffset,
        "raw": raw,
        "relocations": hits,
        "expected_class": expected_class,
        "class_status": class_status,
    }


def _instruction(module: str, module_sha256: str, header: int, codeoffset: int,
                 op: int, operand_specs: list[tuple[int, list[dict], str, str]],
                 *, control_targets: list[dict] | None = None,
                 unresolved_slots: list[dict] | None = None,
                 call: dict | None = None,
                 procedures: list[str] | None = None,
                 reachability: str) -> dict:
    operands = []
    for index, (raw, hits, expected_class, class_status) in enumerate(operand_specs, 1):
        operands.append(_operand(header, codeoffset + 4 * index, raw, hits,
                                 expected_class, class_status))
    end_codeoffset = codeoffset + 4 * (len(operands) + 1)
    row = {
        "schema": SOURCE_SCHEMA,
        "source": "ot",
        "exe_sha256": _sha("synthetic exe"),
        "module_sha256": module_sha256,
        "module": module,
        "codeoffset": codeoffset,
        "fileoffset": header + codeoffset,
        "end_codeoffset": end_codeoffset,
        "op": op,
        "raw_operands": [operand["raw"] for operand in operands],
        "operands": operands,
        "decode_status": "decoded",
        "semantic_status": "vm_spec_only_performance_unresolved",
        "evidence": "synthetic fixture only",
        "control_targets": control_targets or [],
        "unresolved_control_slots": unresolved_slots or [],
        "procedures": procedures or [],
        "reachability_bucket": reachability,
        "block_id": f"{module}:block@{codeoffset:08X}",
    }
    if call is not None:
        row["call"] = call
    return row


def build_fixture(ir_dir: Path) -> dict:
    ir_dir.mkdir(parents=True, exist_ok=True)
    exe_sha = _sha("synthetic exe")
    main_sha = _sha("synthetic main module")
    func_sha = _sha("synthetic func_lib module")
    main_header = 0x20
    main_code = 0x4C
    main_data = 0x14
    func_header = 0x10
    func_code = 0x10
    func_data = 0x04
    main_proc = "main.sob@00000000"
    func_proc = "func_lib.sob@00000000"

    main_call_target = {
        "module": "func_lib.sob", "codeoffset": 0,
        "space": "func_lib_buffer", "operand_index": 0,
    }
    main_control_target = {
        "module": "main.sob", "codeoffset": 0x30,
        "space": "module_buffer", "operand_index": 0,
    }

    main_rows = [
        _instruction(
            "main.sob", main_sha, main_header, 0x00, 5,
            [
                (1, [_hit(1, 1)], "H", "spec_matches"),
                (0, [], "I", "spec_matches"),
                (0, [], "R", "unresolved_dynamic_or_unclassified"),
            ],
            call={
                "kind": "CALLNATIVE", "native_index": 1, "handler_va": 0x500010,
                "registration_call_va": 0x401010,
                "evidence_level": "synthetic_static_vector",
                "argument_status": "unresolved", "handler_semantic_status": "unresolved",
            },
            procedures=[main_proc], reachability="static_reachable",
        ),
        _instruction(
            "main.sob", main_sha, main_header, 0x10, 4,
            [(0, [_hit(3, 0)], "R", "spec_matches")],
            control_targets=[main_call_target],
            call={"kind": "CALL", "target": main_call_target,
                  "argument_status": "unresolved"},
            procedures=[main_proc], reachability="static_reachable",
        ),
        _instruction(
            "main.sob", main_sha, main_header, 0x18, 6,
            [(0, [_hit(3, 0x30)], "C", "spec_matches")],
            control_targets=[main_control_target],
            procedures=[main_proc], reachability="static_reachable",
        ),
        _instruction(
            "main.sob", main_sha, main_header, 0x20, 7,
            [
                (0, [], "I", "spec_matches"),
                (0, [], "C", "unresolved_null_table_entry"),
                (0xFFFFFFFF, [], "I", "spec_matches"),
            ],
            unresolved_slots=[{
                "operand_index": 1, "codeoffset": 0x28,
                "fileoffset": main_header + 0x28, "raw": 0,
                "status": "unresolved_null_table_entry",
                "evidence": "synthetic null entry; no edge may be emitted",
            }],
            procedures=[main_proc], reachability="static_reachable",
        ),
        _instruction(
            "main.sob", main_sha, main_header, 0x30, 9,
            [(0, [_hit(0, 7)], "R", "spec_matches")],
            procedures=[main_proc], reachability="static_reachable",
        ),
        _instruction(
            "main.sob", main_sha, main_header, 0x38, 2,
            [(0, [], "I", "spec_matches")],
            procedures=[main_proc], reachability="static_reachable",
        ),
        _instruction(
            "main.sob", main_sha, main_header, 0x40, 0,
            [], procedures=[], reachability="static_unreachable",
        ),
        _instruction(
            "main.sob", main_sha, main_header, 0x44, 2,
            [(0, [], "I", "spec_matches")],
            procedures=[], reachability="static_unreachable",
        ),
    ]
    func_rows = [
        _instruction(
            "func_lib.sob", func_sha, func_header, 0x00, 0,
            [], procedures=[func_proc], reachability="static_reachable",
        ),
        _instruction(
            "func_lib.sob", func_sha, func_header, 0x04, 2,
            [(0, [], "I", "spec_matches")],
            procedures=[], reachability="static_unreachable",
        ),
        _instruction(
            "func_lib.sob", func_sha, func_header, 0x0C, 0,
            [], procedures=[], reachability="static_unreachable",
        ),
    ]
    instructions = main_rows + func_rows

    relocation_rows = []
    relocation_specs = [
        ("main.sob", main_sha, main_header, 0, 0x34, 7, 0, main_code),
        ("main.sob", main_sha, main_header, 0, 0x58, 9, 0, main_code),
        ("main.sob", main_sha, main_header, 1, 0x04, 1, 1, main_code),
        ("main.sob", main_sha, main_header, 3, 0x14, 0, 0, main_code),
        ("main.sob", main_sha, main_header, 3, 0x1C, 0x30, 0, main_code),
    ]
    for module, module_sha, header, table, buffer_offset, value, raw, code_bytes in relocation_specs:
        relocation_rows.append({
            "module": module,
            "module_sha256": module_sha,
            "table": table,
            "space": RELOCATION_SPACES[table],
            "buffer_offset": buffer_offset,
            "fileoffset": header + buffer_offset,
            "value": value,
            "raw": raw,
            "region": "code" if buffer_offset < code_bytes else "string_data",
        })

    _write_json(ir_dir / "metadata.json", {
        "schema": SOURCE_SCHEMA,
        "source": "ot",
        "exe_sha256": exe_sha,
        "status": "decoded_static_only",
    })
    _write_json(ir_dir / "manifest.json", {
        "schema": SOURCE_SCHEMA,
        "source": "ot",
        "files": [
            {
                "module": "main.sob", "sha256": main_sha,
                "bytes": main_header + main_code + main_data,
                "magic_hex": "534f4230", "source_path": "synthetic/main.sob",
                "status": "container_decoded", "code_bytes": main_code,
                # Canonical source_ir.py: data_bytes = m["se"] = the entire
                # post-header region, so header_bytes + data_bytes == bytes.
                "data_bytes": main_code + main_data, "header_bytes": main_header,
                "table_counts": [2, 1, 0, 2, 0, 0],
            },
            {
                "module": "func_lib.sob", "sha256": func_sha,
                "bytes": func_header + func_code + func_data,
                "magic_hex": "534f4230", "source_path": "synthetic/func_lib.sob",
                "status": "container_decoded", "code_bytes": func_code,
                # Canonical source_ir.py: data_bytes = m["se"] = the entire
                # post-header region, so header_bytes + data_bytes == bytes.
                "data_bytes": func_code + func_data, "header_bytes": func_header,
                "table_counts": [0, 0, 0, 0, 0, 0],
            },
        ],
    })
    _write_json(ir_dir / "registration.json", {
        "exe_sha256": exe_sha,
        "exe_bytes": 0x1000,
        "evidence_level": "synthetic_static_signature_not_runtime",
        "registration_count": 2,
        "unique_handlers": 2,
        "vector": [
            {
                "vec_index": 0, "call_va": 0x401000, "push_va": 0x401008,
                "handler_va": 0x500000, "call_fileoffset": 0x200,
            },
            {
                "vec_index": 1, "call_va": 0x401010, "push_va": 0x401018,
                "handler_va": 0x500010, "call_fileoffset": 0x210,
            },
        ],
    })
    _write_json(ir_dir / "procedures.json", {
        "schema": SOURCE_SCHEMA,
        "procedures": [
            {
                "id": main_proc, "module": "main.sob", "codeoffset": 0,
                "instruction_count": 6, "unresolved_control_slots": 1,
                "closure_status": "synthetic", "evidence_level": "synthetic",
            },
            {
                "id": func_proc, "module": "func_lib.sob", "codeoffset": 0,
                "instruction_count": 1, "unresolved_control_slots": 0,
                "closure_status": "synthetic", "evidence_level": "synthetic",
            },
        ],
    })
    _write_json(ir_dir / "exceptions.json", {
        "exceptions": [], "noncontainers": [], "filtered": [],
    })
    _write_jsonl(ir_dir / "instructions.jsonl", instructions)
    _write_jsonl(ir_dir / "relocations.jsonl", relocation_rows)
    return {
        "ir": ir_dir,
        "exe_sha": exe_sha,
        "main_sha": main_sha,
        "func_sha": func_sha,
        "main_header": main_header,
        "func_header": func_header,
        "main_proc": main_proc,
        "func_proc": func_proc,
    }


class IrCallTraceabilityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix=".ir-trace-test-", dir=str(HERE))
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.workspace = self.root / "Galgame"
        (self.workspace / "工程").mkdir(parents=True)
        (self.workspace / "AGENTS.md").write_text("# synthetic workspace\n", encoding="utf-8")
        self.ir = self.workspace / "子代理工作区" / "ir"
        self.facts = build_fixture(self.ir)

    def _export(self, name: str) -> tuple[Path, dict]:
        out = self.workspace / "proof" / name
        summary = trace.export_ir_trace(self.ir, out, workspace=self.workspace)
        return out, summary

    def test_export_preserves_all_instructions_and_unreachable(self) -> None:
        out, summary = self._export("all-instructions")
        nodes = _read_jsonl(out / "trace_nodes.jsonl")
        self.assertEqual(11, len(nodes))
        self.assertEqual(11, len({node["id"] for node in nodes}))
        self.assertEqual(EXPORT_SCHEMA, summary["schema"])
        self.assertEqual(11, summary["instructions"]["total"])
        self.assertEqual(4, summary["instructions"]["unreachable"])
        self.assertTrue(summary["instructions"]["unreachable_included"])
        self.assertEqual({"main.sob": 8, "func_lib.sob": 3},
                         summary["instructions"]["by_module"])
        self.assertEqual(1, summary["instructions"]["null_control_table_entries"])
        self.assertTrue(summary["completeness"]["source_rows_equal_nodes"])
        self.assertTrue(summary["completeness"]["all_decoded_module_code_covered"])

        for node in nodes:
            self.assertFalse(node["address_used_as_identity"])
            self.assertEqual("forbidden", node["cross_version_merge"])
            self.assertEqual(node["fileoffset"], node["identity"]["fileoffset"])

        op7 = next(node for node in nodes if node["op"] == 7)
        self.assertEqual(1, len(op7["unresolved_control_slots"]))
        self.assertEqual("unresolved_null_table_entry", op7["operands"][1]["class_status"])
        self.assertEqual([0, 0, 0xFFFFFFFF], op7["raw_operands"])

        native_call = next(node for node in nodes if node["op"] == 5)
        self.assertIn("native_registration_id", native_call)
        self.assertEqual([1, 0, 0], native_call["raw_operands"])

    def test_edges_and_native_identity(self) -> None:
        out, summary = self._export("edges")
        edges = _read_jsonl(out / "trace_edges.jsonl")
        self.assertEqual(7, len(edges))
        self.assertEqual(Counter({"call": 1, "native_call": 1,
                                  "control_target": 1, "relocation": 4}),
                         Counter(edge["type"] for edge in edges))
        self.assertEqual({"call": 1, "native_call": 1,
                          "control_target": 1, "relocation": 4},
                         summary["graph"]["edges_by_type"])

        expected_native_id = f"native:ot:{self.facts['exe_sha']}:0000000000000210"
        native_edge = next(edge for edge in edges if edge["type"] == "native_call")
        self.assertEqual(expected_native_id, native_edge["to"])
        self.assertEqual("native_registration", native_edge["target_kind"])
        self.assertEqual(0, native_edge["operand_index"])

        expected_func_node = (
            f"insn:ot:{self.facts['exe_sha']}:{self.facts['func_sha']}:"
            f"func_lib.sob:{self.facts['func_header']:016x}"
        )
        call_edge = next(edge for edge in edges if edge["type"] == "call")
        self.assertEqual(expected_func_node, call_edge["to"])

        expected_control_node = (
            f"insn:ot:{self.facts['exe_sha']}:{self.facts['main_sha']}:"
            f"main.sob:{self.facts['main_header'] + 0x30:016x}"
        )
        control_edge = next(edge for edge in edges if edge["type"] == "control_target")
        self.assertEqual(expected_control_node, control_edge["to"])

        native_records = _read_jsonl(out / "native_registrations.jsonl")
        self.assertEqual(2, len(native_records))
        self.assertEqual(2, summary["native"]["registrations"])
        for record in native_records:
            self.assertIsNone(record["native_effect_name"])
            self.assertEqual("unresolved", record["handler_semantic_status"])
            self.assertFalse(record["address_used_as_identity"])

        for edge in edges:
            self.assertFalse(edge["address_used_as_identity"])
            self.assertEqual("forbidden", edge["cross_version_merge"])

    def test_unresolved_is_explicit_and_null_has_no_edge(self) -> None:
        out, summary = self._export("unresolved")
        unresolved = _read_jsonl(out / "trace_unresolved.jsonl")
        counts = Counter(record["kind"] for record in unresolved)
        self.assertEqual(Counter({
            "call_arguments": 2,
            "native_handler_semantics": 1,
            "null_control_table_entry": 1,
            "operand_class_unresolved": 1,
            "relocation_value_semantics": 2,
        }), counts)
        self.assertEqual(7, summary["unresolved"]["records"])
        self.assertEqual(dict(sorted(counts.items())), summary["unresolved"]["by_kind"])

        for record in unresolved:
            self.assertEqual(EXPORT_SCHEMA, record["trace_schema"])
            self.assertFalse(record["address_used_as_identity"])
            self.assertEqual("forbidden", record["cross_version_merge"])

        call_records = [record for record in unresolved if record["kind"] == "call_arguments"]
        self.assertEqual(2, len(call_records))
        self.assertTrue(all(record["push_argument_chain"] == "not_inferred"
                            for record in call_records))
        self.assertTrue(any(record.get("raw_operands") == [1, 0, 0]
                            for record in call_records))

        native_records = [record for record in unresolved
                          if record["kind"] == "native_handler_semantics"]
        self.assertEqual(1, len(native_records))
        self.assertIsNone(native_records[0]["native_effect_name"])

        null_records = [record for record in unresolved
                        if record["kind"] == "null_control_table_entry"]
        self.assertEqual(1, len(null_records))
        self.assertEqual("no_edge_emitted", null_records[0]["resolution"])
        op7 = next(node for node in _read_jsonl(out / "trace_nodes.jsonl")
                   if node["op"] == 7)
        self.assertFalse(any(edge["from"] == op7["id"]
                             for edge in _read_jsonl(out / "trace_edges.jsonl")))

        relocations = _read_jsonl(out / "trace_relocations.jsonl")
        self.assertEqual(5, len(relocations))
        self.assertEqual(Counter({
            "proven_call_target": 1,
            "proven_control_target": 1,
            "proven_native_index": 1,
            "unresolved_value_semantics": 2,
        }), Counter(record["proof_status"] for record in relocations))
        self.assertEqual(4, summary["relocations"]["referenced_by_instructions"])
        self.assertEqual(1, summary["relocations"]["unreferenced"])
        unreferenced = [record for record in relocations
                        if not record["referenced_by_instruction_ids"]]
        self.assertEqual(1, len(unreferenced))
        self.assertEqual(0x58, unreferenced[0]["buffer_offset"])

    def test_output_is_stable_and_fresh_only(self) -> None:
        out1, _ = self._export("stable-1")
        out2, _ = self._export("stable-2")
        names1 = sorted(path.name for path in out1.iterdir())
        names2 = sorted(path.name for path in out2.iterdir())
        self.assertEqual(names1, names2)
        self.assertEqual({"native_registrations.jsonl", "summary.json",
                          "trace_edges.jsonl", "trace_nodes.jsonl",
                          "trace_relocations.jsonl", "trace_unresolved.jsonl"},
                         set(names1))
        for name in names1:
            self.assertEqual((out1 / name).read_bytes(), (out2 / name).read_bytes())

        before = (out1 / "summary.json").read_bytes()
        with self.assertRaises(trace.TraceError):
            trace.export_ir_trace(self.ir, out1, workspace=self.workspace)
        self.assertEqual(before, (out1 / "summary.json").read_bytes())

        outside = self.root / "outside-output"
        with self.assertRaises(trace.TraceError):
            trace.export_ir_trace(self.ir, outside, workspace=self.workspace)
        self.assertFalse(outside.exists())

    def test_rejects_identity_tamper(self) -> None:
        rows = _read_jsonl(self.ir / "instructions.jsonl")
        rows[0]["module_sha256"] = "0" * 64
        _write_jsonl(self.ir / "instructions.jsonl", rows)
        out = self.workspace / "proof" / "tampered"
        with self.assertRaises(trace.TraceError):
            trace.export_ir_trace(self.ir, out, workspace=self.workspace)
        self.assertFalse(out.exists())

    def test_rejects_lost_instruction(self) -> None:
        rows = _read_jsonl(self.ir / "instructions.jsonl")
        rows.pop()
        _write_jsonl(self.ir / "instructions.jsonl", rows)
        out = self.workspace / "proof" / "lost-instruction"
        with self.assertRaises(trace.TraceError):
            trace.export_ir_trace(self.ir, out, workspace=self.workspace)
        self.assertFalse(out.exists())

    def test_cli_and_workspace_discovery(self) -> None:
        self.assertEqual(self.workspace, trace.resolve_workspace(start=self.ir))
        out = self.workspace / "proof" / "cli"
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            status = trace.main([
                "--input", str(self.ir),
                "--out", str(out),
                "--workspace", str(self.workspace),
            ])
        self.assertEqual(0, status)
        self.assertTrue((out / "summary.json").is_file())
        self.assertIn("source_ir_preserved_static_traceability",
                      (out / "summary.json").read_text(encoding="utf-8"))
        self.assertIn("instructions", stdout.getvalue())


if __name__ == "__main__":
    unittest.main(verbosity=2)
