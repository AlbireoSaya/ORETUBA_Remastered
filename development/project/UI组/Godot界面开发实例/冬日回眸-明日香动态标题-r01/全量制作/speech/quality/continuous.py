"""Check every sampled speech frame against the signed source envelope and native same-ID panel phases.

The temporal fit never uses the amplitude or the phase log to select a visual
state. Only logged time is used for a separate source-curve alignment check.
No image writing, interpolation of images or virtual frame filling.
"""
import argparse,hashlib,json,math,re
from collections import Counter
import numpy as np
from audit import jsonl,persist,serial
from frames import BASE,CAT,HERE,PHASE,RELEASE,TMP,VOICES,VOICE_SHA,evidence,ident,load,sha
from changes import read
from regions import overlay
from signals import Field,count,diff,warm_pixels
from campaign import TRIALS

PLAN=RELEASE/"selections/all-lines.json"
PIN="f9c3dd9dd77fee2b9f7c37c2a9abaf5ac5ac2217d4e38acbb6d91d265ee44f3b"
GALLERY="aa706c7a70f60873a0aa7c90fc00be6f19b21e20b621039dec632de031a4143d"
TAGS=("rest","weak","half","peak","end")
SHIFT=tuple((a,b)for a in (-1,0,1)for b in (-1,0,1))


def lerp_window(x):
    v=max(0.,min(1.,x))
    return v*v*(3.-2.*v)


def expected(t,track,curve):
    on=t<track["duration"]
    q=float(np.interp(t*track["hz"],np.arange(len(curve)),curve)) if on else 0.
    tail=1.-lerp_window((t-max(0.,track["duration"]-.14))/.14)
    weight=max(q,lerp_window(t/.115)*tail) if on else 0.
    return on,q,weight


def planned(run):
    assert sha(PLAN)==PIN
    table=load(PLAN)
    assert table["actors_index"]==VOICE_SHA and table["frames"]==12546 and table["tail"]==12 and table["fps"]==60
    choices=TMP/TRIALS/run/"select_tracks.json"
    assert sha(choices)==table["ranking"]
    guide=load(choices)
    assert guide["inputs"]==sha(TMP/TRIALS/run/"manifest.json")
    ids=table["ids"]
    assert len(ids)==len(set(ids))==35 and set(ids)==set(table["details"])
    assert {x["actor"]for x in table["details"].values()}==set(VOICES)
    cursor=0
    for uid in ids:
        point=table["details"][uid]
        actor=CAT[ident(uid)]["actor_id"]
        track=VOICES[actor]
        assert point["actor"]==actor and point["id"]==uid and point["start"]==cursor
        assert point["length"]==track["duration"] and point["voice"]==track["voice_id"]
        assert point["source"]==track["audio"] and track["hz"]==100
        assert re.fullmatch(r"res://(motion/voices/[a-z0-9]+|actor/voice/asuka)\.(ogg|wav)",track["audio"])
        assert track["curve"]=="res://motion/voices/"+actor+".json"
        for entry in ("audio","curve"):
            assert point[entry+"_hash"]==sha(BASE.parent/track[entry].removeprefix("res://"))
        assert point["frames"]==math.ceil(track["duration"]*60)+12
        cursor+=point["frames"]
        purpose=point["purpose"]
        if purpose in ("peak_minimum","weak_minimum"):
            category="small" if purpose=="peak_minimum" else "weak"
            assert uid==guide["actors"][actor][category][0]["id"]
    assert cursor==table["frames"]
    return table


def signature(row,p,states):
    """Actual motion cells plus one-pixel neighbours, in unresampled screen coordinates."""
    f=Field(row,p,"rest")
    active=np.logical_or.reduce([diff(states[t],states["rest"])>10 for t in TAGS[1:]])
    active&=f.live|f.arc
    assert np.any(active)
    pad=np.pad(active,1)
    h,w=active.shape
    area=np.logical_or.reduce([pad[i:i+h,j:j+w]for i in range(3)for j in range(3)])
    assert not (area[[0,-1],:].any()or area[:,[0,-1]].any())
    # Predeclare the live window's anchor exactly as the probe rounds it.
    center=np.floor(np.asarray(row["states"]["rest"]["center"])+.5).astype(int)-row["roi"][:2]
    xx,yy=80-center[0],52-center[1]
    y,x=np.where(area)
    inner=(f.core&f.local)[y,x]
    assert inner.any()
    x=x+xx
    y=y+yy
    assert x.min()>=1 and y.min()>=1 and x.max()<159 and y.max()<103
    targets=np.stack([states[t][area]for t in TAGS]).astype(np.float32)
    noise=np.mean((targets[0]-targets[3])**2)
    assert noise>0
    roi=[int(x.min()),int(y.min()),int(x.max()+1),int(y.max()+1)]
    return x,y,targets,inner,float(noise),roi


