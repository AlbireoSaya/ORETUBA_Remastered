"""Build NP source events and parent-frame control without starting a player."""

import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
NP = HERE.parent
R08 = NP / "np-r08-build16路线对账"
R09 = NP / "np-r09-build16差审修订"
sys.path.insert(0, str(R08))
from 复算短篇对账 import NATIVE, PACK, ROOT, digest, json_lines, project_ref, read

START, END, FADE, FRAME = "start_oretuba", "end_oretuba", "fadess", "framework"
TITLE, SELECT = "title._bp", "scnrslct._bp"
DATE_GATE = "framework/CallEx/date_path"
DRIVER_CLEANUP = "scrmain/FILE/658"
DATE_MEDIA = {
    "10": {"date": [2, 11], "original_name": "ore_date_211", "use_id": 728874},
    "11": {"date": [2, 14], "original_name": "ore_date_214", "use_id": 728875},
}
PRODUCT = "X:/E盘暂存/codex借用/临时/unified-semantics-20261114/np-asuka-product-2922"
STOCK = "X:/E盘暂存/codex借用/临时/unified-semantics-20261114"
CONTROL_PROOFS = {
    "original_entry": Path(PRODUCT) / "normal-entry-handoff-r01.json",
    "chapters_and_scope": Path(PRODUCT) / "control-contract-r01.json",
    "twelve_original_choices": Path(STOCK) / "np-20261121-review/branches-original-r01/review.md",
    "credits_source_control": Path(STOCK) / "np-20261121-ending/graph_handoff_r01/source-state-order-r02.json",
    "source_audio_rules": NATIVE / "原位语义规则.json",
    "stock_voice_and_window": NP / "np-r07-封口实录与勘误/README.md",
    "latter_stock_checkpoint": R08 / "A04原画音与隔离档.json",
    "live_build16_index": R09 / "范围与固定入口.json",
    "dynamic_face_conditions": NP / "np-r04-动态同步脸/动态同步脸原位条件.jsonl",
    "original_chapter_read_and_skip": Path(STOCK) / "np-20261121-save/read-state-original-r01/原版已读与跳过.md",
    "original_driver_restore_and_return": Path(STOCK) / "np-20261121-original-call-return/save-return-r03/README.md",
    "original_read_no_date_and_overlay": Path(STOCK) / "np-20261121-review/read-no-first-scene-r01/review.md",
}


def bits(site):
    return site.get("CODE", site["offset"])


def short(name):
    return name.split(":")[-1]


def address(tag, pc):
    if tag in (TITLE, SELECT):
        return f"{tag}/FILE/{pc}"
    return f"{tag}/CODE/{pc}"


def ref(path):
    if path.is_relative_to(ROOT):
        return project_ref(path)
    return {"path": path.as_posix(), "sha256": digest(path)}


def operands(ops, start, expected):
    tail = ops[start:]
    assert [e["operation"].split(".")[-1] for e in tail] == list(expected)
    return [r["parameters"]["raw_operands"] for r in tail]


