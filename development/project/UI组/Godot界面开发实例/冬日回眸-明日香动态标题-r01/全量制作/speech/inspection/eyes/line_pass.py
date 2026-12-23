"""逐项联验眼部实采、原画读数和双笔比较，保留不同实拍的版本区分。"""
import argparse
from collections import Counter
from pathlib import Path
import json
from audit import H, OUT, read, encode, digest, need
from line_capture import BOOK, BOOK_SHA, HERE, SEL, R
from wide_sequence import pin, save

D=OUT/"lines"
CALIBRATION=["blink13"]+["blinkwide%02d"%i for i in (1,11,13,14,16,17,19,20,21,22)]
KUR={"portrait:"+k for k in ["kur02","kur02a","kur02f","kur02g","kur03","kur03a","kur03f","kur03g","extra_pre_kur02"]}
CONTROL="portrait:aki01k"
ALL=list(range(46,76))
def records(path):
    with path.open(encoding="utf8") as f:
        for row in f:
            yield json.loads(row)
def confirm(tag):
    d=D/tag
    a=read(d/"receipt.json")
    b=read(d/"pairs.receipt.json")
    z=read(d/"compare.receipt.json")
    raw=R/tag
    need(a["label"]==b["batch"]==z["batch"]==tag,"样本标签")
    need(pin(raw,a["identity"])==a["identity"]==b["input"]==z["screen"],"采样来源有误")
    need(read(raw/"result.json")["errors"]==[],"运行日志有误")
    need(a["identity"]["target.json"]==digest(SEL/(tag+".json")),"名单")
    need(pin(HERE,a["scripts"])==a["scripts"] and pin(HERE,b["scripts"])==b["scripts"] and
         digest(HERE/"line_evidence.py")==z["script"],"分析器有变")
    need(pin(d,a["outputs"])==a["outputs"] and digest(d/"pairs.jsonl")==b["record"] and
         digest(d/"pairs.receipt.json")==z["measurements"] and digest(d/"receipt.json")==z["temporal"] and
         digest(d/"compare.jsonl")==z["index"] and digest(d/"横线复看.tsv")==z["table"],"读数版本有变")
    need(pin(H,z["sight_sources"])==z["sight_sources"],"旧批目视来源")
    ids=read(raw/"target.json")
    need(len(set(ids))==len(ids)==a["ids"]==b["items"]==z["reviewed_keys"],"名单长度或重号")
    need(a["frames"]==ALL and a["screens"]==b["windows"]==len(ids)*30 and not a["clipped"],"时相或取景范围")
    version=read(raw/"launch.json")["before"]
    need(all(version[key]==sig for key,sig in a["face_runtime"].items()),"运行文件映射")
    sources=[]
    selected=[]
    for i,(key,evt,focus,duo,compare) in enumerate(zip(ids,*(records(d/(s+".jsonl")) for s in ("events","focus","pairs","compare")),strict=True),1):
        need(evt["frames"]==duo["frames"]==ALL and len(evt["ticks"])==30,"帧号 "+key)
        need(all(x["id"]==key and x["number"]==i for x in (evt,focus,duo,compare)),"ID 对齐 "+key)
        need(evt["label"]==focus["label"]==tag and not evt["clipped"] and len(evt["eyes"])==len(duo["eyes"]),"眼窗")
        moving=bool(evt["moving"])
        need((key==CONTROL)==(not moving),"静态对照 "+key)
        if moving:
            need(evt["ticks"][0]==evt["ticks"][-1]==0 and max(evt["ticks"])>=.999,"完整闭合 "+key)
            for eye in evt["eyes"]:
                if eye["moving"]:
                    need(set((46,47,48,74,75))<=set(eye["open_frames"]),"同次睁眼不足 "+key)
        if compare["candidate_pairs"]:
            selected.append(key)
        sources.append({"label":tag,"number":i,"id":key,"moving":moving,"eyes":len(evt["eyes"]),
                      "moving_eyes":sum(bool(v["moving"]) for v in evt["eyes"]),
                      "signals":focus["flags"],"pairs":compare["candidate_pairs"],
                      "rgb":a["rgb"],"marks":a["marks"]})
    need(selected==z["id"] and len(selected)==z["selected"],"双笔索引")
    need(sum(v["eyes"] for v in sources)==a["eyes"] and sum(v["moving_eyes"] for v in sources)==a["active"] and
         a["eye_samples"]==a["eyes"]*len(ALL),"眼数")
    return sources,version,{"label":tag,"ids":a["ids"],"screens":a["screens"],"eye_samples":a["eye_samples"],
         "moving":sum(v["moving"] for v in sources),"eyes":a["eyes"],"active_eyes":a["active"],
         "pair_candidates":len(selected),"historical":z["historical_at_selected"],"packed":a["packed"],
         "clipped":a["clipped"],"inputs":pin(d,["receipt.json","pairs.receipt.json","compare.receipt.json"]),
         "release_sha":a["identity"],"launch_count":len(version)}
