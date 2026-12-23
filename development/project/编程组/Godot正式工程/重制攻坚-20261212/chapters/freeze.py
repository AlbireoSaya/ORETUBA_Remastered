"""Freeze precise A1 chapter inputs and the independent test observations."""
import json
import csv
import hashlib
import re
import sys
from pathlib import Path
from compile_chapters import HERE, ROOT, INVENTORY, TEMP, require, digest

WORK = TEMP / "chapters"
LIGHT = WORK / "light"
RUNS = {
    "bank": "test-c1kbwnxs", "live_actors": "test-pmgb8mjm",
    "all_chapters": "test-vwh5vnys", "matrix": "test-opn2g_oc", "isolated_slots": "test-xjha1kjt",
}


def sha(path):
    return digest(path.read_bytes())


def hashes(files):
    return {p.relative_to(ROOT).as_posix():sha(p) for p in sorted(files) if p.is_file()}


def observation(test, prefix):
    lines = (LIGHT / RUNS[test] / "test.log").read_text(encoding="utf-8-sig").splitlines()
    require(not any("ERROR:" in s for s in lines), f"runtime error in {test}")
    results = [s.removeprefix(prefix) for s in lines if s.startswith(prefix)]
    require(len(results) == 1, f"ambiguous {prefix}")
    return json.loads(results[0]), lines


def main():
    summary, lines = observation("all_chapters", "SUMMARY ")
    slots, _ = observation("isolated_slots", "SLOTS ")
    require(len(slots["checks"]) == 21 and all(slots["checks"].values()), "slots failed")
    require(summary["count"] == 633 and summary["ot_preflight"] == 387 and summary["errors"] == {}, "chapter gap")
    expected = {row["章节"] for row in csv.DictReader(INVENTORY.read_text("utf-8-sig").splitlines(), delimiter="\t")}
    restored = {}
    for i, line in enumerate(lines):
        if not line.startswith("RESTORE "):
            continue
        _, key, ok = line.split()[:3]
        same = re.fullmatch(r"FIRST LINE line (\{.*\}) (\S+)", lines[i+1])
        require(same and ok == "true" and key not in restored, f"failed or repeated chapter {key}")
        ref = json.loads(same[1])
        require(ref["source"]+":"+ref["scene"] == key and ref["step"].startswith("line-"), f"wrong scene {key}")
        restored[key] = {"step":ref["step"],"manuscript_id":same[2]}
    require(set(restored) == expected and len(expected) == 34, "restore coverage")
    proof = json.loads((WORK / "source-proof-r02.json").read_bytes())
    project = {p.relative_to(HERE/"project").as_posix():sha(p) for p in (HERE/"project").rglob("*.gd")}
    overlay = {p.relative_to(HERE/"sidecars").as_posix():sha(p) for p in (HERE/"sidecars").rglob("*.png")}
    require(len(project) == 2 and len(overlay) == 47 and set(overlay.values()) == set(proof["parts"]), "overlay mismatch")
    inputs = {}
    for key in ("all_chapters","matrix","isolated_slots"):
        data = json.loads((LIGHT / RUNS[key] / "inputs.json").read_bytes())
        require(project.items() <= data["project"].items() and overlay.items() <= data["sidecars"].items(), "overlay drift")
        inputs[key] = {name:data["project"]["formal/"+name] for name in
                       ["presentation_catalog.gd","legacy_ot_portrait.gd","legacy_ot_portrait_pin.gd","session.gd"]}
    proof_files = [WORK/"source-proof-r02.json", LIGHT/RUNS["matrix"]/"matrix.json", LIGHT/RUNS["bank"]/"old-pictures.json"]
    proof_files += [LIGHT/job/name for job in RUNS.values() for name in ["inputs.json","test.log"]]
    data = {"version":"A1-chapters-r02", "project":project, "sidecars":overlay, "source_inputs":proof["inputs"],
            "verified_dependencies":inputs,"evidence":hashes(proof_files), "runs":RUNS,"summary":summary,
            "restored":restored,"isolated_slots":slots["details"],"tools":hashes([*HERE.glob("*.py"), *HERE.glob("*.gd")]),
            "reference_bytes":proof["bytes"],"assurance":"Headless tests. No imported personal saves, full-route or audio claim."}
    output = WORK / "manifest-r02.json"
    raw = (json.dumps(data,ensure_ascii=False,indent=2,sort_keys=True)+"\n").encode()
    if output.exists():
        require(output.read_bytes()==raw, "existing frozen manifest differs")
    else:
        with output.open("xb") as stream:
            stream.write(raw)
    print("Bound", len(project), "scripts", len(overlay), "sidecars", len(restored), "restores", sha(output))


if __name__ == "__main__":
    main()
