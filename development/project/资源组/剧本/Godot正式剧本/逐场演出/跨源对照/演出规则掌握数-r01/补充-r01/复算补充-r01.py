#!/usr/bin/env python3
"""Recompute authorized scene categories, BGM uses, and bounded strict evidence.

Run from any directory with Python 3. Reads only the accepted scene scope,
source indexes, linked machine records, the two AfterStory executables, and
already-fixed evidence documents. It does not launch a game or mutate originals.
"""

from __future__ import annotations

import collections
import hashlib
import importlib.util
import json
import struct
import sys
from pathlib import Path
from typing import Any


HERE = Path(__file__).resolve().parent
PROJECT = next(parent for parent in HERE.parents if (parent / "AGENTS.md").is_file())
GAME = PROJECT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原"
SCENES = GAME / "资源组" / "游戏资源库" / "收录范围" / "场景.jsonl"
RUN = GAME / "资源组" / "剧本" / "Godot正式剧本" / "逐场演出"
OUT = HERE / "演出规则与BGM生命周期补充-r01.json"

INDEXES = {
    "OT": RUN / "OT" / "逐场索引-r01.jsonl",
    "OTA": RUN / "OTA" / "逐场索引.jsonl",
    "OTV": RUN / "OTV" / "逐场索引.jsonl",
    "OTR": RUN / "OTR" / "逐场索引.jsonl",
    "NP": RUN / "NP" / "逐场索引.jsonl",
}

# These are authorization labels from the selected OTA scope rows, not counts.
OTA_STORY_SCOPE_ROLES = {
    "target_story_candidate",
    "opening_story",
    "hidden_story",
    "story_subcall_and_optional_replay",
    "required_entry_for_additional_story",
}
OTA_SERVICE_SCOPE_ROLES = {
    "conditional_startup_presentation",
    "data_only_declaration",
    "optional_replay_controller",
    "optional_replay_only",
    "required_conditional_opening_service_and_optional_replay",
    "required_reset_and_load_support",
    "required_root_controller",
    "required_save_load_support_optional_player_entry",
    "required_shared_functions_with_per_entry_scope",
    "required_startup",
    "required_story_selection",
    "required_story_service_at_proven_callers",
    "settings_support_optional_player_entry",
}

OTA_PROOF_DIR = Path(r"X:/E盘暂存/codex借用/临时/unified-semantics-20261114/ota-record-abi-2921")
OTA_SOURCE_CONTRACT = OTA_PROOF_DIR / "source-contract-r01.json"
OTA_R04 = OTA_PROOF_DIR / "original-r04.json"
OTA_R03 = OTA_PROOF_DIR / "original-r03.json"
OTA_R04_RELEASE = OTA_PROOF_DIR / "release-r01" / "original-r04.json"
OTA_R04_MANIFEST = OTA_PROOF_DIR / "release-r01" / "manifest.json"
OTA_PROBE = OTA_PROOF_DIR / "probe_record_abi.py"
OTA_JP_EXE = Path(r"D:/Gal/[Navel]我们没有翅膀 ~ AfterStory ~(GPT-4o translate)/OT_AFTER_.EXE")
OTA_CN_EXE = Path(r"D:/Gal/[Navel]我们没有翅膀 ~ AfterStory ~(GPT-4o translate)/OT_AFTER_CN.EXE")
OTA_SOURCE_EXPORT_DIR = Path(r"X:/E盘暂存/codex借用/临时/ota-audio-completion-production-20261101-58/candidate/game/ota_bulk_bundles")


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def portable(path: Path) -> str:
    try:
        return path.resolve().relative_to(PROJECT.resolve()).as_posix()
    except ValueError:
        return str(path)


def machine_path(source: str, row: dict[str, Any]) -> Path:
    field = "file" if source == "OT" else ("machine" if row.get("machine") else "path")
    rel = row.get(field)
    if not rel:
        raise ValueError(f"Missing linked machine path for {source}:{row.get('scene')}")
    return RUN / source / rel


def scope_category(source: str, scope: dict[str, Any]) -> tuple[str, str]:
    role = scope.get("role")
    policy = scope.get("use_policy")
    details = scope.get("details") or {}
    if source == "OT":
        source_role = details.get("source_role")
        if source_role == "plot":
            return "story", f"scope.details.source_role={source_role}"
        if source_role in {"system_code", "variable_declarations"}:
            return "service", f"scope.details.source_role={source_role}"
        raise ValueError(f"Unclassified selected OT scope role: {scope}")
    if source == "OTA":
        source_role = details.get("source_role")
        if source_role in OTA_STORY_SCOPE_ROLES:
            return "story", f"scope.details.source_role={source_role}"
        if source_role in OTA_SERVICE_SCOPE_ROLES:
            return "service", f"scope.details.source_role={source_role}"
        raise ValueError(f"Unclassified selected OTA scope role: {scope}")
    if role == "exclusive":
        return "story", f"scope.role={role}"
    if role == "required_connection" and source == "NP" and policy == "scene_uses":
        return "service", f"scope.role={role};scope.use_policy={policy}"
    if role == "required_connection":
        return "connectors", f"scope.role={role};scope.use_policy={policy}"
    raise ValueError(f"Unclassified selected {source} scope role: {scope}")


