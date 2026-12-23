"""Recompute only the NP r11 return and cancellation delta."""

import argparse
from collections import Counter
from hashlib import sha256
import json

from 编排正式原位 import DATE_GATE, DRIVER_CLEANUP, END, FRAME, HERE, NP, R08, START, address, digest, json_lines, read
from 遍历原位路线 import fixture, walk

PREVIOUS = NP / "np-r10-正式原位输入"
DATE_CALL = address(FRAME, 6828)
DATE_RESUME = address(FRAME, 6832)
CHAPTER_RETURN = address(FRAME, 7140)
ROLL = address(END, 1624)
A01_CALLS = [address(START, 560), address(START, 812)]


def pending(result, node, kind, why):
    assert result["status"] == "pending" and result["position"] == result["trace"][-1] == node
    issue, = result["issues"]
    token = issue.get("expected", issue)
    assert issue["reason"] == why and token["node"] == node and token["kind"] == kind
    assert token["frame"] == result["outstanding_frames"][-1]["token"]
    return {"position": node, "status": result["status"], "issue": issue,
            "top_call": result["outstanding_frames"][-1]["call"],
            "frame_tokens": [frame["token"] for frame in result["outstanding_frames"]]}


def check_dates(doc):
    state = {"ask_read_skip": True, "completed_chapters": ["a01_b0"]}
    result = {}
    for effects in (True, False):
        serve = fixture(0, 0, date_dispatch=("a01_b0", "a06_a0"), date_overlays={"a01_b0": "fixture-overlay-no"},
                        date_effects_enabled=effects)
        goal = walk(doc, serve, state, session_token=f"date/{effects}")
        assert goal["status"] == "title_usable" and not goal["outstanding_frames"]
        frames = [frame for frame in goal["frame_calls"] if frame.get("date_request")]
        assert [frame["inside"] for frame in frames] == ["a01_b0", "a06_a0"]
        assert [frame["date_request"]["use_id"] for frame in frames] == [728874, 728875]
        rows = []
        for frame in frames:
            raw_call = goal["trace"].index(frame["call"])
            trace = goal["trace"][raw_call:raw_call+5]
            assert trace == [frame["call"], DATE_GATE, DATE_CALL, DATE_RESUME, frame["target"]]
            assert frame["date_request"]["release_effect_ms"] == ((500 if effects else 0) if frame["inside"] == "a01_b0" else None)
            assert frame["date_result"]["token"]["frame"] == frame["date_tail_result"]["token"]["frame"] == frame["token"]
            assert frame["framework_caller_released"]
            rows.append({"trace": trace, "date_task": frame["date_request"],
                         "worker_receipt": frame["date_result"], "tail_receipt": frame["date_tail_result"],
                         "caller_resume": frame["return"]})
        result["effects_on" if effects else "effects_off"] = rows

    serve = fixture(0, 0, date_dispatch=("a01_b0",), date_overlay="fixture-overlay-no")

    def altered(target, change):
        def answer(token, context):
            normal = serve(token, context)
            return change(normal) if token["node"] == target else normal
        return answer

    def compare_block(key, where, kind, change, reason):
        outcome = walk(doc, altered(where, change), state, session_token="date/wrong")
        result[key] = pending(outcome, where, kind, reason)
        assert result[key]["top_call"] == A01_CALLS[1]
        assert address("a01_b0", 0) not in outcome["trace"]
        return result[key]

    no_dispatch = walk(doc, fixture(0, 0), state, session_token="date/wrong")
    wrong_bypass = pending(no_dispatch, DATE_GATE, "framework.original_date_path", "wrong_receipt")
    result["confirmed_read_no_rejects_bypass"] = wrong_bypass
    waiting = compare_block("pending_date_worker", DATE_CALL, "framework.original_date_worker_result",
                            lambda _: None, "missing_receipt")
    for key, change in (
        ("wrong_date", lambda r: {**r, "use_id": 728875}),
        ("unselected_date", lambda r: {**r, "use_id": 728864}),
        ("wrong_sprite", lambda r: {**r, "released_overlay": "other-visit"}),
        ("stale_worker", lambda r: {**r, "token": {**r["token"], "request": r["token"]["request"] - 1}}),
    ):
        bad = compare_block(key, DATE_CALL, "framework.original_date_worker_result", change, "wrong_receipt")
        assert bad["frame_tokens"] == waiting["frame_tokens"]
    compare_block("second_wait_after_same_frame_return", DATE_RESUME, "framework.original_date_post_worker",
                  lambda _: None, "missing_receipt")
    compare_block("wrong_child_after_date", DATE_RESUME, "framework.original_date_post_worker",
                  lambda r: {**r, "called_child": address("a06_a0", 0)}, "wrong_receipt")
    return result


