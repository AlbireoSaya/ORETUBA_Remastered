extends RefCounted
const FastArchive := preload("res://fast/archive.gd")
const PicturesR02 := preload("res://formal/ot_picture_calls.gd")
## Small, closed authorization table for one indivisible source shot+wait.
## This is not a whole-scene stage scope or a predecessor/outgoing bridge.
const Entry = preload("res://formal/ot_stage_entry.gd")
const Caps = preload("res://formal/ot_stage_capabilities.gd")
const FILE := "presentation-ot-stage-spans-v1.json"
const SCHEMA := "wingless-ot-stage-span/1"
const COMMAND := "ot.stage_span"
var last_error := ""
var _entry = Entry.new()
var _caps = Caps.new()
var _scenes := {}

func configure(data_root:String, manifest_override:Dictionary={}) -> bool:
 last_error=""
 _scenes.clear()
 _entry=Entry.new()
 _entry._root=data_root.simplify_path()
 _caps=Caps.new()
 _caps._root=_entry._root
 var path:String=_entry._root.path_join(FILE)
 if not FastArchive.file_exists(path):return true
 var table:Variant=_entry._read(path)
 var manifest:Variant=manifest_override if not manifest_override.is_empty() else _entry._read(_entry._root.path_join("执行稿/r07/manifest.json"))
 if not table is Dictionary or not manifest is Dictionary or table.get("schema")!=SCHEMA or not table.get("scenes") is Array \
   or not manifest.get("scenes") is Array or not _entry._sha(table.get("scene_tree_sha256")) or table.get("scene_tree_sha256")!=manifest.get("scene_tree_sha256"):
  return _fail("stage_span_manifest_mismatch")
 for pin:Variant in manifest.scenes:
  if pin is Dictionary and pin.get("source")=="OT":
   if _entry._pins.has(pin.get("scene")):return _fail("stage_span_duplicate_manifest")
   _entry._pins[pin.scene]=pin
 var approved:Dictionary={}
 var caps_by_scene:Dictionary={}
 for row:Variant in table.scenes:
  if not row is Dictionary or row.get("source")!="OT" or not row.get("scene") is String or approved.has(row.scene) \
    or not _entry._pinned_scene(row.scene,row.get("scene_sha256")) or not row.get("spans") is Array or row.spans.is_empty():
   return _fail("stage_span_scene_invalid")
  var spans:Dictionary={}
  var caps:Dictionary={}
  var offsets:Dictionary={}
  var fallback_seen:Dictionary={}
  for span:Variant in row.spans:
   if not span is Dictionary or not span.get("id") is String or span.id.is_empty() or spans.has(span.id) \
     or not span.get("shot") is Dictionary or not span.get("wait") is Dictionary \
     or not _caps._valid_entry(span.shot) or not _caps._valid_entry(span.wait):
    return _fail("stage_span_invalid_pair")
   var shot:Dictionary=span.shot
   var waiter:Dictionary=span.wait
   if shot.args.get("op")!="shot" or shot.args.get("clear")!=true or shot.args.get("group",1)!=1 \
     or waiter.args.get("op")!="wait" or waiter.args.get("include_quake",true)!=true \
     or span.get("origin_site")!=shot.origin_site or int(waiter.origin_site.offset)<=int(shot.origin_site.offset) \
     or shot.id==waiter.id or caps.has(shot.id) or caps.has(waiter.id) \
     or not _guard_valid(shot.args) or not _same_guards(shot.args,waiter.args):
    return _fail("stage_span_unproved_pair")
   if offsets.has(int(shot.origin_site.offset)) or offsets.has(int(waiter.origin_site.offset)):
    return _fail("stage_span_duplicate_site")
   offsets[int(shot.origin_site.offset)]=true
   offsets[int(waiter.origin_site.offset)]=true
   if not span.get("fallback_ids") is Array or span.fallback_ids.size()!=1:return _fail("stage_span_fallback_count")
   var id:Variant=span.fallback_ids[0]
   if not id is String or fallback_seen.has(id) or not _legacy_bg(_entry._step(row.scene,id)):
    return _fail("stage_span_fallback_unpinned")
   fallback_seen[id]=true
   spans[span.id]=span.duplicate(true)
   caps[shot.id]=shot.duplicate(true)
   caps[waiter.id]=waiter.duplicate(true)
  approved[row.scene]=spans
  caps_by_scene[row.scene]=caps
 _scenes=approved
 _caps._scenes=caps_by_scene
 return true

