"""Walk the NP source graph with explicit input and task receipts in an offline fixture."""

import argparse
from collections import Counter
from hashlib import sha256
from itertools import product
import json

from 编排正式原位 import END, FADE, FRAME, HERE, START, TITLE, address, digest, read


class ReceiptRequired(Exception):
    pass


def walk(doc, provider, initial=None, *, session_token="offline-fixture"):
    graph = doc["nodes"]
    state = {"entry_tag": "", "flag.43": 0, "flag.1921": 0, "ending.1900": 0,
             "ending_skip_input_gate": True, "ask_read_skip": False, **(initial or {})}
    stack, trace, frames, cues, choices, issues = [], [], [], [], [], []
    known_read = set(state.get("completed_chapters", []))
    pc = doc["entry"]
    status = "pending"
    request_number = 0

    def receipt(kind, allowed, **context):
        nonlocal request_number
        request_number += 1
        token = {"node": pc, "kind": kind, "request": request_number, "session": session_token,
                 "frame": stack[-1]["token"] if stack else None}
        response = provider(token, context)
        if response is None:
            raise ReceiptRequired({"reason": "missing_receipt", **token})
        if response.get("token") != token or response.get("value") not in allowed:
            raise ReceiptRequired({"reason": "wrong_receipt", "expected": token})
        return response["value"]

    def open_frame(node, control, returned_to, skip=False):
        token = f"{session_token}:{len(trace)}:{pc}"
        item = {"token": token, "call": pc, "target": control["edges"]["callee"], "return": returned_to,
                "inside": control["callee"], "framework": control.get("framework_call"),
                "skipped": skip, "body_retired": skip, "return_owner": node.get("build16_binding", {}).get("resolver"),
                "mode": control.get("source_push_order", [None])[-1]}
        stack.append(item)
        frames.append(item)
        return item

    try:
        for _ in range(len(graph) * 2):
            row = graph[pc]
            trace.append(pc)
            control = row.get("control", {})
            kind = control.get("kind", "step")
            edges = control.get("edges", {})
            nxt = row["next"]
            sem = row.get("semantics", {})
            device = sem.get("presentation_receipt")
            if device and kind == "step":
                valid = ["accepted"]
                if device["kind"] == "voice.original_1a8":
                    valid.extend(("voice_enabled", "voice_config_off", "second_lookup_continue", "second_lookup_exit"))
                elif device["kind"] == "credits.rolling_tail":
                    valid = ["natural_release"]
                    if state["ending_skip_input_gate"] and state["flag.1921"]:
                        valid.append("original_skip_release")
                reply = receipt(device["kind"], valid, semantics=sem, source_skip_allowed=state["ending_skip_input_gate"])
                if reply == "second_lookup_exit":
                    status = "original_exit_requested"
                    break
                if pair := sem.get("pair"):
                    receipt(pair["enable_receipt"], ["accepted"], pair=pair)
            if external := row.get("external_state_receipt"):
                state[external["state_field"]] = receipt(external["kind"], external["allowed_values"])
            if sem:
                cues.append((pc, sem["rule"]))
            if kind == "call":
                open_frame(row, control, edges["resume"])
                nxt = edges["callee"]
                if control.get("scope") == "original_story_driver":
                    state["ending.1900"] = 0
            elif kind == "chapter_call":
                current = control["callee"]
                replay = current in known_read and state["ask_read_skip"]
                skip = replay and receipt("source.chapter_read_confirmation", ["yes", "no"], callee=current) == "yes"
                open_frame(row, control, edges["resume"], skip)
                nxt = control["framework_call"]["return_anchor"] if skip else edges["callee"]
            elif kind == "return":
                frame = stack[-1]
                assert pc.startswith(frame["inside"] + "/") and not frame["body_retired"], (row, frame)
                if frame["framework"]:
                    frame["body_retired"] = True
                    frame["source_body_return"] = pc
                    nxt = frame["framework"]["return_anchor"]
                else:
                    stack.pop()
                    frame["source_body_return"] = pc
                    nxt = frame["return"]
            elif kind == "framework_return":
                frame = stack.pop()
                assert frame["framework"] and frame["body_retired"] and pc == frame["framework"]["return_anchor"]
                confirmed = receipt("source.hold_or_release_caller_frame", ["released"], call_frame=frame["token"],
                                    source_body_return=frame.get("source_body_return"))
                assert confirmed == "released"
                frame["framework_caller_released"] = True
                if not frame["skipped"]:
                    known_read.add(frame["inside"])
                nxt = frame["return"]
            elif kind == "work_selection":
                state["work_selection"] = receipt("selector.original_result", [-1, 0, 1, 2], admitted=[1])
            elif kind == "dispatch_work":
                selected = state["work_selection"]
                if selected != 1:
                    status = "selector_cancel_title" if selected < 0 else "outside_np_work"
                    break
            elif kind == "choice":
                options = list(range(len(control["options"]))) + ["original_cancel"]
                value = receipt("choice.original_result", options, options=control["options"])
                if value == "original_cancel":
                    status = "original_choice_cancel_requires_driver"
                    break
                state[control["result_state"]] = value
                choices.append({"site": pc, "row": value, "semantic_option": control["options"][value]})
            elif kind == "goto":
                nxt = edges["target"]
            elif kind == "branch":
                field, expected = control["predicate"]["eq"]
                assert field in state, (pc, field)
                nxt = edges["if_true" if state[field] == expected else "if_false"]
            elif kind == "set_state":
                state[control["field"]] = control["value"]
            elif kind == "copy_state":
                state[control["destination"]] = state[control["source"]]
            elif kind == "stop":
                status = control["status"]
                break
            elif kind == "driver_return":
                assert not stack
                how = receipt("driver.original_context_after_root_return", list(control["outcomes"]))
                status = control["outcomes"][how]
                break
            else:
                assert kind == "step", control
            assert nxt is not None, (row, status, stack)
            pc = nxt
        else:
            raise AssertionError(("source trace did not terminate", trace[-20:]))
    except ReceiptRequired as halted:
        issues.append(halted.args[0])
    return {"status": status, "position": pc, "trace": trace, "cues": cues, "frame_calls": frames,
            "choices": choices, "state": state, "completed_chapters": sorted(known_read), "outstanding_frames": stack,
            "issues": issues, "external_receipt_count": request_number}


