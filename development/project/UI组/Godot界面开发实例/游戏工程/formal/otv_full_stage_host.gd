extends "res://formal/otv_stage_m01.gd"
## General OTV source visual host. Full source rows pinned; opt-in reference
## preview only. Unknown original defaults/renderer branch are explicitly
## reported, never relabeled native fidelity.
const ActorStage=preload("res://formal/otv_character_stage.gd")
var actors
const SavedStage = preload("res://formal/otv_route_saved_stage.gd")
var saved_row_index: Dictionary = {}
var saved_capture: Dictionary = {}
var saved_particle_source: Dictionary = {}
var saved_texture_fingerprint := ""

func saved_origin(row: Dictionary, binding: Dictionary, use_unified := true) -> Dictionary:
 return {"id":row.id,"scene":_entry.scene,"role":binding.role,"use_id":binding.use_id,
  "key":binding.asset_key,"fingerprint":saved_texture_fingerprint,"unified":use_unified}

func saved_texture(identity: Dictionary, binding: Dictionary, row: Dictionary) -> Texture2D:
 var selected := _picture_choice(str(identity.get("scene","")),row,binding)
 var cross:Dictionary=selected.get("cross_name_native_view",{})
 if not cross.is_empty():
  if (identity.get("id")!=row.get("id") or not str(row.id).begins_with("otv-stage:"+str(identity.scene)+":")
    or identity.get("role")!=binding.role or identity.get("use_id")!=binding.use_id or identity.get("key")!=binding.asset_key
    or not identity.get("unified") is bool):return null
  var expected:Variant=cross.old_sha256 if identity.unified else cross.original_stage_part_sha256
  if identity.get("fingerprint")!=expected:return null
  var recovered:Texture2D=_catalog.picture_selection_texture(selected)
  if recovered!=null:saved_texture_fingerprint=expected
  return recovered
 var picture := _tex(binding,row if identity.unified else {},identity.scene)
 return picture if saved_texture_fingerprint == identity.fingerprint else null
var _scenes:Dictionary={}
var _route:Dictionary={}
var _scene_rows:Array=[]
var _sprite_jobs:Dictionary={}
var _effects:Dictionary={}
var _quake:Dictionary={}
var _flash:ColorRect
var _particles_root:Node2D
var _particles:Array=[]
var _capture:SubViewport
var _clock:=0.0
var _source_carry:Dictionary={}
var _scene_receipts:Array=[]
var _effect_materials:Dictionary={}
var _approx_notes:Array=[]
var _eye_nodes:Array=[]
var _stable_page: SubViewport
var _stable_source: SubViewport
var _stable_sample_ready := false
var _native_page_action := false
const STABLE_IDLE_SIZE := Vector2i(2,2)
const NATIVE_PAGE_ACTIONS := ["InOut", "InOut_Act", "FadeIn", "FadeOut", "EyeCatch", "EyeCatchEnd",
 "EffectStart", "EffectEnd", "EffectQuake", "EffectQuakeEnd", "Flash", "SpriteBG", "SpriteDelete", "SpriteDeleteBG"]
const FULL_FRAGMENT="""
shader_type canvas_item;
uniform sampler2D old_page:filter_linear,repeat_disable;
uniform sampler2D new_page:filter_linear,repeat_disable;
uniform sampler2D rule_texture:filter_linear,repeat_disable;
uniform sampler2D capture_page:filter_linear,repeat_disable;
uniform sampler2D stable_page:filter_linear,repeat_disable;
uniform bool sample_stable_page=false;
uniform float cross_amount=0.0;
uniform float blur_radius=0.0;
uniform int blend_mode=0;
uniform float smear_extent=0.0;
uniform float wave_amount=0.0;
uniform float wave_phase=0.0;
uniform float noise_strength=0.0;
uniform float noise_seed=0.0;
uniform float zoom_amount=1.0;
uniform float zoom_y=0.5;
uniform float zoom_active=0.0;
uniform vec2 quake_offset=vec2(0.0);
uniform vec2 act_params=vec2(0.0);
vec4 soft_sample(sampler2D tex,vec2 uv){
 vec2 r=vec2(blur_radius/960.0,blur_radius/544.0);
 vec4 c=texture(tex,uv)*0.28;
 c+=(texture(tex,uv+vec2(r.x,0.0))+texture(tex,uv-vec2(r.x,0.0))+texture(tex,uv+vec2(0.0,r.y))+texture(tex,uv-vec2(0.0,r.y)))*0.12;
 c+=(texture(tex,uv+r)+texture(tex,uv-r)+texture(tex,uv+vec2(r.x,-r.y))+texture(tex,uv+vec2(-r.x,r.y)))*0.06;
 return c;
}
void fragment(){
 if(sample_stable_page){COLOR=texture(stable_page,UV);}
 else{
 vec2 uv=UV+quake_offset;
 uv.x+=sin(uv.y*18.8495559+wave_phase)*wave_amount;
 uv.y+=cos(uv.x*12.5663706+wave_phase)*wave_amount*0.5;
 vec4 a=soft_sample(old_page,uv);
 vec4 b=soft_sample(new_page,uv);
 if(zoom_active>0.0){vec2 zu=(uv-vec2(0.5,zoom_y))/max(zoom_amount,1.0)+vec2(0.5,0.5);a=mix(a,texture(capture_page,zu),zoom_active);}
 float t=cross_amount;
 if(blend_mode==1){COLOR=mix(a,vec4(1.0),clamp(t*2.0,0.0,1.0));}
 else if(blend_mode==2){COLOR=mix(vec4(1.0),b,clamp((t-0.5)*2.0,0.0,1.0));}
 else if(blend_mode==3){float dx=sin(uv.y*18.8495559+t*6.2831853)*sin(t*3.14159265)*smear_extent/960.0;COLOR=mix(soft_sample(old_page,uv+vec2(dx,0.0)),soft_sample(new_page,uv-vec2(dx,0.0)),t);}
 else if(blend_mode==4){float r=texture(rule_texture,UV).r;float m=1.0-smoothstep(t-0.045,t+0.045,r);COLOR=mix(a,b,m);}
 else if(blend_mode==5){float bend=sin(t*3.14159265)*act_params.x;vec2 q=uv-vec2(0.5);float angle=length(q)*bend;vec2 u=vec2(q.x*cos(angle)-q.y*sin(angle),q.x*sin(angle)+q.y*cos(angle))+vec2(0.5);COLOR=mix(soft_sample(old_page,u),soft_sample(new_page,uv),t);}
 else if(blend_mode==6){float grid=max(act_params.x/960.0,0.01);vec2 q=floor(uv/grid)*grid+vec2(grid*0.5);COLOR=mix(soft_sample(old_page,mix(uv,q,sin(t*3.14159265))),soft_sample(new_page,uv),t);}
 else{COLOR=mix(a,b,t);}
 float rng=fract(sin(dot(floor(UV*vec2(1280.0,720.0))+vec2(noise_seed,noise_seed*0.71),vec2(12.9898,78.233)))*43758.5453);
 COLOR.rgb=mix(COLOR.rgb,vec3(1.0),rng*noise_strength);
 }
}
"""
const SPRITE_SHADER="""
shader_type canvas_item;
uniform float grayscale=0.0;
uniform vec3 gamma_value=vec3(1.0);
uniform sampler2D rule_texture:filter_linear,repeat_disable;
uniform bool use_rule=false;
uniform float rule_progress=1.0;
uniform bool reverse_rule=false;
void fragment(){vec4 c=texture(TEXTURE,UV)*COLOR;
 c.rgb=mix(c.rgb,vec3(dot(c.rgb,vec3(0.299,0.587,0.114))),grayscale);
 c.rgb=pow(max(c.rgb,vec3(0.00001)),gamma_value);
 if(use_rule){float r=texture(rule_texture,UV).r;float m=1.0-smoothstep(rule_progress-0.045,rule_progress+0.045,r);c.a*=reverse_rule?1.0-m:m;}
 COLOR=c;}
"""
func _ready():
 super()
 var sh:=Shader.new();sh.code=FULL_FRAGMENT;_mat.shader=sh
 _stable_page=SubViewport.new()
 _stable_page.name="StableSceneSample"
 _stable_page.disable_3d=true
 _stable_page.gui_disable_input=true
 _stable_page.size=STABLE_IDLE_SIZE
 _stable_page.render_target_update_mode=SubViewport.UPDATE_DISABLED
 add_child(_stable_page)
 _mat.set_shader_parameter("stable_page",_stable_page.get_texture())
 RenderingServer.frame_post_draw.connect(_stable_frame_drawn)
 visibility_changed.connect(_stable_visibility_changed)
 _flash=ColorRect.new();_flash.color=Color(1,1,1,0);_flash.mouse_filter=Control.MOUSE_FILTER_IGNORE;_overlay.add_child(_flash)
 _particles_root=Node2D.new();_overlay.add_child(_particles_root)
 _cover.move_to_front()
 var nf:=Node2D.new();nf.name="actors";_front.add_child(nf)
 var ns:=Node2D.new();ns.name="actors";_spare.add_child(ns)
 actors=ActorStage.new();add_child(actors)
 _layout_overlay()

