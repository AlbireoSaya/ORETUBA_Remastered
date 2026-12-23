"""分列本次真实相邻批次与最后同图号可用的历史来源。"""
from edge_delta66 import *
def run(create):
    receipt=read(DEST/'motion.receipt.json')
    need(receipt['data']==digest(DEST/'motion.jsonl'),"相邻位置有变")
    rows=[["图号","画面侧","批次","50→51","51→52","66→67","67→68","相邻上缘最强步起帧","相对位移","印证档","原坐标x"]]
    for rec in records(DEST/'motion.jsonl'):
        for eye in rec["eyes"]:
            for j,arm in enumerate(eye["sequence"]):
                steps={r["from"]:r for r in arm["steps"]}
                valid=[v for f,v in steps.items()if f in (49,50,51,66,67,68) and v["upper"]]
                q=max(valid,key=lambda r:abs(r['upper']['relative']))if valid else None
                rows.append([rec["id"],"右"if eye["side"]else"左",64+j,
                      *(steps[t]["height_change"]for t in (50,51,66,67)),
                      *([q["from"],q["upper"]["relative"],q["upper"]["support"],q["upper"]["source_x"]]if q else [""]*4)])
    txt="\ufeff"+"\r\n".join("\t".join(map(str,row))for row in rows)+"\r\n"
    arms=OUTDIR/"cohorts-01/comparisons/blinkwide66/from-blinkwide63-blinkwide64"
    deps=read(arms/"receipt.json")
    need(deps["outputs"]==pin(arms,deps["outputs"]),"同号差分变化")
    flags=[["图号","画面侧","项目","比对批次","第几帧","跨度","源x1","源x2","源y1","源y2","历史分","当前分"]]
    for r in records(arms/"risks.jsonl"):
        for name,v in r["positions"][-1].items():
            for p in v:
                flags.append([r["id"],"右"if r["side"]else"左",name,r["prior"],p["frame"],p["px"],*p["source"],*r["scores"][1:]])
    txt2="\ufeff"+"\r\n".join("\t".join(map(str,row))for row in flags)+"\r\n"
    status={"code":digest(HERE/"table_delta66.py"),"previous":digest(arms/'receipt.json'),"rechecks":pin(DEST,["motion.receipt.json","points.receipt.json"]),
         "summary":"上缘按名义列墨高归一，向下为正；墨高收缩为负。历史升档的直接比较批次见比对批次列，不混同于第65批。",
         "tables":{"相邻开合.tsv":save(DEST/"相邻开合.tsv",txt,create),"同号风险.tsv":save(DEST/"同号风险.tsv",txt2,create)}}
    print(save(DEST/"summary.json",encode(status,True)+"\n",create),len(rows)-1,len(flags)-1)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--create",action="store_true")
    run(p.parse_args().create)
