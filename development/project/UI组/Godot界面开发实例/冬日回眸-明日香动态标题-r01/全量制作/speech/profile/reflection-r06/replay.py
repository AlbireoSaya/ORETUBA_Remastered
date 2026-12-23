"""Rebuild all signed speech variants in memory, including native highlights."""
from argparse import ArgumentParser
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import json

HERE = Path(__file__).resolve().parent
source = HERE.parent / "reflection-r05/replay.py"
spec = spec_from_file_location("reflection_prior", source)
prior = module_from_spec(spec)
spec.loader.exec_module(prior)
sha, require = prior.sha, prior.require
PALE = "6ae823a76f4e8e06279232f1e2c3d8f1bdfbecbe78d7bc684d621c6a52288eae"
FOUR = {"portrait:extra_asu_041_v350": 8, "portrait:extra_asu_045_v368": 8,
        "portrait:extra_mis_031_v1374": 9, "portrait:extra_mis_030_v276": 9}
VERSIONS = dict(prior.VERSIONS, pale=PALE)


def step(original, before, after, carry, consumer_count):
    initial = sha(original)
    require(initial in (before, after), "Unsupported input")
    forward = initial == before
    table = json.loads(original)
    require(len(table) == 1663 and sum(r.get("donor") in carry for r in table.values()) == consumer_count,
            "Item count or references have changed")
    for key, value in carry.items():
        row = table[key]
        require(row["kind"] == "cavity" and 0 < value < row["x"][1] - row["x"][0], key)
        require(row["safe"][1] - max(row["lower"]) - value >= 1, key)
        if forward:
            require("carry" not in row, key)
            row["carry"] = value
        else:
            require(row.pop("carry") == value, key)
    new = (json.dumps(table, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode()
    require(sha(new) == (after if forward else before), "Output digest mismatch")
    return new


def apply_pale(data):
    return step(data, prior.COMBINED, PALE, FOUR, 0)


def rebuild(data, target):
    require(sha(data) in VERSIONS.values() and target in VERSIONS.values(), "Unknown version")
    if sha(data) == PALE:
        data = apply_pale(data)
    baseline = prior.rebuild(data, prior.COMBINED)
    return apply_pale(baseline) if target == PALE else prior.rebuild(baseline, target)


def run(fn, versions):
    ap = ArgumentParser(description=__doc__)
    runtime = prior.teeth.RUNTIME
    ap.add_argument("input", nargs="?", type=Path, default=runtime)
    ap.add_argument("--to", required=True, choices=versions)
    ap.add_argument("--compare", type=Path, help="Check exact output against an existing file")
    ap.add_argument("--new", type=Path, help="Optionally emit a new temporary table")
    args = ap.parse_args()
    original = args.input.read_bytes()
    result = fn(original, versions[args.to])
    require(fn(result, sha(original)) == original, "Round trip failed")
    if args.compare:
        require(args.compare.read_bytes() == result, "Expected table mismatch")
    if args.new:
        out = args.new.resolve()
        require(out != runtime.resolve() and out.suffix == ".json", "Use a new temporary path")
        with out.open("xb") as stream:
            stream.write(result)
    print(sha(original), "->", sha(result), "roundtrip=exact")


if __name__ == "__main__":
    run(rebuild, VERSIONS)