def fixture(outfit, midnight, follow=None, **context):
    def answer(token, receipt_context):
        node, kind = token["node"], token["kind"]
        if node == context.get("stop_at"):
            return None
        if kind == "selector.original_result":
            value = context.get("work", 1)
        elif kind == "choice.original_result":
            value = "original_cancel" if node == context.get("cancel_at") else {
                address(START, 2060): outfit, address(START, 4000): midnight,
                address(START, 5516): follow, address(START, 6300): follow}[node]
        elif kind == "source.chapter_read_confirmation":
            value = context.get("read_decisions", {}).get(receipt_context["callee"], "no")
        elif kind == "source.hold_or_release_caller_frame":
            value = "released"
        elif kind == "driver.original_context_after_root_return":
            value = context.get("return_context", "ordinary")
        elif kind == "endroll_f10a":
            value = context.get("endroll_f10a", 0)
        elif kind == "credits.rolling_tail":
            value = context.get("roll_outcome", "natural_release")
        else:
            value = "accepted"
        if node == context.get("make_stale_at"):
            token = {**token, "request": token["request"] - 1}
        if node == context.get("previous_session_at"):
            token = {**token, "session": "previous-session"}
        return {"token": token, "value": value}
    return answer


def count_types(doc, trace):
    return Counter(doc["nodes"][pc].get("semantics", {}).get("rule") for pc in trace if
                   doc["nodes"][pc].get("semantics"))


