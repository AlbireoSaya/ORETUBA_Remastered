"""1080×810 实拍对照，验证声音时钟、手动按键、原生窗口与 120 分母眼窗。"""
from pathlib import Path
import sys,argparse,json,re
from collections import defaultdict,Counter
from hashlib import sha256
import numpy as np
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from line_capture import Real,R,OUT,check_result,need,pin,digest,encode,read,Native
from line_sensor import measure_eye
from sequence import lid
from wide_sequence import save

IDS=["portrait:"+s for s in "hiy07c ban01 bok01 kob04j har02g hiy05g asu07d miy03d".split()]
PANEL=Path(__file__).resolve().parent
E=PANEL.parent
def schedule():
    yield "source",0,92,-1.,False,True
    for j in range(92,151):yield "natural",j,j,j/120.-.8,False,False
    yield "paused_open",0,150,-1.,True,False
    yield "paused_b",0,150,.154,True,False
    yield "held_b",4,150,.154,True,False
    for j in range(1,37):yield "resume_b",j,j+150,.154+j/120.,False,False
    yield "live_open",0,30,-1.,False,False
    for j in range(56):yield "live_b",j,j+30,j/120.,False,False

class Panel(Real):
    def __init__(self,label):
        need(re.fullmatch(r"panelblink\d{2}[a-z]?",label),"批名")
        self.label=label;self.batch=src=R/label
        self.actual,self.runtime,self.index,self.packed=check_result(src,{"panelblink"})
        self.trace=q=self.index["details"]["panelblink"]
        need(q["items"]==IDS and q["ok"] and not q["failures"] and self.index["window"]==[1080,810] and
            q["denominator"]==120 and q["screens"]==1248 and q["panel"]==[285,87,774,581],"面板覆盖")
        need(self.actual["helpers"]["inspection/eyes/panel-lines/panel.gd"]==digest(PANEL/"panel.gd"),"面板探针版本")
        self.targets=IDS
        self.setup()
        self.records=defaultdict(dict);self.ref={};self.timing=defaultdict(dict);self.spacing={}
        expected=list(schedule())
        self.identity=pin(src,["actual.json","launch.json","result.json","probe.json","eyes.rgb","panel.jsonl"])
        need(q["marks"]==self.identity["panel.jsonl"] and q["rgb"]==self.identity["eyes.rgb"],"屏幕摘要")
        counter=Counter();stills=[];off=0;cursor=0
        held=None;voice={}
        for j,ln in enumerate((src/"panel.jsonl").read_bytes().splitlines()):
            n,idx=divmod(j,len(expected));k=IDS[n]
            branch,step,tick,age,paused,source=expected[idx]
            t=tick/120;u=lid(.80+age)
            item=json.loads(ln);b=item["eyes"];aud=item["audio"]
            need(item["ok"] and item["line"]==j+1 and branch==item["branch"] and step==item["step"]
                and item["tick120"]==tick and abs(item["t"]-t)<1e-6 and item["paused"]==paused
                and source==item["original"] and abs(item["age"]-age)<1e-6 and abs(b["blink"]-u)<.00005
                and abs(u-item["expected"])<.00005,"时钟或手动眨眼 "+str(j+1))
            need(aud["character_id"]==self.rows[k]["actor_id"] and aud["voice_id"]==voice.setdefault(k,aud["voice_id"])
                 and aud["active"] and aud["enabled"] and aud["available"] and aud["playing"]!=paused and
                 abs(aud["elapsed"]-t)<1e-6 and abs(aud["mouth"]-item["expected_amp"])<1e-4,"原声曲线")
            off=self.validate_sample(k,item,off,source)
            digest_rgb=sha256(self.array(b)).hexdigest()
            need(digest_rgb==item["eye_sha256"],"原始眼带无损")
            xx,yy,w,h=b["roi"]
            need(not b["clipped"] and xx>=285 and yy>=87 and xx+w<=1059 and yy+h<=668,"超出鉴赏格")
            if branch=="paused_b":held=digest_rgb
            if branch=="held_b":need(held==digest_rgb,"B 暂停闭眼漂移")
            if (branch=="natural" and tick==104) or branch=="paused_b":
                file=item["window"];name=file[:-4];record=self.index["records"][name]
                need(file=="panel-"+k.split(":")[1]+"-"+branch+".png" and record["id"]==k and record["line"]==j+1 and
                    record["roi"]==b["roi"] and record["eye_sha256"]==digest_rgb and record["png"]==digest(src/file),"全屏原件")
                self.identity[file]=record["png"]
                with Image.open(src/file) as im:
                    need(im.mode in ("RGBA","RGB") and im.size==(1080,810) and
                         np.array_equal(np.asarray(im)[yy:yy+h,xx:xx+w,:3],self.array(b)),"同帧眼窗与原生截图逐像素不符")
                stills.append(name)
            counter[branch]+=1
            self.records[k][idx]=(j+1,item)
            self.timing[k][idx]=(branch,step,tick)
            cursor+=1
        need(cursor==1248 and off==self.rgb.stat().st_size and dict(counter)==q["branches"] and stills==q["stills"] and len(stills)==16,"全相位范围")
        self.voices=voice

def measure(c):
    # Each series uses its own actually opened reference and excludes the
    # key transition between unrelated trial clocks from the spike detector.
    windows={"natural":(list(range(1,60)),[1,2,3,4,5,59]),"live_b":(list(range(100,156)),[100,152,153,154,155]),
             "resume_b":(list(range(62,99)),[96,97,98])}
    detail=[]
    with Native(c) as store:
        for key in IDS:
            for name,(ts,op) in windows.items():
                rows=[]
                for i,p in enumerate(c.profiles[key]["facial"]["eyes"]):
                    z=measure_eye(c,key,i,store,ts,op,0)
                    for v in z["stats"].values():
                        peak=v["peak"]
                        if peak is not None:
                            branch,step,clock=c.timing[key][peak["frame"]]
                            peak.update({"branch":branch,"step":step,"tick120":clock,"frame60":clock/2})
                    rows.append(z)
                detail.append({"id":key,"series":name,"source":c.ref[key],"voice":c.voices[key],
                        "ticks":[c.timing[key][t] for t in ts],"eyes":rows})
        inputs=store.inputs
    return detail,inputs

def run(label,create):
    c=Panel(label)
    results,assets=measure(c)
    base=OUT/"panel"/label
    need(pin(c.batch,c.identity)==c.identity,"复算阶段版本变化")
    lines=save(base/"events.jsonl","".join(encode(r)+"\n" for r in results),create)
    index={"label":label,"images":1248,"people":len(IDS),"voices":len(set(c.voices.values())),"window_matches":16,
        "cases":c.trace["branches"],"assets":assets,"identity":c.identity,"audio_driver":"Dummy","details":lines,
        "inputs":pin(E,["panel-lines/panel.gd","panel-lines/check.py","line_capture.py","line_sensor.py","sequence.py","inspect_pixels.py"]),
        "score_multiplier":10,"metric_frames":"序号为每人原采集记录的零起偏移。ticks 是该序列的支路、步号和绝对 120 分母。停留与 F2 原画仅核像素。"}
    print(save(base/"receipt.json",encode(index,True)+"\n",create))
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("label");p.add_argument("--create",action="store_true")
    args=p.parse_args();run(args.label,args.create)
