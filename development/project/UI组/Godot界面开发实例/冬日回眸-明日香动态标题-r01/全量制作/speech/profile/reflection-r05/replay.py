"""Rebuild a signed input, the 23 tooth-edge changes, or the 20 highlight changes."""
from pathlib import Path
from importlib.util import spec_from_file_location, module_from_spec
from argparse import ArgumentParser
import json

HERE = Path(__file__).resolve().parent
TEETH = HERE.parent / "teeth-r04/replay.py"
if not TEETH.is_file():
    # In the temporary audit directory, load the very same engineering helper.
    ROOT = next(p for p in HERE.parents if (p / "Galgame.md").is_file())
    TEETH = ROOT / "工程/我们没有翅膀——格雷塔迦露德与柳木原/UI组/Godot界面开发实例/冬日回眸-明日香动态标题-r01/全量制作/speech/profile/teeth-r04/replay.py"
spec = spec_from_file_location("teeth_replay", TEETH)
teeth = module_from_spec(spec)
spec.loader.exec_module(teeth)
sha, require = teeth.sha, teeth.require
PATCH = "d6bc9886e2e33e39a45bb6257c79189f005f40b26ce9d58c6f063ac233309a2c"
COMBINED = "31a7a08f96af7a4be06283b7e847b1c2f93451a2d89eedc48a34b5327eb487a0"
VERSIONS = {"original": teeth.OLD, "teeth": teeth.NEW, "combined": COMBINED}


def apply_carry(raw):
    forward = sha(raw) == teeth.NEW
    require(forward or sha(raw) == COMBINED, "Unexpected carry input")
    patch = (HERE / "carry.json").read_bytes()
    require(sha(patch) == PATCH, "Unexpected carry patch")
    patch = json.loads(patch)
    require((patch["source"], patch["target"]) == (teeth.NEW, COMBINED), "Version pair mismatch")
    table = json.loads(raw)
    edits = patch["carry"]
    consumers = {i for i, r in table.items() if r.get("donor") in edits}
    require(len(table) == 1663 and len(edits) == 20, "Item count")
    require(len(consumers) == 16 and consumers == set(patch["consumers"]), "Donor inputs")
    for key, value in edits.items():
        row = table[key]
        require(row["kind"] == "cavity" and 0 < value < row["x"][1] - row["x"][0], key)
        require(row["safe"][1] - max(row["lower"]) - value >= .99, key)
        if forward:
            require("carry" not in row, key)
            row["carry"] = value
        else:
            require(row.pop("carry") == value, key)
    output = (json.dumps(table, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode()
    require(sha(output) == (COMBINED if forward else teeth.NEW), "Result digest")
    return output


def rebuild(data, target):
    require(sha(data) in VERSIONS.values() and target in VERSIONS.values(), "Unknown input")
    if sha(data) == teeth.OLD:
        data = teeth.transform(data)
    elif sha(data) == COMBINED:
        data = apply_carry(data)
    require(sha(data) == teeth.NEW, "Tooth baseline")
    if target == teeth.OLD:
        data = teeth.transform(data)
    elif target == COMBINED:
        data = apply_carry(data)
    require(sha(data) == target, "Target digest")
    return data


def main():
    ap = ArgumentParser(description=__doc__)
    ap.add_argument("input", type=Path, nargs="?", default=teeth.RUNTIME)
    ap.add_argument("--to", required=True, choices=VERSIONS)
    ap.add_argument("--compare", type=Path, help="Check an existing candidate byte for byte")
    ap.add_argument("--new", type=Path, help="Write a new temporary JSON file without replacing anything")
    args = ap.parse_args()
    original = args.input.read_bytes()
    result = rebuild(original, VERSIONS[args.to])
    require(rebuild(result, sha(original)) == original, "Round trip failed")
    if args.compare:
        require(args.compare.read_bytes() == result, "Comparison failed")
    if args.new:
        out = args.new.resolve()
        require(out != teeth.RUNTIME.resolve() and out.suffix == ".json", "Choose an unused temporary JSON name")
        with out.open("xb") as stream:
            stream.write(result)
    print(sha(original), "->", sha(result), "roundtrip=exact")


if __name__ == "__main__":
    main()
