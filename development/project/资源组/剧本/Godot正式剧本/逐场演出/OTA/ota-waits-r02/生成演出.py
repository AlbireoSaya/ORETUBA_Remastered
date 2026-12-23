"""Compose offline OTA performance annotations over the frozen per-call index."""

from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from struct import unpack_from


HERE = Path(__file__).resolve().parent
OTA = HERE.parent
FORMAL = OTA.parents[1]
PROJECT = FORMAL.parents[4]
SEM = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114")
RAW = PROJECT / "临时/ISSUE-20261011-02/four-source-preservation-20261025-01/OTA-roundtrip"
RECORDS = OTA / "逐场索引.jsonl"
TEXT = FORMAL.parent / "scene_ota.jsonl"
RULES = HERE / "规则.json"
ORIGINAL_INSTALL = Path("D:/Gal/[Navel]我们没有翅膀 ~ AfterStory ~(GPT-4o translate)")
INPUTS = {
    "manual": SEM / "ota-3226-coverage/original-manual-r06a/manifest.json",
    "manual_review": SEM / "ota-reviews-3210/3226-original-manual-r06/review-addendum-r06a.md",
    "visual_wait": SEM / "ota-3235-background-effects/r04/HANDOFF.md",
    "visual_wait_sites": SEM / "ota-3235-background-effects/r04/wait-sites-r04.json",
    "character_tasks": SEM / "ota-3234-character-layers/r01/task-pair-final-r01.json",
    "input_modes": SEM / "ota-3227-frame-input/r02/manifest-original.json",
    "input_timing": SEM / "ota-3247-input-timing/r01/evidence.json",
    "voice_auto": SEM / "ota-3239-auto-voice/evidence.json",
    "voice_census": SEM / "ota-3217-audio/manifest-original-voice-census-r01.json",
    "audio_handoff": SEM / "ota-3217-audio/ORIGINAL-HANDOFF-r02.md",
    "audio_sites": SEM / "ota-3217-audio/source-facts-r01.json",
    "audio_wait_sites": SEM / "ota-3217-audio/wait-census-r01.json",
    "audio_mix": SEM / "ota-3217-audio/ORIGINAL-MIX-r03.md",
    "bgm_original": SEM / "ota-3217-audio/original-bgm-switch-r01.json",
    "se_original": SEM / "ota-3217-audio/original-se-slots-r01.json",
    "transition_styles": SEM / "ota-3240-transition-styles/r01/source-map.json",
    "choice_sites": FORMAL / "原作演出/OT和OTA/原位菜单-r02.jsonl",
    "choice_prompt": FORMAL / "正文对位/OTA选择补齐.jsonl",
    "existing_text": TEXT,
    "original_index": RECORDS,
    "original_index_receipt": OTA / "复核.json",
    "overlay_rules": RULES,
    "overlay_generator": HERE / "生成演出.py",
}
EXPECTED_WAITS = {
    16: 18007, 17: 20, 20: 129, 56: 72, 57: 26, 63: 39, 64: 1, 85: 1050,
    86: 34, 91: 2747, 92: 1, 109: 6, 110: 41, 111: 152, 116: 76, 124: 4,
}
VISUAL_TRACKS = {56, 57, 63, 64, 85, 86, 91, 109, 110}
DIRECT_AUDIO = {113, 114, 115, 116, 118, 119, 120, 121, 124, 125}


def load(path):
    return json.loads(path.read_bytes())


def lines(path):
    with path.open(encoding="utf-8-sig") as stream:
        yield from map(json.loads, stream)


def digest(raw):
    return sha256(raw).hexdigest()


def pin(path):
    name = path.relative_to(PROJECT) if path.is_relative_to(PROJECT) else path
    return {"path": name.as_posix(), "sha256": digest(path.read_bytes())}


def pe_sections(path):
    data = path.read_bytes()
    header = unpack_from("<I", data, 0x3c)[0]
    assert data[:2] == b"MZ" and data[header:header + 4] == b"PE\0\0"
    machine, count = unpack_from("<HH", data, header + 4)
    optional_size = unpack_from("<H", data, header + 20)[0]
    optional = header + 24
    assert machine == 0x14c and unpack_from("<H", data, optional)[0] == 0x10b
    entry = unpack_from("<I", data, optional + 16)[0]
    base = unpack_from("<I", data, optional + 28)[0]
    table = optional + optional_size
    result = {}
    for i in range(count):
        name, virtual_size, rva, raw_size, offset = unpack_from("<8sIIII", data, table + i * 40)
        name = name.rstrip(b"\0 ").decode("ascii")
        raw = data[offset:offset + raw_size]
        assert name not in result and len(raw) == raw_size
        result[name] = {
            "rva": rva, "virtual_size": virtual_size,
            "raw_size": raw_size, "raw_sha256": digest(raw),
        }
    return {"path": path.as_posix(), "sha256": digest(data), "base": base, "entry_rva": entry}, result


