"""批次外同供体双峰。以实采原图 ID 和供体文件指纹回查，保留眼侧。"""
from cheek_pairs import *
def load_sets(tag):
    blocks={};matrixes={}
    for sig in (*LABELS,tag):
        d=STORE/"bilateral"/sig
        r=read(d/"receipt.json")
        need(r["label"]==sig and r["scripts"]==pin(HERE,r["scripts"]) and r["outputs"]==pin(d,r["outputs"]),"检测记录有变")
        need(r["sig"]==digest(R/"reports"/(sig+"-matrix.json")) and r["vertical"]==digest(STORE/sig/"receipt.json"),"矩阵有变")
        need(r["prior"]==digest(OUTDIR/sig/"receipt.json"),"前次签名有变")
        matrixes[sig]=digest(d/"receipt.json")
        blocks[sig]=[dict(q,label=sig)for q in records(d/"readings.jsonl")]
    return blocks,matrixes

def export(tag,create):
    blocks,sigs=load_sets(tag)
    rt=read(ROOT/"course-full02"/"receipt.json")["runtime"]
    probe=Real(tag)
    keys=("motion/asset_map.json","motion/portraits/index.json")
    need(all(rt[k]==probe.runtime[k]for k in keys),"资产映射或眼框已变，须重新判断供体")
    rows=blocks.pop(tag)
    current=set(r["id"]for r in rows)
    need(current==set(probe.targets),"原批范围有变")
    donor=defaultdict(set);byside=defaultdict(set)
    for r in rows:
        if r["status"]!="compact_pair":continue
        donor[r["donor"]].add(r["id"])
        byside[r["donor"],r["side"]].add(r["id"])
    all_rows=[q for blk in blocks.values()for q in blk]
    need(len({r["id"]for r in all_rows})==983,"原四批范围")
    outside=[q for q in all_rows if q["id"]not in current]
    linked=[q for q in outside if q["donor"]in donor]
    report=[];stats={};eyes=set();pairs=set();focus=[]
    header=["供体","供体SHA256","与本批眼侧关系","本批同供体样本","旧实采","序号","新增候选号","侧别","原亮点X","原亮点Y","第几帧","新峰X","新峰Y","新峰屏X","新峰屏Y","旧位亮度","新峰亮度","间谷","原峰","强复现帧数"]
    for d,w in sorted(donor.items()):
        ds=probe.rows[d]["sha256"]
        need(len(ds)==64,"缺供体指纹")
        subset=[r for r in linked if r["donor"]==d]
        stats[d]={"sha256":ds,"tested":len({r["id"]for r in subset}),"tested_ids":sorted({r["id"]for r in subset}),
                  "old":dict(Counter(r["status"]for r in subset)),"current":sorted(w)}
        for r in sorted(subset,key=lambda q:(q["side"],q["id"])):
            if r["status"]!="compact_pair":continue
            same=byside[d,r["side"]]
            rel="同供体同侧"if same else"同供体另侧"
            eyes.add((r["id"],r["side"]))
            if same:pairs.add((r["id"],r["side"]))
            for p in r["pairs"]:
                e=p["peak"]
                report.append([d,ds,rel,",".join(sorted(same or w)),r["label"],r["number"],r["id"],"右"if r["side"]else"左",*p["origin"][:2],e["frame"],*e["source"],*e["screen"],*e["levels"],p["closed"]])
                src=probe.rows[r["id"]]
                need(src.get("sha256") or (src.get("recipe_id") and src.get("parts")),"缺原图身份")
                focus.append({"donor":d,"donor_sha":ds,"id":r["id"],"source_sha":src.get("sha256"),"recipe_id":src.get("recipe_id"),"parts":[p["sha256"]for p in src.get("parts",[])],"label":r["label"],"number":r["number"],"side":r["side"],"same_side":bool(same),"trial":sorted(same or w),"pair":p})
    dest=STORE/"bilateral"/("spill-"+tag)
    tsv="\ufeff"+"\r\n".join("\t".join(map(str,line))for line in [header,*report])+"\r\n"
    info={"tag":tag,"matrices":sigs,"script":digest(HERE/"cheek_spill.py"),"shared":{k:rt[k]for k in keys},
          "outside":len({r["id"]for r in outside}),"trial":len(current),"eligible":len({r["id"]for r in linked}),
          "ids":len({k for k,i in eyes}),"eyes":len(eyes),"same_ids":len({k for k,i in pairs}),"same_eyes":len(pairs),
          "donors":stats,"scope":"旧实采中剔除本轮已抽图号，仅列本次出现紧凑双峰的相同闭眼供体。旧窗口不能作为本次修订效果结论。两侧分开，另侧不可当已证同位置。",
          "outputs":{"同供体候选.tsv":save(dest/"同供体候选.tsv",tsv,create),"focus.jsonl":save(dest/"focus.jsonl",stream(focus),create)}}
    print(save(dest/"receipt.json",encode(info,True)+"\n",create),{k:info[k]for k in ("outside","trial","eligible","ids","eyes","same_ids","same_eyes")})
if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("tag");cli.add_argument("--create",action="store_true")
    a=cli.parse_args()
    export(a.tag,a.create)
