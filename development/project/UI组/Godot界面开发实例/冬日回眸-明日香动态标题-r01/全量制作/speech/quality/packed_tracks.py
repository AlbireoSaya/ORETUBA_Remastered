"""Packed direct cue checks and the independent HIY1045 lower-lip replay."""
import argparse
from collections import Counter
import hashlib,io,json,math,re
import numpy as np
from PIL import Image
from audit import persist,serial,jsonl
from campaign import V7
from changes import read
from continuous import expected,signature,measure,summary,number
from frames import BASE,HERE,TMP,SP,RELEASE,PHASE,VOICES,evidence,ident,load,sha
from packed_regions import signed_pack
from regions import overlay
from signals import Field,features,n3,added_ink,diff,count
from tracks import crop_same,load_sample,track_report

SPECIAL="portrait:extra_hiy_003_v167"
SMALL="fd35b6f2e330c228eafd707bfdebad5817f665ffa3529c92a59ab8910fb8aade"
POINTS=("rest","weak","half","peak","tail")


def screen(folder,probe,uid,key,mouth,pixels,roi):
    z=probe["records"][key]
    assert z["id"]==uid and abs(z["mouth"]-mouth)<1.e-4
    path=folder/(key+".png")
    blob=path.read_bytes()
    assert hashlib.sha256(blob).hexdigest()==z["png"]
    x,y,w,h=roi
    with Image.open(io.BytesIO(blob))as frame:
        assert frame.size==tuple(probe["window"])and frame.mode in ("RGB","RGBA")
        assert np.array_equal(np.asarray(frame)[y:y+h,x:x+w,:3],pixels)


def direct(folder,probe,idx,targets,plan):
    seen=set()
    ranges=[]
    output=[]
    entries=probe["details"]["tracks"]["entries"]
    assert set(entries)==set(targets)
    with (folder/"tracks.rgb").open("rb")as f:
        for uid in targets:
            row,p,base=idx[uid]
            key=row["actor"]
            ref=VOICES[key]
            curve=load(BASE/ref["curve"].removeprefix("res://motion/"))
            item=entries[uid]
            assert uid==item["id"]and abs(item["voice"]["duration"]-ref["duration"])<1.e-12
            assert dict(item["voice"],duration=ref["duration"])==ref
            assert row["voice"] and set(item["frames"])==set(POINTS)
            record=dict(id=uid,actor=key,kind=p["kind"],voice_id=ref["voice_id"],phases={})
            steady={}
            for tag in POINTS:
                val=item["frames"][tag]
                state=val["state"]
                n=val["n"]
                active,q,wt=expected(n/60,ref,curve)
                assert active==(tag!="tail")and state["active"]==state["playing"]==active
                assert val["valid"]and state["voice_id"]==ref["voice_id"]and state["character_id"]==key
                assert abs(val["t"]-n/60)<1.e-5 and abs(state["elapsed"]-val["t"])<1.e-4
                assert abs(state["mouth"]-q)<1.e-4
                if active:
                    cue=plan[key]["points_60fps"][tag]
                    assert n==cue["frame60"]and abs(state["mouth"]-cue["level"])<1.e-4
                else:assert state["mouth"]==0 and n==math.ceil(ref["duration"]*60)+8
                metrics=dict(time=n3(val["t"]),frame=n,mouth=n3(q))
                for mode in ("live","steady"):
                    block=val[mode]
                    pixels=load_sample(f,block)
                    x,y,w,h=block["roi"]
                    ranges.append((block["offset"],block["offset"]+block["bytes"]))
                    face=val["face" if mode=="live"else"steady_face"]
                    assert abs(face["mouth"]-q)<1.e-4 and abs(face["speech"]-wt)<1.e-4
                    assert face["speech_kind"]==p["kind"] and (face["speech"]>0)==active
                    anchor=[x+w/2,y+h/2]if mode=="live"else row["center"]
                    at=Field(dict(row,roi=block["roi"],states={mode:dict(center=anchor)}),p,mode)
                    assert not at.cut
                    traits=features(pixels,at)
                    metrics[mode]=dict(depth=traits["depth"],red=traits["red"],cover=traits["cover"],speech=n3(face["speech"]))
                    if mode=="live":
                        name=ident(uid)+"-"+tag
                        screen(folder,probe,uid,name,state["mouth"],pixels,block["roi"])
                        assert name not in seen
                        seen.add(name)
                    else:
                        steady[tag]=block["roi"],pixels,at
                        compare="end"if tag=="tail"else "rest"
                        metrics["different"],metrics["different10"],metrics["intersection"]=crop_same(pixels,block["roi"],base[compare],row["roi"])
                        metrics["comparator"]=compare
                record["phases"][tag]=metrics
            pairs=record["phases"]
            record["growth"]=n3(pairs["peak"]["steady"]["depth"]-pairs["rest"]["steady"]["depth"])
            assert steady["peak"][0]==steady["rest"][0]
            record.update(**added_ink(steady["rest"][1],steady["peak"][1],steady["peak"][2]))
            flags=[]
            if pairs["tail"]["different"]:flags.append("end_delta")
            if pairs["rest"]["different"]:flags.append("pause_delta")
            if not pairs["peak"]["different10"]:flags.append("no_change")
            if pairs["weak"]["different10"]<8:flags.append("small_weak")
            if record["growth"]<1.1:
                flags.append("pigment_overlap"if record["ink_depth"]>=2 and record["ink_cover"]>=.5 else "little_growth")
            record["flags"]=flags
            output.append(record)
    cursor=0
    for a,b in sorted(ranges):
        assert a==cursor and b>a
        cursor=b
    assert cursor==(folder/"tracks.rgb").stat().st_size and len(seen)==5*len(targets)
    return output,seen


