"""为带原参数和原控制位置的动作生成宿主可分派命令。"""

import argparse
from collections import Counter, defaultdict
import json
import re

from 构建原演出 import encode, key, origin
from 原生提取 import HERE, SCRIPT, jsonlines, read, sha


PSV_COMMANDS = {
    "Window": "window.set_visibility",
    "SpriteBG": "background.show", "SpriteBS": "background.prepare", "SpriteDeleteBG": "background.clear",
    "Sprite": "sprite.show", "SpriteMove": "sprite.move", "SpriteMoveEnd": "sprite.wait_motion",
    "SpriteDelete": "sprite.clear", "CharacterOpen": "character.show",
    "CharacterOpenBS": "character.prepare", "CharacterMove": "character.move",
    "CharacterDelete": "character.clear", "CharacterAction": "character.animate",
    "CharacterActionEnd": "character.finish_animation", "CharacterWait": "character.wait_motion",
    "Message": "text.display_wait", "TimeWait": "timer.wait",
    "EyeCatch": "eyecatch.show", "EyeCatchEnd": "eyecatch.close",
    "BgmPlay": "audio.bgm.start", "BgmStop": "audio.bgm.stop", "SePlay": "audio.se.start", "SeStop": "audio.se.stop",
    "FadeIn": "transition.fade_in", "FadeOut": "transition.fade_out",
    "InOut": "transition.in_out", "InOut_Act": "transition.capture",
    "EffectStart": "effect.start", "EffectEnd": "effect.stop",
    "EffectQuake": "effect.quake.start", "EffectQuakeEnd": "effect.quake.stop", "Flash": "effect.flash",
    "MoviePlay": "movie.start", "MovieStop": "movie.stop",
    "GlobalFlagOperation": "state.global_write", "Achievement": "achievement.request",
    "Tag": "flow.label", "NextScene": "flow.scene_next", "End": "flow.scene_end",
    "SceneJumpDialog": "flow.revisit_offer", "SceneJumpDialogEnd": "flow.revisit_close",
}
PSV_WAIT = {"TimeWait", "CharacterWait", "SpriteMoveEnd", "CharacterActionEnd", "Message", "Window"}
PSV_MEMBER_MOVE = {"SpriteMove", "CharacterMove", "CharacterDelete", "SpriteDelete", "SePlay"}
INTEGER = re.compile(r"-?\d+")
DECIMAL = re.compile(r"-?\d+\.\d+")

R_COMMANDS = {
    12: "text.mark_slot", 14: "choice.prompt", 16: "text.display_wait", 17: "choice.await_result",
    25: "text.arm_speaker_voice", 30: "text.clear", 35: "background.prepare", 36: "background.clear",
    37: "background.set_color", 38: "background.set_style", 44: "background.crop",
    46: "background.zoom", 47: "background.rotate_zoom", 48: "background.move_sequence",
    49: "background.place", 50: "background.zoom_sequence",
    57: "background.wait_motion", 60: "effect.haze.start", 64: "effect.stop_for_slot",
    73: "character.load_or_clear", 76: "character.place", 78: "character.reorder",
    80: "character.clear", 81: "character.animate", 82: "character.place_or_opacity",
    85: "character.wait_motion", 86: "character.finish_animation",
    90: "transition.prepare_buffer", 91: "transition.wait",
    93: "transition.cross", 94: "transition.rule", 98: "transition.prepare_black_fade",
    99: "transition.prepare_white_fade", 100: "transition.reload_cross", 101: "transition.load_rule",
    106: "effect.screen_quake.start", 108: "effect.slot_quake.start", 110: "effect.slot_wait",
    111: "effect.slot_quake.stop", 112: "effect.flash_two_phase",
    114: "window.fade_visibility", 115: "window.set_visibility",
    116: "audio.bgm.request", 117: "audio.bgm.fade_wait", 119: "audio.se.request",
    120: "audio.se.fade_in", 121: "audio.se.fade_stop", 122: "audio.se.stop_lane", 125: "audio.se.wait_lane",
}
R_WAIT = {16, 17, 57, 85, 91, 110, 117, 125}

NP_COMMANDS = {
    "_DrawBG": "background.draw", "_DrawBS": "character.draw", "_DrawFilm": "effect.film.draw",
    "_WaveBG": "background.wave", "_PlayBGM": "audio.bgm.start", "_StopBGM": "audio.bgm.stop",
    "_PlayVoice": "audio.voice.start", "_StopVoice": "audio.voice.stop",
    "_Wait": "timer.wait", "_WaitToFinishVoice": "audio.voice.wait",
    "_CallEx": "flow.call", "_SetTimeZone": "scene.set_time_zone",
}
def scalar(text):
    if INTEGER.fullmatch(text):
        return int(text)
    if DECIMAL.fullmatch(text):
        return float(text)
    return text


def psv_values(properties):
    typed = {}
    for entry in properties:
        name, raw = entry["key"], entry["value"]
        if name in {"Message", "Text"}:
            continue
        pieces = [scalar(token.strip()) for token in raw.split(",")]
        typed[name] = pieces if len(pieces) > 1 and all(isinstance(v, (int, float)) for v in pieces) else scalar(raw)
    return typed


