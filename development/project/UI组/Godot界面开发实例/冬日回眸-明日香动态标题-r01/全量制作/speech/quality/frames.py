"""Read-only measurement inputs. Only signed portraits and their recorded runtime samples."""
from pathlib import Path
import hashlib, io, json, re, sys
import numpy as np
from PIL import Image
HERE=Path(__file__).resolve().parent
if not __debug__: raise RuntimeError("Run without -O; assertions check the sampling evidence")
sys.path.insert(0,str(HERE))
sys.path.insert(1,str(HERE.parent/"profile"))
from sources import ROWS,CAT,ROOT,SP,P,OUT,HELD,SPECIAL,SIGNED,DATA,CATALOG,digest,load,BASE
VOICE_SHA="128573828c74deed05a93fb1fb6ab30afbda5e8f01d0947cfe176ed0f783519b"
assert digest(BASE/"voices/index.json")==VOICE_SHA
VOICES=load(BASE/"voices/index.json")

ST=ROOT/"临时/Wingless-FullMotion-20261219/speech"
TMP=ST/"quality"
RELEASE=ST/"release"
PILOT="813d00d669c7beb3a2d4442cb14028e349e47f401454aede08b182e2337fe635"
LEGACY="a429365bd2e5692c0b612ad50ef0df6f35a40554ebea3af5f060f9bb2f9ef0b3"
PHASE={"art":(0,0,True,True), "end":(0,0,True,False), "mute":(1,1,False,False),
       "rest":(0,1,True,False),"weak":(.25,1,True,False),"half":(.5,1,True,False),"peak":(1,1,True,False)}

def sha(path):
    with path.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()

def ident(uid):
    prefix,sep,k=uid.partition(":")
    assert (prefix,sep)==("portrait",":") and k in CAT and CAT[k]["id"]==uid,uid
    return k

def cache_profiles(key):
    assert re.fullmatch("[a-f0-9]{64}",key)
    path=TMP/(key+".json")
    prev=RELEASE/"history"/(key+".json")
    if prev.is_file():path=prev
    if not path.is_file():
        src=OUT
        assert sha(src)==key, "Need the matching sampled speech.json in quality/<sha256>.json"
        blob=src.read_bytes()
        assert hashlib.sha256(blob).hexdigest()==key
        with path.open("xb") as f: f.write(blob)
    assert sha(path)==key
    profiles=load(path)
    for uid,profile in profiles.items():
        k=ident(uid)
        assert k not in HELD and profile["kind"] in ("line","teeth","cavity")
        if profile.get("donor"):
            d=ident(profile["donor"])
            assert CAT[d]["actor_id"]==CAT[k]["actor_id"],(uid,d)
            assert profiles[profile["donor"]]["kind"]=="cavity" and not profiles[profile["donor"]].get("turn")
        assert 0<=profile["x"][0]<profile["x"][1]<=CAT[k]["size"][0]
        assert len(profile["upper"])==len(profile["lower"])>=2
    return profiles

def evidence(label):
    if "+" in label:return combined(label)
    assert re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9_-]*",label)
    folder=RELEASE/label
    result=load(folder/"result.json")
    assert not result["errors"] and result["source_unchanged"] and result["terminal"]["returncode"]==0
    assert result["terminal"]["cleanup_ok"] and not result["terminal"]["timed_out"]
    probe=load(folder/"probe.json")
    assert not probe["errors"] and probe["window"]==[1080,810],label
    metadata={"batch":label,"probe":sha(folder/"probe.json"),"actual":sha(folder/"actual.json"),"result":sha(folder/"result.json"),
              "signed":SIGNED,"portraits":DATA,"catalog":CATALOG,"voices":VOICE_SHA}
    runtime=load(folder/"actual.json").get("overlay",{}).get("overlay",{})
    if (folder/"mouth.jsonl").exists():
        vis=probe["details"]["visibility"]
        assert vis["speech"]==runtime["motion/faces/speech.json"]
        assert sha(folder/"mouth.jsonl")==vis["index"]
        assert (folder/"mouth.rgb").stat().st_size==vis["bytes"] and sha(folder/"mouth.rgb")==vis["rgb"]
        assert vis["requested"]==vis["count"]
        metadata.update(format="native_rgb8",geometry=vis["speech"],visibility=vis)
        return metadata,raw_rows(folder,vis,cache_profiles(vis["speech"]))
    if label=="base01":assert metadata["probe"]==LEGACY and not runtime
    # Pilot curves are used as landmarks ONLY for comparison with the old shader.
    geom=runtime.get("motion/faces/speech.json",PILOT)
    metadata.update(format="png",geometry=geom,authored_speech=runtime.get("motion/faces/speech.json"),
                    reference_only="motion/faces/speech.json" not in runtime)
    return metadata,png_rows(folder,probe,cache_profiles(geom))