## Render the same World2D at the actual output resolution on settled HD pages.
## The original front/spare and zoom capture textures keep their native rasters.
func _refresh_stable_sample() -> void:
 if (not is_visible_in_tree() or _entry.is_empty() or _native_page_action
  or not _effects.is_empty() or not _quake.is_empty() or not _eye_state.is_empty()
  or not _sprite_jobs.is_empty() or (not _transition.is_empty() and not _transition.get("complete",false))
  or _cover.color.a > 0.0 or _flash.color.a > 0.0 or not _front_has_hd_texture()):
  _disable_stable_sample()
  return
 var output_size := _visible_output_size()
 if output_size.x <= DEVICE_SIZE.x or output_size.y <= DEVICE_SIZE.y:
  _disable_stable_sample()
  return
 if _stable_source == _front and _stable_page.size == output_size:
  return
 _disable_stable_sample()
 _stable_page.world_2d=_front.world_2d
 _stable_page.size=output_size
 _stable_page.canvas_transform=Transform2D.IDENTITY.scaled(Vector2(output_size) / Vector2(DEVICE_SIZE))
 _stable_source=_front
 _stable_page.render_target_update_mode=SubViewport.UPDATE_ALWAYS

func _visible_output_size() -> Vector2i:
 var viewport := _overlay.get_viewport()
 # The final viewport transform carries the render stretch in canvas-items mode.
 # CanvasItem's screen transform and ViewportTexture's reported dimensions can
 # differ from actual raster pixels after a Win32 client resize.
 var transform := viewport.get_final_transform()*_overlay.get_global_transform_with_canvas()
 var output := Vector2i((_overlay.size*transform.get_scale().abs()).round())
 var window := viewport as Window
 if window != null and DisplayServer.get_name() != "headless":
  output=output.min(DisplayServer.window_get_size(window.get_window_id()))
 return output

func _front_has_hd_texture() -> bool:
 for row: Dictionary in _front_rows.values():
  var native: Array = row.native_size
  if _above_native_size(row.node,Vector2(native[0],native[1])):
   return true
 for actor: Dictionary in actors._actors.values():
  if not actor.staged and _above_native_size(actor.node,actor.native_size):
   return true
 return false

func _above_native_size(sprite: Sprite2D,native_size: Vector2) -> bool:
 if not is_instance_valid(sprite) or not sprite.is_visible_in_tree() or sprite.modulate.a <= 0.0 or sprite.texture == null:
  return false
 var raster := sprite.texture.get_size()
 return raster.x > native_size.x and raster.y > native_size.y

func _stable_frame_drawn() -> void:
 if _stable_source != null and _stable_source == _front and not _stable_sample_ready:
  _stable_sample_ready=true
  _mat.set_shader_parameter("sample_stable_page",true)

func _disable_stable_sample(release_target := false) -> void:
 if _stable_page == null:
  return
 if _stable_source != null or _stable_sample_ready:
  _stable_source=null
  _stable_sample_ready=false
  _mat.set_shader_parameter("sample_stable_page",false)
  _stable_page.render_target_update_mode=SubViewport.UPDATE_DISABLED
 if release_target and _stable_page.size != STABLE_IDLE_SIZE:
  _stable_page.size=STABLE_IDLE_SIZE

func _stable_visibility_changed() -> void:
 if not is_visible_in_tree():
  _disable_stable_sample(true)

func _layout_overlay():
 super()
 if _overlay==null:return
 if _flash!=null:_flash.size=_overlay.size
 if _particles_root!=null:_particles_root.scale=Vector2(_overlay.size.x/960.0,_overlay.size.y/544.0)
 for row:Dictionary in _eye_nodes:
  if not is_instance_valid(row.node):continue
  var sc:=Vector2(_overlay.size.x/960.0,_overlay.size.y/544.0)
  row.node.position=Vector2(row.rect[0],row.rect[1])*sc;row.node.size=Vector2(row.rect[2],row.rect[3])*sc
