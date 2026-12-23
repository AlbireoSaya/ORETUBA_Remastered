"""Build the OT source-performance records and their offline scene index."""

from argparse import ArgumentParser
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from hashlib import file_digest, sha256
from html import escape
import json
import os
from pathlib import Path
import runpy
import sqlite3
from urllib.parse import quote


HERE = Path(__file__).resolve().parent
FORMAL = HERE.parent.parent
WORK = FORMAL.parents[2]
ROOT = WORK.parent.parent
SCOPE = WORK / "资源组/游戏资源库/收录范围/场景.jsonl"
R07 = FORMAL / "执行稿/r07"
READBOOK = FORMAL / "演出读本"
INDEX = ROOT / "工具/五源素材索引/asset-index.sqlite3"
SOURCE = ROOT / "工程/我们没有翅膀/解包/SCRIPT"
CODEC = WORK / "编程组/原作语义/source_ir.py"
EVIDENCE = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114")
LOOKUP = EVIDENCE / "sol-3156-ot-source-rule-lookup/r02/rules-r04.json"
BGM_GATES = EVIDENCE / "network-20261121/ot-story-bgm-restore-guards-r01.json"
OT_ARCHIVE = EVIDENCE.parent / "five-source-used-assets-20261122/OT/ot_asset_catalog.py"
PRIORITY = HERE / "重点演出-r01.json"
MANIFEST_SHA = "7471d9d09bde0336a5f4d36472a1c8caad5728f05de3de4a237e951b1fd98f69"

# Names describe source operations for independently identified argument shapes.
# Their original parameter words and program-verification boundary stay on each site.
PERFORMANCE_OPERATIONS = {
    "FUNC_LIB+11324": ("dialogue.wait", ("text_wait_flag",)),
    "FUNC_LIB+115772": ("portrait.pose_and_present", ("present_mode", "rule", "placement", "duration_word", "short_name", "slot")),
    "FUNC_LIB+95508": ("portrait.place", ("group", "offstage", "placement", "slot")),
    "FUNC_LIB+82052": ("portrait.set_or_clear", ("group", "short_name", "slot")),
    "FUNC_LIB+101236": ("portrait.motion", ("group_word", "segment_default_ms", "motion_string", "slot")),
    "FUNC_LIB+104456": ("portrait.motion_wait", ("group_word", "wait_flag", "slot")),
    "FUNC_LIB+105064": ("portrait.clear_group", ("group",)),
    "FUNC_LIB+88580": ("portrait.effect", ("group", "effect_word", "slot")),
    "FUNC_LIB+33788": ("picture.prepare_from_current", ()),
    "FUNC_LIB+105816": ("picture.wait", ("wait_behavior_word", "yield_flag")),
    "FUNC_LIB+108908": ("picture.present", ("mode", "rule", "duration_word")),
    "FUNC_LIB+109848": ("picture.named_strips", ("appearance_word", "swap_flag", "rule", "duration_ms", "path")),
    "FUNC_LIB+109552": ("picture.numbered_strips", ("appearance_word", "swap_flag", "rule", "duration_ms", "variant", "number")),
    "FUNC_LIB+110124": ("picture.staged_strips", ("swap_flag", "rule", "duration_ms")),
    "FUNC_LIB+40692": ("background.prepare_named", ("group", "path")),
    "FUNC_LIB+42448": ("background.prepare_numbered", ("group", "variant", "number")),
    "FUNC_LIB+39816": ("background.prepare_color", ("group", "packed_color")),
    "FUNC_LIB+106396": ("picture.fade_to_black", ("duration_word",)),
    "FUNC_LIB+106844": ("picture.fade_to_white", ("duration_word",)),
    "FUNC_LIB+112776": ("picture.flash", ("duration_word", "packed_color")),
    "FUNC_LIB+112284": ("picture.quake", ("mode", "remaining_ratio", "fill_flag", "amplitude_y", "amplitude_x", "duration_word")),
    "FUNC_LIB+128512": ("bgm.request", ("loop_flag", "fade_ms", "track")),
    "FUNC_LIB+129748": ("bgm.transition_wait", ("wait_flag",)),
    "FUNC_LIB+130904": ("se.one_shot_request", ("read_mode", "slot_index", "path")),
    "FUNC_LIB+132560": ("se.one_shot_stop", ("slot_index",)),
    "FUNC_LIB+132872": ("se.loop_request", ("read_mode", "path")),
    "FUNC_LIB+133232": ("se.loop_fade_in_request", ("read_mode", "duration_word", "path")),
    "FUNC_LIB+133540": ("se.loop_fade_out", ("duration_word",)),
    "FUNC_LIB+133708": ("se.loop_stop", ()),
}


