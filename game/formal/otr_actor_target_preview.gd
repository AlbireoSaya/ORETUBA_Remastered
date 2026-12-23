extends RefCounted
const FastArchive := preload("res://fast/archive.gd")
## Target visual layer only. Does NOT arm source Stage custody, mark native
## TOB execution, write source flags, retire any source/legacy ID, or infer
## native autotone. Uses actual current target visible nodes as old cross.
const Preview=preload("res://formal/otr_effect_preview.gd")
const FILE="presentation-otr-actor-target-preview-v1.json"
const SHA="a9d0ae18976ec35e6abff21da74c8ab84dd57de8d0ad03d06e31314a01f61518"
const TWEEN_KEY="otr_target_actor_preview"
const TONE_GRADE := "native_unknown_target_neutral_preview_only"
var rows:Dictionary={}
var _saved_rows: Dictionary = {}
var old_layer:CanvasGroup
var stage
var owner:Dictionary={}
var layout_nodes:Array=[]
var last_error:=""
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
func _hash(b:PackedByteArray)->String:
 var h=HashingContext.new();h.start(HashingContext.HASH_SHA256);h.update(b);return h.finish().hex_encode()
func _cfg_fail(s:String)->bool:rows={};_saved_rows={};last_error=s;return false
func configure(root:String)->bool:
 rows={};_saved_rows={};last_error="";var p:=root.path_join(FILE)
 if not FastArchive.file_exists(p):return true
 if FastArchive.get_sha256(p)!=SHA:return _cfg_fail("otr_target_preview_table_pin_invalid")
 var doc:Variant=JSON.parse_string(FastArchive.get_file_as_string(p));var manifest:Variant=JSON.parse_string(FastArchive.get_file_as_string(root.path_join("执行稿/r07/manifest.json")))
 if not doc is Dictionary or doc.get("schema")!="otr-target-actor-preview/1"or not manifest is Dictionary or doc.get("scene_tree_sha256")!=manifest.get("scene_tree_sha256")or not doc.get("rows")is Array or doc.rows.size()!=356:return _cfg_fail("otr_target_preview_schema_invalid")
 var scenes:Dictionary={};var bytes:Dictionary={}
 for r:Dictionary in manifest.scenes:
  if r.get("source")=="OTR":scenes[r.scene]=r.sha256
 for r:Dictionary in doc.rows:
  if scenes.get(r.scene)!=r.scene_sha256 or r.get("scope")!="target_visual_preview_only"or r.get("formal_source_admission")!=false or r.get("native_page_custody")!=false or r.get("no_source_flags")!=true or r.get("source_condition",{}).get("kind")!="always":return _cfg_fail("otr_target_preview_scope_invalid")
  var s:Dictionary=r.origin_site;var a:Dictionary=r.legacy_pin;var key:String=r.scene+"/"+a.id;var q:Array=r.source_words
  if rows.has(key)or s.get("coordinate")!="TOB_FILE"or s.get("native")!="op103"or q.size()!=5 or not _same(q[0],r.source_slot)or not _same(a.get("args",{}).get("slot"),r.source_slot)or a.get("command")!="stage.sprite_show"or a.get("priority")!="production_fallback"or r.get("source_kind")!=0:return _cfg_fail("otr_target_preview_exact_owner_pin_invalid")
  if not bytes.has(r.scene):
   var f:=root.path_join("otr-donors").path_join(r.scene)
   if not FastArchive.file_exists(f)or FastArchive.get_sha256(f)!=r.source_sha256:return _cfg_fail("otr_target_preview_donor_missing")
   bytes[r.scene]=FastArchive.get_file_as_bytes(f)
  var raw:PackedByteArray=bytes[r.scene].slice(int(s.start),int(s.end))
  if _hash(raw)!=s.sha256 or raw.hex_encode()!=r.source_record_hex or int(r.source_cross_ms)!=(300 if q[3]==null else int(q[3]))or int(r.source_placement)!=(-1 if int(q[2])==4294967295 else int(q[2])):return _cfg_fail("otr_target_preview_exact_record_invalid")
  var layout:Dictionary=r.get("source_layout",{})
  if layout.get("kind")=="exact_source_lexical_actor_anchor":
   var proof:Dictionary=layout.get("source_proof",{})
   if proof.get("id")!=r.id or proof.get("source_sha256")!=r.source_sha256 or proof.get("source_rect_verified")!=true or not _same(proof.get("native_rect"),layout.get("rect")):return _cfg_fail("otr_target_preview_source_layout_proof_invalid")
  var asset: Dictionary = r.get("source_asset", {})
  var use_key := _use_key(r.scene, asset.get("use_id"))
  if use_key.is_empty() or _saved_rows.has(use_key):
   return _cfg_fail("otr_target_preview_source_use_invalid")
  _saved_rows[use_key] = r
  rows[key]=r
 return true

