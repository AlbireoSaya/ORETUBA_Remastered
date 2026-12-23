"""Reproduce the candidate against the exact extracted settings02 script. No engine required."""
from __future__ import annotations

import argparse
import difflib
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = next(base for base in HERE.parents if (base / "Galgame.md").is_file())
TEMP = ROOT / "临时/Wingless-FullMotion-20261219/formal"
SOURCE = TEMP / "base/project/formal/player.gd"
TARGET = HERE / "project/formal/player.gd"
BRIDGE = HERE / "project/motion/bridge.gd"
PRESENTATION_BASE = SOURCE.with_name("presentation.gd")
PRESENTATION = TARGET.with_name("presentation.gd")
PRESENTATION_SHA = "c082a3cd96a1b671698d277a8485bae85bde80bb6f9a5f0852838af9b69f8ce5"
SOURCE_ARGUMENT = b'("OT" if location.get("source") is String and location.source == "OT" else "")'
SOURCE_SHA = "fbd8c1eb9c9a5743b03858ace22c961d9433a59a31c57be92652af557ce2b9e9"
# Insert after numbered original lines. The separate transformations below retain each original call exactly once.
AFTER = {
    1: '''
const MotionBridgeScript := preload("res://motion/bridge.gd")
var _motion_bridge := MotionBridgeScript.new()''',
    407: '''\t_motion_bridge.name = "MotionBridge"
\tadd_child(_motion_bridge)
\t_motion_bridge.bind_player(self)''',
    498: '\t_motion_bridge.retire("age")',
    776: '\t\t\t_motion_bridge.profile_status(not title_profile.get("profile_invalid", true))',
    937: '\t_motion_bridge.retire("chapter")',
    1204: '\t_motion_bridge.retire("entry")',
    1293: '\t\t_motion_bridge.retire("restore")',
    1311: '\t\t_motion_bridge.retire("restore")',
    1319: '\t_motion_bridge.retire("restore")',
    1335: '\t\t_motion_bridge.recover_previous()',
    1351: '\t_motion_bridge.recovery_installed()',
    1393: '\t_motion_bridge.retire("recall")',
    1462: '\t\t_motion_bridge.retire("chapter-hold")',
    1489: '\t\t\t_motion_bridge.retire("return")',
    1493: '\t_motion_bridge.visit(state, restored)',
    1867: '\tif input_kind == "fast":\n\t\t_motion_bridge.enter_fast()',
    2530: '\t_motion_bridge.retire("restore")',
    2550: '\t\t_motion_bridge.recover_previous(not _playing or (not previous.is_empty() and _state.get("kind") in ["line", "action", "choice"]))',
    2644: '\t\t\t\tvar motion_aya_ok := true',
    2646: '\t\t\t\tif not motion_stage_ok or not motion_06c_ok or not motion_aya_ok:\n\t\t\t\t\t_motion_bridge.reject_recovery()',
    2659: '\t\t_motion_bridge.recover_previous(not _playing)',
    2660: '\t_motion_bridge.recovery_installed()',
    2833: '\t\t\tvar motion_ticket := _motion_bridge.begin_reached_choice(target[ChoiceWalk.PRELUDE])',
    3089: '\t\t\t_motion_bridge.retire("restore")',
    3090: '\t\t\t\t_motion_bridge.recover_previous()',
    3094: '\t\t\t_motion_bridge.quick_started()',
    3332: '\t_motion_bridge.profile_status(not prepared.profile_invalid)',
    3584: '\t_motion_bridge.retire("title")',
    3832: '\t_motion_bridge.pause_story(paused)',
    4415: '\t_motion_bridge.retire("cinema")',
    4697: '\t_motion_bridge.enter_fast()',
}


def observe(n: int, line: bytes, eol: bytes) -> bytes:
    """Capture returned values. No short-circuiting the three stock rollback calls."""
    raw = line.rstrip(b"\r\n").decode("utf-8")
    op = raw.lstrip("\t")
    lead = raw[:len(raw) - len(op)]
    if n == 1294:
        expression = op.removeprefix("_navigation.finish_restore(").removesuffix(")")
        rows = ["var motion_chapter_ok: bool = " + expression,
                "if not motion_chapter_ok:", "\t_motion_bridge.recover_previous()",
                "_navigation.finish_restore(motion_chapter_ok)"]
    elif n == 1312:
        rows = ["var motion_read_ok: bool = " + op.removeprefix("return "),
                "if not motion_read_ok:", "\t_motion_bridge.recover_previous()", "return motion_read_ok"]
    elif n == 2834:
        rows = ["var motion_choice_ok: bool = " + op, "_motion_bridge.finish_reached_choice(motion_ticket, motion_choice_ok)"]
    elif n in (2643, 2644, 2646):
        prefix = {2643: "var motion_stage_ok: bool = ", 2644: "var motion_06c_ok: bool = ",
                  2646: "motion_aya_ok = "}[n]
        rows = [prefix + op]
    else:
        return line
    return b"".join((lead + row).encode("utf-8") + eol for row in rows)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def baseline() -> bytes:
    data = SOURCE.read_bytes()
    if digest(data) != SOURCE_SHA:
        raise ValueError("settings02 player.gd differs from the audited base")
    return data