def digest(path):
    with path.open("rb") as file:
        return file_digest(file, "sha256").hexdigest()


def content(path):
    return json.loads(path.read_bytes())


def lines(path):
    with path.open(encoding="utf-8-sig") as file:
        for line in file:
            if line.strip():
                yield json.loads(line)


def json_text(value):
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False) + "\n"


def href(page, target):
    return quote(Path(os.path.relpath(target, page.parent)).as_posix(), safe="/")


def link(label, url):
    return f'<a href="{escape(url, quote=True)}">{escape(str(label))}</a>'


def read_assets():
    files = defaultdict(list)
    with sqlite3.connect(INDEX.as_uri() + "?mode=ro", uri=True) as db:
        for scene, use_id, payload in db.execute(
            "SELECT scene,use_id,record_json FROM asset_use WHERE source='OT' ORDER BY scene,use_id"
        ):
            row = json.loads(payload)
            files[scene].append({"use_id": use_id, **{k: row[k] for k in (
                "site", "kind", "name", "key", "role", "status", "call", "condition", "detail"
            ) if k in row}})
    return files


def source_se_members():
    open_catalog = runpy.run_path(str(OT_ARCHIVE))["Catalog"]
    with open_catalog() as catalog:
        members = {key: catalog.locator(key) for key in catalog.members if key.startswith("OT:SE.LPK/")}
        key = "OT:SE.LPK/se623.ogg"
        priority_clip = catalog.read(key)
        return members, {"asset_key": key, "sha256": sha256(priority_clip).hexdigest(), "bytes": len(priority_clip)}


def line_sound_bindings(writes, anchors, se_members):
    positions = [pc for pc, _ in anchors]
    result = []
    for pc, variable, value in writes:
        if variable != 850 or value == 0:
            continue
        literal = value.get("literal") if isinstance(value, dict) else None
        member = literal[3:].lower() if literal and literal.upper().startswith("SE\\") else None
        key = "OT:SE.LPK/" + member if member else None
        neighbor = bisect_right(positions, pc)
        row = {"pc": pc, "value": value, "asset_key": key, "formal_use_id": None, "audio_slot": 7,
               "state": "confirmed_archive_member" if key in se_members else "source_expression_only"}
        if neighbor < len(anchors):
            row["next_line_by_address"] = anchors[neighbor][1]
        result.append(row)
    return result


def rel_of(operand):
    relocation = operand.get("relocations", [])
    return (relocation[0]["space"], relocation[0]["value"]) if relocation else (None, operand["raw"])


def expand_arg(operand, module):
    space, value = rel_of(operand)
    if space is None:
        return value
    result = {"space": space, "value": value}
    if space == "module_buffer" and module["ss"] <= value < module["se"]:
        start = module["header"] + value
        end = module["data"].find(b"\x00", start, start + 512)
        if end > start and all(32 <= byte <= 126 for byte in module["data"][start:end]):
            result["literal"] = module["data"][start:end].decode("ascii")
    return result


