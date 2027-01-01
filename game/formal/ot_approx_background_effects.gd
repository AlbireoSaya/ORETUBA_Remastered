extends RefCounted
const HD := preload("res://formal/hd_framing.gd")
const EffectReference=preload("res://formal/ot_effect_reference_context.gd")
const NamedCamera=preload("res://formal/ot_named_camera_preview.gd")
const EventHooks=preload("res://motion/events/hooks.gd")
## APPROXIMATION: source parameters and state ownership retained, visual kernels
## not claimed native. Caller MUST check exact source cue/guard and visit.
const META="ot_approx_bg_effects"
const StarRows=preload("res://formal/otr_06a_haze_rows.gd")
const STAR_META=&"ot_ef05_source_rows"
const STAR_KEYS=["OT:PIC.LPK/ef05a.elg","OT:PIC.LPK/ef05b.elg","OT:PIC.LPK/ef05c.elg","OT:PIC.LPK/ef05d.elg"]
const SHADER_CODE="""
shader_type canvas_item;
uniform float elapsed=0.0;
uniform float haze=0.0;
uniform bool star_rows=false;
uniform sampler2D shifts : filter_nearest, repeat_disable;
uniform float period_ms=3000.0;
uniform float span=300.0;
uniform float noise_amount=0.0;
uniform int tone=0;
uniform float blur_px=0.0;
uniform bool mirror_x=false;
uniform bool mirror_y=false;
uniform bool bars=false;
uniform float zoom=1.0;
uniform float angle_rad=0.0;
uniform vec2 pivot=vec2(0.5,0.5);
uniform vec2 translation=vec2(0.0);
uniform vec2 pan_origin=vec2(0.0);
uniform vec2 pan_scale=vec2(1.0);
uniform bool camera_focus=false;
uniform float particle_amount=0.0;
uniform bool particle_snow=false;
uniform sampler2D named_overlay : filter_linear, repeat_disable;
uniform bool named_active=false;
uniform float named_mix=0.0;
uniform int named_count=0;
uniform vec3 named_sample0=vec3(0.5,0.5,1.0);
uniform vec3 named_sample1=vec3(0.5,0.5,1.0);
uniform vec3 named_sample2=vec3(0.5,0.5,1.0);
uniform float named_angle0=0.0;
uniform float named_angle1=0.0;
uniform float named_angle2=0.0;
uniform sampler2D prior_named_overlay : filter_linear, repeat_disable;
uniform bool prior_named_active=false;
uniform float prior_named_mix=0.0;
uniform int prior_named_count=0;
uniform vec3 prior_named_sample0=vec3(0.5,0.5,1.0);
uniform vec3 prior_named_sample1=vec3(0.5,0.5,1.0);
uniform vec3 prior_named_sample2=vec3(0.5,0.5,1.0);
uniform float prior_named_angle0=0.0;
uniform float prior_named_angle1=0.0;
uniform float prior_named_angle2=0.0;
varying vec4 tint;
void vertex(){tint=COLOR;}
float rnd(vec2 a){ return fract(sin(dot(a,vec2(12.9898,78.233))) * 43758.5453); }
vec2 named_uv(vec2 uv,vec3 q,float angle){vec2 d=(uv-vec2(0.5))*vec2(800.0,600.0);float c=cos(angle),s=sin(angle);d=mat2(vec2(c,s),vec2(-s,c))*d/vec2(800.0,600.0);return clamp(d/max(q.z,0.01)+q.xy,vec2(0.0),vec2(1.0));}
vec4 named_pixel(vec2 uv,vec3 q,float angle){return texture(named_overlay,named_uv(uv,q,angle));}
vec4 prior_named_pixel(vec2 uv,vec3 q,float angle){return texture(prior_named_overlay,named_uv(uv,q,angle));}
void fragment(){
 vec2 p=UV-(camera_focus?vec2(0.5):pivot)-translation;
 float cs=cos(angle_rad),sn=sin(angle_rad);
 p=mat2(vec2(cs,sn),vec2(-sn,cs))*p/max(zoom,0.01)+pivot;
 p=p*pan_scale+pan_origin;
 if(mirror_x)p.x=1.0-p.x;
 if(mirror_y)p.y=1.0-p.y;
 if(star_rows){
  vec2 canvas=vec2(800.0,600.0);
  ivec2 pixel=clamp(ivec2(floor(p*canvas)),ivec2(0),ivec2(799,599));
  int band=pixel.x<10?pixel.x:(pixel.x>=790?pixel.x-779:10);
  float offset=round(texelFetch(shifts,ivec2(band,pixel.y),0).r*255.0)-16.0;
  p+=vec2(offset)/canvas;
 }else{
  float phase=elapsed/max(period_ms,1.0)*6.2831853;
  p.x+=haze*0.018*sin(p.y*600.0/max(span,1.0)*6.2831853+phase);
  p.y+=haze*0.004*sin(p.x*12.0-phase);
 }
 p=clamp(p,vec2(0.0),vec2(1.0));
 vec4 c=texture(TEXTURE,p);
 if(blur_px>0.0){vec2 k=TEXTURE_PIXEL_SIZE*blur_px; c=(c*4.0+texture(TEXTURE,clamp(p+vec2(k.x,0),vec2(0),vec2(1)))+texture(TEXTURE,clamp(p-vec2(k.x,0),vec2(0),vec2(1)))+texture(TEXTURE,clamp(p+vec2(0,k.y),vec2(0),vec2(1)))+texture(TEXTURE,clamp(p-vec2(0,k.y),vec2(0),vec2(1))))/8.0;}
 float lum=dot(c.rgb,vec3(0.299,0.587,0.114));
 if(tone==1)c.rgb=vec3(lum);
 else if(tone==2)c.rgb=clamp(vec3(lum*1.16,lum,lum*0.77),vec3(0.0),vec3(1.0));
 else if(tone==3)c.rgb=1.0-c.rgb;
 else if(tone==4)c.rgb*=150.0/255.0;
 float grain=rnd(floor(UV*vec2(800.0,600.0))+floor(elapsed/33.333)*vec2(17.0,33.0))-0.5;
 c.rgb=clamp(c.rgb+grain*noise_amount,vec3(0.0),vec3(1.0));
 vec2 grid=UV*vec2(22.0,17.0)+vec2(0.0,elapsed*(particle_snow?0.0018:0.0006));
 vec2 cell=floor(grid);vec2 local=fract(grid)-vec2(rnd(cell),rnd(cell+13.0));
 float dotlight=1.0-smoothstep(0.03,0.12,length(local));
 c.rgb=clamp(c.rgb+vec3(dotlight*particle_amount*step(0.5,rnd(cell+37.0))),vec3(0.0),vec3(1.0));
 if(bars&&(UV.y<0.125||UV.y>=0.875))c.rgb=vec3(0.0);
 if(prior_named_active){
  if(prior_named_count>=3){vec4 p0=prior_named_pixel(UV,prior_named_sample0,prior_named_angle0);c.rgb=mix(c.rgb,p0.rgb,prior_named_mix*p0.a);}
  if(prior_named_count>=2){vec4 p1=prior_named_pixel(UV,prior_named_sample1,prior_named_angle1);c.rgb=mix(c.rgb,p1.rgb,prior_named_mix*p1.a);}
  vec4 p2=prior_named_pixel(UV,prior_named_sample2,prior_named_angle2);c.rgb=mix(c.rgb,p2.rgb,prior_named_mix*p2.a);
 }
 if(named_active){
  if(named_count>=3){vec4 t0=named_pixel(UV,named_sample0,named_angle0);c.rgb=mix(c.rgb,t0.rgb,named_mix*t0.a);}
  if(named_count>=2){vec4 t1=named_pixel(UV,named_sample1,named_angle1);c.rgb=mix(c.rgb,t1.rgb,named_mix*t1.a);}
  vec4 t2=named_pixel(UV,named_sample2,named_angle2);c.rgb=mix(c.rgb,t2.rgb,named_mix*t2.a);
 }
 COLOR=c*tint;
}
"""
var stage:Control
const VisualOptions := preload("res://system/visual_options.gd")
var camera:Dictionary={}
var _pause_task:Dictionary={}
var _snapshot_cache:Dictionary={}
var _shader:Shader
var _catalog:Variant
var _bg_offset:=Vector2.ZERO
var _layer_offset:=Vector2.ZERO
var _former_offset:=Vector2.ZERO
var _former_bg_offset:=Vector2.ZERO
func _init(s:Control)->void:stage=s
func _ok(status:String,extra:Dictionary={})->Dictionary:return {"ok":true,"status":status,"approximation":true,"native_sampling_verified":false}.merged(extra,true)
func _bad(status:String)->Dictionary:return {"ok":false,"status":status}
func _chapter():return stage._chapter_visual()
func _entry(g:int)->Dictionary:
 if g==0:return stage._background_data
 if g==1:return _chapter()._pending.get("background",{})
 return {}
