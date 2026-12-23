"""Compare the historical screen errors with the pilots and independently sampled, signed native marks."""
from collections import Counter,defaultdict
import argparse,io,hashlib,re
import numpy as np
from PIL import Image
from frames import CAT,ROWS,TMP,RELEASE,HERE,PILOT,LEGACY,cache_profiles,ident,load,sha
from signals import Field,features,diff,n3,count
from sources import read_box,source_box
from audit import run,short,serial,jsonl,persist

NATURAL="7d907be04552838115a46ebe18704d7cd3ae1d6d6758289cc67bb39c089e5758"
def native(uid,p):
    k=ident(uid)
    x,y,w,h=ROWS[k]["facial"]["mouth"]["rect"]
    l,u,r,b=source_box(k)
    row={"id":uid,"rect":[x,y,w,h],"scale":[1.,1.],"roi":[l,u,r-l,b-u],
         "states":{"source":{"center":[x+.5*w,y+.5*h]}}}
    f=Field(row,p,"source")
    pixels=read_box(k,[l,u,r,b])
    values=features(pixels[:,:,:3],f)
    return {"kind":p["kind"],"native_width":n3(f.span),"native_core":count(f.core),
            "native_depth":values["depth"],"alpha_core":count((pixels[:,:,3]<250)&f.focus),
            "source":[part["sha256"] for part in CAT[k].get("parts",[])] or [CAT[k]["sha256"]]}

def old_pairs():
    """Historical same-pose voice/zero pairs. Count only changes within a static broad reference window."""
    folder=RELEASE/"natural02"
    assert sha(folder/"probe.json")==NATURAL
    result=load(folder/"result.json")
    assert not result["errors"] and result["source_unchanged"] and result["terminal"]["returncode"]==0
    marks=load(RELEASE/"base01/probe.json")["records"]
    probe=load(folder/"probe.json")
    assert not probe["errors"] and probe["window"]==[1080,810]
    records=probe["records"]
    out=[]
    def get(name):
        src=(folder/(name+".png")).read_bytes()
        assert hashlib.sha256(src).hexdigest()==records[name]["png"]
        with Image.open(io.BytesIO(src)) as img:
            assert img.size==(1080,810) and img.mode in ("RGB","RGBA")
            return np.asarray(img)[:,:,:3].astype(np.int16)
    for key,v in records.items():
        if key.endswith("-zero"):continue
        uid=v["id"]; k=ident(uid)
        frame=v["frame"];mode=key.split("-")[1]
        assert mode in ("full","panel") and key==f"{k}-{mode}-{frame:04d}"
        original=records[key+"-zero"]
        assert original["frame"]==frame and uid==original["id"] and original["value"]==0
        assert original["pose"]["mouth"]==0 and v["time"]==original["time"]
        voice=v["voice"]
        assert voice["playing"] and voice["enabled"] and voice["character_id"]==CAT[k]["actor_id"]
        assert abs(voice["mouth"]-v["value"])<1e-5 and abs(v["pose"]["mouth"]-v["value"])<1e-5
        assert abs(frame/60-v["time"])<1e-5 and abs(voice["elapsed"]-v["time"])<1e-5
        a,b=get(key),get(key+"-zero")
        x,y=map(round,marks[f"{k}-{mode}-rest"]["center"])
        delta=diff(a,b)
        local=delta[y-46:y+46,x-72:x+72]
        out.append(dict(id=uid,view=mode,frame=frame,q=n3(v["value"]),exact_zero=v["value"]==0,
                        changed10=count(local>10),outside10=count(delta>10)-count(local>10),changed=count(local)))
    assert len(out)*2==len(records)
    return out

def reports():
    info={};screens=[];base=[];raw={}
    for label in ("base01","roi01","second01"):
        meta,measures=run(label)
        info[label]=meta
        for z in measures:
            uid=z["id"]
            if label=="base01":
                if uid not in raw:raw[uid]=native(uid,cache_profiles(PILOT)[uid])
                art=raw[uid]
                base.append(dict(id=uid,mode=z["view"],**art,scale=z["scale"],
                                 source_projection=n3(art["native_depth"]*z["scale"]),
                                 f2_depth=z["features"]["art"]["depth"],f2_width=z["width_px"]))
            row=short(z)
            row.update(q=z["mouth"],peak_cover=z["features"]["peak"]["cover"],
                       f2_depth=z["features"]["art"]["depth"],geometry_reference_only=bool(meta.get("reference_only")))
            if meta.get("reference_only"):
                # The older renderer had no such safety profile. Don't report a newer boundary as a past violation.
                row.update(critical=None,guard=None,outside=None,flags=z["hints"])
            screens.append(row)
    pairs=old_pairs()
    issues=Counter(f for x in screens if x["batch"]=="base01" for f in x["flags"])
    manifest=dict(inputs=info,natural_probe=NATURAL,originals=len(raw),rendered_sets=len(screens),
                  legacy_flags=issues,natural_pairs=len(pairs),natural_pauses=sum(z["exact_zero"] for z in pairs),
                  zero_that_changed=sum(z["exact_zero"] and z["changed"]!=0 for z in pairs),
                  positive_no_difference=sum(not z["exact_zero"] and not z["changed10"] for z in pairs),
                  tools={s:sha(HERE/s) for s in ("audit.py","frames.py","signals.py","periphery.py","calibrate.py")})
    return {"manifest.json":serial(manifest),"native.jsonl":jsonl(base),"paired.jsonl":jsonl(pairs),"pilots.jsonl":jsonl(screens)},manifest

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run",default="");p.add_argument("--check",action="store_true")
    a=p.parse_args();assert re.fullmatch("[a-zA-Z0-9_-]*",a.run)
    files,manifest=reports()
    persist(TMP/"calibration"/a.run,files,a.check)
    print({k:v for k,v in manifest.items() if k not in ("inputs","tools")})