def check_scope_and_indexes() -> tuple[dict[str, list[dict[str, Any]]], dict[str, str], dict[str, list[dict[str, Any]]]]:
    scope_rows = read_jsonl(SCENES)
    selected: dict[tuple[str, str], dict[str, Any]] = {}
    for item in scope_rows:
        if item.get("status") != "selected":
            continue
        key = (str(item.get("source")), str(item.get("scene")))
        if key in selected:
            raise ValueError(f"Duplicate selected scope key: {key}")
        selected[key] = item

    scene_manifest: dict[str, list[dict[str, Any]]] = {}
    input_hashes: dict[str, str] = {portable(SCENES): sha256(SCENES)}
    indexes: dict[str, list[dict[str, Any]]] = {}
    categories: dict[str, collections.Counter[str]] = {s: collections.Counter() for s in INDEXES}

    for source, path in INDEXES.items():
        rows = read_jsonl(path)
        keys = [(source, str(row.get("scene"))) for row in rows]
        if len(keys) != len(set(keys)):
            raise ValueError(f"Duplicate index scene key in {source}")
        expected = {key for key in selected if key[0] == source}
        observed = set(keys)
        if observed != expected:
            raise ValueError(
                f"Scope/index key mismatch for {source}: "
                f"missing={sorted(expected-observed)[:4]} extra={sorted(observed-expected)[:4]}"
            )
        indexes[source] = rows
        input_hashes[portable(path)] = sha256(path)
        scene_records: list[dict[str, Any]] = []
        for row in rows:
            key = (source, str(row["scene"]))
            scope = selected[key]
            category, basis = scope_category(source, scope)
            categories[source][category] += 1
            linked = machine_path(source, row)
            if not linked.is_file():
                raise FileNotFoundError(linked)
            actual_machine_hash = sha256(linked)
            machine = read_json(linked)
            expected_hash = row.get("execution_sha256") if source == "OT" else row.get("sha256")
            if source == "OT":
                if machine.get("source_sha256") != row.get("source_sha256") or machine.get("execution_sha256") != row.get("execution_sha256"):
                    raise ValueError(f"OT index/source execution fingerprint mismatch: {row['scene']}")
            elif expected_hash and actual_machine_hash != expected_hash:
                raise ValueError(f"Linked machine SHA mismatch: {source}:{row['scene']}")
            # The copied scope record inside machine sources must still equal the
            # authoritative selected row where that field exists.
            embedded_scope = machine.get("scope")
            if isinstance(embedded_scope, dict) and embedded_scope.get("source") == source:
                if embedded_scope != scope:
                    raise ValueError(f"Embedded/authorized scope mismatch: {source}:{row['scene']}")
            if source in {"OTV", "OTR", "NP"} and row.get("use_policy") != scope.get("use_policy"):
                raise ValueError(f"Index/scope use_policy mismatch: {source}:{row['scene']}")
            if source == "OT" and row.get("source_role") != (scope.get("details") or {}).get("source_role"):
                raise ValueError(f"Index/scope source_role mismatch: OT:{row['scene']}")
            if source == "OTA" and row.get("use_policy") != scope.get("use_policy"):
                raise ValueError(f"Index/scope use_policy mismatch: OTA:{row['scene']}")
            input_hashes[portable(linked)] = actual_machine_hash
            scene_records.append({
                "source": source,
                "scene": row["scene"],
                "category": category,
                "classification_basis": basis,
                "authorized_role": scope.get("role"),
                "authorized_use_policy": scope.get("use_policy"),
                "authorized_source_role": (scope.get("details") or {}).get("source_role"),
                "index_scene": row["scene"],
                "index_machine_ref": row.get("file") or row.get("machine") or row.get("path"),
                "index_declared_execution_sha256": expected_hash if source == "OT" else None,
                "index_declared_machine_sha256": expected_hash if source != "OT" else None,
                "verified_machine_sha256": actual_machine_hash,
            })
        scene_manifest[source] = scene_records

    all_category_counts = {
        source: {name: categories[source][name] for name in ("story", "connectors", "service")}
        for source in INDEXES
    }
    all_category_counts["ALL"] = {
        name: sum(categories[source][name] for source in INDEXES)
        for name in ("story", "connectors", "service")
    }
    return scene_manifest, input_hashes, {"counts": all_category_counts, "indexes": indexes}


def native_name(event: dict[str, Any]) -> str | None:
    operation = event.get("operation")
    if isinstance(operation, str):
        return operation
    if isinstance(operation, dict):
        name = operation.get("native") or operation.get("id") or operation.get("name")
        return str(name) if name is not None else None
    return None