def original_install_evidence(evidence_sha):
    reference, original = pe_sections(ORIGINAL_INSTALL / "OT_AFTER_.EXE")
    prior, researched = pe_sections(ORIGINAL_INSTALL / "OT_AFTER_CN.EXE")
    assert prior["sha256"] == evidence_sha
    assert reference["base"] == prior["base"] == 0x400000
    assert len(original) == 6 and set(researched) - set(original) == {".detour"}
    assert all(original[name] == researched[name] for name in original)
    return {
        "requested_original_exe": reference, "prior_controlled_evidence_exe": prior,
        "identical_existing_sections": original,
        "added_sections_in_prior_exe": {".detour": researched[".detour"]},
        "boundary": "原有节的映射及磁盘字节相同。汉化额外节的运行影响须用指定原程序实录核对。",
    }


def address(event):
    return event["site"]["offset"]


def op(event):
    name = event["operation"]
    return int(name.removeprefix("ota.op.")) if name.startswith("ota.op.") else None


def number(event, n, default=0):
    value = event["parameters"][n]
    if value["kind"] == "empty":
        return default
    assert value["kind"] == "integer", (event["scene"], address(event), n, value)
    return value["signed"]


def code_site(event):
    return {"offset": address(event), "record_sha256": event["original"]["record_sha256"]}


def literal_site(event):
    return {"offset": address(event), "raw_sha256": event["original"]["raw_sha256"]}


def verify_reviewed_site(event, reviewed, sha_key, item_key):
    raw = event["original"]
    assert reviewed[sha_key] == raw["record_sha256"]
    assert reviewed["end"] == raw["end"]
    params = event["parameters"]
    assert len(params) == len(reviewed[item_key])
    for actual, expected in zip(params, reviewed[item_key]):
        assert all(actual[k] == expected[k] for k in ("tag", "selector", "kind"))
        if actual["kind"] == "integer":
            assert actual["raw_u32"] == (expected["value"] & 0xffffffff)
        elif actual["kind"] == "empty":
            assert expected["value"] in (None, 0)
        elif "text" in expected and actual.get("decoded"):
            assert actual["decoded"] == expected["text"]


def direct_edge(first, second):
    assert first["next"]["lexical"]["offset"] == address(second)


def page(event, literal, marker, text):
    assert literal["operation"] == "ota.literal" and op(marker) == 12
    direct_edge(literal, marker)
    direct_edge(marker, event)
    reference, = literal["body_refs"]
    assert reference["has_cn"] and reference["original_literal_prefix_matches"]
    seq = reference["seq"]
    message = number(marker, 0)
    assert message == reference["index"] == text["lines"][seq - 1]["index"]
    assert text["lines"][seq - 1]["seq"] == seq
    assert text["lines"][seq - 1]["cn"]
    return {
        "literal": literal_site(literal),
        "message_mark": code_site(marker),
        "message": message,
        "text": {"scene_id": text["scene_id"], "seq": seq, "field": "cn"},
    }


def choice(event, prompt, by_offset, raw):
    control = event["next"]["choice"]
    assert address(event) == control["wait_offset"]
    assert control["source_sha256"] == prompt["original"]["sha256"]
    assert control["prepare_offset"] == prompt["menu_site"]["offset"]
    menu = by_offset[control["prepare_offset"]]
    marker = by_offset[control["mark_offset"]]
    direct_edge(menu, marker)
    direct_edge(marker, event)
    source = prompt["prompt"]["source"]
    literal = by_offset[source["offset"]]
    assert literal["operation"] == "ota.literal"
    assert literal["original"]["raw_sha256"] == source["sha256"]
    assert digest(raw[source["offset"]:source["offset"] + source["length"]]) == source["sha256"]
    prep = by_offset[prompt["prepare_site"]["offset"]]
    direct_edge(literal, prep)
    pre_mark = by_offset[prep["next"]["lexical"]["offset"]]
    direct_edge(pre_mark, menu)
    assert op(prep) == 14 and op(pre_mark) == 12
    assert number(pre_mark, 0) == prompt["prompt"]["message_index"]
    return {
        "id": control["id"], "prompt": literal_site(literal),
        "prompt_prep": code_site(prep), "prompt_mark": code_site(pre_mark),
        "menu": code_site(menu), "choice_mark": code_site(marker),
        "options": [
            {key: option[key] for key in ("row", "input_value", "write", "target")}
            for option in control["options"]
        ],
        "declined_keeps_g285": control["cancel"]["preserve_g285"],
    }


