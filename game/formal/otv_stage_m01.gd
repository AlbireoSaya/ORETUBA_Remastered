extends "res://formal/otv_stage_pilot.gd"
## Bounded whole M01_01 visual preview; original state CGFlag238 remains
## explicit pending separate from native visual task receipt.
var _overlay:Control
var _cover:ColorRect
var _eye_root:Control
var _window:Control
var _eye_state:Dictionary={}
var _cover_state:Dictionary={}
var _cg_pending:Array=[]
var _source_blur_target:=0.0
var _source_blur_step:=0.0
var _source_blur_tick:=0.0
var _window_state:Dictionary={}
func _ready():
 super()
 var shader:=Shader.new()
 shader.code=SHADER_CODE.replace("uniform float blur_radius=0.0;","uniform float blur_radius=0.0;\nuniform int blend_mode=0;\nuniform float smear_extent=0.0;").replace("COLOR=mix(a,b,cross_amount);","""if(blend_mode==1){COLOR=mix(a,vec4(1.0),clamp(cross_amount*2.0,0.0,1.0));}
 else if(blend_mode==2){COLOR=mix(vec4(1.0),b,clamp((cross_amount-0.5)*2.0,0.0,1.0));}
 else if(blend_mode==3){float dx=sin(UV.y*18.8495559+cross_amount*6.2831853)*sin(cross_amount*3.14159265)*smear_extent/960.0;vec4 x=soft_sample(old_page,UV+vec2(dx,0.0));vec4 y=soft_sample(new_page,UV-vec2(dx,0.0));COLOR=mix(x,y,cross_amount);}
 else{COLOR=mix(a,b,cross_amount);}""")
 _mat.shader=shader
 _overlay=Control.new();_overlay.mouse_filter=Control.MOUSE_FILTER_IGNORE;_overlay.clip_contents=true;add_child(_overlay)
 _eye_root=Control.new();_eye_root.mouse_filter=Control.MOUSE_FILTER_IGNORE;_overlay.add_child(_eye_root)
 _cover=ColorRect.new();_cover.mouse_filter=Control.MOUSE_FILTER_IGNORE;_cover.color=Color(0,0,0,0);_overlay.add_child(_cover)
 resized.connect(_layout_overlay);_layout_overlay()
 set_process(true)
func _layout_overlay():
 if _overlay==null:return
 var sc:=minf(size.x/960.0,size.y/544.0);var extent:=Vector2(960,544)*sc
 _overlay.position=(size-extent)*0.5;_overlay.size=extent
 _eye_root.position=Vector2.ZERO;_eye_root.size=extent
 _cover.position=Vector2.ZERO;_cover.size=extent
 for i:int in _eye_root.get_child_count():
  var n:TextureRect=_eye_root.get_child(i);n.position=Vector2(0,extent.y*0.5*float(i));n.size=Vector2(extent.x,extent.y*0.5)
func bind_window(window:Control):_window=window
func show_message():
 if _window!=null:
  _window.show();_window.modulate.a=1.0
  _window_state={"visible":true,"source":"actual Message"}
func configure(path:String,sha:String,catalog)->bool:
 if not FastArchive.file_exists(path) or FastArchive.get_sha256(path)!=sha:return false
 var d:Variant=FastLedger.document(path)
 if not d is Dictionary or d.get("schema")!="wingless-otv-m01-scene-visual-preview/1" or d.get("scene")!="M01_01" or not d.get("actions") is Array or d.actions.size()!=25:return false
 var expected=["Task120","Task130","Task140","Task150","Task250","Task320","Task390","Task420","Task450","Task460","Task470","Task500","Task510","Task650","Task660","Task670","Task680","Task690","Task700","Task910","Task920","Task950","Task960","Task970","Task980"]
 for i:int in expected.size():
  if d.actions[i].task!=expected[i]:return false
 _program=d;_catalog=catalog;return true
func begin(admission:Dictionary)->bool:
 if _program.is_empty() or _window==null or admission.get("source")!="OTV" or admission.get("scene")!="M01_01" or admission.get("fresh_normal_no_jump")!=true or admission.get("chapter_prompt_absent")!=true or admission.get("exact_donor_ack")!=true or admission.get("visual_preview_only")!=true or admission.get("epoch","").is_empty() or admission.get("visit_id","").is_empty():return false
 for r:Dictionary in _program.actions:
  if r.kind in ["SpriteBG","SpriteBS","Sprite","EyeCatch"] and _texture(r)==null:return false
 clear();_entry=admission.duplicate(true);_cursor=0
 return true
func _process(delta:float):
 if _paused or _effect.is_empty() or is_equal_approx(_radius,_source_blur_target) or _source_blur_step==0.0:return
 _source_blur_tick+=delta*60.0
 while _source_blur_tick>=1.0:
  _source_blur_tick-=1.0
  _radius=move_toward(_radius,_source_blur_target,absf(_source_blur_step))
  _mat.set_shader_parameter("blur_radius",_radius)
  if is_equal_approx(_radius,_source_blur_target):break
