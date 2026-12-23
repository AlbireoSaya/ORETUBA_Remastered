"""Bind OTA staging semantics and controlled original receipts to exact TOB positions."""

from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
R02 = HERE.parent / "ota-waits-r02"
sys.path.insert(0, str(R02))
import 生成演出 as base


RULES = HERE / "规则.json"
DATA = base.SEM
VISUAL = DATA / "ota-3216-foreground"
EFFECTS = DATA / "ota-3235-background-effects"
ACTORS = DATA / "ota-3234-character-layers/r01"
PICTURES = DATA / "ota-3233-picture-operations/r01"
INPUTS = {
    "original_index": base.RECORDS,
    "parent_waits": R02 / "复核.json",
    "stage_rules": RULES,
    "stage_generator": HERE / "生成画面稿.py",
    "background_r02": VISUAL / "original-visual-r02/HANDOFF.md",
    "camera_r02": VISUAL / "original-visual-r02/manifest.json",
    "camera_waypoints": VISUAL / "original-visual-r02/camera-path-all-r02.json",
    "camera_pixels": VISUAL / "original-visual-r02/camera-path-pixels-all-r02.json",
    "camera_r03": VISUAL / "original-visual-r03/HANDOFF.md",
    "camera_requests": VISUAL / "original-visual-r03/camera-requests-r03.json",
    "visual_wait_sites": base.INPUTS["visual_wait_sites"],
    "visual_wait": base.INPUTS["visual_wait"],
    "camera_r04": VISUAL / "original-visual-r04/HANDOFF.md",
    "background_r05": VISUAL / "original-visual-r05/HANDOFF.md",
    "stage_r01": VISUAL / "original-visual-r01/HANDOFF.md",
    "native_49": DATA / "ota-3213-stage/r02/native-ownership.json",
    "effect_sites": EFFECTS / "sites-r01.json",
    "effects_r02": EFFECTS / "r02/HANDOFF.md",
    "effects_r03": EFFECTS / "r03/HANDOFF.md",
    "haze_trials": EFFECTS / "r03/haze-shapes-r03b.json",
    "bg_cross": EFFECTS / "r03/cross-pixels-r03.json",
    "particles": EFFECTS / "r03/paper-light-r03.json",
    "character_sites": ACTORS / "source-sites-r01.json",
    "character_rules": ACTORS / "HANDOFF.md",
    "character_blur": ACTORS / "blur-pixels-r01.json",
    "character_moves": ACTORS / "sprite-moves-r01.json",
    "picture_r01": PICTURES / "HANDOFF.md",
    "picture_sites": PICTURES / "source-usepoints.json",
}
EXPECTED = {
    34: 1031, 35: 153, 37: 121, 38: 11, 39: 48, 40: 25, 41: 25, 42: 1,
    43: 5, 45: 19, 47: 69, 48: 92, 49: 14, 50: 22, 56: 72, 57: 26, 58: 10, 59: 19,
    60: 1, 61: 30, 71: 25, 73: 2555, 74: 178, 75: 9, 76: 69, 78: 47,
    79: 340, 80: 549, 82: 284, 90: 824, 104: 214, 111: 152,
}
WAVE_SOURCE_BOUNDS = {12006: 11851, 13220: 13061, 14948: 14793}


def raw_value(arg):
    if arg["kind"] == "integer":
        return arg["signed"]
    if arg["kind"] == "string":
        return arg["decoded"]
    assert arg["kind"] == "empty", arg
    return None


def index_refs():
    effect_doc = base.load(INPUTS["effect_sites"])
    effect_sites = {(e["name"], e["start"]): e for e in effect_doc["sites"]}
    shapes = {}
    for group in base.load(INPUTS["haze_trials"])["argument_shapes"]:
        trial = group["natural"]
        for scene, offset in group["lexical_positions"]:
            assert (scene, offset) not in shapes
            shapes[scene, offset] = trial
    assert len(shapes) == 19
    camera = {(x["scene"], x["offset"]): x for x in base.load(INPUTS["camera_waypoints"])["results"]}
    requests = {(x["source"], x["offset"]): x for x in base.load(INPUTS["camera_requests"])["original"]}
    characters = {x["id"]: x for x in base.load(INPUTS["character_sites"])}
    moves = {x["id"]: x for x in base.load(INPUTS["character_moves"])["trials"] if x["mode"] == "present"}
    assert len(camera) == 22 and len(requests) == 88 and len(moves) == 284
    picture_doc = base.load(INPUTS["picture_sites"])
    pictures = {x["id"]: x for n in ("104", "111") for x in picture_doc["operations"][n]["sites"]}
    return effect_sites, shapes, camera, requests, characters, moves, pictures