def measure(raw,features):
    """RMS distances to (rest, weak, half, peak, end) after at most one whole-pixel registration."""
    x,y,target,inner,noise,roi=features
    # Every frame is already anchored on the moving mouth. Extra integer alignment
    # compensates the screen rounding of a 3 to 6 pixel feature.
    distances=np.full((len(raw),len(target)),np.inf)
    for dx,dy in SHIFT:
        patch=raw[:,y+dy,x+dx,:].astype(np.float32)
        for j,ref in enumerate(target):
            d=np.mean((patch-ref)**2,axis=(1,2))
            distances[:,j]=np.minimum(distances[:,j],d)
    distances=np.sqrt(distances/noise)
    patch=raw[:,y,x,:].astype(np.int16)
    count10=np.zeros(len(raw),dtype=int)
    count10[1:]=(np.max(np.abs(patch[1:]-patch[:-1]),axis=2)>10).sum(axis=1)
    same=np.zeros(len(raw),dtype=bool)
    same[1:]=np.all(patch[1:]==patch[:-1],axis=(1,2))
    warm=warm_pixels(*np.moveaxis(patch[:,inner,:],2,0)).sum(axis=1)
    # No temporal smoothing. The ratio is compared across the same ID only.
    visual=distances[:,0]/np.maximum(distances[:,0]+distances[:,3],1.e-9)
    return distances,count10,same,warm,visual


def number(v):return round(float(v),6)


def summary(samples,measured):
    distances,count10,same,warm,visual=measured
    q=np.asarray([z["q"]for z in samples])
    speech=np.asarray([z["weight"]for z in samples])
    active=np.asarray([z["active"]for z in samples])
    assert set(active)=={True,False} and np.all(~active[-12:])
    core=active&(speech>=.999)
    rest=core&(q<=.08)
    high=core&(q>=.70)
    # Keep the objective thresholds, and separately identify missing phase groups.
    change=np.abs(np.diff(q,prepend=q[0]))
    big=core&np.roll(core,1)&(change>=.15)
    def med(a,mask):return number(np.median(a[mask]))if mask.any()else None
    def corr(a,b):
        if a.size<2 or np.std(a)<1.e-7 or np.std(b)<1.e-7:return None
        return number(np.corrcoef(a,b)[0,1])
    def details(mask):
        return dict(n=count(mask),q=med(q,mask),visual=med(visual,mask),warm=med(warm,mask),
            rest=med(distances[:,0],mask),peak=med(distances[:,3],mask),end=med(distances[:,4],mask))
    dist=np.where(core,np.abs(visual-q),-1)
    worst=np.argsort(-dist,kind="stable")[:3]
    return dict(steady=count(core),strong_step=count(big),strong_exact_repeat=np.flatnonzero(big&same).tolist(),
        strong_below11=np.flatnonzero(big&(count10==0)).tolist(),
        opening_correlation=corr(q[core],visual[core]),pigment_correlation=corr(q[core],warm[core]),
        rest=details(rest),strong=details(high),tail=details(~active),largest_score_offsets=worst.tolist(),
        closest=Counter(TAGS[j]for j in np.argmin(distances[core,:4],axis=1)))

