"""Verify the real-time blink probes against the signed eye measurements.

Only recorded raw buffers enter this check. No image synthesis or playback.
"""
from pathlib import Path
from collections import Counter,defaultdict
import argparse,json,hashlib
import numpy as np
from inspect_eyes import checked,pixels,stream_sha

def timeline(label):
    path,info,stamp=checked(label,(1440,1080))
    stats=info["details"]["naturaleyes"]
    assert stats["ok"] and not stats["failures"]
    index=path/"landmarks.jsonl"; blob=path/"eyes.rgb"
    assert stream_sha(index)==stats["marks"]
    stamp.update({"eyes.rgb":stream_sha(blob),"landmarks.jsonl":stats["marks"]})
    rows={};last=0
    times=[round(t*60) for t in stats["phases"]]
    assert times==list(range(46,76))
    with index.open(encoding="utf8") as src:
        for line in src:
            row=json.loads(line)
            assert row["ready"]
            eye=row["eyes"]
            assert eye.get("ok") and eye["id"]==row["id"] and eye["available"]
            assert eye["offset"]==last and eye["w"]*eye["h"]*3==eye["bytes"]
            last+=eye["bytes"]
            t=round(row["t"]*60); key=row["id"],t
            assert t in times and abs(t/60-row["t"])<1e-7
            assert key not in rows
            assert row["face"].get("fringe_status")!="held"
            assert abs(eye["blink"]-row["face"]["blink"])<1e-7
            rows[key]=row
    assert last==blob.stat().st_size
    assert len(rows)==stats["gpu_frames"]==stats["count"]*len(times)
    return rows,blob,stamp

def compare(label,baseline="blink01"):
    base,old,signed=timeline(baseline)
    now,blob,trial=timeline(label)
    assert set(base)==set(now)
    counts=Counter();changed=defaultdict(list);samples=Counter()
    signatures={}
    with old.open("rb") as a,blob.open("rb") as b:
        for (name,n),row in now.items():
            prev=base[name,n]
            for k in ("parts","id","size","mode","recipe_id","sha256","t"):
                assert row[k]==prev[k],(name,n,k)
            for k in ("anchors","scale","roi","w","h","bytes","source_roi","phase"):
                assert row["eyes"].get(k)==prev["eyes"].get(k),(name,n,k)
            for k in ("blink","blink_eyes","gaze","gaze_eyes","mouth","speech","speech_source","cut"):
                assert row["face"].get(k)==prev["face"].get(k),(name,n,k)
            if row['face'].get("blink")==0.0:
                phase="open"
            elif row["face"]["blink"]>.98:phase="closed"
            else:phase="moving"
            counts[phase]+=1
            diff=np.abs(pixels(a,prev)-pixels(b,row))
            maximum=int(diff.max())
            if maximum>0:
                changed[name].append(n);samples[n]+=1
                counts[phase+"_changed"]+=1
            if phase=="open":assert maximum==0,(name,n,maximum)
            signature=tuple(row["face"].get(k) for k in ("closed_source","fringe_source","fringe_status"))
            assert signatures.setdefault(name,signature)==signature
            if n==51 and row["face"]["blink_eyes"]:
                assert .34<row["face"]["blink"]<.355
    return {"base":baseline,"trial":label,"base_inputs":signed,"current_inputs":trial,"people":len(signatures),"frames":len(now),"counts":dict(counts),"frames_changed":dict(changed),"per_frame":dict(samples),"sources":signatures}

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("label")
    ap.add_argument("--base",default="blink01")
    args=ap.parse_args()
    print(json.dumps(compare(args.label,args.base),indent=2,sort_keys=True,ensure_ascii=False))
