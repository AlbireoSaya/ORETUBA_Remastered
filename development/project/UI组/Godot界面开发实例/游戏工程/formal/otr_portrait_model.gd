extends RefCounted
## OTR native bank/actor lifecycle reference. Page indices are PHYSICAL owner
## identities supplied by the central Stage: this component never swaps pages.
## Pixel interpolation is a reference approximation; unproved expressions fail closed.
const NativeMotion=preload("res://formal/otr_native_motion.gd")
const KIND_COUNT={0:6,1:3,2:3}
var pages:Array=[{},{}]
var next_visual:int=1
var next_image:int=1

func _init()->void:
 for p in range(2):
  for kind in KIND_COUNT:
   for slot in range(KIND_COUNT[kind]):
    pages[p][_key(kind,slot)]=_blank(slot)
func _key(kind:int,slot:int)->String:return "%d:%d"%[kind,slot]
func _valid(page:int,kind:int,slot:int)->bool:
 return page in [0,1] and KIND_COUNT.has(kind) and slot>=0 and slot<int(KIND_COUNT[kind])
func _bad(reason:String)->Dictionary:return {"ok":false,"reason":reason}
func _ok(status:String)->Dictionary:return {"ok":true,"status":status}
func _blank(rank:int)->Dictionary:
 return {"asset":{},"path":"","layout":Vector2i(400,600),"origin":Vector2i.ZERO,"size":Vector2i.ZERO,"position":Vector2i.ZERO,"alpha":255,"rank":rank,"effect_word":0,"visual_id":0,"image_id":0,"task":{},"motion_valid":false,"motion_period":0,"motion_path":""}
func _slot(p:int,k:int,s:int)->Dictionary:return pages[p][_key(k,s)]
func slot_state(p:int,k:int,s:int)->Dictionary:return _slot(p,k,s).duplicate(true) if _valid(p,k,s) else {}
func _geo(asset:Dictionary)->Dictionary:
 var g:Dictionary=asset.get("geometry",{})
 var a:Variant=g.get("native_origin");var b:Variant=g.get("native_size")
 if not a is Array or not b is Array or a.size()!=2 or b.size()!=2:return {}
 var origin:=Vector2i(int(a[0]),int(a[1]));var size:=Vector2i(int(b[0]),int(b[1]))
 if size.x<=0 or size.y<=0:return {}
 var anchor:Dictionary=g.get("native_bindings",{}).get("anchor",{})
 if int(anchor.get("x",2147483647))!=origin.x or int(anchor.get("y",2147483647))!=origin.y:return {}
 return {"origin":origin,"size":size,"offset":Vector2i(400,600)-origin}
func _pos(a:Dictionary)->Vector2i:return a.layout-Vector2i(400,600)+a.origin
func _place_visual(a:Dictionary,p:Vector2i)->void:
 a.position=p;a.layout=p+Vector2i(400,600)-a.origin
func can_load(page:int,slot:int,kind:int,asset:Dictionary,path:String,placement:int,effect_word:int,source_position_preset:=false)->Dictionary:
 if not _valid(page,kind,slot):return _bad("otr_selector_invalid")
 if path.is_empty():return _ok("empty_path_clear")
 if placement not in [-1,0] and not (placement in [1,2] and source_position_preset):return _bad("otr_source_placement_mode_unproved")
 if _geo(asset).is_empty() or asset.get("asset_key","")=="":return _bad("otr_original_anchor_missing")
 if effect_word not in [0,5,6]:return _bad("otr_source_tone_unproved")
 return _ok("load_preflight")
func load_actor(page:int,slot:int,kind:int,asset:Dictionary,path:String,placement:int,effect_word:int=0,source_position_preset:=false)->Dictionary:
 var pre=can_load(page,slot,kind,asset,path,placement,effect_word,source_position_preset)
 if not pre.ok:return pre
 var a:=_slot(page,kind,slot)
 if path.is_empty():return clear_actor(page,slot,kind)
 var g:=_geo(asset)
 # Replacements preserve logical object anchor, not old bitmap top-left.
 var new_slot:bool=a.visual_id==0
 var old_layout:Vector2i=a.layout if not new_slot else Vector2i(400,600)
 var preset_layout:=Vector2i(400 if placement<1 else 200 if placement==1 else 600,600)
 finish_motion(page,slot,kind)
 if a.visual_id!=0 and a.path==path and a.asset.get("files")==asset.get("files") and a.asset.get("geometry")==asset.get("geometry") and a.effect_word==effect_word:
  if placement>=0:a.layout=preset_layout;a.position=_pos(a)
  return _ok("source_same_image_retained")
 a.path=path;a.asset=asset.duplicate(true);a.origin=g.origin;a.size=g.size
 a.layout=preset_layout if placement>=0 else old_layout
 a.position=_pos(a);a.alpha=255;a.effect_word=effect_word
 a.visual_id=next_visual;next_visual+=1;a.image_id=next_image;next_image+=1
 # Reviewed R 02_03E sequential op73 insertions put the newer slot ahead.
 if new_slot:raise_actor(page,slot,kind)
 return _ok("source_actor_bound")
