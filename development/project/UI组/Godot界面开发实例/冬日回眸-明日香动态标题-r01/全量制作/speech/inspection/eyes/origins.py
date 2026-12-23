"""只读试演自身档案中准入的眼部取色点。原件不重写、合并或另存。"""
from audit import Capture, P, H, OUT, CUT, need, read, digest, write, encode, active
from PIL import Image
from io import BytesIO
from collections import Counter
from hashlib import sha256
import numpy as np
from pathlib import Path
import argparse

def rgb(a):
    return [int(k) for k in np.rint(a)]
def lookup(r,atlas,f,coords):
    # 每点的四个取样像素分别从最上层批准部件或原图取值。alpha 为零也按 replace 处理。
    corner=coords-.5
    base=np.floor(corner).astype(np.int32)
    pixels=base[:,None,:]+np.array([[0,0],[1,0],[0,1],[1,1]],np.int32)
    out=np.zeros((len(coords),4,3))
    done=np.zeros(pixels.shape[:2],bool)
    hashes=[]
    parts=r.get("parts",[r])
    for j,part in reversed(list(enumerate(parts))):
        need(part["eligible"] is True and part.get("op","base")==("base" if j==0 else "replace"),"部件类型")
        uri=part["file"]
        off,count,w,h,internal,members=atlas[uri]
        need(uri=="res://motion/assets/"+part["sha256"]+".blob" and not internal and count==part["bytes"]
            and [w,h]==part["size"] and part["id"] in members and off>=40,part["id"])
        p=pixels-np.array(part.get("offset",[0,0]),dtype=np.int32)
        use=(p[...,0]>=0)&(p[...,0]<w)&(p[...,1]>=0)&(p[...,1]<h)&(~done)
        if not use.any():continue
        f.seek(off)
        data=f.read(count)
        need(sha256(data).hexdigest()==part["sha256"],part["id"]+" 原件不符")
        hashes.append(part["sha256"])
        with Image.open(BytesIO(data)) as im:
            need(im.format=="PNG" and im.mode in ("RGB","RGBA") and im.size==(w,h),part["id"]+" PNG")
            px=im.load()
            out[use]=[px[int(x),int(y)][:3] for x,y in p[use]]
            done|=use
    need(done.all(),r["id"]+" 取色越界")
    u,v=(corner-base).T
    coeff=np.stack([(1-u)*(1-v),u*(1-v),(1-u)*v,u*v],axis=1)
    return np.sum(out*coeff[...,None],axis=1),hashes

def origin(c,key,f,atlas):
    x=c.profiles[key]
    r=c.rows[key]
    tests=[]
    indices=[]
    for i,eye in enumerate(x["facial"]["eyes"]):
        if not active(eye) or not eye["blink"]:continue
        a,b,w,h=eye["rect"]
        u,v=np.meshgrid([.29,.74,.53],[1.125,1.30,1.45,1.60])
        tests.append(np.stack([a+w*u,b+h*v],axis=2).reshape(-1,2))
        indices.append(i)
    colors,hashes=lookup(r,atlas,f,np.vstack(tests))
    results=[]
    for j,i in enumerate(indices):
        eye=x["facial"]["eyes"][i]
        group=colors[j*12:(j+1)*12]
        target=group[:3]
        skin=np.median(target,axis=0)
        nearby=np.median(group[3:],axis=0)
        diff=float(np.max(np.abs(nearby-skin)))
        results.append({"eye":i,"points":[[round(z,4) for z in xy] for xy in tests[j][:3].tolist()],
                        "readings":[rgb(z) for z in target],"median":rgb(skin),"nearby":rgb(nearby),"max_difference":round(diff,2),
                        "dark":bool(skin[0]<205),"large_jump":bool(diff>48)})
    return {"id":key,"actor":r["actor"],"input_sha256":hashes,"eyes":results}

def run(args):
    c=Capture(args.batch,args.full)
    base=OUT/args.batch
    mapping=P.parent/"project/motion/asset_map.json"
    table=read(mapping)
    need(digest(mapping)==read(c.batch/"launch.json")["before"]["motion/asset_map.json"],"采集用索引摘要")
    need(sha256(encode(table["items"]).encode()).hexdigest()==table["identity"],"资产目录身份")
    archive=P.parent/"Windows/AsukaMotion.assets"
    need(archive.stat().st_size==table["bytes"],"档案容量")
    results=[]
    with archive.open("rb") as f:
        need(f.read(40)==b'AWINGS01'+bytes.fromhex(table["identity"]),"试演图册编号")
        for key in c.records:
            if key not in CUT and c.expected(key)[0]:
                results.append(origin(c,key,f,table["items"]))
    samples=[e for r in results for e in r["eyes"]]
    flags={r["id"]:[e["eye"] for e in r["eyes"] if e["dark"] or e["large_jump"]] for r in results}
    conflicts={k:v for k,v in flags.items() if v}
    mp=base/"origins.jsonl"
    summary={"batch":args.batch,"rows":len(results),"eyes":len(samples),"source_checked":len(set(x for r in results for x in r["input_sha256"])),
             "map_sha256":digest(mapping),"actors":dict(Counter(x["actor"] for x in results)),"archive_identity":table["identity"],
             "input_receipt":c.identity["actual.json"],"inspector":digest(SOURCE),"audit":digest(SOURCE.with_name("audit.py")),
             "dark":sum(e["dark"] for e in samples),"large_jump":sum(e["large_jump"] for e in samples),"priority":conflicts,
             "outputs":{mp.name:write(mp,"".join(encode(r)+"\n" for r in results),args.check)}}
    print(encode({k:summary[k] for k in ("rows","eyes","dark","large_jump","priority")},True))
    print("origins sha256",write(base/"origins.json",encode(summary,True)+"\n",args.check))

SOURCE=Path(__file__)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("batch")
    p.add_argument("--full",action="store_true")
    p.add_argument("--check",action="store_true")
    run(p.parse_args())
