extends RefCounted
const FastArchive := preload("res://fast/archive.gd")
const PicturesR02 := preload("res://formal/ot_picture_calls.gd")
## Closed split shot -> source gallery write -> wait transaction. This host
## never writes game state/profile itself. Session must commit its own exact
## source write and supply the corresponding receipt before the wait.
const Entry=preload("res://formal/ot_stage_entry.gd")
const Caps=preload("res://formal/ot_stage_capabilities.gd")
const Pure=preload("res://formal/ot_stage_span.gd")
const CGWrites=preload("res://formal/ot_cg_write_capabilities.gd")
const FILE:="presentation-ot-stage-cg-spans-v1.json"
const SCHEMA:="wingless-ot-stage-cg-span/1"
const WRITES_FILE:="presentation-ot-cg-writes-v1.json"
const WRITES_SCHEMA:="wingless-ot-cg-write-capability/1"
const TWEEN_TRANSITION:="chapter01:transition"
const SHOT_COMMAND:="ot.stage_cg_shot"
const WAIT_COMMAND:="ot.stage_cg_wait"
var last_error:=""
var _entry=Entry.new()
var _caps=Caps.new()
var _pure=Pure.new()
var _cg=CGWrites.new()
var _scenes:Dictionary={}
var _writes:Dictionary={}
var _pending:Dictionary={}

func has_pending()->bool:
 return not _pending.is_empty()

func clear()->void:
 # Call only on full Presentation/stage clear or restore (generation reset);
 # not as a workaround for an unexpected live split action.
 _pending={}

func configure(data_root:String,manifest_override:Dictionary={}) -> bool:
 last_error=""
 _scenes={}
 _writes={}
 clear()
 _entry=Entry.new()
 _entry._root=data_root.simplify_path()
 _caps=Caps.new()
 _caps._root=_entry._root
 var path:String=_entry._root.path_join(FILE)
 if not FastArchive.file_exists(path):return true
 var table:Variant=_entry._read(path)
 var manifest:Variant=manifest_override if not manifest_override.is_empty() else _entry._read(_entry._root.path_join("执行稿/r07/manifest.json"))
 var writes_path:String=_entry._root.path_join(WRITES_FILE)
 var writes_present:=FastArchive.file_exists(writes_path)
 var writes_bytes:=FastArchive.get_file_as_bytes(writes_path) if writes_present else PackedByteArray()
 var wt:Variant=JSON.parse_string(writes_bytes.get_string_from_utf8()) if writes_present else null
 if not table is Dictionary or not manifest is Dictionary or table.get("schema")!=SCHEMA or not table.get("scenes") is Array \
   or not manifest.get("scenes") is Array or not _entry._sha(table.get("scene_tree_sha256")) or table.get("scene_tree_sha256")!=manifest.get("scene_tree_sha256") \
   or not wt is Dictionary or wt.get("schema")!=WRITES_SCHEMA or wt.get("scene_tree_sha256")!=table.scene_tree_sha256 or not wt.get("writes") is Array:
  return _fail("cg_span_manifest_mismatch")
 for pin:Variant in manifest.scenes:
  if pin is Dictionary and pin.get("source")=="OT":
   if _entry._pins.has(pin.get("scene")):return _fail("cg_span_duplicate_manifest")
   _entry._pins[pin.scene]=pin
 _cg=CGWrites.new()
 # Share the exact write table just checked, including the anchor audit used by Session.
 var audited_anchors:=CGWrites._has_audited_anchors(writes_bytes)
 if not _cg._configure_table(_entry._root,manifest,wt,audited_anchors,CGWrites.SceneChecks.new()):
  return _fail("cg_span_write_capability_"+_cg.last_error)
 var write_pins:Dictionary={}
 for w:Variant in wt.writes:
  if not w is Dictionary or not w.get("id") is String or write_pins.has(w.id):return _fail("cg_span_duplicate_write_pin")
  write_pins[w.id]=w
 var approved:Dictionary={}
 var caps_by_scene:Dictionary={}
 var used_writes:Dictionary={}
 for row:Variant in table.scenes:
  if not row is Dictionary or row.get("source")!="OT" or not row.get("scene") is String or approved.has(row.scene) \
    or not _entry._pinned_scene(row.scene,row.get("scene_sha256")) or not row.get("spans") is Array or row.spans.is_empty():
   return _fail("cg_span_scene_invalid")
  var spans:Dictionary={}
  var caps:Dictionary={}
  var offsets:Dictionary={}
  var fallback_seen:Dictionary={}
  for span:Variant in row.spans:
   if not span is Dictionary or not span.get("id") is String or span.id.is_empty() or spans.has(span.id) \
     or not span.get("shot") is Dictionary or not span.get("wait") is Dictionary \
     or not _caps._valid_entry(span.shot) or not _caps._valid_entry(span.wait) or not span.get("write_id") is String \
     or not write_pins.has(span.write_id) or used_writes.has(span.write_id):
    return _fail("cg_span_invalid_triple")
   var shot:Dictionary=span.shot
   var waiter:Dictionary=span.wait
   var w:Dictionary=write_pins[span.write_id]
   if shot.args.get("op")!="shot" or shot.args.get("clear")!=true or shot.args.get("group",1)!=1 \
     or not shot.args.get("asset_key") is String or shot.args.asset_key.is_empty() \
     or waiter.args.get("op")!="wait" or waiter.args.get("include_quake",true)!=true \
     or shot.id==waiter.id or caps.has(shot.id) or caps.has(waiter.id) \
     or not _pure._guard_valid(shot.args) or not _pure._same_guards(shot.args,waiter.args) \
     or not _valid_write(w,row,shot,waiter):
    return _fail("cg_span_unproved_triple")
   for pc:int in [int(shot.origin_site.offset),int(w.origin_site.offset),int(waiter.origin_site.offset)]:
    if offsets.has(pc):return _fail("cg_span_duplicate_site")
    offsets[pc]=true
   if not span.get("fallback_ids") is Array or span.fallback_ids.size()!=1:return _fail("cg_span_fallback_count")
   var old_id:Variant=span.fallback_ids[0]
   if not old_id is String or fallback_seen.has(old_id) or not _pure._legacy_bg(_entry._step(row.scene,old_id)):
    return _fail("cg_span_fallback_unpinned")
   fallback_seen[old_id]=true
   if span.has("prior") and not _valid_prior(row.scene,span.prior):
    return _fail("cg_span_prior_pin_invalid")
   used_writes[span.write_id]=w.duplicate(true)
   spans[span.id]=span.duplicate(true)
   caps[shot.id]=shot.duplicate(true)
   caps[waiter.id]=waiter.duplicate(true)
  approved[row.scene]=spans
  caps_by_scene[row.scene]=caps
 _scenes=approved
 _writes=used_writes
 _caps._scenes=caps_by_scene
 return true

