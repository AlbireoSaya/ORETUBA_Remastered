"""Seven-state signed RGB attribution for the new eyelid and framing layer.

Retains the failed old-versus-new whole-window test. Only identical camera
poses qualify for pixel stability claims. Outputs data, never images.
"""
import argparse
from collections import Counter
import hashlib
import re
import numpy as np
from audit import serial,jsonl,persist
from changes import read
from frames import evidence,ident,PHASE,sha,load,ROWS,CAT,TMP,HERE,RELEASE
from signals import Field,interp,diff,count

SOURCE = "set05+set06b"
MOVING = tuple(t for t in PHASE if t!="art")
SPEECH = ("rest","weak","half","peak")
MASKS = ("activity","curve","live","adjacent","expanded")
# These are the exact sources on which the coverage bounds below are based.
EYES = {
    "portrait.gdshader":"2c3aaf0127f5fad685c31c90092dda9fd8fb6e075630400c2056a2d559cb4fac",
    "eyes.gdshaderinc":"84a02f1b8b4135a09a7bf90bf244ab1188beef2094a131f5ef4bba689eb111a8",
    "face.gd":"182810becbd29ff84a419e99ebeae1834cc25f7d366212d7d14fd0d3de1b8e73"
}


def overlay(name):
    actual = load(RELEASE/name/"actual.json")
    return actual["baseline"],actual["overlay"]["overlay"]


def activity(data):
    return np.logical_or.reduce([diff(data[t],data["end"])>0 for t in SPEECH])


def projection(a,p,tag):
    """Use native pixel centres. No image resizing, rotation or resampling."""
    x0,y0,w,h = a["roi"]
    x,y,ww,hh = a["rect"]
    sx,sy = a["scale"]
    cx,cy = a["states"][tag]["center"]
    X = x+.5*ww+(np.arange(w)+.5+x0-cx)/sx
    Y = (y+.5*hh+(np.arange(h)+.5+y0-cy)/sy)[:,None]
    eye = np.zeros((h,w),bool)
    reach = eye.copy()
    for z in ROWS[ident(a["id"])]["facial"]["eyes"]:
        if not (z.get("blink") or z.get("gaze")):
            continue
        l,u,b,k = z["rect"]
        U,V = (X-l)/b,(Y-u)/k
        # Inner native_lid bound and outer union of drawn_blink and motion_eye.
        # The latter is a conservative spatial test, never a causal assertion.
        eye |= (U>=-.16)&(U<=1.16)&(V>=-.16)&(V<=1.25)
        reach |= (U>=-.365)&(U<=1.365)&(V>=-.5)&(V<=1.91)
    if p is None:
        return {k:np.zeros_like(eye) for k in MASKS if k!="activity"},eye,reach
    if "turn" in p:
        ox,oy,theta = p["turn"]
        c,s = np.cos(theta),np.sin(theta)
        X,Y = ox+c*(X-ox)+s*(Y-oy), oy-s*(X-ox)+c*(Y-oy)
    l,r = p["x"]
    u = (X-l)/(r-l)
    a0 = interp(p["upper"],u)
    a1 = interp(p["lower"],u)
    depth = np.maximum((a1-a0)*sy,float(p["gap"])*sy)
    span = (r-l)*sx
    offset = (Y-.5*(a0+a1))*sy
    def band(outward,above,below):
        return ((X>=l-outward/sx)&(X<=r+outward/sx)&(offset>=-above)&(offset<=below))
    # The two envelopes deliberately ignore declared gates to catch overly
    # permissive or narrow masks. The expanded one may reach the lower eyelid.
    close = band(max(3.,span*.13),.56*depth+.10*span+2.,.92*depth+.18*span+2.)
    broad = band(span*.22+2.,.68*depth+.22*span+3.,1.10*depth+.28*span+4.)
    field = Field(a,p,tag)
    return dict(curve=field.arc,live=field.live,adjacent=close,expanded=broad),eye,reach


