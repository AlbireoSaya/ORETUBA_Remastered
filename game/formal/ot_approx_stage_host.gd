extends RefCounted
const FastArt := preload("res://fast/art.gd")
const Pictures := preload("res://formal/ot_picture_calls.gd")
const ChapterPortraits := preload("res://formal/chapter_entry/dup26.gd")
## Approved approximate visual runtime. Original source state and media
## authorization live in Session and OtApproxProgram, not this renderer.
const Groups=preload("res://ot_portrait_groups.gd")
const Motion=preload("res://ot_motion_model.gd")
const Recipe=preload("res://ot_transition_approx_recipe.gd")
const Transition=preload("res://formal/ot_approx_transition_adapter.gd")
const Effects=preload("res://formal/ot_approx_background_effects.gd")
const PortraitFX=preload("res://formal/ot_portrait_effects.gd")
const DynamicSelector=preload("res://formal/ot_dynamic_background_selector.gd")
const Lighting=preload("res://formal/ot_source_portrait_lighting.gd")
const EffectContext=preload("res://formal/ot_effect_reference_context.gd")
var stage
var catalog
var model=Groups.new()
var assets:Dictionary={}
var extra_layers:Array=[{},{}]
var scope:Dictionary={}
var clock:float=0
var transition
var effects
var error:=""
var approximation_notes:Array=[]
var _busy:=false
var _paired_pending:Dictionary={}
var portrait_zoom_tasks:Dictionary={}
var dynamic_selector=DynamicSelector.new()
var lighting=Lighting.new()
var _row_dynamic_key:String=""
var _current_row:Dictionary={}
var _actual_flags:Dictionary={}
# Ephemeral actual source registration; deliberately excluded from bookmark.
var _post_choice_receipt:Dictionary={}
var _post_choice_serial:=0
func _init(host)->void:
 stage=host
 effects=Effects.new(stage)
 transition=Transition.new(stage,effects)
func active()->bool:return not scope.is_empty()
func _chapter():return stage._chapter_visual()
func _scope(location:Dictionary)->Dictionary:return {"source":"OT","scene":location.scene,"visit_id":location.visit_id}
func _note(n:String)->void:
 if not approximation_notes.has(n):approximation_notes.append(n)
func _ok(status:String="approx_visual_applied")->Dictionary:return {"ok":true,"status":status,"fidelity":"source_parameters_approximate_sampling"}
func _bad(status:String)->Dictionary:return {"ok":false,"status":status}
func _vec(v:Variant)->Vector2i:return Vector2i(int(v[0]),int(v[1])) if v is Array and v.size()==2 else Vector2i.ZERO
func _adopt(location:Dictionary)->bool:
 var wanted:Dictionary=_scope(location)
 if scope==wanted and stage._ot_visual_scope==wanted:return true
 if active() and stage._ot_visual_scope==scope:
  var carry:Dictionary=location.get("source_live_inherited_admission",{})
  if not carry.is_empty():
   if location.get("scene")!="s01_14j1.sob" or location.get("step")!="ot-approx:s01_14j1.sob:1268" or scope!=carry.get("previous") or scope.get("scene")!="s01_14i.sob" or transition.port.clock.serial!=carry.get("serial"):return false
   # Live owner may cross H1, but this reviewed zero path has an
   # actual +11324 normal body finalizer before first enabled source edit.
   if carry.get("normal_dialogue_return")!=true or transition.is_active() or model.publication_pending or not transition.wait_context.is_empty() or not effects.camera.is_empty():return false
   scope=wanted;stage._ot_visual_scope=wanted
   _note("source_live_H251_owner_carried_at_H1_no_page_commit")
   return true
  if not _settle_transition():return false
  # Preserve actual inherited approximate logical pages across visits.
  scope=wanted;stage._ot_visual_scope=wanted;return true
 _reset_model()
 _chapter()._end_transition()
 if not _chapter()._quake_state.is_empty():_chapter()._stop_quake()
 if not stage._previous_data.is_empty():stage._drop_previous()
 # Existing actual legacy pixels remain visible. A blank Stage is visually
 # black; no original source identity is asserted for this boundary.
 if stage._background_data.is_empty():
  stage._set_background({"solid_color":0},{"canvas":[800,600],"rect":[0,0,800,600]},catalog)
 var frame:Dictionary=_chapter()._capture()
 # If a verified source stage previously owned both actual descriptors,
 # keep its real spare and visible page; do not synthesize a copy. Legacy
 # unowned stage may only seed its approximate visible page.
 var owned:bool=not stage._ot_visual_scope.is_empty() and not _chapter()._pending.is_empty()
 var typed_opening:bool=location.get("chapter01_visible_only_admission")==true
 var ranks:=ChapterPortraits.align_capture(location,frame,stage._sprite_data)
 var spare:Dictionary={"background":{},"layers":{},"layouts":{}} if typed_opening else (_chapter()._pending.duplicate(true) if owned else frame.duplicate(true))
 _seed_page(0,frame)
 _seed_page(1,spare)
 if not owned and not typed_opening:
  ChapterPortraits.restore_depth(ranks,model)
 _chapter()._pending=spare
 stage._pending_background={}
 scope=wanted;stage._ot_visual_scope=wanted
 _note("chapter01_actual_visible_page_only_unknown_spare_until_source_reset" if typed_opening else ("actual_source_pages_adopted_with_approximate_motion_model" if owned else "legacy_visible_page_adopted_as_approximate_spare"))
 return true
func _seed_page(group:int,frame:Dictionary)->void:
 extra_layers[group]=frame.get("layers",{}).duplicate(true)
 for key:Variant in extra_layers[group].keys():
  if not str(key).is_valid_int():continue
  var slot:int=int(key)
  if not model._valid(group,slot):continue
  var d:Dictionary=extra_layers[group][key]
  var desc:Dictionary=d.get("asset",{});var asset_key:String=desc.get("asset_key","")
  var geo:Dictionary=desc.get("geometry",{});var native:Vector2i=_vec(geo.get("native_size"));var origin:Vector2i=_vec(geo.get("native_origin"))
  var rect:Variant=d.get("rect")
  if not asset_key.begins_with("OT:CHR.LPK/") or native.x<=0 or native.y<=0 or not rect is Array or rect.size()!=4 \
   or not _number_array(d.get("canvas"),[800,600]) or rect[2]!=native.x or rect[3]!=native.y:continue
  var key_asset:String=asset_key
  if assets.has(key_asset) and assets[key_asset]!=desc:key_asset=key_asset+"@"+JSON.stringify(desc.files).sha256_text()
  var base_desc:Dictionary=desc.duplicate(true);base_desc.erase("ot_portrait_effect_word")
  assets[key_asset]=base_desc
  if not model.set_actor(group,slot,key_asset,origin,native,"preserve",0,int(desc.get("ot_portrait_effect_word",0)) if int(desc.get("ot_portrait_effect_word",0)) in [0,5,6] else 0).get("ok",false):continue
  var a:Dictionary=model.physical[group].slots[slot]
  a.position=Vector2i(roundi(float(rect[0])),roundi(float(rect[1])))
  a.layout=Vector2i(a.position.x-origin.x+400,a.position.y-origin.y)
  a.alpha=clampi(roundi(float(d.get("opacity",1.0))*255),0,255)
  if PortraitFX.valid_word(int(desc.get("ot_portrait_effect_word",0))):a.effect_word=int(desc.get("ot_portrait_effect_word",0))
  extra_layers[group].erase(key)
func _reset_model()->void:
 model=Groups.new();assets={};extra_layers=[{},{}];portrait_zoom_tasks={};lighting=Lighting.new()
