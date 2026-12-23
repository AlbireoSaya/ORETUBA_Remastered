"""Build the NP original-performance annotations and director pages from pinned evidence."""

import argparse
from collections import Counter, defaultdict
import json
import os
from pathlib import Path

from 核验原语音 import HERE, NP, ROOT, SEM, compact, digest, read, rows, write_artifact

REVIEW = SEM / "np-20261121-review"
ORIGINAL_MEDIA = NP.parents[3] / "游戏资源库/原始媒体/manifest-NP.jsonl"
RULE_BASE = NP / "规则.json"
BODY_REFERENCE = NP.parents[2] / "scene_np.jsonl"
VOICE_MANIFEST = HERE / "原语音用点.jsonl"
VOICE_RECEIPT = HERE / "原语音回执.json"
PRINT_MANIFEST = HERE / "原正文核对.jsonl"
MEMBER_RECEIPT = HERE / "原成员复核.json"
VERSION = "np-r02"


def rule(action, speaker_note, phase, reviews, **contract):
    return {"action": action, "director": speaker_note, "phase": phase, "reviews": reviews, **contract}


RULES = {
    "voice_first_miss": rule(
        "retain_original_voice_request",
        "先查原语音组。首查不命中，原程序以状态 0 返回，继续原指令，本请求不启动新的语音，也不弹提示。",
        "original_lookup", ["voice-archive-availability-r01"],
        guard="first_existence_query == 0",
        effects={"script_status": 0, "new_voice_start": False, "prompt": False},
        anchors={"lookup": ["scrsnd._bp", 0x1223], "guard": ["scrsnd._bp", 0x1228],
                 "missing_return": ["scrsnd._bp", 0x1252], "dispatch_if_zero": ["scrmain._bp", 0x48]},
    ),
    "voice_present": rule(
        "lookup_then_prepare_voice",
        "先查原语音组，命中后才进入再次校验。两查都命中时准备并请求启动原语音。",
        "original_lookup_and_audio_services", ["voice-archive-availability-r01", "native-sound-story-r01"],
        guard="original_cursor_and_voice_config",
        branches={"two_queries_hit": "reach_original_load_and_start",
                  "first_hit_second_miss": "prompt_then_skip_start; negative_reply_enqueues_exit"},
        native_states={"loading": 2, "playback_return": "milliseconds_or_original_result"},
        anchors={"second_query": ["scrdrv._bp", 0x878], "confirmation": ["scrdrv._bp", 0x89A],
                 "play_dispatch": ["scrsnd._bp", 0x1251]},
    ),
    "print": rule(
        "render_original_dialogue_page",
        "先读语音记录并计算可用等待，再以当句原姓名检查同步脸，随后进入文字窗口。手动确认可补齐本页，按住不反复翻页，松开再按可推进。自动播放在文字齐且适用的预计语音条件结束后，才按当次轮询时刻开始停留计时。",
        "input_or_auto_page_task",
        ["original-text-r01", "auto-text-voice-r01", "voice-carry-r01", "original-face-r01", "read-state-original-r01"],
        ordered=[["scrmsg._bp", 0x14AA, "voice_record"], ["scrmsg._bp", 0x14B9, "synchronized_face"],
                 ["scrmsg._bp", 0x14D6, "page_task"]],
        input_gate="C+0x210 && C+0x214",
        input={"revealing": "complete_reveal_if_accepted", "held": "await_release_then_press",
               "ready": "accept_confirm_or_auto_when_enabled", "skip": "has_distinct_immediate_draw_path"},
        auto={"gate": "all_glyphs_drawn && (!voice_wait_permitted || expected_voice_deadline_passed)",
              "dwell_clock": "time_of_check", "return": "following_poll_after_completion_requested"},
        persistence={"read_span": "actual_returned_instruction_range_when_DWORD_0x544_allows",
                     "separate_from": "completed_named_chapter_flag"},
    ),
    "face_bind": rule(
        "set_name_to_face_binding",
        "以原姓名字节登记当场同步脸图键。遇到原空图值时撤去该连结。实际裁图在后续正文回调。",
        "state_write", ["original-face-r01", "original-face-fallback-r02"],
        state="scene_eight_row_per_speaker_mapping",
    ),
    "face_consume": rule(
        "select_and_crop_face_from_current_state",
        "按当句原姓名检查当场绑定，再按原两组场景图块顺序找可用图。原空名或全失配走模式 7。命中后按登记矩形裁图，成功使用槽 31 模式 8。校验失败会保留既有脸句柄，确认结果按原分支消费。",
        "text_callback", ["original-face-r01", "original-face-fallback-r02"],
        inputs=["speaker_CP932_hash", "scene_bindings", "registered_crop", "active_sprite_rows", "validator_result"],
        branches={"empty_or_no_match": "layout_mode_7", "successful_load": "crop_90:1F, slot_31_mode_8",
                  "validator_return_zero": "preserve_old_handle_and_skip_90:10",
                  "confirmed_abort": "same_local_result_plus_exit_queue"},
    ),
    "draw_scene": rule(
        "transition_captured_scene",
        "保留原换场主图、擦图和时长。按前置原工作状态捕获旧画面、准备新画面和提交待批人物，再按眼幕与选择层状态分派。无图的纯色从原逻辑生成。擦图传整数零时绕过擦图库。",
        "foreground_graphics",
        ["stock-graphic-resource-r01", "stock-drawscene-r01", "stock-sprites-lifecycle-r01", "stock-priority-r01"],
        state={"old_capture_slot": 130, "new_capture_slot": 128, "capture_priority_inclusive": 1136},
        gates=["active_eyecatch", "active_choice_overlay", "pending_sprite_batch", "original_cancel_state"],
    ),
    "fade_scene": rule(
        "fade_scene_to_empty_background",
        "按原空场分路准备黑画面并处理旧场转出。眼幕或选择层活动会影响主换场时长与后续退色膜。取消和正常退场走各自的清理入口。",
        "foreground_graphics", ["stock-fadetime-r01", "original-background-transitions-r03"],
        state={"old_capture_slot": 130, "new_capture_slot": 128, "old_capture_priority_inclusive": 1136},
        gates=["DWORD_0x494", "DWORD_0x618", "eyecatch", "choice_overlay"],
    ),
    "draw_bg": rule(
        "draw_original_named_background",
        "用原背景图请求工作槽与绘制参数。后续卷动或波纹在当前有效的背景上开展。",
        "foreground_graphics", ["stock-graphic-resource-r01", "stock-wave-film-r01"],
    ),
    "draw_bustshot": rule(
        "submit_or_draw_bustshot",
        "按原人物槽和实参摆放、替换或提交待批图层。实际提交和捕获先后受原待批状态控制。",
        "foreground_graphics", ["stock-sprites-lifecycle-r01", "stock-graphic-resource-r01"],
        gates=["encoded_load_mode", "pending_batch", "original_slot_state"],
    ),
    "move_bustshot": rule(
        "move_current_bustshot",
        "对原人物槽的活动画件请求移动，保留坐标、增益和时间表达式。",
        "sprite_motion", ["stock-sprites-lifecycle-r01", "stock-sprites-edge-r01"],
    ),
    "fade_bustshot": rule(
        "fade_and_retire_current_bustshot",
        "按当前人物槽的原退场路径处理。活动图层有自己的图形返回、去句柄和位图释放，空槽走空路径。",
        "sprite_motion", ["stock-sprites-lifecycle-r01"],
        branch={"slot_empty": "no_motion_or_release", "active_instant": "release_without_90:29",
                "active_timed": "return_from_motion_then_release_handle"},
    ),
    "recip_bustshot": rule(
        "move_bustshot_out_and_back",
        "从原活动人物的起点移动至原目标，再回到起点。两腿分别使用各次原时值，保留基底取消与局部停止的不同终点。",
        "sprite_motion", ["stock-sprites-edge-r01", "recip-curve-r02"],
        alternatives={"base_cancel": "leave_last_actual_position", "matching_local_stop": "write_destination",
                      "empty_slot": "no_position_request"},
    ),
    "shake_bustshot": rule(
        "start_bustshot_shake",
        "在原人物槽启用抖动任务。正向剧情可在后台任务仍活动时继续。",
        "asynchronous_graphics", ["stock-sprites-edge-r01"],
    ),
    "stop_bustshot_shake": rule(
        "stop_bustshot_shake",
        "按原槽请求结算抖动。正常路径归位并清工作包，活动人物图层保留。",
        "sprite_motion", ["stock-sprites-edge-r01", "original-scope-r11"],
        gates=["active_motion_package", "caller_wait_argument", "DWORD_0x494"],
    ),
    "scroll": rule(
        "start_background_scroll",
        "启动背景卷动后继续处理正文和声音。只有执行到后续等待用点，才检查背景工序的退场。",
        "asynchronous_graphics", ["stock-bgtime-r02"],
        inputs=["x_pixels", "y_pixels", "active_background", "encoded_duration_ms"],
        task_slot=64,
    ),
    "wait_for_scroll": rule(
        "await_background_control_retirement",
        "正常路径等待背景工作槽清理。全局取消可先结束前台等待，由后续调度清掉后台槽。",
        "background_task_condition", ["stock-bgtime-r02"],
        cases={"normal": "background_task_retirement", "DWORD_0x494_nonzero": "foreground_return_can_precede_retirement"},
        task_slot=64, wait_consumer="25E",
    ),
    "wave": rule(
        "wave_current_background",
        "在活动背景上启动原波纹。波纹相位和背景根的有效性须保持原任务语义。",
        "asynchronous_graphics", ["stock-wave-film-r01", "original-background-transitions-r03", "save-ripple-original-r03"],
        state={"base_type": 8, "restore_phase": 0},
    ),
    "film_in": rule(
        "draw_color_overlay",
        "把色膜作为普通图形叠层送入原任务，保留原颜色和强度实参。",
        "graphics_overlay", ["stock-wave-film-r01", "stock-fadetime-r01"],
        overlay_priority=1216,
    ),
    "film_out": rule(
        "fade_out_color_overlay",
        "按原时值撤去色膜，完成后走色膜自己的句柄与记录清理。",
        "graphics_overlay", ["stock-fadetime-r01", "original-background-transitions-r03"],
    ),
    "eyecatch": rule(
        "close_original_eye_overlay",
        "用原眼幕素材上下合拢。许可输入、自然时钟和 488 退出各有原路径，后续换场再按遮层状态处理退出。",
        "graphics_overlay", ["stock-eyetime-r02", "stock-drawscene-r01", "player-guide-original-r02"],
        overlay_priority=1832,
    ),
    "flash": rule(
        "flash_original_color",
        "按次数循环升亮和归零，保留原颜色与强度。原设置禁用时仍提交两段请求，时值降零。",
        "graphics_overlay", ["stock-flash-r01"],
        duration_each_phase="floor(encoded_duration_ms / 2) when original_WORD_0x32 != 0; otherwise 0",
    ),
    "quake": rule(
        "shake_active_graphics",
        "对实际活动的背景和立绘图块分别提交偏移，按原作用域更新并归位。",
        "graphics_motion", ["stock-screenquake-r01"],
        inputs=["active_bustshot_groups", "active_background_slot_64", "encoded_motion_arguments"],
    ),
    "stop_quake": rule(
        "retire_extended_shake",
        "按原后台和等待条件收束现有整场抖动。各图层保持自己的原活动状态和归位请求。",
        "graphics_motion", ["stock-screenquake-r01"],
    ),
    "paired_audio": rule(
        "load_then_start_paired_track",
        "原前奏和循环是同一逻辑行的两项资源，先交双文件准备，再按原门发出启动请求。持续音与音乐可并存。",
        "audio_load_and_start", ["native-sound-story-r01", "native-sound-lifecycle-r03", "music-replacement-r01"],
        physical_channels={"bgm": "logical_lane + 0", "stream_se": "logical_lane + 4"},
        order=["prepare_dual_track", "acknowledge_or_handle_original_load_result", "issue_separate_enable"],
    ),
    "fade_paired_audio": rule(
        "fade_audio_and_schedule_retirement",
        "先发该行增益渐变，为到期处理保留独立后台。正文的 wait 参数为 0，前台等后台启动回执后继续。",
        "asynchronous_audio", ["native-sound-story-r01", "native-sound-lifecycle-r03"],
        termination_gate="global_0x488 || global_0x494 || lane_plus_0x4E",
    ),
    "short_audio": rule(
        "submit_short_effect",
        "按原短音行、次数和间隔送出声音。同一行后续动作须沿用原队列和停止条件。",
        "audio_queue", ["native-sound-story-r01", "queue-lifecycle-r02", "queue-source-overlap-r02"],
        physical_channel="logical_lane + 0x10",
    ),
    "short_audio_fade": rule(
        "fade_short_effect",
        "只对原活动短音行提交自身渐弱，音量为零与撤掉包络有效字是两个时点。",
        "audio_envelope", ["native-sound-story-r01", "queue-source-overlap-r02"],
    ),
    "audio_stop": rule(
        "stop_current_original_audio_lane",
        "按原声音类型和活动逻辑行请求停止，保留原设备行是否存在和允许停止的门限。",
        "audio_state", ["native-sound-story-r01", "native-sound-lifecycle-r03", "queue-source-overlap-r02"],
    ),
    "wait": rule(
        "timed_wait_with_original_input",
        "取原时值与原输入许可。等待可因到期或许可输入结束；取消由原接收过程决定，普通定时等待与音频工作队列的取消消费不同。",
        "input_or_clock", ["stock-wait-r01", "wait-producers-r02", "original-text-r01", "native-sound-lifecycle-r03"],
        worker="Sys80:5C", conditions=["timer_elapsed", "valid_input", "queued_original_cancellation"],
        outcomes={"input": 1, "ordinary_wait_cancellation": 0},
    ),
    "font": rule(
        "set_original_font_size",
        "沿用配置字体族，按原调用改字号。原字形测量对下一页排版生效。",
        "state_write", ["original-text-r01", "original-text-library-r01"],
    ),
    "chapter_call": rule(
        "enter_original_named_chapter_or_skip",
        "具名原章由原父帧调用。初见或选择继续时进入正文，正常返回才随对应路径登记章名。已读且允许跳章时，确认跳过会直接回原控制器后继。",
        "route_control", ["original-call-return-r01", "read-state-original-r01", "read-no-first-scene-r01"],
        branches={"new_or_no": "framework_F0_and_register_after_normal_child_return",
                  "permitted_yes": "skip_child_F0_and_named_registration"},
    ),
    "choice": rule(
        "await_original_story_choice",
        "等待原选择界面确认，按该处原选项顺序写结果并执行对应分路。有效结果、取消和读档或关窗分开处理。",
        "player_choice", ["branches-original-r01", "original-choice-masks-r01", "branches-key-input-r01"],
    ),
    "date_and_tone": rule(
        "update_current_scene_metadata",
        "保存原章名、日期或时段值。后续符合调用条件时才使用日期图、章标或时色遮罩。",
        "state_write", ["metadata-original-r01", "read-no-first-scene-r01"],
    ),
    "credits": rule(
        "preserve_original_credits_step",
        "沿原片尾分路消费当前请求、跳过与返回状态。首见、此前看过和本次从已读章跳过是不同路径。",
        "ending", ["end-source-order-r02", "ending-roll-r01", "ending-media-r01", "original-return-r01"],
    ),
    "selector": rule(
        "preserve_original_work_selector",
        "作品选择模块先接收原事件和结果。负值取消；值 1 经标题索引表进入明日香篇控制器。",
        "player_menu", ["original-return-r01", "original-start-r03"],
        selected_work_index=1, known_physical_button_hit=False,
    ),
    "fade_ss": rule(
        "enter_fadess_connection",
        "开篇从原 F0 父帧进入 FadeSS，请求可跳过的 300 毫秒退场后还给父帧。",
        "route_graphics_connection", ["original-call-return-r01", "stock-fadetime-r01"],
        encoded_fade_ms=300,
    ),
    "body_control": rule(
        "retain_original_control_instruction",
        "维持本位置的原操作数、原后继与父帧关系。以原后继读取实际分支。",
        "route_control", ["original-scope-r11"],
    ),
}