def ota_param_projection(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for item in items:
        out.append({
            "kind": item.get("kind"),
            "signed": item.get("signed"),
            "raw_u32": item.get("raw_u32"),
            "tag": item.get("tag"),
            "selector": item.get("selector"),
        })
    return out


def np_param_projection(event: dict[str, Any]) -> list[dict[str, Any]]:
    call = (event.get("parameters") or {}).get("call") or {}
    return [
        {
            "kind": item.get("kind"),
            "value_i32": item.get("value_i32"),
            "safe_ascii_identifier": item.get("safe_ascii_identifier"),
            "bytes": item.get("bytes"),
            "sha256": item.get("sha256"),
            "value_resolution": item.get("value_resolution"),
        }
        for item in call.get("callee_pop_order_expressions", [])
    ]


def bgm_uses(source: str, category: str, scene: str, machine: dict[str, Any]) -> list[dict[str, Any]]:
    uses: list[dict[str, Any]] = []
    if source in {"OT", "OTV", "OTR"}:
        items = machine.get("calls", [])
    else:
        items = machine.get("events", [])
    for item in items:
        if source == "OT":
            function = item.get("function")
            if function not in {"FUNC_LIB+128512", "FUNC_LIB+129748"}:
                continue
            performance = item.get("performance") or {}
            uses.append({
                "source": source,
                "category": category,
                "scene": scene,
                "operation": "bgm.request" if function == "FUNC_LIB+128512" else "bgm.transition_wait",
                "native_target": function,
                "site": item.get("pc"),
                "parameters": performance.get("args"),
                "parameter_shape_status": "decoded" if isinstance(performance.get("args"), dict) else "missing_in_linked_call_record",
                "raw_stack_top_first": item.get("stack_top_first"),
                "parent_call_return_pc": item.get("call_return_pc"),
                "after_cleanup_pc": item.get("after_cleanup_pc"),
                "use_ids": item.get("use_ids", []),
                "condition": item.get("exact_guard"),
            })
        elif source == "OTA":
            name = item.get("operation")
            if name not in {"ota.op.115", "ota.op.116"}:
                continue
            uses.append({
                "source": source,
                "category": category,
                "scene": scene,
                "operation": name,
                "site": (item.get("site") or {}).get("offset"),
                "parameters": ota_param_projection(item.get("parameters", [])),
                "wire_shape": (item.get("original") or {}).get("wire_shape"),
                "condition": item.get("condition"),
                "resources": [r.get("asset_key") for r in item.get("resources", [])],
                "wait_or_next": item.get("next"),
                "source_sha256": (item.get("original") or {}).get("source_sha256"),
                "record_sha256": (item.get("original") or {}).get("record_sha256"),
                "verification_limits": item.get("verification_limits", []),
            })
        elif source == "OTV":
            native = native_name(item)
            if native not in {"BgmPlay", "BgmStop"}:
                continue
            audio = item.get("audio") or {}
            uses.append({
                "source": source,
                "category": category,
                "scene": scene,
                "operation": native,
                "site": (item.get("coordinate") or {}).get("site"),
                "parameters": {"BGM": audio.get("play_cue"), "Div": audio.get("div_ticks")},
                "audio_contract": audio,
                "condition": item.get("condition"),
                "wait_or_next": item.get("next"),
                "host_wait": ((item.get("host_dispatch") or {}).get("step") or {}).get("wait"),
            })
        elif source == "OTR":
            native = native_name(item)
            if native not in {"op116", "op117"}:
                continue
            audio = item.get("audio") or {}
            step = ((item.get("host_dispatch") or {}).get("step") or {})
            uses.append({
                "source": source,
                "category": category,
                "scene": scene,
                "operation": native,
                "site": (item.get("coordinate") or {}).get("site"),
                "parameters": audio.get("wire_order"),
                "audio_contract": audio,
                "condition": item.get("condition"),
                "host_wait": step.get("wait"),
                "wait_or_next": item.get("next"),
                "source_sha256": (item.get("original") or {}).get("source_sha256"),
                "record_sha256": (item.get("original") or {}).get("record_sha256"),
            })
        else:  # NP
            name = native_name(item)
            if name not in {"np.call._PlayBGM", "np.call._FadeBGM", "np.call._StopBGM"}:
                continue
            params = np_param_projection(item)
            uses.append({
                "source": source,
                "category": category,
                "scene": scene,
                "operation": name,
                "site": (item.get("site") or {}).get("CODE"),
                "parameters_callee_pop_order": params,
                "parameter_values": [p.get("safe_ascii_identifier") if p.get("safe_ascii_identifier") is not None else p.get("value_i32") for p in params],
                "condition": item.get("condition"),
                "resources": [r.get("asset_key") for r in item.get("resources", [])],
                "wait_or_next": item.get("next"),
                "source_sha256": ((item.get("parameters") or {}).get("call") or {}).get("source_sha256"),
            })
    return uses


def canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def summarize_bgm(indexes: dict[str, list[dict[str, Any]]], scene_manifest: dict[str, list[dict[str, Any]]], input_hashes: dict[str, str]) -> dict[str, Any]:
    uses_by_source: dict[str, list[dict[str, Any]]] = {source: [] for source in INDEXES}
    for source, rows in indexes.items():
        category_by_scene = {x["scene"]: x["category"] for x in scene_manifest[source]}
        for row in rows:
            path = machine_path(source, row)
            machine = read_json(path)
            uses_by_source[source].extend(bgm_uses(source, category_by_scene[row["scene"]], row["scene"], machine))

    result: dict[str, Any] = {"use_point_total_not_rule_count": 0, "sources": {}}
    for source, uses in uses_by_source.items():
        by_operation: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
        for item in uses:
            by_operation[item["operation"]].append(item)
        operation_summaries: dict[str, Any] = {}
        for operation, group in sorted(by_operation.items()):
            category_counts = collections.Counter(item["category"] for item in group)
            shapes = collections.Counter(canonical(item.get("parameter_values") if item["source"] == "NP" else item.get("parameters")) for item in group)
            operation_summaries[operation] = {
                "use_point_count": len(group),
                "use_points_by_authorized_category": dict(sorted(category_counts.items())),
                "parameter_shape_count": len(shapes),
                "parameter_shape_frequency": [
                    {"parameters": json.loads(shape), "count": count}
                    for shape, count in sorted(shapes.items(), key=lambda pair: pair[0])
                ],
                "parameter_shape_basis": "parameter_values in original callee-pop order" if source == "NP" else "native/source parameters as recorded per use point",
                "parameter_decoding_missing_count": sum(item.get("parameter_shape_status") == "missing_in_linked_call_record" for item in group),
                "use_points": group,
            }
        result["sources"][source] = {
            "use_point_count": len(uses),
            "by_authorized_category": dict(sorted(collections.Counter(item["category"] for item in uses).items())),
            "operations": operation_summaries,
        }
        result["use_point_total_not_rule_count"] += len(uses)
    return result


def parse_pe(path: Path) -> dict[str, Any]:
    data = path.read_bytes()
    if data[:2] != b"MZ":
        raise ValueError(f"Not a PE image: {path}")
    pe_offset = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe_offset:pe_offset + 4] != b"PE\0\0":
        raise ValueError(f"Missing PE signature: {path}")
    coff = pe_offset + 4
    section_count = struct.unpack_from("<H", data, coff + 2)[0]
    optional_size = struct.unpack_from("<H", data, coff + 16)[0]
    optional = coff + 20
    magic = struct.unpack_from("<H", data, optional)[0]
    if magic != 0x10B:
        raise ValueError(f"Expected PE32 image: {path}")
    image_base = struct.unpack_from("<I", data, optional + 28)[0]
    section_table = optional + optional_size
    sections = []
    for index in range(section_count):
        off = section_table + index * 40
        name = data[off:off + 8].split(b"\0", 1)[0].decode("ascii", errors="replace")
        virtual_size, virtual_address, raw_size, raw_pointer = struct.unpack_from("<IIII", data, off + 8)
        characteristics = struct.unpack_from("<I", data, off + 36)[0]
        raw = data[raw_pointer:raw_pointer + raw_size]
        sections.append({
            "name": name,
            "rva": virtual_address,
            "virtual_size": virtual_size,
            "raw_size": raw_size,
            "raw_pointer": raw_pointer,
            "characteristics": characteristics,
            "sha256": hashlib.sha256(raw).hexdigest(),
            "raw": raw,
        })

    def rva_offset(rva: int) -> int:
        for section in sections:
            if section["rva"] <= rva < section["rva"] + section["raw_size"]:
                return section["raw_pointer"] + rva - section["rva"]
        raise ValueError(f"RVA 0x{rva:X} not backed by a section: {path}")

    def va_bytes(va: int, length: int) -> bytes:
        rva = va - image_base
        off = rva_offset(rva)
        return data[off:off + length]

    return {
        "path": str(path),
        "file_sha256": hashlib.sha256(data).hexdigest(),
        "image_base": image_base,
        "sections": sections,
        "va_bytes": va_bytes,
    }


