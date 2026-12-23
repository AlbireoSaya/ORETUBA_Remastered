extends Node
## Prelude-specific source audio reference backend. Physical source lanes:
## voice5, body SE6, direct one-shot7, loop8. Never use OT slot aliases.
const PROGRAM_SHA="f86df93cf46d49f80eb9cf06f74d2fc8aeea78faf924e973f9679d7d17eb69b2"
const FormalBindings=preload("res://formal/prelude_formal_audio_bindings.gd")
var formal_bindings=FormalBindings.new()
const ROLES_SHA="137b7bdec87bcc707236b8187f78ec650f126f3412015cd89f08c610e35c11af"
const DIRECT=["bgm_request","bgm_wait","se_one_shot","se_one_shot_stop","se_loop_start","se_loop_stop","se_loop_fade_in","se_loop_fade_out","se_play_wait","se_fade_wait","se_body_request"]
var rows:Dictionary={}
var scene_shas:Dictionary={}
var roles:Dictionary={}
var media_root:String=""
var audio_mode:String="formal" # no approved Prelude formal ID yet
var error:String=""
var players:Dictionary={}
var buffers:Dictionary={}
var current_paths:Dictionary={}
var fades:Dictionary={}
var serial:int=0
var source_owner:Dictionary={}
var pending:Dictionary={}
var body_owner:Dictionary={}
var consumed:Dictionary={}
var bgm_track:int=-1
var bgm_serial:int=0
var bgm_loop:Dictionary={}
var loop_request:Dictionary={}
var paused:bool=false
func _hash(data:PackedByteArray)->String:
 var c=HashingContext.new();c.start(HashingContext.HASH_SHA256);c.update(data);return c.finish().hex_encode()
func configure(program_path:String,root:String,roles_path:String="",mode:String="formal")->bool:
 rows={};scene_shas={};roles={};error="";media_root=root.simplify_path();audio_mode="formal";formal_bindings=FormalBindings.new()
 if mode not in ["formal","internal_reference"]:return _fail_config("prelude_audio_mode_unbound")
 audio_mode=mode
 if roles_path.is_empty():roles_path=program_path.get_base_dir().path_join("voice-roles.json")
 if not FileAccess.file_exists(program_path) or FileAccess.get_sha256(program_path)!=PROGRAM_SHA or not FileAccess.file_exists(roles_path) or FileAccess.get_sha256(roles_path)!=ROLES_SHA:return _fail_config("prelude_audio_program_pin_mismatch")
 var role_table:Variant=JSON.parse_string(FileAccess.get_file_as_string(roles_path))
 if not role_table is Dictionary or role_table.get("schema")!="prelude-source-voiceinf/1" or role_table.get("roles",[]).size()!=24:return _fail_config("prelude_voice_role_table")
 for role:Dictionary in role_table.roles:
  for prefix:String in role.prefixes:roles[prefix]=int(role.role_index)
 var f=FileAccess.open(program_path,FileAccess.READ)
 while not f.eof_reached():
  var line=f.get_line()
  if line.is_empty():continue
  var r:Variant=JSON.parse_string(line)
  if not r is Dictionary or r.get("source")!="Prelude" or not r.get("origin_site") is Dictionary or r.origin_site.get("coordinate")!="SOB_CODE" or _hash(r.get("source_raw_hex","").hex_decode())!=r.origin_site.sha256:return _fail_config("prelude_audio_source_record")
  if scene_shas.has(r.scene) and scene_shas[r.scene]!=r.source_sha256:return _fail_config("prelude_audio_source_scene")
  scene_shas[r.scene]=r.source_sha256
  var key="%s:%d"%[r.scene,int(r.origin_site.offset)]
  if rows.has(key):return _fail_config("prelude_audio_duplicate_record")
  rows[key]=r
 return rows.size()==6024 or _fail_config("prelude_audio_program_count")
