"""Recompute the six-source scheduling audit from approved metadata. No engine, assets or screenshots."""
from __future__ import annotations

from collections import Counter
from hashlib import sha256
from pathlib import Path
import argparse
import json
import re
import zipfile

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Galgame.md").is_file())
F = Path(__file__).resolve().parents[2]
I = ROOT / "临时/Wingless-FullMotion-20261219/formal"
OUT = I / "bridge/scheduling/evidence-r01.json"
PINS = {
    "release/combined01/delta.json": "4309dbb16c5d175ef6638fc61bb2ae8d188981a5b121ed0c6b770b5b678557c6",
    "release/combined03/delta.json": "f7d1f75e13945736714b65d135e2dae2b7dee74b7a34a86e34e25ac4433567bf",
    "identity/coverage/targets-r01.json": "abc20e0c007728d11006ee0eda1d67cfbf4adc534dad72aabf2c8dc3dfbe550e",
    "regression/cutlive01/duet/result.json": "27161c402fb99f629e46b8c25e2b74628a6f0dec1f31e52b0d4c17f938a0fe22",
}
used = {}


def require(test, tag):
    if not test:
        raise ValueError(tag)


def load(name):
    data = (I / name).read_bytes()
    used[name] = sha256(data).hexdigest()
    if name in PINS:
        require(used[name] == PINS[name], name)
    return json.loads(data)


def code_map(build):
    seal = load(f"release/{build}/seals/actors.json")
    name = "actors/versions/" + seal["version"] + ".zip"
    path = I / name
    used[name] = sha256(path.read_bytes()).hexdigest()
    hooks = {}
    shaders = {}
    with zipfile.ZipFile(path) as archive:
        for item, row in seal["files"].items():
            if not item.endswith((".gd", ".gdshader", ".gdshaderinc")):
                continue
            raw = archive.read("project/" + item)
            require(sha256(raw).hexdigest() == row["sha256"], item)
            text = raw.decode("utf8")
            if "shader" in item:
                shaders[item] = sorted(set(re.findall(r"\b(?:TIME|SCREEN_UV|FRAGCOORD)\b", text)))
            if item.startswith("motion/"):
                continue
            fn = ""
            per_file = {}
            for index, line in enumerate(text.splitlines(), 1):
                if line.startswith("func "):
                    fn = line[5:].split("(")[0]
                for m in re.finditer(r"\b(PortraitHooks|EventHooks)\.([\w.]+)", line):
                    per_file.setdefault(fn, []).append([index, m[0]])
            hooks[item] = per_file
    return {"actors": seal["version"], "hooks": hooks, "shader_builtins": shaders}


def idle(run):
    rows = [v for v in load(f"metrics/stream{run:02d}-pair/timing.json")["events"] if v[0] == "diagnostic"]
    require(rows[0][3]["tag"] == "first" and rows[0][3]["at"].endswith("line-938"), "unexpected origin")
    require(rows[1][3]["tag"] == "before_save" and rows[3][3]["tag"] == "click_before"
            and rows[4][3]["tag"].endswith("line-942"), "boundary")
    def compare(index):
        a, b = rows[index:index + 2]
        old, new = [row[3]["peek"]["pictures"] for row in (a, b)]
        result = {"duration_us": b[1] - a[1]}
        for key in ["player._process", "presentation._process", "presentation_catalog.texture",
                    "unified_picture_store.texture_for", "unified_picture_store._image"]:
            require(key in old and key in new, (run, key))
            result[key] = {field: new[key][field] - old[key][field] for field in ("count", "us")}
        return result
    return {"idle938": compare(0), "advance942": compare(3), "including_native_transition": compare(5)}


def measurements(name, builds):
    root = "metrics/" + name + "/"
    summary, timing = load(root + "summary.json"), load(root + "timing.json")
    early = builds["combined01"]
    require(summary["sha256"] == (early["base"] if name == "base04-event" else early["pck"]), name)
    out = dict(pck=summary["sha256"], sync=summary["sync_ui"], low=summary["headline"]["low"])
    for phase in ["pair", "pair_voice", "event"]:
        if phase not in summary["frame_ms"]:
            continue
        values = summary["frame_ms"][phase]
        samples = [v for v in timing["samples"] if v["phase"] == phase]
        reports = [v for v in samples if v.get("bridge")]
        active = Counter(tuple(v["bridge"][1].get(k, 0) for k in ("actors", "voice", "events"))
                         for v in reports)
        out[phase] = {
            "timing": {k: values[k] for k in ["n", "fps", "p50", "p95", "max", "over_30hz"]},
            "samples": len(samples), "unfocused_samples": sum(not v["focus"] for v in samples),
            "active_actors_voice_events": [list(v) + [n] for v, n in sorted(active.items())],
            "ambient_hz": sorted({s["motion"]["ambient_hz"] for s in reports if "motion" in s}),
            "cache_bytes": sorted({s["motion"]["cache_bytes"] for s in reports if "motion" in s}),
        }
    return out


def changes(build):
    record = load("regression/cutlive01/duet/result.json")
    frames = record["timeline"]
    require(record["pin"] == build["pck"] and record["all_ages"] and record["ok"], "duet")
    require(all(b["frame"] == a["frame"] + 1 for a, b in zip(frames, frames[1:])), "frame gap")
    out = dict(frame_count=len(frames), span_us=frames[-1]["us"] - frames[0]["us"], actors={})
    for role in ("asu", "kaz"):
        samples = [next(v for v in row["actors"] if v["character_id"] == role) for row in frames]
        same = Counter()
        eligible, candidates = [], []
        for index, (a, b) in enumerate(zip(samples, samples[1:]), 1):
            if not (a["ready"] and b["ready"] and a["t"] != b["t"] and
                    a["target"] == a["id"] == b["id"] == b["target"]):
                continue
            eligible.append(frames[index]["frame"])
            for k in ["blink", "gaze", "mouth", "speech"]:
                same[k] += int(a["face"][k] == b["face"][k])
            if a["face"] == b["face"] and not b["face"]["cut"] and b["face"]["gaze_eyes"] == 0:
                candidates.append([frames[index]["frame"], b["id"]])
        out["actors"][role] = dict(equal_fields=same, advanced_same_image=len(eligible), candidates=candidates)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--create", action="store_true")
    args = parser.parse_args()
    require(ROOT.drive.upper() == "X:" and F.name == "motion-20261220" and OUT.parent.is_dir(), "root")
    builds = {key: load("release/" + key + "/delta.json") for key in ("combined01", "combined03")}
    result = {"format": "wingless-scheduling-audit/1",
              "trace_only": "Candidate equality in exported snapshots does not measure GPU reuse.",
              "code": {b: code_map(b) for b in builds},
              "stages": {n: idle(n) for n in range(1, 6)},
              "metrics": {name: measurements(name, builds) for name in
                          ("sync01-pair", "sync02-pair", "low01-pair", "motion01-event", "base04-event")},
              "cut": changes(builds["combined03"])}
    samples = load("identity/coverage/targets-r01.json")["samples"]
    result["targets"] = [{k: s.get(k) for k in ("src", "scene", "pc", "method", "from_site", "to_site",
                                            "previous", "current", "duration_ms", "point")} for s in samples]
    result["inputs"] = used
    raw = (json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
    if args.create:
        with OUT.open("xb") as writer:
            writer.write(raw)
    require(OUT.read_bytes() == raw, "evidence drift")
    print(sha256(raw).hexdigest(), len(used), "inputs")
    print(json.dumps(result["cut"], ensure_ascii=False))


if __name__ == "__main__":
    main()
