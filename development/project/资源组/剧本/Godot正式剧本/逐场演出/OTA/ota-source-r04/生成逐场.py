"""Freeze the unified AfterStory source performance and per-call asset references."""

from argparse import ArgumentParser
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import sys

from 系统位置 import SYSTEM_MODULE_CUES, SystemPositions
from 素材连接 import AssetCatalog


HERE = Path(__file__).resolve().parent
OTA = HERE.parent
R02 = OTA / "ota-waits-r02"
R03 = OTA / "ota-stage-r03"
sys.path.insert(0, str(R02))
import 生成演出 as base


ROUTES = base.SEM / "ota-3221-routes"
sys.path.insert(0, str(ROUTES))
import route_graph


ASSETS = base.FORMAL.parent.parent / "游戏资源库/五源定稿候选"
RULES = HERE / "补充规则.json"
INPUTS = {
    "original_index": base.RECORDS,
    "original_rules": OTA / "规则.json",
    "original_index_verification": OTA / "复核.json",
    "wait_review": OTA / "独审-原位画音与输入等待-ota-waits-r02.md",
    "stage_review": OTA / "独审-原画面生产者-ota-stage-r03.md",
    "wait_verification": R02 / "复核.json",
    "stage_verification": R03 / "复核.json",
    "stage_machine": R03 / "画面机读.jsonl",
    "wait_rules": R02 / "规则.json",
    "stage_rules": R03 / "规则.json",
    "op90_fixture": base.SEM / "ota-3216-foreground/original-visual-r01/layers-native01.json",
    "op90_review": base.SEM / "ota-reviews-3210/3216-original-visual-r01/review.md",
    "compact_expression_parser": ROUTES / "route_graph.py",
    "compact_choice_score": base.SEM / "ota-3231-extra-branch/branch-evidence-r01.json",
    "physical_tail": base.SEM / "ota-3246-story-returns/r02/tail-entry-r02.json",
    "dialog_fade": base.SEM / "ota-3217-audio/HANDOFF-original-visual-audio-tail-r01.md",
    "dialog_nodes": base.SEM / "ota-3244-original-composition/r04/HANDOFF.md",
    "unified_rules": RULES,
    "unified_generator": HERE / "生成逐场.py",
    "system_generator": HERE / "系统位置.py",
    "asset_binding": HERE / "素材连接.py",
}
EXTRA_TYPED = {0, 3, 4, 7, 8, 9, 12, 13, 14, 18, 27, 113, 114}
KNOWN_DIALOG_SHAPE = {113: [0, 750, 1], 114: [0]}


