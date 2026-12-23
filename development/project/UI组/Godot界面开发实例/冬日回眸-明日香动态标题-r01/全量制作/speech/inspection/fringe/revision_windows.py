"""Verify a later full-screen B/C/D sample against the immutable revision 09 and its signed inputs."""
import argparse
import hashlib,json
from collections import Counter
import numpy as np
import window_check as w

ANCHOR="461ea1e4b9628c37e416a47441953d653acbccff43eb25cde2f1fb8b1ebc72c2"


def active(stage,labels):
    basis=w.EV/"revisions"/"09"
    receipt=w.FT/"windows-09"/"manifest.json"
    assert w.sha(receipt)==ANCHOR
    old=w.read(receipt)
    assert old["table"]==w.sha(basis/"cuts.jsonl") and old["metadata"]==w.sha(basis/"corrections.json")
    assert old["reader"]==w.sha(w.FI/"window_check.py")
    former={w.key(x):x for x in w.compiled(basis,labels)}
    cfg=w.read(stage/"corrections.json")
    assert cfg["based_on"]=={k:w.sha(basis/k) for k in ("candidate.gd","paper.gdshader","surface.gd")}
    assert cfg["fringe_inputs"]==w.read(basis/"corrections.json")["fringe_inputs"]
    assert cfg["fringe_inputs"]=={k:w.sha(w.FI/k)for k in ("cuts.jsonl","tune01.jsonl","tune02.jsonl")}
    assert w.sha(stage/"selection.json")==w.sha(basis/"selection.json")
    if (stage/"cuts.jsonl").is_file():assert w.sha(stage/"cuts.jsonl")==old["table"]
    text=(stage/"surface.gd").read_text("utf-8")
    assert text.count("const FINISH := ")==1
    rules=json.loads(text.split("const FINISH := ",1)[1].split("\n}",1)[0]+"}")
    result=[]
    for n in sorted(labels):
        row,card,_,_=w.report(n)
        current=rules.get(row["sha256"],{})
        assert all(0<=int(x)<row["eyes"]for x in current)
        index=0
        for actor,person in enumerate(card["people"]):
            for eye,item in enumerate(person["eyes"]):
                opts=current.get(str(index),{})
                index+=1
                key=(n,actor,eye)
                if key not in former and not {"left","right","brow"}.intersection(opts):continue
                assert "code" in opts
                before=former.pop(key,{})
                new=dict(id=row["id"],n=n,sha256=row["sha256"],actor=actor,eye=eye,style=item["style"])
                for param,field in (("left","left"),("right","right"),("brow","keep_brow")):
                    if field in before:assert param in opts,key
                    if param in opts:new[field]=w.points(opts[param])
                if "keep_brow" in new:new["brow_width"]=opts["brow_width"]
                new["from09"]=before.get("role","extra")
                new["delta"]="add" if not before else ("adjust" if any(before.get(k)!=new.get(k)for k in w.GUARDS)else "same")
                result.append(new)
        assert index==row["eyes"]
    assert not former and result
    return result


