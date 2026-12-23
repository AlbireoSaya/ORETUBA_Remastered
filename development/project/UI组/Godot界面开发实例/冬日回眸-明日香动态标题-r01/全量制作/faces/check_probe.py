"""Measure the native Godot probe PNGs without rendering or changing them."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image

from check_faces import MOTION, digest, read
from pair_lids import ORIGINAL, glasses


def launched(folder, voice_only=False, lids=None):
    before = read(folder / "launch.json")["before"]
    sources = ["faces/voice.gd", "voices/index.json"]
    if not voice_only:
        sources.extend("faces/" + name for name in
                       ("companion.gd", "eyes.gdshaderinc", "face.gd", "lids.json", "portrait.gdshader"))
    for source in sources:
        path = lids if source == "faces/lids.json" and lids else MOTION / source
        assert before["motion/" + source] == digest(path), (folder, source)
    return dict(launch_sha256=digest(folder / "launch.json"),
                packed_portrait_sha256=before["motion/portraits/index.json"])


def voice_probe(folder):
    test = read(folder / "probe.json")
    assert not test["errors"]
    info = test["details"]
    voices = read(MOTION / "voices/index.json")
    assert set(voices) == set(info["voices"])
    peaks = []
    for actor, expected in voices.items():
        item = info["voices"][actor]
        before, after = item["before"], item["after"]
        assert before["voice_id"] == after["voice_id"] == expected["voice_id"]
        assert before["active"] and before["available"] and before["playing"]
        assert before["mouth"] == 0 and after["mouth"] == 0
        assert after["elapsed"] >= after["duration"]
        assert not after["playing"] and not after["active"]
        assert 0.0 < item["opened"] <= 1.0
        peaks.append(item["opened"])
    quiet = info["silent"]
    assert quiet["character_id"] not in voices and not quiet["available"] and not quiet["playing"]
    assert not quiet["active"] and quiet["mouth"] == 0
    return dict(tag=folder.name, sha256=digest(folder / "probe.json"),
                voices=len(voices), smallest_peak=min(peaks), silent_actor=quiet["character_id"],
                **launched(folder, voice_only=True))


def area(x, y, rect, margin=0.0):
    a, b, w, h = rect
    return (x >= a-margin) & (y >= b-margin) & (x <= a+w+margin) & (y <= b+h+margin)


def check_delta(row, zero, frame, info):
    # The probe places a native Sprite2D at (viewport_width/2-width/2, 0).
    py, px = np.nonzero(np.any(frame != zero, axis=2))
    x = px+.5-(zero.shape[1]-row["body"]["size"][0])/2
    y = py+.5
    eye = np.zeros_like(x, dtype=bool)
    lip = np.zeros_like(eye)
    f = row["facial"]
    if info["blink"] > 0:
        for e in f["eyes"]:
            if not e.get("blink"):
                continue
            a, b, w, h = e["rect"]
            eye |= area(x,y,[a-.16*w,b-.21*h,w*1.32,h*1.5],2)
    if info["mouth"] > 0:
        m = f["mouth"]
        a, b, w, h = m["rect"]
        theta = m.get("tilt", 0.)
        dx, dy = x-a-w/2, y-b-h/2
        u = dx*math.cos(theta)+dy*math.sin(theta)
        v = dy*math.cos(theta)-dx*math.sin(theta)
        if m.get("preserve"):
            lip = (abs(u) <= w/2+.5) & (abs(v) <= h/2+.5)
            if m.get("protect"):
                assert not np.any(area(x, y, m["protect"], -.4)), row["id"]
        else:
            lip = (abs(u) <= .70*w+2.5) & (abs(v) <= max(.61*w,.91*h)+2.5)
    outside = ~(eye | lip)
    if row["id"] in ORIGINAL:
        # Check the local CUT face window for the dedicated material.
        scale = 1.18 if row["body"]["size"] == [2560,1440] else 1.0
        dx, dy = (730,142) if scale > 1.0 else (0,0)
        outside &= ~area(x,y,[300*scale+dx,144*scale+dy,280*scale,216*scale],3)
    assert not np.any(outside), (row["id"], int(outside.sum()), x[outside][:3], y[outside][:3])
    assert not info["blink"] or eye.any(), row["id"]
    assert not info["mouth"] or lip.any(), row["id"]
    change = np.abs(frame[py,px].astype(np.int16) - zero[py,px].astype(np.int16)).max(axis=1)
    return dict(eye=int(eye.sum()), mouth=int(lip.sum()), outside=int(outside.sum()),
                mouth_delta_ge_8=int(np.count_nonzero((change >= 8) & lip)))


def preserved_motion(row):
    """Analytic displacement at the lip centre, distinct from measured PNG deltas."""
    m = row["facial"]["mouth"]
    actor = row["character_id"]
    track = read(MOTION / "voices/index.json").get(actor)
    if not track or not m.get("preserve") or m.get("protect"):
        return {}
    curve = read(MOTION / "voices" / (actor + ".json"))
    peak = max(curve)
    move = .115 * m["rect"][3] * m.get("jaw", 1.) * peak
    return dict(voice_id=track["voice_id"], peak=peak, peak_s=curve.index(peak)/track["hz"],
                above_85=sum(q > .85 for q in curve), estimated_native_px=round(move, 4),
                estimated_stage_px=round(move*row["body"]["scale"], 4))


def drawing_probe(folder, rows, prior=None, superseded=()):
    test = read(folder / "probe.json")
    assert not test["errors"]
    entries = test["records"]
    pairs = read(MOTION / "faces/lids.json")
    checked = {}
    for key, first in entries.items():
        if not key.endswith("-0") or "can_speak" not in first.get("extra", {}):
            continue
        name = key[:-2]
        row = rows["portrait:" + name]
        if prior:
            assert row["id"] not in superseded
        frames, flags = [], []
        for n in range(3):
            fn = folder / (name + "-" + str(n) + ".png")
            item = entries[fn.stem]
            assert digest(fn) == item["png"]
            with Image.open(fn) as frame:
                frames.append(np.asarray(frame.convert("RGB")))
            meta = item["extra"]
            assert meta["blink"] == (n*.5 if meta["blink_eyes"] else 0.)
            assert meta["mouth"] == (n*.5 if meta["can_speak"] else 0.)
            if glasses(row):
                assert meta["gaze_eyes"] == 0
                assert meta["blink_eyes"] == sum(e.get("blink", False) for e in row["facial"]["eyes"])
                assert meta["closed_source"] == pairs.get(row["id"], [""])[0]
            if row["id"] in pairs:
                assert meta["closed_source"] == pairs[row["id"]][0]
            flags.append(meta)
        checked[name] = dict(peer=flags[0]["closed_source"],
            changes=[check_delta(row, frames[0], frames[n], flags[n]) for n in (1,2)])
        motion = preserved_motion(row)
        if motion:
            checked[name]["preserved"] = motion
    assert checked
    return dict(tag=folder.name, sha256=digest(folder / "probe.json"), samples=checked,
                **launched(folder, lids=prior))


def screen_probe(folders, rows, prior=None, superseded=()):
    """Join the real two-phase screen results to every distinct portrait."""
    selected = {r["id"] for r in read(MOTION / "catalog/index.json")["portraits"]}
    pairs = read(MOTION / "faces/lids.json")
    voices = read(MOTION / "voices/index.json")
    seen, counts, reports = set(), Counter(), []
    if prior:
        # The later isolated test also covers any new contour refinements
        # on the originally compatible drawings. Do not mix earlier frames
        # into the re-tested subset, and never drop a changed donor.
        retested = {
            json.loads(s)["id"] for folder in folders if not old_lids(folder, prior)
            for s in (folder / "screen.jsonl").read_text("utf8").splitlines()
        }
        assert set(superseded) <= retested
        assert all(glasses(rows[key]) and rows[key]["character_id"] == "hiy" for key in retested)
        superseded = retested
    replaced = set()
    for folder in folders:
        log = folder / "screen.jsonl"
        assert not read(folder / "probe.json")["errors"]
        batch = [json.loads(s) for s in log.read_text("utf8").splitlines()]
        assert batch
        historical = old_lids(folder, prior)
        accepted = 0
        for entry in batch:
            key = entry["id"]
            if historical and key in superseded:
                assert key not in replaced
                replaced.add(key)
                continue
            if prior and not historical:
                assert key in superseded, key
            assert key in selected and key not in seen, key
            seen.add(key)
            accepted += 1
            assert not entry["failure"] and not entry["error"], key
            assert entry["first"] != entry["second"] and all(
                len(bytes.fromhex(entry[k])) == 32 for k in ("first", "second")), key
            f = rows[key]["facial"]
            eyes = [e for e in f["eyes"] if e["visible"] and not e["closed"]]
            blink = sum(bool(e.get("blink")) for e in eyes)
            gaze = sum(bool(e.get("gaze")) for e in eyes)
            mouth = f.get("mouth", {})
            lip = bool(mouth.get("visible") and mouth.get("speak"))
            peer = "portrait:asu02n" if key in ORIGINAL else pairs.get(key, [""])[0]
            expected = (blink, gaze, lip, peer)
            actual = tuple(entry[k] for k in ("blink_eyes", "gaze_eyes", "voice_face", "lid"))
            assert expected == actual, (key, expected, actual)
            counts.update(dict(portraits=1, blink=bool(blink), blink_eyes=blink, gaze=bool(gaze),
                               mouth=lip, has_closed_source=bool(peer),
                               matched_voice_and_mouth=lip and rows[key]["character_id"] in voices))
        reports.append(dict(tag=folder.name, read=len(batch), accepted=accepted, sha256=digest(log),
                            **launched(folder, lids=historical)))
    assert selected == seen, sorted(selected - seen)[:15]
    assert replaced == set(superseded)
    return dict(counts=counts, batches=reports, retested=sorted(replaced))


def old_lids(folder, prior):
    if prior and read(folder / "launch.json")["before"]["motion/faces/lids.json"] == digest(prior):
        return prior
    return None


def glasses_delta(prior, rows):
    old = read(prior)
    new = read(MOTION / "faces/lids.json")
    assert digest(prior) == read(Path(__file__).with_name("faces-r1j-audit.json"))["source"]["lids.json"]
    changed = {key for key in old.keys() | new.keys() if old.get(key) != new.get(key)}
    conflicts = {key for key in old if glasses(rows[key]) != glasses(rows[old[key][0]])}
    assert conflicts == changed, changed ^ conflicts
    for key in changed:
        assert glasses(rows[key])
        if key in new:
            assert glasses(rows[new[key][0]])
        else:
            f = rows[key]["facial"]
            assert f["eye_guard"] == "glasses_alignment"
            assert not any(e.get("blink") or e.get("gaze") for e in f["eyes"])
    return changed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--voice", type=Path)
    parser.add_argument("--frames", type=Path, nargs="+")
    parser.add_argument("--screens", type=Path, nargs="+")
    parser.add_argument("--prior-lids", type=Path, help="Previous same-person pair table before the glasses retest")
    args = parser.parse_args()
    assert __debug__ and (args.voice or args.frames or args.screens)
    output = {"portrait_sha256": digest(MOTION / "portraits/index.json"),
              "voice_sha256": digest(MOTION / "voices/index.json")}
    if args.voice:
        output["voice"] = voice_probe(args.voice)
    if args.frames or args.screens:
        rows = {r["id"]: r for r in read(MOTION / "portraits/index.json")["portraits"]}
        changed = glasses_delta(args.prior_lids, rows) if args.prior_lids else set()
        if args.prior_lids:
            output["superseded"] = sorted(changed)
            output["prior_lids_sha256"] = digest(args.prior_lids)
    if args.frames:
        output["frames"] = [drawing_probe(folder, rows, old_lids(folder, args.prior_lids), changed)
                            for folder in args.frames]
        latest = {k: batch["tag"] for batch in output["frames"] for k in batch["samples"]}
        output["distinct_triples"] = len(latest)
        output["latest_triples"] = dict(Counter(latest.values()))
        if changed:
            assert all(k[9:] in latest for k in changed)
    if args.screens:
        output["screen"] = screen_probe(args.screens, rows, args.prior_lids, changed)
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
