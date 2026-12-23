"""受控动态眼带读数。只读试演标定、准入原立绘和实机 RGB，不改写原画。"""
from collections import OrderedDict,defaultdict
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import json,re
import numpy as np
from PIL import Image
from audit import Capture, P, U, H, OUT, ROOT, PROBE, NATIVE, read, encode, digest, need, active, askey
from wide_sequence import pin
from sequence import FRAMES,check_motion,validate
from eye_tips import QUAD

R=H/"release"
SEL=R/"selections"
HERE=PROBE.parent
BOOK=SEL/"all-eyes.json"
BOOK_SHA="529be55e2f9911ab78e3455d0208ee27ee2297f8168be0e49489dfda3df73569"
CANON=P.parent/"project"
def blob(path):return digest(path)
def identify(name,wanted):
    pool=[CANON/name,P/"project"/name,U/"project"/name]
    leaf=Path(name).name
    if name in ("motion/portraits/index.json","motion/faces/lids.json"):
        pool.extend(sorted((H/"renderer/eyes").glob("*/"+leaf)))
    for p in pool:
        if p.is_file() and digest(p)==wanted:return p
    raise ValueError("缺少对应现场版本 "+name+" "+wanted)

def check_result(src,case_set):
    actual,build,res,probe=[read(src/(x+".json")) for x in ["actual","launch","result","probe"]]
    cases=set(actual["case"].split(","))
    need(cases-{"packed"}==case_set,"批次类型 "+str(cases))
    tm=res["terminal"]
    need(res["source_unchanged"] and res["after"]==build["before"] and not res["errors"] and
        tm["returncode"]==0 and tm["cleanup_ok"] and not tm["timed_out"] and not probe["errors"],"实机异常或改写")
    need(actual["helpers"]["inspection/eyes/inspector.gd"]==digest(PROBE),"探针不符")
    need(all(build["before"].get(n)==h for n,h in actual["overlay"]["overlay"].items()),"采集版本错误")
    need(build["before"]["motion.gd"]=="f2f8d5781d270f0e912e0f28fb4e1adc167afd010c96841cf69debdba1237c31","控制时钟版本变化")
    packed="packed" in cases
    if packed:
        need((src/"pack-read.json").is_file(),"无包回读")
        need(probe.get("packed") or probe["details"].get("binary") or
             probe["details"].get("pack",{}).get("project_binary"),"缺少运行时包证据")
    return actual,build["before"],probe,packed

class Real(Capture):
    def __init__(self,label,expected=None):
        need(re.fullmatch(r"blink(?:wide\d{2}[a-z]?|sweep\d{2}[a-z]?|\d{2}[a-z]?|all\d{2}|final|extra|kur)",label),"眼部批次名")
        self.label=label;self.batch=src=R/label
        sparse=label.startswith("blinksweep")
        cases={"landmarks","naturaleyes","target"}|({"critical"} if sparse else set())
        self.frames=QUAD if sparse else FRAMES
        self.actual,self.runtime,self.index,self.packed=check_result(src,cases)
        self.trace=q=self.index["details"]["naturaleyes"]
        need(q["ok"] and not q["failures"] and self.index["window"]==[1440,1080],"自然取景状态")
        names=["actual.json","launch.json","result.json","probe.json","eyes.rgb","landmarks.jsonl","target.json"]
        if self.packed:names.append("pack-read.json")
        self.identity=pin(src,names)
        need(q["marks"]==self.identity["landmarks.jsonl"] and
            q.get("rgb",self.identity["eyes.rgb"])==self.identity["eyes.rgb"],"样本定位摘要")
        need(self.identity["target.json"]==digest(SEL/(label+".json")),"样本名单")
        if expected:need(expected==self.identity["target.json"],"输入名单指纹已变")
        if label.startswith("blinkall") or label in ("blinkfinal","blinkextra"):
            need(digest(BOOK)==BOOK_SHA,"全集名单已变")
            need(read(BOOK)["labels"][label]["sha256"]==self.identity["target.json"],"已封存名单不符")
        self.targets=read(src/"target.json")
        self.setup()
        validate(self.frames,q["phases"],True)
        self.bytes=self.rgb.stat().st_size
        self.records=defaultdict(dict);self.ref={}
        off=0;self.n_frames=0
        for j,line in enumerate((src/"landmarks.jsonl").read_bytes().splitlines()):
            n,ff=divmod(j,len(self.frames));k=self.targets[n];f=self.frames[ff]
            a=json.loads(line);b=a["eyes"]
            need(abs(a["t"]-f/60)<1e-7 and b["phase"]=="t%04d"%round(f/60*1000),"时序")
            off=self.validate_sample(k,a,off)
            check_motion(b["blink"],b["blink_eyes"],a["t"])
            need(not a["face"].get("mouth",0) and not a["face"].get("speech",0),"混入口型")
            self.records[k][f]=(j+1,a)
            self.n_frames+=1
        need(off==self.bytes and self.n_frames==q["gpu_frames"]==len(self.targets)*len(self.frames) and
             len(self.targets)==q["count"] and all(tuple(m)==self.frames for m in self.records.values()),"实拍帧计数")
        self.n_screens=self.n_frames
    def setup(self):
        self.rgb=self.batch/"eyes.rgb"
        self.images=np.memmap(self.rgb,dtype=np.uint8,mode="r")
        self.providers={k:identify(k,self.runtime[k]) for k in ("motion/catalog/index.json","motion/portraits/index.json","motion/asset_map.json","motion/faces/lids.json")}
        self.rows=askey(read(self.providers["motion/catalog/index.json"])["portraits"])
        self.profiles=askey(read(self.providers["motion/portraits/index.json"])["portraits"])
        self.lids=read(self.providers["motion/faces/lids.json"])
        need(self.rows.keys()==self.profiles.keys() and len(self.rows)==1667 and set(self.targets)<=self.rows.keys() and
             len(set(self.targets))==len(self.targets),"立绘列表身份")
    def validate_sample(self,k,item,off,original=False):
        b=item["eyes"];face=item["face"];row=self.rows[k];p=self.profiles[k]
        need(k==item["id"]==b["id"] and row["eligible"] is True and p["eligible"] is True and item["ready"] and
             b["ok"] and b["ready"] and b["available"] and item["mode"]==("static" if original else "dynamic"),"立绘状态 "+k)
        need(item["size"]==b["source_size"]==row["size"]==p["body"]["size"],"原始画幅")
        for k0 in ["sha256","recipe_id"]:need(item[k0]==b[k0]==row.get(k0,""),"原件 "+k)
        need([t["sha256"] for t in row.get("parts",[])]==item["parts"]==b["parts"] and
             bool(b["sha256"])!=bool(b["recipe_id"]) and bool(b["parts"])==bool(b["recipe_id"]),"部件 "+k)
        eyes=p["facial"]["eyes"]
        if not original:
            for v in ["blink","gaze"]:
                n=sum(bool(e[v]) for e in eyes if active(e))
                need(n==face.get(v+"_eyes",0)==b[v+"_eyes"],v+" 开关 "+k)
            ref=face.get("closed_source","")
            need(ref==self.ref.setdefault(k,ref) and abs(b["blink"]-face.get("blink",0))<1e-6,"段中换源或眨眼值")
            if ref:
                need(ref in self.rows and self.rows[ref]["eligible"] and self.rows[ref]["actor_id"]==row["actor_id"] and
                     not any(active(e) for e in self.profiles[ref]["facial"]["eyes"]),"闭睫身份")
                need(self.lids.get(k,[""])[0]==ref or (k in NATIVE and k not in self.lids and ref=="portrait:asu02n"),"闭睫映射不一致 "+k)
        x,y,w,h=b["roi"];W,H0=self.index["window"]
        need(b["landmarks"]==len(eyes)==len(b["anchors"]) and 0<=x<=W-w and 0<=y<=H0-h and b["w"]==w>0 and b["h"]==h>0 and
             all(0<t<3 for t in b["scale"]) and b["bytes"]==w*h*3 and b["offset"]==off,"眼带范围 "+k)
        return off+b["bytes"]

