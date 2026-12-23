"""Only evaluate signed runtime viewport frames. No editing or image outputs."""
from pathlib import Path
import io,sys,json,hashlib
from functools import lru_cache
import numpy as np
from PIL import Image
FI=Path(__file__).resolve().parent
EV=FI.parent/"event"
sys.path.insert(0,str(EV))
from coordinates import Eye,build
from agenda import H,U,RUNS,read,ORDER,PINS,MASTER,sha,records,dump
FT=H.parent/"fringe"
rows,cards=build()
assert __debug__ and sha(EV/"agenda.jsonl")=="b3dc6344b3321cb7e929e50cdf45a5561844da8a59de95421dc649ac33008578"
assert dump(rows)==(EV/"agenda.jsonl").read_bytes()
@lru_cache(None)
def load_manifest(run):
    root=RUNS/run
    probe=read(root/"probe.json")
    assert not probe["errors"]
    s=probe["details"]["event"]
    assert s["ok"] and s["cards"]==PINS[MASTER] and s["order"]==ORDER
    assert sha(root/"event.jsonl")==s["manifest"]
    manifests={}
    for raw in records(root/"event.jsonl"):
        n=raw["n"]
        if not 63<=n<=242:continue
        assert n not in manifests
        row=rows[n-1]
        for k in ("id","sha256","people","eyes","n"):assert row[k]==raw[k]
        assert not raw.get("failures")
        manifests[n]=raw
    return manifests

def report(n,trial=0):
    assert 63<=n<=242 and 0<=trial<=99
    r=rows[n-1]
    run=f"eventtrial{trial:02}" if trial else "events0"+str({"B":3,"C":4,"D":5}[r["batch"]])
    item=load_manifest(run)[n]
    return r,cards[r["id"]],item,RUNS/run

@lru_cache(4)
def pixels(n,tag,trial=0):
    r,c,m,root=report(n,trial)
    assert tag in r["tags"]
    info=m["frames"][tag]
    name=f"ev-{n:03}-{tag}.png"
    assert info["file"]==name
    blob=(root/name).read_bytes()
    assert hashlib.sha256(blob).hexdigest()==info["png"]
    with Image.open(io.BytesIO(blob)) as im:
        assert im.mode in ("RGB","RGBA") and im.size==(1440,1080)
        return np.asarray(im)[:,:,:3].astype(np.int16)

def profile(n,j,k):
    r,c,m,root=report(n)
    eye=Eye(c,j,k,"high")
    assert eye.e.get("style",0)==0
    return eye

def sample(n,j,k,xy,tags=("high","shut"),trial=0):
    e=profile(n,j,k)
    pos=e.screen(np.asarray(xy,dtype=float))
    x,y=np.floor(pos).astype(int).T
    assert np.all((x>=0)&(y>=0)&(x<1440)&(y<1080))
    return [pixels(n,t,trial)[y,x,:] for t in tags]

def cuts(n,j,k,note,**data):
    row,_,_,_=report(n)
    event=dict(n=n,id=row["id"],sha256=row["sha256"],actor=j,eye=k,note=note,**data)
    validate(event)
    return event

def validate(z):
    n=z["n"];r,c,m,root=report(n);j,k=z["actor"],z["eye"]
    assert r["id"]==z["id"] and r["sha256"]==z["sha256"]==c["sha256"]
    eye=c["people"][j]["eyes"][k]
    assert eye["style"]==0 and 0<=j<len(c["people"]) and 0<=k<len(c["people"][j]["eyes"])
    assert set(z)<=set("n id sha256 actor eye note left right upper lower keep_fringe keep_brow brow_width".split())
    assert isinstance(z['note'],str) and len(z['note'].strip())>=2
    assert ("brow_width" in z)==("keep_brow" in z)
    for edge in ("left","right"):
        if edge in z:
            pts=np.asarray(z[edge])
            assert 2<=len(pts)<=4 and pts.shape[1]==2 and np.isfinite(pts).all() and np.all(np.diff(pts[:,0])>0)
    for i,l in z.get("lower",{}).items():
        assert i==str(int(i)) and 0<=int(i)<len(eye["line"]) and np.isfinite(l) and eye["line"][int(i)][1]<l
    for i,v in z.get("upper",{}).items():
        assert i==str(int(i)) and 0<=int(i)<len(eye["line"]) and np.isfinite(v) and eye["line"][int(i)][1]>v
    if "left" in z and "right" in z:
        l,r=np.asarray(z["left"]).T,np.asarray(z["right"]).T
        ref=np.unique(np.r_[l[0],r[0]])
        assert np.all(np.interp(ref,*l)<np.interp(ref,*r))
    if "keep_brow" in z:
        pts=np.asarray(z["keep_brow"])
        assert 2<=len(pts)<=4 and pts.shape[1]==2 and np.isfinite(pts).all() and np.all(np.diff(pts[:,0])>0)
        assert 0<z["brow_width"]<=12
    if "keep_fringe" in z:
        idx=z["keep_fringe"]
        assert sorted(set(idx))==idx and all(0<=i<len(eye["fringe"]) for i in idx)
    assert z["note"] and set(z).intersection({"left","right","lower","upper","keep_fringe","keep_brow"})

def publish(items):
    output=FI/"cuts.jsonl"
    old=records(output) if output.exists() else []
    seen={(z["n"],z["actor"],z["eye"]):z for z in old}
    batch=[]
    for z in items:
        validate(z)
        key=z["n"],z["actor"],z["eye"]
        if key in seen:
            assert z==seen[key],key
            continue
        seen[key]=z;batch.append(z)
    if batch:
        with output.open("ab") as f:f.write(dump(batch))
    assert records(output)==old+batch
    print("cuts",len(seen),"changes",len(batch),sha(output))
