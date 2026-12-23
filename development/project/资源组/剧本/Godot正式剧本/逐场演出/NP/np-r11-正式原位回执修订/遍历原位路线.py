"""Walk the NP source graph with explicit input and task receipts in an offline fixture."""

import argparse
import json

from 编排正式原位 import DATE_GATE, DRIVER_CLEANUP, END, HERE, START, address, read


class ReceiptRequired(Exception):
    pass


def driver_route(response):
    words = response.get("words", {})
    if not all(type(words.get(offset)) is int for offset in ("494", "4D8", "430", "434")):
        return None
    if not words["494"]:
        return None
    source = response.get("source")
    history, load = words["4D8"] >= 0, words["430"] != 0 and words["434"] >= 0
    valid_source = ((history and source == "logwnd/FILE/8583") or
                    (load and source in ("loadusdt/FILE/192", "loadusdt/FILE/199")) or
                    (source in ("gotitle/FILE/133", "gotitle/FILE/167")))
    if not valid_source or (words["430"] != 0 and not load):
        return None
    return "history" if history else ("load_pending" if load else "title")


def walk(doc, provider, initial=None, *, session_token="offline-fixture", driver=None):
    graph = doc["nodes"]
    state = {"entry_tag": "", "flag.43": 0, "flag.1921": 0, "ending.1900": 0,
             "ending_skip_input_gate": True, "ask_read_skip": False, **(initial or {})}
    stack, trace, frames, cues, choices, issues = [], [], [], [], [], []
    known_read = set(state.get("completed_chapters", []))
    pc = doc["entry"]
    status, cancelled = "pending", None
    request_number = 0

    def make_token(kind):
        nonlocal request_number
        request_number += 1
        return {"node": pc, "kind": kind, "request": request_number, "session": session_token,
                "frame": stack[-1]["token"] if stack else None}

    def receipt(kind, allowed, *, validate=None, **context):
        token = make_token(kind)
        response = provider(token, context)
        if response is None:
            raise ReceiptRequired({"reason": "missing_receipt", **token})
        if response.get("token") != token or response.get("value") not in allowed or (validate and not validate(response)):
            raise ReceiptRequired({"reason": "wrong_receipt", "expected": token})
        return response if validate else response["value"]

    def open_frame(node, control, returned_to):
        token = f"{session_token}:{len(trace)}:{pc}"
        item = {"token": token, "call": pc, "target": control["edges"]["callee"], "return": returned_to,
                "inside": control["callee"], "framework": control.get("framework_call"),
                "skipped": False, "body_retired": False, "return_owner": node.get("build16_binding", {}).get("resolver"),
                "mode": control.get("source_push_order", [None])[-1]}
        stack.append(item)
        frames.append(item)
        return item

    def poll_driver(phase):
        if not driver or pc == DRIVER_CLEANUP or not any(frame["inside"] == END for frame in stack):
            return None
        token = make_token("driver.original_word494")
        signal = driver(token, {"phase": phase, "active_frames": [frame["token"] for frame in stack]})
        if signal is None:
            return None
        destination = driver_route(signal)
        if signal.get("token") != token or not destination:
            raise ReceiptRequired({"reason": "wrong_receipt", "expected": token})
        return {"at": pc, "phase": phase, "signal": token, "outcome": destination,
                "source": signal["source"], "words": signal["words"]}

    try:
        for _ in range(len(graph) * 2):
            row = graph[pc]
            trace.append(pc)
            if signal := poll_driver("before_source_dispatch"):
                cancelled = signal
                pc = DRIVER_CLEANUP
                continue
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
                try:
                    reply = receipt(device["kind"], valid, semantics=sem, source_skip_allowed=state["ending_skip_input_gate"])
                except ReceiptRequired as waiting:
                    if waiting.args[0]["reason"] != "missing_receipt":
                        raise
                    if not (signal := poll_driver("while_waiting")):
                        raise
                    cancelled = signal
                    pc = DRIVER_CLEANUP
                    continue
                if reply == "second_lookup_exit":
                    status = "original_exit_requested"
                    break
                if pair := sem.get("pair"):
                    receipt(pair["enable_receipt"], ["accepted"], pair=pair)
                state.update(row.get("state_after_receipt", {}))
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
                frame = open_frame(row, control, edges["resume"])
                frame["read_decision"] = receipt("source.chapter_read_confirmation", ["yes", "no"], callee=current) if replay else None
                if frame["read_decision"] == "yes":
                    frame["skipped"] = frame["body_retired"] = True
                    nxt = frame["framework"]["return_anchor"]
                else:
                    nxt = edges.get("date_path", frame["target"])
            elif kind == "framework_date_path":
                frame = stack[-1]
                assert frame["framework"] and frame["mode"] in control["source_modes_in_this_work"] and not frame["body_retired"]
                media = doc["host_adapter_input"]["shared_framework"]["selected_ordinary_date_media_by_work_3"]
                work_3 = state.get("work.3")
                card = media.get(str(work_3))
                date = state.get("source_date")
                observed = control["observed_activation"]
                known_read_no = (frame["call"] == observed["call"] and frame["read_decision"] == observed["read_gate"] and
                                 state.get("work.2") == observed["work.2"] and work_3 == observed["work.3"] and
                                 date == observed["date"])
                selected = receipt(control["receipt"], ["dispatch", "bypass"],
                                   validate=lambda r: (not known_read_no and r.get("cursor") == frame["target"] and
                                                       r.get("original_F0_CODE") == control["original_F0_CODE"] if r["value"] == "bypass"
                                                       else card is not None and date == card["date"] and
                                                       r.get("cursor") == control["dispatch"] and
                                                       type(r.get("effects_enabled")) is bool and
                                                       "active_overlay" in r and
                                                       (bool(r["active_overlay"]) or (r["active_overlay"] is None and not known_read_no))),
                                   callee=frame["inside"], call=frame["call"], read_decision=frame["read_decision"],
                                   source_date=date, work_2=state.get("work.2"), work_3=work_3, admitted_card=card,
                                   original_dispatch=control["dispatch"], original_child=frame["target"],
                                   original_F0_CODE=control["original_F0_CODE"])
                frame["date_path"] = selected["value"]
                if selected["value"] == "dispatch":
                    overlay = selected["active_overlay"]
                    effect_ms = (500 if selected["effects_enabled"] else 0) if overlay is not None else None
                    frame["date_request"] = {"use_id": card["use_id"], "original_name": card["original_name"],
                                             "overlay": overlay, "release_effect_ms": effect_ms}
                    nxt = control["dispatch"]
                else:
                    nxt = frame["target"]
            elif kind == "external_framework_date_call":
                frame = stack[-1]
                request = frame["date_request"]
                worker = receipt(control["receipt"], ["returned"],
                                 validate=lambda r: (r.get("use_id") == request["use_id"] and r.get("resume") == nxt and
                                                     "released_overlay" in r and r["released_overlay"] == request["overlay"] and
                                                     "release_effect_ms" in r and r["release_effect_ms"] == request["release_effect_ms"] and
                                                     r.get("overlay_handle_after") == 0 and r.get("overlay_save_active_after") == 0),
                                 date_request=request, original_target=control["original_target_CODE"], resume=nxt)
                frame["date_result"] = worker
            elif kind == "framework_date_resume":
                frame = stack[-1]
                assert frame["date_result"]["resume"] == pc
                tail = receipt(control["receipt"], ["ready_for_F0"],
                               validate=lambda r: r.get("called_child") == frame["target"] and
                                                  r.get("original_F0_CODE") == control["original_F0_CODE"],
                               original_F0_CODE=control["original_F0_CODE"], child=frame["target"],
                               controlled_read_no_example=control["controlled_read_no_example"])
                frame["date_tail_result"] = tail
                nxt = frame["target"]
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
                frame = stack[-1]
                assert frame["framework"] and frame["body_retired"] and pc == frame["framework"]["return_anchor"]
                receipt(control["receipt"], ["released"], call_frame=frame["token"],
                        source_body_return=frame.get("source_body_return"), source_resume=frame["return"])
                stack.pop()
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
            elif kind == "active_driver_cleanup":
                assert cancelled and cancelled["signal"]["frame"] == stack[-1]["token"]
                released = receipt(control["receipt"], ["cleaned"],
                                   validate=lambda r: r.get("438_finished") is True and r.get("task12_finished") is True and
                                                      r.get("47C_after") == 0,
                                   original_cancel=cancelled, active_frames=[frame["token"] for frame in stack])
                cancelled["cleanup"] = released
                cancelled["transfer"] = control["transfers"][cancelled["outcome"]]
                for frame in stack:
                    frame["cancelled_by_original_driver"] = True
                stack.clear()
                status = control["outcomes"][cancelled["outcome"]]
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
            "issues": issues, "external_receipt_count": request_number, "original_driver_cancel": cancelled}


