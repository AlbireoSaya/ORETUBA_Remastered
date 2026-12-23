"""Measure lower-lash halos on matching native pixels of Windows captures.

This program only reads captured images. It does not simulate a shader or
infer the appearance of an unsampled frame. The older screenshot selects the
columns. The new screenshot is measured at those exact screen coordinates.
"""
from functools import lru_cache
from pathlib import Path
import csv
import json
import re
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import ROOT, REVIEWS, VERSIONS, STORY, LIGHT, digest, write_json

REPO = next(p for p in ROOT.parents if (p / "Galgame.md").is_file())
OLD = REPO / "临时/Wingless-Eyelids-20261221/qa"
NEW = REPO / "临时/Wingless-Eyelids-20261222/qa"
with REVIEWS.open(encoding="utf-8-sig") as f:
    ENTRIES = {r["picture_id"]: r for r in csv.DictReader(f, delimiter="\t") if r["picture_id"]}


@lru_cache(maxsize=None)
def result(job):
    receipt = json.loads((job / "complete.json").read_bytes())
    raw = (job / "lids/result.json").read_bytes()
    assert receipt["exit"] == 0 and digest(raw) == receipt["receipt"]["result.json"]
    data = json.loads(raw)
    assert data["ok"] and data["all_ages"] and not data["errors"]
    return data, receipt["receipt"]


def frames(job, tag, eye):
    data, checks = result(job)
    sample = data["samples"][tag]
    name = f"{tag}-eye{eye+1:02d}.png"
    path = job / "lids" / name
    assert digest(path.read_bytes()) == checks[name]
    assert sample["open"] == sample["return"]
    assert [p[1] for p in sample["phases_expected"]] == [0, .08, .17, .32, .5, .68, .8, .89, .95, 1, .68, .17, 0]
    x, y, w, h = sample["eyes"][eye]["box"]
    pixels = np.array(Image.open(path).convert("RGB"), dtype=np.int16)
    assert pixels.shape == (3*h, 4*w, 3)
    array = pixels.reshape(3, h, 4, w, 3).transpose(0, 2, 1, 3, 4).reshape(12, h, w, 3)
    assert np.array_equal(array[2], array[11]) and np.array_equal(array[5], array[10])
    return array, (x, y, w, h)


def align(left, right):
    a, (x, y, w, h) = left
    b, (u, v, r, s) = right
    l, t = max(x, u), max(y, v)
    r, d = min(x+w, u+r), min(y+h, v+s)
    assert l < r and t < d
    a = a[:, t-y:d-y, l-x:r-x]
    b = b[:, t-v:d-v, l-u:r-u]
    assert np.array_equal(a[0], b[0])
    return a, b, [l, t, r-l, d-t]


def columns(a, coloured=False):
    """Find old lower-lash ink with homogeneous cheek in both poses."""
    red, g, b = a.transpose(3, 0, 1, 2)
    h, w = red.shape[1:]
    y, x = np.mgrid[:h, :w]
    skin = (red > 231) & (g > 152) & (g-b > 5) & (red-b >= 10)
    if coloured:
        # Fixed before observing the coloured-light candidate. Cool grey
        # cheek and purple/red projected light need not have G > B.
        skin = (red > 194) & (g > 133) & (b > 118) & (red > b-14) & (red >= g-12)
    ink = np.maximum(red[9]-red[0], g[9]-g[0]) > 23
    target = ink & skin[9] & (y > .36*h) & (y < .88*h) & (x > .16*w) & (x < .88*w)
    line = np.where(target, y, -1).max(axis=0)
    u = np.flatnonzero((line > 10) & (line+9 < h))
    v = line[u]
    yy = v[:, None] + np.arange(-3, 9)
    xx = u[:, None]
    keep = np.all(skin[9, yy, xx] & skin[4, yy, xx], axis=1)
    keep &= np.abs(g[9, yy, xx][:, 0] - g[9, yy, xx][:, -1]) < 13
    return u[keep], v[keep]


def measure(a, u, v):
    if not len(u):
        return None
    # Take the largest absolute second vertical luma difference from
    # y-1 to y+6. A local linear light gradient contributes zero curvature.
    # Aggregate each result by column to separate corner dots from long rims.
    patch = a[[4, 9]][:, v[:, None]+np.arange(-3, 9), u[:, None]]
    luma = patch @ np.array([.211, .720, .069])
    edge = np.abs(np.diff(luma, n=2, axis=-1))[:, :, 1:9].max(axis=2)
    return np.percentile(edge, [50, 95, 100], axis=1).T.round(3).tolist()


