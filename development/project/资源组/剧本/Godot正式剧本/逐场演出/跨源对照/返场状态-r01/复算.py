"""Recompute selected source-anchored restore deltas without launching a game."""
from hashlib import sha256
from pathlib import Path
from collections import Counter
import json
import sys

from isolated_save import decode_save, unpack_bookmark


HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent.parent
ROOT = next(parent for parent in HERE.parents if (parent / "AGENTS.md").is_file())
INSTALL = ROOT / "成品/我们没有翅膀_Godot试玩"
HOTFIX = ROOT / "临时/Godot-r07-program-release-hotfix-r06"
PROGRAM = HOTFIX / "build-16/project/formal"
DATA = INSTALL / "formal_data"
R07 = DATA / "执行稿/r07"
OLD = ROOT / "临时/Godot-r07-program-release-r01"
SAVES = "profile/Wingless/Formal-r07/formal-saves"
ARCHIVE = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114")
PCK = "a2f672477a0937ead298b40185714135eb43a4a17c6c39566b41f2690aea0845"
TREE = "33e1cf6fdb00ec4828614aa635315916ecc76a43721e04d3a7936a723786f355"
STORAGE = "7471d9d09bde0336a5f4d36472a1c8caad5728f05de3de4a237e951b1fd98f69"
INPUTS = {}


def read(path):
    data = path.read_bytes()
    identity(path, sha256(data).hexdigest())
    return data


def identity(path, digest):
    key = path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else path.as_posix()
    INPUTS[key] = digest
    return digest


def obj(path):
    return json.loads(read(path).decode("utf-8-sig"))


def records(path):
    return [json.loads(line) for line in read(path).decode("utf-8-sig").splitlines() if line]


def save(path):
    digest, sequence, payload = decode_save(path, STORAGE)
    identity(path, digest)
    assert payload["history"]["schema"] in ("formal-navigation-history/1", "formal-navigation-history/2")
    if "bookmark" in payload:
        assert payload["bookmark"]["runtime"]["scene_tree"] == TREE
    return payload, sequence


def step_at(scene, step_id):
    return next(step for step in scene["steps"] if step["id"] == step_id)


def stage_summary(stage):
    def layer(value):
        asset = value.get("asset", {})
        return {
            "media": asset.get("asset_key", asset.get("files", {}).get("main")),
            "solid_color": asset.get("solid_color"),
            "rect": value.get("rect", value.get("args", {}).get("rect")),
            "depth": value.get("z"),
            "opacity": value.get("opacity"),
            "motion": value.get("motion"),
        }

    return {
        "background": layer(stage.get("background", {})),
        "layers": {slot: layer(appearance) for slot, appearance in stage.get("layers", {}).items()},
        "remaining_fade": stage.get("fade_motion"),
        "remaining_eye": stage.get("eye_motion"),
        "chapter_state_present": "chapter01" in stage,
    }


def bookmark_summary(bookmark):
    rt, presentation = bookmark["runtime"], bookmark["presentation"]
    ot = rt["state"].get("ot", {})
    parent = {k: v for k, v in ot.get("parent", {}).items() if k != "epoch"}
    return {
        "position": rt["reference"],
        "event": rt["event"].get("kind", "scene_entry"),
        "entry_pending": rt["entry_pending"],
        "resume_origin": rt["resume"].get("origin"),
        "preceding_line_present": bool(bookmark.get("preceding_line")),
        "unrevealed": bookmark.get("line_unrevealed", False),
        "generic_stack_depth": len(rt["stack"]),
        "OT_MAIN_parent": parent or None,
        "OT_flags": {str(i): ot["flags"].get(str(i)) for i in [372, 791, 807, 905, 910, 912, 913]} if ot else {},
        "NP_parent": {k: v for k, v in rt["state"].get("side", {}).get("NP", {}).items() if k != "epoch"},
        "audio": presentation["sounds"],
        "current_line_voice": presentation["voice"],
        "bgm_successor": presentation.get("bgm_successor"),
        "stage": stage_summary(presentation["stage"]),
    }