def executable_bridge() -> dict[str, Any]:
    jp = parse_pe(OTA_JP_EXE)
    cn = parse_pe(OTA_CN_EXE)
    jp_sections = {s["name"]: s for s in jp["sections"]}
    cn_sections = {s["name"]: s for s in cn["sections"]}
    jp_text = jp_sections[".text"]
    cn_text = cn_sections[".text"]
    if jp["image_base"] != cn["image_base"]:
        raise ValueError("JP/CN ImageBase mismatch")
    if (jp_text["rva"], jp_text["raw_size"], jp_text["sha256"]) != (cn_text["rva"], cn_text["raw_size"], cn_text["sha256"]):
        raise ValueError("JP/CN .text section differs")
    same_common_sections = []
    for name in sorted(set(jp_sections) & set(cn_sections)):
        a, b = jp_sections[name], cn_sections[name]
        same = (a["rva"], a["raw_size"], a["sha256"]) == (b["rva"], b["raw_size"], b["sha256"])
        same_common_sections.append({"name": name, "same_rva_raw_size_and_bytes": same, "rva": a["rva"], "raw_size": a["raw_size"], "sha256": a["sha256"] if same else None})
    cn_only = [s for s in cn["sections"] if s["name"] not in jp_sections]
    low_dispatch_table_va = 0x432A8C
    low_dispatch = [struct.unpack("<I", jp["va_bytes"](low_dispatch_table_va + i * 4, 4))[0] for i in range(4)]
    if low_dispatch[3] != 0x432832:
        raise ValueError(f"Low dispatch slot 3 is not 0x432832: {low_dispatch}")
    address_windows = {}
    for name, va in {
        "dispatch_setup": 0x432821,
        "op3_handler": 0x432832,
        "parent_loop": 0x4322D0,
        "low_dispatch_table": low_dispatch_table_va,
    }.items():
        jp_bytes = jp["va_bytes"](va, 32)
        cn_bytes = cn["va_bytes"](va, 32)
        address_windows[name] = {
            "va": hex(va),
            "bytes_hex_jp": jp_bytes.hex(),
            "sha256_jp": hashlib.sha256(jp_bytes).hexdigest(),
            "sha256_cn": hashlib.sha256(cn_bytes).hexdigest(),
            "same_bytes": jp_bytes == cn_bytes,
        }
    return {
        "primary_source_executable": {
            "path": jp["path"],
            "sha256": jp["file_sha256"],
            "image_base": hex(jp["image_base"]),
        },
        "controlled_probe_executable_only_as_side_evidence": {
            "path": cn["path"],
            "sha256": cn["file_sha256"],
            "image_base": hex(cn["image_base"]),
        },
        "shared_text": {
            "rva": hex(jp_text["rva"]),
            "raw_size_bytes": jp_text["raw_size"],
            "sha256": jp_text["sha256"],
            "identical": jp_text["raw"] == cn_text["raw"],
        },
        "same_common_sections": same_common_sections,
        "cn_only_sections": [
            {k: v for k, v in item.items() if k != "raw"}
            for item in cn_only
        ],
        "low_dispatch_table_va": hex(low_dispatch_table_va),
        "low_dispatch_targets": [hex(value) for value in low_dispatch],
        "address_windows": address_windows,
        "bridge_limit": "Static same-byte .text path only. The CN-only .detour section and loaded runtime hooks are not proved globally equivalent; the JP executable is the primary processor and dispatch evidence.",
    }


def assigned_scene_bundle(export_path: Path) -> dict[str, Any]:
    tools_dir = GAME / "编程组" / "统一运行底座" / "tools"
    if not tools_dir.is_dir():
        raise FileNotFoundError(tools_dir)
    sys.path.insert(0, str(tools_dir))
    from semantic_coverage_data import assigned_data
    assigned = assigned_data(export_path.read_text(encoding="utf-8-sig"), "RSceneBundleData")
    if not assigned:
        raise ValueError(f"No RSceneBundleData in {export_path}")
    return assigned[0]