def history():
    label="blinksweep01"
    p=D/label
    a=read(p/"pairs.receipt.json")
    c=read(p/"compare.receipt.json")
    need(pin(R/label,a["input"])==a["input"]==c["screen"] and pin(H,c["sight_sources"])==c["sight_sources"],"四态输入")
    need(digest(p/"pairs.jsonl")==a["record"] and digest(p/"pairs.receipt.json")==c["measurements"] and
        digest(p/"compare.jsonl")==c["index"] and digest(p/"横线复看.tsv")==c["table"],"四态输出")
    need(c["reviewed_keys"]==973 and c["historical_at_selected"]=={"fix":18,"check":12,"info":18,"observed":6},"四态旧对照数")
    need(digest(OUT/"four"/label/"核查衔接.tsv")=="e9c9bb5d56b53f91767693406c2528874438d24210f6bc7395f877fb398dd542","初筛回查")
    return {"id_count":973,"actual_windows":a["windows"],"frames":[52,64,65,66],"samples":c["historical_at_selected"],
            "pair_candidates":c["selected"],"receipt":digest(p/"compare.receipt.json"),"source":a["input"],
            "caution":"只有四个采样点。与同图任何时相的目视结果交叉，未判断缺陷同类。"}
def exact(tag,key,eye,kind):
    row=next(r for r in records(D/tag/"pairs.jsonl") if r["id"]=="portrait:"+key)
    p=row["eyes"][eye]["stats"][kind]["peak"]
    return {"label":tag,"id":row["id"],"eye":eye,"type":kind,"length":p["length"] if p else 0,
            "peak":p["frame"] if p else None,
            "middle":p["upper_gap_lower"][1] if p else None}
def witnesses():
    rows=[exact(tag,key,eye,kind) for tag,key,eye,kind in
          [("blinkwide13","har01g",0,"extra_while_shut"),("blinkwide13","har01g",1,"extra_while_shut"),
           ("blinkwide16","har01g",0,"extra_while_shut"),("blinkwide16","har01g",1,"extra_while_shut"),
           ("blinkwide14","kob04j",1,"new_lower"),("blinkwide16","kob04j",1,"new_lower"),
           ("blinkwide20","pon01f",0,"extra_while_shut")]]
    need(min(v["length"] for v in rows[:2])>=20 and max(v["length"] for v in rows[2:4])<2,"春惠正负对照")
    need(rows[4]["length"]>=32 and rows[5]["length"]<3,"小鸠正负对照")
    need(rows[6]["length"]>=10 and CONTROL not in read(D/"blink13"/"compare.receipt.json")["id"],"原笔或固定表情对照")
    p=D/"blinkwide20"/"pon01f-closed.json"
    q=read(p)
    need(digest(p)=="c473fef9a0aca3f60ae70aa6d43d5abed2f21eb0798545f4aba0633ad93eaeb8" and
         pin(HERE,q["scripts"])==q["scripts"],"PON01I 闭眼对位对照")
    aux=OUT/"panel"/"panelblink02"
    s=read(aux/"pairs.receipt.json")
    a=read(aux/"receipt.json")
    need(s["basis"]==digest(aux/"receipt.json") and s["output"]==digest(aux/"pairs.jsonl") and
         s["screen_matches"]==16 and a["window_matches"]==16 and a["audio_driver"]=="Dummy","面板证据")
    need(pin(R/"panelblink02",a["identity"])==a["identity"] and pin(HERE,s["scripts"])==s["scripts"],"面板输入")
    need(len(s["candidates"])==3 and all(x[0]=="portrait:kob04j" and x[1]==1 for x in s["candidates"]),"面板上深线")
    return {"controls":rows,"donor_control":digest(p),"panel":{"version":"panelblink02","paths":s["candidates"],
       "windows":sum(a["cases"].values()),"people":a["people"],"voices":a["voices"],"driver":a["audio_driver"],
       "provenance":digest(aux/"pairs.receipt.json"),"screen_matches":s["screen_matches"]}}