NAMED = {
    "_CallEx": "chapter_call",
    "_DrawBG": "draw_bg", "_DrawBS": "draw_bustshot", "_DrawFilm": "film_in", "_DrawScene": "draw_scene",
    "_EyeCatchIn": "eyecatch", "_FadeBG": "body_control", "_FadeBGM": "fade_paired_audio",
    "_FadeBS": "fade_bustshot", "_FadeFilm": "film_out", "_FadeScene": "fade_scene",
    "_FadeSE": "short_audio_fade", "_FadeStreamSE": "fade_paired_audio", "_Flash": "flash", "_Font": "font",
    "_MoveBS": "move_bustshot", "_PlayBGM": "paired_audio", "_PlaySE": "short_audio",
    "_PlayStreamSE": "paired_audio", "_Quake": "quake", "_QuakeEx": "quake", "_RecipBS": "recip_bustshot",
    "_ScrollBG": "scroll", "_SetBustshotForSynchronizedFaceDrawing": "face_bind", "_SetDate": "date_and_tone",
    "_SetSceneName": "date_and_tone", "_SetTimeZone": "date_and_tone", "_ShakeBS": "shake_bustshot",
    "_StopBGM": "audio_stop", "_StopQuakingEx": "stop_quake", "_StopSE": "audio_stop",
    "_StopShakingBS": "stop_bustshot_shake", "_StopStreamSE": "audio_stop", "_StopVoice": "audio_stop",
    "_Wait": "wait", "_WaitToFinishBGControlling": "wait_for_scroll",
    "_WaitToFinishVoice": "body_control", "_WaveBG": "wave",
}