def ota_op3_proof(indexes: dict[str, list[dict[str, Any]]], scope_manifest: dict[str, list[dict[str, Any]]], input_hashes: dict[str, str]) -> dict[str, Any]:
    source_contract = read_json(OTA_SOURCE_CONTRACT)
    r04 = read_json(OTA_R04)
    r03 = read_json(OTA_R03)
    manual_pointer = read_json(RUN / "OTA" / "规则.json").get("ota.opcodes", {})
    manual_path = Path(manual_pointer.get("path", ""))
    manual_hash = sha256(manual_path) if manual_path.is_file() else None
    if manual_pointer.get("sha256") != manual_hash:
        raise ValueError("OTA manual hash does not match the current rules pointer")
    manual = read_json(manual_path)
    manual_rule = next((item for item in manual.get("rules", []) if item.get("op") == 3), None)

    r04_cases = {(c.get("scene"), c.get("source_offset")): c for c in r04.get("cases", []) if c.get("opcode") == 3}
    r03_cases = {(c.get("scene"), c.get("source_offset")): c for c in r03.get("cases", []) if c.get("opcode") == 3}
    r04_parents = {(c.get("scene"), c.get("entry")): c for c in r04.get("parent_cases", []) if c.get("opcode") == 3}
    r03_parents = {(c.get("scene"), c.get("entry")): c for c in r03.get("parent_cases", []) if c.get("opcode") == 3}
    observed: list[dict[str, Any]] = []
    for row in indexes["OTA"]:
        machine = read_json(machine_path("OTA", row))
        for event in machine.get("events", []):
            if event.get("operation") != "ota.op.3":
                continue
            offset = (event.get("site") or {}).get("offset")
            key = (row.get("scene"), offset)
            a, b = r04_cases.get(key), r03_cases.get(key)
            p4, p3 = r04_parents.get(key), r03_parents.get(key)
            if not all((a, b, p4, p3)):
                raise ValueError(f"OTA op3 original probe crosswalk missing: {key}")
            source_export = OTA_SOURCE_EXPORT_DIR / f"{row['scene']}.tjs"
            if not source_export.is_file():
                raise FileNotFoundError(f"Missing original source export: {source_export}")
            input_hashes[portable(source_export)] = sha256(source_export)
            bundle = assigned_scene_bundle(source_export)
            bundle_source = bundle.get("source") or {}
            source_bytes = bytes.fromhex(bundle_source.get("hex", ""))
            source_data_hash = hashlib.sha256(source_bytes).hexdigest()
            source_record = next((r for r in bundle.get("records", []) if r.get("start") == offset), None)
            if source_record is None:
                raise ValueError(f"Original source record missing at {key}")
            source_record_bytes = source_bytes[source_record["start"]:source_record["end"]]
            raw_record_sha = hashlib.sha256(source_record_bytes).hexdigest()
            source_record_operand = ((source_record.get("items") or [{}])[0]).get("value")
            params = event.get("parameters", [])
            value = params[0].get("signed") if params else None
            target = ((event.get("next") or {}).get("control") or {}).get("if_taken") or {}
            target_text = target.get("position")
            target_offset = int(target_text.rsplit("@", 1)[1]) if isinstance(target_text, str) and "@" in target_text else None
            source_sha = (event.get("original") or {}).get("source_sha256")
            record_sha = (event.get("original") or {}).get("record_sha256")
            checks = {
                "source_scope_selected": any(x["scene"] == row["scene"] for x in scope_manifest["OTA"]),
                "condition_always": (event.get("condition") or {}).get("kind") == "always",
                "local_relative_rule": ((event.get("next") or {}).get("control") or {}).get("native_rule") == "local_relative",
                "target_matches_r04_and_r03": target_offset == a.get("expected_return_offset") == b.get("expected_return_offset"),
                "source_sha_matches_r04_and_r03": source_sha == a.get("source_sha256") == b.get("source_sha256"),
                "record_sha_matches_r04_and_r03": record_sha == a.get("raw_sha256") == b.get("raw_sha256"),
                "japanese_source_bundle_matches_index": bundle_source.get("sha256") == source_sha == source_data_hash == a.get("source_sha256"),
                "japanese_source_record_matches_index_and_probes": raw_record_sha == source_record.get("raw_sha256") == record_sha == a.get("raw_sha256") == b.get("raw_sha256"),
                "japanese_source_parameter_matches_index": source_record_operand == value,
                "integer_matches_r04": value == (a.get("slots") or [{}])[0].get("value"),
                "r04_processor_return_and_stack_checks": all((a.get("checks") or {}).values()) and a.get("native_status") == 0,
                "r04_parent_resumes_at_same_target": p4.get("parent_resume_cursor") == target_offset and p4.get("native_status") == 0,
                "r03_parent_resumes_at_same_target": p3.get("parent_resume_cursor") == target_offset and p3.get("native_status") == 0,
            }
            observed.append({
                "scene": row["scene"],
                "site_offset": offset,
                "integer_operand": value,
                "source_sha256": source_sha,
                "record_sha256": record_sha,
                "japanese_source_export_path": str(source_export),
                "japanese_source_export_file_sha256": sha256(source_export),
                "japanese_source_tob_name": bundle_source.get("name"),
                "japanese_source_tob_sha256": source_data_hash,
                "japanese_source_tob_record_sha256": raw_record_sha,
                "japanese_source_tob_record_hex": source_record_bytes.hex(),
                "japanese_source_parameter": source_record_operand,
                "target_offset": target_offset,
                "target_position_ref": target_text,
                "target_kind": target.get("id"),
                "all_crosschecks_pass": all(checks.values()),
                "crosschecks": checks,
            })
    expected_r04_exe_sha = source_contract.get("source_exe", {}).get("sha256")
    jp_cn = executable_bridge()
    contract_action = source_contract.get("actions", {}).get("3", {})
    contract_shape_ok = (
        contract_action.get("branch", "").startswith("0x432832")
        and "body-relative" in contract_action.get("parameter", "")
        and "ctx434" in contract_action.get("return", "").lower().replace("+", "")
        and "432A8C" in contract_action.get("branch", "")
        and jp_cn["shared_text"]["identical"]
        and jp_cn["low_dispatch_targets"][3] == "0x432832"
    )
    original_crosschecks_ok = bool(observed) and all(x["all_crosschecks_pass"] for x in observed)
    r04_release_hash = sha256(OTA_R04_RELEASE) if OTA_R04_RELEASE.is_file() else None
    r04_main_hash = sha256(OTA_R04)
    proof_inputs = {
        "source_contract": OTA_SOURCE_CONTRACT,
        "original_r04": OTA_R04,
        "original_r03": OTA_R03,
        "r04_release_copy": OTA_R04_RELEASE,
        "r04_release_manifest": OTA_R04_MANIFEST,
        "probe_generator": OTA_PROBE,
        "japanese_executable": OTA_JP_EXE,
        "chinese_probe_executable": OTA_CN_EXE,
        "accepted_r06a_opcode_manual": manual_path,
        "independent_review_record": PROJECT / "工程记录" / "2026-11-28_对于五源演出规则掌握数r01的独立核对.md",
    }
    for label, path in proof_inputs.items():
        if not path.is_file():
            raise FileNotFoundError(f"Missing fixed op3 proof input {label}: {path}")
        input_hashes[portable(path)] = sha256(path)
    independent_review_path = proof_inputs["independent_review_record"]
    independent_review_text = independent_review_path.read_text(encoding="utf-8-sig")
    independent_review_affirms_op3 = "来源级严格下界 ≥1" in independent_review_text and "结论本身成立" in independent_review_text
    manual_site_count = manual_rule.get("sites_in_3212") if manual_rule else None
    manual_gaps = manual_rule.get("gap_ids") if manual_rule else None
    r04_cases_ok = len(r04_cases) == len(observed) and len(r04_parents) == len(observed)
    r03_cases_ok = len(r03_cases) == len(observed) and len(r03_parents) == len(observed)
    exe_hashes_ok = (
        r04.get("exe_sha256") == expected_r04_exe_sha == jp_cn["controlled_probe_executable_only_as_side_evidence"]["sha256"]
        and r03.get("exe_sha256") == expected_r04_exe_sha
    )
    strict_proof = (
        len(observed) > 0 and original_crosschecks_ok and contract_shape_ok
        and r04_cases_ok and r03_cases_ok and exe_hashes_ok
        and manual_site_count == len(observed) and manual_gaps == []
        and independent_review_affirms_op3
        and jp_cn["primary_source_executable"]["sha256"] == "38acc9b2f2aa2b8c6f1746c693f53dacb3489bdee5343e90a1cfd92e9bb6b6b5"
        and jp_cn["controlled_probe_executable_only_as_side_evidence"]["sha256"] == "92fce0231fcbceeb00d13544dcea6c7ac2a1d66c1819d7a6216edf3cfb3d25f5"
    )
    return {
        "rule_family": "OTA op3 — unconditional local-relative cursor jump",
        "strictly_proven_source_rule_family_lower_bound_contribution": 1 if strict_proof else None,
        "strict_total": None,
        "scope": "All actual op3 use points in the selected OTA scene index, with source effects bounded to dispatch, target cursor, status/frame restoration, and parent loop continuation.",
        "source_contract_state_as_recorded": source_contract.get("review_status"),
        "source_processor_contract": contract_action,
        "original_r04_sha256": r04_main_hash,
        "original_r04_release_copy_sha256": r04_release_hash,
        "original_r04_release_copy_matches": r04_release_hash == r04_main_hash,
        "original_r03_sha256": sha256(OTA_R03),
        "source_contract_sha256": sha256(OTA_SOURCE_CONTRACT),
        "parent_loop_contract": source_contract.get("parent"),
        "jp_cn_executable_bridge": jp_cn,
        "r04_controlled_execution_scope": r04.get("scope"),
        "r03_controlled_execution_scope": r03.get("scope"),
        "r06a_manual": {
            "path": str(manual_path),
            "sha256": manual_hash,
            "sites_in_3212": manual_site_count,
            "gap_ids": manual_gaps,
        },
        "use_point_count_from_selected_index": len(observed),
        "all_use_points_crosscheck": original_crosschecks_ok,
        "prior_independent_review": {
            "path": str(independent_review_path),
            "sha256": sha256(independent_review_path),
            "affirms_op3_source_lower_bound": independent_review_affirms_op3,
            "scope_note": "The prior review accepted the OTA op3 source-level lower-bound conclusion but requested this evidence-binding supplement; this new supplement is still subject to its own review.",
        },
        "use_points": observed,
        "proof_inputs": {name: {"path": str(path), "sha256": sha256(path)} for name, path in proof_inputs.items()},
        "limitations": [
            "The Japanese original executable is primary for the processor, low dispatch, five source inputs, and direct static code path.",
            "The r03/r04 Unicorn outputs ran against the Chinese executable and are finite controlled corroboration for exact inputs, return cursor, frame/status, and parent-loop state; they do not establish global JP/CN runtime equivalence or natural playthrough.",
            "The Chinese executable has an additional non-executable .detour section. Runtime-loaded hooks, device output, the contents of the five successor scenes, and full-route natural input are outside this strict op3 claim.",
            "The source-contract JSON itself records review_status=pending; its processor statements are bound here to the JP PE bytes and the fixed independent review record. This claim does not rely on the JSON status field as an acceptance label.",
        ],
        "ota_op3_source_lower_bound_recomputable": strict_proof,
    }


