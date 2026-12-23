"""Read-only calibration of standing art. All coordinates are HD pixel boundaries."""
from pathlib import Path
import csv, json, math, os, hashlib, re
from collections import defaultdict
from functools import lru_cache
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "project/motion/portraits"
W = next(p for p in HERE.parents if (p/"00_项目总纲.md").exists())
ROOT = W.parent.parent
STUDY = HERE.parent.parent
M = W / "资源组/美术统一"
HD = W / "资源组/美术统一_超分/立绘"
LIB = W / "资源组/krkr素材库"
GROUPS = M / "五源立绘超分前清点_20261125/主图分组.jsonl"
CATALOG = HERE.parent / "catalog/portraits.jsonl"
CUT = "95a9854f4d304d99f9c355103a80a01824c18f62f4e05b626c6c8895b393e834"

def read_rows(path):
    with path.open(encoding="utf-8-sig") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)

def write(path, data):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(data.encode("utf8"))
    os.replace(tmp, path)

def tiny(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

with (M / "清单_立绘.tsv").open(encoding="utf-8-sig") as f:
    ASSETS = {Path(r["统一名"]).stem.lower():r for r in csv.DictReader(f, delimiter="\t")}

def hd_file(k):
    return HD / ASSETS[k]["统一名"]

def read_hd(k):
    with Image.open(hd_file(k)) as f:
        return f.convert("RGBA")

def gray(im):
    # Match alpha contours even if RGB under fully transparent pixels was discarded.
    a = np.asarray(im.getchannel("A"), dtype=np.float32) / 255
    y = np.asarray(im.convert("L"), dtype=np.float32)
    return np.stack(((y - 140)*a, 90*a), -1)

def landmarks(im, roi=None, step=4, cap=1400):
    """Distributed edge samples for a 2-channel registration, not a face detector."""
    x,y,w,h = roi or (0, 0, im.shape[1], im.shape[0])
    x,y = max(2,int(x)), max(2,int(y))
    x1,y1 = min(im.shape[1]-2, int(x+w)), min(im.shape[0]-2, int(y+h))
    region = np.s_[y:y1:step,x:x1:step]
    a = im[region]
    dx = np.abs(im[y:y1:step,x+2:x1+2:step]-im[y:y1:step,x-2:x1-2:step]).sum(-1)
    dy = np.abs(im[y+2:y1+2:step,x:x1:step]-im[y-2:y1-2:step,x:x1:step]).sum(-1)
    iy,ix = np.nonzero(dx+dy > 48)
    stride = max(1, math.ceil(len(ix)/cap))
    iy,ix = iy[::stride],ix[::stride]
    if len(ix) < 12: raise ValueError("Insufficient registration features")
    return ix*step+x+.5, iy*step+y+.5, a[iy,ix]

def search(points, dest, initial, steps=((12,3),(3,1),(.9,.3)), lock_scale=False):
    # Isotropic scale. Center offsets during the fit avoid pivot bias.
    x,y,target = points
    ox,oy = np.mean(x),np.mean(y)
    x,y = x-ox, y-oy
    s,tx,ty = initial
    tx,ty = tx+s*ox-.5, ty+s*oy-.5
    h,w=dest.shape[:2]
    spread = max(50, np.ptp(y),np.ptp(x))
    def score(ss,xx,yy,sub):
        u = x[::sub]*ss+xx
        v = y[::sub]*ss+yy
        ix,iy = np.rint(u).astype(np.int32),np.rint(v).astype(np.int32)
        valid = (ix>=0)&(iy>=0)&(ix<w)&(iy<h)
        # Cap large errors from expression changes and floating emotion marks.
        col = dest[iy.clip(0,h-1),ix.clip(0,w-1)] * valid[:,None]
        return float(np.minimum(75,np.abs(target[::sub]-col).sum(-1)).mean())
    for bound,delta in steps:
        ds = 0 if lock_scale else max(1,round(bound/delta/2))
        n = round(bound/delta)
        for it in range(2):
            # Separate translation and scale keeps the comparison small and deterministic.
            sub = 2 if delta >= 3 else 1
            _,tx,ty = min((score(s,tx+i*delta,ty+j*delta,sub),tx+i*delta,ty+j*delta)
                          for i in range(-n,n+1) for j in range(-n,n+1))
            if ds:
                _,s = min((score(s+i*delta/spread,tx,ty,sub),s+i*delta/spread)
                          for i in range(-ds,ds+1))
    return (round(float(s),7),round(float(tx+.5-s*ox),4),round(float(ty+.5-s*oy),4)), round(score(s,tx,ty,1),3)

def map_anchors(k, im):
    """Align an NP full-screen rendition to the same HD 2x OT art, using local controls."""
    native = LIB / f"ot/chr/ot_{k}.png"
    with Image.open(native) as source:
        ref = source.convert("RGBA").resize(tuple(2*v for v in source.size),Image.Resampling.LANCZOS)
    a,b = gray(ref),gray(im)
    x0,y0,x1,y1 = im.getbbox()
    s = (y1-y0)/ref.height
    start = (s,(x0+x1-ref.width*s)*.5,y0)
    pts = landmarks(a)
    # The NP canvas extends below the original crop. Fit the full figure before testing controls.
    fits = [search(pts,b,(scale,(x0+x1-ref.width*scale)*.5,y0),
                   steps=((10,2),(2,1),(.5,.5)),lock_scale=True)
            for scale in np.arange(1.168,1.193,.002)]
    trans,e = min(fits, key=lambda pair:pair[1])
    trans,e = search(pts,b,trans,steps=((1,.4),(.2,.1)))
    controls = {}
    for part,roi in (("eyes",(334,162,238,132)),("shoulders",(256,378,490,142)),("belt",(283,798,345,120))):
        local,err = search(landmarks(a,roi,step=3),b,trans,steps=((5,1),(.8,.4)),lock_scale=True)
        controls[part] = [round(local[1]-trans[1],2),round(local[2]-trans[2],2),err]
    return trans,e,controls

if __name__ == "__main__":
    for k in ("asu02d","asu02g","asu02i","asu02l"):
        print(k, map_anchors(k,read_hd(k)))