class Native:
    """只解码通过试演清单、图册成员表、大小、摘要四重核对的当前立绘。只返回取色值。"""
    def __init__(self,c):
        self.c=c
        self.cache=OrderedDict();self.inputs={}
        m=read(c.providers["motion/asset_map.json"])
        self.atlas=m["items"]
        self.f=(P.parent/"Windows/AsukaMotion.assets").open("rb")
        need(self.f.seek(0,2)==m["bytes"],"试演原图档案体积")
        self.f.seek(0)
        self.identity=m["identity"]
        need(sha256(encode(self.atlas).encode()).hexdigest()==self.identity and
             self.f.read(40)==b"AWINGS01"+bytes.fromhex(self.identity),"试演原画索引不符")
    def __enter__(self):return self
    def __exit__(self,*a):self.f.close();self.cache.clear()
    def _pixels(self,key,part):
        sha=part["sha256"];uri=part["file"]
        off,n,w,h,internal,members=self.atlas[uri]
        need(sha and part["eligible"] is True and uri=="res://motion/assets/"+sha+".blob" and
             n==part["bytes"] and [w,h]==part["size"] and part["id"] in members,"试演部件资格 "+key)
        self.inputs.setdefault(key,{}).update({part["id"]:sha})
        if sha in self.cache:
            self.cache.move_to_end(sha)
            return self.cache[sha]
        if internal:
            need(off==0 and key in ("portrait:asu02","portrait:asu02j") and
                 internal=="res://art/actor/face/"+key.split(":")[1]+".png","非试演内置原图")
            data=(CANON/internal[6:]).read_bytes()
            need(len(data)==n,"内置大小")
        else:
            need(off>=40,"试演文件位置")
            self.f.seek(off);data=self.f.read(n)
        need(sha256(data).hexdigest()==sha,"原画字节 "+key)
        with Image.open(BytesIO(data)) as im:
            need(im.size==(w,h) and im.mode in ("RGB","RGBA") and im.format=="PNG","原画规格 "+key)
            px=np.asarray(im)
        self.cache[sha]=px
        if len(self.cache)>7:self.cache.popitem(last=False)
        return px
    def sample(self,key,x,y):
        row=self.c.rows[key];parts=row.get("parts",[row])
        need(row["eligible"] is True and self.c.profiles[key]["eligible"] is True,"不在准入名单")
        xi=np.floor(x).astype(np.int32);yi=np.floor(y).astype(np.int32)
        out=np.zeros((*xi.shape,3),np.float32);ok=np.zeros(xi.shape,bool)
        for i,p in enumerate(parts):
            need(p.get("op","base")==("base" if i==0 else "replace"),"部件操作")
            dx,dy=p.get("offset",[0,0]);w,h=p["size"]
            on=(xi>=dx)&(yi>=dy)&(xi<dx+w)&(yi<dy+h)
            if not on.any():continue
            q=self._pixels(key,p)[yi[on]-dy,xi[on]-dx]
            out[on]=q[:,:3];ok[on]=q[:,3]>=235 if q.shape[-1]==4 else True
        return out,ok