func _valid_write(w:Dictionary,row:Dictionary,shot:Dictionary,waiter:Dictionary)->bool:
 if w.get("source")!="OT" or w.get("scene")!=row.scene or w.get("scene_sha256")!=row.scene_sha256 \
   or not _entry._sha(w.get("source_sha256")) or not w.get("origin_site") is Dictionary \
   or w.origin_site.get("coordinate")!="SOB_CODE" or not _entry._number(w.origin_site.get("offset"),0,2147483647,true) \
   or not w.get("args") is Dictionary or w.args.size()!=2 or w.args.get("value")!=1 \
   or not _entry._number(w.args.get("flag"),0,756,true) or w.get("asset_key")!=shot.args.asset_key:
  return false
 var pc:int=int(w.origin_site.offset)
 if w.id!="ot-cg-write:%s:%d" % [row.scene,pc] or w.get("shot_pc")!=shot.origin_site.offset or w.get("wait_pc")!=waiter.origin_site.offset \
   or not int(shot.origin_site.offset)<pc or not pc<int(waiter.origin_site.offset):
  return false
 if not w.get("raw_words") is Array or w.raw_words.size()!=3 or w.raw_words[0]!=31 or w.raw_words[1]!=1 \
   or not w.get("declaration") is Dictionary or w.declaration.get("file")!="user_var.sob" or not _entry._sha(w.declaration.get("sha256")) \
   or w.declaration.get("type")!=0 or w.declaration.get("flags")!=2 or w.declaration.get("size")!=4 or w.declaration.get("initial")!=0 \
   or not w.get("gallery_matches") is Array or w.gallery_matches.is_empty():
  return false
 # The same independent capability verifier used by Session confirms exact
 # raw declarations, asset identity and direct STORE selection.
 var selected:Dictionary=_cg.resolve({"source":"OT","scene":row.scene,"step":w.id},
  {"kind":"action","command":CGWrites.COMMAND,"id":w.id,"args":w.args,"wait":"none","verified_source_cue":true,
   "origin":{"system":"original_source","site":w.origin_site,"source_sha256":w.source_sha256}})
 if not selected.get("ok",false):return false
 for match_row:Variant in w.gallery_matches:
  if match_row is Dictionary and match_row.get("gallery_asset_use",{}).get("key")==w.asset_key:
   return true
 return false