def dot(pixels,x,y,reference=0):
    a=pixels[y:y+15,x-5:x+6,2].astype(float)
    assert a.shape==(15,11)
    skin=np.maximum(202,np.maximum(np.median(a[:,:3],axis=1),np.median(a[:,8:],axis=1)))
    level=np.maximum(a[:,3:8]-skin[:,None],0)
    peak=int(level.max())
    mask=level>=.5*(reference or peak)
    return dict(peak=peak,height=count(mask.any(axis=1)),width=count(mask.any(axis=0)),above_six=int(np.maximum(level-6,0).sum()))


def reflection(folder,probe,index):
    info=probe["details"]["tracks"]["reflect"]
    row,p,base=index[SPECIAL]
    source=VOICES[row["actor"]]
    assert info["id"]==SPECIAL and info["recording"]==source["voice_id"]=="HIY1045"
    assert sha(folder/"reflect.rgb")==info["pixels"] and sha(folder/"reflect.jsonl")==info["log"]
    curve=load(BASE/source["curve"].removeprefix("res://motion/"))
    total=math.ceil(source["duration"]*60)+12
    assert total==info["frames"]
    x0,y0,_,_=row["roi"]
    ranking=TMP/"set07"/"r01"/"highlights"
    assert sha(ranking/"summary.json")=="84733ccaa1f55535ea3acae39e7e1001138b6627196c9eb5f19ff129fa209f5d"
    assert sha(ranking/"measure.jsonl")==load(ranking/"summary.json")["rows"]
    ref=next(z for z in map(json.loads,(ranking/"measure.jsonl").read_bytes().splitlines())if z["id"]==SPECIAL)
    assert ref["roi"]==row["roi"]
    x,y=ref["signals"][0]["x"],round(row["actual_center"][1]-y0)
    point=dot(base["end"],x,y)
    point_x=x+80+x0-math.floor(row["center"][0]+.5)
    point_y=y+52+y0-math.floor(row["center"][1]+.5)
    tags=("weak","muted","restored","sound")
    assert set(tags)==set(info["points"])
    items=[]
    data=np.empty((total,104,160,3),np.uint8)
    short={}
    marks={}
    with (folder/"reflect.rgb").open("rb")as f,(folder/"reflect.jsonl").open("rb")as log:
        def block_pixels(z):
            block=z["live"]
            assert block["offset"]==f.tell() and block["roi"][2:]==[160,104]
            a,b,w,h=block["roi"]
            assert a>=285 and a+w<=1059 and b>=87 and b+h<=667
            return load_sample(f,block)
        for n in range(total):
            z=json.loads(log.readline())
            assert z["frame"]==n and z["id"]==SPECIAL and z["recording"]==source["voice_id"]
            assert z["valid"]and abs(z["t"]-n/60)<1.e-6
            on,q,s=expected(n/60,source,curve)
            assert z["playing"]==z["active"]==on
            assert max(abs(z["mouth"]-q),abs(z["expected"]-q),abs(z["speech"]-s))<1.1e-5
            data[n]=block_pixels(z)
            items.append(dict(id=SPECIAL,frame=n,active=on,q=z["mouth"],weight=z["speech"],
                roi=z["live"]["roi"],sha256=hashlib.sha256(data[n].tobytes()).hexdigest(),
                spot=dot(data[n],point_x,point_y,point["peak"])))
        assert not log.read(1)
        for tag in tags:
            z=info["points"][tag]
            assert z["valid"]
            time=(183 if tag=="sound"else 177)/60
            elapsed={"weak":177/60,"muted":0.,"restored":0.,"sound":6/60}[tag]
            on,q,s=expected(elapsed,source,curve)
            on=tag!="muted"
            if not on:q=s=0.
            audio=z["audio"]
            assert abs(z["t"]-time)<1.e-4 and abs(audio["elapsed"]-elapsed)<1.e-4
            assert audio["active"]==on and max(abs(audio["mouth"]-q),abs(z["mouth"]-q),abs(z["speech"]-s))<1.e-4
            buf=block_pixels(z)
            screen(folder,probe,SPECIAL,"reflect-"+tag,z["mouth"],buf,z["live"]["roi"])
            short[tag]=buf
            marks[tag]=dict(t=time,playhead=elapsed,q=q,speech=s,roi=z["live"]["roi"],spot=dot(buf,point_x,point_y,point["peak"]))
        assert not f.read(1)
    features0=signature(row,p,base)
    scores=measure(data,features0)
    metrics=summary(items,scores)
    for n,z in enumerate(items):
        z.update(motion10=int(scores[1][n]),warm=int(scores[3][n]),visual=number(scores[4][n]))
    assert marks["weak"]["roi"]==marks["muted"]["roi"]==marks["restored"]["roi"]==items[177]["roi"]
    diff177=count(diff(short["weak"],data[177]))
    reset=count(diff(short["muted"],short["restored"]))
    cut=count(diff(short["weak"],short["muted"])>10)
    bucket={"low":[],"high":[],"tail":[]}
    for z in items:
        if not z["active"]:bucket["tail"].append(z["spot"])
        elif z["weight"]>.999 and z["q"]<=.08:bucket["low"].append(z["spot"])
        elif z["weight"]>.999 and z["q"]>=.7:bucket["high"].append(z["spot"])
    bins={k:dict(n=len(v),height=Counter(z["height"]for z in v),
                  mass=np.round(np.percentile([z["above_six"]for z in v],[0,25,50,75,100]),3).tolist()if v else [])
          for k,v in bucket.items()}
    results=dict(frames=total,rgb=info["pixels"],index=info["log"],reference=point,xy=[point_x,point_y],moments=marks,
        repeat177=diff177,muted_to_restart=reset,weak_to_muted_above10=cut,metrics=metrics,phase_bins=bins)
    return results,jsonl(items)


