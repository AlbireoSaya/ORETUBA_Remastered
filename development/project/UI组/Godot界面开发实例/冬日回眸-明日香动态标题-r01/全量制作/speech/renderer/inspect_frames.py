"""Recheck captured frames in place. Never launches the game or saves images."""
from pathlib import Path
import argparse
import json
import re
from PIL import Image
import numpy as np
from inspect_geometry import STUDY, BASE, FACE, SCRIPTS, HELD, read, digest

ROOT = next(p for p in STUDY.parents if (p/"Galgame.md").is_file())
RELEASE = ROOT/"临时/Wingless-FullMotion-20261219/speech/release"
EYE_VIEWS = ("asu02", "asu02j", "asu02c")
PHASES = ("art", "end", "mute", "rest", "weak", "half", "peak")


def checked(label, window=(1080,810)):
    assert re.fullmatch(r"[a-z0-9_-]+", label)
    d = RELEASE/label
    result = read(d/"result.json")
    probe = read(d/"probe.json")
    actual = read(d/"actual.json")
    assert result["terminal"]["returncode"] == 0 and not result["terminal"]["timed_out"]
    assert result["terminal"]["cleanup_ok"] and result["source_unchanged"]
    assert not result["errors"] and not probe["errors"] and tuple(probe["window"]) == window
    signed = {f: digest(d/f) for f in ("actual.json", "probe.json", "result.json")}
    overlay = actual.get("overlay", {}).get("overlay", {})
    signed.update({k.split("/")[-1]: v for k,v in overlay.items() if k.startswith("motion/faces/")})
    return d, probe, signed


def eye_check():
    old, base, hist = checked("eyesbase")
    new, test, trial = checked("teeth01")
    assert read(old/"actual.json")["pack"] == "a70bac1c145e29e0e713e5817fb28cd74410b55d086968d21ac2f1c02e8ed2d4"
    frames = {}
    for expr, key in enumerate(EYE_VIEWS):
        for tick in (520, 850, 897):
            for amp in (0, 1):
                name = f"eye-{key}-{tick}-{amp}"
                a, b = base["records"][name], test["records"][name]
                assert a["id"] == b["id"] == "portrait:"+key
                assert a["t"] == b["t"] == tick/1000 and a["amp"] == b["amp"] == amp
                assert a["face"]["expression"] == expr and b["face"]["speech"] == 1
                assert all(b["face"][x] == y for x,y in a["face"].items())
                left, right = old/(name+".png"), new/(name+".png")
                assert digest(left) == a["png"] and digest(right) == b["png"]
                with Image.open(left) as first, Image.open(right) as second:
                    assert first.size == second.size == (1080, 810)
                    diff = np.abs(np.asarray(first, dtype=int)[:, :, :3] -
                                  np.asarray(second, dtype=int)[:, :, :3]).max(axis=2)
                y, x = np.where(diff > 1)
                bounds = [int(x.min()), int(y.min()), int(x.max()), int(y.max())] if len(x) else None
                assert not bounds or (x.min() >= 520 and x.max() <= 566 and y.min() >= 255 and y.max() <= 289)
                frames[name] = dict(blink=b["face"]["blink"], max_top_250=int(diff[:250].max()),
                                    more_than_one=len(x), bounds_inclusive=bounds)
    return {"eyesbase":hist, "teeth01":trial, "frames":frames}


def blocks(label):
    d, probe, hashes = checked(label)
    vis = probe["details"]["visibility"]
    assert hashes["speech.json"] == vis["speech"]
    index, raw = d/"mouth.jsonl", d/"mouth.rgb"
    assert digest(index) == vis["index"] and digest(raw) == vis["rgb"]
    assert raw.stat().st_size == vis["bytes"]
    rows = [json.loads(s) for s in index.read_text(encoding="utf-8-sig").splitlines()]
    assert len(rows) == len({r["id"] for r in rows}) == vis["requested"] == vis["count"]
    hashes.update({"mouth.jsonl":vis["index"], "mouth.rgb":vis["rgb"]})
    return {r["id"]:r for r in rows}, raw, hashes


def sample(blob, row, state):
    p = row["states"][state]
    assert p["bytes"] == row["roi"][2]*row["roi"][3]*3
    blob.seek(p["offset"])
    buf = blob.read(p["bytes"])
    assert len(buf) == p["bytes"]
    return buf


def trial():
    """Detect regressions from the rotated coordinate support on fixed controls."""
    prior, old, base = blocks("set03")
    test, new, candidate = blocks("lift01")
    controls = ("hiy07c", "ban01", "bok01", "asu02", "asu02j", "asu02c",
                "ban01e", "ban01h", "ban01a", "ai_01", "men01")
    assert len(test) == len(controls)+3
    with old.open("rb") as a, new.open("rb") as b:
        for name in controls:
            key = "portrait:"+name
            ref, cur = prior[key], test[key]
            for field in ("id", "sha256", "parts", "mode", "t", "roi", "center", "source_size"):
                assert ref[field] == cur[field], (key, field)
            for state in PHASES:
                assert ref["states"][state]["face"] == cur["states"][state]["face"], (key, state)
                assert sample(a, ref, state) == sample(b, cur, state), (key, state)
    return dict(set03=base, lift01=candidate, identical_controls=controls, phases=PHASES,
                exact_controls=len(controls)*len(PHASES))