func _valid_prior(scene:String,prior:Variant)->bool:
 if not prior is Dictionary or prior.get("no_visible_layers")!=true:
  return false
 for k:Variant in prior:
  if k not in ["no_visible_layers","source_descriptor","legacy_step_id","legacy_product_asset"]:return false
 if prior.has("source_descriptor") and not _caps._descriptor(prior.source_descriptor):return false
 if prior.has("legacy_step_id") or prior.has("legacy_product_asset"):
  if not prior.get("legacy_step_id") is String or not prior.get("legacy_product_asset") is String:return false
  var step:Dictionary=_entry._step(scene,prior.legacy_step_id)
  if not _pure._legacy_bg(step) or step.get("media",{}).get("product_asset")!=prior.legacy_product_asset:return false
 return prior.has("source_descriptor") or prior.has("legacy_step_id")

func _same_asset(actual:Dictionary,expected:Dictionary)->bool:
 if expected.get("files",{}).is_empty():return false
 return actual.get("files",{})==expected.get("files",{}) and actual.get("operation","file")==expected.get("operation","file") \
  and actual.get("geometry",{})==expected.get("geometry",{}) and actual.get("runtime_binding")==expected.get("runtime_binding")

func _proved_prior(scene:String,prior:Dictionary,stage,catalog)->bool:
 if not stage._sprite_nodes.is_empty() or not stage._sprite_data.is_empty():return false
 var state:Dictionary=stage._background_data
 var asset:Dictionary=state.get("asset",{})
 if prior.has("source_descriptor"):
  var desc:Dictionary=prior.source_descriptor
  var geom:Dictionary=desc.geometry
  var rect:Array=[geom.native_origin[0],geom.native_origin[1],geom.native_size[0],geom.native_size[1]]
  if _same_asset(asset,desc) and _entry._same_array(state.get("args",{}).get("canvas"),[800,600]) \
    and _entry._same_array(state.get("args",{}).get("rect"),rect):
   var ok:=true
   for relative:String in desc.files.values():
    var local:String=_entry._root.path_join(relative.trim_prefix("res://"))
    if not FastArchive.file_exists(local):local=relative
    if not FastArchive.file_exists(local) or FastArchive.get_sha256(local)!=relative.get_file().get_basename():ok=false
   if ok and catalog.texture(desc)!=null:return true
 if prior.has("legacy_step_id"):
  var step:Dictionary=_entry._step(scene,prior.legacy_step_id)
  var row:Dictionary=catalog.find({"source":"OT","scene":scene,"step":step.id},step.media,"image",false)
  if row.get("reference",{}).get("product_asset")==prior.legacy_product_asset:
   var desc:Dictionary=catalog.descriptor(row)
   if _same_asset(asset,desc) and state.get("args",{})==step.args and catalog.texture(desc)!=null:
    return true
 return false

func _action_valid(location:Dictionary,action:Dictionary,span:Dictionary,phase:String)->bool:
 if location.get("source")!="OT" or not location.get("scene") is String or not location.get("step") is String \
   or not location.get("epoch") is String or location.epoch.is_empty() or not location.get("visit_id") is String or location.visit_id.is_empty():
  return false
 var member:Dictionary=span.shot if phase=="shot" else span.wait
 var wanted_id:String=span.id+":"+phase
 var args:Dictionary={"op":"cg_"+phase,"span_id":span.id}
 for key:String in ["source_gate","source_gates"]:
  if member.args.has(key):args[key]=member.args[key]
 return location.step==wanted_id and action.get("id")==wanted_id and action.get("kind")=="action" \
  and action.get("command")== (SHOT_COMMAND if phase=="shot" else WAIT_COMMAND) \
  and action.get("verified_source_cue")==true and action.get("status","selected")=="selected" and action.get("args")==args \
  and action.get("origin",{}).get("system")=="original_source" and action.get("origin",{}).get("site")==member.origin_site \
  and action.get("wait")==("none" if phase=="shot" else "complete") and _pure._enabled(member.args,action.get("source_flags",{}))

func _span(location:Dictionary,action:Dictionary)->Dictionary:
 var id:Variant=action.get("args",{}).get("span_id")
 if not id is String:return {}
 return _scenes.get(location.get("scene",""),{}).get(id,{})