def structured_control(tag, event, raw, raw_pos):
    code, op = bits(event["site"]), event["operation"]
    idx = raw_pos[code]
    branch = raw[idx]["next"].get("branch", {})
    body_scene = tag.startswith("a0")
    if op == "np.op.018":
        return {"kind": "goto", "target_pc": branch["target_code"]}
    if op == "np.op.019":
        target = branch["target_code"]
        if tag == START and branch.get("last_predicate_op") == 0x30:
            a, b, _, rhs, _, jump = operands(raw[:idx], -6, ("000", "03F", "0E1", "000", "030", "001"))
            assert b == [1] and jump == [target] and branch["selector"] == [0]
            return {"kind": "branch", "predicate": {"eq": [f"work.{a[0]}", rhs[0]]},
                    "if_false_pc": target, "if_true_pc": raw[idx]["next"]["lexical"]["CODE"]}
        if tag == START and code == 216:
            assert target == 368 and branch["boolean_zero"] is True
            return {"kind": "branch", "predicate": {"eq": ["flag.43", 0]},
                    "if_false_pc": target, "if_true_pc": raw[idx]["next"]["lexical"]["CODE"]}
        if tag == START and code in (8720, 8748, 8776):
            assert target == {8720: 12, 8748: 4100, 8776: 4664}[code] and branch["selector"] == [1]
            expected = {8720: "", 8748: "_GOTO_A05_B0", 8776: "_GOTO_A05_C0"}[code]
            return {"kind": "branch", "predicate": {"eq": ["entry_tag", expected]},
                    "if_true_pc": target, "if_false_pc": raw[idx]["next"]["lexical"]["CODE"]}
        if body_scene:
            assert target == 12 and branch["selector"] == [1] and branch["last_predicate_op"] == 0xF7
            return {"kind": "branch", "predicate": {"eq": ["entry_tag", ""]},
                    "if_true_pc": target, "if_false_pc": raw[idx]["next"]["lexical"]["CODE"]}
        if tag == END:
            field = {68: "flag.1921", 208: "ending.1900", 580: "flag.1921", 940: "endroll_f10a"}[code]
            assert branch["selector"] == [0]
            compare = 1 if code == 940 else 0
            return {"kind": "branch", "predicate": {"eq": [field, compare]},
                    "if_false_pc": target, "if_true_pc": raw[idx]["next"]["lexical"]["CODE"]}
        raise AssertionError((tag, event))
    if op == "np.op.01A" and tag == END:
        assert code == 144 and branch["target_code"] == 820
        return {"kind": "call", "callee": END, "callee_pc": 820, "resume_pc": 148, "scope": "endroll_local_frame"}
    if op == "np.op.01B" or op == "np.decoded.ret":
        return {"kind": "return"}
    if op == "np.op.0F4":
        return {"kind": "stop", "status": "original_invalid_entry_cleanup"}
    if tag == START and op == "np.op.0E0" and code == 2148:
        vals = operands(raw[:idx], -5, ("000", "000", "03F", "0E1", "03F"))
        assert vals == [[1], [0], [1], [], [2]]
        return {"kind": "copy_state", "source": "work.0", "destination": "work.1"}
    if tag == START and op in ("np.op.0E0", "np.op.0E6", "np.op.0E2"):
        a, b, nargs = operands(raw[:idx], -3, ("000", "000", "03F"))
        assert nargs == [2]
        prefix = "flag" if op == "np.op.0E6" else "work"
        return {"kind": "set_state", "field": f"{prefix}.{a[0]}", "value": b[0]}
    if tag == START and code in (56, 104):
        a, count = operands(raw[:idx], -2, ("000", "03F"))
        assert a == count == [1]
        return {"kind": "set_state", "field": "save_permission" if code == 56 else "load_permission", "value": True}
    if tag == END and code in (96, 168):
        a, = operands(raw[:idx], -1, ("000",))
        assert a == [int(code == 168)]
        return {"kind": "set_state", "field": "ending_skip_input_gate", "value": bool(a[0])}
    if tag == END and code in (776, 1680):
        assert op == ("np.op.0E6" if code == 776 else "np.op.0E4")
        var = "flag.1921" if code == 776 else "ending.1900"
        return {"kind": "set_state", "field": var, "value": 1}
    if op == "np.op.0F0" and tag in ("a01_a0", "a06_c0"):
        callee, return_pc, prepare_pc = (FADE, 112, 104) if tag == "a01_a0" else (END, 1644, 1636)
        assert code + 4 == return_pc and raw[idx - 1]["site"]["CODE"] == prepare_pc
        return {"kind": "call", "callee": callee, "callee_pc": 0, "resume_pc": return_pc,
                "scope": "source_F6_F0", "prepare_pc": prepare_pc}
    if event.get("rule") == "chapter_call":
        args = event["encoded_push_order"]
        assert len(args) == 5 and isinstance(args[0], str)
        return {"kind": "chapter_call", "callee": args[0].lower(), "callee_pc": 0,
                "resume_pc": event["continuation"]["lexical"]["CODE"], "source_push_order": args,
                "chapter_gate": {"depends": ["source chapter name", "profile completed chapter mark", "read-skip setting"],
                                 "normal_return_marks_chapter": True, "confirmed_skip_returns_to_exact_resume": True},
                "framework_call": {"F0_CODE": 7044, "normal_EA_CODE": 7076, "return_anchor": address(FRAME, 7140),
                                   "on_skip_yes": {"branch_CODE": 5660, "return_anchor": address(FRAME, 7140),
                                                   "run_child": False, "write_EA": False}}}
    if event.get("rule") == "choice":
        choices = event["continuation"]["choice"]
        return {"kind": "choice", "options": choices["options"], "original_route_hints": choices["targets"],
                "result_state": "work.0",
                "receipt": {"kind": "original_choice_result", "must_match_current_visit_and_site": True,
                            "cancel_returns_to_original_driver_control": True, "on_cancel_write_choice_value": False}}
    return None


