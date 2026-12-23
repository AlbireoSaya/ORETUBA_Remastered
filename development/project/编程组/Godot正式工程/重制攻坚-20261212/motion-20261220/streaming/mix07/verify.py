"""Offline only. The predicate runs with test doubles, not a Godot renderer."""
from pathlib import Path
import argparse, importlib.util, json, re, sys
from types import SimpleNamespace as NS

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import prepare as plan
from prepare import r
OUT=r.TMP/"settled-r01.json"
META=r.I/"metrics/base01-pair/host/formal_data"
pins={"adapter":plan.MIX06}
def pinned(p,digest):
    assert r.sha(p)==digest,p
    pins[p.name]=digest
    return p

# Reuse the signed dependencies and the two measured rectangles, never the old model.
prior=pinned(HERE.parent/"mix06/verify.py","135c6301b4b27633a04059dcc0796484ea81ce7a1b15afe0ee03d91cb636ff57")
spec=importlib.util.spec_from_file_location("prior_evidence",prior)
old=importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)

def programs():
    records=r.read(pinned(r.TMP/"ot-ops-r01.json","554013dee7075447bf35c214ac345f980628531f0927fd687b5fcb88bac0dab1"))["rows"]
    scenes=r.read(pinned(META/"presentation-ot-source-visual-program-v1.json","7bd4981b1fd952355b88da18082896ec9ce41e63d225d1953f1bb76df5892060"))["scenes"]
    cues=r.read(pinned(META/"presentation-ot-approx-cues-v1.json","918e9901f856c9762a7ecebb8a9933e36818e47ee813bac7b6cd51c2c9a3c9e7"))["scenes"]
    proofs=[]
    for scene,sites,lines in [
        ("s01_08d0.sob",[10676,10840,11004],[233,237,241]),
        ("s03_14e.sob",[18544,18708,18872],[416,420,424]),
        ("s01_02b.sob",[2964,3128],[])]:
        swaps=[next(v for v in records if v["scene"]==scene and v["site"]==pc) for pc in sites[-2:]]
        a,b=swaps
        assert a["old"]["id"]==b["new"]["id"] and a["new"]["id"]==b["old"]["id"]
        ids=[a["old"]["id"],a["new"]["id"],b["new"]["id"]]
        for swap in swaps:
            assert swap["helper"]==115772 and swap["slot"]==0 and swap["kind"]=="cross"
            assert swap["old"]["pose_id"]!=swap["new"]["pose_id"] and swap["same_camera"] and swap["same_outfit"]
            assert swap["programs"]==(["source-visual"] if lines else ["whole-owner"])
        if lines:
            actions=next(s["actions"] for s in scenes if s["scene"]==scene)
            subset=[x for x in actions if sites[0]<=x["origin_site"]["offset"]<=sites[-1]]
            assert [x["origin_site"]["offset"] for x in subset]==sites
            selected=next(s["before"] for s in cues if s["scene"]==scene)
            for step,name,line,pc in zip(subset,ids,lines,sites):
                assert step["args"]["source_gate"]=={"flag":905,"equals":0}
                ops=step["operations"]
                assert [op["method"] for op in ops]==["copy_front_to_back","actor","transition"]
                assert ops[1]["args"]["slot"]==0
                transition=ops[2]["args"]["spec"]
                assert transition["helper"]==115772 and transition["raw_stack"][4]["literal"].lower()==name.split(":")[1]
                marks=[z for part in selected for z in part["actions"] if z["id"].endswith(":"+str(pc))]
                assert [(x["approx_source_predecessor"],x["status"]) for x in marks]==[("line-"+str(line),"selected")]
        proofs.append(dict(scene=scene,sites=sites,ids=ids,lines=lines,program=a["programs"]))
    return proofs

def fn(s,k):
    return s[s.index("func "+k+"("):].split("\nfunc ",1)[0].split("\n#",1)[0].strip()

