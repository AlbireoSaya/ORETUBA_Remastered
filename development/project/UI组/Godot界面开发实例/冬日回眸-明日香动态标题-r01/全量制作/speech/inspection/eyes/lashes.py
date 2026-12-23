"""测量下眼线与闭眼来源睫毛的纵向分离。只读原屏，标记仍需目视确认。"""
from pathlib import Path
import argparse, json
import numpy as np
from sweep import Sparse,OUT,H,HERE,save,read,encode,digest,need,active,sample,rnd,QUAD,pin
from eye_tips import face_side

def streak(mask):
    d=np.diff(np.r_[False,mask,False].astype(np.int8))
    a=np.flatnonzero(d==1);b=np.flatnonzero(d==-1)
    if not len(a):return 0,0,0
    j=int(np.argmax(b-a))
    return int(b[j]-a[j]),int(a[j]),int(b[j])

def split(c,k,i):
    e=c.profiles[k]["facial"]["eyes"][i]
    l,t,w,h=e["rect"]
    u=np.linspace(.07,.93,65);v=np.linspace(.4,1.46,54)
    x=l+u*w;y=t+v*h
    def at(f):
        a,m=sample(c,k,f,i,x,y[:,None])
        return .30*a[...,0]+.59*a[...,1]+.11*a[...,2],m
    (a,b,d,z),m=zip(*(at(f) for f in QUAD))
    good=np.logical_and.reduce(m).all(axis=0)
    def band(q,y0,y1):return q[(v>=y0)&(v<=y1)]
    # 在三张重睁/近闭的实拍中，逐列寻找上面的深色眼底、肤色隙以及独立下笔。
    # 点阵的三个时刻都需具备相同分离。接近真闭时反测同位置是否已和闭睫合在一起。
    near=np.maximum.reduce((a,d,z))
    dark=np.minimum.reduce((a,d,z))
    base=band(near,.49,.92).min(axis=0)
    gap=np.maximum.reduce([np.minimum.reduce((dark[j-1],dark[j],dark[j+1])) for j in range(26,34)])
    last=band(near,1.06,1.36)
    idx=last.argmin(axis=0)+np.flatnonzero(v>=1.06)[0]
    ink=near[idx,np.arange(len(u))]
    behind=np.min(np.take_along_axis(b,np.stack([idx-1,idx,idx+1]),0),axis=0)
    tail=np.maximum.reduce((near[idx+3,np.arange(len(u))],near[idx+4,np.arange(len(u))]))
    valid=good&(gap>=174)&(base<146)&(ink<199)&(behind<170)
    contrast=np.maximum(0,np.minimum(gap,tail)-ink)
    robust=valid&(contrast>=18)
    length,lo,hi=streak(robust)
    score=0
    region=[];gap_values=[]
    if length:
        a0=slice(lo,hi)
        region=[rnd(x[lo]),rnd(y[idx[a0]].min()),rnd(x[hi-1]),rnd(y[idx[a0]].max())]
        score=rnd(np.sum(contrast[a0])/65)
        gap_values=[rnd(np.median(s[a0])) for s in [base,gap,ink,behind,contrast]]
    return {"id":k,"eye":i,"side":face_side(c,k,i),"rect":e["rect"],"width_cells":length,"source":region,
        "ink_score":score,"median":gap_values,"valid_columns":int(good.sum()),"n_samples":int(robust.sum())}
def scan(c):
    rows=[]
    for n,k in enumerate(c.targets,1):
        for i,e in enumerate(c.profiles[k]["facial"]["eyes"]):
            if active(e) and e["blink"]:rows.append({"number":n,**split(c,k,i)})
    return sorted(rows,key=lambda r:(-r["ink_score"],-r["width_cells"],r["number"],r["eye"]))
def run(label,create):
    c=Sparse(label);root=OUT/"four"/label
    rows=scan(c);need(len(rows)==1884,"眼睛覆盖")
    detail=save(root/"lashes.jsonl","".join(encode(r)+"\n" for r in rows),create)
    ids=[r["id"] for r in rows if r["width_cells"]>=8 and r["ink_score"]>=4]
    report={"label":c.label,"identity":c.identity,"detail":detail,"items":len(c.targets),"eyes":len(rows),
            "suggestions":list(dict.fromkeys(ids)),"inputs":pin(HERE,["lashes.py","eye_tips.py","sweep.py","inspect_pixels.py"])}
    value=save(root/"lashes.json",encode(report,True)+"\n",create)
    print(value,len(ids),len(set(ids)))
    for r in rows[:28]:print(r["id"],r["side"],r["ink_score"],r["width_cells"],r["source"],r["median"])
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("label",nargs="?",default="blinksweep01")
    p.add_argument("--create",action="store_true")
    a=p.parse_args();run(a.label,a.create)