def routine_checks(doc):
    graph = doc["nodes"]
    full = [n for n in graph.values() if n.get("semantics", {}).get("rule") == "print"]
    assert len(full) == 1877
    text_count = Counter((r["semantics"]["text"]["scene"], r["semantics"]["text"]["seq"]) for r in full)
    assert len(text_count) == 1844 and sum(n-1 for n in text_count.values()) == 33
    trace_set, all_prints, reported = set(), set(), []
    allowed_midnight = [(0, None), (1, None), (2, 0), (2, 1), (3, 0), (3, 1)]
    normal_end = [address(END, 1720), address(END, 168), address(END, 816),
                  address("a06_c0", 1644), address(FRAME, 7140), address(START, 8636),
                  address(START, 8692), address(START, 8696), "system/root_return"]
    for o, (m, f) in product(range(4), allowed_midnight):
        result = walk(doc, fixture(o, m, f), session_token=f"offline/{o}/{m}/{f}")
        assert result["status"] == "title_usable" and result["outstanding_frames"] == [] and not result["issues"], result["issues"]
        state = result["state"]
        assert (state["work.1"], state["work.61"], state["flag.47"], state["flag.1921"]) == (o, 2, 1, 1)
        assert state["save_permission"] and state["load_permission"]
        seq = [fr["inside"] for fr in result["frame_calls"] if fr["framework"]]
        match_prefix = ["a01_a0", "a01_b0", "a01_c0", "a02_a0", "a02_b0", "a03_a0", "a03_b0", "a04_a0"]
        early = ["a04_a1", "a04_a3", "a04_a2", "a04_a4"][o]
        late = f"a06_b{o+1}"
        mid = ["a05_d0"] if m == 2 else (["a05_e0"] if m == 3 else [])
        b = (m == 0) if f is None else f == 0
        main = ["a05_b0", "a05_b1"] if b else ["a05_c0", "a05_c1"]
        assert seq == match_prefix + [early, "a04_b0", "a05_a0"] + mid + main + ["a06_a0", late, "a06_c0"], seq
        trace = result["trace"]
        for node in normal_end:
            assert node in trace, node
        place = trace.index(normal_end[0])
        for node in normal_end[1:]:
            place = trace.index(node, place + 1)
        assert address(FADE, 60) in trace
        assert address(END, 656) in trace
        trace_set.update(trace)
        all_prints.update(pc for pc, rule in result["cues"] if rule == "print")
        reported.append({"outfit": o, "midnight": m, "second_choice": f, "trace_steps": len(trace),
                         "trace_sha256": sha256("\n".join(trace).encode("utf-8")).hexdigest(),
                         "body_sequence": seq, "choices": result["choices"], "source_summary": dict(count_types(doc, trace)),
                         "source_end_state": {k: state[k] for k in ("work.1", "work.61", "flag.47", "flag.1921")},
                         "result": result["status"]})
    assert all_prints == {r["node"] for r in full}
    scene_set = {pc.split("/", 1)[0] for pc in trace_set}
    assert all(tag in scene_set for tag in doc["scenes"])
    return reported, trace_set, text_count


def branch_checks(doc):
    r = {}
    for work in (-1, 0, 2):
        got = walk(doc, fixture(0, 0, work=work))
        assert all(not f["framework"] for f in got["frame_calls"])
        r[f"title_selector_{work}"] = {"status": got["status"], "scenario_started": False}
    target = address(START, 2060)
    for name, context, reason in (("missing_choice", {"stop_at": target}, "missing_receipt"),
                                  ("stale_choice", {"make_stale_at": target}, "wrong_receipt"),
                                  ("previous_session", {"previous_session_at": target}, "wrong_receipt")):
        got = walk(doc, fixture(0, 0, **context))
        assert got["position"] == target and got["status"] == "pending" and got["issues"][0]["reason"] == reason
        r[name] = {"status": got["status"], "position": target, "issue": got["issues"][0]}
    cancel = walk(doc, fixture(0, 0, cancel_at=target))
    assert cancel["status"] == "original_choice_cancel_requires_driver"
    assert "work.1" not in cancel["state"]
    r["choice_cancel_does_not_write_outfit"] = {"status": cancel["status"], "position": cancel["position"]}
    b0 = address("a01_b0", 512)
    valid = fixture(0, 0)

    def drop_bgm_enable(token, context):
        if token["node"] == b0 and token["kind"] == "audio.enable_prepared_pair":
            return None
        return valid(token, context)

    pair_gate = walk(doc, drop_bgm_enable)
    assert pair_gate["status"] == "pending" and pair_gate["position"] == b0
    assert pair_gate["issues"][0]["kind"] == "audio.enable_prepared_pair"
    r["paired_bgm_waits_for_separate_start_receipt"] = {"status": pair_gate["status"], "position": b0}
    seen = walk(doc, fixture(0, 0, roll_outcome="original_skip_release"), {"flag.1921": 1})
    assert seen["status"] == "title_usable" and address(END, 656) not in seen["trace"]
    r["rewatch_skip"] = {"status": seen["status"], "first_watch_voice_request_reached": False}
    first = walk(doc, fixture(0, 0, roll_outcome="original_skip_release"))
    assert first["status"] == "pending" and first["position"] == address(END, 1624)
    r["first_watch_skip_is_not_accepted"] = {"position": first["position"], "issue": first["issues"][0]}
    skip = walk(doc, fixture(0, 0, read_decisions={"a01_a0": "yes", "a06_c0": "yes"}),
                {"flag.1921": 1, "ask_read_skip": True, "completed_chapters": ["a01_a0", "a06_c0"]})
    held = [fr["inside"] for fr in skip["frame_calls"] if fr["skipped"]]
    assert held == ["a01_a0", "a06_c0"] and address(END, 656) not in skip["trace"]
    assert skip["status"] == "title_usable" and (skip["state"]["work.61"], skip["state"]["flag.47"]) == (2,1)
    r["native_read_yes_uses_exact_parent_return"] = {"skipped": held, "status": skip["status"]}
    for driver, status in (("history", "restore_original_history_frame"), ("load_pending", "open_original_save_before_new_driver")):
        actual = walk(doc, fixture(0, 0, return_context=driver))
        assert actual["status"] == status
        r[driver] = {"status": status}
    accepted = walk(doc, fixture(0, 0, endroll_f10a=1))
    assert address(END, 976) in accepted["trace"] and accepted["status"] == "title_usable"
    r["endroll_preparation_other_supported_outcome"] = {"status": accepted["status"], "native_site": address(END, 976)}
    return r