# Receipt requirements are data for the presentation owner, not simulated device responses.
RECEIPTS = {
    "paired_audio": ("audio.prepare_pair", ["same lane", "A and B independently prepared", "original load/start gate"]),
    "fade_paired_audio": ("audio.fade_dispatch", ["lane", "start versus foreground wait", "generation-bound retirement"]),
    "short_audio": ("audio.queue_dispatch", ["logical queue lane", "count and interval", "same-lane replacement"]),
    "short_audio_fade": ("audio.fade_dispatch", ["active lane", "retire envelope independently"]),
    "audio_stop": ("audio.stop_request", ["active lane and source stop gate"]),
    "voice_present": ("voice.original_1a8", ["configuration gate", "first lookup", "second lookup", "same-page voice deadline"]),
    "print": ("message.page_retired", ["text completion", "input/auto/skip", "per-page voice deadline", "clear page"]),
    "wait": ("original.clock_or_input", ["timer or permitted input", "boundary exit condition"]),
    "eyecatch": ("graphics.eye_request", ["active overlay", "split and timing", "foreground outcome"]),
    "draw_scene": ("graphics.transition_request", ["active eye and choice overlays", "capture and release timing"]),
    "scroll": ("graphics.background_start", ["active source background", "original motion acceptance"]),
    "wait_for_scroll": ("graphics.background_wait", ["existing task", "completion or original cancellation"]),
}