def metadata_candidates(indexes: dict[str, list[dict[str, Any]]], input_hashes: dict[str, str]) -> dict[str, Any]:
    rules = read_json(RUN / "NP" / "规则.json")
    wanted = {"np.call._SetSceneName", "np.call._SetDate"}
    found: dict[str, list[dict[str, Any]]] = {name: [] for name in wanted}
    for row in indexes["NP"]:
        machine = read_json(machine_path("NP", row))
        for event in machine.get("events", []):
            name = native_name(event)
            if name not in wanted:
                continue
            params = np_param_projection(event)
            found[name].append({
                "scene": row["scene"],
                "site": (event.get("site") or {}).get("CODE"),
                "parameters": params,
                "source_sha256": ((event.get("parameters") or {}).get("call") or {}).get("source_sha256"),
                "source_status": event.get("status"),
                "open_items": event.get("open_items", []),
            })
    review_paths = set()
    operations = {}
    for name, uses in found.items():
        entry = rules.get(name, {})
        for path in (entry.get("original_contract"),):
            if path:
                review_paths.add(Path(path))
        operations[name] = {
            "use_point_count_from_selected_index": len(uses),
            "current_rule": entry.get("current_rule"),
            "original_contract": entry.get("original_contract"),
            "source_statuses": dict(collections.Counter(x["source_status"] for x in uses)),
            "complete_source_argument_slices": all(all(p.get("value_resolution") for p in x["parameters"]) for x in uses),
            "use_points": uses,
        }
    review_hashes = {}
    for path in sorted(review_paths, key=str):
        if path.is_file():
            input_hashes[portable(path)] = sha256(path)
            review_hashes[str(path)] = sha256(path)
        else:
            review_hashes[str(path)] = None
    return {
        "candidate_rule_families": len(operations),
        "candidate_family_names": sorted(operations),
        "candidate_status": "candidate_for_independent_review; excluded from the accepted strict lower bound",
        "effect_boundary": "Only each source rule's own visible metadata field write is in scope; downstream card, scene, picture, or audio rendering is explicitly not included.",
        "operations": operations,
        "review_input_sha256": review_hashes,
    }


