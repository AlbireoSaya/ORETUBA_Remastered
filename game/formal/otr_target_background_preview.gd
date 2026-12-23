extends RefCounted
const FastArchive := preload("res://fast/archive.gd")
## Original source parameters over actual old target visible frame only.
## No native spare, source actor state, source owner receipt or flag writes.
const Renderer=preload("res://formal/otr_stage_renderer.gd")
const Preview=preload("res://formal/otr_effect_preview.gd")
const FILE="presentation-otr-target-background-preview-v1.json"
const SHA="73a627324b723766daf424d8fc8a7fabc701d1d4638b1772e66213e5d2ce00bd"
const TWEEN="otr_target_background_preview"
var rows:Dictionary={}
var stage
var renderer
var owner:Dictionary={}
var last_error:=""
func _hash(b:PackedByteArray)->String:
 var h=HashingContext.new();h.start(HashingContext.HASH_SHA256);h.update(b);return h.finish().hex_encode()
func _same(a:Variant,b:Variant)->bool:
 if (a is int or a is float)and(b is int or b is float):return is_finite(float(a))and is_finite(float(b))and float(a)==float(b)
 if a is Dictionary and b is Dictionary:
  if a.size()!=b.size():return false
  for k:Variant in a:
   if not b.has(k)or not _same(a[k],b[k]):return false
  return true
 if a is Array and b is Array:
  if a.size()!=b.size():return false
  for i:int in a.size():
   if not _same(a[i],b[i]):return false
  return true
 return a==b
func _bad_config(reason:String)->bool:rows={};last_error=reason;return false
func configure(root:String)->bool:
 rows={};last_error="";var p:=root.path_join(FILE)
 if not FastArchive.file_exists(p):return true
 if FastArchive.get_sha256(p)!=SHA:return _bad_config("target_background_program_pin_unverified")
 var q:Variant=JSON.parse_string(FastArchive.get_file_as_string(p));var m:Variant=JSON.parse_string(FastArchive.get_file_as_string(root.path_join("执行稿/r07/manifest.json")))
 if not q is Dictionary or q.get("schema")!="otr-target-background-preview/1"or not m is Dictionary or q.get("scene_tree_sha256")!=m.get("scene_tree_sha256")or not q.get("rows")is Array or q.rows.size()!=14:return _bad_config("target_background_program_scope_invalid")
 var scenes:Dictionary={};var originals:Dictionary={}
 for s:Dictionary in m.scenes:
  if s.source=="OTR":scenes[s.scene]=s.sha256
 for r:Dictionary in q.rows:
  if r.get("candidate_status")!="target_preview_candidate"or r.get("formal_source_admission")!=false or r.get("native_page_custody")!=false or r.get("original_clear_all_spare")!=true or r.get("full_source_gap_known")!=true or r.get("relative_old_audio_order_exact")!=true or scenes.get(r.scene)!=r.scene_sha256:return _bad_config("target_background_source_scope_invalid")
  if not originals.has(r.scene):
   var raw:=root.path_join("otr-donors").path_join(r.scene)
   if not FastArchive.file_exists(raw)or FastArchive.get_sha256(raw)!=r.source_sha256:return _bad_config("target_background_original_source_missing")
   originals[r.scene]=FastArchive.get_file_as_bytes(raw)
  var s:Dictionary=r.source_subspan;var b:PackedByteArray=originals[r.scene].slice(int(s.start),int(s.end))
  if _hash(b)!=s.sha256:return _bad_config("target_background_source_subspan_invalid")
  var cursor:=int(s.start)
  for x:Dictionary in s.records:
   var site:Dictionary=x.origin_site;var rr:PackedByteArray=originals[r.scene].slice(int(site.start),int(site.end))
   if int(site.start)!=cursor or _hash(rr)!=site.sha256 or rr.hex_encode()!=x.source_record_hex or x.get("source_condition",{}).get("kind")!="always":return _bad_config("target_background_source_partition_invalid")
   cursor=int(site.end)
  var key:String=r.scene+"/"+r.old_target_pin.id
  if rows.has(key)or cursor!=int(s.end)or r.source_wait_policy not in ["none","immediate"]:return _bad_config("target_background_exact_owner_invalid")
  rows[key]=r
 return true
func _fallback(reason:String)->Dictionary:return {"applied":false,"reason":reason}
func _scope(loc:Dictionary,action:Dictionary,r:Dictionary)->bool:
 var c:Dictionary=action.get("otr_target_preview_context",{});var old:Dictionary=r.old_target_pin
 if loc.get("source")!="OTR"or loc.get("scene")!=r.scene or loc.get("step")!=old.id or c.get("schema")!="otr-target-preview-fresh-owner/1"or c.get("source")!="OTR"or c.get("scene")!=r.scene or c.get("epoch")!=loc.get("epoch")or c.get("visit_id")!=loc.get("visit_id")or not c.get("source_owner")is String or c.source_owner.is_empty()or c.get("manual_predecessor")!=r.source_previous_line:return false
 for k:String in ["id","kind","command","wait","priority","origin","args","media"]:
  if not _same(action.get(k),old.get(k)):return false
 return true
func _rect(node:TextureRect)->Array:
 var factor:=minf(stage.size.x/800.0,stage.size.y/600.0)
 if factor<=0.0:return []
 var off:Vector2=(stage.size-Vector2(800,600)*factor)*0.5
 var v:Vector2=(node.global_position-stage.global_position-off)/factor;var z:Vector2=node.size/factor
 return [v.x,v.y,z.x,z.y]