func _state(e:Dictionary)->Dictionary:
 if e.is_empty():return {}
 var a:Dictionary=e.get("args",{});return a.get(META,{})
func _install_state(e:Dictionary,s:Dictionary)->void:
 var a:Dictionary=e.get("args",{});a[META]=s;e["args"]=a
func _frames()->Array:
 var c=_chapter();return [stage._background_data,c._pending.get("background",{}),c._prior.get("background",{})]
func _group_frames(g:int)->Array:
 var c=_chapter(); var out:Array=[_entry(g)]
 # During cross logical spare and displayed former represent same source page.
 if g==1 and not c._prior.is_empty():out.append(c._prior.get("background",{}))
 return out
func _guard(args:Dictionary,location:Dictionary)->bool:
 # Upstream validates source predicates and asset capability. Do not guess
 # flags from scene alone; explicitly supplied matching scope is required.
 return location.get("source")=="OT" and location.get("scene") is String and location.get("visit_id") is String and not location.visit_id.is_empty() and location.get("source_guard_verified",false)==true
func apply(args:Dictionary,catalog,location:Dictionary)->Dictionary:
 if not _guard(args,location):return _bad("approx_effect_source_guard_unverified")
 _catalog=catalog
 var op:String=args.get("op","")
 if op=="short_pause":
  # Source helper +116536 is admitted only with G905/G914/G915 all zero.
  # Strict greater-than threshold; unlike camera waits, no effect cancelled.
  var duration:int=int(args.get("duration_ms",0))
  if duration<0:return _bad("source_pause_duration_invalid")
  _pause_task={"duration_ms":duration,"elapsed_ms":0.0,"system_mode":bool(args.get("system_mode",false))}
  while not _pause_task.is_empty() and stage.is_inside_tree():
   var provider:Variant=location.get("source_effect_provider",null)
   if provider is Callable and provider.is_valid():
    var sample:Variant=provider.call()
    if sample is Dictionary:
     var early:Variant=EffectReference.pause_input(sample,location.get("actual_source_flags",{}),bool(args.get("system_mode",false)))
     if early==true:_pause_task={};break
   await stage.get_tree().process_frame
  return _ok("source_pause_elapsed",{"strict_greater_than":true})
 if args.get("source_cancel_before_option",false):
  if op=="camera_shake_begin":camera.erase(str(args.get("owner","G836")));_sample_cameras(0)
  elif op in ["noise_begin","haze_begin","particle_begin"]:
   var slot:int=int(args.get("group",-1))
   if slot not in [0,1]:return _bad("source_effect_cancel_group_invalid")
   for prior:Dictionary in _group_frames(slot):
    if prior.is_empty():continue
    var old:=_state(prior).duplicate(true);old.erase("task");_install_state(prior,old)
   _refresh()
 if args.get("effects_enabled",true)==false and op in ["noise_begin","haze_begin","particle_begin","camera_shake_begin","quake"]:return _ok("approx_effect_disabled_by_source_option")
 if op=="quake" and args.get("source_fast_skip",false):return _ok("source_main_shake_fast_skip")
 if op in ["camera_shake_begin","quake"]:
  var duration:int=int(args.get("duration_ms",500))
  if duration==0:duration=500
  if duration< -1:return _bad("approx_camera_duration_invalid")
  var owner:String=str(args.get("owner","main_H251" if op=="quake" else "G836"))
  camera[owner]={"duration_ms":duration,"elapsed_ms":0.0,"x":float(args.get("x",args.get("amplitude_x",0))),"y":float(args.get("y",args.get("amplitude_y",0))),"background_only":args.get("background_only",false),"owner":owner,"seed":int(args.get("seed",0)),"remaining_ratio":float(args.get("remaining_ratio",0.0))}
  return _ok("approx_camera_registered",{"owner":owner})
 if op in ["camera_shake_cancel","quake_end"]:
  camera.erase(str(args.get("owner","main_H251" if op=="quake_end" else "G836")));_sample_cameras(0);return _ok("approx_camera_cancelled")
 if op=="camera_shake_wait":
  var owner:String=str(args.get("owner","G836"))
  if args.get("verified_fast_end",false) or _live_fast(location):camera.erase(owner);_sample_cameras(0);return _ok("source_camera_wait_fast_end")
  if camera.has(owner) and int(camera[owner].duration_ms)==-1:
   if args.get("verified_fast_end",false):camera.erase(owner);_sample_cameras(0)
   else:return _bad("approx_camera_indefinite_wait_requires_source_end")
  while camera.has(owner) and stage.is_inside_tree():
   if _live_fast(location):camera.erase(owner);_sample_cameras(0);break
   await stage.get_tree().process_frame
  return _ok("approx_camera_wait_complete")
 if op in ["background_named_camera_path","background_ancillary_camera_path"]:
  if not NamedCamera.valid(args):return _bad("source_named_camera_raw_parameters_unbound")
  if args.get("source_kind","named")=="bound_base":
   if args.has("named_descriptor"):return _bad("source_bound_base_camera_foreign_descriptor")
  else:
   if not args.get("named_descriptor") is Dictionary or not NamedCamera.valid_descriptor(args.named_descriptor,args.named_asset_key):return _bad("source_named_camera_descriptor_unbound")
 var g:int=int(args.get("group",-1))
 if g not in [0,1]:return _bad("approx_effect_group_invalid")
 var e:=_entry(g)
 if e.is_empty():return _bad("approx_page_not_established")
 if op in ["background_snapshot_slot","background_camera_path","background_named_camera_path","background_ancillary_camera_path"] or args.get("source_finalize_prior",false):
  var ch=_chapter()
  if not ch._transition.is_empty():ch._end_transition()
  # Original +105384 finalizes previous picture; G820 H208 cancels selected
  # task before evaluating internal fast/option gate. Preserve direct sample.
  for prior:Dictionary in _group_frames(g):
   if prior.is_empty():continue
   var os:=_state(prior).duplicate(true);os.erase("task");_install_state(prior,os)
  _refresh()
  e=_entry(g)
 if op=="background_snapshot_slot":return _snapshot_slot(g,args.get("enabled",false),catalog)
 if op in ["background_camera_path","background_named_camera_path","background_ancillary_camera_path"] and (args.get("effects_enabled",true)==false or args.get("source_fast_skip",false)):
  return _ok("source_camera_path_prior_cancelled_registration_skipped")
 if op=="background_process_word" and int(args.get("processing_word",-1))==300:
  if e.get("asset",{}).get("solid_color",-1)!=0:return _bad("source_300_blank_black_only")
  # Original OT3160 empty background word300 only writes G761, pixels black.
  for frame:Dictionary in _group_frames(g):
   if frame.is_empty():continue
   var st:=_state(frame).duplicate(true);st.erase("task");st["processing_word_raw"]=300;_install_state(frame,st)
  _refresh();return _ok("source_300_blank_state_only",{"approximation":false,"native_sampling_verified":true})
 if op=="background_wait":
  if args.get("verified_fast_end",false) or _live_fast(location):
   for f:Dictionary in _group_frames(g):
    if f.is_empty():continue
    var st:=_state(f);st.erase("task")
   _refresh();return _ok("source_background_wait_fast_end")
  if not _state(e).get("task",{}).is_empty() and not _has_timed_task(g):
   if args.get("verified_fast_end",false):
    for f:Dictionary in _group_frames(g):
     var st:=_state(f);st.erase("task")
    _refresh()
   else:return _bad("approx_indefinite_background_wait_requires_source_end")
  while _has_timed_task(g) and stage.is_inside_tree():
   if _live_fast(location):
    for f:Dictionary in _group_frames(g):
     if f.is_empty():continue
     var st:=_state(f);st.erase("task")
    _refresh();break
   await stage.get_tree().process_frame
  return _ok("approx_background_wait_complete")
 if op=="background_cancel":
  for f:Dictionary in _group_frames(g):
   if f.is_empty():continue
   var s:=_state(f).duplicate(true);s.erase("task");_install_state(f,s)
  _refresh();return _ok("approx_background_cancelled")
 # Exact native processing/pan first, bounded verified original operations.
 if op in ["background_process_word","background_pan_absolute"] and stage.has_method("apply_ot_background_effect") and not args.get("force_approx",false) and _state(e).is_empty():
  var exact:Dictionary=stage.apply_ot_background_effect(args,catalog,location)
  if exact.get("ok",false):return exact.merged({"approximation":false,"native_sampling_verified":true})
 var rebuild_front:=false
 for f:Dictionary in _group_frames(g):
  if f.is_empty():continue
  var s:=_state(f).duplicate(true)
  match op:
   "background_motion_string":
    var plan:Dictionary=_motion_plan(f,s,str(args.get("text","")),int(args.get("duration_ms",0)))
    if not plan.ok:return plan
    var old_exact:Dictionary=f.get("args",{}).get("ot_bg_effects",{})
    if old_exact.has("pan_origin"):
     if old_exact.has("original_rect"):f.args.rect=old_exact.original_rect
     old_exact.erase("pan_origin");rebuild_front=rebuild_front or g==0
    s.erase("task")
    if int(plan.duration_ms)==0 or (args.get("fast_endpoint_on_skip",false) and (not args.get("effects_enabled",true) or args.get("source_fast_skip",false))):s.pan_origin=plan.final
    else:s["task"]={"kind":"pan_sequence","segments":plan.segments,"duration_ms":plan.duration_ms,"elapsed_ms":0.0,"source_text":args.text}
   "background_named_camera_path","background_ancillary_camera_path":
    var t:Dictionary={"kind":"named_camera_path","points":args.points.duplicate(true),"duration_ms":int(args.duration_ms),"elapsed_ms":0.0,"source_curve_literal":args.source_curve_literal,"source_mix_word":int(args.source_mix_word),"named_asset_key":args.named_asset_key,"source_raw":args.source_raw.duplicate(true),"descriptor":args.get("named_descriptor",{}).duplicate(true)}
    if op=="background_ancillary_camera_path":
     t["source_ancillary_words"]=args.source_ancillary_words.duplicate(true);t["source_kind"]=args.source_kind
     # Exact original adjacency s01_02e EF08→EF09 on same G820 page.
     # Direct-write output survives the first task; keep retained projection.
     var prior:Dictionary=s.get("named_camera",{})
     if args.named_asset_key=="OT:PIC.LPK/ef09.elg" and prior.get("named_asset_key")=="OT:PIC.LPK/ef08.elg" and NamedCamera.valid_state(prior) and not prior.has("prior_named_camera"):
      t["prior_named_camera"]=prior.duplicate(true)
    s["task"]=t;s["named_camera"]=NamedCamera.state_at(t)
   "background_camera_path":
    var points:Variant=args.get("points");var duration:int=int(args.get("duration_ms",0))
    if not points is Array or points.size()<2 or duration<=0:return _bad("source_camera_path_invalid")
    for point:Variant in points:
     if not point is Array or point.size()!=3 or float(point[2])<=0:return _bad("source_camera_path_point_invalid")
    s["task"]={"kind":"camera_path","points":points.duplicate(true),"duration_ms":duration,"elapsed_ms":0.0,"finish_mode":args.get("finish_mode","retain_endpoint"),"prior_transform":s.get("transform",{}).duplicate(true),"source_raw":args.get("source_raw",[]).duplicate(true)}
    s.transform=_path_transform(points[0])
   "background_process_word":
    var word:int=int(args.get("processing_word",-1))
    if word<0 or word>4294967295 or (word & 0xffc0)!=0 or (word&7)>4:return _bad("approx_processing_word_unbound")
    s.erase("task");s["processing_word"]=word
    # A preview replacement starts from the unchanged source descriptor,
    # not from previously destructively processed exact pixels.
    var exact:Dictionary=f.get("args",{}).get("ot_bg_effects",{})
    if exact.has("processing_word"):
     exact.erase("processing_word");rebuild_front=rebuild_front or g==0
   "background_pan_absolute","background_pan_motion","background_pan_symbol":
    var origin:Variant=args.get("origin")
    var geo:Dictionary=f.get("asset",{}).get("geometry",{});var native:Variant=geo.get("native_size")
    if not native is Array or native.size()!=2:return _bad("approx_pan_geometry_missing")
    if op=="background_pan_symbol" or args.has("symbol"):
     var current:Variant=s.get("pan_origin",[0,0]);var maxx:float=maxf(float(native[0])-800,0);var maxy:float=maxf(float(native[1])-600,0);var symbol:String=str(args.get("symbol","")).strip_edges().get_slice(" ",str(args.get("symbol","")).strip_edges().get_slice_count(" ")-1)
     match symbol:
      "u":origin=[current[0],0]
      "d":origin=[current[0],maxy]
      "l":origin=[0,current[1]]
      "r":origin=[maxx,current[1]]
      "c":origin=[maxx/2,maxy/2]
      _:return _bad("approx_pan_symbol_unbound")
    if not origin is Array or origin.size()!=2:return _bad("approx_pan_origin_invalid")
    var target:Vector2=Vector2(clampf(float(origin[0]),0,maxf(float(native[0])-800,0)),clampf(float(origin[1]),0,maxf(float(native[1])-600,0)))
    var old_exact:Dictionary=f.get("args",{}).get("ot_bg_effects",{})
    var before:Variant=s.get("pan_origin",old_exact.get("pan_origin",[0,0]));var duration:int=maxi(0,int(args.get("duration_ms",0))) if op=="background_pan_motion" else 0
    if args.get("fast_endpoint_on_skip",false) and (not args.get("effects_enabled",true) or args.get("source_fast_skip",false)):duration=0
    if old_exact.has("pan_origin"):
     # Exact adapter retains original rect in metadata, restore before using
     # preview shader crop so the viewport does not crop twice.
     if old_exact.has("original_rect"):f.args.rect=old_exact.original_rect
     old_exact.erase("pan_origin");rebuild_front=rebuild_front or g==0
    s.erase("task")
    if duration>0:s["task"]={"kind":"pan","elapsed_ms":0.0,"duration_ms":duration,"from":before,"to":[target.x,target.y]}
    else:s["pan_origin"]=[target.x,target.y]
   "background_transform","background_transform_motion":
    var center:Variant=args.get("center",[400,300]);var offset:Variant=args.get("offset",[0,0]);var zoom:float=float(args.get("scale",1.0));var angle:float=float(args.get("angle_degrees",0))
    if not center is Array or center.size()!=2 or not offset is Array or offset.size()!=2 or not is_finite(zoom) or zoom<=0:return _bad("approx_transform_parameter_invalid")
    var target:Dictionary={"scale":zoom,"angle_degrees":angle,"center":center.duplicate(),"offset":offset.duplicate()}
    var duration:int=maxi(0,int(args.get("duration_ms",0))) if op=="background_transform_motion" else 0
    if args.get("fast_endpoint_on_skip",false) and (args.get("effects_enabled",true)==false or args.get("source_fast_skip",false)):duration=0
    s.erase("task")
    if duration>0:s["task"]={"kind":"transform","from":s.get("transform",{"scale":1.0,"angle_degrees":0.0,"center":[400,300],"offset":[0,0]}).duplicate(true),"to":target,"elapsed_ms":0.0,"duration_ms":duration}
    else:s["transform"]=target
   "background_base_color":
    var packed:int=int(args.get("packed_color",-1))
    if packed<0 or packed>0xffffff:return _bad("approx_base_color_invalid")
    s.erase("task");s["base_color"]=packed
    if f.get("asset",{}).has("solid_color"):f.asset={"solid_color":packed}
   "particle_begin":
    var amount:int=int(args.get("amount",40))
    if amount<0 or amount>255:return _bad("approx_particle_amount_invalid")
    s["task"]={"kind":"particle","elapsed_ms":0.0,"amount":amount,"particle_kind":args.get("kind","light"),"duration_ms":int(args.get("duration_ms",-1))}
   "particle_end":
    if s.get("task",{}).get("kind")=="particle":s.erase("task")
   "noise_begin":
    var amount:int=int(args.get("amount",-1))
    if amount<0 or amount>255:return _bad("approx_noise_amount_invalid")
    s["task"]={"kind":"noise","elapsed_ms":0.0,"amount":amount,"duration_ms":int(args.get("duration_ms",-1))}
   "haze_begin":
    var period:float=float(args.get("period_ms",0));var span:float=float(args.get("span",0))
    if period<=0 or span<=0:return _bad("approx_haze_parameters_invalid")
    s["task"]={"kind":"haze","elapsed_ms":0.0,"period_ms":period,"span":span,"rise_ms":maxf(0,float(args.get("rise_ms",0))),"hold_ms":maxf(0,float(args.get("hold_ms",0))),"fall_ms":maxf(0,float(args.get("fall_ms",0))),"release_ms":-1.0}
   "haze_end","background_release":
    var task:Dictionary=s.get("task",{})
    if task.get("kind")=="haze" and float(task.get("release_ms",-1))<0:task["release_strength"]=_strength(task);task["release_ms"]=0.0
    elif op=="background_release" and not task.is_empty():s.erase("task")
   "haze_stop","noise_end":
    var kind:String="haze" if op=="haze_stop" else "noise"
    if s.get("task",{}).get("kind")==kind:s.erase("task")
   _:return _bad("approx_effect_operation_unbound")
  _install_state(f,s)
 if rebuild_front or (op=="background_base_color" and g==0 and e.get("asset",{}).has("solid_color")):
  if not stage._set_background(e.asset,e.args,catalog):return _bad("approx_base_color_install_failed")
 _refresh()
 if args.get("wait_for_end",false) and op in ["background_camera_path","background_named_camera_path","background_ancillary_camera_path","background_transform_motion","background_motion_string"]:
  while _has_timed_task(g) and stage.is_inside_tree():
   if op in ["background_named_camera_path","background_ancillary_camera_path"] and _live_fast(location):
    for f:Dictionary in _group_frames(g):
     var ns:=_state(f);ns.erase("task")
    _refresh();break
   await stage.get_tree().process_frame
 return _ok("approx_effect_applied",{"operation":op,"group":g})