CHOICE_LABELS = {
    "ribbon": "蝴蝶结", "cat_ears": "猫耳", "headdress": "头饰", "nose_glasses": "鼻眼镜",
    "S": "S", "M": "M", "DoM": "ドM", "weak": "气弱",
}

ENDING_AT = {
    0x244: {"director": "检查片尾已见旗 1921。已见时跳往 CODE 0x2EC，初见继续到片尾插图和原语音。",
            "check": {"flag": 1921, "skip_if_set_CODE": 0x2EC}},
    0x268: {"director": "初见路径请求 XXX02A，原转换时值为 1200 毫秒。",
            "args": ["XXX02A", 1200]},
    0x418: {"director": "在音乐逻辑行 0 请求 ed_ore，目标增益 128、渐变 250 毫秒。文件自身非循环。",
            "args": {"name": "ed_ore", "logical_lane": 0, "gain": 128, "fade_ms": 250,
                     "loop": False, "file_duration_ms": 297893}},
    0x430: {"director": "请求处理选择遮层，时值 300 毫秒。只有原选择对象有效时才淡出并释放其位图。", "args": [300]},
    0x450: {"director": "读取 END_STAFF 尺寸，原文件为 421×6531，尺寸写回原局部地址。",
            "args": {"resource": "END_STAFF", "source_name_local": 0x100, "output_size_local": 0x108,
                     "actual_size": [421, 6531]}},
    0x57C: {"director": "建立片尾字幕精灵。正常请求 293800 毫秒的直线滚动，预置原跳过条件时即时下达同一终点。",
            "args": {"source": "END_STAFF", "sprite_slot": 1, "start_xy": [-210, 360],
                     "roll_ms": 293800, "endpoint_xy_q16": [-13762560, -451608576]}},
    0x690: {"director": "片尾局部工作值 1900 设为 1，原控制继续返回父调用。", "args": [1900, 1]},
    0x6B8: {"director": "自片尾辅助子过程返回原父帧的 CODE 0x94。随后在 CODE 0xA8 调用原输入恢复门。",
            "return_CODE": 0x94, "next_player_state_check_CODE": 0xA8},
}


