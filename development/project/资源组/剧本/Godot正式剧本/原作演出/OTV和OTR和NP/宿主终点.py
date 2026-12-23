"""输出经过原作证据确认的源控制终点和宿主返回契约。"""

import argparse
from pathlib import Path
import struct

from 原生提取 import HERE, NP_ROOT, OTR_ROOT, SHARED, jsonlines, read, sha
from 构建原演出 import encode, file_sha, key, origin


NP = "np-v101-bgi1539:data01100.arc:"
NP_BP = "np-v101-bgi1539:sysprg.arc:"


def native(scene, pc, expected):
    row = next(row for row in scene["original"] if row["start"] == pc)
    assert row["command"] == expected, (scene["scene"], pc)
    return row


def target(source, scene, coordinate=None, site=None):
    ref = {"source": source, "scene": scene}
    if coordinate is not None:
        ref.update(coordinate=coordinate, site=site)
    return ref


def exit_row(scene, loc, resolver, args, targets=(), mode="dispatch"):
    source, name = key(scene)
    return {
        "source": source, "scene": name,
        "text_policy": "control_only" if scene["scope"]["use_policy"] == "site_only" else "after_body",
        "exit": {"id": f"host-{resolver}", "kind": mode, "origin": loc, "resolver": resolver,
                 "args": args, "candidates": list(targets)},
    }


def otr_20a_exit(scene, destination):
    step = native(scene, 16588, "op8")
    expression = native(scene, 16221, "standalone_expression")
    final_op4 = native(scene, 16536, "op4")
    raw = (OTR_ROOT / scene["scene"]).read_bytes()
    assert sha(raw) == scene["source_manifest"]["sha256"]
    for record in (expression, final_op4, step):
        assert sha(raw[record["start"]:record["end"]]) == record["raw_sha256"]
    edge, = scene["control_links"]["reviewed_native_named_edges"]
    assert edge["target"] == destination["scene"] and edge["condition"]["kind"] == "always"
    assert edge["record_sha256"] == step["raw_sha256"]
    proof = SHARED / "otr-20261121/route/r01/source-replay.json"
    cases = [case for case in read(proof)["cases"] if case["route_exit"] == "s03c_06a"]
    assert {case["id"] for case in cases} == {
        "fresh_accept", "inherited_acceptance_then_refuse", "after_story_shortcut",
    }
    witnesses = []
    for case in cases:
        rows = [row for row in case["trace"] if row.get("scene") == "s03c_20a" and row.get("pc") == 16588]
        dispatch, = rows
        assert dispatch["condition"] == "always" and dispatch["next_source"] + ".tob" == destination["scene"]
        assert dispatch["return_offset"] == 158 and dispatch["record_sha256"] == step["raw_sha256"]
        witnesses.append(case["id"])
    return exit_row(scene, origin("OTR", scene["scene"], step), "otr.ai_20a_named_continuation", {
        "require_source_cursor": True, "record_condition": "always", "native_opcode": 8,
        "record_sha256": step["raw_sha256"], "target_body_offset": 158, "preserve_native_frame": True,
        "prior_native_order": [
            {"pc": 16221, "command": expression["command"], "record_sha256": expression["raw_sha256"],
             "write_globals": {"8": 1, "9": {"bitwise_and_globals": [5, 6, 2, 7, 4]}}},
            {"pc": 16536, "command": final_op4["command"], "record_sha256": final_op4["raw_sha256"]},
        ],
        "earlier_sr05": {"scene": "s03c_19a.tob", "call_pc": 24735, "parent_resume_pc": 24928,
                         "subsequent_write_g712_at_same_resume": 1, "later_dispatch_pc": 24980,
                         "continuation": "retain_prior_cue_and_flag_order"},
        "destination_control_stays_native": {
            "if": {"pc": 5231, "bitwise_and_globals": [1, 2], "and_equals_zero_global": 609},
            "true": {"scene": "s03_24.tob", "body_offset": 146, "branch_pc": 6971, "branch_global": 734,
                     "nonzero_case": {"earlier_shortcut": [229, 1044], "return_pc": 6997},
                     "zero_case": {"write_pc": 7011, "set_global": {"609": 1}, "return_pc": 7063}},
            "false": {"pc": 5341, "opcode": 9, "behavior": "return_original_frame"},
        },
        "source_replay_sha256": file_sha(proof), "witness_cases": witnesses,
    }, (target("OTR", destination["scene"], "TOB_FILE", 158),))


