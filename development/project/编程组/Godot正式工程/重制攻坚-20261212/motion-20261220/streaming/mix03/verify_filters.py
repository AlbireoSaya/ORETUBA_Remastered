"""Read-only OT special-effect audit; never opens media or exports dialogue."""
from pathlib import Path
import argparse
from collections import Counter
import json
import sys

HOME=Path(__file__).resolve().parent
sys.path.insert(0,str(HOME))
import prepare as plan
from prepare import r, ADAPTER

M = r.I/"metrics/base01-pair/host/formal_data"
N = r.HERE.parent/"identity/project/motion/identity"
B = r.I/"base/project"
OPS = r.TMP/"ot-ops-r01.json"
CHECK = {}
POSE = {}
MIX04 = HOME.parent/"mix04/project"/ADAPTER
FILTERS = {1:"wave",2:"mosaic",6:"horizontal"}
OUT = r.TMP/"filter-cases-r01.json"


def read(path):
    CHECK[path.name]=r.sha(path)
    return r.read(path)


def text(path):
    CHECK[path.name]=r.sha(path)
    return path.read_text("utf8")


def keyed(folder,index,scene):
    row,=[x for x in index["scenes"] if x["scene"]==scene and x["source"]=="OT"]
    path = folder/row["file"]
    assert r.sha(path)==row["sha256"]
    return read(path)


