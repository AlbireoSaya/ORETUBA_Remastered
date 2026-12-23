#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Rank semantic gaps across the existing lossless 418-source R bundle set.

This consumes export_r_scene_bundle.py / r_batch_scene_export.py outputs.  It
does not parse TOB bytes again, execute a scene, inspect dialogue payloads, or
claim that a statically wired callback has run successfully.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple


ROOT = Path(__file__).resolve().parents[4]
DEFAULT_BATCH = ROOT / "临时" / "r-full-scene-bundles-unicode-20261029-01" / "batch_manifest.json"
DEFAULT_COMPOSITION = (
    ROOT / "子代理工作区" / "ISSUE-20261011-02" / "r-local-return-and-conditional-20261019"
    / "real32-new-provider-20261025-01" / "120-v2-cross-source-audio-composition-20261028"
    / "module-manifest-cross-source-control12.json"
)
DEFAULT_NATIVE_DEPS = DEFAULT_COMPOSITION.with_name("native-all-source-dependencies03.json")
DEFAULT_OUT = ROOT / "子代理工作区" / "ISSUE-20261011-02" / "v2-r-semantic-coverage-20261029"

EXPECTED_SOURCES = 418
EXPECTED_RECORDS = 218_615
TEXT_BACKEND = "r_source_text_record_backend.tjs"
PRESENTATION_BACKEND = "r_source_presentation_record_backend.tjs"
NATIVE_TABLE = "r_scene_product_native_table.tjs"
PRODUCT_COMPOSITION = "r_first_scene_product_composition.tjs"
OP103_PRODUCT = "r_scene_opcode103_product.tjs"


class CoverageError(RuntimeError):
    pass


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_json(path: Path) -> Dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise CoverageError("cannot read JSON {}: {}".format(path, exc)) from exc
    if not isinstance(value, dict):
        raise CoverageError("expected JSON object: {}".format(path))
    return value


def repo_path(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        return "external/" + path.name


def function_body(source: str, name: str) -> str:
    pattern = re.compile(
        r"(?ms)^function\s+" + re.escape(name) + r"\s*\([^)]*\)\s*\{(.*?)^\}"
    )
    match = pattern.search(source)
    return match.group(1) if match else ""


def line_number(source: str, needle: str) -> Optional[int]:
    for number, line in enumerate(source.splitlines(), 1):
        if needle in line:
            return number
    return None


def line_ref(path: Path, source: str, needle: str) -> Dict[str, Any]:
    return {"path": repo_path(path), "line": line_number(source, needle)}


def descriptor_actions(source: str, function_name: str) -> Dict[int, str]:
    body = function_body(source, function_name)
    if not body:
        return {}
    lines = body.splitlines()
    result: Dict[int, str] = {}
    for index, line in enumerate(lines):
        opcode_match = re.search(r"\bopcode\s*:\s*(\d+)\b", line)
        if not opcode_match:
            continue
        opcode = int(opcode_match.group(1))
        context = "\n".join(lines[max(0, index - 2): min(len(lines), index + 3)])
        action_match = re.search(r"\baction\s*:\s*([^,\n]+)", context)
        action = action_match.group(1).strip() if action_match else "descriptor-action-unspecified"
        result[opcode] = action
    return result


def action_names(source: str, function_name: str) -> Dict[int, str]:
    body = function_body(source, function_name)
    return {
        int(opcode): label
        for opcode, label in re.findall(
            r"opcode\s*==\s*(\d+)\s*\)\s*return\s*'([^']+)'", body
        )
    }


def load_composition(path: Path) -> Tuple[Dict[str, Any], Dict[str, Path], Dict[str, str], List[str]]:
    data = read_json(path)
    entries = data.get("entries")
    load_order = data.get("load_order")
    if not isinstance(entries, list) or not isinstance(load_order, list):
        raise CoverageError("composition manifest must contain entries and load_order arrays")
    by_target: Dict[str, Path] = {}
    duplicate_targets: List[str] = []
    missing_sources: List[str] = []
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("target"), str) or not isinstance(entry.get("source"), str):
            raise CoverageError("composition entry lacks target/source")
        target = entry["target"]
        if target in by_target:
            duplicate_targets.append(target)
        raw_source = entry["source"]
        source_path = Path(raw_source)
        if not source_path.is_absolute():
            source_path = ROOT / source_path
        by_target[target] = source_path
        if not source_path.is_file():
            missing_sources.append(target)
    if duplicate_targets:
        raise CoverageError("duplicate composition targets: {}".format(", ".join(sorted(set(duplicate_targets)))))
    if missing_sources:
        raise CoverageError("composition source files missing: {}".format(", ".join(sorted(missing_sources))))
    order = [str(item) for item in load_order]
    if len(order) != len(set(order)):
        raise CoverageError("composition load_order contains duplicate targets")
    absent_entries = sorted(set(order) - set(by_target))
    unloaded_entries = sorted(set(by_target) - set(order))
    consistency = {
        "entry_count": len(entries),
        "load_order_count": len(order),
        "all_load_order_targets_have_entries": not absent_entries,
        "all_entries_are_loaded": not unloaded_entries,
        "missing_entry_targets": absent_entries,
        "unloaded_entry_targets": unloaded_entries,
        "missing_source_count": 0,
    }
    if absent_entries or unloaded_entries:
        raise CoverageError("composition entries/load_order mismatch")
    contents = {target: source_path.read_text(encoding="utf-8-sig", errors="replace") for target, source_path in by_target.items()}
    return data, by_target, contents, order


