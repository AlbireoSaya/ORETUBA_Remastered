"""Opt-in, non-shipping settings02 diagnostic. No game launch or production source edits."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys

if not __debug__:
    raise SystemExit("Python -O is not supported")
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
F = HERE.parent
ROOT = next(p for p in F.parents if (p / "Galgame.md").is_file())
WORK = ROOT / "临时/Wingless-FullMotion-20261219"
I = WORK / "formal"
TMP = I / "streaming"
assert ROOT.drive.upper() == "X:" and TMP.resolve() == TMP
for k in ("TEMP", "TMP", "TMPDIR", "APPDATA", "LOCALAPPDATA"):
    os.environ[k] = str(TMP)
sys.path.insert(0, str(WORK / "gateway/parser"))
from gdtoolkit.parser import parser

BASE = I / "base/project"
HELPER = "formal/streaming_diagnostic_only.gd"
CLOCK = """extends RefCounted
# Per-process, main-thread only, no event strings, body text, file writes or asset names.
static var totals: Dictionary = {}

static func add(key: String, start: int, units: int = 0) -> void:
    if not Thread.is_main_thread():
        return
    var elapsed := Time.get_ticks_usec() - start
    if not totals.has(key):
        totals[key] = {"count":0,"us":0,"max_us":0,"units":0}
    var sample: Dictionary = totals[key]
    sample.count += 1
    sample.us += elapsed
    sample.max_us = maxi(elapsed,sample.max_us)
    sample.units += units
