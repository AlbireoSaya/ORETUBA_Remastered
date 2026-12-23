"""复算 OTR r02 独立差审更正，原 TOB 只读。"""

import argparse
import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = next(path for path in HERE.parents if (path / "AGENTS.md").is_file())
RAW = ROOT / "工程/我们没有翅膀R/语料/R版SCRIPT"
BASE = HERE.with_name("OTR亚衣线原作编译-r02") / "执行消费旁道.json"
REVIEW = ROOT / "工程记录/2026-11-28_对于OTR亚衣线build16执行消费旁道复核r02的独立差审.md"
STAGE_EVIDENCE = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114/otr-20261121/review/stage-source-r02/review.md")
FLOW = ROOT / "成品/我们没有翅膀_Godot试玩/formal_data/流程图"
BUILD = ROOT / "临时/Godot-r07-program-release-hotfix-r06/build-16"


def read(path):
    return json.loads(path.read_bytes())


def rows(path):
    return [json.loads(row) for row in path.read_text(encoding="utf-8-sig").splitlines()]


def evidence(path):
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    return {"path": path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else path.as_posix(), "sha256": sha}


def source_operation(data, at, opcode):
    assert data[at:at + 2] == b"[ "
    assert int.from_bytes(data[at + 2:at + 6], "little") == opcode
    return {"at": at, "opcode": opcode, "header_hex": data[at:at + 6].hex()}


def program_claim(path, sha, *needles):
    proof = evidence(path)
    assert proof["sha256"] == sha.lower()
    content = path.read_text(encoding="utf-8")
    lines = {}
    for token in needles:
        line = next(index for index, text in enumerate(content.splitlines(), start=1) if token in text)
        lines[token] = line
    return {**proof, "lines": lines}


def stage_fix():
    path = RAW / "s03c_04c.tob"
    data = path.read_bytes()
    op91 = source_operation(data, 2023, 91)
    assert data[2029:2040].hex() == "010a000000010201000000"
    return {
        "source": "OTR", "scene": path.name, "coordinate": "TOB_FILE",
        "stage_wait": {**op91, "command": "wait_stage_commit", "mode": 1,
                       "behavior": {"active_to_complete": "wait_effect_then_exchange_display_owner_once",
                                    "already_committed": "empty_wait_no_extra_click_or_exchange",
                                    "pump_stopped_while_active": "preserve_active_effect_and_owner_no_progress"},
                       "product_renderer": "checks_background_draw_and_process_frame",
                       "original_stage_job_state_and_result_verified_in_build16": False},
        "first_story_input_wait": {**source_operation(data, 2102, 16), "command": "dialogue_input_wait",
                                   "preceded_by_read_marker": source_operation(data, 2084, 12)},
        "background": source_operation(data, 1988, 100),
        "qa": ["stage_still_active", "stage_already_committed", "superseded_or_stopped_stage",
               "source_window_op16_input_independent_of_op91"],
        "evidence": [evidence(path), evidence(STAGE_EVIDENCE)],
    }


def coda_fix():
    path = RAW / "s03_23a.tob"
    data = path.read_bytes()
    pairs = []
    for literal, at, step in ((2177, 2207, "line-26"), (4798, 4828, "line-66")):
        assert data[literal:literal + 2] != b"[ " and data[at - 2:at] == b"\x00\x00"
        assert data[literal:literal + 12] == data[2177:2189]
        pairs.append({"ot_insert_before_step": step, "original_literal": literal,
                      "original_read_marker": source_operation(data, literal + 12, 12),
                      "original_input_wait": source_operation(data, at, 16)})
    return {"source": "OTR", "scene": path.name, "coordinate": "TOB_FILE",
            "literal_input_pairs": pairs, "evidence": evidence(path)}


def navigation_fix():
    view = FLOW / "视图.json"
    supplement = FLOW / "亚衣流程补充.jsonl"
    [page] = [row for row in read(view)["views"] if row["id"] == "ai"]
    [edge] = rows(supplement)
    placement = edge["placement"]
    assert placement == {"view": "ai", "column": 8, "row": 2}
    assert edge["from"] == "OT:s04_06j1.sob"
    assert edge["edge_id"] not in {row["edge_id"] for row in rows(FLOW / "连接证据.jsonl")}
    node_ids = {row["node_id"] for row in rows(FLOW / "节点.jsonl")}
    assert edge["from"] in node_ids and edge["to"] in node_ids
    base_nodes = {row["node_id"] for row in page["nodes"]}
    assert len(base_nodes) == len(page["nodes"]) == 53 and edge["from"] not in base_nodes
    occupied = {(row["column"], row["row"]) for row in page["nodes"]}
    assert (placement["column"], placement["row"]) not in occupied
    merged = base_nodes | {edge["from"]}
    op127 = read(BASE)["31_op127_vs_product_navigation"]["original_rows"]
    assert len(merged) == 54 and len(op127) == 31
    assert all(row["installed_node_id"] in base_nodes for row in op127)
    manifest = BUILD / "formal-source-sha256.json"
    source_pins = {row["File"]: row["SHA256"] for row in read(manifest)}
    return {
        "view": "ai", "base_count": len(base_nodes), "additional_count": 1, "loaded_count": len(merged),
        "additional": {"node_id": edge["from"], "edge_id": edge["edge_id"], **placement},
        "original_op127_intersection": len(op127),
        "data_evidence": [evidence(path) for path in (view, supplement, FLOW / "节点.jsonl", FLOW / "连接证据.jsonl", manifest)],
        "program_evidence": [
            program_claim(BUILD / "project/formal/vendor/flow_navigation.gd", source_pins[r"formal\vendor\flow_navigation.gd"],
                          'directory.path_join("亚衣流程补充.jsonl")', 'view["nodes"].append'),
            program_claim(BUILD / "project/formal/navigation_history.gd", source_pins[r"formal\navigation_history.gd"],
                          'directory.path_join("亚衣流程补充.jsonl")', 'placements[page_id].append', 'Layout.arrange'),
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    verify = parser.parse_args().verify
    baseline = evidence(BASE)
    review = evidence(REVIEW)
    assert baseline["sha256"] == "7a38caf2046fed1ab7b1eb3022c8ad5ef2e92568bf9f979d803b7c8114dda464"
    assert review["sha256"] == "2caee0b2edeff0b42b20b0b3367beb5e01a7b1d4e00a835a998761d8dc40e6d5"
    output = HERE / "审查修订差额.json"
    data = {"schema": "otr-build16-execution-consumption-review-corrections/3",
            "baseline": baseline, "review": review,
            "supersedes_baseline_fields": [
                "opening_services.04c_wait_2023_explicitly_consumed_by_opening_renderer",
                "23a_coda.synthesized_entry.input_stops",
                "31_op127_vs_product_navigation.product_visible_view_node_count",
                "program_qa.OTR-04C-23A-fresh",
                "program_qa.OTR-23A-cache",
            ],
            "04c": stage_fix(), "23a": coda_fix(), "flow": navigation_fix(),
            "window_validation": "pending"}
    payload = (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if verify:
        assert output.read_bytes() == payload
    else:
        with output.open("xb") as stream:
            stream.write(payload)
    print(evidence(output)["sha256"])


if __name__ == "__main__":
    main()

