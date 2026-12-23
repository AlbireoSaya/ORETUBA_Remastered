"""Local visual response against the source envelope with in-line timing controls.

Read-only inputs from continuous.py and reflection captures. No frames are
synthesized. Each lag uses the same transitions and excludes fades and tails.
"""
import argparse, hashlib, json, re
import itertools
from collections import Counter
import numpy as np
from audit import serial, persist
from continuous import PIN, planned, number
from frames import TMP, HERE, RELEASE, sha, load, CAT, ident

CALIBRATION={
    "small02":"cffa9a5018d25b6ba39cb122d10e9c07ab57b02e18f8b91793b821895b393797",
    "reflect01":"db39255a11ec3154c9a339e91b202a9aa18c2df86a010a14bea9af5c0fb82bde"}
OFFSETS=tuple(range(-3,4))

def load_capture(label,run,replay):
    folder=TMP/label/run
    if replay:
        pilot=label=="reflect01"
        info=folder/("summary.json"if pilot else "manifest.json")
        frames=folder/("frames.jsonl"if pilot else "reflect.jsonl")
        doc=load(info)
        metric=doc["reflect"if pilot else "reflection"]
        log_name="reflect.jsonl"
        meta={k.removesuffix(".json"):v for k,v in doc["checks"].items()}if pilot else doc
        total=metric["frames"]
        body=doc["detail"if pilot else "reflect_sha"]
        volumes={"portrait:extra_hiy_003_v167":metric["metrics"]}
        stream=metric["rgb"]
        notes=metric["index"]
        actual=RELEASE/label/"reflect.rgb"
    else:
        folder=folder/"lines"
        info=folder/"summary.json";frames=folder/"frames.jsonl"
        doc=meta=load(info)
        assert doc["batch"]==label and doc["plan"]==PIN
        assert sha(TMP/doc["reference"]/run/"manifest.json")==doc["reference_manifest"]
        total=doc["frames"]
        log_name="har.jsonl"
        body=doc["detail"]
        volumes=doc["metrics"]
        stream=doc["rgb"];notes=doc["log"]
        actual=RELEASE/label/"har.rgb"
    assert sha(frames)==body and all(sha(RELEASE/label/(k+".json"))==meta[k]for k in ("actual","result","probe"))
    if label in CALIBRATION:
        assert sha(info)==CALIBRATION[label]
    else:
        link=load(TMP/label/run/"manifest.json")
        assert link["pack_read"]["tag"]==label and link["pack_read"]["probe"]==meta["probe"]
        assert link["pack_read"]["receipt"]==sha(RELEASE/label/"pack-read.json")
    assert sha(actual)==stream and sha(RELEASE/label/log_name)==notes
    data=[json.loads(b)for b in frames.read_bytes().splitlines()]
    assert len(data)==total
    with actual.open("rb")as f,(RELEASE/label/log_name).open("rb")as csv:
        for row in data:
            z=json.loads(csv.readline())
            assert z["frame"]==row["frame"]and z["id"]==row["id"]and z["valid"]
            assert (z["active"],z["mouth"],z["speech"])==(row["active"],row["q"],row["weight"])
            assert f.tell()==z["live"]["offset"]and z["live"]["bytes"]==49920
            assert hashlib.sha256(f.read(49920)).hexdigest()==row["sha256"]
        if not replay:assert not f.read(1)
        assert not csv.read(1)
    return data,volumes,dict(meta=sha(info),frames=body,stream=stream,log=notes)