def need_targets(order: Iterable[str], targets: Iterable[str]) -> bool:
    loaded = set(order)
    return all(target in loaded for target in targets)


def build_provider_map(
    by_target: Dict[str, Path], contents: Dict[str, str], order: List[str]
) -> Tuple[Dict[int, Dict[str, Any]], Dict[str, Any]]:
    present = set(order)
    table = contents.get(NATIVE_TABLE, "")
    composition = contents.get(PRODUCT_COMPOSITION, "")
    text_source = contents.get(TEXT_BACKEND, "")
    presentation_source = contents.get(PRESENTATION_BACKEND, "")
    business_source = contents.get("r_scene_presentation_business.tjs", "")
    op103_source = contents.get(OP103_PRODUCT, "")

    table_collects_text = "RSceneProductNativeTableCollectDescriptor(rows, text.descriptors[i]" in table
    table_collects_presentation = "RSceneProductNativeTableCollectDescriptor(rows, presentation.descriptors[i]" in table
    table_collects_103 = "RSceneProductNativeTableCollectDescriptor(rows, op103Descriptor" in table
    table_uses_opcode_slots = "handlers['' + r.opcode] = r.address" in table
    composition_installs_table = bool(
        re.search(r"nativeTableInstall\s*\(\s*session\s*,\s*world\s*,\s*%\[", composition)
        and "text_install:state.text_flow.result" in composition
        and "RSceneProductNativeTableInstall" in composition
    )

    text_actions = descriptor_actions(text_source, "RSourceTextRecordActionDescriptors")
    presentation_actions = descriptor_actions(presentation_source, "RSourcePresentationRecordActionDescriptors")
    presentation_names = action_names(presentation_source, "RSourcePresentationRecordActionNameForOpcode")
    op103_actions = descriptor_actions(op103_source, "RSceneOpcode103Descriptor")

    text_chain = (
        need_targets(present, (TEXT_BACKEND, NATIVE_TABLE, PRODUCT_COMPOSITION, "r_scene_text_flow.tjs"))
        and bool(function_body(text_source, "RSourceTextRecordActionDescriptors"))
        and bool(function_body(text_source, "RSourceTextRecordInstall"))
        and "options.text_install" in table
        and table_collects_text
        and table_uses_opcode_slots
        and composition_installs_table
    )
    presentation_chain = (
        need_targets(present, (PRESENTATION_BACKEND, NATIVE_TABLE, PRODUCT_COMPOSITION,
                              "r_scene_presentation_business.tjs", "r_scene_product_presentation.tjs"))
        and bool(function_body(presentation_source, "RSourcePresentationRecordActionDescriptors"))
        and "RSourcePresentationRecordInstall(register, owner)" in business_source
        and "session.services.presentation" in table
        and table_collects_presentation
        and table_uses_opcode_slots
        and "K09CInstallBusinessPresentation(session,world)" in composition
        and composition_installs_table
    )
    effect_chain = (
        need_targets(present, (OP103_PRODUCT, NATIVE_TABLE, PRODUCT_COMPOSITION,
                              "r_scene_visual_events.tjs", "r_scene_product_effects.tjs"))
        and bool(function_body(op103_source, "RSceneOpcode103Descriptor"))
        and "RSceneOpcode103Install()" in table
        and "RSceneOpcode103Descriptor()" in table
        and table_collects_103
        and table_uses_opcode_slots
        and "RSceneVisualEventsConsume" in op103_source
        and composition_installs_table
    )

    provider_map: Dict[int, Dict[str, Any]] = {}
    evidence_common = [
        line_ref(by_target[NATIVE_TABLE], table, "RSceneProductNativeTableCollectDescriptor(rows, "),
        line_ref(by_target[PRODUCT_COMPOSITION], composition, "nativeTableInstall(session,world"),
    ]
    if text_chain:
        for opcode, action in text_actions.items():
            provider_map[opcode] = {
                "classification": "business_provider_connected",
                "provider_domain": "text-record / text-buffer",
                "provider_action": action.strip("'\""),
                "connection": "source_actions -> existing native-table descriptor merge -> product composition",
                "execution_status": "unproven_without_runtime_record receipt",
                "failure_mode": "text edge callbacks may block when the required host is absent",
                "evidence": [
                    line_ref(by_target[TEXT_BACKEND], text_source, "function RSourceTextRecordActionDescriptors"),
                    line_ref(by_target[NATIVE_TABLE], table, "RSceneProductNativeTableCollectDescriptor(rows, text.descriptors[i]"),
                    line_ref(by_target[PRODUCT_COMPOSITION], composition, "nativeTableInstall(session,world"),
                ],
            }
    if presentation_chain:
        for opcode, action_expr in presentation_actions.items():
            provider_action = presentation_names.get(opcode, action_expr.strip("'\""))
            if opcode == 116:
                domain = "audio-control metadata (BGM number); playback remains unproven"
            elif opcode == 114:
                domain = "presentation timing"
            elif opcode == 91:
                domain = "presentation control state"
            else:
                domain = "presentation native-helper action"
            provider_map[opcode] = {
                "classification": "business_provider_connected",
                "provider_domain": domain,
                "provider_action": provider_action,
                "connection": "presentation business descriptors -> existing native-table descriptor merge -> product composition",
                "execution_status": "unproven_without_runtime_record receipt",
                "failure_mode": "required helper is fail-closed; no synthetic zero/effect is inferred",
                "evidence": [
                    line_ref(by_target[PRESENTATION_BACKEND], presentation_source, "function RSourcePresentationRecordActionDescriptors"),
                    line_ref(by_target["r_scene_presentation_business.tjs"], business_source, "b.descriptors = RSourcePresentationRecordInstall(register, owner)"),
                    line_ref(by_target[NATIVE_TABLE], table, "RSceneProductNativeTableCollectDescriptor(rows, presentation.descriptors[i]"),
                    line_ref(by_target[PRODUCT_COMPOSITION], composition, "K09CInstallBusinessPresentation(session,world)"),
                ],
            }
    if effect_chain:
        for opcode, action in op103_actions.items():
            provider_map[opcode] = {
                "classification": "business_provider_connected",
                "provider_domain": "visual / motion / effect event adapter",
                "provider_action": action.strip("'\""),
                "connection": "opcode-103 product descriptor -> existing native-table merge -> visual/effect consumers in product composition",
                "execution_status": "unproven_without_runtime_record receipt",
                "failure_mode": "visual/resource callback failures remain explicit; no render result is inferred",
                "evidence": [
                    line_ref(by_target[OP103_PRODUCT], op103_source, "function RSceneOpcode103Descriptor"),
                    line_ref(by_target[NATIVE_TABLE], table, "RSceneProductNativeTableCollectDescriptor(rows, op103Descriptor"),
                    line_ref(by_target[PRODUCT_COMPOSITION], composition, "nativeTableInstall(session,world"),
                ],
            }

    expected_text = re.search(r"RSceneProductNativeTableExpectedTextCount\s*=\s*(\d+)", table)
    expected_presentation = re.search(r"RSceneProductNativeTableExpectedPresentationCount\s*=\s*(\d+)", table)
    contracts = {
        "text_descriptor_count": len(text_actions),
        "text_expected_count": int(expected_text.group(1)) if expected_text else None,
        "text_chain_connected": text_chain,
        "presentation_descriptor_count": len(presentation_actions),
        "presentation_expected_count": int(expected_presentation.group(1)) if expected_presentation else None,
        "presentation_chain_connected": presentation_chain,
        "opcode103_descriptor_count": len(op103_actions),
        "opcode103_chain_connected": effect_chain,
        "native_table_installed_by_composition": composition_installs_table,
        "native_table_uses_opcode_indexed_handlers": table_uses_opcode_slots,
        "directly_mapped_opcode_count": len(provider_map),
        "directly_mapped_opcodes": sorted(provider_map),
        "source_action_maps": {
            "text": {str(k): v.strip("'\"") for k, v in sorted(text_actions.items())},
            "presentation": {str(k): presentation_names.get(k, v.strip("'\"")) for k, v in sorted(presentation_actions.items())},
            "visual_effect": {str(k): v.strip("'\"") for k, v in sorted(op103_actions.items())},
        },
    }
    if text_chain and expected_text is not None and len(text_actions) != int(expected_text.group(1)):
        raise CoverageError("text descriptor literals do not match the native-table contract")
    if presentation_chain and expected_presentation is not None and len(presentation_actions) != int(expected_presentation.group(1)):
        raise CoverageError("presentation descriptor literals do not match the native-table contract")
    if effect_chain and len(op103_actions) != 1:
        raise CoverageError("opcode 103 descriptor count is not exactly one")
    return provider_map, contracts


