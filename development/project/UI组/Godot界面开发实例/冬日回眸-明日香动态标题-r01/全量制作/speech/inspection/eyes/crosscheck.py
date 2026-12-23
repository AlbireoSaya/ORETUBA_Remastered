"""只交叉核算 parts02 诊断线索，不复写各组的个人目视记录。"""
from audit import OUT, H, PROBE, need, encode, digest, read, write, askey
from collections import Counter, defaultdict
import argparse, json

HERE=PROBE.parent
BASE=OUT/"parts02"
PHASES=["t0520","t0850","t0925","t1800","t3700"]
SEVERITY=["none","info","check","fix"]
LEVEL={"none":"未标记","info":"说明","check":"待判","fix":"需修"}
SOURCE={"portrait:"+n for n in ("aki01k","aki02k","aki03k","aki04k","extra_mis_030_v1370")}
MARK="闭眼多道深线"
EXTRA={"notch":"下缘标定陡折","dark_above":"上沿余黑","dark_below":"下沿余黑","dark_sides":"眼角余黑",
       "upper_loss":"眉上褪色","shared_ink_cut_half":"半闭共有深线消失","shared_ink_cut_closed":"闭合共有深线消失",
       "new_lower_dark":"半闭下缘新线","sample":"三个原色采样点可疑","bar":"借用原画夸张平杠","tears":"双泪丢失"}
META="e8249d2f23e202f95221ef612cd4b1b185391e7545e4975be4c3891e8fc68266"

def rows(f):
    return askey([json.loads(s) for s in f.read_text("utf8").splitlines()])

def collect(groups,keys):
    who={}
    marked=defaultdict(list)
    for name,x in groups.items():
        need(x["label"]=="parts02" and x["meta_sha256"]==META and x["states"]==PHASES,name+" 批次或时点")
        ids=set(x["ids"])
        need(len(ids)==len(x["ids"]) and ids and ids<=keys and not ids.intersection(who),name+" 重复或未知立绘")
        who.update(dict.fromkeys(ids,name))
        for i,r in enumerate(x["findings"],1):
            key=r["id"]
            need(key in ids and r["severity"] in SEVERITY[1:] and r["note"].strip(),name+" 归属或标记")
            need(r["phase"]=="all" or set(r["phase"].split("/"))<=set(PHASES),name+" 非实采相位")
            marked[key].append((i,r["severity"],r["phase"]))
    need(who.keys()==keys and len(who)==1667 and len(groups)==11,"未覆盖全库或分组有误")
    return who,marked

def negative(groups,keys):
    name=next(iter(groups))
    for change in ({"ids":groups[name]["ids"][:-1]},{"meta_sha256":"0"*64},{"states":PHASES[:4]},
                   {"ids":groups[name]["ids"]*2},{"ids":groups[name]["ids"]+groups[list(groups)[1]]["ids"][:1]}):
        wrong={**groups,name:{**groups[name],**change}}
        try:collect(wrong,keys)
        except ValueError:continue
        raise RuntimeError("负例未拦截")

