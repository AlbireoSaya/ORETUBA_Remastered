"""Compare real voice-clock captures with the same pose in the matching seven-state sweep."""
from pathlib import Path
import argparse, re, io, hashlib
from PIL import Image
import numpy as np
from frames import CAT,HELD,HERE,RELEASE,SP,TMP,evidence,ident,load,sha
from signals import Field,count,diff,features,n3,added_ink
from audit import serial,jsonl,persist

def crop_same(img,box,sweep,roi):
    a,b,w,h=box; c,d,i,j=roi
    x=max(a,c);y=max(b,d);u=min(a+w,c+i);v=min(b+h,d+j)
    assert x<u and y<v
    region=diff(img[y-b:v-b,x-a:u-a],sweep[y-d:v-d,x-c:u-c])
    return count(region),count(region>10),int(region.size)

def load_sample(f,block):
    x,y,w,h=block["roi"]
    assert w>=1 and h>=1 and x>=0 and y>=0 and x+w<=1080 and y+h<=810
    assert block["bytes"]==3*w*h
    f.seek(block["offset"])
    return np.frombuffer(f.read(block["bytes"]),np.uint8).reshape(h,w,3).astype(np.int16)

def track_report(label,base,full=False):
    assert re.fullmatch("[A-Za-z0-9_-]+",label)
    folder=RELEASE/label
    result=load(folder/"result.json")
    assert not result["errors"] and result["source_unchanged"] and result["terminal"]["returncode"]==0
    probe=load(folder/"probe.json")
    assert not probe["errors"] and probe["window"]==[1080,810]
    track=probe["details"]["tracks"]
    assert sha(folder/"tracks.rgb")==track["rgb"] and sha(SP/"voice/times.json")==track["plan"]
    plan=load(SP/"voice/times.json")["actors"]
    info,seq=evidence(base)
    assert info["format"]=="native_rgb8"
    overlay=load(folder/"actual.json")["overlay"]["overlay"]
    original=load(RELEASE/base.split("+")[-1]/"actual.json")["overlay"]["overlay"]
    assert overlay==original, "Voice and sweep overlays differ"
    known={v["id"] for v in track["entries"].values() if "frames" in v}
    cases={r["id"]:(r,p,data) for r,p,data in seq if r["id"] in known}
    assert set(cases)==known
    if full:assert set(track["entries"])=={v["actor_id"] for v in CAT.values()}
    frame_sets={frozenset(case["frames"]) for case in track["entries"].values() if "frames" in case}
    assert len(frame_sets)==1
    phase_order=("rest","weak","half","peak","tail") if "weak" in next(iter(frame_sets)) else ("rest","half","peak","tail")
    table=[];nometer=[];ranges=[];verified_png=set()
    with (folder/"tracks.rgb").open("rb") as f:
        for selected,item in track["entries"].items():
            uid=item["id"];k=ident(uid);key=CAT[k]["actor_id"]
            assert selected==key or selected==uid
            if "frames" not in item:
                state=item["audio"]
                assert key not in plan and not state["available"] and not state["playing"] and not state["mouth"]
                assert not item.get("stage_mouth",0) and not item["face"].get("speech",0)
                nometer.append(uid);continue
            assert key in plan and k not in HELD
            row,p,baseframes=cases[uid]
            assert row["voice"] and set(item["frames"])==set(phase_order)
            record=dict(id=uid,actor=key,kind=p["kind"],voice_id=item["voice"]["voice_id"],phases={})
            steady={}
            for phase in phase_order:
                value=item["frames"][phase]; state=value["state"]
                mouth=state["mouth"]
                assert value["valid"] and state["voice_id"]==record["voice_id"] and state["character_id"]==key
                assert abs(value["n"]/60-value["t"])<1e-4 and abs(state["elapsed"]-value["t"])<1e-4
                assert state["playing"]==state["active"]==(phase!="tail")
                if phase=="tail":assert mouth==0
                else:
                    goal=plan[key]["points_60fps"][phase]
                    assert goal["frame60"]==value["n"] and abs(mouth-goal["level"])<1e-4
                z=dict(time=n3(value["t"]),frame=value["n"],mouth=n3(mouth))
                for mode in ("live","steady"):
                    block=value[mode]; pixels=load_sample(f,block)
                    ranges.append((block["offset"],block["offset"]+block["bytes"]))
                    face=value["face" if mode=="live" else "steady_face"]
                    assert abs(face["mouth"]-mouth)<1e-4 and (face["speech"]>0)==(phase!="tail")
                    assert face["speech_kind"]==p["kind"]
                    x,y,w,h=block["roi"]
                    xy=row["center"] if mode=="steady" else [x+w/2,y+h/2]
                    sub=dict(row,roi=block["roi"],states={mode:{"center":xy}})
                    fov=Field(sub,p,mode)
                    assert not fov.cut
                    feat=features(pixels,fov)
                    z[mode]={"depth":feat["depth"],"red":feat["red"],"cover":feat["cover"],"speech":n3(face["speech"])}
                    if mode=="live" and selected==uid:
                        name=f"{k}-{phase}"
                        png=probe["records"][name]
                        assert png["id"]==uid and abs(png["mouth"]-mouth)<1e-4
                        blob=(folder/(name+".png")).read_bytes()
                        assert hashlib.sha256(blob).hexdigest()==png["png"]
                        with Image.open(io.BytesIO(blob)) as im:
                            assert im.size==tuple(probe["window"]) and im.mode in ("RGB","RGBA")
                            assert np.array_equal(np.asarray(im)[y:y+h,x:x+w,:3],pixels)
                        verified_png.add(name)
                    if mode=="steady":
                        steady[phase]=(block["roi"],pixels,fov)
                        ref="end" if phase=="tail" else "rest"
                        z["different"],z["different10"],z["intersection"]=crop_same(pixels,block["roi"],baseframes[ref],row["roi"])
                        z["comparator"]=ref
                record["phases"][phase]=z
            points=record["phases"]
            record["growth"]=n3(points["peak"]["steady"]["depth"]-points["rest"]["steady"]["depth"])
            assert steady["peak"][0]==steady["rest"][0]
            record.update(**added_ink(steady["rest"][1],steady["peak"][1],steady["peak"][2]))
            record["flags"]=[]
            if points["tail"]["different"]:record["flags"].append("end_delta")
            if points["rest"]["different"]:record["flags"].append("pause_delta")
            if points["peak"]["different10"]==0:record["flags"].append("no_change")
            if "weak" in points and points["weak"]["different10"]<8:
                record["flags"].append("small_weak")
            if record["growth"]<1.1:record["flags"].append("pigment_overlap" if record["ink_depth"]>=2 and record["ink_cover"]>=.5 else "little_growth")
            table.append(record)
        cursor=0
        for a,b in sorted(ranges):
            assert a==cursor and b>a
            cursor=b
        assert cursor==(folder/"tracks.rgb").stat().st_size
    if verified_png:assert set(probe["records"])==verified_png
    manifest={"phase_order":phase_order,"verified_live_png":len(verified_png),"base":info,"tracks":label,"probe":sha(folder/"probe.json"),"result":sha(folder/"result.json"),
              "actual":sha(folder/"actual.json"),"rgb":track["rgb"],"plan":track["plan"],"no_meter":nometer,
              "paired":len(table),"different10_min":{t:min(z["phases"][t]["different10"] for z in table) for t in phase_order},
              "paired_differences":{t:sum(z["phases"][t]["different"]!=0 for z in table) for t in phase_order},
              "flags":{z["id"]:z["flags"] for z in table if z["flags"]},
              "tools":{str(name):sha(HERE/name) for name in ("tracks.py","frames.py","signals.py","periphery.py","audit.py")}}
    return manifest,table

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label");cli.add_argument("base")
    cli.add_argument("--run",default="");cli.add_argument("--all",action="store_true");cli.add_argument("--check",action="store_true")
    a=cli.parse_args();assert re.fullmatch("[A-Za-z0-9_-]*",a.run)
    meta,entries=track_report(a.label,a.base,a.all)
    persist(TMP/a.label/a.run,{"tracks.jsonl":jsonl(entries),"manifest.json":serial(meta)},a.check)
    print(meta["paired"],"silent",meta["no_meter"],"flags",meta["flags"])
    print("weakest first",[(z["id"],z["growth"]) for z in sorted(entries,key=lambda z:z["growth"])][:8])
if __name__=="__main__":main()