def call_stack(decoded, position, module):
    next_op = decoded[position + 1] if position + 1 < len(decoded) else None
    cleanup = next_op["raw_operands"][0] if next_op and next_op["op"] == 12 else None
    end = min(position, cleanup // 4) if cleanup is not None and cleanup % 4 == 0 else 12
    stack = []
    for earlier in reversed(decoded[max(0, position - end):position]):
        if earlier["op"] != 8:
            break
        stack.append(expand_arg(earlier["operands"][0], module))
    result = {"stack_top_first": stack}
    if cleanup is not None:
        result["cleanup_bytes"] = cleanup
        result["after_cleanup_pc"] = next_op["end_codeoffset"]
    return result


def source_rules(lookup, native_map):
    rules = {}
    for namespace in ("helpers", "native_notes"):
        prefix = "FUNC_LIB+" if namespace == "helpers" else "H"
        for number, row in lookup[namespace].items():
            rules[prefix + number] = {k: row[k] for k in ("rule", "limits", "sources", "kind", "witness") if k in row}
    for row in native_map["rows"]:
        key = f'H{row["index"]}'
        if key in rules or row["status"] != "original_rule" or not row.get("original_rules"):
            continue
        clauses = row["original_rules"]
        rules[key] = {"rule": clauses[0]["rule"], "limits": clauses[0]["verified_domain"], "kind": "native_map_bounded",
                      "clauses": clauses}
    return rules


def describe_performance(event):
    name = event["function"]
    if name not in PERFORMANCE_OPERATIONS or event["grade"] != "bounded_rule_reference":
        return None
    action, fields = PERFORMANCE_OPERATIONS[name]
    stack = event["stack_top_first"]
    if len(stack) != len(fields):
        return None
    params = {key: value.get("literal", value) if isinstance(value, dict) else value
              for key, value in zip(fields, stack)}
    if name == "FUNC_LIB+115772":
        params["pending_group"] = 1
        placement = params["placement"]
        if type(placement) is int:
            params["placement_mode"] = {0xFFFFFFFF: "keep", 0: "center", 1: "left", 2: "right"}.get(
                placement, "source_option")
        params["default_switch_ms"] = params["duration_word"] or 300
    if name in {"FUNC_LIB+109848", "FUNC_LIB+109552", "FUNC_LIB+110124"} and params["rule"] == 86:
        params["new_picture_enters"] = "center" if params["swap_flag"] else "top_and_bottom"
        params["swap_at"] = "start" if params["swap_flag"] else "end"
    if name == "FUNC_LIB+128512" and type(params["track"]) is int:
        params["request"] = "stop" if params["track"] == 0 else "play"
    if name in {"FUNC_LIB+132872", "FUNC_LIB+133232", "FUNC_LIB+133540", "FUNC_LIB+133708"}:
        params["audio_slot"] = 6
    return {"operation": action, "args": params}


def dialogue_anchors(steps):
    anchors = []
    for step in steps:
        if step["kind"] != "line":
            continue
        site = step.get("origin", {}).get("site", {})
        pc = site.get("source_address") if isinstance(site, dict) else None
        if type(pc) is int:
            anchors.append((pc, step["id"]))
    return sorted(anchors)


def source_calls(decoded, module, anchors, media, rules, guards):
    groups = defaultdict(list)
    for row in media:
        if type(row.get("site")) is int:
            groups[row["site"]].append(row["use_id"])
    positions = [pc for pc, _ in anchors]
    results, edges, writes = [], [], []
    for i, instruction in enumerate(decoded):
        pc = instruction["codeoffset"]
        opcode = instruction["op"]
        operands = instruction["operands"]
        if opcode in (1, 6, 30):
            edges.append([pc, opcode, operands[-1]["relocations"][0]["value"] if operands and operands[-1].get("relocations") else None])
        if opcode == 31 and rel_of(operands[-1])[0] == "user_variable_record":
            writes.append([pc, rel_of(operands[-1])[1], expand_arg(operands[0], module)])
        if opcode not in (4, 5):
            continue
        space, target = rel_of(operands[0])
        if space == "func_lib_buffer":
            function = f"FUNC_LIB+{target}"
        elif space == "native_vector":
            function = f"H{target}"
        elif space == "module_buffer":
            function = f"FUNC_LIB+{target}" if module["name"] == "func_lib.sob" else f"LOCAL+{target}"
        else:
            function = None
        event = {"pc": pc, "call_return_pc": instruction["end_codeoffset"], "function": function, "target_space": space}
        if function is None:
            event["raw_target"] = expand_arg(operands[0], module)
        event["grade"] = "bounded_rule_reference" if function in rules else "source_site_only"
        event.update(call_stack(decoded, i, module))
        performance = describe_performance(event)
        if performance is not None:
            event["performance"] = performance
        if groups[pc]:
            event["use_ids"] = groups[pc]
        if pc in guards:
            event["exact_guard"] = guards[pc]
        nearby = bisect_left(positions, pc)
        right = bisect_right(positions, pc)
        if nearby:
            event["previous_line_by_address"] = anchors[nearby - 1][1]
        if right < len(anchors):
            event["next_line_by_address"] = anchors[right][1]
        matched = bisect_left(positions, pc - 4)
        if function == "H462" and matched < len(anchors) and positions[matched] == pc - 4:
            j = bisect_right(positions, pc - 4)
            event["dialogue_operand_matches"] = [step for _, step in anchors[matched:j]]
        results.append(event)
    return results, edges, writes


def focused_check(priority, scene, decoded, calls, uses, anchors, module, decoder):
    if priority["scene"]["sha256"] != scene["sha256"] or priority["scene"]["source_sha256"] != module["hash"]:
        raise ValueError("Priority scene is pinned to different source bytes")
    instructions = {i["codeoffset"]: i for i in decoded}
    by_pc = {row["pc"]: row for row in calls}
    by_use = {row["use_id"]: row for row in uses}
    by_line = {step: pc for pc, step in anchors}
    lib = SOURCE / "func_lib.sob"
    helpers = decoder["decode"](decoder["parse_container"](lib.read_bytes(), lib.name))
    helper_offsets = [row["codeoffset"] for row in helpers]
    count = 0
    for sequence in priority["sequences"]:
        if not all(step in by_line for step in sequence["anchors"].values()):
            raise ValueError(f"Unknown priority anchor {sequence['id']}")
        for event in sequence["events"]:
            pc, function, execution = event["pc"], event["function"], event["execution"]
            if function.startswith("OP"):
                assert instructions[pc]["op"] == int(function[2:])
                if function == "OP30":
                    comparison = instructions[execution["compare_pc"]]
                    assert comparison["op"] == execution["compare_opcode"]
                    assert comparison["raw_operands"][0] == execution["compare_literal_u32"]
                    assert rel_of(instructions[pc]["operands"][-1]) == ("module_buffer", execution["on_zero_pc"])
                if function == "OP31":
                    value = expand_arg(instructions[pc]["operands"][0], module)
                    assert value == {"space": "module_buffer", "value": execution["module_buffer_offset"],
                                     "literal": execution["value"]}
                    assert rel_of(instructions[pc]["operands"][-1]) == ("user_variable_record", execution["variable"])
            else:
                call = by_pc[pc]
                assert function == call["function"], (pc, function)
                required = event["stack_top_first"]
                if required is not None:
                    actual = [arg.get("literal", arg.get("value")) if isinstance(arg, dict) else arg
                              for arg in call["stack_top_first"]]
                    assert required == actual, (pc, required, actual)
            if "operand_pc" in execution:
                assert by_line[execution["line"]] == execution["operand_pc"]
            if "branch_pc" in execution:
                branch = instructions[execution["branch_pc"]]
                assert branch["op"] == 30
                assert branch["operands"][-1]["relocations"][0]["value"] == execution["continue_pc"]
                assert instructions[execution["return_pc"]]["op"] == 1
            if "skip_when_global_nonzero" in execution:
                entry = int(function.split("+")[1])
                start = bisect_left(helper_offsets, entry)
                assert any(row["op"] == 32 and rel_of(row["operands"][0]) == (
                    "user_variable_record", execution["skip_when_global_nonzero"]
                ) for row in helpers[start:start + 7]), (pc, function, "restore gate")
            if execution.get("clear_pending_actor_group"):
                expected_clear = {109552: 109736, 109848: 110012}[int(function.split("+")[1])]
                clear_pos = bisect_left(helper_offsets, expected_clear)
                assert rel_of(helpers[clear_pos]["operands"][0]) == ("module_buffer", 105064)
                assert helpers[clear_pos - 1]["raw_operands"] == [1]
            for field in ("media", "voice"):
                if field in execution:
                    ref = execution[field]
                    asset = by_use[ref["use_id"]]
                    assert (asset["site"], asset["key"]) == (pc, ref["asset_key"])
            count += 1
    return count


def scene_page(target, machine, metadata, rules, priority):
    title = metadata["title"] or machine["scene"]
    name = machine["scene"]
    counts = machine["coverage"]
    lead = link("回 OT 场景索引", "../索引.html") + " · "
    lead += link("既有正文和逐步读本", href(target, READBOOK / metadata["page"])) + " · "
    lead += link("本场机器记录", target.with_suffix(".json").name)
    text = f'<p>{escape(name)}　{escape(machine["source_role"])}　{lead}</p>'
    if priority:
        text += '<p>' + link("标题、售货机及和马立绘的逐步演出", "../重点演出-r01.html") + '</p>'
    if machine["source_role"] == "variable_declarations":
        text += '<p>原文件为变量声明表。变量由需要它的剧情和控制脚本读取。</p>'
    text += (f'<p>原指令记录 {counts["calls"]} 次调用，原索引有 {counts["asset_uses"]} 条资源用点。'
             f'其中 {counts["bounded_rule_calls"]} 次调用可查对应规则，{counts["source_site_only_calls"]} 次保留原位及参数待判。'
             f'当前执行稿对位 {counts["dialogue_anchors"]} 个原文位置。</p>')
    text += '<h2>原演出顺序摘录</h2><p>相邻正文只是按原地址定位。重复、多路径、子调用及条件见完整机器记录。</p><ol>'
    interesting = [c for c in machine["calls"] if c["function"] in rules and c["function"] not in {
        "FUNC_LIB+11324", "H462", "FUNC_LIB+105816", "FUNC_LIB+115772"
    }]
    by_use = {u["use_id"]: u for u in machine["asset_uses"]}
    for row in interesting[:24]:
        function = row["function"]
        assets = ", ".join(str(by_use[u].get("name") or by_use[u].get("key")) for u in row.get("use_ids", []))
        detail = f' {assets}。' if assets else ''
        next_line = row.get("next_line_by_address")
        neighbor = f' · 近 {next_line}' if next_line else ''
        text += (f'<li><code>{row["pc"]} · {escape(function + neighbor)}</code> '
                 f'{escape(rules[function]["rule"] + detail)}</li>')
    text += '</ol><h2>执行稿控制</h2><ul>'
    for step in machine["execution_controls"]:
        text += f'<li>{escape(step["kind"])} · {escape(step["id"])}</li>'
    text += '</ul><p>本页记录原作位置及已有规则，Godot 接线和实播数据由程序工单单独验收。</p>'
    return html_page(title, text)


def html_page(title, body):
    return ('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" '
            'content="width=device-width,initial-scale=1"><title>' + escape(title) + '</title>'
            '<style>body{max-width:62rem;margin:2rem auto;padding:0 1.2rem;font:1rem/1.65 system-ui,sans-serif}'
            'a{color:#164f87}table{width:100%;border-collapse:collapse}td,th{padding:.4rem;text-align:left;'
            'border-bottom:1px solid #d7dfe6}li{margin:.2rem 0}code{overflow-wrap:anywhere}</style>'
            f'<main><h1>{escape(title)}</h1>{body}</main></html>\n')


def catalog_page(rows, totals):
    body = ('<p>' + link("重点场景逐步演出", "重点演出-r01.html") + ' · '
            + link("覆盖说明", "README.md") + ' · ' + link("机器场景索引", "逐场索引-r01.jsonl") + '</p>'
            f'<p>已按正式范围登记 {len(rows)} 场。可查 {totals["calls"]} 处原调用、'
            f'{totals["asset_uses"]} 条素材用点。动画和声音的 Godot 实播范围另行核验。</p>'
            '<label>筛选场次 <input type="search" id="filter"></label>'
            '<table><thead><tr><th>场景</th><th>原场</th><th>原录</th><th>待审规则</th></tr></thead><tbody>')
    for row in rows:
        state = row["coverage"]
        body += (f'<tr><td>{link(row["title"] or row["scene"], quote(row["page"], safe="/"))}</td>'
                 f'<td>{escape(row["scene"])}</td><td>{state["calls"]}</td>'
                 f'<td>{state["source_site_only_calls"]}</td></tr>')
    return html_page("OT 逐场原演出索引", body + '</tbody></table><script>const f=document.querySelector("#filter");'
                     'f.addEventListener("input",()=>{for(const row of document.querySelectorAll("tbody tr"))'
                     'row.hidden=!row.textContent.toLowerCase().includes(f.value.trim().toLowerCase());});</script>')


def priority_page(priority):
    body = '<p>' + link("回 OT 逐场索引", "索引.html") + ' · ' + link("机器合同", PRIORITY.name) + '</p>'
    read = href(HERE / "重点演出-r01.html", READBOOK / "各场/OT_s01_02a_sob-5f4f0015d6.html")
    headings = {"classroom-to-cafeteria-title": "从教室到食堂的标题画片",
                "cafeteria-vending-machine": "食堂的自动售货机", "cafeteria-vending-machine-return": "折返回售货机",
                "kazuma-portrait-scale": "和马两句的立绘布置"}
    for part in priority["sequences"]:
        body += f'<section id="{part["id"]}"><h2>{headings[part["id"]]}</h2><p>'
        body += ' · '.join(link(step, read + '#' + quote(step, safe="")) for step in part["anchors"].values())
        body += '</p><ol>'
        for event in part["events"]:
            body += f'<li><code>{event["pc"]} {escape(event["function"])}</code> {escape(event["effect"])}</li>'
        body += '</ol></section>'
    return html_page("序章～美空学院的人们～ · 三处演出", body)


def build(write):
    codec = runpy.run_path(str(CODEC))
    manifest_file = R07 / "manifest.json"
    if digest(manifest_file) != MANIFEST_SHA:
        raise ValueError("Expected frozen r07 manifest")
    manifest = content(manifest_file)
    scope = {x["scene"]: x for x in lines(SCOPE) if x["source"] == "OT" and x["status"] == "selected"}
    entries = {r["scene"]: r for r in manifest["scenes"] if r["source"] == "OT"}
    if scope.keys() != entries.keys():
        raise ValueError(f"OT scope/manifest mismatch: {scope.keys() ^ entries.keys()}")
    readbook = {r["scene"]: r for r in lines(READBOOK / "场景对照.jsonl") if r["source"] == "OT"}
    lookup = content(LOOKUP)
    native_input = lookup["inputs"]["native_map_r06"]
    native_path = Path(native_input["path"])
    if digest(native_path) != native_input["sha256"]:
        raise ValueError("Native rule source differs from the published lookup")
    native_map = content(native_path)
    rules = source_rules(lookup, native_map)
    guards = defaultdict(dict)
    for row in content(BGM_GATES)["requests"]:
        guards[row["scene"]][row["request"]] = {k: v for k, v in row.items() if k not in {"scene", "request"}}
    all_assets = read_assets()
    priority = content(PRIORITY)
    se_members, actual_clip = source_se_members()
    expected_clip = priority["line_sound_asset"]
    assert actual_clip["asset_key"] == expected_clip["asset_key"]
    assert actual_clip["sha256"] == expected_clip["raw_sha256"] and actual_clip["bytes"] == expected_clip["logical_bytes"]
    input_files = {}
    for path in (SCOPE, manifest_file, READBOOK / "场景对照.jsonl", CODEC, LOOKUP, BGM_GATES, INDEX, PRIORITY, native_path,
                 OT_ARCHIVE, Path(expected_clip["archive"])):
        input_files[path.name] = {"path": path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else str(path),
                                  "sha256": digest(path)}
    rows, generated, totals, gaps = [], {}, Counter(), Counter()
    indirect_asset_keys = set()
    priority_count = 0

    def store(relative, value):
        path = HERE / relative
        data = value.encode("utf-8")
        generated[relative] = sha256(data).hexdigest()
        if write:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        elif not path.is_file() or digest(path) != generated[relative]:
            raise ValueError(f"Generated output differs: {relative}")

    for name, admission in sorted(scope.items()):
        entry = entries[name]
        scene_path = R07 / entry["file"]
        if digest(scene_path) != entry["sha256"]:
            raise ValueError(f"Execution source changed: {name}")
        game = content(scene_path)
        raw = (SOURCE / name).read_bytes()
        source_sha = sha256(raw).hexdigest()
        role = admission["details"]["source_role"]
        anchors = dialogue_anchors(game["steps"])
        assets = all_assets[name]
        is_priority = priority["scene"]["scene"] == name
        if role == "variable_declarations":
            if raw[:4] != b"SOB1":
                raise ValueError(f"Expected variable declaration file: {name}")
            calls, edges, writes = [], [], []
        else:
            module = codec["parse_container"](raw, name)
            decoded = codec["decode"](module)
            calls, edges, writes = source_calls(decoded, module, anchors, assets, rules, guards[name])
            if is_priority:
                priority_count = focused_check(priority, entry, decoded, calls, assets, anchors, module, codec)
        known = sum(c["grade"] == "bounded_rule_reference" for c in calls)
        media_attached = {use_id for call in calls for use_id in call.get("use_ids", [])}
        line_sounds = line_sound_bindings(writes, anchors, se_members)
        archive_line_sounds = {row["asset_key"] for row in line_sounds if row["state"] == "confirmed_archive_member"}
        indirect_asset_keys.update(archive_line_sounds)
        coverage = {"calls": len(calls), "bounded_rule_calls": known, "source_site_only_calls": len(calls) - known,
                    "named_source_operations": sum("performance" in call for call in calls),
                    "dialogue_anchors": len(anchors), "exact_h462_joins": sum(bool(c.get("dialogue_operand_matches")) for c in calls),
                    "asset_uses": len(assets), "media_uses_at_call": len(media_attached),
                    "line_sound_requests": len(line_sounds),
                    "line_sound_requests_in_archive": sum(row["state"] == "confirmed_archive_member" for row in line_sounds),
                    "media_uses_with_other_coordinates_or_owners": len(assets) - len(media_attached),
                    "assigned_bgm_gates": sum("exact_guard" in call for call in calls),
                    "branch_or_return_instructions": len(edges), "direct_global_write_instructions": len(writes),
                    "legacy_production_steps": sum(step.get("origin", {}).get("system") == "legacy_production"
                                                   for step in game["steps"])}
        gaps.update(c["function"] or "unresolved_call_target" for c in calls if c["grade"] == "source_site_only")
        totals.update(coverage)
        totals["scene_role:" + role] += 1
        base = "各场/" + name.removesuffix(".sob")
        machine = {"schema": "vn-ot-source-performance-scene/1", "source": "OT", "scene": name, "source_role": role,
                   "coordinate": "SOB_CODE" if role != "variable_declarations" else None,
                   "source_sha256": source_sha, "execution_sha256": entry["sha256"], "execution_entry": game["entry"],
                   "coverage": coverage, "godot_runtime_grade": "not_attested_here", "dialogue_anchors": anchors,
                   "calls": calls, "local_branch_sites_pc_op_target": edges, "global_writes_pc_var_value": writes,
                   "asset_uses": assets, "indirect_line_sound_requests": line_sounds,
                   "execution_controls": [step for step in game["steps"] if step["kind"] in {
                       "jump", "return", "dispatch", "blocked", "branch", "end", "call", "choice", "seam"
                   }]}
        row = {"source": "OT", "scene": name, "source_role": role, "title": readbook[name]["title"], "file": base + ".json",
               "page": base + ".html", "source_sha256": source_sha, "execution_sha256": entry["sha256"], "coverage": coverage}
        rows.append(row)
        store(row["file"], json_text(machine))
        store(row["page"], scene_page(HERE / row["page"], machine, readbook[name], rules, is_priority))
    if not priority_count:
        raise ValueError("Priority scene was omitted")
    store("重点演出-r01.html", priority_page(priority))
    store("规则说明-r01.json", json_text({"rules": rules, "reference_catalog": lookup["reference_catalog"],
                                         "native_evidence": native_map["evidence"],
                                         "native_review_scope": native_map["rule_review_scope"]}))
    store("逐场索引-r01.jsonl", "".join(json_text(row) for row in rows))
    store("索引.html", catalog_page(rows, totals))
    store("对白音效原档-r01.json", json_text({"schema": "vn-ot-observed-line-sound-assets/1", "source": "OT",
                                             "helper": priority["evidence"]["line_sound"],
                                             "members": {key: se_members[key] for key in sorted(indirect_asset_keys)}}))
    version = {"schema": "vn-ot-source-performance-pack/1", "version": "FIVE-SEM-20261128/ot-r01",
               "scene_count": len(rows), "totals": dict(totals), "priority_events_checked": priority_count,
               "distinct_indirect_se_assets": len(indirect_asset_keys),
               "scene_tree_sha256": manifest["scene_tree_sha256"], "inputs": input_files, "fingerprints": generated,
               "source_site_only_by_function": dict(gaps.most_common())}
    store("版本-r01.json", json.dumps(version, ensure_ascii=False, indent=2) + "\n")
    print(json_text({k: v for k, v in version.items() if k not in {"inputs", "fingerprints", "source_site_only_by_function"}}), end="")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Write the generated artifacts. Default is byte-for-byte verification.")
    build(parser.parse_args().write)
