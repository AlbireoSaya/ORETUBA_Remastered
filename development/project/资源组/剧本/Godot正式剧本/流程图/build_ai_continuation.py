"""Bind reviewed R Aya controls to the shared OT body and the selected new scenes."""

import argparse
import json
import sys
from collections import defaultdict

from build_ai_shared import HERE, PROJECT, R_CASES, R_CASES_HASH, R_SCRIPT, SCRIPT, check, sha, verify_bytes


WORK = R_CASES.parents[3]
CROSSING = WORK / "otr-ai-control/crossing-r01/delivery-crossing-r01/splice-input.json"
CROSSING_HASH = "81a82adc6f96a417752ee76d8b6ae9b69b4d06f556c59e886b419f8ea24ec34d"
REPLAY = R_CASES.parent / "source-replay.json"
REPLAY_HASH = "ebbb1118a6440411e2f95716e38a936449daee681f0452dab68bd4e17567575c"


def ref(source, scene, step=None):
    result = {"source": source, "scene": scene}
    if step:
        result["step"] = step
    return result


def source_origin(path, pc, domain, digest):
    return {"system": "original_evidence", "locator": path.as_posix(), "site": pc,
            "coordinate": domain, "source_sha256": digest}


def dispatch(source, scene, resolver, origin, targets, args):
    return {"source": source, "scene": scene, "text_policy": "control_only",
            "exit": {"id": f"{source}:{scene}@{origin['coordinate']}:{origin['site']}:{resolver}",
                     "kind": "dispatch", "origin": origin, "resolver": resolver,
                     "candidates": targets, "args": args}}


def source_tail(rows, scene, pc):
    record, = (record for record in rows[scene] if record["pc"] == pc)
    raw = verify_bytes(R_SCRIPT / (scene + ".tob"), record["source_sha256"])
    check(record["target"].upper().encode("ascii") in raw[pc:pc + 220].upper(), f"R named record {scene}@{pc}")
    return record


def select_new_scenes(nodes, rows):
    selected = {
        item["scene"].removesuffix(".tob") for item in nodes.values()
        if item["source"] == "OTR" and item["scope"] == "selected"
        and item["use_policy"] == "scene_uses"
    }
    source = "s03c_06a"
    visited = set()
    result = []
    while source in selected:
        check(source not in visited, f"Unexpected cycle at {source}")
        visited.add(source)
        row, = rows[source]
        row = source_tail(rows, source, row["pc"])
        check(row["condition"] == "always" and all(
            item["source_mode"] in (0, 1) and item["win32"] and item["win64"]
            for item in row["old_target_loader_receipts"]
        ) and len(row["old_target_loader_receipts"]) == 2, f"Source evidence differs {source}")
        scene, target = source + ".tob", row["target"] + ".tob"
        if source not in {"s03c_19a", "s03c_20a"}:
            origin = source_origin(R_CASES, row["pc"], "TOB", row["source_sha256"])
            result.append({"source": "OTR", "scene": scene, "exit": {
                "id": f"OTR:{scene}@TOB:{row['pc']}:jump:OTR:{target}",
                "kind": "jump", "origin": origin, "target": ref("OTR", target),
                "native": {"record_sha256": row["record_sha256"], "target_offset": row["target_body"],
                           "target_sha256": row["target_sha256"], "condition": row["condition"]}}})
        source = row["target"]
    check(visited == selected and len(visited) == 31 and source == "s03_23a", "R added chapter differs")
    return result


def native_cue(scene, pc, purpose, args, when, command="flow.r_aya"):
    return {"source": "OT", "scene": scene, "order": pc, "status": "selected",
            "scope": "canonical_body_with_active_r_aya_control",
            "host_handler": "requires_dispatch_registration",
            "evidence": [CROSSING.as_posix(), REPLAY.as_posix()],
            "step": {"id": f"r-aya-{purpose}-{pc}", "kind": "action", "command": command,
                     "origin": {"system": "OT", "locator": scene,
                                "site": {"coordinate": "SOB_CODE", "offset": pc}},
                     "args": args, "when": when, "wait": "complete"}}