def attach_evidence(event, row, args, refs):
    effects, haze, camera, requests, actors, moves, pictures = refs
    op = row["op"]
    coordinate = (row["scene"], row["offset"])
    original = event["original"]
    record_id = original["site"]
    if op in {58, 59, 60, 61, 71}:
        receipt = effects[coordinate]
        assert receipt["file_sha256"] == row["source_sha256"] and receipt["op"] == op
        base.verify_reviewed_site(event, receipt, "record_sha256", "fields")
    if op == 58:
        row["task"] = {"family": "noise", "owner_page": args[3], "owner_field": "+154"}
    if op == 59:
        trial = haze[coordinate]
        assert trial["actual_arguments"] == [x if x is not None else 0 for x in args]
        row["task"] = {
            "family": {0: "bg_rast", 1: "bg_haze"}[args[0]], "owner_page": trial["bank"],
            "owner_field": "+" + trial["slot"].removeprefix("0x"),
            "controlled_shape_witness": trial["source"]["site"],
        }
    if op == 60:
        assert args == [500, 3, 0, None]
        row["task"] = {"family": "bg_cross", "owner_page": 0, "owner_field": "+150"}
    if op == 61:
        row["task"] = {"family": {0: "paper", 1: "light", 2: "snow"}[args[0]],
                       "owner_page": args[5] or 0, "owner_field": "+154"}
    if op in {45, 47}:
        rec = requests[coordinate]
        assert rec["raw"] == args and rec["raw_sha"] == row["record_sha256"]
        assert rec["source_sha"] == row["source_sha256"] and rec["next"] == row["lexical_next"]
        row["task"] = {"family": "bg_zoom" if op == 45 else "bg_panime",
                       "owner_page": rec["bank"], "owner_field": "+150"}
    if op == 50:
        proof = camera[coordinate]
        assert proof["raw_sha"] == row["record_sha256"] and proof["source_sha"] == row["source_sha256"]
        assert proof["next"] == row["lexical_next"] and proof["raw_waypoints"] == args[0]
        state = proof["state"]
        row["task"] = {
            "family": "bg_blur", "owner_page": proof["selected_bank"], "owner_field": "+150",
            "source_waypoints": state["waypoints"], "duration_ms": state["duration"],
            "opacity": state["opacity"], "easing": state["easing"],
        }
    if op in {74, 75, 76, 78, 79, 82}:
        rec = actors[record_id]
        assert rec["sha256"] == row["record_sha256"] and rec["opcode"] == op
        assert rec["arguments"] == args
        assert rec["tagging"] == [[a["tag"], a["selector"], a["kind"]] for a in event["parameters"]]
        assert rec["end"] == row["lexical_next"]
    if op == 82:
        trial = moves[record_id]
        assert trial["sha256"] == row["record_sha256"] and trial["scene_sha256"] == row["source_sha256"]
        assert trial["edges"] == [row["offset"], row["lexical_next"]] and trial["args"] == args
        row["controlled_trial"] = {"evidence": "character_moves", "id": record_id, "initial_state": "present"}
    if op in {104, 111}:
        rec = pictures[record_id]
        assert rec["record_sha256"] == row["record_sha256"] and rec["source_sha256"] == row["source_sha256"]
        assert rec["next"].split(":")[2] == str(row["lexical_next"])
        assert [a.get("signed_32") for a in rec["args"]] == args
    if op == 104:
        row["task"] = {"family": "cross", "owner_page_prepared": 1, "duration_ms": args[0] or 300}
    if op == 111:
        time = args[0] or 0
        step = (time if time >= 6 else 600) // 6
        row["task"] = {"family": "flash", "owner_page_prepared": 1, "phase_durations_ms": [step * 4, step * 2]}


def slot_wait(row, event, verified, events_by_offset, staged_by_offset):
    offset = row["offset"]
    rec = verified[row["scene"], offset]
    assert rec["op"] == row["op"] and rec["source_sha"] == row["source_sha256"]
    base.verify_reviewed_site(event, rec, "fragment_sha", "items")
    row["replacement_rule_for_r02"] = str(row["op"])
    selected_page = base.number(event, 0)
    row["consumes_current_task"] = {
        "owner_page": selected_page, "owner_field": "+150",
        "lookup": "current_descriptor_at_use",
        "kind": "dynamic",
    }
    witness = next(
        (item for item in reversed(staged_by_offset.values())
         if item["lexical_next"] == offset),
        None,
    )
    if row["scene"] == "11_5c" and offset in WAVE_SOURCE_BOUNDS:
        producer_offset = WAVE_SOURCE_BOUNDS[offset]
        witness = staged_by_offset[producer_offset]
        cursor = witness["lexical_next"]
        intermediate = [27, 24, None, 12, 16]
        for step in intermediate:
            current = events_by_offset[cursor]
            assert base.op(current) == step
            if step is None:
                assert current["operation"] == "ota.literal"
            cursor = current["next"]["lexical"]["offset"]
        assert witness["op"] == 59 and cursor == offset
    if witness:
        task = witness.get("task", {})
        if task.get("owner_page") == selected_page and task.get("owner_field") == "+150":
            row["same_slot_lexical_producer"] = {
                "offset": witness["offset"], "op": witness["op"], "family": task["family"],
                "condition": "producer_path_taken_and_registration_succeeded_and_task_remains_current",
            }