func configure_full(stage_path:String,stage_sha:String,character_path:String,character_sha:String,route_path:String,route_sha:String,catalog)->bool:
 if not FileAccess.file_exists(stage_path) or FileAccess.get_file_as_string(stage_path).is_empty() or FileAccess.get_sha256(stage_path)!=stage_sha or not FileAccess.file_exists(route_path) or FileAccess.get_sha256(route_path)!=route_sha:return false
 var d:Variant=JSON.parse_string(FileAccess.get_file_as_string(stage_path));var rr:Variant=JSON.parse_string(FileAccess.get_file_as_string(route_path))
 if not d is Dictionary or d.schema!="wingless-otv-source-stage-evidence/1" or d.scenes.size()!=27 or not rr is Dictionary or rr.schema!="wingless-otv-normal-route-controls/1" or rr.scenes.size()!=27:return false
 _scenes={};_route={};saved_row_index={};var count:=0
 for r:Dictionary in rr.scenes:_route[r.scene]=r.duplicate(true)
 for s:Dictionary in d.scenes:
  if not _route.has(s.scene) or _route[s.scene].source_sha256!=s.source_sha256 or _route[s.scene].scene_sha256!=s.scene_sha256:return false
  var last:=-1
  for row:Dictionary in s.rows:
   if row.id!="otv-stage:%s:%d"%[s.scene,int(row.site.offset)] or int(row.site.offset)<=last or row.site.coordinate!="PSV_BYTE" or row.source_gate.eligibility!="normal_body":return false
   last=int(row.site.offset);count+=1;saved_row_index[row.id]=row
  _scenes[s.scene]=s.duplicate(true)
 if count!=2222:return false
 _catalog=catalog
 return actors.configure(character_path,character_sha,catalog,_front.get_node("actors"),_spare.get_node("actors"))
func scene_preflight(sn:String,allow_projection:=false)->Dictionary:
 if not _scenes.has(sn):return _fail("otv_scene_unknown")
 var missing:Array=[];var unsupported:Array=[];var seen:Dictionary={}
 for row:Dictionary in _scenes[sn].rows:
  if row.kind.begins_with("Character"):
   var id:="otv-character:"+sn+":"+str(int(row.site.offset))
   var p:Dictionary=actors._pins.get(id,{})
   if p.is_empty() or (p.row.source_fields.get("SpriteMax",p.row.children.size())!=p.row.children.size() and not (allow_projection and ((sn=="M01_04" and row.task=="Task170") or (sn=="M07_01" and row.task=="Task1170")))):
    unsupported.append({"site":row.id,"reason":"original SpriteMax child-count unresolved"})
  for b:Dictionary in row.bindings:
   if b.kind!="image":continue
   var pick:=_picture_choice(sn,row,b)
   if not pick.is_empty():
    var key:String=pick.rendition.target_id
    if seen.has(key):continue
    seen[key]=true
    if not _catalog.picture_selection_available(pick):missing.append({"asset":b.asset_key,"rendition":key})
    continue
   for p:Dictionary in b.parts:
    if seen.has(p.sha256):continue
    seen[p.sha256]=true
    var disk:String=_catalog.physical_path(p.path)
    if disk.is_empty() or not FileAccess.file_exists(disk) or FileAccess.get_sha256(disk)!=p.sha256:missing.append({"asset":b.asset_key,"path":p.path,"sha256":p.sha256,"bytes":p.bytes})
 return {"ok":missing.is_empty() and unsupported.is_empty(),"missing":missing,"unsupported":unsupported,"source_tasks":_scenes[sn].rows.size()}
func begin_scene(admit:Dictionary,cary:Dictionary={})->bool:
 var sn:String=admit.get("scene","")
 if _window==null or not _scenes.has(sn) or admit.get("source")!="OTV" or admit.get("normal_source_entry")!=true or admit.get("visual_preview_only")!=true or admit.get("fresh_normal_no_jump")!=true or admit.get("epoch","").is_empty() or admit.get("visit_id","").is_empty():return false
 var carry_ok:bool=not cary.is_empty() and cary==_source_carry and cary.get("next_scene")==sn and cary.get("epoch")==admit.epoch
 if not carry_ok and (sn!="M01_01" or admit.get("exact_donor_ack")!=true):return false
 if not scene_preflight(sn,admit.get("allow_actor_count_projection")==true).ok:return false
 if not carry_ok:clear()
 _entry=admit.duplicate(true);_scene_rows=_scenes[sn].rows
 if sn=="M09_01" and admit.get("movie_boundary_preview")==true:_scene_rows=_scene_rows.filter(func(r):return int(r.site.offset)<147019)
 _cursor=0;_scene_receipts=[];_source_carry={}
 var ids:Array=[]
 for row:Dictionary in _scene_rows:
  if row.kind.begins_with("Character"):ids.append("otv-character:"+sn+":"+str(int(row.site.offset)))
 return actors.begin(admit,ids,carry_ok)
func finish_scene(location:Dictionary)->Dictionary:
 if _entry.is_empty() or location.get("source")!="OTV" or location.get("scene")!=_entry.scene or location.get("epoch")!=_entry.epoch or location.get("visit_id")!=_entry.visit_id or _cursor!=_scene_rows.size() or not _cg_pending.is_empty():return {}
 var r:Dictionary=_route[_entry.scene]
 var result={"source":"OTV","scene":_entry.scene,"epoch":_entry.epoch,"visit_id":_entry.visit_id,"next_scene":r.source_target,"source_read_bank_index":r.source_read_bank_index,"source_terminal_task":r.source_terminal.task,"source_terminal_site":r.source_terminal.byte_start,"completed_visual_tasks":_cursor,"owner_state":snapshot()}
 _source_carry=result.duplicate(true)
 return result
func source_row_ready(location:Dictionary,row:Dictionary)->bool:
 return not _entry.is_empty() and location.get("source")=="OTV" and location.get("scene")==_entry.scene and location.get("epoch")==_entry.epoch and location.get("visit_id")==_entry.visit_id and location.get("step")==row.get("id") and _cursor<_scene_rows.size() and row==_scene_rows[_cursor]
func run(location:Dictionary,row:Dictionary)->Dictionary:
 if _entry.is_empty() or location.get("source")!="OTV" or location.get("scene")!=_entry.scene or location.get("epoch")!=_entry.epoch or location.get("visit_id")!=_entry.visit_id or location.get("step")!=row.get("id") or _cursor>=_scene_rows.size() or row!=_scene_rows[_cursor]:return _fail("otv_full_stage_source_pin")
 var gen:=_epoch
 _native_page_action=row.kind in NATIVE_PAGE_ACTIONS
 if _native_page_action:
  _disable_stable_sample()
 var result:=await _run_source_row(location,row)
 if gen==_epoch:
  _native_page_action=false
 return result

