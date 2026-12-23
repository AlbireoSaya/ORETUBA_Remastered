"""Measure only released, authenticated engine viewports. Produces numbers, never images."""
from __future__ import annotations
import argparse
from collections import Counter
from guard_eye import *
from evidence import BASE,ASSET,GUARD

def edition(no):
    root=RUNS/f"eventtrial{no:02}"
    staged=EV/"revisions"/f"{no:02}"
    actual=read(root/"actual.json")
    assert actual["baseline"]==BASE and actual["assets"]==ASSET and actual["guard"]==GUARD
    expected={f"motion/cg/{n}":sha(staged/n) for n in ("surface.gd","paper.gdshader")}
    assert {k:v for k,v in actual["overlay"]["overlay"].items() if k.startswith("motion/cg/")}==expected
    assert sha(staged/"candidate.gd") in actual["helpers"].values()
    probe=read(root/"probe.json")
    assert probe["window"]==[1440,1080] and not probe["errors"]
    sec=probe["details"]["event"]
    assert sec["ok"] and not sec["failures"] and sec["cards"]==PINS[MASTER] and sec["order"]==ORDER
    assert sec["manifest"]==sha(root/"event.jsonl")
    accepted=sec["accepted"]
    assert accepted==[p["n"]for p in records(root/"event.jsonl")]
    assert len(accepted)==sec["count"]==len(set(accepted))
    return root,staged,set(accepted),expected

def key(r):
    return r["n"],r["actor"],r["eye"]

def layered(level):
    assert 0<=level<=50
    files=[FI/"cuts.jsonl"]+[FI/f"tune{i:02}.jsonl" for i in range(1,level+1)]
    fingerprint={
        "cuts.jsonl":"184dd7f027c78158309ee56df1c94efadce37f4ddff26a7f0c5d56057302de0f",
        "tune01.jsonl":"98ce061a330ed649a4dd48a7c06c4e2f95335b982957ba6939c77d3a43696571",
        "tune02.jsonl":"c598440c14c4688faa0c8725d6c533135dadf2a2d6f7a79044722a0226e0d8fa",
    }
    result={}
    for path in files:
        if path.name in fingerprint:assert sha(path)==fingerprint[path.name],path
        block=records(path)
        assert len(set(map(key,block)))==len(block)>0
        for z in block:
            validate(z)
            result[key(z)]=z
    return list(result.values())

def signed(n,no):
    row,c,base,run=report(n)
    for tag in ("high","half","shut"):
        assert tag in row["tags"] and base["frames"][tag]["state"]["breath"]==1
    if no:
        _,_,new,_=report(n,no)
        assert not new["failures"] and new["natural"]==base["natural"]
        assert new["exit_rgb"]==base["exit_rgb"]
        for tag in row["tags"]:
            f0=base["frames"][tag]; f1=new["frames"][tag]
            assert f0["state"]==f1["state"] and f0["original"]==f1["original"]
            if not f0["original"]:assert f0["channels"]==f1["channels"]
            if tag not in ("half","shut"):assert f0["rgb"]==f1["rgb"],(n,tag)
    return row,base,run.name

def layout(z,row):
    n,j,k=key(z)
    e=profile(n,j,k)
    l,t,r,b=next(a["eyes"][k] for a in row["windows"] if a["person"]==j)
    yy,xx=np.mgrid[t:b,l:r]
    screen=np.c_[xx.ravel()+.5,yy.ravel()+.5]
    point=e.local(screen)
    assert np.max(abs(e.screen(point)-screen))<.001
    x,y=point.T
    p=e.e
    valid=(x>=p["lo"]-5)&(x<=p["hi"]+5)
    line=np.array(p["line"])
    top=np.interp(x,p["knots"],line[:,0])
    bot=np.interp(x,p["knots"],line[:,2])
    valid&=(y>top-5)&(y<bot+5)
    masked=np.zeros(len(x),bool)
    for edge,sgn in (("left",-1),("right",1)):
        if edge not in z:continue
        v,u=np.array(z[edge]).T
        masked|=sgn*(x-np.interp(y,v,u))>1.5
    brow=np.zeros_like(masked)
    if z.get("keep_brow"):
        u,v=np.array(z["keep_brow"]).T
        brow=(x>u[0]+.5)&(x<u[-1]-.5)&(abs(y-np.interp(x,u,v))<z["brow_width"]-.65)
    return np.s_[t:b,l:r],valid,masked&valid,brow&valid

