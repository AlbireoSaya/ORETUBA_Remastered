"""Static eligibility and reuse audit; r09 evidence never counted as mix06 execution."""
from pathlib import Path
import argparse
import json
import sys
from itertools import product

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import prepare as plan
from prepare import r

OUT=r.TMP/"reuse-r01.json"
SEALS={
    "actors":("r04","4c4ec7eddfdaf1be793efbb9273037925bb0d85e383a5972239ec8f6fa70b667"),
    "bridge":("r07","ff00346e56561c854fb51b4f2bdc6175fe4baf8b5d07f501471d65940acc1978"),
    "identity":("r01","ae645ebf5a7bdc4fb1fd4b422748cd61abe5c203b6e7217a54d7e0a100920cd3")}
hashes={}

def fixed(name,member):
    v,digest=SEALS[name]
    root=r.HERE.parent/name
    certificate=root/"seals"/(v+".json")
    assert r.sha(certificate)==digest
    expected=r.read(certificate)["files"][member]["sha256"]
    sources=[root/"project"/member,root/"history"/v/"project"/member,root/"history"/v/member]
    item=next(p for p in sources if p.exists() and r.sha(p)==expected)
    hashes[member]=expected
    return item


def static_check():
    raw=plan.make()
    assert plan.DEST.read_bytes()==raw
    source=raw.decode("utf8")
    original=plan.SOURCE.read_text("utf8")
    direct=plan.EXPERIMENT.read_text("utf8")
    hooks=fixed("actors","motion/actors/hooks.gd").read_text("utf8")
    stage=fixed("actors","formal/presentation_stage.gd").read_text("utf8")
    chapter=fixed("actors","formal/chapter01_visual.gd").read_text("utf8")
    poses=fixed("actors","motion/actors/poses.gd")
    assert r.sha(poses)==r.sha(r.I/"actors/poses01/project/motion/actors/poses.gd")
    bridge=fixed("bridge","motion/bridge.gd").read_text("utf8")
    identity=fixed("identity","motion/identity.gd").read_text("utf8")
    def fn(s,name):
        return s[s.index("func "+name+"("):].split("\nfunc ",1)[0].split("\n#",1)[0].split("\nconst ",1)[0].strip()
    for name in ["begin_source","restore","snapshot","_outside_page","_verify_scope","_pose_context","_prepare_page",
                 "_ordered_layers","_paint_effect_page","_make_effect_page","_apply_event",
                 "_swap_pose","_cut_foreground","_install_pose","_split_foreground","_filter_bodies",
                 "poll_source_wait","dialogue_return","begin_source_wait","reset"]:
        assert fn(source,name)==fn(original,name),name
    for name in ["_layout_direct"]:
        assert fn(direct,name)==fn(source,name)
    for token in ("port.clock.submit(","port.clock.after_draw(","port.clock.draw_sample(","_verify_scope("):
        assert source.count(token)==original.count(token)
    for token in ["stock_context","cut_context","_live_cut","_reading_cut"]:
        assert "func "+token+"(" in bridge
    assert "_fast() and not reading" in bridge and "if cut and not reading:" in bridge
    assert "node == _host._presentation._stage" in bridge
    assert all(x in hooks for x in ["func age(","func publish_rows(","func offer(","func drop("])
    assert "func _update_sprite_clip(" in stage and "func _scaled_rect(" in stage
    assert "PortraitHooks.Pages.previous" in chapter and "data[\"native_size\"] = view[4]" in identity
    assert source.count("MotionBridge.cut_context(stage)")==1
    assert "if pure and not restoring and slots.size() == 1 and entries.is_empty():" in fn(source,"_pose_plan")
    assert all(x in fn(source,"_retain_slot") for x in [
            'recipe.get("kind") != "cross"','"externally_prepared_portrait"', 'stage._paused',
            "_same(context,plan.direct)",'_same_stance(context,a,b)',"stage._background.texture",
            "PoseMode.resolve","_live_geometry(node,a)","node.get_index() <= ordinal",
            "not b.texture is ImageTexture", "node.has_node(PortraitHooks.Pages.HOLD)"])
    assert "if stage._paused:return" in fn(source,"draw")
    assert "_release_direct(true)" in fn(source,"_publish") and "_release_direct(false)" in fn(source,"_clear_render")
    assert "_still_permitted(_direct_slot)" in fn(source,"_switch_direct")
    assert "not sample.final_frame_ready:" in fn(source,"_material_sample")
    assert "_show_pages(held.former,held.incoming,null,recipe,catalog,fallback)" in fn(source,"_material_sample")
    assert '_pose_slots.duplicate()' in fn(source,"_material_sample")
    assert "plan.get(\"direct\")" in fn(source,"_retain_slot")
    assert all(x not in plan.direct_fragment() for x in ["get_image(", ".load(", "SubViewport.new(", "create_from_image(","stage._sprite_nodes[", "stage._sprite_data["])
    return {"mix05":r.sha(plan.SOURCE),"direct09":r.sha(plan.EXPERIMENT),"mix06":r.sha(plan.DEST),
            "new_bytes":len(raw)-plan.SOURCE.stat().st_size,"net_new_lines":len(source.splitlines())-len(original.splitlines())}