func _run_source_row(location:Dictionary,row:Dictionary)->Dictionary:
 var gen:=_epoch;var f:Dictionary=row.fields_first_occurrence
 var extra:Dictionary={}
 if row.kind.begins_with("Character"):
  var id:String="otv-character:"+_entry.scene+":"+str(int(row.site.offset))
  var p:Dictionary=actors._pins.get(id,{})
  if p.is_empty():return _fail("otv_character_source_missing")
  var ar:Dictionary=await actors.run(location.merged({"step":id},true),p.row)
  if not ar.ok:return ar
  if p.row.source_fields.get("SpriteMax",p.row.children.size())!=p.row.children.size():
   _approx_notes.append({"site":row.id,"reason":"preview-only explicit written child rendering; native SpriteMax factory selection unresolved","raw_max":p.row.source_fields.SpriteMax,"explicit_children":p.row.children.size()})
 elif row.kind in ["SpriteBG","SpriteBS","Sprite"]:
  if not await _sprite_task(row,gen):return _fail("otv_sprite_task_failed")
  if f.has("CGFlag"):
   var b:Dictionary=_binding(row,["stage-background","staged-picture","stage-sprite"])
   extra["source_cg_prepared"]={"prepared":true,"flag":int(f.CGFlag),"asset_key":b.asset_key,"asset_use_id":int(b.use_id),"asset_sha256":b.parts[0].sha256}
   _cg_pending.append({"site":row.site.offset,"task":row.task,"cg_flag":int(f.CGFlag),"status":"source_profile_receipt_pending"})
 elif row.kind in ["SpriteDelete","SpriteDeleteBG"]:
  if not await _delete_task(row,gen):return _fail("otv_sprite_delete")
 elif row.kind=="SpriteMove":
  if not await _move_task(row,gen):return _fail("otv_sprite_move")
 elif row.kind=="SpriteMoveEnd":
  if not await _wait_sprite(str(int(f.Sprite)),gen):return _fail("superseded")
 elif row.kind in ["InOut","InOut_Act"]:
  if not await _full_transition(row,gen):return _fail("otv_staged_capture")
 elif row.kind in ["FadeOut","FadeIn"]:
  if f.Type!=0:return _fail("otv_fade_type")
  var c:=_rgba(f.Color);var alpha:=_cover.color.a;var target:=c.a if row.kind=="FadeOut" else 0.0
  _cover.color=Color(c.r,c.g,c.b,alpha)
  if not await _anim(float(f.Time)/60.0,gen,func(t):_cover.color.a=lerpf(alpha,target,t)):return _fail("superseded")
  _cover_state={"alpha":target,"source_time":f.Time,"source_task":row.task}
  if row.kind=="FadeOut":
   extra["source_voice_stop_required"]=true
   if f.SpriteDelete==1:_clear_rows(_front,_front_rows);_clear_rows(_spare,_spare_rows);_sprite_jobs={}
 elif row.kind=="Window":
  if f.Visible!=0 or f.WindowNumber!=-1:return _fail("otv_window_scope")
  var a:float=_window.modulate.a
  if not await _anim(16.0/60.0,gen,func(t):_window.modulate.a=lerpf(a,0.0,t)):return _fail("superseded")
  _window.hide();_window_state={"visible":false,"source_task":row.task,"source_update_count":16}
 elif row.kind=="TimeWait":
  if not await _anim(float(int(float(f.Time)*1000.0/60.0)+1)/1000.0,gen,func(_t):pass):return _fail("superseded")
 elif row.kind=="EyeCatch":
  if not await _eye_open(row,gen):return _fail("otv_eyecatch")
 elif row.kind=="EyeCatchEnd":
  if not await _eye_close(f,gen):return _fail("superseded")
 elif row.kind=="EffectStart":
  if not _effect_start(row):return _fail("otv_effect_start")
 elif row.kind=="EffectEnd":
  if not await _effect_end(f,gen):return _fail("otv_effect_end")
 elif row.kind=="EffectQuake":
  _quake={"raw":f.duplicate(true),"elapsed":0.0,"duration":float(f.Time)/60.0}
  if f.Wait==1:
   while gen==_epoch and not _quake.is_empty():await get_tree().process_frame
 elif row.kind=="EffectQuakeEnd":
  _quake={};_mat.set_shader_parameter("quake_offset",Vector2.ZERO)
  await get_tree().process_frame
 elif row.kind=="Flash":
  var c:=_rgba(f.Color);_flash.color=Color(c.r,c.g,c.b,0)
  if not await _anim(float(f.InTime)/60.0,gen,func(t):_flash.color.a=c.a*t):return _fail("superseded")
  if not await _anim(float(f.OutTime)/60.0,gen,func(t):_flash.color.a=c.a*(1.0-t)):return _fail("superseded")
 else:return _fail("otv_full_stage_unsupported")
 if gen!=_epoch:return _fail("superseded")
 _cursor+=1
 var receipt={"ok":true,"status":"otv_stage_visual_preview_complete","task":row.task,"site":row.site.offset,"epoch":location.epoch,"visit_id":location.visit_id,"cursor":_cursor,"source_visual_grade":"approximate"}
 receipt.merge(extra,true);_scene_receipts.append({"id":row.id,"site":row.site.offset,"task":row.task,"grade":"approximate"})
 return receipt
func _binding(row:Dictionary,roles:Array)->Dictionary:
 for b:Dictionary in row.bindings:
  if b.role in roles:return b
 return {}
func _tex(b:Dictionary, row:Dictionary={}, scene: String="") -> Texture2D:
 saved_texture_fingerprint=""
 if b.is_empty() or b.parts.size()!=1:return null
 if scene.is_empty():scene=_entry.get("scene","")
 var pick:=_picture_choice(scene,row,b)
 if not pick.is_empty():
  var unified:Texture2D=_catalog.picture_selection_texture(pick)
  if unified==null:return null
  var parts:Array=pick.rendition.parts
  saved_texture_fingerprint=parts[0].sha256 if parts.size()==1 else str(pick.rendition.target_id)
  if pick.get("gate_policy",{}).get("kind")=="otv_shared_native_portrait_view":
   saved_texture_fingerprint=pick.otv_native_view.original_png_sha256
  if pick.has("cross_name_native_view"):
   saved_texture_fingerprint=pick.cross_name_native_view.old_sha256
  return unified
 var part:Dictionary=b.parts[0]
 var old:Texture2D=_catalog.verified_picture_texture(part.path,part.sha256,part.get("bytes"),b.geometry.raster_size)
 if old!=null:saved_texture_fingerprint=part.sha256
 return old