def raw_rows(folder,vis,profiles):
    seen=set()
    with (folder/"mouth.rgb").open("rb") as f:
        for raw in (folder/"mouth.jsonl").read_text("utf-8-sig").splitlines():
            row=json.loads(raw)
            uid=row["id"]; k=ident(uid); c=CAT[k]
            row["capture"]=folder.name
            assert uid not in seen and row["mode"]=="panel" and row["t"]==.81
            seen.add(uid)
            assert row["actor"]==c["actor_id"] and row["source_size"]==c["size"]
            assert row["voice"]==(c["actor_id"] in VOICES),uid
            assert row["parts"]==[p["sha256"] for p in c.get("parts",[])]
            assert row["sha256"]==c.get("sha256","") and row["available"]==(k not in HELD),uid
            if c.get("recipe_id"):assert row["recipe_id"]==c.get("recipe_id"),uid
            else:assert not row.get("recipe_id"),uid
            assert row["ready"] and row["expression_mix"]==1 and set(row["states"])==set(PHASE)
            if k not in HELD:
                assert row["rect"]==ROWS[k]["facial"]["mouth"]["rect"] and uid in profiles
                assert row["speech_kind"]==profiles[uid]["kind"]
            x,y,w,h=row["roi"]
            assert x>=0 and y>=0 and w>0 and h>0 and x+w<=1080 and y+h<=810
            assert 0<row["scale"][0]==row["scale"][1]<5
            data={}
            for tag,expected in PHASE.items():
                s=row["states"][tag]
                assert (s["q"],s["speech"],s["voice"],s["orig"])==(expected[0],expected[1],expected[2] and row["voice"],expected[3]),(uid,tag)
                if tag!="art":assert np.allclose(s["center"],row["center"],rtol=0,atol=.01)
                assert s["offset"]==f.tell() and s["bytes"]==w*h*3,(uid,tag)
                pixels=f.read(w*h*3)
                s["rgb_sha"]=hashlib.sha256(pixels).hexdigest()
                data[tag]=np.frombuffer(pixels,np.uint8).reshape(h,w,3).astype(np.int16)
            yield row,profiles.get(uid),data
        assert len(seen)==vis["count"] and f.tell()==vis["bytes"] and not f.read(1)

def png_rows(folder,probe,profiles):
    groups={}
    for name,z in probe["records"].items():
        uid=z["id"]; k=ident(uid); mode=z["frame"]; tag=name.rsplit("-",1)[1]
        assert mode in ("panel","full") and re.fullmatch("[a-zA-Z0-9_]+",k)
        assert name==f"{k}-{mode}-{tag}" and z["tick"]==.81
        assert uid in profiles and z["source"]["rect"]==ROWS[k]["facial"]["mouth"]["rect"]
        groups.setdefault((uid,mode),{})[tag]=(name,z)
    for (uid,mode),entries in groups.items():
        k=ident(uid); base=entries["rest"][1]
        xf=base["scale"]*.75*(1032/1440 if mode=="panel" else 1)
        mid=base["center"]; rx,ry=round(mid[0])-72,round(mid[1])-46
        row={"id":uid,"actor":CAT[k]["actor_id"],"voice":bool(base["voice"]),"mode":mode,"rect":base["source"]["rect"],
             "center":mid,"scale":[xf,xf],"roi":[rx,ry,144,92],"states":{}}
        data={}
        for tag in ("art","end","rest","weak","half","peak"):
            if tag not in entries:
                assert tag=="end" and folder.name=="base01"
                continue
            name,z=entries[tag]
            if tag!="art":assert np.allclose(z["center"],mid,rtol=0,atol=.01)
            blob=(folder/(name+".png")).read_bytes()
            assert hashlib.sha256(blob).hexdigest()==z["png"]
            with Image.open(io.BytesIO(blob)) as im:
                assert im.size==(1080,810) and im.mode in ("RGB","RGBA")
                data[tag]=np.asarray(im)[ry:ry+92,rx:rx+144,:3].astype(np.int16)
            row["states"][tag]=dict(center=z["center"],mouth=z["mouth"],face=z.get("face",{}),png_sha=z["png"])
        yield row,profiles[uid],data

def combined(label):
    """Replay a full sweep plus later profile-only deltas. A changed renderer needs a fresh sweep."""
    labels=label.split("+")
    assert len(labels)==len(set(labels))>=2
    assert all(re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9_-]*",name) for name in labels)
    batches=[]; overlays=[]; origins={}; signatures=[]; owner={}; existing=set(); changed=[]
    for name in labels:
        meta,rows=evidence(name)
        assert meta["format"]=="native_rgb8"
        batches.append((meta,rows))
        receipts=load(RELEASE/name/"actual.json")
        overlay=dict(receipts["overlay"]["overlay"])
        version=overlay.pop("motion/faces/speech.json")
        assert version==meta["geometry"]
        identity=(receipts["baseline"],overlay)
        overlays.append(identity)
        assert identity==overlays[0],"Different renderer or runtime. Run a fresh complete sweep."
        origins[name]=cache_profiles(version)
        keys=[json.loads(line)["id"] for line in (RELEASE/name/"mouth.jsonl").read_bytes().splitlines()]
        assert len(keys)==len(set(keys))==meta["visibility"]["count"]
        changed.append({"batch":name,"overridden":sorted(existing.intersection(keys)),"new":len(set(keys)-existing)})
        existing.update(keys)
        owner.update(dict.fromkeys(keys,name))
        signatures.append(meta)
    final=origins[labels[-1]]
    for uid,origin in owner.items():
        p=final.get(uid)
        assert origins[origin].get(uid)==p,("Missing changed ID",uid,origin)
        if p and p.get("donor"):
            d=p["donor"]
            assert d in final and origins[origin][d]==final[d],("Donor changed",uid,d)
    def selected():
        for meta,seq in batches:
            for row,p,data in seq:
                if owner[row["id"]]==meta["batch"]:yield row,p,data
    vis={}
    for key in ("mute_different","peak_equal","rest_equal"):
        if all(key in meta["visibility"] for meta,_ in batches):
            vis[key]=sorted(uid for meta,_ in batches for uid in meta["visibility"][key] if owner[uid]==meta["batch"])
    vis["count"]=len(owner)
    info=dict(format="native_rgb8",batch=label,parts=signatures,geometry=signatures[-1]["geometry"],
              visibility=vis,priority=changed)
    return info,selected()
