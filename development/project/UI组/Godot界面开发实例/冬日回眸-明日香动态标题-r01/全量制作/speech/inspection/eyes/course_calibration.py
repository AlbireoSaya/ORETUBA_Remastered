"""回放已知的具体眼侧和具体帧。校准批不能作为四批成品的检查结果。"""
from collections import Counter
import argparse
from hashlib import sha256
from course_screen import data,combine,FR,ROOT,SCREEN_FILES
from course_capture import Real,Course,VERSION_SHA,catalogue
from line_capture import HERE,R,pin,need,digest,read,encode
from wide_sequence import save
from line_pass import records
HERE_OUT=ROOT/"course-calibration01"
EARLY={49,50,51,69,70,71}
LABELS=(13,14,23,26,28,34,35,36,37,38,39,40,41,42,43)
K4=("kob04b","kob04g","kob04h","kob04j","kob04n")
def label(n):return f"blinkwide{n:02}"
def stage(n):
    d=ROOT/label(n)
    meta=read(d/"receipt.json")
    m,basis=data(d)
    need(meta["identity"]==pin(R/label(n),meta["identity"]),"原实采改变")
    need(meta["outputs"]==pin(d,meta["outputs"]) and meta["scripts"]==pin(HERE,meta["scripts"]),"历史分析变化")
    for rec,fn,key in [("pairs","pairs","record"),("pulse","pulse","detail"),("optical","optical","data")]:
        s=read(d/(rec+".receipt.json"))
        need(s[key]==digest(d/(fn+".jsonl")),"旧材料变化 "+rec)
    need(read(d/"edges.receipt.json")["outputs"]["motion_edges.jsonl"]==digest(d/"motion_edges.jsonl"),"墨高文件")
    out=[combine(m,k)for k in m["events"]]
    need(all(r["source"]==list(range(i*30+1,i*30+31))and r["number"]==i+1 for i,r in enumerate(out)),"顺序")
    return {r["id"][9:]:r for r in out},m,{"inputs":pin(d,basis),"identity":meta["identity"],
           "ids":len(out),"priority":dict(Counter(r["priority"]for r in out))}
def references():
    plan={}
    for group,rows in catalogue().items():
        for number,(k,segment,n) in enumerate(rows,1):
            plan[k]={"label":group,"number":number,"segment":segment,"segment_number":n}
    return plan
def specimen(table):
    samples=[]
    def check(n,k,side,name,frames,reason,positive=True):
        row=table[n][k]
        tags=[q for q in row["items"]if q["side"]==side and q["type"]==name]
        all_ticks=set(f for q in tags for f in q["frames"])
        hot_ticks=set(f for q in tags if q["score"]>=1. for f in q["frames"])
        true=set(frames)
        samples.append({"label":label(n),"id":"portrait:"+k,"side":side,"known":reason,"category":name,
          "positive":positive,"frames":sorted(true),"hot_frames":sorted(hot_ticks&true),"stored_frames":sorted(all_ticks&true),
          "not_hot":sorted(true-hot_ticks) if positive else [],"not_recorded":sorted(true-all_ticks)if positive else [],
          "complete":true<=hot_ticks if positive else not bool(true&hot_ticks)})
    check(13,"har01g",0,"合眼副笔",[55,56,57,58,59,60,61],"闭合期间悬空的旧线")
    check(14,"kob04j",1,"新增下笔",[52,65,66],"画右下睫独立暗线")
    for side in (0,1):check(23,"hiy07c",side,"中央下边突跳",[52,53,64,65],"整条边界出现或消失")
    check(35,"hiy05g",0,"镜片前发亮碎点",[50,51,66,67],"上睫上方额发亮点，含中央余点")
    for n in (35,38,39):
        check(n,"hiy05g",1,"右瞳底近直",[52,65],"瞳底中段近直")
    check(38,"hiy05g",0,"镜片上方瞬亮",[51,67,68],"同位点较前后帧显著变亮")
    check(41,"hiy05g",1,"右瞳底近直",[52,65],"下缘恢复弧度",False)
    check(41,"hiy05g",1,"镜片外侧下缘阶差",[66],"外眼角相邻列差10px，眼白端点归属待判")
    check(36,"asu_b16x",1,"颊部色带",[56,57,58,59],"闭合时长直色差")
    check(37,"asu_b16x",1,"颊部色带",[56,57,58,59],"原长色带缩短，不要求所有色差消失",False)
    for k in ("kob04g","kob04n"):
        check(36,k,0,"眼外上边突跳",[49,50,70,71],"原眼角亮暗大步变化")
    check(40,"kob04b",1,"外眼角集中变化",[48,49,70,71],"画右原墨色集中隐现")
    check(40,"kob04j",1,"内眼角暗笔分段",[52,53,64,65],"画右内角同列暗墨两笔分离")
    check(43,"kob04b",1,"外眼角集中变化",[48,49,70,71],"画右末端渐变回归",False)
    check(43,"kob04j",1,"内眼角暗笔分段",[52,53,64,65],"画右内角未见原分离",False)
    for k in K4:
        for side in ((0,1)if k in ("kob04g","kob04n")else(0,)):
            for n in (42,43):
                check(n,k,side,"提前收窄",[50,51,68,69],"原虹膜位置和墨高联合核对",n==42)
    # Optical prefilter, not a separate manual truth set.
    early=[]
    for n in (26,28):
        ids=set()
        for r in records(ROOT/label(n)/"pulse.jsonl"):
            f={p[0]for p in r["early"]}
            if not f:continue
            ids.add(r["id"])
            tags=[x for x in table[n][r["id"][9:]]["items"]if x["side"]==r["side"]and x["type"]=="新增下笔"]
            need(f<=set(t for x in tags for t in x["frames"]),"早段副笔丢失")
            early.append({"label":label(n),"id":r["id"],"side":r["side"],"frames":sorted(f),
                          "hot":any(a["score"]>=1 for a in tags)})
        need(len(ids)==(11 if n==26 else 0),"早露笔基线变化")
    return samples,early