def moved_report(a,p,data):
    """In a shifted view only compare each frame with its own same-pose end."""
    masks,_,_ = projection(a,p,"end")
    masks["activity"] = activity(data)
    totals = {k:count(m) for k,m in masks.items()}
    shift = {}
    for t in MOVING:
        change = diff(data[t],data["end"])>0
        shift[t] = dict(total=count(change),in_curve=count(change&masks["curve"]),
            in_live=count(change&masks["live"]),outside_adjacent=count(change&~masks["adjacent"]))
    assert not shift["mute"]["total"]
    return dict(roi=a["roi"],center=a["center"],scale=a["scale"],size=totals,
                change_from_end=shift,art_sha=a["states"]["art"]["rgb_sha"])


def compare(a,b,p,old,new):
    assert a["id"]==b["id"] and a["rect"]==b["rect"]
    row = dict(id=b["id"],source=a["capture"],target=b["capture"],visible=p is not None,voice=b["voice"])
    row["stable"] = a["roi"]==b["roi"] and a["scale"]==b["scale"] and all(
        np.max(abs(np.asarray(a["states"][t]["center"])-b["states"][t]["center"]))<.01 for t in PHASE)
    if not row["stable"]:
        row.update(before=moved_report(a,p,old),after=moved_report(b,p,new))
        return row
    delta = new["end"]-old["end"]
    row["signed_delta"] = hashlib.sha256(delta.astype("<i2").tobytes()).hexdigest()
    row["speech_invariant"] = all(np.array_equal(new[t]-old[t],delta) for t in MOVING)
    on = activity(old)|activity(new)
    current,eyes,reach = projection(b,p,"end")
    current["activity"] = on
    still,in_art,art_reach = projection(b,p,"art")
    # No motion is commanded on F2. Whole-window F2 identity is tested below.
    still["activity"] = np.zeros_like(on)
    row["dynamic_area"] = {k:count(v) for k,v in current.items()}
    row["art_area"] = {k:count(v) for k,v in still.items()}
    row["states"] = {}
    for tag in PHASE:
        masks,small,outer = (still,in_art,art_reach) if tag=="art" else (current,eyes,reach)
        rgb = diff(new[tag],old[tag])
        live = rgb>0
        state = dict(changed=count(live),large=count(rgb>10),maximum=int(rgb.max()),
            outside_native=count(live&~small),outside_blink=count(live&~outer),
            blink=b["states"][tag]["face"].get("blink",0),
            intersection={k:count(v&live) for k,v in masks.items()},
            maximum_inside={k:int(rgb[v].max(initial=0))for k,v in masks.items()})
        if np.any(live):
            lower = float(np.where(live)[0].max()+.5+b["roi"][1])
            state["lower_y"] = lower
            state["above_center"] = round(b["states"][tag]["center"][1]-lower,3)
            state["above_actual"] = round(b["actual_center"][1]-lower,3) if b.get("actual_center") else None
        row["states"][tag] = state
    return row


def paired(old_doc,old_rows,new_doc,new_rows,target):
    """Stream the original sweep in ID order plus its registered small override."""
    a,first = evidence("set05")
    b,patch = evidence("set06b")
    c,latest = evidence(target)
    assert old_doc["inputs"]["parts"]==[a,b] and c==new_doc["inputs"]
    changes = {z[0]["id"]:z for z in patch}
    assert len(changes)==b["visibility"]["count"]
    assert old_doc["tools"]==new_doc["tools"]
    seen = set()
    for src,dst in zip(first,latest,strict=True):
        uid = src[0]["id"]
        assert uid==dst[0]["id"] and uid not in seen
        seen.add(uid)
        if uid in changes:
            src = changes.pop(uid)
        for z,ledger in ((src,old_rows),(dst,new_rows)):
            r,p,data = z
            fixed = ledger[uid]
            assert r["capture"]==fixed["batch"] and r["roi"]==fixed["roi"]
            assert {t:r["states"][t]["rgb_sha"] for t in PHASE}==fixed["rgb_sha"]
            assert (hashlib.sha256(serial(p)).hexdigest() if p else None)==fixed["profile_sha"]
        assert src[1]==dst[1],"Geometry changed, use a separate calibration comparison"
        yield compare(src[0],dst[0],src[1],src[2],dst[2])
    assert not changes and len(seen)==len(CAT)==1667 and seen==set(old_rows)==set(new_rows)


