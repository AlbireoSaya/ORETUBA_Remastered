"""Restricted original-size eye-chart repairs, relative to the installed blink05."""
from pathlib import Path
from hashlib import sha256
import json
import sys

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent
REPO = next(p for p in ROOT.parents if (p / "Galgame.md").is_file())
TEMP = Path("E:/Wingless-Eyelids-20261222b/skin")
ART = REPO / "成品/我们没有翅膀 重制版/formal_data"
OLD = ROOT.parents[1] / "eyelids-20261222"
BEFORE = ROOT.parents[1] / "eyelids-20261221"
EVENTS = OLD / "integration/r05/project/motion/events"
ORIGINAL = BEFORE / "integration/r07/project/motion/events"
BASE = "ea50d6224dd6e93f86c3829d0e64484488ac973095261fee7a067c84e15cff55"
PACK = "f61cef88f72b51373cf7bd7b14ffaad3a6be51e232466ce3bcecf31cb30ed06f"


def digest(data):
    return sha256(data).hexdigest()


def frozen(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        assert path.read_bytes() == data, path
    else:
        with path.open("xb") as fp:
            fp.write(data)


def write(path, obj):
    frozen(path, (json.dumps(obj, indent=2, ensure_ascii=False) + "\n").encode())


def read(path, sha=None):
    data = path.read_bytes()
    assert not sha or digest(data) == sha, path
    return json.loads(data)


MANIFEST = read(OLD / "integration/r05/manifest.json", BASE)
INDEX = read(EVENTS / "index.json", MANIFEST["files"]["motion/events/index.json"])["items"]
LINKS = read(ORIGINAL / "links.json")
CARDS = INDEX | read(ORIGINAL / "lids.json")


def source(name):
    d = CARDS[name]["iris_patch"]
    galleries = [v["image"] for v in LINKS["gallery"].values()
                 if v["id"] == name and v["image"]["size"] == d["size"]]
    if galleries:
        im, = galleries
        sha, path = im["sha256"], ART/im["file"]
    else:
        sha, = {v["sha"] for v in LINKS["story"].values() if v["id"] == name and v["size"] == d["size"]}
        path = ART / "image-library/objects" / sha[:2] / (sha + ".png")
    assert digest(path.read_bytes()) == sha
    x, y, w, h = d["region"]
    with Image.open(path) as image:
        assert list(image.size) == d["size"]
        crop = np.asarray(image.crop((x, y, x+w, y+h)).convert("RGB"))
    with (EVENTS / "iris.bin").open("rb") as stream:
        stream.seek(d["offset"])
        part = stream.read(d["bytes"])
    assert digest(part) == d["digest"]
    return np.frombuffer(part, "uint8").reshape(h, w, 4), crop, sha


def interpolate(plate, mask):
    """Constrain the small, damaged pixels to their intact perimeter colours."""
    v, u = np.where(mask)
    assert v.min() > 0 and u.min() > 0 and v.max()+1 < len(mask) and u.max()+1 < mask.shape[1]
    out = plate.astype("float64")
    for _ in range(900):
        mean = .25*(out[v-1, u]+out[v+1, u]+out[v, u-1]+out[v, u+1])
        diff = np.max(np.abs(mean-out[v, u]))
        out[v, u] = mean
        if diff < .0001:
            break
    assert diff < .0001
    return np.rint(out).astype("uint8")


def on_chart(name, part, image, version):
    x0, y0, w, h = CARDS[name]["iris_patch"]["region"]
    y, x = np.mgrid[y0:y0+h, x0:x0+w]
    rgba = part.copy()
    mask = rgba[:, :, 3] == 255
    plate = np.where(mask[:, :, None], part[:, :, :3], image)

    def box(a, b, c, d):
        return (a <= x) & (x <= c) & (b <= y) & (y <= d)

    def seam(lo, hi, xc, yc, above, below):
        center = np.interp(x, xc, yc)
        return (x >= lo) & (x <= hi) & (y >= center-above) & (y <= center+below)

    def repair(core, extend=False):
        if not extend:
            core = core & mask
        assert np.any(core) and np.isin(part[core, 3], (0, 255)).all()
        patch = interpolate(plate, core)
        assert patch[core, 0].min() >= 176 and patch[core, 1].min() >= 122
        rgba[core, :3] = patch[core]
        if extend:
            # Retain real light at every texel used for bilinear blending.
            guard = np.zeros_like(core)
            for j in (-1, 0, 1):
                for i in (-1, 0, 1):
                    guard |= np.roll(core, (j, i), axis=(0, 1))
            pad = guard & ~core & ~mask
            assert np.all(rgba[pad, 3] == 0)
            rgba[pad, :3] = image[pad]
            rgba[core, 3] = 255

    if name == "cg:cg_kob02":
        # Two lobes of the old inner nib, clear of the glint and hatching.
        corner = seam(660, 666, [660, 662, 664, 666], [274, 274, 271, 268], 2, 2)
        repair(corner, True)
    elif name in ("cg:yy_10", "cg:yy_10a"):
        if name == "cg:yy_10":
            # A single disconnected dark dot survives where the triangular
            # open corner used to touch the lash. Do not move the fringe.
            repair(box(295, 164, 299, 169), True)
            repair(seam(319, 335, [319, 325, 331, 335], [164, 162, 159, 157], 2.5, 2.5))
            repair(seam(233, 253, [233, 238, 244, 253], [201, 202, 201, 197], 2.4, 2.1))
        else:
            repair(box(293, 165, 298, 171), True)
            repair(seam(318, 335, [318, 325, 330, 335], [165, 163, 161, 159], 1.9, 2.2))
            repair(seam(233, 248, [233, 237, 244, 248], [203, 202, 199, 198], 2.2, 1.9))
        # Original highlights touch the bottom edge of the left crop.
        assert np.array_equal(rgba[y >= 205], part[y >= 205])
    elif name == "cg:e_yy_10a":
        # The full-resolution story chart contains its own shadow transition.
        # Interpolate it in native coordinates, not from the gallery crop.
        repair(seam(465, 497, [465, 477, 487, 497], [403, 402, 398, 394], 3.3, 3.0))
        repair(seam(642, 675, [642, 654, 662, 669, 675], [329, 325, 321, 316, 314], 4.2, 4.2))
    elif name == "cg:cg_har02b":
        repair(box(508, 240, 512, 244))
    elif name == "cg:cg_har02c":
        repair(box(512, 234, 514, 239))
    elif name == "cg:hiy12":
        # Source strands end just above the almost black upper brush.
        # Restore their last visible, coloured row and taper it over the
        # transition. The open iris is further down in the drawing.
        boundary = np.interp(x, [225, 228, 230, 232, 233, 236, 239, 241],
                             [19.8, 19.0, 19.1, 19.7, 19.5, 17.1, 18.5, 20.1])
        edge = np.clip((boundary-y+.6)/1.45, 0, 1)
        under = box(226, 16, 240, 20) & mask & (edge > 0)
        tint = image[np.minimum(y, np.where(x < 233, 17, 16))-y0, x-x0]
        rgba[under, :3] = np.rint(tint[under]*edge[under,None] +
                                  plate[under]*(1.-edge[under,None])).astype("uint8")
    elif name == "cg:hiy14a":
        # Three disconnected pieces left at the original canthi. The
        # nearby diagonal lock and the second eye are outside this set.
        repair(box(169, 187, 173, 190))
        repair(box(446, 145, 448, 147))
        repair(box(506, 114, 509, 118), True)
    elif name in ("cg:mis63", "cg:mis63a"):
        if name == "cg:mis63":
            repair(seam(567, 571, [567, 569, 570, 571], [128, 131, 133, 134], 2, 1.8))
        repair(box(288, 224, 291, 226))
        repair(seam(334, 338, [334, 336, 338], [198, 200, 201], 1.5, 1.5))
    elif name == "cg:ai_36":
        # A discontinuous string of sclera-coloured texels, on the
        # inside of the mask. Keep the bright glint lower on the cheek.
        repair(seam(437, 444, [437, 438, 440, 442, 444], [166, 166, 162, 159, 158], 1.4, 2.4))
    elif name == "cg:asu06":
        # The dark lock crosses the old lash. Follow its tangent while
        # preserving its centre and the pale gap between the two locks.
        limit=np.interp(y, [350, 351, 354, 356, 357, 358], [235.1, 235.29, 235.98, 236.34, 236.21, 235.26])
        edge=np.clip((x-limit+.64)/1.31, 0, 1)
        keep=box(235, 350, 237, 358) & mask
        brush=np.where((x >= 236)[:,:,None], plate[y-y0, 235-x0], plate)
        tone=plate[y-y0, 239-x0]
        rgba[keep,:3]=np.rint(brush[keep]*(1.-edge[keep,None])+tone[keep]*edge[keep,None]).astype("uint8")
    elif name == "cg:hiy71":
        # The white halo and red fringe of the open brush are adjacent.
        # Retain the actual white edge on the hair side.
        line=np.interp(y, [159, 162, 166, 170, 174, 178], [499., 498., 496.5, 495.9, 494.7, 493.])
        repair((y >= 159) & (y <= 179) & (x >= line-1.48) & (x <= line+1.44))
        if version >= "r09":
            # The pale rim follows the old upper lash, not the higher
            # crease. Stop on either side of the original foreground locks.
            repair(seam(549, 606, [549, 566, 579, 585, 590, 596, 601, 606],
                        [121, 119, 119, 121, 122, 125, 127, 130], 1.66, 2.24))
            repair(seam(498, 514, [498, 502, 506, 510, 514],
                        [161, 153, 146, 142, 138], 2.86, 2.69))
            side=np.interp(y,[157,161,165,168,171,174,177,179],
                             [500.2,498.7,496.84,495.89,494.83,493.81,492.58,492.4])
            repair((y>=157)&(y<=179)&(x>=side-2.32)&(x<=side+1.94),True)
    elif name == "cg:nar13a":
        repair(box(444, 290, 447, 295))
    elif name == "cg:nar66":
        repair(box(407, 188, 409, 193), True)
    elif name == "cg:nar66a":
        repair(box(405, 194, 407, 201), True)
    elif name == "cg:kob61":
        # The tiny bright chip is inside the original sclera. Its actual
        # cheek highlight is below this rectangle and must not change.
        repair(box(136, 295, 139, 300))
    elif name == "cg:yy_12":
        repair(seam(197, 220, [197, 202, 209, 215, 220], [194, 192, 188, 185, 182], 2.9, 2.45))
    elif name == "cg:mis64b":
        repair(seam(434, 465, [434, 440, 452, 465], [227, 230, 237, 244], 2.7, 1.0))
    elif name == "cg:yy_08":
        # At (161,116) the old upper contour survives as a single pale
        # brown texel, apart from both the closed tip and the spectacle rim.
        spot=box(161,116,161,116)
        assert int(plate[spot,1].item())==183
        repair(spot)
    elif name == "cg:cg_nar01a":
        repair(seam(260, 277, [260, 265, 270, 277], [312, 315, 318, 321], 3.85, 1.3))
    elif name == "cg:ai_38":
        # The gap falls inside the native mask bounds on bare cheek.
        # Extend just under the blink at its far left. Keep the tear well
        # outside this patch, and leave the original skin colour intact.
        bridge=box(371, 272, 394, 276) & ~mask
        assert np.all(image[bridge, 1]>=204)
        rgba[bridge,:3]=image[bridge]
        rgba[bridge,3]=255
    elif name == "cg:e_kob02":
        edge=(x+y==924) & (x>=649) & (x<=665) & mask
        assert part[edge,1].min()>=181
        opacity=.41*np.clip((666.-x)/6.,0,1)
        tint=np.roll(image,-1,axis=0)
        rgba[edge,:3]=np.rint((1.-opacity[edge,None])*part[edge,:3]+opacity[edge,None]*tint[edge]).astype("uint8")
    elif name in ("cg:hiy11", "cg:hiy11b"):
        # Taper the single old vertical ending, behind the long intact
        # stroke. The diagonal lock crossing the corner is source art.
        tip=box(282, 152, 283, 154) & mask
        weight=np.clip((y-151.76)/2.7,0.,.91)*np.clip((x-281.63),.0,1.)
        side=plate[y-y0,285-x0]
        rgba[tip,:3]=np.rint((1.-weight[tip,None])*plate[tip]+weight[tip,None]*side[tip]).astype("uint8")
        taper=box(316,145,317,147) & mask
        weight=np.clip((y-144.25)/2.8,0.,.88)*np.where(x==317,1.,.61)
        side=plate[y-y0,319-x0]
        rgba[taper,:3]=np.rint((1.-weight[taper,None])*plate[taper]+weight[taper,None]*side[taper]).astype("uint8")
    elif name == "cg:cg_asu05":
        # Wide story card, four independent actors. Each curve follows
        # a light streak inside the old painted mask, away from glints.
        repair(seam(529, 551, [529, 540, 551], [406, 396, 389], 3.5, 2.6))
        repair(seam(618, 663, [618, 626, 636, 646, 663], [317, 326, 332, 326, 315], 4.1, 3.5))
        repair(seam(321, 358, [321, 330, 340, 358], [687, 700, 700, 690], 3.5, 3.4))
        repair(seam(121, 156, [121, 128, 135, 149, 156], [829, 838, 840, 834, 827], 4., 3.6))
    elif name == "cg:nar07":
        repair(seam(840, 887, [840, 854, 869, 883, 887], [235, 234, 234, 235, 233], 6.4, 3.))
        repair(box(887, 213, 895, 230))
    elif name == "cg:xx_05":
        repair(seam(751, 795, [751, 757, 765, 774, 786, 795], [180, 186, 192, 189, 174, 164], 4.3, 3.7))
        repair(seam(404, 443, [404, 419, 433, 443], [661, 668, 662, 656], 4., 2.8))
    elif name == "cg:ai_37":
        # Two locks in the rear pair are flatter at their ends than in
        # the painting. Continue only their last two or three pixels.
        for a,b,c,d,rx in [(401.82,398.41,403.98,402.51,1.91),(476.31,376.97,475.94,380.83,1.57)]:
            dx,dy=c-a,d-b
            u=np.clip(((x-a)*dx+(y-b)*dy)/(dx*dx+dy*dy),0,1)
            dist=np.hypot(x-a-dx*u,y-b-dy*u)
            f=np.clip((rx*(1.-u)+.63-dist)/1.25,0,1)*np.clip((u+.08)*4,0,1)
            at=(f>.01)&mask
            color=plate[round(b)-y0,round(a)-x0]
            rgba[at,:3]=np.rint(plate[at]*(1.-f[at,None])+f[at,None]*color).astype("uint8")
    else:
        raise ValueError(name)
    return rgba


def atlas(names, version):
    data = bytearray()
    table, changes = {}, {}
    for name in names:
        d = CARDS[name]["iris_patch"]
        before, image, sha = source(name)
        after = on_chart(name, before, image, version)
        changed = np.any(after != before, axis=2)
        assert np.any(changed)
        assert np.all(after[:, :, 3] >= before[:, :, 3])
        y, x = np.where(changed)
        x += d["region"][0]
        y += d["region"][1]
        blob = after.tobytes()
        assert len(blob) == d["bytes"]
        table[name] = dict(d, digest=digest(blob), offset=len(data))
        changes[name] = dict(slot=CARDS[name]["iris_slot"], source=sha, old=d["digest"], new=digest(blob),
                             pixels=int(changed.sum()), alpha=int((before[:, :, 3] != after[:, :, 3]).sum()),
                             bounds=[int(q) for q in (x.min(), y.min(), x.max(), y.max())])
        data.extend(blob)
    return data, table, changes


FIRST = ["cg:cg_kob02", "cg:yy_10", "cg:yy_10a", "cg:e_yy_10a"]
FIFTH = ["cg:hiy14a", "cg:mis63", "cg:mis63a", "cg:ai_36", "cg:asu06", "cg:hiy71"]
SEVENTH = ["cg:nar13a", "cg:nar66", "cg:nar66a", "cg:kob61", "cg:yy_12", "cg:mis64b",
           "cg:cg_nar01a", "cg:ai_38", "cg:e_kob02", "cg:hiy11", "cg:hiy11b"]
EIGHTH = ["cg:cg_asu05", "cg:nar07", "cg:xx_05", "cg:ai_37"]


def build(version):
    assert __debug__ and sys.dont_write_bytecode and version in {"r01", "r02", "r03", "r04", "r05", "r06", "r07", "r08", "r09", "r10", "r11"}
    names = list(FIRST)
    edits = []
    if version >= "r02":
        sys.path.insert(0, str(ROOT))
        from strokes import second, third, fourth, fifth, sixth, eighth, ninth, eleventh, blocks
        names += ["cg:cg_har02b", "cg:cg_har02c", "cg:hiy12"]
        second()
        if version >= "r03":
            third()
        if version >= "r04":
            fourth()
        if version >= "r05":
            fifth()
            names += FIFTH
        if version >= "r06":
            sixth()
        if version >= "r07":
            names += SEVENTH
        if version >= "r08":
            eighth()
            names += EIGHTH
        if version >= "r09":
            ninth()
        if version >= "r10":
            names.append("cg:yy_08")
        if version >= "r11":
            eleventh()
        edits = blocks()
    data, table, changes = atlas(names, version)
    folder = ROOT/version
    write(folder/"edits.json", edits)
    write(folder/"patch.json", table)
    frozen(TEMP/version/"project/motion/events/iris.bin", data)
    report = dict(base=BASE, installed=PACK, atlas=digest(data),
                  edits=digest((folder/"edits.json").read_bytes()), table=digest((folder/"patch.json").read_bytes()),
                  changes=changes)
    write(folder/"measure.json", report)
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    build(sys.argv[1])