func _actual_old_frame()->Dictionary:
 var frame:Dictionary=stage._chapter_visual()._capture()
 if frame.get("background",{}).is_empty()or not stage._background.visible or stage._background.texture==null or stage._background.material!=null:return {}
 var rect:=_rect(stage._background)
 if rect.is_empty():return {}
 frame.background.args={"canvas":[800,600],"rect":rect}
 for k:String in frame.get("layers",{}):
  var n:TextureRect=stage._sprite_nodes.get(k)
  if not is_instance_valid(n)or not n.visible:return {}
  if n.material!=null and (not n.material is ShaderMaterial or n.material.shader!=stage._canvas_clip_shader):return {}
  rect=_rect(n)
  if rect.is_empty():return {}
  frame.layers[k]["canvas"]=[800,600];frame.layers[k]["rect"]=rect
 return frame
func _phase(value:float)->void:
 if renderer==null or renderer.material==null:return
 renderer.material.set_shader_parameter("phase",value);renderer.layout()
func _release()->void:
 if renderer!=null:
  renderer._hide()
  if is_instance_valid(renderer.overlay):renderer.overlay.queue_free()
 renderer=null;owner={}
func retire()->void:
 if not owner.is_empty()and is_instance_valid(stage):stage._kill(TWEEN)
 _release()
func _same_visit(loc:Dictionary)->bool:
 return not owner.is_empty()and loc.get("source")=="OTR"and loc.get("scene")==owner.scene and loc.get("epoch")==owner.epoch and loc.get("visit_id")==owner.visit_id
func before_action(loc:Dictionary,action:Dictionary)->bool:
 if owner.is_empty():return false
 var cmd:String=action.get("command","")
 if not _same_visit(loc)or action.has("actions")or cmd.begins_with("stage.")or cmd.begins_with("background.")or cmd.begins_with("transition.")or cmd.begins_with("movie.")or cmd in ["control.service","otr.stage_span","video.play","flow.donor_tail"]:retire();return true
 return false
func on_line(loc:Dictionary)->void:
 if not owner.is_empty():
  if not _same_visit(loc):retire()
  elif renderer!=null:renderer.layout()
func run(host,location:Dictionary,action:Dictionary,provider:Variant,prior_overlap:bool)->Dictionary:
 var r:Dictionary=rows.get(str(location.get("scene"))+"/"+str(action.get("id")),{})
 if r.is_empty():return {}
 if prior_overlap or not _scope(location,action,r):return _fallback("target_background_actual_owner_or_overlap_unverified")
 var ctx:Variant=provider.call()if provider is Callable and provider.is_valid()else provider
 if not ctx is Dictionary or ctx.get("otr_target_background_preview_enabled")!=true:return _fallback("target_background_explicit_opt_in_unconfigured")
 var fx:Dictionary=ctx.get("effects_reference",{})
 if fx.get("reference_mode")!="reference_normal"or fx.get("H9_0_13")!=0 or fx.get("effects_enabled")!=true or not fx.get("H564_held")is bool:return _fallback("target_background_actual_reference_setting_unbound")
 stage=host._stage
 if not Preview.new(stage)._stage_ready()or not owner.is_empty():return _fallback("target_background_actual_prior_unsettled")
 var old:=_actual_old_frame();var new:Dictionary={"background":{"asset":r.source_asset,"args":{"canvas":[800,600],"rect":[0,0,800,600]}},"layers":{},"layouts":{}}
 if old.is_empty():return _fallback("target_background_actual_visible_capture_unproved")
 var render=Renderer.new(stage,null);var recipe:Dictionary=render.recipe(r.transition_record);var catalog=host._catalog
 if recipe.is_empty():return _fallback("target_background_exact_transition_recipe_unverified")
 var a:Dictionary=render.preview.prepare_display_page(old,catalog);var b:Dictionary=render.preview.prepare_display_page(new,catalog);var mask:Image=null
 if a.is_empty() or b.is_empty():return _fallback("target_background_actual_media_composite_unverified")
 if int(recipe.type)==-2:
  mask=render.preview._image(recipe.mask_descriptor,catalog)
  if mask==null or mask.get_size()!=Vector2i(800,600):return _fallback("target_background_exact_rule_mask_unverified")
 var before:Dictionary=stage.snapshot();var generation:int=host._generation
 var q:Dictionary=await stage.apply("stage.background",new.background.args,r.source_asset,catalog,false)
 if q.ok:q=await stage.apply("stage.sprite_remove",{"all":true},{},catalog,false)
 var now:Dictionary=stage.snapshot()
 if not q.ok or not _same(now.get("background",{}).get("asset"),r.source_asset)or not now.get("layers",{}).is_empty():
  stage.clear();stage.restore(before,catalog);return _fallback("target_background_actual_target_endpoint_failed")
 if not fx.H564_held:
  renderer=render;renderer._show(a,b,mask,recipe)
  owner={"scene":r.scene,"epoch":location.epoch,"visit_id":location.visit_id,"legacy_id":action.id}
  var tween:Tween=stage.chapter01_tween(TWEEN);tween.tween_method(_phase,0.0,1.0,float(recipe.duration_ms)/1000.0);tween.tween_callback(_release)
  if r.source_wait_policy=="immediate":
   await stage._wait_tween(TWEEN)
   if host._generation!=generation or not owner.is_empty():return _fallback("target_background_actual_original_wait_superseded")
 return {"ok":true,"applied":true,"status":"otr_target_background_preview_complete"if r.source_wait_policy=="immediate"or fx.H564_held else "otr_target_background_preview_registered","legacy_id":action.id,"source_pc_preview":r.transition_record.origin_site.start,"source_duration_ms":recipe.duration_ms,"source_wait_policy":r.source_wait_policy,"target_visual_only":true,"formal_source_admission":false,"native_page_custody":false,"legacy_suppression":false,"actual_target_actor_clear":true}