def np_work_menu_rows(title, selector):
    menu = title["control_links"]["reviewed_menu_dispatch"]
    assert menu == selector["control_links"]["reviewed_menu_dispatch"]
    offset = menu["selection_module_load_file_offset"]
    assert offset == 0xB6D and menu["selected_work_index"] == 1 and menu["selected_script"] == "start_oretuba"
    proof_root = SHARED / "np-asuka-product-2922"
    selector_code = (proof_root / "scnrslct.decoded.txt").read_text(encoding="utf-8")
    title_code = (proof_root / "title.decoded.txt").read_text(encoding="utf-8")
    for line in ("00010 load_base()", "001F2 push_dword(0x10000006)", "00225 move(0x2)",
                 "0025A push_base_offset(0x430)", "0026E jc(0x1)", "003C1 push_base_offset(0x444)",
                 "00439 push_base_offset(0x444)", "00444 ret()"):
        assert line in selector_code.splitlines()
    for line in ("00B79 call()", "00B7A push_base_offset(0x2c)", "00B7F sys1(0x41)",
                 "00B88 lt()", "00BE9 push_byte(0x1)", "00BE1 call()"):
        assert line in title_code.splitlines()
    for scene in (title, selector):
        raw = (NP_ROOT / "sysprg.arc" / scene["scene"].rsplit(":", 1)[1]).read_bytes()
        assert sha(raw) == scene["source_manifest"]["sha256"]
    title_loc = {"system": "NP", "locator": title["scene"], "site": {"FILE": offset, "coordinate": "FILE"}}
    selector_loc = {"system": "NP", "locator": selector["scene"], "site": {"FILE": 0x444, "coordinate": "BP_FILE"}}
    select_entry = target("NP", selector["scene"], "BP_FILE", 0x10)
    title_resume = target("NP", title["scene"], "BP_FILE", 0xB7A)
    return [
        exit_row(title, title_loc, "np.title.work_select", {
            "original_menu_dispatch": menu, "requires_actual_title_action_index": 1,
            "selector_call": {"file": 0xB79, "entry_file": 0x10, "resume_file": 0xB7A,
                              "retain_same_title_frame": True},
            "native_parent_post_return": {
                "return_local": 0x2C, "release_selector_file": 0xB7F,
                "signed_negative_branch_file": 0xB88, "cancel_file": 0xBE9,
                "accepted_product_work_index": 1, "selected_script_dispatch_file": 0xBDE,
                "require_current_selector_return": True,
            },
            "cancel_preserves_title": True, "allowed_work_index": 1,
            "other_work_returns_outside_product": True,
        }, (select_entry, target("NP", NP + "start_oretuba"))),
        exit_row(selector, selector_loc, "np.scnrslct.return_to_title", {
            "requires_original_wait_result": True, "requires_actual_source_return_site": True,
            "preserve_native_call_frame": True, "parent_member": title["scene"],
            "caller_call_file": 0xB79, "caller_resume_file": 0xB7A,
            "entry_file": 0x10, "source_ret_file": 0x444, "selector_return_local": 0x444,
            "event": {"id": 0x10000006, "compare_file": 0x1F2,
                      "signed_action_high16_local": 0x434, "signed_work_low16_local": 0x430},
            "selector_source_order": {
                "action_1_compare_file": 0x254, "work_range_compare_file": [0x25A, 0x26E],
                "preserve_original_panel_and_resource_checks_file": [0x270, 0x374],
                "confirmed_action_1_write": 0x3C1, "cancel_return_value": -1,
                "return_local_read_file": 0x439,
            },
            "product_work_scope": [1],
            "source_selector_decode_sha256": file_sha(proof_root / "scnrslct.decoded.txt"),
        }, (title_resume,), mode="return"),
    ]


