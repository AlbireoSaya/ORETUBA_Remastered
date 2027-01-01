extends RefCounted
const HD := preload("res://formal/hd_framing.gd")
## OTR native logical/visible page renderer. Still isolated: source Session
## calls registration/sample/wait only with actual admitted source cursor.
const Effect=preload("res://formal/otr_effect_recipe.gd")
const Snow=preload("res://formal/otr_aya_snow_retail.gd")
const Preview=preload("res://formal/otr_effect_preview.gd")
const ShaderCode=preload("res://formal/otr_effect_approx.gdshader")
var stage
var model
var preview
var snow
var active:Dictionary={}
var old_texture:Texture2D
var new_texture:Texture2D
var mask_texture:ImageTexture
var material:ShaderMaterial
var overlay:TextureRect
var last_error:=""
var aya_camera_shift:=Vector2.ZERO
func _init(host,page_model)->void:
 stage=host;model=page_model;preview=Preview.new(stage);snow=Snow.new(stage)
func _bad(reason:String)->Dictionary:
 last_error=reason;return {"ok":false,"status":reason}
func _ok(status:String,extra:Dictionary={})->Dictionary:
 last_error="";return {"ok":true,"status":status,"fidelity":"source logical/visible owner and original timing; GPU page filtering/mask/mix sampling approximate"}.merged(extra,true)
func _integer(x:Variant)->bool:return (x is int or x is float)and is_finite(float(x))and floor(float(x))==float(x)
func _same(a:Variant,b:Variant)->bool:
 if (a is int or a is float)and (b is int or b is float):return is_finite(float(a))and is_finite(float(b))and float(a)==float(b)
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
func recipe(row:Dictionary)->Dictionary:
 var n:String=row.get("origin_site",{}).get("native","");var v:Variant=row.get("source_operand_values")
 if not v is Array:return {}
 if n=="op112" and row.get("aya_flash_leg") in [1,2] and v.size()==2 and _integer(v[0]) and v[0]>=6:
  var duration:=int(v[0])/6 * (4 if row.aya_flash_leg==1 else 2)
  return {"type":-1,"subtype":0,"duration_ms":duration,"source_native":n,"raw_stack":v}
 if n=="op96":
  var regular:Dictionary=Effect.from_source(v)
  if (not regular.is_empty() and row.get("aya_observed_rail_zoom_blur")==true and row.scene=="s03c_08a.tob"
   and row.origin_site.start==10852 and row.origin_site.sha256=="d947e90991e1ccb61052d5f2db191e8e326079fbf55170136c8357dd3ab4eadf"
   and v==[0.0,500.0,5.0,null,null,null,null,null]):
   regular["aya_observed_rail_zoom_blur"]=true
  return regular
 if n in ["op93","op98","op99"]and v.size()==1 and _integer(v[0])and int(v[0])>0:return {"type":-1,"subtype":0,"duration_ms":int(v[0]),"source_native":n,"raw_stack":v}
 if n=="op105" and row.get("retail_clear_cross_ms")==300 and v==[null,4294967295.0,32.0,4294967295.0]:return {"type":-1,"subtype":0,"duration_ms":300,"source_native":n,"raw_stack":v}
 if n=="op103"and v.size()==5:
  var exact_zero:bool=row.get("retail_zero_default_ms")==300 and _integer(v[3])and int(v[3])==0
  if v[3]==null or exact_zero or (_integer(v[3])and int(v[3])>0):
   return {"type":-1,"subtype":0,"duration_ms":300 if v[3]==null or exact_zero else int(v[3]),"source_native":n,"raw_stack":v}
 if n=="op94"and v.size()==3 and _integer(v[0])and _integer(v[1])and _integer(v[2])and int(v[1])>0:
  var binds:Dictionary=row.get("bindings",{});var mask:=""
  for a:Dictionary in row.get("source_resources",row.get("resources",[])):
   if a.get("role")=="rule_mask":
    if not mask.is_empty():return {}
    mask=str(a.get("asset_key",""))
  if mask.is_empty()or not binds.has(mask):return {}
  return {"type":-2,"subtype":0,"duration_ms":int(v[1]),"rule_number":int(v[0]),"source_edge_word":int(v[2]),"mask_descriptor":binds[mask],"source_native":n,"raw_stack":v}
 if n in ["op95","op102"]:
  var q:Array=v if n=="op95"else v.slice(1,4)
  if q.size()!=3 or not _integer(q[0])or int(q[0])!=86 or not _integer(q[1])or int(q[1])<=0 or (q[2]!=null and not _integer(q[2])):return {}
  var reverse:bool=q[2]!=null and (int(q[2])&255)!=0
  # Original retail 86 samples: 0 wipes inward from both edges, 1
  # reveals the incoming page outward from the centre. Preserve older
  # standalone preview recipes unless their original shape was verified.
  if row.get("aya_axis86",false):reverse=not reverse
  return {"type":-3,"subtype":0,"duration_ms":int(q[1]),"reverse":reverse,"source_native":n,"raw_stack":v}
 return {}
