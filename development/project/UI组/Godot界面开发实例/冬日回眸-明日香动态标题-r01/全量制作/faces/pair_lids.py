"""Register a closed eyelid from another approved drawing of the same actor.

Do not write any art. The output is a set of coordinate transforms between
catalogue IDs. No fallback to a different person, outfit name or file prefix.
"""
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
import argparse
import json
import math
import os
import sys

import numpy as np
from PIL import Image


FULL = Path(__file__).resolve().parents[1]
ROOT = next(p for p in FULL.parents if (p / "Galgame.md").exists())
OUT = FULL / "project/motion/faces/lids.json"
ORIGINAL = {"portrait:asu02" + key for key in ("", "b", "c", "f", "g", "i", "j", "l", "m")}
# Lens and frame shape are part of the illustration. Only Hiyoko's four
# verified closed drawings share this bridge, rim and reflection geometry.
GLASS_DONORS = {"portrait:hiy" + suffix for suffix in ("05a", "05k", "06a", "06k")}
GLASS_OPEN = {"portrait:hiy" + pose + expression
              for pose in ("05", "06") for expression in ("", "b","c","d","f","g","h","i","j","l")}
GLASS_OPEN |= {"portrait:" + name for name in (
    "hiy_e08s", "hiy_e10s", "extra_hiy_021_v642", "extra_hiy_023_v69", "extra_hiy_023_v271")}


def glasses(row):
    return row.get("facial", {}).get("occlusion") == "glasses" or "眼镜" in row.get("outfit", "")


def compatible(source, target, zoom):
    if source["character_id"] != target["character_id"] or glasses(source) != glasses(target):
        return False
    if glasses(source):
        return source["id"] in GLASS_OPEN and target["id"] in GLASS_DONORS and .80 <= zoom <= 1.20
    return True


# Short brush strokes and raised eyebrows at the edge of the eye rectangle.
# Keep the measured coordinates for these independently registered pairs:
# peer, x offset, y offset, lowest allowed centre, maximum dark-column share.
NARROW = {
    "kab01h": ("kab01c", 0., 0., .245, .50),
    "kab02h": ("kab02c", 0., 0., .245, .50),
    "ten01d": ("ten01h", 0., 0., .245, .26),
    "ten02a": ("ten02b", 0., 0., .245, .26),
    "chi01g": ("chi01a", -1., 33., .245, .26),
    "extra_kaz_017_v1313": ("extra_kaz_015", -43.208, 0., .18, .26),
}


def load():
    rows = (FULL / "catalog/portraits.jsonl").read_text("utf8").splitlines()
    catalog = {r["id"]: r for r in map(json.loads, rows) if r.get("eligible") and r.get("file")}
    data = json.loads((FULL / "project/motion/portraits/index.json").read_text("utf8"))
    if any(r["id"].startswith("portrait:extra_") for r in data["portraits"]):
        sys.path.insert(0, str(FULL / "portraits"))
        from extra_basis import ALL_EXTRA
        for r in data["portraits"]:
            if r.get("eligible") and r["id"].startswith("portrait:extra_"):
                item = ALL_EXTRA[r["id"].split(":", 1)[1]]
                assert item["id"] == r["id"] and item["eligible"]
                catalog[item["id"]] = item
    runtime = json.loads((FULL / "project/motion/catalog/index.json").read_text("utf8"))
    aliases = {key for r in runtime["portraits"] for key in r.get("alias_ids", [])}
    return catalog, {r["id"]: r for r in data["portraits"] if r.get("eligible") and r["id"] not in aliases}


def registration(record):
    transform = record.get("registration", {}).get("transform")
    if transform:
        return transform
    # The native, hand-measured pilot is registered directly to its foot pivot.
    return 1., record["body"]["pivot"][0] - 600., 0.


def eyes(record):
    return [e for e in record.get("facial", {}).get("eyes", []) if e.get("visible")]