def run(label,base,version,full):
    plan=planned(version)
    folder=RELEASE/label
    result=load(folder/"result.json")
    terminal=result["terminal"]
    assert result["source_unchanged"] and not result["errors"] and not terminal["errors"] and not terminal["observer_errors"]
    assert terminal["returncode"]==0 and terminal["desktop_closed"] and terminal["cleanup_ok"] and not terminal["timed_out"]
    probe=load(folder/"probe.json")
    assert probe["window"]==[1080,810] and not probe["errors"]
    info=probe["details"]["tracks"]["har"]
    assert info["pixels"]==sha(folder/"har.rgb") and info["log"]==sha(folder/"har.jsonl")
    companion=base.split("+")[-1]
    parent,renderer=overlay(label)
    assert (parent,renderer)==overlay(companion) and renderer["motion/gateway/gallery.gd"]==GALLERY
    assert all(result["after"][k]==v for k,v in renderer.items())
    names=plan["ids"] if full else ["portrait:har01i","portrait:har02i","portrait:mit01b","portrait:dai01b"]
    assert set(names)==set(info["items"])
    if not full:assert label=="small02" and base=="set05+set06b"
    inputs,series=evidence(base)
    doc,ledger=read(TMP/base/version)
    assert doc["inputs"]==inputs and inputs["geometry"]==renderer["motion/faces/speech.json"]
    frames={r["id"]:(r,p,data)for r,p,data in series if r["id"] in names}
    assert set(frames)==set(names)
    table=[]
    measures={}
    with (folder/"har.rgb").open("rb")as stream,(folder/"har.jsonl").open("rb")as logs:
        for uid in names:
            r,p,states=frames[uid]
            assert ledger[uid]["rgb_sha"]=={t:r["states"][t]["rgb_sha"]for t in PHASE}
            assert sha(BASE/"voices/index.json")==VOICE_SHA
            assert r["voice"] and p and p["kind"]==r["speech_kind"]
            trial=plan["details"][uid]
            if full:assert trial["start"]==len(table)
            actor=trial["actor"]
            count_frames=trial["frames"]
            track=VOICES[actor]
            curve=load(BASE/track["curve"].removeprefix("res://motion/"))
            assert count_frames==info["items"][uid]["frames"]
            data=np.empty((count_frames,104,160,3),np.uint8)
            entries=[]
            for n in range(count_frames):
                sample=json.loads(logs.readline())
                assert sample["id"]==uid and sample["recording"]==track["voice_id"] and sample["valid"]
                assert sample["frame"]==n and abs(sample["t"]-n/60)<1.e-6
                on,q,weight=expected(n/60,track,curve)
                assert sample["active"]==sample["playing"]==on,(uid,n,sample["active"],on)
                assert abs(sample["expected"]-q)<1.1e-5 and abs(sample["mouth"]-q)<1.1e-5,(uid,n,q)
                assert abs(sample["speech"]-weight)<1.1e-5,(uid,n,sample["speech"],weight)
                live=sample["live"]
                x,y,w,h=live["roi"]
                assert (w,h)==(160,104) and x>=285 and y>=87 and x+w<=1059 and y+h<=667
                assert stream.tell()==live["offset"] and live["bytes"]==w*h*3
                raw=stream.read(live["bytes"])
                assert len(raw)==w*h*3
                data[n]=np.frombuffer(raw,np.uint8).reshape(h,w,3)
                entries.append(dict(id=uid,frame=n,active=on,origin=[x,y],q=sample["mouth"],weight=sample["speech"],
                    q_error=number(abs(sample["mouth"]-q)),weight_error=number(abs(sample["speech"]-weight)),
                    sha256=hashlib.sha256(raw).hexdigest()))
            assert sum(z["q"]<1.e-6 for z in entries)==info["items"][uid]["quiet"]
            assert abs(max(z["q"]for z in entries)-info["items"][uid]["peak"])<1.e-5
            features=signature(r,p,states)
            measured=measure(data,features)
            report=summary(entries,measured)
            report.update(n=count_frames,purpose=trial["purpose"],actor=actor,kind=p["kind"],bounds=features[-1],
                          cells=int(features[0].size),reference_rms=number(math.sqrt(features[-2])))
            measures[uid]=report
            dist,n10,same,pigment,visual=measured
            for n,z in enumerate(entries):
                z.update(same=bool(same[n]),motion10=int(n10[n]),warm=int(pigment[n]),visual=number(visual[n]),
                         distance=[number(v)for v in dist[n]])
            table.extend(entries)
        assert not logs.read(1) and not stream.read(1)
        assert stream.tell()==(folder/"har.rgb").stat().st_size
    if full:assert len(table)==plan["frames"]
    detail=jsonl(table)
    stats=dict(batch=label,reference=base,all_lines=full,plan=PIN,reference_manifest=sha(TMP/base/version/"manifest.json"),
        probe=sha(folder/"probe.json"),actual=sha(folder/"actual.json"),result=sha(folder/"result.json"),
        rgb=info["pixels"],log=info["log"],geometry=inputs["geometry"],distance_order=TAGS,
        frames=len(table),voices=len({z["actor"]for z in measures.values()}),end_frames=sum(not z["active"]for z in table),
        max_curve_error=max(z["q_error"]for z in table),max_weight_error=max(z["weight_error"]for z in table),
        strong_steps=sum(z["strong_step"]for z in measures.values()),
        repeats={k:z["strong_exact_repeat"]for k,z in measures.items()if z["strong_exact_repeat"]},
        faint={k:z["strong_below11"]for k,z in measures.items()if z["strong_below11"]},
        metrics=measures,detail=hashlib.sha256(detail).hexdigest(),
        tools={k:sha(HERE/k)for k in ("continuous.py","campaign.py","regions.py","changes.py","frames.py","audit.py","signals.py")})
    return stats,detail


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("batch")
    cli.add_argument("reference")
    cli.add_argument("--all",action="store_true")
    cli.add_argument("--check",action="store_true")
    cli.add_argument("--test",action="store_true")
    cli.add_argument("--run",default="r01")
    a=cli.parse_args()
    assert all(re.fullmatch("[a-z0-9_-]+",s)for s in (a.batch,a.run,*a.reference.split("+")))
    meta,detail=run(a.batch,a.reference,a.run,a.all)
    if not a.test:
        persist(TMP/a.batch/a.run/"lines",{"frames.jsonl":detail,"summary.json":serial(meta)},a.check)
    print(hashlib.sha256(serial(meta)).hexdigest(),meta["frames"],meta["strong_steps"],meta["repeats"],meta["faint"])
    for k,z in meta["metrics"].items():
        print(k,z["opening_correlation"],z["pigment_correlation"],z["rest"]["visual"],z["strong"]["visual"],z["tail"]["end"])
