"""Check the HIY menu delta, the listen-01 files and optionally one private run."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
U = HERE.parents[1]
S = U.parent.parent
ROOT = next(p for p in S.parents if (p / "Galgame.md").is_file())
TEMP = ROOT / "临时/Wingless-FullMotion-20261219"
RUNS = TEMP / "speech/release"
MENU = "motion/gateway/catalogue.gd"
SLOT = "motion/actors/slot.gd"
INDEX = "motion/catalog/index.json"
TEST = "inspection/menu/menu_probe.gd"
# Compare the three disputed poses against independent same-outfit reference rows.
REFERENCE = {"hiy_c14x": "hiy_c03x", "hiy_c15x": "hiy_c01x", "hiy_e14x": "hiy_e10x"}


def need(value, message):
    if not value:
        raise ValueError(message)


def read(p):
    return json.loads(p.read_bytes())


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def pin(p, digest):
    need(sha(p) == digest, f"unexpected bytes in {p}")
    return digest


def sources(parse):
    old = U / "gateway/freeze.json"
    baseline = S / "证据/全量制作/冻结清单.sha256"
    pin(old, "0aec93e281f15e7b51783fbf9219c25f67f0442758f5afbdd51dfbe69c6cd3de")
    listen = read(old)
    pin(baseline, listen["base"])
    originals = {line[74:]: line[:64] for line in baseline.read_text("utf8").splitlines()
                 if line[66:].startswith("project/")}
    for file in (MENU, INDEX):
        pin(S / "project" / file, originals[file])
    pin(old.parent / "check.py", listen["checks"]["check.py"])
    layer = U / "project"
    actual = {p.relative_to(layer).as_posix(): sha(p)
              for p in (layer / "motion/gateway").rglob("*") if p.is_file()}
    need(set(actual) - set(listen["project"]) == {MENU}, "gateway delta must be catalogue.gd only")
    for key, digest in listen["project"].items():
        need(actual.get(key) == digest, f"listen-01 changed {key}")
    pin(layer / MENU, "0d659045e5d28072557fb4d59316b5eb7fc9bb5ba6498552e811506e6fcb335e")
    pin(layer / SLOT, "4fd365caeedfdeabddbb962622d7f2feb58ab4375499d3a1a6a8e7b52fe36edc")
    need(not (layer / INDEX).exists(), "unexpected catalogue overlay")
    if parse:
        sys.path.insert(0, str(TEMP / "gateway/parser"))
        from gdtoolkit.parser import parser
        for p in (layer / MENU, U / TEST):
            parser.parse(p.read_text("utf8"))
    return {"base_manifest": sha(baseline), "catalogue_base": originals[MENU], "index": originals[INDEX],
            "listen_manifest": sha(old), "listen_checker": listen["checks"]["check.py"],
            "unchanged": listen["project"], "added": {MENU: actual[MENU]},
            "slot": sha(layer / SLOT), "probe": sha(U / TEST), "checker": sha(Path(__file__))}


def captures():
    run = RUNS / "retire01"
    probe = run / "probe.json"
    pin(probe, "9dea4303af4d6cd14d703965fffec587d1dc6c9d12f24c680aae8aacdcc83254")
    refs = read(probe)["details"]["cohort"]["refs"]
    for code in (*REFERENCE, "hiy_c01x", "hiy_c03x", "hiy_e05x"):
        pin(run / f"body-{code}-3700.png", refs[code]["png"])
    need(refs["hiy_c14x"]["bottom"] == refs["hiy_c03x"]["bottom"] and
         refs["hiy_c15x"]["bottom"] == refs["hiy_c01x"]["bottom"] and
         refs["hiy_c14x"]["bottom"] != refs["hiy_c15x"]["bottom"] and
         refs["hiy_e14x"]["bottom"] != refs["hiy_e05x"]["bottom"], "retire01 lower band")
    return sha(probe)


def reference():
    data = read(S / "project" / INDEX)
    counts = {k: len(data[k]) for k in ("portraits", "cg")}
    need(counts == {"portraits": 1667, "cg": 242}, "index coverage")
    rows = data["portraits"] + data["cg"]
    need(all(r["eligible"] is True for r in rows) and len(set(r["id"] for r in rows)) == len(rows),
         "admission or duplicate row")
    by_id = {r["id"]: r for r in data["portraits"]}
    slot = (U / "project" / SLOT).read_text("utf8")
    table = re.search(r"const ARM_POSE := (\{.*?\n\})", slot, re.S).group(1)
    table = json.loads(re.sub(r",\s*}", "}", table))
    need(set(table) == {"portrait:" + k for k in REFERENCE}, "unexpected shared keys")
    mapped = {}
    for code, anchor in REFERENCE.items():
        row, other = (by_id["portrait:" + name] for name in (code, anchor))
        pose, label, digest = table[row["id"]]
        need(row["sha256"] == digest and row["file"] == f"res://motion/assets/{digest}.blob", code)
        need([pose, label] == [other["pose_id"], other["pose"]] and row["pose"] != label, code)
        mapped[row["id"]] = dict(row, pose_id=pose, pose=label)

    fields = "actor outfit camera pose face id asset_key source sources actor_id aliases alias_ids".split()
    def words(row):
        return " ".join(str(row.get(k, "")) for k in fields).lower()

    shown = {k: mapped.get(k, r) for k, r in by_id.items()}
    names = {k: words(r) for k, r in shown.items()}
    need({k for k in by_id if names[k] != words(by_id[k])} == set(mapped), "extra search changes")

    def search(q):
        return [k for k, name in names.items() if all(w in name for w in q.lower().split())]

    cases = []
    for key, entry in mapped.items():
        original = by_id[key]
        code = entry["variant"]
        queries = [code.upper(), key, original["asset_key"], code + " " + entry["pose"], *entry["aliases"]]
        need(all(search(q) == [key] for q in queries) and not search(code + " " + original["pose"]), code)
        groups = {}
        for other, row in shown.items():
            if all(row[f] == entry[f] for f in ("actor_id", "outfit", "camera")):
                groups.setdefault(row["pose_id"], []).append(other)
        choices = groups[entry["pose_id"]]
        need(choices == search(" ".join(entry[f] for f in ("outfit", "camera", "pose"))), code)
        i = choices.index(key)
        j = list(groups).index(entry["pose_id"])
        next_pose = list(groups.values())[(j + 1) % len(groups)]
        tab = next((k for k in next_pose if shown[k]["face"] == entry["face"]), next_pose[0])
        cases.append(dict(id=key, original=[original["pose_id"], original["pose"]],
                          shown=[entry["pose_id"], entry["pose"]], queries=queries,
                          left_right_tab=[choices[i - 1], choices[(i + 1) % len(choices)], tab], filtered=choices))
    return {"counts": counts, "cases": cases}


def runtime(label, files, wanted):
    need(re.fullmatch(r"[a-z0-9_-]+", label), "invalid run name")
    run = RUNS / label
    actual, result, probe = [read(run / f"{k}.json") for k in ("actual", "result", "probe")]
    terminal = result["terminal"]
    need(terminal["desktop_mode"] == "private" and terminal["desktop_closed"]
         and terminal["returncode"] == 0 and result["source_unchanged"]
         and not result["errors"] and not probe["errors"], "private runner")
    need("menu" in actual["case"].split(",") and actual["helpers"][TEST] == files["probe"],
         "wrong menu probe")
    for k, digest in {**files["unchanged"], **files["added"], SLOT: files["slot"]}.items():
        need(actual["overlay"]["overlay"][k] == digest == result["after"][k], k)
    need(result["after"][INDEX] == files["index"], INDEX)
    report = probe["details"]["menu"]
    need(report["ok"] and not report["failures"] and report["catalogue"] == files["index"], "menu")
    need(report["cases"] == wanted["cases"] and
         all(report[k] == n for k, n in wanted["counts"].items()), "engine vs reference")
    log = (run / "godot.log").read_text("utf8")
    need(not any(s in log for s in ("ERROR:", "Parse Error:", "ObjectDB instances leaked",
                                     "still in use at exit")), "engine log")
    return {"run": label, "checks": report["checks"],
            "proof": {name: sha(run / name) for name in ("actual.json", "result.json", "probe.json", "godot.log")}}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--parse", action="store_true", help="parse both new scripts with the existing local gdtoolkit")
    cli.add_argument("--run", help="verify one private menu run against original receipts")
    cli.add_argument("--verify", action="store_true", help="rederive and compare the frozen receipt")
    args = cli.parse_args()
    expected = read(HERE / "receipt.json") if args.verify else None
    label = args.run or (expected and expected["runtime"]["run"])
    files = sources(args.parse)
    report = {"schema": "wings-speech-03/menu/1", "sources": files,
              "retire01": captures(), "reference": reference()}
    if label:
        report["runtime"] = runtime(label, files, report["reference"])
    if expected:
        need(report == expected, "receipt changed")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
