"""核对第八次实机小样与已签全员复测。只从屏幕反推目标立绘上的距离。"""
from pathlib import Path
import json,argparse,io,contextlib
import numpy as np
from audit import H,OUT,PROBE,need,encode,digest,read,askey
from sequence import Series
from inspect_pixels import rnd,sample
from cheek import tone,loc
import check_cheek,transitions

HERE=PROBE.parent
ROOT=OUT/"trials/eyes08"
SIGNED="c582ee506fb79326b370a1676152d4844f92888977a8d2b3868f0e5544f04e09"
POINTS={"har01g":(.68,1.018,.665,1.16),"har02g":(.688,1.012,.673,1.154),
        "miy04":(.691,1.026,.719,1.147),"miy05g":(.709,.938,.66,1.106)}

def pinned(src,names):
    return {k:digest(src/k) for k in names}

def marks(c,details,source):
    out=[]
    for name,(u,v,a,b) in details.items():
        k="portrait:"+name
        rec=c.records[k][925][1]["eyes"]
        i=len(rec["anchors"])-1
        l,t,w,h=c.profiles[k]["facial"]["eyes"][i]["rect"]
        uv=loc(c,k,i,u,v)
        ab=loc(c,k,i,a,b)
        x,y=l+uv[0]*w,t+uv[1]*h
        g=c.guides[k]
        stop=np.interp((uv[0]+.12)*48/1.24,np.arange(49),(g["guides"] if isinstance(g,dict) else g)[i][3])/1000
        q=c.array(rec)
        sx,sy=rec["scale"]
        rx,ry,rw,rh=rec["roi"]
        xx,yy=np.meshgrid(np.arange(rw)+rx+.5,np.arange(rh)+ry+.5)
        dx=(xx-uv[2][0])/sx
        dy=(yy-uv[2][1])/sy
        dark=(q@np.array([.3,.59,.11])<115)&(dy<0)&(np.abs(dx)<2.5)
        need(dark.any() and uv[1]-stop>.164,k+" 无法比对睫线")
        donor=c.ref[k]
        need(c.lids[k][:4]==[donor,1.,0.,0.] and donor.endswith(("n","e")),k+" 此版本的目标和供图需同位")
        j=len(source.profiles[donor]["facial"]["eyes"])-1
        hw=max(3.5,.104*w)
        pixels,ok=sample(source,donor,520,j,np.array([x-hw,x,x+hw]),np.repeat(y,3))
        need(ok.all(),k+" 供图参照")
        out.append({"id":k,"eye":i,"batch":c.label,"line":c.records[k][925][0],"donor":donor,
            "added_xy":[rnd(x),rnd(y)],"screen_xy":uv[2],"normal_xy":[rnd(l+ab[0]*w),rnd(t+ab[1]*h)],
            "offset_to_dark_y":rnd(-dy[dark].max()),"offset_to_guide_y":rnd(y-(t+h*stop)),
            "fraction":rnd(uv[1]-stop),"flank_dx":rnd(hw),"observed":tone(c,k,i,925,x,y,w,h),
            "flanks_and_center_in_reference":[[rnd(v) for v in p] for p in pixels]})
    return out

