"""绑定完全相同的人物、几何、所选原图和30帧记录，量出渲染改动影响的真实范围。"""
import argparse
import numpy as np
from line_capture import Real, HERE, OUT, H, pin, read, digest, need, encode
from line_pass import D, records
from wide_sequence import save
from motion_edges import FRAMES
from edge_review import verify

BOUND={"motion/faces/portrait.gdshader"}
def evidence(tag):
    d,ids,q,edges,bands=verify(tag)
    m=read(d/"pulse.receipt.json")
    need(m["label"]==tag and pin(HERE,m["scripts"])==m["scripts"] and pin(d,m["inputs"])==m["inputs"] and
       m["detail"]==digest(d/"pulse.jsonl") and m["table"]==digest(d/"连续复看.tsv"),"原测量版本变化")
    return {(row["id"],row["eye"]):row for row in records(d/"pulse.jsonl")},digest(d/"pulse.receipt.json")
def measure(X,Y,roi,a,b,rim):
    # Crops here already share positions, sizes and underlying bytes layout.
    delta=np.abs(X.astype(np.int16)-Y).max(2)
    xs=np.abs(np.arange(delta.shape[1])+roi[0]+.5-a[0])<.48*b[0]
    ys=np.abs(np.arange(delta.shape[0])+roi[1]+.5-a[1])<.72*b[1]
    peak=int(delta[np.ix_(ys,xs)].max(initial=0))
    big=delta>=48
    yy,xx=np.nonzero(big)
    if not len(xx):return [int(np.count_nonzero(delta)),0,peak,0,None]
    limits=[int(xx.min()+roi[0]),int(yy.min()+roi[1]),int(xx.max()+roi[0]),int(yy.max()+roi[1])]
    near=(np.abs(xx+roi[0]+.5-a[0])<.48*b[0])&(np.abs(yy+roi[1]+.5-a[1])<.72*b[1])
    below=near&(yy+roi[1]+.5>=rim-.205*b[1])
    return [int(np.count_nonzero(delta)),int(near.sum()),peak,
            int(below.sum()),limits]
def compare(tags,create):
    need(len(set(tags))==len(tags)>=2,"至少两个不同的同位批次")
    captures=[Real(t) for t in tags]
    base=captures[0]
    maps=[]
    provenance={}
    for c in captures:
        measured,receipt=evidence(c.label)
        maps.append(measured)
        need(c.targets==base.targets and c.frames==base.frames and
            c.identity["landmarks.jsonl"]==base.identity["landmarks.jsonl"],"实际锚点、供图或时相不一致")
        changed={k for k in set(base.runtime)|set(c.runtime) if c.runtime.get(k)!=base.runtime.get(k)}
        need(not changed if c is base else changed==BOUND,"不是同原图、同程序且只改变绘制着色器的对照")
        provenance[c.label]={"evidence":receipt,"runtime":c.identity,"shader":c.runtime[next(iter(BOUND))]}
    output=[]
    for number,k in enumerate(base.targets,1):
        for i,eye in enumerate(base.profiles[k]["facial"]["eyes"]):
            rows=[mp[(k,i)] for mp in maps]
            need(all(r["number"]==number and r["side"]==rows[0]["side"] and
                 r["orig_height"]==rows[0]["orig_height"] for r in rows),"原眼高或编号漂移")
            summary=[]
            for r in rows:
                summary.append({"early":r["early"],"lower":r["zones"]["center"]["low"],
                    "upper":r["zones"]["center"]["high"],"early_weak":r["fixed_probe_pairs"]<29,
                    "corners":{v:r["zones"][v]["low"] for v in ("inner","outer")}})
            pairs=[]
            for previous,after in zip(captures,captures[1:]):
                values=[]
                for tick in FRAMES:
                    state=previous.records[k][tick][1]["eyes"]
                    A=previous.array(state)
                    B=after.array(after.records[k][tick][1]["eyes"])
                    scale=np.asarray(state["scale"])
                    anchor=state["anchors"][i]
                    aperture=scale*eye["rect"][2:]
                    values.append(measure(A,B,state["roi"],anchor,aperture,anchor[1]+aperture[1]*.5))
                    if tick in (46,47,48,74,75):need(values[-1][0]==0,"未眨眼时原脸受改动影响 "+k)
                pairs.append(values)
            output.append({"id":k,"number":number,"eye":i,"side":rows[0]["side"],"height":rows[0]["orig_height"],
                           "individual":summary,"adjacent":pairs})
    need(all(c.identity==pin(c.batch,c.identity) for c in captures),"实拍有变")
    for ix,c in enumerate(captures):
        early=[x for x in output if x["individual"][ix]["early"]]
        provenance[c.label].update({"count_ids":len({x["id"] for x in early}),"count_eyes":len(early)})
    folder=D/("_".join(tags)+"-same")
    path=save(folder/"paired.jsonl","".join(encode(v)+"\n" for v in output),create)
    rows=["序号\t立绘\t画面侧\t原墨高\t"+"\t".join(n+"提前副笔\t"+n+"最大下沿\t"+n+"最大上沿" for n in tags)]
    def fmt(v):
        return "" if v is None else f"{v[0]}→{v[0]+1} {v[1]:+.1%} {v[2]:+.1f}px"
    for q in output:
        fix=[q["number"],q["id"],"左" if q["side"]==0 else "右",q["height"] or ""]
        for s in q["individual"]:
            fix.extend([" ".join(f"{a}/{w}" for a,w in s["early"]),fmt(s["lower"]),fmt(s["upper"])])
        rows.append("\t".join(map(str,fix)))
    tsv=save(folder/"同帧对照.tsv","\ufeff"+"\n".join(rows)+"\n",create)
    report={"labels":tags,"items":len(base.targets),"eyes":len(output),"frames":FRAMES,"inputs":provenance,
      "columns":["全眼窗有变化的像素数","本眼最大通道差不小于48的像素数","本眼峰值","下方子区差不小于48的像素数","全眼窗差不小于48的范围"],
      "comparison":"相邻两批按完整同位记录逐像素比较。眼区范围按本眼宽高的0.96和1.44倍度量。原眼高为同一原画中央有效列中位数。",
      "unaltered_open_frames":[46,47,48,74,75],"table":tsv,"record":path,"script":digest(HERE/"point_transfer.py")}
    print(tags,save(folder/"receipt.json",encode(report,True)+"\n",create),[s["count_ids"] for s in provenance.values()],flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("labels",nargs="+");p.add_argument("--create",action="store_true")
    a=p.parse_args()
    compare(a.labels,a.create)
