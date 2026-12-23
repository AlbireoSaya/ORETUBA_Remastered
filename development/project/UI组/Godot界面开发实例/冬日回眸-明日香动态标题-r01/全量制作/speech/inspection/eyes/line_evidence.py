"""按包比对两道笔触的实采证据。只确定复看范围，不把数值命中等同于画面问题。"""
import argparse,csv,io,json
from collections import Counter,defaultdict
from pathlib import Path
from audit import ROOT,H,OUT,PROBE,read,askey,encode,digest,need
from wide_sequence import save,pin

HERE=PROBE.parent
LABELS={"new_lower":"原有上笔下出现新深线","old_lower":"原有下笔与新上沿分开","extra_while_shut":"合眼段有两线，闭睫原档同位未见"}
OTHERS={"open_pair":"原生睁眼同位有两线","closed_pair":"原生闭睫同位有两线","unresolved":"来源未辨","donor_open_mix":"原眼和闭睫各有一段","at_rest":"同段全闭时仍可见"}
def acceptable(p):
    return p and ((p["length"]>=6 and p["width_fraction"]>=.15) or (p["length"]>=12 and p["width_fraction"]>=.05))

def per_id(tag):
    folder=OUT/"lines"/tag
    q=read(folder/"pairs.receipt.json")
    need(q["batch"]==tag and q["record"]==digest(folder/"pairs.jsonl") and q["scripts"]==pin(HERE,q["scripts"]),"双笔度量摘要")
    rows=askey([json.loads(z) for z in (folder/"pairs.jsonl").read_bytes().splitlines()])
    need(len(rows)==q["items"] and list(rows)==read(H/"release"/tag/"target.json"),"帧与顺序不匹配")
    events=None
    if (folder/"receipt.json").exists() and tag!="blinksweep01":
        data=read(folder/"receipt.json")
        need(data["identity"]==q["input"] and data["outputs"]["events.jsonl"]==digest(folder/"events.jsonl"),"时相摘要")
        events=askey([json.loads(z) for z in (folder/"events.jsonl").read_bytes().splitlines()])
        need(list(events)==list(rows),"时相与眼线列表不匹配")
    return q,rows,events
def previous(tag,q,rows):
    if tag not in ("blinkwide01","blinksweep01"):return {},{}
    root=H/"eye_natural_sight"
    ratings=defaultdict(list);sources={};seen=set()
    for path in sorted(root.glob("*/"+tag+".json")):
        z=read(path)
        need(z["label"]==tag and set(z["ids"]).isdisjoint(seen) and z["frames"]==next(iter(rows.values()))["frames"],"旧目视名单")
        need(z["meta_sha256"]==q["input"]["landmarks.jsonl"] and z["rgb_sha256"]==q["input"]["eyes.rgb"],"旧目视帧身份")
        seen.update(z["ids"])
        for mark in z["findings"]:
            need(mark["id"] in z["ids"],"目视跨人")
            ratings[mark["id"]].append(mark)
        sources[path.relative_to(H).as_posix()]=digest(path)
    need(seen==set(rows) and len(sources)==11,"分组覆盖")
    return ratings,sources
def table(rows):
    body=io.StringIO(newline="")
    writer=csv.writer(body,delimiter="\t",lineterminator="\r\n")
    writer.writerows(rows)
    return "\ufeff"+body.getvalue()
def joined(v):
    return " / ".join(str(q) for q in v) if v is not None else ""
