"""Independent RGBA digest check: read reference PNGs only, never emit an image."""
from pathlib import Path
import hashlib
import json
import sys
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
TEMP = ROOT / "临时/翼重制攻坚-20261212/chapters"
SOURCE = ROOT / "临时/OT全篇正式集成-r17/formal_data"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def rgba(part):
    path = SOURCE / ("media/%s/%s.png" % (part["sha"][:2], part["sha"]))
    if sha(path.read_bytes()) != part["sha"]:
        raise ValueError(f"Reference mismatch {path}")
    with Image.open(path) as image:
        return image.convert("RGBA").tobytes()


def reference(row):
    parts = row["parts"]
    base = parts.get("main", parts.get("base"))
    values = bytearray(rgba(base))
    if "patch" in parts:
        # Replace each RGBA row, including transparent pixels. No blending.
        x0, y0, x1, y1 = map(int, row["asset"]["geometry"]["patch_rect"])
        patch = rgba(parts["patch"])
        span = (x1-x0)*4
        for y in range(y1-y0):
            start = ((y0+y)*base["size"][0]+x0)*4
            values[start:start+span] = patch[y*span:(y+1)*span]
    normal = sha(values)
    word = row["asset"].get("ot_portrait_effect_word", 0)
    for channel, (scale, bias) in enumerate({
        0: (),
        5: ((129, 15), (128, 0), (120, 0)),
        6: ((126, -7), (128, -7), (115, 25)),
    }[word]):
        table = bytes(min(255, max(0, (i*scale+64)//128+bias)) for i in range(256))
        values[channel::4] = values[channel::4].translate(table)
    return {"sha":base["sha"], "tone":word, "raw":normal, "final":sha(values)}


def main(report):
    proof = json.loads((TEMP / "source-proof-r02.json").read_bytes())
    measured = json.loads(report.read_bytes())
    wanted = [reference(row) for rows in proof["recipes"].values() for row in rows]
    unmatched = [item for item in wanted if item not in measured["rasters"]]
    if unmatched or len(wanted) != len(measured["rasters"]) or len(wanted) != 40:
        raise ValueError(f"Mismatch: {unmatched}")
    if measured["rejected"] != 311 or measured["errors"]:
        raise ValueError("Negative controls failed")
    print(f"{len(wanted)} raw and {len(wanted)} rendered RGBA digests match ({sum(r['tone'] != 0 for r in wanted)} lit).")
    print(f"{measured['rejected']} negative controls rejected. Matrix SHA256 {sha(report.read_bytes())}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