func _strength(t:Dictionary)->float:
 var rise:float=float(t.get("rise_ms",0));var k:float=clampf(float(t.elapsed_ms)/rise,0,1) if rise>0 else 1.0
 if float(t.get("release_ms",-1))>=0:
  var fall:float=float(t.get("fall_ms",0));return float(t.get("release_strength",k))*maxf(0,1-float(t.release_ms)/fall) if fall>0 else 0.0
 return k
func _has_timed_task(g:int)->bool:
 var t:Dictionary=_state(_entry(g)).get("task",{}); return not t.is_empty() and (t.get("kind")=="pan" or int(t.get("duration_ms",-1))>=0 or float(t.get("release_ms",-1))>=0)
func _advance(e:Dictionary,ms:float)->void:
 if e.is_empty():return
 var s:=_state(e);var t:Dictionary=s.get("task",{})
 if t.is_empty():return
 t.elapsed_ms=float(t.elapsed_ms)+ms
 match t.kind:
  "pan":
   var p:float=clampf(float(t.elapsed_ms)/maxf(1,float(t.duration_ms)),0,1);p=p*p*(3-2*p)
   s.pan_origin=[lerpf(float(t.from[0]),float(t.to[0]),p),lerpf(float(t.from[1]),float(t.to[1]),p)]
   if float(t.elapsed_ms)>=float(t.duration_ms):s.erase("task")
  "pan_sequence":
   var total:float=float(t.elapsed_ms);var last:Dictionary=t.segments[-1]
   for segment:Dictionary in t.segments:
    last=segment
    if total<=float(segment.duration_ms):break
    total-=float(segment.duration_ms)
   var p:float=clampf(total/maxf(1,float(last.duration_ms)),0,1)
   if last.get("ease",1)!=0:p=p*p*(3-2*p)
   var v:=Vector2(lerpf(float(last.from[0]),float(last.to[0]),p),lerpf(float(last.from[1]),float(last.to[1]),p));v.x+=sin(p*TAU)*float(last.get("swing_x",0))
   s.pan_origin=[v.x,v.y]
   if float(t.elapsed_ms)>=float(t.duration_ms):s.pan_origin=t.segments[-1].to.duplicate();s.erase("task")
  "named_camera_path":
   s["named_camera"]=NamedCamera.state_at(t)
   if float(t.elapsed_ms)>=float(t.duration_ms):s.erase("task")
  "camera_path":
   var points:Array=t.points;var phase:float=clampf(float(t.elapsed_ms)/maxf(1,float(t.duration_ms)),0,1)*float(points.size()-1);var idx:int=mini(points.size()-2,floori(phase));var p:float=clampf(phase-idx,0,1);p=p*p*(3-2*p)
   var a:Array=points[idx];var b:Array=points[idx+1];s.transform=_path_transform([lerpf(float(a[0]),float(b[0]),p),lerpf(float(a[1]),float(b[1]),p),lerpf(float(a[2]),float(b[2]),p)])
   if float(t.elapsed_ms)>=float(t.duration_ms):
    if t.finish_mode=="restore_source":
     if t.prior_transform.is_empty():s.erase("transform")
     else:s.transform=t.prior_transform.duplicate(true)
    s.erase("task")
  "transform":
   var p:float=clampf(float(t.elapsed_ms)/maxf(1,float(t.duration_ms)),0,1);p=p*p*(3-2*p)
   s.transform={"scale":lerpf(float(t.from.scale),float(t.to.scale),p),"angle_degrees":lerpf(float(t.from.angle_degrees),float(t.to.angle_degrees),p),"center":[lerpf(float(t.from.center[0]),float(t.to.center[0]),p),lerpf(float(t.from.center[1]),float(t.to.center[1]),p)],"offset":[lerpf(float(t.from.offset[0]),float(t.to.offset[0]),p),lerpf(float(t.from.offset[1]),float(t.to.offset[1]),p)]}
   if float(t.elapsed_ms)>=float(t.duration_ms):s.erase("task")
  "haze":
   if float(t.release_ms)>=0:t.release_ms=float(t.release_ms)+ms
   if float(t.release_ms)>=0 and _strength(t)<=0:s.erase("task")
  "noise","particle":
   if int(t.duration_ms)>=0 and float(t.elapsed_ms)>=float(t.duration_ms):s.erase("task")