def push_values(event):
    p = event["parameters"] or {}
    if call := p.get("call"):
        result = []
        for operand in reversed(call["callee_pop_order_expressions"]):
            if operand["kind"] == "integer_literal" or (
                operand["kind"] == "source_binary_expression" and operand.get("value_i32") is not None
            ):
                result.append(operand["value_i32"])
            elif operand["kind"] == "source_string" and operand.get("safe_ascii_identifier") is not None:
                result.append(operand["safe_ascii_identifier"])
            else:
                result.append(operand)
        return result
    return p.get("raw_operands", [])


def safe_relative(path, relative_to):
    return os.path.relpath(path, relative_to).replace("\\", "/")


def pinned(path):
    return {"path": str(path), "sha256": digest(path)}


def location(site):
    if site["coordinate"] == "FILE":
        return f"FILE 0x{site['FILE']:X}"
    return f"CODE 0x{site['offset']:X} / FILE 0x{site['FILE']:X}"


def line_identity(event, original_print):
    value = (event["original"] or {}).get("line_ref")
    if not value:
        return None
    assert original_print["body_scene"] == value["scene"] and original_print["body_seq"] == value["seq"]
    return {**{k: value[k] for k in ("scene", "seq", "script", "lineno", "jp_sha256", "cn_sha256", "cn_origin")},
            "original_text_cp932_sha256": original_print["original_text_cp932_sha256"],
            "original_window_text_kind": original_print["original_window_text_kind"],
            "original_speaker": original_print["original_speaker"],
            "original_speaker_cp932_sha256": original_print["original_speaker_cp932_sha256"],
            "formal_speaker_label_matches_original": original_print["old_formal_speaker_matches"]}


