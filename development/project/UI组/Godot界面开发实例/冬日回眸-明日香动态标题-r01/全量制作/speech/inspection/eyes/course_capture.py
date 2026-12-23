"""四批自然眨眼的只读接口。保留每个初始小批的身份、顺序和指纹。"""
from collections import defaultdict
import json
from line_capture import (Real, BOOK, BOOK_SHA, SEL, R, H, OUT, HERE, pin, check_result,
                          validate, check_motion, FRAMES, need, digest, read)
from line_pass import KUR, CONTROL

LABELS={"blinkfinal":("blinkfinal",),"blinkextra":("blinkextra",),
 "blinkcourse01":tuple(f"blinkall{i:02}" for i in range(1,5)),
 "blinkcourse02":tuple(f"blinkall{i:02}" for i in range(5,8))+("blinkkur",)}
COUNTS=(16,169,450,348)
KUR_SHA="9b8e3f31bd78b124c74b2d12879ea149d06791ccda7527bda7eed2bb90750668"
VERSION=H/"renderer/eyes/full02.json"
VERSION_SHA="0c8d071693eb677066753953e57d1ec454ceb033ef079738b67205bd6b1487a6"
TEST_SHA="cbda4547fcac0de92d70b64f770e7c508806af8e442fe58df52870f3d8f65729"

def catalogue():
    need(digest(BOOK)==BOOK_SHA and digest(VERSION)==VERSION_SHA,"原始名单或候选签名已变")
    plan=read(BOOK)
    old=R/"blinksweep01/target.json"
    need(digest(old)==plan["source"]and len(read(old))==973 and plan["control"]==CONTROL,"旧四相样本")
    items={}
    for tag,segments in LABELS.items():
        rows=[]
        for seg in segments:
            source=SEL/(seg+".json")
            expected={"sha256":KUR_SHA,"count":9}if seg=="blinkkur"else plan["labels"][seg]
            need(digest(source)==expected["sha256"] and len(read(source))==expected["count"],"起始样本 "+seg)
            if seg=="blinkkur":need(set(read(source))==KUR,"追加人物错误")
            rows.extend((key,seg,i) for i,key in enumerate(read(source),1))
        candidate=SEL/(tag+".json")
        if candidate.is_file():need(read(candidate)==[r[0]for r in rows],"新批顺序不符 "+tag)
        items[tag]=rows
    keys=[k for seq in items.values()for k,_,_ in seq]
    need(tuple(map(len,items.values()))==COUNTS and len(keys)==len(set(keys))==983 and
         set(keys)==set(read(old))|KUR|{CONTROL},"整组覆盖或重号")
    return items

def enforce_version(c):
    need(digest(VERSION)==VERSION_SHA,"候选签名已变")
    wanted=read(VERSION)["launch"]
    need(len(c.runtime)==345 and all(c.runtime.get(k)==v for k,v in wanted.items()),"眼部输入与候选不一致")
    return VERSION_SHA

class Course(Real):
    """只接受四份正式的检视清单及已封存的 43 号校准清单。"""
    def __init__(self,tag):
        fixed=tag=="blinkwide43"
        if fixed:need(digest(SEL/(tag+".json"))==TEST_SHA,"校准样本有变")
        else:need(tag in LABELS,"生效的四批标签")
        segments=catalogue()
        self.label=tag
        self.batch=src=R/tag
        self.frames=FRAMES
        self.actual,self.runtime,self.index,self.packed=check_result(src,{"landmarks","naturaleyes","target"})
        enforce_version(self)
        self.trace=q=self.index["details"]["naturaleyes"]
        need(q["ok"] and not q["failures"] and self.index["window"]==[1440,1080],"自然取景窗口")
        names=["actual.json","launch.json","result.json","probe.json","eyes.rgb","landmarks.jsonl","target.json"]
        if self.packed:names.append("pack-read.json")
        self.identity=pin(src,names)
        need(q["marks"]==self.identity["landmarks.jsonl"] and
             q.get("rgb",self.identity["eyes.rgb"])==self.identity["eyes.rgb"],"实采摘要")
        need(self.identity["target.json"]==digest(SEL/(tag+".json")),"采集与计划名单不同")
        self.targets=read(src/"target.json")
        self.segments=[(k,tag,i)for i,k in enumerate(self.targets,1)] if fixed else segments[tag]
        need(self.targets==[k for k,_,_ in self.segments],"采集顺序不符")
        self.setup()
        validate(self.frames,q["phases"],True)
        self.bytes=self.rgb.stat().st_size
        self.records=defaultdict(dict);self.ref={};self.n_frames=0
        off=0
        with (src/"landmarks.jsonl").open(encoding="utf-8") as stream:
            for j,line in enumerate(stream):
                n,i=divmod(j,len(self.frames))
                k=self.targets[n];f=self.frames[i]
                v=json.loads(line);b=v["eyes"]
                need(abs(v["t"]-f/60)<1e-7 and b["phase"]=="t%04d"%round(f/60*1000),"相位错位")
                off=self.validate_sample(k,v,off)
                check_motion(b["blink"],b["blink_eyes"],v["t"])
                need(not v["face"].get("mouth",0) and not v["face"].get("speech",0),"混入口型")
                need(bool(b["blink_eyes"])==(k!=CONTROL),"眨眼或静态对照状态 "+k)
                self.records[k][f]=(j+1,v)
                self.n_frames+=1
        need(off==self.bytes and self.n_frames==q["gpu_frames"]==len(self.targets)*30 and
             len(self.targets)==q["count"] and all(tuple(m)==self.frames for m in self.records.values()),"实拍帧与字节数")
        self.n_screens=self.n_frames