## A completed pivot zoom leaves its transform in the page for the next
## camera and for saves. At unit scale the pivot cancels out in the shader.
## A focus camera instead translates the picture unless it is centred.
static func _identity_transform_only(s:Dictionary)->bool:
 if s.size()!=1 or not s.get("transform") is Dictionary:return false
 var tr:Dictionary=s.transform
 if tr.size()!=(5 if tr.has("focus_mode") else 4) or not tr.has_all(["scale","angle_degrees","center","offset"]):return false
 if tr.scale!=1.0 or tr.angle_degrees!=0.0 or not tr.offset is Array or tr.offset.size()!=2 or tr.offset[0]!=0 or tr.offset[1]!=0:return false
 if not tr.center is Array or tr.center.size()!=2:return false
 return not tr.get("focus_mode",false) or (tr.center[0]==400 and tr.center[1]==300)

func paint(node:TextureRect,e:Dictionary,catalog_override=null)->void:
 var catalog=(_catalog if catalog_override==null else catalog_override)
 var s:=_state(e)
 # Event meshes require a bare texture. Retire only our own inert material
 # on a registered front page. Keep the saved transform and all FX guards.
 var neutral_event:bool=node==stage._background and node.has_meta(EventHooks.TAG) and _identity_transform_only(s)
 if neutral_event or s.is_empty() or not (s.has("processing_word") or s.has("task") or s.has("transform") or s.has("pan_origin") or s.has("named_camera")):
  if node.has_meta(META):
   if node.material is ShaderMaterial and node.material.shader==_shader:node.material=null
   node.remove_meta(META)
  return
 var m:=node.material as ShaderMaterial
 if not node.has_meta(META) or m==null:
  if _shader==null:_shader=Shader.new();_shader.code=SHADER_CODE
  m=ShaderMaterial.new();m.shader=_shader;node.material=m;node.set_meta(META,true)
 var named:Dictionary=s.get("named_camera",{});var tex:Texture2D=null
 if NamedCamera.valid_state(named):
  if named.get("source_kind","named")=="bound_base":tex=node.texture
  elif catalog!=null:tex=catalog.texture(named.get("descriptor",{}))
 m.set_shader_parameter("named_active",tex!=null)
 if tex!=null:
  m.set_shader_parameter("named_overlay",tex);m.set_shader_parameter("named_mix",float(named.get("mix_word",128))/255.0);m.set_shader_parameter("named_count",int(named.get("sample_count",3)))
  for i:int in range(3):
   var z:Array=named.samples[i]
   m.set_shader_parameter("named_sample%d"%i,Vector3(float(z[0])/800.0,float(z[1])/600.0,float(z[2])))
   m.set_shader_parameter("named_angle%d"%i,TAU*float(z[3]) if z.size()==4 else 0.0)
 var prior_named:Dictionary=named.get("prior_named_camera",{}) if tex!=null else {};var prior_tex:Texture2D=null
 if not prior_named.is_empty() and catalog!=null and NamedCamera.valid_state(prior_named):prior_tex=catalog.texture(prior_named.descriptor)
 m.set_shader_parameter("prior_named_active",prior_tex!=null)
 if prior_tex!=null:
  m.set_shader_parameter("prior_named_overlay",prior_tex);m.set_shader_parameter("prior_named_mix",float(prior_named.mix_word)/255.0);m.set_shader_parameter("prior_named_count",int(prior_named.sample_count))
  for i:int in range(3):
   var q:Array=prior_named.samples[i]
   m.set_shader_parameter("prior_named_sample%d"%i,Vector3(float(q[0])/800.0,float(q[1])/600.0,float(q[2])));m.set_shader_parameter("prior_named_angle%d"%i,TAU*float(q[3]) if q.size()==4 else 0.0)
 var word:int=int(s.get("processing_word",0));var t:Dictionary=s.get("task",{})
 m.set_shader_parameter("tone",word&7);m.set_shader_parameter("bars",(word&8)!=0);m.set_shader_parameter("mirror_x",(word&16)!=0);m.set_shader_parameter("mirror_y",(word&32)!=0);m.set_shader_parameter("blur_px",minf(24,float(word>>16)))
 var native:Variant=e.get("asset",{}).get("geometry",{}).get("native_size",[800,600]);var po:Variant=s.get("pan_origin",[0,0]);var ps:=Vector2.ONE;var pn:=Vector2.ZERO
 if s.has("pan_origin") and native is Array and native.size()==2:
  pn=Vector2(float(po[0])/maxf(1,float(native[0])),float(po[1])/maxf(1,float(native[1])));ps=Vector2(minf(1,800.0/maxf(1,float(native[0]))),minf(1,600.0/maxf(1,float(native[1]))))
  var view:=node.get_viewport()
  var wide:bool=HD.wide(Vector2(view.size)) if view is SubViewport else HD.wide(stage.size)
  if wide and not HD.family(HD.key(e.asset)).is_empty():
   var sample:=HD.pan_uv(e.asset,Vector2(native[0],native[1]),Vector2(po[0],po[1]))
   pn=sample.position;ps=sample.size
 m.set_shader_parameter("pan_origin",pn);m.set_shader_parameter("pan_scale",ps)
 var tr:Dictionary=s.get("transform",{});var pivot:Variant=tr.get("center",[400,300]);var shift:Variant=tr.get("offset",[0,0]);m.set_shader_parameter("camera_focus",tr.get("focus_mode",false));m.set_shader_parameter("zoom",float(tr.get("scale",1)));m.set_shader_parameter("angle_rad",deg_to_rad(float(tr.get("angle_degrees",0))));m.set_shader_parameter("pivot",Vector2(float(pivot[0])/800,float(pivot[1])/600));m.set_shader_parameter("translation",Vector2(float(shift[0])/800,float(shift[1])/600));m.set_shader_parameter("particle_amount",float(t.get("amount",0))/255 if t.get("kind")=="particle" else 0.0);m.set_shader_parameter("particle_snow",t.get("particle_kind")=="snow")
 m.set_shader_parameter("elapsed",float(t.get("elapsed_ms",0)));m.set_shader_parameter("haze",_strength(t) if t.get("kind")=="haze" else 0.0);m.set_shader_parameter("period_ms",float(t.get("period_ms",3000)));m.set_shader_parameter("span",float(t.get("span",300)));m.set_shader_parameter("noise_amount",float(t.get("amount",0))/255.0 if t.get("kind")=="noise" else 0.0)
 # Only verified EF05 sheets with the opening's native H214 arguments.
 # Keep the derived edge history in the material, outside saved page state.
 var star:bool=t.get("kind")=="haze" and e.get("asset",{}).get("asset_key","") in STAR_KEYS \
  and native is Array and native.size()==2 and native[0]==800 and native[1]==600 \
  and t.get("span")==400 and t.get("period_ms")==3000 and t.get("hold_ms")==0 \
  and t.get("rise_ms")==1000 and t.get("fall_ms")==1000
 m.set_shader_parameter("star_rows",star)
 if star:
  if not m.has_meta(STAR_META):m.set_meta(STAR_META,StarRows.new())
  var rows:StarRows=m.get_meta(STAR_META)
  rows.publish(m,float(t.elapsed_ms),float(t.get("release_ms",-1)),float(t.get("release_strength",1)))
 elif m.has_meta(STAR_META):
  m.remove_meta(STAR_META)
  m.set_shader_parameter("shifts",null)