func clear_actor(page:int,slot:int,kind:int)->Dictionary:
 if not _valid(page,kind,slot):return _bad("otr_selector_invalid")
 var a:=_slot(page,kind,slot)
 finish_motion(page,slot,kind)
 var d:=_blank(a.rank);d.motion_period=a.motion_period;d.motion_path=a.motion_path
 pages[page][_key(kind,slot)]=d
 return _ok("source_actor_cleared")
func clear_bank(page:int,kind:int=-1)->Dictionary:
 if page not in [0,1] or (kind!=-1 and not KIND_COUNT.has(kind)):return _bad("otr_selector_invalid")
 for k in KIND_COUNT:
  if kind!=-1 and k!=kind:continue
  for s in range(KIND_COUNT[k]):clear_actor(page,s,k)
 return _ok("source_bank_cleared")
func copy_page(src:int,dst:int)->Dictionary:
 if src not in [0,1] or dst not in [0,1] or src==dst:return _bad("otr_page_copy_invalid")
 # Old motion across native copy is not independently proven general. Fail
 # before mutation; central may use selected source-specific termination.
 for p in [src,dst]:
  for a in pages[p].values():
   if not a.task.is_empty():return _bad("otr_copy_live_actor_task_unproved")
 var cloned:Dictionary=pages[src].duplicate(true)
 for a in cloned.values():
  if a.visual_id!=0:a.visual_id=next_visual;next_visual+=1
 pages[dst]=cloned
 return _ok("source_copy_distinct_visuals")
func copy_replace(src:int,dst:int,slot:int,kind:int,asset:Dictionary,path:String,placement:int,effect_word:int=0)->Dictionary:
 var pre=can_load(dst,slot,kind,asset,path,placement,effect_word)
 if not pre.ok:return pre
 if src not in [0,1] or src==dst:return _bad("otr_page_copy_invalid")
 for p in [src,dst]:
  for key in pages[p]:
   if key!=_key(kind,slot) and not pages[p][key].task.is_empty():return _bad("otr_copy_other_live_actor_task_unproved")
 # Native 103 source evidence: selected actor tasks on BOTH old pages are
 # terminated before the stage copy/replacement. Do not cancel unrelated tasks.
 finish_motion(src,slot,kind);finish_motion(dst,slot,kind)
 var copied=copy_page(src,dst)
 if not copied.ok:return copied
 return load_actor(dst,slot,kind,asset,path,placement,effect_word)
func offstage_place(page:int,slot:int,kind:int,direction:int,relative:int)->Dictionary:
 if not _valid(page,kind,slot) or direction not in [0,1,2] or relative!=1:return _bad("otr_offstage_selector_unproved")
 var a:=_slot(page,kind,slot)
 if a.visual_id==0:return _ok("source_empty_slot_noop")
 finish_motion(page,slot,kind)
 # Reviewed original 76 uses native image bounds, not HD raster dimensions.
 var pos:=Vector2i(a.origin.x,600) if direction==0 else Vector2i(-a.size.x,a.origin.y) if direction==1 else Vector2i(800,a.origin.y)
 _place_visual(a,pos)
 return _ok("source_offstage_placed")
func raise_actor(page:int,slot:int,kind:int)->Dictionary:
 if not _valid(page,kind,slot):return _bad("otr_selector_invalid")
 var a:=_slot(page,kind,slot)
 if a.visual_id==0:return _ok("source_empty_slot_noop")
 finish_motion(page,slot,kind)
 var old:int=a.rank
 for j in range(KIND_COUNT[kind]):
  if j!=slot and int(_slot(page,kind,j).rank)<old:_slot(page,kind,j).rank+=1
 a.rank=0
 return _ok("source_raised")
