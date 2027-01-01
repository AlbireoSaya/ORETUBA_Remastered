extends Control
const FastLedger=preload("res://fast/ledger.gd")
const FastArchive := preload("res://fast/archive.gd")
const FastArt := preload("res://fast/art.gd")
## Isolated M01_01 actual Stage pilot. Source ownership/coords exact.
## Blur/cross sampling approximate; no native GPU parity or scene completion claim.
const DEVICE_SIZE=Vector2i(960,544)
const SHADER_CODE="""
shader_type canvas_item;
uniform sampler2D old_page : filter_linear, repeat_disable;
uniform sampler2D new_page : filter_linear, repeat_disable;
uniform float cross_amount=0.0;
uniform float blur_radius=0.0;
vec4 soft_sample(sampler2D tex,vec2 uv) {
 vec2 r=vec2(blur_radius/960.0,blur_radius/544.0);
 vec4 c=texture(tex,uv)*0.28;
 c+=(texture(tex,uv+vec2(r.x,0.0))+texture(tex,uv-vec2(r.x,0.0))+texture(tex,uv+vec2(0.0,r.y))+texture(tex,uv-vec2(0.0,r.y)))*0.12;
 c+=(texture(tex,uv+r)+texture(tex,uv-r)+texture(tex,uv+vec2(r.x,-r.y))+texture(tex,uv+vec2(-r.x,r.y)))*0.06;
 return c;
}
void fragment(){
 vec4 a=soft_sample(old_page,UV);
 vec4 b=soft_sample(new_page,UV);
 COLOR=mix(a,b,cross_amount);
}
"""
var _front:SubViewport
var _spare:SubViewport
var _display:TextureRect
var _mat:ShaderMaterial
var _front_rows:Dictionary={}
var _spare_rows:Dictionary={}
var _program:Dictionary={}
var _entry:Dictionary={}
var _cursor:=0
var _epoch:=0
var _paused:=false
var _effect:Dictionary={}
var _transition:Dictionary={}
var _radius:=0.0
var _radius_target:=0.0
var _radius_tween:Tween
var _catalog
func _ready():
 mouse_filter=Control.MOUSE_FILTER_IGNORE
 clip_contents=true
 var bg:=ColorRect.new();bg.color=Color.BLACK;bg.mouse_filter=Control.MOUSE_FILTER_IGNORE;add_child(bg);bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
 _front=_page();_spare=_page()
 _display=TextureRect.new();_display.mouse_filter=Control.MOUSE_FILTER_IGNORE;_display.expand_mode=TextureRect.EXPAND_IGNORE_SIZE;_display.stretch_mode=TextureRect.STRETCH_KEEP_ASPECT_CENTERED;add_child(_display);_display.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
 _mat=ShaderMaterial.new();var shader:=Shader.new();shader.code=SHADER_CODE;_mat.shader=shader;_display.material=_mat
 _refresh()
func _page()->SubViewport:
 var v:=SubViewport.new();v.size=DEVICE_SIZE;v.world_2d=World2D.new();v.disable_3d=true;v.render_target_update_mode=SubViewport.UPDATE_ALWAYS;v.transparent_bg=false;add_child(v)
 var base:=Node2D.new();base.name="rows";v.add_child(base)
 return v
func _refresh():
 _display.texture=_front.get_texture()
 _mat.set_shader_parameter("old_page",_front.get_texture())
 _mat.set_shader_parameter("new_page",_spare.get_texture())
 _mat.set_shader_parameter("cross_amount",0.0);_mat.set_shader_parameter("blur_radius",_radius)
func configure(path:String,sha:String,catalog)->bool:
 if not FastArt.exists(path) or FastArt.source_sha(path)!=sha:return false
 var d:Variant=FastLedger.document(path)
 if not d is Dictionary or d.get("schema")!="wingless-otv-m01-opening-pilot/1" or d.get("scene")!="M01_01" or not d.get("actions") is Array or d.actions.size()!=4:return false
 if d.actions[0].task!="Task120" or d.actions[1].task!="Task130" or d.actions[2].task!="Task140" or d.actions[3].task!="Task150":return false
 _program=d;_catalog=catalog
 return true
func begin(admission:Dictionary)->bool:
 if _program.is_empty() or admission.get("source")!="OTV" or admission.get("scene")!="M01_01" or admission.get("fresh_normal_no_jump")!=true or admission.get("chapter_prompt_absent")!=true or admission.get("exact_donor_ack")!=true or admission.get("epoch","").is_empty() or admission.get("visit_id","").is_empty():return false
 for i:int in [0,1]:
  if _texture(_program.actions[i])==null:return false
 clear();_entry=admission.duplicate(true);_cursor=0
 return true