def check_chapter_release(doc):
    result = {}
    for read_yes in (False, True):
        label = "confirmed_read_yes" if read_yes else "normal_body"
        state = {"ask_read_skip": read_yes, "completed_chapters": ["a01_a0"] if read_yes else []}
        serve = fixture(0, 0, read_decisions={"a01_a0": "yes"})
        token_seen = []

        def observe(token, context):
            if token["node"] == CHAPTER_RETURN:
                assert token["frame"] == context["call_frame"]
                token_seen.append((token.copy(), context.copy()))
            return serve(token, context)

        normal = walk(doc, observe, state, session_token="chapter")
        first = normal["trace"].index(CHAPTER_RETURN)
        frame = normal["frame_calls"][2]
        assert frame["skipped"] == read_yes and frame["framework_caller_released"]
        assert frame["return"] == normal["trace"][first + 1] == token_seen[0][1]["source_resume"]
        result[label] = {"own_receipt": token_seen[0][0], "receipt_context": token_seen[0][1], "continued": frame["return"]}
        if read_yes:
            assert token_seen[0][1]["source_body_return"] is None

        def no_release(token, context):
            return None if token["node"] == CHAPTER_RETURN else serve(token, context)

        held = walk(doc, no_release, state, session_token="chapter")
        result[label + "_pending"] = pending(held, CHAPTER_RETURN, "source.hold_or_release_caller_frame", "missing_receipt")
        assert held["outstanding_frames"][-1]["body_retired"] and not held["outstanding_frames"][-1].get("framework_caller_released")

    serve = fixture(0, 0)
    earlier = []

    def previous_chapter(token, context):
        if token["node"] == CHAPTER_RETURN:
            if earlier:
                return earlier[0]
            earlier.append(serve(token, context))
        return serve(token, context)

    stale = walk(doc, previous_chapter, session_token="chapter/late")
    held = pending(stale, CHAPTER_RETURN, "source.hold_or_release_caller_frame", "wrong_receipt")
    assert held["top_call"] == A01_CALLS[1]
    assert held["issue"]["expected"]["frame"] != earlier[0]["token"]["frame"]
    result["previous_chapter_same_return_address"] = {**held, "received": earlier[0]}

    def second_pending(token, context):
        return None if token["node"] == CHAPTER_RETURN and context["source_resume"] == address(START, 816) else serve(token, context)

    waiting = walk(doc, second_pending, session_token="chapter/late")
    state = pending(waiting, CHAPTER_RETURN, "source.hold_or_release_caller_frame", "missing_receipt")
    assert waiting["outstanding_frames"] == stale["outstanding_frames"]
    result["current_chapter_same_return_address_pending"] = state
    return result


def check_driver_cancel(doc):
    choices = {
        "history": ("logwnd/FILE/8583", 4, 0, -1, "restore_original_history_frame"),
        "load_pending": ("loadusdt/FILE/199", -1, 1, 2, "open_original_save_before_new_driver"),
        "title": ("gotitle/FILE/167", -1, 0, -1, "title_usable"),
    }
    results = {}
    normal_end = {address(END, 776), address(END, 816), address("a06_c0", 1644), address(START, 8636),
                  address(START, 8692), address(START, 8696), "system/root_return"}

    def scenario(outcome, watched, validation=None):
        source, history, pending_save, slot, expected = choices[outcome]
        serving = fixture(0, 0, roll_outcome="original_skip_release" if watched else "natural_release")
        normal_rolls = []

        def provide(token, context):
            if token["node"] == ROLL:
                normal_rolls.append(serving(token, context))
                return None
            if token["node"] == DRIVER_CLEANUP:
                if validation == "late_roll":
                    return normal_rolls[0]
                if validation == "cleanup_pending":
                    return None
                if validation == "task12_running":
                    return {**serving(token, context), "task12_finished": False}
            return serving(token, context)

        def interrupt(token, context):
            if token["node"] == ROLL and context["phase"] == "while_waiting":
                if validation == "stale_cancel":
                    token = {**token, "request": token["request"] - 1}
                pending_word = 65536 if validation == "high_pending_word" else pending_save
                return {"token": token, "source": source, "words": {"494": 1, "4D8": history, "430": pending_word, "434": slot}}
            return None

        run = walk(doc, provide, {"flag.1921": int(watched)}, session_token=f"ending/{outcome}/{watched}", driver=interrupt)
        trace = run["trace"]
        assert not normal_end.intersection(trace[trace.index(ROLL):])
        assert run["state"]["flag.1921"] == int(watched) and run["state"]["ending.1900"] == 0
        assert "work.61" not in run["state"] and "flag.47" not in run["state"]
        if validation == "stale_cancel":
            assert run["original_driver_cancel"] is None
            return pending(run, ROLL, "driver.original_word494", "wrong_receipt")
        assert trace[-2:] == [ROLL, DRIVER_CLEANUP] and run["original_driver_cancel"]["outcome"] == outcome
        if validation and validation != "high_pending_word":
            reason = "missing_receipt" if validation == "cleanup_pending" else "wrong_receipt"
            held = pending(run, DRIVER_CLEANUP, "driver.original_cleanup_complete", reason)
            assert held["frame_tokens"][-1] == run["original_driver_cancel"]["signal"]["frame"]
            if validation == "late_roll":
                held["received"] = normal_rolls[0]
            return held
        assert run["status"] == expected and not run["outstanding_frames"] and not run["issues"]
        assert run["original_driver_cancel"]["signal"]["frame"] == run["original_driver_cancel"]["cleanup"]["token"]["frame"]
        return {"original_cancel": run["original_driver_cancel"], "status": expected, "root_RET_reached": False}

    for outcome in choices:
        for watched in (False, True):
            results[f"{outcome}_{'rewatch' if watched else 'first_watch'}"] = scenario(outcome, watched)
    for issue in ("stale_cancel", "cleanup_pending", "late_roll", "task12_running"):
        results[issue] = scenario("history", True, issue)
    results["read_full_pending_word"] = scenario("load_pending", True, "high_pending_word")
    return results