func can_begin(location:Dictionary,action:Dictionary,stage,catalog,_unused_caps:Variant=null)->Dictionary:
 if has_pending():return _hard("cg_span_pending_conflict")
 if not last_error.is_empty():return _fallback(last_error)
 var span:Dictionary=_span(location,action)
 if span.is_empty() or not _action_valid(location,action,span,"shot"):
  return _fallback("cg_span_shot_unapproved")
 var w:Dictionary=_writes[span.write_id]
 var flag:String=str(int(w.args.flag))
 var before:Variant=action.get("source_flags",{}).get(flag)
 if not (before is int or before is float) or before not in [0,1]:return _fallback("cg_span_state_unverified")
 var blocker:String=_pure._stage_blocker(stage)
 if not blocker.is_empty():return _fallback(blocker)
 if span.has("prior") and not _proved_prior(location.scene,span.prior,stage,catalog):
  return _fallback("cg_span_exact_prior_unproved")
 var bindings:Dictionary={}
 for member:Dictionary in [span.shot,span.wait]:
  var loc:Dictionary=location.duplicate(true)
  loc.step=member.id
  var approved:Dictionary=_caps.resolve(loc,_pure._action(member),catalog)
  if not approved.get("ok",false):
   if PicturesR02.is_picture_failure(approved):return PicturesR02.load_failure(approved.status,approved.picture)
   return _fallback(approved.get("status","cg_span_capability_failed"))
  if member==span.shot:bindings=approved.bindings
 for asset:Dictionary in bindings.values():
  if catalog.texture(asset)==null:
   if asset.get(PicturesR02.MARKER)==true:return PicturesR02.load_failure("ot_picture_rendition_unavailable",asset.image_selection_request)
   return _fallback("cg_span_target_decode_failed")
 var state:Dictionary=stage.snapshot()
 for frame:Dictionary in [state.get("background",{})]+state.get("layers",{}).values():
  if frame.is_empty():continue
  var asset:Dictionary=frame.get("asset",{})
  if asset.is_empty() or (not asset.has("solid_color") and catalog.texture(asset)==null):
   if asset.get(PicturesR02.MARKER)==true:return PicturesR02.load_failure("ot_picture_former_texture_unavailable",asset.image_selection_request)
   return _fallback("cg_span_former_decode_failed")
 return {"ok":true,"status":"ot_stage_cg_span_admitted","span":span.duplicate(true),"bindings":bindings,"write":w.duplicate(true),"before_value":int(before)}

func begin(location:Dictionary,action:Dictionary,stage,catalog,caps:Variant=null)->Dictionary:
 var ready:Dictionary=can_begin(location,action,stage,catalog,caps)
 if ready.status!="ot_stage_cg_span_admitted":return ready
 var span:Dictionary=ready.span
 var w:Dictionary=ready.write
 var result:Dictionary=await stage.apply_ot_visual(span.shot.args,catalog,ready.bindings,location)
 if not result.get("ok",false):return _hard("cg_span_shot_failed",result.get("status",""))
 var actual:Dictionary=stage.snapshot()
 var scope:Dictionary=_scope(location)
 var target:Dictionary=ready.bindings[span.shot.args.asset_key]
 var chapter:Dictionary=actual.get("chapter01",{})
 if actual.get("ot_stage_scope",{})!=scope or actual.get("background",{}).get("asset",{})!=target or not actual.get("layers",{}).is_empty():
  return _hard("cg_span_shot_endpoint_mismatch")
 _pending={"span_id":span.id,"write_id":w.id,"flag":int(w.args.flag),"before_value":ready.before_value,
  "epoch":location.epoch,"visit_id":location.visit_id,"scene":location.scene,"stage_instance":stage.get_instance_id(),
  "target":target.duplicate(true),"front":actual.background.duplicate(true),"spare":chapter.get("pending",{}).duplicate(true),
  "prior":chapter.get("prior",{}).duplicate(true),"transition":chapter.get("transition",{}).duplicate(true),
  "transition_tween_id":_transition_tween_id(stage)}
 return {"ok":true,"status":"ot_stage_cg_shot_complete","span_id":span.id,"write_id":w.id,"flag":int(w.args.flag),"before_value":ready.before_value}

