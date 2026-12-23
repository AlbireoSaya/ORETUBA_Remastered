"""Offline checks for the three required regression receipts."""

import re

REQUIRED = {
    "personal-early": dict(head=10, normal79=79, normal83=83, log14=14, log79=79, log83=83, flow10=10, flow79=79),
    "loglong": dict(head=10, normal79=79, normal83=83, log14=14, log79=79, log83=83, log889=889, log895=895),
    "titlelong": dict(titleHead=10, title83=83, flowRevisit=14, revisit83=83, revisit889=889, revisit895=895, jump889=889, jump895=895),
}
SINGLE = {"at239Before": "s01_04a.sob/line-239", "at239Load": "s01_04a.sob/line-239", "at239Next": "s01_04a.sob/line-256"}
PIXELS = {"loglong": ("log889", "log895"), "titlelong": ("revisit889", "revisit895", "jump889", "jump895", "at239Load")}


INHERITED = {10, 14}
REMOVAL = ("s01_04a", 11212)
MUSIC = {"personal-early": True, "loglong": False}
_PRIVATE_PREFIX = "d77_private_"
_TERMINAL_FIELDS = {
    "cleanup_ok": True,
    "timed_out": False,
    "returncode": 0,
    "desktop_mode": "private",
    "desktop_owned": True,
    "desktop_handle_opened": True,
    "desktop_handle_closed": True,
    "desktop_closed": True,
    "startup_show_state_explicit": False,
    "startup_show_state": None,
    "terminal_status": "exited",
    "launch_error": None,
    "errors": [],
    "observer_errors": [],
    "observer_failure_elapsed_seconds": None,
    "observer_failure_remaining_ms": None,
}


def _matches(value, wanted):
    # JSON booleans, integers and floating-point values are distinct here.
    return type(value) is type(wanted) and value == wanted


def _terminal_ok(terminal, case, expected):
    if type(terminal) is not dict:
        return False
    name = terminal.get("desktop_name")
    return (
        _matches(terminal.get("case"), case)
        and _matches(terminal.get("pck"), expected)
        and type(name) is str
        and name.startswith(_PRIVATE_PREFIX)
        and len(name) > len(_PRIVATE_PREFIX)
        and all(
            key in terminal and _matches(terminal[key], wanted)
            for key, wanted in _TERMINAL_FIELDS.items()
        )
    )


def _row_ok(row, *wanted):
    return (
        type(row) is list
        and len(row) == len(wanted)
        and all(_matches(value, target) for value, target in zip(row, wanted))
    )


def _single_ok(stage, actions):
    if type(actions) is not dict:
        return False
    scene, marker = REMOVAL
    completed = actions.get(scene)
    return (
        type(completed) is list
        and any(_matches(action, marker) for action in completed)
        and all(_row_ok(stage.get(key), line, True) for key, line in SINGLE.items())
    )


def _music_ok(music, early):
    if type(music) is not dict:
        return False
    poem = music.get("poem_ms")
    native = music.get("native_ms")
    return (
        _matches(music.get("bad_starts"), 0)
        and type(poem) is int
        and type(native) is int
        and 0 < poem < native
        and music.get("early") is early
    )


def _result_ok(result, case):
    stage = result.get("stage")
    if type(stage) is not dict:
        return False
    for key, line in REQUIRED[case].items():
        if not _row_ok(stage.get(key), line, True, line not in INHERITED):
            return False

    if case in PIXELS:
        deltas = result.get("frame_deltas")
        if type(deltas) is not dict:
            return False
        for key in PIXELS[case]:
            delta = deltas.get(key)
            if type(delta) not in (int, float) or delta != 0:
                return False

    if case in MUSIC:
        return _music_ok(result.get("music"), MUSIC[case])
    return _single_ok(stage, result.get("actions"))


def accept(core, terminals, expected) -> bool:
    if type(expected) is not str or not re.fullmatch(r"[0-9a-f]{64}", expected):
        return False
    if type(core) is not dict or type(terminals) is not dict:
        return False
    results = core.get("results")
    if type(results) is not dict or not _matches(core.get("sha256"), expected):
        return False

    seen = set()
    for label, result in results.items():
        if type(result) is not dict:
            continue
        case = result.get("case")
        if type(case) is not str or case not in REQUIRED:
            continue
        if type(label) is not str or case in seen:
            return False
        if not _terminal_ok(terminals.get(label), case, expected):
            return False
        if not _result_ok(result, case):
            return False
        seen.add(case)
    return seen == REQUIRED.keys()