func run(location:Dictionary,row:Dictionary)->Dictionary:
 if _entry.is_empty() or _cursor>=_program.actions.size() or row!=_program.actions[_cursor] or location.get("source")!="OTV" or location.get("scene")!="M01_01" or location.get("step")!=row.id or location.get("epoch")!=_entry.epoch or location.get("visit_id")!=_entry.visit_id:return _fail("otv_m01_preview_pin_or_order")
 var generation:=_epoch;var f:Dictionary=row.fields_first_occurrence;var cg_prepared:Dictionary={}
 match row.kind:
  "SpriteBG","Sprite":
   if not _front_rows.is_empty():return _fail("otv_m01_unproved_direct_replacement")
   if not _put(_front,_front_rows,row):return _fail("otv_m01_direct_asset")
  "SpriteBS":
   if _front_rows.is_empty() or not _spare_rows.is_empty() or not _put(_spare,_spare_rows,row):return _fail("otv_m01_prepare")
   if f.has("CGFlag"):
    # Original field preserved with its exact producer; persistence is not
    # asserted or synthesized by this visual-only preview.
    _cg_pending.append({"site":row.site.offset,"task":row.task,"cg_flag":int(f.CGFlag),"status":"source_prepared_pending_profile_receipt"})
    var binding:Dictionary=row.bindings[0]
    cg_prepared={"prepared":true,"flag":int(f.CGFlag),"asset_key":binding.asset_key,"asset_use_id":int(binding.use_id),"asset_sha256":binding.parts[0].sha256}
  "EffectStart":
   if f.EffectNumber!=[42.0,0.0] or f.Param.size()!=10 or f.Priority!=1 or f.Fade!=0:return _fail("otv_m01_effect")
   var prior:=_source_blur_target;_source_blur_target=float(f.Param[0]);_radius_target=_source_blur_target;_source_blur_step=(_source_blur_target-prior)/16.0
   _effect={"slot":42,"priority":1,"source_param":f.Param.duplicate(),"previous_target":prior,"source_step":_source_blur_step,"grade":"source_target_and_reentry_preserved_target_kernel_approximate"}
  "EffectEnd":
   if f.EffectNumber!=42 or f.Fade!=0:return _fail("otv_m01_effect_end")
   await get_tree().process_frame
   if generation!=_epoch:return _fail("superseded")
   _effect={};_source_blur_target=0;_source_blur_step=0;_radius=0;_radius_target=0;_mat.set_shader_parameter("blur_radius",0.0)
  "InOut","InOut_Act":
   if not await _transition_task(row,generation):return _fail("otv_m01_transition")
  "Window":
   if f.Visible!=0 or f.WindowNumber!=-1 or _window==null:return _fail("otv_m01_window")
   var old_alpha:float=_window.modulate.a
   if not await _anim(16.0/60.0,generation,func(t):_window.modulate.a=lerpf(old_alpha,0.0,t)):return _fail("superseded")
   _window.hide();_window_state={"visible":false,"source_task":row.task,"source_update_count":16}
  "TimeWait":
   if not await _anim(float(int(float(f.Time)*1000.0/60.0)+1)/1000.0,generation,func(_t):pass):return _fail("superseded")
  "EyeCatch":
   if f.Image!=[0.0,27.0] or not _eye_state.is_empty():return _fail("otv_m01_eye")
   var tex:=_texture(row)
   if tex==null:return _fail("otv_m01_eye_asset")
   for i:int in [0,1]:
    var at:=AtlasTexture.new();at.atlas=tex;at.region=Rect2(0,270*i,960,270)
    var node:=TextureRect.new();node.texture=at;node.expand_mode=TextureRect.EXPAND_IGNORE_SIZE;node.stretch_mode=TextureRect.STRETCH_SCALE;node.mouse_filter=Control.MOUSE_FILTER_IGNORE;_eye_root.add_child(node)
   _layout_overlay();_eye_state={"slot":"eye","source_image":f.Image.duplicate(),"asset":"CG.cpk::EC28.png","logical_rectangles":[[960,272],[960,272]],"source_open_updates":9}
   _eye_root.modulate.a=0
   if not await _anim(9.0/60.0,generation,func(t):_eye_root.modulate.a=t):return _fail("superseded")
  "EyeCatchEnd":
   if f.Fade!=0:return _fail("otv_m01_eye_end")
   await get_tree().process_frame
   if generation!=_epoch:return _fail("superseded")
   _clear_eye()
  "FadeOut","FadeIn":
   if f.Type!=0 or f.Color!=[0.0,0.0,0.0,255.0]:return _fail("otv_m01_fade")
   var out:bool=row.kind=="FadeOut"
   var from:float=_cover.color.a;var target:=1.0 if out else 0.0
   if not await _anim(float(f.Time)/60.0,generation,func(t):_cover.color.a=lerpf(from,target,t)):return _fail("superseded")
   _cover_state={"alpha":target,"source_time":f.Time,"source_task":row.task}
   if out and f.SpriteDelete==1:
    _clear_rows(_front,_front_rows);_clear_rows(_spare,_spare_rows)
  _:return _fail("otv_m01_unsupported")
 if generation!=_epoch:return _fail("superseded")
 _cursor+=1
 var rec={"ok":true,"status":"otv_stage_visual_preview_complete","task":row.task,"site":row.site.offset,"cursor":_cursor,"source_visual_grade":"approximate","snapshot":snapshot()}
 if not cg_prepared.is_empty():
  rec["source_cg_prepared"]=cg_prepared;rec["epoch"]=location.epoch;rec["visit_id"]=location.visit_id
 if row.task=="Task950":rec["source_voice_stop_required"]=true
 return rec