def compact(value):
    return (json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")


def waiting_by_scene():
    for row in base.lines(R02 / "索引.jsonl"):
        raw = (R02 / row["machine"]).read_bytes()
        assert base.digest(raw) == row["machine_sha256"]
        yield row["scene"], {record["offset"]: record for record in map(json.loads, raw.splitlines())}


def index_stage():
    rows = defaultdict(dict)
    for r in base.lines(INPUTS["stage_machine"]):
        assert r["offset"] not in rows[r["scene"]]
        rows[r["scene"]][r["offset"]] = r
    return rows


def collect_rules():
    waiting = base.load(INPUTS["wait_rules"])
    stage = base.load(INPUTS["stage_rules"])["rules"]
    original = base.load(INPUTS["original_rules"])
    extra = base.load(RULES)
    final = {}
    for key, item in waiting["rules"].items():
        final[f"tob.{key}"] = item
    for key, item in stage.items():
        prior = final.get(f"tob.{key}", {})
        final[f"tob.{key}"] = item if key in {"56", "57"} else {
            **prior, **item, "evidence": list(dict.fromkeys(prior.get("evidence", []) + item["evidence"])),
        }
    for key, item in extra["tob"].items():
        prior = final.get(f"tob.{key}", {})
        final[f"tob.{key}"] = {**prior, **item}
    for key in ("tob.113", "tob.114"):
        final[key]["evidence"] = ["dialog_fade", "dialog_nodes"]
    for key in ("tob.4",):
        final[key]["evidence"] = ["compact_expression_parser", "compact_choice_score"]
    for key in ("tob.0", "tob.3", "tob.7", "tob.8", "tob.9", "tob.terminator"):
        final[key]["evidence"] = ["physical_tail", "story_return_review"]
    for key, item in extra["sob"].items():
        final[f"sob.{key}"] = item
    for key, item in extra["h58"].items():
        final[f"h58.{key}"] = {**item, "evidence": ["service_h58", "service_h58_review"]}
    assert len([key for key in final if re.fullmatch(r"tob\.\d+", key)]) == 79
    return final, waiting["facts"], original, extra


def expression_writes(raw, event):
    pos = base.address(event)
    record, error = route_graph.parse_record(raw, pos)
    assert not error and record["opcode"] == 4
    assert record["raw_sha256"] == event["original"]["record_sha256"]
    value, = record["items"]
    expr = route_graph.expression_span(raw, value["expr_start"], value["expr_end"])
    rel = route_graph.compact_relocs(raw, expr)
    instructions = list(route_graph.bytecode(raw, expr, rel))
    opcode_order = [op for _, op, _ in instructions]
    if opcode_order == [31, 1]:
        value, (group, index) = instructions[0][2]
        assert group == 0 and isinstance(value, int)
        return {"destination": {"bank": "G0", "index": index}, "value": {"u32": value},
                "original_vm_opcodes": opcode_order}
    assert opcode_order == [32, 13, 31, 1]
    _, _, read_args = instructions[0]
    _, _, add_args = instructions[1]
    _, _, write_args = instructions[2]
    assert read_args == [(0, 286), (4, 16)] and add_args == [0, 1, (4, 32)] and write_args == [0, (0, 286)]
    return {"destination": {"bank": "G0", "index": 286},
            "value": {"operation": "add_u32", "left": {"bank": "G0", "index": 286}, "right": 1},
            "original_vm_opcodes": opcode_order}


def apply_overlay(event, row, flow, prefix):
    assert event["original"]["record_sha256"] == row["record_sha256"]
    assert event["next"]["lexical"]["offset"] == row["lexical_next"]
    assert event["original"]["op"] == row["op"]
    if "resource_uses" in row:
        by_use = {r["use_id"]: r for r in event["resources"]}
        for use in row["resource_uses"]:
            original_use = by_use[use["use_id"]]
            assert all(original_use[key] == val for key, val in use.items())
        flow["source_request_order"] = [r["use_id"] for r in row["resource_uses"]]
    common = {"offset", "record_sha256", "op", "lexical_next", "resource_uses"}
    source = {"source", "scene", "coordinate", "source_sha256", "replacement_rule_for_r02"}
    for key, value in row.items():
        if key not in common and key not in source:
            assert key not in flow or flow[key] == value, (prefix, key, row)
            flow[key] = value


def message_relation(event, all_by_offset, choices_by_address):
    pc = base.address(event)
    successor = event["next"]["lexical"]["offset"]
    targets = {13: "choice_publish", 16: "dialogue_wait", 17: "choice_wait"}
    next_op = base.op(all_by_offset[successor])
    assert next_op in targets
    row = {"value": base.number(event, 0), "restore_target": successor, "restore_target_role": targets[next_op]}
    if next_op != 16:
        assert pc in choices_by_address
        row["menu_id"] = choices_by_address[pc]["id"]
    return row


def validate_op90(doc, fixture):
    at = 2070
    event = next(r for r in doc["events"] if base.address(r) == at)
    tests = [r for r in fixture["tests"] if r["op"] == 90]
    assert len(tests) == 2 and {t["shared_bitmap"] for t in tests} == {True, False}
    for case in tests:
        assert case["site"] == at and case["record"] == event["original"]["record_sha256"]
        assert case["source"] == doc["original_scene"]["source_sha256"]
        assert case["next"] == event["next"]["lexical"]["offset"]
        front_before, rear_before = case["states_before"]
        front_after, rear_after = case["states_after"]
        assert front_before["effect"] and rear_before["effect"]
        assert not front_after["effect"] and not rear_after["effect"]
        assert front_after["sprite"] == front_before["sprite"] != rear_after["sprite"]
        assert front_after["bitmap"] == front_before["bitmap"] == rear_after["bitmap"]
        assert all(front_after[k] == rear_after[k] for k in ("name", "rank", "x", "y", "alpha"))


def annotate_tob(doc, raw, waits, stage, tails, rules, h58, counts):
    events = doc["events"]
    source = doc["original_scene"]
    by_offset = {base.address(e): e for e in events}
    assert len(by_offset) == len(events)
    menu_sites, messages = {}, {}
    for event in events:
        if base.op(event) == 17:
            pick = waits[base.address(event)]["choice"]
            for role in ("prompt", "prompt_prep", "prompt_mark", "menu", "choice_mark"):
                menu_sites[pick[role]["offset"]] = {"role": role, "id": pick["id"],
                                                     "original_wait": base.address(event)}
    overlap = set(waits) & set(stage)
    counts["stage_wait_overlap"] += len(overlap)
    counts["only_stage"] += len(set(stage) - set(waits))
    counts["wait_sites"] += len(waits)
    counts["stage_sites"] += len(stage)
    for event in events:
        at = base.address(event)
        opcode = base.op(event)
        if opcode is None:
            if event["operation"] == "ota.literal":
                event["rule"] = "tob.literal"
                event["reader"] = True
            elif event["operation"] == "ota.terminator":
                event["rule"] = "tob.terminator"
                assert tails["files_and_lookup"][doc["scene"]]["tail"] == at
                result = event["next"]["physical_tail"]
                event["next"]["legal_resume_lookup_can_enter"] = False
                assert (doc["scene"] not in tails["structural_skipped_tails"]) == bool(
                    result["reachable_root_contexts"]
                ), (doc["scene"], at, result["classification"])
            elif event["operation"] == "ota.standalone":
                counts["tob_standalone"] += 1
                if notification := h58.get((doc["scene"], at)):
                    assert len(notification) == 2 and [r["selector"] for r in notification] == [8, 7]
                    assert all(r["source_sha256"] == source["source_sha256"] and r["parent_end"] == event["original"]["end"]
                               for r in notification)
                    event["service_frames"] = notification
                    event["purpose_rules"] = ["h58.8", "h58.7"]
                    counts["tob_h58_frames"] += len(notification)
            if at in menu_sites:
                event["choice_anchor"] = menu_sites[at]
            continue
        raw_record = event["original"]
        assert raw_record["source_sha256"] == source["source_sha256"]
        assert raw_record["record_sha256"] == base.digest(raw[at:raw_record["end"]])
        event["rule"] = f"tob.{opcode}"
        event["label"] = rules[event["rule"]]["label"]
        event["reader"] = True
        flow = {}
        if at in waits:
            apply_overlay(event, waits[at], flow, "r02")
        if at in stage:
            stage_row = stage[at]
            assert stage_row["source_sha256"] == source["source_sha256"]
            apply_overlay(event, stage_row, flow, "r03")
        if opcode in EXTRA_TYPED:
            counts["additional_tob_rules_bound"] += 1
            if opcode == 4:
                flow["state_write"] = expression_writes(raw, event)
                kind = "constant" if "u32" in flow["state_write"]["value"] else "increment"
                counts[f"compact_{kind}"] += 1
            if opcode == 12:
                message = message_relation(event, by_offset, menu_sites)
                assert message["value"] not in messages
                messages[message["value"]] = message["restore_target"]
                flow["message"] = message
            if opcode in KNOWN_DIALOG_SHAPE:
                actual = [base.number(event, n) for n in range(len(event["parameters"]))]
                assert actual == KNOWN_DIALOG_SHAPE[opcode]
                flow["message_window_request"] = {
                    "visible": bool(actual[0]), "waits_for_fade": opcode == 113,
                    **({"duration_ms": actual[1], "allow_early_input": bool(actual[2])} if opcode == 113 else {}),
                }
        if at in menu_sites:
            event["choice_anchor"] = menu_sites[at]
        if opcode == 90:
            assert at in stage
            flow["character_transfer"] = rules["tob.90"]["steps"]
            counts["op90_corrected"] += 1
        if bad_use := flow.get("index_correction"):
            assert [r["use_id"] for r in event["resources"]] == [bad_use["use_id"]] == [74158]
            event["original_resource_index_exception"] = event.pop("resources")[0]
            event["resources"] = []
        if flow:
            event["performance"] = flow
        counts["tob_command_records"] += 1
    restore = tails["files_and_lookup"][doc["scene"]]
    assert restore["file_sha256"] == source["source_sha256"]
    observed = Counter(str(base.op(by_offset[off])) for off in messages.values())
    assert dict(observed) == restore["message_lookup_target_ops"]
    doc["message_lookup"] = {
        "body": restore["body"],
        "negative_message_uses_body": True,
        "missing_message_result": "restore_failed",
        "targets": dict(sorted(messages.items())),
    }


def event_description(event):
    flow = event.get("performance", {})
    content = []
    if target := event["next"].get("control"):
        if dest := target.get("if_taken"):
            if isinstance(dest, list):
                content.append("按本次入口与原父栈选 " + "／".join(dest))
            else:
                content.append(str(dest.get("position") or dest.get("kind") or dest.get("action") or "依父栈"))
    if mark := flow.get("message"):
        content.append(f"消息 {mark['value']}，续原位 @{mark['restore_target']}")
    for ref in event.get("body_refs", []):
        content.append(f"中文稿源第 {ref['seq']} 槽")
    if line := flow.get("page"):
        content.append(f"中文稿源第 {line['text']['seq']} 槽，正文 @{line['literal']['offset']}")
    if pick := flow.get("choice"):
        content.append(f"提示 @{pick['prompt']['offset']}，选单 @{pick['menu']['offset']}，按原结果分支")
    if choice_anchor := event.get("choice_anchor"):
        content.append(f"选择 {choice_anchor['id']}，原等待 @{choice_anchor['original_wait']}")
    if write := flow.get("state_write"):
        slot = write["destination"]["index"]
        value = write["value"]
        content.append(f"G0[{slot}] ← {value['u32']}" if "u32" in value else f"G0[{slot}] 加 1")
    labeled = {"logical_page": "页", "character_row": "人物行", "logical_object": "对象",
               "duration_ms": "毫秒", "track": "曲号", "physical_slot": "设备槽"}
    for key, value in flow.get("selected", {}).items():
        if key in labeled:
            content.append(f"{labeled[key]} {value}")
    if task := flow.get("consumes_current_task"):
        content.append(f"页 {task['owner_page']}，读取当前 {task['owner_field']} 任务")
    if producer := flow.get("same_slot_lexical_producer"):
        content.append(f"@{producer['offset']} 的 {producer['family']} 需仍占用原槽")
    if task := flow.get("task"):
        content.append(task["family"])
        if "owner_field" in task:
            content.append(f"页 {task['owner_page']}，字段 {task['owner_field']}")
        if "phase_durations_ms" in task:
            content.append("闪色两段 " + " / ".join(map(str, task["phase_durations_ms"])) + "ms")
    if fade := flow.get("message_window_request"):
        if fade["waits_for_fade"]:
            content.append(f"等原窗淡出 {fade['duration_ms']}ms 或许可提前结束")
    if "character_transfer" in flow:
        content.append("清后页旧行 → 摘前页活动任务、保留前页图 → 后页克隆 sprite、共享位图")
    if args := flow.get("arguments"):
        content.extend(
            f"{arg['meaning']} {'原空位' if arg['value'] is None else arg['value']}"
            for arg in args
            if arg["meaning"] and arg["meaning"] != "原图名"
        )
    if frame := event.get("service_frame"):
        content.append(f"H58({frame['selector']})，实参帧 @{frame['frame_pc']}")
    if cue := event.get("context_cue"):
        content.append(cue["label"] + "。 " + cue["boundary"])
    if exception := event.get("original_resource_index_exception"):
        content.append(f"旧 UseID {exception['use_id']}，此位仅停曲")
    return " · ".join(content)


def director(doc, rules):
    name = doc["scene"]
    header = [
        f"# OTA · {name} 原作演出",
        "",
        f"[机读场稿]({name}.json) · [统一入口](../README.md)",
        "",
        "按原地址查阅。正常后继的实际消费依原谓词、输入、任务和父栈。正文和选项按原位链接稿源。",
        "",
    ]
    if module := doc["control"].get("module"):
        header.extend([module["use"], "", module["flow"], ""])
    else:
        header.extend([
            "[既有中文稿源](../../../../../scene_ota.jsonl) · "
            "[选择前置提示](../../../../正文对位/OTA选择补齐.jsonl)",
            "",
        ])
    header.extend(["| 原位 | 动作 | 演出、控制与素材 | 正常后继 |", "| --- | --- | --- | --- |"])
    for e in doc["events"]:
        if not e["reader"]:
            continue
        pos = base.address(e)
        cue = event_description(e)
        resources = e["resources"]
        if resources:
            names = "、".join(
                f"{r['name']} [{r['use_id']}]（{AssetCatalog.STATUS_NAMES.get(r['asset_binding']['status'], r['asset_binding']['status'])}）"
                for r in resources
            )
            cue = f"{cue} · {names}" if cue else names
        normal = e["next"].get("lexical", {}).get("offset")
        if normal is None:
            normal = e["next"].get("fallthrough", {}).get("offset")
        nxt = f"@{normal}" if normal is not None else ""
        parts = (f"{e['site']['coordinate']} {pos}", e["label"], cue, nxt)
        header.append("| " + " | ".join(map(base.pipe_escape, parts)) + " |")
    if rules:
        header.extend(["", "## 本场动作规则", ""])
        for rule in rules.values():
            summary = [rule["flow"]] if rule.get("flow") else []
            for steps in rule.get("paths", {}).values():
                summary.append(steps if isinstance(steps, str) else "。".join(steps))
            summary = [line.rstrip("。") for line in summary]
            if summary:
                header.append(f"- **{rule['label']}**。" + "。".join(summary) + "。")
    return "\n".join(header) + "\n"


def build(version):
    system = SystemPositions(base)
    asset = AssetCatalog(ASSETS, version, base.pin)
    rules, wait_facts, old_evidence, extra = collect_rules()
    older_inputs = {
        **base.load(INPUTS["wait_verification"])["inputs"],
        **base.load(INPUTS["stage_verification"])["inputs"],
    }
    inputs = {**older_inputs, **{key: base.pin(p) for key, p in {**INPUTS, **system.paths, **asset.paths}.items()}}
    waits, stage = dict(waiting_by_scene()), index_stage()
    tails = base.load(INPUTS["physical_tail"])
    op90_fixture = base.load(INPUTS["op90_fixture"])
    counts = Counter()
    seen_uses = set()
    output = []
    pending = []
    seen_cues = set()
    for item in base.lines(base.RECORDS):
        data = (OTA / item["machine"]).read_bytes()
        assert base.digest(data) == item["sha256"]
        doc = json.loads(data)
        name = doc["scene"]
        source = doc["original_scene"]
        raw = (base.RAW / source["script"]).read_bytes()
        assert base.digest(raw) == source["source_sha256"]
        doc["version"] = "ota-source-r04"
        if source["script_kind"] == "TOB":
            annotate_tob(doc, raw, waits.pop(name), stage.pop(name, {}), tails, rules, system.tob_h58, counts)
            doc["wait_input_facts"] = wait_facts
            doc["text_sources"] = {key: inputs[key] for key in ("existing_text", "choice_prompt")}
            if name == "11_3b0":
                validate_op90(doc, op90_fixture)
            counts["tob_modules"] += 1
        else:
            system.annotate(doc, raw, extra["sob"], counts)
            seen_cues.update((name, base.address(e)) for e in doc["events"] if "context_cue" in e)
            counts["sob_modules"] += 1
        asset.publication(doc, seen_uses)
        for event in doc["events"]:
            if exception := event.get("original_resource_index_exception"):
                asset.bind(exception, name, doc["canonical_assets"], seen_uses)
                assert exception["asset_binding"]["canonical_id"] is None
            for open_item in event["open_items"]:
                pending.append({"scene": name, "site": event["site"], "kind": "source_rule", "category": open_item})
            if detail := event.get("remaining_service_evidence"):
                pending.append({"scene": name, "site": event["site"], "kind": "service_guide", **detail})
        used_rules = {r["rule"] for r in doc["events"] if "rule" in r}
        used_rules.update(r["purpose_rule"] for r in doc["events"] if "purpose_rule" in r)
        used_rules.update(k for event in doc["events"] for k in event.get("purpose_rules", []))
        doc["rules"] = {key: rules[key] for key in sorted(used_rules)}
        references = {k for r in doc["rules"].values() for k in r.get("evidence", [])}
        references.update(k for e in doc["events"] for k in e["evidence"])
        doc["evidence"] = {k: inputs.get(k) or old_evidence[k] for k in sorted(references)}
        reader = director(doc, doc["rules"])
        md = reader.encode("utf-8")
        reader_path, machine_path = f"各场/{name}.md", f"各场/{name}.json"
        doc["director"] = {"sha256": base.digest(md), "markdown": reader}
        machine = compact(doc)
        output.append({
            "source": "OTA", "scene": name, "kind": source["script_kind"],
            "original_sha256": source["source_sha256"],
            "machine": machine_path, "machine_sha256": base.digest(machine),
            "reader": reader_path, "reader_sha256": base.digest(md),
            "event_count": len(doc["events"]),
        })
        yield machine_path, machine
        yield reader_path, md
    assert not waits and not stage
    assert seen_cues == set(SYSTEM_MODULE_CUES), sorted(set(SYSTEM_MODULE_CUES) - seen_cues)
    assert seen_uses == set(asset.calls)
    assert counts["tob_modules"] == 172 and counts["sob_modules"] == 15
    assert counts["tob_command_records"] == 72884 and counts["additional_tob_rules_bound"] == 20113
    assert counts["wait_sites"] == 46195 and counts["stage_sites"] == 7040 and counts["stage_wait_overlap"] == 464
    assert counts["compact_constant"] == 346 and counts["compact_increment"] == 17
    assert counts["op90_corrected"] == 824 and counts["sob_native_calls"] == 1856
    assert counts["sob_h58_frames"] == 43 and counts["tob_h58_frames"] == 34
    assert counts["tob_standalone"] == 95
    counts["asset_uses"] = len(seen_uses)
    index = base.json_lines(output)
    unmatched = base.json_lines(pending)
    yield "逐场索引.jsonl", index
    yield "原边界待证.jsonl", unmatched
    yield "复核.json", base.json_bytes({
        "version": "ota-source-r04",
        "source": "OTA",
        "asset_catalog": asset.identity,
        "counts": dict(sorted(counts.items())),
        "asset_selection": dict(sorted(Counter(c["status"] for c in asset.calls.values()).items())),
        "index_sha256": base.digest(index),
        "pending_sha256": base.digest(unmatched),
        "inputs": inputs,
    })


def main():
    args = ArgumentParser(description=__doc__)
    args.add_argument("--asset-version", choices=["r01", "r02", "r03"])
    args.add_argument("--write", action="store_true")
    options = args.parse_args()
    receipt = HERE / "复核.json"
    if options.write:
        if receipt.exists():
            raise SystemExit("当前镜像已有复核。冻结后请建立新版本。")
        if options.asset_version is None:
            args.error("--write requires --asset-version")
    elif options.asset_version is None:
        options.asset_version = base.load(receipt)["asset_catalog"]["version"]
    mismatches = []
    for path, data in build(options.asset_version):
        target = HERE / path
        if options.write:
            target.parent.mkdir(exist_ok=True)
            target.write_bytes(data)
        elif not target.is_file() or target.read_bytes() != data:
            mismatches.append(path)
    if mismatches:
        raise SystemExit("差异 " + ", ".join(mismatches[:10]) + f"（{len(mismatches)} 件）")
    print("OTA source r04: all source, scene, reader and asset-call outputs verified")


if __name__ == "__main__":
    main()
