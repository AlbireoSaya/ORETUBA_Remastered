"""Recompute B/C/D eyelid edge evidence from signed native RGB windows only.

The compiled FINISH constant determines the actual cuts, including changes
made by the stage owner. No engine, original CGs or image outputs are used.
"""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import json
import numpy as np
from guard_eye import FI, FT, EV, RUNS, PINS, MASTER, Eye, pixels, report, read, sha, records, dump
from proof_edges import key, layered, score, layout
from recheck import signed, clocks, native, stamp, margin_stamp, guard_result

GUARDS = ("left", "right", "keep_brow", "brow_width")


def points(values):
    assert len(values) == 8 and all(np.isfinite(values))
    answer = [values[i:i+2] for i in range(0,8,2)]
    while len(answer)>2 and answer[-1]==answer[-2]:
        answer.pop()
    assert all(a[0]<b[0] for a,b in zip(answer,answer[1:]))
    return answer


def compiled(stage, labels):
    cfg = read(stage/"corrections.json")
    inputs = cfg["fringe_inputs"]
    level = len(inputs)-1
    assert level in (1,2)
    assert inputs == {name:sha(FI/name) for name in ["cuts.jsonl", *[f"tune{i:02}.jsonl" for i in range(1,level+1)]]}
    pins = records(stage/"cuts.jsonl")
    assert len(set(map(key,pins)))==len(pins)
    source = {key(z):z for z in pins if z["n"] in labels}
    assert source == {key(z):z for z in layered(level) if z["n"] in labels}
    text = (stage/"surface.gd").read_text("utf8")
    assert text.count("const FINISH := ")==1
    rules = json.loads(text.split("const FINISH := ",1)[1].split("\n}",1)[0]+"}")
    result = []
    for n in sorted(labels):
        row,card,_,_ = report(n)
        current = rules.get(row["sha256"],{})
        index = 0
        for actor,person in enumerate(card["people"]):
            for eye,item in enumerate(person["eyes"]):
                opts = current.get(str(index),{})
                index += 1
                k = (n,actor,eye)
                if k not in source and not {"left","right","brow"}.intersection(opts):
                    continue
                assert "code" in opts
                base = source.pop(k,{})
                data = dict(n=n,id=row["id"],sha256=row["sha256"],actor=actor,eye=eye,style=item["style"])
                for token,field in (("left","left"),("right","right"),("brow","keep_brow")):
                    if field in base:
                        assert token in opts,k
                    if token in opts:
                        data[field] = points(opts[token])
                if "brow" in opts:
                    data["brow_width"] = opts["brow_width"]
                if not base:
                    data["role"] = "extra_special" if item["style"] else "extra"
                elif any(base.get(r)!=data.get(r) for r in GUARDS):
                    data["role"] = "overridden"
                else:
                    data["role"] = "table"
                result.append(data)
        assert index == row["eyes"]
    assert not source, sorted(source)
    return result


def geometry(entry,row,card):
    """Match the historical proof mask, including its fixed comparison envelope."""
    if entry["style"]==0:
        return layout(entry,row)
    _,actor,eye = key(entry)
    engine = Eye(card,actor,eye,"high")
    x0,y0,x1,y1 = next(w["eyes"][eye] for w in row["windows"] if w["person"]==actor)
    yy,xx = np.mgrid[y0:y1,x0:x1]
    screen = np.c_[xx.ravel()+.5,yy.ravel()+.5]
    local = engine.local(screen)
    assert np.max(abs(engine.screen(local)-screen))<.001
    x,y = local.T
    model = engine.e
    line = np.asarray(model["line"])
    knots = model.get("knots",np.linspace(model["lo"],model["hi"],len(line)))
    ok = (model["lo"]-5<=x)&(x<=model["hi"]+5)
    ok &= (y>np.interp(x,knots,line[:,0])-5)&(y<np.interp(x,knots,line[:,2])+5)
    sides,brow = np.zeros(len(x),bool), np.zeros(len(x),bool)
    for edge,sign in (("left",-1),("right",1)):
        if edge in entry:
            v,u = np.array(entry[edge]).T
            sides |= sign*(x-np.interp(y,v,u))>1.5
    if "keep_brow" in entry:
        u,v = np.array(entry["keep_brow"]).T
        brow = (x>u[0]+.5)&(x<u[-1]-.5)&(abs(y-np.interp(x,u,v))<entry["brow_width"]-.65)
    return np.s_[y0:y1,x0:x1],ok,sides&ok,brow&ok