func run(location:Dictionary,row:Dictionary)->Dictionary:
 if _entry.is_empty() or _cursor>=_program.actions.size() or row!=_program.actions[_cursor] or location.get("source")!="OTV" or location.get("scene")!="M01_01" or location.get("step")!=row.id or location.get("epoch")!=_entry.epoch or location.get("visit_id")!=_entry.visit_id:return _fail("otv_stage_pilot_pin_or_order")
 var generation:=_epoch
 match row.task:
  "Task120":
   if not _front_rows.is_empty() or not _put(_front,_front_rows,row):return _fail("otv_stage_black_unavailable")
  "Task130":
   if not _front_rows.has("0") or not _spare_rows.is_empty() or not _put(_spare,_spare_rows,row):return _fail("otv_stage_prepare_unavailable")
  "Task140":
   if not _front_rows.has("0") or not _spare_rows.has("10000910") or row.fields_first_occurrence.get("EffectNumber")!=[42.0,0.0] or row.fields_first_occurrence.get("Param")!=[4.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0]:return _fail("otv_stage_blur_pin")
   _effect={"slot":42,"priority":1,"source_param":row.fields_first_occurrence.Param.duplicate(),"grade":"source_parameter_exact_sampling_approximate"}
   _radius_target=4.0
   _radius_tween=create_tween();_radius_tween.tween_method(_set_radius,_radius,_radius_target,16.0/60.0)
   if _paused:_radius_tween.pause()
  "Task150":
   if not _front_rows.has("0") or not _spare_rows.has("10000910") or _effect.get("slot")!=42 or row.fields_first_occurrence.get("Type")!=0 or row.fields_first_occurrence.get("Time")!=30:return _fail("otv_stage_transition_prestate")
   # Source requires both capture readiness; Viewport textures exist before
   # actual target interpolation. Await two render/process updates.
   await get_tree().process_frame
   await get_tree().process_frame
   if generation!=_epoch or _front.get_texture()==null or _spare.get_texture()==null:return _fail("otv_stage_transition_cancelled")
   _transition={"source_type":0,"source_time":30,"source_observed_component_updates":60,"target_duration_ms":500,"ready":[true,true],"amount":0.0,"grade":"source_capture_adoption_exact_target_cross_approximate"}
   var elapsed:=0.0
   while elapsed<0.5 and generation==_epoch:
    await get_tree().process_frame
    if generation!=_epoch or not is_inside_tree():return _fail("otv_stage_transition_cancelled")
    if not _paused:elapsed+=get_process_delta_time()
    _set_cross(clampf(elapsed/0.5,0.0,1.0))
   if generation!=_epoch:return _fail("otv_stage_transition_cancelled")
   var old:=_front;_front=_spare;_spare=old
   _clear_rows(_spare,_front_rows)
   _front_rows=_spare_rows;_spare_rows={}
   var adopted:Dictionary=_front_rows["10000910"];_front_rows.erase("10000910")
   adopted["instance"]=910;adopted["priority"]=1;adopted["node"].z_index=-1
   _front_rows["910"]=adopted
   _transition["complete"]=true
   _refresh()
  _:return _fail("otv_stage_pilot_unsupported")
 _cursor+=1
 return {"ok":true,"status":"otv_stage_pilot_complete","task":row.task,"site":row.site.offset,"cursor":_cursor,"source_visual_grade":"approximate","snapshot":snapshot()}
func _set_radius(v:float):
 _radius=v;_mat.set_shader_parameter("blur_radius",v)
func _set_cross(v:float):
 _transition["amount"]=v;_mat.set_shader_parameter("cross_amount",v)
func _texture(row:Dictionary)->Texture2D:
 if row.get("bindings",[]).size()!=1:return null
 var b:Dictionary=row.bindings[0]
 if b.parts.size()!=1 or b.parts[0].operation!="file" or b.parts[0].part!="main":return null
 var p:Dictionary=b.parts[0];var disk:String=_catalog.physical_path(p.path)
 if disk.is_empty() or not FastArt.exists(disk) or FastArt.source_sha(disk)!=p.sha256:return null
 var compressed:=FastArt.info(disk)
 if compressed.is_empty():
  var f:=FileAccess.open(disk,FileAccess.READ)
  if f==null or f.get_length()!=p.bytes:return null
 elif int(compressed[0])!=int(p.bytes):return null
 var image:=preload("res://fast/arrival.gd").decode(disk)
 if image==null or image.is_empty() or image.get_width()!=int(b.geometry.raster_size[0]) or image.get_height()!=int(b.geometry.raster_size[1]):return null
 return ImageTexture.create_from_image(image)
func _put(page:SubViewport,rows:Dictionary,row:Dictionary)->bool:
 var t:=_texture(row)
 if t==null:return false
 var b:Dictionary=row.bindings[0];var n:=Sprite2D.new();n.texture=t;n.centered=true
 var ns:Array=b.geometry.native_size
 n.scale=Vector2(float(ns[0])/float(t.get_width()),float(ns[1])/float(t.get_height()))
 n.position=Vector2(row.device_position[0],row.device_position[1]);n.z_index=-int(row.priority)
 page.get_node("rows").add_child(n)
 rows[str(int(row.instance))]={"node":n,"instance":int(row.instance),"priority":int(row.priority),"asset_key":b.asset_key,"source_position":row.fields_first_occurrence.Position.duplicate(),"device_position":row.device_position.duplicate(),"native_size":ns.duplicate(),"alpha":1.0}
 return true
func _clear_rows(page:SubViewport,rows:Dictionary):
 for n:Node in page.get_node("rows").get_children():
  page.get_node("rows").remove_child(n);n.queue_free()
 rows.clear()
func clear():
 _epoch+=1;_entry={};_cursor=0;_effect={};_transition={}
 if _radius_tween!=null and _radius_tween.is_valid():_radius_tween.kill()
 _radius=0;_radius_target=0
 if _front!=null:_clear_rows(_front,_front_rows);_clear_rows(_spare,_spare_rows);_refresh()
func set_paused(v:bool):
 _paused=v
 if _radius_tween!=null and _radius_tween.is_valid():
  if v:_radius_tween.pause()
  else:_radius_tween.play()
func _snap_rows(rows:Dictionary)->Array:
 var out:Array=[]
 for r:Dictionary in rows.values():
  var copy:=r.duplicate(false);copy.erase("node");out.append(copy)
 return out
func snapshot()->Dictionary:
 return {"device_canvas":[960,544],"front_rows":_snap_rows(_front_rows),"spare_rows":_snap_rows(_spare_rows),"effect":_effect.duplicate(true),"blur_radius":_radius,"blur_target":_radius_target,"transition":_transition.duplicate(true),"cursor":_cursor,"source_visual_grade":"approximate"}
func _fail(reason:String)->Dictionary:return {"ok":false,"status":reason}