def conserved(a, b):
    red, g, blue = a[0].transpose(2, 0, 1)
    y, _ = np.mgrid[:red.shape[0], :red.shape[1]]
    low = (y >= .8*red.shape[0]) & (np.max(np.abs(a[0]-a[9]), axis=2) <= 1)
    white = low & (red >= 251) & (g > 247) & (blue > 244)
    pink = low & (red > 250) & (g < 204) & (blue < 180)
    delta = np.max(np.abs(a-b), axis=(0, 3))
    return {name: [int(m.sum()), int(np.max(delta[m], initial=0))]
            for name, m in (("glint", white), ("blush", pink))}


def lighting(a, b):
    # Unoccluded cheek samples and print details, at least two pixels
    # from the moving fringe. No thresholds depend on the new capture.
    r, g, blue = a[0].transpose(2, 0, 1)
    y, _ = np.mgrid[:r.shape[0], :r.shape[1]]
    low = (r > 185) & (g > 116) & (blue > 105) & (y >= .53*r.shape[0])
    still = np.max(np.abs(a-a[:1]), axis=(0, 3)) == 0
    stable = np.lib.stride_tricks.sliding_window_view(np.pad(still, 2), (5, 5)).all(axis=(-1, -2))
    contrast = np.maximum(np.abs(a[0]-np.roll(a[0], 1, 0)),
                          np.abs(a[0]-np.roll(a[0], 1, 1))).max(axis=2)
    delta = np.abs(b-a)
    stats = {}
    for key, mask in (("stable", low & stable), ("detail", low & stable & (contrast >= 5))):
        stats[key] = [int(mask.sum()), int(np.max(delta[:, mask], initial=0))]
    # A 7x7 moving average estimates change to the broader illumination
    # across the eye and mouth of the colour gradient, including its edges.
    d = (b-a).astype("int32")
    integral = np.pad(d, ((0, 0), (1, 0), (1, 0), (0, 0))).cumsum(axis=1).cumsum(axis=2)
    means = integral[:, 7:, 7:] + integral[:, :-7, :-7] - integral[:, 7:, :-7] - integral[:, :-7, 7:]
    stats["max_mean_rgb_7x7"] = round(float(np.abs(means).max()/49), 4)
    return stats


def reference(row, shot):
    key = "剧情" if "uid" in shot else "图库"
    job, prefix = row[key+"采集"], row[key+"前缀"]
    if not job or not prefix:
        return None
    job = OLD / job
    old = result(job)[0]["samples"][prefix]
    if (old["source"], old["id"], old["name"]) != (shot["source"], shot["id"], shot["name"]):
        return None
    assert old["owners"] == shot["owners"]
    return job, prefix


def compare(job, version):
    assert re.fullmatch("[a-z0-9_-]+", job)
    path = NEW / job
    test = result(path)[0]
    selected = set(VERSIONS[version])
    if version >= "r04":
        selected |= {547, 550}
    records = []
    for key, shot in test["samples"].items():
        row = ENTRIES[shot["id"]]
        slot = int(row["槽位"])
        if slot not in selected or (slot in STORY and "uid" not in shot):
            continue
        old = reference(row, shot)
        for i, _ in enumerate(shot["eyes"]):
            record = dict(slot=slot, tag=key, eye=i+1, source=shot["source"], program=shot["shader"].split("/")[-1])
            current = frames(path, key, i)
            if old is None:
                record.update(reference=None, box=list(current[1]))
            else:
                before, after, box = align(frames(*old, i), current)
                u, v = columns(before, slot in LIGHT)
                delta = np.abs(before-after).max(axis=3)
                record.update(reference=old[0].name, original=old[1], box=box, columns=len(u),
                              before=measure(before, u, v), after=measure(after, u, v),
                              sample_hash=digest(np.stack([u, v]).astype("<i2").tobytes()),
                              protected=conserved(before, after), max_rgb=delta.max(axis=(1, 2)).tolist(),
                              changed=(delta > 0).sum(axis=(1, 2)).tolist())
                if slot in LIGHT:
                    record["lighting"] = lighting(before, after)
            records.append(record)
    assert records
    matches = [r for r in records if r["reference"]]
    scored = [r for r in matches if r["before"]]
    print(job, version, "cards", len({r["tag"] for r in records}), "eyes", len(records),
          "matched", len(matches), "scored", len(scored), "columns", sum(r["columns"] for r in scored))
    for index, pose in enumerate(("half", "closed")):
        changes = np.array([[r[k][index][0] for k in ("before", "after")] for r in scored])
        if len(changes):
            print(pose, "median of column medians", np.median(changes, axis=0),
                  "improved", np.sum(changes[:, 1] < changes[:, 0]))
    return dict(version=version, job=job, pck=test["pin"], complete=digest((path/"complete.json").read_bytes()),
                records=records)


if __name__ == "__main__":
    if not (__debug__ and sys.dont_write_bytecode):
        raise SystemExit("Use python -B -I -X utf8")
    revision = sys.argv[1]
    for job in sys.argv[2:]:
        report = compare(job, revision)
        write_json(ROOT / "evidence" / (revision + "-" + job + ".json"), report)
