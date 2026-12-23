"""同口径复测新的全员眼部采集。按实际版本和准入原画检查，不重复启动试演。"""
import json,argparse,re
from pathlib import Path
from collections import Counter
from statistics import median
import numpy as np
from audit import U,H,OUT,PROBE,active,read,write,digest,need,encode,askey,PHASES
from sequence import Series,NATURAL
from transitions import DROPS,eye_report
from inspect_pixels import observe,summarize,sample,rnd
from boundaries import run as borders
from guide import analyze
from fringe import foreground
from cheek import tone
BASE=OUT/"parts02"
HERE=PROBE.parent
FLAG="闭眼多道深线"

def glints(c):
    # 以第五轮实拍的两个已核点为中心，除单点亮度另看整个原形区域是否只有圆心消失。
    old=OUT/"trials/eyes05/cheek.json"
    need(digest(old)=="1adf7af5bb77920c72cfef018579621f6e17b5bf2e48671fd3493d3692647f5c","测点来源")
    result=[]
    for r in read(old)["rows"]:
        k,i=r["id"],r["eye"]
        if k not in c.records:continue
        _,_,w,h=c.profiles[k]["facial"]["eyes"][i]["rect"]
        entry={"id":k,"row":c.records[k][520][0],"eye":i,"donor":c.ref[k]}
        for target in ("added","original"):
            x,y=r[target]["point"]
            values=[tone(c,k,i,t,x,y,w,h) for t in (520,850,925,1800,3700)]
            oldv=r[target]["observed"]
            # 真实栅格中查找中心周围的残留亮边。眼线一侧的亮点也可能落入范围。
            def field(moment):
                st=c.records[k][moment][1]["eyes"]
                ax,ay=st["anchors"][i]
                sx,sy=st["scale"]
                rx,ry,rw,rh=st["roi"]
                lx,ty,_,_=c.profiles[k]["facial"]["eyes"][i]["rect"]
                cx=ax+sx*(x-lx-.5*w)
                cy=ay+sy*(y-ty-.5*h)
                xa=np.arange(max(rx,np.floor(cx-.057*w*sx)),min(rx+rw,np.ceil(cx+.057*w*sx)),dtype=int)
                ya=np.arange(max(ry,np.floor(cy-.059*h*sy)),min(ry+rh,np.ceil(cy+.059*h*sy)),dtype=int)
                X,Y=np.meshgrid(xa,ya)
                roi=c.array(st)[Y-ry,X-rx]
                light=roi.min(axis=-1)
                need(light.size>0,k+" 亮点越界")
                return [int(light.max()),int(np.sum(light>=218)),int(np.sum(light>=238))]
            entry[target]={"values":values,"region":[field(t) for t in (520,925)],
                "center_change":rnd(values[2][0]-oldv[2][0]),
                "open_change":rnd(max(abs(values[j][0]-oldv[j][0]) for j in (0,3,4)))}
        result.append(entry)
    return result

def label_mask(c,g):
    errors=[];covers=[]
    for key,marks in c.records.items():
        spec=g.get(key,{})
        fg=spec.get("cover") if isinstance(spec,dict) else None
        for moment,(_,r) in marks.items():
            f=r["face"]
            state=f.get("fringe_status","original")
            if state!=("matched" if fg else "original") or f.get("fringe_source","")!=(fg[0] if fg else ""):
                errors.append([key,moment,state,f.get("fringe_source")])
        if fg:
            peer,source_sha,current_sha,relaxed=fg
            tar,pr,sh=[c.rows[x] for x in (key,peer,relaxed)]
            need(c.ref[key]==c.lids[key][0]==relaxed and peer not in (relaxed,key),"上层额发关系 "+key)
            need(tar["actor_id"]==pr["actor_id"]==sh["actor_id"] and pr["size"]==sh["size"],"取用人物或幅面 "+key)
            need(pr["sha256"]==source_sha and (tar.get("sha256") or tar.get("recipe_id"))==current_sha,"供图摘要 "+key)
            need(not any(active(e) for e in c.profiles[peer]["facial"]["eyes"]),"额发使用睁眼源 "+peer)
            covers.append([key,peer,relaxed])
    return {"taken":covers,"errors":errors,"peers":len({v[1] for v in covers})}

