"""按分组取景清单逐眼复测自然眨眼，不构造图像。与 16 件基准样本共用原图坐标计量函数。"""
from collections import Counter,defaultdict
from pathlib import Path
import re,json,argparse
import numpy as np
from audit import Capture,H,P,OUT,PROBE,digest,read,encode,need,askey,active
from sequence import FRAMES,validate,check_motion,wrong_inputs
from transitions import eye_report,HERE_SCRIPTS,DROPS
from inspect_pixels import rnd
from blink_events import start_span
from check_trajectories import test

HERE=PROBE.parent
DEFAULT="9ab3e32fb56a7374152be203592d23c0cb1193e546bb665d1ff2d3357c6e9ed9"
def pin(src,names):return {k:digest(src/k) for k in names}

class Group(Capture):
    def __init__(self,label,plan,pin_sha,reference):
        self.label=label
        self.natural=True
        self.batch=src=H/"release"/label
        self.index=probe=read(src/"probe.json")
        self.trace=track=probe["details"]["naturaleyes"]
        term,actual,launch=[read(src/(k+".json")) for k in ("result","actual","launch")]
        need(set(actual["case"].split(","))=={"landmarks","naturaleyes","target"},"非自然眼部实测")
        need(set(probe["details"])=={"naturaleyes"} and probe["window"]==[1440,1080] and
             not probe["errors"] and track["ok"] and not track["failures"],"探针状态或窗口")
        done=term["terminal"]
        need(not term["errors"] and done["returncode"]==0 and done["cleanup_ok"] and
             not done["timed_out"] and term["source_unchanged"] and launch["before"]==term["after"],"程序退出或写回")
        self.identity=pin(src,("landmarks.jsonl","eyes.rgb","probe.json","target.json","actual.json","result.json","launch.json"))
        need(self.identity["landmarks.jsonl"]==track["marks"],"行索引摘要")
        need(pin_sha==self.identity["target.json"]==digest(plan),"分组原始清单不匹配")
        self.runtime=assets=launch["before"]
        self.other={}
        for peer in reference:
            f=H/"release"/peer/"launch.json"
            need(read(f)["before"]==assets,"实机运行文件与 "+peer+" 不同")
            self.other[peer]=digest(f)
        self.helpers={k:v for k,v in actual["helpers"].items() if k in ("tests/landmarks.gd","tests/opening.gd","inspection/eyes/inspector.gd")}
        need(self.helpers["inspection/eyes/inspector.gd"]==digest(PROBE),"探针漂移")
        need(all(assets[k]==v for k,v in actual["overlay"]["overlay"].items()),"实机覆盖对象")
        for k in ("motion/catalog/index.json","motion/portraits/index.json","motion.gd"):
            need(assets[k]==digest(P.parent/"project"/k),k+" 版本")
        need(assets["motion.gd"]=="f2f8d5781d270f0e912e0f28fb4e1adc167afd010c96841cf69debdba1237c31","时序版本")
        self.rows=rows=askey(read(P.parent/"project/motion/catalog/index.json")["portraits"])
        self.profiles=profiles=askey(read(P.parent/"project/motion/portraits/index.json")["portraits"])
        self.targets=order=read(plan)
        need(rows.keys()==profiles.keys() and len(rows)==1667 and len(order)==len(set(order))==track["count"] and set(order)<=rows.keys(),"入选范围")
        self.calibration=assets["motion/portraits/index.json"]
        self.ignored=[];self.source_rows=len(profiles)
        validate(FRAMES,track["phases"],True)
        self.rgb=src/"eyes.rgb";self.marks=src/"landmarks.jsonl"
        self.images=np.memmap(self.rgb,mode="r",dtype=np.uint8)
        self.bytes=self.rgb.stat().st_size
        self.records=records=defaultdict(dict)
        self.ref={}
        self.n_frames=self.n_screens=off=0
        for j,line in enumerate(self.marks.read_bytes().splitlines()):
            n,i=divmod(j,len(FRAMES))
            need(n<len(order),"意外的额外取样")
            k=order[n];r=json.loads(line);a=r["eyes"];f=r["face"];t=FRAMES[i]
            row=rows[k];profile=profiles[k]
            need(k==r["id"]==a["id"] and row["eligible"] is True and profile["eligible"] is True,"立绘资格或次序")
            need(a["ready"] and a["available"] and a["ok"] and r["mode"]=="dynamic" and r["ready"],"眼窗状态")
            need(abs(r["t"]-t/60)<1e-7 and a["phase"]=="t%04d"%round(t*1000/60) and t not in records[k],"相位")
            need(all(r[q]==a[q]==row.get(q,"") for q in ("sha256","recipe_id")) and
                 [p["sha256"] for p in row.get("parts",[])]==a["parts"]==r["parts"] and
                 bool(a["sha256"])!=bool(a["recipe_id"]) and bool(a["parts"])==bool(a["recipe_id"]),"画面身份")
            need(a["source_size"]==r["size"]==row["size"]==profile["body"]["size"],"原始画幅")
            eyes=profile["facial"]["eyes"]
            nb=sum(bool(e["blink"]) for e in eyes if active(e))
            ng=sum(bool(e["gaze"]) for e in eyes if active(e))
            need((a["blink_eyes"],a["gaze_eyes"])==(f.get("blink_eyes",0),f.get("gaze_eyes",0))==(nb,ng),"眼部开关")
            need(not f.get("mouth",0) and not f.get("speech",0) and abs(a["blink"]-f.get("blink",0))<1e-6,"非独立眨眼")
            check_motion(a["blink"],nb,r["t"])
            if not ng:need(not any(a["gaze"]),"视线须保持")
            ref=f.get("closed_source","")
            need(ref==self.ref.setdefault(k,ref),"段内换源")
            if ref:
                need(ref in rows and rows[ref]["eligible"] and rows[ref]["actor_id"]==row["actor_id"] and
                     not any(active(e) for e in profiles[ref]["facial"]["eyes"]),"闭眼原件")
            x,y,w,h=a["roi"]
            need(a["landmarks"]==len(eyes)==len(a["anchors"]) and all(0<s<3 for s in a["scale"]) and
                 0<=x<=1440-w and 0<=y<=1080-h and w==a["w"]>0 and h==a["h"]>0,"取景矩形或锚点")
            need(a["offset"]==off and a["bytes"]==w*h*3 and off+a["bytes"]<=self.bytes,"像素范围")
            off+=a["bytes"];self.n_frames+=1;self.n_screens+=1
            records[k][t]=(j+1,r)
        need(off==self.bytes and self.n_screens==track["gpu_frames"]==30*len(order) and list(records)==order and
             all(tuple(d)==FRAMES for d in records.values()),"画面覆盖")
        self.check_png()