def run(mode,create):
    final=mode!="calibration"
    kur=mode=="population-kur"
    need(digest(BOOK)==BOOK_SHA,"基础总表已变")
    plan=read(BOOK)
    need(plan["first"]==46 and plan["last"]==75 and plan["control"]==CONTROL and plan["fps"]==60,"基础时相")
    reference=R/"blinksweep01"/"target.json"
    need(plan["source"]==digest(reference),"早期四态基础组有变")
    pool=set(read(reference))
    need(len(pool)==973 and not pool.intersection(KUR|{CONTROL}),"基础登记")
    labels=(["blinkfinal","blinkextra"]+["blinkall%02d"%i for i in range(1,8)]+(["blinkkur"] if kur else [])) if final else CALIBRATION
    ids=[]
    versions=[]
    stats=[]
    for tag in labels:
        entries,v,s=confirm(tag)
        ids.extend(entries)
        versions.append(v)
        stats.append(s)
        if final:
            if tag!="blinkkur":
                need(plan["labels"][tag]["count"]==len(entries) and plan["labels"][tag]["sha256"]==s["release_sha"]["target.json"],"计划名单不符")
            else:
                need({j["id"] for j in entries}==KUR,"针生藏人九图")
    same=all(v==versions[0] for v in versions)
    keys={x["id"] for x in ids}
    moving={x["id"] for x in ids if x["moving"]}
    extras=moving-pool
    if final:
        need(same,"批间实际运行文件不一致，停止合计")
        need(len(ids)==len(keys) and keys==moving|{CONTROL} and moving==pool|(KUR if kur else set()),"全组有缺失、重号或未批准项目")
    out=D/{"calibration":"calibration01","population":"population01","population-kur":"population-kur01"}[mode]
    extra_evidence={"runtime":versions[0]} if final else {**witnesses(),"sparse":history()}
    record=save(out/"cases.jsonl","".join(encode(r)+"\n" for r in ids),create)
    z={"purpose":mode,"labels":labels,"frames":ALL,"frames_per_second":60,"items":len(ids),
       "unique_ids":len(keys),"active_ids":len(moving),"active_baseline":len(pool & moving),"extra_ids":sorted(extras),
       "windows":sum(s["screens"] for s in stats),"eye_samples":sum(s["eye_samples"] for s in stats),
       "item_candidates":sum(s["pair_candidates"] for s in stats),"runs":stats,"inputs_all_equal":same,
       "every_batch_packed":all(s["packed"] for s in stats),"plan":BOOK_SHA,"cases":record,"code":digest(Path(__file__)),
       "scope":"仅同一条实采内的数值线索。跨版本同名项不相加计算修复率。未代替原倍率目视或人耳听检。"}
    z.update(extra_evidence)
    print(mode,save(out/"receipt.json",encode(z,True)+"\n",create),z["items"],z["unique_ids"],z["active_baseline"],z["windows"],z["eye_samples"])
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode",choices=("calibration","population","population-kur"))
    p.add_argument("--create",action="store_true")
    args=p.parse_args()
    run(args.mode,args.create)