func _picture_choice(scene:String,row:Dictionary,b:Dictionary)->Dictionary:
 # These original consumers still sample fixed texel rectangles.
 if b.role in ["eye-mode1-background","eye-mode1-left-panel","effect-particle-atlas-lightball"]:return {}
 var site:Dictionary=row.get("site",{})
 if not scene.is_empty() and site.get("coordinate")=="PSV_BYTE" \
   and row.get("task") != null and site.get("line") != null and row.get("all_original_use_ids", []).has(b.get("use_id")):
  var request:Dictionary={"source":"OTV","scene":scene,"site":"Task%d:L%d"%[int(row.task),int(site.line)],
   "use_id":b.use_id,"asset_key":b.asset_key,"role":b.role}
  var context:Dictionary={"original_site_admitted":true}
  if b.role in ["stage-background","staged-picture","stage-sprite"] and b.parts.size()==1:
   var stage_part:Dictionary=b.parts[0]
   if stage_part.get("operation")=="file" and stage_part.get("part")=="main":
    context["otv_stage_part_sha256"]=stage_part.get("sha256")
    context["otv_stage_site_sha256"]=site.get("site_sha256")
    context["otv_stage_canvas"]=b.get("geometry",{}).get("native_size")
  if b.role in ["character_pose","character_staged_pose"] and b.parts.size()==1:
   request["site"]="%s:L%d"%[row.task,int(site.line)]
   context["otv_original_png_sha256"]=b.parts[0].get("sha256")
   context["otv_original_canvas"]=b.get("geometry",{}).get("native_size")
  return _catalog.picture_selection(request,context)
 return {}
func _rgba(v:Array)->Color:return Color(v[0]/255.0,v[1]/255.0,v[2]/255.0,v[3]/255.0)
func _new_sprite(row:Dictionary,b:Dictionary,t:Texture2D,parent:SubViewport,staged:bool)->Dictionary:
 var f:Dictionary=row.fields_first_occurrence;var n:=Sprite2D.new();n.texture=t;n.centered=true
 var g:Array=b.geometry.native_size;var scale:=float(f.get("Scale",1.0))
 n.scale=Vector2(g[0]/float(t.get_width()),g[1]/float(t.get_height()))*scale
 n.position=Vector2(f.Position[0]*0.75,f.Position[1]*0.75+2.0)
 n.z_index=-int(f.Priority)
 var sh:=Shader.new();sh.code=SPRITE_SHADER;var m:=ShaderMaterial.new();m.shader=sh
 m.set_shader_parameter("grayscale",float(f.get("Grayscale",0)))
 var gam:Variant=f.get("Gamma",[1.0,1.0,1.0]);if gam is Array:m.set_shader_parameter("gamma_value",Vector3(gam[0],gam[1],gam[2]))
 n.material=m;parent.get_node("rows").add_child(n)
 return {"node":n,"instance":int(f.Texture)+(10000000 if staged else 0),"priority":int(f.Priority)+(100 if staged else 0),"asset_key":b.asset_key,"source_position":f.Position.duplicate(),"device_position":[n.position.x,n.position.y],"native_size":g.duplicate(),"alpha":1.0,"scale":scale,"raw_fields":f.duplicate(true),"staged":staged}
func _sprite_task(row:Dictionary,gen:int)->bool:
 var f:Dictionary=row.fields_first_occurrence;var staged:bool=row.kind=="SpriteBS";var table:=_spare_rows if staged else _front_rows
 var b:=_binding(row,["stage-background","staged-picture","stage-sprite"]);var t:=_tex(b,row)
 if t==null:return false
 var item:=_new_sprite(row,b,t,_spare if staged else _front,staged);var key:=str(int(item.instance))
 item["saved_origin"]=saved_origin(row,b)
 if staged:
  if table.has(key):_remove_sprite(table,key)
  table[key]=item;return true
 var clear_all:bool=row.kind=="SpriteBG" and f.get("SpriteDelete",1)==1
 var fade:bool=row.kind=="SpriteBG" and f.get("FadeIn",0)==1
 var old_keys:Array=[]
 if clear_all:old_keys=table.keys()
 elif table.has(key):old_keys=[key]
 # Keep prior rows until new source fade completes; source same key gets
 # negative temporary identity. Unknown allocator priority reuse labeled.
 for k:String in old_keys:
  if not table.has(k):continue
  if not fade:_remove_sprite(table,k);continue
  if k==key:
   var old:Dictionary=table[k];table.erase(k);var neg:=str(-int(item.instance)-1);old.instance=-int(item.instance)-1;table[neg]=old
   old_keys[old_keys.find(k)]=neg
 table[key]=item
 if not fade:return true
 var time:float=float(f.get("Time",30))/60.0
 if not f.has("Time"):_approx_notes.append({"site":row.id,"reason":"source Time omitted; target visual fade default30 frames approximation"})
 if time<=0.0:
  for k:String in old_keys:_remove_sprite(table,k)
  return true
 item.node.z_index=-1
 if clear_all:
  for k:String in old_keys:
   if table.has(k):table[k].node.z_index=-int(table[k].priority)-11
 var mask:Dictionary=_binding(row,["sprite-layer-mask"]);var rule:=_tex(mask,row)
 if rule!=null:item["saved_rule"]=saved_origin(row,mask)
 if rule!=null:item.node.material.set_shader_parameter("rule_texture",rule);item.node.material.set_shader_parameter("use_rule",true);item.node.material.set_shader_parameter("rule_progress",0.0)
 else:item.node.modulate.a=0
 item.alpha=0.0
 _sprite_jobs[key]={"kind":"fade_in","elapsed":0.0,"duration":time,"old_keys":old_keys,"rule":rule!=null,"row":item}
 if f.get("FadeWait",0)==1:return await _wait_sprite(key,gen)
 return true
func _remove_sprite(table:Dictionary,key:String):
 if not table.has(key):return
 var n:Node=table[key].node
 if is_instance_valid(n):
  if n.get_parent()!=null:n.get_parent().remove_child(n)
  n.queue_free()
 table.erase(key);_sprite_jobs.erase(key)
