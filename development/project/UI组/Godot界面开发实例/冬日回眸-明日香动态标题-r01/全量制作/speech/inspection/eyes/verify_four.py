"""复核 blinksweep01 两轮数值筛疑与原始目视，旧批按 ID 和帧号衔接。默认只读。"""
import argparse, csv, io, re
from collections import Counter, defaultdict
from hashlib import sha256
from audit import H, ROOT, OUT, need, digest, askey, read, encode
from wide_sequence import save

LABEL="blinksweep01"
BASE=OUT/"four"/LABEL
PLAN=H/"eyes_audit"/(LABEL+"-plan01")
ALL=H/"eyes_audit"/(LABEL+"-observations01")
PINS={
    BASE/"receipt.json":"dd7b5a2f1e8dabfda201ac70c33ab80ea68e3c2fc99524005cd94ef8a67d1042",
    BASE/"screen.json":"733057b34d0e2d2e00466f87c1e1fb8cbe4ae07ffe4cb663022c23577d20a0e9",
    BASE/"lashes.json":"99f4c2a05ce940b67e33493c74d9aa8bd184d387343cd931cba9896732861c16",
    PLAN/"manifest.json":"29e4c667d4fbdedc3e0e14123909f848978613a70b62d019dd5f6a5f394547cd",
    ALL/"manifest.json":"63c264a49a51d9f6d12949da9c1b910e2c9e7f5c87614121aefbb9cde40f2798"}
QUAD=[52,64,65,66]
ZH={"fix":"需修","check":"待核","info":"说明","observed":"无单列问题"}
def lines(p):
    return [__import__("json").loads(v) for v in p.read_text(encoding="utf-8").splitlines()]
def seq(x):
    return "、".join(map(str,x)) if isinstance(x,list) else str(x)
def history(v):
    return "  |  ".join(f"{label} {ZH[severity]} {seq(phase)} {note}" for label,severity,phase,note in v)