def line(rows,proof):
    q,y,w=np.array([[r["q"],r["visual"],r["weight"]]for r in rows]).T
    active=np.array([r["active"]for r in rows])
    assert [r["frame"]for r in rows]==list(range(len(rows)))
    core=active&(w>=.999)
    assert int(core.sum())==proof["steady"]
    # At shift +3 the last derivative uses [i+2, i+3]. At -3 the first
    # needs [i-4, i-3]. Admit only positions where all eight frames are steady.
    test=np.flatnonzero(np.lib.stride_tricks.sliding_window_view(core,8).all(axis=1))+4
    def trace(a,b):
        values={}
        for lag in OFFSETS:
            s=a[test];v=b[test+lag]
            values[str(lag)]=None if len(test)<8 or np.std(s)<1.e-8 or np.std(v)<1.e-8 else number(np.corrcoef(s,v)[0,1])
        valid=[(n,values[str(n)])for n in OFFSETS if values[str(n)]is not None]
        maximum=max((r for k,r in valid),default=None)
        peaks=[k for k,r in valid if r==maximum]
        margin=None
        if len(valid)==len(OFFSETS):margin=number(values["0"]-max(r for k,r in valid if k!=0))
        return dict(corr=values,peaks=peaks,margin=margin)
    dy=np.diff(y,prepend=y[0]);dq=np.diff(q,prepend=q[0])
    steps=np.flatnonzero((core&np.roll(core,1))&(abs(dq)>=.15))
    assert len(steps)==proof["strong_step"]
    gain=np.sign(dq[steps])*dy[steps]
    def point(k):
        i=int(steps[k])
        return dict(frame=i,q=number(q[i]),rise=number(dq[i]),visual=number(y[i]),delta=number(dy[i]),
                    signed=number(gain[k]),motion=rows[i]["motion10"])
    floor=np.flatnonzero(core&(q<=.08))
    crest=np.flatnonzero(core&(q>=.70))
    if len(floor)and len(crest):
        split=number(np.median(y[crest])-np.median(y[floor]))
    else:split=None
    return dict(frames=len(rows),steady=int(core.sum()),common=len(test),changes=trace(dq,dy),levels=trace(q,y),
        direction={"up":int((gain>0).sum()),"unchanged":int((gain==0).sum()),"down":int((gain<0).sum())},
        wrong_or_equal=[point(k)for k in np.flatnonzero(gain<=0)],
        smallest=[point(k)for k in np.argsort(gain,kind="stable")[:3]],low_count=len(floor),high_count=len(crest),split=split)


def analyse(label,run,replay):
    plan=planned(run)
    data,volumes,source=load_capture(label,run,replay)
    verdict={}
    ids=[]
    for uid,series in itertools.groupby(data,key=lambda z:z["id"]):
        assert uid not in verdict
        result=line(list(series),volumes[uid])
        if not replay:assert result["frames"]==plan["details"][uid]["frames"]
        result["actor"]=CAT[ident(uid)]["actor_id"]
        verdict[uid]=result
        ids.append(uid)
    if label not in CALIBRATION and not replay:assert ids==plan["ids"]
    assert set(ids)==set(volumes)
    total=Counter()
    for v in verdict.values():total.update(v["direction"])
    detail=dict(source=source,label=label,plan=PIN,lines=len(verdict),frames=len(data),voices=len({v["actor"]for v in verdict.values()}),
                transitions=sum(v["common"]for v in verdict.values()),direction=dict(total),
                zero_best={k:sum(v[k]["peaks"]==[0]for v in verdict.values())for k in ("levels","changes")},
                checks=verdict,tools={k:sha(HERE/k)for k in ("lag_check.py","continuous.py","packed_tracks.py")})
    return detail


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label")
    cli.add_argument("--reflection",action="store_true")
    cli.add_argument("--run",default="r01")
    cli.add_argument("--check",action="store_true")
    a=cli.parse_args()
    assert all(re.fullmatch("[a-z0-9_-]+",tag)for tag in (a.label,a.run))
    meta=analyse(a.label,a.run,a.reflection)
    raw=serial(meta)
    persist(TMP/a.label/a.run/("reflection"if a.reflection else"lines"),{"timing02.json":raw},a.check)
    print(hashlib.sha256(raw).hexdigest(),meta["frames"],meta["transitions"],meta["direction"],meta["zero_best"])
    print({k:[v["changes"]["corr"]["0"],v["changes"]["margin"]]for k,v in meta["checks"].items()})

