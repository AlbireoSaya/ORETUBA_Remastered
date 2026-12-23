"""Rebuild original-position reference traces and program acceptance inputs for OTV."""
from collections import Counter, defaultdict
from hashlib import file_digest, sha256
from pathlib import Path
import argparse
import json
import sqlite3
from contextlib import closing


HERE = Path(__file__).resolve().parent
FORMAL = HERE.parents[1]
OTV = FORMAL / "逐场演出/OTV"
R03 = OTV / "原作核验-r03"
ASSETS = FORMAL.parents[1] / "游戏资源库/五源定稿候选/r05"
WORKSPACE = next(path for path in HERE.parents if (path / "AGENTS.md").is_file())
EVIDENCE = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114/otv-20261121")
ENTRY = "S01_14J2"
END = "M09_02"
PINS = {
    "source_atlas": (R03 / "回执.json", "8f02ab50126103686cb53d8dc081e48b745cc42cec8e1733b4b716afe617abb7"),
    "source_contract": (R03 / "统一编译源合同-r01.json", "e9b711002e72b2330fc61af8c5d8ef1d9189bf5670d050f3547b43928dbddd6f"),
    "host_audit": (R03 / "build16宿主与素材对照-r01.json", "33cbdf5e27cb42d782931ef06a2d5f4c5ff64b30329f12c880ed18b402fc7482"),
    "host_corrections": (R03 / "build16宿主消费勘误-r02.json", "60df0793119f44c3ac8e275d650c8fdf812fd22dd46b735ab296d898ec2557d9"),
    "character_binding": (HERE.parent / "OTV角色数据适配-r01/角色绑定.json", "2a4fbdadeb03dd7c42ad800b4bcaf48aa0d92aa4ee0b6250e1e7cc7b2774b4bb"),
    "character_review": (WORKSPACE / "工程记录/2026-11-28_对于OTV角色原数据适配r01的独立审查.md", "5956de270eb73cebde6d03c80a82880b9a6e9ac16388171ef36f28318f2fc65e"),
    "dynamic_proof": (R03 / "动态原证回执-r01.json", "d5c4bb2dcb6b1030eee574e9d07799c71c4179cc82d56ff3c48222dd7114dd4d"),
    "capture_proof": (R03 / "动作转场原证-r01.json", "5128dc3af47528d4c5d230ccf1eccb66728c23d5af43f73bc65db75d17aa17e8"),
    "final_catalog": (ASSETS / "catalog.sqlite3", "42ff4111be163ff405ac681f357e6800e953048e90f96c2c33812961622aaf93"),
    "route_sites": (EVIDENCE / "route-coverage-r01/data/task-sites.jsonl", "458ce3bb01cf5f5c37a2b6ea13321239b191ce29bb525c7d077cda024b5280bc"),
    "source_revisit": (EVIDENCE / "review-scene-jump-source-r01/review.md", "8d03f3ed0a366efdee1edf692672bbe1f8b193be9d31876e5f779d2500d4c730"),
    "source_load": (EVIDENCE / "review-next-scene-source-r02/review.md", "83bcbfaf6e0134caa857fe49825f8e76f19e88e968ebcf1e6b2fc4bafa654dfe"),
    "source_movie": (EVIDENCE / "review-source-movie-ending-full-r01/review.md", "63eca1d76eaebaf34e896cbe82745e9d52469e0511c3b5f47b45195989da334c"),
    "source_ordinary_restore": (EVIDENCE / "source-save-semantics-r02/source-cpu-proof.json", "15ab88a5e20e2627d12e19a1095c8a8064953fa659f2907b0b07f5b65e011147"),
    "source_quick_restore": (EVIDENCE / "source-save-lifecycle-r02/source-delta-proof.json", "70aeb68c234cac5717bd168cdacf0f7dfba516704282435777de3e595fc72955"),
    "source_ending": (EVIDENCE / "source-ending-return-r01/native-return-proof-r02.json", "635fe4675561accc9c46c261ff8f323fe99772c928ec3ffc024b2f798b78df77"),
}
STRUCTURES = {"StartUp", "LoadTexture", "TaskList"}
WAITS = {
    "SceneJumpDialog": "revisit_result",
    "SceneJumpDialogEnd": "revisit_surface_released",
    "Message": "current_message_advanced",
    "BgmPlay": "bgm_request_submitted",
    "BgmStop": "old_holder_stop_or_fade_submitted",
    "SePlay": "se_original_wait_result",
    "SeStop": "selected_se_original_wait_result",
    "Window": "window_task_advance",
    "TimeWait": "original_timer_release",
    "SpriteBG": "sprite_background_task_advance",
    "SpriteBS": "staged_sprite_preparation_task_advance",
    "Sprite": "sprite_task_advance",
    "SpriteDelete": "sprite_delete_task_advance",
    "SpriteDeleteBG": "background_delete_task_advance",
    "SpriteMove": "sprite_move_original_wait",
    "SpriteMoveEnd": "sprite_move_and_fade_gate",
    "EffectStart": "effect_requested_original_release",
    "EffectEnd": "current_effect_original_release",
    "EffectQuake": "quake_original_wait_result",
    "EffectQuakeEnd": "quake_end_original_wait_result",
    "Flash": "flash_original_release",
    "EyeCatch": "eye_original_release",
    "EyeCatchEnd": "eye_original_retirement",
    "InOut": "two_ready_faces_then_original_advance",
    "InOut_Act": "two_ready_faces_then_original_advance",
    "FadeOut": "fade_original_release",
    "FadeIn": "fade_original_release",
    "CharacterOpen": "actor_resource_and_original_fade_gate",
    "CharacterOpenBS": "actor_staged_resource_and_original_gate",
    "CharacterAction": "action_submit_or_finite_action_wait",
    "CharacterActionEnd": "finite_wait_then_selected_action_end",
    "CharacterMove": "move_original_wait_result",
    "CharacterDelete": "delete_original_wait_result",
    "CharacterWait": "actor_finite_motion_and_ready_gate",
    "GlobalFlagOperation": "original_flag_write_ack",
    "Achievement": "original_achievement_submit_ack",
    "MoviePlay": "movie_request_accepted_and_seen_write",
    "MovieStop": "movie_idle_and_released",
    "NextScene": "original_scene_load_result",
    "End": "original_stack_and_system_return",
    "Tag": "structural_label",
}


