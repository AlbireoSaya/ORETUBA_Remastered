"""Replay WINGS-SPEECH-03 gallery evidence without starting the engine."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys


HERE = Path(__file__).resolve().parent
P = HERE.parent.parent
S = P.parent
ROOT = next(path for path in S.parents if (path / "Galgame.md").is_file())
TEMP = ROOT / "临时/Wingless-FullMotion-20261219"
RUNS = TEMP / "speech/release"
BASE = S / "证据/全量制作/冻结清单.sha256"
GALLERY = "motion/gateway/gallery.gd"
SHEET = "motion/gateway/sheet.gd"
VOICE = "motion/faces/voice.gd"
OLD = "48496d9f2cec21dd6170de5977dfe3ac5897866ed390442343aa886e97b0e377"
SIGNAL = "0974f320c2486a50c61ecbe96385b510a306c4209a916c54cddfc008e499de15"
CONTROL = "04e341d24a1ed67b0ef170cdbaa582c6926861272a1379185be80ad482f8d76e"
FREEZE = HERE / "freeze.json"


def need(ok, text):
    if not ok:
        raise RuntimeError(str(text))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def check_sources(parse):
    pin = RUNS / "baseline.json"
    need(sha(BASE) == OLD and sha(pin) == "26618c598742bd5235111f607912e5308b2bb45683e8fe935cf70cb568864f9a", "r2")
    data = read(pin)
    original = data["inputs"]
    expected = {line[74:]: line[:64] for line in BASE.read_text("utf8").splitlines()
                if line[66:].startswith("project/")}
    need(len(original) == 339 and original == expected and data["version"]["冻结清单.sha256"] == OLD, "source set")
    for name in original:
        if name.endswith(".gd") or name.startswith(("motion/gateway/", "motion/voices/")) and name.endswith(".json"):
            need(sha(S / "project" / name) == original[name], name)
    for name in (GALLERY, SHEET, VOICE):
        need(sha(P / "project" / name) == original[name], name)
    record = HERE / "signal/freeze.json"
    need(sha(record) == SIGNAL, "first sample signature")
    signal = read(record)
    need(signal["base"] == OLD and signal["voice_r1l"] == original[VOICE] and
         signal["gateway"] == sha(HERE / "signal/gallery.gd.txt") and
         signal["transit"] == sha(HERE / "transit.gd") and
         sha(P / "gateway/controls.gd") == CONTROL, "helper versions")
    root = HERE.parent / "project"
    layer = {p.relative_to(root).as_posix(): sha(p) for p in (root / "motion/gateway").rglob("*") if p.is_file()}
    need(set(layer) == {GALLERY, SHEET}, "gallery file inventory")
    for path in layer:
        content = (root / path).read_text(encoding="utf8")
        need(not any(marker in content for marker in
                     ("user://", "FileAccess.WRITE", "OS.execute", "load_resource_pack", "save_game", "Wingless.pck")),
             "unexpected dependency " + path)
    if parse:
        sys.path.insert(0, str(TEMP / "gateway/parser"))
        from gdtoolkit.parser import parser
        for f in (root / GALLERY, root / SHEET, HERE / "transit.gd", HERE / "loop.gd", HERE / "signal/gallery.gd.txt"):
            parser.parse(f.read_text("utf8"))
    return original, layer, signal


def voice_data():
    result = {}
    folder = S / "project/motion/voices"
    profiles = read(folder / "index.json")
    for actor in ("bok", "ban", "hiy"):
        entry = profiles[actor]
        levels = read(folder / f"{actor}.json")
        need(entry["hz"] == 100 and all(0 <= x <= 1 for x in levels), actor)
        need(abs((len(levels)-1) / 100 - entry["duration"]) < 0.02, actor)
        zeros = []
        start = None
        for index, value in enumerate(levels + [1]):
            if value == 0 and start is None:
                start = index
            if value and start is not None:
                if index - start >= 5:
                    zeros.append([start / 100, (index-1) / 100])
                start = None
        result[actor] = {"id": entry["voice_id"], "duration": entry["duration"],
                         "peak": max(levels), "peak_at": levels.index(max(levels))/100,
                         "samples": len(levels), "zeros": levels.count(0), "zero_runs": zeros}
    return result


def case(label, original, overlay):
    need(re.fullmatch(r"[a-z0-9-]+", label), label)
    directory = RUNS / label
    actual = read(directory / "actual.json")
    output = read(directory / "result.json")
    test = read(directory / "probe.json")
    status = output["terminal"]
    need(status["returncode"] == 0 and not status["timed_out"] and status["desktop_mode"] == "private"
         and status["desktop_owned"] and status["desktop_closed"] and status["cleanup_ok"]
         and not output["errors"] and not test["errors"] and output["source_unchanged"], label)
    need(actual["baseline"] == sha(RUNS / "baseline.json") and "Dummy" in actual["cmd"], label)
    applied = actual["overlay"]["overlay"]
    tested = output["after"]
    need((original | applied).items() <= tested.items() and overlay.items() <= tested.items(), label + " composition")
    need(tested[VOICE] == original[VOICE] and
         all(tested[k] == overlay.get(k, v) for k, v in original.items()
             if k.startswith(("motion/gateway/", "motion/voices/", "actor/")) or k in ("main.gd", "main.tscn")),
         "unrelated actor, voice or title change")
    names = ["actual.json", "probe.json", "result.json", "launch.json", "godot.log"]
    proof = {"files": {name: sha(directory / name) for name in names}, "overlay": applied}
    for mode in ("transit", "loop"):
        if mode in test.get("details", {}):
            need(actual["helpers"]["gateway/" + mode + ".gd"] == sha(HERE / (mode + ".gd")), mode)
    return test, proof


def transmission(item, data):
    stage = item["details"]["transit"]
    need(stage["ok"] and not stage["failures"] and stage["checks"] == 165, "transmission assertions")
    points = stage["trace"]
    need(len(points) == 30, "transmission sample count")
    duration = {value["id"]: value["duration"] for value in data.values()}

    def cubic(x):
        t = min(1.0, max(0.0, x))
        return t * t * (3.0 - 2.0 * t)

    for key, point in points.items():
        reference = 0.0
        if point["active"]:
            elapsed = point["time"]
            reference = max(point["mouth"], cubic(elapsed / 0.115) * cubic((duration[point["voice"]] - elapsed) / 0.14))
        # The decoder and JSON durations can differ slightly at the tail.
        need(abs(reference - point["weight"]) < 0.001, key)
        if point["face"] is not None:
            need(abs(point["weight"] - point["face"]) < 0.00001, key + " face")
    need(points["punctuation"]["mouth"] == 0 and points["punctuation"]["weight"] == 1
         and points["muted"]["weight"] == points["finished"]["weight"] == 0, "gap and mute")
    return stage["checks"]


def loop(test, label, proof):
    result = test["details"]["loop"]
    need(result["ok"] and not result["failures"] and result["checks"] > 80, "loop")
    need(result["page_draws_during_progress"] <= 1, "progress redraws")
    t = result["trace"]
    need(t["playing"]["px"] > t["silence"]["px"] and not t["playing"]["loop"] and
         t["playing"]["mouth"] == 0 and t["playing"]["active"], "silent interval")
    need(t["ended"]["again"] and t["ended"]["enabled"] and not t["ended"]["active"] and
         t["enabled"]["loop"] and t["enabled"]["time"] == 0 and
         t["enabled"]["motion"] == t["ended"]["motion"], "relisten from end")
    need(t["looping"]["time"] == t["expression"]["time"] and t["gap"]["again"]
         and abs(t["repeat"]["motion"] - t["rest"]["motion"] - 0.8) < 1e-6
         and t["repeat"]["time"] == 0 and t["repeat"]["playing"], "natural restart")
    need(t["off"]["time"] == t["on-midline"]["time"] and not t["off"]["loop"]
         and t["on-midline"]["loop"], "switch during a line")
    need(t["held"] == t["paused"] and t["armed"]["paused"] and t["stepped"]["again"] and
         t["stepped"]["time"] == t["armed"]["time"] and t["resumed"]["time"] == 0, "pause and step")
    need(not t["muted"]["playing"] and not t["muted"]["active"] and t["rearmed"]["playing"] and
         t["R"]["time"] == t["R"]["motion"] == 0 and t["hidden"]["px"] == -1
         and not t["unvoiced"]["active"], "mute and replay")
    need(t["long-line"]["character"] == "ban" and t["long-cross"]["character"] == "bok" and
         t["short-line"]["again"] and t["short-cross"]["character"] == "chi", "autoplay")
    for tag in ("playing", "ended", "looping", "muted"):
        name = "listen-" + tag
        file = name + ".png"
        capture = test["records"][name]
        need(all(capture[k] == v for k, v in t[tag].items()), "screenshot state " + tag)
        need(sha(RUNS / label / file) == capture["png"], file)
        proof["files"][file] = capture["png"]
    return {"checks": result["checks"], "states": len(t), "page_draws_during_progress": result["page_draws_during_progress"],
            "window": test["window"], "checksums_include_images": True}


def legacy(test):
    control = test["details"]["controls"]
    unlocks = test["details"]["unlocks"]
    need(control["ok"] and control["checks"] == 222 and not control["failures"], "222 checks")
    need(unlocks["ok"] and not unlocks["failures"] and unlocks["masks"] == 128, "title locks")
    need([unlocks["navigation"][k]["clickable"] for k in ("portraits", "cg")] == [1667, 242], "navigation")
    need(len(control["cut"]) == 9 and all(name == ("portrait:asu02" if n < 9 else "portrait:asu02j") and
         abs(wait - (9-n)/60) < 1e-6 and abs(elapsed - n/60) < 1e-6 for n, name, wait, elapsed in control["cut"]),
         "nine step cut")
    return {"controls": control["checks"], "masks": unlocks["masks"], "navigation": unlocks["navigation"]}


def report(current, parse=False):
    original, layer, signal = check_sources(parse)
    data = voice_data()
    first, a = case("bridge01", original, {GALLERY: signal["gateway"], SHEET: original[SHEET]})
    need(a["files"] == signal["evidence"]["bridge01"], "first probe")
    need(transmission(first, data) == signal["checks"], "first run")
    section, b = case(current, original, layer)
    repeated = transmission(section, data)
    audit = loop(section, current, b)
    return {
        "task": "WINGS-SPEECH-03/gateway", "version": "listen-01",
        "base": OLD, "r1l": original[VOICE], "first": SIGNAL, "project": layer,
        "checks": {name: sha(HERE / name) for name in ("check.py", "transit.gd", "loop.gd")},
        "legacy_script_expected": CONTROL, "cursor": data, "signal_checks": repeated, "loop": audit,
        "current": current, "evidence": {"bridge01": a, current: b},
    }


def supplement(label):
    original, layer, _ = check_sources(False)
    test, proof = case(label, original, layer)
    actual = read(RUNS / label / "actual.json")
    details = test["details"]
    receipt = {"source": sha(FREEZE), "case": label, "proof": proof}
    if "controls" in details:
        need("legacy" in actual["case"].split(","), "legacy runner")
        receipt["legacy"] = legacy(test)
    if "transit" in details:
        receipt["transit"] = transmission(test, voice_data())
    if "loop" in details:
        receipt["loop"] = loop(test, label, proof)
    need(any(k in receipt for k in ("legacy", "loop", "transit")), "no relevant probe")
    return receipt


def write(path, result):
    with path.open("x", encoding="utf8", newline="\n") as output:
        output.write(json.dumps(result, sort_keys=True, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", metavar="TRANSIT_AND_LOOP", help="record the first combined run once")
    parser.add_argument("--supplement", nargs="+", metavar="RUN", help="record a new validation of the signed gateway")
    parser.add_argument("--parse", action="store_true", help="also parse the GDScript using the shared local parser")
    args = parser.parse_args()
    if args.freeze:
        write(FREEZE, report(args.freeze, args.parse))
    signed = read(FREEZE)
    need(report(signed["current"], args.parse) == signed, "receipt changed")
    print(sha(FREEZE), signed["current"], signed["signal_checks"], signed["loop"]["checks"])
    for run in args.supplement or []:
        result = supplement(run)
        write(HERE / f"proof-{run}.json", result)
    for proof in sorted(HERE.glob("proof-*.json")):
        recorded = read(proof)
        need(proof.name == "proof-" + recorded["case"] + ".json" and
             supplement(recorded["case"]) == recorded, proof.name)
        print(proof.name, sha(proof), *sorted(set(recorded) - {"proof", "case", "source"}))
