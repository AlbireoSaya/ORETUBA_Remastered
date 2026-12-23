#!/usr/bin/env python3
"""Recompute OTR op3 and NP Asuka metadata rule evidence from authorized inputs."""

from __future__ import annotations

from collections import Counter
import hashlib
import importlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any


HERE = Path(__file__).resolve().parent
PROJECT = next(parent for parent in HERE.parents if (parent / "AGENTS.md").is_file())
GAME = PROJECT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原"
RUN = GAME / "资源组" / "剧本" / "Godot正式剧本" / "逐场演出"
SCOPE = GAME / "资源组" / "游戏资源库" / "收录范围" / "场景.jsonl"
USEPOINT_SCOPE = GAME / "资源组" / "游戏资源库" / "收录范围" / "用点.jsonl"
OTR_INDEX = RUN / "OTR" / "逐场索引.jsonl"
NP_INDEX = RUN / "NP" / "逐场索引.jsonl"
OUT = HERE / "五源跳转与NP元数据全用点-r02.json"

OTR_REPLAY_DIR = Path(
    r"X:\E盘暂存\codex借用\临时\unified-semantics-20261114\otr-20261121\route\r01"
)
OTR_CONTROL_REVIEW = Path(
    r"X:\E盘暂存\codex借用\临时\unified-semantics-20261114\otr-20261121\review\control-flow-r01"
)
NP_MATERIAL_DIR = Path(
    r"X:\E盘暂存\codex借用\临时\unified-semantics-20261114\np-20261121-ending\other-scripts-r01"
)
NP_METADATA_DIR = Path(
    r"X:\E盘暂存\codex借用\临时\unified-semantics-20261114\np-20261121-original-call-return\metadata-r01"
)
NP_REVIEW_DIR = Path(
    r"X:\E盘暂存\codex借用\临时\unified-semantics-20261114\np-20261121-review\metadata-original-r01"
)
NP_ARCHIVE = PROJECT / "工程" / "涅布＊普拉斯" / "游戏本体" / "data01100.arc"


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8-sig").splitlines()
        if line.strip()
    ]


def canonical(value: Any) -> bytes:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")


def portable(path: Path) -> str:
    try:
        return path.resolve().relative_to(PROJECT.resolve()).as_posix()
    except ValueError:
        return str(path)


def selected_scope() -> tuple[dict[tuple[str, str], dict[str, Any]], dict[str, Any]]:
    selected: dict[tuple[str, str], dict[str, Any]] = {}
    for row in read_jsonl(SCOPE):
        if row.get("status") != "selected" or row.get("source") not in {"OTR", "NP"}:
            continue
        key = (str(row["source"]), str(row["scene"]))
        if key in selected:
            raise ValueError(f"Duplicate selected scope row: {key}")
        selected[key] = row

    indexes = {"OTR": read_jsonl(OTR_INDEX), "NP": read_jsonl(NP_INDEX)}
    counts: dict[str, Any] = {}
    for source, rows in indexes.items():
        keys = [(source, str(row["scene"])) for row in rows]
        expected = {key for key in selected if key[0] == source}
        if len(keys) != len(set(keys)) or set(keys) != expected:
            raise ValueError(
                f"{source} scene-index/scope mismatch: "
                f"missing={sorted(expected - set(keys))[:4]} "
                f"extra={sorted(set(keys) - expected)[:4]}"
            )
        categories = Counter()
        for row in rows:
            scope = selected[(source, str(row["scene"]))]
            if row.get("use_policy") != scope.get("use_policy"):
                raise ValueError(f"{source} use-policy mismatch: {row['scene']}")
            role = scope.get("role")
            policy = scope.get("use_policy")
            if role == "exclusive":
                category = "story"
            elif source == "NP" and role == "required_connection" and policy == "scene_uses":
                category = "service"
            elif role == "required_connection":
                category = "connectors" if policy == "site_only" else "service"
            else:
                raise ValueError(f"Unclassified selected {source} scope row: {scope}")
            categories[category] += 1
        counts[source] = {
            "selected_scene_rows": len(rows),
            "categories": {
                name: categories[name] for name in ("story", "connectors", "service")
            },
        }
    return selected, {"sources": counts, "indexes": indexes}


def linked_machine(source: str, row: dict[str, Any]) -> Path:
    key = "path" if source == "OTR" else "machine"
    rel = row.get(key)
    if not rel:
        raise ValueError(f"Missing {source} machine pointer: {row.get('scene')}")
    return RUN / source / rel


def check_machine_links(
    source: str,
    rows: list[dict[str, Any]],
    selected: dict[tuple[str, str], dict[str, Any]],
) -> tuple[dict[str, dict[str, Any]], dict[str, str]]:
    docs: dict[str, dict[str, Any]] = {}
    hashes: dict[str, str] = {}
    for row in rows:
        scene = str(row["scene"])
        scope = selected[(source, scene)]
        path = linked_machine(source, row)
        doc_hash = sha_file(path)
        declared = row.get("sha256")
        if declared != doc_hash:
            raise ValueError(f"{source} machine hash mismatch: {scene}")
        doc = read_json(path)
        embedded_scope = doc.get("scope")
        if embedded_scope is not None and embedded_scope != scope:
            raise ValueError(f"{source} embedded scope mismatch: {scene}")
        docs[scene] = doc
        hashes[portable(path)] = doc_hash
    return docs, hashes