def otr_op3_candidate(indexes: dict[str, list[dict[str, Any]]], input_hashes: dict[str, str]) -> dict[str, Any]:
    rules_path = RUN / "OTR" / "语义.json"
    rule = read_json(rules_path).get("op3", {})
    review_path = Path(rule.get("evidence_path", ""))
    if review_path.is_file():
        input_hashes[portable(review_path)] = sha256(review_path)
    uses: list[dict[str, Any]] = []
    for row in indexes["OTR"]:
        machine = read_json(machine_path("OTR", row))
        for call in machine.get("calls", []):
            operation = call.get("operation") or {}
            if not isinstance(operation, dict) or operation.get("native") != "op3":
                continue
            control = (call.get("next") or {}).get("control") or []
            jump = control[0] if isinstance(control, list) and control else (control if isinstance(control, dict) else {})
            uses.append({
                "scene": row["scene"],
                "site": (call.get("coordinate") or {}).get("site"),
                "condition": ((call.get("condition") or {}).get("native") or {}).get("kind"),
                "relative_operand": jump.get("relative_operand"),
                "coordinate_base": jump.get("coordinate_base"),
                "target": jump.get("target"),
                "target_is_admitted": jump.get("target_is_admitted"),
                "target_is_source_boundary": jump.get("target_is_source_boundary"),
                "resources": call.get("resources", []),
                "audio": call.get("audio"),
                "record_sha256": (call.get("original") or {}).get("raw_sha256"),
            })
    return {
        "candidate_status": "not included in the accepted strict lower bound pending a package-level binding of the original handler/write set and all admitted use points",
        "rule_family": "OTR op3 — body-relative local jump",
        "use_point_count_from_selected_index": len(uses),
        "all_use_points_unconditional": bool(uses) and all(x["condition"] == "always" for x in uses),
        "all_targets_admitted_and_source_boundaries": bool(uses) and all(x["target_is_admitted"] and x["target_is_source_boundary"] for x in uses),
        "media_absent_at_op3_call_sites": bool(uses) and all(not x["resources"] and not x["audio"] for x in uses),
        "source_rule_status": rule.get("status"),
        "source_rule_note": rule.get("note"),
        "independent_review_path": str(review_path),
        "independent_review_sha256": sha256(review_path) if review_path.is_file() else None,
        "use_points": uses,
    }


def source_rule_reviews(input_hashes: dict[str, str]) -> dict[str, Any]:
    sources: dict[str, Any] = {}
    source_files = {
        "OT": [RUN / "OT" / "规则说明-r01.json", RUN / "OT" / "README.md"],
        "OTA": [RUN / "OTA" / "规则.json", RUN / "OTA" / "独审-原位画音与输入等待-ota-waits-r02.md"],
        "OTV": [RUN / "OTV" / "语义.json", RUN / "OTV" / "README.md", RUN / "OTV" / "原作核验-r03" / "README.md"],
        "OTR": [RUN / "OTR" / "语义.json", RUN / "OTR" / "README.md"],
        "NP": [RUN / "NP" / "规则.json", RUN / "NP" / "README.md"],
    }
    for source, files in source_files.items():
        for path in files:
            input_hashes[portable(path)] = sha256(path)
        if source == "OT":
            rules = read_json(files[0]).get("rules", {})
            sources[source] = {key: rules.get(key) for key in ("FUNC_LIB+128512", "FUNC_LIB+129748")}
        elif source == "OTA":
            rules = read_json(files[0])
            sources[source] = {key: rules.get(key) for key in ("ota.op.115", "ota.op.116")}
        elif source == "OTV":
            rules = read_json(files[0])
            sources[source] = {key: rules.get(key) for key in ("BgmPlay", "BgmStop")}
        elif source == "OTR":
            rules = read_json(files[0])
            sources[source] = {key: rules.get(key) for key in ("op116", "op117")}
        else:
            rules = read_json(files[0])
            sources[source] = {key: rules.get(key) for key in ("np.call._PlayBGM", "np.call._FadeBGM", "np.call._StopBGM")}
    external_review_paths = [
        Path(r"X:/ZCode Workspace/Galgame/子代理工作区/ISSUE-20261011-02/unified-semantics-20261114/review-ot-audio/REVIEW-audio-source-r01.md"),
        Path(r"X:/E盘暂存/codex借用/临时/unified-semantics-20261114/review2929-ot-audio/query-wait-r01/REVIEW-S2920-query-wait-r01.md"),
        Path(r"X:/E盘暂存/codex借用/临时/unified-semantics-20261114/otv-20261121/source-semantics-ledger-r01/family-evidence.json"),
        Path(r"X:/E盘暂存/codex借用/临时/unified-semantics-20261114/otv-20261121/source-full-handbook-r05/OTV-原作演出用法.md"),
        Path(r"X:/E盘暂存/codex借用/临时/unified-semantics-20261114/otr-20261121/semantic-coverage/r11/README.md"),
        Path(r"X:/E盘暂存/codex借用/临时/unified-semantics-20261114/otr-20261121/review/semantic-coverage-r04/review.md"),
        Path(r"X:/E盘暂存/codex借用/临时/unified-semantics-20261114/otr-20261121/review/voice-family-r01/review.md"),
        Path(r"X:/E盘暂存/codex借用/临时/unified-semantics-20261114/np-20261121-review/original-scope-r06-corrections-r01/review.md"),
        Path(r"X:/E盘暂存/codex借用/临时/unified-semantics-20261114/np-20261121-review/original-scope-r08-effects-r01/review.md"),
        Path(r"X:/E盘暂存/codex借用/临时/unified-semantics-20261114/np-20261121-coverage/original-scope-r09/fade-bgm-stack.json"),
    ]
    external = {}
    for path in external_review_paths:
        if path.is_file():
            value = sha256(path)
            external[str(path)] = {"exists": True, "sha256": value}
            input_hashes[portable(path)] = value
        else:
            external[str(path)] = {"exists": False, "sha256": None}
    return {"source_rule_entries": sources, "rule_review_input_sha256": external}