def selected_arguments(event, opcode):
    if opcode in {56, 57, 63, 64}:
        return {"logical_page": number(event, 0)}
    if opcode in {81, 85, 86, 102}:
        return {"character_row": number(event, 0)}
    if opcode in {109, 110}:
        return {"logical_object": number(event, 0)}
    if opcode == 20:
        return {"duration_ms": number(event, 0)}
    if opcode == 93:
        return {"duration_ms": number(event, 0) or 1000}
    if opcode == 111:
        return {"duration_operand_ms": number(event, 0), "packed_color": number(event, 1)}
    if opcode == 115:
        track, duration, mode = (number(event, i) for i in range(3))
        return {"track": track, "duration_ms": duration, "mode": mode,
                "operation": "select" if track else ("possible_fade_out" if duration else "stop_now")}
    if opcode in {118, 119, 120, 121, 124}:
        param = {118: 1, 119: 2, 120: 1, 121: 0, 124: 0}[opcode]
        slot = number(event, param)
        args = {"logical_slot": slot}
        if opcode == 118 and slot < 0:
            args["physical_slot_source"] = "story+4B0"
        else:
            assert slot >= 0 or opcode == 121
            args["physical_slot"] = slot + 7 if slot >= 0 else -slot
        if opcode in {119, 120}:
            args["duration_ms"] = number(event, 1 if opcode == 119 else 0) or 1000
        if opcode == 118:
            args["loop"] = number(event, 3) != 0
        return args
    if opcode in {24, 125}:
        name = event["parameters"][1 if opcode == 24 else 0]
        return {"physical_slot": 6, "has_named_voice_operand": name["kind"] != "empty"}
    return {}


def refs(event, opcode, args):
    use_refs = [
        {key: use[key] for key in ("use_id", "site", "asset_key", "status")}
        for use in event["resources"]
    ]
    if opcode != 115:
        return use_refs
    if args["track"] != 0:
        assert len(use_refs) in {1, 2} and all(use["asset_key"] for use in use_refs)
        if len(use_refs) == 2:
            bgm = f"bgm{args['track']:02d}"
            by_name = {item["asset_key"].rsplit(":", 1)[1]: item for item in use_refs}
            assert set(by_name) == {bgm + "a.ogg", bgm + "b.ogg"}
            return [by_name[bgm + "b.ogg"], by_name[bgm + "a.ogg"]]
        return use_refs
    if use_refs:
        assert (event["scene"], address(event), args["duration_ms"]) == ("21_3a", 8625, 0)
        assert use_refs == [
            {"use_id": 74158, "site": "tob:8625", "asset_key": None, "status": "dynamic"}
        ]
    return []


def annotate(scene, raw, text, prompt, rules, visual, audio, music_chains):
    events = scene["events"]
    by_offset = {address(event): event for event in events}
    assert len(by_offset) == len(events)
    source_sha = scene["original_scene"]["source_sha256"]
    assert digest(raw) == source_sha
    for pos, event in enumerate(events):
        opcode = op(event)
        if str(opcode) not in rules:
            continue
        original = event["original"]
        offset = address(event)
        assert event["site"]["coordinate"] == "TOB_FILE"
        assert original["source_sha256"] == source_sha
        assert digest(raw[offset:original["end"]]) == original["record_sha256"]
        key = (scene["scene"], offset)
        if opcode in VISUAL_TRACKS:
            expected = visual[key]
            assert expected["source_sha"] == source_sha and expected["op"] == opcode
            verify_reviewed_site(event, expected, "fragment_sha", "items")
        if opcode in DIRECT_AUDIO:
            expected_opcode, original_audio = audio[key]
            assert expected_opcode == opcode
            verify_reviewed_site(event, original_audio, "sha256", "operands")
        successor = event["next"]["lexical"]
        assert successor["offset"] in by_offset
        row = {**code_site(event), "op": opcode, "lexical_next": successor["offset"]}
        selected = selected_arguments(event, opcode)
        if selected:
            row["selected"] = selected
        resources = refs(event, opcode, selected)
        if resources:
            row["resource_uses"] = resources
        if opcode == 16:
            literal = events[pos - 2]
            row["page"] = page(event, literal, events[pos - 1], text)
            assert digest(raw[address(literal):literal["original"]["end"]]) == literal["original"]["raw_sha256"]
        elif opcode == 17:
            row["choice"] = choice(event, prompt, by_offset, raw)
        elif opcode == 116:
            previous, visual_op1, visual_op2 = events[pos - 3:pos]
            chain = music_chains[key]
            assert address(previous) == chain["bgm_stop"]["start"] and op(previous) == 115
            assert [(address(v), op(v)) for v in (visual_op1, visual_op2)] == [
                (v["offset"], v["op"]) for v in chain["visual"]
            ]
            direct_edge(previous, visual_op1)
            direct_edge(visual_op1, visual_op2)
            direct_edge(visual_op2, event)
            row["lexical_music_and_visual_chain"] = [code_site(v) for v in (previous, visual_op1, visual_op2)]
        elif opcode == 115 and event["resources"] and not resources:
            assert audio[key][1]["operands"][0]["value"] == 0
            row["index_correction"] = {
                "use_id": 74158, "site": "tob:8625", "old_status": "dynamic",
                "request": "none", "old_use_remains_traceable": True,
            }
        yield row