func _fail_config(reason:String)->bool:rows={};scene_shas={};roles={};error=reason;return false
func lookup(scene:String,pc:int)->Dictionary:return rows.get("%s:%d"%[scene,pc],{}).duplicate(true)
func has_source_event(scene:String,pc:int)->bool:return lookup(scene,pc).get("operation","") in DIRECT
func _bad(reason:String)->Dictionary:return {"ok":false,"status":reason}
func _receipt(status:String,row:Dictionary,ctx:Dictionary,details:Dictionary={})->Dictionary:
 var r={"ok":true,"status":status,"source":"Prelude","scene":ctx.scene,"source_pc":int(row.origin_site.offset),"epoch":ctx.epoch,"visit_id":ctx.visit_id,"program_id":row.id,"audio_mode":audio_mode,"fidelity":"source_parameters_reference_audio_uncalibrated_device"}
 r.merge(details,true);return r
func _context(provider:Variant)->Dictionary:
 var c:Variant=provider.call() if provider is Callable and provider.is_valid() else provider
 return c if c is Dictionary else {}
func _num(x:Variant)->bool:return (x is int or x is float) and is_finite(float(x))
func _word(x:Variant)->bool:return _num(x) and x==int(x)
func _identity(ctx:Dictionary,scene:String)->bool:
 return ctx.get("source")=="Prelude" and ctx.get("scene")==scene and scene_shas.get(scene,"")!="" and ctx.get("source_sha256")==scene_shas[scene] and ctx.get("epoch") is String and not ctx.epoch.is_empty() and ctx.get("visit_id") is String and not ctx.visit_id.is_empty()
func _settings(ctx:Dictionary)->bool:
 for k:String in ["G177","G185","G186"]:
  if not _word(ctx.get(k)):return false
 for k:String in ["sound_enabled","voice_enabled","bgm_enabled","skip_held"]:
  if not ctx.get(k) is bool:return false
 for k:String in ["se_gain_db","voice_gain_db","bgm_gain_db"]:
  if not _num(ctx.get(k)) or ctx[k]>0 or ctx[k]<-100:return false
 return ctx.get("voice_role_enabled") is Dictionary
func _admit(ctx:Dictionary,scene:String)->bool:
 if not _identity(ctx,scene) or not _settings(ctx):return false
 if source_owner.is_empty():source_owner={"epoch":ctx.epoch}
 return source_owner.epoch==ctx.epoch
## Optional root-reviewed explicit formal mapping, never automatically
## loaded from the candidate audit or original input data.
func bind_formal_approved(path:String,approved_digest:String,formal_media_root:String,media_resolver:=Callable())->bool:
 if audio_mode!="formal" or not source_owner.is_empty():return false
 var allowed:Dictionary={}
 for r:Dictionary in rows.values():
  for pin:Dictionary in r.get("media",[]):
   if pin.has("sha256"):allowed[pin.sha256]=true
 return formal_bindings.configure(path,approved_digest,formal_media_root,PROGRAM_SHA,allowed,media_resolver)
func _resolution(pin:Dictionary)->Dictionary:
 if audio_mode=="internal_reference":return {"media_basis":"internal_original_reference_only","source_original_sha256":pin.get("sha256",""),"formal_asset_id":null}
 var r=formal_bindings.resolve(pin)
 return {"media_basis":"root_reviewed_approved_catalog_ID","source_original_sha256":pin.get("sha256",""),"formal_asset_id":r.get("canonical_id"),"resolved_byte_sha256":r.get("catalog_byte_sha256"),"content_grade":r.get("content_grade")} if not r.is_empty() else {}
func _formal_ready(pin:Dictionary)->bool:return audio_mode=="internal_reference" or not formal_bindings.resolve(pin).is_empty()
func _physical(pin:Dictionary)->String:
 if audio_mode!="internal_reference":return formal_bindings.resolve(pin).get("physical_path","")
 var sha:String=pin.get("sha256","")
 if sha.length()!=64 or not sha.is_valid_hex_number(false):return ""
 var p=media_root.path_join(sha.left(2)).path_join(sha+".ogg")
 if FileAccess.file_exists(p) and FileAccess.get_sha256(p)==sha:return p
 return ""