def check_unchanged(doc):
    baseline = read(PREVIOUS / "正式原位输入.json")
    old_nodes, new_nodes = baseline["nodes"], doc["nodes"]
    assert set(new_nodes) - set(old_nodes) == {DATE_GATE, DATE_RESUME, DRIVER_CLEANUP}
    assert set(old_nodes) < set(new_nodes)
    differences = {key for key, old in old_nodes.items() if old != new_nodes[key]}
    assert differences == {DATE_CALL, CHAPTER_RETURN, *map(lambda pc: address(START, pc), (672, 812, 6912, 7052, 8440))}
    assert all(old_nodes[k].get("semantics") == new_nodes[k].get("semantics") for k in old_nodes)
    candidates = doc["unselected_asset_calls"]
    source = {str(r["use_id"]): r for r in json_lines(R08 / "素材用点对照.jsonl")}
    assert len(source) == 2388 and len(candidates) == 39
    for key, candidate in candidates.items():
        assert all(value == source[key][field] for field, value in candidate.items() if field != "gate")
        assert candidate["selection_status"] == "candidate" and candidate["canonical_id"] is None
    selected = {str(uid) for row in new_nodes.values() for uid in row.get("semantics", {}).get("asset_uses", [])}
    assert set(source) - selected == candidates.keys() and len(selected) == 2349
    assert {"728874", "728875"} <= selected
    proof = PREVIOUS / "离线路线回执.json"
    previous = read(proof)
    assert len(previous["route_matrix"]) == 24
    old_nominal = next(row for row in previous["route_matrix"] if (
        row["outfit"], row["midnight"], row["second_choice"]) == (1, 1, None))
    nominal = walk(doc, fixture(1, 1), session_token="nominal-bypass")
    trace = [pc for pc in nominal["trace"] if pc != DATE_GATE]
    assert sha256("\n".join(trace).encode()).hexdigest() == old_nominal["trace_sha256"]
    assert nominal["status"] == old_nominal["result"]
    return {"r10_accepted_normal_24_proof_sha256": digest(proof), "unchanged_original_semantic_nodes": len(old_nodes),
            "unchanged_bypass_trace_sha256": old_nominal["trace_sha256"], "changed_existing_nodes": sorted(differences),
            "candidates": dict(Counter(row["reason"] for row in candidates.values()))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    machine = HERE / "正式原位输入.json"
    doc = read(machine)
    proof = {"source_graph_sha256": digest(machine), "evidence": "offline source-state fixtures",
             "prior_input_and_asset_parity": check_unchanged(doc), "date_path": check_dates(doc),
             "chapter_frame_release": check_chapter_release(doc), "word494_active_driver_cancel": check_driver_cancel(doc)}
    output = HERE / "差审回执.json"
    if args.write:
        with output.open("w", encoding="utf-8", newline="\n") as file:
            json.dump(proof, file, ensure_ascii=False, indent=2)
            file.write("\n")
    else:
        assert read(output) == proof
    print(output.name, digest(output))


if __name__ == "__main__":
    main()