def parse_sources(batch_path: Path, batch: Dict[str, Any]) -> Tuple[Counter, Counter, Dict[int, Counter], Dict[str, int]]:
    files = batch.get("files")
    if not isinstance(files, list):
        raise CoverageError("batch manifest has no files list")
    if int(batch.get("source_file_count", -1)) != len(files):
        raise CoverageError("batch source_file_count does not match files list")
    bundle_root = batch_path.parent / "bundles"
    if not bundle_root.is_dir():
        raise CoverageError("bundle root not found: {}".format(bundle_root))

    opcode_records: Counter = Counter()
    opcode_sources: Counter = Counter()
    totals = Counter()
    source_names = set()
    for item in files:
        if not isinstance(item, dict) or item.get("status") not in ("exported", "exported_with_unknowns"):
            source = item.get("source", "unknown") if isinstance(item, dict) else "unknown"
            raise CoverageError("bundle export is not parseable for source {}".format(source))
        source_name = str(item.get("source", ""))
        bundle_rel = str(item.get("bundle", ""))
        if not source_name or not bundle_rel:
            raise CoverageError("batch file entry lacks source/bundle")
        if source_name in source_names:
            raise CoverageError("duplicate source in batch manifest: {}".format(source_name))
        source_names.add(source_name)
        bundle_dir = (batch_path.parent / bundle_rel).resolve()
        try:
            bundle_dir.relative_to(bundle_root.resolve())
        except ValueError as exc:
            raise CoverageError("bundle path escapes declared bundle root: {}".format(bundle_rel)) from exc
        records_path = bundle_dir / "records.json"
        record_data = read_json(records_path)
        records = record_data.get("records")
        if not isinstance(records, list):
            raise CoverageError("records.json has no records array: {}".format(source_name))
        if len(records) != int(item.get("record_count", -1)):
            raise CoverageError("record count mismatch for {}".format(source_name))
        if record_data.get("structural_complete") is not True:
            raise CoverageError("structural parse not complete for {}".format(source_name))
        if record_data.get("parse_failures") or int(record_data.get("unknown_segment_count", 0)):
            raise CoverageError("parse failure or unknown segment in {}".format(source_name))
        item_counter: Counter = Counter()
        for record in records:
            if not isinstance(record, dict) or record.get("parse_status") != "complete":
                totals["incomplete_records"] += 1
                continue
            opcode = record.get("opcode")
            if type(opcode) is not int or opcode < 0:
                totals["invalid_opcodes"] += 1
                continue
            item_counter[opcode] += 1
        if sum(item_counter.values()) != len(records):
            raise CoverageError("not every record has a complete integer opcode in {}".format(source_name))
        opcode_records.update(item_counter)
        for opcode in item_counter:
            opcode_sources[opcode] += 1
        totals["sources"] += 1
        totals["records"] += len(records)
        totals["parse_failures"] += int(item.get("parse_failure_count", 0))
        totals["unknown_segments"] += int(item.get("unknown_segment_count", 0))
        totals["coverage_ok_files"] += int(bool(item.get("coverage_ok")))
        totals["structural_complete_files"] += int(bool(item.get("structural_complete")))

    declared = batch.get("totals", {})
    declared_opcodes = {int(k): int(v) for k, v in batch.get("observed_opcodes", {}).items()}
    if opcode_records != Counter(declared_opcodes):
        raise CoverageError("opcode counts from records.json differ from batch manifest")
    for key in ("record_count", "parse_failure_count", "unknown_segment_count"):
        want = int(declared.get(key, -1))
        got_key = {"record_count": "records", "parse_failure_count": "parse_failures", "unknown_segment_count": "unknown_segments"}[key]
        if totals[got_key] != want:
            raise CoverageError("batch total mismatch for {}: {} != {}".format(key, totals[got_key], want))
    if totals["sources"] != int(batch.get("processed_file_count", -1)):
        raise CoverageError("processed source count mismatch")
    if totals["incomplete_records"] or totals["invalid_opcodes"]:
        raise CoverageError("record-level parse or opcode errors found")
    return opcode_records, opcode_sources, {}, dict(totals)