func decode(pin:Dictionary)->AudioStreamOggVorbis:
 var path=_physical(pin)
 if path.is_empty():return null
 var s=AudioStreamOggVorbis.load_from_file(path)
 return s if s!=null and s.get_length()>0 else null
func _player(ch:String)->AudioStreamPlayer:
 var p:AudioStreamPlayer=players.get(ch)
 if is_instance_valid(p):return p
 p=AudioStreamPlayer.new();add_child(p);players[ch]=p;return p
func player(ch:String)->AudioStreamPlayer:return players.get(ch)
func _stop(ch:String,release:bool=false)->void:
 fades.erase(ch)
 var p:AudioStreamPlayer=players.get(ch)
 if is_instance_valid(p):
  p.stop()
  if release:p.stream=null
 if release:buffers.erase(ch);current_paths.erase(ch)
func _play(ch:String,pin:Dictionary,loop:bool,gain:float)->AudioStreamPlayer:
 var stream=decode(pin)
 if stream==null:return null
 _stop(ch,true)
 var p=_player(ch);stream.loop=loop;p.stream=stream;p.volume_db=gain
 p.set_meta("prelude_audio_resolution",_resolution(pin))
 buffers[ch]=stream;current_paths[ch]=pin.sha256
 p.play(0.0);p.stream_paused=paused
 return p
func _fade(ch:String,ms:int,target:float,stop_at_end:bool,restore:float)->void:
 fades.erase(ch)
 var p:AudioStreamPlayer=players.get(ch)
 if not is_instance_valid(p):return
 if ms<=0:
  p.volume_db=target
  if stop_at_end:p.stop();p.volume_db=restore
  return
 serial+=1;var stamp=serial;fades[ch]={"serial":stamp,"target":target,"restore":restore,"stop_at_end":stop_at_end,"ms":ms}
 _fade_owner(ch,p,stamp,ms,target,stop_at_end,restore)
func _fade_owner(ch:String,p:AudioStreamPlayer,stamp:int,ms:int,target:float,stop_at_end:bool,restore:float)->void:
 var initial=p.volume_db;var elapsed=0.0
 while fades.get(ch,{}).get("serial")==stamp and p.playing and elapsed<float(ms):
  await get_tree().process_frame
  if not is_instance_valid(p):return
  if not paused:
   elapsed+=get_process_delta_time()*1000.0
   p.volume_db=lerpf(initial,target,clampf(elapsed/float(ms),0,1))
 if fades.get(ch,{}).get("serial")!=stamp:return
 fades.erase(ch)
 if stop_at_end:p.stop();p.volume_db=restore
 else:p.volume_db=target
func _finish_intro(stamp:int,p:AudioStreamPlayer,loop:Dictionary,gain:float)->void:
 if stamp!=bgm_serial or player("bgm")!=p or bgm_loop!=loop or loop.is_empty():return
 var q=_play("bgm",loop,true,gain)
 if q==null:push_warning("prelude_bgm_loop_decode_failed")