def streamed_hash(high, boxes):
    """Hash complete scanlines without writing or constructing a replacement image."""
    state = hashlib.sha256()
    ordered = sorted(boxes.values(),key=lambda w:w[0])
    for y in range(1080):
        pos, spans = 0,[]
        for left,top,right,bottom,rgb in ordered:
            if not top<=y<bottom:
                continue
            strip = rgb[y-top]
            for l0,r0,other in spans:
                lo,hi = max(left,l0),min(right,r0)
                if lo<hi:
                    assert np.array_equal(other[lo-l0:hi-l0],strip[lo-left:hi-left])
            if pos<left:
                state.update(high[y,pos:left].tobytes())
            if pos<right:
                state.update(strip[max(left,pos)-left:].tobytes())
            spans.append((left,right,strip))
            pos = max(right,pos)
        state.update(high[y,pos:].tobytes())
    return state.hexdigest()


def sampler(root,probe,row,case,high,prior,tag):
    frames = case["frames"]
    f = frames[tag]
    n = row["n"]
    if f["reuse"]:
        return lambda j,sl: prior[sl]
    if "file" in f:
        current = native(root,probe,f,f"ev-{n:03}-{tag}",(1440,1080)).astype(np.int16)
        return lambda j,sl: current[sl]
    assert f["outside"] == frames["high"]["outside"]
    assert len(f["windows"]) == len(row["windows"])
    boxes = {}
    for window,expected in zip(f["windows"],row["windows"]):
        left,top,right,bottom = expected["box"]
        actor = expected["person"]
        label = f"ev-{n:03}-{tag}-p{actor}"
        assert window["person"]==actor and actor not in boxes
        assert window["rect"]==[left,top,right-left,bottom-top]
        assert window["id"]==case["id"] and window["tag"]==tag and window["n"]==n
        assert probe["records"][label]==window
        rgb = native(root,probe,window,label,(right-left,bottom-top))
        boxes[actor] = left,top,right,bottom,rgb
    assert streamed_hash(high,boxes)==f["rgb"]
    def read_area(actor,sl):
        left,top,right,bottom,rgb = boxes[actor]
        y,x = sl
        assert left<=x.start<x.stop<=right and top<=y.start<y.stop<=bottom
        return rgb[y.start-top:y.stop-top,x.start-left:x.stop-left].astype(np.int16)
    return read_area


def mis72(hi,prior,pull):
    area = np.s_[318:354,472:490]
    def dark(rgb):
        r,g,b = rgb.transpose(2,0,1)
        return (r>g+3)&(r>b+3)&(r<=110)&(g<80)&(b<80)
    def retained(rgb):
        return int(np.sum(dark(hi[area])&dark(rgb)&(np.max(abs(rgb-hi[area]),2)<=2)))
    return [retained(v) for v in (hi[area],prior[area],pull(0,area))]