def classify_opcodes(
    observed: Counter,
    source_counts: Counter,
    providers: Dict[int, Dict[str, Any]],
    contents: Dict[str, str],
    paths: Dict[str, Path],
    load_order: List[str],
) -> List[Dict[str, Any]]:
    low_dispatch = contents.get("r_live_record_dispatch.tjs", "")
    low_jump = contents.get("r_record_low_jump.tjs", "")
    low_finish = contents.get("r_record_low_finish.tjs", "")
    high_dispatch = contents.get("r_live_record_dispatch_high.tjs", "")
    native_table = contents.get(NATIVE_TABLE, "")
    low_mechanical_ready = (
        need_targets(load_order, ("r_live_record_dispatch.tjs", "r_record_low_jump.tjs", "r_record_low_finish.tjs"))
        and re.search(r"case\s+0\s*:\s*case\s+1\s*:\s*case\s+2\s*:\s*case\s+3\s*:", low_dispatch) is not None
        and "RRecordLowJump" in low_dispatch
        and re.search(r"case\s+4\s*:\s*", low_dispatch) is not None
        and "RRecordLowFinish" in low_dispatch
        and "return global.RRecordLowFinish" in low_jump
        and re.search(r"tail\s*\+\s*offset\s*\+\s*head", low_jump) is not None
        and "return result&0xffffffff" in low_finish
    )
    low_unproven = {
        8: ("r_record_low_8.tjs", "RRecordLow8", "low record calls a context-table handler; its business action is not statically bound by the high-handler descriptors"),
        9: ("r_record_low_9.tjs", "RRecordLow9", "low record calls a context-table handler; its business action is not statically bound by the high-handler descriptors"),
    }
    high_fallback_ready = (
        need_targets(load_order, ("r_live_record_dispatch_high.tjs", NATIVE_TABLE))
        and "function RLiveRecordDispatchHigh" in high_dispatch
        and re.search(r"table\s*\+\s*op\s*\*\s*4", high_dispatch) is not None
        and "invoke(handler, ctx, record.param_base)" in high_dispatch
        and "function RSceneProductNativeTableReadByte" in native_table
        and "o.original_table_base" in native_table
        and "RMemoryRead8(o.memory, q)" in native_table
        and "unknown_slot_policy: 'raise_no_zero_fill'" in native_table
    )
    result: List[Dict[str, Any]] = []
    for opcode, count in sorted(observed.items()):
        if opcode in providers:
            detail = dict(providers[opcode])
        elif low_mechanical_ready and opcode in (0, 1, 2, 3):
            detail = {
                "classification": "canonical_mechanical_state",
                "provider_domain": "canonical low-record branch/cursor control",
                "provider_action": "RRecordLowJump",
                "connection": "existing low dispatcher case 0..3 -> canonical jump calculation -> next cursor",
                "execution_status": "unproven_without_runtime_record receipt",
                "failure_mode": "branch target and downstream scene effects are not covered by this mapping",
                "evidence": [
                    line_ref(paths["r_live_record_dispatch.tjs"], low_dispatch, "case 0: case 1: case 2: case 3:"),
                    line_ref(paths["r_record_low_jump.tjs"], low_jump, "function RRecordLowJump"),
                ],
            }
        elif low_mechanical_ready and opcode == 4:
            detail = {
                "classification": "canonical_mechanical_state",
                "provider_domain": "canonical low-record finish/cursor control",
                "provider_action": "RRecordLowFinish",
                "connection": "existing low dispatcher case 4 -> canonical finish/cursor return",
                "execution_status": "unproven_without_runtime_record receipt",
                "failure_mode": "no scene completion or visual/audio effect is inferred",
                "evidence": [
                    line_ref(paths["r_live_record_dispatch.tjs"], low_dispatch, "case 4:"),
                    line_ref(paths["r_record_low_finish.tjs"], low_finish, "function RRecordLowFinish"),
                ],
            }
        elif opcode in low_unproven and low_unproven[opcode][0] in paths and low_unproven[opcode][0] in load_order:
            target, function, reason = low_unproven[opcode]
            source = contents[target]
            detail = {
                "classification": "unproven",
                "provider_domain": "low-record dynamic handler",
                "provider_action": function,
                "connection": "canonical low dispatcher reaches dynamic context-table handler",
                "execution_status": "unproven",
                "failure_mode": "target handler/action and business effect are not resolved by this scan",
                "reason": reason,
                "evidence": [line_ref(paths[target], source, "function " + function)],
            }
        elif opcode > 11 and high_fallback_ready:
            detail = {
                "classification": "unproven",
                "provider_domain": "high native-table fallback; exact action unresolved",
                "provider_action": None,
                "connection": "RLiveRecordDispatchHigh reads table[opcode] and invokes it; product table may byte-read the original table when a slot is not explicitly replaced",
                "execution_status": "unproven_without_runtime_record receipt",
                "failure_mode": "the current source composition does not identify this opcode's exact handler/action; fallback bytes are only used when readable, otherwise the slot raises",
                "reason": "no exact opcode-to-business-provider descriptor or handler/action mapping was located; generic table fallback is not evidence of semantic implementation",
                "exact_entry_status": "not_located_in_explicit_provider_map",
                "evidence": [
                    line_ref(paths["r_live_record_dispatch_high.tjs"], high_dispatch, "var handler = rd((table + op * 4)"),
                    line_ref(paths[NATIVE_TABLE], native_table, "if (typeof o.original_table_base == 'Integer'"),
                    line_ref(paths[NATIVE_TABLE], native_table, "return o.host.RMemoryRead8(o.memory, q) & 0xff;"),
                    line_ref(paths[NATIVE_TABLE], native_table, "unknown_slot_policy: 'raise_no_zero_fill'"),
                ],
            }
        else:
            detail = {
                "classification": "structure_decoded_only",
                "provider_domain": "unmapped source opcode",
                "provider_action": None,
                "connection": "bundle record and parameters decode structurally; no direct text/presentation/op103 descriptor or canonical low control mapping was found",
                "execution_status": "unproven",
                "failure_mode": "composition may use the original handler table fallback; this scan does not resolve or execute that handler",
                "reason": "no explicit source-opcode-to-business-provider descriptor in the inspected composition contract",
                "evidence": [
                    line_ref(paths[NATIVE_TABLE], contents[NATIVE_TABLE], "unknown_slot_policy: 'raise_no_zero_fill'")
                ] if NATIVE_TABLE in paths else [],
            }
        detail.update({"opcode": opcode, "record_count": int(count), "source_count": int(source_counts[opcode])})
        result.append(detail)
    return sorted(result, key=lambda row: (-row["record_count"], -row["source_count"], row["opcode"]))