def main() -> None:
    scene_manifest, input_hashes, scope_data = check_scope_and_indexes()
    input_hashes[portable(Path(__file__).resolve())] = sha256(Path(__file__).resolve())
    indexes = scope_data["indexes"]
    scope_counts = scope_data["counts"]
    bgm = summarize_bgm(indexes, scene_manifest, input_hashes)
    ota_proof = ota_op3_proof(indexes, scene_manifest, input_hashes)
    np_candidates = metadata_candidates(indexes, input_hashes)
    otr_candidate = otr_op3_candidate(indexes, input_hashes)
    rule_reviews = source_rule_reviews(input_hashes)
    explicit_bgm_families = [
        f"{source}:{operation}"
        for source, source_data in bgm["sources"].items()
        for operation in source_data["operations"]
    ]
    ota_bgm_rules = rule_reviews["source_rule_entries"].get("OTA", {})
    known_blocked_bgm_families = [
        f"OTA:{operation}"
        for operation, entry in ota_bgm_rules.items()
        if isinstance(entry, dict) and entry.get("gap_ids")
    ]
    bgm_upper_bound = max(0, len(explicit_bgm_families) - len(known_blocked_bgm_families))

    result = {
        "schema": "five_source_semantics_mastery_and_bgm_supplement_r01",
        "generated_from": "selected authorization rows in 收录范围/场景.jsonl, exact per-source index keys, and SHA-checked linked machine files",
        "scope_category_counts_recomputed_not_hardcoded": scope_counts,
        "scope_scene_records": scene_manifest,
        "strict_mastery": {
            "proven_source_rule_family_lower_bound": ota_proof["strictly_proven_source_rule_family_lower_bound_contribution"],
            "exact_total": None,
            "beyond_proven_lower_bound": "unknown; unreviewed operation families are not counted as failures",
            "proof": ota_proof,
            "additional_candidates_not_counted": {
                "NP metadata source rules": np_candidates,
                "OTR op3": otr_candidate,
            },
        },
        "bgm": {
            "use_points_are_not_rule_family_counts": bgm,
            "known_explicit_operation_family_denominator": len(explicit_bgm_families),
            "known_explicit_operation_families": explicit_bgm_families,
            "strict_mastery_lower_bound_within_known_inventory": 0,
            "strict_mastery_upper_bound_within_known_inventory": bgm_upper_bound,
            "strict_mastery_exact_within_known_inventory": None,
            "strict_mastery_additional_unclassified_families": "unknown",
            "documented_non_closed_families_used_to_bound_upper_count": known_blocked_bgm_families,
            "reason": "The exact count remains unknown. The zero lower bound means no BGM family has yet passed the full all-use criterion in this ledger; it is not a finding that no BGM semantics are understood. At least OTA op115/op116 retain explicit A2 gaps, so no more than 9 of the 11 enumerated families can pass; other unresolved device, owner-state, cross-scene carry/return, and unclassified-family questions may lower that upper bound.",
            "rule_reviews": rule_reviews,
            "per_source_boundaries": {
                "OT": ["43 system-code request calls to FUNC_LIB+128512 are in selected scope; 4 lack decoded performance.args in the linked call record.", "Source rule describes request/wait behavior, but all track/device mixes and BGM state across returns are not fully checked."],
                "OTA": ["op115 includes 573 positive track numbers across 59 ids, 386 explicit zero requests, and one empty first operand whose current-track value is dynamic.", "op115/op116 retain A2 mixer/device gaps; op116's manager busy/error/cancel states and BGM ownership across all parent returns are not all re-run."],
                "OTV": ["BgmPlay/BgmStop are gated by original TaskList; Div-based fade and loop source are recorded, with no original wait for the BGM itself.", "The source semantic entries still require host registration; endpoint mix/output and cross-scene ownership are not proven by the usepoint ledger."],
                "OTR": ["op116 track requests include positive IDs and zero stops; op117 waits the original fade owner and resumes at source completion.", "Positive resource requests are conditional on normal player format/current state; OTR-to-OT carry and retail audio output remain open."],
                "NP": ["_PlayBGM, _FadeBGM, _StopBGM arguments and caller order are source-recorded; _FadeBGM wait is zero and therefore asynchronous after the original listener-start gate.", "The current audio-load-failure scenario is explicitly outside core; device listening and every route-return ownership state are not proven here."],
            },
        },
        "input_sha256": dict(sorted(input_hashes.items())),
    }
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    short = {
        "output": portable(OUT),
        "scope_category_counts": scope_counts,
        "strict_lower_bound": ota_proof["strictly_proven_source_rule_family_lower_bound_contribution"],
        "ota_op3_use_points": ota_proof["use_point_count_from_selected_index"],
        "bgm_use_points_by_source": {source: data["use_point_count"] for source, data in bgm["sources"].items()},
        "bgm_use_point_total_not_rule_count": bgm["use_point_total_not_rule_count"],
    }
    print(json.dumps(short, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