def base_args(record, uses):
    return {
        "native_command": record["command"], "source_operand_range": [record["start"], record["end"]],
        "resources": [{
            "source": ref["source"], "asset_key": ref["asset_key"], "use_id": ref["use_id"],
            "condition": ref["condition"], "role": ref["role"], "status": ref["status"],
        } for ref in uses],
    }


def psv(scene, record, uses, entry):
    native = record["command"]
    command = PSV_COMMANDS.get(native)
    if not command:
        return None
    args = base_args(record, uses)
    parameters = psv_values(record["properties"])
    args.update(native_task=record["task"], native_parameters=parameters,
                frame_unit="original_task_time_ticks")
    if record["children"]:
        args["native_parallel_group"] = [
            {"name": child["name"], "source_range": [child["start"], child["end"]],
             "parameters": psv_values(child["properties"])}
            for child in record["children"]
        ]
        args["parallel_group_dispatch"] = "single_parent_task"
    if "line_ref" in record:
        args["body_line"] = record["line_ref"]
    if native == "NextScene":
        args["next_scene"] = parameters["NextScene"]
    if native == "GlobalFlagOperation":
        assert scene == "M09_01" and record["task"] == "Task6280"
        assert parameters["FlagName"] == "misaki_ed" and parameters["Action"].replace(" ", "") == '"=",1'
        args["state_write"] = {"name": "misaki_ed", "operator": "assign", "value": 1}
    if native == "Achievement":
        assert scene == "M09_01" and record["task"] == "Task6290" and parameters["ID"] == 7
        args["achievement_id"] = 7
    when = {"at_original_cursor": record["start"], "parent_task_list": record["parent"]}
    if scene == "S01_14J2":
        fence = entry["control_links"]["j2_body_fence"]
        when["requires_cross_source_entry"] = {
            "source": "OT", "gate_scene": "S01_14I", "gate_score_signed_lt": 4,
            "completed_scene": "S01_14J2", "epoch": "same_as_positive_gate",
            "before_ot_terminal": 6644, "finish_requirements": fence["requires"],
        }
    status = "selected"
    if native == "End" or (native == "Message" and "line_ref" not in record):
        status = "candidate"
    wait = "complete" if native in PSV_WAIT or (
        native in PSV_MEMBER_MOVE and parameters.get("Wait") == 1
    ) or parameters.get("FadeWait") == 1 or parameters.get("EndWait") == 1 else "none"
    return command, args, when, wait, status, "PSV 后期原作演出独审 r05 与逐场 Task"


def r_choice(entry, record, args, when):
    control = entry["control_links"]["verified_cut_inputs"][0]
    indexes = control["R_source_units"]
    choices = next(row["choices"] for row in jsonlines(SCRIPT / "scene_otr.jsonl") if row["script"] == "s03c_01d")
    labels = {row["text_jp"]: row["text_cn"] for row in choices}
    option_items = next(row["items"] for row in entry["original"] if row["start"] == indexes["13"])
    names = [item["text"] for item in option_items if item["kind"] == "string"]
    assert names == ["黙る", "拒否る"]
    args["options"] = [
        {"row": n, "label": labels[name], "source_label": name,
         "target": indexes[f"row{n}_to"] + ".tob"}
        for n, name in enumerate(names)
    ]
    args["result_effects"] = [
        {"row": 0, "through": [indexes["set766_expression_record"]], "variable": 766,
         "write": 1, "continuation_record": 15438},
        {"row": 1, "through": [indexes["branch_record"]], "variable_766": "inherit", "continuation_record": 15273},
    ]
    args["queue_record"] = indexes["13"]
    args["prompt_literal_range"] = indexes["new_prompt_literal"]
    args["observed_first_accept_completion_write"] = {"variable": 582, "value": 1}
    when["ot_prior_text_wait"] = control["OT_control_site"]