func _transition_task(row:Dictionary,generation:int)->bool:
 if _front_rows.is_empty() or _spare_rows.size()!=1:return false
 var f:Dictionary=row.fields_first_occurrence;var mode:=0;var adoption:=0.0;var updates:=60 if row.task=="Task150" else -1
 if row.kind=="InOut_Act":
  if f.Type==5 and (f.Param==0 or f.Param==1):mode=1 if f.Param==0 else 2;adoption=0.5;updates=16
  elif f.Type==6 and f.Param==[0.0,64.0]:mode=3;adoption=0.5
  else:return false
 elif f.Type!=0:return false
 await get_tree().process_frame;await get_tree().process_frame
 if generation!=_epoch:return false
 _transition={"source_type":f.Type,"source_param":f.get("Param"),"source_time":f.Time,"source_observed_component_updates":updates,"target_duration_ms":int(float(f.Time)*1000.0/60.0),"ready":[true,true],"amount":0.0,"adopted":false,"grade":"approximate_source_capture_and_parameter_preservation"}
 _mat.set_shader_parameter("blend_mode",mode);_mat.set_shader_parameter("smear_extent",64.0 if mode==3 else 0.0)
 _transition["source_adoption_grade"]="source_ready_adoption" if mode==0 else ("source_midpoint_8_of_16" if mode in [1,2] else "target_midpoint_approximate")
 var staged:Dictionary=_spare_rows.values()[0]
 var captured_old_rows:=_front_rows
 # Ownership is adopted at source-ready (Type0) or observed midpoint
 # (Type5), while separately captured texture pages stay live through blend.
 if adoption==0.0:_adopt_logical(staged)
 if not await _anim(float(f.Time)/60.0,generation,func(t):
  _set_cross(t)
  if t>=adoption and not _transition.get("adopted",false):_adopt_logical(staged)
 ):return false
 if not _transition.get("adopted",false):_adopt_logical(staged)
 var old_page:=_front;_front=_spare;_spare=old_page
 _clear_rows(_spare,captured_old_rows)
 _transition["complete"]=true;_refresh();_mat.set_shader_parameter("blend_mode",0)
 return true
func _adopt_logical(staged:Dictionary):
 var n:int=int(staged.instance)-10000000
 staged.instance=n;staged.priority=int(staged.priority)-100;staged.node.z_index=-int(staged.priority)
 _front_rows={str(n):staged};_spare_rows={};_transition["adopted"]=true
func _anim(seconds:float,generation:int,update:Callable)->bool:
 if generation!=_epoch:return false
 if seconds<=0.0:
  update.call(1.0);return generation==_epoch
 var elapsed:=0.0
 while elapsed<seconds and generation==_epoch:
  await get_tree().process_frame
  # A load or a return to title can reuse the same overlay and dialogue
  # during this wait. Retire before any callback touches the new scene.
  if generation!=_epoch or not is_inside_tree():return false
  if not _paused:elapsed+=get_process_delta_time()
  update.call(clampf(elapsed/seconds,0.0,1.0))
 return generation==_epoch
func ack_cg(flag:int):
 for i:int in range(_cg_pending.size()-1,-1,-1):
  if _cg_pending[i].cg_flag==flag:_cg_pending.remove_at(i)
func _clear_eye():
 if _eye_root!=null:
  for node:Node in _eye_root.get_children():_eye_root.remove_child(node);node.queue_free()
  _eye_root.modulate.a=1.0
 _eye_state={}
func clear():
 super()
 _source_blur_target=0;_source_blur_step=0;_source_blur_tick=0
 _cg_pending=[];_cover_state={};_window_state={};_clear_eye()
 if _cover!=null:_cover.color=Color(0,0,0,0)
 if _mat!=null:_mat.set_shader_parameter("blend_mode",0)
 if _window!=null:_window.show();_window.modulate.a=1.0
func snapshot()->Dictionary:
 var d:=super()
 d["eye"]=_eye_state.duplicate(true);d["cover"]=_cover_state.duplicate(true);d["window"]=_window_state.duplicate(true);d["pending_cg_state"]=_cg_pending.duplicate(true)
 return d
