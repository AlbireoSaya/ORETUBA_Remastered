"""核对 WINGS-SPEECH-03 指定实机批次。只读现场屏幕，输出 UTF-8 数字与文字证据。"""
from __future__ import annotations
from pathlib import Path
from collections import Counter, defaultdict
from hashlib import sha256
import json, argparse, re
import numpy as np

ROOT = next(p for p in Path(__file__).resolve().parents if (p/"Galgame.md").is_file())
P = ROOT/"工程/我们没有翅膀——格雷塔迦露德与柳木原/UI组/Godot界面开发实例/冬日回眸-明日香动态标题-r01/全量制作"
U = P/"speech"
H = ROOT/"临时/Wingless-FullMotion-20261219/speech"
OUT = H/"inspection/eyes"
MOTION = P/"project/motion"
PROBE = U/"inspection/eyes/inspector.gd"
PHASES = (520,850,925,1800,3700,5500)
CUT = {"portrait:asu02"+x for x in ("","j","c")}
NATIVE = CUT | {"portrait:asu02"+x for x in "bfgilm"}
VET = {"portrait:hiy"+i for i in ("05a","05k","06a","06k")}

def need(ok, why):
    if not ok:
        raise ValueError(why)

def digest(f):
    with f.open("rb") as load:
        h=sha256()
        for chunk in iter(lambda:load.read(4<<20),b""):
            h.update(chunk)
        return h.hexdigest()

def read(p):
    return json.loads(p.read_bytes())

def encode(x,pretty=False):
    return json.dumps(x, ensure_ascii=False, sort_keys=True, allow_nan=False,
                      separators=None if pretty else (",",":"), indent=2 if pretty else None)

def askey(rows):
    keyed={x["id"]:x for x in rows}
    need(len(keyed)==len(rows),"重复 ID")
    return keyed

def write(p, text, verify):
    data=text.encode("utf8")
    if verify:
        need(p.read_bytes()==data,p.name+" 复算差异")
    elif not p.exists() or p.read_bytes()!=data:
        p.parent.mkdir(exist_ok=True,parents=True)
        p.write_bytes(data)
    return sha256(data).hexdigest()

def glasses(x):
    return x["facial"].get("occlusion")=="glasses" or "眼镜" in x["outfit"]

def active(x):
    return bool(x.get("visible") and not x.get("closed"))

