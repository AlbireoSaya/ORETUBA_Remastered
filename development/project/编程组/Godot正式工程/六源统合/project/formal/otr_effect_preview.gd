extends RefCounted
## OTR op96 rendering companion. Isolated static-page preview; not registered
## in Session yet. Generic actions while active are intentionally unsupported.
const Clock=preload("res://formal/otr_effect_clock.gd")
const Recipe=preload("res://formal/otr_effect_recipe.gd")
const EffectShader=preload("res://formal/otr_effect_approx.gdshader")
const CANVAS=Vector2i(800,600)
var stage
var clock=Clock.new()
var overlay:TextureRect
var material:ShaderMaterial
var old_texture:ImageTexture
var new_texture:ImageTexture
var scope:Dictionary={}
func _init(host)->void:
 stage=host
func _fail(reason:String)->Dictionary:return {"ok":false,"status":reason}
func _image(asset:Dictionary,catalog)->Image:
 if asset.has("solid_color"):
  var rgb:=int(asset.solid_color);var result:=Image.create_empty(1,1,false,Image.FORMAT_RGBA8);result.fill(Color8(rgb>>16&255,rgb>>8&255,rgb&255));return result
 var native:Texture2D=catalog.pc_miy_source_pixels(asset)
 if native==null:native=catalog.pc_five_source_pixels(asset)
 if native!=null:
  var sampled:=native.get_image()
  if sampled==null or sampled.is_empty():return null
  sampled=sampled.duplicate()
  sampled.convert(Image.FORMAT_RGBA8)
  return sampled
 var request:Dictionary=asset.get("image_selection_request",{})
 if request.is_empty():
  for q:Variant in asset.get("files",{}).values():
   if not q is String:return null
   var p:String=catalog.physical_path(q)
   if p.is_empty()or not FileAccess.file_exists(p)or FileAccess.get_sha256(p)!=q.get_file().get_basename():return null
 else:
  var resolved:Dictionary=catalog.picture_selection(request,{"original_site_admitted":true})
  if resolved.is_empty() or catalog.picture_selection_texture(resolved)==null:return null
 var texture:Texture2D=catalog.texture(asset)
 if texture==null:return null
 var img:=texture.get_image()
 if img==null or img.is_empty():return null
 img=img.duplicate()
 if img.is_compressed()and img.decompress()!=OK:return null
 img.convert(Image.FORMAT_RGBA8);return img
func _paint(dst:Image,asset:Dictionary,entry:Dictionary,catalog)->bool:
 if asset.is_empty()or entry.has("source_haze")or entry.has("source_noise")or entry.has("ot_approx_bg_effects"):return false
 var img:=_image(asset,catalog)
 if img==null:return false
 var cv:Variant=entry.get("canvas",[800,600]);var r:Variant=entry.get("rect",[0,0,800,600]);var alpha:=float(entry.get("opacity",1.0))
 if not cv is Array or cv.size()!=2 or not r is Array or r.size()!=4 or not is_finite(alpha)or alpha<0.0 or alpha>1.0:return false
 for v:Variant in cv+r:
  if not (v is int or v is float)or not is_finite(float(v)):return false
 if float(cv[0])<=0.0 or float(cv[1])<=0.0:return false
 var rect:=Rect2i(roundi(float(r[0])*800.0/float(cv[0])),roundi(float(r[1])*600.0/float(cv[1])),roundi(float(r[2])*800.0/float(cv[0])),roundi(float(r[3])*600.0/float(cv[1])))
 if rect.size.x<=0 or rect.size.y<=0 or rect.size.x>8192 or rect.size.y>8192:return false
 var clip:=rect.intersection(Rect2i(Vector2i.ZERO,CANVAS))
 if clip.size.x<=0 or clip.size.y<=0 or alpha==0:return true
 if img.get_size()!=rect.size:img.resize(rect.size.x,rect.size.y,Image.INTERPOLATE_BILINEAR)
 if alpha<1.0:
  var bytes:=img.get_data()
  for i:int in range(3,bytes.size(),4):bytes[i]=roundi(float(bytes[i])*alpha)
  img=Image.create_from_data(img.get_width(),img.get_height(),false,Image.FORMAT_RGBA8,bytes)
 dst.blend_rect(img,Rect2i(clip.position-rect.position,clip.size),clip.position);return true
func _compose(frame:Dictionary,catalog)->Image:
 var bg:Dictionary=frame.get("background",{});var out:=Image.create_empty(800,600,false,Image.FORMAT_RGBA8);out.fill(Color.BLACK)
 if bg.is_empty()or not _paint(out,bg.get("asset",{}),bg.get("args",{}),catalog):return null
 var layers:Array=frame.get("layers",{}).values();layers.sort_custom(func(a,b):return int(a.get("z",0))<int(b.get("z",0)))
 for layer:Dictionary in layers:
  if not _paint(out,layer.get("asset",{}),layer,catalog):return null
 return out