func _delete_task(row:Dictionary,gen:int)->bool:
 var f:Dictionary=row.fields_first_occurrence;var key:=str(int(f.SpriteNumber))
 if not _front_rows.has(key):return true
 var time:=float(f.Time)/60.0 if f.get("FadeOut",1)==1 else 0.0
 if time<=0.0:_remove_sprite(_front_rows,key);return true
 var item:Dictionary=_front_rows[key]
 var mask:Dictionary=_binding(row,["sprite-deletion-mask"]);var rule:=_tex(mask,row)
 if rule!=null:item["saved_rule"]=saved_origin(row,mask)
 if rule!=null:item.node.material.set_shader_parameter("rule_texture",rule);item.node.material.set_shader_parameter("use_rule",true);item.node.material.set_shader_parameter("reverse_rule",true);item.node.material.set_shader_parameter("rule_progress",0.0)
 _sprite_jobs[key]={"kind":"fade_out","elapsed":0.0,"duration":time,"row":item,"rule":rule!=null}
 if row.kind=="SpriteDeleteBG" or f.get("FadeWait",0)==1:return await _wait_sprite(key,gen)
 return true
func _move_task(row:Dictionary,gen:int)->bool:
 var f:Dictionary=row.fields_first_occurrence;var key:=str(int(f.get("SpriteNumber",f.get("Texture",-1))))
 if not _front_rows.has(key):return true
 var item:Dictionary=_front_rows[key];var pos:Array=f.Position
 var time:=float(f.Time)/60.0;var dest:=Vector2(pos[0]*.75,pos[1]*.75+2.0);var scale:=float(f.get("Scale",item.scale))
 if time<=0.0:item.node.position=dest;item.scale=scale;return true
 _sprite_jobs[key]={"kind":"move","elapsed":0.0,"duration":time,"row":item,"from":item.node.position,"to":dest,"from_scale":item.scale,"to_scale":scale}
 if f.get("Wait",1)==1:return await _wait_sprite(key,gen)
 return true
func _wait_sprite(key:String,gen:int)->bool:
 while gen==_epoch and _sprite_jobs.has(key):await get_tree().process_frame
 return gen==_epoch
func _full_transition(row:Dictionary,gen:int)->bool:
 if _spare_rows.is_empty() and actors._staged.is_empty():return false
 var f:Dictionary=row.fields_first_occurrence
 # Capture both physical pages; prior active effects remain a separate owner.
 await get_tree().process_frame;await get_tree().process_frame
 if gen!=_epoch:return false
 var mode:=0;var adoption:=0.0
 if row.kind=="InOut" and f.Type!=0:
  var rule:=_tex(_binding(row,["transition-rule-mask"]),row);if rule==null:return false
  _mat.set_shader_parameter("rule_texture",rule);mode=4
 elif row.kind=="InOut_Act":
  adoption=0.5
  match int(f.Type):
   5:mode=1 if f.Param==0 else 2
   6:mode=3;_mat.set_shader_parameter("smear_extent",float(f.Param[1]))
   1:mode=5;_mat.set_shader_parameter("act_params",Vector2(f.Param[0],f.Param[1]))
   2:mode=6;_mat.set_shader_parameter("act_params",Vector2(f.Param[1],f.Param[0]))
   0,7:mode=0;_approx_notes.append({"site":row.id,"reason":"source Act kernel unavailable; target cross approximation"})
   _:return false
 _mat.set_shader_parameter("blend_mode",mode)
 var captured_old:=_front_rows;var captured_actors:Dictionary={}
 var staged:=_spare_rows;var adopted:=false
 _transition={"source_type":f.Type,"source_param":f.get("Param"),"source_time":f.Time,"amount":0.0,"adopted":false,"ready":[true,true],"grade":"approximate"}
 # Keep texture capture resources while source logical adoption occurs.
 if adoption==0.0:
  captured_actors=actors.adopt_staged_logical();_adopt_all(staged);adopted=true
 var seconds:=float(f.Time)/60.0;var elapsed:=0.0
 while elapsed<seconds and gen==_epoch:
  await get_tree().process_frame
  if not _paused:elapsed+=get_process_delta_time()
  var t:=clampf(elapsed/seconds,0.0,1.0);_set_cross(t)
  if not adopted and t>=adoption:captured_actors=actors.adopt_staged_logical();_adopt_all(staged);adopted=true
 if gen!=_epoch:return false
 if not adopted:captured_actors=actors.adopt_staged_logical();_adopt_all(staged)
 var old:=_front;_front=_spare;_spare=old
 _clear_rows(_spare,captured_old);actors.finish_adoption(captured_actors,_front.get_node("actors"),_spare.get_node("actors"))
 _sprite_jobs={};_transition["complete"]=true;_refresh();_mat.set_shader_parameter("blend_mode",0)
 return true
func _adopt_all(staged:Dictionary):
 _front_rows={}
 for item:Dictionary in staged.values():
  item.instance=int(item.instance)-10000000;item.priority=int(item.priority)-100;item.staged=false;item.node.z_index=-int(item.priority);_front_rows[str(item.instance)]=item
 _spare_rows={};_transition.adopted=true
func _eye_open(row:Dictionary,gen:int)->bool:
 if not _eye_state.is_empty():return false
 var image:Array=row.fields_first_occurrence.Image
 if int(image[0])==0:
  var b:=_binding(row,["eye-mode0-halves"]);var t:=_tex(b,row);if t==null:return false
  for i:int in [0,1]:
   var at:=AtlasTexture.new();at.atlas=t;at.region=Rect2(0,t.get_height()*0.5*i,t.get_width(),t.get_height()*0.5)
   _eye_part(at,[0,272*i,960,272],saved_origin(row,b))
 else:
  var bg_binding:Dictionary=_binding(row,["eye-mode1-background"])
  var bg:=_tex(bg_binding);var bg_origin:=saved_origin(row,bg_binding,false)
  var panel_binding:Dictionary=_binding(row,["eye-mode1-left-panel"])
  var left:=_tex(panel_binding);var panel_origin:=saved_origin(row,panel_binding,false)
  if bg==null or left==null:return false
  var back:=AtlasTexture.new();back.atlas=bg;back.region=Rect2(0,0,960,544);_eye_part(back,[0,0,960,544],bg_origin)
  var panel:=AtlasTexture.new();panel.atlas=left;panel.region=Rect2(1.3333,0,312,517);_eye_part(panel,[17,16.5,312,517],panel_origin)
  if image.size()>=4 and int(image[3])>=0:
   var tile:=int(image[3]);var at:=AtlasTexture.new();at.atlas=bg;at.region=Rect2((tile%6)*169,545+(tile/6)*19,169,18)
   # Integer atlas row quotient.
   at.region.position.y=545+floori(float(tile)/6.0)*19
   _eye_part(at,[669.5,475,169,18],bg_origin)
 _layout_overlay();_eye_state={"raw_image":image.duplicate(),"source_open_updates":9,"mode":int(image[0]),"source_grade":"exact native rectangles; target interpolation approximate"}
 _eye_root.modulate.a=0
 return await _anim(9.0/60.0,gen,func(t):
  _eye_root.modulate.a=t
  if int(image[0])==1 and _eye_nodes.size()>1:
   var tex:AtlasTexture=_eye_nodes[1].node.texture;tex.region.position.x=lerpf(1.3333,13.3333,t)
 )