def asset_rows(site, event, original_media, voices):
    records = []
    for use in event["resources"]:
        assert use["site"] == event["site"], (event["scene"], site, use["use_id"])
        key = use["asset_key"]
        row = {k: use[k] for k in ("source", "scene", "site", "use_id", "name", "role", "kind", "status", "condition")}
        row["original_asset_key"] = key
        recipe = use["binding"].get("recipe")
        if recipe:
            row["original_recipe"] = recipe
        if key and use["resolved"]:
            original = original_media[key]
            assert original["status"] == "available", key
            row["relation"] = "original_physical_source_available"
            row["original_media"] = {k: original[k] for k in ("path", "sha256", "original_sha256", "media_format", "representation")}
            row["original_media"].update({k: original[k] for k in ("width", "height", "embedded_anchor", "rgba8_sha256") if k in original})
            row["final_binding"] = "await_synchronization_from_asset_owner"
        elif use["role"] == "synchronized_face_choice":
            row["relation"] = "select_original_asset_or_original_mode7_at_current_state"
            row["selector_rule"] = "face_consume"
            row["final_binding"] = "dynamic_original_state_required"
        elif use["status"] == "missing":
            assert use["use_id"] in voices and voices[use["use_id"]]["lookup_rule"] == "np.voice.1a8.first_miss"
            row["relation"] = "source_name_absent_at_verified_lookup"
            row["final_binding"] = "no_verified_original_payload"
        else:
            assert use["role"] in ("graphic_procedure", "generated_solid_scene", "default_wipe"), use
            row["relation"] = "original_procedure_with_no_independent_file"
            row["final_binding"] = "procedure"
        if use["use_id"] in voices:
            voice = voices[use["use_id"]]
            row["voice_proof_by_use_id"] = use["use_id"]
            if voice["offline_playability"]:
                row["original_ogg_sha256"] = voice["offline_playability"]["ogg_sha256"]
        records.append(row)
    return records


def semantic_rule(scene_member, event, voice):
    op = event["operation"]
    if voice:
        return "voice_present" if voice["verified_retail_archive"] else "voice_first_miss"
    if op == "np.op.140":
        return "print"
    if op == "np.choice":
        return "choice"
    if op.startswith("np.call."):
        return NAMED[op.removeprefix("np.call.")]
    if scene_member == "end_oretuba" and op.startswith("np.op."):
        return "credits"
    if scene_member in ("title._bp", "scnrslct._bp"):
        return "selector"
    if scene_member == "fadess":
        return "fade_ss"
    return "body_control"


def pointed_args(args):
    return "、".join(
        str(value) if not isinstance(value, dict) else
        f"原表达式@0x{value['source_code_offset']:X}" for value in args)