func _pan_layout(node:TextureRect,e:Dictionary)->void:
 var s:=_state(e)
 if not s.has("pan_origin"):return
 var n:Variant=e.get("asset",{}).get("geometry",{}).get("native_size")
 if not n is Array or n.size()!=2:return
 if HD.wide(stage.size) and not HD.family(HD.key(e.asset)).is_empty():
  HD.place(node,Rect2(Vector2.ZERO,stage.size))
  HD.matte(node,false)
 else:
  HD.place(node,stage._scaled_rect(Rect2(0,0,minf(800,float(n[0])),minf(600,float(n[1]))),Vector2(800,600)))
func _snapshot_paint(node:TextureRect,e:Dictionary)->bool:
 var state:=_state(e);var frozen:Dictionary=state.get("frozen_frame",{})
 if not frozen.is_empty():
  var tex:=_composite_texture(frozen,_catalog)
  if tex!=null:
   node.texture=tex;node.set_meta("ot_frozen_composite",true)
   var rect:Rect2=stage._scaled_rect(Rect2(0,0,800,600),Vector2(800,600));node.position=rect.position;node.size=rect.size
   return true
 if node.has_meta("ot_frozen_composite"):
  node.remove_meta("ot_frozen_composite")
  if _catalog!=null and not e.is_empty():
   var tex:Texture2D=stage._background_texture(e.asset,_catalog)
   if stage.has_method("_render_ot_effects_texture"):tex=stage._render_ot_effects_texture(e.asset,e.args,_catalog,tex)
   if tex!=null:node.texture=tex
   stage._layout_background(node,e)
 return false
