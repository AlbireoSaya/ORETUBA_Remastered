"""Reference resolver for the frozen OTA host contract. Does not mutate gameplay state."""

from __future__ import annotations

from collections.abc import Mapping
from hashlib import sha256
import json


class HostBindingError(ValueError):
    """Missing or invalid live cursor, route state or choice input."""


def read_g0(globals_, index):
    if index not in globals_ and str(index) not in globals_:
        raise HostBindingError(f"Current G0[{index}] is required")
    value = globals_[index] if index in globals_ else globals_[str(index)]
    if type(value) is not int or not -(1 << 31) <= value < (1 << 32):
        raise HostBindingError(f"Invalid original word G0[{index}]")
    return value & 0xFFFFFFFF


def signed(value):
    return value - (1 << 32) if value & (1 << 31) else value


def eval_original(expression, globals_):
    if type(expression) is int:
        return expression & 0xFFFFFFFF
    kind = expression["kind"]
    if kind == "always":
        return True
    if kind == "g0_index":
        if expression["element"] != 0:
            raise HostBindingError("No implicit G0 vector element")
        return read_g0(globals_, expression["index"])
    if kind == "not":
        return not eval_original(expression["value"], globals_)
    left = eval_original(expression["left"], globals_)
    right = eval_original(expression["right"], globals_)
    if kind == "eq":
        return left == right
    if kind == "bit_and":
        return left & right
    if kind == "signed_ge":
        return signed(left) >= signed(right)
    raise HostBindingError(f"Unregistered source condition: {kind}")


def exact_site(contract, offset):
    match = [site for site in contract["sites"] if site["offset"] == offset]
    if len(match) != 1:
        raise HostBindingError(f"No unique source control at {offset}")
    return match[0]


def return_plan(site, root_mode, call_stack, result=0):
    if site["rule"] == "caller_pop" and call_stack:
        return {"kind": "resume_parent", "target": call_stack[-1], "pop": 1}
    if call_stack:
        raise HostBindingError("Root physical NUL requires root-frame evidence")
    if root_mode not in {"ordinary", "gallery"}:
        raise HostBindingError("Original route entry mode is required")
    if result != 0:
        raise HostBindingError("This boundary proves only the ordinary return word 0")
    main_pc = 3492 if root_mode == "ordinary" else 1904
    into = f"H793 -> MAIN@{main_pc}"
    if site["return_modes"] and not any(mode["into"] == into for mode in site["return_modes"]):
        raise HostBindingError("This exit has no evidence for the requested root mode")
    return {
        "kind": "publish_parent", "state_symbol": "retTgsExp", "result": result,
        "target": {"source": "OTA", "scene": "main", "coordinate": "SOB_CODE", "original_offset": main_pc},
        "clear_cursor": site["rule"] == "caller_pop",
    }


def resolve_control(contract, offset, globals_, root_mode, call_stack):
    """Return a decision at an actual, already reached original record boundary."""
    site = exact_site(contract, offset)
    if site["rule"] == "physical_nul":
        return return_plan(site, root_mode, call_stack)
    take = bool(eval_original(site["predicate"], globals_)) != site["invert_gate"]
    if not take:
        return {"kind": "advance", "target": site["fallthrough"]}
    if site["rule"] == "caller_pop":
        return return_plan(site, root_mode, call_stack)
    if site["kind"] == "call":
        return {"kind": "call", "target": site["target"], "push": site["resume"],
                "frame_bytes": site["args"]["frame_bytes"], "require": "same_source_object_loader"}
    return {"kind": "jump", "target": site["target"],
            "same_object": site["rule"] in {"same_file_jump", "local_relative"}}


def resolve_choice(menu, wait_offset, accepted_event, *, cancelled=False):
    """Read a successful original UI acceptance, or retain G285 on cancellation."""
    if wait_offset != menu["wait_offset"]:
        raise HostBindingError("Menu input belongs to a different original cursor")
    if cancelled:
        return {"kind": "cancelled", "writes": []}
    if type(accepted_event) is not int:
        raise HostBindingError("A recognized original device event is required")
    choice = next((row for row in menu["options"] if row["input_value"] == accepted_event), None)
    if choice is None:
        raise HostBindingError("Choice row is not enabled by this menu shape")
    return {
        "kind": "resume_choice", "writes": [choice["write"]], "first_after_wait": choice["after_wait"],
        "target": choice["target"], "score_action_sites": choice.get("score_action_sites", []),
        "branch_attempts": choice["branch_attempts"],
    }


