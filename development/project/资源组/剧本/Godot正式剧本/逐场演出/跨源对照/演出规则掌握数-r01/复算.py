#!/usr/bin/env python3
"""Recompute the r01 five-source operation-use inventory from accepted scene indexes.

Run from any working directory with Python 3:
    py -3 ".../演出规则掌握数-r01/复算.py"

The script reads the accepted source indexes and their linked machine records. It
does not execute a game or infer strict mastery from catalog length/status.
"""

from __future__ import annotations

import collections
import hashlib
import json
from pathlib import Path
from typing import Any


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]  # .../Godot正式剧本/逐场演出
OUT = HERE / "范围用法-r01.json"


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


def sorted_counts(counter: collections.Counter[str]) -> dict[str, int]:
    return {key: counter[key] for key in sorted(counter)}


def source_file(source: str, index_row: dict[str, Any]) -> Path:
    rel = index_row.get("file") if source == "OT" else index_row.get("machine") or index_row.get("path")
    if not rel:
        raise ValueError(f"Missing source machine path: {source} {index_row.get('scene')}")
    return ROOT / source / rel


def op_name(value: Any) -> str | None:
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        candidate = value.get("native") or value.get("id") or value.get("name")
        return str(candidate) if candidate is not None else None
    return None


def ota_op3_evidence(rows: list[dict[str, Any]], rules: dict[str, Any], external_manual_rule: dict[str, Any] | None, external_manual_sha256: str | None, manual_sha256_matches_reference: bool | None) -> dict[str, Any]:
    uses: list[dict[str, Any]] = []
    for row in rows:
        machine = read_json(source_file("OTA", row))
        for event in machine.get("events", []):
            if event.get("operation") != "ota.op.3":
                continue
            control = event.get("next", {}).get("control", {})
            branch = control.get("if_taken") or {}
            params = event.get("parameters", [])
            uses.append({
                "scene": row.get("scene"),
                "site": event.get("original", {}).get("position") or event.get("site", {}).get("offset"),
                "offset": event.get("site", {}).get("offset"),
                "parameter_values": [p.get("signed", p.get("value")) for p in params if isinstance(p, dict)],
                "condition": event.get("condition"),
                "native_rule": control.get("native_rule"),
                "predicate": control.get("predicate"),
                "target_position": branch.get("position"),
                "target_id": branch.get("id"),
                "target_end": branch.get("end"),
                "status": event.get("status"),
                "open_items": event.get("open_items", []),
                "verification_limits": event.get("verification_limits", []),
                "source_sha256": event.get("original", {}).get("source_sha256"),
                "record_sha256": event.get("original", {}).get("record_sha256"),
            })
    rule = rules.get("ota.op.3", {})
    all_conditions_always = bool(uses) and all(u.get("condition", {}).get("kind") == "always" for u in uses)
    all_native_rules_local_relative = bool(uses) and all(u.get("native_rule") == "local_relative" for u in uses)
    all_open_items_empty = bool(uses) and all(not u.get("open_items") for u in uses)
    all_verification_limits_empty = bool(uses) and all(not u.get("verification_limits") for u in uses)
    all_targets_recorded = bool(uses) and all(u.get("target_position") and u.get("target_id") for u in uses)
    all_resources_empty = bool(uses) and all(
        not event.get("resources") and not event.get("audio")
        for row in rows
        for event in read_json(source_file("OTA", row)).get("events", [])
        if event.get("operation") == "ota.op.3"
    )
    all_event_status_reviewed = bool(uses) and all(u.get("status") == "reviewed_source_rule" for u in uses)
    manual_site_count = external_manual_rule.get("sites_in_3212") if external_manual_rule else None
    manual_shape_counts = external_manual_rule.get("parameter_shape_counts") if external_manual_rule else None
    manual_gap_ids = external_manual_rule.get("gap_ids") if external_manual_rule else None
    strict_closed = (
        len(uses) == 5 and rule.get("gap_ids") == [] and all_conditions_always
        and all_native_rules_local_relative and all_open_items_empty
        and all_verification_limits_empty and all_targets_recorded
        and all_resources_empty and all_event_status_reviewed
        and manual_site_count == len(uses) and manual_gap_ids == []
        and manual_shape_counts == {"integer:0": len(uses)}
        and manual_sha256_matches_reference is True
    )
    return {
        "operation": "ota.op.3",
        "rule_name": rule.get("name"),
        "scope": "all matching events in the current admitted OTA scene index",
        "use_count": len(uses),
        "all_conditions_always": all_conditions_always,
        "all_native_rules_local_relative": all_native_rules_local_relative,
        "all_open_items_empty": all_open_items_empty,
        "all_verification_limits_empty": all_verification_limits_empty,
        "all_targets_recorded": all_targets_recorded,
        "all_media_resources_empty": all_resources_empty,
        "all_event_status_reviewed_source_rule": all_event_status_reviewed,
        "catalog_gap_ids": rule.get("gap_ids"),
        "accepted_manual": {
            "path": "X:/E盘暂存/codex借用/临时/unified-semantics-20261114/ota-3226-coverage/original-manual-r06a/opcodes.json",
            "sha256": external_manual_sha256,
            "sha256_matches_local_rule_pointer": manual_sha256_matches_reference,
            "sites_in_3212": manual_site_count,
            "parameter_shape_counts": manual_shape_counts,
            "gap_ids": manual_gap_ids,
            "reviewed_subcases": external_manual_rule.get("reviewed_subcases") if external_manual_rule else None,
        },
        "strictly_closed_lower_bound_contribution": 1 if strict_closed else None,
        "strict_evidence_complete": strict_closed,
        "use_sites": uses,
        "evidence": [
            "OTA/规则.json#ota.op.3",
            "OTA/逐场索引.jsonl → linked machine events",
            "OTA/独审-原位画音与输入等待-ota-waits-r02.md",
        ],
        "interpretation": "The five observed uses are unconditional local-relative cursor transfers. Their integer operands, branch predicates, target coordinates, and source record hashes are present in the linked machine rows. This is a source-rule mastery count, not an implementation result.",
    }