func _visible_matches(expected:Dictionary)->bool:
 var got:Dictionary=stage.snapshot()
 var gb:Dictionary=got.get("background",{});var eb:Dictionary=expected.get("background",{})
 if not _same(gb.get("asset"),eb.get("asset"))or not _same(gb.get("args"),eb.get("args")):return false
 var g:Dictionary=got.get("layers",{});var e:Dictionary=expected.get("layers",{})
 if g.size()!=e.size():return false
 for k:Variant in e:
  if not g.has(k):return false
  for p:String in ["asset","rect","canvas","z","opacity","clip_to_canvas"]:
   if p=="rect":
    if not _stage_rect_matches(g[k].get(p),e[k].get(p)):return false
   elif p=="opacity":
    # TextureRect's Color stores one Float32 readback. Admit only that
    # precision difference from the original actor alpha/255.
    var live:Variant=g[k].get(p);var wanted_alpha:Variant=e[k].get(p)
    if (not (live is float or live is int) or not (wanted_alpha is float or wanted_alpha is int)
      or not is_finite(float(live)) or not is_finite(float(wanted_alpha))
      or absf(float(live)-float(wanted_alpha))>0.0000001):return false
   elif not _same(g[k].get(p),e[k].get(p)):return false
 return true
# Stage.snapshot inverts the viewport fit through a Float32 Vector2.
# Tolerance applies only to this coordinate readback, never assets or geometry.
func _stage_rect_matches(got:Variant,wanted:Variant)->bool:
 if not got is Array or not wanted is Array or got.size()!=4 or wanted.size()!=4:return false
 for i:int in 4:
  if not (got[i] is int or got[i] is float) or not (wanted[i] is int or wanted[i] is float):return false
  if not is_finite(float(got[i])) or not is_finite(float(wanted[i])) or absf(float(got[i])-float(wanted[i]))>0.002:return false
 return true
func _renderable(frame:Dictionary)->bool:
 if frame.get("background",{}).is_empty():return false
 for a:Dictionary in frame.get("layers",{}).values():
  if int(a.get("asset",{}).get("otr_portrait_effect_word",0))!=0:return false
 return true
func _create_overlay()->void:
 if is_instance_valid(overlay):return
 overlay=TextureRect.new();overlay.name="OTRSourceTransitionComposite";overlay.expand_mode=TextureRect.EXPAND_IGNORE_SIZE;overlay.stretch_mode=TextureRect.STRETCH_SCALE;overlay.mouse_filter=Control.MOUSE_FILTER_IGNORE;stage.add_child(overlay);stage.move_child(overlay,stage._eye_top.get_index());overlay.hide()