def focus(c,k,n,row):
    detail=[]
    frames={52,53,64,65,66}
    for e in row["eyes"]:
        step=e["step"];peak=int(np.argmax(step))
        frames.update([FRAMES[peak]-1,FRAMES[peak]])
        spec={"eye":e["eye"],"peak_frame":FRAMES[peak],"peak_mae":step[peak],"moving":e["moving"],
              "earlier_late_mae":e["distance_open"][-1],"peak_flash":e["upper_peak"]}
        z=e.get("relative_to_closed",[])
        if z:
            half=start_span(z,.5)
            spec.update(e["trajectory"])
            spec["half_span"]=[half[0],half[-1]] if half else []
            spec["largest_reversal"]=max(spec["max_back_down"][1],spec["max_back_up"][1])
            if spec["largest_reversal"]>0.025:
                frames.update(a[0] for a in (spec["max_back_down"],spec["max_back_up"]) if a[1]>.025)
        if e["tears"]:
            bright=e["tears"]["bright"]
            t=FRAMES[int(np.argmin(bright))]
            spec["least_bright"]=[t,min(bright)];frames.add(t)
        if sum(spec["peak_flash"][1:])>=10:frames.add(spec["peak_flash"][0])
        detail.append(spec)
    peak=max(detail,key=lambda v:v["peak_mae"],default=None)
    if peak:
        f=peak["peak_frame"]
        msg="第 %d→%d 帧眼心颜色变化最大。检查眉线、睫缘和发束，留意重睁时眼底。"%(f-1,f)
    else:msg="无可追踪眼心，直接复看整个眼窗。"
    extra={}
    if len(detail)==2 and all(e.get("half_span") for e in detail):
        gap=[abs(a-b) for a,b in zip(*(e["half_span"] for e in detail))]
        extra["pair_gap"]=gap
        if max(gap)>1:msg+="两眼时差超过一帧。"
    if any(e.get("segments",1)!=1 for e in detail):msg+="复核是否发生两次开合。"
    if k in DROPS:msg+="核对两侧原泪边界。"
    return {"id":k,"number":n,"source":c.ref[k],"lines":[row["index"][0],row["index"][-1]],"frames":sorted(frames&set(FRAMES)),
            "full_frames":[46,75],"hint":msg,"eyes":detail,**extra}

