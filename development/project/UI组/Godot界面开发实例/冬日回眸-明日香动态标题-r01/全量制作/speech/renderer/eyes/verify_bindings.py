"""Check the complete per-frame face bindings in a recorded study run.

Read-only. Run with -B from this directory. For an isolated overlay use
--overlay path/to/motion/faces. Lip profiles always come from the release
table. No renderer, engine or hardware device is touched.
"""
import argparse
from collections import Counter
from pathlib import Path
import json
import numpy as np
from inspect_eyes import landmarks, pixels
from inspect_frames import FACE, digest, read


SPECIAL = {"portrait:asu02"+s for s in ("","b","c","f","g","i","j","l","m")}
TRADITIONAL = {"portrait:men"+s+t for s in ("01","02") for t in ("","a","b")}
HIDDEN = {"portrait:"+s for s in ("asu09","hiy08","kur04","ten03")}
EYE_FILES = ("companion.gd","eyes.gdshaderinc","portrait.gdshader","face.gd","lids.json","joins.json")
LIP_FILES = ("speech.json","speech.gd","speech.gdshaderinc")
POSITIONS = {.52,.85,.925,1.8,3.7,5.5}


def verify(batch,overlay,expected_count=1667):
    stored,blob,stamp=landmarks(batch)
    for name in EYE_FILES:
        assert digest(overlay/name)==stamp[name],name
    for name in LIP_FILES:
        assert digest(FACE/name)==stamp[name],name
    lids=read(overlay/"lids.json")
    joins=read(overlay/"joins.json")
    speech=read(FACE/"speech.json")
    selected={key for key,t in stored}
    assert len(selected)==expected_count
    assert len(stored)==len(selected)*len(POSITIONS)
    if expected_count==1667:
        assert set(speech)|HIDDEN==selected and not set(speech)&HIDDEN
        assert set(lids)<=selected and set(joins)<=set(lids)
    marked={}
    counters=Counter()
    count_min={}
    for key in sorted(selected):
        spec=joins.get(key,{})
        paired=lids.get(key)
        second=spec.get("cover") if isinstance(spec,dict) else None
        first=paired[0] if paired else ("portrait:asu02n" if key in SPECIAL else "")
        marks=stored[(key,.52)]["face"]
        if key in HIDDEN:
            assert all(not stored[(key,t)]["face"] for t in POSITIONS)
            counters["hidden"]+=1
            continue
        assert marks and marks["can_speak"] and key in speech,key
        counters["mouth_sources"]+=1
        if key in joins:
            counters["paired"]+=1
            counters["individual_eyes"]+=marks["blink_eyes"]
        elif key in lids:
            counters["spectacles"]+=1
        elif key in SPECIAL:
            counters["legacy_brush"]+=1
        elif key in TRADITIONAL:
            counters["procedural"]+=1
        else:
            counters["original_eyes"]+=1
        if second:
            counters["registered_fringe"]+=1
        if isinstance(spec,dict) and spec.get("tears"):
            counters["visible_tears"]+=1
        if marks["gaze_eyes"]:
            counters["gaze"]+=1
        if marks["blink_eyes"]:
            counters["blink"]+=1
        assert bool(marks["blink_eyes"])==bool(first or key in TRADITIONAL),key
        for t in POSITIONS:
            row=stored[(key,t)]
            face=row["face"]
            assert row["id"]==key and row["t"]==t
            assert face["closed_source"]==first,(key,t,first,face["closed_source"])
            assert face["fringe_source"]==(second[0] if second else ""),(key,t)
            assert face["fringe_status"]==("matched" if second else "original"),(key,t)
            assert face["speech_kind"]==speech[key]["kind"],(key,t)
            assert face["speech_source"]==marks["speech_source"],(key,t)
            assert face["blink_eyes"]==marks["blink_eyes"]
            if face["blink_eyes"]:
                if t==.85: assert .33<face["blink"]<.36
                if t==.925: assert face["blink"]>.98
            assert bool(row["eyes"].get("bytes",0))==(t!=5.5)
        marked[key]=bool(marks["blink_eyes"])
    # Compare real frames to the same actor's open pose, never to a
    # pre-rendered donor. Gaze can also move within this rectangle, so
    # the changed-pixel counts are a sanity check, not a quality grade.
    with blob.open("rb") as src:
        for t in (.85,.925):
            changes=[]
            for key,moves in marked.items():
                if not moves:continue
                a,b=stored[key,.52],stored[key,t]
                # The breathing scale changes by sub-pixels. Compare a
                # common neighbourhood at the recorded centre of each eye.
                def sample(f):
                    r=f["eyes"]
                    img=pixels(src,f).reshape(r["h"],r["w"],3)
                    points=np.rint(np.array(r["anchors"])-r["roi"][:2]).astype(int)
                    assert len(points)>0,key
                    dx=np.arange(-12,13)
                    xx=points[:,0,None,None]+dx[None,None,:]
                    yy=points[:,1,None,None]+dx[None,:,None]
                    return img[yy.clip(0,r["h"]-1),xx.clip(0,r["w"]-1)]
                delta=np.max(np.abs(sample(a)-sample(b)),axis=-1)
                changes.append((int(np.count_nonzero(delta>10)),key))
            assert not changes or min(changes)[0]>0,(t,min(changes))
            if changes:
                count_min[str(t)]=min(changes)
    return dict(run=batch,inputs=stamp,subjects=len(selected),records=len(stored),
                sampled_eyes=sum(bool(r["eyes"].get("bytes",0)) for r in stored.values()),
                counters=dict(counters),smallest_change_gt10=count_min)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("batch")
    ap.add_argument("--overlay",type=Path,default=FACE)
    ap.add_argument("--count",type=int,default=1667)
    ns=ap.parse_args()
    print(json.dumps(verify(ns.batch,ns.overlay,ns.count),ensure_ascii=False,sort_keys=True,indent=2))