func _layer_dict(ix:int)->Dictionary:
 var out:Dictionary=extra_layers[ix].duplicate(true)
 for slot in range(6):
  var a:Dictionary=model.physical[ix].slots[slot]
  if not a.occupied:continue
  if not assets.has(a.asset_key):continue
  var d:Dictionary=assets[a.asset_key].duplicate(true);d.erase("ot_portrait_effect_word")
  if int(a.get("effect_word",0))!=0:d["ot_portrait_effect_word"]=int(a.effect_word)
  var rect:=Rect2i(a.position,a.native_size)
  var z:Dictionary=portrait_zoom_tasks.get(_zoom_key(ix,slot),{})
  if not z.is_empty() and z.renderer_id==a.renderer_id:
   rect=PortraitFX.zoom_rect(a.position,a.native_size,z.factor,clock-z.start_ms,z.duration_ms)
  out[str(slot)]={"asset":d,"rect":[rect.position.x,rect.position.y,rect.size.x,rect.size.y],
   "canvas":[800,600],"z":20-int(a.rank),"opacity":float(a.alpha)/255.0,"clip_to_canvas":true}
 return out
func _layouts(ix:int)->Dictionary:
 var out:Dictionary={}
 for slot in range(6):
  var a:Dictionary=model.physical[ix].slots[slot]
  if a.occupied:out[str(slot)]=[a.layout.x,a.layout.y]
 return out
func _sync_pages()->bool:
 if transition.is_active():return true # composited pages are frozen for this source owner; models tick behind them
 var visible:int=model.visible_index
 var layers:Dictionary=_layer_dict(visible)
 for slot:String in stage._sprite_nodes.keys():
  if not layers.has(slot):stage._destroy_sprite(slot)
 for slot:String in layers:
  var d:Dictionary=layers[slot]
  var args:Dictionary={"slot":slot,"rect":d.rect,"canvas":d.canvas,"z":d.z,"opacity":d.get("opacity",1.0),"clip_to_canvas":d.get("clip_to_canvas",false)}
  var current:Dictionary=stage._sprite_data.get(slot,{})
  if current.get("asset")!=d.asset or current.get("rect")!=d.rect or current.get("canvas")!=d.canvas or current.get("z")!=d.z or not stage._sprite_nodes.has(slot):
   if not stage._show_sprite("stage.sprite_show",args,d.asset,catalog):return false
  else:
   stage._sprite_nodes[slot].modulate.a=args.opacity
 _chapter()._layouts=_layouts(visible)
 var spare:int=model.logical_to_physical[1]
 _chapter()._ensure_pending()
 _chapter()._pending.layers=_layer_dict(spare)
 _chapter()._pending.layouts=_layouts(spare)
 return true
func _events(events:Array)->bool:
 for event:Dictionary in events:
  match event.get("event"):
   "logical_swap":
    if not model.start_publication().get("ok",false):return false
    lighting.swap_logical_groups()
   "physical_swap":
    if not model.finish_publication().get("ok",false):return false
 if not transition.is_active():return _sync_pages()
 return true
# Original +105384 owns the main G829/H251 renderer. A camera stop
# resets only its displacement; unlike a cross it cannot swap pages.
func _end_main_camera_source()->bool:
 if not effects.camera.has("main_H251"):return true
 if transition.is_active():return false # old contradictory snapshot, no guessed native owner
 effects.camera.erase("main_H251")
 effects._sample_cameras(0)
 _note("source_main_H251_camera_H252_cancel_no_page_swap")
 return true
func _settle_transition()->bool:
 if not transition.is_active():return true
 var r:Dictionary=transition.dialogue_return(true,catalog)
 if not r.get("ok",false) or not _events(r.get("events",[])):return false
 _note("source_visual_page_edit_settled_prior_transition")
 return true
func _zoom_key(ix:int,slot:int)->String:return "%d:%d"%[ix,slot]
func _zoom_active(group:int,slot:int)->bool:
 return model._valid(group,slot) and portrait_zoom_tasks.has(_zoom_key(model.logical_to_physical[group],slot))
func _finish_motion(group:int,slot:int)->bool:
 if not model._valid(group,slot):return false
 portrait_zoom_tasks.erase(_zoom_key(model.logical_to_physical[group],slot))
 var r:Dictionary=model.force_motion_end(group,slot)
 return r.get("ok",false)
func _settle_group(group:int)->bool:
 if group not in [0,1]:return false
 for slot:int in range(6):
  if not model.physical[model.logical_to_physical[group]].tasks.has(slot) and not _zoom_active(group,slot):continue
  if not _finish_motion(group,slot):return false
  _note("approx_live_motion_completed_before_page_edit")
 return true
func _clear_group(group:int)->bool:
 if not _settle_group(group):return false
 for slot:int in range(6):
  if not model.clear_actor(group,slot).get("ok",false):return false
 extra_layers[model.logical_to_physical[group]]={}
 return true
func _copy()->bool:
 if not _settle_transition() or not _settle_group(0) or not _settle_group(1):return false
 if not model.copy_front_to_back().get("ok",false):return false
 lighting.copy_front_to_back()
 extra_layers[model.logical_to_physical[1]]=extra_layers[model.logical_to_physical[0]].duplicate(true)
 _chapter()._pending=_chapter()._capture()
 return _sync_pages()
func _actor(args:Dictionary,bindings:Dictionary,callee:int)->Dictionary:
 var group:int=int(args.get("group",-1));var slot:int=int(args.get("slot",-1))
 if not model._valid(group,slot):return _bad("approx_actor_group_slot_invalid")
 var key:String=str(args.get("key",args.get("asset_key","")))
 var desc:Dictionary=bindings.get(key,{})
 if key not in ["","0"] and desc.is_empty():return _bad("approx_actor_media_unbound")
 var source_loader:bool=callee in [82052,115772]
 if source_loader and not desc.is_empty():
  var current:Dictionary=model.physical[model.logical_to_physical[group]].slots[slot]
  var current_asset:Dictionary=assets.get(current.asset_key,{})
  # A new call site can bind the same CHR name with different provenance.
  # The original returns early for the retained clean name before reordering.
  if current.occupied and current.effect_word==0 and current_asset.get("asset_key")==desc.get("asset_key",key):
   return model.set_actor(group,slot,current.asset_key,current.native_origin,current.native_size)
 if not _finish_motion(group,slot):return _bad("approx_actor_motion_unresolved")
 extra_layers[model.logical_to_physical[group]].erase(str(slot))
 if key in ["","0"]:
  return model.clear_actor(group,slot)
 var geo:Dictionary=desc.get("geometry",{})
 var native:Vector2i=_vec(geo.get("native_size"));var origin:Vector2i=_vec(geo.get("native_origin"))
 if native.x<=0 or native.y<=0:return _bad("approx_actor_geometry_invalid")
 # Source key reuse with different selected appearance descriptor is kept as
 # distinct actual media identity rather than replacing an older page.
 if assets.has(key) and assets[key]!=desc:
  key=key+"@"+JSON.stringify(desc.files).sha256_text()
 assets[key]=desc.duplicate(true)
 var default_effect:int=int(args.get("default_effect_word",0))
 if _actual_flags.has("787") and _actual_flags.has("788"):
  var actual:Dictionary=lighting.default_effect_for_new_actor(group,_actual_flags)
  if not actual.get("ok",false):return _bad(actual.get("reason","source_lighting_page_unproved"))
  default_effect=int(actual.effect_word)
 else:
  _note("source_lighting_flags_unbound_normal_color_preview")
 if default_effect not in [0,5,6]:return _bad("approx_portrait_default_effect_unbound")
 var order:String=str(args.get("order","preserve"))
 # Original +0x14084, also called by +0x1c43c, uses +0x14f98 mode 1.
 # On reload it moves the row to rank 0 within its group. Clean reuse keeps rank.
 if source_loader:
  order="front"
 return model.set_actor(group,slot,key,origin,native,order,0,default_effect)
