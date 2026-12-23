"""Read-only preflight of the gallery's source-coordinate speech renderer.

Model the 128 paths used by the material. No artwork is rendered or written.
The numeric movement tests are structural, not an aesthetic acceptance test.
"""
from collections import Counter
from pathlib import Path
import argparse
import hashlib
import json
import numpy as np

HERE = Path(__file__).resolve().parent
SP = HERE.parent
STUDY = SP.parents[1]
BASE = STUDY / "project/motion"
FACE = SP / "project/motion/faces"
SOURCE = FACE / "speech.json"
SCRIPTS = ("face.gd", "portrait.gdshader", "speech.gd", "speech.gdshaderinc")
HELD = {"portrait:" + k for k in ("asu09", "hiy08", "kur04", "ten03")}
if not __debug__:
    raise RuntimeError("Assertions are required")


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ease(a, b, x):
    t = np.clip((x-a)/(b-a), 0, 1)
    return t*t*(3-2*t)


def paths(key, row, size):
    """Validate shape, displacement and monotonicity at the two extreme poses."""
    assert row["kind"] in ("line", "teeth", "cavity"), key
    native = row["kind"] == "cavity"
    tooth = row["kind"] == "teeth"
    u = np.linspace(0, 1, 128)
    x0, x1 = row["x"]
    w = x1-x0
    gap = row["gap"]
    assert 0 <= x0 < x1 <= size[0] and w >= 2 and gap > 0, key
    assert len(row["upper"]) == len(row["lower"]) >= 2, key

    def at(name, default=0):
        a = row.get(name)
        if a is None:
            return np.zeros_like(u) + default
        assert len(a) >= 2 and np.isfinite(a).all(), (key, name)
        return np.interp(u, np.linspace(0, 1, len(a)), a)

    a, b = at("upper"), at("lower")
    assert np.all(a <= b), key
    top, bottom = row.get("safe", (a-gap-3, b+gap*1.4+3))
    top = np.maximum(0, at("top", top))
    bottom = np.minimum(size[1], at("bottom", bottom))
    assert np.all((top < a) & (b < bottom)), key
    width = row.get("gate_width", .065)
    lift = row.get("lift", .24)
    enamel = row.get("enamel", 1)
    carry = row.get("carry", 0)
    assert .012 <= width <= .25 and 0 <= lift <= (1. if native else .7), key
    assert .12 <= enamel <= 1 and (enamel == 1 or tooth), key
    assert 0 <= carry <= w and (not carry or native), key
    gate = np.clip(at("gate", 1), 0, 1)*ease(0, width, np.minimum(u, 1-u))
    assert gate[0] == gate[-1] == 0 and gate.max() > 0, key
    depth = max(y-x for x, y in zip(row["upper"], row["lower"]))
    rest = row.get("rest", .095+.455*ease(.3, .62, depth/w))
    assert .04 <= rest <= .82, key
    extra = max(0, gap-depth)*(4*u*(1-u))**.78*gate
    if native:
        extra *= np.clip((b-a)/max(1, depth), 0, 1)
    rim = np.clip(w*.018, .72, 2.4)
    up = np.minimum(extra*lift, np.maximum(0, (a-top-rim)*.73))
    down = np.minimum(extra-up, np.maximum(0, (bottom-b-rim)*.73))
    stretch = 1-ease(.19, .33, depth/w) if native else 1.
    closing = (b-a)*(1-rest)*gate if native else np.zeros_like(u)
    dc, db = closing*lift, closing*(1-lift)
    # Pullback on the skin has derivative 1 - shift*f'(s)/(margin+shift).
    # Its minimum occurs halfway through a cubic smoothstep. Marked bands
    # travel rigidly; the remaining skin uses the bounded derivative below.
    upper_derivative = 1 - 1.5*dc/(a-top+dc)
    margin = bottom-b
    coeff = 1.5
    if carry:
        margin -= np.minimum(carry, np.maximum(0, margin-1))
        coeff = 1+.5*np.minimum(1, 1.8*margin/np.maximum(.001, db))
    lower_derivative = 1 - coeff*db/(margin+db)
    motion = closing+(up+down)*stretch+(1-enamel)*(b-a)*gate
    assert motion.max() > 0 and motion[0] == motion[-1] == 0, key
    assert np.all(top < a-up*stretch) and np.all(bottom > b+down*stretch), key
    if "turn" in row:
        cx, cy, theta = row["turn"]
        assert native and abs(theta) < np.pi*.5 and np.isfinite(row["turn"]).all(), key
        # Bounds contain the pullback too. Both shape edges stay strictly
        # between top and bottom; along the normal this image transform is linear.
        dx = x0+u*w-cx
        ct, st = np.cos(theta), np.sin(theta)
        for curve in (top, bottom):
            dy = curve-cy
            xx, yy = cx+ct*dx-st*dy, cy+st*dx+ct*dy
            assert .5 <= xx.min() and xx.max() <= size[0]-.5, key
            assert .5 <= yy.min() and yy.max() <= size[1]-.5, key
    if "protect" in row:
        x, y, dx, dy = row["protect"]
        assert 0 <= x < x+dx <= size[0] and 0 <= y < y+dy <= size[1], key
    return (float(upper_derivative.min()), float(lower_derivative.min()),
            float(motion.max()), float(motion[32:96].mean()))