def fnv1a64(data: bytes) -> int:
    value = 0xCBF29CE484222325
    for byte in data:
        value = ((value ^ byte) * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return value


def otr_op3(
    rows: list[dict[str, Any]],
    docs: dict[str, dict[str, Any]],
    selected: dict[tuple[str, str], dict[str, Any]],
) -> tuple[dict[str, Any], dict[str, str]]:
    sys.path.insert(0, str(OTR_REPLAY_DIR))
    sr = importlib.import_module("source_replay")
    from unicorn import UC_HOOK_MEM_WRITE

    all_points: list[dict[str, Any]] = []
    selected_siteonly_op3 = 0
    for row in rows:
        scene = str(row["scene"])
        doc = docs[scene]
        policy = selected[("OTR", scene)]["use_policy"]
        candidates = [
            call
            for call in doc.get("calls", [])
            if (call.get("operation") or {}).get("native") == "op3"
        ]
        if policy == "scene_uses":
            all_points.extend(
                {"scene": scene, "row": row, "doc": doc, "call": call}
                for call in candidates
            )
        elif policy == "site_only":
            admitted = {
                int(item["offset"])
                for item in doc.get("approved_sites", [])
                if item.get("status") == "selected"
            }
            selected_siteonly_op3 += sum(
                int(call["coordinate"]["start"]) in admitted for call in candidates
            )
        else:
            raise ValueError(f"Unexpected OTR policy: {scene}:{policy}")
    if selected_siteonly_op3 != 0 or len(all_points) != 31:
        raise ValueError(
            f"Unexpected selected OTR op3 count: story={len(all_points)} "
            f"site-only={selected_siteonly_op3}"
        )

    scenes = sorted({item["scene"][:-4] for item in all_points})
    source = sr.Source()
    replay = sr.RecordReplay(source, scenes)
    exe_path = Path(sr.EXE)
    if sha_file(exe_path) != sr.EXE_SHA:
        raise ValueError("OTR original ORETUBAR.EXE hash mismatch")
    point_rows: list[dict[str, Any]] = []
    original_file_hashes: dict[str, str] = {}

    for ordinal, item in enumerate(all_points, start=1):
        index_row = item["row"]
        doc = item["doc"]
        call = item["call"]
        scene_file = item["scene"]
        scene = scene_file[:-4]
        offset = int(call["coordinate"]["start"])
        end = int(call["coordinate"]["end"])
        original = call["original"]
        argument_values = call["parameters"]["values"]
        if (
            len(argument_values) != 1
            or original.get("category") != "record"
            or original.get("command") != "op3"
            or call["condition"]["native"]["kind"] != "always"
        ):
            raise ValueError(f"OTR op3 shape changed: {scene_file}@{offset}")

        original_path = source.source_pin(scene)["path"]
        original_path = Path(original_path)
        source_bytes = original_path.read_bytes()
        source_hash = sha_bytes(source_bytes)
        original_file_hashes[portable(original_path)] = source_hash
        source_manifest = doc.get("source_manifest", {})
        indexed_source_hash = str(source_manifest.get("sha256", ""))
        if source_hash != indexed_source_hash or source_manifest.get("bytes") != len(source_bytes):
            raise ValueError(f"OTR original source hash mismatch: {scene_file}")
        declared_source_path = doc.get("original_scene_reference", {}).get("source_path")
        if declared_source_path and portable(original_path) != declared_source_path:
            raise ValueError(f"OTR original source path mismatch: {scene_file}")
        raw_record = source_bytes[offset:end]
        raw_hex = raw_record.hex()
        if source_bytes[offset:end] != raw_record:
            raise ValueError(f"OTR raw source record mismatch: {scene_file}@{offset}")
        if sha_bytes(raw_record) != original["raw_sha256"]:
            raise ValueError(f"OTR record hash mismatch: {scene_file}@{offset}")

        parsed = replay.rows[scene].get(offset)
        if not parsed or parsed.get("opcode") != 3 or parsed.get("condition", {}).get("kind") != "always":
            raise ValueError(f"OTR original parser has no matching op3: {scene_file}@{offset}")
        if parsed["end"] != end or parsed["raw_sha256"] != original["raw_sha256"]:
            raise ValueError(f"OTR original record boundary mismatch: {scene_file}@{offset}")
        body_base = int(call["next"]["control"][0]["coordinate_base"])
        operand = int(argument_values[0])
        target = body_base + operand
        control = call["next"]["control"][0]
        if (
            body_base != replay.bodies[scene]
            or target != int(control["target"]["offset"])
            or not control.get("target_is_admitted")
            or not control.get("target_is_source_boundary")
            or target not in replay.rows[scene]
        ):
            raise ValueError(f"OTR op3 target proof mismatch: {scene_file}@{offset}")

        replay.enter(scene)
        flag_before = 0x13572468 + ordinal
        replay.w(sr.RECORD_CTX + 0x6548, flag_before)
        writes: list[dict[str, Any]] = []

        def on_write(uc: Any, _access: int, address: int, size: int, value: int, _data: Any) -> None:
            writes.append({
                "address": hex(address),
                "size": size,
                "value": hex(value & 0xFFFFFFFF),
                "instruction_pointer": hex(uc.reg_read(sr.UC_X86_REG_EIP)),
            })

        hook = replay.u.hook_add(UC_HOOK_MEM_WRITE, on_write)
        try:
            result = replay.record(scene, offset)
        finally:
            replay.u.hook_del(hook)

        returned = result["return_offset"]
        flag_after = replay.r(sr.RECORD_CTX + 0x6548)
        cursor_after = replay.r(sr.RECORD_CTX + 0x42C) - replay.raw_pointers[scene]
        arena_after = replay.r(sr.RECORD_CTX + 0x434)
        target_row = replay.rows[scene][target]
        if (
            returned != target
            or flag_after != 0
            or cursor_after != offset
            or arena_after != sr.ARENA
            or result["next_source"] is not None
            or result["original_functions"] != [hex(sr.RECORD_ENTRY)]
            or result["string_import_calls"]
        ):
            raise ValueError(f"OTR original op3 replay mismatch: {scene_file}@{offset}")
        flag_clears = [
            write for write in writes
            if int(write["address"], 16) == sr.RECORD_CTX + 0x6548
            and int(write["value"], 16) == 0
        ]
        arena_restores = [
            write for write in writes
            if int(write["address"], 16) == sr.RECORD_CTX + 0x434
            and int(write["value"], 16) == sr.ARENA
        ]
        if not flag_clears or not arena_restores:
            raise ValueError(f"OTR op3 write-set did not close: {scene_file}@{offset}")

        point_rows.append({
            "ordinal": ordinal,
            "selected_scope_category": "story",
            "scene": scene_file,
            "machine_index_sha256": index_row["sha256"],
            "machine_record_file": portable(linked_machine("OTR", index_row)),
            "source_file": portable(original_path),
            "source_sha256": source_hash,
            "record": {
                "start_file_offset": offset,
                "end_file_offset": end,
                "body_base_file_offset": body_base,
                "raw_hex": raw_hex,
                "raw_sha256": original["raw_sha256"],
                "condition": "always",
                "relative_operand_i32": operand,
                "computed_same_source_target_file_offset": target,
                "target_record_end_file_offset": target_row["end"],
                "target_record_sha256": target_row["raw_sha256"],
                "target_admitted": True,
                "target_record_boundary": True,
            },
            "original_executable_call": {
                "exe": str(sr.EXE),
                "exe_sha256": sr.EXE_SHA,
                "interpreter_entry": hex(sr.RECORD_ENTRY),
                "returned_file_offset": returned,
                "record_context_cursor_after": cursor_after,
                "context_state_word_0x6548_before": hex(flag_before),
                "context_state_word_0x6548_after": hex(flag_after),
                "arena_pointer_after": hex(arena_after),
                "named_native_calls": result["original_functions"],
                "string_import_calls": result["string_import_calls"],
            },
            "native_memory_write_trace": {
                "count": len(writes),
                "sha256": sha_bytes(canonical(writes)),
                "writes": writes,
                "context_state_word_clear_write": flag_clears[-1],
                "arena_restore_write": arena_restores[-1],
            },
        })

    module_inputs: dict[str, str] = {}
    for module_name in (
        "source_replay",
        "verify_control_r01",
        "lucifen_host_string_bridge",
        "lucifen_thiscall_probe",
    ):
        module = sys.modules.get(module_name)
        module_file = getattr(module, "__file__", None)
        if module_file:
            path = Path(module_file)
            module_inputs[portable(path)] = sha_file(path)
    manifest_path = Path(sr.BUNDLES).parent / "batch_manifest.json"
    manifest = read_json(manifest_path)
    replay_meta = {
        "source_file_count_checked_by_original_runner": source.source_count,
        "loaded_scene_count": len(scenes),
        "record_runner_batch_manifest": portable(manifest_path),
        "record_runner_batch_manifest_sha256": sha_file(manifest_path),
        "source_file_hash_manifest": [
            {"source": row["source"], "sha256": row["source_sha256"]}
            for row in manifest["files"]
        ],
        "original_executable": {"path": portable(exe_path), "sha256": sha_file(exe_path)},
        "replay_runtime": "original ORETUBAR.EXE machine code in isolated Unicorn memory; no game process",
    }
    return (
        {
            "rule_family": "OTR op3: unconditional same-source body-relative record jump",
            "scope": {
                "selected_scene_rows": 62,
                "selected_story_rows_with_op3": 31,
                "selected_connection_rows_with_op3": 0,
                "selected_site_only_op3": selected_siteonly_op3,
                "actual_usepoint_count": len(point_rows),
                "all_actual_usepoints_closed": len(point_rows) == 31,
            },
            "native_semantics": {
                "condition": "always for all 31",
                "argument_shape": "one signed/encoded integer interpreted relative to current source body base",
                "target_equation": "target file offset = current source body base + integer operand",
                "media_resources_on_indexed_operation": 0,
                "audio_payload_on_indexed_operation": 0,
                "timing_wait_on_indexed_operation": None,
            },
            "original_replay_summary": replay_meta,
            "per_usepoint": point_rows,
            "coverage_boundary": [
                "The original handler was directly run at every authorized OTR op3 site and returned the indexed same-source record boundary.",
                "The context word at +0x6548 was seeded with a nonzero harness sentinel and cleared by the handler at every site; arena/frame restoration also occurred. The active context cursor remains at the source record while the computed target is returned.",
                "This batch does not replay the outer player loop from the returned pointer through the target record, nor a natural GUI route or audio device.",
                "No media backend was attached. The operation's record has no indexed resource/audio/wait request; player-visible follow-on scene effects are outside this one-rule contract.",
            ],
            "count_status": "additional strict source-rule-family candidate; awaiting independent r02 review",
        },
        {
            **original_file_hashes,
            **module_inputs,
            portable(manifest_path): sha_file(manifest_path),
            portable(exe_path): sha_file(exe_path),
        },
    )


def source_token(raw: bytes, header_bytes: int, row: dict[str, Any]) -> bytes:
    pointer = int(row["raw_operand_values"][0])
    start = header_bytes + pointer
    end = raw.index(0, start)
    return raw[start:end]


def np_metadata(
    rows: list[dict[str, Any]],
    docs: dict[str, dict[str, Any]],
    selected: dict[tuple[str, str], dict[str, Any]],
) -> tuple[dict[str, Any], dict[str, str]]:
    sys.path.insert(0, str(NP_MATERIAL_DIR))
    inventory = importlib.import_module("inventory")
    decoder = importlib.import_module("scan_usages")

    evidence_path = NP_METADATA_DIR / "evidence.json"
    evidence = read_json(evidence_path)
    original_review = read_json(NP_REVIEW_DIR / "offline-review.json")
    usepoints = evidence["original_BCS_usepoints"]["uses"]
    asuka_scene = "np-v101-bgi1539:data01100.arc:start_oretuba"
    event_rows: list[dict[str, Any]] = []
    selected_siteonly_events: list[dict[str, Any]] = []
    for row in rows:
        scene = str(row["scene"])
        doc = docs[scene]
        policy = selected[("NP", scene)]["use_policy"]
        candidates = [
            event for event in doc.get("events", [])
            if event.get("operation") in {"np.call._SetSceneName", "np.call._SetDate"}
        ]
        if policy == "scene_uses":
            event_rows.extend(candidates)
        else:
            selected_siteonly_events.extend(candidates)
    if selected_siteonly_events:
        raise ValueError(
            "A selected NP site-only record contains scene metadata calls; "
            "an explicit selected source usepoint must be added before counting."
        )
    event_rows.sort(key=lambda event: int(event["site"]["CODE"]))
    if len([e for e in event_rows if e["operation"] == "np.call._SetSceneName"]) != 26:
        raise ValueError("NP selected _SetSceneName scope count changed")
    if len([e for e in event_rows if e["operation"] == "np.call._SetDate"]) != 3:
        raise ValueError("NP selected _SetDate scope count changed")
    if {e["scene"] for e in event_rows} != {asuka_scene}:
        raise ValueError("NP metadata calls escaped the selected Asuka root source")

    with inventory.open_arc(NP_ARCHIVE) as archive:
        archive_entry_count = len(archive.entries)
        entries = [entry for entry in archive.entries if entry.name == "start_oretuba"]
        if len(entries) != 1:
            raise ValueError("NP original data01100.arc lacks unique start_oretuba")
        packed = archive.read(entries[0])
        source_bytes = inventory.dsc_decompress(packed)
        decoded_rows, layout = decoder.decode("start_oretuba", source_bytes)
    source_hash = sha_bytes(source_bytes)
    packed_hash = sha_bytes(packed)
    if source_hash != "83cfb007e41e7e407c94fb996c9ecd85e93c672fe2342098177dc286f955ef49":
        raise ValueError("NP start_oretuba source hash is not the reviewed v1.01 source")
    source_calls: dict[int, dict[str, Any]] = {}
    for index, instruction in enumerate(decoded_rows):
        if instruction["opcode"] != 0x1C or index < 2:
            continue
        export = source_token(source_bytes, layout["header_bytes"], decoded_rows[index - 1])
        if export not in (b"_SetSceneName", b"_SetDate"):
            continue
        source_calls[instruction["code_offset"]] = {
            "instruction_index": index,
            "export": export.decode("ascii"),
            "call_instruction": instruction,
            "export_literal": decoded_rows[index - 1],
        }

    original_uses = {
        operation: {
            int(use["CODE"]): use
            for use in usepoints[operation]
            if use["member"] == "start_oretuba"
        }
        for operation in ("_SetSceneName", "_SetDate")
    }
    if len(original_uses["_SetSceneName"]) != 26 or len(original_uses["_SetDate"]) != 3:
        raise ValueError("NP verified original-use inventory count changed")

    names: list[dict[str, Any]] = []
    dates: list[dict[str, Any]] = []
    for event in event_rows:
        operation = str(event["operation"]).split(".")[-1]
        code = int(event["site"]["CODE"])
        source_call = source_calls.get(code)
        if not source_call or source_call["export"] != operation:
            raise ValueError(f"NP source call missing from original BCS: {operation}@{code}")
        index = int(source_call["instruction_index"])
        call_info = event["parameters"]["call"]
        if (
            call_info["source_sha256"] != source_hash
            or int(call_info["code_offset"]) != code
            or call_info["export_name"] != operation
            or int(call_info["callee_intake_count"]) != (1 if operation == "_SetSceneName" else 2)
            or call_info.get("argument_resolution") != "source_expression_sequence_complete"
        ):
            raise ValueError(f"NP machine argument contract mismatch: {operation}@{code}")

        if operation == "_SetSceneName":
            literal_row = decoded_rows[index - 2]
            if literal_row["opcode"] != 3:
                raise ValueError(f"NP scene-name source literal missing at {code}")
            literal = source_token(source_bytes, layout["header_bytes"], literal_row)
            original_use = original_uses[operation].get(code)
            expressions = call_info["callee_pop_order_expressions"]
            if (
                original_use is None
                or len(expressions) != 1
                or expressions[0]["kind"] != "source_string"
                or int(expressions[0]["pointer"]) != int(literal_row["raw_operand_values"][0])
                or int(expressions[0]["bytes"]) != len(literal)
                or expressions[0]["sha256"] != sha_bytes(literal)
                or int(original_use["name_bytes"]) != len(literal)
                or original_use["name_sha256"] != sha_bytes(literal)
                or int(original_use["name_fnv1a64"]) != fnv1a64(literal)
            ):
                raise ValueError(f"NP scene-name literal crosswalk mismatch at {code}")
            names.append({
                "scene": event["scene"],
                "CODE": code,
                "FILE": int(event["site"]["FILE"]),
                "next_CODE": int(event["next"]["lexical"]["CODE"]),
                "source_sha256": source_hash,
                "source_literal_pointer": int(literal_row["raw_operand_values"][0]),
                "source_literal_byte_length": len(literal),
                "source_literal_raw_hex": literal.hex(),
                "source_literal_sha256": sha_bytes(literal),
                "source_literal_fnv1a64": fnv1a64(literal),
                "source_literal_cp932": literal.decode("cp932"),
                "machine_expression": expressions[0],
                "machine_status": event["status"],
                "original_use_inventory_status": "matched exact source bytes, length, SHA-256 and FNV-1a64",
            })
        else:
            arg_rows = decoded_rows[index - 3:index - 1]
            if len(arg_rows) != 2 or any(arg["opcode"] != 0 for arg in arg_rows):
                raise ValueError(f"NP date literal arguments missing at {code}")
            push_order = [int(arg["raw_operand_values"][0]) for arg in arg_rows]
            pop_order = [int(value["value_i32"]) for value in call_info["callee_pop_order_expressions"]]
            original_use = original_uses[operation].get(code)
            if (
                original_use is None
                or original_use["source_order"] != push_order
                or pop_order != list(reversed(push_order))
            ):
                raise ValueError(f"NP date source/callee argument order mismatch at {code}")
            dates.append({
                "scene": event["scene"],
                "CODE": code,
                "FILE": int(event["site"]["FILE"]),
                "next_CODE": int(event["next"]["lexical"]["CODE"]),
                "source_sha256": source_hash,
                "source_push_order_month_day": push_order,
                "callee_pop_order_day_month": pop_order,
                "callee_intake_count": 2,
                "machine_status": event["status"],
            })

    evidence_writers = dict(evidence["original_BCS_BP_replay"]["metadata"]["writers"])
    writer_bindings = {
        672: "date_0211",
        6912: "date_0214",
        8440: "date_empty",
    }
    date_write_states: list[dict[str, Any]] = []
    for row in dates:
        code = row["CODE"]
        writer_name = writer_bindings.get(code)
        if writer_name is None:
            raise ValueError(f"No original handler-state trace for NP date usepoint {code}")
        writer = evidence_writers[writer_name]
        handler_trace = [
            step for step in writer["trace"]
            if (step["code"] == code and step["op"] == 28 and step["context"] == 0)
            or (step["code"] == 41196 and step["context"] == 1)
        ]
        if len(handler_trace) != 2:
            raise ValueError(f"NP original _SetDate handler trace missing at {code}")
        date_write_states.append({
            "CODE": code,
            "writer_witness": writer_name,
            "before": writer["before"],
            "after": writer["after"],
            "source_call_and_handler_trace": handler_trace,
            "state_scope": "scene name/date/timezone/face-zone metadata only",
        })

    if len(names) != 26 or len(dates) != 3:
        raise ValueError("NP direct metadata usepoints are incomplete")

    # Tie the metadata state to original consumers, while keeping raster output separate.
    recovery = evidence["stock_BP_consumer_recovery"]["recovery"]
    recoveries = []
    for state in recovery:
        recoveries.append({
            "case": state["kind"],
            "before_fields_month_day_week_effect_zone_face_zone": state["before"]["fields"],
            "after_fields_month_day_week_effect_zone_face_zone": state["after"]["fields"],
            "before_name_bytes": state["before"]["name_bytes"],
            "after_name_bytes": state["after"]["name_bytes"],
            "before_name_fnv1a64": state["before"]["name_fnv1a64"],
            "after_name_fnv1a64": state["after"]["name_fnv1a64"],
        })
    selection = evidence["stock_BP_consumer_recovery"]["selection"]
    selection_consumers = [
        {
            "consumer": f"scrslct2 FILE {0x172 if i == 0 else 0x13AB:#x}",
            "metadata_handoff": {
                "month": handoff["panel_handoff"][0],
                "day": handoff["panel_handoff"][1],
                "week_index": handoff["panel_handoff"][2],
                "scene_name_pointer_field": "C+0x1A0",
            },
            "scene_name_fnv1a64": handoff["scene_name_fnv1a64"],
            "trace_instruction_count": len(handoff["visited"]),
        }
        for i, handoff in enumerate(selection)
    ]

    selected_np_site_usepoints = [
        item for item in read_jsonl(USEPOINT_SCOPE)
        if item.get("source") == "NP" and item.get("status") == "selected"
    ]
    card_scope = [
        point for point in selected_np_site_usepoints
        if point.get("scene", "").endswith(":framework")
        and int(point.get("offset", -1)) == 6828
    ]
    if len(card_scope) != 1:
        raise ValueError("Expected selected NP framework date-card helper usepoint")
    framework_row = next(row for row in rows if row["scene"].endswith(":framework"))
    framework_doc = docs[framework_row["scene"]]
    framework_event = next(
        event for event in framework_doc["events"]
        if event.get("site", {}).get("CODE") == 6828
    )
    date_cards = []
    for resource in framework_event.get("resources", []):
        binding = resource.get("binding", {})
        caller_rows = binding.get("callers", [])
        for caller in caller_rows:
            if caller.get("scene") != asuka_scene:
                continue
            caller_offset = int(caller["site"]["CODE"])
            caller_event = next(
                event for event in docs[asuka_scene]["events"]
                if int(event["site"].get("CODE", -1)) == caller_offset
            )
            params = caller_event["parameters"]["call"]["callee_pop_order_expressions"]
            if not params or int(params[0].get("value_i32", -1)) != 1:
                raise ValueError(f"NP date-card caller does not use nonzero mode: {caller_offset}")
            date_cards.append({
                "asset_member": resource["name"],
                "asset_key": resource["asset_key"],
                "status": resource["status"],
                "condition": resource["condition"],
                "display_ms": binding.get("display_ms"),
                "chapter": binding.get("chapter"),
                "caller_CODE": caller_offset,
                "caller_mode_first_argument": int(params[0]["value_i32"]),
                "caller_source_date_writer": (
                    672 if caller_offset == 812 else 6912 if caller_offset == 7052 else None
                ),
                "work2": binding.get("work2"),
                "work3": binding.get("work3"),
                "evidence_interface": binding.get("interface"),
            })
    if {card["asset_member"] for card in date_cards} != {"ore_date_211", "ore_date_214"}:
        raise ValueError("NP selected Asuka date-card bindings changed")

    date_title_runs = evidence["original_BCS_BP_replay"]["date_title"]
    asuka_runs = [run for run in date_title_runs if run.get("route") == "start_oretuba"]
    if len(asuka_runs) != 1:
        raise ValueError("NP original date-title replay lacks unique Asuka entry")
    asuka_run = asuka_runs[0]
    if (
        int(asuka_run["work2"]) != 2
        or asuka_run["11F_service_boundary"] is not None
        or any(
            call[0] == "start_oretuba"
            for call in evidence["original_BCS_usepoints"]["calendar_CallEx_gate"]
        )
    ):
        raise ValueError("NP Asuka day-change card gate changed from reviewed condition")

    # Bind the BCS-level consumer anchors and their isolated original-state runs.
    anchors = evidence["original_BP_anchors"]
    consumer_result = {
        "selection_panel": selection_consumers,
        "save_slot_name_source": {
            "archive": "sysprg.arc",
            "member": "usdtwnd._bp",
            "file_anchors": anchors["usdtwnd"]["FILE"],
            "field": "C+0x1A0",
        },
        "log_and_snapshot_restore": {
            "scrdrv_FILE_36E": anchors["scrdrv"]["FILE"].get("36e"),
            "userdata_FILE_4E7": anchors["userdata"]["FILE"].get("4e7"),
            "isolated_slot_copy_bytes": original_review["stock_BP"]["validated_path_raw_copy"],
            "recovery_cases": recoveries,
        },
        "evidence_boundary": [
            "The original BP consumer checks pass the scene-name and date fields through selection panel values and restore them from log/save snapshots.",
            "The source-date card bindings are conditional image/resource references with a 500 ms source contract; this package does not claim a natural GUI screenshot for both individual Asuka call sites.",
            "The separate date-changing _CallEx service gate is not taken by the Asuka root because work2=2; that does not erase the ordinary chapter-entry card references above.",
            "This closes metadata field writes and source-level consumer state. It does not close all pixels, device rendering, or the full natural Asuka route.",
        ],
    }

    input_hashes: dict[str, str] = {
        portable(NP_ARCHIVE): sha_file(NP_ARCHIVE),
        portable(evidence_path): sha_file(evidence_path),
        portable(NP_METADATA_DIR / "manifest.json"): sha_file(NP_METADATA_DIR / "manifest.json"),
        portable(NP_METADATA_DIR / "verify.py"): sha_file(NP_METADATA_DIR / "verify.py"),
        portable(NP_METADATA_DIR / "probe.rs"): sha_file(NP_METADATA_DIR / "probe.rs"),
        portable(NP_METADATA_DIR / "bin03" / "source.exe"): sha_file(NP_METADATA_DIR / "bin03" / "source.exe"),
        portable(NP_METADATA_DIR / "bin03" / "build.log"): sha_file(NP_METADATA_DIR / "bin03" / "build.log"),
        portable(NP_REVIEW_DIR / "review.md"): sha_file(NP_REVIEW_DIR / "review.md"),
        portable(NP_REVIEW_DIR / "independent.py"): sha_file(NP_REVIEW_DIR / "independent.py"),
        portable(NP_REVIEW_DIR / "offline-review.json"): sha_file(NP_REVIEW_DIR / "offline-review.json"),
        portable(NP_MATERIAL_DIR / "inventory.py"): sha_file(NP_MATERIAL_DIR / "inventory.py"),
        portable(NP_MATERIAL_DIR / "scan_usages.py"): sha_file(NP_MATERIAL_DIR / "scan_usages.py"),
    }
    archive_pin = {
        "path": portable(NP_ARCHIVE),
        "sha256": input_hashes[portable(NP_ARCHIVE)],
        "packed_member_bytes": len(packed),
        "packed_member_sha256": packed_hash,
        "source_member": "start_oretuba",
        "decompressed_BCS_bytes": len(source_bytes),
        "decompressed_BCS_sha256": source_hash,
        "header_bytes": int(layout["header_bytes"]),
        "instruction_count": len(decoded_rows),
        "archive_entry_count": archive_entry_count,
        "version_scope": "pinned data01100.arc from NP 1.01 source evidence; no patched EXE behavior is substituted",
    }
    return (
        {
            "rule_families": [
                {
                    "rule_family": "NP _SetSceneName: copy exact CP932 source literal into scene-name metadata field",
                    "scope": "all 26 authorized source calls in selected Asuka route root start_oretuba",
                    "actual_usepoint_count": len(names),
                    "all_selected_arguments_closed": len(names) == 26,
                    "destination_field": "C+0x1A0; 80-byte field; source-name lengths are bounded below 0x50",
                    "source_name_byte_length_range": [
                        min(name["source_literal_byte_length"] for name in names),
                        max(name["source_literal_byte_length"] for name in names),
                    ],
                    "source_handler_export_CODE": int(evidence["original_BCS_usepoints"]["definitions"]["_SetSceneName"]),
                    "per_usepoint": names,
                    "representative_original_handler_witnesses": [
                        {"name": key, "before": value["before"], "after": value["after"],
                         "start_CODE": value["start_CODE"], "next_CODE": value["next_CODE"]}
                        for key, value in evidence_writers.items()
                        if key in {"initial_name", "first_name", "second_name", "ending_name"}
                    ],
                    "count_status": "additional strict field-write rule-family candidate; downstream raster rendering is separate",
                },
                {
                    "rule_family": "NP _SetDate: write month/day/week-index metadata tuple",
                    "scope": "all 3 authorized source calls in selected Asuka route root start_oretuba",
                    "actual_usepoint_count": len(dates),
                    "all_selected_arguments_closed": len(dates) == 3,
                    "destination_fields": {
                        "month": "C+0x1F0",
                        "day": "C+0x1F4",
                        "week_index": "C+0x1F8",
                    },
                    "handler_export_CODE": int(evidence["original_BCS_usepoints"]["definitions"]["_SetDate"]),
                    "argument_note": "The source push order is month,day; the native callee pops day,month.",
                    "per_usepoint": dates,
                    "original_handler_state_witnesses": date_write_states,
                    "day_change_call_gate": {
                        "work2": int(asuka_run["work2"]),
                        "work3": int(asuka_run["work3"]),
                        "reached_CODE": int(asuka_run["reached_CODE"]),
                        "11F_service_boundary": asuka_run["11F_service_boundary"],
                        "day_change_card_taken": False,
                    },
                    "count_status": "additional strict field-write rule-family candidate; ordinary chapter card binding is separately conditional",
                },
            ],
            "original_source": archive_pin,
            "consumer_state": consumer_result,
            "ordinary_chapter_date_card_usepoint": {
                "authorized_scope_usepoint": card_scope[0],
                "machine_event_site": framework_event["site"],
                "conditional_resources": date_cards,
                "scene_pixels_claimed": False,
            },
            "independent_review_summary": {
                "offline_review_sha256": sha_file(NP_REVIEW_DIR / "offline-review.json"),
                "independent_review_manifest_sha256": original_review["manifest"],
                "all_archive_member_count": original_review["original_survey"]["n_members"],
                "all_archive_scene_name_calls": original_review["original_survey"]["counts"]["_SetSceneName"],
                "all_archive_date_calls": original_review["original_survey"]["counts"]["_SetDate"],
                "all_archive_scene_name_byte_length_range": original_review["original_survey"]["name_len_range"],
                "asuka_original_consumer_selection_runs": len(
                    evidence["stock_BP_consumer_recovery"]["selection"]
                ),
                "asuka_original_consumer_recovery_runs": len(
                    evidence["stock_BP_consumer_recovery"]["recovery"]
                ),
            },
            "scope_note": [
                "Only source calls in selected NP scope are counted: 26 scene-name writes and 3 date writes in start_oretuba.",
                "The complete original archive survey has 68 scene-name and 21 date calls across all roots; calls outside this selected scope are not counted here.",
                "The metadata field-write rules do not imply every downstream screen, date card, or route transition is fully reproduced.",
            ],
        },
        input_hashes,
    )


def run_external_review(command: list[str]) -> dict[str, Any]:
    result = subprocess.run(
        [sys.executable, *command],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return {
        "command": [sys.executable, *command],
        "exit_code": result.returncode,
        "stdout": result.stdout.strip(),
        "stderr": result.stderr.strip(),
    }


def main() -> None:
    selected, scope_summary = selected_scope()
    otr_rows = scope_summary["indexes"]["OTR"]
    np_rows = scope_summary["indexes"]["NP"]
    otr_docs, otr_machine_hashes = check_machine_links("OTR", otr_rows, selected)
    np_docs, np_machine_hashes = check_machine_links("NP", np_rows, selected)
    otr_proof, otr_inputs = otr_op3(otr_rows, otr_docs, selected)
    np_proof, np_inputs = np_metadata(np_rows, np_docs, selected)

    # These existing checks independently reconstruct the fixed NP evidence and review.
    verification = run_external_review([str(NP_METADATA_DIR / "verify.py"), "--verify"])
    independent_review = run_external_review([str(NP_REVIEW_DIR / "independent.py")])
    if "verified" not in verification["stdout"]:
        raise ValueError("NP original evidence verifier did not report success")

    input_hashes = {
        portable(SCOPE): sha_file(SCOPE),
        portable(USEPOINT_SCOPE): sha_file(USEPOINT_SCOPE),
        portable(OTR_INDEX): sha_file(OTR_INDEX),
        portable(NP_INDEX): sha_file(NP_INDEX),
        **otr_machine_hashes,
        **np_machine_hashes,
        **otr_inputs,
        **np_inputs,
    }
    for prior in (
        RUN / "OTR" / "语义.json",
        OTR_REPLAY_DIR / "source-replay.json",
        OTR_REPLAY_DIR / "manifest.json",
        OTR_CONTROL_REVIEW / "review.md",
        OTR_CONTROL_REVIEW / "independent_check.py",
        OTR_CONTROL_REVIEW / "review-evidence.json",
        NP_REVIEW_DIR / "review.md",
        NP_REVIEW_DIR / "offline-review.json",
        RUN.parent / "跨源对照" / "演出规则掌握数-r01" / "README.md",
        RUN.parent / "跨源对照" / "演出规则掌握数-r01" / "范围用法-r01.json",
        RUN.parent / "跨源对照" / "演出规则掌握数-r01" / "复算.py",
        HERE.parent / "README.md",
        HERE.parent / "复算补充-r01.py",
        HERE.parent / "演出规则与BGM生命周期补充-r01.json",
    ):
        if prior.is_file():
            input_hashes[portable(prior)] = sha_file(prior)
    input_hashes[portable(OUT.with_name("复算补充-r02.py"))] = sha_file(
        OUT.with_name("复算补充-r02.py")
    )
    readme_path = HERE / "README.md"
    if readme_path.is_file():
        input_hashes[portable(readme_path)] = sha_file(readme_path)

    selected_scope_rows = [
        {
            "source": source,
            "scene": scene,
            "role": scope.get("role"),
            "use_policy": scope.get("use_policy"),
        }
        for (source, scene), scope in sorted(selected.items())
    ]
    result = {
        "schema": "FIVE-SOURCE-RULE-MASTERY-SUPPLEMENT-r02",
        "parent_package": "演出规则掌握数-r01",
        "claim_summary": {
            "r01_independently_reviewed_strict_lower_bound": 1,
            "new_source_rule_family_candidates": 3,
            "candidate_families": [
                "OTR op3 unconditional same-source body-relative jump",
                "NP _SetSceneName field write",
                "NP _SetDate month/day/week-index field write",
            ],
            "global_lower_bound_after_r02_independent_acceptance": 4,
            "current_r02_accepted_increment": 0,
            "strict_total": None,
            "meaning": "r02 candidate increment awaits independent review; this does not claim Godot implementation or full-scene rendering.",
        },
        "authorized_scope": {
            "scope_file": portable(SCOPE),
            "scope_sha256": sha_file(SCOPE),
            "selected_scope_rows": selected_scope_rows,
            "selected_scope_counts": scope_summary["sources"],
            "usepoint_scope_file": portable(USEPOINT_SCOPE),
            "usepoint_scope_sha256": sha_file(USEPOINT_SCOPE),
        },
        "OTR_op3": otr_proof,
        "NP_scene_metadata": np_proof,
        "existing_NP_evidence_rechecks": {
            "metadata_original_r01_verify": verification,
            "metadata_original_r01_independent_review_replay": independent_review,
        },
        "input_sha256": dict(sorted(input_hashes.items())),
        "independent_review_status": "pending for this r02 package",
        "execution_boundary": [
            "No original game GUI was started; OTR was executed as isolated original interpreter code, and NP evidence was decoded/replayed in bounded offline interpreters.",
            "All evidence concerns source-level semantics inside the accepted scope. Device pixels, audio output, complete natural routes, and Godot behavior are separate.",
        ],
    }
    OUT.write_text(
        json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(json.dumps({
        "output": portable(OUT),
        "sha256": sha_file(OUT),
        "otr_op3_usepoints": len(otr_proof["per_usepoint"]),
        "np_scene_name_usepoints": np_proof["rule_families"][0]["actual_usepoint_count"],
        "np_date_usepoints": np_proof["rule_families"][1]["actual_usepoint_count"],
        "new_family_candidates": result["claim_summary"]["new_source_rule_family_candidates"],
        "strict_total": None,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