def phrase(sem, assets, voice):
    key = sem["rule"]
    args = sem["encoded_push_order"]
    if voice:
        name = voice["requested_name"]
        if voice["lookup_rule"] == "np.voice.1a8.first_miss":
            action = f"请求 {name}。本版首查未命中，以状态 0 继续，本次没有新语音。"
        else:
            info = voice["offline_playability"]
            action = f"请求 {name}。原档命中，声音为条件播放。原采样头折算 {info['bw_floor_milliseconds']} ms。"
        if voice["following_print"]:
            after = voice["following_print"]
            action += f"同一原设句指向正文第 {after['line_ref']['seq']} 行（CODE 0x{after['site']['CODE']:X}）。"
        if voice["request_kind"] == "ending_voice":
            action += "它只在片尾首见条件下请求。"
        return action
    if key == "print":
        line = sem["line_ref"]
        who = line["original_speaker"]
        nameplate = f"原名牌「{who}」" if who else "原名牌为空"
        action = f"显示第 {line['seq']} 行正文，{nameplate}，沿原文字任务等输入或自动翻页。"
        if any(u["role"] == "synchronized_face_choice" for u in assets):
            action += "同步脸由当时原姓名和活动图层决定。"
        elif any(u["role"] == "synchronized_face_crop" for u in assets):
            action += "适用时按原登记裁框显示同步脸。"
        return action
    if key == "choice":
        choice = sem["continuation"]["choice"]
        summary = "、".join(f"{CHOICE_LABELS[x]} → {target}" for x, target in zip(choice["options"], choice["targets"]))
        return f"等原选择结果。{summary}。"
    if key == "paired_audio":
        return f"给逻辑行 {args[0]} 准备 {args[1]} 和 {args[2]}。原循环值 {args[3]}，增益 {args[4]}，入场时值 {args[5]} ms，再走原启用门。"
    if key == "fade_paired_audio":
        return f"请求逻辑行 {args[0]} 渐弱 {args[1]} ms。原 wait={args[2]}，确认任务启动后继续剧情。"
    if key == "wait":
        return f"请求等待 {args[0]} ms，原输入参数 {args[1]}。按原时钟、许可输入或取消结果推进。"
    if key == "scroll":
        return f"后台开始横向 {args[0]}、纵向 {args[1]} 的卷动，原请求 {args[4]} ms。此处继续处理正文与声音。"
    if key == "face_bind":
        operand = args[1]
        return f"登记同步脸图键 {operand}，供后续正文的原姓名回调选择。"
    if key == "flash":
        return f"请求颜色 #{args[1]:06X} 闪光 {args[0]} 次，强度 {args[2]}，每次原时值 {args[4]} ms。原配置可能将时值化为零。"
    if key == "chapter_call":
        return f"具名调用 {args[0]}。根据该章已读位与配置处理入场，原父帧等子场返回或原确认跳过。"
    if detail := sem.get("original_detail"):
        return detail["director"]
    if key == "selector":
        return sem["label"] + "。作品序号 1 经标题分派进入 start_oretuba。"
    if key == "draw_scene":
        pictures = {asset["role"]: asset["name"] for asset in assets}
        background = pictures.get("scene_main", pictures.get("generated_solid_scene", "原主图"))
        wipe = pictures.get("scene_wipe")
        wipe_note = f"擦除图用 {wipe}。" if wipe else "以原零擦图分支处理。"
        action = f"请求换入 {background}，原时值 {args[7]} ms。{wipe_note}"
        if detail := sem.get("verified_scene_variant"):
            action += f"眼幕活动且无选择遮层时，主切换取 {detail['main_transition_ms']} ms，眼幕退出用 {detail['eye_exit_ms']} ms。"
        return action
    if key in ("credits", "body_control"):
        if branch := sem["continuation"].get("branch"):
            return f"按原选择子 {branch['selector']} 求值，命中走 CODE 0x{branch['target_code']:X}，另一支沿原顺序继续。"
        if child := sem["continuation"].get("target_member"):
            return f"把原后继压入父帧，由解释器装入 {child} 并向该成员交接。"
        return sem["label"] + ("，原实参 " + pointed_args(args) if args else "") + "。"
    return RULES[key]["director"] + (" 原压栈值为 " + pointed_args(args) + "。" if args else "")


def semantic_site(member, event, voices, original_media, voice_by_print, print_row):
    original_site = event["site"]
    site = original_site["offset"]
    assets = asset_rows(site, event, original_media, voices)
    voice, = [None] if not any(r["use_id"] in voices for r in assets) else [
        voices[r["use_id"]] for r in assets if r["use_id"] in voices
    ]
    kind = semantic_rule(member, event, voice)
    args = push_values(event)
    out = {"site": original_site, "operation": event["operation"], "label": event["label"], "rule": kind,
           "encoded_push_order": args, "cursor_condition": event["condition"], "continuation": event["next"],
           "source_evidence": event["evidence"], "resource_use_ids": [u["use_id"] for u in assets]}
    if print_row:
        value = line_identity(event, print_row)
        out["line_ref"] = value
        for asset in assets:
            if asset["role"] in ("synchronized_face_choice", "synchronized_face_crop"):
                assert asset["original_recipe"]["speaker_sha256"] == value["original_speaker_cp932_sha256"]
    if voice:
        out["voice_request"] = {"use_id": voice["use_id"], "following_print": voice["following_print"]}
        if voice["request_kind"] == "ending_voice":
            out["voice_request"]["source_gate"] = {"flag": 1921, "equals": 0, "predicate_CODE": 0x244,
                                                    "skip_to_CODE": 0x2EC}
    if original_site["coordinate"] == "CODE" and (prior := voice_by_print.get(site)):
        assert kind == "print", (member, site)
        out["voice_setup_use_id"] = prior["use_id"]
    if member == "a01_b0" and event["operation"] == "np.call._DrawScene" and site == 0x56F4:
        out["verified_scene_variant"] = {"guard": "eyecatch active and choice overlay inactive",
                                         "main_transition_ms": 0, "eye_exit_ms": 500, "following_print_CODE": 0x573C,
                                         "review": "player-guide-original-r02"}
    if member == "end_oretuba" and site in ENDING_AT:
        out["original_detail"] = ENDING_AT[site]
    out["director"] = phrase(out, assets, voice)
    return out, assets


