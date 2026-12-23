"""Offline audit of the actual sealed resources, or a read-only in-memory draft."""
import argparse
from collections import Counter
import hashlib
from io import BytesIO
import json
import re
from struct import pack as cast, unpack
import zlib
import pack as pkg
from pack import ensure,read,digest,TEMP,DEST,MOTION,FORMAL,PROJECT,FACES,CROWNS,LOOKUPS

def sha_file(p):
    with p.open("rb") as fp:
        return hashlib.file_digest(fp,"sha256").hexdigest()

def verified_block(data,header,expected,start,length,sha):
    if len(data)!=expected or data[:40]!=header or not (40<=start and 0<length<=8388608 and start+length<=expected):
        return None
    b=data[start:start+length]
    return b if digest(b)==sha else None

def original_rect(reg,box):
    x,y,w,h=reg[2:6]
    a,b,c,d=box
    return min(a,b)>=0 and min(c,d)>0 and x<=a and y<=b and c+a<=x+w and d+b<=y+h

def f32(n):
    return unpack("<f",cast("<f",n))[0]

def request_box(key,kind,pair,face,other,size):
    """Second implementation of the actor request, including integer intersection."""
    import math
    if kind=="crown":
        return CROWNS[key]
    if kind=="mouth":
        origin=(math.floor(other["x"][0])-2,math.floor(min(other["upper"]))-2)
        end=(math.ceil(other["x"][1])+3,math.ceil(max(other["lower"]))+3)
    else:
        scale=f32(pair[1]); dx=f32(pair[2]); dy=f32(pair[3])
        if kind=="cover" and pair[0] in ["portrait:asu_b15l","portrait:asu_d30x"]:
            dy=f32(dy-0.5)
        lo=[1e9,1e9];hi=[-1e9,-1e9]
        for eye in face["eyes"]:
            if not eye.get("visible"):
                continue
            r=eye["rect"]
            ext=[f32(f32(v)*scale) for v in r[2:]]
            pos=[f32(f32(f32(r[i])*scale)+[dx,dy][i]) for i in [0,1]]
            grow=(0.71 if key.startswith("portrait:kaz04") else 0.32)*max(ext)+3
            if kind=="cover":
                grow=max(r[2:])*scale*0.39+3
                ext[1]=f32(ext[1]*0.56)
            for i in range(2):
                a=f32(pos[i]-grow)
                lo[i]=min(lo[i],a)
                hi[i]=max(hi[i],f32(a+f32(ext[i]+2*grow)))
        origin=[math.floor(a) for a in lo]
        end=[origin[i]+math.ceil(f32(hi[i]-lo[i]))+1 for i in (0,1)]
    x,y=max(0,origin[0]),max(0,origin[1])
    return [x,y,min(size[0],end[0])-x,min(size[1],end[1])-y]

