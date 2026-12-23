"""Interpret reviewed OTV behaviors as falsifiable observations."""
from pathlib import Path

PROOF = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114/otv-20261121")
REFERENCES = {
    "revisit": PROOF / "review-source-scene-jump-full-r01/review.md",
    "revisit_sites": PROOF / "review-source-scene-jump-full-r01/full-scene-jump-sites.json",
    "revisit_trace": PROOF / "review-source-scene-jump-full-r01/full-scene-jump-native-r02.json",
    "revisit_visual": PROOF / "review-source-chapter-prompt-presentation-r02/review.md",
    "message": PROOF / "review-source-message-window-r01/review-r03.md",
    "backlog": PROOF / "review-source-message-window-r01/review.md",
    "audio": PROOF / "review-source-audio-full-r02/review.md",
    "handoff": PROOF / "review-source-audio-task-scene-handoff-r01/review.md",
    "staged_sprite": PROOF / "review-spritebs-r01/review.md",
    "ready_trace": PROOF / "review-spritebs-r01/source-transition-replay.json",
    "transition": PROOF / "review-source-rule-transitions-full-r01/review.md",
    "effect_slots": PROOF / "review-source-screen-effects-r01/review.md",
    "effect_particle": PROOF / "review-source-effect52-53-r01/review.md",
    "effect_trace": PROOF / "review-source-effect52-53-r01/independent.json",
    "effect_reentry": PROOF / "review-source-particle-reentry-r01/review.md",
    "movie": PROOF / "review-source-movie-ending-full-r02/review.md",
    "next_scene": PROOF / "review-source-next-scene-full-r01/review.md",
    "j2_bridge": Path("工程记录/2026-11-21_对于OTV公共正文与OT接缝r02的独立审查.md"),
}

FADE_CLOSE_UPDATES = {0: 1, 18: 10, 30: 16, 48: 24, 60: 30, 120: 61}


def observation(family, note, refs=(), level="same_command_original_samples", **fields):
    return {"family": family, "level": level, "evidence": list(refs), "note_zh": note, **fields}


def target_index(scene, task):
    return {"scene": scene, "task": task["coordinate"]["task"], "offset": task["coordinate"]["start"]}


def revisit_observation(scene, call, targets, read_site):
    branch = call["next"]["control"][0]
    assert branch["kind"] == "revisit_result_gate"
    paths = {}
    flags = ("UnreadTag", "NextTag", "JumpNextTag")
    for field in flags:
        bound = branch["targets"].get(field)
        if bound is None:
            assert field == "UnreadTag" and branch["unread_omitted_uses_next_tag"]
            bound = branch["targets"]["NextTag"]
        destination = targets[bound["offset"]]
        proof = read_site["bound_targets"].get(field, read_site["bound_targets"]["NextTag"])
        assert destination["task"] == proof["task"] and bound["label"] == proof["label"]
        paths[field] = {**destination, "label": bound["label"]}
    paths_text = "，".join(f"{name} → {paths[field]['label']} {paths[field]['task']}@{paths[field]['offset']}"
                          for field, name in zip(flags, ("初读或禁用", "确认继续", "选跳过后确认")))
    return observation(
        "scene_revisit_prompt",
        f"原场级已读字节恰为 1、设置允许、提示可用时显示面板。{paths_text}。"
        "默认继续，淡入到可采样后用圆圈或 L 确认。叉键保持提示和选项。若开窗后撤销读位或设置，"
        "原任务可转待用标签，活提示仍由结束任务收束。",
        ("revisit", "revisit_sites", "revisit_visual"),
        read_bank_index=read_site["read_index"], required_read_byte=1,
        required_config_enabled=True, required_prompt_available=True,
        unread_tag_omitted=branch["unread_omitted_uses_next_tag"],
        paths=paths, selection={"default": "NextTag", "alternate": "JumpNextTag",
                                "confirm": ["Circle", "L"], "Cross": "keep_choice_and_wait",
                                "confirmed_skip_bit": {"NextTag": 0, "JumpNextTag": 1}},
        local_prompt_timing=({"fade_complete_update": 15, "first_input_update": 16,
                              "grade": "controlled_site_sample"} if scene == "M09_01" else None),
    )