def samples():
    old=Series("parts03",False)
    new=Series("eyes08",False)
    check=read(HERE/"parts03.freeze.json")
    need(digest(HERE/"parts03.freeze.json")==SIGNED and old.identity==check["original"],"全员基线变化")
    need(new.identity==read(ROOT/"receipt.json")["captured"] and len(new.records)==80,"小样")
    signatures={}
    for c,version in ((old,"wide07"),(new,"wide08")):
        folder=H/"renderer/eyes"/version
        pins=pinned(folder,["joins.json","lids.json","face.gd","portrait.gdshader"])
        need(all(c.runtime["motion/faces/"+f]==h for f,h in pins.items()),"取样与现场不一致")
        signatures[version]=pins
        c.guides=read(folder/"joins.json")
        c.lids=read(folder/"lids.json")
    extra=read(ROOT/"parts03追加.json")
    group=set()
    for part in extra:
        need(part["label"]==old.label and part["sha"]==old.identity["landmarks.jsonl"] and part["states"]==["t0520","t0925"],"追加登记不符")
        group.update(part["ids"])
    need(group=={"portrait:miy"+n+s for n in ("04","05") for s in ("","b","c","d","e","f","g","i","j","k")},"单眼供图核查")
    view=read(ROOT/"viewed.json")
    need(view["label"]==new.label and view["landmarks_sha256"]==new.identity["landmarks.jsonl"] and
         set(view["states"])<=set(new.records) and len(view["states"])==41 and sum(map(len,view["states"].values()))==120,"实看登记")
    for key in ["aki01g","aki02g","aki03g","aki04g","har01g","har02g","extra_kaz_020","kaz06g","kob01l","kob02l","kob04l","kob06l"]:
        need(view["states"]["portrait:"+key]==["t0520","t0850","t0925"],key+" 主项登记")
    spots=marks(new,{k:v for k,v in POINTS.items() if k.startswith("har")},old)
    spots+=marks(old,{k:v for k,v in POINTS.items() if k.startswith("miy")},old)
    same={}
    for phase in (520,850,925,1800,3700):
        changed=[]
        for key in new.records:
            a=old.records[key][phase][1]["eyes"];b=new.records[key][phase][1]["eyes"]
            need(all(a[k]==b[k] for k in ("id","sha256","recipe_id","parts","source_size","roi","scale","anchors")),"眼位不同 "+key)
            if not np.array_equal(old.array(a),new.array(b)):changed.append(key)
        same[str(phase)]=changed
    wet=[]
    original=askey(read(OUT/"revisit/parts03/controls.json")["controls"])
    need(digest(OUT/"revisit/parts03/controls.json")==check["present"]["controls.json"],"原测点")
    for item in map(json.loads,(ROOT/"series.jsonl").read_bytes().splitlines()):
        for eye in item["eyes"]:
            if not eye["tears"]:continue
            j=eye["eye"]
            before=original[item["id"]]["eyes"][j]["tears"]["bright"][2]
            wet.append({"id":item["id"],"eye":j,"before":before,"after":eye["tears"]["bright"][2]})
    need(len(wet)==8,"带泪眼数")
    old.intact();new.intact()
    return {"source":signatures,"targets":spots,"tear_references":wet,"changed_pixels_by_id":same,
       "source_swaps":{k:[old.ref[k],new.ref[k]] for k in new.records if new.ref[k]!=old.ref[k]}}

def run(scan,freeze,recompute):
    if recompute:
        with contextlib.redirect_stdout(io.StringIO()):
            transitions.run("eyes08",False,True)
            check_cheek.run("eyes08",True)
    points=samples()
    print(encode(points["targets"]))
    print("时刻变化数",encode({k:len(v) for k,v in points["changed_pixels_by_id"].items()}))
    print("供图变化",len(points["source_swaps"]))
    if scan:return
    data=(encode(points,True)+"\n").encode("utf8")
    dest=ROOT/"points.json"
    if freeze and not dest.exists():
        with dest.open("xb") as f:f.write(data)
    need(dest.read_bytes()==data,"实测点变化")
    rec=read(ROOT/"receipt.json")
    local=pinned(HERE,[*rec["sources"],"check_cheek.py","cheek.py","verify_points.py","parts03.freeze.json","小样复看-eyes08.md"])
    need(all(local[k]==v for k,v in rec["sources"].items()) and rec["rows_sha256"]==digest(ROOT/"series.jsonl"),"测量工具变化")
    proof={"parts03":SIGNED,"scripts":local,"eyes08":rec["captured"],"data":pinned(ROOT,
            ["receipt.json","viewed.json","series.jsonl","parts03追加.json","check_cheek.json","points.json"])}
    f=HERE/"eyes08.freeze.json"
    encoded=(encode(proof,True)+"\n").encode("utf8")
    if freeze:
        with f.open("xb") as stream:stream.write(encoded)
    need(f.read_bytes()==encoded,"签名")
    print("eyes08",digest(f))

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--recompute",action="store_true")
    action=ap.add_mutually_exclusive_group()
    action.add_argument("--scan",action="store_true")
    action.add_argument("--freeze",action="store_true")
    args=ap.parse_args()
    run(args.scan,args.freeze,args.recompute)
