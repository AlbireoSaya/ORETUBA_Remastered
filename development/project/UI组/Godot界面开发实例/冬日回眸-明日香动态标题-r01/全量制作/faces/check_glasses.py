"""Measure both lens edges and the bridge on real portrait probe frames.

Lens edges are sampled along Hiyoko's hand-checked lower rims, in unscaled
HIY05 pixels. The bridge alone survives a wrong donor, so it cannot establish
that the lenses have stayed attached.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image

from check_faces import FULL, MOTION, digest, read
from check_probe import launched
from pair_lids import GLASS_OPEN, glasses, registration, sample


def rim_values(pixels, row):
    scale, a, b = registration(row)
    offset = (pixels.shape[1] - row["body"]["size"][0]) / 2

    def at(x, y, channel):
        return sample(pixels[:, :, channel], (x+152)*scale + a + offset, y*scale + b)

    def contrast(x, y):
        # The lower rim is a thin peach stroke between the cheek and lens.
        # Keep away from the moving iris and allow small shifts of the fringe.
        centre = np.min([at(x, y+dy, 1) for dy in np.linspace(-1.35, 1.35, 7)], axis=0)
        field = np.maximum(at(x, y-4, 1), at(x, y+4, 1))
        return round(float(np.median(field - centre)), 2)

    x, y = np.meshgrid(np.arange(395,422)+.5, np.arange(241,257)+.5)
    bridge = int(np.count_nonzero(at(x, y, 2)-at(x, y, 0) > 8))
    left, inner, outer = np.arange(355,377), np.arange(429,446), np.arange(459,498)
    return [bridge, contrast(left, 287.5-(left-351)*.47), contrast(inner, 253.5+(inner-429)*.37),
            contrast(outer, 260.8-.0062*(outer-460)**2)]


def examine(folder, rows, checks):
    probe = read(folder / "probe.json")
    assert not probe["errors"]
    results = {}
    for key in sorted(checks):
        row = rows[key]
        assert row["character_id"] == "hiy" and glasses(row)
        states = []
        for n in range(3):
            stem = key.removeprefix("portrait:") + "-" + str(n)
            path = folder / (stem + ".png")
            entry = probe["records"][stem]
            assert entry["png"] == digest(path)
            assert entry["extra"]["gaze_eyes"] == 0
            with Image.open(path) as im:
                states.append(rim_values(np.asarray(im.convert("RGB")), row))
        # Check each side independently in both the half and closed phase.
        start = states[0]
        visible = min(start[1:]) >= 12 and all(
            q[0] >= .80*start[0] and all(s >= max(12., .50*r) for s,r in zip(q[1:], start[1:]))
            for q in states[1:])
        results[key] = dict(visible=visible, phases=states)
    return dict(batch=folder.name, sha256=digest(folder/"probe.json"), items=results)


def compare_selection(capture, prior, adjusted, checks):
    """The signed-off frames must be identical to the selected alternatives."""
    delta = read(FULL / "portraits/eyelid_delta.json")
    assert delta["candidate"] == digest(MOTION / "portraits/index.json")
    changed = {"portrait:" + key for key in delta["edits"]}
    assert changed <= GLASS_OPEN
    actual = read(capture / "probe.json")["records"]
    count = 0
    for folder, keys in ((prior, checks - changed), (adjusted, changed)):
        launched(folder)
        expected = read(folder / "probe.json")["records"]
        for key in sorted(keys):
            for n in range(3):
                stem = key.removeprefix("portrait:") + "-" + str(n)
                sha = digest(folder / (stem + ".png"))
                assert sha == expected[stem]["png"] == actual[stem]["png"], stem
                count += 1
    return dict(unchanged_batch=prior.name, unchanged=len(checks-changed),
                adjusted_batch=adjusted.name, adjusted=len(changed), identical_pngs=count,
                delta_sha256=digest(FULL / "portraits/eyelid_delta.json"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", type=Path, required=True)
    parser.add_argument("--negative", type=Path)
    parser.add_argument("--selection", type=Path, nargs=2, metavar=("PRIOR", "ADJUSTED"))
    args = parser.parse_args()
    assert __debug__
    rows = {r["id"]: r for r in read(MOTION / "portraits/index.json")["portraits"]}
    keep = {k for k, row in rows.items() if row["facial"].get("eye_guard") == "glasses_alignment"}
    checks = GLASS_OPEN | keep
    result = examine(args.capture, rows, checks)
    failures = sorted(k for k, item in result["items"].items() if not item["visible"])
    assert not failures, failures
    output = dict(metric=["blue_bridge_samples", "left_rim", "right_inner_rim", "right_outer_rim"],
                  tested=len(checks), moving=len(GLASS_OPEN), guarded=len(keep),
                  status=result, **launched(args.capture))
    if args.negative:
        problems = {"portrait:hiy05l", "portrait:hiy_e05x", "portrait:extra_hiy_023_v154"}
        negative = examine(args.negative, rows, problems)
        assert not any(i["visible"] for i in negative["items"].values())
        output["known_bad"] = negative
    if args.selection:
        output["selection"] = compare_selection(args.capture, *args.selection, checks)
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