func instant_place(page:int,slot:int,kind:int,path:String,source_right_preset:=false)->Dictionary:
 if not _valid(page,kind,slot):return _bad("otr_selector_invalid")
 if path!="O0" and not (path=="r>6" and source_right_preset):return _bad("otr_instant_expression_unproved")
 var a:=_slot(page,kind,slot)
 if a.visual_id==0:return _ok("source_empty_slot_noop")
 finish_motion(page,slot,kind)
 if path=="r>6":
  _place_visual(a,Vector2i(750,600)-Vector2i(400,600)+a.origin)
  return _ok("source_actor_placed_immediate")
 a.alpha=0
 return _ok("source_opacity_zero")
func compile_motion(path:String,period:int,loop:bool,position:Vector2i,origin:Vector2i)->Dictionary:
 if period<=0 or path.strip_edges().is_empty():return _bad("otr_motion_path_or_timing_unproved")
 var segs:Array=[];var cur:=position
 # Same-R native 3181 samples independently establish <2/-50, <3_/-75,
 # >2_/>3_ balancing returns, and vertical _ +50 at half then baseline.
 # Same-R 3011 establishes $ ±25 and whitespace period count. Only this
 # compositional token subset is admitted; other symbols/units stay held.
 for token in path.strip_edges().split(" ",false):
  var target:=cur;var swing:="";var relative:=0
  if token in ["c","c_"]:
   target=origin
   if token=="c_":swing="_"
  elif token.replace("$","").replace("_","").is_empty():swing=token
  elif token in ["<2",">2","<3",">3","<2_",">2_","<3_",">3_"]:
   relative=int(token[1])*25*(-1 if token[0]=="<" else 1)
   target.x+=relative
   if token.ends_with("_"):swing="_"
  else:return _bad("otr_motion_path_or_timing_unproved")
  segs.append({"start":cur,"end":target,"swing":swing})
  cur=target
 if loop and (cur!=position or path.contains("c")):return _bad("otr_non_returning_loop_unproved")
 return {"ok":true,"segments":segs,"end":cur,"duration":period*segs.size()}
func start_motion(page:int,slot:int,kind:int,path:String,period:int,loop:bool,animation_enabled:bool,native_segments:Array=[])->Dictionary:
 if not _valid(page,kind,slot):return _bad("otr_selector_invalid")
 var a:=_slot(page,kind,slot)
 # Existing task cancels to its compiled final key before constructing next.
 var old_end:Vector2i=a.task.end if not a.task.is_empty() else a.position
 var plan:=compile_motion(path,period,loop,old_end,a.origin) if native_segments.is_empty() else NativeMotion.compile(native_segments,period,loop,old_end,a.origin)
 if not plan.ok:return plan
 if a.visual_id==0:return _ok("source_empty_slot_noop")
 finish_motion(page,slot,kind)
 raise_actor(page,slot,kind)
 a.motion_period=period;a.motion_path=path;a.motion_valid=loop
 if not animation_enabled:
  _place_visual(a,plan.end)
  a.motion_valid=loop
  return _ok("source_disabled_animation_endpoint")
 a.layout=plan.end+Vector2i(400,600)-a.origin
 a.task={"visual_id":a.visual_id,"end":plan.end,"period":period,"duration":plan.duration,"elapsed":0,"path":path,"segments":plan.segments,"loop":loop,"native_clock":not native_segments.is_empty()}
 return _ok("source_motion_started")
func finish_motion(page:int,slot:int,kind:int)->Dictionary:
 if not _valid(page,kind,slot):return _bad("otr_selector_invalid")
 var a:=_slot(page,kind,slot)
 if not a.task.is_empty():
  if a.task.visual_id==a.visual_id:_place_visual(a,a.task.end)
  a.task={}
 a.motion_valid=false
 return _ok("source_motion_finished")
func tick(delta_ms:int)->void:
 if delta_ms<=0:return
 for page in pages:
  for a in page.values():
   if a.task.is_empty():continue
   var t:Dictionary=a.task
   if t.visual_id!=a.visual_id:a.task={};a.motion_valid=false;continue
   t.elapsed=int(t.elapsed)+delta_ms
   if not t.loop and t.elapsed>=t.duration:
    _place_visual(a,t.end);a.task={};a.motion_valid=false;continue
   var elapsed:int=int(t.elapsed)%int(t.duration)
   var index:int=mini(t.segments.size()-1,elapsed/int(t.period))
   var seg:Dictionary=t.segments[index]
   if t.get("native_clock",false):
    a.position=NativeMotion.sample(seg,elapsed%int(t.period),int(t.period))
    continue
   var fraction:float=float(elapsed%int(t.period))/float(t.period)
   var sample:=Vector2(seg.start).lerp(Vector2(seg.end),fraction)
   sample.x-=25.0*String(seg.swing).count("$")*sin(fraction*TAU)
   sample.y+=50.0*String(seg.swing).count("_")*sin(fraction*PI)
   a.position=Vector2i(sample)