def summarize(rows):
    same = [z for z in rows if z["stable"]]
    shifted = [z["id"] for z in rows if not z["stable"]]
    review = []
    phases = {}
    for tag in PHASE:
        slots = [(z["id"],z["states"][tag]) for z in same]
        affected = [(uid,s) for uid,s in slots if s["changed"]]
        q = {k:sum(s[k] for uid,s in slots) for k in ("changed","large","outside_native","outside_blink")}
        q["ids"] = len(affected)
        q["nearest"] = min((s["above_center"] for uid,s in affected),default=None)
        q["nearest_actual"] = min((s["above_actual"] for uid,s in affected if s["above_actual"] is not None),default=None)
        q["closures"] = sorted(set(s["blink"] for uid,s in affected))
        q["areas"] = {}
        for name in MASKS:
            q["areas"][name] = dict(changed=sum(s["intersection"][name] for uid,s in affected),
                maximum=max((s["maximum_inside"][name] for uid,s in affected),default=0),
                ids=[uid for uid,s in affected if s["intersection"][name]])
        phases[tag] = q
    for z in same:
        if (not z["speech_invariant"] or z["states"]["art"]["changed"] or any(
            s["outside_blink"] or (s["changed"] and s["blink"]<=0)
            or any(s["intersection"][k] for k in ("activity","curve","live","adjacent"))
            for s in z["states"].values())):
            review.append(z["id"])
    return dict(total=len(rows),same_view=len(same),framing=shifted,
        held=sum(not z["visible"] for z in same),
        same_all=sum(not any(s["changed"] for s in z["states"].values()) for z in same),
        signed_invariant=sum(z["speech_invariant"] for z in same),phases=phases,review=review)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("target")
    cli.add_argument("--run",default="r01")
    cli.add_argument("--check",action="store_true")
    a = cli.parse_args()
    assert re.fullmatch("set[0-9]{2,3}[a-z]?",a.target) and re.fullmatch("[A-Za-z0-9_-]+",a.run)
    source,target = TMP/SOURCE/a.run,TMP/a.target/a.run
    previous,left = read(source)
    current,right = read(target)
    old_base,old_runtime = overlay("set06b")
    new_base,new_runtime = overlay(a.target)
    assert old_base==new_base
    assert all(new_runtime["motion/faces/"+k]==v for k,v in EYES.items())
    for script in ("speech.gd","speech.gdshaderinc","speech.json"):
        path="motion/faces/"+script
        assert old_runtime[path]==new_runtime[path],script
    result = list(paired(previous,left,current,right,a.target))
    data = summarize(result)
    control = target/("vs_"+SOURCE)/"control_summary.json"
    denominator = load(control)
    assert denominator["inputs"]==[sha(source/"manifest.json"),sha(target/"manifest.json")]
    all_changes = {z["id"] for z in result if z["stable"] and any(z["states"][t]["changed"] for t in ("art","end","mute"))}
    assert set(denominator["issue_ids"])==all_changes|set(data["framing"])
    rows = jsonl(result)
    meta = dict(old=SOURCE,new=a.target,results=data,inputs=denominator["inputs"],controls=sha(control),
        evidence=hashlib.sha256(rows).hexdigest(),shaders=EYES,
        tools={k:sha(HERE/k) for k in ("regions.py","changes.py","frames.py","signals.py","audit.py")})
    persist(target/("vs_"+SOURCE),{"regions.jsonl":rows,"region_summary.json":serial(meta)},a.check)
    print({k:v for k,v in data.items() if k!="phases"})
    print("peak",data["phases"]["peak"])
    print("summary",hashlib.sha256(serial(meta)).hexdigest())
    if data["review"]:
        raise SystemExit("Inspect reported non-eye or speech differences first.")


if __name__=="__main__":
    main()