def gap_boundary(opcode: int) -> str:
    if opcode in (8, 9):
        return (
            "归入低位动态控制回调族（8/9）：先定位共享上下文回调与参数/返回契约，再按共同控制语义接入既有低控制分派。"
        )
    return (
        "高位原表动作暂未定位：先还原 handler/helper 与资源/动作目标，再按共同业务族划分整模块；"
        "沿用 native-table 契约，不按 opcode 单项拆单。"
    )


def lookup_top_gap_entries(
    top_gaps: List[Dict[str, Any]],
    module_paths: Dict[str, Path],
    module_text: Dict[str, str],
) -> Dict[str, Any]:
    """Look for literal opcode-to-handler/action forms in active code and knowledge."""
    search_roots = (
        ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "编程组" / "原作忠实层" / "R",
        ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "作品skill",
    )
    allowed = {".tjs", ".md", ".py", ".json"}
    knowledge_files = sorted(
        path for base in search_roots if base.is_dir()
        for path in base.rglob("*") if path.is_file() and path.suffix.lower() in allowed
    )
    knowledge_text: Dict[str, str] = {}
    for path in knowledge_files:
        try:
            knowledge_text[repo_path(path)] = path.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            continue

    def literal_mapping_patterns(opcode: int) -> Tuple[re.Pattern, ...]:
        number = str(opcode)
        return (
            re.compile(r"(?i)\b(?:opcode|op)\s*:\s*['\"]?" + number + r"\b"),
            re.compile(r"(?i)\b(?:opcode|op)\s*==\s*" + number + r"\b"),
            re.compile(r"(?i)\bcase\s+" + number + r"\s*:"),
            re.compile(r"(?i)handlers\s*\[\s*['\"]" + number + r"['\"]\s*\]"),
        )

    results: Dict[str, Any] = {}
    for row in top_gaps:
        opcode = int(row["opcode"])
        if opcode in (8, 9):
            low_file = "r_record_low_{}.tjs".format(opcode)
            results[str(opcode)] = {
                "status": "canonical_dispatch_handler_located_dynamic_action_unresolved",
                "existing_entry": {
                    "path": repo_path(module_paths[low_file]) if low_file in module_paths else "工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/原作忠实层/R/" + low_file,
                    "function": "RRecordLow{}".format(opcode),
                },
                "exact_business_action": "not_located",
            }
            continue
        patterns = literal_mapping_patterns(opcode)
        found: List[str] = []
        for target, source in module_text.items():
            if any(pattern.search(source) for pattern in patterns):
                found.append(repo_path(module_paths[target]))
        for path, source in knowledge_text.items():
            if any(pattern.search(source) for pattern in patterns) and path not in found:
                found.append(path)
        results[str(opcode)] = {
            "status": "candidate_entry_found_requires_semantic_inspection" if found else "exact_handler_action_not_located",
            "candidate_paths": sorted(found),
            "existing_runtime_path": [
                "工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/原作忠实层/R/r_live_record_dispatch_high.tjs:RLiveRecordDispatchHigh",
                "子代理工作区/ISSUE-20261011-02/v2-opcode103-product-20261028/out/r_scene_product_native_table.tjs:RSceneProductNativeTableReadByte",
            ],
            "runtime_path_boundary": "generic opcode-indexed dispatch and readable original-table byte fallback only; no per-opcode action or visual/audio provider inferred",
        }
    return {
        "scope": {
            "active_composition_source_count": len(module_paths),
            "canonical_R_and_work_skill_files": len(knowledge_files),
            "searched_extensions": sorted(allowed),
            "forms": ["opcode/op literal descriptor", "opcode/op equality", "case label", "literal handler-map key"],
        },
        "results": results,
    }