func _motion(args:Dictionary)->Dictionary:
 var group:int=int(args.get("group",-1));var slot:int=int(args.get("slot",-1))
 if not model._valid(group,slot):return _bad("approx_motion_group_slot_invalid")
 if not _finish_motion(group,slot):return _bad("approx_motion_previous_unresolved")
 var text:String=str(args.get("source_text",args.get("motion",args.get("text",""))))
 var plan:Dictionary=Motion.compile_motion(text,int(args.get("default_ms",args.get("duration_ms",0))))
 if not plan.get("ok",false):return _bad("approx_motion_string_unbound")
 return model.start_motion(group,slot,plan,PackedInt32Array(),0,true)
func _portrait_effect(args:Dictionary)->Dictionary:
 var group:int=int(args.get("group",-1));var slot:int=int(args.get("slot",-1));var word:int=int(args.get("effect_word",-1))
 if not model._valid(group,slot):return _bad("source_portrait_effect_slot_invalid")
 var ix:int=model.logical_to_physical[group]
 var a:Dictionary=model.physical[ix].slots[slot]
 if not a.occupied and extra_layers[ix].has(str(slot)):return _bad("source_portrait_effect_legacy_slot_unproved")
 var next:Dictionary=PortraitFX.next_effect(int(a.get("effect_word",0)),word)
 if not next.ok:return next
 if not next.changed:return _ok("source_portrait_effect_early_return")
 # Source records G776 even if no image is bound; new load has own default.
 if not a.occupied:
  a.effect_word=next.word
  return _ok("source_portrait_effect_empty_slot_recorded")
 # Selected image and renderer retained; if another page shares the image,
 # retire that page's old task and split its image+renderer, preserving pixels.
 for other_group:int in range(2):
  var oi:int=model.logical_to_physical[other_group]
  if oi==ix:continue
  for other_slot:int in range(6):
   var b:Dictionary=model.physical[oi].slots[other_slot]
   if not b.occupied or b.image_id!=a.image_id:continue
   if not _finish_motion(other_group,other_slot):return _bad("source_portrait_effect_other_task_unresolved")
   b.image_id=model.next_image_id;model.next_image_id+=1
   b.renderer_id=model.next_renderer_id;model.next_renderer_id+=1
 a.effect_word=next.word
 _note("source_portrait_pixel_kernel_approximated")
 return _ok("source_portrait_mutable_image_applied")

func _portrait_zoom(args:Dictionary,flags:Dictionary,preview_fast_skip:bool=false,option_enabled:Variant=null)->Dictionary:
 if not PortraitFX.zoom_spec(args):return _bad("source_portrait_zoom_mode_unbound")
 var group:int=int(args.group);var slot:int=int(args.slot)
 var ix:int=model.logical_to_physical[group]
 var a:Dictionary=model.physical[ix].slots[slot]
 if not a.occupied and extra_layers[ix].has(str(slot)):return _bad("source_portrait_zoom_legacy_slot_unproved")
 if not a.occupied:return _ok("source_portrait_zoom_empty_slot")
 # Original H208 happens before consulting H9/G914/G915/H564.
 if not _finish_motion(group,slot):return _bad("source_portrait_zoom_previous_task_unresolved")
 if preview_fast_skip or int(flags.get("914",0))!=0 or int(flags.get("915",0))!=0:return _ok("source_portrait_zoom_fast_skip_after_stop")
 if option_enabled==false:return _ok("source_portrait_zoom_option_skip_after_stop")
 if option_enabled==null:_note("source_portrait_zoom_normal_timing_unbound_H9_option")
 # H564 original input state not guessed. Normal preview unless exact input
 # source is bound by host. Pulse timing/center are approximate.
 portrait_zoom_tasks[_zoom_key(ix,slot)]={"renderer_id":a.renderer_id,"physical":ix,"slot":slot,"start_ms":clock,"duration_ms":int(args.duration_ms),"factor":float(args.source_scale),"mode":int(args.mode)}
 _note("source_portrait_zoom_native_curve_and_pivot_approximated")
 if int(args.mode)==1:_note("source_H53_mode1_same_task_type_factor_exact_mode_curve_distinction_approximated")
 return _ok("source_portrait_zoom_registered")

func _bind_prepare_lighting(group:int,args:Dictionary)->bool:
 if args.has("_selected_number") and args.has("_selected_variant"):
  return lighting.bind_numbered(group,int(args._selected_number),int(args._selected_variant)).get("ok",false)
 var helper:int=int(_current_row.get("origin_site",{}).get("callee",-1));var raw:Array=_current_row.get("raw_stack",[])
 if helper==42448 and raw.size()==3 and int(raw[0])==group:
  return lighting.bind_numbered(group,int(raw[2]),int(raw[1])).get("ok",false)
 if helper in [108336,109552] and group==1 and raw.size()==6:
  return lighting.bind_numbered(group,int(raw[5]),int(raw[4])).get("ok",false)
 if helper in [40692,39816,108632,109848,106396,106844]:
  return lighting.bind_named_or_solid(group).get("ok",false)
 lighting.invalidate_unknown_legacy_page(group)
 return true
func _bind_transition_lighting(recipe:Dictionary)->bool:
 var prep:Dictionary=recipe.get("prepare",{})
 if recipe.has("solid_color"):return lighting.bind_named_or_solid(1).get("ok",false)
 if prep.get("kind")=="numbered":return lighting.bind_numbered(1,int(prep.number),int(prep.variant)).get("ok",false)
 if prep.get("kind")=="named":return lighting.bind_named_or_solid(1).get("ok",false)
 return true
func _dynamic_prepare(args:Dictionary,bindings:Dictionary,location:Dictionary)->Dictionary:
 if not _row_dynamic_key.is_empty():return _bad("source_dynamic_selector_multiple_per_site")
 var receipt:Variant=location.get("source_H82_receipt",{})
 if not receipt is Dictionary:return _bad("source_H82_receipt_invalid")
 var choice:Dictionary=dynamic_selector.choose(args,bindings,location,receipt)
 if not choice.get("ok",false):return _bad(choice.get("reason","source_dynamic_selector_failed"))
 _row_dynamic_key=choice.asset_key
 var prepare:Dictionary={"op":"prepare","asset_key":_row_dynamic_key,"group":args.group,"clear":false,
  "_selected_number":args.number,"_selected_variant":args.variant}
 if not _prepare(prepare,bindings):return _bad("source_dynamic_prepare_failed")
 _note(str(choice.fidelity))
 return choice
func _prepare(args:Dictionary,bindings:Dictionary)->bool:
 var group:int=int(args.get("group",1))
 if group not in [0,1] or not _settle_transition():return false
 var bg:Dictionary=_chapter()._background(args,catalog,bindings,true)
 if bg.is_empty():return false
 if group==1:preload("res://formal/ot_numbered_background.gd").prepare_spare(bg,_current_row,scope.get("scene",""))
 if args.get("clear",false)==true and not _clear_group(group):return false
 if group==0:
  if not stage._set_background(bg.asset,bg.args,catalog):return false
 else:
  _chapter()._ensure_pending();_chapter()._pending.background=bg
 if not _bind_prepare_lighting(group,args):return false
 return _sync_pages()
