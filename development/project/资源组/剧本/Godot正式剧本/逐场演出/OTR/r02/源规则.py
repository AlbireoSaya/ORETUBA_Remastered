"""OTR r02 的原作规则。此模块只读取和解释素材与剧本证据。"""

from __future__ import annotations

import hashlib
import struct


def sha(data):
    return hashlib.sha256(data).hexdigest()


def offset(call):
    return call["coordinate"]["start"]


def native(call):
    return call["operation"]["native"]


def flag(index, element=0):
    return {"bank": 0, "index": index, "element": element}


def rule(name, zh, evidence, **fields):
    return {"rule": name, "zh": zh, "evidence": evidence, **fields}


def expression(call, data, inline_relocs, kind):
    if kind == "standalone":
        frame = call["parameters"]["expression"]
        start = frame["code_start"]
        return data[start:start + frame["code_size"]], frame["relocations"]
    if kind == "condition":
        frame = call["condition"]["native"]
        raw = bytes.fromhex(frame["raw_hex"])
    else:
        raw = bytes.fromhex(call["parameters"]["wire_record"][0]["data_hex"])
    length = int.from_bytes(raw[:2], "little")
    return raw[2:2 + length], inline_relocs(raw)


def shape(code, relocs):
    normalized = bytearray(code)
    for item in relocs:
        struct.pack_into("<I", normalized, item["slot_offset"], 0)
    return bytes(normalized), [(r["group"], r["slot_offset"]) for r in relocs]


def verified_expression(call, data, inline_relocs, kind):
    code, relocs = expression(call, data, inline_relocs, kind)
    field = "effect" if kind == "op4" else kind
    assert sha(code) == call["original_control_decoding"][field + "_vm"]["code_sha256"]
    return code, relocs


def static_control(call, data, inline_relocs):
    cond = call["condition"]["native"]
    result = []
    if cond and cond["kind"] == "array":
        result.append(rule("flag_condition", "取原声明元素的完整 32 位值判断非零。",
                           "control-flow-r02", flag=flag(cond["bank_index"], cond["element_index"]),
                           op0_jumps_on_false=native(call) == "op0"))
    dec = call["original_control_decoding"] or {}
    op = native(call)
    if "condition_vm" in dec:
        code, reloc = verified_expression(call, data, inline_relocs, "condition")
        if len(code) == 44:
            words = struct.unpack("<11I", code)
            refs = {(r["group"], r["slot_offset"]): r["index"] for r in reloc}
            temporaries = {(g, pc): i for (g, pc), i in refs.items() if g != 0}
            if ((words[0], words[3], words[7], words[8], words[10]) == (32, 45, 31, 0, 1)
                    and len(refs) == 4 and (0, 4) in refs
                    and temporaries == {(2, 36): 0, (4, 8): 16, (4, 24): 32}):
                index, value = refs[(0, 4)], words[5]
                result.append(rule("flag_equals", f"原条件为 G{index} 等于 {value}。",
                                   "control-flow-r02", flag=flag(index), equals_u32=value,
                                   op0_jumps_on_false=native(call) == "op0"))
        if len(code) == 40:
            words = struct.unpack("<10I", code)
            refs = {(r["group"], r["slot_offset"]): r["index"] for r in reloc}
            temporaries = {(g, pc): i for (g, pc), i in refs.items() if g != 0}
            if ((words[0], words[3], words[6], words[7], words[9]) == (32, 23, 31, 0, 1)
                    and len(refs) == 4 and (0, 4) in refs
                    and temporaries == {(2, 32): 0, (4, 8): 16, (4, 20): 28}):
                index = refs[(0, 4)]
                result.append(rule("flag_equals", f"原条件为 G{index} 等于 0。",
                                   "control-flow-r02", flag=flag(index), equals_u32=0,
                                   op0_jumps_on_false=op == "op0"))
    if "effect_vm" in dec and not dec["effect_vm"]["decoded_native_calls"]:
        code, reloc = verified_expression(call, data, inline_relocs, "op4")
        if len(code) == 20 and len(reloc) == 1 and (reloc[0]["group"], reloc[0]["slot_offset"]) == (0, 8):
            words = struct.unpack("<5I", code)
            if words[0] == 31 and words[3:] == (1, 0):
                index, value = reloc[0]["index"], words[1]
                result.append(rule("direct_flag_assignment", f"向原 G{index} 写入 {value}。",
                                   "control-flow-r02", flag=flag(index), write_u32=value))
    if op == "op3":
        control, = call["next"]["control"]
        result.append(rule("same_tob_relative_jump", "按原正文基址加当前位移，在同一 TOB 内跳转。",
                           "control-flow-r02", target=control["target"],
                           coordinate_base=control["coordinate_base"], relative=control["relative_operand"]))
    if op == "op8" and any(edge["kind"] == "original_named_branch" for edge in call["next"]["control"]):
        edge = next(edge for edge in call["next"]["control"] if edge["kind"] == "original_named_branch")
        result.append(rule("original_named_scene_load", "原条件通过才请求具名后继，原装入成功才进目标正文。",
                           "control-flow-r02", target=edge["target"]))
    return result