func _bgm(row:Dictionary,ctx:Dictionary)->Dictionary:
 var v:Array=row.raw_stack;var track:int=int(v[0]);var ms:int=int(v[1]);var repeat:bool=int(v[2])!=0
 if int(ctx.G177)!=0:return _receipt("source_restore_guard_skipped",row,ctx)
 # Exact native story track is logical before device submission.
 if bgm_track<0:
  if not _word(ctx.get("G176")):return _bad("prelude_initial_G176_story_track_unbound")
  bgm_track=int(ctx.G176)
 if track==bgm_track:
  return _receipt("source_same_track_retained",row,ctx,{"track":track})
 if track>0 and ctx.bgm_enabled:
  if row.media.is_empty():return _bad("prelude_bgm_source_media_unbound")
  for pin:Dictionary in row.media:
   if not _formal_ready(pin):return _bad("prelude_formal_BGM_asset_id_held")
   if decode(pin)==null:return _bad("prelude_bgm_exact_media_unavailable")
 bgm_track=track;bgm_serial+=1;var stamp=bgm_serial;bgm_loop={}
 _stop("bgm_out",true)
 var prior=player("bgm")
 if is_instance_valid(prior) and prior.playing and ms>0:
  var old=_player("bgm_out");old.stream=prior.stream;old.volume_db=prior.volume_db
  old.play(prior.get_playback_position());old.stream_paused=paused
  buffers["bgm_out"]=old.stream;current_paths["bgm_out"]=current_paths.get("bgm","")
  _fade("bgm_out",ms,-100.0,true,old.volume_db)
 _stop("bgm",true)
 if track==0:return _receipt("source_bgm_stop_requested",row,ctx,{"track":0,"fade_ms":ms})
 if not ctx.bgm_enabled:return _receipt("source_bgm_config_denied",row,ctx,{"track":track})
 var pin:Dictionary=row.media[0];var split:bool=row.media.size()==2
 var p=_play("bgm",pin,repeat and not split,float(ctx.bgm_gain_db) if ms==0 else -100.0)
 if p==null:return _bad("prelude_bgm_decode_failed")
 if split:
  bgm_loop=row.media[1]
  if repeat:p.finished.connect(func():_finish_intro(stamp,p,bgm_loop,float(ctx.bgm_gain_db)),CONNECT_ONE_SHOT)
 if ms>0:_fade("bgm",ms,float(ctx.bgm_gain_db),false,float(ctx.bgm_gain_db))
 return _receipt("source_bgm_playing",row,ctx,{"track":track,"fade_ms":ms,"loop_flag":repeat,"intro_loop_pair":split,"media_resolution":row.media.map(func(m):return _resolution(m))})
func _same_visit(c:Dictionary,b:Dictionary)->bool:return c.get("epoch")==b.get("epoch") and c.get("visit_id")==b.get("visit_id") and c.get("scene")==b.get("scene")
func _wait_bgm(row:Dictionary,ctx:Dictionary,provider:Variant)->Dictionary:
 if int(ctx.G177)!=0:return _receipt("source_restore_guard_skipped",row,ctx)
 if bgm_track<0:return _bad("prelude_bgm_track_unbound")
 while fades.has("bgm") or fades.has("bgm_out"):
  var c=_context(provider)
  if not _same_visit(c,ctx) or not _settings(c):return _bad("prelude_bgm_wait_context_lost")
  if c.skip_held or int(c.G185)!=0 or int(c.G186)!=0:
   if c.get("wait_cancel_allowed")!=true:return _bad("prelude_bgm_wait_skip_setting_unbound")
   if bgm_track==0:_stop("bgm");_stop("bgm_out")
   else:
    _stop("bgm_out");fades.erase("bgm")
    if player("bgm")!=null:player("bgm").volume_db=float(c.bgm_gain_db)
   return _receipt("source_bgm_wait_skipped",row,ctx)
  await get_tree().process_frame
 return _receipt("source_bgm_wait_complete",row,ctx)
