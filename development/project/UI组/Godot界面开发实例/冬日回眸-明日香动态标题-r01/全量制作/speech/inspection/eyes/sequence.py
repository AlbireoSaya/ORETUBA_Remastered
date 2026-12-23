"""候选眼部实采读数。自然眨眼与常规五个定格按不同时间表严格分开。"""
import re,json
from collections import defaultdict
import numpy as np
from audit import Capture, H, P, OUT, MOTION, PHASES, PROBE, digest, read, need, askey, active
NATURAL=tuple("portrait:"+s for s in "har02g aki04g asu02g asu05g hiy07c hiy05l mas01h kaz02g nar01f kob04n kob01l mis01m asu02 cit01l pon01f aki01k".split())
FRAMES=tuple(range(46,76))

def lid(t):
    # 试演 motion.gd 中的 summer_lid。stage 使用默认节奏和自然起点。检查本任务所用的前两次。
    age=t-(5.39 if t>=5.39 else .80)
    if not 0<age<.42:return 0.
    def smooth(x):return x*x*(3.-2.*x)
    if age<.126:return smooth(age/.126)
    if age<=.182:return 1.
    u=(age-.182)/.238
    return (1.-smooth(u))*(1.-.40*u*u)

def validate(frames,times,natural):
    need(len(times)==len(frames) and all(abs(t-(i/60 if natural else i/1000))<1e-7 for i,t in zip(frames,times)),"未按约定逐帧采集")

def check_motion(x,count,t):
    b=lid(t) if count else 0.
    need(abs(x-b)<.00002,"自然开合参数与实测不符")

def wrong_inputs():
    ts=[x/60 for x in FRAMES]
    failures=[(validate,(FRAMES,ts[:-1],True)),(validate,(FRAMES,ts[::-1],True)),
              (validate,(FRAMES,[*ts[:5],ts[4],*ts[6:]],True)),(check_motion,(0,2,.95)),
              (check_motion,(1,0,.95)),(check_motion,(1,2,1.25))]
    for func,params in failures:
        try:func(*params)
        except ValueError:continue
        raise AssertionError("未拒绝错误时序")
    return len(failures)