def preview_rules(calls, vm_templates, data, relocs):
    gate, selector = (
        next(c for c in calls if native(c) == op and any("vm_result" in u["id"] for u in c["unresolved"]))
        for op in ("op4", "standalone_expression")
    )
    overlay = next(c for c in calls if native(c) == "op127")
    by_offset = {offset(c): c for c in calls}
    checked = {}
    for name, call, kind, native_call, write in [
        ("gate", gate, "op4", [28, 9], [80, 31, 717]),
        ("selector", selector, "standalone", [40, 58], [64, 31, 719]),
    ]:
        code, marks = verified_expression(call, data, relocs, kind)
        assert shape(code, marks) == vm_templates[name], (call["scene"], offset(call))
        index = next(r["index"] for r in marks if r["group"] == 0 and r["index"] != write[2])
        field = "effect_vm" if kind == "op4" else "standalone_vm"
        dec = call["original_control_decoding"][field]
        assert dec["decoded_native_calls"] == [native_call] and dec["direct_G0_writes"] == [write]
        checked[name] = index
    read, pick = checked["gate"], checked["selector"]
    test = by_offset[gate["coordinate"]["end"]]
    local_end = by_offset[overlay["coordinate"]["end"]]
    assert native(test) == "op0" and test["original_control_decoding"]["condition_ref"] == [717, 0]
    assert native(local_end) == "op8" and local_end["original_control_decoding"]["condition_ref"] == [716, 0]
    assert overlay["parameters"]["wire_record"][0]["bank_index"] == 719
    yes = next(x["target"] for x in local_end["next"]["control"] if x["kind"] == "local_jump_on_true")
    no = next(x["target"] for x in local_end["next"]["control"] if x["kind"] == "fallthrough_on_false")
    assert native(by_offset[yes["offset"]]) == "op8" and native(by_offset[no["offset"]]) == "op3"
    representative = gate["scene"] == "s03c_06a.tob"
    return {
        offset(gate): rule(
            "preview_visited_gate",
            f"预览开关 F1F 与本场已到达位 G{read} 按位相与，写入 G717。",
            "voice-source-r03", read=flag(read), write=flag(717), native_slot=9, args=[0, 13],
            cfg="APP+F1F", operator="bitwise_and", applies_to="verified_bytecode_shape"),
        offset(selector): rule(
            "preview_next_declaration_index",
            f"用原声明 G{pick} 的地址查原表，索引写 G719，未命中返回 −1。",
            "source-usage-boundaries-r02", declaration=flag(pick), write=flag(719),
            native_slot=58, args=[10, {"address_of": flag(pick)}, 0],
            missing_index=-1, applies_to="verified_bytecode_shape"),
        offset(overlay): rule(
            "preview_modal",
            "读取 G719 打开原回访预览。原确认结果影响 G716，后继由下一条原指令取样。",
            "source-06a-revisit-r02" if representative else "preview-source-r02",
            selector=flag(719), result_flag=flag(716), acceptance={"yes": 0, "no": 1},
            pending="native_modal", result_branch=offset(local_end), representative=representative,
            may_skip={"source": yes, "test": "G716!=0"},
            may_continue={"source": no, "test": "G716==0"}),
    }