func _plain_present(duration_ms:int)->bool:
 if not _settle_transition() or not _sync_pages():return false
 if not model.start_publication().get("ok",false):return false
 if not _chapter()._present({},float(maxi(0,duration_ms))/1000.0,catalog,{},true):
  model.finish_publication();return false
 model.finish_publication()
 lighting.swap_logical_groups()
 return _sync_pages()
func _flags(flags:Dictionary)->Dictionary:
 var out:Dictionary={"g905":int(flags.get("905",0))}
 for n:String in ["914","915"]:
  if not flags.has(n):_note("normal_preview_timing_without_original_skip_state")
  out["g"+n]=int(flags.get(n,0))
 return out
func _context(location:Dictionary)->Dictionary:
 var provider:Variant=location.get("source_effect_provider")
 if provider is Callable and provider.is_valid():
  var result:Variant=provider.call()
  if result is Dictionary and EffectContext.valid_context(result):return result
 return {}
func _input(location:Dictionary)->Dictionary:
 var ctx:Dictionary=_context(location)
 if not ctx.is_empty():
  var actual:Dictionary=ctx.transition_input.duplicate(true)
  actual["confirm_pressed_edge"]=ctx.H551_new
  actual["left_mouse_pressed_edge"]=ctx.H578_new
  actual["mouse_coordinates_valid"]=ctx.get("mouse_coordinates_valid",false)
  return actual
 var input:Variant=location.get("source_input",{})
 if input is Dictionary and input.get("modifier_mode") in ["ctrl","shift"]:return input
 _note("source_modifier_mode_not_bound_normal_preview")
 return {"modifier_mode":"ctrl","left_ctrl":false,"right_ctrl":false,"left_shift":false,"right_shift":false}
func _effect_args(args:Dictionary,location:Dictionary,flags:Dictionary)->Dictionary:
 var out:Dictionary=args.duplicate(true)
 var callee:int=int(location.get("source_callee",-1))
 var fx:Dictionary=EffectContext.effect_fields(_context(location),flags)
 # Only independently proved helper-specific gates; no broad effect option.
 if callee in [66600,67968,69756,72460,73376,75144,76184,77460,114060,103332] and not fx.is_empty():
  out["effects_enabled"]=fx.effects_enabled
  out["source_cancel_before_option"]=true
 if callee in [66600,67968,69756,76184,77460,112284] and not fx.is_empty():
  out["source_fast_skip"]=fx.source_fast_skip
 if callee==103332 and not fx.is_empty():
  # Original +103332 calls H564 directly, unlike +76184 helper_117168(2).
  out["source_fast_skip"]=int(flags["914"])!=0 or int(flags["915"])!=0 or _context(location).get("H564_held",false)
 if callee in [66600,67968,69756]:out["fast_endpoint_on_skip"]=true
 if callee in [71288,115504] and not fx.is_empty():out["verified_fast_end"]=fx.source_wait_fast_end
 return out
func _transition_op(spec:Dictionary,bindings:Dictionary,location:Dictionary,flags:Dictionary)->Dictionary:
 spec=spec.duplicate(true)
 if spec.has("prepare_asset_key_from"):
  if spec.prepare_asset_key_from!="dynamic_background_prepare" or _row_dynamic_key.is_empty() or not bindings.has(_row_dynamic_key):
   return _bad("source_dynamic_transition_choice_missing")
  spec.erase("prepare_asset_key_from");spec["prepare_asset_key"]=_row_dynamic_key
 if not _settle_transition():return _bad("approx_previous_transition_unsettled")
 var recipe:Dictionary=Recipe.resolve(int(spec.get("helper",0)),spec.get("raw_stack",[]))
 if not recipe.get("ok",false):return _bad("approx_source_transition_recipe_unbound")
 # Complete generic chapter cross if an earlier fallback stage owned it.
 _chapter()._end_transition()
 if not _chapter()._quake_state.is_empty():_chapter()._stop_quake()
 var prep:Dictionary=recipe.get("prepare",{})
 var before:Dictionary=model.snapshot()
 var extras:Array=extra_layers.duplicate(true)
 var pending:Dictionary=_chapter()._pending.duplicate(true)
 if prep.get("kind")=="copy_clear_portraits":
  if not _copy() or not _clear_group(1):return _bad("approx_copy_clear_unresolved")
 elif recipe.has("solid_color") or (not prep.is_empty() and prep.get("kind")!="externally_prepared_portrait"):
  if not _clear_group(1):return _bad("approx_transition_target_clear_unresolved")
 if not _sync_pages():return _bad("approx_transition_page_sync_failed")
 var r:Dictionary=transition.begin_source(spec,catalog,bindings,location,_flags(flags),_input(location),int(clock))
 if not r.get("ok",false):
  model.restore_snapshot(before);extra_layers=extras;_chapter()._pending=pending;_sync_pages()
  return r
 if not _bind_transition_lighting(recipe):return _bad("source_transition_lighting_metadata_unbound")
 if not _events(r.get("events",[])):return _bad("approx_transition_owner_receipts_unresolved")
 _note("transition_gpu_sampling_approximate")
 return r
func _wait_transition(spec:Dictionary,location:Dictionary,flags:Dictionary)->Dictionary:
 if scope.get("scene") in ["s01_14i.sob","s01_14j1.sob"] and effects.camera.has("main_H251"):
  if spec.get("helper")!=105816 or not transition._verify_scope(spec,location) or not Recipe.resolve(105816,spec.get("raw_stack",[])).get("ok",false) or transition.is_active() or not transition.wait_context.is_empty():return _bad("source_main_H251_wait_owner_unproved")
  if flags.get("905")!=0:return _ok("restore_early_return")
  var recipe:Dictionary=Recipe.resolve(105816,spec.raw_stack)
  while stage.is_inside_tree():
   await stage.get_tree().process_frame # native initial and active H253 yields
   if not error.is_empty():return _bad(error)
   if not effects.camera.has("main_H251"):return _ok("source_main_H251_camera_wait_complete")
   var ctx:Dictionary=_context(location)
   if not EffectContext.valid_context(ctx) or not EffectContext.source_flags_valid(flags):return _bad("source_main_H251_wait_fast_context_unbound")
   var fast:bool=recipe.yield_flag!=0 and (int(flags["914"])!=0 or int(flags["915"])!=0 or EffectContext.helper_117168(ctx,2 if recipe.wait_behavior_word==0 else 3)==true)
   if fast:
    if not _end_main_camera_source():return _bad("source_main_H251_camera_wait_cancel_failed")
    await stage.get_tree().process_frame
    return _ok("source_main_H251_camera_wait_fast_complete")
  return _bad("approx_stage_detached")
 var r:Dictionary=transition.begin_source_wait(spec,location,int(flags.get("905",0)))
 if r.get("status")!="yield":
  return _ok(r.get("status","approx_wait_complete")) if r.get("status") in ["complete","restore_early_return"] else _bad(r.get("status","approx_wait_unbound"))
 while stage.is_inside_tree():
  await stage.get_tree().process_frame
  if not error.is_empty():return _bad(error)
  r=transition.poll_source_wait(location,_input(location),catalog)
  if not _events(r.get("events",[])):return _bad("approx_wait_owner_unresolved")
  if r.get("status")=="complete":return _ok("approx_transition_wait_complete")
  if r.get("status") not in ["yield","waiting","poll","wait"]:return _bad(str(r.get("status","approx_wait_unknown")))
 return _bad("approx_stage_detached")
