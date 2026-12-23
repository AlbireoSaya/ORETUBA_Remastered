"""WINGS-SPEECH-03. Full, reproducible profile build over the approved drawings."""
from argparse import ArgumentParser
from collections import Counter
from trace import *
from borrow import connect,field
import landmarks, closer, recheck
FINAL_SPECIAL="speech.v8.json"
FINAL_SPECIAL_SHA="d25d7fb45764ce94f7f8bd8fe0650199f0d607c876ddd11a31eb219294ec7fd8"
def checked_special(name):
    raw=SP/"special"/name
    assert raw.resolve().parent==(SP/"special").resolve()
    if name==FINAL_SPECIAL:assert digest(raw)==FINAL_SPECIAL_SHA
    return raw

def validate(data,expected):
    assert set(data)==set(expected)
    for k,p in data.items():
        assert k in ROWS and k not in HELD
        w,h=CAT[k]["size"]
        x,y,rw,rh=ROWS[k]["facial"]["mouth"]["rect"]
        lo,hi=p["x"]
        assert 0<lo<hi<w and hi-lo>2 and abs((lo+hi)*.5-x-rw*.5)<rw*.62,(k,x,rw,p["x"])
        a=np.array(p["upper"]); b=np.array(p["lower"])
        assert a.shape==b.shape and 17<=len(a)<=65 and (a<=b).all() and p["gap"]>0,k
        assert abs(np.mean((a+b)*.5)-y-rh*.5)<max(5,rh*.78),k
        assert p["kind"] in ("line","teeth","cavity")
        assert np.all(np.isfinite([a,b]))
        assert min(a)>0 and max(b)<h and np.all(np.isfinite([lo,hi,p["gap"]]))
        assert (p["kind"]=="line")==np.array_equal(a,b),k
        assert 0<=p.get("lift",.24)<=1
        assert .04<=p.get("rest",.095)<=.82
        assert .012<=p.get("gate_width",.065)<=.25
        if "carry" in p:assert p["kind"]=="cavity" and 0<p["carry"]<=hi-lo,k
        if "enamel" in p:assert p["kind"]=="teeth" and .12<=p["enamel"]<=1,k
        if "safe" in p:
            assert 0<=p["safe"][0]<p["safe"][1]<=h,k
        top=p.get("top",[p.get("safe",[0,0])[0]]*len(a))
        bottom=p.get("bottom",[p.get("safe",[0,0])[1]]*len(a))
        assert len(top)==len(a)==len(bottom) and np.all(np.array(top)<np.array(bottom)),k
        if "gate" in p:assert len(p["gate"])==len(a) and min(p["gate"])>=0 and max(p["gate"])<=1,k
        assert min(top)>=0 and max(bottom)<=h
        assert np.all(np.array(top)<a) and np.all(b<np.array(bottom)),k
        if "split" in p:
            z=np.array(p["split"])
            assert len(z)==len(a) and np.all((a<=z)&(z<=b)),k
        if k.startswith("kaz02"):assert max(bottom)<=355.2,k
        if p.get("donor"):
            assert p["donor"].startswith("portrait:") and p["kind"]!="cavity"
            j=p["donor"][9:]
            assert data[j]["kind"]=="cavity" and ROWS[k]["character_id"]==ROWS[j]["character_id"]
            assert CAT[k]["actor_id"]==CAT[j]["actor_id"]
            u,v,t,b=p.get("donor_band",[.115,.885,.15,.85])
            assert 0<=u<v<=1 and 0<=t<b<=1,k
            if "depth" in p:
                xx,yy=p["depth"];other=data[j]
                assert other["x"][0]-2<=xx<=other["x"][1]+2
                assert min(other["upper"])-2<=yy<=max(other["lower"])+2
def main():
    ap=ArgumentParser()
    ap.add_argument("--special",default=FINAL_SPECIAL)
    ap.add_argument("--partial",action="store_true")
    ap.add_argument("--publish-from",help="Current test-table SHA256, required to publish a full candidate")
    ap.add_argument("--compare",action="store_true")
    args=ap.parse_args()
    raw=checked_special(args.special)
    special={k[9:]:v for k,v in load(raw).items()}
    assert set(special)<=SPECIAL
    if not args.partial:assert set(special)==SPECIAL
    data={};ev={}
    for k in ORDER:data[k],ev[k]=trace(k)
    manual(data)
    explicit=landmarks.apply(data)
    tuned=closer.apply(data)
    tuned.update(recheck.apply(data))
    meta=connect(data)
    assert all(v["white"]==0 for v in meta.values()),[(k,v)for k,v in meta.items() if v["white"]]
    for key,v in first().items():data[key[9:]]=v
    assert not set(special)&set(data)
    data.update(special)
    if "kyo01b" in special:
        assert data["kyo01b"]["kind"]=="cavity"
        brush,meta["kyo01b"]=field("kyo01b",data["kyo01b"])
        assert not meta["kyo01b"]["white"]
        for k in ["kyo01","kyo01a"]:data[k].update(brush)
    validate(data,set(NORMAL)|set(special))
    table={"portrait:"+k:data[k] for k in ROWS if k in data}
    contents=compact(table)+"\n"
    sha=hashlib.sha256(contents.encode()).hexdigest()
    target=TEMP/(sha+".json")
    if target.exists():assert digest(target)==sha
    else:put(target,contents)
    method={}
    for k,p in data.items():
        m="special" if k in special else "landmark" if k in explicit else "corrected" if k in tuned else "measured"
        if k in ("hiy02","hiy07","hiy02a","hiy07a","hiy02e","hiy07e","hiy02c","hiy07c","hiy02b","hiy07b","hiy02h","hiy07h"):m="hiy-hand"
        method[k]=m
    stats=dict(sha256=sha,items=len(data),signed=SIGNED,special=digest(raw),
        actors=len(set(ROWS[k]["character_id"] for k in data)),
        kinds=Counter(r["kind"] for r in data.values()),method_counts=Counter(method.values()),
        own=sum(p["kind"]=="cavity" for p in data.values()),
        borrowed=sum(bool(p.get("donor")) for p in data.values()),
        unpaired=[k for k,p in data.items() if not p.get("donor") and p["kind"]!="cavity"],
        retained=sorted(HELD))
    print(compact(stats),flush=True)
    put(TEMP/(sha+".evidence.json"),compact(dict(stats=stats,method=method,donors=meta,measurements=ev)))
    if args.compare:assert digest(OUT)==sha,(digest(OUT),sha)
    if args.publish_from:
        assert not args.partial and digest(OUT)==args.publish_from
        put(OUT,contents)
        assert digest(OUT)==sha
if __name__=="__main__":main()