def verify(number):
    assert __debug__ and number>=16
    root,probe,block,shots,meta=w.signed(number)
    meta["guard"]=w.guard_result(root)
    assert meta["accepted"]==list(range(1,243)) and len(shots)==242
    labels={z["n"]:z for z in shots if 63<=z["n"]<=242}
    assert set(labels)==set(range(63,243))
    stage=w.EV/"revisions"/f"{number:02}"
    pins=active(stage,labels)
    orig={}
    details=[]
    totals=Counter()
    for n in sorted({p["n"]for p in pins}):
        row,card,base,run=w.report(n)
        if run.name not in orig:
            orig[run.name]=dict(guard=w.guard_result(run),manifest=w.sha(run/"event.jsonl"),probe=w.sha(run/"probe.json"))
        case=labels[n]
        assert not case["failures"] and base["exit_rgb"]==case["exit_rgb"]==block["blank"]
        assert all(case[k]==row[k]for k in ("id","n","sha256","people","eyes","size"))
        w.clocks(row,case["natural"],base["natural"])
        states=case["frames"]
        assert states.keys()==base["frames"].keys()
        for tag,b in base["frames"].items():
            current=states[tag]
            assert b["state"]==current["state"] and b["original"]==current["original"]
            if not b["original"]:assert b["channels"]==current["channels"]
            assert current["reuse"]==(b["rgb"]==current["rgb"])
        assert states["high"]["reuse"] and states["art"]["reuse"]
        high=w.pixels(n,"high")
        original=high.astype(np.uint8)
        assert w.stamp(original)==states["high"]["rgb"]
        assert w.margin_stamp(original,row["windows"])==states["high"]["outside"]
        totals["cards"]+=1
        group=[(p,w.geometry(p,row,card))for p in pins if p["n"]==n]
        for tag in ("half","shut"):
            prior=w.pixels(n,tag)
            assert w.stamp(prior.astype(np.uint8))==base["frames"][tag]["rgb"]
            pull=w.sampler(root,probe,row,case,original,prior,tag)
            if n==157:meta["mis72_"+tag]=w.mis72(high,prior,pull)
            for item,(sl,ok,side,brow) in group:
                ref=high[sl].reshape(-1,3)
                raw=pull(item["actor"],sl).reshape(-1,3)
                previous=w.score(prior[sl].reshape(-1,3),ref,ok,side,brow)
                new=w.score(raw,ref,ok,side,brow)
                assert new["moving"]>0
                protect=side|brow
                size=int(protect.sum())
                count=int(np.any(raw[protect]!=ref[protect],axis=1).sum())
                assert not count or new["side"]+new["brow"]>=count
                totals[tag+"_eyes"]+=1
                totals[tag+"_zone"]+=size
                totals[tag+"_exact"]+=new["exact"]
                for edge in ("side","brow"):
                    totals[tag+"_old_"+edge]+=previous[edge]
                    totals[tag+"_"+edge]+=new[edge]
                details.append(dict(**item,tag=tag,side=int(side.sum()),brow=int(brow.sum()),zone=size,
                                    changed=count,old=previous,trial=new))
    tab=w.dump(details)
    meta.update(anchor=ANCHOR,correction=w.sha(stage/"corrections.json"),
        tools={f:w.sha(w.FI/f)for f in ("window_check.py","revision_windows.py","proof_edges.py","guard_eye.py")},
        reader={f:w.sha(w.EV/f)for f in ("recheck.py","agenda.py","coordinates.py")},
        master=w.PINS[w.MASTER],agenda=w.sha(w.EV/"agenda.jsonl"),originals=orig,
        origins=Counter(z["from09"]for z in pins),changes=Counter(z["delta"]for z in pins),
        totals=totals,selected=sorted({p["n"]for p in pins}),result=hashlib.sha256(tab).hexdigest())
    return meta,tab,[(w.key(z),z["tag"],z["changed"])for z in details if z["changed"]]


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--trial",type=int,required=True)
    action=cli.add_mutually_exclusive_group()
    action.add_argument("--save",action="store_true")
    action.add_argument("--check",action="store_true")
    a=cli.parse_args()
    metadata,body,issues=verify(a.trial)
    print(metadata["changes"],metadata["totals"],metadata.get("mis72_shut"))
    if a.save or a.check:
        folder=w.FT/f"windows-{a.trial:02}"
        if a.save:folder.mkdir(exist_ok=True)
        for name,data in (("result.jsonl",body),("manifest.json",w.dump([metadata]))):
            f=folder/name
            if a.save and not f.exists():
                with f.open("xb")as stream:stream.write(data)
            assert f.read_bytes()==data
        print(w.sha(folder/"manifest.json"))
    if issues:
        print(issues)
        raise SystemExit("Protected pixel mismatch recorded")


if __name__=="__main__":main()