def classify(tag,create=False):
    q,rows,events=per_id(tag)
    findings,sources=previous(tag,q,rows)
    folder=OUT/"lines"/tag
    tally=Counter();historical=Counter();marked=Counter()
    triggered=[];summary=[]
    review=[["批内序号","立绘键","闭眼来源","画面方向","类别","帧","行","实长像素","眼宽占比","上笔斜率","下笔斜率","下笔拟合误差","原图横坐标","原图纵坐标上隙下","屏幕下笔坐标","上隙下亮度","上一帧","下一帧","原画","本次睁眼","闭睫原档","本次全闭","旧实看"]]
    for k,v in rows.items():
        coords=[];candidates=[];controls=[]
        prev=findings.get(k,[])
        assessed=min([{"fix":0,"check":1,"info":2}[t["severity"]] for t in prev] or [3])
        rating=["fix","check","info","observed"][assessed] if sources else "unrated"
        historical[rating]+=1
        for eye in v["eyes"]:
            name="画右" if eye["side"] else "画左"
            for kind,d in eye["stats"].items():
                peak=d["peak"]
                if not acceptable(peak):continue
                t=peak["frame"];mid=peak["upper_gap_lower"][1];i=v["frames"].index(t)
                record={"eye":eye["eye"],"side":eye["side"],"type":kind,"frame":t,"line":peak["line"],
                    "length":peak["length"],"position":mid["screen_lower"],"source":[mid["x"],*mid["y"]]}
                if kind not in LABELS:
                    controls.append(record);continue
                candidates.append(record);tally[kind]+=1
                review.append([v["number"],k,v["closure"],name,LABELS[kind],t,peak["line"],peak["length"],peak["width_fraction"],
                     peak["upper_slope_rms"][0],peak["lower_slope_rms"][0],peak["lower_slope_rms"][1],mid["x"],joined(mid["y"]),
                     joined(mid["screen_lower"]),joined(mid["current"]),
                     joined(mid["before"]) if i and t-v["frames"][i-1]==1 else "",
                     joined(mid["after"]) if i+1<len(v["frames"]) and v["frames"][i+1]-t==1 else "",
                     joined(mid["native"]),joined(mid["open"]) if eye["direct_open"] else "",joined(mid["donor"]),
                     joined(mid["shut"]) if eye["direct_shut"] else "","  |  ".join(f"{t0['severity']} {t0['phase']} {t0['note']}" for t0 in prev)])
            if events:
                src=events[k]["eyes"][eye["eye"]]
                for key in ("seam","strip","added_top","upper","side","cut","needle","old_top"):
                    p=src["stats"][key]["peak"]
                    if not p:continue
                    if (key in ("seam","strip") and p["length"]>=12 and p["rms"]<=1. and p["strength"]>10
                        or key in ("upper","side","added_top","old_top") and p["length"]>=7 and p["strength"]>=68
                        or key=="cut" and p["rms"]<.58 and p["length"]>=19
                        or key=="needle" and p["length"]>=5 and p["strength"]>70):
                        coords.append({"eye":eye["eye"],"side":eye["side"],"type":key,"frame":p["frame"],"line":p["line"],
                         "length":p["length"],"source":p["source"],"screen":p["screen"],"score":p["score"]})
        if candidates:
            triggered.append(k);marked[rating]+=1
        summary.append({"id":k,"number":v["number"],"candidate_pairs":candidates,"other_pairs":controls,
               "adjacent_signals":coords,"previous":rating})
    ledger={"reviewed_keys":len(rows),"tallies":dict(tally),"selected":len(triggered),"id":triggered,
      "historical":dict(historical),"historical_at_selected":dict(marked),
      "other_types":dict(Counter(z["type"] for r in summary for z in r["adjacent_signals"])),
      "names":{**LABELS,**OTHERS},"batch":tag,"screen":q["input"],"sight_sources":sources,
      "threshold":{"min_px":6,"min_fraction":.15,"closeup_px":12,"closeup_fraction":.05},
      "measurements":digest(folder/"pairs.receipt.json"),"temporal":digest(folder/"receipt.json") if events else None,
      "script":digest(Path(__file__))}
    ledger["table"]=save(folder/"横线复看.tsv",table(review),create)
    ledger["index"]=save(folder/"compare.jsonl","".join(encode(r)+"\n" for r in summary),create)
    print(tag,save(folder/"compare.receipt.json",encode(ledger,True)+"\n",create),len(triggered),dict(marked),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("labels",nargs="+");p.add_argument("--create",action="store_true")
    a=p.parse_args()
    for label in a.labels:classify(label,a.create)