func use_bookmark_rows(approved: RefCounted) -> void:
 _saved_rows = approved._saved_rows.duplicate()

func _fallback(reason:String)->Dictionary:return {"applied":false,"reason":reason}
func _scope(loc:Dictionary,action:Dictionary,r:Dictionary)->bool:
 var c:Dictionary=action.get("otr_target_preview_context",{})
 if loc.get("source")!="OTR"or loc.get("scene")!=r.scene or loc.get("step")!=r.legacy_pin.id or c.get("schema")!="otr-target-preview-fresh-owner/1"or c.get("source")!="OTR"or c.get("scene")!=loc.scene or c.get("epoch")!=loc.get("epoch")or c.get("visit_id")!=loc.get("visit_id")or not c.get("source_owner")is String or c.source_owner.is_empty()or c.get("manual_predecessor")!=r.source_previous_line:return false
 for k:String in ["id","kind","command","wait","priority","args","media","origin"]:
  if not _same(action.get(k),r.legacy_pin.get(k)):return false
 return true
func _native_geo(asset:Dictionary)->Dictionary:
 var g:Dictionary=asset.get("geometry",{});var p:Variant=g.get("native_origin");var s:Variant=g.get("native_size");var a:Dictionary=g.get("native_bindings",{}).get("anchor",{})
 if not p is Array or not s is Array or p.size()!=2 or s.size()!=2 or not _same(a.get("x"),p[0])or not _same(a.get("y"),p[1])or float(s[0])<=0 or float(s[1])<=0:return {}
 return {"origin":p,"size":s}


func _coordinates_close(actual: Variant, expected: Variant) -> bool:
 if not actual is Array or not expected is Array or actual.size() != expected.size():
  return false
 for i: int in actual.size():
  var a: Variant = actual[i]
  var b: Variant = expected[i]
  # Stage snapshot converts viewport floats to source units. Use a sub-pixel
  # error bound for its readback while keeping all identity checks exact.
  if (not (a is int or a is float) or not (b is int or b is float)
    or not is_finite(float(a)) or not is_finite(float(b)) or absf(float(a) - float(b)) > 0.002):
   return false
 return true


func _layout(r:Dictionary,frame:Dictionary)->Array:
 var geo:=_native_geo(r.source_asset)
 if geo.is_empty():return []
 var policy:Dictionary=r.source_layout;var known:Variant=policy.get("rect")
 if policy.get("kind") in ["source_explicit_center","exact_source_lexical_actor_anchor"]:
  if known is Array and known.size()==4 and _same(known.slice(2),geo.size):return known.duplicate(true)
  return []
 if policy.get("kind")!="actual_existing_target_native_rect_required":return []
 var old:Dictionary=frame.get("layers",{}).get(str(r.legacy_pin.args.slot),{})
 var old_geo:=_native_geo(old.get("asset",{}));var rect:Variant=old.get("rect")
 # A retained native anchor can be projected only from actual target native
 # rect with the exact old source ELG geometry. Do not use stretched 16:9
 # legacy rectangles or a missing target actor to guess source position.
 if old_geo.is_empty()or not _same(old.get("canvas"),[800,600])or not rect is Array or rect.size()!=4 or not _coordinates_close(rect.slice(2),old_geo.size):return []
 var x:=float(rect[0])-float(old_geo.origin[0])+float(geo.origin[0]);var y:=float(rect[1])-float(old_geo.origin[1])+float(geo.origin[1])
 if not is_finite(x)or not is_finite(y):return []
 return [x,y,geo.size[0],geo.size[1]]
