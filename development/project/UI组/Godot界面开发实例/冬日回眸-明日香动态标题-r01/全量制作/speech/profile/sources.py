"""Read the signed demo addresses and sample only the approved source pixels."""
from pathlib import Path
from functools import lru_cache
import hashlib, io, json, os
import numpy as np
from PIL import Image

HERE=Path(__file__).resolve().parent
SP=HERE.parent
P=SP.parent
STUDY=P.parent
BASE=STUDY/"project/motion"
ROOT=next(x for x in HERE.parents if (x/"Galgame.md").exists())
TEMP=ROOT/"临时/Wingless-FullMotion-20261219/speech/profile"
OUT=SP/"project/motion/faces/speech.json"
FIXTURE=STUDY/"证据/全量制作/冻结清单.sha256"
SIGNED="48496d9f2cec21dd6170de5977dfe3ac5897866ed390442343aa886e97b0e377"
DATA="36dce44be302f613d7c499f788b68580ea20f0bdb06d945ca576267683951b98"
CATALOG="8fa832d5cbce9fcd248abfebc0a2a3826dd838d93dbc951a5eb9285ec300c355"

def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def load(f):return json.loads(f.read_bytes())
def compact(d):return json.dumps(d,ensure_ascii=False,separators=(",",":"),allow_nan=False)
def put(path,body):
    path.parent.mkdir(exist_ok=True,parents=True)
    tmp=path.with_suffix(path.suffix+".tmp")
    tmp.write_bytes(body.encode("utf8"))
    os.replace(tmp,path)

assert digest(FIXTURE)==SIGNED and digest(BASE/"portraits/index.json")==DATA
assert digest(BASE/"catalog/index.json")==CATALOG
ROWS={r["variant"]:r for r in load(BASE/"portraits/index.json")["portraits"]}
CAT={r["variant"]:r for r in load(BASE/"catalog/index.json")["portraits"]}
assert len(ROWS)==1667 and set(ROWS)==set(CAT)
SOURCES={}
for src in ("portraits","portraits.extra","portraits.prelude"):
    for raw in (P/"catalog"/(src+".jsonl")).read_text("utf-8-sig").splitlines():
        v=json.loads(raw)
        if not v["eligible"]:continue
        k=v["id"].split(":",1)[1]
        if k not in CAT:continue
        assert k not in SOURCES
        approved=CAT[k]
        assert v["eligible"] and approved["eligible"] and ROWS[k]["eligible"]
        assert v["id"]==approved["id"]==ROWS[k]["id"]
        assert v["character_id"]==approved["character_id"]==ROWS[k]["character_id"]
        assert v["size"]==approved["size"]==ROWS[k]["body"]["size"]
        if v.get("parts"):
            assert v["geometry"]["runtime_replace_mode"]=="replace_rgba_without_alpha_blend"
            assert len(v["parts"])==len(approved["parts"])
            for u,a in zip(v["parts"],approved["parts"]):
                assert u["eligible"] and a["eligible"]
                for field in ("id","op","sha256","offset","size"):assert u[field]==a[field]
        else:assert v["sha256"]==approved["sha256"]
        SOURCES[k]=v
assert set(SOURCES)==set(ROWS)

HELD={k for k,r in ROWS.items() if not r["facial"]["mouth"]}
SPECIAL={k for k,r in ROWS.items() if r["facial"]["mouth"].get("preserve") or r["character_id"] in ("ban","bok")}
assert HELD=={"asu09","hiy08","kur04","ten03"} and len(SPECIAL)==64
NORMAL=[k for k in ROWS if k not in HELD|SPECIAL]

def parts(k):return SOURCES[k].get("parts") or [SOURCES[k]]

def read_box(k,box):
    """Return numeric samples for a full-coordinate rectangle. No images are written or edited."""
    x0,y0,x1,y1=box
    w,h=CAT[k]["size"]
    assert 0<=x0<x1<=w and 0<=y0<y1<=h
    data=np.empty((y1-y0,x1-x0,4),dtype=np.int16)
    for i,t in enumerate(parts(k)):
        assert t["eligible"] and t.get("op","base")==("base" if i==0 else "replace")
        l,u=t.get("offset",(0,0))
        a,b=max(x0,l),max(y0,u)
        c,d=min(x1,l+t["size"][0]),min(y1,u+t["size"][1])
        path=(ROOT/t["file"]).resolve()
        assert path.is_relative_to(ROOT.resolve())
        blob=path.read_bytes()
        assert hashlib.sha256(blob).hexdigest()==t["sha256"]
        if c<=a or d<=b:continue
        with Image.open(io.BytesIO(blob)) as src:
            assert list(src.size)==t["size"] and src.mode=="RGBA",(k,src.mode)
            data[b-y0:d-y0,a-x0:c-x0]=np.asarray(src)[b-u:d-u,a-l:c-l,:]
    return data

def source_box(k):
    r=ROWS[k]
    x,y,w,h=r["facial"]["mouth"]["rect"]
    s=r["registration"]["transform"][0]
    cx,cy=x+w*.5,y+h*.5
    halfx=max(54*s,w*.82+8*s)
    halfy=max(42*s,h*.96+9*s)
    width,height=CAT[k]["size"]
    return [max(0,int(cx-halfx)),max(0,int(cy-halfy)),
            min(width,int(cx+halfx+1)), min(height,int(cy+halfy+1))]

if __name__=="__main__":
    print("signed",len(ROWS),"normal",len(NORMAL),"special",len(SPECIAL),"masked",sorted(HELD))
    for k in ["hiy07c","hiy02c","extra_hiy_023_v154","extra_hiy_004_v99"]:
        print(k,read_box(k,source_box(k)).shape)