def main() -> None:
    evidence_files: dict[str, str] = {}
    source_rows: dict[str, list[dict[str, Any]]] = {}

    # OT: the plot and service scopes use a separate call schema.
    ot_index_path = ROOT / "OT" / "逐场索引-r01.jsonl"
    source_rows["OT"] = read_jsonl(ot_index_path)
    evidence_files["OT/逐场索引-r01.jsonl"] = sha256(ot_index_path)
    ot_rules_path = ROOT / "OT" / "规则说明-r01.json"
    ot_rules = read_json(ot_rules_path)
    evidence_files["OT/规则说明-r01.json"] = sha256(ot_rules_path)
    ot_by_role: dict[str, collections.Counter[str]] = collections.defaultdict(collections.Counter)
    ot_space_by_role: dict[str, collections.Counter[str]] = collections.defaultdict(collections.Counter)
    ot_calls_by_role: collections.Counter[str] = collections.Counter()
    for row in source_rows["OT"]:
        role = row.get("source_role", "unknown")
        machine_path = source_file("OT", row)
        machine = read_json(machine_path)
        for call in machine.get("calls", []):
            function = str(call.get("function", "unknown"))
            space = str(call.get("target_space", "unknown"))
            ot_by_role[role][function] += 1
            ot_space_by_role[role][space] += 1
            ot_calls_by_role[role] += 1
    ot_catalog_rules = ot_rules.get("rules", {})
    ot_media_targets = []
    for target, count in sorted(ot_by_role.get("plot", {}).items()):
        rule = ot_catalog_rules.get(target, {})
        tags = rule.get("sources", [])
        if any(tag in {"audio", "background", "pose", "placing", "motion", "layers", "transition", "composite"} for tag in tags):
            ot_media_targets.append({"target": target, "uses": count, "source_tags": tags, "rule_kind": rule.get("kind")})

    # OTA: count the actual operation ids from each admitted machine file. Keep
    # opcode, standalone-expression, structural, and service layers apart.
    ota_index_path = ROOT / "OTA" / "逐场索引.jsonl"
    source_rows["OTA"] = read_jsonl(ota_index_path)
    evidence_files["OTA/逐场索引.jsonl"] = sha256(ota_index_path)
    ota_rules_path = ROOT / "OTA" / "规则.json"
    ota_rules = read_json(ota_rules_path)
    evidence_files["OTA/规则.json"] = sha256(ota_rules_path)
    for rel in ["OT/README.md", "OTA/README.md", "OTA/独审-原位画音与输入等待-ota-waits-r02.md", "OTV/README.md", "OTV/原作核验-r03/README.md", "OTR/README.md", "NP/README.md"]:
        path = ROOT / rel
        evidence_files[rel] = sha256(path)
    ota_opcode_pointer = ota_rules.get("ota.opcodes", {})
    ota_manual_path = Path(ota_opcode_pointer.get("path", ""))
    ota_manual_sha256 = sha256(ota_manual_path) if ota_manual_path.is_file() else None
    ota_manual_sha256_matches = (
        ota_manual_sha256 == ota_opcode_pointer.get("sha256") if ota_manual_sha256 is not None else None
    )
    if ota_manual_sha256 is not None:
        evidence_files[str(ota_manual_path).replace("\\", "/")] = ota_manual_sha256
    ota_manual_rule = None
    if ota_manual_path.is_file():
        manual_obj = read_json(ota_manual_path)
        manual_rules = manual_obj.get("rules", []) if isinstance(manual_obj, dict) else []
        ota_manual_rule = next((item for item in manual_rules if item.get("op") == 3), None)
    ota_event_kinds: collections.Counter[str] = collections.Counter()
    ota_op_uses: collections.Counter[str] = collections.Counter()
    ota_op_labels: dict[str, str] = {}
    ota_scope_rows: collections.Counter[str] = collections.Counter()
    for row in source_rows["OTA"]:
        machine = read_json(source_file("OTA", row))
        ota_scope_rows[str(machine.get("scope", "unknown"))] += 1
        for event in machine.get("events", []):
            name = op_name(event.get("operation")) or "unknown"
            ota_event_kinds[name.split(".", 2)[0] + ("." + name.split(".", 2)[1] if "." in name else "")] += 1
            if name.startswith("ota.op."):
                ota_op_uses[name] += 1
                ota_op_labels.setdefault(name, str(event.get("label", "")))
    ota_clean_gap_candidates = [
        name for name in sorted(ota_op_uses, key=lambda item: int(item.rsplit(".", 1)[1]))
        if ota_rules.get(name, {}).get("gap_ids") == []
    ]
    ota_media_groups = {
        "bgm": ["ota.op.115", "ota.op.116"],
        "background": [f"ota.op.{i}" for i in [34, 35, 37, 38, 39, 40, 41, 42, 43, 45, 47, 48, 49, 50, 58, 59, 60, 61]],
        "portrait_and_character": [f"ota.op.{i}" for i in [73, 74, 75, 76, 78, 79, 80, 81, 82, 85, 86]],
    }

    # OTV: native ids and their actual scene-use counts; nested branch subtypes
    # are counted separately from main native operation ids.
    otv_index_path = ROOT / "OTV" / "逐场索引.jsonl"
    source_rows["OTV"] = read_jsonl(otv_index_path)
    evidence_files["OTV/逐场索引.jsonl"] = sha256(otv_index_path)
    otv_semantic_path = ROOT / "OTV" / "语义.json"
    otv_semantic = read_json(otv_semantic_path)
    evidence_files["OTV/语义.json"] = sha256(otv_semantic_path)
    otv_ops: collections.Counter[str] = collections.Counter()
    otv_families: collections.Counter[str] = collections.Counter()
    for row in source_rows["OTV"]:
        machine = read_json(source_file("OTV", row))
        for call in machine.get("calls", []):
            operation = call.get("operation", {})
            if not isinstance(operation, dict):
                continue
            native = operation.get("native")
            if native:
                otv_ops[str(native)] += 1
            if operation.get("family"):
                otv_families[str(operation["family"])] += 1
    otv_structural = ["LoadTexture", "StartUp", "TaskList"]
    otv_scoped_semantic = {
        name for name, item in otv_semantic.items()
        if isinstance(item.get("claim"), dict)
        and item["claim"].get("classification") == "native_registered_and_used_in_bounded_product_scope"
    }
    otv_branch_subtypes = sorted(otv_scoped_semantic - set(otv_ops))
    otv_semantic_classes = collections.Counter(
        item.get("claim", {}).get("classification", "unknown")
        for item in otv_semantic.values() if isinstance(item.get("claim"), dict)
    )

    # OTR: status is taken from the same-name key in 语义.json, never the
    # event-level status field.
    otr_index_path = ROOT / "OTR" / "逐场索引.jsonl"
    source_rows["OTR"] = read_jsonl(otr_index_path)
    evidence_files["OTR/逐场索引.jsonl"] = sha256(otr_index_path)
    otr_semantic_path = ROOT / "OTR" / "语义.json"
    otr_semantic = read_json(otr_semantic_path)
    evidence_files["OTR/语义.json"] = sha256(otr_semantic_path)
    otr_ops: collections.Counter[str] = collections.Counter()
    otr_families: collections.Counter[str] = collections.Counter()
    for row in source_rows["OTR"]:
        machine = read_json(source_file("OTR", row))
        for call in machine.get("calls", []):
            operation = call.get("operation", {})
            native = operation.get("native") if isinstance(operation, dict) else None
            if native:
                otr_ops[str(native)] += 1
    otr_excluded = {"literal", "standalone_expression", "terminator"}
    otr_used_rules = sorted(set(otr_ops) - otr_excluded, key=lambda item: int(item[2:]) if item.startswith("op") and item[2:].isdigit() else item)
    otr_status_counts: collections.Counter[str] = collections.Counter()
    otr_ids_by_status: dict[str, list[str]] = collections.defaultdict(list)
    otr_media_uses: collections.Counter[str] = collections.Counter()
    for name in otr_used_rules:
        semantic = otr_semantic.get(name, {})
        status = str(semantic.get("status", "missing_same_name_rule"))
        otr_status_counts[status] += 1
        otr_ids_by_status[status].append(name)
        family = semantic.get("family")
        if family:
            otr_families[str(family)] += otr_ops[name]
    for name in ["op35", "op36", "op48", "op49", "op50", "op57", "op58", "op60", "op62", "op64", "op72", "op73", "op74", "op76", "op79", "op80", "op81", "op82", "op85", "op86", "op103", "op108", "op111", "op116", "op117", "op119", "op121", "op122", "op125"]:
        if name in otr_ops:
            family = otr_semantic.get(name, {}).get("family", "")
            otr_media_uses[name] = otr_ops[name]
    otr_index_media_counts = collections.Counter()
    for row in source_rows["OTR"]:
        for key in ["media_uses", "bgm_positions"]:
            otr_index_media_counts[key] += int(row.get("counts", {}).get(key, 0))

    # NP: source opcode ids, direct named helpers, and decoded structural event
    # categories are distinct inventory layers.
    np_index_path = ROOT / "NP" / "逐场索引.jsonl"
    source_rows["NP"] = read_jsonl(np_index_path)
    evidence_files["NP/逐场索引.jsonl"] = sha256(np_index_path)
    np_rules_path = ROOT / "NP" / "规则.json"
    np_rules = read_json(np_rules_path)
    evidence_files["NP/规则.json"] = sha256(np_rules_path)
    np_events: collections.Counter[str] = collections.Counter()
    for row in source_rows["NP"]:
        machine = read_json(source_file("NP", row))
        for event in machine.get("events", []):
            name = op_name(event.get("operation")) or "unknown"
            np_events[name] += 1
    np_op_uses = {name: count for name, count in np_events.items() if name.startswith("np.op.")}
    np_named_uses = {name: count for name, count in np_events.items() if name.startswith("np.call.")}
    np_host_reference_ids = sorted(
        key for key, value in np_rules.items()
        if key.startswith("np.call.") and key not in np_named_uses
        and isinstance(value, dict) and "path" in value and "count" not in value
    )
    np_event_categories: collections.Counter[str] = collections.Counter()
    for name, count in np_events.items():
        if name.startswith("np.op."):
            category = "np.op"
        elif name.startswith("np.call."):
            category = "np.call"
        elif name.startswith("np.decoded."):
            category = "np.decoded"
        elif name.startswith("np.title."):
            category = "np.title"
        elif name.startswith("np.choice"):
            category = "np.choice"
        elif name.startswith("np.selection."):
            category = "np.selection"
        elif name.startswith("np.return."):
            category = "np.return"
        else:
            category = name
        np_event_categories[category] += count
    np_named_media = {
        "bgm": ["np.call._PlayBGM", "np.call._FadeBGM", "np.call._StopBGM"],
        "background": ["np.call._DrawBG", "np.call._ScrollBG", "np.call._WaveBG", "np.call._WaitToFinishBGControlling"],
        "portrait": ["np.call._DrawBS", "np.call._FadeBS", "np.call._MoveBS", "np.call._RecipBS", "np.call._ShakeBS", "np.call._StopShakingBS", "np.call._SetBustshotForSynchronizedFaceDrawing"],
    }

    expected_scope_records = {
        "OT": {"story": 388, "connectors": 0, "service": 25},
        "OTA": {"story": 172, "connectors": 0, "service": 15},
        "OTV": {"story": 27, "connectors": 1, "service": 0},
        "OTR": {"story": 31, "connectors": 31, "service": 0},
        "NP": {"story": 26, "connectors": 3, "service": 3},
    }

    ota_op3_proof = ota_op3_evidence(source_rows["OTA"], ota_rules, ota_manual_rule, ota_manual_sha256, ota_manual_sha256_matches)
    result: dict[str, Any] = {
        "schema": "five_source_semantics_inventory_r01",
        "generated_from": "current admitted per-source indexes and linked machine rows",
        "scope_categories_from_accepted_source_readmes": expected_scope_records,
        "accepted_scope_totals": {
            "story": sum(item["story"] for item in expected_scope_records.values()),
            "connectors": sum(item["connectors"] for item in expected_scope_records.values()),
            "service": sum(item["service"] for item in expected_scope_records.values()),
            "index_rows_observed": {src: len(rows) for src, rows in source_rows.items()},
        },
        "inputs_sha256": evidence_files,
        "strict_mastery": {
            "proven_rule_family_lower_bound": ota_op3_proof["strictly_closed_lower_bound_contribution"],
            "exact_total": None,
            "meaning": "Only the OTA unconditional local-relative jump family is proven here across every use in its admitted index. Other source families remain unclassified for the strict all-parameter/pre-state/output criterion; unknown is not counted as failure.",
            "proof": ota_op3_proof,
        },
        "sources": {
            "OT": {
                "index_rows_by_source_role": dict(collections.Counter(str(row.get("source_role", "unknown")) for row in source_rows["OT"])),
                "calls_by_source_role": dict(sorted(ot_calls_by_role.items())),
                "target_space_use_counts_by_role": {role: sorted_counts(counter) for role, counter in ot_space_by_role.items()},
                "distinct_targets_by_role": {role: len(counter) for role, counter in ot_by_role.items()},
                "distinct_target_counts_by_role_and_namespace": {
                    role: {
                        "FUNC_LIB": len([target for target in counter if target.startswith("FUNC_LIB+")]),
                        "H": len([target for target in counter if target.startswith("H")]),
                        "LOCAL": len([target for target in counter if target.startswith("LOCAL+")]),
                    }
                    for role, counter in ot_by_role.items()
                },
                "plot_target_use_counts": sorted_counts(ot_by_role.get("plot", collections.Counter())),
                "service_target_use_counts": sorted_counts(ot_by_role.get("system_code", collections.Counter())),
                "media_related_plot_targets": ot_media_targets,
                "catalog_reference_only": {
                    "rule_records": len(ot_catalog_rules),
                    "FUNC_LIB_rule_records": len([key for key in ot_catalog_rules if key.startswith("FUNC_LIB+")]),
                    "H_rule_records": len([key for key in ot_catalog_rules if key.startswith("H")]),
                },
            },
            "OTA": {
                "index_rows": len(source_rows["OTA"]),
                "event_category_counts": sorted_counts(ota_event_kinds),
                "scene_scope_row_counts": sorted_counts(ota_scope_rows),
                "actual_opcode_family_count": len(ota_op_uses),
                "actual_opcode_use_count": sum(ota_op_uses.values()),
                "opcode_use_counts_and_labels": {name: {"uses": ota_op_uses[name], "label": ota_op_labels.get(name), "catalog_gap_ids": ota_rules.get(name, {}).get("gap_ids")} for name in sorted(ota_op_uses, key=lambda item: int(item.rsplit(".", 1)[1]))},
                "separate_standalone_expression_use_count": ota_event_kinds.get("ota.standalone", 0),
                "empty_gap_id_candidates_not_equal_to_strict_mastery": ota_clean_gap_candidates,
                "media_command_groups": {group: {name: ota_op_uses.get(name, 0) for name in names} for group, names in ota_media_groups.items()},
            },
            "OTV": {
                "index_rows": len(source_rows["OTV"]),
                "actual_native_operation_count_including_structural": len(otv_ops),
                "actual_native_use_count": sum(otv_ops.values()),
                "structural_native_ids_excluded_from_main_operation_count": {name: otv_ops.get(name, 0) for name in otv_structural},
                "main_native_operation_count": len(set(otv_ops) - set(otv_structural)),
                "operation_use_counts": sorted_counts(otv_ops),
                "operation_family_use_counts": sorted_counts(otv_families),
                "semantic_ledger_classification_row_counts": sorted_counts(otv_semantic_classes),
                "bounded_semantic_ledger_rows": len(otv_scoped_semantic),
                "bounded_branch_subtype_rows_not_direct_native_ids": otv_branch_subtypes,
                "bgm_use_counts": {name: otv_ops.get(name, 0) for name in ["BgmPlay", "BgmStop"]},
                "portrait_and_character_use_counts": {name: otv_ops.get(name, 0) for name in ["CharacterOpen", "CharacterOpenBS", "CharacterAction", "CharacterActionEnd", "CharacterMove", "CharacterDelete", "CharacterWait"]},
                "background_sprite_use_counts": {name: otv_ops.get(name, 0) for name in ["SpriteBG", "SpriteBS", "Sprite", "SpriteDeleteBG", "SpriteMove", "SpriteMoveEnd"]},
            },
            "OTR": {
                "index_rows": len(source_rows["OTR"]),
                "raw_native_operation_count_including_structural": len(otr_ops),
                "excluded_structural_ids": {name: otr_ops.get(name, 0) for name in sorted(otr_excluded)},
                "used_operation_family_count_after_exclusions": len(otr_used_rules),
                "used_operation_use_count_after_exclusions": sum(otr_ops[name] for name in otr_used_rules),
                "same_name_semantic_json_status_counts": sorted_counts(otr_status_counts),
                "same_name_ids_by_status": {status: sorted(ids, key=lambda item: int(item[2:]) if item.startswith("op") and item[2:].isdigit() else item) for status, ids in otr_ids_by_status.items()},
                "semantic_family_use_counts": sorted_counts(otr_families),
                "selected_media_operation_use_counts": sorted_counts(otr_media_uses),
                "source_index_media_totals": sorted_counts(otr_index_media_counts),
                "interpretation": "55 原端已验 and 6 有条件复用 are source-status counts only, not strict all-use mastery counts.",
            },
            "NP": {
                "index_rows": len(source_rows["NP"]),
                "event_operation_category_counts": sorted_counts(np_event_categories),
                "np_opcode_family_count": len(np_op_uses),
                "np_opcode_use_count": sum(np_op_uses.values()),
                "np_opcode_use_counts": sorted_counts(collections.Counter(np_op_uses)),
                "direct_named_helper_count": len(np_named_uses),
                "direct_named_helper_use_count": sum(np_named_uses.values()),
                "direct_named_helper_use_counts": sorted_counts(collections.Counter(np_named_uses)),
                "separate_host_reference_names_from_accepted_source_instructions": [key.removeprefix("np.call.") for key in np_host_reference_ids],
                "separate_host_reference_reference_ids": np_host_reference_ids,
                "media_helper_use_counts": {group: {name: np_named_uses.get(name, 0) for name in names} for group, names in np_named_media.items()},
            },
        },
    }

    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {OUT}")
    print(json.dumps({
        "scope": result["accepted_scope_totals"],
        "strict_lower_bound": result["strict_mastery"]["proven_rule_family_lower_bound"],
        "OT": {"distinct_targets_by_role": result["sources"]["OT"]["distinct_targets_by_role"], "namespace_targets_by_role": result["sources"]["OT"]["distinct_target_counts_by_role_and_namespace"]},
        "OTA": {"opcode_families": result["sources"]["OTA"]["actual_opcode_family_count"], "op_uses": result["sources"]["OTA"]["actual_opcode_use_count"], "expression_uses": result["sources"]["OTA"]["separate_standalone_expression_use_count"]},
        "OTV": {"native_all": result["sources"]["OTV"]["actual_native_operation_count_including_structural"], "main": result["sources"]["OTV"]["main_native_operation_count"], "bounded_rows": result["sources"]["OTV"]["bounded_semantic_ledger_rows"]},
        "OTR": {"used_families": result["sources"]["OTR"]["used_operation_family_count_after_exclusions"], "statuses": result["sources"]["OTR"]["same_name_semantic_json_status_counts"]},
        "NP": {"np_op": result["sources"]["NP"]["np_opcode_family_count"], "named": result["sources"]["NP"]["direct_named_helper_count"]},
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