func _use_key(scene: String, use: Variant) -> String:
 if not (use is int or use is float) or not is_finite(float(use)) or use != floorf(float(use)) or use < 0:
  return ""
 return "%s/%d" % [scene, int(use)]


func _request(row: Dictionary) -> Dictionary:
 return {"source": "OTR", "scene": row.scene, "site": "%s@%d" % [row.scene, int(row.origin_site.start)],
   "use_id": int(row.source_asset.use_id), "asset_key": row.source_asset.asset_key, "role": "character_image"}


func _media(catalog, row: Dictionary) -> Dictionary:
 var asset: Dictionary = row.source_asset.duplicate(true)
 var request := _request(row)
 var record: Dictionary = catalog.picture_selection_record(request)
 if record.is_empty():
  # Earlier packages can still render their own signed recipe.
  var parts: Dictionary = asset.get("files", {})
  if parts.is_empty():
   return {}
  for role: String in parts:
   var uri: Variant = parts[role]
   if not uri is String or uri.get_file().get_basename() != asset.get("parts_sha256", {}).get(role):
    return {}
   var path: String = catalog.physical_path(uri)
   if path.is_empty() or FastArchive.get_sha256(path) != asset.parts_sha256[role]:
    return {}
  return asset if catalog.texture(asset) != null else {}
 if not _same(record.get("request"), request) or record.get("gate_policy", {}).get("kind") != "exact_original_dispatch":
  return {}
 var selected: Dictionary = catalog.picture_selection(request, {"original_site_admitted": true})
 if selected.is_empty():
  return {}
 var scoped: Dictionary = catalog.admit_pc_portrait(asset, request)
 if scoped.has("scoped_pc_portrait") and catalog.texture(scoped) != null:
  return scoped
 var texture: Texture2D = catalog.picture_selection_texture(selected)
 if texture == null:
  return {}
 var rendition: Dictionary = selected.rendition
 var geometry: Dictionary = asset.geometry
 for field: String in ["base_size", "patch_rect", "texture_scale", "composition", "coordinate_space"]:
  geometry.erase(field)
 var raster := texture.get_size()
 geometry["raster_size"] = [int(raster.x), int(raster.y)]
 if rendition.operation != "file":
  geometry.merge(rendition.get("composition", {}), true)
  geometry["base_size"] = geometry["raster_size"]
 var parts := {}
 for part: Dictionary in rendition.parts:
  parts[part.role] = part.sha256
 asset["parts_sha256"] = parts
 asset["files"] = {}
 asset["operation"] = rendition.operation
 asset["image_selection_request"] = request
 return asset


func prepare_bookmark_stage(catalog, original: Dictionary, reference: Dictionary) -> Dictionary:
 var source: String = reference.get("source", "")
 var scene: String = reference.get("scene", "")
 if source != "OTR" or scene.is_empty() or not original.get("layers") is Dictionary:
  return {"ok": true, "stage": original}
 var migrated := {}
 for key: String in original.layers:
  var layer: Variant = original.layers[key]
  if not layer is Dictionary or not layer.get("asset") is Dictionary:
   continue
  var asset: Dictionary = layer.asset
  if asset.get("otr_tone_projection_grade") != TONE_GRADE:
   continue
  var row: Dictionary = _saved_rows.get(_use_key(scene, asset.get("use_id")), {})
  if row.is_empty():
   continue
  var geometry := _native_geo(row.source_asset)
  var rect: Variant = layer.get("rect")
  var source_slot: Variant = row.legacy_pin.args.slot
  if (key not in [str(source_slot), str(int(source_slot))] or not _same(layer.get("canvas"), [800, 600])
    or geometry.is_empty() or not _same(geometry, _native_geo(asset)) or not rect is Array or rect.size() != 4
    or not _coordinates_close(rect.slice(2), geometry.size) or asset.get("asset_key") != row.source_asset.asset_key):
   return {"ok": false}
  if asset.has("image_selection_request"):
   if not _same(asset.image_selection_request, _request(row)):
    return {"ok": false}
  else:
   var old := asset.duplicate(false)
   old.erase("otr_tone_projection_grade")
   if not _same(old, row.source_asset):
    return {"ok": false}
  var replacement := _media(catalog, row)
  if replacement.is_empty():
   return {"ok": false}
  replacement["otr_tone_projection_grade"] = TONE_GRADE
  migrated[key] = layer.merged({"asset": replacement}, true)
 if migrated.is_empty():
  return {"ok": true, "stage": original}
 return {"ok": true, "stage": original.merged({"layers": original.layers.merged(migrated, true)}, true)}
