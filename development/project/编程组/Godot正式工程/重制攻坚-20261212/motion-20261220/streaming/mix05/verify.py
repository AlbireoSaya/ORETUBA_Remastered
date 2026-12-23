"""Fixed source checks plus independent native-rectangle and wait-budget models.

These are offline cases. They do not exercise the Godot runtime, graphics or saves.
"""
from pathlib import Path
import sys
import argparse
import json
from itertools import product
from fractions import Fraction

HOME=Path(__file__).resolve().parent
sys.path.insert(0,str(HOME))
import prepare as task
from prepare import r

M=r.I/"metrics/base01-pair/host/formal_data"
B=r.I/"base/project"
P=r.HERE.parent/"identity/project/motion/identity"
OUT=r.TMP/"presence-r01.json"
PINS={}

def raw(p):
    PINS[p.name]=r.sha(p)
    return r.read(p)


def text(p):
    PINS[p.name]=r.sha(p)
    return p.read_text("utf8")


def sources():
    focus={"s02_15c.sob","s01_12c2.sob","s04_23a.sob"}
    rows={s["scene"]:{a["origin_site"]["offset"]:a for a in s["actions"]} for s in raw(M/"presentation-ot-source-visual-program-v1.json")["scenes"] if s["scene"] in focus}
    cut={s["scene"]:{a["id"]:a for x in s["before"]for a in x["actions"]}for s in raw(M/"presentation-ot-approx-cues-v1.json")["scenes"]if s["scene"]in focus}
    library=raw(M/"image-library/index.json")["scenes"]
    selection={s["scene"]:{a["request"]["site"]:a["request"]for a in raw(M/"image-library"/s["file"])["selections"]}for s in library if s["source"]=="OT" and s["scene"] in focus}
    issued=raw(P/"source-OT.json")
    claims={name:{pc:(use,role,issued["views"][idx])for pc,use,role,idx in issued["scenes"][name]}for name in focus}
    profile={k:raw(P/("profile-"+k+".json")) for k in ("kob","kin")}
    def op(pc,method):
        line=rows[name][pc]
        assert line["args"]["source_gate"]=={"flag":905,"equals":0}
        row=cut[name][line["id"]]
        assert row["command"]=="ot.stage_approx" and row["status"]=="selected"
        return next(o for o in line["operations"] if o["method"]==method)
    def actor(pc,who):
        req=selection[name][pc]
        use,role,view=claims[name][pc]
        assert req["asset_key"]==view[1] and req["site"]==pc and req["use_id"]==use and req["role"]==role
        card=profile[who][view[0]]
        assert not view[11] and card["eligible"] and card["actor_id"]==who
        assert op(pc,"actor")["args"]["slot"]==0
        return {"id":view[0],"pose":card["pose_id"],"key":view[1],"use":use,"site":pc,"origin":view[5],"size":view[4]}
    name="s02_15c.sob"
    old,new=actor(30420,"kin"),actor(29200,"kin")
    assert old["pose"]!=new["pose"] and old["origin"]==new["origin"]==[151,20] and old["size"]==new["size"]==[445,580]
    assert op(29340,"motion")["args"]=={"default_ms":400,"group":0,"slot":0,"source_text":"<4 !r_"}
    assert op(29492,"wait_motion")["args"]["slot"]==0 and op(30380,"copy_front_to_back")
    assert op(30420,"actor")["args"]["group"]==0
    assert op(30552,"motion")["args"]=={"default_ms":0,"group":1,"slot":0,"source_text":"l<2"}
    assert op(30600,"transition")["args"]["spec"]["raw_stack"]==[0,4294967295,300]
    assert op(13320,"transition")["args"]["spec"]["raw_stack"]==[2,0,800]
    assert op(31004,"motion")["args"]["source_text"]=="b r>2"
    assert op(31052,"transition")["args"]["spec"]["raw_stack"]==[0,4294967295,300]
    assert selection[name][29540]["asset_key"]==selection[name][30872]["asset_key"]
    x0=800
    x1=new["origin"][0]-800//4-2*25
    assert x1==-99
    ingress={"scene":name,"site":30600,"old":old,"new":new,"from":[x0,20,445,580],"to":[x1,20,445,580],"recipe":"cross"}
    name="s01_12c2.sob"
    old,new=actor(9900,"kob"),actor(10284,"kob")
    assert old["pose"]!=new["pose"] and old["size"]==[255,500] and new["size"]==[251,500] and new["origin"]==[280,100]
    assert op(10048,"motion")["args"]["source_text"]=="!r"
    assert op(10188,"wait_motion")["args"]["slot"]==0
    assert op(10236,"stage_visual")["args"]["group"]==1
    assert op(10368,"place")["args"]=={"slot":0,"placement":0,"offstage":0,"group":1}
    assert op(10416,"transition")["args"]["spec"]["raw_stack"]==[500,40,500]
    masked={"scene":name,"site":10416,"old":old,"new":new,"from":[800,100,255,500],"to":[280,100,251,500],"recipe":"rule"}
    name="s04_23a.sob"
    before,after=actor(54724,"kob"),actor(55776,"kob")
    assert before["pose"]!=after["pose"]
    filter_layer=op(55308,"actor")
    assert filter_layer["args"]["slot"]==1
    assert filter_layer["bindings"]["CIN_RED2"]["geometry"]["native_size"]==[800,610]
    assert op(55908,"transition")["args"]["spec"]["raw_stack"]==[0,4294967295,200]
    return {"native":[ingress,masked],"preserve_overlay":{"scene":name,"site":55908,"layer":"CIN_RED2","original_order":[0,1],"new_order":[0],"keep_mixed":True},
            "negative":[{"scene":"s02_15c.sob","site":13320,"reason":"native scroll"},{"scene":"s02_15c.sob","site":31052,"reason":"same asset moved"}]}


