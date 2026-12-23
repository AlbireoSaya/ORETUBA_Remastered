"""为现产品的跨源接驳保存原位置、控制条件和负责的入口。"""

import argparse
from collections import Counter

from 原生提取 import HERE, OTR_ROOT, jsonlines, read, sha
from 构建原演出 import encode, file_sha


FLOW = HERE.parents[1] / "流程图"
SCRIPT = HERE.parents[2]
FLOW_EDGE_SHA = "b8a66cab8f0949ab696add2057a00ee3bb306561004dccdb275107bbcaf9a413"
FLOW_ENTRY_SHA = "0a650655e3c4164299a9f31e2efe1cd7819f59a4b7dd9f6114a18b34c564b4c6"


def find(rows, predicate):
    result, = (row for row in rows if predicate(row))
    return result


def handoff(ref, identifier, args, when):
    _, place = ref["from"].split(":", 1)
    boundary = ref["source_anchor"]
    step = {
        "id": identifier, "kind": "action", "command": "flow.handoff",
        "origin": {"system": "OT", "locator": place, "site": boundary},
        "args": args, "when": when, "wait": "complete",
    }
    return {
        "source": "OT", "scene": place, "order": boundary["offset"], "step": step,
        "status": "selected", "host_handler": "requires_dispatch_registration",
        "evidence": ref["evidence"], "scope": "authorized_composition_at_verified_original_fence",
    }


def build(write):
    edge_path = FLOW / "连接证据.jsonl"
    entry_path = FLOW / "入口.json"
    edges_sha, entries_sha = file_sha(edge_path), file_sha(entry_path)
    assert (edges_sha, entries_sha) == (FLOW_EDGE_SHA, FLOW_ENTRY_SHA), "G01 基线已变，须复核接驳"
    edges = list(jsonlines(edge_path))
    entries = read(entry_path)["entries"]
    controls = list(jsonlines(HERE / "宿主终点.jsonl"))
    seams = [
        find(edges, lambda row: row["kind"] == "splice" and row["from"] == "OT:s01_14j2.sob"),
        find(edges, lambda row: row["kind"] == "splice" and row["from"] == "OT:s03c_01d.sob"),
    ]
    psv, r = seams
    psv_control = find(controls, lambda row: row["scene"] == "S01_14J2")["exit"]
    r_control = find(controls, lambda row: row["scene"] == "s03c_01d.tob")["exit"]
    assert psv["source_anchor"]["offset"] == 6644 and psv["target_task"] == "Task950"
    assert psv_control["args"]["require_signed_asuka_score_lt"] == 4
    assert r["source_anchor"]["offset"] == 12480 and r["target_offset"] == 14494
    assert r_control["args"]["prompt_literal_range"] == [14494, 14504]
    r_raw = (OTR_ROOT / "s03c_01d.tob").read_bytes()
    prompt = r_raw[14494:14504]
    assert len(prompt.decode("cp932")) == 5
    products = [
        handoff(psv, "handoff-psv-j2-at-6644", {
            "target": {"source": "OTV", "scene": "S01_14J2", "original_task": "Task950",
                       "original_byte_offset": 17142},
            "native_exit_contract": psv_control["resolver"], "owner_retirement": psv_control["args"]["handoff_protocol"],
            "normal_unmatched_path": "continue_original_ot_path",
        }, {
            "current_source": "OT", "current_scene": "s01_14j2.sob", "current_native_pc": 6644,
            "same_epoch_as_gate": True,
            "gate": {"module": "s01_14i.sob", "read_pc": 144, "variable": 791, "signed_lt": 4},
            "normal_body_completed": True, "pending_reader_or_input": False,
        }),
        handoff(r, "handoff-otr-01d-at-12480", {
            "target": {"source": "OTR", "scene": "s03c_01d.tob", "original_byte_offset": 14494},
            "choice_exit_contract": r_control["resolver"],
            "original_prompt_literal": {"start": 14494, "end": 14504, "sha256": sha(prompt)},
            "rejection_audio_and_next_input": {"scene": "s03c_01d2.tob", "voice_request_pc": 2077,
                                                 "text_literal_pc": 2110, "text_wait_pc": 2140},
            "normal_unmatched_path": "continue_original_ot_path",
        }, {
            "current_source": "OT", "current_scene": "s03c_01d.sob", "current_native_pc": 12480,
            "prior_original_text_wait_pc": 12440, "return_guard_pc": 12464,
            "prior_wait_result": "normal_success", "same_visit_state": True,
            "require_r_choice_history_owner": True,
        }),
    ]
    returns = [
        find(edges, lambda row: row["kind"] == "jump" and row["from"] == f"OTR:s03c_01d{index}.tob"
             and row["to"] == "OTR:s03c_01e.tob")
        for index in (1, 2)
    ]
    assert [row["source_anchor"]["offset"] for row in returns] == [4307, 4121]
    assert all(row["target_offset"] == 654 for row in returns)
    np = find(entries, lambda row: row["node_id"] == "NP:np-v101-bgi1539:data01100.arc:start_oretuba")
    assert np["condition"] == {"accepted_work_index": 1, "cancel": "negative_return"}
    titles = [row for row in entries if row.get("parent_node") == "OTA:title"]
    extras = [row for row in entries if row.get("parent_node") == "OTA:extra"]
    assert Counter(row["condition"]["menu_action"] for row in titles) == {0: 1, 1: 1, 2: 1, 3: 1}
    assert len([row for row in extras if "item" in row["condition"]]) == 17
    assert "G3 != 0" in find(titles, lambda row: row["condition"]["menu_action"] == 3)["condition"]["availability"]
    summary = {
        "schema": "g05-cross-source-composition/1", "status": "source_conditions_ready_for_host_dispatch",
        "metadata": {"flow_edges_sha256": edges_sha, "flow_entries_sha256": entries_sha,
                     "local_control_sha256": file_sha(HERE / "宿主终点.jsonl")},
        "authorized_handoffs": [row["step"]["id"] for row in products],
        "reviewed_native_r_return_edges": returns,
        "r_to_shared_text_after_return": {
            "body_policy": "prefer_existing_ot_public_text",
            "source_r_target": "s03c_01e.tob@654",
            "exact_cross_version_state_restore_at_return": "requires_combined_host_replay",
        },
        "other_work_entry": {
            "product_layout": {"NP": "asuka page addition", "OTA": "native title/extra entries grouped by product flow"},
            "native_np_entry": np,
            "native_ota_entry_ids": [row["id"] for row in entries if row["node_id"].startswith("OTA:")],
            "native_ota_title_gate": {"state_domain": "OTA", "direct_gate": "G3!=0",
                                     "recompute_if_zero": "G0&G1&G2", "action": 3},
            "current_product_global_ot_clear_unlock": "no_authorized_gate_found",
            "keep_native_progress_state_in_each_work": True,
        },
    }
    raw = b"".join(map(encode, products))
    outputs = {HERE / "跨源原位指令.jsonl": raw, HERE / "跨源接驳.json": encode(summary)}
    for path, data in outputs.items():
        if write:
            path.write_bytes(data)
        assert path.read_bytes() == data, path
        print(path.name, sha(data))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    build(parser.parse_args().write)