func can_begin(location:Dictionary,action:Dictionary,stage,catalog,_unused_caps:Variant=null) -> Dictionary:
 if not last_error.is_empty():return _fallback(last_error)
 if location.get("source")!="OT" or not location.get("scene") is String or not location.get("step") is String \
   or not location.get("epoch") is String or location.epoch.is_empty() or not location.get("visit_id") is String or location.visit_id.is_empty():
  return _fallback("stage_span_location_invalid")
 var span:Dictionary=_scenes.get(location.scene,{}).get(location.step,{})
 if span.is_empty():return _fallback("stage_span_unapproved")
 var args:Dictionary={"op":"shot_wait"}
 for key:String in ["source_gate","source_gates"]:
  if span.shot.args.has(key):args[key]=span.shot.args[key]
 if action.get("command")!=COMMAND or action.get("kind")!="action" or action.get("verified_source_cue")!=true \
   or action.get("status","selected")!="selected" or action.get("id")!=span.id or action.get("args")!=args \
   or action.get("origin",{}).get("system")!="original_source" or action.get("origin",{}).get("site")!=span.origin_site \
   or action.get("wait")!="complete":
  return _fallback("stage_span_action_mismatch")
 if not _enabled(span.shot.args,action.get("source_flags",{})):
  return _fallback("stage_span_source_gate_unverified")
 var blocker:String=_stage_blocker(stage)
 if not blocker.is_empty():return _fallback(blocker)
 # Capability checks for both exact actions happen BEFORE the shot. Decode
 # incoming media and existing former-page assets to avoid half mutation.
 var bindings:Dictionary={}
 for member:Dictionary in [span.shot,span.wait]:
  var loc:Dictionary=location.duplicate(true)
  loc.step=member.id
  var approved:Dictionary=_caps.resolve(loc,_action(member),catalog)
  if not approved.get("ok",false):
   if PicturesR02.is_picture_failure(approved):return PicturesR02.load_failure(approved.status,approved.picture)
   return _fallback(approved.get("status","stage_span_capability_failed"))
  if member==span.shot:bindings=approved.bindings
 for asset:Dictionary in bindings.values():
  if catalog.texture(asset)==null:
   if asset.get(PicturesR02.MARKER)==true:return PicturesR02.load_failure("ot_picture_rendition_unavailable",asset.image_selection_request)
   return _fallback("stage_span_target_decode_failed")
 var state:Dictionary=stage.snapshot()
 for frame:Dictionary in [state.get("background",{})]+state.get("layers",{}).values():
  if frame.is_empty():continue
  var asset:Dictionary=frame.get("asset",{})
  if asset.is_empty() or (not asset.has("solid_color") and catalog.texture(asset)==null):
   if asset.get(PicturesR02.MARKER)==true:return PicturesR02.load_failure("ot_picture_former_texture_unavailable",asset.image_selection_request)
   return _fallback("stage_span_former_decode_failed")
 return {"ok":true,"status":"ot_stage_span_admitted","span":span.duplicate(true),"bindings":bindings}

func run(location:Dictionary,action:Dictionary,stage,catalog,caps:Variant=null) -> Dictionary:
 var ready:Dictionary=can_begin(location,action,stage,catalog,caps)
 if ready.status!="ot_stage_span_admitted":return ready
 var span:Dictionary=ready.span
 var result:Dictionary=await stage.apply_ot_visual(span.shot.args,catalog,ready.bindings,location)
 if not result.get("ok",false):
  return {"ok":false,"status":"stage_span_shot_failed","reason":result.get("status","")}
 result=await stage.apply_ot_visual(span.wait.args,catalog,{},location)
 if not result.get("ok",false):
  return {"ok":false,"status":"stage_span_wait_failed","reason":result.get("status","")}
 var scope:Dictionary={"source":location.source,"scene":location.scene,"visit_id":location.visit_id}
 var actual:Dictionary=stage.snapshot()
 var chapter:Dictionary=actual.get("chapter01",{})
 if actual.get("ot_stage_scope",{})!=scope or not chapter.get("transition",{}).is_empty() or not chapter.get("quake",{}).is_empty() \
   or not chapter.get("prior",{}).is_empty() or not actual.get("layers",{}).is_empty():
  return {"ok":false,"status":"stage_span_endpoint_unsettled"}
 var expected:Dictionary={"solid_color":span.shot.args.color} if span.shot.args.has("color") else ready.bindings[span.shot.args.asset_key]
 if actual.get("background",{}).get("asset",{})!=expected:return {"ok":false,"status":"stage_span_endpoint_mismatch"}
 # After the pair, no successor carry or arbitrary future access to spare
 # is authorized. Retain the visible state but release scoped ownership.
 stage._ot_visual_scope={}
 return {"ok":true,"status":"ot_stage_span_complete","span_id":span.id,"fallback_ids":span.fallback_ids.duplicate()}