func _eye_part(tex:Texture2D,rect:Array,source:Dictionary):
 var n:=TextureRect.new();n.texture=tex;n.expand_mode=TextureRect.EXPAND_IGNORE_SIZE;n.stretch_mode=TextureRect.STRETCH_SCALE;n.mouse_filter=Control.MOUSE_FILTER_IGNORE;_eye_root.add_child(n)
 _eye_nodes.append({"node":n,"rect":rect,"source":source})
func _eye_close(f:Dictionary,gen:int)->bool:
 if _eye_state.is_empty():return true
 if f.Fade>0 and not await _anim(float(f.Fade)/60.0,gen,func(t):_eye_root.modulate.a=1.0-t):return false
 await get_tree().process_frame
 if gen!=_epoch:return false
 _clear_eye();_eye_nodes=[];return true
func _effect_start(row:Dictionary)->bool:
 var f:Dictionary=row.fields_first_occurrence;var id:=str(int(f.EffectNumber[0]));var old:Dictionary=_effects.get(id,{})
 var e={"id":int(id),"raw":f.duplicate(true),"elapsed":0.0,"fade":float(f.Fade)/60.0,"gain":1.0 if f.Fade==0 else 0.0,"retiring":false}
 if int(id)==42:
  var prior:float=old.get("target",0.0);e["current"]=old.get("current",0.0);e["target"]=float(f.Param[0]);e["step"]=(e.target-prior)/16.0;e["stable"]=prior
 elif int(id)==53:
  var stable:float=old.get("stable",0.0);e["current"]=old.get("current",0.0);e["target"]=float(f.Param[0])/255.0;e["step"]=(e.target-stable)/16.0;e["stable"]=stable
 elif int(id)==57:
  if _capture!=null:_capture.queue_free()
  _capture=_page()
  saved_capture={"sprites":SavedStage._sprites(_front_rows),"actors":SavedStage._actors(actors._actors)}
  for node:Node in _front.get_children():
   if node.name=="rows":
    for child:Node in node.get_children():_capture.get_node("rows").add_child(child.duplicate())
   elif node.name=="actors":
    for child:Node in node.get_children():_capture.get_node("rows").add_child(child.duplicate())
  _mat.set_shader_parameter("capture_page",_capture.get_texture());e["duration"]=float(f.Param[3])/60.0
 elif int(id)==52:
  var b:=_binding(row,["effect-particle-atlas-lightball"]);var tex:=_tex(b);if tex==null:return false
  _clear_particles();saved_particle_source=saved_origin(row,b,false)
  var rng:=RandomNumberGenerator.new();rng.seed=int(row.site.offset)
  for i:int in 200:
   var at:=AtlasTexture.new();at.atlas=tex;at.region=Rect2(0,32*(i%5),32,32)
   var n:=Sprite2D.new();n.texture=at;n.modulate=Color(1,1,0,0);n.position=Vector2(rng.randf_range(0,960),rng.randf_range(0,900));_particles_root.add_child(n);_particles.append({"node":n,"speed":rng.randf_range(20,60),"alpha":rng.randf_range(0.1,0.7)})
 elif int(id)!=40:return false
 _effects[id]=e;return true
func _effect_end(f:Dictionary,gen:int)->bool:
 var id:=str(int(f.EffectNumber))
 if not _effects.has(id):return true
 var e:Dictionary=_effects[id]
 if f.Fade>0:
  e.retiring=true
  var old:float=e.gain
  if not await _anim(float(f.Fade)/60.0,gen,func(t):e.gain=lerpf(old,0.0,t)):return false
 await get_tree().process_frame
 if gen!=_epoch:return false
 _effects.erase(id)
 if int(id)==52:_clear_particles()
 if int(id)==57 and _capture!=null:_capture.queue_free();_capture=null;saved_capture={}
 return true
func _clear_particles():
 for p:Dictionary in _particles:
  if is_instance_valid(p.node):p.node.queue_free()
 _particles=[];saved_particle_source={}
func _process(delta:float):
 if _paused:
  _refresh_stable_sample()
  return
 _clock+=delta
 for key:String in _sprite_jobs.keys():
  if not _sprite_jobs.has(key):continue
  var j:Dictionary=_sprite_jobs[key];var item:Dictionary=j.row
  j.elapsed=minf(j.elapsed+delta,j.duration);var t:=float(j.elapsed)/float(j.duration)
  if j.kind=="move":
   item.node.position=(j.from as Vector2).lerp(j.to,t);item.device_position=[item.node.position.x,item.node.position.y];item.scale=lerpf(j.from_scale,j.to_scale,t)
   item.node.scale=Vector2(item.native_size[0]/float(item.node.texture.get_width()),item.native_size[1]/float(item.node.texture.get_height()))*item.scale
  elif j.kind=="fade_in":
   item.alpha=t
   if j.rule:item.node.material.set_shader_parameter("rule_progress",t)
   else:item.node.modulate.a=t
  else:
   item.alpha=1.0-t
   if j.rule:item.node.material.set_shader_parameter("rule_progress",t)
   else:item.node.modulate.a=1.0-t
  if t>=1.0:
   _sprite_jobs.erase(key)
   if j.kind=="fade_in":
    for k:String in j.old_keys:_remove_sprite(_front_rows,k)
    item.node.z_index=-int(item.priority);item.node.material.set_shader_parameter("use_rule",false);item.node.modulate.a=1.0
   elif j.kind=="fade_out":_remove_sprite(_front_rows,key)
 if not _quake.is_empty():
  _quake.elapsed+=delta
  var f:Dictionary=_quake.raw;var p:Array=f.Param
  var time:float=_quake.elapsed*60.0
  var dx:=sin(time*2.2)*float(p[0])/960.0;var dy:=cos(time*2.7)*float(p[1])/544.0
  _mat.set_shader_parameter("quake_offset",Vector2(dx,dy))
  if _quake.elapsed>=_quake.duration:_quake={};_mat.set_shader_parameter("quake_offset",Vector2.ZERO)
 var blur:=0.0;var noise:=0.0;var wave:=0.0;var phase:=0.0;var zoom:=1.0;var zy:=0.5;var za:=0.0
 for key:String in _effects:
  var e:Dictionary=_effects[key];e.elapsed+=delta
  if not e.retiring and e.fade>0 and e.gain<1.0:e.gain=minf(e.elapsed/e.fade,1.0)
  if key in ["42","53"]:
   e.current=move_toward(float(e.current),float(e.target),absf(float(e.step))*delta*60.0)
   if is_equal_approx(e.current,e.target):e.stable=e.target
  match key:
   "42":blur=e.current*e.gain
   "53":noise=e.current*e.gain
   "40":wave=float(e.raw.Param[0])/10000.0*e.gain;phase=e.elapsed*TAU/(float(e.raw.Param[1])/1000.0)
   "57":
    var t:=clampf(e.elapsed/maxf(e.duration,0.001),0,1);zoom=lerpf(1.0,float(e.raw.Param[2]),t);zy=lerpf(0.5,float(e.raw.Param[1])*0.75/544.0,t);za=e.gain
   "52":
    for p:Dictionary in _particles:
     p.node.position.y-=p.speed*delta
     if p.node.position.y< -32:p.node.position.y=600
     p.node.modulate.a=p.alpha*e.gain
 _mat.set_shader_parameter("blur_radius",blur);_mat.set_shader_parameter("noise_strength",noise);_mat.set_shader_parameter("noise_seed",floor(_clock*60.0));_mat.set_shader_parameter("wave_amount",wave);_mat.set_shader_parameter("wave_phase",phase);_mat.set_shader_parameter("zoom_amount",zoom);_mat.set_shader_parameter("zoom_y",zy);_mat.set_shader_parameter("zoom_active",za)
 _refresh_stable_sample()