def verify_samples(data,table,summary,blocks):
    # Compare every supplied RGBA byte with independently indexed full-size
    # source arrays. Never output full pictures, render a layer or save previews.
    from PIL import Image
    import numpy as np
    db=read(MOTION/"asset_map.json")
    cat=read(MOTION/"catalog/index.json")
    rows={r["id"]:r for r in cat["portraits"]}
    for rec in list(rows.values()):
        for alias in rec.get("alias_ids",[]):
            rows[alias]=rec
    roles=read(TEMP.parent/"identity"/summary["dependency"])
    compare={"lids":"lid","cover":"cover","speech":"mouth"}
    required={(owner,compare[kind],rows[other]["id"]) for owner,d in roles["links"].items() for kind,other in d.items()}
    required.update((k,"crown",k) for k in CROWNS)
    covered=set()
    for owner in roles["roots"]:
        ensure(owner in rows and rows[owner]["eligible"] is True, "scope")
    lids=read(FACES/"lids.json")
    speech=read(FACES/"speech.json")
    faces={r["id"]:r["facial"] for r in read(MOTION/"portraits/index.json")["portraits"]}
    donors={r[2] for r in required}
    ensure(donors==set(table["regions"]),"missing or extra donor")
    nbytes=0
    with pkg.SOURCE.open("rb") as stream:
        for key,spec in table["regions"].items():
            total=table["sizes"][key]
            row=rows[key]
            ensure(spec[0]==(row.get("recipe_id") or row.get("sha256")) and total==row["size"],"donor identity")
            x,y,w,h,off,n,sha=spec[2:]
            ensure(original_rect([0,0,0,0,*total],(x,y,w,h)), "strip bounds")
            for bad in [(x,y,0,1),(x,y,1,-1),(x-1,y,w,h),(x,y+1,w,h),(x,y,w+1,h)]:
                ensure(not original_rect(spec,bad),"accepted bad rectangle")
            payload=blocks[(off,n,sha)]
            raw=zlib.decompress(payload)
            ensure(len(raw)==w*h*4,"decoded size")
            nbytes+=len(raw)
            parts=row["parts"] if "recipe_id" in row else [row]
            pixels=np.empty((total[1],total[0],4),dtype=np.uint8)
            for part in parts:
                pos,length,sw,sh,local,ids=db["items"][part["file"]]
                ensure(part["id"] in ids and part["eligible"] is True,"part binding")
                if local:
                    ensure(local in ("res://art/actor/face/asu02.png","res://art/actor/face/asu02j.png"),"source")
                    b=(PROJECT/local[6:]).read_bytes()
                else:
                    stream.seek(pos)
                    b=stream.read(length)
                ensure(digest(b)==part["sha256"],"donor input")
                l,t=part.get("offset",[0,0])
                with Image.open(BytesIO(b),formats=["PNG"]) as im:
                    ensure(im.mode=="RGBA" and im.size==(sw,sh),"format")
                    pixels[t:t+sh,l:l+sw]=np.asarray(im)
            ensure(pixels[y:y+h,x:x+w].tobytes()==raw,"RGBA source mismatch "+key)
            del pixels
            for owner,kind,donor in required:
                if donor!=key:
                    continue
                box=request_box(owner,kind,lids.get(owner),faces[owner],speech.get(key),total)
                ensure(original_rect(spec,box),"actor box outside "+owner)
                covered.add((owner,kind,donor))
    ensure(covered==required and nbytes==summary["region_bytes_raw"],"incomplete mapping")
    cg={r["id"]:r["sha256"] for r in cat["cg"]}
    ensure(len(cg)==242 and all(table["refs"].get(k)==v and v not in table["images"] for k,v in cg.items()),"CG gate")
    return len(covered),nbytes

def verify_title(table):
    # Keep the module whitelist in sync with the title owner's scene list.
    owner=(pkg.HERE.parent/"title/project/motion/title/scenes.gd").read_text(encoding="utf-8")
    core=(pkg.HERE/"project/motion/resources.gd").read_text(encoding="utf-8")
    def const(text,name):
        chunk=re.search("const "+name+r" := (\[.*?\]|\{.*?\})",text,re.S)[1]
        return json.loads(re.sub(r",\s*([}\]])",r"\1",chunk))
    ids=const(owner,"IDS"); extra=const(owner,"EXTRA")
    ours=const(core,"GROUPS"); ours.update({k:[k] for k in const(core,"SINGLE")})
    expected={k:[k]+extra.get(k,[]) for k in ids}
    expected.update(asu21=["summer","summer_a","summer_b"],asu20=["asuka"])
    ensure(len(expected)==15 and expected==ours,"title roster mismatch")
    paths=set(); peak=0
    for key,stems in ours.items():
        base="res://art/" if key in ["asu20","asu21"] else "res://art/routes/"
        scene=[base+s+".png" for s in stems]
        ensure(1<=len(scene)<=3,"batch size")
        paths.update(scene)
        mats=[table["images"][table["art"][s]] for s in scene]
        ensure(all(r[2:4]==([1600,1200] if key=="tl2_bg1" else [1934,1450]) for r in mats),"scene dimensions")
        peak=max(peak,sum(r[2]*r[3]*4 for r in mats))
    ensure(len(paths)==23 and paths=={s for s in table["art"] if not s.startswith("res://art/actor/")},"extra art")
    return peak

