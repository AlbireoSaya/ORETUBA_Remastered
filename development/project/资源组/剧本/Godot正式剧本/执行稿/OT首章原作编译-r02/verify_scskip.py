"""Run the original OT x86 parent around ScSkip request and return."""

import argparse
import hashlib
import json
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
ORIGINAL = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114")
PROBE = ORIGINAL / "sol-3148-ot-multistage-scene-change/probe_scene.py"


def globals_at(guest):
    return {**{f"G{i}": guest.global_read(i) for i in (369, 370, 786, 864, 905, 910)},
            "G912[0]": guest.global_read(912), "G912[1]": guest.r(guest.addresses[912] + 4)}


def run(v, name, start, destination, initial, expected, route, expected_sp_delta=0):
    guest = v.Guest("s01_01a.sob", g905=initial.get("G905", 0))
    for flag, value in initial.items():
        if flag == "G912[1]":
            guest.w(guest.addresses[912] + 4, value)
        elif flag == "G912[0]":
            guest.global_write(912, value)
        else:
            guest.global_write(int(flag[1:]), value)
    before = globals_at(guest)
    path = []

    def record(_uc, _address, _size, _user):
        pc = guest.r(v.CTX + 8) - v.CALLER
        if 0 <= pc < guest.ci["ss"]:
            path.append(pc)

    guest.u.hook_add(guest.hook_type, record, begin=0x433675, end=0x433675)
    guest.w(v.CTX + 8, v.CALLER + start)
    guest.w(v.CTX + 12, v.STACK)
    guest.w(v.CTX + 16, 0x31415926)
    result = guest.step(destination)
    assert result["terminal"] == destination and result["sp_delta"] == expected_sp_delta, (name, result, path)
    after = globals_at(guest)
    changed = {key: value for key, value in after.items() if value != before[key]}
    assert changed == expected and path[-len(route):] == route, (name, changed, path)
    return {"id": name, "start": start, "stop_before": destination, "original_pcs": path,
            "before": before, "after": after, "changed": changed, "sob_sha256": guest.ci["hash"],
            "sp_delta_at_stop": result["sp_delta"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    if not output.is_relative_to(HERE) or output.exists():
        raise ValueError("Write a new receipt in this package")
    sys.path.insert(0, str(PROBE.parent))
    import probe_scene as v

    initial = {"G786": 19, "G369": 0, "G370": 37, "G864": 2, "G912[1]": 11, "G910": 0, "G912[0]": 0}
    rows = [
        run(v, "skip_gate_not_taken", 104, 504, initial, {"G786": 0},
            [280, 296, 492, 504]),
        run(v, "scskip_request", 104, 368, {**initial, "G905": 1}, {"G912[1]": 37},
            [296, 308, 320, 336, 348, 360, 368], expected_sp_delta=4),
        run(v, "child_returns_to_body", 396, 504, initial, {},
            [396, 408, 424, 436, 452, 464, 484, 504]),
        run(v, "child_returns_to_outer_caller", 396, 420, {**initial, "G910": 1}, {},
            [396, 408, 420]),
        run(v, "child_returns_to_scene_handoff", 396, 6008, {**initial, "G912[0]": 1}, {},
            [396, 408, 424, 436, 452, 464, 476, 6008]),
    ]
    result = {
        "scope": "Original x86 interpreter and original SOB bytes. Request stops before H0; return cases start at +396 with stamped child-result words. No game, device, child UI or RET target playback.",
        "probe_sha256": hashlib.sha256(PROBE.read_bytes()).hexdigest(),
        "cases": rows,
    }
    with output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