def run(check):
    base=read(BASE/"summary.json")
    need(base["captured"]["landmarks.jsonl"]==META and digest(H/"release/parts02/landmarks.jsonl")==META,"采集索引")
    for path,h in base["outputs"].items():need(digest(BASE/path)==h,path)
    allrows,bnd,orig,donors,alarms=[rows(BASE/(name+".jsonl")) for name in ("eyes","boundaries","origins","donors","alarms")]
    keys=set(allrows)
    seen=rows(HERE/"seen-parts02.jsonl")
    need(seen.keys()<=keys and all(len(r["states"])==len(set(r["states"])) and set(r["states"])<=set(PHASES) for r in seen.values()),"本组目视覆盖")
    need(set(donors)<=set(seen) and all("t0520" in seen[k]["states"] for k in donors),"闭眼来源须在原表情状态直接查看")
    need(len(donors)==163 and SOURCE<=donors.keys(),"闭眼原图数")
    for k,s in donors.items():
        need(set(s["targets"])=={x for x,r in allrows.items() if r["source"]==k},k+" 供图回查")
    anim={k for k,r in allrows.items() if r["blink_eyes"]}
    need(set(bnd)==anim and set(orig)=={k for k in anim if allrows[k]["mode"]!="旧教室"},"眨眼范围")
    flagged={k for k,r in allrows.items() if MARK in r["flags"]}
    need(len(flagged)==391 and alarms=={k:allrows[k] for k in flagged} and flagged<=anim,"391 项来源")
    files=sorted((H/"eye_sight").glob("*/parts02.json"))
    groups={f.parent.name:read(f) for f in files}
    who,marked=collect(groups,keys)
    negative(groups,keys)
    rate={k:max(["none"]+[x[1] for x in marked.get(k,[])],key=SEVERITY.index) for k in keys}
    def distribution(ids):
        cnt=Counter(rate[k] for k in ids)
        return {"n":len(ids),**{lev:cnt[lev] for lev in SEVERITY}}
    tears=read(HERE/"tears.json")
    drops={"portrait:"+k for k in tears["regions"]}
    need(tears["landmarks_sha256"]==META and len(drops)==17 and drops<=anim and all(rate[k]=="fix" for k in drops),"双泪条目")
    bar={k for k in anim if allrows[k]["source"] in SOURCE}
    need(len(bar)==20,"误借平杠数")
    signals={s:{k for k,v in bnd.items() if s in v["review_signals"]} for s in EXTRA}
    signals.update(sample={k for k,r in orig.items() if any(e["dark"] or e["large_jump"] for e in r["eyes"])},
                   tears=drops,bar=bar)
    need(not {v for r in bnd.values() for v in r["review_signals"]}-set(signals),"未识别的诊断指标")
    union=set().union(*signals.values())
    signals["any"]=union
    # 编号与 landmarks 一致，未标记条目不能自动升级成安全或通过。
    table=[["图号","键","人物","目视分级","分组目录","findings序号（从1起）","目视列","眨眼路径","闭眼来源","来源图号","多线比例（分眼）","其他提示","同项线索（可重叠）","记录首行"]]
    for i,(k,r) in enumerate(allrows.items(),1):
        need(r["lines"]==list(range(i*6-5,i*6+1)),k+" 定位")
        if k not in flagged:continue
        src=r["source"] or ""
        find=marked.get(k,[])
        table.append([f"#{i:04d}",k,r["actor"],LEVEL[rate[k]],who[k],
                      ",".join(str(t[0]) for t in find),",".join(t[2] for t in find),r["mode"],src,
                      ("#%04d"%donors[src]["number"]) if src in donors else "",
                      " / ".join(str(e.get("double","—")) for e in r["eyes"]),
                      "、".join(t for t in r["flags"] if t!=MARK),
                      "、".join(EXTRA[s] for s in EXTRA if k in signals[s]),str(r["lines"][0])])
    need(len(table)==392 and all(len(line)==len(table[0]) and all(not set(s)&set("\r\n\t") and s[:1] not in {"=","-","+","@"} for s in line) for line in table),"表格格式")
    tsv=write(BASE/"391复核.tsv","\ufeff"+"\r\n".join("\t".join(line) for line in table)+"\r\n",check)
    def split(s):
        return {"all":distribution(s),"marked":distribution(s&flagged),"outside":distribution(s-flagged)}
    r={"batch":"parts02","meta_sha256":META,
       "groups":{f.parent.name:{"ids":len(groups[f.parent.name]["ids"]),"sha256":digest(f)} for f in files},
       "individual_inspection":{"ids":len(seen),"frames":sum(len(x["states"]) for x in seen.values()),"donors":len(donors)},
       "entries":dict(Counter(x[1] for arr in marked.values() for x in arr)),
       "whole":split(keys),"moving":split(anim),"fixed":split(keys-anim),
       "actors":{actor:split({k for k,r in allrows.items() if r["actor"]==actor}) for actor in base["actors"]},
       "signals":{s:split(v) for s,v in signals.items()},
       "targets":{k:donors[k]["targets"] for k in sorted(SOURCE)},
       "negative_cases":5,"tsv_sha256":tsv}
    h=write(BASE/"crosscheck.json",encode(r,True)+"\n",check)
    print(encode({k:r[k] for k in ("entries","whole","moving","fixed","individual_inspection","tsv_sha256")},True))
    print("crosscheck sha256",h)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check",action="store_true")
    run(p.parse_args().check)