def order(fn,*needles):
    i=0
    for piece in needles:
        i=fn.index(piece,i)+len(piece)

def checks(source):
    initial=plan.SOURCE.read_text("utf8")
    names=lambda s:set(re.findall(r"^func (\w+)\(",s,re.M))
    assert names(source)-names(initial)=={"_settled_surface"}
    changed=sorted(k for k in names(initial) if fn(initial,k)!=fn(source,k))
    assert changed==["_retain_slot","_switch_direct"],changed
    order(fn(source,"_retain_slot"),"for i: int in range(1,former.entries.size())","PoseMode.resolve(","if not _settled_surface(node,a,view):\n\t\t\treturn false","retained.append(","if a.slot != slot:",'proposal["retained"] = retained',"_direct_slot = proposal","overlay.hide()")
    order(fn(source,"_switch_direct"),"if not _still_permitted","for item: Dictionary in _direct_slot.retained","not _settled_surface(item.node,item.entry,item.view):\n\t\t\treturn","PortraitHooks.Pages.previous","stage._texture_node","PortraitHooks.drop","old.hide()","PortraitHooks.publish_rows")
    order(fn(source,"_material_sample"),"not sample.final_frame_ready:","_switch_direct()","if not _pose_new:",'var fallback := {"slots":_pose_slots.duplicate()',"_show_pages(held.former,held.incoming,null,recipe,catalog,fallback)","return _material_sample(sample,catalog)")
    order(fn(source,"_publish"),"_release_direct(true)","times[slot] = _pose_age","stage.set_meta(PUBLISH_AGE,times)","chapter._install")
    order(fn(source,"_release_direct"),"_direct_slot = {}","if not is_instance_valid(held.temporary):","PortraitHooks.drop(node,commit)","node.queue_free()","old.show()","if not commit","_still_permitted(held)","PortraitHooks.offer")
    assert "_release_direct(false)" in fn(source,"_clear_render") and "if stage._paused:return" in fn(source,"draw")
    actor=lambda name:old.fixed("actors",name).read_text("utf8")
    slot=actor("motion/actors/slot.gd")
    for text in ["const WAIT := 0.150","const EPS := 1.0e-9","_next != null or _prior != null",
                 "_failure.is_empty() and _shown != null and _rig != null","_wait = minf(remaining,WAIT-elapsed)"]:
        assert text in slot,text
    assert "source_size == original.get_size()" in actor("motion/actors/drawing.gd")
    assert 'fresh.set_meta(&"_story_service",weakref(self))' in actor("motion/actors.gd")
    assert 'const CHILD := ^"MotionPortrait"' in actor("motion/actors/hooks.gd")
    assert "func _remaining_motion(" in actor("formal/presentation_stage.gd")
    old.fixed("bridge","motion/bridge.gd")
    return changed

class Item(dict):
    __getattr__=dict.__getitem__
    def is_empty(self): return not self
class Weak:
    def __init__(self,value): self.value=value
    def get_ref(self): return self.value
class Shader: pass

# Translate precisely the one new, read-only guard. No scene, stage, owner,
# service or external data is executed. This cannot validate engine timing.
def gate(source,stage):
    assert fn(source,"_settled_surface")==fn(plan.GUARD,"_settled_surface")
    part=fn(plan.GUARD,"_settled_surface").split("\n",1)[1]
    part=re.sub(r"var (\w+): (Variant|Script) = ",r"\1 = ",part)
    part=part.replace(" as Script","").replace('&"','"').replace(" null"," None").replace("return false","return False")
    part=re.sub(r'not ([a-z_.]+(?:\("\w+"\))?) is (WeakRef|Dictionary|ShaderMaterial)',r'not isinstance(\1,\2)',part)
    assert " is " not in part,part
    hooks=NS(META="link",CHILD="MotionPortrait",Pages=NS(HOLD="hold",ECHO="echo"))
    scope=dict(__builtins__={},stage=stage,PortraitHooks=hooks,Dictionary=dict,WeakRef=Weak,ShaderMaterial=Shader,
               Vector2=NS(ONE=1),isinstance=isinstance,is_instance_valid=lambda x:x is not None,
               is_equal_approx=lambda a,b:a==b,is_zero_approx=lambda a:a==0,_live_geometry=lambda n,i:n.geometry)
    exec("def guard(node,item,view):\n"+part,scope)
    prefix=fn(source,"_switch_direct").split("\n",1)[1].split("\tvar slot: String",1)[0]
    prefix=prefix.replace(" null"," None").replace("for item: Dictionary in","for item in")
    scope.update(_settled_surface=scope["guard"],_still_permitted=lambda held:held.permitted)
    exec("def switch(_direct_slot):\n"+prefix+"\treturn True",scope)
    return scope["guard"],scope["switch"]