def measure(c):
    rows=[];index=[]
    for n,k in enumerate(c.targets,1):
        logs=[c.records[k][f][1] for f in FRAMES]
        row={"id":k,"number":n,"source":c.ref[k],"index":[c.records[k][f][0] for f in FRAMES],
             "seconds":[r["t"] for r in logs],"closure":[rnd(r["eyes"]["blink"]) for r in logs],
             "eyes":[eye_report(c,k,i,e) for i,e in enumerate(c.profiles[k]["facial"]["eyes"])]}
        rows.append(row);index.append(focus(c,k,n,row))
    need(pin(c.batch,c.identity)==c.identity,"分析期间实机文件变化")
    return rows,index

def report(c,index):
    eyes=[(r["id"],v) for r in index for v in r["eyes"]]
    moving=[(k,e) for k,e in eyes if e["moving"]]
    tracked=[(k,e) for k,e in moving if "segments" in e]
    def peak(key):
        values=[(v[key],k,v["eye"]) for k,v in tracked]
        return list(max(values)) if values else []
    return {"items":len(index),"windows":c.n_screens,"eyes":len(eyes),"moving":len(moving),"tracked":len(tracked),
        "missing":[k for k,v in moving if not "segments" in v],"max_end":peak("end"),"max_reversal":peak("largest_reversal"),
        "max_mae":peak("peak_mae"),"segments":dict(Counter(str(v["segments"]) for k,v in tracked)),
        "largest_gap":max((max(r["pair_gap"]) for r in index if "pair_gap" in r),default=None),
        "peak_histogram":dict(Counter(str(v["peak_frame"]) for k,v in tracked)),
        "tear_eyes":sum("least_bright" in v for _,v in eyes),"clipped_ids":[k for k in c.targets if
            any(a[1]["eyes"]["clipped"] for a in c.records[k].values())]}

def save(path,data,create):
    raw=data.encode("utf-8")
    if create and not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open("xb") as f:f.write(raw)
    need(raw==path.read_bytes(),"该文件内容变化 "+path.name)
    return digest(path)

def run(args):
    need(re.fullmatch("blinkwide[0-9]{2}[a-z]?",args.label) and re.fullmatch("[a-zA-Z0-9_-]+",args.selection)
         and re.fullmatch("natural-plan[0-9]{2}",args.plan) and re.fullmatch("[a-f0-9]{64}",args.sha),"清单名")
    need(all(re.fullmatch("(blink|eyes|parts)[0-9]{2}[a-z]?",s) for s in args.link),"比对名")
    plan=H/"eyes_audit"/args.plan/"selection"/(args.selection+".json")
    c=Group(args.label,plan,args.sha,args.link)
    rows,index=measure(c)
    summary=report(c,index)
    if args.label=="blinkwide01":
        need((summary["items"],summary["windows"],summary["moving"])==(173,5190,340),"首组范围")
        need(c.identity["eyes.rgb"]=="f5bc2ff16f9798577a17e7c6d22c206bb1cd5b80ff6dafdcb969e9bffabe9df7","首组实拍")
    root=OUT/"natural"/args.label
    written={name:save(root/name,"".join(encode(r)+"\n" for r in data),args.create)
             for name,data in (("focus.jsonl",index),("series.jsonl",rows))}
    scripts=pin(HERE,[*HERE_SCRIPTS,"wide_sequence.py","blink_events.py","check_trajectories.py"])
    rec={"batch":args.label,"summary":summary,"comparison":c.other,"runtime_count":len(c.runtime),"helpers":c.helpers,
         "captured":c.identity,"plan":plan.relative_to(H).as_posix(),"scripts":scripts,"outputs":written,
         "negative_time_inputs":wrong_inputs(),"self_tests":test(),"frames":list(FRAMES)}
    sha=save(root/"receipt.json",encode(rec,True)+"\n",args.create)
    print(encode(summary));print("receipt",sha)
    if args.freeze or args.review:
        proof={"batch":args.label,"receipt":sha,"outputs":written,"source":scripts,
               "documents":pin(HERE,["连续眨眼分组复查.md","连续眨眼-"+args.label+".md"])}
        print("freeze",save(HERE/(args.label+".freeze.json"),encode(proof,True)+"\n",args.freeze))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("label",nargs="?",default="blinkwide01")
    p.add_argument("--plan",default="natural-plan01")
    p.add_argument("--selection",default="check-01")
    p.add_argument("--sha",default=DEFAULT)
    p.add_argument("--link",nargs="*",default=["blink08","eyes10"])
    a=p.add_mutually_exclusive_group()
    for k in ("create","freeze","review"):a.add_argument("--"+k,action="store_true")
    run(p.parse_args())
