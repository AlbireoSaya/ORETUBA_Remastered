"""Build two source-specific, exhaustive static presentation projections."""
import argparse
import ast
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import re
import sqlite3


ROOT = Path(__file__).resolve().parents[1]
GODOT = ROOT.parent
RESOURCES = GODOT.parents[1]
WORKSPACE = GODOT.parents[4]
G05 = GODOT / "原作演出/OTV和OTR和NP"
FLOW = GODOT / "流程图"
ARCHIVE = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114")
V = ARCHIVE / "otv-20261121"
R = ARCHIVE / "otr-20261121/semantic-coverage/r11"
BUNDLES = WORKSPACE / "临时/r-full-scene-bundles-20261028-01/bundles"
RAW_ROOTS = {
    "OTV": WORKSPACE / "临时/ISSUE-20261011-02/four-source-preservation-20261025-01/OTV-original",
    "OTR": WORKSPACE / "工程/我们没有翅膀R/语料/R版SCRIPT",
}
INDEX = WORKSPACE / "工具/五源素材索引/asset-index.sqlite3"
SCOPE = RESOURCES / "游戏资源库/收录范围"
RELEASE = "FIVE-SEM-20261128/otv-otr-r01"
SOURCES = ("OTV", "OTR")
NUM = re.compile(r"-?\d+(?:\.\d+)?")
NAMES_V = {
    "StartUp": ("system.scene_setup", "读取原场初始化和场名"),
    "LoadTexture": ("system.preload_texture", "登记启动区纹理号"),
    "TaskList": ("system.task_container", "任务表容器，按根任务取入并保持成员关系"),
    "SceneJumpDialog": (None, "按已读位及配置打开章节回访分流"),
    "SceneJumpDialogEnd": (None, "关闭回访控件，活动窗释放后推进"),
    "SpriteBG": (None, "取背景图并写普通舞台"),
    "SpriteBS": (None, "把指定精灵交给等待采纳的舞台域"),
    "Sprite": (None, "更新普通精灵，不等同背景层"),
    "SpriteMove": (None, "向选中精灵提交位移请求"),
    "SpriteMoveEnd": (None, "等当前精灵移动任务收束"),
    "SpriteDeleteBG": (None, "按原背景侧和条件清除"),
    "SpriteDelete": (None, "删除选定精灵，按原淡出及等待参数"),
    "CharacterOpen": (None, "在同一原任务安装该组角色和画图样式"),
    "CharacterOpenBS": (None, "把该组角色装入待采纳侧"),
    "CharacterMove": (None, "只移动本任务选中的角色，按原等待旗"),
    "CharacterWait": (None, "等待原角色移动拥有者"),
    "CharacterAction": (None, "对指定成员发出动作号，保持原动作曲线与结束门"),
    "CharacterActionEnd": (None, "等待或收束原动作，保留成员筛选"),
    "CharacterDelete": (None, "按成员或全清并按原淡退门完成"),
    "Message": (None, "在原消息窗排字，再按本句语音及原输入条件推进"),
    "Window": (None, "按窗口编号和原淡变参数改变消息窗可见性"),
    "TimeWait": (None, "等待原任务时值达门槛"),
    "BgmPlay": (None, "按原 AWB cue 播放，保留与旧曲淡变的共同关系"),
    "BgmStop": (None, "清逻辑曲目并对原活跃槽发淡出"),
    "SePlay": (None, "按原 cue、槽分配及等待旗启动音效"),
    "SeStop": (None, "停止指定音效，缺音效号可能是等待自然结束"),
    "EyeCatch": (None, "按原画层、系统素材与时间启动眼幕"),
    "EyeCatchEnd": (None, "结束原眼幕并恢复对应阶段"),
    "FadeIn": (None, "从原已有遮罩淡入并在结束时清遮罩"),
    "FadeOut": (None, "按原颜色和时值淡出，完成后仍保留原色面"),
    "InOut": (None, "将待采纳画层按原类型、规则图和时值提交"),
    "InOut_Act": (None, "按原类型和参数捕获或处理当前画面"),
    "EffectStart": (None, "开启原持续效果"),
    "EffectEnd": (None, "结束原持续效果"),
    "EffectQuake": (None, "开始原震动任务"),
    "EffectQuakeEnd": (None, "结束原震动任务"),
    "Flash": (None, "按原闪光类型和纹理处理画面"),
    "Tag": (None, "原任务标签，提供有证跳转落点"),
    "NextScene": (None, "先写本场已读，再尝试装入目标场及指定标签"),
    "End": (None, "按父栈是否为空回父或进入终局清理"),
    "MoviePlay": (None, "按原参数与运行门控启动影片"),
    "MovieStop": (None, "按原任务停止当前影片"),
    "Achievement": (None, "提交原成就号请求"),
    "GlobalFlagOperation": (None, "写对应原全局旗"),
}
EXTRA_R = {
    "literal": "text.literal", "standalone_expression": "flow.vm_expression", "terminator": "wire.physical_end",
    "op0": "flow.branch_on_false", "op3": "flow.local_jump", "op4": "flow.vm_expression",
    "op8": "flow.scene_request", "op9": "flow.return_to_parent", "op18": "text.title_arm",
    "op19": "choice.set_disabled", "op20": "text.timed_wait", "op28": "text.append_style",
    "op58": "background.cancel_motion", "op62": "effect.particle.start",
    "op72": "character.set_future_auto_tone", "op74": "character.apply_style", "op79": "character.raise_order",
    "op95": "transition.mix_table", "op96": "transition.start_effect",
    "op102": "transition.prepare_background_mix_table", "op103": "character.cross_replace",
    "op105": "character.cross_clear", "op127": "choice.revisit_prepare",
}
R_OTHER = {
    "literal": "记录原字面段；等待和正文消费沿对应原指令",
    "standalone_expression": "按原字节码求值；调用可能等候或改变原状态",
    "terminator": "物理档尾，保留原解释器收束边界",
}
GEOM_V = {"Position", "Priority", "Size", "Scale", "Base", "Color", "Alpha", "Number", "Texture",
          "SpriteNumber", "SpriteMax", "TargetPosition", "Angle", "Direction", "PositionEnd", "Center"}
