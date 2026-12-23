"""Audit the exact actor joins, drawing coordinates and playback curves.

Reads only the full-motion overlay and the referenced CUT-v1 resources. Does
not import assets, start Godot, modify a catalogue or synthesize test frames.
"""
from collections import Counter
from pathlib import Path
import argparse
import hashlib
import json
import math
from pair_lids import ORIGINAL, GLASS_OPEN, compatible, glasses


FULL = Path(__file__).resolve().parents[1]
OVERLAY = FULL / "project"
MOTION = OVERLAY / "motion"
CUT = FULL.parent / "project"
ASUKA = "res://actor/voice/asuka.wav"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def checked_path(name, original=False):
    assert ".." not in name and (name.startswith("res://motion/voices/") or
                                  original and name == ASUKA), name
    path = (CUT if name == ASUKA else OVERLAY) / name.removeprefix("res://")
    assert path.is_file() and path.resolve() == path
    return path


def check_voices(actors):
    voices = read(MOTION / "voices/index.json")
    counts = {}
    for actor, data in voices.items():
        assert actor in actors and data["voice_id"]
        sound = checked_path(data["audio"], actor == "asu" and data["voice_id"] == "ASU1159")
        assert sound.suffix in (".wav", ".ogg")
        assert actor == sound.stem or (actor == "asu" and data["audio"] == ASUKA)
        assert data["curve"] == "res://motion/voices/" + actor + ".json"
        levels = read(checked_path(data["curve"]))
        assert data["duration"] > 0 and data["hz"] == 100
        assert abs(data["duration"] * 100 + 1 - len(levels)) <= 2.0
        assert min(levels) == 0 and 0 < max(levels) <= 1 and levels[0] == levels[-1] == 0
        assert all(math.isfinite(v) for v in levels)
        counts[actor] = {"id": data["voice_id"], "points": len(levels)}
    return counts


def valid_rect(box, size):
    if len(box) != 4 or not all(map(math.isfinite, box)):
        return False
    x, y, w, h = box
    return x >= 0 and y >= 0 and w >= 4 and h >= 1 and x + w <= size[0] and y + h <= size[1]


def check_row(row, catalog, voices):
    assert row["eligible"] and catalog["eligible"]
    assert row["character_id"] == catalog["actor_id"] == catalog["character_id"]
    size = row["body"]["size"]
    assert size == catalog["size"]
    facial = row.get("facial", {})
    eyes = facial.get("eyes", [])
    enabled, traced, glances = 0, 0, 0
    for eye in eyes:
        if not eye.get("visible") or eye.get("closed"):
            continue
        if not (eye.get("blink") or eye.get("gaze")):
            continue
        assert valid_rect(eye["rect"], size), (catalog["id"], eye["rect"], size)
        if eye.get("gaze"):
            x, y, rx, ry = eye["iris"]
            assert 0 <= x < size[0] and 0 <= y < size[1] and min(rx, ry) > 1
            glances += 1
        if eye.get("blink"):
            enabled += 1
            if eye.get("upper") and eye.get("lower"):
                upper, lower = eye["upper"], eye["lower"]
                assert len(upper) == len(lower) >= 2
                assert all(math.isfinite(n) and 0 <= n <= size[1] for n in upper + lower)
                assert all(a < b for a, b in zip(upper, lower))
                traced += 1
    assert enabled <= 2 and glances <= 2
    mouth = facial.get("mouth", {})
    lip = bool(mouth.get("visible") and mouth.get("speak"))
    if lip:
        assert valid_rect(mouth["rect"], size), (catalog["id"], mouth.get("rect"), size)
        assert 0.0 <= mouth.get("opening", 0.0) <= 1.0
        assert -1.35 <= mouth.get("tilt", 0.0) <= 1.35
        if mouth.get("preserve"):
            assert .4 <= mouth.get("jaw", 1.) <= 1.
            if mouth.get("protect"):
                assert valid_rect(mouth["protect"], size)
    has_voice = row["character_id"] in voices
    return Counter({
        "rows": 1, "blink": bool(enabled), "blink_eyes": enabled,
        "traced_eyes": traced, "gaze": bool(glances),
        "mouth": lip, "voice": has_voice, "speaking_mouth": lip and has_voice,
        "blink_and_speech": bool(enabled) and lip and has_voice,
        "only_one_eye": enabled == 1,
        "preserve_lip": bool(mouth.get("preserve")),
        "unchanged_face": not (enabled or glances or (lip and has_voice)),
    })