def history_bookmark(history, node, line=None):
    if line is None:
        packed = history["visits"][node]["bookmark"]
    else:
        packed = next(row["bookmark"] for row in history["rows"] if (row["node_id"], row["step"]) == (node, line))
    return unpack_bookmark(packed, history.get("parts", []))


def call_at(scene, pc):
    call = next(row for row in scene["source_calls"] if row["pc"] == pc)
    return {name: call[name] for name in ("pc", "function", "stack_top_first")}


def prior_audio_actions(scene, overlay, step_id):
    before = {row["anchor"]: row["actions"] for row in overlay["before"]}
    actions = []
    for step in scene["steps"]:
        actions.extend(before.get(step["id"], []))
        if step["id"] == step_id:
            return actions
    raise ValueError(f"no step {step_id} in {scene['scene']}")


def original_ot(scene):
    return obj(SOURCE / "OT/第一章-r03/机器" / f"{scene.removesuffix('.sob')}.json")


def line_pc(scene, line):
    return next(int(pc) for pc, row in scene["h462_lines"].items() if row["line_id"] == line)


def program_pins():
    exported = {row["File"]: row["SHA256"].lower() for row in obj(HOTFIX / "build-16/formal-source-sha256.json")}
    signatures = {
        "chapter_av_restore.gd": ['if reference.get("source") != "OT":', "positions[id] = current", 'var gate: Variant = ot_flags.get("905")', '"path": intro, "position": 0.0,', '"loop": intro_loops, "volume_db": 0.0,'],
        "navigation_history.gd": ['"replay_voice": true', '"replay_voice": false', 'if _visits.has(node_id):'],
        "player.gd": ["_restore_bookmark(payload.bookmark, false)", "_chapter_av_restore.repair(", "_presentation.restore(presentation, replay_voice)"],
        "session.gd": ['_stack = _rebase(bookmark["stack"], old_epoch)', '_resume = _rebase(bookmark["resume"], old_epoch)', '_event = _rebase(bookmark["event"], old_epoch)'],
        "presentation_audio_ot.gd": ['return _ok("retained", site)', "0.0,", "func restore_fields("],
        "presentation.gd": ['sound.loop, sound.position, sound.volume_db', '_bgm_successor = value.get("bgm_successor", "")', 'if replay_current_voice:', '_start_sound("se:6"'],
        "presentation_stage.gd": ['"previous_motion": _remaining_motion', '"layers": layers', '_restore_sprite_motion(key, layer)'],
        "chapter01_visual.gd": ['"transition": _transition.duplicate(true), "phase": _phase', '_stage._kill(FLASH)', '_stage._kill(QUAKE)'],
        "session_cues.gd": ['const FILES := ["presentation-visual-chapter01-v2.json", "presentation-audio-chapter01.json"]'],
        "side_misaki.gd": ['side["donor_pending"]', 'side["ack"]["consumed"] = true'],
        "controls.gd": ['"enabled": true', 'r["flags"][str(int(arguments["r_result_var"]))] = index'],
        "side_np.gd": ['local["parent_pc"] = 560', '"明日香短篇返回缺少对应的 _CallEx 原父帧"'],
    }
    result = {}
    for name, needles in signatures.items():
        path = PROGRAM / name
        data = read(path)
        assert sha256(data).hexdigest() == exported["formal\\" + name]
        lines = data.decode("utf-8-sig").splitlines()
        result[name] = [next(i for i, line in enumerate(lines, 1) if needle in line) for needle in needles]
    return result