def implementation():
    assert task.make()==task.DEST.read_bytes()
    src=text(task.DEST)
    assert PINS[task.DEST.name]=="8642cb17cafc1cacba9dacbb7f30a70c8d0a2960f8224ff21abc83397a69e686"
    prev=task.SOURCE.read_text("utf8")
    def fn(s,k):
        return s[s.index("func "+k+"("):].split("\nfunc ",1)[0].split("\n#",1)[0].strip()
    for k in ("snapshot","_target_rect","_verify_scope","_pose_context","_bound_pose","_pose_page","_swap_pose","_filter_bodies","_prepare_page","_compose","_make_effect_page","_paint_effect_page","_split_foreground","_cut_foreground","_mask","draw"):
        assert fn(src,k)==fn(prev,k),k
    assert "return not Rect2i(Vector2i.ZERO,CANVAS).intersects(box)" in fn(src,"_outside_page")
    assert "if opacity == 0.0:" in fn(src,"_outside_page") and "_target_rect(layer,Vector2.ONE,false)" in fn(src,"_outside_page")
    body=fn(src,"_pose_plan")
    assert body.index('!= "pose":')<body.index("if _outside_page(a) or _outside_page(b):")<body.index("entries.append(")<body.index("slots.append(")
    assert "order == _ordered_layers(right)" in body and "and not slots.is_empty()" in body
    assert "if _pose_slots.is_empty():\n\t\t\tdisplayed = phase" in fn(src,"_material_sample")
    assert "if int(ev.owner) == new_owner and receipt.status == " in fn(src,"begin_source")
    assert '.get("entries",[])' in fn(src,"begin_source") and "_entry_slots.clear()" in fn(src,"_clear_render")
    assert 'var native: Array = _entry_slots if ongoing else immediate_entries' in fn(src,"_publish")
    assert 'times[slot] = maxi(POSE_HOLD_MS,_pose_age) if ongoing else POSE_HOLD_MS' in fn(src,"_publish")
    assert "times[slot] = _pose_age" in fn(src,"_publish")
    assert '_pose_plan(recipe,restored.old_frame,restored.new_frame,location,restored.spec,catalog,true)' in fn(src,"restore")
    assert "_show_pages(old_page,new_page,m.image,recipe,catalog,plan)" in fn(src,"restore")
    assert src.count('not plan.get("slots",[]).is_empty()')==4
    assert src.count("MotionBridge.cut_context(stage)")==1 and "_retain_slot(" not in src
    # Independent direct-slot experiment never admits a non-pure mixed plan.
    direct=(task.HOME.parent/"direct/project"/task.ADAPTER).read_text("utf8")
    assert 'not plan.get("pure",false)' in fn(direct,"_retain_slot")
    assert 'not node.scale.is_equal_approx(Vector2.ONE)' in direct
    host=text(B/"formal/ot_approx_stage_host.gd")
    assert "PortraitFX.zoom_rect(" in fn(host,"_layer_dict") and "a.position,a.native_size" in fn(host,"_layer_dict")
    assert 'if transition.is_active():return true' in fn(host,"_sync_pages")
    model=text(B/"ot_motion_model.gd")
    assert '"!r":p=Vector2i(screen.x,o.y)' in model and "int(screen.x/4)" in model and "p.x-=n*25" in model
    assert '"synchronous":default_ms==0' in model
    return True