"""
WRAP = {
    "player": "_present _show_line _reveal_line _bookmark _input _process _reference_audio_context_now _navigation_context _set_speaker_text _reset_dialogue_window _focus_dialogue current_state",
    "presentation": "show_line _start_sound _stop_sound replay_voice reference_g850_body_start reference_g850_body_finish _complete_generation _process",
    "presentation_stage": "_show_sprite _layout_sprite _destroy_sprite _sort_layers",
    "presentation_catalog": "_scene texture audio _audio_at find _read_json descriptor admit_pc_portrait payload_stream physical_path",
    "unified_picture_store": "_verified _single _composed _image _existing _remember selection exact_requests_at texture_for _read_pinned_json preflight_ot_selection _composition_source",
    "ui/player_ui": "_state_changed",
    "ui/h12_reader": "prepare_line state_changed advance_page",
    "navigation_history": "_live_bookmark _pack_bookmark",
    # Boundary timers only. Vendor internals belong to the independent performance trace.
    "session": "advance complete _load_target_scene",
}
# A timed statement is left in its original scope. Every await and deferred handoff is retained.
LINES = {
    "player": {
        1523: ("nav.set_current", "_navigation.set_current_reference"),
        1557: ("dispatch.line", "_show_line("),
        1564: ("dispatch.action", "_play_action("),
        1588: ("dispatch.emit", "state_changed.emit"),
        1725: ("line.layout", "_ui.reader.prepare_line"),
        1770: ("line.voice", "_presentation.show_line"),
        1909: ("advance.present", "_present(_session.advance"),
        2063: ("action.run", "_presentation.run_action"),
        2082: ("action.receipt", "presentation_completed.emit"),
        2095: ("action.complete", "next_state = _session.complete"),
        2102: ("action.present_next", "_present(next_state)"),
        3723: ("history.note", "var recorded: bool = _navigation.note_line"),
    },
    "presentation": {
        833: ("action.execute", "var receipt: Dictionary = await _execute("),
        1041: ("approx.program", "var program=_whole_program_for"),
        1043: ("approx.resolve", "var approved: Dictionary = program.resolve"),
        1064: ("approx.apply", "var result: Dictionary = await _stage.apply_ot_approx"),
        1184: ("sprite.retained", "var retained := OtExistingPortrait.retained"),
        1207: ("sprite.apply", "var result: Dictionary = await _stage.apply("),
        1284: ("audio.lookup", "var row: Dictionary = _catalog.find("),
        1457: ("audio.stream", "var stream: AudioStream ="),
        1488: ("audio.play", "player.play("),
    },
    "unified_picture_store": {
        895: ("upload.single", "var texture := ImageTexture.create_from_image(image)"),
        958: ("upload.composed", "var texture := ImageTexture.create_from_image(target)"),
    },
    "presentation_stage": {
        284: ("stage.chapter", "var receipt: Dictionary = await _chapter_visual().apply"),
        310: ("stage.approx", "var result: Dictionary = await _ot_approx_host.run"),
    },
    "session": {
        2159: ("session.step_at", "var step := _store.step_at("),
        2202: ("session.execute_step", "_execute_step(step)"),
        2689: ("session.read_line", "var line := _store.read_line("),
        2693: ("session.voice_gate", "_apply_voice_gate("),
    },
}
EXTRA = {
    "_image": "0 if sdiag_ret == null else sdiag_ret.get_width() * sdiag_ret.get_height()",
    "_existing": "int(sdiag_ret != null)",
    "_load_target_scene": 'sdiag_ret.get("steps", []).size()',
    "_audio_at": "int(sdiag_ret != null)",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def meter_function(src, fn, prefix):
    decl = re.search(r"(?m)^func " + re.escape(fn) + r"\(([^)]*)\)\s*->\s*([\w\[\]]+):$", src)
    assert decl, (prefix, fn, "ordinary declaration")
    rest = src[decl.end():]
    body = re.split(r"(?m)^(?:static )?func ", rest, maxsplit=1)[0]
    assert "await " not in body, (prefix, fn, "async")
    params = [re.split("[ :=]", s.strip())[0] for s in decl[1].replace("\n", "").split(",") if s.strip()]
    assert all(s.isidentifier() for s in params), (fn, params)
    alt = "sdiag_body_" + fn
    call = alt + "(" + ", ".join(params) + ")"
    record = f'StreamDiag.add("{prefix}.{fn}", sdiag_time, {EXTRA.get(fn, "0")})'
    emit = [decl[0], "\tvar sdiag_time := Time.get_ticks_usec()"]
    if decl[2] == "void":
        emit += ["\t" + call, "\t" + record]
    else:
        emit += [f"\tvar sdiag_ret: {decl[2]} = " + call, "\t" + record, "\treturn sdiag_ret"]
    emit += ["", "", decl[0].replace("func "+fn+"(", "func "+alt+"(")]
    return src[:decl.start()] + "\n".join(emit) + rest


def generate():
    pins = {item["path"]: item["sha256"] for item in map(json.loads, (I / "base/members.jsonl").read_text("utf8").splitlines())}
    assert HELPER not in pins
    overlay = {HELPER: CLOCK.encode("utf8")}
    for name, fns in WRAP.items():
        path = f"formal/{name}.gd"
        raw = (BASE / path).read_bytes()
        assert sha(raw) == pins[path]
        src = raw.decode("utf-8-sig")
        assert "StreamDiag" not in src and "sdiag_" not in src
        lines = src.splitlines()
        for n, (key, anchor) in LINES.get(name, {}).items():
            line = lines[n-1]
            assert line.strip().startswith(anchor), (n, anchor, line)
            pad = line[:len(line)-len(line.lstrip())]
            val = "sdiag_t" + str(n)
            metric = f'"{key}"'
            if key == "action.execute":
                metric = '"execute." + str(action.get("command","group"))'
            lines[n-1] = f"{pad}var {val} := Time.get_ticks_usec()\n{line}\n{pad}StreamDiag.add({metric}, {val})"
        src = "\n".join(lines) + "\n"
        src, n = re.subn(r"(?m)^extends \w+$", lambda m: m[0] + '\nconst StreamDiag := preload("res://' + HELPER + '")', src, count=1)
        assert n == 1
        for fn in fns.split():
            src = meter_function(src, fn, name.split("/")[-1])
        if name == "unified_picture_store":
            src += "\nfunc metrics_peek() -> Dictionary:\n\treturn StreamDiag.totals.duplicate(true)\n"
        overlay[path] = src.encode("utf8")
    for key, raw in overlay.items():
        assert parser.parse(raw.decode("utf8")).data == "start", key
    return overlay


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seal")
    ns = ap.parse_args()
    data = generate()
    print("files", len(data), "wrappers", sum(len(s.split()) for s in WRAP.values()), "statements", sum(map(len, LINES.values())))
    if not ns.seal:
        return
    assert re.fullmatch("r[0-9]+", ns.seal)
    sys.path.insert(0, str(F / "release"))
    from motion_pack import diagnostic
    for k in ("TEMP", "TMP", "TMPDIR"):
        os.environ[k] = str(TMP)
    output = diagnostic("streaming", ns.seal, data)
    delta = json.loads(output.with_name("delta.json").read_bytes())
    assert delta["diagnostic"] and not delta["publishable"]
    assert sha(output.read_bytes()) == delta["pck"]
    print(ns.seal, delta["pck"], delta["bytes"])


if __name__ == "__main__":
    main()