def main():
    assert sha256(read(INSTALL / "Wingless.pck")).hexdigest() == PCK
    manifest = obj(R07 / "manifest.json")
    assert manifest["scene_tree_sha256"] == TREE
    entries = {(row["source"], row["scene"]): row for row in manifest["scenes"]}

    def scene(source, name):
        entry = entries[source, name]
        data = read(R07 / entry["file"])
        assert sha256(data).hexdigest() == entry["sha256"]
        return json.loads(data)

    program_sites = program_pins()
    tests = obj(HOTFIX / "build-16-fast/result.json")
    assert tests["status"] == "passed" and len(tests["checks"]) == 180
    assert all(row["ok"] for row in tests["checks"])
    a = original_ot("s01_02a.sob")
    audio = obj(DATA / "presentation-audio-chapter01.json")
    assert audio["scene_tree_sha256"] == TREE
    audio_by_scene = {row["scene"]: row for row in audio["scenes"]}
    known_stage_cases = []
    visual_keys = (
        ("title-before", "old-title-title-before"),
        ("machine-center", "old-machine-machine-center"),
        ("kazuma-first", "old-kazuma-first"),
        ("kazuma-later", "old-kazuma-later"),
    )
    for slot, (step_id, (fresh_key, old_key)) in enumerate(
        zip(("line-288", "line-320", "line-634", "line-935"), visual_keys, strict=True), 3
    ):
        sample, _ = save(HOTFIX / "legacy-seed" / f"slot-{slot:02d}.a.save")
        b = bookmark_summary(sample["bookmark"])
        assert b["position"] == {"source": "OT", "scene": "s01_02a.sob", "step": step_id}
        assert b["OT_flags"]["905"] == 0 and b["event"] == "line"
        fresh = tests["visual_samples"][f"fresh-{fresh_key}"]
        loaded = tests["visual_samples"][old_key]
        assert fresh["reference"] == loaded["reference"] == b["position"]
        known_stage_cases.append({
            "source_pc": line_pc(a, step_id), "slot": slot, "old": b,
            "build16_fresh": {"stage": stage_summary(fresh["stage"]), "audio": fresh["sounds"]},
            "build16_loaded": {"stage": stage_summary(loaded["stage"]), "audio": loaded["sounds"]},
        })

    old_se = known_stage_cases[-1]["build16_loaded"]["audio"]["se:0"]
    assert "se:0" not in known_stage_cases[-1]["build16_fresh"]["audio"]
    assert old_se["path"] == known_stage_cases[-1]["old"]["audio"]["se:0"]["path"]
    media_index = obj(DATA / "presentation-media-index.json")
    shard = next(row["file"] for row in media_index["scenes"] if
                 (row["source"], row["scene"]) == ("OT", "s01_02a.sob"))
    se_fallback = next(row["reference"] for row in obj(DATA / shard)
                       if row.get("files", {}).get("main") == old_se["path"])
    assert se_fallback["product_asset"].endswith("se__ot_se815.ogg")
    assert not any("SE815" in asset.get("name", "").upper() for asset in a["assets"])
    known_stage_cases[-1]["legacy_extra_sound"] = se_fallback

    previous_menu, _ = save(OLD / "build-10-main-resume" / SAVES / "slot-01.a.save")
    previous_branches, _ = save(OLD / "build-10-main-resume" / SAVES / "slot-02.a.save")
    c = original_ot("s01_02c.sob")
    menu = previous_menu["bookmark"]
    menu_scene = scene("OT", "s01_02c.sob")
    menu_step = step_at(menu_scene, "native-choice-15612")
    assert c["choice"]["h491_pc"] == menu_step["origin"]["site"]["offset"] == 15612
    prior = prior_audio_actions(menu_scene, audio_by_scene["s01_02c.sob"], menu_step["id"])
    assert menu["runtime"]["event"]["kind"] == "choice" and menu["presentation"]["sounds"] == {}
    prep = next(row for row in audio_by_scene["s01_02c.sob"]["before"] if row["anchor"] == "line-329")["actions"][0]
    assert call_at(c, 14952)["stack_top_first"] == [1, 1000, 82]
    assert prep["origin"]["site"]["offset"] == 14952 and prep["args"]["track"] == 82
    assert prep["args"]["source_gate"]["equals"] == 0 and prior[-1] == prep
    menu_data = {
        "anchor": menu_step["origin"]["site"],
        "old": bookmark_summary(menu),
        "old_rows": [{k: row[k] for k in ("id", "enabled", "row")} for row in menu["runtime"]["event"]["options"]],
        "normal_play_operation": prep["args"],
        "normal_source_call": call_at(c, 14952),
        "normal_audio_elapsed": "depends_on_player_wait",
        "load_audio_under_build16_repair": {
            "path": prep["args"]["intro"], "ot_track": 82, "ot_site": 14952,
            "loop": True, "position": 0.0, "volume_db": 0.0,
            "bgm_successor": "", "volume_fade_phase_rebuilt": False,
        },
    }
    branch_data = []
    for index, name in enumerate(("s01_02d1.sob", "s01_02d2.sob")):
        b = bookmark_summary(history_bookmark(previous_branches["history"], f"OT:{name}"))
        branch = scene("OT", name)
        assert b["position"]["step"] == branch["entry"]
        assert prior_audio_actions(branch, audio_by_scene[name], branch["entry"]) == []
        assert b["audio"] == {} and b["entry_pending"] and b["OT_flags"]["905"] == 0
        assert b["OT_flags"]["807"] == b["OT_flags"]["913"] == index
        assert b["OT_MAIN_parent"]["offset"] == 1984
        next_music = audio_by_scene[name]["before"][0]["actions"][0]
        assert next_music["origin"]["site"]["offset"] == 600
        assert next_music["args"]["track"] == 82 and next_music["args"]["restart_same"] is False
        assert next_music["args"]["intro"] == prep["args"]["intro"]
        assert call_at(original_ot(name), 600)["stack_top_first"] == [1, 0, 82]
        branch_data.append({
            "row": index, "old_flow": b, "normal_audio": "retains_82_phase_from_02c",
            "old_flow_after_call_600": "starts_82_at_zero",
            "source_call": call_at(original_ot(name), 600),
            "source_gate": next_music["args"]["source_gate"],
        })

    newer_profile, newer_seq = save(HOTFIX / "build-16-fast" / SAVES / "profile.b.save")
    early_reader = original_ot("s01_01a.sob")
    old_opening = history_bookmark(previous_menu["history"], "OT:s01_01a.sob", "line-13")
    new_lines = [
        unpack_bookmark(row["bookmark"], newer_profile["history"]["parts"])
        for row in newer_profile["history"]["rows"]
        if (row["node_id"], row["step"]) == ("OT:s01_01a.sob", "line-13")
    ]
    assert line_pc(early_reader, "line-13") == 912 and len(new_lines) == 2
    assert len({b["runtime"]["epoch"] for b in new_lines}) == 2
    assert old_opening["presentation"]["sounds"]["bgm"].get("ot_track") is None
    assert {b["presentation"]["sounds"]["bgm"].get("ot_track", -1) for b in new_lines} == {-1, 53}
    assert all(b["presentation"]["voice"] == old_opening["presentation"]["voice"] for b in new_lines)
    hist_count = Counter(row["node_id"] for row in newer_profile["history"]["rows"])
    first_line = {
        "source_pc": 912, "first_bgm_call": call_at(early_reader, 868),
        "old_log": bookmark_summary(old_opening),
        "mixed_history": [bookmark_summary(b) for b in new_lines],
        "current_profile_sequence": newer_seq, "current_profile_rows_by_scene": dict(hist_count),
        "current_profile_total": sum(hist_count.values()),
        "original_cold_load_receipt": "工程记录/2026-11-21_对于OT普通冷读档推进下一句3129的修改.md",
    }
    read(ROOT / first_line["original_cold_load_receipt"])

    j2 = obj(SOURCE / "OTV/原作核验-r03/场景/S01_14J2.json")
    j2_data = scene("OTV", "S01_14J2")
    assert len(j2_data["steps"]) == 1 and j2_data["steps"][0]["resolver"] == "otv.j2_donor_tail"
    j2_contexts = {row["id"]: row for row in j2["entry_contexts"]}
    assert j2_contexts["PSV_Jump"]["bypassed_admitted_tasks"] == ["Task950", "Task960", "Task970"]
    task_rows = [row for row in j2["records"] if "audio" in row["observation"]]
    effects = next(row["observation"] for row in j2["records"] if row["observation"].get("effect_slot") == 42)
    handoff = next(row["observation"]["controlled_handoff"] for row in j2["records"] if "controlled_handoff" in row["observation"])
    vita_record = {
        "entry_positions": {k: row["first_admitted_site"] for k, row in j2_contexts.items()},
        "revisit_read_index": j2_contexts["PSV_Jump"]["read_index"],
        "native_skip_bypasses": j2_contexts["PSV_Jump"]["bypassed_admitted_tasks"],
        "combined_first_admitted": j2_contexts["OT_same_epoch_bridge"]["first_admitted_site"],
        "audio": [row["observation"]["audio"] for row in task_rows],
        "effect_slot": effects["effect_slot"],
        "active_SE_on_NextScene": handoff,
        "build16_dispatch": j2_data["steps"][0]["id"],
        "build16_task_set": j2_data["steps"][0]["args"]["required_sites"],
        "per_task_save_point_in_build16": False,
    }

    rdata = scene("OTR", "s03c_01d.tob")
    rstep = step_at(rdata, "host-otr.ai_choice_01d")
    r_native = next(n["step"] for n in rdata["native_controls"] if n["step"]["id"] == "native-15209")
    r_original = obj(SOURCE / "OTR/r04/01D选择窗原图.json")
    r_case = obj(ARCHIVE / "otr-20261121/original-save/r02/retail-choice-map.json")
    r_parent = obj(ARCHIVE / "otr-20261121/original-save/r02/native-nonnegative-pop.json")
    assert rstep["origin"]["site"]["start"] == 15209 and rstep["args"]["r_result_var"] == 752
    assert len(r_native["args"]["options"]) == 2
    assert [row["origin_record"] for row in rstep["args"]["r_accepted_rows"]] == [15438, 15273]
    mark105 = next(row for row in r_case["actual_original_mark_lookups"] if row["mark"] == 105)
    assert mark105["absolute_source_record"] == rstep["origin"]["site"]["start"]
    assert [case["returned_file_offset"] for case in r_parent["cases"]] == [None, 1704]
    r_record = {
        "source_marker": 105, "choose_pc": 15209, "row_definition_pc": 14534,
        "acceptance_flags": {"G752": "live_result_only", "G766": "saved_story_flag"},
        "saved_row_fields": ["label", "row_descriptor", "disabled", "selector_configuration"],
        "source_focus_after_clear": -1,
        "scope_boundary": r_original["precondition"]["scope_boundary"],
        "build16_static_rows": [dict(row, enabled=True) for row in r_native["args"]["options"]],
        "build16_transitions": rstep["args"]["r_accepted_rows"],
        "original_marker_lookup": mark105,
        "original_return_cases": r_parent["cases"],
        "matching_isolated_build16_slot": None,
    }

    np_prefix = "np-v101-bgi1539:data01100.arc:"
    np_audio = obj(SOURCE / "NP/np-r05-原作实录/A01_B0首组画音复核.json")
    np_source = obj(SOURCE / "NP/np-r02/各场/a01_b0.json")
    np_call = next(row for row in np_source["sites"] if row["site"]["CODE"] == 512)
    np_scene = scene("NP", np_prefix + "a01_b0")
    np_step = step_at(np_scene, "g08:np_a01_b0:bgmCue[0]")
    assert np_call["encoded_push_order"] == [0, "bgm05A", "bgm05B", 1, 110, 800]
    assert np_step["args"]["loop"] is True and np_step["media"]["product_asset"].endswith("bgm__bgm05a.ogg")
    assert not any("bgm05b" in str(step).lower() for step in np_scene["steps"])
    assert not any(row["source"] == "NP" for row in audio["scenes"])
    np_new, _ = save(OLD / "build-10-np" / SAVES / "slot-01.a.save")
    np_old, _ = save(OLD / "build-06-np" / SAVES / "slot-01.a.save")
    new_np_opening = bookmark_summary(np_new["bookmark"])
    old_np_opening = bookmark_summary(np_old["bookmark"])
    assert new_np_opening["position"] == old_np_opening["position"] == {"source": "NP", "scene": np_prefix + "a01_a0", "step": "line-1"}
    assert new_np_opening["NP_parent"]["parent_pc"] == old_np_opening["NP_parent"]["parent_pc"] == 560
    assert "bgm" in new_np_opening["audio"] and old_np_opening["audio"] == {}
    np_first_use = step_at(scene("NP", np_prefix + "a01_a0"), "g08:np_a01_a0:bgmCue[0]")
    np_record = {
        "A01_A0_CODE_0x290": {
            "older_slot": old_np_opening, "newer_slot": new_np_opening,
            "normal_build16_bgm": np_first_use["media"]["product_asset"],
            "build16_restore_from_older_slot": "no_bgm_reconstruction",
        },
        "A01_B0_CODE_0x200": {
            "source_call": np_call["encoded_push_order"], "original_recorded": np_audio["music_and_effect_anchors"],
            "original_relative_first_loop_s": round(np_audio["music_and_effect_anchors"]["bgm05B"]["observed_start_s"] -
                                                    np_audio["music_and_effect_anchors"]["bgm05A"]["observed_start_s"], 6),
            "build16_step": np_step["id"], "build16_fallback_args": np_step["args"],
            "build16_fallback_asset": np_step["media"]["product_asset"],
            "build16_resume": "restores captured A/current offset with no B successor",
            "matching_isolated_B0_slot": None,
        },
    }

    ota = obj(SOURCE / "OTA/ota-source-r05/各场/50_1.json")
    ota_events = {row["site"]["offset"]: row for row in ota["events"]}
    ota_slot, _ = save(OLD / "build-10-ota" / SAVES / "slot-01.a.save")
    ota_summary = bookmark_summary(ota_slot["bookmark"])
    ota_scene = scene("OTA", "50_1")
    ota_bgma = step_at(ota_scene, "g08:ota_50_1:bgm[0]")
    assert ota_summary["position"] == {"source": "OTA", "scene": "50_1", "step": "line-2"}
    assert ota_events[503]["parameters"][0]["signed"] == 47
    assert ota_events[699]["operation"] == "ota.op.61" and ota_events[999]["operation"] == "ota.op.16"
    assert ota_bgma["media"]["product_asset"].endswith("bgm__bgm01a.ogg")
    assert not any(row["source"] == "OTA" for row in audio["scenes"])
    ota_record = {
        "source_prefix": [{"pc": pc, "op": ota_events[pc]["operation"]} for pc in (503, 546, 580, 609, 627, 644, 676, 699, 981, 999)],
        "source_bgm_number": 47,
        "source_wait_manage_voice": ota["rules"]["tob.16"]["paths"]["load_success"],
        "original_effect_recipe_rebuild_proof": "工程记录/2026-11-21_对于OTA3243原版演出状态存档和重建的修改.md",
        "old_product_slot": ota_summary,
        "build16_fallback_asset": ota_bgma["media"]["product_asset"],
        "original_ordinary_save_at_50_1_opening_proved": False,
    }
    read(ROOT / ota_record["original_effect_recipe_rebuild_proof"])
    return {
        "schema": "wingless-restore-delta-r01",
        "scope": "fixed_build16_offline_save_decode_and_source_code_difference",
        "pck_sha256": PCK, "scene_tree_sha256": TREE, "source_line_pins": program_sites,
        "OT_legacy_visual_slots": known_stage_cases, "OT_first_line_log": first_line,
        "OT_menu_slot": menu_data, "OT_branch_flow": branch_data,
        "OTV_J2": vita_record, "OTR_01D": r_record, "NP": np_record, "OTA_50_1": ota_record,
        "reused_build16_runs": len(tests["checks"]),
        "input_sha256": INPUTS,
    }


if __name__ == "__main__":
    result = json.dumps(main(), ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if sys.argv[1:] == ["--verify"]:
        assert result == (HERE / "回执.json").read_text(encoding="utf-8")
        print("Pinned build16 and all restore evidence match.")
    elif not sys.argv[1:]:
        sys.stdout.write(result)
    else:
        raise SystemExit("Usage: python -B -X utf8 复算.py [--verify]")