def delivery(label, archive=False, predecessor=None):
    rows, raw, signed = blocks(label)
    cat = {r["id"]:r for r in read(BASE/"catalog/index.json")["portraits"]}
    voices = read(BASE/"voices/index.json")
    def source(name):
        path = FACE/name
        if archive and digest(path) != signed[name]:
            path = RELEASE/"history"/(signed[name]+path.suffix)
        assert digest(path) == signed[name], (label, name)
        return path
    speech = read(source("speech.json"))
    for k in SCRIPTS:
        source(k)
    coverage = None
    if predecessor:
        old = delivery(predecessor, archive=True)
        assert all(signed[k] == old["sha256"][k] for k in SCRIPTS)
        ref = RELEASE/"history"/(old["sha256"]["speech.json"]+".json")
        assert digest(ref) == old["sha256"]["speech.json"]
        before = read(ref)
        assert before.keys() == speech.keys()
        direct = {k for k in speech if before[k] != speech[k]}
        indirect = {k for k in speech if speech[k].get("donor") in direct} - direct
        assert direct and direct | indirect <= set(rows) <= set(cat), (direct | indirect) - set(rows)
        coverage = dict(base=predecessor, direct=sorted(direct), donor_users=sorted(indirect),
                        exact_inputs_from_base=len(cat)-len(rows),
                        base_table=old["sha256"]["speech.json"])
    else:
        assert len(rows) == 1667 and rows.keys() == cat.keys()
    phases, silent, changed, bound, corners, offsets = 0, 0, 0, 0, 0, []
    unvoiced = []
    with raw.open("rb") as file:
        for k, row in rows.items():
            item = cat[k]
            assert row["ready"] and row["mode"] == "panel" and row["t"] == .81, k
            assert row["source_size"] == item["size"] and row["actor"] == item["actor_id"], k
            assert row["sha256"] == item.get("sha256",""), k
            assert row["parts"] == [r["sha256"] for r in item.get("parts", [])], k
            assert row["available"] == (k not in HELD), k
            assert set(row["states"]) == set(PHASES)
            colors = {n: sample(file, row, n) for n in PHASES}
            assert colors["mute"] == colors["end"], k
            silent += 1
            for n, state in row["states"].items():
                offsets.append((state["offset"],state["bytes"]))
                phases += 1
                if n == "art":
                    assert state["orig"] and not state["face"]
                    continue
                if k in HELD:
                    assert not state["face"].get("can_speak") and state["mouth"] == 0
                    assert colors[n] == colors["end"]
                    continue
                profile, face = speech[k], state["face"]
                expected = k if profile["kind"] == "cavity" else profile.get("donor", "")
                assert face["can_speak"] and face["speech_kind"] == profile["kind"], k
                assert face["speech_source"] == expected, (k, expected, face["speech_source"])
                assert abs(face["speech_gap"]-profile["gap"]) < 1e-4
                assert state["voice"] == (n != "mute" and row["actor"] in voices)
                assert face["mouth"] == state["mouth"] == (state["q"] if state["voice"] else 0)
                assert face["speech"] == (state["speech"] if state["voice"] else 0)
            if k in HELD:
                continue
            bound += 1
            if row["actor"] not in voices:
                unvoiced.append(k)
                assert all(colors[p] == colors["end"] for p in PHASES if p != "art"), k
                continue
            assert colors["rest"] != colors["peak"], k
            changed += 1
            if speech[k].get("turn") or speech[k].get("lift") == 1:
                corners += 1
    last = 0
    for off, size in sorted(offsets):
        assert off == last
        last += size
    assert last == raw.stat().st_size
    assert bound == changed+len(unvoiced) == len(set(rows) & set(speech))
    result = dict(label=label, sha256=signed, all=len(rows), phases=phases,
                exact_mute=silent, bound=bound, turned_or_locked=corners, differing_extremes=changed,
                unvoiced=sorted(unvoiced), occluded=sorted(HELD & set(rows)))
    if coverage:
        result["delta"] = coverage
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--batch", help="Final 1667-item capture with the same renderer and table")
    p.add_argument("--archive", action="store_true",
                   help="Check a superseded test against archived exact source bytes")
    p.add_argument("--base", help="Full capture preceding a table-only revision")
    args = p.parse_args()
    data = delivery(args.batch, args.archive, args.base) if args.batch else dict(eyes=eye_check(), rotation=trial())
    print(json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2))