def pipe_escape(value):
    return str(value).replace("|", "&#124;")


def director(scene, rows, rules, baseline):
    title = [
        f"# OTA · {scene} 演出等待与任务",
        "",
        f"[原段落、全部原指令与原参](../../{baseline['reader']}) · "
        f"[本场机读补记](../机读/{scene}.jsonl) · [按中文稿源行号查阅](../../../../../{TEXT.name})",
        "",
        "地址按原文件排列。后继表示原父正常续行的位置。跳转、选项、读档和停止泵沿各自控制。",
        "",
        "| 原址 | 动作 | 对象、原台词锚或原请求 | 正常续行 |",
        "| --- | --- | --- | --- |",
    ]
    seen = {}
    argument_names = {
        "logical_page": "逻辑页", "character_row": "人物行", "logical_object": "逻辑对象",
        "duration_ms": "时长 ms", "duration_operand_ms": "原时长实参 ms", "packed_color": "原色整数",
        "track": "曲号", "mode": "原模式", "operation": "音乐请求",
        "logical_slot": "逻辑槽", "physical_slot": "设备槽", "physical_slot_source": "设备槽轮转游标",
        "loop": "脚本循环", "has_named_voice_operand": "原具名语音实参",
    }
    argument_values = {
        True: "有", False: "无", "select": "选曲", "possible_fade_out": "可能开始异步淡出",
        "stop_now": "立即停曲",
    }
    for row in rows:
        rule = rules[str(row["op"])]
        seen.setdefault(row["op"], rule)
        details = []
        for key, value in row.get("selected", {}).items():
            rendered = argument_values[value] if type(value) in {str, bool} and value in argument_values else value
            details.append(f"{argument_names[key]} {rendered}")
        if page_ref := row.get("page"):
            details.append(f"稿源第 {page_ref['text']['seq']} 槽，正文 @{page_ref['literal']['offset']}，"
                           f"消息号 {page_ref['message']}")
        if pick := row.get("choice"):
            targets = "，".join(f"第 {v['row'] + 1} 项到 {v['target']['scene']}@{v['target']['original_offset']}"
                               for v in pick["options"])
            details.append(f"前置 @{pick['prompt']['offset']}，原选单 @{pick['menu']['offset']}。{targets}")
        if uses := row.get("resource_uses"):
            details.append("原 UseID " + "、".join(str(use["use_id"]) for use in uses))
        if chain := row.get("lexical_music_and_visual_chain"):
            details.append("原序 " + " → ".join(f"@{v['offset']}" for v in chain))
        if row.get("index_correction"):
            details.append("旧动态用点 74158 对应原曲号空位求值0，本位无素材")
        cells = [row["offset"], rule["label"], " · ".join(details), row["lexical_next"]]
        title.append("| " + " | ".join(map(pipe_escape, cells)) + " |")
    if seen:
        title.extend(["", "## 本场动作规则", ""])
        for opcode, rule in seen.items():
            action = "。".join("，".join(steps).rstrip("。") for steps in rule["paths"].values())
            title.append(f"- **{rule['label']}（{opcode}）**。{action}。")
    return ("\n".join(title) + "\n").encode("utf-8")


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def json_lines(rows):
    return "".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n" for row in rows).encode("utf-8")