func _refresh()->void:
 if stage._background!=null:
  var frozen:bool=_snapshot_paint(stage._background,stage._background_data)
  if frozen:stage._layers.visible=false;stage._layers.set_meta("ot_frozen_owner",true)
  elif stage._layers.has_meta("ot_frozen_owner"):stage._layers.visible=true;stage._layers.remove_meta("ot_frozen_owner")
  paint(stage._background,stage._background_data)
  if not frozen:_pan_layout(stage._background,stage._background_data)
 var c=_chapter()
 if c._former_nodes.size()>1 and not c._prior.is_empty():
  var prior:Dictionary=c._prior.get("background",{});var frozen:bool=_snapshot_paint(c._former_nodes[1],prior)
  for i in range(2,c._former_nodes.size()):
   var node:TextureRect=c._former_nodes[i]
   if frozen:node.visible=false;node.set_meta("ot_frozen_owner",true)
   elif node.has_meta("ot_frozen_owner"):node.visible=true;node.remove_meta("ot_frozen_owner")
  paint(c._former_nodes[1],prior)
  if not frozen:_pan_layout(c._former_nodes[1],prior)
func _noise_sample(k:int,axis:int,seed:int)->float:return sin(float(k*91+axis*17+seed)*12.9898)*43758.5453-floor(sin(float(k*91+axis*17+seed)*12.9898)*43758.5453)
func _camera_offset(v:Vector2,layers_v:Vector2)->void:
 var scale:float=minf(stage.size.x/800,stage.size.y/600);var next:=v*scale;var layers:=layers_v*scale
 stage._background.position+=next-_bg_offset;stage._layers.position+=layers-_layer_offset
 var c=_chapter()
 if c._former_group!=null:c._former_group.position+=layers-_former_offset
 if c._former_nodes.size()>1:
  var rel:Vector2=next-layers;c._former_nodes[1].position+=rel-_former_bg_offset;_former_bg_offset=rel
 else:_former_bg_offset=Vector2.ZERO
 _bg_offset=next;_layer_offset=layers;_former_offset=layers
