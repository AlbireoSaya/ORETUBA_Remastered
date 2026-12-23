"""Package only approved lookups and original samples used by the motion shaders.
Run from repository root, with -B, TEMP/TMP/TMPDIR on X:. No extraction or previews.
"""
from pathlib import Path
from collections import defaultdict, Counter
import argparse
import hashlib
import io
import json
import math
import os
import struct
import sys
import zlib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[6]
WORK = HERE.parents[4]
STAGE = WORK / "UI组/Godot界面开发实例/冬日回眸-明日香动态标题-r01"
PROJECT = STAGE / "project"
FIX = STAGE / "全量制作/speech/project/motion"
MOTION = PROJECT / "motion"
SOURCE = STAGE / "Windows/AsukaMotion.assets"
FORMAL = ROOT / "成品/我们没有翅膀 重制版/formal_data"
TEMP = ROOT / "临时/Wingless-FullMotion-20261219/formal/resources"
DEST = HERE / "project/motion/resources"
BUNDLE = "WinglessMotion.assets"
MAGIC = b"WMOTION1"
FACES = FIX / "faces"
CROWNS = {"portrait:lr201": [424, 0, 144, 11], "portrait:chi01": [408, 0, 256, 29],
          "portrait:yuu02c": [304, 0, 218, 24], "portrait:yuu02a": [266, 0, 218, 24]}
TITLES = ["summer", "summer_a", "summer_b", "asuka"]
ROUTES = "ai_36a ai_38 hiy09 hiy10a kob27 kob27a kob28 kob28a mis74a mis76 miy01 miy05 miy05a nar13 nar13b nar13c nar25 nar25a tl2_bg1".split()
EYES = "asu02 asu02j asu02n_face asu02c_face asu02a_fringe".split()
LOOKUPS = {1:"image-library/objects/{0}/{1}.png", 2:"gallery-catalog/objects/{0}/{1}.png",
           3:"media/{0}/{1}.png", 4:"chapter-entry/pictures/{1}.png"}
SOURCES = [MOTION / "asset_map.json", MOTION / "catalog/index.json", MOTION / "portraits/index.json",
           FACES / "lids.json", FACES / "joins.json", FACES / "speech.json", FACES / "companion.gd",
           FACES / "speech.gd", FIX / "actors/slot.gd"]
def ensure(cond, msg):
    if not cond:
        raise ValueError(msg)
def read(p):
    return json.loads(p.read_bytes())
def digest(b):
    return hashlib.sha256(b).hexdigest()
def encode(obj):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))+"\n").encode()
def png_info(data):
    ensure(data[:8]==b"\x89PNG\r\n\x1a\n" and data[12:16]==b"IHDR", "invalid PNG")
    w,h,depth,color=struct.unpack(">IIBB", data[16:26])
    ensure(0<w<=4096 and 0<h<=4096 and w*h<=4194304 and depth==8 and color in (2,6), "PNG outside contract")
    return [w,h]
def locate(sha, size):
    for source,pattern in LOOKUPS.items():
        path=FORMAL / pattern.format(sha[:2],sha)
        if path.is_file() and path.stat().st_size==size:
            return source
    return 0
def snapshot():
    return {str(f.relative_to(STAGE)).replace("\\","/"):digest(f.read_bytes()) for f in SOURCES}
def token(row):
    return row.get("sha256") or row.get("recipe_id")
def bounds(face, pair, cover=False):
    """Outward integer envelope of companion.gd samples, allowing Vector2 float rounding."""
    key,scale,x,y=pair[:4]
    if cover and key in ("portrait:asu_b15l","portrait:asu_d30x"):
        y-=0.5
    rects=[]
    for eye in face["facial"]["eyes"]:
        if not eye.get("visible",False):
            continue
        ensure(eye.get("blink") and not eye.get("closed"), face["id"]+" unregistered eye")
        a,b,w,h=eye["rect"]
        margin=(0.39 if cover else (0.71 if face["id"].startswith("portrait:kaz04") else 0.32))*max(w,h)*scale+3.
        rects.append([a*scale+x-margin,b*scale+y-margin,(a+w)*scale+x+margin,
                      (b+h*(0.56 if cover else 1.))*scale+y+margin])
    ensure(rects, face["id"]+" no visible eye")
    return (math.floor(min(r[0] for r in rects))-2,math.floor(min(r[1] for r in rects))-2,
            math.ceil(max(r[2] for r in rects))+3,math.ceil(max(r[3] for r in rects))+3)