def load(path):
    return askey(list(map(json.loads,path.read_bytes().splitlines())))

def diff(a,b):
    return {"before":len(a),"after":len(b),"both":len(a&b),"only_before":len(a-b),"only_after":len(b-a)}

def compare_top(c,g,covers):
    # 只复用与当次版本文字确认过的图层映射。未适配的后续版本须单独阅读校准。
    if c.runtime["motion/faces/companion.gd"]!="c714dca0630074058f49adbac54df614610fec135e434ef246d34015d6652bf5":
        return {"applicable":False}
    earlier=Series("eyes06",False)
    rows=[]
    for key,peer,ref in covers["taken"]:
        pair=list(c.lids[key])
        if ref in ("portrait:asu_b15l","portrait:asu_d30x"):pair[3]-=.5
        eyes=[foreground(c,key,i,g[key]["cover"],pair,c,earlier)
              for i,e in enumerate(c.profiles[key]["facial"]["eyes"]) if active(e)]
        rows.append({"id":key,"source":peer,"map":pair[1:4],"eyes":eyes})
    common=[e for r in rows for e in r["eyes"] if earlier.label in e["above_175"]]
    total={key:{t:sum(e["above_175"][key][t][0] for e in common) for t in (850,925)} for key in (earlier.label,c.label)}
    return {"applicable":True,"reference":earlier.intact()["captured"],
        "scope":{"pairs":len(common),"common":sum(e["common"] for e in common),"brighter":total},"rows":rows}

def proof(c,g,check):
    controls=set(DROPS)|set(NATURAL)
    track=[]
    for k,periods in c.records.items():
        if k not in controls:continue
        faces=c.profiles[k]["facial"]["eyes"]
        track.append({"id":k,"source":c.ref[k],"index":[periods[f][0] for f in PHASES[:5]],
           "eyes":[eye_report(c,k,i,e) for i,e in enumerate(faces)]})
    need(len(track)==len(controls),"未覆盖定点")
    dews=[e["tears"]["bright"][2] for r in track for e in r["eyes"] if e.get("tears")]
    need(len(dews)==34,"泪区数")
    covers=label_mask(c,g)
    compare=compare_top(c,g,covers)
    guide=analyze(c,g)
    gloss=glints(c)
    need(len(gloss)==11,"亮点数")
    roof=[s for s in guide if s["focus"]]
    summary={"cover_count":len(covers["taken"]),"cover_unique":covers["peers"],"cover_failures":len(covers["errors"]),
             "guide_ids":len(set(s["id"] for s in guide)),"guide_eyes":len(guide),
             "guide_large_jumps":len(roof),"guide_affected":len({s["id"] for s in roof}),
             "glints":len(gloss),"tracked":len(track),"wet_eyes":len(dews),"wet_low":min(dews),"wet_median":rnd(median(dews))}
    summary["paired_top"]=compare.get("scope")
    detail={"captured":c.identity,"runtime":c.runtime,"details":summary,"cover":covers,"cheek":gloss,"paired":compare,
            "guide":guide,"controls":track}
    dest=OUT/"revisit"/c.label
    summary["early_sha256"]=write(dest/"controls.json",encode(detail,True)+"\n",check)
    print("已核实拍与定点",encode(summary),flush=True)
    return summary

