"""Compile the ScSkip correction against the frozen OT chapter r01 data."""

import argparse
from pathlib import Path
import sys
from tempfile import TemporaryDirectory


HERE = Path(__file__).resolve().parent
R01 = HERE.with_name("OT首章原作编译-r01")
DATA = R01 / "候选数据"
REVIEW = "工程记录/2026-11-28_对于OT首章原作编译r01的独立审查.md"
CONTRACT = "chapter-contract.json"
R01_VERSION_SHA = "793246d10a5273e6df80f039682784b031c59f3d5a68302f60a64984a6e87f5b"
R01_REVIEW_SHA = "311ba7a0cda994d6561a8a9137afd17a8d02b1c916d7d10c98a12558c1ed7d43"

sys.path.insert(0, str(R01))
from compile_chapter import ROOT, file_digest, pin, read_json, require, write_json


def resolve_case(cases, key, start, stop, changes):
    case = cases[key]
    require(case["start"] == start and case["stop_before"] == stop and case["changed"] == changes,
            f"Original VM receipt differs for {key}")
    return case


def revise_entry(contract, observation):
    entry = contract["host_requirements"]["entry_state"]
    incoming, request, returned = entry["windows"]
    require(incoming["zero_target"] == 492 and request["resume_pc"] == 396 and
            returned["after_ScSkip"]["otherwise"] == 492, "ScSkip r01 contract does not match the reviewed defect")
    cases = {row["id"]: row for row in observation["cases"]}
    not_taken = resolve_case(cases, "skip_gate_not_taken", 104, 504, {"G786": 0})
    request_case = resolve_case(cases, "scskip_request", 104, 368, {"G912[1]": 37})
    ordinary = resolve_case(cases, "child_returns_to_body", 396, 504, {})
    outer_return = resolve_case(cases, "child_returns_to_outer_caller", 396, 420, {})
    handoff = resolve_case(cases, "child_returns_to_scene_handoff", 396, 6008, {})
    require(not_taken["original_pcs"][-3:] == [296, 492, 504] and
            ordinary["original_pcs"][-3:] == [464, 484, 504], "Original zero-branch jump drift")
    require(ordinary["before"]["G786"] != 0 and ordinary["before"] == ordinary["after"],
            "Ordinary ScSkip return must preserve live words")
    require(request_case["after"]["G912[1]"] == request_case["before"]["G370"] and
            request_case["after"]["G912[0]"] == request_case["before"]["G912[0]"],
            "Original ScSkip request no longer stores G370 in its own slot")
    incoming["on_zero_write"] = {"pc": 492, "global": 786, "value": 0, "continue_pc": 504}
    returned.update({
        "through": 484,
        "after_ScSkip": {"G910_nonzero": outer_return["stop_before"],
                         "G910_zero_and_G912_0_nonzero": handoff["stop_before"],
                         "otherwise": ordinary["stop_before"]},
        "returned_branch_tests": {"G910_read_pc": 396, "G910_branch_pc": 408,
                                  "G912_0_read_pc": 452, "G912_0_branch_pc": 464,
                                  "nonzero_handoff_jump_pc": 476, "zero_resume_jump_pc": 484},
        "preserve_G786_on_return": True,
    })
    entry["positions"] = sorted(set(entry["positions"]) | {408, 436, 452, 464, 484})
    entry["scskip_original_receipt"] = "../original-scskip-receipt.json"
    positions = {row["pc"]: row for row in contract["positions"]}
    positions[492]["when"] = {"entry_gate_pc": 296, "equals": 0}
    for pc, role in {
        408: "G910 branch to +424 or +420 RET",
        436: "resolve G912[0] storage address",
        452: "read G912[0]",
        464: "G912[0] branch to +484 or +476",
        484: "continue at +504 with G786 unchanged",
    }.items():
        require(pc not in positions, f"Unexpected duplicate original position {pc}")
        positions[pc] = {"pc": pc, "installed_status": "required", "host_requirement": "entry_state",
                         "original_role": role}
    contract["positions"] = [positions[pc] for pc in sorted(positions)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="New output directory within this work package")
    args = parser.parse_args()
    out = args.directory.resolve()
    require(out.is_relative_to(HERE) and not out.exists(), "Output must be new and inside the work package")

    previous = DATA / "version.json"
    prior_pin = pin(previous, R01_VERSION_SHA)
    receipt_path = HERE / "original-scskip-receipt.json"
    version = read_json(previous)
    for dependency in version["pins"].values():
        pin(ROOT / dependency["file"], dependency["sha256"])
    prior_outputs = {name: pin(DATA / name, sha) for name, sha in version["outputs"].items()}
    contract = read_json(DATA / CONTRACT)
    before = read_json(DATA / CONTRACT)
    revise_entry(contract, read_json(receipt_path))
    require(all(contract[k] == before[k] for k in before if k not in {"host_requirements", "positions"}) and
            all(contract["host_requirements"][k] == before["host_requirements"][k]
                for k in before["host_requirements"] if k != "entry_state"),
            "r02 changes extended beyond the reviewed entry contract")

    with TemporaryDirectory(prefix=".compile-", dir=HERE) as temp:
        stage = Path(temp) / "data"
        stage.mkdir()
        write_json(stage / CONTRACT, contract)
        write_json(stage / "version.json", {
            "version": "ot-chapter01-compile-r02",
            "pins": {"r01_manifest": prior_pin, "r01_contract": prior_outputs[CONTRACT],
                     "r01_review": pin(ROOT / REVIEW, R01_REVIEW_SHA),
                     "compiler": pin(Path(__file__).resolve()),
                     "scskip_verifier": pin(HERE / "verify_scskip.py"),
                     "scskip_original_receipt": pin(receipt_path),
                     "r01_godot_consumption": pin(R01 / "godot-consumption-receipt.json")},
            "runtime_data_root": DATA.relative_to(ROOT).as_posix(),
            "inherited_runtime_files": {name: entry for name, entry in prior_outputs.items() if name != CONTRACT},
            "outputs": {CONTRACT: file_digest(stage / CONTRACT)},
            "requires_host_review_before_integration": True,
        })
        stage.rename(out)
    print(f"r02: ScSkip original entry contract corrected; {len(contract['positions'])} original PCs; "
          f"{len(prior_outputs) - 1} runtime data files retained by reference.")


if __name__ == "__main__":
    main()
