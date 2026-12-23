
"""Recheck the original face-region alpha cases as pose evidence only."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json

from compile_inventory import GALLERY,read_js,jsonl,save_jsonl,ORIGINAL_GESTURES

EXPECTED="a5560d2b419ca31c5a57a5675a2d1a59bf0c1af90fd888549ee59963c4b3e523"

def repeatable_proposals(research):
    catalog=read_js(GALLERY/"portrait-expressions.js","PortraitExpressions")["cards"]
    cards={r["index"]:r for r in catalog.values()}
    names={r["index"]:r["native_label_hint"] for r in jsonl(research/"portrait-expression-plan.jsonl")}
    orig={r["index"]:r for r in jsonl(research/"portrait-original-costs.jsonl")}
    evidence=research/"pose-pair-evidence.jsonl"
    assert sha256(evidence.read_bytes()).hexdigest()==EXPECTED
    watched={m["key"]:r["pose_family"] for r in cards.values() for m in r["source_members"] if m["source"]=="OTV"}
    hard=[tuple(watched[f"CHR.cpk::{s}.png"] for s in v[:2]) for v in ORIGINAL_GESTURES]
    possibilities=[]
    for row in jsonl(evidence):
        i,j=row["a"],row["b"]
        left,right=cards[i],cards[j]
        if left["pose_family"]==right["pose_family"] or left["character_code"]!=right["character_code"]:
            continue
        if names[i]!=names[j]:
            continue
        for direction,x,y in (("a_to_b",i,j),("b_to_a",j,i)):
            m=row[direction]
            if m["status"] not in {"head_edit_also_changes_silhouette_or_alpha","head_patch_without_confirmed_face_region"}:
                continue
            v=m.get("visible_rgba_changed_bounds")
            f=m.get("verified_head_region")
            if v is None or f is None:
                continue
            g=orig[y]["native_bbox"]
            h=g[3]-g[1]
            w=g[2]-g[0]
            l,t,r,b=v
            alpha=m["opacity_changed_pixels"]
            if (b<=g[1]+.49*h and t>=g[1]+.055*h and (b-t)<=.27*h
                and m["unchanged_visible_fraction"]>=.91
                and l>=f[0]-.12*w and r<=f[2]+.12*w and t>=f[1]-.07*h and b<=f[3]+.11*h
                and alpha<=max(28,orig[y]["native_support_pixels"]*.004)):
                possibilities.append((x,y,m,alpha,(b-t)/h,(i,j),direction))
                break
    def root(g):
        while g in parent:
            g=parent[g]
        return g
    parent={}
    chosen=[]
    for x,y,m,alpha,extent,positions,direction in sorted(
        possibilities,key=lambda q:(q[3],q[4],-q[2]["unchanged_visible_fraction"],q[0],q[1]),
    ):
        a,b=cards[x],cards[y]
        u,v=root(a["pose_family"]),root(b["pose_family"])
        if u==v or any({root(p),root(q)}=={u,v} for p,q in hard):
            continue
        parent[max(u,v)]=min(u,v)
        def original(c):
            return {k:c["target"][k] for k in ("source","key","name","preview","rgba_sha256")}
        chosen.append({"kind":"merge_pose_groups","left":original(a),"right":original(b),
                       "left_to_right":{"scale":1,"translation":list(m["integer_shift_target"])},
                        "reason":"原画布配准后，可见像素变化仅位于脸，衣装和姿势保持一致。完全透明或微透明处的原像素仍随原版本保留",
                       "not_new_reconstruction_claim":True,
                       "pair_measurement":{"alpha_changed_pixels":alpha,
                                           "affected_face_rect":m["visible_rgba_changed_bounds"],
                                           "rgba_changes_under_alpha_0_to_2":m["rgba_changed_outside_visible_pixels"],
                                           "unchanged_visible_fraction":m["unchanged_visible_fraction"],
                                           "original_face_region":m["verified_head_region"],
                                           "same_unified_source_pose_hint":names[x]},
                       "evidence":[{"path":str(evidence),"record":{"pair":list(positions),"direction":direction},
                                     "sha256":EXPECTED,"reason":"原包像素比对与原位坐标"},
                                   {"path":str(GALLERY),"record":[a["target"]["preview"],b["target"]["preview"]],
                                    "reason":"原图目视核衣装和手势"}]})
    return chosen, len(possibilities)

if __name__=="__main__":
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("research",type=Path)
    parser.add_argument("output",type=Path)
    a=parser.parse_args()
    chosen,budget=repeatable_proposals(a.research)
    save_jsonl(a.output,chosen)
    print(budget,"严格同位置候选，",len(chosen),"跨组非重复关系",flush=True)

