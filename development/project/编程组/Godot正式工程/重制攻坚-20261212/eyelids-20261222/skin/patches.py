"""Repair residual lower-lash corners in existing RGBA crops."""
import hashlib
import json

import numpy as np
from PIL import Image


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def relax(layer, mask):
    # Solve against the colour on the unmodified contour, with no constant
    # skin tone, ported line art, or sampling of the open iris or sclera.
    y, x = np.where(mask)
    assert x.min() > 0 and x.max() < layer.shape[1] - 1
    assert y.min() > 0 and y.max() < layer.shape[0] - 1
    out = layer.astype("float64")
    for _ in range(192):
        near = (out[y-1, x] + out[y+1, x] + out[y, x-1] + out[y, x+1]) * 0.25
        diff = np.max(np.abs(out[y, x] - near))
        out[y, x] = near
        if diff < 0.0001:
            break
    return np.rint(out).astype("uint8")


def correct(slot, part, desc, image, version):
    x0, y0, w, h = desc["region"]
    y, x = np.mgrid[y0:y0+h, x0:x0+w]
    rgba = np.frombuffer(part, "uint8").reshape(h, w, 4)
    result = rgba.copy()
    enabled = rgba[:, :, 3] == 255
    original = image[y0:y0+h, x0:x0+w]
    plate = np.where(enabled[:, :, None], rgba[:, :, :3], original)
    if slot == 547:
        # Five dark residual texels sit on y=x-357. The tiny white reflection
        # left of this trace and the pink hatching are outside this corridor.
        gap = (x >= 627) & (x <= 633) & (np.abs(y - x + 357) <= 1)
        assert enabled[gap].all()
        guard = gap
    elif slot == 550:
        # The gallery and the sharper story texture differ mostly on the
        # inside of this V. Cross the bright ringing on both sides, retaining
        # a one-texel gutter of real cheek before the alpha boundary.
        bottom = np.interp(x, [528, 534, 538, 541, 543, 549, 556, 560],
                              [209, 214, 217, 219, 215, 208, 202, 198])
        offset = y - bottom
        gap = (x >= 529) & (x <= 558) & (offset >= -3) & (offset <= 4)
        guard = (x >= 528) & (x <= 559) & (offset >= -3) & (offset <= 5)
        if version >= "r05":
            # The right-hand limit of alpha also clips the closing brush.
            # Keep the original coverage and RGB at and beyond x=553,
            # clearing the full 80–100% sweep of the moving corner.
            taper = np.clip(x - 548, 0, 2)
            gap &= (x <= 550) & (offset <= 4-taper)
            guard &= (x <= 551) & (offset <= 5-taper)
        # Do not let linear filtering mix in arbitrary transparent texels.
        outer = np.zeros_like(guard)
        for j in (-1, 0, 1):
            for i in (-1, 0, 1):
                outer |= np.roll(guard, (j, i), axis=(0, 1))
        assert np.isin(rgba[outer, 3], [0, 255]).all()
        padding = outer & ~enabled
        assert np.all(original[padding & ~gap, 0] >= 248)
        result[padding, :3] = original[padding]
        result[guard, 3] = 255
    elif slot in (1079, 1080):
        # The companion's oblique eye is identical in MIS72 and MIS72A.
        # Its original lower tip bled into the open-drawing antialiasing.
        # Reconnect the surrounding cheek without changing coverage or the
        # thin grey bang, which is in a separate part of the crop.
        gap = enabled & (x >= 616) & (x <= 622) & (y >= 113) & (y <= 119)
        assert np.all(plate[gap, 1] >= 210) and np.any(plate[gap, 1] <= 220)
        guard = gap
    else:
        raise ValueError(slot)
    surface = relax(plate, gap)
    assert np.all(surface[gap, 0] >= 248) and np.all(surface[gap, 2] > 160)
    result[gap, :3] = surface[gap]
    dirty = np.any(rgba != result, axis=2)
    if slot == 550 and version >= "r05":
        assert not dirty[x >= 553].any()
    assert np.any(dirty) and np.isin(result[dirty, 3], [0, 255]).all()
    assert np.all((rgba[:, :, 3] == result[:, :, 3]) |
                  ((rgba[:, :, 3] == 0) & (result[:, :, 3] == 255)))
    facts = dict(slot=slot, before=desc["digest"], after=sha(result.tobytes()),
                 count=int(dirty.sum()), added_alpha=int((~enabled & guard).sum()),
                 bounds=[int(q) for q in (x[dirty].min(), y[dirty].min(),
                                         x[dirty].max(), y[dirty].max())])
    return result.tobytes(), facts


def prepare(events, version):
    game = next(p for p in events.parents if (p / "Galgame.md").is_file())
    art = game / "成品/我们没有翅膀 重制版/formal_data"
    cards = json.loads((events / "index.json").read_bytes())["items"]
    cards.update(json.loads((events / "lids.json").read_bytes()))
    gallery = json.loads((events / "links.json").read_bytes())["gallery"]
    output = bytearray()
    changes = {}
    facts = []
    plan = (547, 550, 1079, 1080) if version >= "r05" else (547, 550)
    for slot in plan:
        key, card = next((k, v) for k, v in cards.items() if v.get("iris_slot") == slot)
        image = next(v["image"] for v in gallery.values() if v["id"] == key)
        path = art / image["file"]
        assert sha(path.read_bytes()) == image["sha256"]
        desc = card["iris_patch"]
        with (events / "iris.bin").open("rb") as stream:
            stream.seek(desc["offset"])
            part = stream.read(desc["bytes"])
        assert sha(part) == desc["digest"] and image["size"] == desc["size"]
        new, detail = correct(slot, part, desc, np.asarray(Image.open(path).convert("RGB")), version)
        assert len(new) == len(part)
        changes[key] = dict(desc, digest=sha(new), offset=len(output))
        output.extend(new)
        facts.append(dict(detail, art=image["sha256"]))
    return bytes(output), changes, facts