def parity():
    data={}
    for n in (40,42,43):
        c=Course(label(n))if n==43 else Real(label(n))
        m={}
        for k in c.targets:
            frames=[]
            for f in FR:
                state=c.records[k][f][1]["eyes"]
                rgb=c.array(state)
                frames.append(sha256(rgb.tobytes()).hexdigest())
            m[k]=frames
        data[n]=m
    result=[]
    for left,right in [(42,43),(40,43)]:
        common=sorted(data[left].keys()&data[right].keys())
        for k in common:
            one,two=data[left][k],data[right][k]
            changed=[f for f,a,b in zip(FR,one,two,strict=True)if a!=b]
            if left==42:need(bool(changed)==(k[9:]in K4),"42→43 差异范围变化")
            if left==40 and k[9:]in ("kob04g","kob04n"):need(not changed,"40→43 原位控制变化")
            result.append({"left":label(left),"right":label(right),"id":k,
             "changed":changed,"same":30-len(changed),"sha_a":one,"sha_b":two})
    return result
def required(samples,early):
    plan=references()
    out={}
    for t in samples+early:
        if not (t.get("not_hot") or t.get("hot")==False):continue
        v=out.setdefault((t["id"],t["side"]),{"id":t["id"],"side":t["side"],**plan[t["id"]],"frames":[],"prior":[]})
        v["frames"]=sorted(set(v["frames"]+t["frames"]))
        v["prior"].append([t["label"],t.get("category","新增下笔")])
    # Keep the adjacent timing facts visible on the new trial even if the
    # historical flags disappear. Final review decides their status.
    for k,side,frames,name in (("hiy05g",0,[50,51,66,67,68,69],"同幅镜片前发"),
            ("hiy06g",0,[50,51,66,67,68,69],"同姿镜片前发"),
            ("hiy05g",1,[52,65,66],"镜片眼角与平截"),
            ("hiy06g",1,[52,65,66],"同姿镜片眼角"),
            ("kob04b",1,[48,49,50,69,70,71,72],"角部淡出速度"),
            ("kob04j",1,[52,53,64,65],"内眦分段，排除闭睫固有折线")):
        key="portrait:"+k;v=out.setdefault((key,side),{"id":key,"side":side,**plan[key],"frames":[],"prior":[]})
        v["frames"]=sorted(set(v["frames"]+frames));v["prior"].append(["control",name])
    return sorted(out.values(),key=lambda v:(v["label"],v["number"],v["side"]))
def run(create):
    table={};basis={};dots=[]
    for n in LABELS:
        rows,m,b=stage(n);table[n]=rows;basis[label(n)]=b
        if n in (40,42,43):
            for who in K4:
                for e in m["edges"]["portrait:"+who]["eyes"]:
                    dots.append({"label":label(n),"id":"portrait:"+who,"side":e["side"],
                     "probe":[[t["frame"],t["state"],t["height_px"],t["ink_height_ratio"],t["iris_colour_at_source"]]for t in e["frames"]]})
    samples,early=specimen(table)
    required_keys=required(samples,early)
    controls=parity()
    totals=Counter(("positive" if t["positive"]else "negative","complete" if t["complete"]else "partial")for t in samples)
    quality={"hot":sum(len(x["hot_frames"])for x in samples if x["positive"]),
             "target":sum(len(x["frames"])for x in samples if x["positive"]),
             "recorded":sum(len(x["stored_frames"])for x in samples if x["positive"])}
    summary={"candidate":VERSION_SHA,"calibration":basis,
        "eye_tests":{".".join(k):v for k,v in totals.items()},"positive_ticks":quality,
        "early_eyes":len(early),"early_hot":sum(q["hot"]for q in early),
        "mandatory_ids":len({v["id"]for v in required_keys}),"mandatory_eyes":len(required_keys),
        "known_limits":["原低眉、泪笔、虹膜反光及刘海交界需查原脸。外眼角亮暗跃变不证明遮挡错误。",
           "校准阳性限定已知几何现象，非独立泛化准确率。12 眼早露笔另计，只作旧检测器灵敏度对照。",
           "右瞳底直线只反映虹膜中央测线，不能推断外角。点状短针、镜片静止折射与单列误差可能漏检。",
           "未把第 42 批作为可用成品。图号次序均回查原实拍。第 43 批为校准候选。"],
        "scripts":pin(HERE,SCREEN_FILES+["course_calibration.py"])}
    summary["outputs"]={}
    for name,items in [("tests",samples),("early",early),("openness",dots),("parity",controls),("mandatory",required_keys)]:
        summary["outputs"][name+".jsonl"]=save(HERE_OUT/(name+".jsonl"),"".join(encode(r)+"\n"for r in items),create)
    print(save(HERE_OUT/"receipt.json",encode(summary,True)+"\n",create),
          summary["eye_tests"],summary["positive_ticks"],summary["early_hot"],summary["mandatory_ids"])
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--create",action="store_true")
    run(p.parse_args().create)