def patched(original: bytes) -> bytes:
    lines = original.splitlines(keepends=True)
    if digest(original) != SOURCE_SHA or not all(0 < line <= len(lines) for line in AFTER):
        raise ValueError("base or anchor mismatch")
    output = bytearray()
    for n, line in enumerate(lines, 1):
        eol = b"\r\n" if line.endswith(b"\r\n") else b"\n"
        output.extend(observe(n, line, eol) if n in (1294, 1312, 2643, 2644, 2646, 2834) else line)
        if n in AFTER:
            output.extend(eol.join(x.encode("utf-8") for x in AFTER[n].split("\n")) + eol)
    return bytes(output)


def delta(original: bytes, candidate: bytes) -> str:
    return "".join(difflib.unified_diff(
        original.decode("utf-8").splitlines(True), candidate.decode("utf-8").splitlines(True),
        "settings02/formal/player.gd", "bridge/formal/player.gd", n=2,
    ))


def presentation_patch() -> bytes:
    """Pass only an explicit OT source from these two routed legacy commands."""
    base = PRESENTATION_BASE.read_bytes()
    if digest(base) != PRESENTATION_SHA:
        raise ValueError("settings02 presentation.gd differs from the audited base")
    rows = base.splitlines(keepends=True)
    for number, asset in ((1207, b"asset"), (1222, b"{}")):
        anchor = (b'\t\t\tvar result: Dictionary = await _stage.apply(command, args, '
                  + asset + b', _catalog, action.get("wait") == "complete")\n')
        if rows[number - 1] != anchor or base.count(anchor) != 1:
            raise ValueError(f"ambiguous legacy stage call at {number}")
        rows[number - 1] = anchor[:-2] + b", " + SOURCE_ARGUMENT + b")\n"
    return b"".join(rows)


TRIAL = TEMP / "performance/experiment05c"
PREVIOUS = "e8500a88a72ce9c528e4b8555c4d41dba8c5036c9d00383d5c226e37931d07dd"
MEASURED = "8f2a21715cdb2133b9464cf70288470d122638cbb69b14e417fb2abda85e67ca"
SITES = (602, 628, 2269, 2322)


def roll05c() -> bytes:
    """Apply precisely the four measured routes, with the original call as fallback."""
    previous = presentation_patch()
    if digest(previous) != PREVIOUS:
        raise ValueError("unexpected r09 stage")
    rows = previous.splitlines(keepends=True)
    for number, program in zip(SITES, (b"_opening_program", b"_inherited_program", b"program", b"program")):
        old = b"marker.scene,pin,flags,_catalog" if number < 1000 else b"line.scene, route.pin, flags, _catalog"
        args = b"marker.scene,pin,flags" if number < 1000 else b"line.scene,route.pin,flags"
        fallback = program + b".preflight_inherited(" + old + b")"
        target = (b"(_catalog.preflight_inherited(" + program + b", " + args
                  + b") if _catalog is Catalog else " + fallback + b")")
        if rows[number-1].count(fallback) != 1:
            raise ValueError(f"preflight site changed at {number}")
        rows[number-1] = rows[number-1].replace(fallback, target)
    output = b"".join(rows)
    if digest(output) != MEASURED:
        raise ValueError("05c measured stage hash mismatch")
    return output


def main() -> None:
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--create", action="store_true", help="create missing candidates, never overwrite")
    args.add_argument("--upgrade-r02", action="store_true", help="replace only the exact archived r02 candidate")
    args.add_argument("--diff", action="store_true", help="write the review diff under I/bridge")
    args.add_argument("--apply-05c", action="store_true", help="update only the exact archived r09 presentation")
    options = args.parse_args()
    original = baseline()
    expected = patched(original)
    if options.create and not TARGET.exists():
        TARGET.parent.mkdir(parents=True, exist_ok=True)
        with TARGET.open("xb") as stream:
            stream.write(expected)
    if options.upgrade_r02 and TARGET.read_bytes() != expected:
        archived = (HERE / "archive/r02/project/formal/player.gd").read_bytes()
        if (digest(archived) != "14459339c36ba68e293dfeb370d4087dbc00f7e22fe387ed2f5f6a48d17a5850"
                or archived != TARGET.read_bytes() or (HERE / "seals/r03.json").exists()):
            raise ValueError("only the exact archived, superseded player may be replaced")
        TARGET.write_bytes(expected)
    if expected != TARGET.read_bytes():
        raise ValueError("existing candidate differs from exact insertions")
    stage = roll05c()
    if options.apply_05c and stage != PRESENTATION.read_bytes():
        archive = HERE / "archive/r09/project"
        if (HERE.drive.upper() != "X:" or (HERE / "seals/r10.json").exists()
                or digest(PRESENTATION.read_bytes()) != PREVIOUS
                or (archive / "formal/presentation.gd").read_bytes() != PRESENTATION.read_bytes()
                or stage != (TRIAL / "project/formal/presentation.gd").read_bytes()):
            raise ValueError("05c requires exact archive, production predecessor and measured candidate")
        PRESENTATION.write_bytes(stage)
    if options.create and not PRESENTATION.exists():
        with PRESENTATION.open("xb") as stream:
            stream.write(stage)
    if stage != PRESENTATION.read_bytes():
        raise ValueError("unexpected changes in presentation.gd")
    print("presentation.gd", digest(stage))
    if options.diff:
        path = TEMP / "bridge" / "player.diff"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(delta(original, expected).encode("utf-8"))
    print(f"{len(AFTER)} insertion sites, six observed results, {len(expected) - len(original)} net new bytes")
    print("player.gd", digest(expected))
    print("bridge.gd", digest(BRIDGE.read_bytes()))


if __name__ == "__main__":
    main()
