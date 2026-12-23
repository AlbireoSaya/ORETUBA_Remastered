"""WINGS-FULL-01. Read only the 79 approved original standing portraits.

Run with --check (default) to verify, or --build to materialize missing tables.
--baseline FILE compares the original blank IDs. --index FILE checks the consumer.
No texture is created or changed. All coordinates refer to original HD pixel edges.
"""
import argparse
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
P = HERE.parent
WORK = P.parents[3]
ROOT = WORK.parent.parent
HD = WORK / "资源组/美术统一_超分/立绘"
SCOPE = HERE / "scope.json"
CATALOG = P / "catalog/portraits.jsonl"
VERSION = "WINGS-FULL-01/mouth-extra-r01"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compact(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def lines(rows):
    return "".join(compact(row) + "\n" for row in rows).encode("utf-8")


def table(name, width):
    out = {}
    for ln, line in enumerate((HERE / name).read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line or line.startswith("#"):
            continue
        k, *cells = line.split("\t")
        require(len(cells) == width and k not in out, f"{name} row {ln}")
        out[k] = cells
    return out


def component(mask, sx, sy):
    """The seed is inside the painted cavity. Teeth and nearby skin stay separate."""
    require(bool(mask[sy, sx]), "mouth seed is not on the original cavity")
    pending = [(sx, sy)]
    seen = set(pending)
    while pending:
        x, y = pending.pop()
        require(0 < x < mask.shape[1]-1 and 0 < y < mask.shape[0]-1, "ink left search area")
        for j in range(y-1, y+2):
            for i in range(x-1, x+2):
                if mask[j, i] and (i, j) not in seen:
                    seen.add((i, j))
                    pending.append((i, j))
    return np.asarray(sorted(seen)).T


def make_mouth(cx, cy, w, h, tilt, opening, jaw, shape):
    result = dict(rect=[round(float(z), 2) for z in (cx-w/2, cy-h/2, w, h)],
                  tilt=tilt, opening=opening, shape=shape, visible=True, speak=True)
    if jaw is not None:
        result.update(preserve=True, jaw=jaw)
    return result


def measure(img, variant, seed):
    """Project a connected lip contour onto the measured axis and its normal."""
    sx, sy, t, opening, shape, feature, note = seed
    x, y, t = int(sx)-45, int(sy)-35, float(t)
    rgb = img[y:y+70, x:x+90, :3].astype(np.int32)
    r, g, b = rgb.transpose(2, 0, 1)
    value = 299*r + 587*g + 114*b
    mask = (value < 188000) | ((value < 219000) & (r-g > 44) & (g-b < 19))
    ix, iy = component(mask, 45, 35)
    require(320 <= ix.size <= 2300, "unexpected cavity area")
    xx = np.unique(ix)
    top = np.asarray([iy[ix == i].min() for i in xx])
    bottom = np.asarray([iy[ix == i].max() for i in xx])
    row = np.arange(70)[:, None]
    inside = (row > top) & (row < bottom)
    white = int(np.sum((rgb[:, xx].min(-1) > 211) & inside))
    require(feature != "teeth" or white > 2, f"lost enamel {sx},{sy}")
    c, s = math.cos(t), math.sin(t)
    dx, dy = ix+.5, iy+.5
    along, normal = c*dx+s*dy, -s*dx+c*dy
    u, v = (along.min()+along.max())/2, (normal.min()+normal.max())/2
    # Include the pixel footprint. The lower-lip accent remains separate.
    pad = abs(c)+abs(s)+1.2
    w, h = np.ptp(along)+pad, np.ptp(normal)+pad
    cx, cy = x+c*u-s*v, y+s*u+c*v
    below = rgb[iy.max()+1:iy.max()+9, 34:56].min(-1)
    bright = int((below > 238).sum())
    # A nearby independent glint must not be drawn into an expanded mouth.
    # These two shared expressions carry a lower lip glint on already pale skin.
    jaw = .91 if bright or variant in {"ai_01c", "ai_02c"} else None
    mouth = make_mouth(cx, cy, w, h, t, float(opening), jaw, shape)
    contour = dict(origin=[x+int(xx[0]), y], upper=top.tolist(), lower=bottom.tolist(),
                   ink_pixels=int(ix.size), white_inside=white, bright_below=bright)
    return mouth, feature, note, contour


def manual(mark):
    cx, cy, w, h, tilt, opening, jaw = map(float, mark[:7])
    shape, feature, note = mark[7:]
    return make_mouth(cx, cy, w, h, tilt, opening, jaw, shape), feature, note, None


def region(img, mouth, variant, cigarette):
    x, y, w, h = mouth["rect"]
    cx, cy = x + w/2, y + h/2
    angle = mouth["tilt"]
    c, s = math.cos(angle), math.sin(angle)
    require(0 <= mouth["opening"] <= 1 and -.65 <= angle <= .65, variant)
    require(mouth["shape"] in {"neutral", "surprised", "smile"}, variant)
    require(mouth["visible"] and mouth["speak"] and w >= 12 and h >= 6, variant)
    require((mouth.get("preserve") and .4 <= mouth["jaw"] <= 1) or
            ("jaw" not in mouth and mouth["opening"] >= .49), variant)
    hx, hy = (abs(c)*w + abs(s)*h)/2, (abs(s)*w + abs(c)*h)/2
    require(0 < cx-hx < cx+hx < img.shape[1] and 0 < cy-hy < cy+hy < img.shape[0], variant)
    yy, xx = np.mgrid[math.floor(cy-hy):math.ceil(cy+hy), math.floor(cx-hx):math.ceil(cx+hx)]
    dx, dy = xx+.5-cx, yy+.5-cy
    ux, uy = dx*c+dy*s, dy*c-dx*s
    active = (np.abs(ux) < w/2) & (np.abs(uy) < h/2)
    pixels = img[yy[active], xx[active]].astype(np.int32)
    alpha_min = int(pixels[:, 3].min())
    require(alpha_min == 255, f"{variant} reaches transparent fringe: {alpha_min}")
    r, g, b = pixels[:, :3].T
    light = (299*r + 587*g + 114*b) // 1000
    evidence = dict(alpha_min=alpha_min, luma_min=int(light.min()), luma_max=int(light.max()),
                    dark_pixels=int(np.sum(light < 135)), bright_pixels=int(np.sum(pixels[:, :3].min(-1) > 206)),
                    red_pixels=int(np.sum((r-g > 42) & (g-b < 25))))
    require(int(np.ptp(light)) >= 42, f"{variant} lacks strong edges")
    if cigarette:
        right, top, bottom = map(int, cigarette)
        gap = cx-hx-right
        require(mouth.get("preserve") and gap >= 2, f"{variant} touches cigarette")
        evidence.update(cigarette=[right, top, bottom], clearance_x=round(gap, 3))
    return evidence


def calculate():
    scope = json.loads(SCOPE.read_bytes())
    rows = scope["items"]
    manual_rows = table("marks.tsv", 10)
    seeded = table("seeds.tsv", 7)
    held = table("held.tsv", 2)
    smoking = table("cigarettes.tsv", 3)
    unique = {r["variant"] for r in rows}
    require(len(rows) == len(unique) == 79, "wrong input scope")
    require(set(manual_rows) | set(seeded) | set(held) == unique and
            len(manual_rows)+len(seeded)+len(held) == len(unique), "missing or duplicate decisions")
    require(set(smoking) == {k for k in unique if k.startswith("chi01")}, "unreviewed cigarette")
    require(set(held) == {"asu09", "kur04", "ten03", "hiy08"}, "occlusion list changed")
    catalog = {}
    with CATALOG.open(encoding="utf-8-sig") as source:
        for line in source:
            row = json.loads(line)
            if row["variant"] in unique:
                require(row["variant"] not in catalog, "duplicate source")
                catalog[row["variant"]] = row
    decisions, overrides = [], {}
    for base in rows:
        k, ident = base["variant"], base["id"]
        src = catalog[k]
        require(ident == "portrait:"+k and src["eligible"] is True and src["art_class"] == "立绘" and
                not src["reason"] and all(src[f] == base[f] for f in ("id", "actor", "size", "sha256")), ident)
        file = (ROOT / src["file"]).resolve(strict=True)
        require(file.parent == HD.resolve() and file.name.lower() == k+".png" and
                sha(file) == base["sha256"], f"{ident} has changed")
        data = dict(id=ident, actor=base["actor"], sha256=base["sha256"])
        if k in held:
            reason, note = held[k]
            data.update(decision="hold", reason=reason, note=note, mouth={})
        else:
            with Image.open(file) as im:
                require(im.mode == "RGBA" and list(im.size) == base["size"], ident)
                img = np.asarray(im)
                mouth, feature, note, contour = measure(img, k, seeded[k]) if k in seeded else manual(manual_rows[k])
                evidence = region(img, mouth, k, smoking.get(k))
                if contour:
                    evidence["contour"] = contour
                if feature == "teeth":
                    require(evidence["bright_pixels"] > 2, f"{k} lost teeth")
                data.update(decision="apply", method="contour" if contour else "measured",
                            feature=feature, note=note, mouth=mouth, evidence=evidence)
                overrides[ident] = mouth
        decisions.append(data)
    pilot = json.loads((HERE / "pilot.json").read_bytes())
    require(all(overrides.get(k) == v for k, v in pilot.items()), "pilot differs from master")
    accepted = [r for r in decisions if r["decision"] == "apply"]
    rejected = [r for r in decisions if r["decision"] == "hold"]
    summary = dict(version=VERSION, dataset=scope["cache_sha256"], total=len(rows),
                   apply=len(accepted), hold=len(rejected), method=Counter(r["method"] for r in accepted),
                   actors=Counter(r["actor"] for r in accepted), preserve=sum(bool(m.get("preserve")) for m in overrides.values()),
                   features=Counter(r["feature"] for r in accepted), min_cigarette_clearance=min(
                       r["evidence"]["clearance_x"] for r in accepted if "clearance_x" in r["evidence"]),
                   hold_ids=[r["id"] for r in rejected])
    return {"overrides.json": (compact(overrides)+"\n").encode(),
            "overrides.jsonl": lines(dict(id=r["id"], mouth=r["mouth"]) for r in accepted),
            "decisions.jsonl": lines(decisions), "held.jsonl": lines(rejected),
            "summary.json": (json.dumps(summary, ensure_ascii=False, indent=2)+"\n").encode()}, summary


def check_index(file, bundle):
    collection = json.loads(file.read_bytes())
    records = collection["portraits"] if isinstance(collection, dict) else collection
    index = {r["id"]: r for r in records}
    require(len(index) == len(records), "duplicate consumer ID")
    for line in bundle["decisions.jsonl"].splitlines():
        entry = json.loads(line)
        ident = entry["id"]
        require(ident in index and index[ident]["facial"]["mouth"] == entry["mouth"],
                f"{ident} consumer mismatch")


def check_baseline(file):
    # Other facial data can be remeasured by its owner. Bind our own inputs only.
    scope = json.loads(SCOPE.read_bytes())
    records = json.loads(file.read_bytes())
    expected = {r["id"]: r for r in scope["items"]}
    require(len(records) == len({r["id"] for r in records}) == scope["cache_total"],
            "wrong number of main portraits")
    missing = {r["id"]: r for r in records if r["facial"]["mouth"] == {}}
    require(set(missing) == set(expected), "blank mouth IDs changed")
    for ident, base in expected.items():
        record = missing[ident]
        require(record["eligible"] is True and record["actor"] == base["actor"] and
                record["variant"] == base["variant"] and record["body"]["size"] == base["size"], ident)
    print("baseline blank IDs matched", len(missing), sha(file))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--check", action="store_true")
    actions.add_argument("--build", action="store_true")
    parser.add_argument("--index", type=Path)
    parser.add_argument("--baseline", type=Path)
    args = parser.parse_args()
    if args.baseline:
        check_baseline(args.baseline)
    bundle, summary = calculate()
    for name, payload in bundle.items():
        dest = HERE / name
        if args.build and not dest.exists():
            with dest.open("xb") as handle:
                handle.write(payload)
        require(dest.read_bytes() == payload, f"output mismatch: {name}")
    print(compact(summary))
    if args.index:
        check_index(args.index, bundle)
        print("consumer matched", summary["total"], sha(args.index))
    print("overrides.json", sha(HERE/"overrides.json"))


if __name__ == "__main__":
    main()