class Series(Capture):
    def __init__(self,label,natural):
        need(re.fullmatch(r"(eyes|blink|parts)[0-9]{2}[a-z]?",label),"批次名")
        self.batch=folder=H/"release"/label
        self.label=label
        self.natural=natural
        stages=FRAMES if natural else PHASES
        self.trace=track=read(folder/"probe.json")["details"]["landmarks"]
        self.index=probe=read(folder/"probe.json")
        result,actual,launch=[read(folder/(f+".json")) for f in ("result","actual","launch")]
        stage_select=folder/"target.json"
        has_targets=stage_select.is_file()
        need(not natural or has_targets,"自然样本须有取景清单")
        self.paths=["landmarks.jsonl","eyes.rgb","probe.json","actual.json","result.json","launch.json"]+(["target.json"] if has_targets else [])
        self.identity={p:digest(folder/p) for p in self.paths}
        need(not probe["errors"] and track["ok"] and not track["failures"] and probe["window"]==[1440,1080],"实测异常")
        need(track["marks"]==self.identity["landmarks.jsonl"] and track["gpu_frames"]>0,"索引摘要")
        term=result["terminal"]
        need(result["source_unchanged"] and not result["errors"] and term["returncode"]==0 and
             term["cleanup_ok"] and not term["timed_out"] and result["after"]==launch["before"],"实机异常或源码变化")
        self.helpers={k:v for k,v in actual["helpers"].items() if k in ("tests/landmarks.gd","tests/opening.gd","inspection/eyes/inspector.gd")}
        need(self.helpers["inspection/eyes/inspector.gd"]==digest(PROBE),"眼部探针已变")
        assets=launch["before"]
        for k,v in actual["overlay"]["overlay"].items():
            need(assets[k]==v,"运行版本不匹配 "+k)
        self.runtime={k:v for k,v in assets.items() if (k in ("actor/face/face.gd","motion.gd","motion/catalog/index.json",
                "motion/portraits/index.json","motion/actors/slot.gd","motion/actors/stage.gd","routes/eyes/lid.gdshader")
                or k.startswith("motion/faces/")) and not k.endswith(".uid")}
        for k in ("motion/catalog/index.json","motion/portraits/index.json","motion.gd"):
            need(assets[k]==digest(P.parent/"project"/k),"实机与试演资源不符 "+k)
        need(assets["motion.gd"]=="f2f8d5781d270f0e912e0f28fb4e1adc167afd010c96841cf69debdba1237c31","自然速度版本")
        self.rows=rows=askey(read(P.parent/"project/motion/catalog/index.json")["portraits"])
        self.profiles=profiles=askey(read(P.parent/"project/motion/portraits/index.json")["portraits"])
        need(rows.keys()==profiles.keys() and len(rows)==1667,"身份全集")
        self.targets=order=read(stage_select) if has_targets else list(rows)
        if natural:need(tuple(order)==NATURAL,"自然眨眼代表项缺失或错序")
        need(len(order)==len(set(order))==track["count"] and set(order)<=rows.keys(),"取景清单")
        validate(stages,track["phases"],natural)
        self.marks=folder/"landmarks.jsonl"
        self.rgb=folder/"eyes.rgb"
        self.images=np.memmap(self.rgb,mode="r",dtype=np.uint8)
        self.bytes=self.rgb.stat().st_size
        self.records=records=defaultdict(dict)
        self.n_frames=self.n_screens=cursor=0
        self.ignored=[]
        self.calibration=assets["motion/portraits/index.json"]
        self.source_rows=len(profiles)
        refs={}
        with self.marks.open(encoding="utf8") as fh:
            for j,line in enumerate(fh):
                item=json.loads(line)
                seq,i=divmod(j,len(stages))
                key=order[seq]
                a=item["eyes"]
                face=item["face"]
                row=rows[key]
                profile=profiles[key]
                moment=stages[i]
                t=track["phases"][i]
                need(abs(item["t"]-t)<1e-7 and a["phase"]=="t%04d"%round(1000*t) and moment not in records[key],"漏帧或错序")
                need(key==item["id"]==a["id"] and row["eligible"] is True and profile["eligible"] is True,"非试演准入")
                need(a["ok"] and a["ready"] and item["ready"] and item["mode"]=="dynamic","运行姿势未就绪")
                for col in ("sha256","recipe_id"):need(row.get(col,"")==item[col]==a[col],key+" 原件")
                need([p["sha256"] for p in row.get("parts",[])]==item["parts"]==a["parts"],key+" 部件")
                need(bool(a["sha256"])!=bool(a["recipe_id"]) and bool(a["parts"])==bool(a["recipe_id"]),key+" 身份")
                need(a["source_size"]==row["size"]==item["size"]==profile["body"]["size"],key+" 画幅")
                eyes=profile["facial"]["eyes"]
                nb=sum(bool(eye["blink"]) for eye in eyes if active(eye))
                ng=sum(bool(eye["gaze"]) for eye in eyes if active(eye))
                need((a["blink_eyes"],a["gaze_eyes"])==(face.get("blink_eyes",0),face.get("gaze_eyes",0))==(nb,ng),key+" 眼部开关")
                need(abs(a["blink"]-face.get("blink",0))<1e-6 and not face.get("mouth",0) and not face.get("speech",0),key+" 状态")
                check_motion(a["blink"],nb,t)
                if not ng:need(not any(a["gaze"]),key+" 禁用视线")
                ref=face.get("closed_source","")
                need(ref==refs.setdefault(key,ref),key+" 供图切换")
                if ref:
                    need(ref in rows and rows[ref]["eligible"] and rows[ref]["actor_id"]==row["actor_id"],key+" 供图身份")
                    need(not any(active(e) for e in profiles[ref]["facial"]["eyes"]),key+" 闭眼源含睁眼")
                need(a["landmarks"]==len(eyes),key+" 标定")
                if a["available"]:
                    x,y,w,h=a["roi"]
                    need(0<=x<=1440-w and 0<=y<=1080-h and w==a["w"]>0 and h==a["h"]>0 and
                         len(a["anchors"])==len(eyes) and all(0<s<3 for s in a["scale"]),key+" 取景")
                    need(a["offset"]==cursor and a["bytes"]==w*h*3 and cursor+a["bytes"]<=self.bytes,key+" 像素区间")
                    cursor+=a["bytes"]
                    self.n_screens+=1
                else:
                    need(not natural and moment==5500 and a["reason"]=="info_only" and a["offset"]==-1 and a["bytes"]==0,"缺画面")
                records[key][moment]=(j+1,item)
                self.n_frames+=1
        need(cursor==self.bytes and self.n_screens==track["gpu_frames"] and self.n_frames==len(order)*len(stages),"画面总数或长度不符")
        need(list(records)==order and all(tuple(v)==stages for v in records.values()),"未逐项逐时覆盖")
        self.ref=refs
        self.check_png()
        if natural:
            need(self.n_screens==480 and self.n_frames==480 and set(k for k,v in records.items() if not v[46][1]["eyes"]["blink_eyes"])=={"portrait:aki01k"},"动态对照组")
        self.negatives=wrong_inputs()
    def intact(self):
        need({p:digest(self.batch/p) for p in self.paths}==self.identity,"分析期间采集文件发生变化")
        return self.describe()
