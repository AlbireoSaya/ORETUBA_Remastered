"""Differential eye-surface corrections for the frozen eyelids07 materials.

Run with python -B build.py r06. No engine, source image or shared
output writes. Every version is reproducible against the same parent.
"""
import csv
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
E = ROOT.parents[1] / "eyelids-20261221"
BASE = E / "integration/r07"
EVENTS = BASE / "project/motion/events"
REVIEWS = E / "reviews/eyelids07-逐图.tsv"
SHA = "f6f62103a303151fd887523cdd0caeed0b7aaf0faa745b5a06b991613a8e70ed"
VERSIONS = {"r01": [797], "r02": [797, 1079], "r03": [797, 1079]}
FRAME = [176, 184, 188, 201, 469, 470, 476, 477, 487, 489, 575, 576, 615,
         654, 656, 677, 797, 798, 892, 964, 965, 1015, 1019, 1020, 1021, 1077, 1080]
RELATED = [195, 196, 197, 198, 200, 1079]
STORY = [190, 193, 652, 662, 998, 1000]
VERSIONS["r04"] = sorted(FRAME + RELATED + STORY)
VERSIONS["r05"] = VERSIONS["r04"]
LIGHT = [185, 186, 498, 499, 541, 542, 543, 544, 737, 738, 740]
VERSIONS["r06"] = VERSIONS["r05"] + LIGHT


def digest(data):
    return hashlib.sha256(data).hexdigest()


def frozen(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        assert path.read_bytes() == data, path
    else:
        with path.open("xb") as f:
            f.write(data)


def write_json(path, obj):
    frozen(path, (json.dumps(obj, indent=2, ensure_ascii=False) + "\n").encode())


def edits(slots, version):
    manifest = (BASE / "manifest.json").read_bytes()
    assert digest(manifest) == SHA
    hashes = json.loads(manifest)["files"]
    with REVIEWS.open(encoding="utf-8-sig") as fp:
        rows = {int(r["槽位"]): r for r in csv.DictReader(fp, delimiter="\t")}
    selected = {}
    for slot in slots:
        # Two story cards share a slot but have a different chart than the
        # little eyes in the gallery. Never modify those soft-lid materials.
        route = ("paper" if slot == 652 else "basic") if slot in STORY else rows[slot]["材质"]
        name = route + ".gdshader"
        assert name in {"basic.gdshader", "paper.gdshader", "custom.gdshader"}
        selected.setdefault(name, []).append(slot)
        if version >= "r03" and slot in {185, 188, 498, 652, 1079}:
            selected.setdefault("custom.gdshader", []).append(slot)
        if slot == 738:
            selected.setdefault("basic.gdshader", []).append(slot)
    before = ("    bool baked_cheek=iris_slot==546||iris_slot==547||"
              "iris_slot==550||iris_slot==552||iris_slot==1071;")
    changes = []
    for name, targets in selected.items():
        shader = (EVENTS / name).read_bytes()
        assert digest(shader) == hashes["motion/events/" + name]
        assert shader.count(before.encode()) == 1
        condition = "||".join("iris_slot==" + str(n) for n in targets if n not in LIGHT)
        # The original lower lash is rimmed by bright overshoot. The cheek
        # surface already carries the measured blush through this narrow band.
        # Keep the anti-aliased pixels of the old lashes out of the closed lid.
        after = (before + "\n    // Keep the open lash halo off the painted cheek."
                 "\n    baked_cheek=baked_cheek||" + condition + ";")
        if version >= "r04":
            # The pilot also changed the edge of the moving nib in MIS72.
            # Use the actual shaded output as a guard. Only bare, light skin
            # can suppress the final mix, not a stroke or a foreground lock.
            after = (before + "\n    // Keep the open lash halo off the painted cheek."
                     "\n    if(" + condition + ") {"
                     "\n        float bare_skin=smoothstep(.86,.95,pigment.r);"
                     "\n        bare_skin*=1.-smoothstep(.001,.008,distance(result,pigment.rgb));"
                     "\n        same*=1.-bare_skin;"
                     "\n    }")
        if version >= "r06":
            # A red or blue ambient wash can put intact cheek below the
            # usual warm skin threshold. Retain the painted lighting from
            # the original atlas, never brighten it to a target tone.
            lit = "||".join("iris_slot==" + str(n) for n in targets if n in LIGHT)
            assert lit
            after += ("\n    // Coloured light on the cheek, away from moving ink."
                      "\n    if(" + lit + ") {"
                      "\n        float wash=smoothstep(.70,.78,pigment.r)*smoothstep(.42,.54,pigment.g);"
                      "\n        wash*=1.-smoothstep(.001,.008,distance(result,pigment.rgb));"
                      "\n        same*=1.-wash;"
                      "\n    }")
        changes.append(dict(files=[name], before=before, after=after, slots=targets))
    return changes


def build(version):
    folder = ROOT / version
    changes = edits(VERSIONS[version], version)
    write_json(folder / "edits.json", changes)
    if version >= "r04":
        sys.path.insert(0, str(ROOT))
        from patches import prepare
        blob, table, detail = prepare(EVENTS, version)
        frozen(folder / "project/motion/events/iris.bin", blob)
        write_json(folder / "patch.json", table)
        write_json(folder / "measure.json", dict(parent=SHA, edits=digest((folder / "edits.json").read_bytes()),
                                                 table=digest((folder / "patch.json").read_bytes()),
                                                 atlas=digest(blob), changes=detail))
    print(version, VERSIONS[version], digest((folder / "edits.json").read_bytes()))


if __name__ == "__main__":
    build(sys.argv[1])