def render_scene(member, scene, annotated, base, by_use, raw_ref):
    count = Counter(r["rule"] for r in annotated)
    voice_count = sum(1 for item in annotated if item["rule"].startswith("voice_"))
    intro = [f"# NavelPlus · {member}", "", scene["scope"]["reason"], "",
             f"原成员身份为 `{scene['scene']}`。本稿依原位排列，分支以原谓词与父帧推进。",
             f"[原始逐位机读记录]({raw_ref}) · [本场语义数据]({member}.json) · "
             f"[原台词与译文来源]({safe_relative(BODY_REFERENCE, HERE / '各场')})", ""]
    if voice_count:
        intro.extend([f"本场有 {count['voice_present']} 次查得原声音的请求和 {count['voice_first_miss']} 次首查缺件请求。",
                      "同一画面内的音乐、短音与已经开始的语音按各自状态继续。", ""])
    special = {
        "start_oretuba": "篇首经原入口标签派发。普通首次进入先走前置处理，再到 A01_A0。换装保存值决定 A06_B1 至 B4。"
                         "午夜主选择的 D/E 先走各自正文、再回选 S/M，最后汇合 A06_A0。",
        "end_oretuba": "原先消费首次观看条件、片尾插图与声音，再以自己的时钟滚动 END_STAFF。"
                       "普通滚动请求 293800 ms，片尾音乐源长 297893 ms，各走自己的结束条件。"
                       "通关登记、回看恢复和待跨档时的标题处理沿各自原入口。",
        "a03_b0": "BG63 先进入场景，随后卷动与正文并行。到独立等待处，才以原任务退场条件继续。",
        "a06_a0": "BG19 纵向卷动仍可伴随正文，到后续等待位置才消化后台任务。",
        "title._bp": "本场只保留明日香入口的获准原位。作品序号 1 来自解释器的原事件分派。",
        "scnrslct._bp": "在选作器的返回位置读取作品值。选择结果 1 才进入明日香篇，负结果供标题处理取消。",
        "fadess": "A01_A0 从原 F0 呼叫此公共短场，采用原可略过的 300 毫秒退场，再返回原父帧。",
    }.get(member)
    if special:
        intro.extend([special, ""])
    intro.extend([f"原位记录 {base['events']} 条，其中以下 {len(annotated)} 条直接供导演查阅。", "",
                  "| 原址 | 演出和等待 | 原素材请求 |",
                  "| --- | --- | --- |"])
    for item in annotated:
        media = [
            "`" + by_use[i]["name"] + "`"
            for i in item["resource_use_ids"]
            if by_use[i]["role"] not in ("graphic_procedure", "synchronized_face_choice")
        ]
        action = item["director"].replace("|", r"\|")
        pos = location(item["site"])
        intro.append(f"| <a id=\"{item['site']['coordinate'].lower()}-{item['site']['offset']}\"></a>{pos} | {action} | {'、'.join(media)} |")
    return "\n".join(intro + [""])


def index_scene(entry, original_media, voices, prints):
    source_path = NP / entry["machine"]
    assert digest(source_path) == entry["sha256"]
    assert digest(NP / entry["reader"]) == entry["reader_sha256"]
    scene = read(source_path)
    member = scene["scene"].rsplit(":", 1)[1]
    assert len(scene["events"]) == entry["events"] and not scene["other_uses"]
    this_voices = [v for v in voices.values() if v["scene"] == scene["scene"]]
    voice_by_print = {r["following_print"]["site"]["CODE"]: r for r in this_voices if r["following_print"]}
    assert len(voice_by_print) == sum(r["request_kind"] == "story_voice" for r in this_voices)
    annotated, assets, pending = [], [], []
    for event in scene["events"]:
        if not event["reader"]:
            assert not event["resources"], (member, event["site"])
            continue
        print_row = prints[(scene["scene"], event["site"]["offset"])] if event["operation"] == "np.op.140" else None
        sem, links = semantic_site(member, event, voices, original_media, voice_by_print, print_row)
        annotated.append(sem)
        assets.extend(links)
        for item in event["open_items"]:
            if isinstance(item, dict) and item.get("id") == "source_asset_missing":
                continue
            pending.append({"scene": scene["scene"], "site": event["site"], "open_issue": item})
    assert len(annotated) == entry["readable"] and len(assets) == entry["uses"]
    by_use = {r["use_id"]: r for r in assets}
    assert len(by_use) == len(assets)
    assert {r["voice_setup_use_id"] for r in annotated if "voice_setup_use_id" in r} == {
        r["use_id"] for r in this_voices if r["request_kind"] == "story_voice"
    }
    rel = safe_relative(source_path, HERE / "各场")
    doc = {"version": VERSION, "source": "NP", "scene": scene["scene"], "scope": scene["scope"],
           "original_baseline": {"path": rel, "sha256": entry["sha256"], "source_sha256": scene["original_scene"]["content_sha256"],
                                 "all_original_records": entry["events"], "director_sites": len(annotated)},
           "original_control": scene["control"]["control_links"],
           "sites": annotated}
    return member, doc, render_scene(member, scene, annotated, entry, by_use, rel), assets, pending