def otr(scene, record, uses, entry):
    if not record["command"].startswith("op"):
        return None
    opcode = int(record["command"][2:])
    command = R_COMMANDS.get(opcode)
    tested_edge = next((edge for edge in entry["control_links"]["reviewed_native_named_edges"]
                        if edge["start"] == record["start"]), None)
    if opcode == 8 and tested_edge:
        command = "flow.scene_next"
    if scene == "s03c_01d.tob" and record["start"] == 14534:
        command = "choice.queue"
    if scene == "s03c_01d.tob" and record["start"] == 15386:
        command = "state.assign_choice_result"
    if not command:
        return None
    args = base_args(record, uses)
    args.update(opcode=opcode, wire_items=record["items"], condition=record["condition"])
    when = {"at_original_cursor": record["start"], "native_guard": record["condition"]}
    status = "selected" if record["condition"]["kind"] == "always" else "candidate"
    if tested_edge:
        args["verified_transition"] = tested_edge
        if scene == "s03c_01d.tob":
            when["choice_return_row"] = 1 if record["start"] == 15273 else 0
            status = "selected"
    if scene == "s03c_01d.tob":
        verified = entry["control_links"]["verified_cut_inputs"][0]
        when["requires_ot_source_continuation"] = {
            "scene": verified["OT_scene"] + ".sob", "site": verified["OT_control_site"]["normal_success_continuation"],
            "exclude_return_or_termination": True,
        }
        if opcode in {13, 17}:
            r_choice(entry, record, args, when)
        if opcode == 14:
            args["prompt_literal_range"] = verified["R_source_units"]["new_prompt_literal"]
        if record["start"] == 15386:
            args["state_write"] = {"variable": 766, "value": 1}
            when["choice_return_row"] = 0
    if "body_slot" in record:
        args["body_slot"] = record["body_slot"]
    if scene == "s03c_01d2.tob":
        when["from_rejection_branch"] = {"scene": "s03c_01d.tob", "return_site": 15209,
                                         "choice_return_row": 1, "variable_766": "inherit"}
        if opcode == 25:
            assert len(uses) == 1 and uses[0]["asset_key"] == "OTR:voice.lpk:ai_5001.ogg"
            args.update(speaker=record["items"][0]["text"], voice_literal=record["items"][1]["text"])
        if opcode == 16:
            text = next(row["line_ref"] for row in entry["original"] if row["start"] == 2110)
            args["body_slot"] = {"literal_start": 2110, "marker_start": 2122, "marker_slot": 6,
                                 "line_ref": text, "arm_site": 2077, "voice": "OTR:voice.lpk:ai_5001.ogg"}
    return command, args, when, "complete" if opcode in R_WAIT else "none", status, "OTR 原作手册 r11"


def np_command(scene, record, uses, entry):
    native = record["command"]
    code = record["start"]
    choice = next((row for row in entry["control_links"].get("choice_sites", []) if row["code_offset"] == code), None)
    command = NP_COMMANDS.get(native)
    if choice:
        assert record["opcode"] == 0x16b
        command = "choice.await_result"
    if native == "opcode_140" and "line_ref" in record:
        command = "text.display_wait"
    if not command:
        return None
    args = base_args(record, uses)
    args.update(code_offset=code, file_offset=record["file"], raw_opcode=record.get("opcode"))
    when = {"at_original_cursor": code}
    status = "selected"
    if call := record.get("call"):
        args["callee_pop_order"] = call["callee_pop_order_expressions"]
        args["callee_code"] = call["framework_code_offset"]
        args["intake_count"] = call["callee_intake_count"]
        when["branch_targets_inside_arguments"] = call["known_direct_targets_inside_slice"]
        if call["argument_resolution"] != "source_expression_sequence_complete" or call["known_direct_targets_inside_slice"]:
            status = "candidate"
    if "line_ref" in record:
        args["body_line"] = record["line_ref"]
    if native == "_PlayBGM":
        # The two tracks are one dispatch on the same logical lane.
        args["paired_media_dispatch"] = True
    if choice:
        args["original_options"] = choice["options"]
        args["original_targets"] = choice["targets"]
        args["choice_state_update"] = choice.get("state")
        args["source_result_type"] = "np_control_native_row"
    wait = "complete" if native in {"_Wait", "_WaitToFinishVoice", "opcode_140"} or choice else "none"
    return command, args, when, wait, status, "NP 原作手册与明日香 source-control r01"


HANDLERS = {"OTV": psv, "OTR": otr, "NP": np_command}


def build(write):
    ordered = []
    per_source = defaultdict(Counter)
    untyped = defaultdict(Counter)
    for ref in jsonlines(HERE / "逐场索引.jsonl"):
        source, scene = key(ref)
        entry = read(HERE / ref["path"])
        source_uses = {row["use_id"]: row for row in entry["resource_uses"]}
        for record in entry["original"]:
            uses = [source_uses[use_id] for use_id in record["use_ids"]]
            projected = HANDLERS[source](scene, record, uses, entry)
            if projected is None:
                untyped[source][record["command"]] += 1
                continue
            command, args, when, wait, status, evidence = projected
            step = {
                "id": f'native-{record["start"]}', "kind": "action", "origin": origin(source, scene, record),
                "command": command, "args": args, "wait": wait, "when": when,
            }
            ordered.append({"source": source, "scene": scene, "order": record["start"], "step": step,
                            "status": status, "source_evidence": evidence,
                            "host_handler": "requires_dispatch_registration"})
            per_source[source][status] += 1
            per_source[source]["command:" + command] += 1
    raw = b"".join(map(encode, ordered))
    summary = {"schema": "vn-native-host-command-index/1", "sha256": sha(raw),
               "typed": per_source, "native_only": untyped, "records": len(ordered)}
    outputs = {HERE / "宿主指令.jsonl": raw, HERE / "宿主指令复验.json": encode(summary)}
    for path, payload in outputs.items():
        if write:
            path.write_bytes(payload)
        assert path.read_bytes() == payload, path
    print(json.dumps({source: {k: v for k, v in counts.items() if not k.startswith("command:")}
                      for source, counts in per_source.items()}))
    print(summary["records"], summary["sha256"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    build(parser.parse_args().write)