def semantics_checks(doc):
    graph = doc["nodes"]
    rows = [r["semantics"] for r in graph.values() if "semantics" in r]
    sounds = Counter(x["rule"] for x in rows)
    assert (sounds["voice_present"], sounds["voice_first_miss"], sounds["paired_audio"]) == (68, 574, 57)
    row = lambda tag, pc: graph[address(tag, pc)]["semantics"]
    b = row("a01_b0", 512)["pair"]
    assert (b["intro_use_id"], b["loop_use_id"], b["physical_lane"]) == (724954, 724955, 0)
    assert row("a01_b0", 280)["short_effect_physical_lane"] == 16
    assert row("a04_a0", 812)["short_effect_physical_lane"] == 17
    assert row("a03_b0", 648)["pair"]["same_canonical_content"] is True
    miss = row("a03_a0", 5612)["voice"]
    assert miss["first_miss_outcome"]["status"] == 0 and miss["first_miss_outcome"]["new_playback"] is False
    assert [row("a03_a0", pc)["text"]["voice_setup_use_id"] for pc in (5196,5400,5472,5684,29448)] == [
        725221, None, None, 725222, 725276]
    return {"original_present_voice_requests": 68, "original_first_missing_voices": 574,
            "original_paired_calls": 57, "original_mixed_se_lane_examples": [16,17],
            "a03_a0_existing_voice_followthrough_without_rearm": [5400,5472]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--outfit", type=int, choices=range(4))
    parser.add_argument("--midnight", choices=("S", "M", "DoM", "weak"), default="S")
    parser.add_argument("--follow", choices=("S", "M"))
    parser.add_argument("--trace", action="store_true")
    args = parser.parse_args()
    machine = HERE / "正式原位输入.json"
    doc = read(machine)
    if args.outfit is not None:
        mid = ("S", "M", "DoM", "weak").index(args.midnight)
        if args.write or ((mid >= 2) != (args.follow is not None)):
            parser.error("choose --follow only for DoM or weak; a selected route cannot use --write")
        result = walk(doc, fixture(args.outfit, mid, ("S", "M").index(args.follow) if args.follow else None))
        if args.trace:
            output = result
        else:
            output = {k: result[k] for k in ("status", "position", "choices", "state", "issues")}
            output["body_sequence"] = [f["inside"] for f in result["frame_calls"] if f["framework"]]
        print(json.dumps(output, ensure_ascii=False))
        return
    matrix, covered, text_anchors = routine_checks(doc)
    proof = {
        "source_graph_sha256": digest(machine),
        "evidence": "offline fixture receipts only; no device observations or original route playthrough claimed",
        "route_matrix": matrix, "root_and_replay_boundaries": branch_checks(doc), "audio_invariants": semantics_checks(doc),
        "unique_normal_trace_nodes_across_matrix": len(covered),
        "distinct_text_anchors": len(text_anchors), "original_prints": sum(text_anchors.values()),
    }
    path = HERE / "离线路线回执.json"
    if args.write:
        with path.open("w", encoding="utf-8", newline="\n") as f:
            json.dump(proof, f, ensure_ascii=False, indent=2)
            f.write("\n")
    else:
        assert read(path) == proof
    print(path.name, digest(path))


if __name__ == "__main__":
    main()