func layout()->void:
 if not is_instance_valid(overlay):return
 preview.resize_pages()
 var box:=Rect2(Vector2.ZERO,stage.size) if HD.wide(stage.size) else HD.safe(stage.size)
 overlay.position=box.position+aya_camera_shift;overlay.size=box.size
func _show(a:Dictionary,b:Dictionary,mask:Image,r:Dictionary)->void:
 _create_overlay();old_texture=preview.display_texture(a);new_texture=preview.display_texture(b);mask_texture=ImageTexture.create_from_image(mask)if mask!=null else null
 material=ShaderMaterial.new();material.shader=ShaderCode;material.set_shader_parameter("old_page",old_texture);material.set_shader_parameter("new_page",new_texture)
 if mask_texture!=null:material.set_shader_parameter("rule_mask",mask_texture)
 if r.get("aya_observed_rail_zoom_blur",false):material.set_shader_parameter("aya_rail_zoom_blur",true)
 if int(r.type)>=0:
  for k:String in Effect.shader_parameters(r):material.set_shader_parameter(k,Effect.shader_parameters(r)[k])
 else:
  material.set_shader_parameter("effect_type",int(r.type));material.set_shader_parameter("phase",0.0)
  if int(r.type)==-2:material.set_shader_parameter("source_edge_word",float(r.source_edge_word))
  if int(r.type)==-3:material.set_shader_parameter("mix_86_reverse",bool(r.reverse))
 overlay.texture=old_texture;overlay.material=material;layout();overlay.show()
func apply_aya_camera_page(physical:int,args:Dictionary)->bool:
 if active.is_empty()or model.active_transition.is_empty()or preview._display_targets.size()!=2:return false
 var layer:int=0 if model.active_transition.old_page==physical else 1 if model.active_transition.new_page==physical else -1
 if layer<0:return false
 var viewport:SubViewport=preview._display_targets[layer]
 if viewport.get_child_count()<2:return false
 var background:TextureRect=viewport.get_child(1)
 var rect:Array=args.rect
 var frame:Dictionary=model.logical_frame(1 if layer==0 else 0)
 if frame.is_empty():return false
 var box:=Rect2(float(rect[0]),float(rect[1]),float(rect[2]),float(rect[3]))
 HD.bind_page(background,frame.get("background",{}).get("asset",{}),box,HD.wide(Vector2(viewport.size)))
 viewport.render_target_update_mode=SubViewport.UPDATE_ONCE
 active["old_frame" if layer==0 else "new_frame"]=frame
 return true
func _hide()->void:
 if is_instance_valid(overlay):overlay.hide();overlay.material=null;overlay.texture=null
 material=null;old_texture=null;new_texture=null;mask_texture=null
 snow.revert_transition()
 preview.release_display_targets()
func submit(row:Dictionary,ctx:Dictionary,now_ms:int,settings:Dictionary,catalog)->Dictionary:
 if not active.is_empty()or not model.active_transition.is_empty()or not preview._stage_ready()or ctx.get("actual_source_cursor")!=true or ctx.get("source_pc")!=row.get("origin_site",{}).get("start")or ctx.get("scene")!=row.get("scene")or not settings.get("source_skip_latched")is bool or not settings.get("effects_enabled")is bool:return _bad("otr_renderer_scope_or_prior_unverified")
 var r:=recipe(row)
 if r.is_empty()or (not settings.effects_enabled and not settings.source_skip_latched):return _bad("otr_renderer_source_recipe_or_setting_held")
 var a:Dictionary=model.logical_frame(0);var b:Dictionary=model.logical_frame(1)
 if not _renderable(a)or not _renderable(b)or not _visible_matches(a):return _bad("otr_renderer_actual_old_page_or_spare_unverified")
 var ai:Dictionary=preview.prepare_display_page(a,catalog);var bi:Dictionary=preview.prepare_display_page(b,catalog);var mi:Image=null
 if ai.is_empty() or bi.is_empty():return _bad("otr_renderer_native_composite_unavailable")
 if int(r.type)==-2:
  mi=preview._image(r.mask_descriptor,catalog)
  if mi==null or mi.get_size()!=Vector2i(800,600):return _bad("otr_renderer_rule_mask_unverified")
 var physical:Array[int]=[model.physical(0),model.physical(1)]
 var q:Dictionary=model.begin_transition(ctx,r)
 if not q.ok:return q
 active={"owner":q.owner,"recipe":r,"scope":ctx.duplicate(true),"start_ms":now_ms,"last_ms":now_ms,"new_frame":b.duplicate(true),"old_frame":a.duplicate(true)}
 if settings.source_skip_latched:return _finish(ctx,catalog,"actual_source_skip")
 _show(ai,bi,mi,r)
 snow.bind_transition(preview._display_targets,physical)
 snow.update(now_ms,model.visible_front,true)
 return _ok("otr_renderer_registered",{"owner":q.owner,"visible_old":true,"source_pc":ctx.source_pc})