def review(create=False):
    pins=dict(PINS)
    for path,pin in pins.items():need(digest(path)==pin,"基线摘要 "+str(path))
    screen=read(BASE/"screen.json"); lashes=read(BASE/"lashes.json")
    need(screen["basis"]==pins[BASE/"receipt.json"],"旧批身份")
    for path in [PLAN, ALL]:
        d=read(path/"manifest.json")
        for filename,hash_ in d["outputs"].items():
            if filename.startswith("by_group/") or filename=="items.jsonl":pins[path/filename]=hash_
    for name,hash_ in screen["outputs"].items():pins[BASE/name]=hash_
    pins[BASE/"lashes.jsonl"]=lashes["detail"]
    for name in ["eyes.rgb","landmarks.jsonl"]:
        pins[H/"release"/LABEL/name]=lashes["identity"][name]
    for name in ["viewed.json","lash-views.json","observations.json"]:
        pins[BASE/name]=digest(BASE/name)
    for path,hash_ in pins.items():need(digest(path)==hash_,"回查摘要 "+str(path))
    signals=askey(lines(BASE/"risk.jsonl"))
    tips={k for k,v in signals.items() if v["signals"]}
    lash=askey([v for v in lines(BASE/"lashes.jsonl") if v["width_cells"]>=8 and v["ink_score"]>=4])
    other=set(lash)-tips
    need(set(lashes["suggestions"])==set(lash) and [len(tips),len(lash),len(other)]==[52,42,36],"筛疑变化")
    viewed=askey(read(BASE/"viewed.json"));extra=askey(read(BASE/"lash-views.json"))
    need(tips==set(viewed) and other==set(extra),"目视与信号错位")
    viewed.update(extra)
    observations=askey(read(BASE/"observations.json"))
    need(set(observations)==tips|other,"没有逐条记录")
    master=askey(lines(ALL/"items.jsonl"))
    groups=askey([q for p in sorted((PLAN/"by_group").glob("*.json")) for q in read(p)["entries"]])
    need(len(master)==973 and groups.keys()==master.keys()==signals.keys(),"全样身份")
    notes=askey(lines(BASE/"old-notes.jsonl"))
    delta=defaultdict(list)
    for d in lines(BASE/"old-delta.jsonl"):delta[d["id"]].append(d)
    buf=io.StringIO(newline=""); tab=csv.writer(buf,delimiter="\t",lineterminator="\r\n")
    tab.writerow("批内号 姓名 立绘键 来源帧行 数值筛疑 下睫测域原图坐标 下睫连续列 下睫强度 旧连续号 旧连续同帧变化 旧连续实见 旧五态实见 本次观察帧 本次判断 本次实见 责任组 组内判断 组内实见".split())
    with (H/"release"/LABEL/"eyes.rgb").open("rb") as rgb:
        for n,(k,m) in enumerate(master.items(),1):
            r=signals[k]; g=groups[k]
            need(n==r["number"]==g["number"]==m["number"] and g["frames"]==m["frames"]==QUAD and m["viewed"],"序号 "+k)
            need(m["group"]==g["group"] and r["actor"]==m["actor_id"],"组别 "+k)
            need(m["window_sha256"]==[w["sha256"] for w in g["windows"]],"原窗口 "+k)
            if k not in viewed:continue
            s=viewed[k]; o=observations[k]
            need(s["n"]==o["number"]==n and s["group"]==m["group"] and s["frames"]==QUAD,"目视身份 "+k)
            need(s["plan"]==pins[PLAN/"manifest.json"] and re.fullmatch(r"[a-f0-9]{64}",s["sha"]) and s["pixels"]==36,"实采查看 "+k)
            need(o["note"].strip() and o["phase"] and set(o["phase"])<=set(QUAD),"实见缺帧 "+k)
            for tick,w in zip(QUAD,g["windows"]):
                rgb.seek(w["offset"])
                need(tick==w["frame"] and sha256(rgb.read(w["bytes"])).hexdigest()==w["sha256"],"实采 RGB "+k)
            a=lash.get(k); old=notes.get(k,{})
            marks=" | ".join(d["from"]+" 变化帧 "+(seq(d["changed"]) or "无") for d in delta[k])
            near=[["blinkwide01/"+x[0],*x[1:]] for x in old.get("natural",[])]
            now=[["本批",x["severity"],x["phase"],x["note"]] for x in m["findings"]]
            tab.writerow([n,m["actor"],k,seq([w["line"] for w in g["windows"]]),
                "、".join(r["signals"]+(["下睫分离"] if a else [])),
                (["画左","画右"][a["side"]]+" "+str(a["source"])) if a else "",a["width_cells"] if a else "",a["ink_score"] if a else "",
                "  ".join(v+" #"+str(i) for v,i in r["previous_numbers"]),marks,history(near),history(old.get("five",[])),
                seq(o["phase"]),ZH[o["severity"]],o["note"],g["group"],ZH[m["priority"]],history(now)])
    stats={}
    for group,subset in [("signals",tips),("all_lash",set(lash)),("new_lash",other),("total",tips|other)]:
        stats[group]={"n":len(subset),"ours":dict(Counter(observations[k]["severity"] for k in subset)),
                "team":dict(Counter(master[k]["priority"] for k in subset)),
                "old_natural":sum(bool(signals[k]["previous_numbers"]) for k in subset),
                "old_five":sum(bool(notes.get(k,{}).get("five")) for k in subset)}
    stats["all_973"]=dict(Counter(v["priority"] for v in master.values()))
    stats["independent_fix"]=sorted(k for k in viewed if observations[k]["severity"]=="fix" and master[k]["priority"]!="fix")
    stats["other_fix"]=sorted(k for k in viewed if observations[k]["severity"]!="fix" and master[k]["priority"]=="fix")
    result=save(BASE/"核查衔接.tsv","\ufeff"+buf.getvalue(),create)
    summary={"label":LABEL,"frames":QUAD,"stats":stats,"table":result,"script":digest(__import__('pathlib').Path(__file__)),
            "verified":{p.relative_to(ROOT).as_posix():h for p,h in pins.items()}}
    print(encode(stats),result,save(BASE/"review.freeze.json",encode(summary,True)+"\n",create),sep="\n")
if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--create",action="store_true")
    review(parser.parse_args().create)