def audit(index,data,summary):
    table=json.loads(index)
    ensure(digest(index)==summary["index_sha256"] and len(index)<=1048576, "index checksum")
    header=b"WMOTION1"+hashlib.sha256(index).digest()
    ensure(len(data)==summary["bundle_bytes"] and data[:40]==header,"container")
    if "bundle_sha256" in summary:
        ensure(digest(data)==summary["bundle_sha256"],"sidecar seal")
    blocks={}
    for r in table["regions"].values():
        blocks[tuple(r[6:])]=None
    originals=0
    for alias,sha in table["art"].items():
        kind,n,w,h,offset=table["images"][sha]
        ensure(alias.startswith("res://art/") and ".." not in alias and alias.endswith(".png"),"bad art")
        raw=(PROJECT/alias[6:]).read_bytes()
        ensure(digest(raw)==sha and len(raw)==n and pkg.png_info(raw)==[w,h],"original PNG")
        if kind==0:
            ensure(pkg.locate(sha,n)==0, "native duplicate")
            blocks[(offset,n,sha)]=None
        else:
            src=FORMAL/LOOKUPS[kind].format(sha[:2],sha)
            ensure(offset==0 and sha_file(src)==sha,"native missing")
            originals+=1
    ensure(len(blocks)==summary["packed_units"] and originals==summary["native"], "duplicate blocks")
    cursor=40
    for off,n,sha in sorted(blocks):
        ensure(off==cursor,"overlap or gap")
        b=verified_block(data,header,len(data),off,n,sha)
        ensure(b is not None,"block checksum")
        blocks[(off,n,sha)]=b
        cursor+=n
    ensure(cursor==len(data),"unclaimed bytes")
    first=min(blocks)
    off,n,sha=first
    ensure(verified_block(data,b"X"+header[1:],len(data),*first) is None,"bad signature")
    ensure(verified_block(data,header,len(data),off-1,n,sha) is None,"bad range")
    ensure(verified_block(data,header,len(data),off,n,"0"*64) is None,"bad digest")
    ensure(verified_block(data,header,len(data)+1,*first) is None,"truncation")
    ensure(verified_block(b"",header,len(data),*first) is None,"missing")
    ensure(digest(index[:-1]+b"X")!=summary["index_sha256"],"index attack")
    ensure(pkg.snapshot()==summary["inputs"],"input drift")
    ensure(sha_file(TEMP.parent/"identity"/summary["dependency"])==summary["dependency_sha256"],"roster drift")
    peak=verify_title(table)
    uses,pixels=verify_samples(data,table,summary,blocks)
    return {"bytes":len(data),"index":digest(index),"uses":uses,"regions":len(table["regions"]),
            "source_bytes_compared":pixels,"negative_rectangles":5*len(table["regions"]),
            "negative_container":6,"cg_digest_only":242,"titles":15,"native":originals,"title_peak_bytes":peak,
            "engine_tested":False}

def run(draft):
    if draft:
        passed={}
        def callback(index,head,units,windows,summary):
            data=head+b"".join(blob for off,blob in units.values())
            passed.update(audit(index,data,summary))
        pkg.build(TEMP.parent/"identity"/"expanded.json",audit=callback)
        return passed
    summary=read(TEMP/"pack.json")
    table=(DEST/"index.json").read_bytes()
    gd=(DEST/"contract.gd").read_text(encoding="utf-8")
    ensure('INDEX_SHA := "'+digest(table)+'"' in gd and "BYTE_LENGTH := "+str(summary["bundle_bytes"]) in gd,
           "seal not linked")
    result=audit(table,(TEMP/pkg.BUNDLE).read_bytes(),summary)
    result["pack_sha256"]=summary["bundle_sha256"]
    result["code"]={s:sha_file(pkg.HERE/"project"/s) for s in (pkg.HERE/"production.txt").read_text().splitlines()}
    return result

if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--draft",action="store_true")
    cli.add_argument("--record",action="store_true")
    args=cli.parse_args()
    ensure(not args.draft or not args.record, "draft is not final")
    result=run(args.draft)
    if args.record:
        with (TEMP/"selftest.json").open("xb") as f:
            f.write(pkg.encode(result))
    print(json.dumps(result))
