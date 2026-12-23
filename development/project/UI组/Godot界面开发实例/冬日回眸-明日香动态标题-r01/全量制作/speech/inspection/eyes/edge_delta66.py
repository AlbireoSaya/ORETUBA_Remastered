"""第66批差量与上缘相邻时点检查。保留重叠范围和原始坐标。"""
from pen_delta import *
import hashlib
DEST=STORE/"delta-66"
def source():
    src=R.parent/'renderer/eyes'
    q=src/'blinkwide66-scope.json'
    need(digest(q)=="b3eee0485a9ff88d4cfde8ba1fe0c7dc9cf789ba42d54ba23eff95775a014b00","scope")
    need(digest(R/'blinkwide66'/'result.json')=="05e6bef8040ddc8ad2bf83f6db822f558bd08e352d16fabd14821f8ebe7a2b07","result")
    need(digest(R/"reports/blinkwide66-matrix.json")=="39faceed3768d0bf8f36470df90652184cc3dcab10f19e3fa448e08ba2e8f421","matrix")
    cfg=read(q)
    previous=read(src/'blinkwide66-vs-blinkwide65.json')["before"]
    need(previous['scope']==digest(src/'blinkwide65-scope.json') and previous['matrix']==digest(R/'reports/blinkwide65-matrix.json') and previous["result"]==digest(R/'blinkwide65/result.json'),"65")
    a,b,c=Real('blinkwide64'),Real('blinkwide65'),Real('blinkwide66')
    need(a.targets==b.targets and set(cfg["cheek_contour"])<=set(c.targets) and len(c.targets)==74 and len(cfg["cheek_contour"])==43,"目标集")
    need(all(v["after"]==c.runtime[k]for k,v in cfg["candidate"].items()),"实测文件")
    need(all(a.runtime[k]==b.runtime[k]==c.runtime[k]for k in ("motion/asset_map.json","motion/portraits/index.json")),"原件映射")
    return a,b,c,cfg
def measure(create):
    a,b,c,cfg=source()
    history=read(ROOT64/"receipt.json")
    need(digest(ROOT64/"delta.jsonl")==history["data"],"前次量化")
    prior={(q["id"],e["eye"]):e["motion"][1]for q in records(ROOT64/"delta.jsonl")for e in q["eyes"]if e.get("motion")}
    out=[]
    with Native(c)as arc:
        for k in c.targets:
            if k not in a.targets:continue
            cycles=[paired(a,b,k),paired(b,c,k)]
            r={"id":k,"number":c.targets.index(k)+1,"eyes":[],"delta":cycles}
            out.append(r)
            for i in range(len(c.profiles[k]["facial"]["eyes"])):
                if not any(cycles)and (k,i)not in prior:continue
                base=prior.get((k,i))or record_edges(a,arc,k,i)
                mid=record_edges(b,arc,k,i)if cycles[0]else base
                now=record_edges(c,arc,k,i)if cycles[1]else mid
                r["eyes"].append({"side":face_side(c,k,i),"eye":i,"sequence":[base,mid,now]})
    flag={"scope":digest(R.parent/'renderer/eyes/blinkwide66-scope.json'),"prior":digest(ROOT64/"receipt.json"),
          "matrices":{p.label:digest(R/'reports'/(p.label+'-matrix.json'))for p in [a,b,c]},
          "scripts":pin(HERE,["edge_delta66.py","pen_delta.py","motion_edges.py","line_capture.py"]),
          "count":len(out),"tracked":sum(len(r["eyes"])for r in out),"order":[64,65,66],
          "data":save(DEST/'motion.jsonl',stream(out),create)}
    print(save(DEST/'motion.receipt.json',encode(flag,True)+"\n",create),flag['count'],flag['tracked'])
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--create",action="store_true")
    measure(p.parse_args().create)
