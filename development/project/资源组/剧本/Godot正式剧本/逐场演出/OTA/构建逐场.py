"""Build and verify FIVE-SEM-20261128 per-call original-source inventories."""

import argparse
from bisect import bisect_right
from collections import Counter, defaultdict
from contextlib import closing
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy
import sqlite3
import sys

HERE = Path(__file__).resolve().parent
FORMAL = HERE.parents[1]
RESOURCE = FORMAL.parent.parent
GAME = RESOURCE.parent
PROJECT = GAME.parents[1]
SEM = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114")
SCOPE = RESOURCE / "游戏资源库/收录范围/场景.jsonl"
DB = PROJECT / "工具/五源素材索引/asset-index.sqlite3"
OTA_RAW = PROJECT / "临时/ISSUE-20261011-02/four-source-preservation-20261025-01/OTA-roundtrip"
OTA_EVIDENCE = FORMAL / "原作演出/OT和OTA"
NP_EVIDENCE = FORMAL / "原作演出/OTV和OTR和NP"
NP_CONTROL = SEM / "np-asuka-product-2922"
OTA_TEXT = {12, 16, 18, 24, 27}
NP_STACK = {0, 1, 2, 3, 8, 9, 0x10, 0x11, 0x1e, 0x1f, 0x20, 0x21, 0x22,
            0x2b, 0x30, 0x3a, 0x3f, 0x48, 0x7f, 0xfe}

NP_NAMES = {
    "_CallEx": "调用子场并保留父位置", "_DrawBG": "准备背景", "_DrawBS": "准备或更新立绘",
    "_DrawFilm": "建立色膜", "_DrawScene": "捕获及提交换场", "_EyeCatchIn": "上下眼幕合拢",
    "_FadeBG": "背景淡变", "_FadeBGM": "淡出指定音乐行", "_FadeBS": "立绘淡入或淡出",
    "_FadeFilm": "退色膜", "_FadeScene": "按原时长换场", "_FadeSE": "淡出指定短音行",
    "_FadeStreamSE": "淡出持续音", "_Flash": "提交闪光", "_Font": "设置正文字号",
    "_MoveBS": "移动立绘", "_PlayBGM": "装载同一逻辑行的前奏和循环",
    "_PlaySE": "设置或播放短音队列", "_PlayStreamSE": "启动持续音", "_PlayVoice": "请求原语音",
    "_Quake": "启动抖动", "_QuakeEx": "按效果开关启动长驻或定时抖动",
    "_RecipBS": "安排立绘往复运动", "_ScrollBG": "启动后台背景卷动",
    "_SetBustshotForSynchronizedFaceDrawing": "按说话人更新头像绑定",
    "_SetDate": "写当前日期和星期", "_SetSceneName": "写场景名称", "_SetTimeZone": "写时段与新立绘效果",
    "_ShakeBS": "启动人物抖动", "_StopBGM": "停止指定音乐行", "_StopQuakingEx": "停止长驻抖动并归位",
    "_StopSE": "停止指定短音行", "_StopShakingBS": "请求人物抖动归位", "_StopStreamSE": "停止持续音",
    "_StopVoice": "停止原语音", "_Wait": "等时钟及原允许输入",
    "_WaitToFinishBGControlling": "等待指定后台背景任务", "_WaitToFinishVoice": "等待原语音结束",
}
NP_DIRECT = {
    0x18: "依原谓词读取分支", 0x19: "依原谓词读取分支", 0x1a: "按原目标跳转或调用",
    0x1b: "按原调用帧返回", 0x1c: "调用驻留符号并保存父位置", 0xf0: "装入原成员并记录父位置",
    0x140: "提交原正文并按原状态等待", 0x1a8: "查找普通语音，缺件回原状态0",
}
NP_TITLE = {
    "main_action_table_file_offset": "标题操作表选择已证索引",
    "action_target_file_offset": "进入短篇选择动作分支",
    "selection_module_load_file_offset": "调用作品选择模块",
    "table_copy_file_offset": "复制三个作品入口的表",
    "indexed_dispatch_file_offset": "按非负结果选短篇，负值取消",
    "next_driver_call_file_offset": "交剧情解释器并进入所选原脚本",
}


def read(path):
    return json.loads(path.read_bytes())


def rows(path):
    op = gzip.open if path.suffix == ".gz" else open
    with op(path, "rt", encoding="utf-8-sig") as stream:
        yield from map(json.loads, stream)


def digest(raw):
    return sha256(raw).hexdigest()


def pin(path):
    name = path.relative_to(PROJECT).as_posix() if path.is_relative_to(PROJECT) else path.as_posix()
    return {"path": name, "sha256": digest(path.read_bytes())}


