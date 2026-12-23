"""多项文件变化时只按真实取景、同一眼图及实测帧逐项比较，不把差异归给单个文件。"""
import argparse
from collections import Counter
from pathlib import Path
import numpy as np
from line_capture import H, R, U, OUT, HERE, Real, need, digest, read, encode, pin
from wide_sequence import save
from point_transfer import measure, evidence
from motion_edges import FRAMES

def find_guides(c):
    key="motion/faces/joins.json"
    files=[U/"project"/key]
    files.extend(sorted((H/"renderer/eyes").glob("*/joins.json")))
    file=next((p for p in files if p.is_file() and digest(p)==c.runtime[key]),None)
    need(file is not None,"实际配准期版本不可得")
    return read(file)

def pair(source,target,create):
    before=Real(source)
    after=Real(target)
    need(source!=target and before.frames==after.frames==tuple(FRAMES),"不同批号、完整时间序列")
    left,z0=evidence(source);right,z1=evidence(target)
    common=[name for name in before.targets if name in after.targets]
    need(common,"无相交项")
    old=find_guides(before);new=find_guides(after)
    diff={name:[before.runtime.get(name),after.runtime.get(name)] for name in
          sorted(set(before.runtime)|set(after.runtime)) if before.runtime.get(name)!=after.runtime.get(name)}
    count=Counter()
    cases=[]
    for name in common:
        source_match=before.rows[name]==after.rows[name]
        profile_match=before.profiles[name]==after.profiles[name]
        donor_match=before.ref[name]==after.ref[name] and before.lids.get(name)==after.lids.get(name)
        guide_match=old.get(name)==new.get(name)
        sample_match=all({k:v for k,v in before.records[name][f][1]["eyes"].items() if k!="offset"}==
                         {k:v for k,v in after.records[name][f][1]["eyes"].items() if k!="offset"} for f in FRAMES)
        status={"same_catalog":source_match,"same_profile":profile_match,"same_donor":donor_match,
                "same_guides":guide_match,"same_sampling":sample_match}
        item={"id":name,"first":before.targets.index(name)+1,"second":after.targets.index(name)+1,
              "match":status,"eyes":[]}
        if all(status.values()):
            count["aligned"]+=1
            for i,eye in enumerate(before.profiles[name]["facial"]["eyes"]):
                first=left[name,i]
                second=right[name,i]
                need(first["side"]==second["side"],"画面方向")
                rows=[]
                for f in FRAMES:
                    st=before.records[name][f][1]["eyes"]
                    dest=after.records[name][f][1]["eyes"]
                    a=before.array(st);b=after.array(dest)
                    size=np.array(st["scale"])*eye["rect"][2:]
                    anchor=st["anchors"][i]
                    vals=measure(a,b,st["roi"],anchor,size,anchor[1]+size[1]*.5)
                    rows.append(vals)
                    if f in (46,47,48,74,75) and vals[0]:count["open_pixel_change"]+=1
                item["eyes"].append({"eye":i,"side":first["side"],"raw":rows,
                    "early":[w["early"] for w in (first,second)],
                    "centers":[w["zones"]["center"] for w in (first,second)]})
                count["eyes"]+=1
        else:
            count["not_aligned"]+=1
        cases.append(item)
    need(pin(before.batch,before.identity)==before.identity and pin(after.batch,after.identity)==after.identity,
          "采样内容发生变化")
    root=OUT/"lines"/(source+"_"+target+"-delta")
    record=save(root/"overlap.jsonl","".join(encode(q)+"\n" for q in cases),create)
    q={"labels":[source,target],"overlap":common,"counts":dict(count),"frames":FRAMES,
       "earlier_only":[k for k in before.targets if k not in common],"later_only":[k for k in after.targets if k not in common],
       "inputs":[z0,z1],"changed":diff,"output":record,"scripts":pin(HERE,["compare_revisions.py","point_transfer.py"]),
       "shape":["全窗变化像素","本眼通道差至少48","眼内通道差峰值","下缘差至少48","全窗变化框"],
       "scope":"仅在目录、人物配置、闭睫、原配准和逐帧实拍定位均一致时提供直接像素对照。不能据此单独认定各修改的贡献。"}
    print(source,target,save(root/"receipt.json",encode(q,True)+"\n",create),dict(count))
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source");p.add_argument("target")
    p.add_argument("--create",action="store_true")
    a=p.parse_args()
    pair(a.source,a.target,a.create)