def build(write):
    scenes = {key(ref): read(HERE / ref["path"]) for ref in jsonlines(HERE / "逐场索引.jsonl")}
    results = []
    j2 = scenes["OTV", "S01_14J2"]
    step = native(j2, 18919, "NextScene")
    assert any(p["key"] == "NextScene" and p["value"] == "M01_01" for p in step["properties"])
    results.append(exit_row(j2, origin("OTV", j2["scene"], step), "otv.j2_donor_tail", {
        "require_signed_asuka_score_lt": 4, "source_ot_gate": j2["control_links"]["gate"]["ot"],
        "same_epoch_normal_body_finish_fence": 6644, "required_sites": [row["start"] for row in j2["original"]],
        "handoff_protocol": j2["control_links"]["handoff_protocol"],
    }, (target("OTV", "M01_01"),)))

    m09 = scenes["OTV", "M09_01"]
    step = native(m09, 148148, "NextScene")
    completion = native(m09, 145924, "GlobalFlagOperation")
    award = native(m09, 146080, "Achievement")
    assert (completion["task"], award["task"]) == ("Task6280", "Task6290")
    results.append(exit_row(m09, origin("OTV", m09["scene"], step), "otv.misaki_next", {
        "source_before_exit": [
            {"start": completion["start"], "global_write": {"misaki_ed": 1}},
            {"start": award["start"], "achievement_request": 7},
        ],
        "next_scene": "M09_02", "movie_completion_dispatch_site": 147530,
        "apply_source_read_mark_before_load": True,
    }, (target("OTV", "M09_02"),)))

    last = scenes["OTV", "M09_02"]
    step = native(last, 8244, "End")
    assert step["task"] == "Task490"
    proof = SHARED / "otv-20261121/source-ending-return-r01/native-return-proof-r02.json"
    results.append(exit_row(last, origin("OTV", last["scene"], step), "otv.misaki_empty_stack_end", {
        "stack": "empty", "read_index": 444, "registered_scene": 4440, "mark_read": True,
        "cleanup": "end_scene",
        "save_when": {"parent_protection": 0, "system_storage_ready": True},
        "save_mode": 8, "title_mode": 0, "wait_on_system_save_completion": True,
        "otherwise": "title_without_this_system_save",
        "title_menu_early_confirm_uses_separate_path": True,
        "native_return_receipt_sha256": file_sha(proof),
    }, mode="return"))

    r = scenes["OTR", "s03c_01d.tob"]
    wait = native(r, 15209, "op17")
    cut_proof = SHARED / "otr-ai-control/crossing-r01/delivery-crossing-r01/splice-input.json"
    cut = r["control_links"]["verified_cut_inputs"][0]
    results.append(exit_row(r, origin("OTR", r["scene"], wait), "otr.ai_choice_01d", {
        "requires_normal_ot_text_wait_continuation": cut["OT_control_site"]["normal_success_continuation"],
        "prompt_literal_range": cut["R_source_units"]["new_prompt_literal"],
        "r_queue_record": 14534, "r_result_var": 752, "r_accepted_rows": [
            {"row": 0, "target": "s03c_01d1.tob", "origin_record": 15438, "write_766": 1},
            {"row": 1, "target": "s03c_01d2.tob", "origin_record": 15273, "inherit_766": True},
        ],
        "observed_completion_variable_582": 1,
        "source_cut_sha256": file_sha(cut_proof),
    }, (target("OTR", "s03c_01d1.tob"), target("OTR", "s03c_01d2.tob"))))
    results.append(otr_20a_exit(scenes["OTR", "s03c_20a.tob"], scenes["OTR", "s03_23a.tob"]))

    results.extend(np_work_menu_rows(scenes["NP", NP_BP + "title._bp"], scenes["NP", NP_BP + "scnrslct._bp"]))

    end = scenes["NP", NP + "end_oretuba"]
    a06 = scenes["NP", NP + "a06_c0"]
    framework = scenes["NP", NP + "framework"]
    root = scenes["NP", NP + "start_oretuba"]
    np_product_proof = SHARED / "np-asuka-product-2922/control-contract-r01.json"
    np_choices = {choice["code_offset"]: choice for choice in read(np_product_proof)["choice_sites"]}
    route_checks = [
        ("a04_a0", 12040, 1820, 2060),
        ("a05_a0", 11600, 3760, 4000),
        ("a05_d0", 3928, 5364, 5516),
        ("a05_e0", 1768, 6148, 6300),
        ("a06_a0", 8592, 7052, None),
    ]
    for name, at, caller, choice_site in route_checks:
        chapter = scenes["NP", NP + name]
        end_record = native(chapter, at, "opcode_01b")
        opening = native(root, caller, "_CallEx")
        call = opening["call"]["callee_pop_order_expressions"]
        assert call[-1]["safe_ascii_identifier"].casefold() == name
        assert chapter["control_links"]["call_code_offset"] == caller
        assert opening["end"] == caller + 4
        args = {
            "requires_actual_source_return_site": True, "parent_member": root["scene"],
            "caller_call_ex": caller, "caller_resume_code": opening["end"],
            "caller_mode_argument": call[0]["value_i32"], "preserve_native_call_frame": True,
        }
        if choice_site is not None:
            native(root, choice_site, "opcode_16b")
            args["caller_later_choice_code"] = choice_site
            if name in {"a05_d0", "a05_e0"}:
                choice = np_choices[choice_site]
                assert choice["file_offset"] == choice_site + 64 and choice["options"] == ["S", "M"]
                assert choice["targets"] == ["goto start code0x1004", "goto start code0x1238"]
                raw = (NP_ROOT / "data01100.arc" / name).read_bytes()
                assert sha(raw) == chapter["source_manifest"]["sha256"]
                assert raw[end_record["file"]:end_record["file_end"]] == b"\x1b\x00\x00\x00"
                args.update(caller_resume_file=opening["file_end"], caller_later_choice_file=choice["file_offset"],
                            caller_only_choice=True, native_product_receipt_sha256=file_sha(np_product_proof))
        else:
            selector = native(root, 7100, "opcode_0e1")
            assert native(root, 7092, "opcode_03f")["operands"] == [1]
            variants = []
            for index, site in enumerate((7268, 7580, 7892, 8204)):
                request = native(root, site, "_CallEx")
                expectancy = f"A06_B{index + 1}"
                assert request["call"]["callee_pop_order_expressions"][-1]["safe_ascii_identifier"] == expectancy
                variants.append({"value": index, "call_ex_code": site, "target": NP + expectancy.casefold()})
            assert native(root, 8580, "_CallEx")["call"]["callee_pop_order_expressions"][-1]["safe_ascii_identifier"] == "A06_C0"
            args.update(saved_outfit_variable=1, saved_outfit_read_code=selector["start"], route_cases=variants,
                        common_continuation_code=8388, common_closure_call_code=8580,
                        unproved_selector_value="continue_only_under_original_parent_control")
        resume = target("NP", root["scene"], "BCS_CODE", opening["end"])
        results.append(exit_row(chapter, origin("NP", chapter["scene"], end_record), f"np.return_to_start.{name}",
                                args, (resume,), mode="return"))

    segments = [(end, 0x330), (a06, 0x66c), (framework, 0x1be4), (root, 0x21f8)]
    offsets = []
    for src, pc in segments:
        if src is framework:
            raw = (NP_ROOT / "data01100.arc/framework").read_bytes()
            assert sha(raw) == src["source_manifest"]["sha256"]
            header = 0x1c + struct.unpack_from("<I", raw, 0x1c)[0]
            assert struct.unpack_from("<I", raw, header + pc)[0] == 0x1b
            locator = {"CODE": pc, "FILE": header + pc, "meaning": "reviewed_return_only"}
        else:
            row = native(src, pc, "opcode_01b")
            locator = {"CODE": pc, "FILE": row["file"], "meaning": "reviewed_return_only"}
        offsets.append({"scene": src["scene"], **locator})
    roll = SHARED / "np-20261121-ending/roll_source_r01/DELIVERY-roll-r01.md"
    for i, (scene, _) in enumerate(segments):
        loc = {"system": "NP", "locator": scene["scene"], "site": offsets[i]}
        args = {
            "requires_actual_source_return_site": True, "actual_return_chain": offsets,
            "prior_graph_captures_must_be_real": [0x468, 0x670], "first_watch_has_XXX02A_and_input_wait": True,
            "source_receipt_sha256": file_sha(roll),
        }
        if scene is root:
            args.update({"native_return_value": 4, "work61_after_source": 2, "global_flag47_after_source": 1,
                         "continuation": "parent consumes original return value"})
        else:
            args["continuation"] = "resume_native_caller"
        results.append(exit_row(scene, loc, f"np.source_return.{i}", args, mode="return"))

    raw = b"".join(map(encode, results))
    output = HERE / "宿主终点.jsonl"
    if write:
        output.write_bytes(raw)
    assert output.read_bytes() == raw
    print(len(results), sha(raw))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    build(parser.parse_args().write)
