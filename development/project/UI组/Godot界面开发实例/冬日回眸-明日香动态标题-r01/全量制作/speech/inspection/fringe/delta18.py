"""Verify the single B/C/D fringe change in stage 18. Stage 16 stays signed in place."""
import argparse,json
import numpy as np
import window_check as w
from edge_strips import PIN


def parse(number):
    stage=w.EV/"revisions"/str(number)
    prefix,tail=(stage/"surface.gd").read_text("utf-8").split("const FINISH := ")
    rules,suffix=tail.split("\n}",1)
    return prefix,json.loads(rules+"}"),suffix,w.sha(stage/"paper.gdshader")


def audit():
    folder=w.FT/"windows-16"
    assert w.sha(folder/"manifest.json")==PIN
    prior=w.read(folder/"manifest.json")
    assert prior["result"]==w.sha(folder/"result.jsonl")
    assert all(w.sha(w.FI/k)==v for k,v in prior["tools"].items())
    left,base,tail,before=parse(16)
    right,latest,other,after=parse(18)
    assert left==right and tail==other and before==after
    tested=w.records(w.EV/"agenda.jsonl")
    assert [z["n"]for z in tested]==list(range(1,243))
    differing=[z["n"]for z in tested if z["n"]>=63 and base.get(z["sha256"])!=latest.get(z["sha256"])]
    assert differing==[185]
    row,card,original,run=w.report(185)
    tag=row["sha256"]
    changes=latest[tag]["0"]["left"]
    assert latest[tag]=={**base[tag],"0":{**base[tag]["0"],"left":changes}}
    assert "left" not in base[tag]["0"]
    assert w.guard_result(run)==prior["originals"][run.name]["guard"]
    high=w.pixels(185,"high")
    rgb=high.astype(np.uint8)
    refs={}
    for i in (16,18):
        d,p,block,shots,signature=w.signed(i)
        guard=w.guard_result(d)
        if i==16:
            assert prior["guard"]==guard and all(prior[k]==v for k,v in signature.items())
        else:
            assert signature["files"]["motion/cg/surface.gd"]=="74d565617d5344d3a95e7d44092e0127011cd756952b64f3646a5a406b3fe315"
        assert signature["files"]["motion/cg/paper.gdshader"]==before
        for n in (185,186):
            q=next(z for z in shots if z["n"]==n)
            assert not q["failures"]and q["sha256"]==tested[n-1]["sha256"]and q["exit_rgb"]==block["blank"]
            if n==186:
                assert q["eyes"]==0
                still={t:q["frames"][t]["rgb"]for t in ("art","high","half","shut")}
                if i==16:reference=still
                assert still==reference and still["high"]==still["half"]==still["shut"]
                continue
            assert q["eyes"]==2 and q["id"]==row["id"]
            assert q["frames"]["high"]["rgb"]==w.stamp(rgb)==original["frames"]["high"]["rgb"]
            assert q["frames"]["art"]["rgb"]==original["frames"]["art"]["rgb"]
            w.clocks(row,q["natural"],original["natural"])
            refs[i]=(d,p,q,signature,guard)
    results=[]
    for phase in ("half","shut"):
        old=w.pixels(185,phase)
        assert w.stamp(old.astype(np.uint8))==original["frames"][phase]["rgb"]
        pick={i:w.sampler(d,p,row,q,rgb,old,phase)for i,(d,p,q,_,_)in refs.items()}
        for eye,boundary in ((0,"left"),(1,"right")):
            trace=w.points(latest[tag][str(eye)][boundary])
            entry=dict(n=185,actor=0,eye=eye,style=card["people"][0]["eyes"][eye]["style"])
            entry[boundary]=trace
            sl,valid,side,brow=w.geometry(entry,row,card)
            l,t,r,b=row["windows"][0]["eyes"][eye]
            yy,xx=np.mgrid[t:b,l:r]
            coords=w.Eye(card,0,eye,"high")
            x,y=coords.local(np.c_[xx.ravel()+.5,yy.ravel()+.5]).T
            u,v=np.asarray(trace).T
            dist=(x-np.interp(y,u,v))*(1 if eye else -1)
            strip=(y>=u[0]-1)&(y<=u[-1]+1)&(dist>1.5)&(dist<9.5)
            ref=high[sl].reshape(-1,3)
            src=pick[16](0,sl).reshape(-1,3)
            dst=pick[18](0,sl).reshape(-1,3)
            assert np.any(dst!=ref)
            difference=np.any(dst!=src,axis=1)
            assert (not difference.any()) if eye else difference.any()
            def score(mask):
                assert mask.any()
                return dict(n=int(mask.sum()),before=int(np.any(src[mask]!=ref[mask],axis=1).sum()),
                            after=int(np.any(dst[mask]!=ref[mask],axis=1).sum()))
            results.append(dict(id=row["id"],eye=eye,tag=phase,edge=boundary,profile=trace,
                                changed=int(difference.sum()),core=score(side),strip=score(strip)))
    return dict(stage16=PIN,number=185,stage18=refs[18][3],guard=refs[18][4],static_186=reference,
                source=w.sha(w.FI/"delta18.py"),target=results)


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    actions=cli.add_mutually_exclusive_group()
    actions.add_argument("--save",action="store_true")
    actions.add_argument("--check",action="store_true")
    a=cli.parse_args()
    result=audit()
    rows=result["target"]
    print([(x["tag"],x["eye"],x["changed"],x["core"],x["strip"])for x in rows])
    assert all(x["core"]["after"]==x["strip"]["after"]==0 for x in rows)
    if a.save or a.check:
        path=w.FT/"delta-18.json"
        content=w.dump([result])
        if a.save and not path.exists():
            with path.open("xb")as stream:stream.write(content)
        assert path.read_bytes()==content
        print(w.sha(path))
