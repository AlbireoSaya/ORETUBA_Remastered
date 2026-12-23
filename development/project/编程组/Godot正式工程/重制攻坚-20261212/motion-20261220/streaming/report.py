"""Read-only pair audit. Optional --save writes a new, named JSON under I/streaming."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
from statistics import median

if not __debug__:
    raise SystemExit("Use Python without -O.")
HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "Galgame.md").is_file())
I = ROOT / "临时/Wingless-FullMotion-20261219/formal"
TMP = I / "streaming"
assert ROOT.drive.upper() == "X:" and TMP.resolve() == TMP
for k in ("TEMP", "TMP", "TMPDIR", "APPDATA", "LOCALAPPDATA"):
    os.environ[k] = str(TMP)
BASE = "ca3d7d5b1466e8d70f179641ac23208af5a32fd5b2a3215b4088bc0069722dc0"
SCENE = "s01_02a.sob"
START = SCENE + "/line-938"
END = SCENE + "/line-942"
NATIVE = "ot-approx:s01_02a.sob:41348"
ASSETS = "OT:PIC.LPK/bg41e.elg|0:OT:CHR.LPK/asu08d.elg|1:OT:CHR.LPK/kaz01b.elg"
METADATA = {
    "执行稿/r07/scenes/OT-f2cc48310309135dc6b9.json": "88bc936089fdb569d8d879c5c78b49f1cbd99ca7bc688a138955f6cc15b17a68",
    "presentation-ot-opening-owner-program-v1.json": "4cac06dbfaf62e763ee201dd9e979911be7f29b8fa371cb273e1ca4cbf57ed50",
    "presentation-ot-opening-owner-upgrades-v1.json": "dec29fa33aea4434c6e9e10c1e31027b804d3d9375f8e60e7cf0227f0b1b1434",
    "image-library/scenes/OT-832ca5288143101595f3a172.json": "a5bea015197754cd6f7c1870f1fec416ce11ccd0a401a0a431b2bff1b80e43a3",
}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def check_metadata(root):
    for k, v in METADATA.items():
        assert sha(root / k) == v
    run, owner, upgrades, image = [read(root / key) for key in METADATA]
    line, fallback, following = run["steps"][398:401]
    assert line["id"] == "line-938" and following["id"] == "line-942"
    assert line["origin"]["site"]["source_address"] == 41224 and following["origin"]["site"]["source_address"] == 41388
    assert not line.get("voice") and following["voice"]["product_asset"].endswith("kaz1058.ogg")
    row = owner["scenes"][0]["actions"][195]
    assert row["id"] == NATIVE and row["anchor"] == fallback["id"] and row["wait"] == "none"
    assert row["origin_site"]["offset"] == 41348 and row["origin_site"]["callee"] == 115772
    assert [op["method"] for op in row["operations"]] == ["copy_front_to_back", "actor", "transition"]
    assert row["operations"][1]["args"] == {"group": 1, "key": "KAZ01A", "order": "preserve", "slot": 1}
    spec = row["operations"][2]["args"]["spec"]
    assert spec["raw_stack"][1] == 4294967295 and spec["raw_stack"][3] == 0
    for section in ("alternate_cues", "alternate_overlay"):
        alt = upgrades["rows"][0][section]
        assert alt["approx_suppress"][80] == {"id": fallback["id"], "span_id": NATIVE}
        cue = alt["before"][86]
        assert cue["anchor"] == fallback["id"]
        command, = cue["actions"]
        assert (command["id"], command["wait"], command["command"], command["status"]) == (NATIVE, "none", "ot.stage_approx", "selected")
    ids = {x["request"]["use_id"]: x["request"] for x in image["selections"]}
    for n, loc, stem in [(5265, 40580, "asu08d"), (5267, 40940, "kaz01b"), (5269, 41348, "kaz01a")]:
        row = ids[n]
        assert (row["source"], row["scene"], row["site"], row["asset_key"]) == ("OT", SCENE, loc, "OT:CHR.LPK/" + stem + ".elg")


def delta(before, after):
    a, b = [e[3]["peek"]["pictures"] for e in (before, after)]
    assert a.keys() <= b.keys()
    out = {}
    for key in b:
        n, us, units = [b[key][name] - a.get(key, {}).get(name, 0) for name in ("count", "us", "units")]
        assert n >= 0 and us >= 0
        if n:
            out[key] = [n, us, units]
        else:
            assert us == units == 0
    return out


def trace(t, call, idx):
    events = t["events"]
    snapshots = [j for j, e in enumerate(events) if e[0] == "diagnostic"]
    j = next(i for i, key in enumerate(snapshots) if events[key][3]["tag"] == "line:" + END and events[key][1] >= call["input"] + call["draw"])
    indices = snapshots[j - 1:j + 4]
    a, b, c, d, e = [events[key] for key in indices]
    assert [p[3]["tag"] for p in (a, b, c, d, e)] == ["click_before", "line:" + END, "click_before", "before_load", "load"]
    assert [p[3]["at"] for p in (a, b, c, d, e)] == [START, END, END, END, START]
    assert a[2] == b[2] == t["lines"][2 * idx + 1]["frame"]
    assert a[1] <= call["input"] and b[1] < t["calls"][2 * idx + 1]["input"]
    path = events[indices[0] + 1:indices[1]]
    assert [(v[0], v[3].get("at", v[3].get("status"))) for v in path] == [
        ("state", SCENE + "/" + NATIVE), ("present", "ot_stage_approx_complete"), ("state", END)]
    assert all(z[2] == a[2] for z in path)
    meters = delta(a, b)
    assert meters["execute.ot.stage_approx"][0] == 1 and meters["stage.approx"][0] == 1
    assert not any(k.startswith("execute.") and k != "execute.ot.stage_approx" for k in meters)
    return {
        "markers": indices,
        "path_relative_us": [v[1] - call["input"] for v in path],
        "click": meters,
        "reveal_until_before_load": delta(c, d),
        "restore": delta(d, e),
    }


def dataset(name):
    match = re.fullmatch(r"(base01|stream([0-9]{2}))-pair", name)
    assert match
    folder = I / "metrics" / name
    check_metadata(folder / "host/formal_data")
    launch, verdict, t = [read(folder / file) for file in ("launch.json", "verdict.json", "timing.json")]
    assert verdict["ok"] and verdict["returncode"] == verdict["errors"] == 0 and t["ok"] and not t["failures"]
    assert launch["case"] == t["case"] == "pair" and launch["loops"] == 3
    assert launch["settings02"] == BASE and sha(folder / "host/metrics_observe.gd") == launch["probe"]
    hashes = {f: sha(folder / f) for f in ("launch.json", "verdict.json", "timing.json", "host/metrics_observe.gd")}
    if match[2] is not None:
        diag = TMP / ("r" + match[2]) / "diagnostic"
        du = read(diag / "delta.json")
        assert du["base"] == BASE and du["module"] == "streaming" and du["label"] == diag.parent.name
        assert du["diagnostic"] and not du["publishable"] and du["pck"] == launch["sha256"] == sha(diag / "Wingless.pck")
        assert launch["level"] == t["level"] == "trace"
        hashes["delta.json"] = sha(diag / "delta.json")
    else:
        assert launch["sha256"] == BASE and launch["level"] == t["level"] == "full"
    assert len(t["calls"]) == 6 and [v["at"] for v in t["lines"]] == [START, END] * 3 + [START]
    assert [v["op"] for v in t["runs"]] == ["ui_save", "ui_load"] * 3
    rows = []
    for i in range(3):
        c, reveal = t["calls"][2 * i:2 * i + 2]
        left, right = t["lines"][2 * i:2 * i + 2]
        assert c["from"] == START and c["to"] == END and c["phase"] == "manual"
        assert c["actors"] == left["actors"] == right["actors"] == 2 and not c["changed"]
        assert left["stage"] == right["stage"] == ASSETS and c["new_voice"] and right["voice_playing"]
        assert c["post"] == c["draw"] == right["t"] - c["input"] and c["state"] == right["state"] - c["input"]
        assert sum(c["input"] < f[0] <= right["t"] for f in t["frames"]) == 1
        assert reveal["from"] == END and reveal.get("same") and reveal.get("revealing") and not reveal.get("to")
        save, load = t["runs"][2 * i:2 * i + 2]
        assert save["verified"] and load["verified"]
        assert save["begin"] + save["total_us"] <= c["input"] < right["t"] < reveal["input"] < load["begin"]
        row = {"frame": right["frame"], "dispatch_us": c["dispatch"], "state_us": c["state"], "draw_us": c["draw"],
               "reveal_dispatch_us": reveal["dispatch"], "save_direct_us": save["direct_us"], "load_direct_us": load["direct_us"]}
        if match[2] is not None:
            row.update(trace(t, c, i))
        rows.append(row)
    return {"pck": launch["sha256"], "hashes": hashes, "median_draw_us": median([r["draw_us"] for r in rows]), "rows": rows}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cases", nargs="+")
    group = ap.add_mutually_exclusive_group()
    group.add_argument("--save")
    group.add_argument("--verify")
    ns = ap.parse_args()
    out = {"metadata": METADATA, "meter_fields": ["count", "inclusive_us", "units"], "cases": {}}
    for case in ns.cases:
        val = dataset(case)
        out["cases"][case] = val
        print(case, "draw_us", [x["draw_us"] for x in val["rows"]], "median_us", val["median_draw_us"])
    data = (json.dumps(out, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf8")
    print("bytes", len(data), "sha256", hashlib.sha256(data).hexdigest())
    if name := ns.save or ns.verify:
        assert re.fullmatch(r"report-r[0-9]+\.json", name)
        path = TMP / name
        assert path.resolve().parent == TMP
        if ns.save:
            with path.open("xb") as fp:
                fp.write(data)
        assert path.read_bytes() == data


if __name__ == "__main__":
    main()
