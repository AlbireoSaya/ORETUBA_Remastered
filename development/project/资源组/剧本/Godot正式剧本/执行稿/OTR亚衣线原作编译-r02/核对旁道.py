"""只读核对已安装 build16 的 OTR 专用消费路径。"""

import argparse
from collections import Counter
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import sqlite3


HERE = Path(__file__).resolve().parent
ROOT = next(path for path in HERE.parents if (path / "AGENTS.md").is_file())
BASE = HERE.with_name("OTR亚衣线原作编译-r01")
OTR = HERE.parents[1] / "逐场演出/OTR"
BUILD = ROOT / "临时/Godot-r07-program-release-hotfix-r06/build-16"
INSTALL = ROOT / "成品/我们没有翅膀_Godot试玩"
DATA = INSTALL / "formal_data"
TRACK = DATA / "执行稿/r07"
LIB = HERE.parents[3] / "游戏资源库/五源定稿候选/r05/catalog.sqlite3"
REVIEW = ROOT / "工程记录/2026-11-28_对于OTR亚衣线build16执行消费差额的独立审查.md"
PINNED = {
    "pck": (INSTALL / "Wingless.pck", "a2f672477a0937ead298b40185714135eb43a4a17c6c39566b41f2690aea0845"),
    "base": (BASE / "固定回执.json", "6536658d4cc376a75542db5a3a708d2fa6e3c8364b5a79c72cb17a9e198f67da"),
    "review": (REVIEW, "08643507a351651fa3f4d6c31a4b109fd5ce1d23a756bef2a397e9050e2b2c81"),
    "catalog": (LIB, "42ff4111be163ff405ac681f357e6800e953048e90f96c2c33812961622aaf93"),
}
TREE = "33e1cf6fdb00ec4828614aa635315916ecc76a43721e04d3a7936a723786f355"
CAPTURE = "original_and_current_player_window_pending"


def read(path):
    return json.loads(path.read_bytes())


def rows(path):
    with path.open(encoding="utf-8-sig") as stream:
        return [json.loads(line) for line in stream]


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def proof(path):
    return {"path": path.relative_to(ROOT).as_posix(), "sha256": sha(path)}


def checked(text, *needles):
    for needle in needles:
        assert needle in text, needle


def callback(file_name, function, *needles):
    path = BUILD / "project/formal" / file_name
    evidence = proof(path)
    assert evidence["sha256"] == PROGRAM_PINS[f"formal\\{file_name}"].lower(), file_name
    text = path.read_text(encoding="utf-8")
    functions = list(re.finditer(r"(?m)^func (\w+)\(", text))
    for index, match in enumerate(functions):
        if match[1] == function:
            stop = functions[index + 1].start() if index + 1 < len(functions) else len(text)
            checked(text[match.start():stop], *needles)
            return {**evidence, "line": text.count("\n", 0, match.start()) + 1, "function": function}
    raise AssertionError((file_name, function))


def track(source, scene):
    matches = [row for row in SCENE_MANIFEST["scenes"] if (row["source"], row["scene"]) == (source, scene)]
    assert len(matches) == 1, (source, scene)
    path = TRACK / matches[0]["file"]
    evidence = proof(path)
    assert evidence["sha256"] == matches[0]["sha256"]
    return read(path), evidence


def pointer(scene, step_id):
    return next(step for step in scene["steps"] if step["id"] == step_id)


def media_file(path):
    assert path.startswith("res://media/")
    relative = path.removeprefix("res://")
    target = DATA / relative
    assert target.resolve().is_relative_to(DATA.resolve())
    evidence = proof(target)
    assert evidence["sha256"] == target.stem.lower(), path
    return evidence


def scope_counts():
    slots = rows(BASE / "逐场消费差额.jsonl")
    positions = rows(BASE / "逐位消费差额.jsonl")
    uses = rows(BASE / "素材消费差额.jsonl")
    by_scene = Counter(row["scene"] for row in positions)
    groups = {"scene_uses": [], "site_only_with_positions": [], "site_only_empty": []}
    for row in slots:
        name, count = row["scene"], row["source_records"]
        assert by_scene[name] == count
        if row["scope"] == "scene_uses":
            assert count > 0
            group = "scene_uses"
        else:
            assert row["scope"] == "site_only"
            group = "site_only_with_positions" if count else "site_only_empty"
        groups[group].append({"scene": name, "admitted_records": count})
    assert tuple(map(len, groups.values())) == (31, 6, 25)
    admitted = {row["use_id"] for row in uses}
    assert len(admitted) == len(uses) == 4369
    return {
        "frozen_entry_count": len(slots),
        "with_admitted_positions": sum(bool(row["source_records"]) for row in slots),
        "zero_admitted_positions": len(groups["site_only_empty"]),
        "admitted_sites": len(positions),
        "admitted_use_ids": len(admitted),
        "groups": groups,
        "evidence": [proof(BASE / name) for name in ("逐场消费差额.jsonl", "逐位消费差额.jsonl", "素材消费差额.jsonl")],
    }, admitted, positions