def count(x):
    return int(np.count_nonzero(x))

def score(t,hi,valid,masked,brow):
    delta=np.max(abs(t-hi),axis=1)
    red,green,blue=hi.T
    ink=(red>green+3)&(red>blue+3)&(red<=110)&(green<80)&(blue<80)
    # Dark reddish eyelashes, warm hair, iris and brows may all fit this test.
    zone=masked|brow
    return dict(side=count(masked&(delta>2)),brow=count(brow&(delta>2)),
        lightened=count(zone&((t[:,0]-red)>40)),ink_like=count(zone&ink&(delta<=2)),
        moving=count(valid&(delta>10)),exact=count(zone&(delta==0)))

def run(args):
    trace={}
    no=args.trial
    if no:
        root,staged,accepted,expected=edition(no)
        trace[staged.name]=[sha(staged/"candidate.gd"),sha(root/"probe.json"),sha(root/"actual.json"),expected]
        pins=records(staged/"cuts.jsonl")
        if args.tune is not None:
            want={key(z):z for z in layered(args.tune) if z["n"] in accepted and z["n"]<=args.upto}
            seen={key(z):z for z in pins if 63<=z["n"]<=args.upto and z["n"] in accepted}
            assert want==seen,sorted(set(want)^set(seen))
    else:
        accepted=set(range(63,args.upto+1))
        pins=layered(args.tune or 0)
    chosen=[z for z in pins if z["n"] in accepted and 63<=z["n"]<=args.upto]
    chosen.sort(key=key)
    assert chosen and len({key(z)for z in chosen})==len(chosen)
    for z in chosen:validate(z)
    results=[]
    for n in sorted(set(z["n"]for z in chosen)):
        row,base,src=signed(n,no)
        if src not in trace:trace[src]=[sha(RUNS/src/"probe.json"),sha(RUNS/src/"event.jsonl")]
        normal=pixels(n,"high")
        tests={(tag,v):pixels(n,tag,v) for tag in ("half","shut") for v in sorted({0,no})}
        for z in [z for z in chosen if z["n"]==n]:
            j,k=z["actor"],z["eye"]
            sl,valid,masked,brow=layout(z,row)
            hi=normal[sl].reshape(-1,3)
            out=dict(n=n,id=row["id"],actor=j,eye=k,side=count(masked),brow=count(brow))
            for (tag,v),img in tests.items():
                phase=("trial_" if v else "initial_")+tag
                out[phase]=score(img[sl].reshape(-1,3),hi,valid,masked,brow)
                assert out[phase]["moving"]>0,(n,j,k,phase)
            results.append(out)
    subset=hashlib.sha256(dump(chosen)).hexdigest()
    sums={k:dict(sum((Counter(z[k]) for z in results),Counter())) for k in results[0] if k.startswith(("initial_","trial_"))}
    info=dict(version=1,trial=no,upto=args.upto,cuts=subset,files=trace,agenda=sha(EV/"agenda.jsonl"),master=PINS[MASTER],
        hands=sorted({z["n"]for z in chosen}),entries=len(chosen),side=sum(z["side"]for z in results),
        brow=sum(z["brow"]for z in results),total=sums,sha256=hashlib.sha256(dump(results)).hexdigest())
    print(info["entries"],"eyes",len(info["hands"]),"pictures",subset)
    print(json.dumps(sums,sort_keys=True))
    if no:
        print("review",[(key(z),z["trial_shut"]["side"],z["trial_shut"]["brow"])for z in results if z["trial_shut"]["side"] or z["trial_shut"]["brow"]][:25])
    if args.check or args.save:
        head=f"trial{no:02}" if no else f"tune{args.tune:02}" if args.tune else "base"
        scope=FT/f"{head}-{args.upto}"
        if args.save:scope.mkdir(exist_ok=True)
        for f,data in [("result.jsonl",dump(results)),("manifest.json",dump([info]))]:
            p=scope/f
            if args.save and not p.exists():
                with p.open("xb") as fp:fp.write(data)
            assert p.read_bytes()==data,p
        print(scope.name,"verified",sha(scope/"manifest.json"))
if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--trial",type=int,default=0,choices=[0,*range(4,100)])
    cli.add_argument("--tune",type=int,default=None)
    cli.add_argument("--upto",type=int,choices=[122,183,242],default=242)
    action=cli.add_mutually_exclusive_group()
    action.add_argument("--check",action="store_true")
    action.add_argument("--save",action="store_true")
    run(cli.parse_args())