def check():
    rows=[x for x in read(OPS)["rows"] if x["kind"] in ("filter","scroll")]
    assert CHECK[OPS.name]=="554013dee7075447bf35c214ac345f980628531f0927fd687b5fcb88bac0dab1"
    assert len(rows)==len({(x["scene"],x["site"]) for x in rows})==17
    scripts=read(M/"执行稿/r07/manifest.json")
    images=read(M/"image-library/index.json")
    sites={x["scene"]:{y["origin_site"]["offset"]:y for y in x["actions"]} for x in read(M/"presentation-ot-source-visual-program-v1.json")["scenes"]}
    cues={x["scene"]:x for x in read(M/"presentation-ot-approx-cues-v1.json")["scenes"]}
    issued=read(N/"source-OT.json")
    index=read(N/"index.json")["actors"]
    counts=Counter()
    details=[]
    for name in sorted({q["scene"] for q in rows}):
        seq=keyed(M/"执行稿/r07",scripts,name)["steps"]
        steps={s["id"]:n for n,s in enumerate(seq)}
        requests={r["request"]["site"]:r["request"] for r in keyed(M/"image-library",images,name)["selections"]}
        calls={pc:(use,role,issued["views"][n]) for pc,use,role,n in issued["scenes"][name]}
        actions=sites[name]
        before={a["id"]:(q["anchor"],a) for q in cues[name]["before"] for a in q["actions"]}
        def at(pc):
            row=actions[pc]
            anchor,a=before[row["id"]]
            assert row["args"].get("source_gate")=={"flag":905,"equals":0}
            assert a["status"]=="selected" and a["command"]=="ot.stage_approx"
            prior=a["approx_source_predecessor"]
            assert steps[prior]<steps[anchor]
            return anchor,prior
        def actor(pc):
            use,role,view=calls[pc]
            req=requests[pc]
            assert (req["source"],req["scene"],req["role"],req["asset_key"],req["use_id"])==("OT",name,role,view[1],use)
            who=index[view[0]]
            if who not in POSE:
                POSE[who]=read(N/("profile-"+who+".json"))
            card=POSE[who][view[0]]
            assert card["actor_id"]==who and card["eligible"] and not view[11]
            op,=[o for o in actions[pc]["operations"] if o["method"]=="actor"]
            z=op["args"]
            return {"site":pc,"use":use,"slot":z["slot"],"group":z["group"],"role":role,"id":view[0],"asset_key":view[1],
                    "rendition":view[2],"size":view[4],"origin":view[5],
                    **{k:card[k] for k in ("actor_id","pose_id","character_id","outfit","camera")}}
        for row in (q for q in rows if q["scene"]==name):
            pc=row["site"]
            anchor,prior=at(pc)
            a,b=(actor(row[key]["site"]) for key in ["old","new"])
            for k,v in (("old",a),("new",b)):
                assert v["id"]==row[k]["id"] and v["pose_id"]==row[k]["pose_id"]
            assert a["actor_id"]==b["actor_id"] and a["character_id"]==b["character_id"]
            assert a["pose_id"]!=b["pose_id"] and a["slot"]==b["slot"]==row["slot"]
            action=actions[pc]
            spec=action["operations"][-1]["args"]["spec"]
            words=spec["raw_stack"]
            assert spec["verified_source_cue"] and spec["backend"]=="approx_realtime"
            assert spec["site"]["offset"]==pc and spec["helper"]==action["origin_site"]["callee"]
            if row["kind"]=="filter":
                assert spec["helper"]==110656 and words[2]==0
                duration=words[3]
                family=FILTERS[words[4]]
                cut=min(150,duration) if words[4]==1 else (duration+1)//2
                assert 0<cut<duration
            else:
                assert name=="s02_03e.sob" and pc==38852 and words==[2,2,300]
                assert actions[38672]["operations"][0]["args"]=={"group":1,"slot":0,"placement":1,"offstage":1}
                assert at(38672)==at(pc) and b["site"]==38532
                family="native_scroll_offstage"
                duration=words[2]
                cut=None
            counts[family]+=1
            details.append({"scene":name,"anchor":anchor,"after":prior,"site":pc,"kind":family,"stack":words,
                            "duration":duration,"deadline_if_verified":cut,"before":a,"after_art":b})
        if name=="s02_03i.sob":
            actors=[actor(pc) for pc in (29064,29244,29424,29868,30220)]
            assert [a["slot"]for a in actors]==[0,2,1,0,0]
            assert [a["actor_id"]for a in actors]==["hiy","kin","eri","hiy","hiy"]
            assert all(at(pc)==at(29572)for pc in (29016,29064,29196,29244,29376,29424,29508,29612))
            assert all(at(pc)==at(30368)for pc in (30092,30140,30172,30220,30304,30408))
            assert [requests[k]["asset_key"] for k in (29016,30140)]==["OT:PIC.LPK/bg47b.elg","OT:PIC.LPK/bg03b.elg"]
            assert actions[30172]["operations"][0]["method"]=="clear_group"
            assert [actions[k]["operations"][0]["args"]["source_text"] for k in (29196,29376)]==["r>2","l<2"]
            assert [actions[k]["operations"][0]["args"]["spec"]["raw_stack"] for k in (29612,30408)]==[[0,1],[0,1]]
            trio={"actors":actors,"entry_fresh_order_from_back":[0,2,1],"after_changed_front_order_from_back":[2,1,0],
                  "after_clear":[0],"conditional":"The original source loader promotes changed bodies only. A retained clean asset stays at its actual old rank. Renderer reads actual z."}
        if name=="s02_05h.sob":
            same=actor(11552)
            earlier=actor(11108)
            assert all(same[k]==earlier[k] for k in ("actor_id","pose_id","character_id","outfit","camera"))
            assert earlier["id"]!=same["id"] and same["pose_id"]=="hiy01i"
            assert all(at(pc)==at(11256) for pc in (11108,11192,11296,11360,11400,11464,11504,11552,11636,11700))
            assert [actions[x]["operations"][0]["args"]["spec"]["raw_stack"] for x in (11296,11400,11504)]==[[0,1]]*3
            assert actions[11700]["operations"][0]["args"]["spec"]["raw_stack"]==[0,200,0,500,2]
            assert actions[10876]["operations"][0]["method"]=="wait_motion"
            negative={"site":11700,"old":earlier,"new":same,"expected":"unchanged source mosaic on a single expression change"}
    assert counts=={"horizontal":11,"wave":2,"mosaic":3,"native_scroll_offstage":1}
    shader=text(B/"ot_transition_approx.gdshader")
    assert "return mix(old_at(uv+vec2(dx,0.0)),new_at(uv+vec2(dx,0.0)),t);" in shader
    assert "return t<0.5?old_at(pos):new_at(pos);" in shader and "for(int tap=-4;tap<=4;tap++)" in shader
    model=text(B/"ot_portrait_groups.gd")
    assert "if offstage==1:x=400-s.x-o.x" in model and "a.layout.x+a.native_origin.x-400" in model
    assert 'order="front"' in text(B/"formal/ot_approx_stage_host.gd")
    assert plan.make()==plan.DEST.read_bytes()
    assert r.sha(MIX04)=="620e13a1188b245f27e68684bb2b6ff6590fedd90a93079a88fe680c43ee972d"
    body=MIX04.read_text("utf8")
    assert body.replace("MotionBridge.cut_context(stage)","MotionBridge.stock_context(stage)")==plan.DEST.read_text("utf8")
    assert all(x in body for x in ['"filter_type") in [1,2,6]', 'if int(recipe.filter_type) != 1:',
                                   'PoseMode.pair(context,x,Vector2i(before.get_size()),y,Vector2i(after.get_size())) != "pose"',
                                   'if slots.is_empty():','_filter_bodies(following,location.scene)','_cut_foreground(use_new)'])
    return {"sources":CHECK,"summary":dict(counts),"cases":details,"mixed":trio,"expression":negative,
            "pins":{"mix02":r.sha(plan.SOURCE),"mix03":r.sha(plan.DEST),"mix04":r.sha(MIX04)},
            "scope":"Static candidate pages, issued source locations, full step selection, actor identity and clock checks. Runtime admission and pixels need separate tests."}


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--save",action="store_true")
    out=check()
    raw=(json.dumps(out,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n").encode("utf8")
    if ap.parse_args().save:
        with OUT.open("xb") as f:
            f.write(raw)
    assert OUT.read_bytes()==raw
    print(out["summary"],r.sha(OUT))