func _direct(row:Dictionary,ctx:Dictionary,provider:Variant)->Dictionary:
 var op:String=row.operation
 if op=="bgm_request":return _bgm(row,ctx)
 if op=="bgm_wait":return await _wait_bgm(row,ctx,provider)
 if op=="se_body_request":
  if row.grade!="exact_raw_G134_write_and_straight_line_H455_consumer" or not row.get("body") is Dictionary:return _bad("prelude_G134_consumer_held")
  pending={"row":row,"epoch":ctx.epoch,"visit_id":ctx.visit_id,"scene":ctx.scene}
  return _receipt("source_G134_reserved",row,ctx,{"physical_slot":6,"body_H455_pc":row.body.source_H455_pc})
 if op in ["se_loop_start","se_loop_fade_in"]:
  if row.media.size()!=1:return _bad("prelude_loop_source_pin")
  loop_request=row.media[0] # G135 write before restore/sound gate
 elif op in ["se_loop_stop","se_loop_fade_out"]:loop_request={} # source G135 clear before gate
 if int(ctx.G177)!=0:return _receipt("source_restore_guard_skipped",row,ctx)
 if op in ["se_one_shot_stop","se_loop_stop"]:
  _stop("7" if op=="se_one_shot_stop" else "8")
  return _receipt("source_SE_stopped_buffer_retained",row,ctx,{"physical_slot":int(row.physical_slot)})
 if op=="se_loop_fade_out":
  var ms:int=int(row.raw_stack[0])
  if ms==0:ms=1000
  _fade("8",ms,-100.0,true,float(ctx.se_gain_db))
  return _receipt("source_loop_fade_out_registered",row,ctx,{"physical_slot":8,"duration_ms":ms})
 if op in ["se_play_wait","se_fade_wait"]:
  return _bad("prelude_source_native_wait_shape_held") # five non-opening sites need explicit H657 device query evidence
 if op not in ["se_one_shot","se_loop_start","se_loop_fade_in"]:return _bad("prelude_audio_operation_held")
 if not ctx.sound_enabled or (op=="se_one_shot" and (ctx.skip_held or int(ctx.G185)!=0 or int(ctx.G186)!=0)):
  return _receipt("source_SE_config_or_skip_denied",row,ctx,{"physical_slot":int(row.physical_slot)})
 if row.media.size()!=1:return _bad("prelude_SE_media_unbound")
 if not _formal_ready(row.media[0]):return _bad("prelude_formal_SE_asset_id_held")
 var ch=str(int(row.physical_slot));var fade:int=0
 if op=="se_loop_fade_in":
  fade=int(row.raw_stack[1])
  if fade==0:fade=1000
 var p=_play(ch,row.media[0],op!="se_one_shot",float(ctx.se_gain_db) if fade==0 else -100.0)
 if p==null:return _bad("prelude_SE_exact_decode_failed")
 if fade>0:_fade(ch,fade,float(ctx.se_gain_db),false,float(ctx.se_gain_db))
 return _receipt("source_SE_playing",row,ctx,{"physical_slot":int(row.physical_slot),"fade_ms":fade,"source_media_sha256":row.media[0].sha256,"media_resolution":_resolution(row.media[0])})
func dispatch(event:Dictionary,provider:Variant)->Dictionary:
 var ctx=_context(provider);var scene:String=ctx.get("scene","");var pc:int=int(event.get("pc",-1));var row=lookup(scene,pc)
 if row.is_empty() or row.operation not in DIRECT:return _bad("prelude_audio_not_a_dispatch_site")
 if not _admit(ctx,scene) or event.get("source_site",{}).get("sha256")!=row.origin_site.sha256:return _bad("prelude_audio_source_context_or_record_unbound")
 if row.operation=="se_body_request":
  if event.get("kind")!="source_global_write" or event.get("flag")!=134:return _bad("prelude_G134_wrong_producer")
 elif event.get("kind")!="source_call" or event.get("callee",{}).get("family")!="library" or event.callee.get("value")!=row.origin_site.callee:return _bad("prelude_audio_wrong_callee")
 var key="%s:%s:%d"%[scene,ctx.visit_id,pc]
 if consumed.has(key):return _bad("prelude_audio_duplicate_source_site")
 var r=await _direct(row,ctx,provider)
 if r.get("ok")==true:consumed[key]=true
 return r
func _line(event:Dictionary,ctx:Dictionary)->bool:
 var t:Variant=event.get("text")
 return event.get("kind")=="line" and t is Dictionary and t.get("source_sha256")==ctx.get("source_sha256") and t.get("scene")==ctx.get("scene") and t.get("display",{}).get("pc")==event.get("pc") and t.get("wait") is Dictionary and t.wait.get("coordinate")=="SOB_CODE" and event.get("wait_policy","")!="display_without_wait_then_source_events" and t.get("source_voice_exact") is String