func _stage_ready()->bool:
 if stage==null or not stage.is_inside_tree()or stage._paused or not stage._ot_visual_scope.is_empty()or (stage._ot_approx_host!=null and stage._ot_approx_host.active())or not stage._previous_data.is_empty()or not stage._pending_background.is_empty()or not stage._eye_asset.is_empty()or not is_zero_approx(stage._fade.color.a):return false
 for t:Variant in stage._tweens.values():
  if is_instance_valid(t)and t.is_valid()and t.is_running():return false
 var c=stage._chapter_visual()
 return c._transition.is_empty()and c._prior.is_empty()and c._quake_state.is_empty()and is_zero_approx(c._flash.color.a)
func layout()->void:
 if not is_instance_valid(overlay):return
 var box:Rect2=stage._scaled_rect(Rect2(Vector2.ZERO,Vector2(CANVAS)),Vector2(CANVAS));overlay.position=box.position;overlay.size=box.size
func _show_pages(a:Image,b:Image,recipe:Dictionary)->bool:
 if not is_instance_valid(overlay):
  overlay=TextureRect.new();overlay.name="OTRApproxEffectOrdinaryComposite";overlay.expand_mode=TextureRect.EXPAND_IGNORE_SIZE;overlay.stretch_mode=TextureRect.STRETCH_SCALE;overlay.mouse_filter=Control.MOUSE_FILTER_IGNORE;stage.add_child(overlay);stage.move_child(overlay,stage._eye_top.get_index())
 old_texture=ImageTexture.create_from_image(a);new_texture=ImageTexture.create_from_image(b);material=ShaderMaterial.new();material.shader=EffectShader;material.set_shader_parameter("old_page",old_texture);material.set_shader_parameter("new_page",new_texture)
 var params:=Recipe.shader_parameters(recipe)
 for k:String in params:material.set_shader_parameter(k,params[k])
 overlay.texture=old_texture;overlay.material=material;layout();overlay.show();return true
func _hide()->void:
 if is_instance_valid(overlay):overlay.hide();overlay.material=null;overlay.texture=null
 material=null;old_texture=null;new_texture=null
func begin_verified(row:Dictionary,actual_scope:Dictionary,settings:Dictionary,now_ms:int,catalog)->Dictionary:
 # Only the eventual verified Session gate can claim source authority. These
 # preview methods deliberately cannot authenticate a real TOB cursor alone.
 if row.get("origin_site",{}).get("native")!="op96"or row.get("scene")!=actual_scope.get("scene")or actual_scope.get("source")!="OTR"or actual_scope.get("actual_source_cursor_verified")!=true or actual_scope.get("actual_page_custody")!=true or not _stage_ready()or not clock.active.is_empty():return _fail("otr_effect_preview_scope_or_prior_unverified")
 var chapter=stage._chapter_visual();var front:Dictionary=chapter._capture();var spare:Dictionary=chapter._pending
 if front.is_empty()or spare.is_empty()or front.get("background",{}).is_empty()or spare.get("background",{}).is_empty():return _fail("otr_effect_preview_pages_missing")
 if not chapter._frame_ready(front,catalog)or not chapter._frame_ready(spare,catalog):return _fail("otr_effect_preview_page_media_unbound")
 var a:=_compose(front,catalog);var b:=_compose(spare,catalog)
 if a==null or b==null:return _fail("otr_effect_preview_static_page_composite_unverified")
 clock=Clock.new()
 if not clock.seed_from_actual_pages(front,spare,actual_scope):return _fail("otr_effect_preview_clock_seed_failed")
 scope=actual_scope.duplicate(true)
 var q:=clock.begin(row.source_operand_values,int(row.origin_site.start),scope,now_ms,settings)
 if not q.ok:return q
 if q.status=="source_effect_immediate":return _commit(q,catalog)
 if not _show_pages(a,b,q.recipe):return _fail("otr_effect_preview_overlay_failed")
 return q
func _commit(q:Dictionary,catalog)->Dictionary:
 var chapter=stage._chapter_visual();var before:Dictionary=stage.snapshot()
 if not chapter._install(clock.visible_front,catalog):
  stage.clear();stage.restore(before,catalog);_hide();return _fail("otr_effect_preview_commit_failed")
 chapter._pending=clock.logical_spare.duplicate(true);_hide();return q.merged({"actual_visible_commit":true,"render_fidelity":"HD composite and shader sampling approximate"},true)
func sample(now_ms:int,actual_scope:Dictionary,catalog)->Dictionary:
 if actual_scope!=scope:return _fail("otr_effect_preview_scope_changed")
 var q:=clock.sample(now_ms,scope)
 if not q.ok:return q
 if q.has("completion"):return _commit(q,catalog)
 if q.has("phase")and material!=null:material.set_shader_parameter("phase",q.phase)
 return q
func wait_source(owner:int,actual_scope:Dictionary,skip:Variant,pump_ok:Variant,now_ms:int,catalog)->Dictionary:
 if actual_scope!=scope:return _fail("otr_effect_preview_scope_changed")
 var q:=clock.wait_original(owner,scope,skip,pump_ok,now_ms)
 if not q.ok:return q
 if q.has("completion"):return _commit(q,catalog)
 if q.has("phase")and material!=null:material.set_shader_parameter("phase",q.phase)
 return q
func retire()->void:
 _hide()
 if is_instance_valid(overlay):overlay.queue_free()
 overlay=null;scope={};clock=Clock.new()