TIME_V = {"Time", "Div", "Wait", "Fade", "FadeWait", "EndWait", "KeyWait", "FadeIn", "FadeOut", "Speed"}
R_EFFECT_96 = ["横条缩放翻面", "波动", "马赛克", "绕轴翻面", "绕心过场", "亮度过场", "横模糊", "移屏"]
SUBTITLE_CONTRACT = GODOT / "影片演出/影片合同-r01.json"
CONTROL_R = R.parents[1] / "control-flow/r01/control-index-r01.json"
SERVICES_R = R.parents[1] / "story-services/r01-source-eyecatch/service-index-r01.json"
R_SOURCE_RULES = {
    "op35": "按本次槽装图并登记原位图；成功与失败由原资源服务区分",
    "op44": "原中心省略取(400,300)；裁框使用该入口自己的取整",
    "op49": "按源方向改变现有位图几何，保留原文件及编号游标",
    "op50": "空中心固定(400,300)；已有任务独立维护首次画出与重复帧缓存",
    "op72": "只影响后续73装载，当前在场角色保持已有颜色",
    "op73": "装入或立即退场，原ELG锚点和所请求组别维持各自含义",
    "op76": "模式依原位置、位图尺寸及当前/备用侧计算",
    "op78": "只在同一画面组重新排列前三位置，对侧保持原层序",
    "op79": "同原画面组提升层序，必要时撤销该对象旧作业",
    "op82": "按实参区别定位、层序、透明度，未目标侧保持",
    "op90": "复制当前状态进入备用侧，保留逻辑槽顺序",
    "op91": "等待本次整幕交换任务，结束时才交接显示体",
    "op96": "实际效果类型选择原路径，可异步，等待一般在随后原91",
    "op103": "在备用侧装图或清图，经原过场完成后交替画面",
    "op105": "按原切幕设置复制并清角色，保留快进和正常分支",
    "op110": "观察同背景侧的局部任务；与整幕震动独立",
    "op112": "单条原命令含两阶段，返回原前景且各自检查跳过",
}