def action_data(site, voice, assets):
    result = {"rule": site["rule"], "source_push_order": site["encoded_push_order"], "source_guard": site["cursor_condition"]}
    if site["resource_use_ids"]:
        result["asset_uses"] = site["resource_use_ids"]
        assert all(u in assets for u in result["asset_uses"]), site
    if site["rule"] in RECEIPTS:
        kind, prerequisites = RECEIPTS[site["rule"]]
        result["presentation_receipt"] = {"kind": kind, "requires": prerequisites}
    elif site["rule"] == "fade_ss":
        if site["operation"] == "np.decoded.f_01c":
            result["presentation_receipt"] = {"kind": "graphics.original_fadescene_skipping",
                                               "requires": ["original fade effect gate", "matching FadeSS parent"]}
    elif site["rule"] not in ("body_control", "selector", "choice", "chapter_call", "voice_first_miss"):
        if site["operation"] not in ("np.op.0E5", "np.op.0E7"):
            result["presentation_receipt"] = {"kind": "source.rule_dispatch", "requires": ["resolved source operands", "original state"]}
    if site["rule"] == "paired_audio":
        lane = site["encoded_push_order"][0]
        group = "stream_se" if site["operation"].endswith("_PlayStreamSE") else "bgm"
        use_a, use_b = site["resource_use_ids"]
        result["pair"] = {"group": group, "logical_lane": lane, "physical_lane": lane + (4 if group == "stream_se" else 0),
                          "intro_use_id": use_a, "loop_use_id": use_b, "same_canonical_content": assets[use_a]["canonical_id"] is not None
                          and assets[use_a]["canonical_id"] == assets[use_b]["canonical_id"],
                          "order": ["prepare", "original_load_receipt_or_error_branch", "enable",
                                    "on_intro_completion_keep_lane_and_use_original_loop"],
                          "enable_receipt": "audio.enable_prepared_pair", "successor_receipt": "audio.original_intro_boundary",
                          "allow_parallel_audio_lanes": True}
    if site["rule"] == "short_audio":
        result["short_effect_physical_lane"] = site["encoded_push_order"][0] + 16
    if voice:
        result["voice"] = {"use_id": voice["use_id"], "name": voice["requested_name"],
                           "lane": voice["physical_lane"], "original_lookup_rule": voice["lookup_rule"],
                           "following_print": voice["following_print"], "source_continuation": voice["original_continuation"]}
        if site["rule"] == "voice_first_miss":
            result["voice"]["first_miss_outcome"] = {"status": 0, "new_playback": False, "show_dialog": False,
                                                     "preserve_other_activities": True}
        elif voice["offline_playability"]:
            result["voice"]["original_duration_basis_ms"] = voice["offline_playability"]["bw_floor_milliseconds"]
            result["voice"]["page_deadline_from"] = "successful_original_current_request_result_if_voice_wait_enabled"
    if site["rule"] == "print":
        line = site["line_ref"]
        result["text"] = {k: line[k] for k in ("scene", "seq", "cn_sha256", "original_speaker")}
        uid = site.get("voice_setup_use_id")
        result["text"]["voice_setup_use_id"] = uid
        result["text"]["voice_policy"] = "use_preceding_source_request_result" if uid else "no_new_request_preserve_original_activity"
        result["text"]["face_policy"] = "query_original_name_and_active_binding_or_slot"
    return result


def source_links():
    manifest = read(PACK / "manifest.json")
    result = {}
    for entry in manifest["scenes"]:
        if entry["source"] != "NP":
            continue
        path = PACK / entry["file"]
        anchor = project_ref(path, entry["sha256"])
        for step in read(path)["steps"]:
            if not step.get("resolver", "").startswith("np."):
                continue
            site = step["origin"]["site"]
            site = site.get("site", site)
            tag, pc = short(entry["scene"]), site.get("CODE", site.get("FILE"))
            result[tag, pc] = {"installed_scene": anchor, "step_id": step["id"], "resolver": step["resolver"],
                               "source_origin": site, "args": step["args"], "candidates": step.get("candidates", [])}
    assert len(result) == 11
    return result