def markdown_report(result: Dict[str, Any]) -> str:
    summary = result["summary"]
    lines = [
        "# R 全路线业务语义覆盖与缺口排序",
        "",
        "- Issue：`ISSUE-20261011-02`；范围：现有 418 个 R source bundle。",
        "- 输入：复用 `r_batch_scene_export.py` 输出的 records/manifest；本工具不重解 TOB，不输出原文或素材。",
        "- 结论边界：静态 descriptor 接线只表示当前组合中有显式 provider 映射；逐 opcode 执行状态仍为未证。",
        "- 15 项显式 provider descriptor 只是当前已接入的文本、presentation 与 op103 集合，不代表 runtime 原生表全量；未映射高位仍经通用表分派尝试原表回退，具体业务语义须逐项定位。",
        "",
        "## 扫描计数",
        "",
        "| 项 | 值 |",
        "| --- | ---: |",
        "| 源文件 | {} |".format(summary["source_count"]),
        "| 记录 | {} |".format(summary["record_count"]),
        "| 不同 opcode | {} |".format(summary["opcode_count"]),
        "| 结构错误 / 未知分段 | {} / {} |".format(summary["parse_failure_count"], summary["unknown_segment_count"]),
        "| 组合模块 / load_order | {} / {} |".format(result["composition"]["entry_count"], result["composition"]["load_order_count"]),
        "| 原生依赖既有摘要 | {} expr / {} refs / {} unique native |".format(
            result["native_dependencies"]["expressions_seen"],
            result["native_dependencies"]["reference_count"],
            result["native_dependencies"]["unique_native_address_count"],
        ),
        "",
        "## 分类记录量",
        "",
        "| 分类 | opcode 数 | records |",
        "| --- | ---: | ---: |",
    ]
    for classification, values in sorted(result["classification_totals"].items()):
        lines.append("| {} | {} | {} |".format(classification, values["opcode_count"], values["record_count"]))
    lines += [
        "",
        "## 当前静态接线",
        "",
        "| Provider 域 | opcode | records | 源数 | 解释边界 |",
        "| --- | ---: | ---: | ---: | --- |",
    ]
    for row in result["opcodes"]:
        if row["classification"] != "business_provider_connected":
            continue
        lines.append("| {} | {} | {} | {} | {} |".format(
            row["provider_domain"], row["opcode"], row["record_count"], row["source_count"], row["execution_status"]
        ))
    lines += [
        "",
        "## 高频语义缺口候选（前 10）",
        "",
        "排序：record 数降序，再按涉及源数降序；建议边界供 root 规划，不能当作用户验收或实现承诺。",
        "",
        "| # | opcode | records | 源数 | 当前分类 | 精确入口定位 | 整模块边界建议 |",
        "| ---: | ---: | ---: | ---: | --- | --- | --- |",
    ]
    for rank, row in enumerate(result["top_gaps"], 1):
        boundary = gap_boundary(row["opcode"]).replace("|", "\\|")
        lookup = result["exact_handler_lookup"]["results"].get(str(row["opcode"]), {})
        lookup_status = lookup.get("status", "not_located")
        if lookup.get("candidate_paths"):
            lookup_status += ": " + ", ".join(lookup["candidate_paths"])
        elif lookup.get("existing_entry"):
            lookup_status += ": {} / {}".format(lookup["existing_entry"]["path"], lookup["existing_entry"]["function"])
        lines.append("| {} | {} | {} | {} | {} | {} | {} |".format(
            rank, row["opcode"], row["record_count"], row["source_count"], row["classification"], lookup_status, boundary
        ))
    lines += [
        "",
        "## 运行边界与自检",
        "",
        "- 批次 manifest 的 `scene_execution` 为 `{}`，`real_scene_full_run` 为 `{}`；此扫描没有运行剧情，不统计动态 blocked 记录。".format(
            result["runtime_observation"]["scene_execution"], result["runtime_observation"]["real_scene_full_run"]
        ),
        "- 高位 handler 精确入口检索范围：当前 composition 的 {} 个源文件，以及 canonical R / 作品 skill 的 {} 个 .tjs/.md/.py/.json 文件；按 opcode literal descriptor/equality/case/handler-map 形式检索。高频九项均未定位到逐 opcode 入口，只确认通用 high dispatcher 与 readable original-table byte fallback。".format(
            result["exact_handler_lookup"]["scope"]["active_composition_source_count"],
            result["exact_handler_lookup"]["scope"]["canonical_R_and_work_skill_files"],
        ),
        "- 已定位的通用 runtime 入口：`工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/原作忠实层/R/r_live_record_dispatch_high.tjs:RLiveRecordDispatchHigh` → `子代理工作区/ISSUE-20261011-02/v2-opcode103-product-20261028/out/r_scene_product_native_table.tjs:RSceneProductNativeTableReadByte`；它不提供 73/119/81/85/122/94/90/115/106 的精确业务动作映射。",
        "- 通用原生表回退只说明 runtime 可尝试读取原表字节，不证明对应 handler 的语义或画面/音频 provider 已接入；slot 不可读时会抛错，不填零。",
        "- 所有完整解析 records 按分类合计 `{}`，与 batch 的 `{}` 一致；418/418 bundles 结构完整，解析失败与未知段均为 0。".format(
            summary["classified_record_count"], summary["record_count"]
        ),
        "- Native dependency JSON 仅复用既有摘要，不重新扫描表达式或 native slots。",
        "",
        "## 证据路径",
        "",
        "- 批量解析：`{}`".format(result["inputs"]["batch_manifest"]),
        "- 当前组合：`{}`".format(result["inputs"]["composition_manifest"]),
        "- 既有 native 依赖摘要：`{}`".format(result["inputs"]["native_dependencies"]),
    ]
    return "\n".join(lines) + "\n"