def presence(layer):
    x,y,w,h,alpha=layer
    if alpha==0:
        return False
    if w<=0 or h<=0:
        return None
    return x<800 and x+w>0 and y<600 and y+h>0


def check_models(original):
    n=0
    for width,height in ((1,1),(445,580),(255,500),(1600,1200)):
        for x,y,a in product((-width-1,-width,1-width,0,799,800,801),
                             (-height-1,-height,1-height,0,599,600,601),(0,1/255,1)):
            expected=bool(a and max(x,0)<min(x+width,800) and max(y,0)<min(y+height,600))
            assert presence((x,y,width,height,a))==expected
            n+=1
    for q in original["native"]:
        assert not presence((*q["from"],1)) and presence((*q["to"],1))
    # A mirrored texture, viewport offset and common screen transform leave
    # the intersection unchanged. Invalid negative raw sizes are not admitted.
    extra=0
    for dx,dy,sx,sy in ((12,10,1,-1),(240,0,-1,1),(83,114,Fraction(9,5),Fraction(-9,5))):
        for x,y,w,h in [(-445,0,445,580),(-444,0,445,580),(800,10,1,1),(799,599,2,2),(-99,0,445,580),(20,600,600,1)]:
            def overlap(a,b,c,d):
                return max(min(a,b),min(c,d))<min(max(a,b),max(c,d))
            visible=overlap(x*sx+dx,(x+w)*sx+dx,dx,800*sx+dx) and overlap(y*sy+dy,(y+h)*sy+dy,dy,600*sy+dy)
            assert visible==presence((x,y,w,h,1))
            extra+=1
    assert presence((800,0,-445,580,1)) is None
    assert not presence((810,20,40,80,1)) and presence((790,-20,80,160,1))
    assert not presence((800,20,445,580,1)) and presence((799,20,445,580,1))
    # Never classify a fully covered but positive-area layer as absent.
    assert presence((10,10,100,150,1)) and presence((0,0,800,610,1))
    checks=[]
    for ms in (0,1,42,149,150,151,200,223,299,300,500):
        for mode in ("direct","restore","immediate"):
            if mode=="immediate" and ms:continue
            for slots in (["0"],["0","1"]):
                # Only slot 0 has an entrance. Slot 1 is a verified body
                # replacement and does not inherit another actor's age.
                state={"age":ms,"slots":slots,"old":[800,20,445,580],"new":[-99,20,445,580]}
                if mode=="restore":state=json.loads(json.dumps(state))
                elapsed=state["age"]
                budget={"0":150 if mode=="immediate" else max(150,elapsed)}
                if len(slots)==2 and mode!="immediate":budget["1"]=elapsed
                assert budget["0"]>=150 and state["age"]==ms
                assert not ("1" in budget and budget["1"]!=ms)
                phase=min(1,ms/300)
                checks.append({"mode":mode,"ms":ms,"slots":slots,"budget":budget,"native_phase":phase,
                               "second_body_if_timed":None if len(slots)<2 or mode=="immediate" else int(ms>=150)})
    return {"edges":n,"mirrors_and_offsets":extra,"budget_models":checks}


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--save",action="store_true")
    metadata=sources()
    assert implementation()
    result={"sources":metadata,"model":check_models(metadata),"sha256":PINS,
            "limits":"Source validation and independent analytic cases only. A real engine and screen pass are separate."}
    data=(json.dumps(result,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n").encode("utf8")
    if ap.parse_args().save:
        with OUT.open("xb")as f:
            f.write(data)
    assert OUT.read_bytes()==data
    print(r.sha(OUT),result["model"]["edges"],result["model"]["mirrors_and_offsets"],len(result["model"]["budget_models"]))