def test(source):
    stage=NS(_layers=object(),_sprite_nodes={},motion=set(),_canvas_clip_shader=object())
    stage._remaining_motion=lambda k:Item(active=True) if k in stage.motion else Item()
    guard,switch=gate(source,stage)
    def make(k,defect):
        texture=object()
        view=Item(id=k)
        item=NS(slot=k,texture=texture)
        link=Item(kind="stage",key=k,texture=Weak(texture),owner=Weak(stage))
        idle=lambda:False
        ready=lambda:True
        static=defect in ("static","hold","echo","transparent","no_link")
        n=NS(is_queued_for_deletion=idle,is_visible_in_tree=ready,get_parent=lambda:stage._layers,
             texture=texture,geometry=True,modulate=NS(a=1),self_modulate=NS(a=int(static)),rotation=0,
             scale=NS(is_equal_approx=lambda x:x==1),has_node=lambda name:name==defect,material=None,
             get_meta=lambda name,default:link)
        stage._sprite_nodes[k]=n
        n.is_inside_tree=ready
        n.get_index=lambda:int(k=="other")
        stage.motion.discard(k)
        shown=NS(id=k,source=texture,get_parent=lambda:live,is_queued_for_deletion=idle,same_view=lambda v,t:True)
        live=NS(get_script=lambda:NS(resource_path="res://motion/actors/slot.gd"),is_queued_for_deletion=idle,
                is_visible_in_tree=ready,modulate=NS(a=1),self_modulate=NS(a=1),has_meta=lambda key:True,
                get_meta=lambda key:Weak(object()),pending=idle,is_ready_to_draw=ready,label=lambda:k,
                requested=lambda:k,_shown=shown,_hold_id=0,_frame_rect=NS(has_area=ready))
        n.get_node_or_null=lambda path:None if static else live
        if defect=="next": live.pending=ready; live.label=lambda:"old"; shown.id="old"; shown.source=object()
        if defect=="prior": live.pending=ready
        if defect=="unready": live.is_ready_to_draw=idle
        if defect=="held": live._hold_id=1
        if defect=="frame": live._frame_rect.has_area=idle
        if defect=="label": live.label=lambda:"unrelated"
        if defect=="requested": live.requested=lambda:"unrelated"
        if defect=="drawing": shown.source=object()
        if defect=="identity": shown.id="unrelated"
        if defect=="placement": shown.same_view=lambda v,t:False
        if defect=="missing": live._shown=None
        if defect=="retired": shown.is_queued_for_deletion=ready
        if defect=="parent": n.texture=object()
        if defect=="owner": link.owner=Weak(None)
        if defect=="link": link.texture=Weak(object())
        if defect=="no_link": link.clear()
        if defect=="service": live.get_meta=lambda k:Weak(None)
        if defect=="disabled": live.has_meta=lambda k:False
        if defect=="not_visible": live.is_visible_in_tree=idle
        if defect=="transparent": n.self_modulate.a=0
        if defect=="double": n.self_modulate.a=1
        if defect=="faded": live.modulate.a=0.6
        if defect=="motion": stage.motion.add(k)
        if defect=="rotated": n.rotation=0.1
        if defect=="shift": n.geometry=False
        return (n,item,view)
    def check(role,defect):
        pair=[make(k,defect if k==role else "stable") for k in ("target","other")]
        return all(guard(*args) for args in pair)
    defects="next prior unready held frame label requested drawing identity placement missing retired parent owner link no_link service disabled not_visible transparent double faded motion rotated shift hold echo".split()
    for role in ("target","other"):
        for accept in ("static","stable"): assert check(role,accept)
        for defect in defects: assert not check(role,defect),(role,defect)
    # Invoke the source's pre-mutation handoff prefix a second time after
    # entry, including revoked, disposed and previously committed transfers.
    cases={}
    for mode in ["unchanged","revoked","cancelled","committed","detached","reordered","companion_pending","target_pending","expression"]:
        first=make("target","stable")
        second=make("other","stable")
        assert guard(*first) and guard(*second)
        rows=[NS(node=n,entry=i,view=v,ordinal=n.get_index()) for n,i,v in (first,second)]
        held=Item(old=first[0],temporary=None,retained=rows,permitted=True)
        if mode=="revoked": held["permitted"]=False
        if mode=="cancelled": held.clear()
        if mode=="committed": held["temporary"]=object()
        if mode=="detached": second[0].is_inside_tree=lambda:False
        if mode=="reordered": second[0].get_index=lambda:0
        if mode=="companion_pending": second[0].get_node_or_null(None).pending=lambda:True
        if mode=="target_pending": first[0].get_node_or_null(None).pending=lambda:True
        if mode=="expression": second[0].get_node_or_null(None).pending=lambda:True
        cases[mode]=bool(switch(held))
        assert cases[mode]==(mode=="unchanged")
    # For these exact cross-pose pairs the committed item differs from _shown.
    # Use actual pending predicate for every grid point, independently of time oracle.
    refused=0
    n,item,view=make("target","stable")
    live=n.get_node_or_null(None)
    live.pending=lambda:remaining>1e-9
    for age in range(301):
        debt=max(0.0,0.150-age*0.001)
        for advance in range(151):
            remaining=max(0.0,debt-advance*0.001)
            accepted=guard(n,item,view)
            assert accepted==(age+advance>=150)
            refused+=int(not accepted)
    assert refused==11325
    modes={}
    for age in [0,70,149,150,151,300]:
        decisions={}
        for key in ["target","other"]:
            decisions[key]={}
            for label,wait in [("animated","next"),("original","hold")]:
                ok=check(key,wait if age<150 else ("stable" if label=="animated" else "static"))
                assert ok==(age>=150)
                decisions[key][label]="direct_allowed" if ok else "native_pages"
        modes[age]=dict(debt_ms=max(0,150-age),reentry=decisions)
    return dict(defects_per_role=defects,roles=["target","other"],grid=301*151,declined=refused,boundary=modes,can_switch=cases)

def main(save):
    raw=plan.make()
    assert raw==plan.DEST.read_bytes()
    s=raw.decode("utf8")
    pinned(HERE.parent.parent/"reviews/performance-mix06.md","f67afbd63f178bbc6d184a3c9ab4196ea8a8c75ac489ffd6e0bc72b2f0dac77b")
    evidence=dict(changed=checks(s),programs=programs(),control=old.target(),guards=test(s),
        adapter=r.sha(plan.DEST),size=len(raw),inputs=pins,dependencies=old.hashes,
        scope="mix07 offline source, test doubles and clock model. No engine, played frames, audio or speed claim.")
    encoded=(json.dumps(evidence,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode("utf8")
    if save:
        with OUT.open("xb") as f: f.write(encoded)
    if OUT.exists():
        assert OUT.read_bytes()==encoded
        print(OUT.name,r.sha(OUT))
    print(plan.ADAPTER,len(raw),evidence["adapter"],evidence["guards"]["declined"],"refused")
if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--save",action="store_true")
    main(ap.parse_args().save)
