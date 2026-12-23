"""Read existing evidence without launching Godot or trusting labels as paths."""
from __future__ import annotations

import copy
import json
import re
from collections import Counter
from pathlib import Path, PureWindowsPath

import gate
from desktop import HERE, ROOT
from wingcheck import CURRENT_PROFILE, child, digest, local, pairs, sha


def read_json(data: bytes):
    def invalid(_):
        raise ValueError("Non-standard JSON number")
    return json.loads(data, object_pairs_hook=pairs, parse_constant=invalid)


def label_folder(root: Path, label: str) -> Path:
    if (not label or PureWindowsPath(label).name != label or label.endswith((" ", "."))
            or re.search(r'[<>:"/\\|?*\x00-\x1f]', label)
            or re.fullmatch(r"(?i:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?", label)):
        raise ValueError("Unsafe terminal folder")
    return child(root, label)


def verify(args: dict, result: dict):
    profile = local(args["profile"], CURRENT_PROFILE)
    raw_profile = profile.read_bytes()
    data = read_json(raw_profile)
    if data["schema"] != "wingless-checks/1":
        raise ValueError("Unknown release profile")
    expected = data["delta"]["pck"]
    source = args["core"] or data.get("core")
    if not source:
        raise ValueError("Specify --core or configure core in the release profile")
    core_path = local(source, HERE)
    root = local(args["runs"], core_path.parent.parent)
    if root == ROOT or not root.is_dir():
        raise ValueError("Expected a folder of terminal receipts")
    raw_core = core_path.read_bytes()
    core = read_json(raw_core)
    terminals, hashes = {}, {}
    labels = set()
    results = core.get("results") if type(core) is dict else None
    if type(results) is dict:
        for label, row in results.items():
            case = row.get("case") if type(row) is dict else None
            if type(case) is not str or case not in gate.REQUIRED:
                continue
            if label.casefold() in labels:
                raise ValueError("Two labels share a Windows path")
            labels.add(label.casefold())
            path = child(label_folder(root, label), "terminal.json")
            raw_terminal = path.read_bytes()
            hashes[label] = sha(raw_terminal)
            terminals[label] = read_json(raw_terminal)
    result.update(profile=sha(raw_profile), core_path=core_path.relative_to(ROOT).as_posix(),
                  core_sha256=sha(raw_core), terminals=hashes, required=list(gate.REQUIRED))
    if args["pck"]:
        if digest(local(args["pck"], HERE)) != expected:
            result["problems"].append({"rule": "receipt.pack", "location": "candidate"})
    ok = gate.accept(core, terminals, expected)
    result["counts"].update(pck=expected, bound_terminals=len(terminals),
                            accepted=ok and not result["problems"])
    if not ok:
        result["problems"].append({"rule": "receipt.accept", "location": core_path.name})


def terminal_contract(result: dict):
    sample = read_json((HERE / "sample.json").read_bytes())
    core, terms, expected = sample["core"], sample["terminals"], sample["expected"]
    keys = set(gate._TERMINAL_FIELDS) | {"case", "pck", "desktop_name"}
    if ({t["case"] for t in terms.values()} != gate.REQUIRED.keys()
            or not gate.accept(core, terms, expected)):
        raise ValueError("Required terminal fixtures do not match the cases")
    counts = Counter()
    for label, terminal in terms.items():
        if set(terminal) != keys:
            raise ValueError("Terminal contract and representative fixture diverged")
        for field in sorted(keys):
            for operation in ("missing", "invalid"):
                altered = terminal.copy()
                original = altered.pop(field)
                if operation == "invalid":
                    # A required explicit null is distinct from omission, false or zero.
                    altered[field] = False if original is None else None
                if gate.accept(core, {**terms, label: altered}, expected) is not False:
                    result["problems"].append({"rule": "receipt.terminal_" + operation,
                                               "location": label + "/" + field})
                counts[operation] += 1
                counts["explicit_null"] += int(original is None)
    result["counts"]["terminal_contract"] = {"fields": len(keys), "cases": len(terms), **counts}


def test(result: dict):
    import vectors
    terminal_contract(result)
    probes = vectors.suite(HERE)
    groups = Counter()
    wrong = false_accept = changed = 0
    for position, (group, values, want) in enumerate(probes):
        groups[group] += 1
        sample = copy.deepcopy(values)
        got = gate.accept(*sample)
        if got is not want:
            wrong += 1
            false_accept += int(got is True)
            result["problems"].append({"rule": "receipt.verdict", "location": f"{group}/{position}"})
        if json.dumps(values, sort_keys=True) != json.dumps(sample, sort_keys=True):
            changed += 1
    if len(probes) != 493 or set(groups) != set(range(1, 17)) or changed:
        result["problems"].append({"rule": "receipt.suite", "location": "vectors"})
    for label in ("../escape", "..", "", ".", "x/y", "x\\y", "X:other", "NUL.txt", "unsafe "):
        try:
            label_folder(HERE, label)
        except ValueError:
            continue
        result["problems"].append({"rule": "receipt.path", "location": label})
    result["counts"].update(cases=len(probes), groups=dict(groups), wrong=wrong,
                            false_accept=false_accept, changed=changed, sample=digest(HERE / "sample.json"))
