"""Inspect vertical stretches of a pre-existing pale mark below a mouth.

Only signed, unmodified screen RGB8 is read. Ranks are suggestions for visual
inspection. Pointwise colour contrast separates a dot from broad light skin.
"""
import argparse
from collections import Counter
import hashlib
import re
import numpy as np
from audit import serial,jsonl,persist
from changes import read
from frames import evidence,sha,PHASE,HERE,TMP,CAT
from signals import Field,longest

PHASES=("end","rest","weak","half","peak")


def central(row,data):
    """Repeat the original check for narrow centre highlights, not a detection gate."""
    x0,y0,w,h=row["roi"]
    x,y=row["actual_center"]
    cx,cy=round(x-x0),round(y-y0)
    assert 0<=cx-7<cx+6<=w and 0<=cy<cy+14<=h
    ix=int(data["end"][cy:cy+14,cx-7:cx+6,2].max(axis=0).argmax())+cx-7
    def series(threshold):
        def length(t):
            a=data[t][cy:cy+14,ix:ix+1]
            return int(longest((a[:,:,1]>=235)&(a[:,:,2]>=threshold))[0])
        return [length(t)for t in PHASES]
    return dict(x=ix,y=[cy,cy+14],b230=series(230),b225=series(225))


def primitives(row,p,data):
    """Measure each display column in a band following this mouth's original curve."""
    field=Field(row,p,"end")
    x0,y0,w,h=row["roi"]
    x,y=row["actual_center"]
    xx=np.arange(w)
    inside=(np.abs(xx+.5+x0-x)<=field.span*.5+.5)&(field.axis>=-.12*field.gap)&(field.axis<=.92*field.gap+8.)
    inside&=(xx>=4)&(xx<w-4)
    def cells(tag):
        r,g,b=data[tag].transpose(2,0,1)
        # The brighter of the two nearby flanks gives a conservative skin reference.
        side=np.maximum((np.roll(b,3,1)+np.roll(b,4,1))*.5,(np.roll(b,-3,1)+np.roll(b,-4,1))*.5)
        local=(r>=220)&(g>=225)&(b>=210)&inside
        rel=np.where(local,b-side,0.)
        bright=(r>=225)&(g>=235)&(b>=230)&inside
        return rel,bright
    rel,_=cells("end")
    base=rel.max(axis=0)
    cols=np.flatnonzero(base>=12)
    def run(tag):
        contrast,bright=cells(tag)
        return np.stack((longest(bright),longest(contrast>=np.maximum(9,.5*base)),
                         longest(contrast>=12),contrast.max(axis=0)),axis=1)
    z=np.stack([run(t)for t in PHASES],axis=1)
    peaks=[]
    for col in cols:
        a,b,c,d=z[col].T
        ypk=int(rel[:,col].argmax())
        if not (1<=b[0]<=5 and d[0]<=80):continue
        if rel[ypk,col]<rel[ypk,col-1]-2 or rel[ypk,col]<rel[ypk,col+1]-2:continue
        # Require a persistent extension at two phases and a return towards the source.
        grade="trace"
        if ((min(b[1]-b[0],b[2]-b[0]+1)>=2 or min(a[1]-a[0],a[2]-a[0]+1)>=3)
           and b[1]>=b[0]+1 and b[2]>=b[0]+1 and d[1]>=10 and b[4]<=b[0]+1):
            grade="minor"
            if (c[1]-c[0]>=2 and c[2]-c[0]>=1 and min(d[:2])>=15 and
                max(a[1]-a[0],b[1]-b[0],c[1]-c[0])>=3 and max(a[1],b[1],c[1])>=5):
                grade="highlight" if max(b[1],c[1])>=5 else "pale"
        peaks.append(dict(x=int(col),y=ypk,absolute=list(map(int,a)),relative=list(map(int,b)),
                          fixed=list(map(int,c)),contrast=d.tolist(),rank=grade))
    return peaks


def measure(row,p,data):
    item=dict(id=row["id"],kind=p and p["kind"],voice=row["voice"],roi=row["roi"])
    assert np.array_equal(data["end"],data["mute"])
    if not p or not row["voice"]:
        assert all(np.array_equal(data["end"],data[t])for t in PHASES)
        return dict(**item,status="control")
    if np.array_equal(data["end"],data["rest"]):
        return dict(**item,status="still")
    hits=primitives(row,p,data)
    rank=("highlight","pale","minor","trace")
    order=sorted(hits,key=lambda z:(rank.index(z["rank"]),-(z["relative"][1]-z["relative"][0]),
                          -(z["fixed"][1]-z["fixed"][0]),-z["contrast"][0],z["x"]))
    return dict(**item,status=order[0]["rank"] if order else "none",center=central(row,data),signals=order)


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label")
    cli.add_argument("--all",action="store_true")
    cli.add_argument("--run",default="r01")
    cli.add_argument("--check",action="store_true")
    args=cli.parse_args()
    assert re.fullmatch("[A-Za-z0-9_-]+",args.label) and re.fullmatch("[A-Za-z0-9_-]+",args.run)
    out=TMP/args.label/args.run
    doc,ledger=read(out)
    info,seq=evidence(args.label)
    assert doc["inputs"]==info
    rows=[]
    for row,p,data in seq:
        fixed=ledger[row["id"]]
        assert row["capture"]==fixed["batch"] and row["roi"]==fixed["roi"]
        assert {t:row["states"][t]["rgb_sha"]for t in PHASE}==fixed["rgb_sha"]
        assert (hashlib.sha256(serial(p)).hexdigest() if p else None)==fixed["profile_sha"]
        rows.append(measure(row,p,data))
    assert len(rows)==len(ledger)==len(set(z["id"]for z in rows))
    if args.all:assert len(rows)==len(CAT)==1667
    packed=jsonl(rows)
    stats=dict(batch=args.label,manifest=sha(out/"manifest.json"),count=len(rows),phases=PHASES,
               categories=Counter(z["status"]for z in rows),
               check=[z["id"] for z in rows if z["status"]=="highlight"],
               light_skin=[z["id"] for z in rows if z["status"]=="pale"],
               rows=hashlib.sha256(packed).hexdigest(),
               tools={k:sha(HERE/k)for k in ("highlights.py","audit.py","changes.py","frames.py","signals.py")})
    persist(out/"highlights",{"measure.jsonl":packed,"summary.json":serial(stats)},args.check)
    print(stats["categories"],stats["check"],stats["light_skin"])
    print(hashlib.sha256(serial(stats)).hexdigest())


if __name__=="__main__":main()
