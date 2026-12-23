"""Compare engine-buffer registrations, reference faces and unchanged eye pixels."""
from pathlib import Path
from collections import Counter
import argparse
import hashlib
import json
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from inspect_frames import checked


def stream_sha(p):
    h = hashlib.sha256()
    with p.open("rb") as src:
        for block in iter(lambda:src.read(1024*1024),b""):
            h.update(block)
    return h.hexdigest()


def landmarks(batch):
    path, info, receipt = checked(batch, (1440,1080))
    summary = info["details"]["landmarks"]
    assert not summary["failures"] and summary["ok"]
    index, blob = path/"landmarks.jsonl", path/"eyes.rgb"
    assert stream_sha(index) == summary["marks"]
    receipt.update({"eyes.rgb":stream_sha(blob), "landmarks.jsonl":summary["marks"]})
    rows = {}
    end = 0
    with index.open(encoding="utf8") as f:
        for line in f:
            row = json.loads(line)
            assert row["ready"]
            entry = row["eyes"]
            k = (row["id"],row["t"])
            assert k not in rows
            if entry.get("bytes", 0):
                assert entry["ok"] and entry["id"] == row["id"]
                assert entry["bytes"] == 3*entry["w"]*entry["h"]
                assert entry["offset"] == end
                end += entry["bytes"]
            rows[k] = row
    assert len(rows) == summary["count"] * len(summary["phases"])
    assert end == blob.stat().st_size
    return rows, blob, receipt


def pixels(src, row):
    e = row["eyes"]
    src.seek(e["offset"])
    p = src.read(e["bytes"])
    assert len(p) == e["bytes"]
    return np.frombuffer(p,dtype="uint8").astype("int16").reshape(-1,3)


BODY03 = ({"portrait:chi01"+s for s in "defgh"} |
          {"portrait:lr201"+s for s in "dfghi"} |
          {"portrait:men02"+s for s in ("","a","b")})


def compare(batch, baseline="parts02", body_framing_03=False):
    base, old_file, old_hash = landmarks(baseline)
    cur, new_file, new_hash = landmarks(batch)
    assert set(cur) <= set(base)
    counts = Counter()
    changed = set()
    donor_change = {}
    mismatched = []
    maximum = 0
    reframed = {}
    with old_file.open("rb") as a, new_file.open("rb") as b:
        for item, row in cur.items():
            k,title = item
            prior = base[item]
            for field in ("id", "mode", "parts", "sha256", "recipe_id", "size", "t"):
                assert prior[field] == row[field],(item,field)
            for field in ("blink","blink_eyes","eyes","gaze","gaze_eyes","cut","mouth","speech"):
                assert prior["face"].get(field) == row["face"].get(field), (item,field)
            previous = prior["face"].get("closed_source","")
            current = row["face"].get("closed_source","")
            if previous != current:
                donor_change[k] = [previous,current]
            eye = row["eyes"]
            for field in ("source_size","phase"):
                assert eye.get(field) == prior["eyes"].get(field), (item,field)
            if body_framing_03 and k in BODY03 and eye.get("bytes",0):
                # Whole-camera changes cannot be admitted into the byte
                # comparison. Preserve the exact two windows for inspection.
                for field in ("anchors","roi","scale","w","bytes"):
                    assert eye[field] != prior["eyes"][field],(item,field)
                reframed.setdefault(k,{})[eye["phase"]]={
                    "before":prior["eyes"]["roi"],"after":eye["roi"]}
                counts["body_framing_changed"]+=1
                continue
            for field in ("anchors", "roi", "scale", "w", "h", "bytes"):
                assert eye.get(field) == prior["eyes"].get(field), (item,field)
            if not eye.get("bytes",0):
                counts["no_eye_pixels"] += 1
                continue
            shift = np.abs(pixels(a,prior)-pixels(b,row)).max(axis=1)
            if not row["face"].get("blink"):
                counts["still"] += 1
                counts["still_exact"] += int(not shift.any())
                maximum = max(maximum,int(shift.max()))
                if (shift > 1).any():
                    mismatched.append([k,title,int((shift>1).sum()),int(shift.max())])
            elif shift.any():
                counts["animated_changed"] += 1
                changed.add(k)
            else:
                counts["animated_unchanged"] += 1
    if body_framing_03:
        assert set(reframed)==BODY03
        assert all(len(points)==5 for points in reframed.values())
    return {**({"reframed":reframed} if reframed else {}),"base":baseline, "trial":batch,"base_sha256":old_hash, "actual_sha256":new_hash,
            "records":len(cur),"items":len({k for k,t in cur}),"counts":dict(counts),
            "blink_changed":len(changed),"donors":donor_change,
            "still_max_channel":maximum,"still_more_than_one":mismatched}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("batch")
    p.add_argument("--base",default="parts02")
    p.add_argument("--body-framing-03",action="store_true",
                   help="Report the 13 documented body framing changes separately")
    args = p.parse_args()
    result = compare(args.batch,args.base,args.body_framing_03)
    print(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2))
    if result["still_more_than_one"]:
        raise SystemExit(2)
