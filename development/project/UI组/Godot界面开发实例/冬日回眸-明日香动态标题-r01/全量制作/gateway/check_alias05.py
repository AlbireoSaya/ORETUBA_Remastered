"""Check the search supplement against frozen UI-05 and the private runner's record."""
import argparse
import json

from check_ui05 import CASES, CATALOG, COLUMNS, HERE, PHASE, digest, read, require, run

CANDIDATE = "8fa832d5cbce9fcd248abfebc0a2a3826dd838d93dbc951a5eb9285ec300c355"
SCRIPT = "61174c9884a39c71790bc13eeb956ca0b835b0dbbce871a618ceac7c2fb6be8d"
UI = "b5b95c3e2d0aab945ad91fa32d2c79d3b81059ca2864c8bc70d7e73b5d364efb"


def verify(label):
    interface = read(HERE / "freeze-ui05.json", UI)
    require(digest(HERE / "alias05.gd") == SCRIPT, "search probe version")
    folder = PHASE / "phase03-search"
    base = read(PHASE / "phase03/index.json", COLUMNS)
    trial = read(folder / "index.json", CANDIDATE)
    record = read(folder / "delta.json", "3196447e82f0c19df3ced7ce7dd42fbdb1446b1fe1523d74c55b625381f53978")
    require(base["portraits"] == trial["portraits"] and len(base["cg"]) == len(trial["cg"]) == 242, "scope")
    added = {}
    for old, new in zip(base["cg"], trial["cg"]):
        if new != old:
            require({**old, "aliases": new["aliases"]} == new and
                    set(old["aliases"]) < set(new["aliases"]), new["id"])
            added[new["id"]] = sorted(set(new["aliases"]) - set(old["aliases"]))
    require(added == record["added"] == {"cg:ai_37": ["LR2001", "巴尼D"],
                                           "cg:ai_39": ["巴尼D"], "cg:asu62": ["巴尼D"]}, added)
    probe, files = run(label, {**interface["overlay"], CATALOG: CANDIDATE})
    test = probe["details"]["alias05"]
    require(test["ok"] and not test["failures"] and "alias05" in probe["details"]["cases"], "keyboard input")
    expected = {}
    for key in ("LR2001", "ＬＲ２００１", "巴尼D", "巴尼Ｄ", "LR2001 巴尼Ｄ", "ＬＲ２００１ 巴尼D"):
        expected[key] = [row["id"] for row in trial["cg"] if set(key.split()) <= set(row["aliases"])]
    require(test["matches"] == expected and list(map(len, expected.values())) == [3, 3, 7, 7, 2, 2], expected)
    require(read(CASES / label / "actual.json")["composition"] == files["combined.json"], "composition")
    return {"version": "UI-05-search", "case": label, "ui": UI, "catalog": CANDIDATE, "previous": COLUMNS,
            "delta": digest(folder / "delta.json"), "probe": SCRIPT, "check": digest(HERE / "check_alias05.py"),
            "added": added, "matches": expected, "evidence": files}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", help="name of completed private run to record once")
    args = parser.parse_args()
    path = HERE / "freeze-ui05-search.json"
    if args.freeze:
        require(args.freeze.isalnum(), "case name")
        receipt = verify(args.freeze)
        with path.open("x", encoding="utf8", newline="\n") as handle:
            handle.write(json.dumps(receipt, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    receipt = read(path)
    require(receipt == verify(receipt["case"]), "search verification changed")
    print(receipt["version"], digest(path), receipt["case"], {k: len(v) for k, v in receipt["matches"].items()})