func _sample_cameras(ms:float)->void:
 var bg:=Vector2.ZERO;var layers:=Vector2.ZERO
 var amplitude:=Vector2.ZERO
 for owner:Variant in camera.keys():
  var c:Dictionary=camera[owner];c.elapsed_ms=float(c.elapsed_ms)+ms
  if int(c.duration_ms)>=0 and float(c.elapsed_ms)>=float(c.duration_ms):camera.erase(owner);continue
  var frame:=float(c.elapsed_ms)/33.3333;var k:=floori(frame);var a:=frame-k;var progress:=float(c.elapsed_ms)/maxf(1,float(c.duration_ms)) if int(c.duration_ms)>=0 else 0.0;var decay:=lerpf(1,clampf(float(c.remaining_ratio),0,1),progress)
  var v:=Vector2(lerpf(_noise_sample(k,0,int(c.seed)),_noise_sample(k+1,0,int(c.seed)),a)*2-1,lerpf(_noise_sample(k,1,int(c.seed)),_noise_sample(k+1,1,int(c.seed)),a)*2-1)*Vector2(c.x,c.y)*decay
  amplitude+=Vector2(c.x,c.y).abs()*decay
  bg+=v
  if not c.background_only:layers+=v
 _camera_offset(VisualOptions.offset(bg),VisualOptions.offset(layers))
 var margin:Vector2=VisualOptions.offset(amplitude)*(stage.size.y/600.0)
 HD.overscan(stage._background,stage._background_data.get("asset",{}),stage.size,margin,_bg_offset)
 if _chapter()._former_nodes.size()>1:
  HD.overscan(_chapter()._former_nodes[1],_chapter()._prior.get("background",{}).get("asset",{}),stage.size,margin,_former_bg_offset)
func tick(delta:float)->void:
 if stage._paused:return
 var ms:=maxf(delta,0)*1000
 if not _pause_task.is_empty():
  _pause_task.elapsed_ms=float(_pause_task.elapsed_ms)+ms
  if float(_pause_task.elapsed_ms)>float(_pause_task.duration_ms):_pause_task={}
 for e:Dictionary in _frames():_advance(e,ms)
 if not _state(stage._background_data).get("pan_origin",[]).is_empty():_bg_offset=Vector2.ZERO
 if not _state(_chapter()._prior.get("background",{})).get("pan_origin",[]).is_empty():_former_bg_offset=Vector2.ZERO
 _refresh();_sample_cameras(ms)
func background_relaid()->void:_bg_offset=Vector2.ZERO;_refresh()
func layout_reset()->void:
 stage._layers.position-=_layer_offset
 var c=_chapter()
 if c._former_group!=null:c._former_group.position-=_former_offset
 _former_bg_offset=Vector2.ZERO
 _bg_offset=Vector2.ZERO;_layer_offset=Vector2.ZERO;_former_offset=Vector2.ZERO;_refresh();_sample_cameras(0)
func snapshot()->Dictionary:return {"schema":"wingless-ot-approx-effects/1","camera":camera.duplicate(true),"pause":_pause_task.duplicate(true),"approximation":true}
func restore(s:Dictionary,catalog=null)->bool:
 if s.get("schema")!="wingless-ot-approx-effects/1":return false
 camera=s.get("camera",{}).duplicate(true);_pause_task=s.get("pause",{}).duplicate(true)
 if catalog!=null:_catalog=catalog
 for frame:Dictionary in _frames():
  var named:Dictionary=_state(frame).get("named_camera",{})
  if not named.is_empty() and not NamedCamera.state_file_verified(named,_catalog):return false
  if not named.is_empty() and named.get("source_kind","named")=="named" and _catalog.texture(named.descriptor)==null:return false
 layout_reset();return true
func clear()->void:HD.steady(stage._background);camera={};_pause_task={};_snapshot_cache={};stage._layers.visible=true;_camera_offset(Vector2.ZERO,Vector2.ZERO);_bg_offset=Vector2.ZERO;_layer_offset=Vector2.ZERO;_former_offset=Vector2.ZERO;_former_bg_offset=Vector2.ZERO

func _path_transform(point:Array)->Dictionary:
 return {"scale":float(point[2]),"angle_degrees":0.0,"center":[float(point[0]),float(point[1])],"offset":[0,0],"focus_mode":true}