func _clone(node:TextureRect,canvas:Vector2)->bool:
 if not is_instance_valid(node)or not node.visible or node.texture==null:return true
 var n:=TextureRect.new();n.expand_mode=TextureRect.EXPAND_IGNORE_SIZE;n.stretch_mode=node.stretch_mode;n.mouse_filter=Control.MOUSE_FILTER_IGNORE;n.texture=node.texture;n.modulate=node.modulate;n.self_modulate=node.self_modulate
 if node.material!=null:n.material=node.material.duplicate()
 old_layer.add_child(n)
 var factor:=minf(stage.size.x/canvas.x,stage.size.y/canvas.y)
 if factor<=0.0:return false
 var off:Vector2=(stage.size-canvas*factor)*0.5
 var native_rect:=Rect2((node.global_position-stage.global_position-off)/factor,node.size/factor)
 layout_nodes.append({"node":n,"canvas":canvas,"rect":native_rect})
 return true
func _layout_old()->void:
 if not is_instance_valid(old_layer):return
 for v:Dictionary in layout_nodes:
  var n:Control=v.node
  var box:Rect2=stage._scaled_rect(v.rect,v.canvas)
  n.position=box.position;n.size=box.size
func _capture_actual(frame:Dictionary)->bool:
 if not is_instance_valid(stage)or stage.size.x<=0.0 or stage.size.y<=0.0:return false
 old_layer=CanvasGroup.new();old_layer.name="OTRTargetActorOldVisible";stage.add_child(old_layer);stage.move_child(old_layer,stage._eye_top.get_index())
 var black:=ColorRect.new();black.color=Color.BLACK;black.mouse_filter=Control.MOUSE_FILTER_IGNORE;old_layer.add_child(black)
 layout_nodes=[{"node":black,"canvas":Vector2(800,600),"rect":Rect2(0,0,800,600)}]
 if not _clone(stage._background,stage._canvas(frame.get("background",{}).get("args",{}))):return false
 for n:Node in stage._layers.get_children():
  if n is TextureRect and n.visible and not n.is_queued_for_deletion():
   var key:=""
   for k:String in stage._sprite_nodes:
    if stage._sprite_nodes[k]==n:key=k;break
   if key.is_empty()or not frame.layers.has(key):return false
   if not _clone(n,stage._canvas(frame.layers[key])):return false
 if not stage.resized.is_connected(_layout_old):stage.resized.connect(_layout_old)
 _layout_old()
 return true
func _release()->void:
 if is_instance_valid(stage)and stage.resized.is_connected(_layout_old):stage.resized.disconnect(_layout_old)
 if is_instance_valid(old_layer):old_layer.hide();old_layer.queue_free()
 old_layer=null;layout_nodes=[];owner={}
func retire()->void:
 if not owner.is_empty()and is_instance_valid(stage):stage._kill(TWEEN_KEY)
 _release()
func before_action(location:Dictionary,action:Dictionary)->bool:
 if owner.is_empty():return false
 var cmd:String=action.get("command","")
 var foreign:bool=action.has("actions")or cmd.begins_with("stage.")or cmd.begins_with("background.")or cmd.begins_with("transition.")or cmd.begins_with("movie.")or cmd in ["otr.stage_span","control.service","video.play","flow.donor_tail"]
 if location.get("source")!=owner.source or location.get("scene")!=owner.scene or location.get("epoch")!=owner.epoch or location.get("visit_id")!=owner.visit_id:foreign=true
 if foreign:retire();return true
 return false