def check(no):
    assert __debug__ and no>=6 and no!=7
    root,probe,block,shots,manifest = signed(no)
    manifest["guard"] = guard_result(root)
    labels = {s["n"]:s for s in shots if 63<=s["n"]<=242}
    stage = EV/"revisions"/f"{no:02}"
    pins = compiled(stage,labels)
    assert pins
    counts = Counter()
    details = []
    originals = {}
    for n in sorted({p["n"] for p in pins}):
        row,card,base,run = report(n)
        if run.name not in originals:
            originals[run.name] = dict(guard=guard_result(run),manifest=sha(run/"event.jsonl"),probe=sha(run/"probe.json"))
        case = labels[n]
        assert not case["failures"] and case["exit_rgb"]==base["exit_rgb"]==block["blank"]
        assert all(case[k]==row[k] for k in ("id","n","sha256","people","eyes","size"))
        clocks(row,case["natural"],base["natural"])
        states = case["frames"]
        assert set(states)==set(base["frames"])
        for tag,old in base["frames"].items():
            new = states[tag]
            assert new["state"]==old["state"] and new["original"]==old["original"]
            if not old["original"]:
                assert old["channels"]==new["channels"]
            assert new["reuse"]==(new["rgb"]==old["rgb"])
        assert states["high"]["reuse"] and states["art"]["reuse"],n
        hi = pixels(n,"high")
        src = hi.astype(np.uint8)
        assert stamp(src)==states["high"]["rgb"]
        assert margin_stamp(src,row["windows"])==states["high"]["outside"]
        counts["cards"] += 1
        group = [(z,geometry(z,row,card)) for z in pins if z["n"]==n]
        for tag in ("half","shut"):
            prior = pixels(n,tag)
            assert stamp(prior.astype(np.uint8))==base["frames"][tag]["rgb"]
            pull = sampler(root,probe,row,case,src,prior,tag)
            if n==157:
                manifest[f"mis72_{tag}"] = mis72(hi,prior,pull)
            for entry,(sl,valid,side,brow) in group:
                _,actor,eye = key(entry)
                ref = hi[sl].reshape(-1,3)
                new = pull(actor,sl).reshape(-1,3)
                before = score(prior[sl].reshape(-1,3),ref,valid,side,brow)
                after = score(new,ref,valid,side,brow)
                assert after["moving"]>0,(key(entry),tag)
                size = int((side|brow).sum())
                counts[tag+"_eyes"] += 1
                counts[tag+"_zone"] += size
                counts[tag+"_exact"] += after["exact"]
                for label in ("side","brow"):
                    counts[tag+"_old_"+label] += before[label]
                    counts[tag+"_"+label] += after[label]
                details.append(dict(**entry,tag=tag,side=int(side.sum()),brow=int(brow.sum()),zone=size,old=before,trial=after))
    manifest.update(version=1,table=sha(stage/"cuts.jsonl"),metadata=sha(stage/"corrections.json"),
        reader=sha(FI/"window_check.py"),agenda=sha(EV/"agenda.jsonl"),master=PINS[MASTER],originals=originals,
        roles=dict(Counter(z["role"] for z in pins)),selected=sorted({p["n"] for p in pins}),
        totals=dict(counts),result=hashlib.sha256(dump(details)).hexdigest())
    return manifest,details


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--trial",type=int,required=True)
    action = cli.add_mutually_exclusive_group()
    action.add_argument("--check",action="store_true")
    action.add_argument("--save",action="store_true")
    cfg = cli.parse_args()
    manifest,details = check(cfg.trial)
    print(manifest["label"],manifest["roles"],manifest["totals"])
    print("changed protected samples",[(key(z),z["tag"],z["trial"]["side"],z["trial"]["brow"])
        for z in details if z["trial"]["side"] or z["trial"]["brow"]][:40])
    if cfg.save or cfg.check:
        place = FT/f"windows-{cfg.trial:02}"
        if cfg.save:
            place.mkdir(exist_ok=True)
        for name,content in (("result.jsonl",dump(details)),("manifest.json",dump([manifest]))):
            path = place/name
            if cfg.save and not path.exists():
                with path.open("xb") as stream:
                    stream.write(content)
            assert path.read_bytes()==content,path
        print(place.name,"verified",sha(place/"manifest.json"))
    if any(z["trial"]["side"] or z["trial"]["brow"] for z in details):
        raise SystemExit("Nonzero protected-boundary deviation, inspect the listed native samples.")


if __name__ == "__main__":
    main()