def run(label,version,check):
    need(re.fullmatch(r"wide[0-9]{2}[a-z]?|project",version),"版本名")
    path=(H/"renderer/eyes"/version) if version!="project" else (U/"project/motion/faces")
    c=Series(label,False)
    need(len(c.records)==1667 and c.n_screens==8335 and c.n_frames==10002,"全员范围")
    approved={}
    for name in ("joins.json","lids.json","companion.gd","face.gd","portrait.gdshader","eyes.gdshaderinc"):
        approved[name]=digest(path/name)
        need(approved[name]==c.runtime["motion/faces/"+name],"实机与拟核对的版本不同 "+name)
    c.lids=read(path/"lids.json")
    g=read(path/"joins.json")
    need(g.keys()<=c.lids.keys()<=c.records.keys(),"引导和借用来源")
    keys=set(c.records)
    before=load(BASE/"eyes.jsonl")
    before_bounds=load(BASE/"boundaries.jsonl")
    misc=read(BASE/"crosscheck.json")
    wrong_source=set(misc["targets"])
    need(before.keys()==keys,"基线覆盖")
    src=proof(c,g,check)
    current=askey([observe(c,k) for k in c.records])
    state={k:items for k in current if (items:=c.state_flags(k))}
    current_bounds=askey(borders(c))
    need(before_bounds.keys()==current_bounds.keys(),"自然眨眼覆盖变化")
    for k,r in current.items():
        need(all(before[k][p]==r[p] for p in ("sha256","recipe_id","parts","eye_count","blink_eyes","gaze_eyes","glasses")),"身份或运动意外变化 "+k)
    comparison={}
    for field,old,new in [("flags",before,current),("review_signals",before_bounds,current_bounds)]:
        labels={f for data in (old,new) for r in data.values() for f in r[field]}
        for f in labels:
            a,b=({k for k,v in data.items() if f in v[field]} for data in (old,new))
            comparison[f]=diff(a,b)
    need(comparison[FLAG]["before"]==391,"初轮多道深线计数")
    src["incorrect_bar_sources"]=[k for k,v in c.ref.items() if v in wrong_source]
    src["state_errors"]=state
    src["donor_changed"]=sum(before[k]["source"]!=r["source"] for k,r in current.items())
    dest=OUT/"revisit"/label
    report=summarize(c,list(current.values()))
    report.update({"version":version,"admission":approved,"side":src,"signals":comparison,
          "inputs":{k:digest(BASE/k) for k in ("eyes.jsonl","boundaries.jsonl","crosscheck.json")},
          "sources":{p:digest(HERE/p) for p in ("revisit.py","sequence.py","transitions.py","guide.py","fringe.py","audit.py","inspect_pixels.py","boundaries.py","cheek.py","inspector.gd","tears.json")}})
    t=[["编号","立绘","首行","闭眼来源前","闭眼来源后","原多线","现多线","原深线变亮时相","现深线变亮时相","现边缘提示","现其他提示"]]
    def info(row):
        z=row.get("review_signals",[])
        return "、".join(s for f,s in (("shared_ink_cut_half","半闭"),("shared_ink_cut_closed","闭眼")) if f in z)
    for i,(k,r) in enumerate(current.items(),1):
        t.append([str(i),k,str(c.records[k][520][0]),before[k]["source"],r["source"],
          "有" if FLAG in before[k]["flags"] else "","有" if FLAG in r["flags"] else "",
          info(before_bounds.get(k,{})),info(current_bounds.get(k,{})),
          "、".join(current_bounds.get(k,{}).get("review_signals",[])),"、".join(s for s in r["flags"] if s!=FLAG)])
    need(all(len(line)==len(t[0]) and all(not set(z)&set("\t\r\n") and z[:1] not in ("=","-","+","@") for z in line) for line in t),"表格字段")
    c.intact()
    report["rows"]={name:write(dest/name,"".join(encode(r)+"\n" for r in data.values()),check)
                    for name,data in [("measurements.jsonl",current),("boundaries.jsonl",current_bounds)]}
    report["rows"]["对照.tsv"]=write(dest/"对照.tsv","\ufeff"+"\r\n".join("\t".join(s) for s in t)+"\r\n",check)
    sha=write(dest/"summary.json",encode(report,True)+"\n",check)
    print(encode({k:report[k] for k in ("version","side","signals","measured","screen_crosschecks")},True))
    print("summary sha256",sha)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("label")
    p.add_argument("version")
    p.add_argument("--check",action="store_true")
    a=p.parse_args()
    run(a.label,a.version,a.check)