def sample(im, x, y):
    # Coordinates describe pixel boundaries. Colour samples are at half pixels.
    xi = np.clip(x - .5, 0., im.shape[1] - 1.001)
    yi = np.clip(y - .5, 0., im.shape[0] - 1.001)
    xx = xi.astype(int)
    yy = yi.astype(int)
    a = im[yy, xx] * (1. - xi + xx) + (xi - xx) * im[yy, xx + 1]
    b = im[yy + 1, xx] * (1. - xi + xx) + (xi - xx) * im[yy + 1, xx + 1]
    return a + (yi - yy) * (b - a)


def outside(art, rects):
    # Compare the forehead, side strands and cheeks. Leave out the moving
    # eyes, movable eyebrows, the lip area and any costume below the chin.
    xx, yy = [], []
    for x, y, w, h in rects:
        u, v = np.meshgrid(np.linspace(-.45, 1.45, 39), np.linspace(-1.4, 1.38, 33))
        outer = (v < -.78) | (v > 1.19) | (u < -.15) | (u > 1.15)
        xx.extend((x + w * u)[outer])
        yy.extend((y + h * v)[outer])
    x, y = np.floor(xx) + .5, np.floor(yy) + .5
    region = (x > 3) & (y > 3) & (x < art.shape[1] - 3) & (y < art.shape[0] - 3)
    for a, b, w, h in rects:
        region &= (x < a - .12*w) | (x > a + 1.12*w) | (y < b - .72*h) | (y > b + 1.13*h)
    x, y = x[region], y[region]
    before = sample(art, x, y)
    edge = abs(sample(art, x+2, y)-sample(art, x-2, y)) + abs(sample(art, x, y+2)-sample(art, x, y-2))
    weights = .35 + np.clip(edge/44., 0., 1.)
    return x, y, before, weights


def eye_shift(src, dest, art, rim, zoom):
    # A hand changes the foot pivot. A few portraits also move the entire
    # head. Locate these independently, without relaxing the silhouette test.
    def midpoint(row):
        r = np.asarray([e["rect"] for e in eyes(row)])
        return np.mean(r[:, :2] + .5*r[:, 2:], axis=0)

    dx, dy = np.rint(midpoint(dest) - zoom*midpoint(src)).astype(int)
    donor = art(dest["id"])
    x, y, before, weights = rim
    def loss(i, j):
        diff = abs(sample(donor, x*zoom+i, y*zoom+j) - before)
        return float(np.average(np.minimum(diff, 85.), weights=weights)), i, j

    _, x0, y0 = min(loss(i, j) for i in range(dx-12, dx+13, 3) for j in range(dy-15, dy+16, 3))
    _, x0, y0 = min(loss(i, j) for i in range(x0-3, x0+4) for j in range(y0-3, y0+4))
    return float(x0), float(y0)


def matched_head(src, dest, art, zoom, dx, dy):
    # Narrow eyes have little space between eyebrow and lashes. Validate
    # their projection on a second, independent forehead and temple region.
    rects = np.asarray([e["rect"] for e in eyes(src)])
    w = np.mean(rects[:, 2])
    y0 = np.mean(rects[:, 1] + .5*rects[:, 3])
    left = rects[:, 0].min()
    right = np.max(rects[:, 0] + rects[:, 2])
    x, y = np.meshgrid(np.linspace(left-.73*w, right+.73*w, 87), np.linspace(y0-1.9*w, y0+.57*w, 38))
    keep = (x < left-.34*w) | (x > right+.34*w) | (y < y0-.95*w)
    a, b = art(src["id"]), art(dest["id"])
    before = sample(a, x[keep], y[keep])
    after = sample(b, x[keep]*zoom+dx, y[keep]*zoom+dy)
    diff = abs(before-after)
    return np.mean(np.minimum(diff, 85.)) < 5.4 and np.mean(diff > 50.) < .028