def check_lids(rows, active, runtime):
    active = {key for key in active if runtime[key]["id"] == key}
    pairs = read(MOTION / "faces/lids.json")
    assert len((set(pairs) | ORIGINAL) - active) == 0
    assert not set(pairs) & ORIGINAL
    rim_rows = {key for key, row in rows.items() if glasses(row) and runtime[key]["id"] == key}
    assert not any(e.get("gaze") for k in rim_rows for e in rows[k]["facial"]["eyes"])
    assert (active & rim_rows) == (set(pairs) & rim_rows) <= GLASS_OPEN
    for source, (peer, s, x, y, arches, fringe) in pairs.items():
        original = rows[source]
        donor = rows[peer]
        assert original["character_id"] == donor["character_id"]
        assert compatible(original, donor, s), (source, peer)
        assert source in runtime and peer in runtime
        assert runtime[source]["id"] == source and runtime[peer]["id"] == peer
        assert runtime[source]["actor_id"] == runtime[peer]["actor_id"] == original["character_id"]
        eye_a = [e for e in original["facial"]["eyes"] if e["visible"]]
        eye_b = [e for e in donor["facial"]["eyes"] if e["visible"]]
        assert len(eye_a) == len(eye_b) == len(arches) == len(fringe)
        assert all(isinstance(bits, int) and 0 <= bits < 2**33 for bits in fringe)
        assert all(e["blink"] and not e["closed"] for e in eye_a)
        assert all(e["closed"] and e["condition"] == "closed" for e in eye_b)
        assert all(math.isfinite(t) for t in (s, x, y)) and .47 <= s <= 2.10
        assert all(.18 <= a <= 1.05 for a in arches)
        for a, b in zip(eye_a, eye_b):
            p, q, w, h = a["rect"]
            u, v, r, t = b["rect"]
            assert abs((p + w/2)*s + x - u - r/2) < .291*max(w*s, r)
            assert abs((q + h/2)*s + y - v - t/2) < .481*h*s
    return {
        "CUT_original": len(active & ORIGINAL),
        "registered_counterparts": len(pairs),
        "other_registered_curves": sorted(active - ORIGINAL - pairs.keys()),
        "distinct_closed_drawings": len({peer[0] for peer in pairs.values()}),
        "glasses_by_actor": Counter(rows[key]["character_id"] for key in sorted(rim_rows)),
        "glasses_blink": sorted(active & rim_rows),
        "glasses_alignment_guard": sorted(k for k in rim_rows
            if rows[k]["facial"].get("eye_guard") == "glasses_alignment"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-all", action="store_true", help="Require all selected drawings and the base library")
    args = parser.parse_args()
    assert __debug__, "Assertions must be enabled"
    catalogs = sorted((FULL / "catalog").glob("portraits*.jsonl"))
    rows = [json.loads(s) for path in catalogs for s in path.read_text("utf8").splitlines()]
    eligible = {r["id"]: r for r in rows if r["eligible"]}
    base = {k for k in eligible if not k.startswith("portrait:extra_")}
    screened = read(MOTION / "catalog/index.json")["portraits"]
    runtime = {}
    for row in screened:
        for key in [row["id"]] + row.get("alias_ids", []):
            assert key not in runtime and row["eligible"]
            runtime[key] = row
    actors = {r["actor_id"] for r in eligible.values()}
    voices = check_voices(actors)
    facial_rows = read(MOTION / "portraits/index.json")["portraits"]
    found, active = {}, set()
    by_actor, counts, displayed = {}, Counter(), Counter()
    for row in facial_rows:
        key = row["id"]
        assert key not in found
        found[key] = row
        data = check_row(row, eligible[key], voices)
        if key in runtime:
            assert runtime[key]["actor_id"] == row["character_id"]
            assert runtime[key]["size"] == row["body"]["size"]
            if runtime[key]["id"] == key:
                displayed.update(data)
        if data["blink"]:
            active.add(key)
        counts.update(data)
        by_actor.setdefault(row["character_id"], Counter()).update(data)
    missing = sorted(base - found.keys())
    if args.require_all:
        assert not missing, (len(missing), missing[:10])
        assert set(runtime) == set(found)
        assert counts["traced_eyes"] == counts["blink_eyes"]
        assert not any(row.get("quality") == "static" and row["facial"].get("mouth",{}).get("speak")
                       for row in found.values())
    lids = check_lids(found, active, runtime)
    sources = ["face.gd", "eyes.gdshaderinc", "portrait.gdshader", "voice.gd", "companion.gd", "lids.json"]
    print(json.dumps({
        "source": {s: digest(MOTION / "faces" / s) for s in sources},
        "tools": {s.name: digest(s) for s in sorted((FULL / "faces").glob("*.py"))},
        "catalog_sha256": {p.name: digest(p) for p in catalogs},
        "portrait_join_sha256": hashlib.sha256(json.dumps(screened, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
        "portrait_sha256": digest(MOTION / "portraits/index.json"),
        "voice_sha256": digest(MOTION / "voices/index.json"),
        "base_eligible": len(base), "extended_selected": len(found.keys() - base),
        "runtime": len(screened), "alias_count": len(runtime) - len(screened),
        "actors": len(actors), "voices": voices, "missing_voice": sorted(actors - voices.keys()),
        "declared_capabilities": counts, "after_alias_resolution": displayed, "eyelids":lids,
        "by_actor": by_actor, "base_unregistered": len(missing)
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
