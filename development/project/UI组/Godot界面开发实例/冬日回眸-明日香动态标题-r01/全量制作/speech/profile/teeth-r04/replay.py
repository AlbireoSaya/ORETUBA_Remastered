"""Reproduce the 23 approved lower-edge edits or restore the input exactly."""
import argparse
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNTIME = HERE.parents[1] / "project/motion/faces/speech.json"
OLD = "3b65005257f644c800a20e35b9073d14599592960b37f765078fefc3b0b94535"
NEW = "319a763fff7efff4d05cbeb9953e274ea0f872c1e87cd22050a77b04e0a8f857"
PATCH = "d7f8112c377ce4f286da806cb550960723feb6e6b1cb9cc5fe9cf899b4d393fa"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def transform(original):
    raw = (HERE / "changes.json").read_bytes()
    require(sha(raw) == PATCH, "Unexpected patch")
    change = json.loads(raw)
    require((change["source"], change["target"]) == (OLD, NEW), "Version pair mismatch")
    before = sha(original)
    require(before in (OLD, NEW), "The supplied table is neither signed input")
    after, frm, to = (NEW, "before", "after") if before == OLD else (OLD, "after", "before")
    table = json.loads(original)
    edits = change["rows"]
    targets = {r["id"] for r in edits}
    require(len(table) == 1663 and len(targets) == len(edits) == 23, "Item count")
    require(not any(p.get("donor") in targets for p in table.values()), "Unexpected donor dependency")
    for r in edits:
        key, a, b = r["id"], r["start"], r["end_exclusive"]
        p = table[key]
        line = p["lower"]
        require(p["kind"] == "teeth" and "split" not in p and r["field"] == "lower", key)
        require(0 < a < b < len(line) and b - a == len(r[to]) and line[a:b] == r[frm], key)
        line[a:b] = r[to]
        require(all(u <= v for u, v in zip(p["upper"], line, strict=True)), key)
    result = (json.dumps(table, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode()
    require(sha(result) == after, "Reconstructed table digest mismatch")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", type=Path, default=RUNTIME)
    parser.add_argument("--compare", type=Path, help="Existing table expected after the change")
    parser.add_argument("--new", type=Path, help="Optional new temporary output, never overwrite")
    args = parser.parse_args()
    initial = args.input.read_bytes()
    changed = transform(initial)
    require(transform(changed) == initial, "Round trip mismatch")
    if args.compare:
        require(args.compare.read_bytes() == changed, "Comparison mismatch")
    if args.new:
        file = args.new.resolve()
        require(file != RUNTIME.resolve() and file.suffix == ".json", "Choose a new temporary JSON file")
        with file.open("xb") as f:
            f.write(changed)
    print(sha(initial), "->", sha(changed), "roundtrip=exact rows=1663 changed=23 donor_consumers=0")


if __name__ == "__main__":
    main()