def make_scene(tag, machine, raw_document, voices, assets, host):
    raw = raw_document["events"]
    raw_pos = {bits(e["site"]): i for i, e in enumerate(raw)}
    significant = {bits(e["site"]): e for e in machine["sites"]}
    normal = "FILE" if tag in (TITLE, SELECT) else "CODE"
    controls = {pc: structured_control(tag, e, raw, raw_pos) if normal == "CODE" else None
                for pc, e in significant.items()}
    controls = {pc: c for pc, c in controls.items() if c is not None}
    if tag == FRAME:
        lexical = raw[raw_pos[6828]]["next"]["lexical"]
        controls[7140] = {"kind": "framework_return", "receipt": "source.hold_or_release_caller_frame",
                          "requires_own_top_frame": True, "pop_only_after_matching_release": True}
        controls[6828] = {"kind": "external_framework_date_call",
                          "original_target_CODE": raw[raw_pos[6828]]["next"]["branch"]["target_code"],
                          "original_resume_CODE": raw[raw_pos[6828]]["next"]["lexical"]["CODE"],
                          "receipt": "framework.original_date_worker_result",
                          "original_main_request_ms": 500, "date_selector_state": "work.3",
                          "overlay_release": {"effect_ms": [0, 500], "original_effects_off_pre_request_ms": 120,
                                              "require_same_sprite": True, "clear_fields": ["[13E78]", "C+178C4"]},
                          "scope": "active CallEx date context supplied by original-state owner"}
        controls[6832] = {"kind": "framework_date_resume", "receipt": "framework.original_date_post_worker",
                          "original_F0_CODE": 7044,
                          "controlled_read_no_example": {"original_12C": 0, "wait_request_ms": 2000,
                                                         "fade_scene_args": [500, 0, 0]}}
    extra = {c[field] for c in controls.values() for field in
             ("target_pc", "if_true_pc", "if_false_pc", "resume_pc") if field in c}
    if tag not in (TITLE, SELECT, FRAME):
        extra.add(0)
    extra |= {pc for s, pc in host if s == tag and pc not in significant}
    if tag == END:
        extra.add(820)
    if tag == FRAME:
        extra.add(6832)
    if tag == TITLE:
        controls.update({2925: {"kind": "call", "callee": SELECT, "callee_pc": 602, "resume_pc": 2938, "scope": "original_BP_parent"},
                         2938: {"kind": "dispatch_work", "choice_scene": SELECT}, 3636: {"kind": "call", "callee": START,
                                "callee_pc": 0, "resume_target": "system/root_return", "scope": "original_story_driver"}})
        extra.add(2938)
    elif tag == SELECT:
        controls[602] = {"kind": "work_selection", "admitted": [1], "cancel": -1, "other_works": [0, 2]}
        controls[1092] = {"kind": "return"}
        extra.add(1092)
    pcs = sorted(set(significant) | extra)
    assert all(p in raw_pos or (tag, p) in {(TITLE, 2938), (SELECT, 1092), (FRAME, 6832)}
               for p in pcs), (tag, set(pcs) - set(raw_pos))
    sequence = {}
    for i, pc in enumerate(pcs):
        source_site = significant[pc]["site"] if pc in significant else (
            raw[raw_pos[pc]]["site"] if pc in raw_pos else {"coordinate": normal, "offset": pc, normal: pc})
        if tag == FRAME and pc == 6832:
            assert lexical["CODE"] == pc
            source_site["FILE"] = lexical["FILE"]
        original_rule = significant.get(pc)
        node = {"site": source_site, "node": address(tag, pc),
                "operation": original_rule["operation"] if original_rule else "source_operand_anchor",
                "next": address(tag, pcs[i+1]) if i + 1 < len(pcs) else None}
        if original_rule:
            node["semantics"] = action_data(original_rule, voices.get(pc), assets)
        if tag == START and node["operation"] == "np.call._SetDate":
            node["state_after_receipt"] = {"source_date": node["semantics"]["source_push_order"]}
        if pc in controls:
            node["control"] = controls[pc]
        if tag == FRAME and pc == 6828:
            node["next"] = address(FRAME, 6832)
        elif tag == FRAME and pc == 6832:
            node["next"] = None
        if (tag, pc) in host:
            node["build16_binding"] = host[tag, pc]
        if tag == END and pc == 928:
            node["external_state_receipt"] = {"kind": "endroll_f10a", "state_field": "endroll_f10a", "allowed_values": [0, 1]}
        if tag == END and pc == 1624:
            node["semantics"]["presentation_receipt"] = {"kind": "credits.rolling_tail", "requires": ["first-watch input gate",
                                                                                                  "current task owner release"],
                                                          "normal_duration_ms": 293800,
                                                          "audio_completion_is_separate": True}
        sequence[address(tag, pc)] = node
    return sequence