func _stage_visual(args:Dictionary,bindings:Dictionary,location:Dictionary)->Dictionary:
 var op:String=args.get("op","")
 match op:
  "prepare","shot":
   if not _prepare(args,bindings):return _bad("approx_stage_prepare_failed")
   if op=="shot" and not _plain_present(int(args.get("duration_ms",0))):return _bad("approx_stage_present_failed")
  "copy":
   if not _copy():return _bad("approx_stage_copy_failed")
  "clear_back":
   if not _settle_transition() or not _clear_group(1) or not _sync_pages():return _bad("approx_stage_clear_failed")
  "present":
   if not _plain_present(int(args.get("duration_ms",0))):return _bad("approx_stage_present_failed")
  "clear":
   if not _copy() or not _clear_group(1) or not _sync_pages() or not _plain_present(int(args.get("duration_ms",0))):return _bad("approx_stage_clear_failed")
  "wait","wait_actor":
   if op=="wait":
    while transition.is_active() and stage.is_inside_tree():
     await stage.get_tree().process_frame
     if not error.is_empty():return _bad(error)
    await stage._wait_tween("chapter01:transition")
    if args.get("include_quake",true):
     if effects.camera.has("main_H251") and int(effects.camera["main_H251"].duration_ms)>=0:
      while effects.camera.has("main_H251") and stage.is_inside_tree():await stage.get_tree().process_frame
   else:
    var slot:int=int(args.get("slot",0))
    while model.physical[model.logical_to_physical[0]].tasks.has(slot) and stage.is_inside_tree():await stage.get_tree().process_frame
  "flash":
   if not _settle_transition():return _bad("approx_flash_transition_unsettled")
   return await _chapter().apply(args,catalog)
  "haze_begin","haze_end","haze_stop","quake","quake_end","noise_begin","noise_end","background_process_word","background_pan_absolute","background_pan_motion","camera_shake_begin","camera_shake_wait","camera_shake_cancel","background_wait","background_cancel":
   if not _settle_transition():return _bad("approx_effect_transition_unsettled")
   var live:Dictionary=location.duplicate(true);live["actual_source_flags"]=_actual_flags.duplicate(true)
   return await effects.apply(_effect_args(args,location,_actual_flags),catalog,live)
  _:
   return _bad("approx_stage_op_unbound:"+op)
 return _ok()
func _dispatch(operation:Dictionary,location:Dictionary,flags:Dictionary)->Dictionary:
 var method:String=operation.method
 var args:Dictionary=operation.args
 var bindings:Dictionary=operation.get("bindings",{})
 var callee:int=int(_current_row.get("origin_site",{}).get("callee",-1))
 # Only reviewed native +105384 call paths; no generic edge/prepare cancel.
 var finalizes_main:bool=(method=="copy_front_to_back" and callee in [33788,115772]) or (method=="background_effect" and callee in [112284,65872,75144]) or (method=="place" and callee==95508) or (method=="transition" and callee==116144)
 if scope.get("scene") in ["s01_14i.sob","s01_14j1.sob"] and finalizes_main and not _end_main_camera_source():return _bad("source_main_H251_conflicting_owner")
 if method=="transition":return _transition_op(args.spec,bindings,location,flags)
 if method=="transition_wait":return await _wait_transition(args.spec,location,flags)
 if method=="stage_visual":return await _stage_visual(args,bindings,location)
 if method=="background_effect":
  if not _settle_transition():return _bad("approx_effect_transition_unsettled")
  var live:Dictionary=location.duplicate(true);live["actual_source_flags"]=flags.duplicate(true)
  var fxargs:Dictionary=_effect_args(args,location,flags)
  if args.get("op") in ["background_named_camera_path","background_ancillary_camera_path"]:
   if args.get("source_kind","named")=="bound_base":
    if not bindings.is_empty():return _bad("source_bound_base_camera_foreign_binding")
   else:
    var key:String=str(args.get("named_asset_key",""))
    if not bindings.has(key):return _bad("source_named_camera_binding_missing")
    fxargs["named_descriptor"]=bindings[key].duplicate(true)
  return await effects.apply(fxargs,catalog,live)
 if method=="dynamic_background_prepare":return _dynamic_prepare(args,bindings,location)
 if method=="short_pause":
  var duration:=int(args.get("duration_ms",-1))
  if duration<0:return _bad("approx_source_pause_duration_unbound")
  var until:float=clock+duration
  _note("source_short_pause_normal_timing_approximation")
  while clock<=until and stage.is_inside_tree():
   var skip:Variant=EffectContext.pause_input(_context(location),flags,bool(args.get("system_mode",false)))
   if skip==null:return _bad("source_pause_input_unbound")
   if skip==true:break
   await stage.get_tree().process_frame
  return _ok("approx_short_pause_complete")
 if method=="noop":return _ok()
 if method=="wait_motion":
  var group:int=int(args.get("group",-1));var slot:int=int(args.get("slot",-1))
  if not model._valid(group,slot):return _bad("approx_wait_motion_slot_invalid")
  if args.get("source_yield_before_query",true):await stage.get_tree().process_frame
  while (model.physical[model.logical_to_physical[group]].tasks.has(slot) or _zoom_active(group,slot)) and stage.is_inside_tree():
   await stage.get_tree().process_frame
   if not error.is_empty():return _bad(error)
  return _ok("approx_motion_wait_complete")
 if not _settle_transition():return _bad("approx_portrait_previous_transition_unsettled")
 var r:Dictionary
 match method:
  "actor":r=_actor(args,bindings,callee)
  "place":r=model.place(int(args.get("group",-1)),int(args.get("slot",-1)),int(args.get("placement",0)),int(args.get("offstage",0)))
  "layer":r=model.set_layer(int(args.get("group",-1)),int(args.get("slot",-1)),str(args.get("direction","")))
  "motion":r=_motion(args)
  "portrait_effect":r=_portrait_effect(args)
  "portrait_zoom":
   var fx:Dictionary=_effect_args(args,location,flags)
   r=_portrait_zoom(args,flags,fx.get("source_fast_skip",false),fx.get("effects_enabled",null))
  "force_motion_end":r=_ok("source_motion_force_end") if _finish_motion(int(args.get("group",-1)),int(args.get("slot",-1))) else _bad("source_motion_force_end_failed")
  "copy_front_to_back":r=_ok() if _copy() else _bad("approx_copy_failed")
  "clear_group":r=_ok() if _clear_group(int(args.get("group",-1))) else _bad("approx_clear_failed")
  _:return _bad("approx_method_unbound:"+method)
 if r.get("ok",false) and not _sync_pages():return _bad("approx_portrait_render_failed")
 return r
static func _asset_matches(actual:Dictionary,wanted:Dictionary)->bool:
 return not wanted.get("files",{}).is_empty() and actual.get("files",{})==wanted.get("files",{}) \
  and actual.get("operation","file")==wanted.get("operation","file") and actual.get("geometry",{})==wanted.get("geometry",{}) \
  and actual.get("runtime_binding")==wanted.get("runtime_binding")
static func _number_array(a:Variant,b:Variant)->bool:
 if not a is Array or not b is Array or a.size()!=b.size():return false
 for i:int in range(a.size()):
  if not (a[i] is int or a[i] is float) or not is_equal_approx(float(a[i]),float(b[i])):return false
 return true