def render_readers(stage):
    rendered = []
    prior = None
    for row, rule, parent_reader in stage:
        if row["scene"] != prior:
            prior = row["scene"]
            rendered.extend([
                "", f"## {prior}", "", f"[全部原动作与实参](../{parent_reader})", "",
                "| 原址 | 原动作 | 实参与任务 | 正常续行 |", "| --- | --- | --- | --- |",
            ])
        details = [f"{arg['meaning']} {arg['value'] if arg['value'] is not None else '原空位'}"
                   for arg in row["arguments"] if arg["meaning"]]
        if task := row.get("task"):
            details.append(f"原任务 {task['family']}")
            if "owner_page" in task:
                details.append(f"逻辑页 {task['owner_page']}，任务字段 {task['owner_field']}")
            if "phase_durations_ms" in task:
                details.append("两段 " + " / ".join(map(str, task["phase_durations_ms"])) + " ms")
        if slot := row.get("consumes_current_task"):
            details.append(f"读取实际逻辑页 {slot['owner_page']} 上的现有任务")
        if witness := row.get("same_slot_lexical_producer"):
            details.append(f"原 @{witness['offset']} 可登记 {witness['family']}，需该任务此时仍在所选槽")
        if resources := row.get("resource_uses"):
            details.append("原 UseID " + "、".join(str(x["use_id"]) for x in resources))
        cells = [row["offset"], rule["label"], " · ".join(details), row["lexical_next"]]
        rendered.append("| " + " | ".join(map(base.pipe_escape, cells)) + " |")
    return rendered


def build():
    checks = {key: base.pin(value) for key, value in INPUTS.items()}
    rules = base.load(RULES)["rules"]
    assert set(map(int, rules)) == set(EXPECTED)
    for r in rules.values():
        assert all(k in INPUTS for k in r["evidence"])
    refs = index_refs()
    verified_waits = {(r["scene"], r["start"]): r for r in base.load(INPUTS["visual_wait_sites"])["sites"]}
    counted = Counter()
    stage = []
    sources = 0
    for item in base.lines(base.RECORDS):
        source = (base.OTA / item["machine"]).read_bytes()
        assert base.digest(source) == item["sha256"]
        scene = json.loads(source)
        info = scene["original_scene"]
        if info["script_kind"] != "TOB":
            continue
        sources += 1
        raw = (base.RAW / info["script"]).read_bytes()
        assert base.digest(raw) == info["source_sha256"]
        events_by_offset = {base.address(r): r for r in scene["events"]}
        staged_by_offset = {}
        for event in scene["events"]:
            op = base.op(event)
            if op not in EXPECTED:
                continue
            rule = rules[str(op)]
            counted[op] += 1
            record = event["original"]
            assert event["site"]["coordinate"] == "TOB_FILE"
            assert base.digest(raw[base.address(event):record["end"]]) == record["record_sha256"]
            parameters = event["parameters"]
            names = rule["arguments"] or [None] * len(parameters)
            assert len(names) == len(parameters)
            args = list(map(raw_value, parameters))
            row = {
                "source": "OTA", "scene": scene["scene"], "coordinate": "TOB_FILE",
                "source_sha256": info["source_sha256"], **base.code_site(event), "op": op,
                "lexical_next": event["next"]["lexical"]["offset"],
                "arguments": [{"index": i, "meaning": name, "value": value,
                               "tag": original["tag"], "selector": original["selector"]}
                              for i, (name, value, original) in enumerate(zip(names, args, parameters))],
            }
            attach_evidence(event, row, args, refs)
            if op in {56, 57}:
                slot_wait(row, event, verified_waits, events_by_offset, staged_by_offset)
            if event["resources"]:
                row["resource_uses"] = base.refs(event, op, {})
            stage.append((row, rule, item["reader"]))
            staged_by_offset[row["offset"]] = row
    assert counted == EXPECTED and sources == 172
    machine = base.json_lines(row for row, _, _ in stage)
    content = ["# OTA 原画面分场补记", "",
               "地址按原记录排列。实际进入方式、页交换、完成和输入条件需联读父稿和原等待补记。", "",
               "[等待和输入](../ota-waits-r02/README.md) · [原机读规则](规则.json)", "",
               "## 动作项与证据", ""]
    for op, rule in rules.items():
        paths = " ".join(rule.get("paths", {}).values())
        content.append(f"- **{rule['label']}（{op}）**。{rule['flow']} {paths}".rstrip())
    readers = ("\n".join(content + render_readers(stage)) + "\n").encode("utf-8")
    yield "画面机读.jsonl", machine
    yield "画面导演稿.md", readers
    yield "复核.json", base.json_bytes({
        "source": "OTA", "version": "ota-stage-r03", "source_tobs": sources,
        "annotated_records": counted.total(), "nonempty_scenes": len({row["scene"] for row, _, _ in stage}),
        "events_by_op": dict(sorted(counted.items())),
        "replaces_wait_rules": [56, 57],
        "machine_sha256": base.digest(machine), "reader_sha256": base.digest(readers),
        "inputs": checks,
    })


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    for name, value in build():
        path = HERE / name
        if args.write:
            path.write_bytes(value)
        elif not path.is_file() or path.read_bytes() != value:
            raise SystemExit(f"差异 {path}")
    print("OTA r03 staging: original hashes and both outputs verified")


if __name__ == "__main__":
    main()