def inspect(table, partial=False):
    idx = BASE / "catalog/index.json"
    reg = BASE / "portraits/index.json"
    voices = BASE / "voices/index.json"
    cat = {x["id"]: x for x in read(idx)["portraits"]}
    data = {x["id"]: x for x in read(reg)["portraits"]}
    sounds = read(voices)
    assert len(cat) == 1667 and cat.keys() == data.keys()
    assert {k for k, r in data.items() if not r["facial"]["mouth"]} == HELD
    items = read(table)
    missing = sorted(set(cat)-HELD-set(items))
    assert items and not set(items)-set(cat) and not set(items)&HELD
    assert partial or not missing, missing[:10]
    usage, donors, index = Counter(), Counter(), {}
    selected, fallback, no_voice = [], [], []
    for k, r in items.items():
        c, info = cat[k], data[k]
        assert c["eligible"] and info["eligible"] and (c.get("file") or c.get("recipe_id")), k
        assert c["size"] == info["body"]["size"] and c["actor_id"] == info["character_id"], k
        lips = info["facial"]["mouth"]
        assert lips["visible"] and lips["speak"], k
        x, y, w, h = lips["rect"]
        assert 0 <= x and 0 <= y and w >= 4 and h >= 1, k
        assert x+w <= c["size"][0] and y+h <= c["size"][1], k
        index[k] = paths(k, r, c["size"])
        usage[r["kind"]] += 1
        if c["actor_id"] not in sounds:
            no_voice.append(k)
        donor = r.get("donor")
        if donor:
            assert donor in items and items[donor]["kind"] == "cavity", (k, donor)
            assert "turn" not in items[donor], (k, donor)
            assert c["actor_id"] == cat[donor]["actor_id"] and r["kind"] != "cavity", (k, donor)
            x0, x1, y0, y1 = r.get("donor_band", (.115, .885, .15, .85))
            assert 0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1, k
            if "depth" in r:
                item = items[donor]
                px, py = r["depth"]
                assert item["x"][0]-2 <= px <= item["x"][1]+2, k
                assert min(item["upper"])-2 <= py <= max(item["lower"])+2, k
            donors[donor] += 1
        elif r["kind"] != "cavity":
            fallback.append(k)
        if r.get("carry") or r.get("gate_width"):
            selected.append(k)
    desc = ("upper_derivative", "lower_derivative", "peak_delta_px", "middle_half_mean_delta_px")
    minima = {label: min((round(v[i], 5), k) for k, v in index.items()) for i, label in enumerate(desc)}
    fold = {k: [round(v[0], 6), round(v[1], 6)] for k, v in index.items() if min(v[:2]) <= 0}
    return dict(profiles=len(items), coverage=len(cat), missing=len(missing), held=sorted(HELD),
                distribution=dict(usage), painted_refs=sum(donors.values()), distinct_refs=len(donors),
                fallback=sorted(fallback), silent=sorted(no_voice), corner_or_glint=len(selected),
                custom_counts={field: sum(field in r for r in items.values()) for field in
                    ("rest", "enamel", "split", "gate", "gate_width", "carry", "protect", "depth", "turn")},
                sampled_columns=128, minima=minima, deformation_review=fold,
                sha256={"speech.json": digest(table), "catalog": digest(idx),
                        "registrations": digest(reg), "voices": digest(voices),
                        **{n: digest(FACE/n) for n in SCRIPTS}})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--table", type=Path, default=SOURCE)
    parser.add_argument("--partial", action="store_true")
    args = parser.parse_args()
    info = inspect(args.table, args.partial)
    print(json.dumps(info, ensure_ascii=False, sort_keys=True, indent=2))
    if info["deformation_review"]:
        raise SystemExit(2)
