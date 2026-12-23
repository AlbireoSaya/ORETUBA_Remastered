"""复核三种机制的具体原图数值。只读本试演中准入的原立绘。"""
from collections import Counter
from io import BytesIO
from hashlib import sha256
from pathlib import Path
import argparse
import numpy as np
from PIL import Image
from audit import Capture, P, H, OUT, digest, read, write, encode, need

def compare(c):
    mapping=P.parent/"project/motion/asset_map.json"
    need(digest(mapping)==read(c.batch/"launch.json")["before"]["motion/asset_map.json"],"图册索引不符")
    table=read(mapping)
    out={"source_map":digest(mapping),"har":{},"hiy":[]}
    hashes={}
    with (P.parent/"Windows/AsukaMotion.assets").open('rb') as f:
        need(f.read(40)==b'AWINGS01'+bytes.fromhex(table['identity']),"素材包不符")
        def original(key):
            row=c.rows["portrait:"+key]
            uri=row["file"]
            off,n,w,h,internal,providers=table["items"][uri]
            need(row["eligible"] is True and row["id"] in providers and not internal and off>=40 and row["size"]==[w,h],"原件身份")
            f.seek(off)
            data=f.read(n)
            hashes[key]=sha256(data).hexdigest()
            need(hashes[key]==row["sha256"] and uri=="res://motion/assets/"+hashes[key]+".blob","原件指纹")
            with Image.open(BytesIO(data)) as im:
                need(im.format=="PNG" and im.mode in ("RGBA","RGB") and im.size==(w,h),key)
                return np.asarray(im)[:,:,:3]
        for name,start in (("har01g",395),("har02g",394)):
            k="portrait:"+name
            peer,scale,dx,dy,_,_=c.lids[k]
            need([scale,dx,dy]==[1.,0.,0.],name)
            eye=c.profiles[k]["facial"]["eyes"][0]
            left,top,width,height=eye["rect"]
            col=np.arange(start,start+20,4)
            ys=np.arange(int(top)-10,int(top+height*.53))
            weights=np.array([.30,.59,.11])
            src=original(name)[ys[:,None],col,:]@weights
            closed=original(peer[9:])[ys[:,None],col,:]@weights
            mask=(src<110)&(closed-src>65)
            need(np.all(mask.any(axis=0)),"上眼线对照无效")
            measured=ys[np.argmax(mask,axis=0)]
            upper=np.interp((col-left+.5)/width,np.linspace(0,1,len(eye["upper"])),eye["upper"])
            out["har"][name]={"donor":peer,"x":col.tolist(),"y_first_dark":measured.tolist(),
                       "y_profile":upper.round(2).tolist(),"difference":(upper-measured).round(2).tolist(),
                       "eye_rect":eye["rect"]}
        for a,b in (("hiy07c","hiy02c"),("hiy07d","hiy02d"),("hiy07k","hiy02k"),
                    ("hiy05g","hiy06g"),("hiy05a","hiy06a")):
            r=c.profiles["portrait:"+a]
            rr=c.profiles["portrait:"+b]
            need(r["registration"]["transform"]==rr["registration"]["transform"],a)
            x,y,w,h=map(int,r["facial"]["eyes"][0]["rect"])
            part=np.s_[y-130:y+90,x-42:x+270]
            diff=np.abs(original(a)[part].astype(np.int16)-original(b)[part])
            need(diff.shape==(220,312,3),"同人眼部区间不完整")
            out["hiy"].append({"a":a,"b":b,"region":[x-42,y-130,312,220],
                       "mean_abs_difference":round(float(diff.mean()),8),
                       "different_pixels":int((diff!=0).any(axis=-1).sum())})
        out["sha256"]=hashes
    ref=H/"release/small01"
    p=read(ref/"probe.json")
    shot=p["records"]["har01g-half"]
    need(not p["errors"] and shot["id"]=="portrait:har01g" and shot["png"]==digest(ref/"har01g-half.png"),"原声帧复验")
    out["supplement_only"]={"label":"small01","screen":"har01g-half.png","snapshot":shot,"probe_sha256":digest(ref/"probe.json")}
    return out

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check",action="store_true")
    args=p.parse_args()
    result=compare(Capture("parts02",True))
    print(write(OUT/"parts02/source_examples.json",encode(result,True)+"\n",args.check))