static func prior_ok(stage,row:Dictionary,location:Dictionary,actual_catalog,owner=null)->bool:
 var p:Dictionary=row.prior
 if not stage._sprite_nodes.is_empty() or not stage._sprite_data.is_empty() or not stage._pending_background.is_empty() \
  or not stage._previous_data.is_empty() or not stage._eye_asset.is_empty() or not is_zero_approx(stage._fade.color.a):return false
 if not stage._ot_visual_scope.is_empty() and (owner==null or not owner.active() or owner.scope!=stage._ot_visual_scope or owner.scope!={"source":"OT","scene":location.scene,"visit_id":location.visit_id}):return false
 for tween:Variant in stage._tweens.values():
  if is_instance_valid(tween) and tween.is_valid() and tween.is_running():return false
 if owner!=null and (owner.transition.is_active() or not owner.effects.camera.is_empty()):return false
 if stage._chapter01!=null:
  var c=stage._chapter01
  if not c._transition.is_empty() or not c._prior.is_empty() or not c._quake_state.is_empty() or not is_zero_approx(c._flash.color.a):return false
  for frame:Dictionary in [stage._background_data,c._pending.get("background",{})]:
   for key:Variant in frame.get("args",{}):
    if str(key).begins_with("source_") and str(key)!="source_group":return false
    if str(key)=="ot_approx_bg_effects" and not frame.args[key].is_empty():return false
 var state:Dictionary=stage._background_data
 var asset:Dictionary=state.get("asset",{})
 if p.has("source_descriptor"):
  var d:Dictionary=p.source_descriptor;var geo:Dictionary=d.geometry
  var rect:Array=[geo.native_origin[0],geo.native_origin[1],geo.native_size[0],geo.native_size[1]]
  if _asset_matches(asset,d) and _number_array(state.get("args",{}).get("canvas"),[800,600]) and _number_array(state.get("args",{}).get("rect"),rect):
   if asset.get(Pictures.MARKER)==true:
    return actual_catalog.texture(asset)!=null
   var bytes_ok:=true
   for path:String in d.files.values():
    var local:String=actual_catalog.physical_path(path)
    if local.is_empty() or not FastArt.exists(local) or FastArt.source_sha(local)!=path.get_file().get_basename():bytes_ok=false
   if bytes_ok and actual_catalog.texture(d)!=null:return true
 if row.has("_prior_action"):
  var original:Dictionary=row._prior_action
  var resolved:Dictionary=actual_catalog.find({"source":"OT","scene":location.scene,"step":original.id},original.media,"image",false)
  if resolved.get("reference",{}).get("product_asset")==p.legacy_product_asset:
   var d:Dictionary=actual_catalog.descriptor(resolved)
   if _asset_matches(asset,d) and state.get("args",{})==original.args and actual_catalog.texture(d)!=null:return true
 return false
func _pair_context(location:Dictionary)->Dictionary:
 return {"source":"OT","scene":location.scene,"visit_id":location.visit_id,"epoch":location.epoch}
func _pending_target()->Dictionary:
 return transition.active.get("new_frame",{}).get("background",{}).duplicate(true) if transition.is_active() else stage._background_data.duplicate(true)
func _pair_wait_ready(row:Dictionary,location:Dictionary)->bool:
 if _paired_pending.is_empty() or _paired_pending.get("shot_id")!=row.paired_shot_id or _paired_pending.get("wait_id")!=row.id \
  or _paired_pending.get("context")!=_pair_context(location) or _paired_pending.get("instance")!=stage.get_instance_id() \
  or scope!=_scope(location) or stage._ot_visual_scope!=scope or transition.port.clock.serial!=_paired_pending.owner:return false
 if transition.is_active():
  return transition.active.get("owner")==_paired_pending.owner and transition.active.get("new_frame",{}).get("background",{})==_paired_pending.target
 return stage._background_data==_paired_pending.target and stage._sprite_nodes.is_empty()
func _pair_fallback(reason:String,row:Dictionary)->Dictionary:
 return {"ok":true,"status":"ot_stage_approx_fallback","reason":reason,"program_id":row.id}
var _suffix_stage_attested:Dictionary={}
func _suffix_stage_context(row:Dictionary,location:Dictionary)->Dictionary:
 var m:Dictionary=row.get("source_suffix_scope",{})
 return {"scene":location.scene,"epoch":location.epoch,"visit_id":location.visit_id,"seed_id":m.get("seed_id"),"seed_wait_id":m.get("seed_wait_id"),"instance":stage.get_instance_id()}

# An all-ages handoff has no surviving picture from the protected interval.
# Require a bound, independent background and verify its actual target on
# the matching wait. Neither action certifies the original suffix owner.
func _age_pair_role(row:Dictionary,location:Dictionary,pair:Dictionary)->String:
 if pair.get("scene")!=location.scene or pair.get("epoch")!=location.epoch or pair.get("visit")!=location.visit_id \
  or row.id!=location.step or pair.get("prior")!=row.get("approx_source_predecessor") \
  or pair.get("scope")!=row.get("source_suffix_scope") or row.operations.size()!=1:return ""
 var op:Dictionary=row.operations[0]
 var spec:Dictionary=op.args.get("spec",{})
 if row.id==pair.get("first") and op.method=="transition" and spec.get("helper")==108336 and row.approx_chain==[]:
  var key:String=spec.get("prepare_asset_key","")
  if key.begins_with("OT:PIC.LPK/bg") and op.get("bindings",{}).has(key) \
   and not spec.has("prepared_by_source") and not spec.has("prepare_asset_key_from"):return "age_shot"
 if row.id==pair.get("wait") and op.method=="transition_wait" and spec.get("helper")==105816 \
  and row.approx_chain==[pair.get("first")]:return "age_wait"
 return ""

# Only the source-proved post-menu group0 wait. No adopting/rebinding pages or
# completing an unrelated transition, and no successful unknown-owner receipt.
func post_choice_admission(location:Dictionary)->Dictionary:
 if _busy or not stage.is_inside_tree() or stage._paused or not active() or scope!=_scope(location) or stage._ot_visual_scope!=scope or location.get("scene")!="s01_02c.sob" or location.get("step")!="native-choice-15612" or _context(location).is_empty():return {}
 if _post_choice_receipt.is_empty() or _post_choice_receipt.get("epoch")!=location.get("epoch") or _post_choice_receipt.get("visit_id")!=location.get("visit_id"):return {}
 var task:Dictionary=effects._state(effects._entry(0)).get("task",{})
 if not effects._has_timed_task(0) or task.get("post_choice_source_registration")!=_post_choice_receipt.get("ticket"):return {}
 return _post_choice_receipt.duplicate(true)
func await_post_choice_background(location:Dictionary,flags:Dictionary,actual_catalog,admission:Dictionary)->Dictionary:
 if admission.is_empty() or admission!=post_choice_admission(location):
  return _bad("ot_post_choice_live_background_owner_unbound")
 if _busy or not stage.is_inside_tree() or stage._paused or not active() or scope!=_scope(location) or stage._ot_visual_scope!=scope or location.get("scene")!="s01_02c.sob" or location.get("step")!="native-choice-15612":
  return _bad("ot_post_choice_live_background_owner_unbound")
 if not EffectContext.source_flags_valid(flags) or flags.get("905")!=0 or _context(location).is_empty():return _bad("ot_post_choice_source_flags_or_options_unbound")
 var ctx:Dictionary=location.duplicate(true);ctx.source_guard_verified=true;ctx.source_callee=71288;ctx.actual_source_flags=flags.duplicate(true)
 _busy=true
 var receipt:Dictionary=await effects.apply(_effect_args({"op":"background_wait","group":0},ctx,flags),actual_catalog,ctx)
 _busy=false
 if not stage.is_inside_tree() or scope!=_scope(location) or stage._ot_visual_scope!=scope:return _bad("ot_post_choice_background_owner_released")
 return receipt

