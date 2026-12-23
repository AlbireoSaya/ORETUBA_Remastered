"""提取修订实采的同姿、同侧、同一信号的差量。依次给出前置试样，从最后一个同键取值。"""
from ghost_cohorts import *
from collections import Counter

def run(tag,previous,create):
    src=read(HOME/"receipt.json")
    need(src["script"]==digest(HERE/"ghost_cohorts.py")and pin(HOME,src["outputs"])==src["outputs"],"主表")
    need(len(set([*previous,tag]))==len(previous)+1,"重复批次")
    master={q["id"]:q for q in records(HOME/"cohorts.jsonl")}
    prior=master.copy();pins={}
    for nm in [*previous,tag]:
        need(re.fullmatch(r"blinkwide\d{2}[a-z]?",nm),"试采批次")
        data,pins[nm]=load(nm)
        if nm!=tag:prior.update({q["id"]:q for q in data})
    need(len(set(q["id"]for q in data))==len(data),"重复视图")
    need(digest(FOLLOW/"manifest.json")==MAN and read(FOLLOW/"manifest.json")["outputs"]["observations.jsonl"]==digest(FOLLOW/"observations.jsonl"),"先验人工记录")
    fixes={q["id"]for q in records(FOLLOW/"observations.jsonl")if q["state"]=="fix"}
    measured={q["id"]for q in data}
    out=[];flags=[];counts=Counter()
    rowrefs={}
    for nm in set([tag]+[prior[q["id"]]["label"]for q in data]+[master[q["id"]]["label"]for q in data]):
        p=OUTDIR/nm
        check=pins.get(nm,read(HOME/"summary.json")["source"].get(nm))
        need(digest(p/"receipt.json")==check["primary"] and digest(p/"strands.receipt.json")==check["extra"],"输入签名")
        for fn,meta,key in [("readings.jsonl","receipt.json","sha"),("strands.jsonl","strands.receipt.json","data")]:
            need(digest(p/fn)==read(p/meta)[key],"原始值变动")
            for q in records(p/fn):
                if q["id"]in measured:
                    for e in q["eyes"]:rowrefs.setdefault((nm,q["id"],e["side"]),{}).update(e["signals"])
    for q in data:
        k=q["id"];group=[master[k],prior[k],q];counts[group[1]["label"]]+=1
        need(len({tuple(sorted(e["side"]for e in a["eyes"])) for a in group})==1 and len({a["moving"]for a in group})==1,"不可比的适用条件")
        for e in q["eyes"]:
            i=e["side"];eyes=[side_by(x,i)for x in group]
            axes=[[a["W"],a["H"]]for a in eyes]
            item={"id":k,"side":i,"fix":k in fixes,"moving":q["moving"],"label":[x["label"]for x in group],
                "number":[x["number"]for x in group],"donor":[x["donor"]for x in group],"sizes":axes,
                "scores":{n:[a["measure"][n]["score"]for a in eyes]for n in ORDER},
                "tier":{n:[a["measure"][n]["tier"]for a in eyes]for n in ORDER},
                "peak":[a["peak"]for a in eyes],"double_changes":[a["changes"]for a in eyes]}
            out.append(item)
            if not q["moving"]:continue
            for n in ORDER:
                old,last,new=item["tier"][n]
                if last=="strong"or new!="strong":continue
                f=e["measure"][n];ns=[f["terminal"]]if n=="needle"else COLUMNS[n]
                trace=[]
                for x in group:
                    se=rowrefs[x["label"],k,i]
                    trace.append({s:[v for v in se[s]if v["frame"]in f["frames"]]for s in ns})
                flags.append({"id":k,"side":i,"category":n,"prior":group[1]["label"],"tiers":[old,last,new],
                 "scores":item["scores"][n],"frames":f["frames"],"positions":trace,"same_donor":len(set(item["donor"]))==1})
    moving=[x for x in out if x["moving"]]
    changes={n:{"strong":[sum(v["tier"][n][j]=="strong"for v in moving)for j in range(3)],
        "into":sum(v["tier"][n][1]!="strong"and v["tier"][n][2]=="strong"for v in moving),
        "out":sum(v["tier"][n][1]=="strong"and v["tier"][n][2]!="strong"for v in moving)}for n in ORDER}
    def peak(j,arm):
        a=[v["peak"][j][arm]["fade"]for v in moving]
        broad=[v["peak"][j][arm]["fade"] for v in moving if v["peak"][j][arm]["fade"][0]>=v["sizes"][j][0]*.48]
        return {"sum_span_px":sum(v[0]for v in a),"at_least_48pct":len(broad),
           "broad_peak_ticks_including_ties":dict(sorted(Counter(t for v in broad for t in v[1]).items()))}
    summary={"tag":tag,"earlier":previous,"cohorts":digest(HOME/"receipt.json"),"pins":pins,
       "script":digest(HERE/"ghost_regression.py"),"population":dict(counts),"n":len(data),"eyes":len(out),
       "moving_eyes":len(moving),"prior_fix":len(fixes&measured),"prior_fix_absent":sorted(fixes-measured),
       "xy_changed":sum(len({tuple(z)for z in v["sizes"]})>1 for v in out),"donor_changed":sum(len(set(v["donor"]))>1 for v in out),
       "signatures":changes,"phases":{arm:[peak(j,arm)for j in range(3)]for arm in ("closing","opening")},
       "limits":"数组顺序为原实包、最后一次同号试样（无则原实包）、本批。分眼统计。升入只表明测量跨线，与真实缺陷分列，不能代替既有人工结论。临界位置给同帧三组来源坐标复查。"}
    folder=HOME/"comparisons"/tag/("from-"+"-".join(previous))
    summary["outputs"]={fn:save(folder/fn,stream(v),create)for fn,v in [("pair.jsonl",out),("risks.jsonl",flags)]}
    print(save(folder/"receipt.json",encode(summary,True)+"\n",create),summary["population"],len(flags),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("label")
    p.add_argument("--previous",nargs="+",required=True)
    p.add_argument("--create",action="store_true")
    a=p.parse_args()
    run(a.label,a.previous,a.create)