def transition_observation(scene, call):
    task = call["coordinate"]["task"]
    values = call["parameters"]["values"]
    native = call["operation"]["native"]
    successor = call["next"]["file_order_in_scope"]
    is_action = native == "InOut_Act"
    stage = values.get("Type", 0)
    resources = [r["asset_key"] for r in call["resources"] if r["role"] == "transition-rule-mask"]
    normal_site = (scene, task) == ("M01_01", "Task150")
    long_site = (scene, task) == ("M06_03", "Task1210")
    standalone_action = (scene, task) == ("M01_01", "Task510")
    observed = {
        "first_advance_update": 60, "condition": "supplied_texture_headers_no_Task140_effect",
        "endpoint": "advance_port",
    } if normal_site else None
    if long_site:
        observed = {"first_advance_update": 145, "held_through_update": 144,
                    "condition": "same_edition_controlled_component", "endpoint": "advance_port"}
    if standalone_action:
        observed = {"adopt_update": 8, "first_advance_update": 16,
                    "condition": "isolated_without_active_blur", "endpoint": "advance_port"}
    subject = "动作转场" if is_action else "普通换面" if stage == 0 else "规则转场"
    mask = f"规则原键 {', '.join(resources)}。" if resources else ""
    steps = ("先等旧面和待换面各自就绪，两位须同时恰为 1。任一未就绪保持舞台。"
             "采纳、切换进度和任务放行各有原条件。")
    if normal_site:
        steps += "本站受控原程序在两面就绪后采纳，组件第 60 次更新到推进端口。该样本未带 Task140 活动效果。"
    elif long_site:
        steps += "本站组件于第 144 次仍继续转场，第 145 次才进推进端口。"
    elif standalone_action:
        steps += "本站单独换图样本第 8 次采纳，第 16 次释放过场槽并请求推进。"
    return observation(
        "two_capture_faces",
        f"{subject} Type{stage}，原 Time 为 {values.get('Time', '缺省')}。{mask}{steps}",
        ("transition", "staged_sprite", "ready_trace") if normal_site else ("transition",),
        level="controlled_site_sample" if observed else "same_command_original_samples",
        type=stage, source_time=values.get("Time"), action_variant=is_action, masks=resources,
        ready_bytes_equal=[1, 1], if_not_ready="hold_old_and_staged_scene",
        phases=["wait_for_capture_faces", "transition_and_adoption", "original_task_advance"],
        original_successor=successor, controlled_sample=observed,
        device_limits=["display_cadence", "final_pixels", "late_texture_result"],
    )


def effect_end_observation(scene, call):
    task = call["coordinate"]["task"]
    args = call["parameters"]["values"]
    slot, fade = args["EffectNumber"], args.get("Fade")
    primary = (scene, task) == ("M06_03", "Task3560")
    endpoint = call["next"]["file_order_in_scope"]
    note = f"收束效果槽 {slot}，按当前槽对象和原 Fade={fade} 的状态推进。待活动对象的退出条件。"
    properties = {"effect_slot": slot, "source_fade": fade, "original_successor": endpoint}
    if slot == 52:
        note += ("原活跃 Fade0 对照首帧等待，下一次效果管理器更新后请求释放，随后原队列交后继。"
                 "等待实际发生以槽活动为前提。")
        properties["active_zero_fade_sample"] = {
            "site": {"scene": "M06_03", "task": "Task3560", "offset": 72156},
            "first_task_check": "hold", "manager_updates_from_first_check": 1,
            "requested_releases": 201, "endpoint": "original_successor_init",
            "sample_successor": {"scene": "M06_03", "task": "Task3570", "offset": 72238},
        }
    elif slot == 53:
        note += "同版受控噪点对照只追到片元释放请求，实际释放返回和推进需另核。"
        properties["release_evidence_endpoint"] = "fragment_program_release_request"
    else:
        note += "同版工厂与槽消费者已核，本站活动与否及其实际推进时点待现场。"
    return observation(
        "effect_holder_end", note, ("effect_slots", "effect_particle", "effect_trace"),
        level="controlled_site_sample" if primary else "same_command_original_samples", **properties,
    )