class Capture:
    def __init__(self,label,full=False):
        need(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,55}",label),"批次名")
        self.label=label
        self.batch=folder=H/"release"/label
        self.marks=marks=folder/"landmarks.jsonl"
        self.rgb=rgb=folder/"eyes.rgb"
        self.index=idx=read(folder/"probe.json")
        self.trace=track=idx["details"]["landmarks"]
        launch,actual,result=[read(folder/(s+".json")) for s in ("launch","actual","result")]
        need(idx["window"]==[1440,1080] and not idx["errors"] and track["ok"] and not track["failures"],"探针失败或尺寸不匹配")
        need(result["source_unchanged"] and not result["errors"] and result["terminal"]["returncode"]==0 and
             not result["terminal"]["timed_out"] and result["terminal"]["cleanup_ok"],"采集进程未清场或中止")
        need(launch["before"]==result["after"],"运行前后文件变化")
        need(track["marks"]==digest(marks),"landmarks.jsonl 与采集回执不符")
        need([int(round(t*1000)) for t in track["phases"]]==list(PHASES),"时相不符")
        need(actual["helpers"]["inspection/eyes/inspector.gd"]==digest(PROBE),"探针源码摘要变化")
        self.identity={k:digest(folder/k) for k in ("landmarks.jsonl","eyes.rgb","probe.json","actual.json","result.json","launch.json")}
        self.helpers={k:v for k,v in actual["helpers"].items() if k in ("tests/opening.gd","tests/landmarks.gd","inspection/eyes/inspector.gd")}
        self.runtime={k:launch["before"][k] for k in ("actor/face/face.gd","motion.gd","motion/catalog/index.json",
                      "motion/actors/slot.gd","motion/actors/stage.gd","motion/portraits/index.json","motion/faces/face.gd",
                      "motion/faces/eyes.gdshaderinc","motion/faces/portrait.gdshader","motion/faces/lids.json",
                      "motion/faces/companion.gd","motion/faces/speech.gdshaderinc","motion/faces/speech.json")}
        for k,v in actual["overlay"]["overlay"].items():
            need(launch["before"][k]==v,"覆盖源不符 "+k)
        for k in ("motion.gd","actor/face/face.gd","motion/catalog/index.json","motion/faces/lids.json","motion/faces/companion.gd","motion/faces/eyes.gdshaderinc"):
            src=next(q/"project"/k for q in (P,P.parent) if (q/"project"/k).is_file())
            need(self.runtime[k]==digest(src),"源不符 "+k)
        self.rows=rows=askey(read(MOTION/"catalog/index.json")["portraits"])
        self.lids=lids=read(MOTION/"faces/lids.json")
        profiles=read(MOTION/"portraits/index.json")
        self.calibration=digest(MOTION/"portraits/index.json")
        aliases={k for row in rows.values() for k in row.get("alias_ids",[])}
        keyed=askey(profiles["portraits"])
        need(keyed.keys()-rows.keys()==aliases and not aliases & rows.keys(),"别名集合")
        profiles["portraits"]=[x for x in profiles["portraits"] if x["id"] in rows]
        self.profiles=askey(profiles["portraits"])
        need(self.profiles.keys()==rows.keys() and len(rows)==1667,"可见身份全集")
        need(sha256(encode(profiles).encode()).hexdigest()==self.runtime["motion/portraits/index.json"],"实机标定与全量源选中行不符")
        self.source_rows=len(keyed)
        self.ignored=sorted(aliases)
        self.bytes=rgb.stat().st_size
        self.images=np.memmap(rgb,mode="r",dtype=np.uint8)
        self.records=records=defaultdict(dict)
        self.n_frames=self.n_screens=0
        cursor=0
        for n,line in enumerate(marks.read_text("utf8").splitlines(),1):
            snap=json.loads(line)
            key=snap["id"]
            phase=round(1000*snap["t"])
            row=rows[key]
            profile=self.profiles[key]
            state=snap["eyes"]
            need(phase in PHASES and phase not in records[key] and state["phase"]=="t%04d"%phase,(n,"时相"))
            need(abs(snap["t"]*1000-phase)<1e-5 and state["id"]==key and row["eligible"] is True,(n,"身份"))
            need(snap["ready"] and snap["mode"]=="dynamic" and state["ready"] and state["ok"],(n,"未就绪"))
            for col in ("recipe_id","sha256"):
                need(row.get(col,"")==snap[col]==state[col],(n,col))
            need([x["sha256"] for x in row.get("parts",[])]==snap["parts"]==state["parts"],(n,"部件不符"))
            need(bool(state["sha256"])!=bool(state["recipe_id"]) and bool(state["parts"])==bool(state["recipe_id"]),(n,"源身份缺失"))
            need(row["size"]==state["source_size"]==profile["body"]["size"] and state["landmarks"]==len(profile["facial"]["eyes"]),(n,"标定不符"))
            self.n_frames+=1
            if state["available"]:
                x,y,w,h=state["roi"]
                need(len(state["anchors"])==state["landmarks"] and w==state["w"]>0 and h==state["h"]>0 and
                     0<=x<=1440-w and 0<=y<=1080-h and all(0<b<3 for b in state["scale"]),(n,"越屏/比例异常"))
                need(state["offset"]==cursor and state["bytes"]==3*w*h>0 and cursor+3*w*h<=self.bytes,(n,"字节段不符"))
                cursor+=3*w*h
                self.n_screens+=1
            else:
                need(phase==5500 and state["reason"]=="info_only" and state["offset"]==-1 and state["bytes"]==0,(n,"缺失屏幕"))
            records[key][phase]=(n,snap)
        need(track["gpu_frames"]==self.n_screens and self.bytes==cursor,"屏幕读数与实际 RGB 不符")
        need(len(records)==track["count"] and all(tuple(b)==PHASES for b in records.values()),"相位缺失或错序")
        if full:
            need(records.keys()==rows.keys() and len(records)==1667,"没有覆盖 1667 项")
        self.verified_full=0
        self.check_png()

    def array(self,s):
        return self.images[s["offset"]:s["offset"]+s["bytes"]].reshape(s["h"],s["w"],3)

    def check_png(self):
        # 若采集者为整姿保留了同帧实机屏幕，验证 RGB 字节来自所登记的原始屏幕坐标。
        from PIL import Image
        saved=self.trace["saved"]
        matched=set()
        for record in self.records.values():
            for n,r in record.values():
                if "png" not in r: continue
                name=r["png"]
                need(name in saved and re.fullmatch(r"body-[0-9a-zA-Z_-]+-\d+\.png",name),"屏幕索引")
                f=self.batch/name
                need(saved[name]==digest(f) and name not in matched,"屏幕摘要或重名")
                state=r["eyes"]
                x,y,w,h=state["roi"]
                with Image.open(f) as im:
                    need(im.size==(1440,1080) and im.mode in ("RGB","RGBA"),name)
                    need(np.array_equal(np.asarray(im)[y:y+h,x:x+w,:3],self.array(state)),(name,n,"实机 RGB 与全屏不符"))
                matched.add(name)
        need(matched==set(saved),"未核对的原屏")
        self.verified_full=len(matched)

    def expected(self,key):
        r=self.profiles[key]
        eyes=r["facial"]["eyes"]
        nbl=sum(bool(x["blink"]) for x in eyes if active(x))
        ngz=sum(bool(x["gaze"]) for x in eyes if active(x))
        source="portrait:asu02n" if key in NATIVE else self.lids.get(key,[""])[0]
        return nbl,ngz,source

    def state_flags(self,key):
        errors=set()
        r=self.profiles[key]
        nb,ng,src=self.expected(key)
        if glasses(r) and ng: errors.add("镜片启用视线")
        if key in self.lids:
            peer=self.profiles[src]
            if peer["character_id"]!=r["character_id"] or self.rows[src]["actor_id"]!=self.rows[key]["actor_id"]:
                errors.add("跨角色借眼")
            if glasses(r)!=glasses(peer) or (glasses(r) and src not in VET): errors.add("镜框来源不符")
            if not peer["eligible"] or not self.rows[src]["eligible"]:errors.add("来源不在准入行")
            if any(eye.get("visible") and not eye.get("closed") for eye in peer["facial"]["eyes"]): errors.add("来源含睁眼")
            _,s,dx,dy,_,_=self.lids[key]
            dw,dh=peer["body"]["size"]
            for eye in r["facial"]["eyes"]:
                if not active(eye) or not eye["blink"]:continue
                x,y,w,h=eye["rect"]
                if (x-.16*w)*s+dx<0 or (x+1.16*w)*s+dx>dw or (y-.16*h)*s+dy<0 or (y+1.25*h)*s+dy>dh:
                    errors.add("眼睑映射越界")
        for ph,(_,snap) in self.records[key].items():
            f=snap["face"]
            a=snap["eyes"]
            if (nb,ng,src,key in CUT)!=(f.get("blink_eyes",0),f.get("gaze_eyes",0),f.get("closed_source",""),f.get("cut",False)):
                errors.add("运行绑定不符")
            if (nb,ng,key in CUT)!=(a["blink_eyes"],a["gaze_eyes"],a["cut"]) or abs(a["blink"]-f.get("blink",0))>1e-6:
                errors.add("采样与快照不符")
            if not ng and any(a["gaze"]): errors.add("禁用视线却有偏转")
            if (not nb or ph in (520,1800,3700)) and abs(a["blink"])>1e-6:errors.add("意外闭合")
            if nb and ((ph==850 and not .3<a["blink"]<.4) or (ph==925 and a["blink"]<.99)):errors.add("未达到预期眨眼时相")
            if a["available"] and any(not (0<=x<1440 and 0<=y<1080) for x,y in a["anchors"]):errors.add("眼心在屏幕外")
        return sorted(errors)

    def describe(self):
        return {"batch":self.label,"captured":self.identity,"runtime":self.runtime,"helpers":self.helpers,
                "raw_calibration_sha256":self.calibration,"raw_calibrations":self.source_rows,"excluded_aliases":self.ignored,
                "portraits":len(self.records),"states":self.n_frames,"frames":self.n_screens,"bytes":self.bytes,
                "screen_crosschecks":self.verified_full,"renderer":self.index["renderer"],"window":self.index["window"]}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("batch")
    p.add_argument("--full",action="store_true")
    a=p.parse_args()
    c=Capture(a.batch,a.full)
    print(encode(c.describe(),True))
    print(encode(Counter(e for key in c.records for e in c.state_flags(key))))