func finish(location:Dictionary,action:Dictionary,stage,catalog,_unused_caps:Variant=null)->Dictionary:
 if not has_pending():return _hard("cg_span_wait_without_shot")
 var span:Dictionary=_span(location,action)
 if span.is_empty() or not _action_valid(location,action,span,"wait"):return _hard("cg_span_wait_unapproved")
 if span.id!=_pending.span_id or location.scene!=_pending.scene or location.epoch!=_pending.epoch or location.visit_id!=_pending.visit_id \
   or stage==null or stage.get_instance_id()!=_pending.stage_instance:
  return _hard("cg_span_wait_owner_mismatch")
 var expected:Dictionary={"span_id":span.id,"write_id":_pending.write_id,"flag":_pending.flag,"before_value":_pending.before_value,
  "after_value":1,"epoch":_pending.epoch,"visit_id":_pending.visit_id}
 var got:Variant=action.get("cg_span_receipt")
 if not _receipt_matches(got,expected) or action.get("source_flags",{}).get(str(_pending.flag))!=1:
  return _hard("cg_span_gallery_write_unproved")
 var actual:Dictionary=stage.snapshot()
 if not _front_matches(location,actual) or not _live_matches(stage,actual):return _hard("cg_span_pending_stage_changed")
 var result:Dictionary=await stage.apply_ot_visual(span.wait.args,catalog,{},location)
 if not result.get("ok",false):return _hard("cg_span_wait_failed",result.get("status",""))
 actual=stage.snapshot()
 var chapter:Dictionary=actual.get("chapter01",{})
 if not _front_matches(location,actual) or not chapter.get("transition",{}).is_empty() or not chapter.get("quake",{}).is_empty() \
   or not chapter.get("prior",{}).is_empty():
  return _hard("cg_span_endpoint_unsettled")
 stage._ot_visual_scope={}
 _pending={}
 return {"ok":true,"status":"ot_stage_cg_span_complete","span_id":span.id,"fallback_ids":span.fallback_ids.duplicate()}

func run(location:Dictionary,action:Dictionary,stage,catalog,caps:Variant=null)->Dictionary:
 if action.get("command")==SHOT_COMMAND:return await begin(location,action,stage,catalog,caps)
 if action.get("command")==WAIT_COMMAND:return await finish(location,action,stage,catalog,caps)
 return _hard("cg_span_command_unknown")

func _scope(location:Dictionary)->Dictionary:
 return {"source":"OT","scene":location.scene,"visit_id":location.visit_id}

func _receipt_matches(got:Variant,expected:Dictionary)->bool:
 if not got is Dictionary or got.size()!=expected.size():return false
 for key:String in expected:
  if not got.has(key) or got[key]!=expected[key]:return false
 return true

func _front_matches(location:Dictionary,state:Dictionary)->bool:
 var chapter:Dictionary=state.get("chapter01",{})
 return state.get("ot_stage_scope",{})==_scope(location) and state.get("background",{})==_pending.front \
  and state.get("layers",{}).is_empty() and chapter.get("pending",{})==_pending.spare

func _live_matches(stage,state:Dictionary)->bool:
 if stage._paused or not state.get("pending_background",{}).is_empty() or not state.get("previous_background",{}).is_empty() \
   or not state.get("eye_asset",{}).is_empty() or not is_zero_approx(float(state.get("black_alpha",1.0))):
  return false
 var chapter:Dictionary=state.get("chapter01",{})
 if not chapter.get("quake",{}).is_empty() or stage._chapter01==null or not is_zero_approx(stage._chapter01._flash.color.a) \
   or stage._chapter01._shake_offset!=Vector2.ZERO or stage._chapter01._shake_layer_offset!=Vector2.ZERO:
  return false
 for name:Variant in stage._tweens:
  var tween:Variant=stage._tweens[name]
  if is_instance_valid(tween) and tween.is_valid() and tween.is_running() and name!=TWEEN_TRANSITION:
   return false
 var task:Dictionary=chapter.get("transition",{})
 if task.is_empty():
  return chapter.get("prior",{}).is_empty()
 return task==_pending.transition and chapter.get("prior",{})==_pending.prior and _transition_tween_id(stage)==_pending.transition_tween_id

func _transition_tween_id(stage)->int:
 var tween:Variant=stage._tweens.get(TWEEN_TRANSITION)
 return tween.get_instance_id() if is_instance_valid(tween) else 0

func _fallback(reason:String)->Dictionary:
 return {"ok":true,"status":"ot_stage_cg_span_fallback","reason":reason}

func _hard(status:String,reason:String="")->Dictionary:
 return {"ok":false,"status":status,"reason":reason if not reason.is_empty() else status}

func _fail(reason:String)->bool:
 last_error=reason
 _scenes={}
 _writes={}
 _caps._scenes={}
 return false