def product_controls(nodes, rows, crossing, replay):
    sys.path.insert(0, str(PROJECT / "编程组/原作语义"))
    from source_ir import decode, parse_container

    sites = {item["id"]: item for item in crossing["sites"]}
    site = sites["required-acceptance-dependent-content"]
    last_shared = site["OT_last_shared_text_operand"]
    accepted_start = site["OT_first_R04B1_text_operand"]
    check((last_shared, accepted_start) == (50640, 51132), "04B alignment changed")
    source_ot = nodes["OT:s03c_04b.sob"]
    raw_ot = verify_bytes(SCRIPT / source_ot["scene"], source_ot["source_sha256"])
    sob = parse_container(raw_ot, source_ot["scene"])
    by_pc = {item["codeoffset"]: item for item in decode(sob)}
    check(by_pc[50676]["op"] == 4 and by_pc[50676]["operands"][0]["raw"] == 11324, "04B original wait")
    check(by_pc[50700]["op"] == 30 and sob["maps"][4].get(50708) == 50716, "04B original wait return guard")
    check(by_pc[50712]["op"] == 1 and by_pc[50716]["op"] == 8, "04B normal/return positions")

    native_b = source_tail(rows, "s03c_04b", 54784)
    native_c = source_tail(rows, "s03c_04b", 54897)
    native_b1_tail = source_tail(rows, "s03c_04b1", 8390)
    native_c_tail = source_tail(rows, "s03c_04c", 23254)
    chapter_j1 = "s04_06j1"
    cases = replay["cases"]
    check(any(case["cache_at_06j1"] == 3 and case["route_exit"] == "s03c_06a" for case in cases),
          "No original 06A cache3 witness")
    check(all(case["mid_exit"] == ("s03c_04b1" if int(case["flags_after_ending_or_exit"]["766"]) != 0
                                     else "s03c_04c") for case in cases), "Original 04B history differs")

    r_04b = ref("OTR", "s03c_04b.tob")
    r_04b1 = ref("OTR", "s03c_04b1.tob")
    r_04c = ref("OTR", "s03c_04c.tob")
    ot_04c = ref("OT", "s03c_04c.sob")
    ot_accept_body = ref("OT", "s03c_04b.sob", f"line-code-{accepted_start}-index-0")
    four_cases = []
    for value, scene, pc, offset in ((0, "s03_16a", 8459, None), (1, "s04_06k", 8570, 218),
                                      (2, "s04_06l", 8681, 130), (3, "s03c_06a", 8792, 434)):
        branch = {"cache718": value, "native": ref("OTR", scene + ".tob"), "record": pc,
                  "target": ref("OTR" if value == 3 else "OT", scene + (".tob" if value == 3 else ".sob"))}
        if offset is not None:
            branch["target_offset"] = offset
        four_cases.append(branch)
    # The review includes the cache0 TOB name and record, but its specific loader body
    # offset was not selected in the controlled R route witnesses.
    for entry in four_cases[1:]:
        row = source_tail(rows, chapter_j1, entry["record"])
        check(row["target_body"] == entry["target_offset"], "06J1 native target changed")
    check(b"S03_16A" in (R_SCRIPT / "s04_06j1.tob").read_bytes()[8459:8570].upper(), "06J1 cache0 target")

    controls = [
        dispatch("OTR", r_04b["scene"], "otr.ai_04b_dispatch",
                 source_origin(CROSSING, 54784, "TOB", native_b["source_sha256"]), [r_04b1, r_04c], {
                     "entry": {"records": [1354, 1723], "read_slot": 766, "same_visit_cache": 718},
                     "reads": [{"slot": 718, "at": [54784, 54897]}],
                     "native_cases": [{"cache718": 0, "record": 54784, "target_offset": native_b["target_body"], "target": r_04b1},
                                      {"cache718": 1, "record": 54897, "target_offset": native_c["target_body"], "target": r_04c}],
                     "require_actual_r_interval": True,
                 }),
        dispatch("OTR", r_04b1["scene"], "otr.ai_04b1_canonical_slice",
                 source_origin(CROSSING, 302, "TOB", native_b1_tail["source_sha256"]), [ot_accept_body], {
                     "native_entry_at": 302,
                     "selected_r_site_effects": "observe_original_guards_and_waits",
                     "shared_body": ot_accept_body,
                     "resume_ot_public_services": {"between_last_and_first_text": [50716, 51128],
                                                   "requires_source_bound_stage_reconciliation": True},
                     "native_tail": {"record": 8390, "target": r_04c, "target_offset": 730},
                     "retain_r_state_through_shared_body": True,
                 }),
        dispatch("OTR", r_04c["scene"], "otr.ai_04c_canonical_body",
                 source_origin(CROSSING, 730, "TOB", native_c_tail["source_sha256"]), [ot_04c], {
                     "native_entry_at": 730, "shared_body": ot_04c,
                     "native_tail": {"record": 23254, "target": ref("OTR", "s03c_05a.tob"), "target_offset": 330},
                     "retain_r_state_through_shared_body": True,
                 }),
    ]
    accepted_tail = dispatch("OT", "s03c_04b.sob", "otr.ai_04b1_tail_or_ot_original",
                             source_origin(CROSSING, 59352, "SOB_CODE", source_ot["source_sha256"]),
                             [r_04c], {"require_active_r_04b1_projection": True,
                                      "require_actual_native_r_tail": {"record": 8390, "target": r_04c, "target_offset": 730},
                                      "original_ot_target": ot_04c})
    accepted_tail["preserve_base_exit"] = True
    overlay = dispatch("OT", "s04_06j1.sob", "otr.ai_06j1_or_ot_original",
                       source_origin(CROSSING, 6524, "SOB_CODE", nodes["OT:s04_06j1.sob"]["source_sha256"]),
                       [item["target"] for item in four_cases], {
                           "preserve_original_resolver": "ot.original_guard_slice",
                           "require_same_visit_r_menu_row": 0,
                           "capture_before_body": {"domain": "OTR", "scene": "s04_06j1.tob",
                               "original_records": [314, 615, 948], "result_slot": 718,
                               "ordered_rules": [{"test": "V763 == 0", "write": 0},
                                                 {"test": "(V757 | V758) != 0", "write": 1},
                                                 {"test": "V766 == 0", "write": 2},
                                                 {"test": "otherwise", "write": 3}]},
                           "tail_cases": four_cases,
                           "require_native_named_load_receipt": True,
                           "unknown_or_stale_r_state": "wait_for_owner_or_explicit_original_ot_mode",
                       })
    overlay["preserve_base_exit"] = True
    cues = [
        native_cue("s03c_04b.sob", 104, "capture-04b",
                   {"phase": "enter", "r_source": r_04b, "r_header_records": [1354, 1723], "capture_V766": True},
                   {"active_original_r_01d_history": True, "same_visit": True, "before_body": True}),
        native_cue("s03c_04b.sob", 50716, "branch-04b",
                   {"phase": "before_suffix", "target": r_04b, "resolver": "otr.ai_04b_at_normal_wait",
                    "after_step": f"line-code-{last_shared}-index-0", "ordinary_ot_continuation": 50716,
                    "accept_slice": ot_accept_body, "r_native_tail_records": [54784, 54897]},
                   {"active_original_r_01d_history": True, "same_visit": True, "after_step": f"line-code-{last_shared}-index-0",
                    "original_wait_pc": 50676, "return_guard_pc": 50700, "native_wait_result": "normal_success",
                    "original_early_return_pc": 50712},
                   command="flow.dispatch_at_native_fence"),
        native_cue("s04_05i.sob", 21940, "paired-05i",
                   {"phase": "pair_public_menu", "r_source": ref("OTR", "s04_05i.tob"),
                    "native_r_menu": {"row_flag_record": 25833, "queue_record": 26282, "wait_record": 26979, "result_slot": 752},
                    "native_r_paths": [{"row": 0, "record": 27043, "target_offset": 182},
                                       {"row": 1, "record": 27155, "target_offset": 98}],
                    "require_live_eligibility_in_both": True},
                   {"active_original_r_01d_history": True, "same_visit": True, "at_step": "native-choice-21940",
                    "normal_previous_wait_continuation": 21920}),
        native_cue("s04_06j1.sob", 104, "capture-06j1",
                   {"phase": "enter", "r_source": ref("OTR", "s04_06j1.tob"), "r_header_records": [314, 615, 948],
                    "capture": overlay["exit"]["args"]["capture_before_body"]},
                   {"active_original_r_01d_history": True, "same_visit": True, "before_body": True,
                    "require_same_run_05i_row": 0}),
    ]
    check(sites["last-common-menu-before-public-exits"]["options_exact_bytes_equal"], "Paired 05I labels changed")
    return controls, [accepted_tail, overlay], cues


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    route = json.loads(verify_bytes(R_CASES, R_CASES_HASH))
    crossing = json.loads(verify_bytes(CROSSING, CROSSING_HASH))
    replay = json.loads(verify_bytes(REPLAY, REPLAY_HASH))
    nodes = {row["node_id"]: row for row in map(json.loads, (HERE / "节点.jsonl").read_bytes().splitlines())}
    rows = defaultdict(list)
    for row in route["old_target_edge_link"]["rows"]:
        rows[row["scene"]].append(row)
    unique = select_new_scenes(nodes, rows)
    controls, overlays, cues = product_controls(nodes, rows, crossing, replay)
    for name, entries in {
        "OTR亚衣后段控制.jsonl": controls + unique,
        "OTR亚衣产品叠加.jsonl": overlays,
        "OTR亚衣公共原位.jsonl": cues,
    }.items():
        data = "".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n" for row in entries).encode()
        path = HERE / name
        if args.verify:
            check(path.read_bytes() == data, f"Changed output {name}")
        else:
            path.write_bytes(data)
        print(name, len(entries), sha(data))


if __name__ == "__main__":
    main()