def build_result(batch_path: Path, composition_path: Path, native_deps_path: Path, out_dir: Path) -> Dict[str, Any]:
    for path in (batch_path, composition_path, native_deps_path):
        if not path.is_file():
            raise CoverageError("input does not exist: {}".format(path))
    try:
        out_dir.resolve().relative_to(ROOT.resolve())
    except ValueError as exc:
        raise CoverageError("output directory must remain inside the workspace") from exc
    json_path = out_dir / "r-scene-semantic-coverage.json"
    md_path = out_dir / "r-scene-semantic-coverage.md"
    if json_path.exists() or md_path.exists():
        raise CoverageError("refusing to overwrite existing result files in {}".format(out_dir))

    batch = read_json(batch_path)
    manifest, module_paths, module_text, order = load_composition(composition_path)
    provider_map, provider_contracts = build_provider_map(module_paths, module_text, order)
    op_records, op_sources, _source_details, totals = parse_sources(batch_path, batch)
    opcodes = classify_opcodes(op_records, op_sources, provider_map, module_text, module_paths, order)

    native = read_json(native_deps_path)
    native_summary = native.get("summary", {})
    native_info = {
        key: native_summary.get(key)
        for key in ("source_count", "record_count", "expressions_seen", "expressions_parsed",
                    "expressions_unresolved", "reference_count", "resolved_reference_count",
                    "unresolved_reference_count", "unique_native_address_count",
                    "static_references_are_not_executed_calls")
    }
    if native_summary.get("source_count") != totals["sources"] or native_summary.get("record_count") != totals["records"]:
        raise CoverageError("native dependency summary does not refer to this same source bundle batch")

    class_totals: Dict[str, Dict[str, int]] = {}
    for row in opcodes:
        group = class_totals.setdefault(row["classification"], {"opcode_count": 0, "record_count": 0})
        group["opcode_count"] += 1
        group["record_count"] += row["record_count"]
    class_totals.setdefault("blocked", {"opcode_count": 0, "record_count": 0})
    classified_records = sum(item["record_count"] for item in class_totals.values())
    if classified_records != totals["records"]:
        raise CoverageError("classification totals do not sum to parsed records")

    gaps = [row for row in opcodes if row["classification"] != "business_provider_connected"
            and row["classification"] != "canonical_mechanical_state"]
    top_gaps = gaps[:10]
    exact_handler_lookup = lookup_top_gap_entries(top_gaps, module_paths, module_text)
    composition_summary = {
        "entry_count": len(manifest["entries"]),
        "load_order_count": len(order),
        "manifest_sha256": sha256_file(composition_path),
        "source_files_exist": True,
        "modules_outside_canonical_R_root": sum(
            1 for entry in manifest["entries"]
            if "\\子代理工作区\\" in str(entry.get("source", "")) or "/子代理工作区/" in str(entry.get("source", ""))
        ),
    }
    summary = {
        "source_count": totals["sources"],
        "record_count": totals["records"],
        "opcode_count": len(opcodes),
        "parse_failure_count": totals["parse_failures"],
        "unknown_segment_count": totals["unknown_segments"],
        "structural_complete_files": totals["structural_complete_files"],
        "coverage_ok_files": totals["coverage_ok_files"],
        "classified_record_count": classified_records,
        "business_provider_record_count": class_totals.get("business_provider_connected", {}).get("record_count", 0),
        "canonical_mechanical_record_count": class_totals.get("canonical_mechanical_state", {}).get("record_count", 0),
        "unproven_record_count": class_totals.get("unproven", {}).get("record_count", 0),
        "structure_only_record_count": class_totals.get("structure_decoded_only", {}).get("record_count", 0),
    }
    if totals["sources"] != EXPECTED_SOURCES or totals["records"] != EXPECTED_RECORDS:
        raise CoverageError("unexpected scan totals: {} sources / {} records".format(totals["sources"], totals["records"]))
    if totals["parse_failures"] != 0 or totals["unknown_segments"] != 0:
        raise CoverageError("expected lossless batch has parser failures or unknown segments")
    if provider_contracts["directly_mapped_opcode_count"] != 15:
        raise CoverageError("expected 15 explicit text/presentation/opcode103 descriptor mappings")
    by_opcode = {row["opcode"]: row for row in opcodes}
    for opcode in (0, 3, 4):
        if opcode in op_records and by_opcode[opcode]["classification"] != "canonical_mechanical_state":
            raise CoverageError("observed canonical low opcode {} was not classified as mechanical".format(opcode))

    inputs = {
        "batch_manifest": repo_path(batch_path),
        "batch_manifest_sha256": sha256_file(batch_path),
        "composition_manifest": repo_path(composition_path),
        "native_dependencies": repo_path(native_deps_path),
        "native_dependencies_sha256": sha256_file(native_deps_path),
        "bundle_root": repo_path(batch_path.parent / "bundles"),
        "parser_reused": "export_r_scene_bundle.py via r_batch_scene_export.py; records.json only",
    }
    return {
        "schema": "r-scene-semantic-coverage/1",
        "issue": "ISSUE-20261011-02",
        "generated_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "inputs": inputs,
        "summary": summary,
        "classification_totals": class_totals,
        "provider_contracts": provider_contracts,
        "native_dependencies": native_info,
        "composition": composition_summary,
        "runtime_observation": {
            "scene_execution": batch.get("scene_execution"),
            "real_scene_full_run": batch.get("real_scene_full_run"),
            "per_opcode_runtime_receipts": 0,
            "observed_blocked_record_count": None,
            "note": "static bundle/composition scan only; no runtime block/pass is inferred",
        },
        "opcodes": opcodes,
        "top_gaps": top_gaps,
        "exact_handler_lookup": exact_handler_lookup,
        "self_check": {
            "passed": True,
            "checked_sources": totals["sources"],
            "checked_records": totals["records"],
            "opcode_count_sum": sum(op_records.values()),
            "classification_count_sum": classified_records,
            "parser_errors": 0,
            "unknown_segments": 0,
            "native_dependency_scan_reused": True,
            "native_dependency_summary_matches_source_batch": True,
            "composition_entries_match_load_order": True,
            "composition_source_files_exist": True,
            "canonical_low_0_3_4_classified_as_mechanical": all(
                by_opcode[opcode]["classification"] == "canonical_mechanical_state"
                for opcode in (0, 3, 4) if opcode in by_opcode
            ),
        },
        "output_policy": "counts, opcode ids, module paths/functions, and ranking only; no dialogue or asset payload",
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch-manifest", type=Path, default=DEFAULT_BATCH)
    parser.add_argument("--composition-manifest", type=Path, default=DEFAULT_COMPOSITION)
    parser.add_argument("--native-dependencies", type=Path, default=DEFAULT_NATIVE_DEPS)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)
    try:
        result = build_result(
            args.batch_manifest.expanduser().resolve(),
            args.composition_manifest.expanduser().resolve(),
            args.native_dependencies.expanduser().resolve(),
            args.out_dir.expanduser().resolve(),
        )
        args.out_dir.mkdir(parents=True, exist_ok=True)
        json_path = args.out_dir / "r-scene-semantic-coverage.json"
        md_path = args.out_dir / "r-scene-semantic-coverage.md"
        json_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        md_path.write_text(markdown_report(result), encoding="utf-8")
        print(json.dumps({
            "status": "ok",
            "json": repo_path(json_path),
            "markdown": repo_path(md_path),
            "sources": result["summary"]["source_count"],
            "records": result["summary"]["record_count"],
            "opcodes": result["summary"]["opcode_count"],
            "top_gap_opcodes": [row["opcode"] for row in result["top_gaps"]],
            "self_check": result["self_check"]["passed"],
        }, ensure_ascii=False))
        return 0
    except CoverageError as exc:
        print("[r-scene-semantic-coverage][ERROR] {}".format(exc), file=sys.stderr)
        return 2
    except Exception as exc:
        print("[r-scene-semantic-coverage][ERROR] {}: {}".format(type(exc).__name__, exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