def emitted(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def emitted_lines(records):
    return "".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n" for r in records).encode()


def groups(items, key):
    result = defaultdict(list)
    for row in items:
        result[key(row)].append(row)
    return result


def at(domain, offset, file=None):
    result = {"coordinate": domain, "offset": offset}
    if file is not None:
        result["FILE"] = file
    return result


def event(source, scene, site, opcode, label, params, condition, successor, evidence,
          *, status="reviewed_source_rule", unresolved=(), original=None, shown=True):
    return {
        "source": source, "scene": scene, "site": site, "operation": opcode,
        "label": label, "parameters": params, "condition": condition,
        "resources": [], "next": successor or {}, "evidence": evidence,
        "status": status, "open_items": list(unresolved), "original": original, "reader": shown,
    }


def asset_uses(db, source, scene):
    results = db.execute(
        "SELECT use_id,site_json,kind,name,asset_key,status,resolved,record_json "
        "FROM asset_use WHERE source=? AND scene=? ORDER BY use_id",
        (source, scene),
    )
    for i, loc, kind, name, key, status, resolved, raw in results:
        doc = json.loads(raw)
        fields = ("role", "condition", "playback", "code_pc", "file_pc", "caller_site",
                  "native_va", "reason", "parent_evidence")
        yield {"source": source, "scene": scene, "use_id": i, "site": json.loads(loc),
               "kind": kind, "name": name, "asset_key": key, "status": status,
               "resolved": bool(resolved), **{k: doc[k] for k in fields if doc.get(k) is not None}}


def map_ota_asset(u, kind):
    v = u["site"]
    if isinstance(v, str):
        m = re.fullmatch(r"(tob|sob):(\d+)(?::expr:\d+)?", v)
        if m:
            return ("TOB_FILE" if m[1] == "tob" else "SOB_CODE", int(m[2]))
        if v.startswith("native:0x"):
            return "PE_VA", int(v.split(":")[1], 16)
    key = "file_pc" if kind == "TOB" else "code_pc"
    if key in u:
        return ("TOB_FILE" if kind == "TOB" else "SOB_CODE", u[key])
    return None


def attach(events, uses, kind):
    by_position = {(r["site"]["coordinate"], r["site"]["offset"]): r for r in events}
    other = []
    for u in uses:
        key = map_ota_asset(u, kind)
        record = by_position.get(key)
        if record is None and key is not None and key[0] in {"SOB_CODE", "PE_VA"}:
            label = "原系统请求 " + u.get("role", u["kind"])
            record = event("OTA", u["scene"], at(*key), "ota.system.resource_anchor",
                           label, None, {"kind": "source_resource_use", "predicate": u.get("condition")},
                           None, ["ota.asset_index"], status="original_resource_anchor")
            events.append(record)
            by_position[key] = record
        if record is None:
            other.append(u)
        else:
            record["resources"].append(u)
    return other


def ota_story(scene, meta, records, parts, rules, separate, exits, menu, parse_record):
    raw = (OTA_RAW / meta["script"]).read_bytes()
    assert digest(raw) == meta["source_sha256"]
    assert len(records) == meta["source_record_count"]
    for item in records:
        pc, op = item["offset"], item["op"]
        parsed, error = parse_record(raw, pc)
        assert not error and (parsed["end"], parsed["opcode"]) == (item["end"], op), item["site"]
        assert parsed["raw_sha256"] == item["record_sha256"], item["site"]
        params = item["parameters"]
        assert len(params) == len(parsed["items"]), item["site"]
        for typed, native in zip(params, parsed["items"]):
            if native["kind"] == "string" and native["decode_status"] == "ok":
                typed["decoded"] = native["text"]
            elif native["kind"] in {"expression", "array"}:
                typed["encoded_value"] = native["raw_hex"]
        rule = rules[op]
        successor = {"lexical": item["lexical_successor"]}
        if ctrl := exits["explicit_sites"].get(f"{scene}@{pc}"):
            successor["control"] = ctrl
        if menu and pc in [menu["prepare_offset"], menu["mark_offset"], menu["wait_offset"]]:
            successor["choice"] = menu
        unanswered = []
        if not ctrl and op in (0, 3, 7, 8, 9):
            unanswered.append("dynamic_route_requires_original_context")
        if parsed["condition"]["kind"] not in {"always", "never"} and not ctrl:
            unanswered.append("condition_is_evaluated_from_original_state")
        label = rule["name"]
        if op == 115 and params and params[0].get("signed") is not None:
            label = "停止或淡出当前 BGM" if params[0]["signed"] == 0 else "选择或切换 BGM"
        if op == 73 and len(params) > 1 and params[1]["kind"] == "empty":
            label = "清空原立绘银行中的当前行"
        crumb = {k: item[k] for k in ("site", "end", "op", "source_sha256", "record_sha256", "wire_shape")}
        record = event("OTA", scene, at("TOB_FILE", pc, pc), f"ota.op.{op}", label, params,
                       parsed["condition"], successor, [f"ota.op.{op}"], unresolved=unanswered,
                       original=crumb, shown=op not in OTA_TEXT)
        record["verification_limits"] = rule["gap_ids"]
        yield record
    for item in parts:
        kind = item.get("kind")
        if kind not in ("literal", "standalone_expression", "terminator"):
            continue
        pc, end = item["offset"], item["end"]
        assert digest(raw[pc:end]) == item["raw_sha256"], item["id"]
        if kind == "standalone_expression":
            rule = separate[(scene, pc)]
            assert rule["record_sha256"] == item["raw_sha256"]
            yield event("OTA", scene, at("TOB_FILE", pc, pc), "ota.standalone",
                        rule["family"] + " · " + rule["effect"], rule,
                        {"kind": "original_expression", "bytes_hex": raw[pc:end].hex()},
                        {"lexical": {"offset": end}, "reviewed_return": exits["standalone"].get(f"{scene}@{pc}")},
                        ["ota.standalone", "ota.returns"], original=item)
        elif kind == "terminator":
            yield event("OTA", scene, at("TOB_FILE", pc, pc), "ota.terminator",
                        "到达原物理尾后按入口与父栈决定后续", None, None,
                        {"physical_tail": exits["physical_nuls"].get(f"{scene}@{pc}")},
                        ["ota.returns"], status="original_structure", original=item)
        else:
            yield event("OTA", scene, at("TOB_FILE", pc, pc), "ota.literal", "原正文载荷", None,
                        None, {"lexical": {"offset": end}}, ["ota.audit"],
                        status="original_structure", original=item, shown=False)


def ota_system(scene, meta, ledger, native, linked, services, known_services, audit):
    from lucifen_sob_loader import parse_container, parse_sob1

    name = meta["script"]
    raw = (OTA_RAW / name).read_bytes()
    assert digest(raw) == meta["source_sha256"] == ledger["original_sources"][name]["sha256"]
    if raw.startswith(b"SOB1"):
        decl = parse_sob1(raw)["records"]
        for i, row in enumerate(decl):
            yield event("OTA", scene, at("SOB_DECLARATION", i), "ota.system.declare",
                        "声明原全局项", row, None, {"declaration_after": i + 1 if i + 1 < len(decl) else None},
                        ["ota.system"], status="original_structure", shown=i in {0, 24, 26, 253, 255, 285, 286})
        return
    decoded = parse_container(raw, name)
    starts, owner, relocations, _ = audit["decode"](decoded)
    assert len(starts) == ledger["modules"][name]["instructions"]
    for pc, (op, end) in starts.items():
        if op not in (6, 30):
            continue
        operand = pc + (4 if op == 6 else 8)
        group, target = relocations[operand]
        assert group == 4 and target in starts
        raw_ops = [audit["location"](decoded, starts, owner, relocations, i)
                   for i in range(pc + 4, end, 4)]
        condition = {"kind": "always"} if op == 6 else {"kind": "original_operand_equals_zero"}
        successor = {"target": {"coordinate": "SOB_CODE", "offset": target}}
        if op == 30:
            successor["fallthrough"] = {"coordinate": "SOB_CODE", "offset": end}
        yield event(
            "OTA", scene, at("SOB_CODE", pc, decoded["header"] + pc), f"ota.sob.op.{op}",
            "原无条件跳转" if op == 6 else "读取源操作数，零时取原目标",
            raw_ops, condition, successor, ["ota.sob_decoder", "ota.sob_control"],
            status="original_structure", original={"opcode": op, "end": end},
        )
    edges = {x["evidence"]["call_at"]: x for x in ledger["system_links"] if x["caller"] == name}
    for row in native[name]:
        pc = row["code_pc"]
        known = services.get(row["handler_va"])
        documented = known_services.get(row["handler_va"])
        edge = edges.get(pc)
        label = f"原系统服务 H{row['bank_index']}"
        if known:
            label = known["effect_boundary"]
        if documented:
            label = documented["summary"]
        if edge:
            label = f"调用或跳转具名原模块 {edge['callee']}"
        unresolved = []
        if edge is None:
            if known:
                unresolved.append(known["path_category"])
            if documented is None and known is None:
                unresolved.append("system_handler_site_semantics_open")
        evidence = ["ota.system_native", "ota.opcodes"]
        if documented:
            evidence.append(documented["evidence"])
        yield event(
            "OTA", scene, at("SOB_CODE", pc, row["file_pc"]), f"ota.system.H{row['bank_index']}",
            label, {"argument": row["arguments"], "result": row["result"], "service_scope": known,
                    "documented_handler": documented},
            {"kind": "requires_original_call_context", "flow": row["flow"]},
            {"lexical": {"offset": row["arguments"]["owner_end"]}, "named_module": edge},
            evidence, original=row, status="original_system_call", unresolved=unresolved,
        )
    for row in linked["calls"]:
        if row["module"] == name:
            yield event(
                "OTA", scene, at("SOB_CODE", row["code_pc"]), "ota.system.call", "压父位置并调用原函数",
                row, {"kind": "requires_original_call_context"},
                {"lexical": {"offset": row["fallthrough"]},
                 "target": {"module": row["target_module"], "offset": row["target_code_pc"]}},
                ["ota.system_local"], original=row, status="original_system_call",
            )
    for row in linked["switches"]:
        if row["module"] == name:
            yield event(
                "OTA", scene, at("SOB_CODE", row["pc"]), "ota.system.switch", "按原输入值查跳转表",
                row, {"kind": "original_switch_index"}, {"lexical": {"offset": row["end"]}, "targets": row["labels"]},
                ["ota.system_local"], original=row, status="original_structure",
            )


def ota(db, chosen, scene_docs):
    root = SEM / "ota-3226-coverage"
    system = SEM / "ota-3230-system-calls/r02"
    files = {
        "ota.asset_index": DB,
        "ota.opcodes": root / "original-manual-r06a/opcodes.json",
        "ota.standalone": root / "original-manual-r06a/独立式.json",
        "ota.tob": root / "original-manual-r06/原TOB用点.jsonl.gz",
        "ota.audit": SEM / "ota-3212-coverage/r01/sites.jsonl.gz",
        "ota.returns": SEM / "ota-3246-story-returns/source-returns-r01.json",
        "ota.system": system / "system-index.json",
        "ota.system_native": system / "direct-native-calls.json",
        "ota.system_local": system / "local-shared-and-switch.json",
        "ota.menu": OTA_EVIDENCE / "原位菜单-r02.jsonl",
        "ota.exit": OTA_EVIDENCE / "控制合同-r02.jsonl",
        "ota.film": FORMAL / "影片演出/影片合同-r01.json",
        "ota.sob_decoder": system.parent / "audit_system.py",
        "ota.sob_control": GAME / "编程组/统一运行底座/adapters/ota/runtime/r_vm_control.tjs",
        "ota.body_alignment": FORMAL / "正文对位/正文行位.jsonl",
    }
    guide = SEM / "ota-3237-service-guide"
    files["ota.service.r01"] = guide / "service-index-r01.json"
    for v in range(2, 7):
        files[f"ota.service.r0{v}"] = guide / f"r0{v}/service-index-delta-r0{v}.json"
    op = read(files["ota.opcodes"])
    rules = {r["op"]: r for r in op["rules"]}
    glossary = {k: pin(v) for k, v in files.items()}
    glossary.update({f"ota.op.{k}": r for k, r in rules.items()})
    text = groups(rows(files["ota.tob"]), lambda r: r["scene"])
    parts = groups((r for r in rows(files["ota.audit"]) if "scene" in r), lambda r: r["scene"])
    separate = {(r["scene"], r["start"]): r for r in read(files["ota.standalone"])["rows"]}
    exits = read(files["ota.returns"])
    system_ledger = read(files["ota.system"])
    native = groups(read(files["ota.system_native"]), lambda r: r["module"])
    local = read(files["ota.system_local"])
    menus = {r["scene"]: r for r in rows(files["ota.menu"]) if r["source"] == "OTA"}
    summaries = {r["source"].lower(): r for r in op["sob"]}
    services = {int(r["address"], 16): r for r in op["system_optional_and_unbound"] if "address" in r}
    known_services = documented_services(files)
    audit = runpy.run_path(str(files["ota.sob_decoder"]))
    body = {r["scene"]: r for r in rows(files["ota.body_alignment"]) if r["source"] == "OTA"}
    host_exits = {r["scene"]: r["exit"] for r in rows(files["ota.exit"]) if r["source"] == "OTA"}
    assert sum(map(len, text.values())) == 72884 and len(separate) == 95
    assert len(menus) == 20 and sum(len(m["options"]) for m in menus.values()) == 55
    sys.path.insert(0, str(GAME / "编程组/工具"))
    from export_r_scene_bundle import parse_record

    outputs = []
    for scene, scope in chosen.items():
        info = scene_docs[scene]
        if info["script_kind"] == "TOB":
            events = list(ota_story(scene, info, text[scene], parts[scene], rules, separate, exits,
                                    menus.get(scene), parse_record))
            if scene in body:
                attach_body(events, body[scene], info["source_sha256"])
        else:
            events = list(ota_system(scene, info, system_ledger, native, local, services, known_services, audit))
        unlinked = attach(events, asset_uses(db, "OTA", scene), info["script_kind"])
        control = {"module": summaries.get(scene), "choice": menus.get(scene), "exit": host_exits.get(scene)}
        outputs.append((scope, info, events, unlinked, control))
    return outputs, glossary


def documented_services(files):
    known = {}
    source = "ota.service.r01"
    for r in read(files[source])["addresses"]:
        if r["purpose"]:
            known[int(r["handler_va"], 16)] = {
                "summary": "；".join(a["claim"] for a in r["purpose"]),
                "grade": r["evidence_status"], "purpose": r["purpose"], "evidence": source,
            }
    formats = (
        ("delta", "handler_va", "replacement_purpose", "evidence_status", "new_native_source_anchors"),
        ("addresses_delta", "va", "claim", "evidence_status", "selected_source_anchors"),
        ("updated", "address", "behavior", "proof_level", "anchors"),
        ("updated", "original_address", "summary", "grade", "anchors"),
        ("updated", "address", "summary", "grade", "anchors"),
    )
    for v, (section, address, meaning, grade, anchors) in enumerate(formats, 2):
        source = f"ota.service.r0{v}"
        for r in read(files[source])[section]:
            summary = r.get(meaning)
            if summary is None:
                continue
            if isinstance(summary, list):
                summary = "；".join(a["claim"] for a in summary)
            known[int(r[address], 16)] = {
                "summary": summary, "grade": r[grade], "sampled_original_sites": r[anchors],
                "reference": r.get("reference"), "evidence": source,
            }
    return known


def attach_body(events, body, sha):
    assert body["original"]["sha256"] == sha
    candidates = sorted(
        (r for r in events if r["operation"] in {"ota.literal", "ota.op.18"}),
        key=lambda r: r["site"]["offset"],
    )
    addresses = [r["site"]["offset"] for r in candidates]
    for item in body["line_positions"]:
        addr = item.get("source_address")
        if addr is None or not item.get("original_literal_prefix_matches"):
            continue
        i = bisect_right(addresses, addr) - 1
        if i >= 0 and addr < candidates[i]["original"]["end"]:
            candidates[i].setdefault("body_refs", []).append(item)


def np_auxiliary(scene, data, files):
    control = data["control_links"]
    if scene.endswith(":title._bp"):
        menu = control["reviewed_menu_dispatch"]
        names = list(NP_TITLE)
        for i, key in enumerate(names):
            pc = menu[key]
            after = menu[names[i + 1]] if i + 1 < len(names) else None
            yield event("NP", scene, at("FILE", pc, pc), "np.title." + key, NP_TITLE[key], menu,
                        {"kind": "source_dispatch_only", "work_index": menu["selected_work_index"]},
                        {"next_documented_anchor_FILE": after, "cancel_result": "negative"},
                        ["np.control"], unresolved=("player_hit_target_not_verified",))
    if scene.endswith(":scnrslct._bp"):
        doc = read(files["np.selection"])
        assert doc["sha256"] == data["source_manifest"]["sha256"]
        menu = control["reviewed_menu_dispatch"]
        selected = {r["file_offset"]: r for r in doc["instructions"]}
        spans = (
            (0x25A, 0x26E, "检查原事件的作品编号 0–2"),
            (0x439, 0x445, "从局部槽 0x444 读取并返回作品编号"),
        )
        for start, end, label in spans:
            fragment = [r for pc, r in selected.items() if start <= pc < end]
            assert fragment[0]["file_offset"] == start
            yield event(
                "NP", scene, at("FILE", start, start), "np.selection.control", label,
                {"decoded_span": fragment, "caller": menu}, {"kind": "requires_original_menu_state"},
                {"parent": "title._bp", "result_local": menu["selection_return_local"]},
                ["np.control", "np.selection"], original={"span_FILE": [start, end]},
                unresolved=("player_hit_target_not_verified",), status="original_control_anchor",
            )


def np_kind(raw, rulebook, choice):
    cmd, op = raw["command"], raw.get("opcode")
    if choice:
        return "np.choice", "等待玩家选择并写回原状态", "np.choices", "reviewed_source_rule"
    if cmd.startswith("_"):
        rule = f"np.call.{cmd}"
        known = cmd in rulebook["short_named"] or cmd in NP_NAMES
        return rule, NP_NAMES.get(cmd, cmd), rule if known else "np.rules", (
            "reviewed_source_rule" if known else "original_meaning_open")
    if op is None:
        return "np.decoded." + cmd, cmd, "np.control", "original_control_anchor"
    key = f"{op:03X}"
    note = rulebook["short_direct"].get(key, {})
    label = NP_DIRECT.get(op, note.get("behavior", f"原 VM 指令 {key}"))
    status = "original_structure" if op in NP_STACK else "reviewed_source_rule" if note else "original_meaning_open"
    return f"np.op.{key}", label, f"np.op.{key}" if note else "np.rules", status


def np_event(scene, raw, facts, rules, choices, use_refs):
    pc, op = raw["start"], raw.get("opcode")
    choice = choices.get(pc)
    command, label, rule, status = np_kind(raw, rules, choice)
    condition = {"kind": "requires_original_cursor"}
    call = raw.get("call")
    successor = {"lexical": {"CODE": raw["end"], "FILE": raw["file_end"],
                             "condition": "only_when_original_control_continues"}}
    if raw.get("control"):
        successor["control"] = raw["control"]
    if facts.get("condition"):
        successor["branch"] = facts["condition"]
    if facts.get("target_member"):
        successor["target_member"] = facts["target_member"]
    if choice:
        successor["choice"] = choice
    pending = []
    if status == "original_meaning_open":
        pending.append("original_site_behavior_needs_rule")
    if call:
        condition["argument_resolution"] = call["argument_resolution"]
        condition["branch_targets_inside_arguments"] = call["known_direct_targets_inside_slice"]
        if call["argument_resolution"] != "source_expression_sequence_complete" or call["known_direct_targets_inside_slice"]:
            pending.append("arguments_require_original_stack_at_call")
    if op == 0x140 and not raw.get("line_ref"):
        pending.append("original_text_has_no_confirmed_formal_body_ref")
    where = dict(raw["site"])
    crumbs = {k: v for k, v in raw.items() if k not in ("call", "control", "operands", "decoded")}
    result = event("NP", scene, where, command, label,
                   {"raw_operands": raw.get("operands", []), "call": call,
                    "decoded": raw.get("decoded"), "original_fact": facts or None},
                   condition, successor, [rule], original=crumbs, status=status,
                   unresolved=pending, shown=op not in NP_STACK)
    result["resources"] = [use_refs[i] for i in raw["use_ids"]]
    return result


def np(db, chosen, scene_docs):
    files = {
        "np.rules": SEM / "np-20261121-coverage/original-scope-r11/behavior-scope.json",
        "np.facts": SEM / "np-20261121-ending/other-scripts-r01/bcs-facts-r01.jsonl.gz",
        "np.control": NP_CONTROL / "control-contract-r01.json",
        "np.index": NP_EVIDENCE / "逐场索引.jsonl",
        "np.exits": NP_EVIDENCE / "宿主终点.jsonl",
        "np.host": NP_EVIDENCE / "宿主指令.jsonl",
        "np.title": NP_CONTROL / "title.decoded.json",
        "np.selection": NP_CONTROL / "scnrslct.decoded.json",
        "np.film": FORMAL / "影片演出/影片合同-r01.json",
        "np.body": FORMAL.parent / "scene_np.jsonl",
        "np.original_text": SEM / "np-20261121-original-text/r01/source-use-r01.json",
    }
    rules = read(files["np.rules"])
    glossary = {k: pin(v) for k, v in files.items()}
    glossary["np.choices"] = read(files["np.control"])["choice_sites"]
    glossary.update({f"np.call.{k}": v for k, v in rules["short_named"].items()})
    glossary.update({f"np.op.{k}": v for k, v in rules["short_direct"].items()})
    for key in sorted(NP_NAMES.keys() - rules["short_named"].keys()):
        glossary[f"np.call.{key}"] = glossary["np.host"]
    facts = {(r["member"].lower(), r["code"]): r for r in rows(files["np.facts"])}
    refs = {r["scene"]: r for r in rows(files["np.index"]) if r["source"] == "NP"}
    source_text = read(files["np.original_text"])["scenes"]
    formal_text = {r["scene_id"].removeprefix("np_"): r for r in rows(files["np.body"])}
    exits = groups((r for r in rows(files["np.exits"]) if r["source"] == "NP"), lambda r: r["scene"])
    assert set(refs) == set(chosen)
    outputs = []
    for scene, scope in chosen.items():
        ref = refs[scene]
        data = read(NP_EVIDENCE / ref["path"])
        assert pin(NP_EVIDENCE / ref["path"])["sha256"] == ref["sha256"], scene
        assert data["source_manifest"]["sha256"] == scene_docs[scene]["content_sha256"], scene
        assert len(data["original"]) == ref["native_records"], scene
        uses = {r["use_id"]: r for r in data["resource_uses"]}
        controls = data["control_links"] or {}
        choices = {r["code_offset"]: r for r in controls.get("choice_sites", ())}
        member = scene.rsplit(":", 1)[1]
        events = [np_event(scene, raw, facts.get((member, raw["start"]), {}), rules, choices, uses)
                  for raw in data["original"]]
        if member in formal_text and member in source_text:
            refine_np_body(scene, events, data, formal_text[member], source_text[member])
        events.extend(np_auxiliary(scene, data, files))
        keyed = {r["site"]["offset"]: r for r in events if r["site"]["coordinate"] == "CODE"}
        for row in exits[scene]:
            exit = row["exit"]
            original = exit["origin"]["site"]
            original = original.get("site", original)
            if "CODE" not in original:
                continue
            pos = original["CODE"]
            if pos in keyed:
                keyed[pos]["next"]["reviewed_return"] = exit
            else:
                v = event("NP", scene, at("CODE", pos, original.get("FILE")), "np.return.anchor",
                          "从已审原位置解开父帧", None, {"kind": "requires_original_return"},
                          {"reviewed_return": exit}, ["np.exits"], status="original_control_anchor")
                events.append(v)
                keyed[pos] = v
        linked = {u["use_id"] for r in events for u in r["resources"]}
        extra = [r for k, r in uses.items() if k not in linked]
        control = {"source_projection": ref, "approved_sites": data["approved_sites"],
                   "control_links": controls, "exits": exits[scene], "decode_diagnostics": data["decode_diagnostics"]}
        outputs.append((scope, scene_docs[scene], events, extra, control))
    return outputs, glossary


def refine_np_body(scene, events, data, formal, proof):
    missing = [(i, r) for i, r in enumerate(events)
               if "original_text_has_no_confirmed_formal_body_ref" in r["open_items"]]
    if not missing:
        return
    _, archive, member = scene.split(":", 2)
    path = PROJECT / "工程/涅布＊普拉斯/解包" / archive / member
    raw = path.read_bytes()
    assert digest(raw) == proof["raw_sha256"] == data["source_manifest"]["sha256"]
    labels = {r["CODE"]: r for r in proof["body_sites"]}
    by_payload = defaultdict(list)
    for line in formal["lines"]:
        try:
            body_hash = digest(line["jp"].encode("cp932"))
        except UnicodeEncodeError:
            continue
        by_payload[body_hash].append(line)
    for index, event in missing:
        cue_pc = event["site"]["offset"]
        original = event["original"]
        auth = labels[cue_pc]
        prior = data["original"][index - 5:index]
        assert [x["opcode"] for x in prior] in ([0, 0, 0, 0, 3], [0, 0, 0, 3, 3])
        argv = [int(x["operands"][0]) for x in prior]
        assert argv[:3] == auth["numeric_prefix"]
        base = auth["FILE"] - auth["CODE"]
        body_at = base + argv[4]
        body = raw[body_at:raw.index(b"\0", body_at)]
        assert digest(body) == original["original_body_sha256"] == auth["text_sha256"]
        source_names = b""
        if prior[3]["opcode"] == 3:
            name_at = base + argv[3]
            source_names = raw[name_at:raw.index(b"\0", name_at)]
        assert digest(source_names) == auth["speaker_sha256"]
        hits = by_payload[auth["text_sha256"]]
        if len(hits) != 1:
            continue
        known = hits[0]
        speaker = source_names.decode("cp932")
        same_name = speaker == known["speaker_jp"]
        original["line_ref"] = {
            "source": "NP", "scene": formal["scene_id"], "script": formal["script"],
            "seq": known["seq"], "lineno": known["lineno"], "index": known["index"],
            "kind": known["kind"], "cn_origin": known["cn_origin"],
            "jp_sha256": digest(known["jp"].encode()), "cn_sha256": digest(known["cn"].encode()),
            "match": "unique_original_cp932_body_sha256",
            "speaker_match": same_name, "original_speaker_jp": speaker,
            "speaker_sha256": auth["speaker_sha256"], "literal_FILE": body_at,
        }
        event["evidence"].extend(("np.original_text", "np.body"))
        event["open_items"].remove("original_text_has_no_confirmed_formal_body_ref")


def one_line(value):
    return str(value).replace("|", r"\|").replace("\n", " ").replace("\r", "")


def human_args(item):
    if isinstance(item, list):
        def show(v):
            if not isinstance(v, dict):
                return str(v)
            raw = next((v[k] for k in ("decoded", "signed", "value_i32", "value", "text", "value_text",
                                       "safe_ascii_identifier", "source_string", "kind") if k in v), "")
            return f"{raw}〔{v['tag']}〕" if "tag" in v else str(raw)
        return "、".join(map(show, item))
    if isinstance(item, dict):
        if item.get("call"):
            return human_args(item["call"]["callee_pop_order_expressions"])
        if isinstance(item.get("args"), list):
            return human_args(item["args"])
        if item.get("raw_operands"):
            return human_args(item["raw_operands"])
        if item.get("decoded"):
            return item["decoded"]
    return ""


def human_next(r):
    n = r["next"]
    notes = []
    if "control" in n and n["control"].get("if_taken"):
        x = n["control"]["if_taken"]
        if isinstance(x, dict) and x.get("position"):
            notes.append(f"条件命中 → {x['position']}")
    if c := n.get("choice"):
        if "targets" in c:
            notes.append("选择 " + "、".join(map(str, c["options"])) + " → " + "、".join(map(str, c["targets"])))
            if c.get("state"):
                notes.append(str(c["state"]))
        elif r["site"]["offset"] == c.get("wait_offset"):
            choices = [f"{o['row']} → {o['target'].get('scene')}@{o['target'].get('original_offset')}"
                       for o in c["options"] if o.get("target")]
            notes.extend(["、".join(choices), "取消保留 G285"])
    if n.get("target_member"):
        notes.append(f"子成员 {n['target_member']}")
    if n.get("reviewed_return"):
        notes.append("按已审原父帧或结束条件返回")
    if "lexical" in n and n["lexical"]:
        loc = n["lexical"].get("offset", n["lexical"].get("CODE"))
        if loc is not None:
            notes.append(f"物理后继 {loc}")
    return " · ".join(notes)


def readme(scene, scope, events, other, control, rules):
    doc = [f"# {scope['source']} · {scene}", "",
           f"原收录策略为 {scope['use_policy']}。{scope['reason']}", "",
           f"原记录 {len(events)} 条，另外保留未归到当前操作的原素材用点 {len(other)} 条。"
           "地址顺序用于定位和查阅。实际先后按原谓词、层状态和父栈。", ""]
    if module := control.get("module"):
        doc.extend([module["use"], "", module["flow"], ""])
    doc.extend(["| 原坐标 | 发生的动作与实参 | 原资源 | 原后继或状态 |",
                "| --- | --- | --- | --- |"])
    observed = {}
    for r in events:
        if not r["reader"]:
            continue
        site = r["site"]
        loc = f"{site['coordinate']} {site['offset']}"
        if site["coordinate"] == "CODE" and site.get("FILE") is not None:
            loc += f" / FILE {site['FILE']}"
        names = "、".join(u["name"] + ("（缺件）" if u["status"] == "missing" else "") for u in r["resources"])
        params = human_args(r["parameters"])
        action = r["label"] + (" · " + params if params else "")
        body = (r["original"] or {}).get("line_ref")
        if body and body.get("speaker_match") is False:
            action += f" · 正文第 {body['seq']} 行，原姓名 {body['original_speaker_jp']}"
        later = human_next(r)
        if r["source"] == "OTA" and r["condition"] is not None:
            kind = r["condition"].get("kind")
            if kind not in (None, "always", "original_expression", "source_resource_use"):
                later += " · 按原条件"
        doc.append("| " + " | ".join(map(one_line, (loc, action, names, later))) + " |")
        rule = rules.get(r["evidence"][0], {})
        if isinstance(rule, dict):
            text = rule.get("flow") or rule.get("original_semantic_update", {}).get("finding")
            if isinstance(rule.get("current_rule"), dict):
                detailed = "。".join(str(rule["current_rule"][key]) for key in
                                   ("arguments", "conditions", "return_scope") if key in rule["current_rule"])
                if detailed:
                    text = detailed
            if isinstance(text, str):
                observed.setdefault(r["label"], text)
    if observed:
        doc.extend(["", "## 本场规则", ""])
        doc.extend(f"- **{name}**。{description}" for name, description in observed.items())
    if other:
        doc.extend(["", "同名机读文件的 other_uses 保存剩余原位置和条件，可依原消费者复核。"])
    return ("\n".join(doc) + "\n").encode()


def publish(outputs, glossary, source, write):
    dest = HERE.parent / source
    index, pending = [], []
    counts = Counter()
    files = {"规则.json": emitted(glossary)}
    for scope, meta, events, other, control in outputs:
        scene = scope["scene"]
        stem = scene.rsplit(":", 1)[-1]
        assert re.fullmatch(r"[a-zA-Z0-9_.-]+", stem), scene
        events.sort(key=lambda r: (r["site"]["coordinate"], r["site"]["offset"]))
        keys = [(r["site"]["coordinate"], r["site"]["offset"]) for r in events]
        assert len(set(keys)) == len(events), (scene, [k for k, n in Counter(keys).items() if n > 1])
        uses = [u["use_id"] for row in events for u in row["resources"]] + [u["use_id"] for u in other]
        assert len(uses) == len(set(uses)), scene
        for row in events:
            row["open_items"].extend(
                {"id": "source_asset_missing", "name": u["name"]}
                for u in row["resources"] if u["status"] == "missing"
            )
            if row["open_items"]:
                pending.append({k: row[k] for k in ("source", "scene", "site", "operation", "open_items")})
        unique_states = Counter(r["status"] for r in events)
        counts.update(unique_states)
        counts.update({"resource_uses": len(uses), "unattached_to_event": len(other)})
        doc = {"source": source, "scene": scene, "scope": scope, "original_scene": meta, "control": control,
               "events": events, "other_uses": other}
        machine, reader = f"各场/{stem}.json", f"各场/{stem}.md"
        files[machine] = emitted_lines([doc])
        files[reader] = readme(scene, scope, events, other, control, glossary)
        index.append({"source": source, "scene": scene, "machine": machine, "reader": reader,
                      "sha256": digest(files[machine]), "reader_sha256": digest(files[reader]),
                      "use_policy": scope["use_policy"], "events": len(events), "uses": len(uses),
                      "readable": sum(r["reader"] for r in events), "statuses": dict(sorted(unique_states.items()))})
    files["逐场索引.jsonl"] = emitted_lines(index)
    files["未决位置.jsonl"] = emitted_lines(pending)
    files["索引.md"] = ("\n".join([
        "# 逐场演出", "", "| 原场 | 原记录和控制锚 | 中文动作 |", "| --- | --- | --- |",
        *[f"| [{r['scene']}]({r['reader']}) | {r['events']} | {r['readable']} |" for r in index], "",
    ])).encode()
    stats = {"task": "FIVE-SEM-20261128", "version": "ota-np-r01", "source": source,
             "scenes": len(index), "event_and_anchor_count": sum(r["events"] for r in index),
             "open_positions": len(pending), "counts": dict(sorted(counts.items())),
             "scope": pin(SCOPE), "asset_index": pin(DB),
             "index_sha256": digest(files["逐场索引.jsonl"]), "rules_sha256": digest(files["规则.json"])}
    files["复核.json"] = emitted(stats)
    for name, raw in files.items():
        path = dest / name
        if write:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        else:
            assert path.read_bytes() == raw, path
    print(json.dumps(stats, ensure_ascii=False), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", choices=("OTA", "NP"), action="append")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    with closing(sqlite3.connect(DB.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        for source in args.source or ["OTA", "NP"]:
            chosen = {r["scene"]: r for r in rows(SCOPE) if r["source"] == source and r["status"] == "selected"}
            assert len(chosen) == (187 if source == "OTA" else 32)
            scene_docs = {s: json.loads(doc) for s, doc in db.execute(
                "SELECT scene,record_json FROM scene WHERE source=?", (source,))}
            outputs, glossary = (ota if source == "OTA" else np)(db, chosen, scene_docs)
            assert len(outputs) == len(chosen)
            publish(outputs, glossary, source, args.write)


if __name__ == "__main__":
    main()