func set_paused(value:bool):
 super(value)
 if actors!=null:actors.set_paused(value)
func clear():
 _native_page_action=false
 _disable_stable_sample(true)
 super()
 _scene_rows=[];_sprite_jobs={};_effects={};_quake={};_source_carry={};_scene_receipts=[];_approx_notes=[];_eye_nodes=[];_clear_particles()
 if _capture!=null:_capture.queue_free();_capture=null
 saved_capture={}
 if actors!=null:actors.clear()
 if _flash!=null:_flash.color=Color(1,1,1,0)
 if _mat!=null:
  for k:String in ["wave_amount","noise_strength","zoom_active"]:_mat.set_shader_parameter(k,0.0)
  _mat.set_shader_parameter("quake_offset",Vector2.ZERO)
func snapshot()->Dictionary:
 var s:=super()
 s["actors"]=actors.snapshot() if actors!=null else {};s["effects"]=_effects.duplicate(true);s["quake"]=_quake.duplicate(true);s["approx_notes"]=_approx_notes.duplicate(true);s["scene_receipt_count"]=_scene_receipts.size()
 return s

## Original movie-owned tail is admitted only at the exact source film
## service after the entire prior visual page completed.
func movie_tail_begin(location:Dictionary,action:Dictionary)->bool:
 if _entry.get("scene")!="M09_01" or _entry.get("movie_boundary_preview")!=true or location.get("scene")!="M09_01" or location.get("source")!="OTV" or location.get("step")!="host-otv.misaki_next" or location.get("epoch")!=_entry.epoch or location.get("visit_id")!=_entry.visit_id:return false
 if action.get("command")!="movie.start" or action.get("args",{}).get("asset_key")!="loose::media/data/ED_misaki.usm" or int(action.args.get("use_id",-1))!=556880 or int(action.args.get("completion_site",-1))!=147530:return false
 if _cursor!=_scene_rows.size() or _scene_rows.size()!=313 or not _cg_pending.is_empty():return false
 var tail:Array=_scenes.M09_01.rows.filter(func(r):return int(r.site.offset)>=147019)
 if tail.size()!=3 or [int(tail[0].site.offset),int(tail[1].site.offset),int(tail[2].site.offset)]!=[147119,147178,147592]:return false
 _scene_rows=_scene_rows+tail;return true
func movie_white(location:Dictionary,still_owned:Callable)->Dictionary:
 if _cursor!=313 or _scene_rows.size()!=316 or not still_owned.is_valid() or not still_owned.call():return _fail("otv_movie_white_not_admitted")
 var first:Dictionary=await run(location.merged({"step":_scene_rows[313].id},true),_scene_rows[313])
 if not first.ok:return first
 if not still_owned.call():return _fail("otv_movie_fence_aborted")
 return await run(location.merged({"step":_scene_rows[314].id},true),_scene_rows[314])
func movie_black(location:Dictionary,decoder:Dictionary)->Dictionary:
 if _cursor!=315 or _scene_rows.size()!=316:return _fail("otv_movie_black_not_admitted")
 if decoder.get("released")!=true or decoder.get("state") not in ["ended","cancelled"] or (decoder.get("did_start")!=true and decoder.get("abandoned_before_start")!=true):return _fail("otv_movie_actual_decoder_receipt_missing")
 if decoder.get("state")=="cancelled" and decoder.get("cancel_input")!="player_skip" and not (decoder.get("cancel_input")=="repeat" and decoder.get("old_G0_movie_seen")==true and decoder.get("new_repeat_input")==true):return _fail("otv_movie_cancel_not_source_skip")
 return await run(location.merged({"step":_scene_rows[315].id},true),_scene_rows[315])

## Chapter-revisit adapter candidate. The caller must supply an old source
## read-bank profile and selected original Jump label, not a movie receipt.
func chapter_jump_seed(profile:Dictionary,selection:Dictionary)->Dictionary:
 var old:Dictionary=_route.get("M09_01",{})
 if old.is_empty() or not _entry.is_empty() or profile.get("otv_read_bank",{}).get("443")!=1:return {}
 if selection.get("scene")!="M09_01" or selection.get("source")!="OTV" or selection.get("config_enabled")!=true or selection.get("prompt_available")!=true or selection.get("label")!="Jump" or selection.get("confirmed")!=true or selection.get("source_prompt_site")!=1225 or selection.get("source_tag_site")!=147927 or selection.get("source_next_site")!=148148 or selection.get("epoch","").is_empty() or selection.get("visit_id","").is_empty():return {}
 if int(old.source_prompt.byte_start)!=1225 or int(old.source_prompt_review.paths.JumpNextTag.offset)!=147927 or int(old.source_terminal.byte_start)!=148148 or old.source_target!="M09_02":return {}
 clear()
 var result:={"source":"OTV","scene":"M09_01","epoch":selection.epoch,"visit_id":selection.visit_id,"next_scene":"M09_02","source_read_bank_index":443,"source_terminal_task":"Task6420","source_terminal_site":148148,"completed_visual_tasks":0,"source_jump_preview":true,"owner_state":snapshot()}
 _source_carry=result.duplicate(true);return result