def overlays():
    inputs = {key: pin(path) for key, path in INPUTS.items()}
    rules = load(RULES)["rules"]
    for rule in rules.values():
        assert all(evidence in inputs for evidence in rule["evidence"])
    text = {row["script"]: row for row in lines(TEXT)}
    prompts = {row["scene"]: row for row in lines(INPUTS["choice_prompt"])}
    visual_doc = load(INPUTS["visual_wait_sites"])
    visual = {(row["scene"], row["start"]): row for row in visual_doc["sites"]}
    audio_doc = load(INPUTS["audio_sites"])
    audio = {(row["scene"], row["start"]): (int(opcode), row)
             for opcode, batch in audio_doc["records"].items() for row in batch}
    music_chains = {(row["scene"], row["wait"]["start"]): row
                    for row in load(INPUTS["audio_wait_sites"])["bgm_waits"]}
    assert audio_doc["exe_sha256"] == visual_doc["exe"] == load(INPUTS["audio_wait_sites"])["exe_sha256"]
    assert set(map(int, visual_doc["counts"])) == VISUAL_TRACKS
    assert all(visual_doc["counts"][str(n)] == EXPECTED_WAITS[n] for n in VISUAL_TRACKS)
    artifact_counts = Counter()
    rows_by_scene = []
    corrections = []
    tob_count = 0
    for item in lines(RECORDS):
        data = (OTA / item["machine"]).read_bytes()
        assert digest(data) == item["sha256"]
        scene = json.loads(data)
        if scene["original_scene"]["script_kind"] != "TOB":
            continue
        name = scene["scene"]
        assert scene["source"] == "OTA" and item["scene"] == name
        assert Path(name).name == name
        raw = (RAW / scene["original_scene"]["script"]).read_bytes()
        tob_count += scene["original_scene"]["source_record_count"]
        rows = list(annotate(scene, raw, text.get(name), prompts.get(name), rules, visual, audio, music_chains))
        counts = Counter(r["op"] for r in rows)
        artifact_counts.update(counts)
        corrections.extend({"source": "OTA", "scene": name, "coordinate": "TOB_FILE",
                            "offset": r["offset"], "record_sha256": r["record_sha256"],
                            **r["index_correction"]} for r in rows if r.get("index_correction"))
        machine, reader = json_lines(rows), director(name, rows, rules, item)
        machine_path, reader_path = f"机读/{name}.jsonl", f"导演稿/{name}.md"
        rows_by_scene.append({
            "source": "OTA", "scene": name, "coordinate": "TOB_FILE",
            "source_sha256": scene["original_scene"]["source_sha256"],
            "parent_machine": item["machine"], "parent_sha256": item["sha256"],
            "parent_reader": item["reader"], "parent_reader_sha256": item["reader_sha256"],
            "machine": machine_path, "machine_sha256": digest(machine),
            "reader": reader_path, "reader_sha256": digest(reader),
            "event_count": len(rows), "counts": dict(sorted(counts.items())),
        })
        yield machine_path, machine
        yield reader_path, reader
    assert len(rows_by_scene) == 172 and tob_count == 72884
    assert all(artifact_counts[op] == n for op, n in EXPECTED_WAITS.items())
    assert all(artifact_counts[op] == audio_doc["counts"][str(op)]
               for op in DIRECT_AUDIO if str(op) in rules)
    assert len(corrections) == 1
    index = json_lines(rows_by_scene)
    correction_bytes = json_lines(corrections)
    exe_compare = json_bytes(original_install_evidence(visual_doc["exe"]))
    yield "索引.jsonl", index
    yield "素材用点勘误.jsonl", correction_bytes
    yield "原程序版本对照.json", exe_compare
    yield "复核.json", json_bytes({
        "version": "ota-waits-r02", "source": "OTA", "coordinate": "TOB_FILE",
        "source_tobs": len(rows_by_scene), "source_tob_records": tob_count,
        "annotated_records": artifact_counts.total(), "counts": dict(sorted(artifact_counts.items())),
        "index_sha256": digest(index), "resource_correction_sha256": digest(correction_bytes),
        "original_install_evidence_sha256": digest(exe_compare),
        "source_exe_sha256_for_original_evidence": visual_doc["exe"],
        "inputs": inputs,
    })


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="generate files inside this version")
    args = parser.parse_args()
    mismatches = []
    for path, data in overlays():
        target = HERE / path
        if args.write:
            target.parent.mkdir(exist_ok=True)
            target.write_bytes(data)
        elif not target.exists() or target.read_bytes() != data:
            mismatches.append(path)
    if mismatches:
        raise SystemExit("差异 " + ", ".join(mismatches[:10]) + f"（{len(mismatches)} 件）")
    print("OTA r02: all 172 TOB source hashes, overlay and reader bytes verified")


if __name__ == "__main__":
    main()