def candidates(ids, admitted):
    assert not admitted.intersection(ids)
    placeholders = ",".join("?" for _ in ids)
    with closing(sqlite3.connect(LIB.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        result = db.execute(f"""
            SELECT use_id, source, scene, asset_key, scope_status, selection_status, canonical_id
            FROM asset_call WHERE source='OTR' AND use_id IN ({placeholders}) ORDER BY use_id
        """, ids)
        fields = [column[0] for column in result.description]
        found = {row[0]: dict(zip(fields, row)) for row in result}
    assert set(found) == set(ids), (set(ids) - set(found))
    for row in found.values():
        assert row["scope_status"] == row["selection_status"] == "candidate" and row["canonical_id"] is None
    return found


def credits(services):
    scene, scene_proof = track("OTR", "s03c_19a.tob")
    step = pointer(scene, "host-otr.ai_19a_after_sr05")
    assert step["origin"]["site"]["start"] == 24980 and step["resolver"] == "otr.ai_19a_after_sr05"
    contract = DATA / "影片合同-r01.json"
    entry = read(contract)["entries"]["otr.credits.sr_05"]
    assert entry["trigger"]["site"] == 24735 and entry["resume"]["site"] == 24928
    assert entry["media"] is None and "otr-credits" not in services
    [adapter] = entry["adapters"]
    wanted = adapter["media"]
    assert (adapter["id"], adapter["activation"], wanted["source"], wanted["use_id"]) == (
        "same_character_subtitled_ed", "explicit_product_selection", "OTV", 609162)
    assert not (DATA / "presentation-movies.json").exists()
    inventory = DATA / "oped-resources.json"
    [movie] = [row for row in read(inventory)["movies"] if (row["source"], row["asset_key"]) ==
               (wanted["source"], wanted["asset_key"])]
    assert movie["raster_size"] == [1920, 1080] and movie["runtime_verified"] is False
    assert DATA / movie["file_relative_path"] == ROOT / media_file(movie["resource_path"])["path"]
    return {
        "scene": scene["scene"],
        "default_step": step["id"],
        "original_call_site": 24735,
        "original_parent_resume_site": 24928,
        "default_path": {"profile": "original", "service": "otr-credits", "status": "service_not_bound",
                         "did_start": False, "session": "blocked_before_finish"},
        "explicit_adapter": {"id": adapter["id"], "profile": "subtitled_mp4",
                             "source": wanted["source"], "use_id": wanted["use_id"],
                             "asset_key": wanted["asset_key"], "path": movie["resource_path"],
                             "sha256": movie["sha256"], "raster_size": movie["raster_size"],
                             "window_playback_verified": False},
        "successful_parent_fence": {"epoch_visit_operation_and_parent_frame_match": True,
                                    "normal": {"G712": 1, "G0[10]+20": 1},
                                    "valid_cancel": {"G712": 1, "G0[10]+20": "preserve"},
                                    "r_original_next_cursor": 450},
        "data_evidence": [scene_proof, proof(contract), proof(inventory), proof(DATA / "presentation-services.json")],
        "call_evidence": [
            callback("player.gd", "_load_settings", '"credits_presentation", CREDITS_ORIGINAL'),
            callback("player.gd", "_select_credits_mode", "CREDITS_SUBTITLED if index == 1 else CREDITS_ORIGINAL"),
            callback("player.gd", "_apply_credits_preference", "credits_presentation"),
            callback("controls.gd", "resolve", '"otr.ai_19a_after_sr05":', '"TOB_FILE", 24735', '"otr-credits"'),
            callback("controls_ot.gd", "_service", '"subtitled_mp4"', '"explicit_product_selection"', '"adapter_media"'),
            callback("presentation.gd", "_execute", '"control.service":', "_play_service"),
            callback("presentation.gd", "_play_service", "_play_adapted_credits", "_catalog.service", '"service_not_bound"'),
            callback("presentation.gd", "_play_adapted_credits", 'media.has("use_id")', "await _play_movie"),
            callback("presentation.gd", "_play_movie", "_catalog.movie", "_main_file", "await _movie.play_file(_catalog.physical_path(path)"),
            callback("presentation_catalog.gd", "movie", '"presentation-movies.json"', '"oped-resources.json"', "_bound_mp4(choice)"),
            callback("presentation_catalog.gd", "_bound_mp4", "root.path_join(relative)", '"bound_mp4_unavailable"'),
            callback("session.gd", "complete", 'receipt.get("ok") != true', "return _block", 'owner.call("finish"'),
            callback("controls_ot.gd", "finish", '"parent_frame_id"', '"adapter_id"', '"operation_id"', '"released"'),
            callback("controls.gd", "_finish_extra", '"otr-credits":', 'flags"]["712"] = 1', 'flags"]["10:5"] = 1', '"pc": 24928'),
        ],
    }


def openings(services, admitted):
    specifications = {
        "otr-04c-open": ("s03c_04c.tob", 730, 1963, 1988, (699647, 699648, 699650)),
        "otr-23a-open": ("s03_23a.tob", 158, 1473, 1568, (696923, 696924, 696925)),
    }
    program = (BUILD / "project/formal/presentation.gd").read_text(encoding="utf-8")
    bound_candidates = candidates([key for values in specifications.values() for key in values[4]], admitted)
    result = []
    for service, (scene, entry, bgm_at, bg_at, ids) in specifications.items():
        checked(program, f'"{service}": {{"scene": "{scene}", "entry": {entry}, "bgm": {bgm_at}, "background": {bg_at}}}')
        row = services[service][scene]
        bgm, bg = row["bgm"], row["background"]
        assert row["source"] == "OTR" and row["scene"] == scene and row["requires_fresh"] is True
        assert (bgm["site"], bg["site"]) == (bgm_at, bg_at)
        assert (bgm["intro_use_id"], bgm["loop_use_id"], bg["use_id"]) == ids
        assert all(bound_candidates[ident]["scene"] == scene for ident in ids)
        assert bound_candidates[ids[-1]]["asset_key"] == bg["asset_key"]
        result.append({
            "service": service, "scene": scene, "native_entry_at": entry,
            "guard": {"requires_fresh": True, "source": "OTR", "G734": 0, "epoch_owner": "current"},
            "bgm_number": bgm["number"], "service_wait_field": row.get("wait_site"),
            "parts": [{
                **bound_candidates[key], "component": component, "site": site,
                "service_path": path, "loose_file": media_file(path), "included_in_4369": False,
            } for key, component, site, path in zip(ids, ("bgm_intro", "bgm_loop", "background"),
                                                   (bgm_at, bgm_at, bg_at), (bgm["intro"], bgm["loop"], bg["file"]))],
        })
    r04c, r04c_track = track("OTR", "s03c_04c.tob")
    step = pointer(r04c, r04c["entry"])
    assert step["resolver"] == "otr.ai_04c_canonical_body" and step["args"]["native_entry_at"] == 730
    assert result[0]["service_wait_field"] == 2023
    return {
        "count": len(bound_candidates),
        "included_in_4369": 0,
        "scenes": result,
        "04c_track": r04c_track,
        "04c_wait_2023_explicitly_consumed_by_opening_renderer": False,
        "call_evidence": [
            callback("controls.gd", "resolve", '"otr.ai_04c_canonical_body":', 'int(r["flags"]["734"]) != 0', '"wait_at": 2023'),
            callback("controls.gd", "before_step", '_r_coda_owns', '"line-14":', '"otr-23a-open"'),
            callback("presentation.gd", "_play_service", '"fresh"', '"native_entry_at"', "_play_r_opening"),
            callback("presentation_catalog.gd", "service", '"presentation-services.json"', "entry.get(scene, entry)"),
            callback("presentation_catalog.gd", "physical_path", "root.path_join(relative)", "FileAccess.file_exists(local)"),
            callback("presentation.gd", "_play_r_opening", "_catalog.texture", "_catalog.physical_path", '_start_sound("bgm", intro, false', "_bgm_successor = loop", 'await _stage.apply("stage.background"', "await get_tree().process_frame"),
            callback("presentation.gd", "_retire_sound", "_bgm_successor", "_start_sound"),
            callback("controls.gd", "_finish_extra", '"otr-04c-open":', "_r_shared_body", '"otr-23a-open":', '["294"] = 1'),
        ],
    }


def coda():
    donor_file = DATA / "otr-cursor-receipts.json"
    donor = read(donor_file)
    anchors = [(row["origin_scene"], row["origin_site"], row["target_scene"], row["target_site"])
               for row in donor["transitions"]]
    required = [("s03c_20a.tob", 16588, "s03_23a.tob", 158), ("s03_23a.tob", 5231, "s03_24.tob", 146)]
    assert all(anchor in anchors for anchor in required)
    shared, shared_proof = track("OT", "s03_23a.sob")
    assert pointer(shared, "line-14")["origin"]["site"]["source_address"] == 956
    r23, r23_proof = track("OTR", "s03_23a.tob")
    r24, r24_proof = track("OTR", "s03_24.tob")
    assert pointer(r23, r23["entry"])["resolver"] == "otr.ai_23a_coda_branch"
    assert pointer(r24, r24["entry"])["resolver"] == "otr.ai_24_source_frame_return"
    return {
        "loaded_donor_transitions": required,
        "direct_resolvers": {"otr.ai_23a_coda_branch": "blocked", "otr.ai_24_source_frame_return": "blocked"},
        "synthesized_entry": {"required_G734": 0, "same_parent_frame_and_epoch": True, "ot_body_start": 956,
                              "input_stops": [2177, 4798], "close_sites": [4919, 4948, 4978, 4996, 5013, 5030]},
        "synthesized_return": {
            "cache_value": "G718 = int((G1 & G2 & int(G609 == 0)) == 0)",
            "cache_0": {"status": "blocked", "reachable_original_target": "s03_24.tob@146"},
            "cache_1": {"status": "parent_return_after_donor_checks", "donor_sites": [5179, 5231, 5341], "G608": 1},
            "original_revisit_G734_nonzero": "blocked_at_entry",
        },
        "data_evidence": [proof(donor_file), shared_proof, r23_proof, r24_proof, proof(OTR / "r03/终局边界.jsonl")],
        "call_evidence": [
            callback("controls.gd", "enter", "_r_coda_entry"),
            callback("controls.gd", "resolve", '"otr.ai_23a_coda_branch", "otr.ai_24_source_frame_return":', "_r_coda_close"),
            callback("controls.gd", "_r_20a_tail", '"sr05_return"', '16588, "s03_23a.tob"', '"parent_frame_id"'),
            callback("controls.gd", "_r_coda_owns", '"s03_23a.sob"', '"stack_frame_id"'),
            callback("controls.gd", "_r_coda_entry", '"TOB_FILE"', 'r["flags"]["734"]', "!= 956", 'flags["718"]', '["cache"]'),
            callback("controls.gd", "before_step", '"line-14":', "2177", "4798", "_r_coda_silence_ready"),
            callback("controls.gd", "_r_coda_close", '"stage_started"', '"body_done"', '"body_visit"', "5030"),
            callback("presentation.gd", "_close_r23a", '"character_clear_site"', "_fade_sound", "await _stage.apply", '"superseded"'),
            callback("controls.gd", "_r_coda_return", 'coda.get("cache") == 0', "R24 画音与原回场尚未接入", "5179", "5231", "5341", '["608"] = 1', "_restore_main"),
        ],
    }


def menu(admitted):
    original_file = OTR / "r04/01D选择窗原图.json"
    original = read(original_file)
    source_choices = original["dispatch"]
    assert [item["position"] for item in source_choices] == [14534, 15209]
    assert original["precondition"]["original_nonempty_prompt_start"] == 14494
    ids = [row["use_id"] for row in original["dependencies"]]
    dependencies = candidates(ids, admitted)
    assert len(dependencies) == 18 and len({row["asset_key"] for row in dependencies.values()}) == 9
    assert all(row["scope_allows_control"] and not row["admit_assets"] for row in original["dependencies"])
    r01d, r01d_proof = track("OTR", "s03c_01d.tob")
    host, host_proof = track("OT", "s03c_01d.sob")
    d2, d2_proof = track("OTR", "s03c_01d2.tob")
    original_menu = next(row["step"] for row in r01d["native_controls"] if row["step"]["id"] == "native-15209")
    assert len(original_menu["args"]["options"]) == 2
    installed_menu = pointer(r01d, r01d["entry"])
    assert installed_menu["resolver"] == "otr.ai_choice_01d"
    args = installed_menu["args"]
    assert args["r_result_var"] == 752
    accept, refuse = args["r_accepted_rows"]
    assert (accept["row"], accept["write_766"], refuse["row"], refuse["inherit_766"]) == (0, 1, 1, True)
    arm = pointer(d2, "native-2077")
    assert arm["args"]["pending_voice_only"] is True
    [voice] = arm["args"]["resources"]
    assert voice["use_id"] == 697459 and voice["use_id"] in admitted
    assert voice["asset_key"] == "OTR:voice.lpk:ai_5001.ogg"
    assert pointer(d2, "site-line-2140")["origin"]["site"]["start"] == 2140
    assert any(row["step"]["id"] == "handoff-otr-01d-at-12480" for row in host["native_controls"])
    donor_file = DATA / "otr-cursor-receipts.json"
    donor = read(donor_file)
    joins = [(row["origin_scene"], row["origin_site"], row["target_scene"], row["target_site"])
             for row in donor["transitions"] if row["origin_scene"] in ("s03c_01d1.tob", "s03c_01d2.tob")]
    assert joins == [("s03c_01d1.tob", 4307, "s03c_01e.tob", 654), ("s03c_01d2.tob", 4121, "s03c_01e.tob", 654)]
    return {
        "source_prompt": 14494, "source_queue": 14534, "source_wait": 15209,
        "source_ordinary_condition": source_choices[1]["ordinary_if"],
        "source_events": source_choices[1]["successful_selection"],
        "source_load_check": {"marker": 105, "original_resume": 15209, "G752_requires_live_address": True,
                              "initial_focus": -1, "held_release_and_new_click_need_separate_tests": True},
        "source_widget_image_candidates": list(dependencies.values()),
        "installed": {"handoff": [12440, 12464, 12480], "rows_read_at": 15209, "row_count": 2,
                      "generic_buttons": True, "menu_returns_prompt": False, "native_widget_invoked": False,
                      "accept_wait": 15544, "refuse_arm_and_wait": [2077, 2140],
                      "result": {"G752": "accepted row", "G766": {"row_0": 1, "row_1": "inherit"}},
                      "refuse_voice_use_id": voice["use_id"], "branch_return_donors": joins},
        "data_evidence": [proof(original_file), host_proof, r01d_proof, d2_proof, proof(donor_file)],
        "call_evidence": [
            callback("controls.gd", "after_line", '"line-code-12404-index-0"', "_eligible_01d", "12440", "12464", "12480", '"otr-01d-handoff"'),
            callback("presentation.gd", "_play_service", '"otr-01d-handoff"', "stop_voice()", "_stage.settle_transition()"),
            callback("controls.gd", "_finish_extra", '"otr-01d-handoff":', '["handoff"]["released"] = true'),
            callback("controls.gd", "_original_01d_menu", '"native-15209"', 'source_rows.size() != 2', 'return {"kind": "choice", "options": rows}'),
            callback("player.gd", "_show_choices", 'state.get("prompt", "")', "_make_button", "button.pressed.connect"),
            callback("controls.gd", "_choose_01d", '"r_result_var"', '"write_766"', '"582"', '"r_owner"'),
            callback("controls.gd", "resolve", '"pc": 15544', '"pc": 2140', "_r_rejoin"),
            callback("presentation.gd", "_execute", '"native-2077"', '"site-line-2140"', '"pending_voice_only"'),
            callback("controls.gd", "_r_rejoin", '!= 654', "inherit_V766", "_verified_named_pair", '"canonical_body"'),
            callback("session.gd", "restore", "validate_snapshot"),
            callback("player.gd", "_restore_bookmark", "_session.restore", "_presentation.restore"),
        ],
    }


def previews(positions):
    semantic = OTR / "r03/逐位修订.jsonl"
    chinese = OTR / "r04/回访简介原位.jsonl"
    view = DATA / "流程图/视图.json"
    [ai] = [row for row in read(view)["views"] if row["id"] == "ai"]
    nodes = {row["node_id"] for row in ai["nodes"]}
    assert len(nodes) == 53
    translation = {row["scene"]: row for row in rows(chinese)}
    op127 = [row for row in rows(semantic) if row["affected_rule"] == "preview_modal"]
    audit = {row["coordinate"]["site"]: row for row in positions if row["operation"] == "op127"}
    assert len(op127) == len(translation) == len(audit) == 31
    original = []
    for row in op127:
        scene = row["scene"]
        coords = row["coordinate"]
        details = row["original_rule_detail"]
        reference = audit[coords["site"]]
        assert reference["coordinate"] == coords
        assert reference["status"] == "no_same_position_default_or_appendix"
        assert reference["current_step"] == reference["appendix"] == []
        assert f"OTR:{scene}" in nodes
        assert details["device_mailbox_events"]["yes"] == 0 and details["device_mailbox_events"]["no"] == 1
        assert details["entry_assignment"]["destination"]["index"] == 716
        assert details["source_state_after_modal_input"]["yes"]["G716"] == "retain_modal_entry_value"
        assert details["source_state_after_modal_input"]["no"]["G716"] == "write_0"
        assert details["stop_before_acceptance"]["window_pump_abort"]["next_source_record"] is None
        assert translation[scene]["cn"] and translation[scene]["scene"] == scene
        original.append({"scene": scene, "coordinate": coords, "installed_node_id": f"OTR:{scene}",
                         "current_same_site_consumer": False, "summary_cn_sha256": translation[scene]["cn_utf8_sha256"],
                         "original_next_test": details["successful_continuation"]["original_next_test"]})
    return {
        "original_modal_count": len(original), "product_visible_view_node_count": len(nodes),
        "original_rows": original, "product_matching_nodes": len(original),
        "product_behavior": {"first_visit_bookmark": True, "flow_jump_replays_voice": False,
                             "line_log_jump_replays_voice": True, "applies_original_modal_G716_assignment": False},
        "data_evidence": [proof(semantic), proof(chinese), proof(view)],
        "call_evidence": [
            callback("navigation_history.gd", "note_visit", "_visits.has(node_id)", "_pack_bookmark"),
            callback("navigation_history.gd", "confirm", '"replay_voice": true', '"replay_voice": false'),
            callback("navigation.gd", "_confirm_jump", "_history.confirm()", "restore_requested.emit"),
            callback("player.gd", "_restore_navigation", "_valid_bookmark", "_restore_bookmark"),
            callback("player.gd", "_restore_bookmark", "_session.restore", "_presentation.restore"),
        ],
    }


QA = [
    {"id": "OTR-19A-original", "input": "original/default, 19A active R owner, SR_05 parent call @24735",
     "build16_result": "service_not_bound before finish",
     "criterion": "Verify no start, no G712/seen write, no parent cursor advance. A bound original candidate must separately pass normal ending and allowed cancellation, with receipt identity and child/parent writes observed."},
    {"id": "OTR-19A-explicit-mp4", "input": "subtitled_mp4 chosen in product preferences",
     "build16_result": "OTV UseID 609162 submitted to MP4 backend after exact lookup",
     "criterion": "Capture subtitle picture and sound using the approved MP4 bytes. Verify normal versus valid cancel, and reject stale or mismatched receipt. Keep OTV and original SR_05 coverage separate."},
    {"id": "OTR-04C-23A-fresh", "input": "04C@730 and 23A@158, fresh and matching owner/scene/visit",
     "build16_result": "dedicated renderer can open six loose files under its gates; original 04C @2023 wait requires separate proof",
     "criterion": "Observe correct background and intro into loop, and reject wrong scene/cursor/visit or missing component. Capture 04C original click/wait before the shared body and prove comparison separately."},
    {"id": "OTR-23A-cache", "input": "same parent and epoch through R20A@16588, run cache=0/1 and G734 nonzero",
     "build16_result": "cache=0 blocks after close, cache=1 can return to the parent, recall blocks on entry",
     "criterion": "Observe both waits, audio/stage join and exact parent state for cache=1. For cache=0 record R24@146 and R24 G734-dependent return behavior when supported. Check a stale or incomplete close cannot advance."},
    {"id": "OTR-01D-choice", "input": "normal OT wait @12440, guard @12464, handoff @12480, then both OTR choices",
     "build16_result": "two generic rows, absent original prompt/widget, both release/join gates represented",
     "criterion": "Capture original prompt @14494, register @14534, wait @15209, events 20/21 and G752. Test both rejoin anchors and save/reopen before acceptance with focus and fresh input, including held release and stop-pump."},
    {"id": "OTR-op127-revisit", "input": "original 06A representative with G716 entry 3, YES/NO/pump stop, plus separate product flow and log jump",
     "build16_result": "product bookmark restore with no same-site original modal for all 31",
     "criterion": "Original YES retains G716 and NO writes 0; test separates device event from subsequent @1358 branch and verifies no continuation on stop. Check product flow and log voice replay independently, and use the other 30 original anchors for route-specific outcomes."},
]


def bridge_boundaries(services):
    donor_file = DATA / "otr-cursor-receipts.json"
    pair = next(row for row in read(donor_file)["transitions"] if row["origin_scene"] == "s04_05i.tob"
                and row["origin_site"] == 27043)
    assert pair["target_scene"] == "s04_06j1.tob" and pair["target_site"] == 182
    track_evidence = []
    for name in (pair["origin_scene"], pair["target_scene"]):
        scene, evidence = track("OTR", name)
        assert pointer(scene, "blocked-exit")["kind"] == "blocked"
        track_evidence.append(evidence)
    assert "otr-04b-reconcile" in services
    return {
        "04b_reconciliation": {"service": "otr-04b-reconcile", "resource_owner": "OT", "source_sites": [50796, 50980, 51052]},
        "05i_to_06j1": {"pair": pair, "direct_tracks": "blocked-exit", "requires_paired_choice_and_current_owner": True},
        "data_evidence": [proof(donor_file), *track_evidence],
        "call_evidence": [
            callback("controls.gd", "_r_04b_cut", '"otr-04b-reconcile"', '"source": "OT"', "[50716, 51128]"),
            callback("presentation.gd", "_play_service", '"otr-04b-reconcile"', "_play_reconciliation"),
            callback("controls.gd", "choose", '"r-aya-paired-05i-21940"', "_aya.plan_paired_05i", '"752"'),
            callback("controls.gd", "_capture_r", '"r_05i"', "27043", "182", "_aya.capture"),
            callback("controls.gd", "_r_guard_tail", 'row["cache718"]', "_r_named", "_aya.plan_tail"),
        ],
    }


def emit(path, data, verify):
    content = (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    if verify:
        assert path.read_bytes() == content, path
    else:
        with path.open("xb") as stream:
            stream.write(content)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--verify", action="store_true", help="复算比对固定成品，不写入")
    verify = cli.parse_args().verify
    inputs = {}
    for label, (path, expected) in PINNED.items():
        evidence = proof(path)
        assert evidence["sha256"] == expected, (label, evidence)
        inputs[label] = evidence
    program_manifest = BUILD / "formal-source-sha256.json"
    PROGRAM_PINS = {row["File"]: row["SHA256"] for row in read(program_manifest)}
    SCENE_MANIFEST = read(TRACK / "manifest.json")
    assert SCENE_MANIFEST["scene_tree_sha256"] == TREE
    services = read(DATA / "presentation-services.json")["services"]
    scope, admitted, positions = scope_counts()
    data = {
        "schema": "otr-build16-execution-consumption-supplement/2",
        "evidence_level": "installed_artifacts_and_frozen_code_static_trace",
        "next_window_validation": CAPTURE,
        "scope": scope, "19a_credits": credits(services), "opening_services": openings(services, admitted),
        "23a_coda": coda(), "01d_menu": menu(admitted), "31_op127_vs_product_navigation": previews(positions),
        "related_bridges": bridge_boundaries(services),
        "program_qa": QA,
    }
    output = HERE / "执行消费旁道.json"
    emit(output, data, verify)
    emit(HERE / "固定回执.json", {
        "schema": "otr-build16-execution-consumption-supplement-receipt/2",
        "scene_tree_sha256": TREE,
        "inputs": {**inputs, "build_manifest": proof(program_manifest), "scene_manifest": proof(TRACK / "manifest.json")},
        "output": proof(output),
        "method": proof(Path(__file__).resolve()),
        "operator_readme": proof(HERE / "README.md"),
        "window_evidence_added": 0,
        "files_copied": 0,
    }, verify)
    print(f"62 entries / 37 admit positions / 25 zero / 4369 selected uses / 6 direct candidates / 18 menu candidates / 31 original modals / {sha(output)}")

