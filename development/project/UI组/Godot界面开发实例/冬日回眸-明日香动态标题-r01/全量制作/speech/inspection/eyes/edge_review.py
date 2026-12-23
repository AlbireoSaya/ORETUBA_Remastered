"""连续实测的名字、上/下沿、同帧副笔与两侧线索回查。"""
import argparse
from collections import Counter
from audit import H, OUT, digest, encode, need, read
from line_pass import confirm, records, D
from line_capture import HERE
from wide_sequence import pin, save
from motion_edges import FRAMES

ANCHORED=[49,50,51,69,70,71]
def verify(tag):
    a=D/tag
    identity,launch,summary=confirm(tag)
    points=read(a/"edges.receipt.json")
    bands=read(a/"bands.receipt.json")
    need(points["actual"]==summary["release_sha"] and points["frames"]==bands["frames"]==FRAMES,"上下沿标签")
    need(pin(a,points["outputs"])==points["outputs"] and pin(HERE,points["scripts"])==points["scripts"],"上下沿输入")
    need(bands["label"]==tag and bands["basis"]==digest(a/"edges.receipt.json") and
         bands["record"]==digest(a/"edge_bands.jsonl") and bands["script"]==digest(HERE/"motion_bands.py"),"左右测线版本")
    return a,identity,summary,points,bands
def row_by_eye(folder,ids):
    for base,pair,edge,wing in zip(ids,*(records(folder/x) for x in
                   ["pairs.jsonl","motion_edges.jsonl","edge_bands.jsonl"]),strict=True):
        need(all((z["number"],z["id"])==(base["number"],base["id"]) for z in (pair,edge,wing)),"图号错位")
        for p,e,w in zip(pair["eyes"],edge["eyes"],wing["eyes"],strict=True):
            need(e["eye"]==w["eye"]==p["eye"] and p["side"]==e["side"]==w["side"],"单眼错位")
            need(len(e["steps"])==29 and all(len(j["steps"])==29 for j in w["traces"].values()),"步数")
            yield base,p,e,w
def candidates(pair,kind,scope):
    # widths are to a tenth of a physical pixel. Convert to the same
    # eye-width fraction by using the recorded shared sampling pitch.
    s=pair["stats"][kind]
    peak=s["peak"]
    if not peak:return []
    ratio=peak["width_fraction"]/peak["length"]
    seq=[]
    for frame,width in zip(FRAMES,s["width"],strict=True):
        px=width/10
        if frame in scope and ((px>=6 and px*ratio>=.15) or (px>=12 and px*ratio>=.05)):
            seq.append([frame,px])
    return seq
def pick(table,name):
    ix=2 if name=="lower" else 1
    steps=[(j+46,row[ix+2],row[ix],row[0]) for j,row in enumerate(table) if row is not None]
    return max(steps,key=lambda v:abs(v[1]),default=None)
def analyze(tag,create):
    folder,ids,summary,edges,bands=verify(tag)
    trace=[]
    for b,p,e,w in row_by_eye(folder,ids):
        spans={}
        for kind in ("new_lower","old_lower","extra_while_shut"):
            spans[kind]=candidates(p,kind,FRAMES)
        motion={}
        for key,t in w["traces"].items():
            motion[key]={"measured":t["measured"],"low":pick(t["steps"],"lower"),
                    "high":pick(t["steps"],"upper"),
                    "one_frame":[[ev["from"],ev["edge"],ev["step"],ev["px"]] for ev in t["focus"]
                                  if ev["reverse"] and ev["sign_share"]>=.6],
                    "sudden":[[ev["from"],ev["edge"],ev["step"],ev["px"]] for ev in t["focus"]
                              if ev["isolated"] and ev["sign_share"]>=.6]}
        core=motion["center"]
        trace.append({"id":b["id"],"number":b["number"],"eye":p["eye"],"side":p["side"],"moving":b["moving"],
                      "orig_height":e["original_height"],"strength":e["support"],"fixed_probe_pairs":e["available_steps"],
                      "extended_same_source":w["source_height_matches"],"peaks":e["peaks"],"zones":motion,"pairs":spans,
                      "early":[v for v in spans["new_lower"] if v[0] in ANCHORED]})
    need(len(trace)==bands["eyes"]==edges["eyes"],"测线眼数")
    need(sum(r["zones"]["center"]["measured"] for r in trace)==bands["observed"]["center"],"中央列组")
    early=[r for r in trace if r["early"]]
    early_ids=sorted({r["id"] for r in early})
    other=sorted({r["id"] for r in trace if r["pairs"]["new_lower"]})
    need(set(early_ids)<=set(other),"前后段")
    text=["序号\t立绘\t方向\t原墨高度\t中央29步可测\t开合两端新增下笔(帧/像素)\t全段新增下笔(帧/像素)\t上缘最大变化\t下缘最大变化\t眼角内侧下缘最大变化\t眼角外侧下缘最大变化\t需回查"]
    def txt(values):return " ".join(f"{t}/{px:.1f}" for t,px in values)
    def show(p):return "" if not p else f"{p[0]}→{p[0]+1} {p[2]:+.1f}px {p[1]:+.1%}"
    for r in trace:
        part=r["zones"]
        note=[]
        if r["early"]:note.append("起止叠笔候选")
        if not r["extended_same_source"]:note.append("原列不同")
        if r["fixed_probe_pairs"]<29:note.append("窄框缺列")
        if part["center"]["measured"]<29:note.append("补测仍有缺列")
        if any(v["measured"]<29 for key,v in part.items() if key!="center"):note.append("角区缺列")
        if any(v["one_frame"] for v in part.values()):note.append("短反向")
        if any(v["sudden"] for v in part.values()):note.append("相邻步骤变")
        text.append("\t".join(map(str,(r["number"],r["id"],"左" if r["side"]==0 else "右",
                    r["orig_height"] or "",part["center"]["measured"],txt(r["early"]),txt(r["pairs"]["new_lower"]),
                    show(part["center"]["high"]),show(part["center"]["low"]),show(part["inner"]["low"]),
                    show(part["outer"]["low"]),"、".join(note)))))
    report={"label":tag,"items":len(ids),"eyes":len(trace),"frames":FRAMES,"starts_and_ends":ANCHORED,
            "early_eyes":len(early),"early_ids":early_ids,"all_new_lower_ids":other,"upper":edges["marked"]["upper"],
            "lower":edges["marked"]["lower"],"available":bands["observed"],"possible":bands["opportunities_per_band"],
            "mismatch":bands["source_discrepancy"],"narrow_weak":edges["weak"],"extended_weak":bands["weak"],
            "inputs":pin(folder,["receipt.json","pairs.receipt.json","compare.receipt.json","edges.receipt.json","bands.receipt.json"]),
            "scripts":pin(HERE,["line_pass.py","edge_review.py"]),
            "scope":"按原图各列墨高的相邻步中位。表中画面方向为单眼方向。时相和叠笔是独立读数，不能以其中任一作为画面质量结论。"}
    report["detail"]=save(folder/"pulse.jsonl","".join(encode(r)+"\n" for r in trace),create)
    report["table"]=save(folder/"连续复看.tsv","\ufeff"+"\n".join(text)+"\n",create)
    print(tag,save(folder/"pulse.receipt.json",encode(report,True)+"\n",create),len(early_ids),len(early),len(report["lower"]),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("tags",nargs="+")
    p.add_argument("--create",action="store_true")
    v=p.parse_args()
    for t in v.tags:analyze(t,v.create)