def name(path):
    return path.relative_to(WORKSPACE).as_posix() if path.is_relative_to(WORKSPACE) else path.as_posix()


def digest(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_text("utf-8-sig"))


def verified(path, expected):
    if digest(path) != expected:
        raise ValueError(f"Unexpected source fingerprint: {path}")
    return read(path)


def print_json(objects):
    return (json.dumps(objects, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n").encode("utf-8")


def route_sites():
    result = defaultdict(dict)
    with PINS["route_sites"][0].open(encoding="utf-8-sig") as stream:
        for raw in stream:
            row = json.loads(raw)
            scene, start = row["scene"], row["byte_start"]
            assert start not in result[scene]
            result[scene][start] = row
    return result


def catalog():
    with closing(sqlite3.connect((ASSETS / "catalog.sqlite3").as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        rows = db.execute(
            "SELECT use_id,scene,site_json,asset_key,canonical_id,scope_status,selection_status,geometry_json "
            "FROM asset_call WHERE source='OTV' AND use_id IS NOT NULL"
        )
        return {row[0]: row[1:] for row in rows}


def action_evidence():
    phases = {}
    for row in read(PINS["capture_proof"][0])["actions"]:
        site = row["source"]
        phases[site["scene"], site["start"]] = {
            "type": row["type"], "source_coverage": row["factory_scope"],
            "registration_at_exact_source_site": row["registration_request"]["this_site"],
            "remaining": row["remaining"],
        }
    assert Counter(e["type"] for e in phases.values()) == {1: 6, 2: 13, 6: 11}
    return phases


def verify_media(scene, record, approved_lookup):
    selected, dynamic = [], []
    for use in record["uses"]:
        use_id = use["use_id"]
        location, site, key, canonical, scope, status, geometry = approved_lookup[use_id]
        chosen = use["final_catalog_selection"]
        assert (location, json.loads(site), key) == (scene, use["site"], use["asset_key"])
        assert (canonical, scope, status, json.loads(geometry or "null")) == (
            chosen["canonical_id"], chosen["scope"], chosen["status"], chosen["geometry"],
        )
        (selected if key is not None else dynamic).append(use_id)
    return selected, dynamic


def scene_rows(source_refs, route, approved_lookup, character, capture, host_source, atlas):
    compiled = {}
    counts = Counter()
    ops = Counter()
    all_asset_uses = set()
    for ref in source_refs:
        scene = ref["scene"]
        index, source = ref["r03"], ref["source_geometry"]
        facts = verified(WORKSPACE / index["path"], index["sha256"])
        original = verified(WORKSPACE / source["path"], source["sha256"])
        assert facts["scene"] == original["scene"] == scene
        data = {"source_file": source, "observations_file": index,
                "body_reader": facts["existing_body_reader"], "nodes": {},
                "load_declarations": [], "first_root": None,
                "original_source_sha256": facts["source_sha256"]}
        html = R03 / "场景" / f"{scene}.html"
        assert digest(html) == atlas["outputs_sha256"][f"场景/{scene}.html"]
        rendered = html.read_text("utf-8")
        if facts["existing_body_reader"] is not None:
            body = facts["existing_body_reader"]
            reader_path = WORKSPACE / body["reader"]
            assert digest(reader_path) == body["reader_sha256"]
            lines = reader_path.read_text("utf-8")
        else:
            lines = ""
        assert data["body_reader"] is not None or scene == ENTRY
        lookup = character["scenes"].get(scene, {})
        r07_source = host_source[scene]
        source_steps = {row["byte"]: row for row in r07_source["source_sites"]
                        if row["r07_native_control"] is not None}
        for position, (call, observation) in enumerate(zip(original["calls"], facts["records"], strict=True)):
            coordinate, op = call["coordinate"], call["operation"]
            cursor, task_type = coordinate["start"], op["native"]
            site = observation["site"]
            assert (site["task"], site["sha256"], site["byte"]) == (
                coordinate["task"], coordinate["sha256"], [cursor, coordinate["end"]],
            )
            selected, dynamic = verify_media(scene, observation, approved_lookup)
            assert not all_asset_uses.intersection(selected + dynamic)
            all_asset_uses.update(selected + dynamic)
            counts["selected_use_ids"] += len(selected)
            counts["dynamic_use_ids"] += len(dynamic)
            if task_type in STRUCTURES:
                data["load_declarations"].append({"cursor": cursor, "native": task_type, "sha256": site["sha256"],
                                                  "record_index": position})
                counts["load_declarations"] += 1
                continue
            w = route[scene][cursor]
            assert (w["byte_end"], w["kind"], w["line"], w["task"], w["source_sha256"]) == (
                coordinate["end"], task_type, coordinate["line"], coordinate["task"], facts["source_sha256"],
            )
            jump = w["reachable_with_scene_jump"]
            if data["first_root"] is None:
                data["first_root"] = cursor
            assert f'id="task-{cursor}"' in rendered
            body = observation["body_reference"]
            reader_fragment = None
            if body is not None:
                reader_fragment = body["reader_fragment"]
                assert task_type == "Message" and f'id="{reader_fragment}"' in lines
                assert call["line_ref"]["seq"] == body["seq"] and body["rendered_anchor_text_matches_corpus"]
                counts["text_anchors"] += 1
            ports = call["next"]["control"]
            port, = ports
            anchor = {
                "site_sha256": site["sha256"], "task": site["task"], "task_type": task_type,
                "diagram_fragment": f"task-{cursor}", "line": site["line"],
                "dispatch_handler": op["command"] if task_type != "End" else "flow.native_end",
                "release_kind": WAITS[task_type], "next_gate": port,
                "record_index": position, "evidence_level": observation["observation"]["level"],
                "source_wait_fields": observation["source_wait_fields"],
                "ordinary_reachable": w["eligibility"] != "not_reached",
                "jump_reachable": jump,
            }
            r07 = source_steps.pop(cursor, None)
            if task_type == "End":
                assert r07 is None
            else:
                assert r07 is not None and r07["original_ref_sha256"] == site["sha256"], (scene, cursor)
                assert r07["r07_native_control"]["command"] == op["command"]
                anchor["r07_native_ref"] = f"native-{cursor}"
                ops[op["command"]] += 1
            if selected:
                anchor["approved_use_ids"] = selected
            if dynamic:
                anchor["dynamic_use_ids"] = dynamic
            if body is not None:
                anchor["line_ref"] = {"seq": body["seq"], "reader_fragment": reader_fragment,
                                      "cn_sha256": body["cn_sha256"]}
            if str(cursor) in lookup:
                members = [row["use_id"] for row in lookup[str(cursor)]["members"]]
                assert set(members) <= set(selected)
                anchor["character_binding_use_ids"] = members
                counts["character_binding_calls"] += len(members)
            if (scene, cursor) in capture:
                assert anchor["ordinary_reachable"] and not anchor["jump_reachable"]
                anchor["unresolved_capture_phase"] = capture[scene, cursor]
                counts["unresolved_capture_tasks"] += 1
            if task_type == "SceneJumpDialog":
                ob = observation["observation"]
                data["prompt"] = {
                    "cursor": cursor, "read_index": ob["read_bank_index"],
                    "paths": {key: facts["offset"] for key, facts in ob["paths"].items()},
                    "unread_tag_omitted": ob["unread_tag_omitted"],
                }
            if task_type in {"NextScene", "End"}:
                anchor["source_read_index"] = 106 if scene == ENTRY else data["prompt"]["read_index"]
            data["nodes"][str(cursor)] = anchor
        assert not source_steps, scene
        counts["source_task_nodes"] += len(data["nodes"])
        if scene == ENTRY:
            assert source.get("path") and len(data["nodes"]) == 11
            data["entry_contexts"] = facts["entry_contexts"]
            # This excluded raw site appears in the earlier task census only.
            omitted, = set(route[scene]) - {int(cursor) for cursor in data["nodes"]}
            assert route[scene][omitted]["eligibility"] == "not_reached"
            data["excluded_terminal"] = {"task": route[scene][omitted]["task"], "cursor": omitted}
        else:
            assert set(route[scene]) == {int(cursor) for cursor in data["nodes"]}
            assert len(data["load_declarations"]) == 3
        compiled[scene] = data
    assert len(compiled) == 28 and len(ops) == 40 and sum(ops.values()) == 7140
    assert counts == {"load_declarations": 81, "source_task_nodes": 7167, "selected_use_ids": 12395,
                      "dynamic_use_ids": 23012, "text_anchors": 4323, "character_binding_calls": 1137,
                      "unresolved_capture_tasks": 30}, counts
    return compiled, dict(counts), dict(ops)


def revisiting(prompt, *, old, config, created, view_live, choice):
    """Reference decision from the fixed native prompt predicates."""
    if old != 1 or config == 0 or not created or not view_live:
        return {"target": prompt["paths"]["UnreadTag"], "writes_skip_bit": None}
    if choice in {"Cross", "hold", None}:
        return {"target": None, "writes_skip_bit": None}
    if choice == "confirm_continue":
        return {"target": prompt["paths"]["NextTag"], "writes_skip_bit": 0}
    if choice == "confirm_skip":
        return {"target": prompt["paths"]["JumpNextTag"], "writes_skip_bit": 1}
    raise ValueError(choice)


def verified_branch(scene, data, cursor, expect_jump):
    """Walk only recorded graph edges; a load failure is not a successor."""
    trace = []
    while cursor is not None:
        node = data["nodes"][str(cursor)]
        assert node["ordinary_reachable"] and (not expect_jump or node["jump_reachable"]), (scene, cursor)
        assert cursor not in trace, (scene, cursor)
        trace.append(cursor)
        edge = node["next_gate"]
        if edge["kind"] == "native_scene_request":
            target = edge["target"]
            assert target["source"] == "OTV" and target["label"] is None and target["entry_offset"] is None
            return {"cursors": trace, "next_scene_if_load_succeeds": target["scene"],
                    "load_failure": "source_read_mark_then_cleanup_no_target_installed"}
        if edge["kind"] == "parent_frame_or_empty_stack":
            assert scene == END
            return {"cursors": trace, "next_scene_if_load_succeeds": None,
                    "termination": "original_parent_stack_and_storage_gate"}
        assert edge["kind"] == "next_root_task_after_completion" and edge["requires_original_task_gate"]
        assert edge["target"]["scene"] == scene
        cursor = edge["target"]["offset"]
    raise ValueError(f"No boundary at {scene}")


def trace_modes(scenes):
    chain, modes, prompt_tests = [], {}, {}
    scene = ENTRY
    while scene is not None:
        assert scene not in chain
        chain.append(scene)
        data = scenes[scene]
        if scene == ENTRY:
            contexts = {c["id"]: c for c in data["entry_contexts"]}
            default = contexts["PSV_UNJump"]["first_admitted_site"]["offset"]
            jump = contexts["PSV_Jump"]["first_admitted_site"]["offset"]
            assert contexts["OT_same_epoch_bridge"]["first_admitted_site"]["offset"] == default
            assert contexts["PSV_NoJump"]["first_admitted_site"]["offset"] == default
            intro = []
        else:
            p = data["prompt"]
            default = p["paths"]["NextTag"]
            jump = p["paths"]["JumpNextTag"]
            intro = [p["cursor"]]
            cases = [
                ("fresh", 0, 1, False, False, None, default, None),
                ("abnormal_read_byte", 2, 1, False, False, None, default, None),
                ("settings_off", 1, 0, False, False, None, default, None),
                ("no_view_created", 1, 1, False, True, "confirm_skip", default, None),
                ("view_lost_after_open", 1, 1, True, False, "confirm_skip", default, None),
                ("cross_waits", 1, 1, True, True, "Cross", None, None),
                ("held_input_waits", 1, 1, True, True, "hold", None, None),
                ("confirm_default", 1, 1, True, True, "confirm_continue", default, 0),
                ("confirm_skip", 1, 1, True, True, "confirm_skip", jump, 1),
                ("nonzero_settings", 1, 2, True, True, "confirm_skip", jump, 1),
            ]
            prompt_tests[scene] = [
                {"case": label, "input": {"old": old, "config": config, "created": created,
                                         "view_live": live, "choice": choice},
                 "expect": {"target": to, "writes_skip_bit": bit}}
                for label, old, config, created, live, choice, to, bit in cases
            ]
            for test in prompt_tests[scene]:
                assert revisiting(p, **test["input"]) == test["expect"], (scene, test)
        normal = verified_branch(scene, data, default, False)
        skipped = verified_branch(scene, data, jump, True)
        normal["cursors"] = intro + normal["cursors"]
        skipped["cursors"] = intro + skipped["cursors"]
        expected_normal = [int(i) for i, n in data["nodes"].items() if n["ordinary_reachable"]]
        expected_skip = [int(i) for i, n in data["nodes"].items() if n["jump_reachable"]]
        assert normal["cursors"] == expected_normal and skipped["cursors"] == expected_skip
        assert normal["next_scene_if_load_succeeds"] == skipped["next_scene_if_load_succeeds"]
        modes[scene] = {"normal_unread_or_continue": normal, "confirmed_scene_jump": skipped}
        scene = normal["next_scene_if_load_succeeds"]
    assert set(chain) == scenes.keys() and len(chain) == 28 and chain[-1] == END
    assert sum(len(v["normal_unread_or_continue"]["cursors"]) for v in modes.values()) == 7141
    assert sum(len(v["confirmed_scene_jump"]["cursors"]) for v in modes.values()) == 97
    assert len({site for site in modes["M09_01"]["confirmed_scene_jump"]["cursors"] if 145924 <= site <= 147592}) == 0
    return chain, modes, prompt_tests


def target(scenes, scene, cursor, expected):
    node = scenes[scene]["nodes"][str(cursor)]
    assert node["task_type"] == expected
    return {"scene": scene, "cursor": cursor, "task": node["task"],
            "reader_fragment": node["diagram_fragment"], "source_sha256": node["site_sha256"]}


def bridge_gate(state):
    if state["signed_score"] >= 4 or state["ot_target"] != "s01_14j2.sob":
        return "outside_misaki_route"
    if not state["same_epoch"] or not state["fresh_token"]:
        return "reject_handoff"
    if state["reader_pending"] or not state["before_native_tail"] or not state["body_finished"]:
        return "hold_handoff"
    if not state["retirement_receipt"] or not state["receiver_receipt"]:
        return "hold_handoff"
    return "candidate_admitted"


def movie_gate(state):
    latched = state["old_seen"] == 1
    attempted = (state["input"] == "new_physical_start" and (state["hit_raw_bit"] & 8) != 0)
    return {
        "write_seen_to": 1 if state["open_accepted"] else None,
        "current_instance_can_skip": latched,
        "request_close": state["active"] and latched and attempted,
        "advance_from_wait": state["idle"] and state["released"],
    }


def end_gate(state):
    if state["nested_cleanup_pending"]:
        return "wait_for_nested_cleanup"
    if state["parent_frame"]:
        return "return_parent"
    if state["parent_protection"] != 0 or not state["storage_ready"]:
        return "title_mode_0_without_this_save"
    return "title_mode_0_after_mode_8" if state["save_complete"] else "wait_storage_in_mode_8"


def variants(base, test, classify):
    rows = []
    for label, delta, expected in test:
        state = {**base, **delta}
        row = {"case": label, "input": state, "expect": expected}
        assert classify(state) == expected, label
        rows.append(row)
    return rows


def reference_cases(scenes, modes, prompts, host_corrections, host_audit):
    j2_normal = {"signed_score": 3, "ot_target": "s01_14j2.sob", "same_epoch": True, "fresh_token": True,
                 "reader_pending": False, "before_native_tail": True, "body_finished": True,
                 "retirement_receipt": True, "receiver_receipt": True}
    bridge = variants(j2_normal, [
        ("candidate_positive", {}, "candidate_admitted"),
        ("score_four", {"signed_score": 4}, "outside_misaki_route"),
        ("wrong_actual_target", {"ot_target": "s01_14j1.sob"}, "outside_misaki_route"),
        ("stale_epoch", {"same_epoch": False}, "reject_handoff"),
        ("used_token", {"fresh_token": False}, "reject_handoff"),
        ("reader_pending", {"reader_pending": True}, "hold_handoff"),
        ("source_tail_already_entered", {"before_native_tail": False}, "hold_handoff"),
        ("body_not_finished", {"body_finished": False}, "hold_handoff"),
        ("no_retire_receipt", {"retirement_receipt": False}, "hold_handoff"),
        ("no_receiver_receipt", {"receiver_receipt": False}, "hold_handoff"),
    ], bridge_gate)
    movie = {"old_seen": 1, "open_accepted": True, "active": True, "input": "new_physical_start",
             "hit_raw_bit": 8, "idle": False, "released": False}
    movietest = variants(movie, [
        ("fresh_start_refused", {"old_seen": 0}, {
            "write_seen_to": 1, "current_instance_can_skip": False, "request_close": False, "advance_from_wait": False}),
        ("noncanonical_seen_refused", {"old_seen": 2}, {
            "write_seen_to": 1, "current_instance_can_skip": False, "request_close": False, "advance_from_wait": False}),
        ("repeat_new_start_closes", {}, {
            "write_seen_to": 1, "current_instance_can_skip": True, "request_close": True, "advance_from_wait": False}),
        ("repeat_hold_has_no_new_hit", {"input": "held_from_previous_frame", "hit_raw_bit": 0}, {
            "write_seen_to": 1, "current_instance_can_skip": True, "request_close": False, "advance_from_wait": False}),
        ("repeat_unrelated_bit", {"hit_raw_bit": 16}, {
            "write_seen_to": 1, "current_instance_can_skip": True, "request_close": False, "advance_from_wait": False}),
        ("idle_but_holder_not_released", {"input": "none", "active": False, "idle": True}, {
            "write_seen_to": 1, "current_instance_can_skip": True, "request_close": False, "advance_from_wait": False}),
        ("idle_and_released_advances", {"input": "none", "active": False, "idle": True, "released": True}, {
            "write_seen_to": 1, "current_instance_can_skip": True, "request_close": False, "advance_from_wait": True}),
    ], movie_gate)
    terminal = {"nested_cleanup_pending": False, "parent_frame": False, "parent_protection": 0,
                "storage_ready": True, "save_complete": False}
    endtest = variants(terminal, [
        ("pending_nested_cleanup", {"nested_cleanup_pending": True}, "wait_for_nested_cleanup"),
        ("return_parent_frame", {"parent_frame": True}, "return_parent"),
        ("empty_with_storage_wait", {}, "wait_storage_in_mode_8"),
        ("empty_with_storage_done", {"save_complete": True}, "title_mode_0_after_mode_8"),
        ("empty_without_storage", {"storage_ready": False}, "title_mode_0_without_this_save"),
        ("empty_with_parent_protection", {"parent_protection": 1}, "title_mode_0_without_this_save"),
    ], end_gate)
    j2_sites = [
        target(scenes, ENTRY, 17384, "SePlay"), target(scenes, ENTRY, 18093, "BgmStop"),
        target(scenes, ENTRY, 18169, "FadeOut"), target(scenes, ENTRY, 18919, "NextScene"),
    ]
    film = [
        target(scenes, "M09_01", offset, kind) for offset, kind in [
            (145924, "GlobalFlagOperation"), (146080, "Achievement"), (147019, "MoviePlay"),
            (147119, "TimeWait"), (147178, "SpriteBG"), (147530, "MovieStop"),
            (147592, "SpriteBG"), (148148, "NextScene"),
        ]
    ]
    assert 556880 in scenes["M09_01"]["nodes"]["147019"]["approved_use_ids"]
    assert 556881 in scenes["M09_01"]["nodes"]["147530"]["dynamic_use_ids"]
    assert 580524 in scenes[ENTRY]["nodes"]["18093"]["dynamic_use_ids"]
    jump_film_scene = modes["M09_01"]["confirmed_scene_jump"]["cursors"]
    assert {item["cursor"] for item in film[:-1]}.isdisjoint(jump_film_scene)
    assert film[-1]["cursor"] in jump_film_scene
    first = [
        target(scenes, "M01_01", offset, kind) for offset, kind in [
            (2871, "InOut"), (3044, "Message"), (3216, "BgmPlay"), (3316, "Message")
        ]
    ]
    ordered_character = [
        target(scenes, "M09_01", offset, kind) for offset, kind in [
            (50629, "CharacterOpen"), (51431, "CharacterOpen"), (51862, "CharacterAction"),
            (52305, "CharacterActionEnd"),
        ]
    ]
    assert scenes["M09_01"]["nodes"]["51862"]["character_binding_use_ids"] == [103429]
    assert scenes["M02_03"]["nodes"]["55738"]["character_binding_use_ids"] == [101207]
    return {
        "schema": "otv-reference-acceptance-inputs/1",
        "scope": "reference validation only; no original or target player runtime observed",
        "port_result_policy": "Only named fixture results are supplied here. Live completion, identity, pixel and audio facts come from the program or original recording.",
        "ot_bridge": {
            "from": {"score_scene": "OT/s01_14i.sob", "score_cursor": 144,
                     "source_scene": "OT/s01_14j2.sob", "completion_fence": 6644, "receipt": "same_epoch"},
            "admitted_target": {"scene": ENTRY, "cursor": 17142},
            "basis": "source_atlas.M route boundaries, host_corrections.OTV J2 retirement",
            "tests": bridge,
            "active_old_bgm_regression": {
                "ordered_source_sites": j2_sites,
                "inputs": ["same old BGM remains active before Task990", "old BGM holder empty"],
                "expect": ["fade that inherited holder over 800 ms without replacing the source cue",
                           "no new track and no fade over an absent holder"],
                "independent": ["SE600 uses own holder on normal donor path", "Task1000 controls visual fade"],
                "unknown": "exact cross-source equivalent old-track identity and timing require route capture",
            },
        },
        "psv_j2_boundaries": {
            "source_contexts": scenes[ENTRY]["entry_contexts"][:3],
            "outside_collection": ["S01_14I and J1", "J2 prompt and normal body before Task950",
                                   "excluded Task1060 after successful NextScene"],
            "jump_excludes": [17142, 17323, 17384],
        },
        "revisit_cases_by_scene": prompts,
        "revisit_playback": {
            "control": ["new Circle or L confirms", "direction selection pending is not confirmation",
                        "Cross does not dispatch a label", "confirmed continue writes skip bit 0",
                        "confirmed scene Jump writes skip bit 1", "automatic fallback leaves skip bit unwritten"],
            "close_site": target(scenes, "M01_01", 2954, "SceneJumpDialogEnd"),
            "close_cases": ["no prior surface: observed first-update release",
                            "surface active: require original close receipt; do not impose general frame count"],
        },
        "opening_and_character": {
            "opening_sequence": first,
            "capture_gate_inputs": [{"faces": faces, "capture_allowed": faces == [1, 1]}
                                    for faces in ([0, 0], [1, 0], [0, 1], [1, 2], [2, 1], [1, 1])],
            "voice_inputs": ["Task170 Voice16862 when original Message gate admits",
                             "Task190 no new voice; an already playing holder can continue",
                             "current message can wait independently of prior audio holder"],
            "chapter_final_sequence": ordered_character,
            "chapter_final_template": {
                "action": 655, "owner": 211, "base_alpha": 0, "launch_end_wait": 0,
                "later_wait": 1, "condition": "live owner and same scene visit",
                "consumer_reference": "character_binding",
                "verify": ["launch may advance before action finishes",
                           "later wait polls finite action for owner211, then stops its selected actions including loops",
                           "a finite action on another owner does not block this targeted end",
                           "missing owner does not synthesize a new actor or replacement pose"],
            },
            "wait_variant": target(scenes, "M02_03", 55738, "CharacterAction"),
            "wait_variant_contrasts": [
                {"active_finite_action": True, "active_loop": False, "expect": "hold_global_finite_wait"},
                {"active_finite_action": False, "active_loop": True, "expect": "loop_alone_does_not_hold"},
            ],
            "effect_active_gate": {
                "site": target(scenes, "M06_03", 72156, "EffectEnd"),
                "expect": "slot52 active and Fade0 holds at first task check; sample releases after one manager update",
                "scope": "controlled same-site result, not a hard-coded wall time",
            },
        },
        "movie": {
            "ordered_sites": film, "scene_head_jump_excludes_all_listed_film_sites_except_next_scene": True,
            "cue": 7, "original_asset": "loose::media/data/ED_misaki.usm", "approved_use_id": 556880,
            "state": {"original_seen_field": "MovieViewed[7]", "start_reads_prior_byte": True,
                      "new_START_raw_bit": "0x8", "input_query": "0x10", "return_after_release_cursor": 147592},
            "tests": movietest,
            "program_observations": ["physical input actually yields fresh START hit", "one active movie instance and old seen latch",
                                     "close and actual release", "source wait then black return before next scene"],
        },
        "next_scene": {
            "normal_source_read_mark_before_load": True,
            "success_enters_target_first_root_without_named_label": True,
            "failure_keeps_source_read_write_but_installs_no_target": True,
            "failure_does_not_mean_fallthrough_to_trailing_end": True,
            "carry_state": ["read bank", "actor manager", "audio holders as observed"],
        },
        "ending": {
            "site": target(scenes, END, 8244, "End"), "original_scene_number": 4440, "read_index": 444,
            "tests": endtest, "enabled_storage_write_requires_receipt": True,
            "early_title": "case separate from End, no current read mark and no this mode-8 save",
        },
        "save_restore": {
            "evidence": ["source_ordinary_restore", "source_quick_restore", "source_ending"],
            "known_cases": [
                {"input": "first valid record byte=0 or 2", "observe": "no teardown or cursor restore"},
                {"input": "valid byte=1 and restore succeeds", "observe": "clear prior owners and restore original cursor by record"},
                {"input": "ordinary old slot after later read marks", "observe": "live global read bank does not rewind"},
                {"input": "quick list valid byte=1 and accepted Circle", "observe": "mode 2 consumes selected record"},
                {"input": "quick list empty, byte=2 or cancelled", "observe": "no confirmed restore"},
                {"input": "restore failed", "observe": "no success claim; exact state and slot bytes at boundary"},
            ],
            "never_fill_from": ["legacy g08 order", "menu screenshot", "media file presence"],
            "require_live_evidence_for": ["actor and texture adoption mid-transition", "actual BGM playback head",
                                         "last voice or movie playback head", "quick-delete timing",
                                         "program log and flowchart restoration of active situations"],
        },
        "build16_consumption_corrections": {
            "build16_identity": host_corrections["applies_to"],
            "source_vs_host": host_corrections["corrections"],
            "movie_contract": host_audit["media"]["movie"],
            "checks_remain_open": ["J2 old holder alive at Task990", "physical START request on repeat, false when fresh",
                                   "record independent product player_skip and origin separately"],
        },
    }


def publish(path, data, write):
    binary = print_json(data)
    if write:
        with path.open("xb") as stream:
            stream.write(binary)
    elif path.read_bytes() != binary:
        raise ValueError(f"Frozen output differs: {path}")
    return {"file": path.name, "sha256": sha256(binary).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", action="store_true")
    args = parser.parse_args()
    for path, expected in PINS.values():
        assert digest(path) == expected, path
    audit = read(PINS["host_audit"][0])
    host_source = {row["scene"]: row for row in read(PINS["source_contract"][0])["scenes"]}
    assert set(host_source) == {row["scene"] for row in audit["media"]["source_scene_files"]}
    scenes, counts, commands = scene_rows(audit["media"]["source_scene_files"], route_sites(), catalog(),
                                         read(PINS["character_binding"][0]), action_evidence(), host_source,
                                         read(PINS["source_atlas"][0]))
    chain, modes, prompts = trace_modes(scenes)
    pins = {key: {"path": name(path), "sha256": expected} for key, (path, expected) in PINS.items()}
    evidence = {
        "schema": "otv-original-reference-trace/1", "source": "OTV", "version": "PCSG00299",
        "pinned_inputs": pins, "source_coverage": counts, "declared_handler_counts": commands,
        "normal_admitted_chain": chain, "scene_paths": modes, "scenes": scenes,
        "trace_note": "Ordered original references from each confirmed branch and conditional successful loader boundary. Render or input receipts are not synthesized.",
        "scope_boundaries": ["OT public prefix stays external", "PSV J2 non-admitted prefix stays external",
                             "P03 is an independent work entry", "26 trailing End nodes in M remain recorded but out of both proven success traces"],
    }
    cases = reference_cases(scenes, modes, prompts, read(PINS["host_corrections"][0]), audit)
    first = publish(HERE / "原位参考轨迹.json", evidence, args.freeze)
    cases["trace_file"] = first
    second = publish(HERE / "程序验证输入.json", cases, args.freeze)
    print(json.dumps({"verified": [first, second], "counts": counts, "normal_tasks": 7141,
                      "confirmed_jump_tasks": 97, "prompt_cases": sum(map(len, prompts.values()))}, ensure_ascii=False))


if __name__ == "__main__":
    main()