def format_json(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def write_scene_artifact(name, data, write):
    # Earlier partial runs can leave fully formed scene files. Reuse only byte-identical outputs.
    return write_artifact(name, data, write and not (HERE / name).exists())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="create a fresh result; refuses overwrite")
    args = parser.parse_args()
    evidence = {name: pinned(REVIEW / name / "review.md") for name in sorted({
        item for value in RULES.values() for item in value["reviews"]
    })}
    orig = read(VOICE_RECEIPT)
    assert digest(VOICE_MANIFEST) == orig["use_manifest_sha256"]
    assert digest(PRINT_MANIFEST) == read(MEMBER_RECEIPT)["print_sites_sha256"]
    assert BODY_REFERENCE.is_file(), BODY_REFERENCE
    assert digest(NP / "逐场索引.jsonl") == orig["base_index_sha256"]
    assets_by_key = {r["asset_key"]: r for r in rows(ORIGINAL_MEDIA)}
    voices = {r["use_id"]: r for r in rows(VOICE_MANIFEST)}
    prints = {(r["scene"], r["site"]["CODE"]): r for r in rows(PRINT_MANIFEST)}
    assert len(prints) == 1877
    scenes, resources, pending, sites = [], [], [], Counter()
    if args.write:
        (HERE / "各场").mkdir(exist_ok=True)
    for entry in rows(NP / "逐场索引.jsonl"):
        member, doc, prose, uses, needs = index_scene(entry, assets_by_key, voices, prints)
        machine, reader = f"各场/{member}.json", f"各场/{member}.md"
        scenes.append({
            "scene": entry["scene"], "source": "NP", "machine": machine,
            "machine_sha256": write_scene_artifact(machine, format_json(doc), args.write), "reader": reader,
            "reader_sha256": write_scene_artifact(reader, prose, args.write),
            "original_sha256": entry["sha256"], "original_records": entry["events"],
            "director_sites": len(doc["sites"]), "resource_uses": len(uses),
        })
        sites.update(item["rule"] for item in doc["sites"])
        resources.extend(uses)
        pending.extend(needs)

    assert len(scenes) == 32 and sum(item["original_records"] for item in scenes) == 44460
    assert sum(sites.values()) == 3901 and sites["print"] == 1877 and sites["choice"] == 4
    assert (sites["voice_first_miss"], sites["voice_present"]) == (574, 68)
    assert len(resources) == len({r["use_id"] for r in resources}) == 2349
    assert len(pending) == 8
    files = {
        "原位语义规则.json": format_json({"version": VERSION, "rules": RULES, "review_evidence": evidence,
                                        "base_rules": pinned(RULE_BASE), "voice_receipt": pinned(VOICE_RECEIPT)}),
        "逐场索引.jsonl": "".join(compact(r) + "\n" for r in scenes),
        "原位素材用点.jsonl": "".join(compact(r) + "\n" for r in resources),
        "原位控制待验.jsonl": "".join(compact(r) + "\n" for r in pending),
        "索引.md": "\n".join(["# NavelPlus 逐场导演稿", "", "| 原场 | 原位记录 | 导演用点 |",
                              "| --- | ---: | ---: |",
                              *[f"| [{r['scene'].rsplit(':', 1)[1]}]({r['reader']}) | {r['original_records']} | {r['director_sites']} |"
                                for r in scenes], ""]),
    }
    checksums = {path: write_artifact(path, content, args.write) for path, content in files.items()}
    receipt = {
        "version": VERSION, "source": "NP", "scenes": len(scenes),
        "original_records": sum(r["original_records"] for r in scenes), "director_sites": sum(sites.values()),
        "site_counts": dict(sorted(sites.items())),
        "resource_counts": dict(sorted(Counter(r["relation"] for r in resources).items())),
        "asset_binding_counts": dict(sorted(Counter(r["final_binding"] for r in resources).items())),
        "original_use_count": len(resources), "pending_menu_hit_sites": len(pending),
        "input_files": {"voice": pinned(VOICE_MANIFEST), "source_body": pinned(BODY_REFERENCE),
                        "original_print_operands": pinned(PRINT_MANIFEST), "original_member_receipt": pinned(MEMBER_RECEIPT),
                        "original_media": pinned(ORIGINAL_MEDIA), "r01_index": pinned(NP / "逐场索引.jsonl")},
        "files_sha256": checksums, "coverage": "original source bytes and prior controlled evidence",
        "continuous_original_playback": "not_observed_in_this_package",
    }
    print(compact({"scenes": len(scenes), "original_records": receipt["original_records"],
                   "director_sites": receipt["director_sites"], "asset_uses": len(resources),
                   "receipt_sha256": write_artifact("逐场复核.json", format_json(receipt), args.write)}))


if __name__ == "__main__":
    main()