def fixture(outfit, midnight, follow=None, **context):
    def answer(token, receipt_context):
        node, kind = token["node"], token["kind"]
        payload = {}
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
        elif kind == "framework.original_date_path":
            value = "dispatch" if receipt_context["callee"] in context.get("date_dispatch", ()) else "bypass"
            payload["cursor"] = receipt_context["original_dispatch" if value == "dispatch" else "original_child"]
            if value == "dispatch":
                payload["active_overlay"] = context.get("date_overlays", {}).get(receipt_context["callee"],
                                                                                 context.get("date_overlay"))
                payload["effects_enabled"] = context.get("date_effects_enabled", True)
            else:
                payload["original_F0_CODE"] = receipt_context["original_F0_CODE"]
        elif kind == "framework.original_date_worker_result":
            value = "returned"
            request = receipt_context["date_request"]
            payload.update(use_id=request["use_id"], resume=receipt_context["resume"], released_overlay=request["overlay"],
                           release_effect_ms=request["release_effect_ms"], overlay_handle_after=0, overlay_save_active_after=0)
        elif kind == "framework.original_date_post_worker":
            value = "ready_for_F0"
            payload.update(original_F0_CODE=receipt_context["original_F0_CODE"], called_child=receipt_context["child"])
        elif kind == "driver.original_cleanup_complete":
            value = "cleaned"
            payload.update({"438_finished": True, "task12_finished": True, "47C_after": 0})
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
        return {"token": token, "value": value, **payload}
    return answer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--outfit", type=int, choices=range(4), required=True)
    parser.add_argument("--midnight", choices=("S", "M", "DoM", "weak"), default="S")
    parser.add_argument("--follow", choices=("S", "M"))
    parser.add_argument("--trace", action="store_true")
    args = parser.parse_args()
    mid = ("S", "M", "DoM", "weak").index(args.midnight)
    if (mid >= 2) != (args.follow is not None):
        parser.error("select --follow for DoM or weak")
    follow = ("S", "M").index(args.follow) if args.follow else None
    doc = read(HERE / "正式原位输入.json")
    result = walk(doc, fixture(args.outfit, mid, follow))
    if args.trace:
        output = result
    else:
        output = {k: result[k] for k in ("status", "position", "choices", "state", "issues")}
        output["body_sequence"] = [f["inside"] for f in result["frame_calls"] if f["framework"]]
    print(json.dumps(output, ensure_ascii=False))


if __name__ == "__main__":
    main()
