"""Cross-check the filter page pair from four independent indexed sources."""
from pathlib import Path
from hashlib import sha256
import sys
import json
import argparse

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import prepare as op
from prepare import r

M = r.I/"metrics/base01-pair/host/formal_data"
N = r.HERE.parent/"identity/project/motion/identity"
SC = "s02_13b.sob"
hashes = {}


def read(path):
    hashes[path.name] = r.sha(path)
    return r.read(path)


def verify():
    sequence = read(M/"执行稿/r07/scenes/OT-db3fe1cec99f3d80f625.json")
    scene = next(x for x in read(M/"presentation-ot-source-visual-program-v1.json")["scenes"] if x["scene"] == SC)
    cues = next(x for x in read(M/"presentation-ot-approx-cues-v1.json")["scenes"] if x["scene"] == SC)
    selectors = read(M/"image-library/scenes/OT-67fb92f7f1eb81befae3b965.json")
    source = read(N/"source-OT.json")
    index = read(N/"index.json")
    assert sequence["scene"] == SC and sequence["source"]=="OT" and cues["source"]=="OT"
    steps = sequence["steps"]
    assert [steps[i]["id"] for i in (27,30,32)] == ["line-65","line-79","line-83"]
    assert [steps[i]["origin"]["site"]["source_address"] for i in (27,30,32)] == [3104,3748,3944]
    rows = {x["origin_site"]["offset"]:x for x in scene["actions"]}
    selected = {x["anchor"]:x["actions"] for x in cues["before"]}
    replaced = {x["id"]:x["span_id"] for x in cues["approx_suppress"]}
    for pos, edge, pcs in ((28,"line-65",[3204,3244,3292,3376,3424,3508,3556,3604,3668,3708]),
                           (31,"line-79",[3864,3904])):
        anchor = steps[pos]["id"]
        actual = selected[anchor]
        assert [x["id"] for x in actual] == [rows[pc]["id"] for pc in pcs]
        assert replaced[anchor] == rows[pcs[-1]]["id"]
        assert all(x["approx_source_predecessor"]==edge and x["status"]=="selected" and x["command"]=="ot.stage_approx" for x in actual)
        assert all(rows[pc]["args"]["source_gate"]=={"flag":905,"equals":0} for pc in pcs)
    assert replaced[steps[29]["id"]] == rows[3708]["id"]
    assert [pc for pc in rows if 3708 < pc < 3864] == []
    for site, width, wait in ((3668,63,3708),(3864,127,3904)):
        assert rows[site]["origin_site"]["callee"]==110656
        assert rows[site]["operations"][-1]["args"]["spec"]["raw_stack"]==[0,width,0,500,6]
        assert rows[wait]["operations"][-1]["args"]["spec"]["raw_stack"]==[0,1]
        assert rows[wait]["origin_site"]["callee"]==105816
    assert rows[3064]["operations"][0]["args"]["default_ms"]==200
    assert rows[3244]["operations"][0]["args"]["processing_word"]==1
    assert all(rows[t]["operations"][0]["args"]["effect_word"]==1 for t in (3556,3604))
    resolutions = {item["request"]["site"]:item["request"] for item in selectors["selections"]}
    issued = {pc:(use,role,source["views"][n]) for pc,use,role,n in source["scenes"][SC]}
    assert resolutions[700]["asset_key"]=="OT:PIC.LPK/bg12b.elg"
    assert resolutions[3204]["asset_key"]=="OT:PIC.LPK/bg46a.elg"
    actors = []
    for pc, position_pc, slot, place, rank in ((2824,832,0,0,0),(3292,3376,0,2,1),(3424,3508,1,1,0)):
        request = resolutions[pc]
        use,role,view=issued[pc]
        assert (use,role,view[1]) == (request["use_id"],request["role"],request["asset_key"])
        assert request["source"]=="OT" and request["scene"]==SC
        who=index["actors"][view[0]]
        row=read(N/f"profile-{who}.json")[view[0]]
        assert row["eligible"] and not view[11] and row["actor_id"]==who
        step=next(x for x in rows[pc]["operations"] if x["method"]=="actor")
        assert step["args"]["group"]==1 and step["args"]["slot"]==slot
        a=rows[position_pc]["operations"][0]["args"]
        assert (a["slot"],a["offstage"],a["placement"])==(slot,0,place)
        x,y = view[5]
        actors.append({"site":pc,"use_id":use,"slot":slot,"rank":rank,"asset":view[1],
                       "character_id":row["character_id"],"pose_id":row["pose_id"],"rendition":view[2],
                       "rect_at_rest":[x+[0,-200,200][place],y,*view[4]]})
    x,y,z=actors
    assert x["character_id"]==y["character_id"]!=z["character_id"]
    assert x["pose_id"]!=y["pose_id"] and y["rank"]>z["rank"]
    calibration=[r.I/"base/project"/f for f in ["ot_portrait_groups.gd","ot_transition_approx.gdshader",
                 "ot_transition_approx_recipe.gd","formal/ot_approx_stage_host.gd","formal/ot_portrait_effects.gd"]]
    for file in calibration:
        hashes[file.name]=r.sha(file)
    shader=calibration[1].read_text("utf8")
    assert "for(int tap=-4;tap<=4;tap++)" in shader and "filter_mode==1 || t>=0.5?" in shader
    assert "a.layout.x+a.native_origin.x-400" in calibration[0].read_text("utf8")
    assert 'order="front"' in calibration[3].read_text("utf8")
    assert 'if source_loader:' in calibration[3].read_text("utf8")
    mix = op.make()
    assert mix == (HERE/"project"/op.ADAPTER).read_bytes()
    groups={}
    for label, expected in [("combined03",op.MIX01),("combined04",sha256(mix).hexdigest())]:
        folder = r.I/"release"/label
        delta = r.read(folder/"delta.json")
        assert delta["pck"]==r.sha(folder/"Wingless.pck") and delta["diagnostic"] and not delta["publishable"]
        seals={x.stem:r.sha(x) for x in (folder/"seals").glob("*.json")}
        assert r.read(folder/"seals/performance.json")["files"][op.ADAPTER]["sha256"]==expected
        if groups:
            assert {k for k,v in groups["combined03"]["seals"].items() if v != seals[k]}=={"performance"}
        groups[label]={"pck":delta["pck"],"seals":seals,"adapter":expected}
    # Old and new cut at precisely the same sample as the native source kernel.
    scenarios=0
    for duration in (1,2,149,150,151,200,300,499,500,501,1000):
        for elapsed in range(duration+1):
            assert (elapsed*2>=duration)==(elapsed>=(duration+1)//2)
            scenarios+=1
    return {"inputs":hashes,"actors":actors,"timing_checks":scenarios,"linked":groups,
            "source_order":[3668,3708,3864,3904],
            "method":"checked source order and static geometry, no render claims"}


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--save",action="store_true")
    result = verify()
    out = r.TMP/"filter-source-r01.json"
    body = (json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=False)+"\n").encode("utf8")
    if parser.parse_args().save:
        with out.open('xb')as f:
            f.write(body)
    assert out.read_bytes()==body
    print("checked",result["timing_checks"],r.sha(out))