def quality(src, dest, art, rim, repair=False):
    scale, a, b = registration(src)
    s, dx, dy = registration(dest)
    zoom = s / scale
    dx, dy = dx - a * zoom, dy - b * zoom
    if not .47 <= zoom <= 2.1 or not compatible(src, dest, zoom):
        return None
    if repair:
        dx, dy = eye_shift(src, dest, art, rim, zoom)
    # A different hand pose may share the same drawing of the head, but its
    # projection and the position of every visible eye must agree separately.
    for first, second in zip(eyes(src), eyes(dest)):
        x, y, w, h = first["rect"]
        p, q, sw, sh = second["rect"]
        if abs((x+w/2)*zoom + dx - p - sw/2) > .29 * max(w*zoom, sw):
            return None
        if abs((y+h/2)*zoom + dy - q - sh/2) > .48 * h*zoom:
            return None
    x, y, before, weights = rim
    if len(before) < 80:
        return None
    donor = art(dest["id"])
    local = NARROW.get(src["variant"])
    if local and (dest["variant"] != local[0] or abs(dx-local[1])+abs(dy-local[2]) > .003):
        local = None
    diff = abs(sample(donor, x*zoom + dx, y*zoom + dy) - before)
    border_score = float(np.average(np.minimum(diff, 85.), weights=weights))
    if border_score > 23.0 or np.mean(diff > 68) > .17:
        return None
    if border_score > 10.7 or np.mean(diff > 68) > .050:
        measured = local and border_score <= 19. and np.mean(diff > 68) < .135
        if not measured and not matched_head(src,dest,art,zoom,dx,dy):
            return None
    # Prefer the relaxed lower arc of a blink over an upturned laughing
    # eyelid. Never classify the original brow as a closed eye.
    penalties, arches = [], []
    for first in eyes(src):
        x, y, w, h = first["rect"]
        u, v = np.meshgrid(np.linspace(.235, .765, 23), np.linspace(.13, 1.10, 61))
        ink = sample(donor, (x + u*w)*zoom + dx, (y + v*h)*zoom + dy)
        # A dark complexion is not a solid eyelash. Compare the pigment
        # against this eye's own surrounding colour when the cheek is dark.
        ceiling = np.percentile(ink,92)
        if 70. < ceiling < 169.:
            ink = ink * (218. / ceiling)
        line = np.clip((148.-ink)/119., 0., 1.) ** 1.4
        strength = line.sum(0)
        if np.mean(strength > 2.2) < .65:
            return None
        centre = (v*line).sum(0)/(strength + .001)
        place = float(np.median(centre[strength > 2.2]))
        low, density = (local[3], local[4]) if local else (.245, .26)
        if place < low or place > 1.05 or np.mean(strength > 24.) > density:
            return None
        arches.append(round(place, 3))
        bow = np.median(centre[8:15]) - .5*(np.median(centre[:4]) + np.median(centre[-4:]))
        penalties.append(15*abs(place-.78) + 19*max(0., .012-bow))
    score = float(np.mean(penalties)) + border_score + abs(math.log(zoom))*4.5
    return score, [dest["id"], round(zoom, 7), round(dx, 3), round(dy, 3), arches]