def message_observation(call):
    audio = call["audio"]
    fields = call["parameters"]["values"]
    cue = None if audio is None else audio["voice_cue"]
    if cue is None:
        voice_note = "本句省 Voice，保留旧人声持有者，自动推进无需等旧声。"
    else:
        voice_note = (f"本句 Voice={cue}，语音门通过才接替旧人声。真实提交先停语音槽 10–24，"
                      "在槽 10 发新声；自动推进读取本句语音门。")
    return observation(
        "message_input_and_voice",
        "原默认 KeyWait=1。正在揭字时，圆圈或 L 第一独立边沿揭完，"
        f"松开再按才交推进。{voice_note}三角开回看，方向移动，确认可重播有声项，叉键退回原隐藏状态。",
        ("message", "backlog", "handoff"),
        key_wait=fields.get("KeyWait", 1), cue=cue,
        confirm_edges={"while_revealing": "reveal_remaining",
                       "held_after_reveal": "no_new_edge", "new_edge_after_release": "allow_advance"},
        voice_request=audio,
        auto={"source_input": "START", "checks": ["current_segment_timer", "current_message_voice_gate"],
              "prior_voice_blocks_if_omitted": False},
        skipping={"Select": ["scene_allows", "read_or_skip_unread_enabled"],
                  "hold_R": ["original_type_allows", "not_hard_hidden"],
                  "hold_R_uses_current_read_byte": False},
        backlog={"open": "Triangle", "replay": ["Circle", "L"], "exit": "Cross",
                 "restores_original_visibility_state": True},
    )


def sound_observation(call):
    native = call["operation"]["native"]
    audio = call["audio"]
    assert audio
    if native in {"BgmPlay", "BgmStop"}:
        cue = audio["play_cue"]
        request = (f"在可用的背景音乐槽提交 cue {cue}，循环沿原素材。"
                   if cue is not None else "按当前背景音乐持有者提交停止。")
        note = (f"{request}槽4、5独立于人声与音效。正 Div 的 {audio['fade_ms_if_positive']} 毫秒"
                "属于原活跃旧轨的淡出处理，任务与声音寿命分别观察。"
                if audio["fade_ms_if_positive"] is not None else
                f"{request}槽4、5独立于人声与音效。任务和实际声音寿命分别观察。")
    else:
        cue = audio["cue"]
        request = f"提交音效 cue {cue}" if native == "SePlay" else (
            "停止现有两个音效槽" if cue is None else f"停止符合 cue {cue} 的音效槽")
        wait = audio.get("original_wait") or 0
        if wait:
            held = "本次选中的槽" if native == "SePlay" else "原选择器管到的槽"
            note = f"{request}，等待{held}达到原空闲条件。常态与快进的槽状态判断分别留证。"
        else:
            note = f"{request}，Wait0 允许交后继，另以槽6、7的实际状态判断声音是否在活动。"
    return observation("independent_audio_holders", note, ("audio", "handoff"), audio=audio)


def observation_at(scene, call, targets, revisit_site):
    native = call["operation"]["native"]
    values = call["parameters"]["values"]
    if native == "SceneJumpDialog":
        return revisit_observation(scene, call, targets, revisit_site)
    if native == "SceneJumpDialogEnd":
        fade = values["Fade"]
        return observation("scene_revisit_close",
                           f"尚有提示时按 Fade={fade} 收幕，原对照第 {FADE_CLOSE_UPDATES[fade]} 次调用放行。"
                           "无活提示的对照首帧交回。",
                           ("revisit", "revisit_trace"), source_fade=fade,
                           original_updates_if_present=FADE_CLOSE_UPDATES[fade],
                           absent_sample_first_update=1)
    if native in {"InOut", "InOut_Act"}:
        return transition_observation(scene, call)
    if native == "EffectEnd":
        return effect_end_observation(scene, call)
    if native == "Message":
        return message_observation(call)
    if native in {"BgmPlay", "BgmStop", "SePlay", "SeStop"}:
        return sound_observation(call)
    if native == "SpriteBS":
        return observation("prepare_staged_visual", "先备一行待采纳画面，保留当前普通画面。"
                           "首次可见还要经过原换面与普通域采纳，现场确认几何和遮挡。",
                           ("staged_sprite",), local_texture=values.get("Texture"),
                           source_position=values.get("Position"), source_priority=values.get("Priority"))
    if native in {"MoviePlay", "MovieStop"}:
        note = ("原影片槽 1 发起播放，EndWait0 先交还脚本。原观看位恰为 1 才许可跳过。"
                if native == "MoviePlay" else
                "EndWait1 等影片槽空闲及释放，无论自然结束还是允许的 START 独立边沿跳过。")
        return observation("movie_holder", note, ("movie",), end_wait=values.get("EndWait"),
                           source_cue=values.get("Movie"))
    if native == "NextScene":
        return observation("scene_change", "先标原来源已读，再按原场请求与状态清理。"
                           "成功加载和失败空栈退场有各自的持有者结果。",
                           ("next_scene", "handoff"), source_target=values["NextScene"])
    return observation(call["operation"]["family"], call["operation"]["summary"], level="original_static")
