"""Freeze exact reuse checks and group source inspection inputs for parallel-C."""
from collections import Counter,defaultdict
from pathlib import Path
import json
from PIL import Image,ImageDraw
from produce_portrait_modules import LANE,RECEIPTS,BLOCKED,manifest,optional_rows,generation_input,file_sha

MODEL=LANE/"parallel-C-model"
MODEL.mkdir(exist_ok=True)

def key(x):
    return (x["job"]["source_patch"]["sha256"],file_sha(Path(x["context"])),tuple(x["stage_rect"]))

def main():
    rows=optional_rows(manifest("parallel-C"))
    owner={x["job_id"] for x in rows}
    assert len(rows)==len(owner)==145
    rx=defaultdict(list)
    exact=defaultdict(list)
    index={r["job_id"]:r for r in optional_rows(RECEIPTS)}
    bad={r["job_id"] for r in optional_rows(BLOCKED)}
    for plan in (LANE/"requests").glob("*.jsonl"):
        for r in optional_rows(plan):
            exact[key(r)].append(r)
    pending=[]
    reuse=[]
    for p in rows:
        ident=p["job_id"]
        if ident in index or ident in bad:
            continue
        by=exact[key(p)]
        seen=next((r for r in by if index.get(r["job_id"],{}).get("native_candidate")),None)
        if seen:
            source=index[seen["job_id"]]
            origin=Path(source["native_candidate"])
            if origin.is_file() and file_sha(origin)==source["native_candidate_spec"]["sha256"]:
                reuse.append({"job_id":ident,"donor_job":seen["job_id"],"raw_return":str(origin),
                              "raw_sha256":file_sha(origin),"existing":True})
                continue
        queued=next((r for r in by if r["job_id"] in rx),None)
        if queued:
            reuse.append({"job_id":ident,"donor_job":queued["job_id"],"existing":False})
            continue
        item=generation_input(p,1)
        item["requested_width"]=p["stage_rect"][2]-p["stage_rect"][0]
        item["requested_height"]=p["stage_rect"][3]-p["stage_rect"][1]
        pending.append(item)
        rx[ident].append(item)
    old=MODEL/"dispatch.json"
    if not old.is_file():
        old.write_text(json.dumps({"pending":pending,"reuse":reuse},ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    for j in range(0,len(pending),24):
        subset=pending[j:j+24]
        h=114
        out=Image.new("RGB",(1200,h*((len(subset)+5)//6)),"#1E2128")
        d=ImageDraw.Draw(out)
        for i,r in enumerate(subset,j):
            x,y=(i-j)%6*200,(i-j)//6*h
            d.text((x+2,y+1),f"{i+1:03d} {r['target']} {r['requested_width']}x{r['requested_height']}",fill="white")
            for k,s in enumerate(("patch","context")):
                with Image.open(r[s]) as f:
                    f=f.convert("RGBA")
                    f.thumbnail((94,90))
                    out.paste(f,(x+4+99*k,y+18),f.getchannel("A"))
        out.save(MODEL/f"source-group-{j//24+1:02d}.jpg",quality=94)
    print("owned",len(owner),"assigned",len(pending),"reuse",len(reuse))
    print(reuse)

if __name__=="__main__":
    main()

