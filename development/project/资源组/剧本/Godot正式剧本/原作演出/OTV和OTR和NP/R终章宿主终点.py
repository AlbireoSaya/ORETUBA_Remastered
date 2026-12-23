"""复核 R 终章原 SR_05 回到父帧、命名后继与两种原场尾。"""

import argparse

from 原生提取 import HERE, OTR_ROOT, SHARED, jsonlines, read, sha
from 构建原演出 import encode, file_sha, origin
from 宿主终点 import exit_row, native, target


def replay_record(case, scene, pc, opcode):
    record, = (row for row in case["trace"] if row.get("pc") == pc and row["scene"] + ".tob" == scene)
    assert record["opcode"] == opcode
    return record


def record_pin(raw, start, end, digest=None):
    actual = sha(raw[start:end])
    assert start < end <= len(raw)
    assert digest is None or digest == actual
    return {"start": start, "end": end, "record_sha256": actual}


def replay_pin(raw, record):
    return record_pin(raw, record["pc"], record["end"], record["record_sha256"])


def build(write):
    scene_names = ("s03c_19a.tob", "s03_23a.tob", "s03_24.tob")
    scenes = {ref["scene"]: read(HERE / ref["path"])
              for ref in jsonlines(HERE / "逐场索引.jsonl") if ref["scene"] in scene_names}
    inputs = {name: (OTR_ROOT / name).read_bytes() for name in scene_names}
    assert all(sha(raw) == scenes[name]["source_manifest"]["sha256"] for name, raw in inputs.items())
    proof = SHARED / "otr-20261121/route/r01/source-replay.json"
    cases = {case["id"]: case for case in read(proof)["cases"]}
    fresh, normal, recall = (cases[name] for name in
                             ("fresh_accept", "inherited_acceptance_then_refuse", "after_story_shortcut"))
    replay_sha = file_sha(proof)

    name, coda_name, final_name = scene_names
    scene = scenes[name]
    call = native(scene, 24735, "standalone_expression")
    flag = native(scene, 24928, "op4")
    dispatch = native(scene, 24980, "op8")
    assert call["end"] == flag["start"] and flag["end"] == dispatch["start"]
    raw = inputs[name]
    trail = [record_pin(raw, row["start"], row["end"], row["raw_sha256"]) for row in (call, flag, dispatch)]
    for case in (fresh, normal, recall):
        parsed = replay_record(case, name, 24980, 8)
        assert parsed["next_source"] == "s03c_20a" and parsed["return_offset"] == 450
        assert replay_pin(raw, parsed) == trail[2]
    sr05_audit = SHARED / "otr-20261121/review/ending-live-r11/verified.json"
    results = [exit_row(scene, origin("OTR", name, dispatch), "otr.ai_19a_after_sr05", {
        "require_source_cursor": True, "retain_active_native_frame": True,
        "required_source_order": [
            {**trail[0], "command": "standalone_expression", "callee": "SR_05",
             "completion": "original_call_returns_to_same_parent_frame",
             "resource_use_ids": call["use_ids"]},
            {**trail[1], "command": "op4", "write_g": {"712": 1}},
            {**trail[2], "command": "op8", "target_body_offset": 450},
        ],
        "source_replay_sha256": replay_sha, "reviewed_kirikiri_window_receipt_sha256": file_sha(sr05_audit),
    }, (target("OTR", "s03c_20a.tob", "TOB_FILE", 450),))]

    scene = scenes[coda_name]
    raw = inputs[coda_name]
    split = replay_record(fresh, coda_name, 5231, 8)
    fallback = replay_record(fresh, coda_name, 5341, 9)
    parsed = replay_record(normal, coda_name, 5231, 8)
    assert split["condition_result_cell"] == 0 and split["return_offset"] == 5341
    assert parsed["condition_result_cell"] == 1 and parsed["return_offset"] == 146 and parsed["next_source"] == "s03_24"
    assert fresh["ending"] == "empty_frame_return_zero"
    results.append(exit_row(scene, origin("OTR", coda_name, native(scene, 5231, "op8")),
                            "otr.ai_23a_coda_branch", {
        "require_source_cursor": True, "preserve_active_native_frame": True,
        "public_text_policy": "prefer_existing_ot_public_text",
        "before_source_tail": {
            "require_body_and_timing_equivalent_for_this_visit": True,
            "exact_cross_source_body_fence": "needs_combined_host_replay",
        },
        "source_condition": {"bitwise_and_globals": [1, 2], "and_equals_zero_global": 609},
        "native_dispatch": replay_pin(raw, split),
        "when_nonzero": {"op": 8, "body_offset": 146},
        "when_zero": {**replay_pin(raw, fallback), "op": 9, "custom_blank_next_scene": False,
                      "behavior": "restore_native_frame_or_return_zero_if_empty"},
        "source_replay_sha256": replay_sha,
    }, (target("OTR", final_name, "TOB_FILE", 146),)))

    scene = scenes[final_name]
    raw = inputs[final_name]
    gate = replay_record(recall, final_name, 203, 0)
    direct = replay_record(recall, final_name, 229, 8)
    final_gate = replay_record(recall, final_name, 6971, 0)
    short_ret = replay_record(recall, final_name, 6997, 9)
    flag = replay_record(normal, final_name, 7011, 4)
    ret = replay_record(normal, final_name, 7063, 9)
    assert direct["return_offset"] == 1044 and gate["return_offset"] == 229
    assert normal["ending"] == "empty_frame_return_zero" and recall["ending"] == "restored_current_object_frame"
    assert normal["flags_after_ending_or_exit"]["609"] == 1 and recall["flags_after_ending_or_exit"]["609"] == 0
    results.append(exit_row(scene, {"system": "OTR", "locator": final_name, "site": {
        "coordinate": "TOB_FILE", "offset": gate["pc"], "terminal_gate_offset": final_gate["pc"],
    }}, "otr.ai_24_source_frame_return", {
        "require_source_cursor": True, "public_text_policy": "prefer_existing_ot_public_text",
        "before_source_tail": {
            "require_body_and_timing_equivalent_for_this_visit": True,
            "exact_cross_source_body_fence": "needs_combined_host_replay",
        },
        "source_gate": {"global": 734, "entry_gate": replay_pin(raw, gate), "tail_gate": replay_pin(raw, final_gate)},
        "when_nonzero": {"entry_shortcut": {**replay_pin(raw, direct), "to": 1044},
                         "ret": replay_pin(raw, short_ret), "g609_write": None},
        "when_zero": {"flag_write": {**replay_pin(raw, flag), "write_g": {"609": 1}},
                      "ret": replay_pin(raw, ret)},
        "return_contract": "restore_native_frame_or_return_zero_if_empty",
        "source_replay_sha256": replay_sha,
    }, mode="return"))

    output = HERE / "R终章宿主终点.jsonl"
    data = b"".join(map(encode, results))
    if write:
        output.write_bytes(data)
    assert output.read_bytes() == data
    print(len(results), sha(data))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    build(parser.parse_args().write)
