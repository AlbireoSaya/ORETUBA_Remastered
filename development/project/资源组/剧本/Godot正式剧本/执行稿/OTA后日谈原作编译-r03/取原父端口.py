"""Read the four original 24_5b staff-parent outcomes using the existing offline ports."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
EVIDENCE = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114/ota-3220-gallery")
PROOF = HERE / "原职员表父端口.json"
PE_SHA = "92fce0231fcbceeb00d13544dcea6c7ac2a1d66c1819d7a6216edf3cfb3d25f5"
INNER_SHA = "1f126680560768f5532f45fb2cac732145e8e16de1aa33773a52296f62f55ad8"


def stamp(path):
    return {"path": path.as_posix(), "sha256": sha256(path.read_bytes()).hexdigest()}


def outcomes():
    sys.path.insert(0, str(EVIDENCE))
    from original_staff_calls import StaffParent, keyboard
    from native_system_routes import PE_SHA as actual_pe

    assert actual_pe == PE_SHA
    inner = stamp(EVIDENCE / "original-staff-ports-r01.json")
    assert inner["sha256"] == INNER_SHA
    cases = {}
    for mode in ("natural", "first_input", "missing", "start_error"):
        runner = StaffParent(mode)
        outcome = runner.observe_parent()
        assert outcome["parent_steps"][-3:] == [10561, 10569, 10581]
        cases[mode] = outcome | {"inner_ports": runner.port_trace}
    failed = cases["start_error"]
    assert failed["frames"] == [
        {"g0_26": 0, "ax": 1, "source_finished": False},
        {"g0_26": 1, "ax": 0, "source_finished": True},
    ]
    assert [(item["port"], item["result"] == 0) for item in failed["inner_ports"]
            if item["port"] in ("load", "start", "status", "close")] == [("load", False), ("start", True)]
    keyboard_proof = keyboard()
    assert [entry["return"] for entry in keyboard_proof["controlled_bitmap_edges"]] == [0, 1, 0, 0, 0, 0]
    return {
        "source": "OTA", "scene": "24_5b", "parent_tob_file_offset": 10467,
        "pe_sha256": PE_SHA, "source_port_scope": "original x86 instructions with controlled render/audio/I/O ports",
        "cases": cases, "keyboard": keyboard_proof,
        "dependencies": [stamp(EVIDENCE / name) for name in ("original_staff_calls.py", "original_staff_ports.py")] + [inner],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    data = (json.dumps(outcomes(), ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if args.verify:
        assert PROOF.read_bytes() == data
    else:
        with PROOF.open("xb") as handle:
            handle.write(data)
    print(sha256(data).hexdigest())


if __name__ == "__main__":
    main()
