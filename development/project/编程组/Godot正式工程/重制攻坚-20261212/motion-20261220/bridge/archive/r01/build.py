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
SOURCE_SHA = "fbd8c1eb9c9a5743b03858ace22c961d9433a59a31c57be92652af557ce2b9e9"
# Each entry inserts after the original line, never replacing a line or changing its order.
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
    1319: '\t_motion_bridge.retire("restore")',
    1335: '\t\t_motion_bridge.recover_previous()',
    1393: '\t_motion_bridge.retire("recall")',
    1462: '\t\t_motion_bridge.retire("chapter-hold")',
    1489: '\t\t\t_motion_bridge.retire("return")',
    1493: '\t_motion_bridge.visit(state, restored)',
    1867: '\tif input_kind == "fast":\n\t\t_motion_bridge.enter_fast()',
    2530: '\t_motion_bridge.retire("restore")',
    2550: '\t\t_motion_bridge.recover_previous()',
    2659: '\t\t_motion_bridge.recover_previous()',
    3332: '\t_motion_bridge.profile_status(not prepared.profile_invalid)',
    3584: '\t_motion_bridge.retire("title")',
    3832: '\t_motion_bridge.pause_story(paused)',
    4415: '\t_motion_bridge.retire("cinema")',
    4697: '\t_motion_bridge.enter_fast()',
}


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
        output.extend(line)
        if n in AFTER:
            eol = b"\r\n" if line.endswith(b"\r\n") else b"\n"
            output.extend(eol.join(x.encode("utf-8") for x in AFTER[n].split("\n")) + eol)
    return bytes(output)


def delta(original: bytes, candidate: bytes) -> str:
    return "".join(difflib.unified_diff(
        original.decode("utf-8").splitlines(True), candidate.decode("utf-8").splitlines(True),
        "settings02/formal/player.gd", "bridge/formal/player.gd", n=2,
    ))


def main() -> None:
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--create", action="store_true", help="create missing player candidate, never overwrite")
    args.add_argument("--diff", action="store_true", help="write the review diff under I/bridge")
    options = args.parse_args()
    original = baseline()
    expected = patched(original)
    if options.create and not TARGET.exists():
        TARGET.parent.mkdir(parents=True, exist_ok=True)
        with TARGET.open("xb") as stream:
            stream.write(expected)
    if expected != TARGET.read_bytes():
        raise ValueError("existing candidate differs from exact insertions")
    if options.diff:
        path = TEMP / "bridge" / "player.diff"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(delta(original, expected).encode("utf-8"))
    print(f"{len(AFTER)} insertion sites, {len(expected) - len(original)} inserted bytes")
    print("player.gd", digest(expected))
    print("bridge.gd", digest(BRIDGE.read_bytes()))


if __name__ == "__main__":
    main()