def service_rules(call, calls_by_offset, eye, media_caller):
    child = call["system_service_calls"][0]
    name = child["literal_child"]
    assert child["mode"] == 2 and child["native_slot"] == 0
    exp = call["parameters"]["expression"]
    dec = call["original_control_decoding"]["standalone_vm"]
    assert [slot for _, slot in dec["decoded_native_calls"]] == [676, 0]
    assert dec["decoded_native_calls"][-1][0] == child["instruction_pc"]
    assert call["resources"] and all(
        use["binding"]["instruction_offset"] == child["instruction_pc"] for use in call["resources"]
    )
    if name == "EyeCatch":
        assert eye["system_expression"] == offset(call)
        guard = calls_by_offset[eye["leading_guard"]]
        assert guard["coordinate"]["sha256"] == eye["guard_raw_sha256"]
        assert guard["coordinate"]["end"] == offset(call)
        assert eye["fallthrough"] == eye["guard_skip"] == call["coordinate"]["end"]
        assert eye["parent_vm_saved_TOB_offset"] == exp["code_start"] + child["instruction_pc"] + 28
        args = call["resources"][0]["condition"]["arguments"]
        assert args["G751"] == eye["G751_slots"] and args["guard_offset"] == offset(guard)
        assert all(use["condition"]["arguments"] == args for use in call["resources"])
        state = {"G720": args["G720"], "G721": args["G721"], "G751": args["G751"]}
        return {
            offset(guard): rule(
                "skip_eyecatch_on_parent_or_key",
                f"父帧相关位或配置所选跳过键有效时略过章节过场，直接到 @{eye['guard_skip']}。",
                "voice-source-r03", arguments={"native_slot_58": [9, 3], "native_slot_571": []},
                parent_bits=["+4F4", "+4F5"], config_key={"APP+F92=0": "Shift", "APP+F92!=0": "Ctrl"},
                normal=offset(call), skipped=eye["guard_skip"]),
            offset(call): rule(
                "eyecatch_subroutine",
                f"按原章节参数 {args['G721']} 和图号 {args['G751']}，先停语音槽 6，再借用 EyeCatch。"
                f"子模块正常返回后，父内嵌续位 @{eye['parent_vm_saved_TOB_offset']}，正文续位 @{eye['fallthrough']}。",
                "eyecatch-source-r01", child_evidence="eyecatch-source-r02",
                state=state, effects_in_order=["write_G751", "stop_voice_6", "request_EyeCatch"],
                child=child, parent_normal_resume=eye["parent_vm_saved_TOB_offset"],
                next_after_parent_expression=eye["fallthrough"], early_return_values=[-1, 0, 7],
                child_yield_sites=["eyecatch.sob@6768", "eyecatch.sob@10128",
                                   "func_lib.sob@196", "func_lib.sob@22440"],
                failure={"parent_pump_stop": "keep_child_pending", "module_load_failure": "no_fallthrough"}),
        }
    assert name == "SR_05" and media_caller["caller_offset"] == offset(call)
    request, = media_caller["requests"]
    assert request["child"] == name and request["source_expr_pc"] == child["instruction_pc"]
    assert media_caller["expression_end"] == call["coordinate"]["end"]
    return {offset(call): rule(
        "sr05_child_credits",
        f"请求停止语音槽 6，借用 SR_05 放亚衣片尾。正常播完与取消各保留自己的片尾位，"
        f"实际子返回后才续 @{media_caller['expression_end']} 写父通关旗。",
        "source-media-r01", title_state_evidence="source-title-r01",
        effects_in_order=["write_G751", "stop_voice_6", "request_SR_05"],
        child=child, selector_G751=request["g751"],
        parent_normal_resume=exp["code_start"] + request["resume_expr_pc"],
        next_after_parent_expression=media_caller["expression_end"], credits_complete="G0[10]+20",
        parent_completion=flag(712), stop_fade_ms=1100, close_to_black_ms=1200)}


