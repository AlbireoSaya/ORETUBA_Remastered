"""No raster input. Bound precomputed sample error under explicit binary32 models.
A language-level float32 comparison cannot certify exact output on every GPU.
"""
from collections import Counter
from math import isfinite
from struct import Struct
import json
import survey
from profile_event import read, need, event

F=Struct("<f")
def f(x):
    return F.unpack(F.pack(x))[0]


def mix(a,b,u,kind):
    if kind=="gd":
        return f(a+(b-a)*u)
    if kind=="plain":
        return f(a+f(f(b-a)*u))
    if kind=="fused":
        return f(a+f(b-a)*u)
    if kind=="weights":
        return f(f(a*f(1-u))+f(b*u))
    if kind=="mad":
        return f(a*f(1-u)+f(b*u))
    raise ValueError(kind)


def lookup(x,b,knots,cpu):
    start,end=b
    if knots:
        pos=2 if x>=knots[8] else 0
        if x>=knots[(pos+1)*4]:
            pos+=1
        j=2 if x>=knots[pos*4+2] else 0
        if x>=knots[pos*4+j+1]:
            j+=1
        low=pos*4+j
        left=knots[low]
        right=knots[low+1] if low!=15 else end
        within=f(min(1,max(0,f(x-left)/max(f(.001),f(right-left)))))
    else:
        relative=(x-start)/(end-start) if cpu else f(f(x-start)/f(end-start))
        ratio=min(1,max(0,relative))*16
        low=min(int(ratio),15)
        within=f(ratio-low)
    return low,within


def trial(eye,params,tap,mode):
    cpu=mode=="gd"
    b=[f(eye[k]) for k in ("lo","hi")]
    knots=list(map(f,eye.get("knots",[])))
    if tap<5:
        step=f(f(.19)*tap)
        t=f(f(.12)+(f(.19)*tap if mode in ("mad","fused","gd") else step))
        x=mix(*b,t,mode)
    else:
        x=f(params.get("aperture",[0.])[0])
    low,t=lookup(x,b,knots,cpu)
    values=[]
    for c,key in ([(2,"floor")] if tap<5 else [(0,"top"),(1,"inside")]):
        a,h=[f(params.get(key,{}).get(str(row),eye["line"][row][c])) for row in (low,low+1)]
        # A GDScript Vector4.lerp can perform scalar binary32 operations here.
        values.append(mix(a,h,t,"plain" if cpu else mode))
    return x,low,values


def support(x, low, axis):
    # The strip stores two adjacent cells around the nearest interior knot.
    center=low if abs(x-axis[low])<=abs(x-axis[low+1]) else low+1
    center=max(1,min(15,center))
    return center-1,axis[center-1:center+2]


def check_support():
    survey.pinned()
    items=read(survey.programs.FORMAL/"index.json")["items"]
    controls=survey.controls()
    total, indexed, scanned = 0,0,0
    margin=[]
    for item in items.values():
        control=controls.get(item["sha256"],{})
        for n,eye in enumerate(e for a in item["people"] for e in a["eyes"]):
            total+=1
            if not eye.get("knots",[]):
                continue
            indexed+=1
            axis=[f(k) for k in eye["knots"][:16]]+[f(eye["hi"])]
            need(len(axis)==17 and all(a<b for a,b in zip(axis,axis[1:])),"invalid knots")
            for tap in range(6):
                params=control.get(str(n),{})
                x,low,_=trial(eye,params,tap,"gd")
                first,limits=support(x,low,axis)
                for kind in ("gd","plain","fused","weights","mad"):
                    u,idx,v=trial(eye,params,tap,kind)
                    exact_idx=first+int(u>=limits[1])
                    need(idx==exact_idx,"shader would pick a different cell")
                    need(axis[idx:idx+2]==limits[idx-first:idx-first+2],"moved endpoints")
                    if first>0:
                        margin.append(u-limits[0])
                    if first<14:
                        margin.append(limits[2]-u)
                    scanned+=1
    need(total==419 and min(margin)>0,"coverage")
    return dict(eyes=total,indexed=indexed,unindexed=total-indexed,tests=scanned,
                minimum_support_margin=min(margin),differences=0)


def measure():
    survey.pinned()
    data=read(survey.programs.FORMAL/"index.json")["items"]
    controls=survey.controls()
    groups=survey.stats()
    modes=("plain","fused","weights","mad")
    report={}
    for mode in modes:
        stats=Counter()
        deltas=[]
        groups_hit=Counter()
        for item_id,item in data.items():
            calibration=controls.get(item["sha256"],{})
            eyes=[e for person in item["people"] for e in person["eyes"]]
            for n,eye in enumerate(eyes):
                stats["eyes"]+=1
                c=calibration.get(str(n),{})
                for slot in range(6):
                    x,a,v=trial(eye,c,slot,"gd")
                    y,b,w=trial(eye,c,slot,mode)
                    need(abs(a-b)<=1,"unexpected cross-interval move")
                    # An endpoint pair + one neighbor covers every tested branch.
                    stats["slots"]+=1
                    stats["changed_bracket"]+=a!=b
                    stats["changed_abscissa"]+=x!=y
                    for u,z in zip(v,w):
                        need(isfinite(u) and isfinite(z),"non-finite coefficient")
                        stats["scalars"]+=1
                        if u!=z:
                            d=abs(u-z)
                            deltas.append(d)
                            stats["different"]+=1
                            stats["AI_07"]+=item["sha256"]==event.IMAGE
                            groups_hit[groups["ids"][item_id]]+=1
        need(stats["eyes"]==419 and stats["slots"]==2514,"corpus drift")
        report[mode]=dict(stats=stats,maximum=max(deltas,default=0),counts=groups_hit)
    return report


if __name__=="__main__":
    print(json.dumps(dict(direct=measure(),brackets=check_support()),ensure_ascii=False,indent=2))