def fringe(eye, donor, transform):
    """33 bits mark strands that continue below the top of the open eye.

    A narrow horizontal stroke in this band is usually a low eyebrow. Keep
    the current eyebrow there. Retain dark connected vertical strands instead.
    """
    s, dx, dy = transform
    x, y, w, h = eye["rect"]
    x, y, w, h = x*s+dx, y*s+dy, w*s, h*s
    xs = np.rint(x + np.linspace(.04, .96, 50)*w).astype(int)
    ys = np.floor(y + np.linspace(-.135, .195, 36)*h).astype(int)
    m = max(1, round(.088*h))
    if min(xs) < 0 or max(xs) >= donor.shape[1] or min(ys) < m or max(ys)+m >= donor.shape[0]:
        return 0
    pixels = donor[ys[:, None], xs].astype(float)
    edges = np.minimum(donor[ys[:, None]+m, xs], donor[ys[:, None]-m, xs])
    dark = (pixels < 150) & ((edges - pixels)/(pixels + 45.) > .38)
    if np.mean(dark.any(0)) > .64:
        return 0
    xs = np.rint(x + np.linspace(0., 1., 33)*w).astype(int)
    ys = np.floor(y + np.linspace(-.19, .185, 19)*h).astype(int)
    delta = max(1, round(.045*w))
    strip = np.clip(xs[:, None] + np.arange(-delta, delta+1), 0, donor.shape[1]-1)
    ink = donor[np.clip(ys[:, None, None], 0, donor.shape[0]-1), strip[None, :, :]] < 136
    line = (ink.any(2).mean(0) > .85) & (ink.mean((0, 2)) > .29)
    line = np.convolve(line.astype(int), np.ones(5), "same") > 0
    return sum(1 << j for j, keep in enumerate(line) if keep)


def register(catalog, data, subset):
    pairs = {}
    covered = Counter()
    donors = defaultdict(list)
    for name, row in data.items():
        if name not in catalog:
            continue
        assert catalog[name]["actor_id"] == row["character_id"]
        eye = eyes(row)
        if eye and all(e.get("closed") and e.get("condition") == "closed" for e in eye):
            donors[row["character_id"], len(eye)].append(row)

    @lru_cache(60)
    def art(name):
        if name.startswith("portrait:extra_"):
            from extra_basis import read_extra
            return np.asarray(read_extra(catalog[name]).convert("L"))
        path = ROOT / catalog[name]["file"]
        with Image.open(path) as source:
            assert list(source.size) == catalog[name]["size"]
            return np.asarray(source.convert("L"))

    for name, row in data.items():
        if subset and name not in subset:
            continue
        if name in ORIGINAL or not eyes(row) or not all(e.get("blink") for e in eyes(row)):
            continue
        if name not in catalog:
            continue
        actor = row["character_id"]
        rim = outside(art(name), [e["rect"] for e in eyes(row)])
        options = donors[actor, len(eyes(row))]
        results = (quality(row, other, art, rim) for other in options)
        result = min((r for r in results if r is not None), default=None)
        if not result:
            results = (quality(row, other, art, rim, True) for other in options)
            result = min((r for r in results if r is not None), default=None)
        if result:
            item = result[1]
            closed = art(item[0])
            item.append([fringe(e, closed, item[1:4]) for e in eyes(row)])
            pairs[name] = item
        elif glasses(row):
            raise ValueError("No verified matching frame. Keep the original eyes for " + name)
        covered[actor, bool(result)] += 1
    return pairs, covered


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--sample", nargs="+", help="Print matching IDs only, without publishing")
    mode.add_argument("--publish", action="store_true")
    mode.add_argument("--check", action="store_true", help="Rebuild and compare the table in memory")
    args = parser.parse_args()
    catalog, data = load()
    pairs, counts = register(catalog, data, {"portrait:" + s for s in args.sample or ()})
    if args.sample:
        print(json.dumps(pairs, indent=2, ensure_ascii=False))
    print("pairs", len(pairs), "candidates", sum(counts.values()))
    for actor in sorted({k for k, _ in counts}):
        print(actor, counts[actor, True], counts[actor, False])
    if args.publish or args.check:
        payload = (json.dumps(pairs, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf8")
        if args.check:
            if OUT.read_bytes() != payload:
                raise ValueError("The current artwork and annotations do not reproduce lids.json")
            print("lids.json matches byte for byte")
            return
        staged = OUT.with_suffix(".json.tmp")
        staged.write_bytes(payload)
        os.replace(staged, OUT)


if __name__ == "__main__":
    main()