def choice_label(root, reference):
    """Use the registered existing Chinese label, checking the frozen row before reading it."""
    with (root / reference["file"]).open("rb") as stream:
        stream.seek(reference["file_offset"])
        raw = stream.read(reference["length"])
    if sha256(raw).hexdigest() != reference["sha256"]:
        raise HostBindingError("Localized choice row changed")
    document = json.loads(raw)
    if document["scene_id"] != reference["scene_id"]:
        raise HostBindingError("Localized choice row belongs to another scene")
    for part in reference["path"]:
        document = document[part]
    if not isinstance(document, str) or not document.strip():
        raise HostBindingError("Localized choice label is empty")
    return document


def resolve_ending(contract, offset):
    """Return the original ending request or flag operation at its exact source position."""
    row = next((r for r in contract["tracked_ending_effects"] if r["offset"] == offset), None)
    if not row:
        raise HostBindingError("No tracked ending operation at this source cursor")
    return row["args"]


def state_writes(contract, scene, offset, globals_):
    matches = [row for row in contract["story_flags"] if (row["scene"], row["offset"]) == (scene, offset)]
    if len(matches) != 1:
        raise HostBindingError("No unique audited flag-writing statement at this cursor")
    row = matches[0]
    writes = dict(row["writes"])
    for effect in row["conditional"]:
        if all(eval_original(expr, globals_) for expr in effect["when_all"]):
            writes.update(effect["writes"])
    return writes


def resolve_main_return(entry, mode, result):
    if mode not in entry["returns"] or type(result) is not int or not -(1 << 31) <= result < (1 << 32):
        raise HostBindingError("Known MAIN return mode and original return word required")
    signed_result = signed(result & 0xFFFFFFFF)
    outcomes = entry["returns"][mode]
    key = "negative" if signed_result < 0 else str(signed_result)
    if key not in outcomes:
        raise HostBindingError("Unmapped parent return result")
    return {"source": "OTA", "scene": "main", "coordinate": "SOB_CODE", "original_offset": outcomes[key]}


def resolve_entry(entry, globals_, *, intent, option=None):
    """Recognize the bounded source entry selectors; the caller resolves native UI services."""
    entries = [r for r in entry["entries"] if r["kind"] == intent]
    if intent == "main_story" and type(option) is int:
        chosen = next((r for r in entries if r["selector"]["menu_action"] == option), None)
        if chosen is None:
            raise HostBindingError("Unknown TITLE menu action")
        g3 = read_g0(globals_, 3) if option == 3 else 0
        writes = {}
        if option == 3 and not g3:
            g3 = read_g0(globals_, 0) & read_g0(globals_, 1) & read_g0(globals_, 2)
            writes["3"] = g3
        if option < 3 or g3:
            writes.update({"255": 0, "282": 0})
        if option == 3 and g3:
            writes["3"] = 2
        return {"kind": "dispatch" if option < 3 or g3 else "unavailable",
                "target": chosen["target"] if option < 3 or g3 else None, "writes": writes}
    if intent == "additional_story" and isinstance(option, Mapping):
        chosen = next((r for r in entries if r["selector"] == option), None)
        if chosen is None:
            raise HostBindingError("Unknown EXTRA tab/item")
        opened = read_g0(globals_, chosen["menu_gate"]["g0"]) != 0
        return {"kind": "dispatch" if opened else "unavailable",
                "target": chosen["target"] if opened else None, "writes": {"255": 0, "282": 1} if opened else {}}
    if intent in {"opening", "additional_epilogue"} and len(entries) == 1:
        chosen = entries[0]
        if intent == "opening":
            opened = read_g0(globals_, 249) == 0
        else:
            opened = read_g0(globals_, 24) & 1 and read_g0(globals_, 253) == 0
        writes = {"255": 0xFFFFFFFF} if intent == "opening" else chosen["writes"]
        return {"kind": "dispatch" if opened else "continue_parent",
                "target": chosen["target"] if opened else None,
                "writes": writes if opened else {},
                "parent_pc": chosen.get("main_resume", {}).get("pass" if opened else "reject")}
    raise HostBindingError(f"Unknown original entry intent: {intent}")
