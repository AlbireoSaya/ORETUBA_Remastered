"""Review the final R16 trial's fringe strips and the two empty historical windows."""
import argparse
import numpy as np
import window_check as w

PIN="4da3e468c89bb8b3dd248208040d4c06563c8f19d3a5b8f88e1fc00b88be2f13"
TARGET={67,80,81,87,126,157,177,180,190,197,202,237}


def run():
    folder=w.FT/"windows-16"
    assert w.sha(folder/"manifest.json")==PIN
    record=w.read(folder/"manifest.json")
    assert w.sha(folder/"result.jsonl")==record["result"]
    assert all(w.sha(w.FI/k)==v for k,v in record["tools"].items())
    labels=[d for d in w.records(folder/"result.jsonl")if d["tag"]=="shut" and d["n"]in TARGET]
    assert {w.key(d)for d in labels if not d["zone"]}=={(67,0,1),(197,0,1)}
    root,probe,block,shots,info=w.signed(16)
    assert all(record[k]==v for k,v in info.items()) and w.guard_result(root)==record["guard"]
    subset={q["n"]:q for q in shots if q["n"]>=63}
    prior,_,_,earlier,sample=w.signed(14)
    assert sample["files"]==info["files"] and w.guard_result(prior)
    matches=[]
    for item in earlier:
        n=item["n"]
        if n<63:continue
        assert not item["failures"] and subset[n]["id"]==item["id"]
        assert all(subset[n]["frames"][t]["rgb"]==item["frames"][t]["rgb"]for t in ("high","half","shut"))
        matches.append(n)
    patches={w.key(z):z for z in w.layered(2)}
    out=[]
    for n in sorted(TARGET):
        q=subset[n]
        row,card,base,original=w.report(n)
        assert not q["failures"]and all(q[k]==row[k]for k in ("id","n","sha256"))
        assert w.guard_result(original)==record["originals"][original.name]["guard"]
        high=w.pixels(n,"high")
        assert w.stamp(high.astype(np.uint8))==q["frames"]["high"]["rgb"]==base["frames"]["high"]["rgb"]
        for tag in ("half","shut"):
            old=w.pixels(n,tag)
            assert w.stamp(old.astype(np.uint8))==base["frames"][tag]["rgb"]
            get=w.sampler(root,probe,row,q,high.astype(np.uint8),old,tag)
            for z in (p for p in labels if p["n"]==n):
                _,actor,index=w.key(z)
                eye=w.Eye(card,actor,index,"high")
                l,t,r,b=next(win["eyes"][index]for win in row["windows"] if win["person"]==actor)
                sl=np.s_[t:b,l:r]
                yy,xx=np.mgrid[t:b,l:r]
                px=np.c_[xx.ravel()+.5,yy.ravel()+.5]
                pos=eye.local(px)
                assert np.max(np.abs(eye.screen(pos)-px))<.001
                x,y=pos.T
                ref=high[sl].reshape(-1,3)
                previous=old[sl].reshape(-1,3)
                now=get(actor,sl).reshape(-1,3)
                def count(mask,area):
                    assert mask.any()
                    delta=np.max(abs(now-ref),axis=1)
                    out.append(dict(n=n,id=q["id"],tag=tag,actor=actor,eye=index,area=area,
                        count=int(mask.sum()),old2=int(np.sum(mask&(np.max(abs(previous-ref),axis=1)>2))),
                        changed=int(np.sum(mask&(delta>0))),over2=int(np.sum(mask&(delta>2))),
                        maximum=int(delta[mask].max())))
                for edge,sign in (("left",-1),("right",1)):
                    if edge not in z:continue
                    u,v=np.asarray(z[edge]).T
                    distance=sign*(x-np.interp(y,u,v))
                    strip=(y>=u[0]-1)&(y<=u[-1]+1)&(distance>1.5)&(distance<9.5)
                    count(strip,edge)
                if w.key(z)==(67,0,1):
                    # No hair gate on this eyelid. The registered change is the floor.
                    axis=eye.e
                    knots=axis["knots"][10:15]
                    old_floor=[a[2]for a in axis["line"][10:15]]
                    floor=patches[w.key(z)]["lower"]
                    revised=[floor.get(str(i),v)for i,v in enumerate(old_floor,10)]
                    before=np.interp(x,knots,old_floor)
                    after=np.interp(x,knots,revised)
                    within=(x>knots[0])&(x<knots[-1])
                    count(within&(y>before+1.5)&(y<after-1.5),"gap")
                    count(within&(y>after+1.5)&(y<before-1.5),"cheek")
    meta=dict(inputs=[PIN,sample["manifest"]],same_rgb_high_half_shut=matches,
              script=w.sha(w.FI/"edge_strips.py"),entries=out)
    return meta


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    actions=cli.add_mutually_exclusive_group()
    actions.add_argument("--save",action="store_true")
    actions.add_argument("--check",action="store_true")
    a=cli.parse_args()
    meta=run()
    result=w.FT/"windows-16/strips.json"
    body=w.dump([meta])
    if a.save or a.check:
        if a.save and not result.exists():
            with result.open("xb")as f:f.write(body)
        assert result.read_bytes()==body
        print(w.sha(result))
    print("R14 same",meta["same_rgb_high_half_shut"])
    for tag in ("half","shut"):
        side=[z for z in meta["entries"]if z["tag"]==tag and z["area"]in ("left","right")]
        print(tag,{k:sum(z[k]for z in side)for k in ("count","old2","changed","over2")})
    print("Extras",[(z["n"],z["actor"],z["eye"],z["tag"],z["count"],z["changed"])for z in meta["entries"]if z["n"]in (67,177,197)or z["changed"]])