func wait_status(page:int,slot:int,kind:int,fast_allowed:bool=false,accepted_source_fast:bool=false)->Dictionary:
 if not _valid(page,kind,slot):return _bad("otr_selector_invalid")
 var a:=_slot(page,kind,slot)
 if a.task.is_empty():return {"ok":true,"status":"source_task_empty","busy":false}
 if a.task.get("loop",false):
  finish_motion(page,slot,kind)
  return {"ok":true,"status":"source_loop_wait_endpoint","busy":false}
 if fast_allowed and accepted_source_fast:
  finish_motion(page,slot,kind)
  return {"ok":true,"status":"source_task_fast_endpoint","busy":false}
 return {"ok":true,"status":"source_task_busy","busy":true}
func active_count(page:int)->int:
 if page not in [0,1]:return -1
 var n:=0
 for a in pages[page].values():
  if not a.task.is_empty():n+=1
 return n
func layers(page:int)->Dictionary:
 if page not in [0,1]:return {}
 var out:Dictionary={}
 for k in KIND_COUNT:
  for s in range(KIND_COUNT[k]):
   var a:=_slot(page,k,s)
   if a.visual_id==0:continue
   var d:Dictionary=a.asset.duplicate(true)
   if int(a.effect_word)!=0:d["otr_portrait_effect_word"]=a.effect_word
   out[_key(k,s)]={"asset":d,"rect":[a.position.x,a.position.y,a.size.x,a.size.y],"canvas":[800,600],"opacity":float(a.alpha)/255.0,"native_rank":a.rank,"native_kind":k,"native_slot":s,"visual_id":a.visual_id,"image_id":a.image_id,"z":20-int(a.rank),"clip_to_canvas":true}
 return out
func snapshot()->Dictionary:
 return {"schema":"otr-portrait-physical-pages/1","pages":pages.duplicate(true),"next_visual":next_visual,"next_image":next_image}
func restore(v:Dictionary)->bool:
 if v.get("schema")!="otr-portrait-physical-pages/1" or not v.get("pages") is Array or v.pages.size()!=2:return false
 var max_visual:=0;var max_image:=0;var visuals:Dictionary={}
 for p in v.pages:
  if not p is Dictionary or p.size()!=12:return false
  for k in KIND_COUNT:
   for s in range(KIND_COUNT[k]):
    var a:Variant=p.get(_key(k,s))
    if not a is Dictionary or not a.get("position") is Vector2i or not a.get("layout") is Vector2i or not a.get("task") is Dictionary:return false
    if not a.get("origin") is Vector2i or not a.get("size") is Vector2i or int(a.get("alpha",-1))<0 or int(a.alpha)>255:return false
    if not a.get("rank") is int or int(a.rank)<0 or int(a.rank)>=KIND_COUNT[k]:return false
    if not a.get("visual_id") is int or not a.get("image_id") is int or a.visual_id<0 or a.image_id<0:return false
    if int(a.visual_id)>0:
     var g:=_geo(a.get("asset",{}))
     if g.is_empty() or g.origin!=a.origin or g.size!=a.size or a.image_id<=0 or visuals.has(a.visual_id):return false
     visuals[a.visual_id]=true;max_visual=maxi(max_visual,a.visual_id);max_image=maxi(max_image,a.image_id)
    elif not a.get("asset",{}).is_empty() or a.image_id!=0:return false
    if not a.task.is_empty():
     if a.task.get("visual_id")!=a.visual_id or int(a.task.get("period",0))<=0 or not a.task.get("segments") is Array or a.task.segments.is_empty():return false
     if int(a.task.get("duration",0))!=a.task.period*a.task.segments.size() or int(a.task.get("elapsed",-1))<0:return false
     if not a.task.get("end") is Vector2i or not a.task.get("loop") is bool:return false
     var first:Dictionary=a.task.segments[0]
     if not first.get("start") is Vector2i:return false
     var plan:=compile_motion(String(a.task.get("path","")),int(a.task.period),bool(a.task.loop),first.start,a.origin)
     if not plan.ok or plan.segments!=a.task.segments or plan.end!=a.task.end:return false
 var nv:int=int(v.get("next_visual",0));var ni:int=int(v.get("next_image",0))
 if nv<=max_visual or ni<=max_image:return false
 pages=v.pages.duplicate(true);next_visual=nv;next_image=ni;return true