func _scope(ctx:Dictionary)->bool:
 if active.is_empty():return false
 for k:String in ["source","scene","epoch","visit_id","source_owner"]:
  if ctx.get(k)!=active.scope.get(k):return false
 return ctx.get("actual_source_owner")==true
func _finish(ctx:Dictionary,catalog,cause:String)->Dictionary:
 if not _scope(ctx):return _bad("otr_renderer_finish_scope_unverified")
 var chapter=stage._chapter_visual();var before:Dictionary=stage.snapshot();var frame:Dictionary=active.new_frame
 if not chapter._install(frame,catalog)or not _visible_matches(frame):
  stage.clear();stage.restore(before,catalog);_hide();return _bad("otr_renderer_visible_commit_or_readback_failed")
 var q:Dictionary=model.finish_transition(ctx,int(active.owner),{"owner":active.owner,"actual_visible_commit":true,"target_frame":frame})
 if not q.ok:
  stage.clear();stage.restore(before,catalog);_hide();return q
 var id:Variant=active.owner;var now_ms:int=int(active.last_ms)
 active={};_hide();snow.update(now_ms,model.visible_front,false)
 return _ok("otr_renderer_visible_complete",{"owner":id,"source_pc":q.source_pc,"cause":cause,"actual_visible_commit":true})
func sample(now_ms:int,ctx:Dictionary,catalog)->Dictionary:
 snow.update(now_ms,model.visible_front,not active.is_empty())
 if active.is_empty():return _ok("otr_renderer_idle")
 if not _scope(ctx)or now_ms<int(active.last_ms):return _bad("otr_renderer_clock_scope_invalid")
 active.last_ms=now_ms
 var phase:=clampf(float(now_ms-int(active.start_ms))/float(active.recipe.duration_ms),0.0,1.0)
 if phase>=1.0:return _finish(ctx,catalog,"natural_clock_complete")
 if material==null:return _bad("otr_renderer_material_owner_lost")
 material.set_shader_parameter("phase",phase);layout();return _ok("otr_renderer_running",{"owner":active.owner,"phase":phase})
func wait_original(ctx:Dictionary,owner_id:int,now_ms:int,settings:Dictionary,catalog)->Dictionary:
 if not settings.get("pump_ok")is bool or not settings.get("source_skip_latched")is bool or ctx.get("actual_source_cursor")!=true:return _bad("otr_renderer_wait_context_unverified")
 if not settings.pump_ok:return _bad("otr_renderer_source_pump_stopped")
 if active.is_empty():return _ok("otr_renderer_wait_idle")
 if not _scope(ctx)or owner_id!=int(active.owner):return _bad("otr_renderer_wrong_wait_owner")
 if settings.source_skip_latched:return _finish(ctx,catalog,"actual_source_wait_skip")
 return sample(now_ms,ctx,catalog)
func retire()->void:
 snow.retire()
 _hide()
 if is_instance_valid(overlay):overlay.queue_free()
 overlay=null;active={};model.retire()