def plan(rows, roots):
    faces={r["id"]:r for r in read(MOTION / "portraits/index.json")["portraits"]}
    lids=read(FACES / "lids.json")
    joins=read(FACES / "joins.json")
    speech=read(FACES / "speech.json")
    windows=defaultdict(list)
    def add(owner, donor, kind, box):
        source=rows[owner]
        row=rows[donor]
        ensure(row["eligible"] is True and source["eligible"] is True and source["actor_id"]
               and source["actor_id"]==row["actor_id"], owner+" character mismatch")
        w,h=row["size"]
        x,y,right,bottom=box
        rect=[max(x,0),max(y,0),min(w,right),min(h,bottom)]
        ensure(rect[0]<rect[2] and rect[1]<rect[3], owner+" empty crop")
        windows[row["id"]].append([owner,kind,rect])
    for key,pair in lids.items():
        if key not in roots:
            continue
        add(key,pair[0],"lid",bounds(faces[key],pair))
        join=joins.get(key)
        if isinstance(join,dict) and "cover" in join:
            peer,peer_sha,owner_sha,ref=join["cover"]
            ensure(ref==pair[0] and peer!=ref and token(rows[peer])==peer_sha and token(rows[key])==owner_sha
                   and rows[peer]["size"]==rows[ref]["size"],key+" cover mismatch")
            add(key,peer,"cover",bounds(faces[key],pair,True))
    for key,profile in speech.items():
        donor=profile.get("donor")
        if key not in roots or not donor or profile["kind"]=="cavity":
            continue
        other=speech[donor]
        ensure(other["kind"]=="cavity" and "turn" not in other, key+" mouth mismatch")
        add(key,donor,"mouth",[math.floor(other["x"][0])-3,math.floor(min(other["upper"]))-3,
                               math.ceil(other["x"][1])+4,math.ceil(max(other["lower"]))+4])
    for key,(x,y,w,h) in CROWNS.items():
        add(key,key,"crown",[x,y,x+w,y+h])
    return windows
def envelope(uses):
    x=min(u[2][0] for u in uses)
    y=min(u[2][1] for u in uses)
    return [x,y,max(u[2][2] for u in uses)-x,max(u[2][3] for u in uses)-y]
def source_data(fp, db, row):
    key=row["file"]
    sha=row["sha256"]
    offset,n,w,h,local,ids=db["items"][key]
    ensure(key=="res://motion/assets/"+sha+".blob" and row["eligible"] is True and row["id"] in ids
           and row["size"]==[w,h] and row["bytes"]==n, row["id"]+" bad registration")
    if local:
        ensure(local in ("res://art/actor/face/asu02.png","res://art/actor/face/asu02j.png"),"local input")
        data=(PROJECT/local[6:]).read_bytes()
    else:
        ensure(40<=offset and offset+n<=db["bytes"],"trial range")
        fp.seek(offset)
        data=fp.read(n)
    ensure(len(data)==n and digest(data)==sha and png_info(data)==[w,h],row["id"]+" trial bytes")
    return data