func run(row:Dictionary,location:Dictionary,actual_flags:Dictionary,actual_catalog)->Dictionary:
 if _busy or not stage.is_inside_tree() or stage._paused:return {"ok":true,"status":"ot_stage_approx_fallback","reason":"approx_stage_not_available"}
 if not actual_flags.has("905"):return {"ok":true,"status":"ot_stage_approx_fallback","reason":"approx_source_restore_flag_unbound"}
 if int(actual_flags["905"])!=0:return {"ok":true,"status":"ot_stage_approx_fallback","reason":"source_restore_gate_not_visual"}
 var callee:int=int(row.get("origin_site",{}).get("callee",-1))
 var need_options:bool=callee in [66600,67968,69756,72460,73376,75144,76184,77460,114060,112284,71288,115504,116536,103332]
 for item:Dictionary in row.get("operations",[]):
  if item.get("method") in ["transition","transition_wait","short_pause","portrait_zoom"]:need_options=true
 if need_options and (not EffectContext.source_flags_valid(actual_flags) or _context(location).is_empty()):
  return {"ok":true,"status":"ot_stage_approx_fallback","program_id":row.id,"reason":"source_reference_options_or_flags_unbound"}
 if not _paired_pending.is_empty() and _paired_pending.context!=_pair_context(location):_paired_pending={}
 var suffix:Dictionary=row.get("source_suffix_scope",{})
 var role:String=suffix.get("role","")
 if location.has("age_visual_pair"):
  if role!="member":return _pair_fallback("unexpected_age_visual_pair",row)
  role=_age_pair_role(row,location,location.age_visual_pair)
  if role.is_empty():return _pair_fallback("invalid_age_visual_pair",row)
  suffix={"seed_id":location.age_visual_pair.first,"seed_wait_id":location.age_visual_pair.wait}
 if not role.is_empty():
  if role in ["seed_prefix","seed","age_shot"]:
   if not _paired_pending.is_empty():return _pair_fallback("approx_suffix_previous_owner_unsettled",row)
   _suffix_stage_attested={}
  if role in ["seed_wait","age_wait"] and not _pair_wait_ready({"id":row.id,"paired_shot_id":suffix.seed_id},location):
   _paired_pending={};_suffix_stage_attested={}
   return _pair_fallback("approx_suffix_seed_receipt_missing",row)
  if role=="member" and (_suffix_stage_attested!=_suffix_stage_context(row,location) or scope!=_scope(location) or stage._ot_visual_scope!=scope):
   _suffix_stage_attested={}
   return _pair_fallback("approx_suffix_live_stage_owner_missing",row)
 elif not _suffix_stage_attested.is_empty():
  _suffix_stage_attested={}
 if row.has("paired_shot_id") and not _pair_wait_ready(row,location):
  return _pair_fallback("approx_pair_shot_receipt_missing",row)
 if row.has("_paired_wait_id"):
  if not _paired_pending.is_empty():return _pair_fallback("approx_pair_previous_pending",row)
  if not prior_ok(stage,row,location,actual_catalog,self):return _pair_fallback("approx_pair_prior_unproved",row)
 catalog=actual_catalog
 if not _adopt(location):return {"ok":true,"status":"ot_stage_approx_fallback","reason":"approx_stage_entry_unresolved"}
 var ctx:Dictionary=location.duplicate(true);ctx.source_guard_verified=true;ctx["source_callee"]=callee
 _current_row=row;_actual_flags=actual_flags.duplicate(true);_row_dynamic_key="";error=""
 _busy=true
 var receipts:Array=[]
 for operation:Dictionary in row.operations:
  var r:Dictionary=await _dispatch(operation,ctx,actual_flags)
  receipts.append({"method":operation.method,"status":r.get("status",r.get("reason",""))})
  if not r.get("ok",false):
   _busy=false
   if row.has("paired_shot_id") or not role.is_empty():_paired_pending={}
   if not role.is_empty():_suffix_stage_attested={}
   error=str(r.get("status",r.get("reason","approx_visual_operation_unavailable")))
   return {"ok":true,"status":"ot_stage_approx_fallback","program_id":row.id,"reason":error,"receipts":receipts}
 _busy=false
 if row.has("_paired_wait_id"):
  _paired_pending={"shot_id":row.id,"wait_id":row._paired_wait_id,"context":_pair_context(location),"instance":stage.get_instance_id(),
   "owner":transition.port.clock.serial,"target":_pending_target()}
 if row.has("paired_shot_id"):
  var matched:bool=not transition.is_active() and _pair_wait_ready(row,location)
  _paired_pending={}
  if not matched:return _pair_fallback("approx_pair_wait_endpoint_unproved",row)
 # Capture only the actual successful source group0 background motion
 # registration before this specific menu. The task tag survives page
 # transport but the ephemeral owner receipt never survives restore/reset.
 if row.id=="ot-approx:s01_02c.sob:14476" and row.get("origin_site",{}).get("offset")==14476 and callee==66600 and location.get("scene")=="s01_02c.sob" and row.operations.size()==1 and row.operations[0].get("method")=="background_effect" and row.operations[0].get("args",{}).size()==4 and row.operations[0].args.get("op")=="background_motion_string" and row.operations[0].args.get("group")==0 and row.operations[0].args.get("text")=="a0 l" and row.operations[0].args.get("duration_ms")==5000:
  _post_choice_receipt={}
  if effects._has_timed_task(0):
   var task:Dictionary=effects._state(effects._entry(0)).get("task",{})
   _post_choice_serial+=1
   var ticket:String="%s:%s:%s:%s"%[stage.get_instance_id(),location.get("epoch"),location.get("visit_id"),_post_choice_serial]
   task["post_choice_source_registration"]=ticket
   _post_choice_receipt={"ticket":ticket,"source":"OT","scene":"s01_02c.sob","step":"native-choice-15612","source_registration_pc":14476,"epoch":location.get("epoch"),"visit_id":location.get("visit_id")}
 var result:Dictionary={"ok":true,"status":"ot_stage_approx_complete","program_id":row.id,"fidelity":"approximate_preview","receipts":receipts,"approximation_notes":approximation_notes.duplicate()}
 if role in ["seed","age_shot"]:
  _suffix_stage_attested={}
  _paired_pending={"shot_id":row.id,"wait_id":suffix.seed_wait_id,"context":_pair_context(location),"instance":stage.get_instance_id(),"owner":transition.port.clock.serial,"target":_pending_target()}
  if _paired_pending.target.is_empty():_paired_pending={};return _pair_fallback("approx_suffix_target_unbound",row)
  if role=="seed":result["suffix_seed_started"]=suffix.seed_wait_id
 elif role in ["seed_wait","age_wait"]:
  var matched:bool=not transition.is_active() and _pair_wait_ready({"id":row.id,"paired_shot_id":suffix.seed_id},location)
  _paired_pending={}
  if not matched:_suffix_stage_attested={};return _pair_fallback("approx_suffix_settled_target_unproved",row)
  if role=="seed_wait":
   _suffix_stage_attested=_suffix_stage_context(row,location)
   result["suffix_seed_settled"]=suffix.seed_id
 return result