def sample(label,base,bundle,version,replay):
    cert=signed_pack(label,bundle)
    root=RELEASE/label
    match=signed_pack(base,bundle)
    assert cert["pack"]==match["pack"]and overlay(label)==overlay(base)
    probe=load(root/"probe.json")
    assert probe["window"]==[1080,810]
    track=probe["details"]["tracks"]
    assert sha(root/"tracks.rgb")==track["rgb"] and sha(SP/"voice/times.json")==track["plan"]
    workbook,ledger=read(TMP/base/version)
    assert workbook["inputs"]["geometry"]==V7
    if not replay:
        meta,records=track_report(label,base,True)
        assert meta["base"]==workbook["inputs"] and meta["paired"]==34 and len(meta["no_meter"])==1
        assert sha(root/"all-lines.json")==sha(RELEASE/"selections/all-lines.json")
        assert meta["phase_order"]==POINTS
        meta["pack_read"]=cert
        meta["tools"]["packed_tracks.py"]=sha(HERE/"packed_tracks.py")
        meta["tools"]["packed_regions.py"]=sha(HERE/"packed_regions.py")
        return meta,records,None
    assert sha(root/"target.json")==SMALL
    targets=load(root/"target.json")
    assert len(targets)==len(set(targets))==11
    grouping=set(targets)|{SPECIAL}
    info,items=evidence(base)
    assert info==workbook["inputs"]
    by={r["id"]:(r,p,d)for r,p,d in items if r["id"]in grouping}
    assert set(by)==grouping
    for uid,(row,p,d)in by.items():
        assert ledger[uid]["rgb_sha"]=={t:row["states"][t]["rgb_sha"]for t in PHASE}
    records,seen=direct(root,probe,by,targets,load(SP/"voice/times.json")["actors"])
    analysis,detail=reflection(root,probe,by)
    snapshot={"reflect-"+k for k in analysis["moments"]}
    assert seen.isdisjoint(snapshot)and seen|snapshot==set(probe["records"])
    meta=dict(pack_read=cert,base=info,tracks=label,phase_order=POINTS,paired=len(records),
        verified_live_png=len(seen),verified_toggle_png=len(snapshot),no_meter=[],
        actual=cert["actual"],probe=cert["probe"],result=cert["result"],rgb=track["rgb"],plan=track["plan"],
        paired_differences={t:sum(z["phases"][t]["different"]!=0 for z in records)for t in POINTS},
        different10_min={t:min(z["phases"][t]["different10"]for z in records)for t in POINTS},
        flags={z["id"]:z["flags"]for z in records if z["flags"]},
        reflection=analysis,reflect_sha=hashlib.sha256(detail).hexdigest(),
        tools={k:sha(HERE/k)for k in ("packed_tracks.py","packed_regions.py","continuous.py","frames.py",
                                       "signals.py","audit.py","tracks.py","campaign.py","changes.py")})
    return meta,records,detail


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label")
    cli.add_argument("base")
    cli.add_argument("bundle")
    cli.add_argument("--run",default="r01")
    cli.add_argument("--check",action="store_true")
    cli.add_argument("--reflection",action="store_true")
    a=cli.parse_args()
    assert all(re.fullmatch("[a-z0-9_-]+",k)for k in (a.label,a.base,a.bundle,a.run))
    meta,records,extra=sample(a.label,a.base,a.bundle,a.run,a.reflection)
    tab=jsonl(records)
    meta["tracks_sha"]=hashlib.sha256(tab).hexdigest()
    out={"manifest.json":serial(meta),"tracks.jsonl":tab}
    if extra is not None:out["reflect.jsonl"]=extra
    persist(TMP/a.label/a.run,out,a.check)
    print(hashlib.sha256(out["manifest.json"]).hexdigest(),meta["paired"],meta["different10_min"],meta["flags"])
    if extra is not None:
        print(meta["reflection"])

