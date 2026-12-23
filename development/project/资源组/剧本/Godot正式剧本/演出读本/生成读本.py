"""Render the project's submitted Chinese script and the authorized execution references for offline reading."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from html import escape
import json
import os
from pathlib import Path
import re
import sqlite3
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
FORMAL = HERE.parent
TEXT_ROOT = FORMAL.parent
RESOURCE = TEXT_ROOT.parent
WORKSPACE = RESOURCE.parents[2]
SCOPE = RESOURCE / "游戏资源库/收录范围"
FLOW = FORMAL / "流程图"
EXEC = FORMAL / "执行稿"
ORIGINAL_INDEX = FORMAL / "原作演出/OTV和OTR和NP/逐场索引.jsonl"
LEGACY_EVIDENCE = FORMAL / "原作演出/OT和OTA"
CHAPTER_OPENING_BGM = LEGACY_EVIDENCE / "OT第一章BGM勘误/原证-r01.json"
CHAPTER_OPENING_SCENE = "OT:s01_01a.sob"
BGM_CORRECTION_ANCHOR = "opening-bgm-correction"
OT_PERFORMANCE = FORMAL / "逐场演出/OT"
ASSET_INDEX = WORKSPACE / "工具/五源素材索引/asset-index.sqlite3"
VERSION = "20261127-G03/readbook-r03"
SOURCES = {"OT": "本篇", "OTA": "AfterStory", "OTR": "R 版", "OTV": "PSV", "NP": "涅布＊普拉斯"}
SOURCE_ROLES = {"mainline": "本篇或全篇来源", "exclusive": "独有剧情", "required_connection": "必要接续"}
BLOCK_REASONS = {
    "missing_translation": "该原位包含应显示的记录，现有稿的中文栏缺数据。",
    "body_not_linked": "当前执行稿尚未把这个原场与可用的正文定位对接。",
    "control_not_linked": "当前执行稿尚未登记可验证的场尾控制，因而无法确定后继。",
}
EDGE_KINDS = {"call": "调用", "return": "返回", "choice": "选择", "jump": "跳转",
              "branch": "分支", "seam": "接缝", "end": "结束", "unresolved": "待证后继"}
EDGE_GRADES = {
    "source_candidate": "原作连接候选，须核运行条件",
    "source_static": "原作静态控制证据",
    "source_case": "原作条件例证",
    "existing_project_model": "现有工程配对记录",
    "target_sample": "目标端受控样本",
    "splice_candidate": "候选接缝，须核组合运行条件",
}
USE_ROLES = {
    "bgm_intro": "背景音乐开头", "bgm_loop": "背景音乐循环段", "bgm_number_intro": "编号曲目的开头",
    "bgm_number_loop": "编号曲目的循环段", "dialogue_voice": "对白语音", "voice-play": "语音请求",
    "eye-mode0-halves": "过场画面（整图上下两条取样）", "fade-color": "按原颜色生成渐变遮罩",
    "ordinary_chapter_date_card": "普通章节入口日期卡",
}
USE_STATUS = {"direct": "直接引用", "conditional": "满足条件时使用", "indirect": "间接解析",
              "dynamic": "运行时生成或解析", "missing": "原键尚缺实物"}
OBSERVATIONS = {"bg": "背景或覆盖图引用", "se": "音效引用", "chr_add": "立绘原名引用",
                "chr_expr": "立绘差分原名引用", "other": "控制或素材声明", "skip": "缺正文锚点"}
NATIVE_COMMANDS = {"Window": "更新文字窗可见状态", "EyeCatch": "进入过场画面", "FadeIn": "执行淡入",
                   "FadeOut": "执行淡出", "Wait": "等待原条件", "TaskStop": "停止指定并行任务",
                   "TaskEnd": "结束指定任务", "SceneJump": "请求换场", "BgmStop": "停止背景音乐"}
RESOLVERS = {
    "ot.three_route_close": "沿用进入本场时保存的判定。按原写序登记完成位，然后依该判定换场或交回上层。",
    "ot.scene_return": "登记场完成并清理对应声音，再按原入口模式交回控制。",
    "ot.credits_then_jump": "判断片尾子场的入口条件，并在原父场恢复点决定后继。",
    "ot.write_then_jump": "通过原对白门槛后，按原顺序写入状态并请求换场。",
    "ot.original_guard_slice": "先运行原场内的入口判定，再在场尾用保存的结果选择后继。以下原证样本说明哪些状态可走到哪些场。",
    "ot.plan_choice": "等玩家选择。选项开放和选定后的去向继续受原屏幕条件及场内状态约束。",
    "otr.ai_choice_01d": "沿用 OT 正常到达文字等待的前史，在已定位的 R 接点进入亚衣选择。根据原选择结果继续对应分支。",
    "otv.misaki_next": "按原片段的退出控制登记已读，并等待对应的影片完成派发后再载入后继。",
    "otv.misaki_empty_stack_end": "在原返回栈为空的分支收口。已读写回、清理和需等待的系统保存按原条件办理。",
    "otv.j2_donor_tail": "核对 OT 正文已正常完成且属于原场同一世代，然后按明日香分值门槛接入 PSV 尾段。",
    "np.title.work_select": "按原标题选作菜单确定入口。取消时保留标题，进入其他作品时交回其原控制。",
    "ot.opening_movie": "正常新开局先运行原动画，再按设备和用户设置处理 OP1。要等影片实际结束或出现原规则允许的收口，才能恢复开篇并进入下一场。",
    "ota.control_at": "沿当前原游标查控制。选项写入、条件落空时的顺读和跳转后的原入口都按固定原位置处理。",
    "ota.return_at": "按原脚本返回位置与入口方式交回父场。该处保存原结束标志和返回模式。",
    "ota.open_entry": "按原菜单页、项和原开关选择入口，装入后从实际原偏移继续。",
    "otr.ai_rejoin_ot_shared_after_native": "先取得 R 版原具名装入回执并保留继承状态，再用对齐的 OT 共享正文继续。",
    "otv.j2_handoff_or_ot_return": "在 OT 正文等待完成后判断所捕获的分值和同世代移交状态。符合条件接入 PSV 尾段，另保留原 OT 普通回收路径。",
    "otr.ai_01d_handoff_or_ot_continue": "等待 OT 的原正常文字门与父画音移交。R 前史与选择状态成立时接入亚衣分支，否则按记录的 OT 普通尾继续。",
    "np.scnrslct.return_to_title": "按原选作的等待结果和返回点结束子调用，保留调用帧并在标题脚本中的指定文件位置恢复。",
    "otr.ai_04b_at_normal_wait": "在 OT 正常文字等待完成后判断接缝。通过门槛时执行 R 限定片段，保留 OT 的普通续读入口。",
    "otr.ai_04b1_tail_or_ot_original": "按本次 R 限定片段是否已启用、原 R 尾是否实际完成，选择 R 接续或 OT 原后继。",
    "otr.ai_06j1_or_ot_original": "按正文前捕获的本次 R 菜单选择和真实具名装入回执决定是否接入 R，保留原 OT 的状态分派。",
    "otr.ai_04b_dispatch": "读取 R 原分支状态，在限定原区间完成实际分派。",
    "otr.ai_04b1_canonical_slice": "从 R 限定原入口处理准入动作，读取对齐的 OT 共享正文，并保留 R 的续接状态。",
    "otr.ai_04c_canonical_body": "保留 R 的原入口和后续状态，正文从对齐的 OT 共享段继续。",
    "otr.ai_19a_after_sr05": "按原场次序完成 SR05 及本段先行记录，保留当前调用帧，由具名装入进入后继原位。",
    "otr.ai_20a_named_continuation": "到达有证的原具名装入指令后，同一调用帧从目标场指定游标继续。",
    "otr.ai_23a_coda_branch": "到达指定场尾原位后依原条件分派，要进尾声时从其指定原游标开始，并保留调用帧。",
    "otr.ai_24_source_frame_return": "按原场尾条件完成当前源调用。状态与父场恢复位置以原返回合同为准。",
}
CONDITIONS = {
    "Chapter entry proceeds, _CallEx first argument is nonzero and ordinary date branch is selected":
        "进入章节，_CallEx 首参非零，且控制器选择普通日期卡分支。",
    "record_reached; pending_voice_consumed_by_dialogue_and_voice_gates":
        "到达此记录，语音先登记为待播，由后续对白在语音门控允许时消费。",
}
PARAM_NAMES = {
    "x": "水平位置", "y": "垂直位置", "z": "层序", "width": "宽", "height": "高",
    "scale": "缩放", "scale_x": "水平缩放", "scale_y": "垂直缩放", "zoom": "镜头缩放",
    "alpha": "不透明度原值", "opacity": "不透明度原值", "layer": "图层", "slot": "槽位",
    "position": "位置", "anchor": "锚点", "rect": "矩形", "crop": "裁框",
    "duration": "时间原值（单位依证据）", "duration_ms": "时长（毫秒）", "fade_ms": "渐变（毫秒）",
    "delay_ms": "延迟（毫秒）", "ease": "缓动", "easing": "缓动", "loop": "循环",
    "channel": "声道", "volume": "音量原值", "pan": "声像原值", "from": "起点", "to": "终点",
    "effect": "效果", "style": "样式", "track": "曲目", "name": "原名", "path": "原路径",
    "retention": "保留规则", "side": "侧别", "short_description": "说明",
    "source_callee": "原调用地址", "source_group": "原图组", "source_role": "原用途",
    "source_opcode": "原操作字", "source_flag": "原标志位", "source_wait_flag": "原等待标志位",
    "scope": "提交阶段",
    "canvas": "画布宽高", "asset_size": "素材宽高", "fit": "画布适配", "family": "立绘族",
    "operation": "原操作", "all": "作用于全部", "direction": "方向", "mode": "演出模式",
    "declared_duration_ms": "记录声明时长（毫秒）", "phase_ms": "各阶段时长（毫秒）",
    "basis": "选择依据", "if_background_blank": "仅在进入时背景为空才设置",
    "keep_across_scenes": "可跨场保留", "restart_same": "同曲重播", "suppress_on_skip": "跳过时略过",
    "native_parameters": "原图层与时间参数", "resources": "原位素材候选", "frame_unit": "原计帧单位",
    "native_parallel_group": "原并行组", "parallel_group_dispatch": "原并行动作发起条件",
    "latch_at_entry": "进入时保存的判定", "write_in_order": "状态写入次序",
    "dispatch_if_latch": "使用入口判定选择后继", "otherwise_return": "其余情形交回上层",
    "source_requirement": "原控制要求", "original_gate": "原触发门槛", "child": "子场",
    "parent_resume": "父场继续的原位置", "scene_done": "场完成项", "original_sound_stop": "原声音退场",
    "variants": "按原入口分型", "condition": "原控制条件",
}
COMMANDS = {
    "show_background": "显示背景", "background_show": "显示背景", "set_background": "切换背景",
    "hide_background": "撤下背景", "show_portrait": "立绘入场", "portrait_show": "立绘入场",
    "show_sprite": "显示图层", "hide_portrait": "立绘退场", "portrait_hide": "立绘退场",
    "hide_sprite": "隐藏图层", "remove_sprite": "移除图层", "move_sprite": "移动图层",
    "sprite_move": "移动图层", "portrait_move": "移动立绘", "replace_portrait": "替换立绘",
    "set_expression": "替换表情", "set_layout": "设置布局", "camera": "调整镜头",
    "camera_move": "移动镜头", "camera_zoom": "调整镜头缩放", "layout": "调整布局",
    "show_cg": "显示事件图", "show_cutin": "显示切入画面", "transition": "执行转场",
    "fade": "执行渐变", "fade_in": "淡入", "fade_out": "淡出",
    "play_bgm": "播放背景音乐", "bgm_play": "播放背景音乐", "stop_bgm": "停止背景音乐",
    "bgm_stop": "停止背景音乐", "play_se": "触发音效", "se_play": "触发音效",
    "stop_se": "停止音效", "play_voice": "播放语音", "stop_voice": "停止语音",
    "play_movie": "播放影片", "stop_movie": "停止影片", "wait": "等待", "input": "等待输入",
    "background.prepare": "登记待用的背景或覆盖图", "transition.cross": "启动交叉渐变",
    "transition.wait": "等待当前转场完成", "timer.wait": "等待计时条件",
    "stage.background": "设置背景画面", "stage.sprite_show": "显示立绘",
    "stage.sprite_remove": "移除立绘", "stage.sprite_move": "移动立绘",
    "stage.sprite_place": "摆放立绘", "stage.sprite_z": "调整立绘层序", "stage.fade": "执行画面淡变",
    "audio.bgm_play": "播放背景音乐", "audio.bgm_stop": "停止背景音乐",
    "audio.se_play": "触发音效", "audio.se_stop": "停止音效",
}
NATIVE_TYPED = {
    "achievement.request": "请求原成就登记",
    "audio.bgm.fade_wait": "等待背景音乐淡变",
    "audio.bgm.request": "请求背景音乐",
    "audio.bgm.start": "开始播放背景音乐",
    "audio.bgm.stop": "停止背景音乐",
    "audio.se.fade_stop": "淡出并停止音效",
    "audio.se.request": "请求音效",
    "audio.se.start": "开始播放音效",
    "audio.se.stop": "停止音效",
    "audio.se.stop_lane": "停止指定音效声道",
    "audio.se.wait_lane": "等待指定音效声道",
    "audio.voice.start": "启动语音",
    "background.clear": "撤去背景",
    "background.crop": "设置背景裁框",
    "background.draw": "绘入背景",
    "background.move_sequence": "设置背景移动序列",
    "background.place": "摆放背景",
    "background.set_style": "设置背景的显示方式",
    "background.show": "显示背景",
    "background.wait_motion": "等待背景动作",
    "background.wave": "启动背景波动",
    "background.zoom_sequence": "设置背景缩放序列",
    "character.animate": "启动立绘动画",
    "character.clear": "撤下立绘",
    "character.draw": "绘入立绘",
    "character.finish_animation": "结束立绘动画",
    "character.load_or_clear": "依据原参数装入或清除立绘",
    "character.move": "移动立绘",
    "character.place": "设置立绘位置",
    "character.place_or_opacity": "设置立绘位置或透明度",
    "character.prepare": "准备立绘素材",
    "character.show": "显示立绘",
    "character.wait_motion": "等待立绘动作",
    "choice.await_result": "等待选择结果",
    "choice.prompt": "显示选择提示",
    "choice.queue": "登记选择项",
    "effect.film.draw": "绘制影片画面层",
    "effect.flash": "触发闪现效果",
    "effect.flash_two_phase": "触发两段式闪现",
    "effect.haze.start": "启动雾化效果",
    "effect.quake.start": "启动震动",
    "effect.quake.stop": "停止震动",
    "effect.screen_quake.start": "启动全屏震动",
    "effect.slot_quake.start": "启动指定槽位震动",
    "effect.slot_quake.stop": "停止指定槽位震动",
    "effect.start": "启动原效果",
    "effect.stop": "停止原效果",
    "effect.stop_for_slot": "停止指定槽的效果",
    "eyecatch.close": "结束过场图",
    "eyecatch.show": "显示过场图",
    "flow.call": "调用原脚本或原服务",
    "flow.handoff": "按原条件交接到后继入口",
    "flow.r_aya": "记录亚衣线跨源入口条件",
    "flow.dispatch_at_native_fence": "到达指定原位后执行有证分派",
    "flow.label": "登记控制落点",
    "flow.revisit_close": "关闭回看入口",
    "flow.revisit_offer": "开放回看条件",
    "flow.scene_end": "原场控制结束",
    "flow.scene_next": "请求原后继",
    "movie.start": "启动影片播放",
    "movie.stop": "停止影片播放",
    "scene.set_time_zone": "设定场内时间段",
    "sprite.clear": "清除图层",
    "sprite.move": "移动图层",
    "sprite.show": "显示图层",
    "sprite.wait_motion": "等待图层动作",
    "state.assign_choice_result": "写入选择结果",
    "state.global_write": "写入原全局状态",
    "text.arm_speaker_voice": "登记说话人和待播语音",
    "text.display_wait": "显示文字并等待原推进门",
    "text.mark_slot": "标记文字槽位",
    "transition.capture": "捕获转场用画面",
    "transition.fade_in": "执行淡入",
    "transition.fade_out": "执行淡出",
    "transition.in_out": "启动入退场过渡",
    "transition.prepare_black_fade": "准备黑幕渐变",
    "transition.prepare_buffer": "准备转场用缓冲画面",
    "transition.prepare_white_fade": "准备白幕渐变",
    "transition.reload_cross": "重新装入并交叉渐变",
    "transition.rule": "启动规则遮罩转场",
    "window.fade_visibility": "渐变文字窗的可见性",
    "window.set_visibility": "设置文字窗可见性",
}
PARAM_VALUES = {"contain": "完整缩放置入画布", "cover": "等比铺满", "deployed_cue": "旧成品已部署提示",
                "black_pulse": "黑幕往返", "in": "入场", "out": "退场",
                "chr_expr": "差分替换", "chr_add": "立绘加入", "pending": "待提交"}
CSS = """
:root{color-scheme:light dark;--surface:#f9f5ee;--card:#fffdfa;--ink:#2b2b2b;--soft:#615e56;--line:#d5cab9;--accent:#075955;--tag:#e5f1ec}
@media(prefers-color-scheme:dark){:root{--surface:#1a1c20;--card:#22262a;--ink:#eee9df;--soft:#c3bfb5;--line:#4d5153;--accent:#a7dece;--tag:#344843}}
*{box-sizing:border-box}body{inset:0;margin:0;background:var(--surface);color:var(--ink);font:16px/1.65 system-ui,"Microsoft YaHei",sans-serif}
main{max-width:1180px;margin:0 auto;padding:27px 20px 60px}h1{font-size:clamp(26px,4vw,42px);margin:0;line-height:1.25}h2{margin:.4em 0}h3{font-size:1.06em;margin:.1em 0}
a{color:var(--accent);text-underline-offset:.19em}nav{display:flex;flex-wrap:wrap;gap:.9em;padding:6px 0}p{margin:.45em 0}small,.muted{color:var(--soft)}code{font: .9em ui-monospace,Consolas,monospace;overflow-wrap:anywhere}
article{padding:12px 16px;background:var(--card);border:1px solid var(--line);border-radius:8px;margin:10px 0;scroll-margin:15px}
article:target{outline:3px solid var(--accent)}article[data-kind=line]{border-left:4px solid var(--accent)}
.dialogue{white-space:pre-wrap;overflow-wrap:anywhere;margin:.42em 0}
.speaker{font-weight:620;color:var(--accent);margin-right:.55em}ul{padding-left:1.4em}li{margin:.12em 0}
summary{cursor:pointer;color:var(--accent)}details{margin:.45em 0}
.filters{display:flex;flex-wrap:wrap;gap:.6em;margin:12px 0;align-items:center}.filters input,.filters select{background:var(--card);color:var(--ink);border:1px solid var(--line);font:inherit;padding:5px 8px;border-radius:4px}
.inline-id a{text-decoration:none;margin-right:.45em}.badge{display:inline-block;background:var(--tag);padding:0 .55em;border-radius:4px;color:var(--accent)}
.clause{display:grid;grid-template-columns:minmax(110px,max-content) 1fr;gap:.06em 1em;margin:.45em 0}.clause dt{color:var(--soft)}.clause dd{margin:0;overflow-wrap:anywhere}
"""


def content(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def jsonl(path):
    with path.open(encoding="utf-8-sig") as stream:
        for number, line in enumerate(stream, 1):
            if line.strip():
                yield number, json.loads(line)


def digest(path):
    with path.open("rb") as stream:
        import hashlib
        return hashlib.file_digest(stream, "sha256").hexdigest()


def h(value):
    return escape(str(value), quote=True)


def scene_id(source, scene):
    return f"{source}:{scene}"


def target_id(target):
    return scene_id(target["source"], target["scene"])


def native_target(target):
    if "coordinate" not in target and "site" not in target:
        return None
    coordinate, site = target["coordinate"], target["site"]
    if not isinstance(coordinate, str) or not coordinate or type(site) is not int or site < 0 or "step" in target:
        raise ValueError(f"原脚本落点有不明确的场步或坐标 {target!r}")
    return coordinate, site


def cursor_bookmark(coordinate, site):
    return f"native-target/{coordinate}/{site}"


def step_targets(step):
    kind = step["kind"]
    if kind in {"dispatch", "return"}:
        yield from step.get("candidates", [])
    elif kind in {"jump", "call", "seam"} and step.get("target"):
        yield step["target"]
        if kind == "call":
            yield step["resume"]
    elif kind in {"choice", "branch"}:
        for item in child_steps(step):
            if item.get("target"):
                yield item["target"]


def rel_link(page, target):
    try:
        return quote(Path(os.path.relpath(target, page.parent)).as_posix(), safe="/")
    except ValueError:
        return target.absolute().as_uri()


def fragment(value):
    return "#" + quote(str(value), safe="")


def chapter_opening_bgm_note(scene_key, scene_sha256):
    if scene_key != CHAPTER_OPENING_SCENE or not scene_sha256:
        return None
    record = json.loads(CHAPTER_OPENING_BGM.read_bytes())
    if record["frozen_execution"]["scene"]["sha256"] != scene_sha256:
        return None
    return record["readbook"]


def link(label, href):
    return f'<a href="{h(href)}">{h(label)}</a>'


def list_html(rows):
    return "<ul>" + "".join(f"<li>{row}</li>" for row in rows) + "</ul>"


def fields(rows):
    return '<dl class="clause">' + "".join(f"<dt>{h(label)}</dt><dd>{value}</dd>" for label, value in rows) + "</dl>"


def child_steps(step):
    if step.get("resolver") == "ot.plan_choice":
        return step["args"]["options"]
    menu = step.get("args", {}).get("native_menu")
    if menu:
        return menu["options"]
    return step.get({"parallel": "actions", "choice": "options", "branch": "cases"}.get(step["kind"]), [])


def native_entries(scene):
    for stage in scene.get("native_prompts", []):
        yield "native-prompt", stage
    for row in scene.get("native_controls", []):
        yield "native-control", row["step"]
    for step in scene.get("native_lines", []):
        yield "native-line", step
    for menu in scene.get("native_menus", []):
        yield "native-menu", {"kind": "choice", **menu}


def native_anchor(scene, section, identifier):
    if section == "native-line" and any(step["id"] == identifier for step in scene["steps"]):
        return identifier
    return f"{section}/{identifier}"


def page(title, header, body):
    return (
        '<!doctype html><html lang="zh-CN"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{h(title)}</title><style>{CSS}</style><body><main>"
        f"<header><h1>{h(title)}</h1>{header}</header>{body}</main></body></html>"
    )


def save(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text, encoding="utf-8", newline="\n")
    temporary.replace(path)


def flat(value):
    if isinstance(value, dict):
        return "、".join(f"{k} = {flat(v)}" for k, v in value.items())
    if isinstance(value, list):
        return "、".join(flat(v) for v in value)
    if isinstance(value, bool):
        return "是" if value else "否"
    if value is None:
        return "原记录为空"
    return str(value)


def stable_filename(key):
    stem = re.sub(r"[^A-Za-z0-9_-]", "_", key)[:72]
    return f"{stem}-{sha256(key.encode()).hexdigest()[:10]}.html"


def read_field(record, field):
    if not field:
        return None
    value = record
    for part in field.split("."):
        if not isinstance(value, dict) or part not in value:
            return None
        value = value[part]
    return value


def original_files(index):
    if not index or not index.is_file():
        return {}
    result = {}
    for _, row in jsonl(index):
        path = (index.parent / row["path"]).resolve()
        if not path.is_relative_to(index.parent) or digest(path) != row["sha256"]:
            raise ValueError(f"原作演出索引的文件位置或指纹不一致 {row['path']}")
        key = target_id(row)
        if key in result:
            raise ValueError(f"原作演出索引场景重复 {key}")
        result[key] = (path, row)
    return result


def legacy_evidence(directory):
    result = {}
    paths = []
    for source in ("OT", "OTA"):
        path = directory / f"{source}-交接观测.jsonl"
        if not path.exists():
            continue
        paths.append(path)
        for number, row in jsonl(path):
            key = target_id(row)
            if key in result:
                raise ValueError(f"旧演出交接重复场景 {key}")
            result[key] = path, number, row
    return result, paths


class ChineseDraft:
    def __init__(self, text_root, corpus):
        self.text_root = text_root.resolve()
        self.by_scene = {}
        self.files = {}
        self.by_script = defaultdict(list)
        for code in SOURCES:
            path = corpus.resolve() / f"scene_{code.lower()}.jsonl"
            if not path.is_file():
                continue
            self.files[code] = path
            for number, scene in jsonl(path):
                key = scene["scene_id"]
                if key in self.by_scene:
                    raise ValueError(f"现有中文文稿有重复场景 {key}")
                lines = {}
                for line in scene["lines"]:
                    if line["seq"] in lines:
                        raise ValueError(f"{key} 有重复台词 seq {line['seq']}")
                    lines[line["seq"]] = line
                doc = (path, number, scene, lines)
                self.by_scene[key] = doc
                self.by_script[code, scene["script"].casefold()].append(doc)

    def read_window(self, declaration):
        path = (self.text_root / declaration["file"]).resolve()
        if not path.is_relative_to(self.text_root):
            raise ValueError("现有中文稿定位超出文稿目录")
        offset, length = declaration["offset"], declaration["length"]
        if type(offset) is not int or type(length) is not int or offset < 0 or length <= 0:
            raise ValueError(f"中文稿字节范围无效 {declaration!r}")
        with path.open("rb") as stream:
            stream.seek(offset)
            chunk = stream.read(length)
        if len(chunk) != length or sha256(chunk).hexdigest() != declaration["sha256"]:
            raise ValueError(f"中文稿内容指纹变化 {path} @ {offset}+{length}")
        return path, json.loads(chunk.decode("utf-8-sig"))

    def bind(self, declaration):
        if not declaration:
            return None
        path, document = self.read_window(declaration)
        key = declaration["legacy_scene_id"]
        indexed = self.by_scene[key]
        if indexed[0] != path or document != indexed[2]:
            raise ValueError(f"中文稿字节范围未命中既定场 {key}")
        return indexed

    def supplement(self, declaration):
        path, raw = self.read_window(declaration)
        if ("seq" in declaration and raw.get("seq") != declaration["seq"]) or (
                "index" in declaration and raw.get("idx") != declaration["index"]):
            raise ValueError(f"原场增量位置不一致 {declaration!r}")
        value = read_field(raw, declaration["text_field"])
        if type(value) is not str:
            raise ValueError(f"原场增量没有登记的文本栏 {declaration!r}")
        tail = declaration.get("trim_trailing")
        if tail:
            if not value.endswith(tail):
                raise ValueError(f"原场增量文本未命中已标记的结尾 {declaration!r}")
            value = value[:-len(tail)]
        return path, value, read_field(raw, declaration.get("speaker_field"))

    def option(self, declaration):
        path, raw = self.read_window({**declaration, "offset": declaration["file_offset"]})
        if raw["scene_id"] != declaration["scene_id"]:
            raise ValueError("选择标记的中文文稿场景不一致")
        value = raw
        for step in declaration["path"]:
            value = value[step]
        if not isinstance(value, str) or not value:
            raise ValueError("原选择项未读取到中文")
        return path, value

    def reference(self, obj, bound):
        if not isinstance(obj, dict) or "seq" not in obj:
            raise ValueError(f"中文文稿引用缺 seq {obj!r}")
        if bound is None:
            raise ValueError(f"中文文稿引用缺场景字节范围 {obj!r}")
        path, number, scene, lines = bound
        if "scene_id" in obj and scene["scene_id"] != obj["scene_id"]:
            raise ValueError(f"逐条引用越出既定中文场 {obj!r}")
        line = lines[obj["seq"]]
        if any(k not in obj or obj[k] != line.get(k) for k in ("lineno", "index")):
            raise ValueError(f"中文原稿行号或原索引不一致 {obj!r}")
        return path, number, scene, line

    def scope_doc(self, source, original_scene):
        name = original_scene.split(":")[-1] if source == "NP" else Path(original_scene).stem
        hits = self.by_script[source, name.casefold()]
        if len(hits) > 1:
            raise ValueError(f"中文稿场景映射有多个候选 {source}:{original_scene}")
        return hits[0] if hits else None


def wait_description(wait, *, parallel=False):
    if wait is True:
        return "这一批结束后继续。" if parallel else "等待此动作结束再继续。"
    if wait is False:
        return "本批下达后继续。" if parallel else "下达后继续执行后面的记录。"
    if wait is None:
        return "等待门槛未登记。"
    if isinstance(wait, int):
        return f"等待参数 {wait}，时间单位按执行稿记录。"
    if isinstance(wait, dict) and isinstance(wait.get("duration_ms"), (int, float)):
        return f"等待 {wait['duration_ms']} 毫秒。"
    values = {"all": "等本批全部结束再继续。", "any": "本批任一动作结束即可继续。",
              "none": "本批下达后继续。" if parallel else "下达后继续执行后面的记录。",
              "complete": "动作完成后继续。", "fire_and_forget": "下达后继续。",
              "input": "等待玩家输入。", "no_wait": "下达后继续执行后面的记录。"}
    if isinstance(wait, str) and wait in values:
        return values[wait]
    return "等待条件 " + flat(wait) + "。"


def export_origin(origin):
    if not isinstance(origin, dict) or not origin:
        return "没有已登记的原位坐标。"
    parts = []
    for label, key in (("系统", "system"), ("定位", "locator"), ("原位", "site"),
                       ("来源", "source"), ("原场", "scene"), ("坐标类型", "coordinate"),
                       ("偏移", "offset"), ("素材用点", "use_ids")):
        if origin.get(key) is not None:
            parts.append(f"{label} {flat(origin[key])}")
    return " · ".join(parts) if parts else flat(origin)


class Reader:
    def __init__(self, manifest_path, output, drafts, original_index):
        self.manifest_path = manifest_path.resolve()
        self.output = output
        self.drafts = drafts
        self.manifest = content(self.manifest_path)
        if self.manifest.get("schema") != "vn-execution/1":
            raise ValueError("执行清单须使用 vn-execution/1")
        self.scenes = {}
        self.pages = {}
        self.step_ids = {}
        self.text_bindings = {}
        self.cursor_sources = defaultdict(lambda: defaultdict(list))
        self.counts = Counter()
        self.original_index = original_index
        self.originals = original_files(original_index)
        self.observations, self.observation_sources = legacy_evidence(LEGACY_EVIDENCE)
        self.material_names = {}
        if ASSET_INDEX.is_file():
            with sqlite3.connect(ASSET_INDEX.as_uri() + "?mode=ro", uri=True) as database:
                self.material_names = {(s, k): n for s, k, n in database.execute("SELECT source, asset_key, name FROM asset")}
        for row in self.manifest["scenes"]:
            key = target_id(row)
            scene_file = (self.manifest_path.parent / row["file"]).resolve()
            if not scene_file.is_relative_to(self.manifest_path.parent):
                raise ValueError("场景正文不在执行清单所属目录内")
            scene = content(scene_file)
            if target_id(scene) != key or key in self.scenes:
                raise ValueError(f"场景键不一致或重名 {key}")
            step_ids = [str(step["id"]) for step in scene["steps"]]
            if len(set(step_ids)) != len(step_ids):
                raise ValueError(f"场景步骤重复 {key}")
            self.step_ids[key] = set(step_ids)
            self.scenes[key] = scene_file, scene
            self.pages[key] = output / "各场" / stable_filename(key)
            self.text_bindings[key] = self.drafts.bind(scene.get("text_source"))
        for origin, (_, scene) in self.scenes.items():
            for step in scene["steps"]:
                for target in step_targets(step):
                    position = native_target(target)
                    if position is not None:
                        key = target_id(target)
                        if key not in self.scenes:
                            raise ValueError(f"原脚本落点的目标不在固定清单 {target!r}")
                        self.cursor_sources[key][position].append((origin, step))

    def jump(self, current, target):
        key = target_id(target)
        position = native_target(target)
        if position is not None:
            coordinate, site = position
            label = f"{key} · {coordinate} {site}"
            if key in self.rendered:
                return link(label, rel_link(current, self.pages[key]) + fragment(cursor_bookmark(coordinate, site)))
            recorded = self.originals.get(key)
            if recorded:
                return link(label + " · 原演出记录", rel_link(current, recorded[0]))
            return f"<code>{h(label)}</code>"
        step = str(target["step"])
        if key not in self.step_ids or step not in self.step_ids[key]:
            self.counts["unresolved_targets"] += 1
            return f"<code>{h(key)} · {h(step)}</code>（目标未出现在本版执行稿）"
        if key not in self.rendered:
            label = f"{key} · {step}（执行目标）"
            return link(label, rel_link(current, self.scenes[key][0]))
        return link(f"{key} · {step}", rel_link(current, self.pages[key]) + fragment(step))

    def chinese(self, step, current, bound):
        ref = step.get("line_ref") or step.get("text_ref")
        if ref:
            if step.get("text_source"):
                bound = self.drafts.bind(step["text_source"])
            voice = step.get("voice") or step.get("voice_request")
            voice_note = f"<p>语音引用 {self.media(voice)}</p>" if voice else ""
            voice_gate = step.get("voice_gate")
            if voice_gate:
                voice_note += f"<p>语音触发条件 {h(flat(voice_gate))}</p>"
            if "file" in ref:
                path, text, speaker = self.drafts.supplement(ref)
                self.counts["supplement_chinese"] += 1
                label = f"补充中文原稿 · 第 {ref['lineno']} 行 · 原序号 {ref['seq']}" if "lineno" in ref else "已对位中文提示"
                return (self.dialogue(step.get("speaker") or speaker, text) + voice_note + "<small>"
                        + link(label, rel_link(current, path))
                        + "</small>")
            try:
                path, record, scene, line = self.drafts.reference(ref, bound)
            except KeyError as error:
                raise ValueError(f"中文稿引用不可解析 {ref!r}") from error
            if line.get("cn") in ("", None):
                result = "<p>现有中文栏为空，保留该行与原位。</p>"
                self.counts["empty_chinese"] += 1
            else:
                speaker = step.get("speaker") or line.get("speaker")
                result = self.dialogue(speaker, line["cn"])
                self.counts["referenced_chinese"] += 1
            if voice_note:
                result += voice_note
            elif line.get("voice"):
                result += f"<p>中文稿语音标记 <code>{h(flat(line['voice']))}</code></p>"
            label = f"中文原稿 {scene['scene_id']} · 场记录 {record} · 句序 {line['seq']} · 原行 {line['lineno']}"
            if line.get("index") is not None:
                label += f" · 原索引 {line['index']}"
            return result + "<small>" + link(label, rel_link(current, path)) + "</small>"
        if step.get("text") is not None:
            self.counts["inline_lines"] += 1
            return self.dialogue(step.get("speaker"), step["text"]) + "<small>执行稿内置文本</small>"
        self.counts["missing_chinese"] += 1
        return "<p>这条显示记录缺少可读取的中文引用。</p>"

    @staticmethod
    def dialogue(speaker, text):
        role = f'<span class="speaker">{h(speaker)}</span>' if speaker else ""
        return f'<p class="dialogue">{role}{h(text)}</p>'

    def media(self, media):
        if isinstance(media, dict):
            key = media.get("asset_key")
            if key:
                source = media.get("source", "")
                name = media.get("name") or self.material_names.get((source, key))
                return (f"{h(name)} · " if name else "") + f"<code>{h(source)} · {h(key)}</code>"
            if "product_asset" in media:
                return "工程素材 <code>" + h(media["product_asset"]) + "</code>"
        return f"<code>{h(flat(media))}</code>"

    def action(self, step, current):
        command = step.get("command")
        recognized = COMMANDS.get(command) or NATIVE_TYPED.get(command)
        label = recognized or (f"原指令 {command}" if command else "原动作")
        args = step.get("args") or {}
        if command == "stage.sprite_show" and args.get("operation") == "chr_expr":
            label = "更换立绘差分"
        if command == "stage.sprite_remove" and args.get("all") is True:
            label = "撤下全部立绘"
        if command == "audio.se_stop" and args.get("all") is True:
            label = "停止全部音效"
        rows = []
        if step.get("when") is not None:
            rows.append(("触发条件", h(flat(step["when"]))))
        if step.get("media"):
            rows.append(("素材", self.media(step["media"])))
        for media in step.get("resource_uses", ()):
            rows.append(("素材用点", self.media(media)))
        if isinstance(args, dict):
            for k, value in args.items():
                if value is not None:
                    shown = PARAM_VALUES.get(value, value) if isinstance(value, str) else value
                    rows.append((PARAM_NAMES.get(k, k), h(flat(shown))))
        elif args:
            rows.append(("原参数", h(flat(args))))
        rows.append(("等待", h(wait_description(step.get("wait")))))
        if not recognized:
            self.counts["commands_without_reading"] += 1
            rows.append(("动作解释", "执行稿给出了原名，具体显示或声音效果待原证。"))
        if command == "background.prepare":
            rows.append(("画面时点", "先登记资源，出现时点由之后的提交或转场动作决定。"))
        if step.get("origin", {}).get("system") == "legacy_production":
            rows.append(("来源", "沿用已部署成品动作。"))
        for proof in step.get("proof", ()):
            path = Path(proof)
            if path.is_absolute() and path.is_file():
                rows.append(("动作依据", link(path.name, rel_link(current, path))))
        return f"<h3>{h(label)}</h3>" + fields(rows)

    def step(self, step, current, bound, historical=False):
        kind = step["kind"]
        self.counts[f"kind:{kind}"] += 1
        if kind == "line":
            body = self.chinese(step, current, bound)
            if step.get("presentation_class") == "admitted_site_only":
                body = "<h3>位点已准入的正文</h3>" + body
        elif kind == "action":
            body = self.action(step, current)
            if historical:
                body = '<p><strong>旧制作演出，开场已停用。</strong> ' + link(
                    "查看开场配乐勘误", fragment(BGM_CORRECTION_ANCHOR)) + "</p>" + body
        elif kind == "parallel":
            actions = []
            for a in step["actions"]:
                child_id = f"{step['id']}/{a['id']}"
                rendered = f'<section id="{h(child_id)}">{link(a["id"], fragment(child_id))}' + self.action(a, current)
                if a.get("origin"):
                    rendered += f"<small>{h(export_origin(a['origin']))}</small>"
                actions.append(rendered + "</section>")
            body = "<h3>同批启动以下动作</h3>" + list_html(actions) + f"<p>{h(wait_description(step.get('join'), parallel=True))}</p>"
        elif kind == "choice":
            choices = []
            for opt in step["options"]:
                condition = f" · 条件 {h(flat(opt['when']))}" if opt.get("when") is not None else ""
                label = opt.get("label")
                if not label and (opt.get("line_ref") or opt.get("text_ref")):
                    _, _, _, line = self.drafts.reference(opt.get("line_ref") or opt["text_ref"], bound)
                    label = line.get("cn")
                target = opt.get("target")
                option_id = f"{step['id']}/{opt['id']}"
                choices.append(f'<span id="{h(option_id)}"><strong>{h(label or "选项文案未登记")}</strong>'
                               f'{condition} → ' + (self.jump(current, target) if target else "此选项未登记目标。") + "</span>")
            body = "<h3>等待玩家选择</h3>" + list_html(choices)
        elif kind in {"jump", "seam"}:
            edge_name = {"jump": "跳转", "seam": "接缝"}[kind]
            target = step.get("target")
            body = f"<h3>{edge_name}</h3><p>" + (self.jump(current, target) if target else "目标未登记。") + "</p>"
        elif kind == "branch":
            cases = []
            for branch in step["cases"]:
                bookmark = f"{step['id']}/{branch['id']}"
                cases.append(f'<span id="{h(bookmark)}">满足 {h(flat(branch["when"]))} 时进入 '
                             f'{self.jump(current, branch["target"])}</span>')
            body = "<h3>按条件分支</h3>" + list_html(cases)
        elif kind == "call":
            body = (f"<h3>进入子场</h3><p>调用 {self.jump(current, step['target'])}。"
                    f"子场按原控制返回后，从 {self.jump(current, step['resume'])} 继续。</p>")
        elif kind in {"dispatch", "return"}:
            body = self.control_dispatch(step, current)
        elif kind == "end":
            body = "<h3>当前执行分支结束</h3>"
        elif kind == "blocked":
            reason = step.get("reason")
            message = BLOCK_REASONS.get(reason, reason) if isinstance(reason, str) else flat(reason)
            body = f"<h3>执行证据待补</h3><p>{h(message or '执行稿未注明具体原因。')}</p>"
        else:
            self.counts["unsupported_steps"] += 1
            body = f"<h3>原记录 {h(kind)}</h3><p>执行稿的这类记录还没有可读语义映射。</p>"
        if kind not in {"action"} and step.get("when") is not None:
            body = f"<p>触发条件 {h(flat(step['when']))}</p>" + body
        origin = step.get("origin") or {}
        origin_shown = kind == "line" and origin.get("system") in {"manuscript", "manuscript_supplement"}
        ref = "" if origin_shown else f"<small>{h(export_origin(origin))}</small>"
        native_link = ' data-has-native-target="yes"' if any(native_target(t) for t in step_targets(step)) else ""
        return (f'<article data-kind="{h(kind)}" id="{h(step["id"])}"{native_link}><p class="inline-id">'
                f'{link(step["id"], fragment(step["id"]))}</p>{body}{ref}</article>')

    def control_dispatch(self, step, current):
        resolver = step["resolver"]
        text = RESOLVERS.get(resolver)
        if resolver.startswith("np.return_to_start."):
            text = "在已确认的源返回点交回短篇总控，继续使用原调用帧、返回模式和父场恢复位置。"
        elif resolver.startswith("np.source_return."):
            text = "按已核的源返回链收口。原分支到达记录和必要的等待完成后，才按相应条件恢复父场。"
        text = text or "由对应原控制的宿主处理器确定这一处的后继。"
        args = step.get("args") or {}
        title = ("交回上层控制" if step["kind"] == "return" else
                 "等待玩家选择" if resolver == "ot.plan_choice" or args.get("native_menu") else "按原运行状态选择后继")
        body = f"<h3>{title}</h3><p>{h(text)} <code>{h(resolver)}</code></p>"
        candidates = step.get("candidates", [])
        destinations = defaultdict(list)
        for target in candidates:
            destinations[target_id(target)].append(target)

        def destination(key):
            if key in destinations:
                return "、".join(self.jump(current, target) for target in destinations[key])
            return f"<code>{h(key)}</code>"

        if resolver == "ot.plan_choice":
            examples = []
            for option in args["options"]:
                condition = [case for case in args["cases"] if case["condition"].get("accepted_row") == option["row"]]
                found = list(dict.fromkeys(case["to"] for case in condition if case.get("to")))
                targets = "、".join(destination(key) for key in found) if found else "原控制未给出此项的固定后继"
                bookmark = f"{step['id']}/{option['id']}"
                examples.append(f'<li id="{h(bookmark)}"><strong>{h(option.get("label") or "选项 " + str(option["row"]))}'
                                f"</strong> → {targets}</li>")
            body += "<ul>" + "".join(examples) + "</ul>"
        elif args.get("native_menu"):
            body += self.ota_menu(step, current, args["native_menu"])
        elif resolver == "ot.original_guard_slice" and args.get("witness_cases"):
            examples = []
            for case in args["witness_cases"]:
                flags = "、".join(f"G{flag}＝{value}" for flag, value in case["input_globals"].items())
                observed = case["target"]
                examples.append(f'{h(flags)} 时，进入 {destination(observed)}。')
            body += "<p>已核的原状态样本</p>" + list_html(examples)
        elif candidates:
            body += "<p>有证的后继或返回原位</p>" + list_html(self.jump(current, target) for target in candidates)
        if args:
            body += "<details><summary>入口、状态与返回条件</summary>" + fields(
                (PARAM_NAMES.get(k, k), h(flat(v))) for k, v in args.items() if k not in {"program", "options", "native_menu"}
            ) + "</details>"
        return body

    def ota_menu(self, step, current, menu):
        choices = []
        for option in menu["options"]:
            ref = option["label_ref"]
            path, text = self.drafts.option(ref)
            target = option["target"]
            key = target_id(target)
            position = target["original_offset"]
            target_view = link(key, rel_link(current, self.pages[key])) if key in self.rendered else h(key)
            write = option["write"]
            state = h(f'{write["bank"]}[{write["index"]}][{write["element"]}]＝{write["value"]}')
            note = link(f"文稿选项 {option['row']} · 原文本位置 {ref['original_file_offset']}", rel_link(current, path))
            bookmark = f"{step['id']}/{option['id']}"
            choices.append(f'<li id="{h(bookmark)}"><strong>{h(text)}</strong><p>写入 {state}，'
                           f'等待后从原位置 {h(option["after_wait"])} 继续，原后继 {target_view} · TOB {h(position)}。</p>'
                           f"<small>{note}</small></li>")
            self.counts["ota_native_menu_options"] += 1
        self.counts["ota_native_menus"] += 1
        return (f'<p>原菜单在 TOB {h(menu["prepare_offset"])} 登记，在 {h(menu["mark_offset"])} 标记，'
                f'从 {h(menu["wait_offset"])} 等待输入。原取消规则见后续条件表。</p>'
                + "<ul>" + "".join(choices) + "</ul>"
                + "<details><summary>原菜单条件和取消</summary>"
                + fields((("入口条件", h(flat(menu.get("preconditions")))), ("取消", h(flat(menu.get("cancel"))))))
                + "</details>")

    def scene_html(self, key, metadata):
        path = self.pages[key]
        file, scene = self.scenes[key]
        source = scene["source"]
        bound = self.text_bindings[key]
        title = bound[2].get("title_cn") if bound else None
        header = [link("全部场景", rel_link(path, self.output / "索引.html") + fragment(key)),
                  link("本场执行稿", rel_link(path, file))]
        first_prologue = OT_PERFORMANCE / "重点演出-r01.html"
        if key == "OT:s01_02a.sob" and first_prologue.is_file():
            header.append(link("标题、售货机、和马立绘", rel_link(path, first_prologue)))
        if metadata and metadata.get("flow_page"):
            header.append(link("流程图节点", rel_link(path, metadata["flow_page"]) + fragment(key)))
        elif metadata:
            header.append(f'<span class="muted">流程图定位 {h(key)}</span>')
        if bound and not (metadata and metadata["row"]["use_policy"] == "site_only"):
            header.append(link("用户中文原稿", rel_link(path, bound[0])))
        as_target = {"source": source, "scene": scene["scene"], "step": scene["entry"]}
        narrative = [f'<nav>{"".join(header)}</nav><p class="muted">{h(SOURCES.get(source, source))} · <code>{h(key)}</code></p>']
        note = chapter_opening_bgm_note(key, digest(file)) if key == CHAPTER_OPENING_SCENE else None
        if note:
            paragraphs = "".join(f"<p>{h(line)}</p>" for line in note["paragraphs"])
            notes = link("原作指令与程序接线", rel_link(path, CHAPTER_OPENING_BGM.with_name("README.md")))
            first_line = link("从第一句读起", fragment(note["first_line"]))
            narrative.append(f'<section id="{BGM_CORRECTION_ANCHOR}" role="note"><h2>{h(note["title"])}</h2>'
                             f"{paragraphs}<nav>{notes}{first_line}</nav></section>")
        if metadata:
            narrative.append(render_scope(metadata, path))
        if key in self.cursor_sources:
            narrative.append(self.cursor_references(key, path, file))
        steps = scene["steps"]
        if scene["entry"] not in (None, ""):
            entry = scene["entry"]
            if isinstance(entry, dict):
                as_target = entry
            narrative.append(f'<p>执行入口 {self.jump(path, as_target)}</p>')
        else:
            narrative.append("<p>执行入口未定。</p>")
        if steps:
            narrative.append("<h2>正文和演出顺序</h2>")
            historical = note["historical_step"] if note else None
            narrative.extend(self.step(step, path, bound, historical=step["id"] == historical) for step in steps)
        else:
            narrative.append("<p>当前执行稿尚无逐条记录。</p>")
        unplaced = scene.get("coverage", {}).get("unplaced_events", [])
        if unplaced:
            descriptions = {"event_not_selected": "此条原动作尚未获准接入",
                            "anchor_not_in_visible_body": "此条原动作尚未对位可显示的正文行"}
            items = (f'{h(descriptions.get(x["reason"], x["reason"]))} · <code>{h(x["id"])}</code> · '
                     f'{h(export_origin(x.get("origin")))}' for x in unplaced)
            narrative.append("<details><summary>未进入本场顺序的原动作</summary>" + list_html(items) + "</details>")
        if any(scene.get(k) for k in ("native_prompts", "native_controls", "native_menus", "native_lines")):
            narrative.append(self.native_references(scene, path, bound))
        if key in self.originals:
            narrative.append(self.original_evidence(path, *self.originals[key]))
        if key in self.observations:
            by_seq = {item["line_ref"]["seq"]: item["id"] for item in steps
                      if item["kind"] == "line" and item.get("line_ref")}
            narrative.append(self.legacy_stage(path, *self.observations[key], by_seq))
        return page(f"{title} · {scene['scene']}" if title else key, "", "".join(narrative))

    def cursor_references(self, key, current, execution_file):
        recorded = self.originals.get(key)
        originals = content(recorded[0])["original"] if recorded else []
        body = ["<h2>原脚本落点</h2><p>这里标出原调用返回或跨场移交所使用的脚本坐标。续接仍由原控制的前史和门槛决定。</p>"]
        for (coordinate, site), sources in sorted(self.cursor_sources[key].items()):
            bookmark = cursor_bookmark(coordinate, site)
            record_field = {"BP_FILE": "file", "BCS_CODE": "start", "TOB_FILE": "start"}.get(coordinate)
            exact = [record for record in originals if record_field and record.get(record_field) == site]
            label = f"{coordinate} {site}"
            notes = []
            if recorded:
                notes.append(link("查本场原演出记录", rel_link(current, recorded[0])))
            notes.append(link("查本场执行稿", rel_link(current, execution_file)))
            details = ""
            if len(exact) == 1:
                record = exact[0]
                tail = record.get("file_end" if coordinate == "BP_FILE" else "end")
                display = f"对应原记录范围 {site}–{tail}" if tail is not None else "本场原记录有该位置"
                details = f"<p>{h(display)}。</p>"
            incoming = []
            for source, step in sources:
                steps = self.scenes[source][1]
                where = self.jump(current, {"source": steps["source"], "scene": steps["scene"], "step": step["id"]})
                incoming.append(f'{where}<br><small>{h(export_origin(step.get("origin")))}</small>')
            body.append(f'<article id="{h(bookmark)}" data-cursor-coordinate="{h(coordinate)}" data-cursor-site="{site}">'
                        f'<h3>{link(label, fragment(bookmark))}</h3><p><code>{h(key)}</code></p>{details}'
                        f'<nav>{"".join(notes)}</nav><p>此落点对应的上游控制</p>{list_html(incoming)}</article>')
        return "".join(body)

    def native_references(self, scene, current, bound):
        body = ["<h2>原游标上的提示和控制</h2><p>以下按原任务或原位置定位，逐条显示成立条件。</p>"]
        for step in scene.get("native_prompts", ()):
            bookmark = "native-prompt/" + step["id"]
            text = self.chinese(step, current, bound)
            gate = h(flat(step.get("trigger") or "原提示触发条件未登记。"))
            body.append(f'<article id="{h(bookmark)}"><h3>选择前的原提示</h3>{text}<p>触发位置 {gate}</p>'
                        f"<small>{h(export_origin(step.get('origin')))}</small></article>")
            self.counts["native_prompts"] += 1
        for step in scene.get("native_lines", ()):
            self.counts["native_lines"] += 1
            bookmark = native_anchor(scene, "native-line", step["id"])
            if bookmark == step["id"]:
                self.counts["merged_native_lines"] += 1
                continue
            text = self.chinese(step, current, bound)
            gate = "<p>原触发条件 " + h(flat(step["when"])) + "</p>" if step.get("when") else ""
            header = "位点已准入的正文" if step.get("presentation_class") == "admitted_site_only" else "按原位保留的文字"
            body.append(f'<article id="{h(bookmark)}"><h3>{header}</h3>{text}{gate}'
                        f"<small>{h(export_origin(step.get('origin')))}</small></article>")
        for menu in scene.get("native_menus", ()):
            bookmark = "native-menu/" + menu["id"]
            rows = []
            for option in menu["options"]:
                option_bookmark = bookmark + "/" + option["id"]
                text = self.chinese(option, current, bound)
                shown = self.native_successor(scene, current, option.get("original_target"))
                location = h(export_origin(option.get("origin")))
                rows.append(f'<li id="{h(option_bookmark)}">{text}<p>原后继 {shown}</p><small>{location}</small></li>')
                self.counts["native_menu_options"] += 1
            body.append(f'<article id="{h(bookmark)}"><h3>原选择菜单 · CODE {h(menu["code"])}</h3>'
                        f'<ul>{"".join(rows)}</ul><small>{h(export_origin(menu.get("origin")))}</small></article>')
            self.counts["native_menus"] += 1
        controls = []
        for row in scene.get("native_controls", ()):
            step = row["step"]
            args = step.get("args") or {}
            bookmark = "native-control/" + step["id"]
            command = step["command"]
            label = NATIVE_TYPED.get(command) or COMMANDS.get(command) or ("原控制 " + command)
            handler = row.get("host_handler")
            handler_text = ("需要登记对应原控制的分派处理器" if handler == "requires_dispatch_registration"
                            else flat(handler or "宿主处理器未登记"))
            fields_to_show = [("原位", h(export_origin(step.get("origin")))),
                              ("宿主执行门", h(handler_text))]
            if step.get("when") is not None:
                fields_to_show.append(("触发条件", h(flat(step["when"]))))
            if step.get("media"):
                fields_to_show.append(("素材", self.media(step["media"])))
            if step.get("wait") is not None:
                fields_to_show.append(("等待", h(wait_description(step["wait"]))))
            for key in ("native_parallel_group", "parallel_group_dispatch"):
                if key in args:
                    fields_to_show.append((PARAM_NAMES[key], h(flat(args[key]))))
            hint = fields(fields_to_show)
            if args:
                hint += "<details><summary>原控制参数</summary>" + fields(
                    (PARAM_NAMES.get(k, k), h(flat(v))) for k, v in args.items()
                    if k not in ("native_parallel_group", "parallel_group_dispatch")
                ) + "</details>"
            controls.append(f'<section id="{h(bookmark)}"><h3>{h(label)}</h3>{hint}</section>')
            self.counts["native_controls"] += 1
        if controls:
            body.append("<details><summary>查看按原位定位的控制</summary>" + list_html(controls) + "</details>")
        return "".join(body)

    def native_successor(self, scene, current, target):
        if not target:
            return "后继未登记"

        def named(member):
            exact = [k for k in self.scenes if k.startswith(scene["source"] + ":") and k.rsplit(":", 1)[-1] == member]
            if len(exact) != 1:
                return f"<code>{h(member)}</code>（没有唯一正式场景定位）"
            result = self.scenes[exact[0]][1]
            return self.jump(current, {"source": result["source"], "scene": result["scene"], "step": result["entry"]})

        call_path = re.fullmatch(r"([a-zA-Z0-9_]+)\+([a-zA-Z0-9_]+)", target)
        if call_path:
            return "依次进入 " + "、".join(named(member) for member in call_path.groups())
        nested_menu = re.fullmatch(r"([a-zA-Z0-9_]+) then two-way choice", target)
        if nested_menu:
            return f"先进入 {named(nested_menu[1])}，回到控制器后进入原双项选择。"
        internal = re.fullmatch(r"goto start code(0x[0-9a-fA-F]+)", target)
        if internal:
            position = int(internal[1], 16)
            recorded = self.originals.get(target_id(scene))
            label = f"回到当前原控制器 CODE {position}（{internal[1]}）"
            return link(label, rel_link(current, recorded[0])) if recorded else h(label)
        if re.fullmatch(r"[a-zA-Z0-9_]+", target):
            return named(target)
        return f"<code>{h(target)}</code>（保留原后继标记）"

    def legacy_stage(self, current, evidence, row_number, row, by_seq):
        observations = row["observations"]
        positions = row.get("position_observations", [])
        self.counts["legacy_stage_observations"] += len(observations)
        self.counts["legacy_position_observations"] += len(positions)
        heading = (f'<h2>原演出观测</h2><p>{len(observations)} 条场内声明，{len(positions)} 条补充原位。'
                   '此处标出可核的引用和邻近正文，播放时点以已排入的执行步骤为准。 '
                   + link(f"原观测记录 · 第 {row_number} 场", rel_link(current, evidence)) + "</p>")
        rows = []
        for observation in observations:
            op = observation["op"]
            label = OBSERVATIONS.get(op, "原场声明")
            args = [str(value) for value in observation.get("arguments", []) if value and value != "unknown"]
            target = observation.get("target") or (args.pop(0) if args else "")
            direction = observation.get("anchor") or {}
            seq = direction.get("legacy_seq")
            nearby = ""
            if seq is not None:
                side = {"before": "前", "after": "后"}.get(direction.get("position"), "")
                text = f"旧稿第 {seq} 行{side}"
                nearby = link(text, fragment(by_seq[seq])) if seq in by_seq else h(text)
            certainty = {"exact": "源位置已定位", "inferred": "邻近行推定", "unknown": "位置未定"}.get(
                         observation.get("confidence"), "待核")
            orig = export_origin(observation.get("origin"))
            details = f'{h(certainty)} · {nearby} · {h(orig)}'
            if args:
                details += " · 原参数 " + h("、".join(args))
            rows.append(f'<strong>{label}</strong> <code>{h(target)}</code><br><small>{details}</small>')
        for position in positions:
            role = position.get("role")
            label = USE_ROLES.get(role, "间接用点")
            condition = position.get("source_condition")
            rows.append(f'<strong>{h(label)}</strong> {self.media({"source": row["source"], "asset_key": position.get("asset_key")})}'
                        f'<br><small>{h(export_origin(position.get("origin")))}'
                        + (" · " + h(flat(condition)) if condition else "") + "</small>")
        return heading + ("<details><summary>按原位查看观测记录</summary>" + list_html(rows) + "</details>" if rows else "")

    def original_evidence(self, current, path, reference):
        source_records = content(path)
        if target_id(source_records) != target_id(reference):
            raise ValueError(f"原演出记录场景身份不一致 {path}")
        uses = source_records["resource_uses"]
        rows = []
        for use in uses:
            role = use.get("role")
            label = USE_ROLES.get(role) or {"audio": "原声源", "image": "原图像",
                                             "video": "原影片"}.get(use.get("kind"), "原用点")
            condition = use.get("condition")
            details = use.get("binding") or {}
            if isinstance(condition, dict):
                condition = condition.get("runtime") or flat(condition)
            if isinstance(condition, str):
                condition = CONDITIONS.get(condition, condition)
            info = []
            for field, name in (("display_ms", "显示"), ("fade_ms", "渐变"), ("duration_ms", "持续")):
                if details.get(field) is not None:
                    info.append(f"{name} {details[field]} 毫秒")
            if condition:
                info.append("触发条件 " + flat(condition))
            if details.get("consumer"):
                info.append("消费点 " + flat(details["consumer"]))
            status = USE_STATUS.get(use["status"], use["status"])
            site = h(flat(use["site"]))
            media = self.media(use) if use.get("asset_key") else h(use["name"])
            if not use.get("asset_key"):
                info.append("此记录无固定素材键")
            rows.append(f'<strong>{h(label)}</strong> · {media} · {h(status)}'
                        f'<br><small>{site} · 素材用点 {h(use["use_id"])}'
                        + (" · " + h("，".join(info)) if info else "") + "</small>")
        known = []
        for record in source_records["original"]:
            label = NATIVE_COMMANDS.get(record.get("command"))
            if not label:
                continue
            params = []
            for prop in record.get("properties", []):
                if prop["key"] != "Tasktype":
                    params.append(f'{prop["key"]} {prop["value"]}')
            site = h(flat(record.get("site")))
            suffix = " · " + h("，".join(params)) if params else ""
            known.append(f'<strong>{h(label)}</strong> · <code>{site}</code>{suffix}')
        self.counts["original_asset_uses"] += len(uses)
        self.counts["original_records_available"] += reference["native_records"]
        original_link = link("原演出逐场记录", rel_link(current, path))
        intro = (f'<h2>原作演出证据</h2><p>本版可查 {reference["native_records"]} 条原记录和 '
                 f'{len(uses)} 个原素材用点。执行稿正文顺序如上，以下按原场位置列证。</p><p>{original_link}</p>')
        actions = ""
        if known:
            actions = "<details><summary>可标明用途的原控制任务</summary>" + list_html(known) + "</details>"
        details = ""
        if rows:
            details = "<details><summary>素材原名、条件和原位置</summary>" + list_html(rows) + "</details>"
        return intro + actions + details

    def write(self, metadata, only):
        selected_keys = set(self.scenes)
        if only is not None:
            if only not in self.scenes and only not in metadata:
                raise ValueError(f"范围和执行稿均无此场 {only}")
            selected_keys = {only} if only in self.scenes else set()
        self.rendered = selected_keys
        for key in selected_keys:
            info = metadata.get(key)
            if not info or info["row"]["use_policy"] != "site_only":
                continue
            scene = self.scenes[key][1]
            for step in scene["steps"]:
                if step["kind"] == "line" and not (
                    step.get("presentation_class") == "admitted_site_only" and step.get("when")
                ):
                    raise ValueError(f"位点限定场有整场文稿读取入口，须定位到逐条准入证据 {key} {step['id']}")
        indexed_keys = set(metadata) | selected_keys
        if only is not None:
            indexed_keys &= {only}
        rows = []
        expected_outputs = {}
        cross_reference = []
        child_count = 0
        native_count = 0
        for key in sorted(indexed_keys):
            info = metadata.get(key)
            target = self.pages[key] if key in selected_keys else self.output / "各场" / stable_filename(key)
            if key in selected_keys:
                for step in self.scenes[key][1]["steps"]:
                    ref = {
                        "source": self.scenes[key][1]["source"],
                        "scene": self.scenes[key][1]["scene"],
                        "step": step["id"],
                        "kind": step["kind"],
                        "readbook": target.relative_to(self.output).as_posix() + fragment(step["id"]),
                        "execution_file": rel_link(self.output / "索引.html", self.scenes[key][0]),
                        "origin": step.get("origin"),
                    }
                    cross_reference.append(ref)
                    for child in child_steps(step):
                        anchor = fragment(f"{step['id']}/{child['id']}")
                        cross_reference.append({**ref, "child": child["id"], "readbook": target.relative_to(self.output).as_posix() + anchor,
                                                "origin": child.get("origin", step.get("origin"))})
                        child_count += 1
                source_path, payload = self.scenes[key]
                for section, step in native_entries(payload):
                    native_id = native_anchor(payload, section, step["id"])
                    native_ref = {
                        "source": payload["source"], "scene": payload["scene"], "step": step["id"],
                        "kind": step["kind"], "section": section,
                        "readbook": target.relative_to(self.output).as_posix() + fragment(native_id),
                        "execution_file": rel_link(self.output / "索引.html", source_path),
                        "origin": step.get("origin"),
                    }
                    cross_reference.append(native_ref)
                    native_count += 1
                    for child in child_steps(step):
                        anchor = f"{native_id}/{child['id']}"
                        cross_reference.append({**native_ref, "child": child["id"],
                                                "readbook": target.relative_to(self.output).as_posix() + fragment(anchor),
                                                "origin": child.get("origin", step.get("origin"))})
                        child_count += 1
                expected_outputs[target] = lambda k=key, meta=info: self.scene_html(k, meta)
            elif info:
                expected_outputs[target] = lambda k=key, m=info, p=target: scope_only(k, m, p, self.output)
            current = info or {}
            source, _, original_name = key.partition(":")
            text_doc = current.get("text_doc")
            title = text_doc[2].get("title_cn") if text_doc else ""
            rows.append({"node_id": key, "source": source, "scene": original_name, "title": title,
                         "page": target.relative_to(self.output).as_posix(),
                         "execution": key in selected_keys, "scope_sites": len(current.get("sites", ()))})
        result = {"schema": VERSION, "scope_count": len(metadata), "published_pages": len(rows),
                  "execution_scene_count": len(selected_keys),
                  "published_step_count": len(cross_reference) - child_count - native_count,
                  "published_child_count": child_count, "published_original_control_count": native_count,
                  "entry": self.manifest.get("entry"),
                  "manifest_sha256": digest(self.manifest_path), "scope_sha256": digest(SCOPE / "场景.jsonl"),
                  "flow_sha256": {name: digest(FLOW / name) for name in ("节点.jsonl", "连接证据.jsonl", "索引.html")
                                  if (FLOW / name).is_file()},
                  "original_index_sha256": digest(self.original_index) if self.originals else None,
                  "legacy_observation_sha256": {p.name: digest(p) for p in self.observation_sources},
                  "input_scene_sha256": {k: digest(self.scenes[k][0]) for k in sorted(selected_keys)}}
        result["native_cursor_targets"] = [
            {"source": self.scenes[key][1]["source"], "scene": self.scenes[key][1]["scene"],
             "coordinate": coordinate, "site": site,
             "readbook": self.pages[key].relative_to(self.output).as_posix() + fragment(cursor_bookmark(coordinate, site)),
             "sources": [{"node_id": origin, "step": step["id"]} for origin, step in sources]}
            for key in sorted(self.cursor_sources) if key in selected_keys
            for (coordinate, site), sources in sorted(self.cursor_sources[key].items())
        ]
        for path, render in expected_outputs.items():
            save(path, render())
        result["step_counts"] = dict(self.counts)
        save(self.output / "逐条对照.jsonl", "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in cross_reference))
        save(self.output / "场景对照.jsonl", "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows))
        save(self.output / "核验摘要.json", json.dumps(result, ensure_ascii=False, indent=2) + "\n")
        save(self.output / "索引.html", index_html(rows, result, self.output))
        return result


def scope_metadata(drafts):
    flow_page = FLOW / "索引.html"
    flow_nodes_file = FLOW / "节点.jsonl"
    flow_nodes = set()
    if flow_nodes_file.is_file() and flow_page.is_file():
        flow_nodes = {row["node_id"] for _, row in jsonl(flow_nodes_file)}
    sites = defaultdict(list)
    for number, row in jsonl(SCOPE / "用点.jsonl"):
        sites[target_id(row)].append((number, row))
    edges = defaultdict(list)
    edge_file = FLOW / "连接证据.jsonl"
    if edge_file.is_file():
        for number, row in jsonl(edge_file):
            edges[row["from"]].append((number, row))
    result = {}
    for number, row in jsonl(SCOPE / "场景.jsonl"):
        if row["status"] != "selected":
            continue
        key = target_id(row)
        result[key] = {"row": row, "row_number": number, "sites": sites[key], "edges": edges[key],
                       "text_doc": drafts.scope_doc(row["source"], row["scene"]),
                       "flow_page": flow_page if key in flow_nodes else None, "flow_nodes": flow_nodes}
    return result


def render_scope(metadata, current):
    row = metadata["row"]
    origin = f'<p>{h(SOURCE_ROLES.get(row["role"], row["role"]))}。{h(row["reason"])}</p>'
    origin += '<p><small>' + link(f"正式收录场景 · 第 {metadata['row_number']} 条", rel_link(current, SCOPE / "场景.jsonl")) + "</small></p>"
    if row["use_policy"] == "site_only":
        origin += "<p>本场仅按下列已登记的位置接入素材。其余记录仍按原场证据查询。</p>"
    sites = []
    for number, site in metadata["sites"]:
        desc = h(site.get("reason") or "")
        pos = f'{h(site.get("coordinate", "原位"))} {h(site.get("offset", ""))}'
        gate = "准入素材" if site.get("admit_assets") else "记录范围限制"
        keys = site.get("asset_keys") or []
        media = (" · " + "、".join(f"<code>{h(x)}</code>" for x in keys)) if keys else ""
        sites.append(f"<strong>{pos} · {gate}</strong>{media}<br>{desc} "
                     + link(f"用点证据 {number}", rel_link(current, SCOPE / "用点.jsonl")))
    if sites:
        origin += "<details><summary>原位、接续控制与素材证据</summary>" + list_html(sites) + "</details>"
    edges = []
    for number, edge in metadata["edges"]:
        to = edge.get("to")
        target = f"<code>{h(to)}</code>" if to else "后继未固定"
        if to and isinstance(to, str) and to in metadata["flow_nodes"] and metadata.get("flow_page"):
            target = link(to, rel_link(current, metadata["flow_page"]) + fragment(to))
        condition = h(flat(edge.get("condition") or ""))
        detail = h(flat(edge.get("source_anchor") or ""))
        grade = edge.get("grade")
        label = EDGE_GRADES.get(grade, "证据级别未登记")
        badge = f'<strong data-edge-id="{h(edge["edge_id"])}" data-edge-grade="{h(grade or "")}">{h(label)}</strong>'
        edges.append(f'{badge} · {h(EDGE_KINDS.get(edge["kind"], edge["kind"]))} → {target} {condition}<br><small>{detail} · '
                     + link(f"边证据 {number}", rel_link(current, FLOW / "连接证据.jsonl")) + "</small>")
    if edges:
        origin += ("<details><summary>流程图连接</summary>"
                   "<p>这些链接用于查阅流程证据。执行后继和门槛见本场的执行步骤。</p>"
                   + list_html(edges) + "</details>")
    return origin


def scope_only(key, metadata, current, output):
    nav = link("全部场景", rel_link(current, output / "索引.html") + fragment(key))
    if metadata.get("flow_page"):
        nav += link("流程图节点", rel_link(current, metadata["flow_page"]) + fragment(key))
    doc = metadata.get("text_doc")
    if doc and metadata["row"]["use_policy"] != "site_only":
        nav += link("查阅用户现有中文稿", rel_link(current, doc[0]))
    base = f"<nav>{nav}</nav>" + render_scope(metadata, current)
    base += "<h2>执行情况</h2><p>正式执行稿尚无此场，暂用正式收录范围定位现有证据。</p>"
    if doc and metadata["row"]["use_policy"] != "site_only":
        base += f"<p>现有中文稿按同源脚本名命中 <code>{h(doc[2]['scene_id'])}</code> 第 {doc[1]} 个场记录。</p>"
    return page(key, "", base)


def index_html(rows, receipt, output=HERE):
    sources = sorted({row["source"] for row in rows})
    options = "".join(f'<option value="{h(s)}">{h(SOURCES.get(s, s))}</option>' for s in sources)
    controls = ('<div class="filters"><label>搜索 <input id="query" type="search" placeholder="场景编号或标题"></label>'
                '<label>来源 <select id="source"><option value="">全部</option>' + options + '</select></label></div>')
    cards = []
    for row in rows:
        tag = "逐条读本" if row["execution"] else "范围证据"
        label = row["title"] or row["scene"]
        note = chapter_opening_bgm_note(row["node_id"], receipt["input_scene_sha256"].get(row["node_id"]))
        note_link = ""
        if note:
            note_link = " · " + link(note["index_label"], quote(row["page"], safe="/") + fragment(BGM_CORRECTION_ANCHOR))
        cards.append(f'<article id="{h(row["node_id"])}" data-source="{h(row["source"])}">'
                     f'<h3>{link(label, quote(row["page"], safe="/"))} <small class="badge">{tag}</small></h3>'
                     f'<small><code>{h(row["node_id"])}</code>{note_link}</small></article>')
    script = """
<script>
const q=document.querySelector('#query'), s=document.querySelector('#source');
const cards=[...document.querySelectorAll('article[data-source]')];
function filter(){ const term=q.value.trim().toLowerCase(); for(const a of cards) a.hidden=
  !!((s.value&&a.dataset.source!==s.value)||(term&&!a.textContent.toLowerCase().includes(term))); }
q.addEventListener('input',filter); s.addEventListener('change',filter);
</script>
"""
    header = (f'<p>共 {receipt["published_pages"]} 场，{receipt["execution_scene_count"]} 场有当前执行稿，'
              f'{receipt["published_step_count"]} 条记录可反查。选择场景查看用户已有正文、动作、触发和出处。</p>'
              '<nav><a href="场景对照.jsonl">场景对照</a><a href="逐条对照.jsonl">逐条对照</a>'
              '<a href="核验摘要.json">核验摘要</a></nav>')
    ot_index = OT_PERFORMANCE / "索引.html"
    if ot_index.is_file():
        header += '<p>' + link("查 OT 逐场原演出", rel_link(output / "索引.html", ot_index)) + '</p>'
    entry = receipt.get("entry")
    if entry:
        entry_rows = [row for row in rows if row["node_id"] == target_id(entry)]
        if entry_rows:
            entrance = quote(entry_rows[0]["page"], safe="/") + fragment(entry["step"])
            header += f"<p>{link('从正式开篇读起', entrance)}</p>"
    return page("Godot 演出读本", header, controls + "".join(cards) + script)


def main():
    parser = argparse.ArgumentParser(description="从固定执行稿和项目现有中文生成可直接双击阅读的页面")
    parser.add_argument("--manifest", type=Path, default=EXEC / "r07/manifest.json")
    parser.add_argument("--text-root", type=Path, default=WORKSPACE)
    parser.add_argument("--corpus", type=Path, default=TEXT_ROOT, help="用户提交的 scene_*.jsonl 所在目录")
    parser.add_argument("--original-index", type=Path, default=ORIGINAL_INDEX)
    parser.add_argument("--output", type=Path, default=HERE)
    parser.add_argument("--scene", help="只输出一个场，使用 Source:原场景键；未渲染的后继改链到执行稿")
    options = parser.parse_args()
    output = options.output.resolve()
    drafts = ChineseDraft(options.text_root, options.corpus)
    reader = Reader(options.manifest, output, drafts, options.original_index.resolve())
    if options.scene and (output / "索引.html").exists():
        raise ValueError("单场渲染请使用新目录，以保留全量索引")
    result = reader.write(scope_metadata(drafts), options.scene)
    print(json.dumps({k: v for k, v in result.items() if k not in {"input_scene_sha256", "native_cursor_targets"}},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