def fingerprint(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def rows(path):
    with path.open(encoding="utf-8-sig") as stream:
        yield from (json.loads(line) for line in stream if line.strip())


def tsv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def stable(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def write(path, data, check):
    content = data.encode("utf-8")
    digest = hashlib.sha256(content).hexdigest()
    if check:
        assert path.is_file() and fingerprint(path) == digest, path
    elif not path.is_file() or fingerprint(path) != digest:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(path.suffix + ".pending")
        temporary.write_bytes(content)
        temporary.replace(path)
    return digest


def relative(path):
    return path.relative_to(WORKSPACE).as_posix() if path.is_relative_to(WORKSPACE) else path.as_posix()


def coordinates(source, record):
    output = {"system": "PSV_CP932_BYTE" if source == "OTV" else "TOB_FILE",
              "start": record["start"], "end": record["end"], "site": record["site"]}
    if source == "OTV":
        output.update(task=record["task"], line=record["line"], end_line=record["closing_line"],
                      parent=record["parent"])
    return output


def parse_value(raw):
    fields = [field.strip() for field in raw.split(",")]
    if all(NUM.fullmatch(field) for field in fields):
        values = [float(field) if "." in field else int(field) for field in fields]
        return values[0] if len(values) == 1 else values
    return raw


def properties(records, fields=None):
    result = {}
    for row in records:
        name = row["key"]
        if (fields is None or name in fields) and name not in ("Message", "Text"):
            result.setdefault(name, parse_value(row["value"]))
    return result


def arguments_r(record):
    result = []
    for r in record.get("items", []):
        rkind = r["kind"]
        if rkind == "integer":
            result.append(r["value"])
        elif rkind == "string":
            result.append(r["text"])
        elif rkind == "empty":
            result.append(None)
        else:
            result.append({"wire_kind": rkind, "source_expression": [r["expr_start"], r["expr_end"]],
                           "opaque_wire": r["raw_hex"]})
    return result


def same_scope(source, offset, proof):
    if source == "OTV":
        return proof.get("coordinate") in {"PSV_CP932_BYTE", "PSV_BYTE"} and proof.get("offset") == offset
    return proof.get("coordinate") in {"TOB", "TOB_FILE"} and proof.get("offset") == offset


def next_operation(source, scene, record, next_file, block, parameters, table, captured_edges, control):
    start, end = record["start"], record["end"]
    pos = lambda offset: {"source": source, "scene": scene, "offset": offset} if offset is not None else None
    native = record["command"]
    refs = table.get(start, [])
    resolution = {"file_order_in_scope": pos(next_file), "source_record_end": end, "control": []}
    if source == "OTV":
        if record["parent"] == "TaskList" and native not in {"NextScene", "End", "SceneJumpDialog",
                                                             "Jump_Tag", "FlagSwitch_Tag", "MessageSwitch_Tag"}:
            resolution["control"].append({"kind": "next_root_task_after_completion", "target": pos(next_file),
                                          "requires_original_task_gate": True})
        if native in {"NextScene", "End", "SceneJumpDialog"}:
            if native == "NextScene":
                raw = parameters.get("NextScene")
                destination = [p.strip() for p in raw.split(",")] if isinstance(raw, str) else []
                resolution["control"].append({"kind": "native_scene_request", "target": {
                    "source": source, "scene": destination[0], "label": destination[1] if len(destination) > 1 else None,
                    "entry_offset": None}, "after_successful_load": True} if destination and destination[0] else {
                        "kind": "unresolved_native_scene_request", "request": raw})
            elif native == "End":
                resolution["control"].append({"kind": "parent_frame_or_empty_stack", "dynamic_target": True})
            else:
                targets = parameters
                labels = {k: targets[k] for k in ("NextTag", "JumpNextTag", "UnreadTag") if k in targets}
                resolution["control"].append({"kind": "revisit_result_gate",
                                               "targets": {k: {"label": value, "offset": block["labels"].get(value)}
                                                           for k, value in labels.items()},
                                               "unread_omitted_uses_next_tag": "UnreadTag" not in targets})
    else:
        args = parameters
        local_named = native == "op8" and len(record.get("items", [])) == 2 and record["items"][0]["tag"] == 255
        if (native in {"op0", "op3"} or local_named) and args and type(args[0]) is int:
            target = block["body_offset"] + args[0]
            edge = {"kind": "local_jump_on_false" if native == "op0" else "local_jump",
                    "relative_operand": args[0], "coordinate_base": block["body_offset"],
                    "target": pos(target), "target_is_source_boundary": target in block["offsets"],
                    "target_is_admitted": target in block["admitted"]}
            assert control and control["jump_candidate"]["raw_target"] == target, (scene, start)
            edge["evidence_scope"] = "original_static_control"
            edge["target_kind"] = control["jump_candidate"]["target_segmentation"]
            if local_named:
                edge["kind"] = "local_jump_on_true"
            resolution["control"].append(edge)
            if native == "op0":
                resolution["control"].append({"kind": "fallthrough_on_true", "target": pos(end),
                                              "target_is_admitted": end in block["admitted"]})
            elif local_named and record["condition"]["kind"] != "always":
                resolution["control"].append({"kind": "fallthrough_on_false", "target": pos(end),
                                              "target_is_admitted": end in block["admitted"]})
        elif native == "op8":
            for dest, evidence in refs:
                if dest and control and control["jump_candidate"].get("raw_target_if_loaded") is not None:
                    dest = {**dest, "offset": control["jump_candidate"]["raw_target_if_loaded"]}
                resolution["control"].append({"kind": "original_named_branch", "target": dest,
                                               "condition": evidence.get("condition"),
                                               "witness": evidence.get("source_evidence")})
            request = args[1] if len(args) > 1 else None
            label = args[2] if len(args) > 2 else None
            if not refs:
                candidate = (control or {}).get("jump_candidate", {})
                target = candidate.get("named_object")
                if target is not None and candidate.get("raw_target_if_loaded") is not None:
                    resolution["control"].append({"kind": "conditional_static_named_load", "request": request,
                                                  "after_successful_load": True,
                                                  "target": {"source": source, "scene": target + ".tob",
                                                             "offset": candidate["raw_target_if_loaded"]}})
                else:
                    resolution["control"].append({"kind": "named_request_or_parent_dispatch",
                                                  "request": request, "label": label, "target": None})
            if record.get("condition", {}).get("kind") != "always":
                resolution["control"].append({"kind": "fallthrough_if_condition_not_met", "target": pos(end),
                                              "target_is_admitted": end in block["admitted"]})
        elif native in {"op9", "terminator", "op17", "op127"}:
            resolution["control"].append({"kind": {"op9": "parent_frame_or_empty_stack", "terminator": "physical_end",
                                                   "op17": "choice_result", "op127": "revisit_result"}[native],
                                           "dynamic_target": native != "terminator"})
        elif native in {"op4", "standalone_expression"}:
            resolution["control"].append({"kind": "follow_vm_calls_and_actual_completion", "dynamic_target": True,
                                           "fallthrough_candidate": pos(end)})
        else:
            resolution["control"].append({"kind": "next_record_after_original_completion", "target": pos(end),
                                           "target_is_admitted": end in block["admitted"]})
    resolution["verified_graph_edges"] = captured_edges
    return resolution


def audio(source, native, params, assets):
    if source == "OTV" and native in {"BgmPlay", "BgmStop", "SePlay", "SeStop"}:
        ticks = params.get("Div")
        out = {"task": native, "div_ticks": ticks, "fade_ms_if_positive": ticks * 1000 // 60
               if type(ticks) is int and ticks > 0 else None, "original_wait": params.get("Wait"),
               "asset_uses": [r["use_id"] for r in assets]}
        if native.startswith("Bgm"):
            out.update(original_physical_slots=[4, 5], play_cue=params.get("BGM"),
                       old_track_only_fades=True, playback_loop_from_original_media=True)
        else:
            out.update(original_physical_slots=[6, 7], cue=params.get("SE"))
            if native == "SeStop" and params.get("Wait") == 1 and "SE" not in params:
                out["wait_for_both_existing_se_slots"] = True
        return out
    if source == "OTV" and native == "Message" and "Voice" in params:
        return {"task": native, "voice_cue": params["Voice"], "request_slot": 10,
                "prior_slots_stop_if_new_request_accepted": list(range(10, 25)),
                "gates": ["voice_group_enabled", "not_skipped_if_original_task_allows_skip"]}
    if source == "OTR" and native in {"op25", "op116", "op117", "op119", "op120", "op121", "op122", "op125"}:
        out = {"wire_order": params, "asset_uses": [r["use_id"] for r in assets]}
        if native == "op116":
            out.update(track_number=params[0] if params else None,
                       playlist=[{"use_id": r["use_id"], "key": r["asset_key"],
                                  "phase": r["role"].rsplit("_", 1)[-1]}
                                 for r in assets if r["role"] in {"bgm_number_intro", "bgm_number_loop"}],
                       blank_first_operand_is_original_control=True,
                       zero_number_requests_stop=bool(params and params[0] == 0))
        elif native == "op25":
            out["voice_request_occurs_in_original_consumer"] = True
        elif native == "op117":
            out["waits_for_original_bgm_fade_owner"] = True
        return out
    return None


def film_offset(trigger):
    if type(trigger["site"]) is int:
        return trigger["site"]
    return None


def source_media(db, keys):
    result = {}
    for source, key in sorted(keys):
        records = db.execute("SELECT name,kind,locator_json,presence,raw_sha256,record_json FROM asset "
                             "WHERE source=? AND asset_key=?", (source, key)).fetchall()
        assert len(records) == 1, (source, key, len(records))
        name, kind, locator, presence, raw_sha, blob = records[0]
        original = json.loads(blob)
        keys_to_copy = ("width", "height", "pixel_origin", "visual_sha256", "sample_rate", "channels", "codec",
                        "loop_enabled", "loops", "pcm_sha256", "samples", "source_version", "archive_version")
        evidence = {k: original[k] for k in keys_to_copy if k in original}
        binding = original.get("bindings") or {}
        evidence.update({k: binding[k] for k in ("anchor", "vorbis_loop_comments", "elg_header") if k in binding})
        result[(source, key)] = {"source": source, "asset_key": key, "name": name, "kind": kind,
                                  "presence": presence, "raw_sha256": raw_sha,
                                  "locator": json.loads(locator), "properties": evidence}
    return result


def read_markdown(source, scene, obj, indexline):
    out = [f"# {source} · {scene}", "",
           f"准入范围为 {obj['scope']['use_policy']}。{indexline['counts']['calls']} 条原记录，"
           f"{indexline['counts']['media_uses']} 个原用点。下表按原文件位置列出，可运行游标按条件与原任务完成推进。",
           "原始图幅、素材定位、调色和输入参数见同名 JSON。带候选或求值的项目须保留其条件。", ""]
    if not obj["calls"]:
        out += ["该场没有获准扩入的原记录。保持下表关联条件和公开范围，进入需读实际原控制。",
                ""]
    for item in obj["control_contracts"]:
        payload = item["data"]
        endpoint = payload.get("exit") or payload.get("trigger")
        if isinstance(endpoint, dict):
            out.append(f"- {item['type']} · {endpoint.get('resolver') or endpoint.get('id') or endpoint.get('site')}")
    out.extend(["", "## 原位置", "",
                "| 坐标 | 原操作 | 参数、条件与原素材 | 后续或待判 |",
                "| --- | --- | --- | --- |"])

    def cell(s, limit=1000):
        return str(s).replace("\r", " ").replace("\n", " ").replace("|", "｜")[:limit]

    for call in obj["calls"]:
        c, op, cond = call["coordinate"], call["operation"], call["condition"]
        prm = call["parameters"]
        if source == "OTV":
            clean = {k: v for k, v in prm["values"].items()
                     if k not in {"Tasktype", "SceneName", "TaskMax"}}
            for child in prm["members"]:
                clean[child["name"]] = child["values"]
            param_text = "；".join(f"{k}={v}" for k, v in clean.items())
            cond_text = c.get("parent") or "文件结构"
        else:
            param_text = ", ".join(str(v) if not isinstance(v, dict) else "原表达式" for v in prm["values"])
            guard = cond.get("native") or {}
            cond_text = {"always": "无条件字段", "expression": "须原表达式求值", "array": "读数组原条件"}.get(
                guard.get("kind"), guard.get("kind") or "原结构")
        params_and_condition = f"{cond_text}。{param_text}" if param_text else cond_text
        uses = [f"{r['source']}:{r['name'] or r['role']}" for r in call["resources"] if r["asset_key"]]
        if uses:
            params_and_condition += "。素材 " + "，".join(dict.fromkeys(uses))
        if call["line_ref"]:
            params_and_condition += f"。正文序号 {call['line_ref']['seq']}"
        next_parts = []
        for link in call["next"]["control"]:
            target = link.get("target")
            request = link.get("request")
            if isinstance(target, dict) and target.get("offset") is not None:
                next_parts.append(f"{target['scene']}@{target['offset']}")
            elif isinstance(target, dict) and target.get("scene"):
                next_parts.append(str(target["scene"]))
            elif request:
                next_parts.append(f"原请求 {request}")
        if call["next"]["file_order_in_scope"]:
            next_parts.append(f"文件后位 {call['next']['file_order_in_scope']['offset']}")
        next_parts.extend(item["label"] for item in call["unresolved"])
        out.append("| " + " | ".join(cell(s) for s in (
            f"{c['start']} · {c.get('task', c['site'])}", f"{op['native']} · {op['summary']}",
            params_and_condition, "。".join(dict.fromkeys(next_parts)) or "依原结束条件")) + " |")
    if obj["unplaced_resources"]:
        out += ["", "## 未直接定位的原用点", ""]
        out += [f"- {r['use_id']} · {r['role']} · {r['site']}" for r in obj["unplaced_resources"]]
    if obj["system_references"]:
        out += ["", "## 系统与跨场依赖", ""]
        out += [f"- {row['id']} · {row['class']}" for row in obj["system_references"]]
    return "\n".join(out) + "\n"


class SourceProjection:
    def __init__(self):
        self.inputs = {}
        self.ops = defaultdict(dict)
        self.anchors = defaultdict(list)
        self.scope = defaultdict(dict)
        self.evidence_paths = defaultdict(dict)

    def pin(self, path):
        self.inputs[relative(path)] = fingerprint(path)

    def profiles(self):
        vfamilies = V / "source-semantics-ledger-r01/family-evidence.json"
        handbook = V / "source-full-handbook-r05/OTV-原作演出用法.md"
        audio_doc = V / "source-audio-full-otv-r02/DELIVERY.md"
        rv = R / "record-families.tsv"
        evidence = R / "evidence-links.tsv"
        for path in (vfamilies, handbook, audio_doc, rv, evidence, R / "case-families.json",
                     R / "GAPS.md", R / "SYSTEM.md", V / "source-semantics-ledger-r02/差量原证.json"):
            self.pin(path)
        for family, group in read(vfamilies)["families"].items():
            for name, info in group.get("commands", {}).items():
                self.ops["OTV"].setdefault(name, {"family": family, "claim": info,
                    "evidence": relative(vfamilies), "handbook": relative(handbook)})
        for name in ("StartUp", "LoadTexture", "TaskList"):
            self.ops["OTV"].setdefault(name, {"family": "script_structure", "claim": "original_cp932_structure",
                                              "evidence": relative(vfamilies), "handbook": relative(handbook)})
        r_evidence = {row["key"]: (row["label"], row["path"]) for row in tsv(evidence)}
        lookup = R / "record-lookup.py"
        self.pin(lookup)
        lookup_tree = ast.parse(lookup.read_text(encoding="utf-8-sig"))
        inline = next(node.value for node in lookup_tree.body if isinstance(node, ast.Assign)
                      and any(isinstance(target, ast.Name) and target.id == "LINKS" for target in node.targets))
        r_evidence.update(ast.literal_eval(inline))
        for record in tsv(rv):
            label, proof = r_evidence[record["evidence"]]
            self.ops["OTR"]["op" + record["op"]] = {
                **record, "evidence_path": relative((R / proof).resolve()),
                "evidence_label": label, "handbook": relative(R / "README.md"),
            }
        for name in R_OTHER:
            self.ops["OTR"][name] = {"family": "TOB byte partition",
                                     "claim": "original_partition", "handbook": relative(R / "SYSTEM.md")}

    def manifest(self):
        path = SCOPE / "场景.jsonl"
        for row in rows(path):
            if row["source"] in SOURCES:
                self.scope[row["source"]][row["scene"]] = row
        self.pin(path)
        self.pin(SCOPE / "用点.jsonl")
        for path in (G05 / "逐场索引.jsonl", G05 / "宿主指令.jsonl", G05 / "README.md",
                     SUBTITLE_CONTRACT, FLOW / "连接证据.jsonl", INDEX, CONTROL_R, SERVICES_R):
            self.pin(path)
        control = read(CONTROL_R)
        services = read(SERVICES_R)
        assert control["exe_sha256"] == services["original_exe_sha256"]
        self.r_control = {(r["scene"], r["pc"]): r for r in control["examples_and_structural_candidates"]}
        self.r_system_modules = {row["name"]: row for row in control["system_containers"]}
        self.r_system_calls = defaultdict(list)
        for link in services["tob_sites"]:
            origin = link["origin"]
            self.r_system_calls[(origin["scene"], origin["source_pc"])].append(link)
        self.r_child_calls = services["sob_sites"]
        self.scope_sites = defaultdict(list)
        for row in rows(SCOPE / "用点.jsonl"):
            if row["source"] in SOURCES and row["status"] == "selected":
                self.scope_sites[(row["source"], row["scene"])].append(row)
        for name in ("宿主终点.jsonl", "R终章宿主终点.jsonl"):
            p = G05 / name
            self.pin(p)
            for row in rows(p):
                if row["source"] in SOURCES:
                    self.anchors[(row["source"], row["scene"])].append({"type": "g05_exit", "data": row,
                                                                         "evidence": relative(p)})
        for name in ("OTR亚衣后段控制.jsonl", "OTR亚衣两支回接.jsonl", "R公共闭幕对位.jsonl",
                     "OTR亚衣公共原位.jsonl", "OTR亚衣产品叠加.jsonl"):
            p = FLOW / name
            self.pin(p)
            for row in rows(p):
                if row["source"] in SOURCES:
                    self.anchors[(row["source"], row["scene"])].append({"type": "source_control_projection",
                                                                        "data": row, "evidence": relative(p)})
                else:
                    for source in SOURCES:
                        if source in stable(row):
                            self.anchors[(row["source"], row["scene"])].append(
                                {"type": "cross_source_projection_reference", "data": row, "evidence": relative(p)})
        for identifier, entry in read(SUBTITLE_CONTRACT)["entries"].items():
            trigger = entry["trigger"]
            if trigger["source"] in SOURCES:
                self.anchors[(trigger["source"], trigger["scene"])].append({
                    "type": "film_contract", "id": identifier, "data": entry, "evidence": relative(SUBTITLE_CONTRACT)})

    def stage_call(self, source, scene, raw, block, hosts, record_uses, successors, graph, films, table, content):
        start = raw["start"]
        native = raw["command"]
        host = hosts.get(start)
        stem = Path(scene).stem
        native_control = self.r_control.get((stem, start)) if source == "OTR" else None
        service_position = self.r_system_calls.get((stem, start), []) if source == "OTR" else []
        if native_control:
            assert native_control["raw_sha256"] == raw["raw_sha256"], (scene, start)
        profile = self.ops[source].get(native)
        cond = {"native": raw.get("condition"), "parent_task_list": raw.get("parent"),
                "host_gate": host["step"].get("when") if host else None}
        if source == "OTV":
            values = properties(raw["properties"])
            members = [{"name": child["name"], "range": [child["start"], child["end"]],
                        "sha256": hashlib.sha256(content[child["start"]:child["end"]]).hexdigest(),
                        "values": properties(child["properties"])} for child in raw["children"]]
            provisional, summary = NAMES_V.get(native, (None, "保留原任务参数，动作含义待查"))
            geometry = {"native_stage_reference": [1280, 720], "frame_space": "PSV_original_task_units",
                        "original_fields": properties(raw["properties"], GEOM_V),
                        "parallel_members": [{"name": m["name"], "range": m["range"],
                                              "original_fields": {k: v for k, v in m["values"].items() if k in GEOM_V}}
                                             for m in members]}
            timing = {"original_fields": properties(raw["properties"], TIME_V),
                      "host_wait": host["step"]["wait"] if host else None}
            params = {"values": values, "members": members}
        else:
            values = arguments_r(raw)
            summary = profile.get("note") if profile and "note" in profile else R_OTHER.get(native, "待查原 opcode")
            provisional = EXTRA_R.get(native)
            if native == "op8" and raw["items"][0]["tag"] == 255:
                provisional = "flow.local_jump_if"
                summary = "原条件为真时在当前 TOB 跳转；为假则按原记录结束位续读"
            params = {"values": values, "wire_record": raw.get("items", []), "expression": raw.get("expression")}
            geometry = {"native_stage_reference": [800, 600], "frame_space": "R_original_stage_units",
                        "decode_from_native_order": True}
            if native in R_SOURCE_RULES:
                geometry["original_state_binding"] = R_SOURCE_RULES[native]
            timing = {"host_wait": host["step"]["wait"] if host else None,
                      "wire_argument_order_and_units_preserved": True}
            if native == "op96" and values and type(values[0]) is int and 0 <= values[0] < len(R_EFFECT_96):
                timing["selector"] = {"value": values[0], "behavior": R_EFFECT_96[values[0]]}
                if len(values) > 1 and type(values[1]) is int:
                    timing["duration_ms"] = values[1] or 1000
        operation = host["step"]["command"] if host else provisional
        family = (profile.get("family") if profile else None) or "unclassified"
        status = "unknown_operation" if not operation else (
            "host_registration_required" if host and host["status"] == "selected" else
            "conditional_host_candidate" if host else
            "structural" if (native in {"literal", "terminator", "StartUp", "LoadTexture", "TaskList"}) else
            "source_semantics_preserved")
        unresolved = []
        if status in {"unknown_operation", "conditional_host_candidate"}:
            unresolved.append({"id": status, "label": "等待源条件或宿主消费核验"})
        if source == "OTR" and native in {"op4", "standalone_expression"}:
            vm = ((native_control or {}).get("effect_vm") or (native_control or {}).get("standalone_vm") or {})
            if not vm or vm.get("decoded_native_calls") or vm.get("vm_jz"):
                unresolved.append({"id": "vm_result_depends_on_state", "label": "原 VM 调用、分支和返回依现场状态"})
        if service_position:
            unresolved.append({"id": "native_child_result_depends_on_state", "label": "依原子服务的真实返回与父帧状态"})
        if source == "OTV" and native == "Message" and "line_ref" not in raw:
            unresolved.append({"id": "missing_body_alignment", "label": "正文缺精确对位"})
        if any(r["status"] in {"missing", "unresolved", "ambiguous"} for r in record_uses):
            unresolved.append({"id": "asset_request_unresolved", "label": "原素材请求未同版定位"})
        if source == "OTV" and raw.get("unknown_lines"):
            unresolved.append({"id": "unknown_source_fields", "label": "未知字段保留原载荷"})
        nextp = next_operation(source, scene, raw, successors, block, values, table, graph, native_control)
        if any(edge["kind"] == "named_request_or_parent_dispatch" for edge in nextp["control"]):
            unresolved.append({"id": "named_destination_not_verified", "label": "原命名请求的实际入点待解析"})
        if any(edge.get("target_is_source_boundary") is False for edge in nextp["control"]):
            unresolved.append({"id": "native_branch_target_not_boundary", "label": "原位移未落在已证原记录边界"})
        if source == "OTV" and native in {"FadeOut", "Window", "InOut", "InOut_Act"}:
            timing["completion"] = "original_task_state_not_wall_clock"
        digest = hashlib.sha256(content[start:raw["end"]]).hexdigest()
        assert "raw_sha256" not in raw or raw["raw_sha256"] == digest, (source, scene, start)
        return {"source": source, "scene": scene, "coordinate": {**coordinates(source, raw), "sha256": digest},
                "operation": {"native": native, "command": operation, "family": family,
                              "summary": summary, "status": status},
                "condition": cond, "parameters": params, "geometry": geometry, "timing": timing,
                "resources": record_uses, "audio": audio(source, native, values, record_uses),
                "line_ref": raw.get("line_ref") or (raw.get("body_slot") or {}).get("line_ref"),
                "next": nextp, "unresolved": unresolved, "film_contracts": films,
                "host_dispatch": host, "original_control_decoding": native_control,
                "system_service_calls": service_position, "original": raw}

    def build(self, check):
        self.profiles()
        self.manifest()
        all_index = [entry for entry in rows(G05 / "逐场索引.jsonl") if entry["source"] in SOURCES]
        assert len(all_index) == 90
        byscene = {src: {i["scene"] for i in all_index if i["source"] == src} for src in SOURCES}
        for src in SOURCES:
            assert byscene[src] == {scene for scene, row in self.scope[src].items() if row["status"] == "selected"}, src
        hosts = defaultdict(dict)
        for row in rows(G05 / "宿主指令.jsonl"):
            if row["source"] in SOURCES:
                identity = row["source"], row["scene"]
                assert row["order"] not in hosts[identity], row["order"]
                hosts[identity][row["order"]] = row
        graph = defaultdict(list)
        inbound = defaultdict(list)
        for row in rows(FLOW / "连接证据.jsonl"):
            a, b = row["from"], row["to"]
            graph[a].append(row)
            inbound[b].append(row)
        source_docs = defaultdict(list)
        summaries = defaultdict(Counter)
        media_ids = defaultdict(set)
        for ref in all_index:
            source, scene = ref["source"], ref["scene"]
            path = G05 / ref["path"]
            self.pin(path)
            assert self.inputs[relative(path)] == ref["sha256"], (source, scene)
            obj = read(path)
            raw = obj["original"]
            binary = RAW_ROOTS[source] / scene
            content = binary.read_bytes()
            assert hashlib.sha256(content).hexdigest() == ref["source_sha256"], binary
            self.inputs[relative(binary)] = ref["source_sha256"]
            record_uses = {row["use_id"]: row for row in obj["resource_uses"]}
            media_ids[source].update((r["source"], r["asset_key"]) for r in record_uses.values() if r["asset_key"])
            instance_key = source, scene
            allowed = self.scope_sites[instance_key]
            if obj["scope"]["use_policy"] == "site_only":
                assert sorted(r["offset"] for r in allowed) == sorted(
                    r["offset"] for r in (obj["approved_sites"] or [])), instance_key
                extra = {2110, 2140} if instance_key == ("OTR", "s03c_01d2.tob") else set()
                assert {r["start"] for r in raw} == {r["offset"] for r in allowed} | extra
            r_positions = [item["start"] for item in raw]
            assert len(r_positions) == len(set(r_positions)) == ref["native_records"]
            assert set(hosts[instance_key]) <= set(r_positions)
            partitions = {}
            if source == "OTR":
                part = BUNDLES / Path(scene).stem / "partition.json"
                self.pin(part)
                partitions = read(part)
                assert partitions["source_sha256"] == ref["source_sha256"]
                assert partitions["coverage_ok"], part
            block = {"body_offset": partitions.get("body_offset"), "admitted": set(r_positions),
                     "offsets": {r["start"] for r in partitions.get("segments", [])}, "labels": {}}
            for r in raw:
                if r["command"] == "Tag":
                    fields = properties(r["properties"])
                    if "Name" in fields:
                        block["labels"].setdefault(fields["Name"], r["start"])
            table = defaultdict(list)
            for row in (obj["control_links"].get("reviewed_native_named_edges") or []):
                dst = row["target"]
                table[row["start"]].append(({"source": source, "scene": dst} if dst else None, row))
            relevant = graph[f"{source}:{scene}"]
            contracts = self.anchors[instance_key]
            calls = []
            for i, record in enumerate(raw):
                start = record["start"]
                media = [record_uses[u] for u in record["use_ids"]]
                films = [item["id"] for item in contracts if item["type"] == "film_contract"
                         and (film_offset(item["data"]["trigger"]) == start
                              or (source == "OTV" and item["data"]["trigger"]["site"] == record["task"]))]
                controls = [row for row in relevant if same_scope(source, start, row["source_anchor"])]
                successors = r_positions[i + 1] if i < len(raw) - 1 else None
                assert 0 <= start < record["end"] <= len(content), (source, scene, start)
                calls.append(self.stage_call(source, scene, record, block, hosts[instance_key],
                                             media, successors, controls, films, table, content))
            sections = {"direct_original_request": 0, "conditional_original_use": 0, "dynamic_no_exact_key": 0}
            for row in record_uses.values():
                if not row["asset_key"]:
                    sections["dynamic_no_exact_key"] += 1
                elif row["status"] == "direct":
                    sections["direct_original_request"] += 1
                else:
                    sections["conditional_original_use"] += 1
            counts = {"calls": len(calls), "media_uses": len(record_uses), "body_matches": ref["body_refs"],
                      "unplaced_uses": len(obj["unplaced_use_ids"]), "host_rows": len(hosts[instance_key]),
                      "calls_with_unresolved": sum(bool(row["unresolved"]) for row in calls),
                      "native_group_members": sum(len(row["parameters"].get("members", [])) for row in calls),
                      "native_system_child_requests": sum(len(row["system_service_calls"]) for row in calls),
                      "local_control_edges": sum(edge["kind"].startswith(("local_jump", "fallthrough"))
                                                 for row in calls for edge in row["next"]["control"]),
                      "bgm_positions": sum(row["operation"]["native"] in {
                          "BgmPlay", "BgmStop", "op116", "op117"} for row in calls), **sections}
            explicit_system = {
                r["asset_key"] for r in record_uses.values() if r["asset_key"]
                and any(name in r["asset_key"].casefold() for name in ("systemdata.", "sys.lpk", "systemse."))
            }
            references = [{"id": k, "class": "exact_system_media"} for k in sorted(explicit_system)]
            for call in calls:
                for link in call["system_service_calls"]:
                    child = link["literal_child"]
                    references.append({"id": child, "class": "original_named_system_request",
                                       "origin": link["origin"],
                                       "system_module": self.r_system_modules.get(child.lower() + ".sob")})
            for row in relevant:
                if row["kind"] in {"service", "call", "return"} or (row["to"] or "").startswith(("OT:", "OTA:")):
                    references.append({"id": row["edge_id"], "class": row["kind"]})
            doc = {"schema": "original-presentation-scene/1", "release": RELEASE, "source": source, "scene": scene,
                   "scope": obj["scope"], "approved_sites": allowed, "source_manifest": obj["source_manifest"],
                   "entry": obj["entry"], "body_alignment": obj["text_source"], "calls": calls,
                   "control_contracts": contracts, "original_control_links": obj["control_links"],
                   "graph": {"out": relevant, "in": inbound[f"{source}:{scene}"]},
                   "unplaced_resources": [record_uses[u] for u in obj["unplaced_use_ids"]],
                   "decode_diagnostics": obj["decode_diagnostics"], "system_references": references,
                   "original_scene_reference": {"path": relative(path), "sha256": ref["sha256"],
                                                "source_path": relative(binary)}}
            indexline = {"source": source, "scene": scene, "use_policy": ref["use_policy"],
                         "path": f"场景/{scene}.json", "readme": f"场景/{scene}.md", "counts": counts}
            indexline["sha256"] = write(ROOT / source / indexline["path"], stable(doc) + "\n", check)
            indexline["readme_sha256"] = write(ROOT / source / indexline["readme"],
                                              read_markdown(source, scene, doc, indexline), check)
            source_docs[source].append(indexline)
            summaries[source].update(counts)
            summaries[source]["scenes"] += 1
            summaries[source]["site_only_scenes"] += (ref["use_policy"] == "site_only")
            summaries[source]["zero_admitted_records"] += not raw
            for row in calls:
                summaries[source]["status/" + row["operation"]["status"]] += 1
                for unresolved in row["unresolved"]:
                    summaries[source]["unresolved/" + unresolved["id"]] += 1
        connection = sqlite3.connect(INDEX.as_uri() + "?mode=ro", uri=True)
        try:
            for source in SOURCES:
                collection = source_docs[source]
                keys = source_media(connection, media_ids[source])
                outside = [{"source": s, "scene": scene, **entry}
                           for (s, scene), data in self.anchors.items() if (s == source and scene not in byscene[source])
                           or (s not in SOURCES and any(source in stable(r["data"]) for r in data))
                           for entry in data]
                outputs = {
                    "逐场索引.jsonl": "".join(stable(row) + "\n" for row in collection),
                    "资源身份.jsonl": "".join(stable(row) + "\n" for row in keys.values()),
                    "语义.json": stable(self.ops[source]) + "\n",
                    "边界参考.jsonl": "".join(stable(row) + "\n" for row in outside),
                }
                if source == "OTR":
                    outputs["原系统服务.json"] = stable({
                        "source": source, "origin": relative(SERVICES_R),
                        "scope": "dependency_reference_only_principal_scope_is_逐场索引",
                        "modules": self.r_system_modules, "original_nested_calls": self.r_child_calls,
                    }) + "\n"
                pins = {name: write(ROOT / source / name, content, check) for name, content in outputs.items()}
                report = {"schema": "original-presentation-index/1", "source": source, "release": RELEASE,
                          "counts": summaries[source], "asset_identities": len(keys), "outside_contracts": len(outside),
                          "outputs_sha256": pins, "inputs_sha256": self.inputs,
                          "validation_ceiling": "original_static_and_named_control_samples_no_godot_runtime_claim"}
                write(ROOT / source / "摘要.json", stable(report) + "\n", check)
                print(source, stable(report["counts"]), flush=True)
        finally:
            connection.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="recompute both packages without writing their files")
    SourceProjection().build(parser.parse_args().check)