func _stage_blocker(stage) -> String:
 if stage==null or not stage.is_inside_tree() or stage._paused:return "stage_span_stage_unavailable"
 if not stage._ot_visual_scope.is_empty():return "stage_span_existing_scope"
 if not stage._pending_background.is_empty() or not stage._previous_data.is_empty() \
   or not stage._eye_asset.is_empty() or not is_zero_approx(stage._fade.color.a):
  return "stage_span_legacy_task_or_overlay"
 for tween:Variant in stage._tweens.values():
  if is_instance_valid(tween) and tween.is_valid() and tween.is_running():return "stage_span_live_task"
 var frames:Array=[stage._background_data]
 if stage._chapter01!=null:
  var chapter=stage._chapter01
  if not chapter._transition.is_empty() or not chapter._quake_state.is_empty() or not chapter._prior.is_empty() \
    or not is_zero_approx(chapter._flash.color.a) or chapter._shake_offset!=Vector2.ZERO or chapter._shake_layer_offset!=Vector2.ZERO:
   return "stage_span_live_source_task"
  frames.append(chapter._pending.get("background",{}))
 for bg:Dictionary in frames:
  for key:Variant in bg.get("args",{}):
   if str(key).begins_with("source_") and str(key)!="source_group":
    return "stage_span_unproved_screen_effect"
 return ""

func _action(entry:Dictionary) -> Dictionary:
 return {"kind":"action","command":Caps.COMMAND,"id":entry.id,"args":entry.args,"wait":entry.wait,
  "origin":{"system":"original_source","site":entry.origin_site},"verified_source_cue":true,"status":"selected"}

func _guards(args:Dictionary) -> Array:
 var guards:Array=[]
 if args.has("source_gate"):guards.append(args.source_gate)
 elif args.has("source_gates"):guards=args.source_gates.duplicate(true)
 guards.sort_custom(func(a,b):return int(a.flag)<int(b.flag))
 return guards

func _guard_valid(args:Dictionary) -> bool:
 for g:Dictionary in _guards(args):
  if int(g.flag)==905 and g.get("equals")==0:return true
 return false

func _same_guards(a:Dictionary,b:Dictionary) -> bool:
 var ag:=_guards(a)
 var bg:=_guards(b)
 if ag.size()!=bg.size():return false
 for i in range(ag.size()):
  if int(ag[i].flag)!=int(bg[i].flag):return false
  if ag[i].has("equals")!=bg[i].has("equals"):return false
  var k:String="equals" if ag[i].has("equals") else "not_equals"
  if int(ag[i][k])!=int(bg[i][k]):return false
 return true

func _enabled(args:Dictionary,flags:Variant) -> bool:
 if not flags is Dictionary:return false
 for g:Dictionary in _guards(args):
  var key:String=str(int(g.flag))
  if not flags.has(key) or not (flags[key] is int or flags[key] is float):return false
  if g.has("equals") and flags[key]!=g.equals:return false
  if g.has("not_equals") and flags[key]==g.not_equals:return false
 return true

func _legacy_bg(action:Dictionary)->bool:
 return action.get("kind")=="action" and action.get("command")=="stage.background" \
  and action.get("priority")=="production_fallback" and action.get("fallback_domain")=="background" \
  and action.get("origin",{}).get("system")=="legacy_production" and action.get("wait")=="none" \
  and action.get("args",{}).get("keep_across_scenes")==true and action.get("media",{}).get("product_asset") is String

func _fallback(reason:String)->Dictionary:
 return {"ok":true,"status":"ot_stage_span_fallback","reason":reason}

func _fail(reason:String)->bool:
 last_error=reason
 _scenes.clear()
 _caps._scenes.clear()
 return false