## Background H217/H214 strings retain exact original tokens. The shared
## movement language has numeric relative units; approximation is stated for
## background endpoint units and transient wave shape, not guessed control flow.
func _motion_plan(e:Dictionary,s:Dictionary,text:String,default_ms:int)->Dictionary:
 if default_ms<0:return _bad("source_background_negative_duration")
 var native:Variant=e.get("asset",{}).get("geometry",{}).get("native_size")
 if not native is Array or native.size()!=2:return _bad("source_background_motion_geometry_missing")
 var limit:=Vector2(maxf(float(native[0])-800,0),maxf(float(native[1])-600,0));var cur:Variant=s.get("pan_origin",e.get("args",{}).get("ot_bg_effects",{}).get("pan_origin",[0,0]));var pos:=Vector2(float(cur[0]),float(cur[1]));var ease:=1;var duration:=default_ms;var total:=0;var segments:Array=[]
 for token:String in text.strip_edges().split(" ",false):
  var i:=0;var to:=pos;var swing:=0.0;var timed:=false
  while i<token.length():
   var c:=token[i];i+=1
   if c.is_valid_int():
    var start:=i-1
    while i<token.length() and token[i].is_valid_int():i+=1
    duration=token.substr(start,i-start).to_int();continue
   if c=="a":
    var start:=i
    if i<token.length() and token[i]=="-":i+=1
    while i<token.length() and token[i].is_valid_int():i+=1
    var number:=token.substr(start,i-start)
    if not number.is_valid_int():return _bad("source_background_motion_easing_invalid")
    ease=number.to_int();continue
   if c in ["u","d","l","r","c"]:
    match c:
     "u":to.y=0
     "d":to.y=limit.y
     "l":to.x=0
     "r":to.x=limit.x
     "c":to=limit*0.5
    timed=true;continue
   if c in ["<",">","+","-","$"]:
    var start:=i
    while i<token.length() and token[i].is_valid_int():i+=1
    var magnitude:int=token.substr(start,i-start).to_int() if i>start else 1
    match c:
     "<":to.x-=magnitude*25
     ">":to.x+=magnitude*25
     "+":to.y+=magnitude*25
     "-":to.y-=magnitude*25
     "$":swing+=magnitude*25
    timed=true;continue
   return _bad("source_background_motion_unknown_token:"+c)
  if timed:
   to=Vector2(clampf(to.x,0,limit.x),clampf(to.y,0,limit.y));segments.append({"from":[pos.x,pos.y],"to":[to.x,to.y],"duration_ms":duration,"ease":ease,"swing_x":swing});total+=duration;pos=to
 if segments.is_empty():return _bad("source_background_motion_empty")
 return _ok("source_background_motion_preview_plan",{"segments":segments,"duration_ms":total,"final":[pos.x,pos.y]})

## Source +61424 uses actual page slot, snapshot enable=arg2. Freeze the
## background and ordinary layer descriptors; current underlying page/layers
## remain live. Off rebinds current source page rather than the old snapshot.
func _snapshot_slot(group:int,enabled:bool,catalog)->Dictionary:
 var e:=_entry(group)
 if e.is_empty():return _bad("source_snapshot_missing_page")
 var frame:Dictionary=_chapter()._capture() if group==0 else _chapter()._pending.duplicate(true)
 if enabled:
  if frame.get("background",{}).is_empty():return _bad("source_snapshot_frame_missing")
  var before:Dictionary=frame.background.get("args",{}).get(META,{})
  before.erase("frozen_frame") # never recursively capture a prior snapshot
  var frozen:Dictionary=frame.duplicate(true)
  var tex:Texture2D=_composite_texture(frozen,catalog)
  if tex==null:return _bad("source_snapshot_composite_decode_failed")
  for f:Dictionary in _group_frames(group):
   if f.is_empty():continue
   var s:=_state(f).duplicate(true);s["frozen_frame"]=frozen;_install_state(f,s)
 else:
  for f:Dictionary in _group_frames(group):
   if f.is_empty():continue
   var s:=_state(f).duplicate(true);s.erase("frozen_frame");_install_state(f,s)
 _refresh();return _ok("source_snapshot_enabled" if enabled else "source_snapshot_removed",{"group":group})

func _composite_texture(frame:Dictionary,catalog)->Texture2D:
 if catalog==null:return null
 var key:String=JSON.stringify(frame)
 if _snapshot_cache.has(key):return _snapshot_cache[key]
 var out:=Image.create_empty(800,600,false,Image.FORMAT_RGBA8);out.fill(Color.BLACK)
 var bg:Dictionary=frame.get("background",{});var tex:Texture2D=stage._background_texture(bg.asset,catalog)
 if tex==null:return null
 if stage.has_method("_render_ot_effects_texture"):tex=stage._render_ot_effects_texture(bg.asset,bg.args,catalog,tex)
 if tex==null:return null
 if not _blend_frame(out,tex,bg.args,1.0):return null
 var layers:Array=frame.get("layers",{}).values();layers.sort_custom(func(a:Dictionary,b:Dictionary)->bool:return int(a.get("z",0))<int(b.get("z",0)))
 for layer:Dictionary in layers:
  var sprite:Texture2D=catalog.pc_miy_source_pixels(layer.asset)
  if sprite==null:
   sprite=catalog.texture(layer.asset, {"pc_original_pixels":true}) \
    if layer.asset.has("scoped_pc_portrait") else catalog.texture(layer.asset)
  if sprite==null or not _blend_frame(out,sprite,layer,float(layer.get("opacity",1))):return null
 var result:=ImageTexture.create_from_image(out);_snapshot_cache[key]=result
 if _snapshot_cache.size()>8:_snapshot_cache.erase(_snapshot_cache.keys()[0])
 return result

func _blend_frame(out:Image,texture:Texture2D,args:Dictionary,opacity:float)->bool:
 var pic:Image=texture.get_image()
 if pic==null or pic.is_empty():return false
 # The texture may share its CPU image with the verified rendition cache.
 pic=pic.duplicate()
 if pic.is_compressed() and pic.decompress()!=OK:return false
 pic.convert(Image.FORMAT_RGBA8)
 var canvas:Variant=args.get("canvas",[800,600]);var rect:Variant=args.get("rect",[0,0,800,600])
 if not canvas is Array or canvas.size()!=2 or not rect is Array or rect.size()!=4:return false
 var factor:=Vector2(800.0/maxf(1,float(canvas[0])),600.0/maxf(1,float(canvas[1])))
 var target:=Rect2i(roundi(float(rect[0])*factor.x),roundi(float(rect[1])*factor.y),maxi(1,roundi(float(rect[2])*factor.x)),maxi(1,roundi(float(rect[3])*factor.y)))
 # Bound allocation to view-relevant native canvas; giant out-of-range
 # transforms fail closed rather than allocating arbitrary rasters.
 if target.size.x>4096 or target.size.y>4096:return false
 pic.resize(target.size.x,target.size.y,Image.INTERPOLATE_BILINEAR)
 if opacity<1.0:
  var data:=pic.get_data()
  for i in range(3,data.size(),4):data[i]=roundi(float(data[i])*clampf(opacity,0,1))
  pic=Image.create_from_data(pic.get_width(),pic.get_height(),false,Image.FORMAT_RGBA8,data)
 var clip:=target.intersection(Rect2i(0,0,800,600))
 if clip.size.x<=0 or clip.size.y<=0:return true
 var region:=Rect2i(clip.position-target.position,clip.size);out.blend_rect(pic,region,clip.position);return true

func _live_fast(location:Dictionary)->bool:
 var provider:Variant=location.get("source_effect_provider",null)
 if not provider is Callable or not provider.is_valid():return false
 var ctx:Variant=provider.call()
 if not ctx is Dictionary:return false
 var f:=EffectReference.effect_fields(ctx,location.get("actual_source_flags",{}))
 return not f.is_empty() and f.source_wait_fast_end