def load_inputs():
    index = json_lines(NATIVE / "逐场索引.jsonl")
    assets = {r["use_id"]: r for r in json_lines(R08 / "素材用点对照.jsonl")}
    voices = {(short(r["scene"]), r["site"]["CODE"]): r for r in json_lines(NATIVE / "原语音用点.jsonl")}
    host = source_links()
    sets = {}
    details = {}
    for row in index:
        tag = short(row["scene"])
        path, raw_path = NATIVE / row["machine"], NP / "各场" / (tag + ".json")
        reference = project_ref(path, row["machine_sha256"])
        machine, raw = read(path), read(raw_path)
        assert machine["scene"] == raw["scene"] == row["scene"]
        local_voice = {pc: voice for (s, pc), voice in voices.items() if s == tag}
        sets[tag] = make_scene(tag, machine, raw, local_voice, assets, host)
        details[tag] = {"full_source_scene": row["scene"], "semantic_input": reference,
                        "original_raw": project_ref(raw_path),
                        "director_page": project_ref(NATIVE / row["reader"], row["reader_sha256"])}
    return sets, details, assets


def observed_evidence():
    r07 = NP / "np-r07-封口实录与勘误"
    r06 = NP / "np-r06-续录与勘误"
    r05 = NP / "np-r05-原作实录"
    entries = {}
    items = (
        (r05 / "A01_B0首组画音复核.json", "visual_observations", "a01_b0", "recording_t_s", "original_print"),
        (r06 / "A02_B0六处原画音.json", "frames", "a02_b0", "recording_s", "original_print"),
        (R08 / "A04原画音与隔离档.json", "sealed_a04/frames", "a04_a0", "seek_s", "original_print"),
    )
    for path, field, tag, time_key, print_key in items:
        data = read(path)
        for key in field.split("/"):
            data = data[key]
        for serial, image in enumerate(data):
            if print_key not in image:
                continue
            printed = image[print_key]
            pc = printed.get("site", printed)["CODE"]
            anchor = address(tag, pc)
            entries.setdefault(anchor, []).append({"evidence_level": "original_window_frame", "seek_s": image[time_key],
                                                    "pointer": f"{ref(path)['path']}#/{field}/{serial}"})
    cues = r07 / "画面阶段及原位.json"
    for serial, group in enumerate(read(cues)["groups"]):
        for n, image in enumerate(group["frames"]):
            pc = image["original_print_ref"]["CODE"]
            anchor = address(short(group["scene"]), pc)
            entries.setdefault(anchor, []).append({"evidence_level": "original_window_frame", "seek_s": image["seek_s"],
                                                   "display_phase": image["display_phase"],
                                                   "pointer": f"{ref(cues)['path']}#/groups/{serial}/frames/{n}"})
    slots = R08 / "A04原画音与隔离档.json"
    entries.setdefault(address("a04_a0", 6996), []).append({
        "evidence_level": "original_private_save_decoded_offline", "pointer": f"{ref(slots)['path']}#/isolated_original_slots/slots/1",
        "natural_load_verified": False})
    return entries