func start_body(event:Dictionary,ctx:Dictionary)->Dictionary:
 if not _admit(ctx,ctx.get("scene","")) or not _line(event,ctx) or not body_owner.is_empty():return _bad("prelude_body_audio_owner_unbound")
 var pc:int=int(event.pc);var row=lookup(ctx.scene,pc);var voice:String=event.text.source_voice_exact
 var detail:Array=[];var v_allow:bool=false
 if not voice.is_empty():
  if row.get("operation")!="voice_body" or row.voice_name!=voice or row.origin_site.sha256!=event.text.display.sha256 or row.body.source_addr!=event.text.operand_pc:return _bad("prelude_voice_source_identity")
  var role:Variant=roles.get(voice.left(3).to_upper())
  if role==null:return _bad("prelude_voice_role_unbound")
  var enabled:Variant=ctx.voice_role_enabled.get(str(role),ctx.voice_role_enabled.get(role))
  if not enabled is bool:return _bad("prelude_voice_role_setting_unbound")
  v_allow=int(ctx.G177)==0 and ctx.voice_enabled and enabled and not ctx.skip_held and int(ctx.G185)==0 and int(ctx.G186)==0
  if v_allow and not _formal_ready(row.media[0]):return _bad("prelude_formal_voice_asset_id_held")
  if v_allow and decode(row.media[0])==null:return _bad("prelude_voice_exact_decode_failed")
 var se_allow:bool=false;var se_row:Dictionary={}
 if not pending.is_empty():
  se_row=pending.row
  if not _same_visit(pending,ctx) or se_row.body.source_H455_pc!=pc or se_row.body.source_addr!=event.text.operand_pc:return _bad("prelude_G134_body_path_changed")
  se_allow=int(ctx.G177)==0 and ctx.sound_enabled and not ctx.skip_held and int(ctx.G185)==0 and int(ctx.G186)==0
  if se_allow and not _formal_ready(se_row.media[0]):return _bad("prelude_formal_body_SE_asset_id_held")
  if se_allow and decode(se_row.media[0])==null:return _bad("prelude_body_SE_exact_decode_failed")
 if not voice.is_empty():
  if v_allow:
   if _play("5",row.media[0],false,float(ctx.voice_gain_db))==null:return _bad("prelude_voice_play_failed")
   detail.append({"physical_slot":5,"source_media_sha256":row.media[0].sha256,"status":"playing","media_resolution":_resolution(row.media[0])})
  else:detail.append({"physical_slot":5,"status":"source_voice_config_or_skip_denied"})
 if not se_row.is_empty():
  if se_allow:
   if _play("6",se_row.media[0],false,float(ctx.se_gain_db))==null:return _bad("prelude_body_SE_play_failed")
   detail.append({"physical_slot":6,"source_media_sha256":se_row.media[0].sha256,"status":"playing","media_resolution":_resolution(se_row.media[0])})
  else:detail.append({"physical_slot":6,"status":"source_body_SE_config_or_skip_denied"})
 body_owner={"scene":ctx.scene,"epoch":ctx.epoch,"visit_id":ctx.visit_id,"pc":pc,"body_se":not se_row.is_empty()};pending={}
 return {"ok":true,"status":"prelude_source_body_audio_started","source_pc":pc,"source_receipts":detail,"epoch":ctx.epoch,"visit_id":ctx.visit_id}
func finish_body(event:Dictionary,ctx:Dictionary)->Dictionary:
 if body_owner.is_empty() or not _same_visit(body_owner,ctx) or body_owner.pc!=event.get("pc") or not _line(event,ctx):return _bad("prelude_body_audio_finish_owner_mismatch")
 if body_owner.body_se:_stop("6",true) # exact H651 free buffer and G134 clear
 # Voice continuation is separately configured; never stop an unrelated
 # slot on a body SE completion. Next actual source voice replaces slot5.
 if ctx.get("voice_stop_after_body")==true:_stop("5")
 body_owner={}
 return {"ok":true,"status":"prelude_source_body_audio_finished","source_pc":int(event.pc),"epoch":ctx.epoch,"visit_id":ctx.visit_id}
func set_paused(value:bool)->void:
 paused=value
 for p:AudioStreamPlayer in players.values():p.stream_paused=value
func clear()->void:
 for ch:String in players.keys():_stop(ch,true)
 fades={};buffers={};current_paths={};pending={};body_owner={};source_owner={};consumed={};loop_request={};bgm_track=-1;bgm_loop={};bgm_serial+=1