def target():
    observed=r.read(r.I/"regression/guard06/duet/result.json")
    assert observed["pin"]=="4b84f64cb8d2d924f2602aa5750fdac2a164332723049b625e2328a1ad2d3fb1"
    recorded=observed["runs"]["direct"]["frames"]
    rendered=r.read(fixed("identity","motion/identity/source-OT.json"))
    cards=r.read(fixed("identity","motion/identity/profile-kaz.json"))
    issued={pc:rendered["views"][n] for pc,_,_,n in rendered["scenes"][r.SCENE]}
    pairs=[]
    for frame,site in [(recorded[0],40940),(recorded[-1],41348)]:
        view=issued[site]
        row=cards[view[0]]
        layer=frame["layers"]["1"]
        assert layer["art"]==view[1].split("/")[-1].split(".")[0]
        assert layer["alpha"]==1 and layer["visible"] and layer["order"]==1
        assert frame["layers"]["0"]["order"]==0 and frame["layers"]["0"]["art"]=="asu08d"
        # Infer uniform scaling from the independently observed old/new height,
        # then verify exact native width, common origin offset and canvas fit.
        factor=layer["rect"][3]/view[4][1]
        assert abs(factor-1.6)<0.00001
        box=[round(v/factor) for v in layer["rect"]]
        assert box[2:]==view[4] and box[0]<800 and box[0]+box[2]>0
        offset=[a-b for a,b in zip(box[:2],view[5])]
        pairs.append({"site":site,"box":box,"anchor":offset,"original_size":view[4],"actual_size":view[2],
                      "id":view[0],"pose":row["pose_id"],"outfit":row["outfit"],"camera":row["camera"]})
    a,b=pairs
    assert a["anchor"]==b["anchor"]==[-200,0] and a["pose"]!=b["pose"]
    assert a["camera"]==b["camera"] and a["outfit"]==b["outfit"]
    return pairs


def model():
    # Logical branch truth table plus independent clock boundary expectations.
    conditions=["pure","ordinary","both_in_view","same_anchor","same_framing","same_outfit","actual_order",
                "same_texture","no_effect","no_hold","not_restore","only_one"]
    grid=[]
    for t in (0,1,149,150,151,299,300,301,337):
        for stage in ("normal","paused","withdrawn","restored","cancel","physical"):
            mode="physical" if stage=="physical" else "release" if stage=="cancel" else "paused" if stage=="paused" else \
                 "native" if stage in ("withdrawn","restored") else "old" if t<150 else "new" if t<300 else "physical"
            grid.append([stage,t,mode])
    return {"all_required":conditions,"clock_examples":grid}


def measured():
    name=r.TMP/"slot-comparison-r01.json"
    assert r.sha(name)=="5061e070d580df0064be148a4a257e05ca70fca4c9864eb815456e7801441d6c"
    pairs=r.read(name)["cases"]
    assert not pairs["r08"]["failed"] and not pairs["r09"]["failed"]
    summary=[]
    for old,new in zip(pairs["r08"]["samples"],pairs["r09"]["samples"]):
        assert (old["viewport_count"],new["viewport_count"])==(2,0)
        assert old["textures"]["max_age_mean_delta_B"]-new["textures"]["max_age_mean_delta_B"]==19705664
        assert old["final_ms"]==old["committed_ms"] and new["final_ms"]==new["committed_ms"]
        summary.append([old["first_us"]["draw"],new["first_us"]["draw"],new["switch_us"],
                        old["publish_us"],new["publish_us"],old["final_ms"],new["final_ms"]])
    return {"samples":summary,"sha256":r.sha(name),"texture_delta_bytes_per_pair":19705664}


if __name__=="__main__":
    args=argparse.ArgumentParser()
    args.add_argument("--save",action="store_true")
    out={"source":static_check(),"target":target(),"reviewed_files":hashes,"versions":SEALS,"expected":model(),"ab":measured(),
         "limit":"Offline guards and prior r08/r09 metrics only. No engine or pixel claims for the integrated adapter."}
    data=(json.dumps(out,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n").encode("utf8")
    if args.parse_args().save:
        with OUT.open("xb") as f:
            f.write(data)
    assert data==OUT.read_bytes()
    print(r.sha(OUT),out["source"],out["target"])