def strip(fp,db,row,rect):
    # Direct row copies from verified RGBA8 buffers, including transparent pixels.
    # Source "replace" is blit_rect, never over/alpha blend. No image is written.
    from PIL import Image
    x,y,w,h=rect
    dst=bytearray(4*w*h)
    parts=row["parts"] if "recipe_id" in row else [row]
    for i,part in enumerate(parts):
        a,b=part.get("offset",[0,0])
        sw,sh=part["size"]
        ensure((i!=0 or (not a and not b and part["size"]==row["size"])) and
               part.get("op","base")==("base" if i==0 else "replace") and "src" not in part
               and min(a,b)>=0 and a+sw<=row["size"][0] and b+sh<=row["size"][1], "bad parts")
        x0,y0,x1,y1=max(a,x),max(b,y),min(a+sw,x+w),min(b+sh,y+h)
        if x0>=x1 or y0>=y1:
            continue
        raw=source_data(fp,db,part)
        with Image.open(io.BytesIO(raw),formats=["PNG"]) as im:
            ensure(im.mode=="RGBA" and im.size==(sw,sh), "non-RGBA donor "+row["id"])
            pixels=memoryview(im.tobytes())
        for line in range(y0,y1):
            src=((line-b)*sw+x0-a)*4
            target=((line-y)*w+x0-x)*4
            count=4*(x1-x0)
            dst[target:target+count]=pixels[src:src+count]
        del pixels
    return bytes(dst)