func tick(delta:float)->void:
 if not active() or catalog==null or stage._paused:return
 clock+=maxf(0,delta)*1000.0
 var changed:=not portrait_zoom_tasks.is_empty()
 for key:Variant in portrait_zoom_tasks.keys():
  var task:Dictionary=portrait_zoom_tasks[key]
  var a:Dictionary=model.physical[int(task.physical)].slots[int(task.slot)]
  if not a.occupied or a.renderer_id!=task.renderer_id or clock-task.start_ms>=task.duration_ms:portrait_zoom_tasks.erase(key)
 for ix:int in range(2):
  if not model.physical[ix].tasks.is_empty():changed=true
  for r:Dictionary in model.tick_physical(ix,int(clock)):
   if not r.receipt.get("ok",false) or not r.receipt.get("numeric_complete",false):error="approx_motion_numeric_sample_failed"
 if transition.is_active():
  var t:Dictionary=transition.draw(int(clock),catalog)
  if not t.get("ok",false) or not _events(t.get("events",[])):error="approx_transition_frame_failed"
 elif changed:
  if not _sync_pages():error="approx_motion_render_failed"
 effects.tick(delta)
 if transition.is_active():transition.advance_effect_pages(maxf(0,delta)*1000.0,catalog)
func background_relaid()->void:
 if active():effects.background_relaid()
func layout_reset()->void:
 transition.layout()
 if active():effects.layout_reset()
func snapshot()->Dictionary:
 if not active():return {}
 return {"schema":"wingless-ot-approx-stage-state/1","scope":scope.duplicate(true),"clock_ms":clock,
  "model":model.snapshot(),"assets":assets.duplicate(true),"extra_layers":extra_layers.duplicate(true),"transition":transition.snapshot(int(clock)),
  "effects":effects.snapshot(),"dynamic_selector":dynamic_selector.snapshot(),"source_lighting":lighting.snapshot(),"portrait_zoom_tasks":portrait_zoom_tasks.duplicate(true),"fidelity":"approximate_preview","notes":approximation_notes.duplicate()}
func _valid_saved_zoom(task:Dictionary)->bool:
 var mode:int=int(task.get("mode",0));var scale:float=float(task.get("factor",0))
 return (mode==0 and scale in [1.3,1.5,1.8,2.0]) or (mode==1 and int(task.get("slot",-1))==1 and scale==2.5)

func restore(value:Dictionary,actual_catalog)->bool:
 _post_choice_receipt={}
 _paired_pending={};_suffix_stage_attested={}
 if value.get("schema")!="wingless-ot-approx-stage-state/1" or not value.get("scope") is Dictionary or value.scope!=stage._ot_visual_scope \
  or not value.get("assets") is Dictionary or not value.get("extra_layers") is Array or value.extra_layers.size()!=2:
  return false
 catalog=actual_catalog
 if not model.restore_snapshot(value.get("model",{})):return false
 assets=value.assets.duplicate(true);extra_layers=value.extra_layers.duplicate(true);scope=value.scope.duplicate(true)
 clock=float(value.get("clock_ms",0));approximation_notes=value.get("notes",[]).duplicate()
 var saved:Variant=value.get("portrait_zoom_tasks",{})
 if not saved is Dictionary:return false
 portrait_zoom_tasks={}
 for key:Variant in saved:
  var task:Variant=saved[key]
  if not task is Dictionary or int(task.get("physical",-1)) not in [0,1] or int(task.get("slot",-1)) not in range(6) or key!=_zoom_key(int(task.physical),int(task.slot)):return false
  var a:Dictionary=model.physical[int(task.physical)].slots[int(task.slot)]
  if not a.occupied or a.renderer_id!=task.get("renderer_id") or task.get("duration_ms")!=300 or not _valid_saved_zoom(task) or float(task.get("start_ms",-1))<0 or float(task.start_ms)>clock:return false
  portrait_zoom_tasks[key]=task.duplicate(true)
 var tr:Dictionary=transition.restore(value.get("transition",{}),catalog,int(clock),scope)
 if not tr.get("ok",false):
  # Keep the actual serialized visible Stage rather than invent a native
  # phase. This is an explicit degraded preview restore, not exact parity.
  transition.reset();model.finish_publication();_reset_model();extra_layers[0]=_chapter()._capture().layers;extra_layers[1]=extra_layers[0].duplicate(true)
  _chapter()._pending=_chapter()._capture()
  _note("unresolved_approx_transition_snapshot_retains_visible_stage")
 if value.has("dynamic_selector") and not dynamic_selector.restore(value.dynamic_selector):return false
 if value.has("source_lighting") and not lighting.restore(value.source_lighting):return false
 if not effects.restore(value.get("effects",{}),catalog):_note("approx_effect_snapshot_unavailable")
 return true

func repair_amulet_bookmark(reference: Dictionary) -> void:
 # These lines follow CIN056's load at 11744 and precede the explicit
 # ASU05C reorder at 12472. Older saves can retain the original slot ranks.
 if reference.get("source") != "OT" or reference.get("scene") != "s01_02c.sob" \
   or reference.get("step") not in ["line-260", "line-263", "line-265"] \
   or not reference.get("visit_id") is String or scope != _scope(reference) \
   or model.publication_pending or transition.is_active() \
   or model.logical_to_physical[0] != model.visible_index:
  return
 var actor: Dictionary = model.slot_state(0, 0)
 var amulet: Dictionary = model.slot_state(0, 3)
 if not actor.occupied or not amulet.occupied or actor.rank != 0 or amulet.rank != 3:
  return
 var actor_layer: Dictionary = stage._sprite_data.get("0", {})
 var amulet_layer: Dictionary = stage._sprite_data.get("3", {})
 var actor_asset: Dictionary = assets.get(actor.asset_key, {})
 var amulet_asset: Dictionary = assets.get(amulet.asset_key, {})
 if stage._sprite_data.size() != 2 or actor_layer.get("z") != 20 or amulet_layer.get("z") != 17 \
   or not _matches_amulet_bookmark_layer(actor_asset, actor_layer.get("asset", {}), "OT:CHR.LPK/asu05a.elg", 11564) \
   or not _matches_amulet_bookmark_layer(amulet_asset, amulet_layer.get("asset", {}), "OT:CHR.LPK/cin056.elg", 11744):
  return
 model.set_layer(0, 3, "front")
 actor_layer["z"] = 20 - int(model.slot_state(0, 0).rank)
 amulet_layer["z"] = 20
 stage._sort_layers()

static func _matches_amulet_bookmark_layer(model_asset: Dictionary, drawn_asset: Dictionary,
  asset_key: String, site: int) -> bool:
 var request: Dictionary = model_asset.get("image_selection_request", {})
 return model_asset.get("asset_key") == asset_key and drawn_asset.get("asset_key") == asset_key \
  and request.get("source") == "OT" and request.get("scene") == "s01_02c.sob" \
  and request.get("asset_key") == asset_key and request.get("site") == site \
  and drawn_asset.get("image_selection_request") == request and _asset_matches(drawn_asset, model_asset)

func abandon_pair()->void:
 _paired_pending={};_suffix_stage_attested={}
func release_for_legacy()->void:
 if not active():return
 # Exact entry repair/restore can transfer Stage ownership before this
 # hook runs. Never commit a former approximate overlay into that owner.
 var owns:bool=stage._ot_visual_scope==scope
 if owns:_settle_transition()
 reset(true)
 if owns:stage._ot_visual_scope={}
func reset(keep_selector:bool=false)->void:
 _post_choice_receipt={}
 transition.reset();effects.clear();_reset_model()
 if not keep_selector:dynamic_selector.reset()
 _row_dynamic_key="";_current_row={};_actual_flags={}
 scope={};clock=0;approximation_notes=[];error="";_busy=false;_paired_pending={};_suffix_stage_attested={}