def compile_input():
    sets, details, assets = load_inputs()
    assert len(sets) == 32
    graph = {i: n for local in sets.values() for i, n in local.items()}
    for normalized, proofs in observed_evidence().items():
        graph[normalized]["evidence"] = proofs
    graph["system/root_return"] = {
        "node": "system/root_return", "site": None, "operation": "driver_after_source_root_return", "next": None,
        "control": {"kind": "driver_return", "external_input": "driver_return_context",
                    "outcomes": {"ordinary": "title_usable", "history": "restore_original_history_frame",
                                 "load_pending": "open_original_save_before_new_driver"}},
    }
    graph[DATE_GATE] = {
        "node": DATE_GATE, "site": None, "operation": "original_call_ex_date_path_boundary", "next": None,
        "control": {"kind": "framework_date_path", "receipt": "framework.original_date_path",
                    "requires_same_call_frame": True, "dispatch": address(FRAME, 6828),
                    "bypass": "active_frame.target", "original_F0_CODE": 7044, "source_modes_in_this_work": [1],
                    "observed_activation": {"call": address(START, 812), "read_gate": "no",
                                            "work.2": 2, "work.3": 10, "date": [2, 11]},
                    "unconfirmed_condition": "obtain original branch disposition before advancing"},
    }
    graph[DRIVER_CLEANUP] = {
        "node": DRIVER_CLEANUP, "site": {"coordinate": "FILE", "offset": 658, "FILE": 658},
        "operation": "original_active_driver_cleanup", "next": None,
        "control": {
            "kind": "active_driver_cleanup", "receipt": "driver.original_cleanup_complete",
            "requires": ["same active driver and frame", "[438] finished", "task 12 finished", "[47C] cleared"],
            "root_RET_is_not_executed": True,
            "outcomes": {"history": "restore_original_history_frame", "load_pending": "open_original_save_before_new_driver",
                         "title": "title_usable"},
            "transfers": {"history": {"entry": "scrdrv/FILE/878", "snapshot_bytes": 96532,
                                       "driver_restart_FILE": [558, 46]},
                          "load_pending": {"entry": "title._bp/FILE/3672", "userdata_action": 2},
                          "title": {"entry": "title._bp/FILE/3637", "rebuild_input_FILE": 1027}},
        },
    }
    for tag, group in sets.items():
        for row in group.values():
            c = row.get("control", {})
            links = {}
            for field in ("target_pc", "if_true_pc", "if_false_pc", "resume_pc", "callee_pc"):
                if field in c:
                    links[field.removesuffix("_pc")] = address(c["callee"] if field == "callee_pc" else tag, c[field])
            if "resume_target" in c:
                links["resume"] = c["resume_target"]
            if c.get("kind") == "chapter_call" and c["source_push_order"][-1] == 1:
                links["date_path"] = DATE_GATE
            if row["next"] is not None:
                assert row["next"] in graph
            assert all(v in graph for v in links.values()), (row["node"], links)
            if links:
                c["edges"] = links
    bodies = [tag for tag in sets if tag.startswith("a0")]
    assert len(bodies) == 26
    for tag in bodies:
        n = sets[tag]
        assert sum(e.get("control", {}).get("kind") == "return" for e in n.values()) == 1
        assert sum(e.get("control", {}).get("kind") == "branch" for e in n.values()) == 1
    asset_uses = {uid for row in graph.values() for uid in row.get("semantics", {}).get("asset_uses", [])}
    assert asset_uses <= set(assets)
    candidates = {}
    gate_by_site = {
        (FRAME, 8604): "original work.3 date table row at CODE 0x1AAC and site admission",
        (SELECT, 485): "original work-selector UI helper at FILE 485 and site admission",
        (SELECT, 756): "original confirmed work-selector path at FILE 756 and site admission",
        (SELECT, 883): "original work-selector UI helper at FILE 883 and site admission",
        (TITLE, 446): "original title BGM condition and chosen head/loop row",
        (TITLE, 1266): "original title entrance branch at FILE 1266 and site admission",
        (TITLE, 1863): "original title UI helper at FILE 1863 and site admission",
        (TITLE, 2264): "original title option result and button row; site is outside media admission",
        (TITLE, 2383): "original title UI helper branch at FILE 2383 and site admission",
    }
    for uid in sorted(set(assets) - asset_uses):
        asset = assets[uid]
        assert asset["selection_status"] == "candidate" and asset["canonical_id"] is None
        gate = gate_by_site[short(asset["scene"]), asset["site"]["FILE"]]
        candidates[str(uid)] = {key: asset[key] for key in
                                ("use_id", "call_id", "scene", "site", "asset_key", "kind", "role",
                                 "selection_status", "canonical_id", "reason")}
        candidates[str(uid)]["gate"] = gate
    assert len(candidates) == 39
    for media in DATE_MEDIA.values():
        selected = assets[media["use_id"]]
        assert selected["use_id"] in asset_uses and selected["selection_status"] == "selected_original"
    return {
        "schema": "wingless-np-original-route-input/2", "source": "NP",
        "entry": address(TITLE, 2670), "event_key": "scene/coordinate/CODE-or-FILE",
        "content_sources": {name: ref(path) for name, path in CONTROL_PROOFS.items()},
        "references": {"asset_use_index": project_ref(R08 / "素材用点对照.jsonl"),
                       "original_text_index": project_ref(NATIVE / "原正文核对.jsonl"),
                       "original_voice_index": project_ref(NATIVE / "原语音用点.jsonl"),
                       "r05_catalog_reference": read(R09 / "范围与固定入口.json")["baseline"]["r05"]},
        "host_adapter_input": {"existing": "build16 SideHost/SideNP original dispatch and CallEx return aliases",
                               "default_registration": False, "uses_existing_native_task_receipts": True,
                               "shared_framework": {"conditional_date_worker": address(FRAME, 6828),
                                                    "original_call_ex_definition_CODE": 5088,
                                                    "end_call_ex_return": address(FRAME, 7140),
                                                    "selected_ordinary_date_media_by_work_3": DATE_MEDIA,
                                                    "date_requires_existing_original_context": True},
                               "active_original_driver_cancel": {
                                   "signal": "driver.original_word494", "test_word": "[494]",
                                   "phase": "before next original fetch, including active EndRoll wait",
                                   "scope": "active original END/EndRoll frames", "target": DRIVER_CLEANUP,
                                   "original_transfer_order": ["valid [4D8] to scrdrv FILE 0x36E",
                                                               "full nonzero DWORD [430] with [434] to title FILE 0xE58",
                                                               "otherwise original return to title"],
                                   "normal_wait_receipt_can_trigger_cancel": False,
                               },
                               "receipt_contract": {
                                   "token": ["node", "kind", "session", "request", "frame"],
                                   "invalid_or_missing": "retain source step, active frame and unfinished task",
                                   "payloads": {
                                       "framework.original_date_path": {
                                           "dispatch": ["cursor", "active_overlay", "effects_enabled"],
                                           "bypass": ["cursor", "original_F0_CODE"]},
                                       "framework.original_date_worker_result": {
                                           "returned": ["use_id", "resume", "released_overlay", "release_effect_ms",
                                                        "overlay_handle_after", "overlay_save_active_after"]},
                                       "framework.original_date_post_worker": {"ready_for_F0": ["original_F0_CODE", "called_child"]},
                                       "source.hold_or_release_caller_frame": {"released": []},
                                       "driver.original_word494": {"signal": ["source", "words.494", "words.4D8", "words.430", "words.434"]},
                                       "driver.original_cleanup_complete": {"cleaned": ["438_finished", "task12_finished", "47C_after"]},
                                   },
                               },
                               "unconfirmed_source_inputs": "report pending/unsupported; do not silently pick a branch"},
        "scenes": details, "nodes": graph, "unselected_asset_calls": candidates,
        "scope": {"admitted_source_scenes": 32, "core_body_scenes": 26, "original_prints": 1877,
                  "distinct_text_anchors": 1844, "registered_asset_uses": len(asset_uses),
                  "original_window": "normal original capture through A04_A0 pre-outfit save only",
                  "offline": "source control traversal with externally supplied decisions and task receipts",
                  "not_attested": ["actual Godot presentation", "all original window timing", "all audio/visual state at save resume"]},
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    output = compile_input()
    path = HERE / "正式原位输入.json"
    if args.write:
        with path.open("w", encoding="utf-8", newline="\n") as file:
            json.dump(output, file, ensure_ascii=False, separators=(",", ":"))
            file.write("\n")
    else:
        assert read(path) == output
    print(path.name, digest(path))


if __name__ == "__main__":
    main()
