"""Verify the r03 attachment and the original-return acceptance boundaries."""
from hashlib import sha256
import json
import sys

from 读取生效路线 import ASSET, DELTA, HERE, check_staff_receipt, read, read_route


def verify():
    delta = read(DELTA)
    previous = HERE.with_name(delta["base"]["release"])
    sys.path.insert(0, str(previous))
    from 复核路线 import score_paths, walk

    route = read_route(allow_original_only=True)
    base = read(previous / "路线原位输入.json", delta["base"]["route_sha256"])
    active = next(e for e in route["scenes"]["24_5b"]["events"] if e["position"] == "24_5b@10467")
    prior = next(e for e in base["scenes"]["24_5b"]["events"] if e["position"] == active["position"])
    assert prior["original"] == active["original"]
    assert sum(len(scene["events"]) for scene in route["scenes"].values()) == 9139
    assert all(route["scenes"][name] == source for name, source in base["scenes"].items() if name != "24_5b")
    assert all(a == b for a, b in zip(route["scenes"]["24_5b"]["events"], base["scenes"]["24_5b"]["events"])
               if a["position"] != active["position"])
    edge = active["edge"]
    protocol = edge["receipt_protocol"]
    checkpoint = protocol["site"] | {"epoch": "probe-epoch", "visit_id": 1, "operation_id": "probe-op"}
    state = {int(index): value for index, value in route["root"]["test_initial_g0"].items()}
    score_7 = score_paths(route["scenes"])[7]
    source_proof = protocol["source_case_evidence"]
    cases = read(HERE / source_proof["path"], source_proof["sha256"])["cases"]

    def receipt_for(name, rule):
        return checkpoint | protocol["common"] | {
            "outcome": name, "requested_resource": protocol["original_resource"],
        } | {k: v for k, v in rule.items() if k != "observed_original_case"}

    counts = {}
    observed = {}
    for name, rule in protocol["outcomes"].items():
        proof = cases[rule["observed_original_case"]]
        attempts = [p for p in proof["inner_ports"] if p["port"] == "load"]
        starts = [p for p in proof["inner_ports"] if p["port"] == "start"]
        assert len(attempts) == 1 and attempts[0]["values"][0] == "SYS/SR.DAT"
        assert (attempts[0]["result"] == 0) == (rule["load_result"] == "null")
        assert (starts[0]["result"] if starts else None) == rule["start_result"]
        assert proof["parent_steps"][-3:] == [10561, 10569, 10581]
        positive = receipt_for(name, rule)
        transition = check_staff_receipt(edge, checkpoint, positive)
        assert transition == protocol["on_accept"]
        complete = walk(route["scenes"], "24_1a", state, score_7, name)
        assert complete["flags"][26] == 1 and complete["return_site"] == "24_5b@10698"
        assert complete["trace"][-3:] == ["24_5b@10467", "24_5b@10673", "24_5b@10698"]
        counts[name] = len(complete["trace"])
        observed[name] = proof["frames"]
    start_name = "native_loaded_start_return_zero"
    start = receipt_for(start_name, protocol["outcomes"][start_name])
    assert observed[start_name] == [
        {"g0_26": 0, "ax": 1, "source_finished": False},
        {"g0_26": 1, "ax": 0, "source_finished": True},
    ]
    esc_name = "allowed_first_escape"
    escape = receipt_for(esc_name, protocol["outcomes"][esc_name])
    bad = {
        "first_poll_busy": start | {"child_returned_to_current_parent": False, "busy": True},
        "unretired": start | {"child_returned_to_current_parent": False},
        "no_bound_request": start | {"requested_resource": None},
        "other_file": start | {"requested_resource": "SYS/SR_LOGO.ELG"},
        "unbound_resource_error": start | {"outcome": "resource_error"},
        "load_missing_mislabeled_as_start_failure": start | {"load_result": "null"},
        "start_succeeded": start | {"start_result": 1},
        "boolean_not_native_start_code": start | {"start_result": False},
        "wrong_visit": start | {"visit_id": 2},
        "old_epoch": start | {"epoch": "old"},
        "wrong_action": start | {"operation_id": "another-op"},
        "right_as_staff_escape": escape | {"cancel_input": "player_skip"},
        "confirmation_as_escape": escape | {"key_scan": 28},
        "held_escape": escape | {"repeated": True},
        "escape_outside_scrolling": escape | {"input_phase": "entry"},
        "escape_not_retired": escape | {"input_retired": False},
        "escape_task_alive": escape | {"render_task_released": False},
    }
    for name, payload in bad.items():
        assert check_staff_receipt(edge, checkpoint, payload) is None, name
    assert check_staff_receipt(edge, checkpoint | {"offset": 10673}, start | {"offset": 10673}) is None
    model_held = walk(route["scenes"], "24_1a", state, score_7, "pending")
    assert model_held["held"] == "24_5b@10467" and model_held["flags"][26] == 0
    assert "24_5b@10673" not in model_held["trace"]
    seen = walk(route["scenes"], "24_1a", state | {26: 1}, score_7)
    assert "24_5b@10467" not in seen["trace"] and "24_5b@10673" not in seen["trace"]
    stop = edge["parent_audio"]["stop"]
    assert stop["owner"] == "bgm_manager" and not any(stop[k] for k in
        ("touches_se", "touches_dialogue_voice", "touches_independent_voice"))
    service = edge["service_input"]
    assert service["logo_leaf"]["datum"]["line"] == 346
    assert service["logo_leaf"]["parent_numeric_use_id"] is None
    return {
        "base_source_positions": 9139,
        "positive_receipt_models": counts,
        "direct_port_parent_frames": observed,
        "rejected_receipt_models": sorted(bad),
        "parent_hold_without_receipt": model_held["held"],
        "seen_route_omits_service_and_stop": True,
        "original_dat_command_sha256": service["original_staff_data"]["gtext_row_original_bytes_sha256"],
        "leaf_status": service["bound_logo"]["status"],
    }


def main():
    report = verify()
    raw = (json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    target = HERE / "差量复核.json"
    if "--verify" in sys.argv[1:]:
        assert target.read_bytes() == raw
    elif "--write" in sys.argv[1:]:
        with target.open("xb") as handle:
            handle.write(raw)
    print(sha256(raw).hexdigest(), report["leaf_status"])


if __name__ == "__main__":
    main()