def playback_rule(call):
    op = native(call)
    vals = call["parameters"]["values"]
    if op == "op25":
        sound = next((u for u in call["resources"] if u["role"] == "dialogue_voice"), None)
        if sound:
            return rule("queue_voice_for_dialogue",
                        f"登记本句语音 {sound['name']}，由正文或选项消费者开始。槽 6 遵从角色和声道许可。",
                        "voice-source-r02", voice=sound["asset_key"], channel=6,
                        start_on="original_text_or_choice_consumer")
        if len(vals) >= 2 and vals[1]:
            return rule("source_voice_outside_admitted_sites",
                        "原记录带语音字段，按本场准入表核对是否收录该素材。",
                        "voice-source-r02", source_arguments=vals)
        return rule("queue_speaker", "只登记本句原说话人或原空字段。", "dialogue-source-family-r02")
    if op == "op16":
        return rule("wait_dialogue_page",
                    "正文等待。逐字阶段的首次新按下补齐，下一次新按下标已读并继续。读回半句会全显并等新输入。",
                    "source-page-state-r02", wait_owner="original_dialogue_page", mouse="fresh_press_edge",
                    fast_mode="configured_held_key_and_read_gate")
    if op == "op12":
        return rule("set_original_read_mark_id", f"把原已读编号 {vals[0]} 交给后续正文或选择消费者。",
                    "dialogue-source-family-r02", original_read_id=vals[0])
    if op == "op28":
        return rule("set_temporary_font_style", f"当前页临时使用 {vals[0]} 号字，字号原档可重排恢复。",
                    "source-page-state-r02", font_size=vals[0], source_arguments=vals)
    if op == "op17":
        return rule("wait_choice_acceptance",
                    "等待玩家选行。鼠标须在有效控件内按下再释放，已聚焦行也可用确认键。接纳才写 G752。",
                    "choice-origin-accept-r02", wait_owner="original_choice_widget", write=flag(752))
    if op == "op20":
        return rule("wait_configured_delay", f"原定时等待 {vals[0]} 毫秒，按配置判跳过键。",
                    "dialogue-source-family-r02", wait_owner="original_timed_wait", duration_ms=vals[0])
    if op == "op114":
        return rule("wait_window_alpha",
                    "同步处理正文窗 alpha 渐变。提前结算本次渐变的鼠标按下沿不会给下一页再用一次。",
                    "source-page-state-r02", wait_owner="dialogue_window_alpha", source_arguments=vals)
    if op == "op115":
        return rule("set_window_visibility_now", "即时切正文窗和快捷组显隐，当前正文等待由自己的对象跟踪。",
                    "dialogue-ui-source-r01", visible=bool(vals[0]))
    if op == "op35":
        return rule("load_background_into_logical_side", f"把原背景 {vals[0]} 装入逻辑侧 {vals[1]}。",
                    "semantic-coverage-r05", logical_side=vals[1],
                    asset_uses=[u["use_id"] for u in call["resources"]])
    if op == "op36":
        return rule("clear_background_and_set_color", f"清逻辑侧 {vals[1]} 的背景路径、位图与几何，设置底色。",
                    "bg-identity-source-r01", logical_side=vals[1], raw_color=vals[0])
    if op == "op72":
        return rule("toggle_automatic_tone_on_future_load",
                    f"{'开启' if vals[0] else '关闭'}后续装图的布尔套色门，在场角色保持原样。",
                    "object-family-r02", setting=bool(vals[0]))
    if op == "op78":
        return rule("reorder_characters_within_side", "重排所选组的前几个角色层位，对侧层序保持。",
                    "object-family-r02", source_arguments=vals)
    if op == "op79":
        return rule("raise_actor_within_selected_group", f"在所选组提升原角色槽 {vals[0]} 的层位，按原任务状态处置旧作业。",
                    "original-numeric-r01", actor_slot=vals[0], source_arguments=vals)
    if op == "op81":
        slot, path, period, repeat, bank, kind = vals
        return rule("start_motion_on_existing_visual",
                    f"在原角色槽 {slot} 的同一显示体提交动作，周期参数 {period}，按原循环与路径运行。",
                    "object-family-r01-doc-r01", actor_slot=slot, native_motion_path=path,
                    period_arg=period, repeat_arg=repeat, bank_arg=bank, kind_arg=kind,
                    preserve_visual_identity=True, flush_old_stage_before_selection=True)
    if op == "op82":
        return rule("apply_actor_immediate_style",
                    f"原角色槽 {vals[0]} 按即时位置、层序或透明控制式 {vals[1]} 更新。",
                    "object-family-r02", actor_slot=vals[0], source_arguments=vals)
    if op == "op86":
        return rule("cancel_actor_motion_now", f"收束角色槽 {vals[0]} 的在活动作。没有活动任务时清标志。",
                    "object-family-r02", actor_slot=vals[0], source_arguments=vals)
    if op == "op57":
        return rule("wait_background_short_animation", "等所选背景槽上的短动画。空槽即继续。",
                    "semantic-coverage-r05", wait_owner="selected_background_short_task", source_arguments=vals)
    if op == "op85":
        return rule("wait_selected_actor_motion", f"等角色槽 {vals[0]} 所选对象的一次动作。空任务直过，循环任务走撤销。",
                    "object-family-r01-doc-r01", wait_owner="selected_actor_motion",
                    actor_slot=vals[0], source_arguments=vals,
                    empty="continue_without_pump", loop="cancel_without_waiting_for_natural_end")
    if op == "op76":
        slot, direction, mode, side, trailing = vals
        assert mode == 1 and side in (0, 1) and trailing is None
        formula = ["(400−ELG 锚 X,600)", "(−原位图宽,600−ELG 锚 Y)",
                   "(800,600−ELG 锚 Y)"][direction]
        return rule("place_actor_outside_frame",
                    f"先处置旧过场，再取{'备用' if side else '当前'}组的角色槽 {slot}，"
                    f"按原位图把左上角放到 {formula}，保留对象身份。",
                    "object-family-r03", actor_slot=slot, logical_side=side, mode=mode,
                    direction=direction, origin_formula=formula, new_motion_job=False)
    if op in ("op73", "op103"):
        named = [u for u in call["resources"] if u["role"] == "character_image"]
        if op == "op73":
            zh = "在所选组的槽装入原立绘并沿原 ELG 锚点定位。" if named else "空图立即清所选组的角色槽。"
        else:
            zh = "先在备用侧装入原立绘，随过场收束后换入。" if named else "先清备用侧角色，过场收束后显空槽。"
        return rule("actor_image_or_clear", zh, "stage-source-r04",
                    media_uses=[u["use_id"] for u in named], source_arguments=vals,
                    sync=op == "op73")
    if op == "op91":
        return rule("wait_stage_commit",
                    "等整幕作业。收束时才换显示对象。旧作业已提交时按空等处理，不能再换一遍。",
                    "source-op96-handoff-r02", wait_owner="stage_transition", source_arguments=vals)
    if op == "op90":
        return rule("copy_current_to_backup_stage", "准备备用幕，从当前幕复制背景和三组角色，暂保持逻辑侧顺序。",
                    "stage-transitions-background-r01", switch_logical_sides=False)
    if op == "op93":
        return rule("begin_crossfade", f"提交原 cross 淡接，时长实参 {vals[0]} 毫秒，逻辑侧会先于显示对象换位。",
                    "stage-transitions-background-r01", duration_arg_ms=vals[0], switch_display_on_completion=True)
    if op == "op94":
        return rule("begin_rule_mask_transition", f"以原 RULE{vals[0]:03} 规则遮罩提交过场，沿原缓存和参数。",
                    "stage-transitions-background-r01", mask=vals[0], source_arguments=vals)
    if op in ("op95", "op102"):
        loads = op == "op102"
        return rule("begin_mix_table_transition",
                    ("装入备幕背景后，" if loads else "") + "按原混合函数和方向启动过场。",
                    "stage-transitions-background-r01" if loads else "stage-transitions-source-r02",
                    function_number=vals[1] if loads else vals[0], source_arguments=vals,
                    reads_rule_mask=False)
    if op == "op96":
        return rule("start_stage_transition",
                    "提交原过场，文字和声音可以先于整幕完成。整幕的等待由到达的原 91 消费。",
                    "source-op96-handoff-r02", request=call["timing"], asynchronous=True)
    if op in ("op98", "op99"):
        color = "白" if op == "op99" else "黑"
        duration = vals[0] or 1000
        return rule("prepare_solid_backup_stage_and_cross",
                    f"备幕置{color}并清备幕演员，发起 {duration} 毫秒淡接。",
                    "stage-transitions-background-r01", color=color, duration_ms=duration,
                    original_duration_arg=vals[0], preserve_original_fast_path=True)
    if op == "op106":
        return rule("start_full_stage_shake", "撤销两侧背景原局部任务的回链，然后提交整幕震动。",
                    "stage-transitions-source-r02", source_arguments=vals, owner="full_stage_transition")
    if op == "op108":
        return rule("start_local_background_quake", "在原背景侧启动局部震动，零时长走原常驻形态。",
                    "original-numeric-r02", source_arguments=vals, owner="local_background_task")
    if op == "op112":
        return rule("flash_two_phases", "纯色闪现分两拍，各自处理跳过，收束后恢复原前景。",
                    "source-flash112-r01", source_arguments=vals)
    if op == "op116":
        track, duration, gate = vals
        playlist = [
            {"key": use["asset_key"], "phase": use["role"].rsplit("_", 1)[-1], "use_id": use["use_id"]}
            for use in call["resources"]
            if use["role"] in ("bgm_number_single", "bgm_number_intro", "bgm_number_loop")
        ]
        action = "停止当前故事曲" if track == 0 else f"请求故事曲 {track}"
        phases = [p["phase"] for p in playlist]
        if set(phases) == {"intro", "loop"}:
            action += "，先播前奏，再进同一请求的循环段"
        return rule("request_original_bgm", f"{action}。原淡变工作与曲目播放分别推进。",
                    "voice-family-r01", track=track, fade_ms=duration or 0, play_flag=gate,
                    playlist=playlist, original_state="ctx+4AC")
    if op == "op117":
        return rule("wait_bgm_fade", "等 BGM 管理器的淡变作业收束，曲目可以继续播放。",
                    "voice-family-r01", wait_owner="bgm_manager+20D")
    if op == "op119":
        select = vals[1]
        assert select is None or 0 <= select <= 3
        slot = 8 + (select or 0)
        return rule("request_sound_effect",
                    f"请求音效 {vals[0]} 到槽 {slot}，按原配置及设备门消费。"
                    "同槽新声可替换仍淡出的旧缓冲，别槽独立推进。",
                    "op119-source-r02", overlap_evidence="source-se-overlap-r02", physical_slot=slot,
                    wire_selector=select, rotation_advanced=False, source_arguments=vals)
    if op == "op121":
        assert vals[1] == 3
        duration = vals[0] or 1000
        return rule("fade_sound_effect", f"槽 11 音效淡出 {duration} 毫秒，到时或设备报空后停声并回收淡变。",
                    "voice-family-r01", action_owner="sound_effect_slot_11", duration_ms=duration)
    if op == "op122":
        slot = 8 + (vals[0] or 0)
        return rule("stop_sound_effect_slot", f"停止音效槽 {slot} 并清活动位，原设备指针仍保留。",
                    "voice-family-r01", physical_slot=slot, wire_selector=vals[0])
    if op == "op125":
        return rule("wait_sound_effect_slot_8", "等槽 8 设备状态，可按原参数与设置取消。",
                    "voice-family-r01", wait_owner="sound_effect_slot_8", source_arguments=vals)
    return None