def build(dependencies, write=False, audit=None):
    names=snapshot()
    db=read(MOTION/"asset_map.json")
    cat=read(MOTION/"catalog/index.json")
    ensure(len(cat["cg"])==242 and len(cat["portraits"])==1667, "changed trial catalogue")
    rows={r["id"]:r for r in cat["portraits"]}
    for r in list(rows.values()):
        for alias in r.get("alias_ids",[]):
            ensure(alias not in rows,"duplicate alias")
            rows[alias]=r
    dep_bytes=dependencies.read_bytes()
    approved=json.loads(dep_bytes)
    roots=set(approved["roots"])
    ensure(roots and roots<=rows.keys(),"portrait request set")
    windows=plan(rows,roots)
    permitted={rows[k]["id"] for k in approved["support"]}|set(CROWNS)
    ensure(set(windows)<=permitted,"dependency set drift "+str(sorted(set(windows)-permitted)[:4]))
    refs={}
    sizes={}
    art={}
    storage={}
    strips={}
    existing={}
    packed={}
    allocated=Counter()
    def append(b,role):
        sha=digest(b)
        if sha not in packed:
            packed[sha]=[40+sum(len(v[1]) for v in packed.values()),b]
            allocated[role]+=len(b)
        return packed[sha][0]
    def register(sha, data, role):
        if sha in storage:
            return
        ensure(digest(data)==sha, "bad PNG")
        w,h=png_info(data)
        source=locate(sha,len(data))
        if source:
            p=FORMAL / LOOKUPS[source].format(sha[:2],sha)
            ensure(digest(p.read_bytes())==sha,"invalid installed image")
            existing[sha]=source
        off=0 if source else append(data,role)
        storage[sha]=[source,len(data),w,h,off]
        ensure(len(data)<=8*1024*1024, "PNG too large")
    titles=["art/"+k+".png" for k in TITLES]+["art/routes/"+k+".png" for k in ROUTES]
    face_art=["art/actor/face/"+k+".png" for k in EYES]
    for rel in titles+face_art:
        b=(PROJECT/rel).read_bytes()
        sha=digest(b)
        art["res://"+rel]=sha
        register(sha,b,"title" if rel in titles else "face")
    # Caller-supplied paths can never select a source. No 2-GB trial runtime fallback.
    with SOURCE.open("rb") as fp:
        ensure(SOURCE.stat().st_size==db["bytes"] and fp.read(8)==b"AWINGS01" and
               fp.read(32).hex()==db["identity"],"trial version")
        for rec in cat["cg"]:
            ensure(rec["eligible"] is True and rec["id"].startswith("cg:"), "unapproved CG")
            refs[rec["id"]]=rec["sha256"]
        for k in sorted(roots|set(windows)):
            row=rows[k]
            ensure(row["eligible"] is True and row["id"].startswith("portrait:"), "bad eligible row")
            if "sha256" in row:
                refs[row["id"]]=row["sha256"]
            sizes[row["id"]]=row["size"]
        for k in sorted(windows):
            row=rows[k]
            rect=envelope(windows[k])
            raw=strip(fp,db,row,rect)
            ensure(0<len(raw)<=2*1024*1024, "unbounded region")
            buf=zlib.compress(raw,6)
            offset=append(buf,"strip")
            strips[k]=[token(row),int("recipe_id" in row),*rect,offset,len(buf),digest(buf)]
            ensure(zlib.decompress(buf)==raw, "region changed")
    ensure(names==snapshot() and dependencies.read_bytes()==dep_bytes,"data changed during packaging")
    ensure(len(art)==28 and all(refs[k] not in storage for k in refs if k.startswith("cg:")),"texture closure")
    table={"v":1,"refs":refs,"art":art,"sizes":sizes,"images":storage,"regions":strips}
    index=encode(table)
    header=MAGIC+hashlib.sha256(index).digest()
    size=40+sum(allocated.values())
    ensure(size<128*1024**2 and len(index)<=1024**2,"resource limit exceeded")
    gd_code=('# Generated by pack.py from the exact logical catalogues and signed pixel windows.\n'
             'extends RefCounted\nconst INDEX_SHA := "'+digest(index)+'"\nconst BYTE_LENGTH := '+str(size)+'\n')
    summary={"inputs":names,"dependency":dependencies.name,"dependency_sha256":digest(dep_bytes),
             "trial_bytes":db["bytes"],"trial_identity":db["identity"],"index_bytes":len(index),
             "index_sha256":digest(index),"bundle_bytes":size,"bytes_by_kind":dict(allocated),
             "native":len(existing),"external":len(storage)-len(existing),
             "peak_png":max(r[1] for r in storage.values()),"peak_pixels":max(r[2]*r[3]*4 for r in storage.values()),
             "roots":len(roots),"regions":len(strips),"uses":dict(Counter(u[1] for uses in windows.values() for u in uses)),
             "region_bytes_raw":sum(v[4]*v[5]*4 for v in strips.values()),"region_max":max(v[4]*v[5]*4 for v in strips.values()),
             "packed_units":len(packed),"recipes":sum(v[1] for v in strips.values()),"lookup_ids":len(refs)}
    if audit is not None:
        audit(index,header,packed,windows,summary)
    if write:
        ensure(dependencies.name=="dependencies.json", "upper bound cannot be released")
        for path in [TEMP/BUNDLE,DEST/"index.json",DEST/"contract.gd",TEMP/"pack.json",TEMP/"windows.json"]:
            ensure(not path.exists(),str(path)+" already exists")
        TEMP.mkdir(parents=True,exist_ok=True)
        DEST.mkdir(parents=True,exist_ok=True)
        sig=hashlib.sha256()
        with (TEMP/BUNDLE).open("xb") as f:
            f.write(header)
            sig.update(header)
            for off,blob in packed.values():
                ensure(f.tell()==off, "bad packed order")
                f.write(blob)
                sig.update(blob)
            ensure(f.tell()==size,"packing failed")
        summary["bundle_sha256"]=sig.hexdigest()
        (DEST/"index.json").write_bytes(index)
        (DEST/"contract.gd").write_bytes(gd_code.encode())
        (TEMP/"pack.json").write_bytes(encode(summary))
        (TEMP/"windows.json").write_bytes(encode(windows))
    print(json.dumps({k:v for k,v in summary.items() if k!="inputs"},ensure_ascii=False))
    return table,summary

if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--upper",action="store_true",help="Evaluate preliminary owner scope without writing files")
    cli.add_argument("--write",action="store_true",help="Materialize the verified dependency closure, once")
    args=cli.parse_args()
    ensure(not args.upper or not args.write, "refuse draft output")
    build(TEMP.parent/"identity"/("upper.json" if args.upper else "dependencies.json"),args.write)