func on_line(loc:Dictionary)->void:
 if owner.is_empty():return
 if loc.get("source")!=owner.source or loc.get("scene")!=owner.scene or loc.get("epoch")!=owner.epoch or loc.get("visit_id")!=owner.visit_id:retire()
 elif is_instance_valid(old_layer):_layout_old()
func run(host,location:Dictionary,action:Dictionary,legacy_asset:Dictionary,provider:Variant,prior_preview_overlap:bool)->Dictionary:
 var r:Dictionary=rows.get(str(location.get("scene"))+"/"+str(action.get("id")),{})
 if r.is_empty():return {}
 if prior_preview_overlap:return _fallback("target_preview_previous_visual_overlap")
 if not _scope(location,action,r):return _fallback("target_preview_actual_fresh_owner_unverified")
 var ctx:Variant=provider.call()if provider is Callable and provider.is_valid()else provider
 if not ctx is Dictionary or ctx.get("otr_target_actor_preview_enabled")!=true:return _fallback("target_preview_explicit_opt_in_unconfigured")
 var fx:Dictionary=ctx.get("effects_reference",{})
 if fx.get("reference_mode")!="reference_normal"or fx.get("H9_0_13")!=0 or fx.get("effects_enabled")!=true or not fx.get("H564_held")is bool:return _fallback("target_preview_actual_reference_setting_unbound")
 stage=host._stage
 if not Preview.new(stage)._stage_ready()or not owner.is_empty()or legacy_asset.is_empty()or host._catalog.texture(legacy_asset)==null:return _fallback("target_preview_actual_prior_or_alias_media_unverified")
 var d := _media(host._catalog, r)
 if d.is_empty():return _fallback("target_preview_actual_prior_or_alias_media_unverified")
 var before:Dictionary=stage.snapshot();var frame:Dictionary=stage._chapter_visual()._capture();var rect:=_layout(r,frame)
 if rect.is_empty()or frame.get("background",{}).is_empty():return _fallback("target_preview_exact_target_actor_anchor_unavailable")
 if not fx.H564_held and not _capture_actual(frame):_release();return _fallback("target_preview_actual_old_visible_capture_failed")
 d["otr_tone_projection_grade"] = TONE_GRADE
 var a:Dictionary=action.args.duplicate(true);a["rect"]=rect;a["canvas"]=[800,600];a["clip_to_canvas"]=true;a["operation"]="chr_add";a["opacity"]=1.0;a["duration_ms"]=0;a.erase("fade_in");a.erase("preserve_position")
 var result:Dictionary=await stage.apply("stage.sprite_show",a,d,host._catalog,false)
 var got:Dictionary=stage.snapshot().get("layers",{}).get(str(r.legacy_pin.args.slot),{})
 if not result.get("ok",false)or not _same(got.get("asset",{}),d)or not _coordinates_close(got.get("rect"),rect)or not _same(got.get("canvas"),[800,600]):
  _release();stage.clear();stage.restore(before,host._catalog);return _fallback("target_preview_actual_endpoint_readback_failed")
 if not fx.H564_held:
  owner={"source":"OTR","scene":location.scene,"visit_id":location.visit_id,"epoch":location.epoch,"legacy_id":action.id}
  var tween:Tween=stage.chapter01_tween(TWEEN_KEY)
  tween.tween_property(old_layer,"modulate:a",0.0,float(r.source_cross_ms)/1000.0)
  tween.tween_callback(_release)
 return {"ok":true,"status":"otr_target_actor_preview_submitted","applied":true,"legacy_id":action.id,"source_pc_preview":r.origin_site.start,"source_cross_ms":r.source_cross_ms,"target_native_rect":rect,"formal_source_admission":false,"native_page_custody":false,"native_tone_state_known":false,"legacy_suppression":false,"target_visual_only":true,"source_skip_projection":bool(fx.H564_held)}
