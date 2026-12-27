extends Node
const FastSound := preload("res://fast/sound.gd")
## Prelude-specific source audio reference backend. Physical source lanes:
## voice5, body SE6, direct one-shot7, loop8. Never use OT slot aliases.
const PROGRAM_BYTES := 7488371
const PROGRAM_SHA="f86df93cf46d49f80eb9cf06f74d2fc8aeea78faf924e973f9679d7d17eb69b2"
const G134Body=preload("res://formal/prelude_g134_body.gd")
const FormalBindings=preload("res://formal/prelude_formal_audio_bindings.gd")
const StaticCatalog=preload("res://formal/prelude_audio_catalog.gd")
const AdmittedCatalog=preload("res://formal/prelude_audio_admitted_catalog.gd")
const SOURCE_RECORDS := 6024
const INTRO_CALLBACK := &"prelude_intro_callback"
var formal_bindings=FormalBindings.new()
const ROLES_SHA="137b7bdec87bcc707236b8187f78ec650f126f3412015cd89f08c610e35c11af"
const DIRECT=["bgm_request","bgm_wait","se_one_shot","se_one_shot_stop","se_loop_start","se_loop_stop","se_loop_fade_in","se_loop_fade_out","se_play_wait","se_fade_wait","se_body_request"]
var _reader:Variant
var rows:Dictionary={}:
 get:
  if _reader!=null:return _reader.materialize(false)
  return rows
 set(value):
  _reader=null
  rows=value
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
var source_catalog_used := false
var admitted_catalog_used := false
var _catalog_root := ""
func _hash(data:PackedByteArray)->String:
 var c=HashingContext.new();c.start(HashingContext.HASH_SHA256);c.update(data);return c.finish().hex_encode()
func configure(program_path:String,root:String,roles_path:String="",mode:String="formal")->bool:
 rows={};scene_shas={};roles={};error="";media_root=root.simplify_path();audio_mode="formal";formal_bindings=FormalBindings.new()
 source_catalog_used=false
 admitted_catalog_used=false
 _catalog_root=""
 if mode not in ["formal","internal_reference"]:return _fail_config("prelude_audio_mode_unbound")
 audio_mode=mode
 if roles_path.is_empty():roles_path=program_path.get_base_dir().path_join("voice-roles.json")
 var program := FileAccess.open(program_path, FileAccess.READ)
 if program == null or program.get_length() != PROGRAM_BYTES:
  return _fail_config("prelude_audio_program_pin_mismatch")
 var raw_program := program.get_buffer(PROGRAM_BYTES)
 program.close()
 if (_hash(raw_program) != PROGRAM_SHA or not FastSound.exists(roles_path)
   or FastSound.hash_file(roles_path) != ROLES_SHA):
  return _fail_config("prelude_audio_program_pin_mismatch")
 var role_table:Variant=JSON.parse_string(FileAccess.get_file_as_string(roles_path))
 if not role_table is Dictionary or role_table.get("schema")!="prelude-source-voiceinf/1" or role_table.get("roles",[]).size()!=24:return _fail_config("prelude_voice_role_table")
 for role:Dictionary in role_table.roles:
  for prefix:String in role.prefixes:roles[prefix]=int(role.role_index)
 var catalog_root := program_path.get_base_dir()
 if _load_catalog_rows(catalog_root):
  source_catalog_used=true
  _catalog_root=catalog_root
  return true
 # Scan the verified snapshot for line boundaries before decoding each JSON record.
 var line_start := 0
 while line_start < raw_program.size():
  var line_end := raw_program.find(10, line_start)
  if line_end < 0:
   line_end = raw_program.size()
  var content_end := line_end
  if content_end > line_start and raw_program[content_end - 1] == 13:
   content_end -= 1
  var line := raw_program.slice(line_start, content_end).get_string_from_utf8()
  line_start = line_end + 1
  if line.is_empty():
   continue
  var record_error := _index_source_row(JSON.parse_string(line))
  if not record_error.is_empty():return _fail_config(record_error)
 if rows.size()!=SOURCE_RECORDS:return _fail_config("prelude_audio_program_count")
 _catalog_root=catalog_root
 return true

func configure_and_bind_formal(program_path:String,roles_path:String,binding_path:String,approved_digest:String,
  formal_media_root:String,media_resolver:=Callable(),source_batch:=false)->bool:
 var binding_root:=formal_media_root.simplify_path()
 if (source_batch and source_owner.is_empty() and not binding_root.is_empty()
   and PROGRAM_SHA==AdmittedCatalog.PROGRAM_SHA and ROLES_SHA==AdmittedCatalog.ROLES_SHA
   and approved_digest==AdmittedCatalog.BINDING_SHA):
  var data:=AdmittedCatalog.load_current(program_path,roles_path,binding_path,true)
  if not data.is_empty():
   # Both tables come from this admission's exact source and allowlist.
   # Nothing is exposed to callers until their complete input set is pinned.
   if data.has("reader"):
    rows={}
    _reader=data.reader
   else:
    rows=data.rows
   scene_shas=data.scene_shas;roles=data.roles;error="";media_root="".simplify_path();audio_mode="formal"
   _catalog_root=program_path.get_base_dir()
   formal_bindings=FormalBindings.new()
   if data.has("reader"):
    formal_bindings._reader=data.reader
   else:
    formal_bindings.bindings=data.bindings
   formal_bindings.root=binding_root
   formal_bindings.media_resolver=media_resolver
   formal_bindings.uses_source_batch=true
   formal_bindings.catalog_used=true
   source_catalog_used=true
   admitted_catalog_used=true
   return true
 return (configure(program_path,"",roles_path)
   and bind_formal_approved(binding_path,approved_digest,formal_media_root,media_resolver,source_batch))

func _load_catalog_rows(catalog_root:String)->bool:
 var source_rows := StaticCatalog.source_rows(catalog_root, PROGRAM_SHA)
 if source_rows.size()!=SOURCE_RECORDS:return false
 for row:Variant in source_rows:
  if not _index_source_row(row).is_empty():
   rows={};scene_shas={}
   return false
 return true

func _index_source_row(row:Variant)->String:
 if not row is Dictionary or row.get("source")!="Prelude" or not row.get("origin_site") is Dictionary or row.origin_site.get("coordinate")!="SOB_CODE" or _hash(row.get("source_raw_hex","").hex_decode())!=row.origin_site.sha256:return "prelude_audio_source_record"
 if scene_shas.has(row.scene) and scene_shas[row.scene]!=row.source_sha256:return "prelude_audio_source_scene"
 var key="%s:%d"%[row.scene,int(row.origin_site.offset)]
 if rows.has(key):return "prelude_audio_duplicate_record"
 scene_shas[row.scene]=row.source_sha256
 rows[key]=row
 return ""

func _fail_config(reason:String)->bool:rows={};scene_shas={};roles={};error=reason;return false
func lookup(scene:String,pc:int)->Dictionary:
 var token:="%s:%d"%[scene,pc]
 if _reader!=null:return _reader.lookup(false,token)
 return rows.get(token,{}).duplicate(true)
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
func bind_formal_approved(path:String,approved_digest:String,formal_media_root:String,media_resolver:=Callable(),source_batch:=false)->bool:
 if audio_mode!="formal" or not source_owner.is_empty():return false
 var allowed:Dictionary={}
 for r:Dictionary in rows.values():
  for pin:Dictionary in r.get("media",[]):
   if pin.has("sha256"):allowed[pin.sha256]=true
 return formal_bindings.configure(path,approved_digest,formal_media_root,PROGRAM_SHA,allowed,media_resolver,source_batch,_catalog_root)
func _resolution(pin:Dictionary)->Dictionary:
 if audio_mode=="internal_reference":return {"media_basis":"internal_original_reference_only","source_original_sha256":pin.get("sha256",""),"formal_asset_id":null}
 var r=formal_bindings.resolve(pin)
 var basis := "signed_and_exact_source_batch" if formal_bindings.uses_source_batch else "root_reviewed_approved_catalog_ID"
 return {"media_basis":basis,"source_original_sha256":pin.get("sha256",""),"formal_asset_id":r.get("canonical_id"),"resolved_byte_sha256":r.get("catalog_byte_sha256"),"content_grade":r.get("content_grade")} if not r.is_empty() else {}
func _formal_ready(pin:Dictionary)->bool:return audio_mode=="internal_reference" or not formal_bindings.resolve(pin).is_empty()
func _physical(pin:Dictionary)->String:
 if audio_mode!="internal_reference":return formal_bindings.resolve(pin).get("physical_path","")
 var sha:String=pin.get("sha256","")
 if sha.length()!=64 or not sha.is_valid_hex_number(false):return ""
 var p=media_root.path_join(sha.left(2)).path_join(sha+".ogg")
 if FastSound.exists(p) and FastSound.hash_file(p)==sha:return p
 return ""
func decode(pin:Dictionary)->AudioStreamOggVorbis:
 var path=_physical(pin)
 if path.is_empty():return null
 var s=FastSound.stream(path)
 return s if s!=null and s.get_length()>0 else null
func _player(ch:String)->AudioStreamPlayer:
 var p:AudioStreamPlayer=players.get(ch)
 if is_instance_valid(p):return p
 p=AudioStreamPlayer.new()
 if ch=="5":p.bus="FormalVoice"
 elif not Engine.has_meta(&"wingless_movie_recording"):
  p.bus="FormalMusic" if ch in ["bgm","bgm_out"] else "FormalEffect"
 add_child(p);players[ch]=p;return p
func player(ch:String)->AudioStreamPlayer:return players.get(ch)
func _stop(ch:String,release:bool=false)->void:
 fades.erase(ch)
 var p:AudioStreamPlayer=players.get(ch)
 if is_instance_valid(p):
  if p.has_meta(INTRO_CALLBACK):
   var callback:Callable=p.get_meta(INTRO_CALLBACK)
   if p.finished.is_connected(callback):p.finished.disconnect(callback)
   p.remove_meta(INTRO_CALLBACK)
  p.stop()
  if release:p.stream=null
 if release:buffers.erase(ch);current_paths.erase(ch)
func _play(ch:String,pin:Dictionary,loop:bool,gain:float)->AudioStreamPlayer:
 var stream=decode(pin)
 if stream==null:return null
 _stop(ch,true)
 return _install(ch,pin,stream,loop,gain)
func _install(ch:String,pin:Dictionary,stream:AudioStreamOggVorbis,loop:bool,gain:float)->AudioStreamPlayer:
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
 _begin_fade(ch,p,ms,target,stop_at_end,restore,p.volume_db,0.0)
func _begin_fade(ch:String,p:AudioStreamPlayer,ms:int,target:float,stop_at_end:bool,restore:float,initial:float,elapsed:float,reopening:=false)->void:
 serial+=1;var stamp=serial;fades[ch]={"serial":stamp,"target":target,"restore":restore,"stop_at_end":stop_at_end,"ms":ms,"initial_db":initial,"elapsed_ms":elapsed}
 _fade_owner(ch,p,stamp,ms,target,stop_at_end,restore,initial,elapsed,reopening)
func resume_reached_loop_fade(saved:Dictionary,context:Dictionary)->void:
 var channel:AudioStreamPlayer=player("8")
 _begin_fade("8",channel,saved.ms,saved.target,true,saved.restore,saved.initial_db,saved.elapsed_ms,true)
 fades["8"]["source"]=saved.source.merged({"epoch":context.epoch,"visit_id":context.visit_id},true)
func _fade_owner(ch:String,p:AudioStreamPlayer,stamp:int,ms:int,target:float,stop_at_end:bool,restore:float,initial:float,elapsed:float,reopening:bool)->void:
 if reopening:
  # The replacement lane is submitted while the navigation overlay owns pause.
  # Let that lane start without advancing the saved fade clock.
  while paused and fades.get(ch,{}).get("serial")==stamp:
   await get_tree().process_frame
  await get_tree().process_frame
  if not is_instance_valid(p):return
 # A paused player reports playing=false. A split track also owns the lane
 # between the last intro sample and delivery of its finished signal.
 while fades.get(ch,{}).get("serial")==stamp and elapsed<float(ms) and (p.playing or (paused and p.has_stream_playback()) or p.has_meta(INTRO_CALLBACK)):
  await get_tree().process_frame
  if not is_instance_valid(p):return
  if not paused:
   elapsed+=get_process_delta_time()*1000.0
   if fades.get(ch,{}).get("serial")!=stamp:return
   fades[ch]["elapsed_ms"]=minf(elapsed,float(ms))
   p.volume_db=lerpf(initial,target,clampf(elapsed/float(ms),0,1))
 if fades.get(ch,{}).get("serial")!=stamp:return
 fades.erase(ch)
 if stop_at_end:p.stop();p.volume_db=restore
 else:p.volume_db=target
func _arm_intro(ch:String,p:AudioStreamPlayer,loop:Dictionary,gain:float)->void:
 var callback:=_finish_intro.bind(bgm_serial,p,loop,gain,ch)
 p.set_meta(INTRO_CALLBACK,callback)
 p.finished.connect(callback,CONNECT_ONE_SHOT)
func _finish_intro(stamp:int,p:AudioStreamPlayer,loop:Dictionary,gain:float,ch:="bgm")->void:
 if stamp!=bgm_serial or player(ch)!=p or loop.is_empty():return
 if p.has_meta(INTRO_CALLBACK):p.remove_meta(INTRO_CALLBACK)
 if (ch=="bgm" and bgm_loop!=loop) or (ch=="bgm_out" and not fades.has(ch)):return
 var stream:=decode(loop)
 if stream==null:
  push_warning("prelude_bgm_loop_decode_failed")
  return
 # Reuse the player and its existing fade clock. A new request would
 # cancel it, e.g. the 10s fade with a 9.33s intro in 03_03f.
 _install(ch,loop,stream,true,p.volume_db if fades.has(ch) else gain)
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
 var prior_loop:=bgm_loop
 bgm_track=track;bgm_serial+=1;bgm_loop={}
 _stop("bgm_out",true)
 var prior=player("bgm")
 if is_instance_valid(prior) and (prior.playing or (paused and prior.has_stream_playback())) and ms>0:
  var old=_player("bgm_out");old.stream=prior.stream;old.volume_db=prior.volume_db
  if not prior_loop.is_empty() and not old.stream.loop:_arm_intro("bgm_out",old,prior_loop,old.volume_db)
  old.play(prior.get_playback_position());old.stream_paused=paused
  buffers["bgm_out"]=old.stream;current_paths["bgm_out"]=current_paths.get("bgm","")
  _fade("bgm_out",ms,-100.0,true,old.volume_db)
 _stop("bgm",true)
 if track==0:return _receipt("source_bgm_stop_requested",row,ctx,{"track":0,"fade_ms":ms})
 if not ctx.bgm_enabled:return _receipt("source_bgm_config_denied",row,ctx,{"track":track})
 var pin:Dictionary=row.media[0];var split:bool=row.media.size()==2
 var p=_play("bgm",pin,repeat and not split,float(ctx.bgm_gain_db) if ms==0 else -100.0)
 if p==null:return _bad("prelude_bgm_decode_failed")
 if split and repeat:
  bgm_loop=row.media[1]
  _arm_intro("bgm",p,bgm_loop,float(ctx.bgm_gain_db))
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
# FUNC_LIB 126232 checks H657 on the first literal slot until the device
# is quiet. Normal completion and cancellation share the H653 cleanup.
func _native_se_wait_matches(row: Dictionary, event: Dictionary) -> bool:
 if (row.origin_site.callee != 126232
   or row.origin_site.sha256 != "764c806a350dd83876c6e45370339cbc7ee5f2c8e0d33f7729a3f19ac2364826"):
  return false
 var expected: Array = row.get("raw_stack", [])
 var actual: Variant = event.get("push_order")
 if expected.size() != 3 or not actual is Array or actual.size() != 3:
  return false
 for i: int in range(3):
  if not actual[i] is Dictionary or not _word(actual[i].get("value")) or actual[i].value != expected[i]:
   return false
 return ((expected[0] == 7 and expected[1] == 1 and expected[2] == 0)
   or (expected[0] == 0 and expected[1] == 1 and expected[2] == 1)) and row.physical_slot == expected[0]

func _native_se_h552(ctx: Dictionary) -> bool:
 var edge: Variant = ctx.get("source_se_h552_edge")
 return (edge is Dictionary and edge.get("just_pressed") == true
   and edge.get("device_frame") == Engine.get_process_frames()
   and edge.get("epoch") == ctx.epoch and edge.get("visit_id") == ctx.visit_id)

func _native_se_h8(ctx: Dictionary) -> Variant:
 var sample: Variant = ctx.get("source_h8_0_0")
 if (not sample is Dictionary or sample.get("authority") != "actual_source_h8_0_0"
   or sample.get("args") != [0, 0] or sample.get("native_id") != 8
   or sample.get("library_call_pc") != 126364 or sample.get("device_frame") != Engine.get_process_frames()
   or not _word(sample.get("value"))):
  return null
 for key: String in ["source", "scene", "pc", "epoch", "visit_id", "operation_id"]:
  if not ctx.has(key) or sample.get(key) != ctx[key]:
   return null
 return sample.value != 0

func _wait_native_se(row: Dictionary, ctx: Dictionary, provider: Variant) -> Dictionary:
 var slot: int = int(row.physical_slot)
 var lane := str(slot)
 var wait_for_h8: bool = row.raw_stack[2] != 0
 var frames := 0
 var had_playback := false
 var cause := ""
 while true:
  var live := _context(provider)
  if (not _same_visit(live, ctx) or not _identity(live, str(ctx.scene)) or not _settings(live)
    or live.get("operation_id") != ctx.get("operation_id")):
   return _bad("prelude_native_SE_wait_context_lost")
  if not paused:
   var current := player(lane)
   var playing := is_instance_valid(current) and current.playing
   had_playback = had_playback or playing
   var h8: Variant = _native_se_h8(live) if wait_for_h8 else false
   if int(live.G185) != 0 or int(live.G186) != 0 or _native_se_h552(live) or h8 == true:
    cause = "source_cancel_gate"
    break
   if not playing:
    cause = "device_finished" if had_playback else "device_idle"
    break
   # Both native paths produce the same cleanup for an idle device. Only
   # an active slot makes a missing H8 word change whether to keep waiting.
   if h8 == null:
    return _bad("prelude_native_SE_wait_H8_0_0_unbound")
   frames += 1
  await get_tree().process_frame
 _stop(lane)
 return _receipt("source_SE_wait_skipped" if cause == "source_cancel_gate" else "source_SE_wait_complete",
   row, ctx, {"physical_slot": slot, "source_library_pc": 126232, "source_device_query": 657,
    "source_device_cleanup": 653, "yielded_frames": frames, "completion": cause})

func _direct(row:Dictionary,ctx:Dictionary,provider:Variant,reservation_value:String)->Dictionary:
 var op:String=row.operation
 if op=="bgm_request":return _bgm(row,ctx)
 if op=="bgm_wait":return await _wait_bgm(row,ctx,provider)
 if op=="se_body_request":
  var pin:=G134Body.body_pin(row)
  if pin.is_empty():return _bad("prelude_G134_consumer_held")
  if not body_owner.is_empty():return _bad("prelude_G134_write_while_body_waits")
  var replaced:Variant=pending.get("value",null)
  pending={"row":row,"body":pin,"value":reservation_value,"epoch":ctx.epoch,"visit_id":ctx.visit_id,"scene":ctx.scene}
  return _receipt("source_G134_reserved",row,ctx,{"physical_slot":6,"body_H455_pc":pin.source_H455_pc,
   "body_wait_pc":pin.body_helper_pc,"G134_value":reservation_value,"G134_replaced":replaced})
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
  if fades.has("8"):
   fades["8"]["source"]={"scene":ctx.scene,"source_sha256":ctx.source_sha256,"epoch":ctx.epoch,
    "visit_id":ctx.visit_id,"pc":int(row.origin_site.offset),"raw_sha256":row.origin_site.sha256,
    "stream_sha256":current_paths.get("8","")}
  return _receipt("source_loop_fade_out_registered",row,ctx,{"physical_slot":8,"duration_ms":ms})
 if op=="se_fade_wait":
  return await _wait_native_se(row,ctx,provider)
 if op=="se_play_wait":
  return _bad("prelude_source_native_wait_shape_held")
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
 var reservation_value:=""
 if row.operation=="se_body_request":
  if event.get("kind")!="source_global_write" or event.get("flag")!=134:return _bad("prelude_G134_wrong_producer")
  reservation_value=G134Body.source_value(event,row)
  if reservation_value.is_empty():return _bad("prelude_G134_source_value_unbound")
 elif event.get("kind")!="source_call" or event.get("callee",{}).get("family")!="library" or event.callee.get("value")!=row.origin_site.callee:return _bad("prelude_audio_wrong_callee")
 if row.operation == "se_fade_wait" and not _native_se_wait_matches(row, event):
  return _bad("prelude_native_SE_wait_wrong_operands")
 var key="%s:%s:%d"%[scene,ctx.visit_id,pc]
 if row.operation=="se_body_request" and ctx.get("operation_id") is String:key+=":"+ctx.operation_id
 if consumed.has(key):return _bad("prelude_audio_duplicate_source_site")
 var r=await _direct(row,ctx,provider,reservation_value)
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
  if not _same_visit(pending,ctx) or not G134Body.matches_body(pending.body,event):return _bad("prelude_G134_body_path_changed")
  if ctx.has("G134") and ctx.G134!=pending.value:return _bad("prelude_G134_value_changed")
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
 # Normal wait calls H8(2,3) before loading slot 6 and clears the
 # reservation on the denied sound setting branch. Restored/skip paths
 # retain their existing host return handling.
 var clear_at_setting_gate:bool=not se_row.is_empty() and int(ctx.G177)==0 and not ctx.sound_enabled and not ctx.skip_held and int(ctx.G185)==0 and int(ctx.G186)==0
 body_owner={"scene":ctx.scene,"epoch":ctx.epoch,"visit_id":ctx.visit_id,"pc":pc,"body_se":se_allow}
 var origin_pc:int=-1 if se_row.is_empty() else int(se_row.origin_site.offset)
 var source_wait_pc:int=int(event.text.wait.pc)
 pending={}
 return {"ok":true,"status":"prelude_source_body_audio_started","source_pc":pc,"source_receipts":detail,"epoch":ctx.epoch,"visit_id":ctx.visit_id,
  "G134_clear_at_sound_gate":clear_at_setting_gate,"G134_origin_pc":origin_pc,"G134_wait_pc":source_wait_pc}
func finish_body(event:Dictionary,ctx:Dictionary)->Dictionary:
 if body_owner.is_empty() or not _same_visit(body_owner,ctx) or body_owner.pc!=event.get("pc") or not _line(event,ctx):return _bad("prelude_body_audio_finish_owner_mismatch")
 if body_owner.body_se:_stop("6",true) # exact H651 free buffer and G134 clear
 # Voice continuation is separately configured; never stop an unrelated
 # slot on a body SE completion. Next actual source voice replaces slot5.
 if ctx.get("voice_stop_after_body")==true:_stop("5")
 body_owner={}
 return {"ok":true,"status":"prelude_source_body_audio_finished","source_pc":int(event.pc),"epoch":ctx.epoch,"visit_id":ctx.visit_id}
# Source +131136 initialization clears the register, not the independent
# sound lanes. Only an owned wait completion frees the slot 6 buffer.
func clear_body_reservation()->void:
 pending={}

func set_paused(value:bool)->void:
 paused=value
 for p:AudioStreamPlayer in players.values():p.stream_paused=value
func clear()->void:
 for ch:String in players.keys():_stop(ch,true)
 fades={};buffers={};current_paths={};pending={};body_owner={};source_owner={};consumed={};loop_request={};bgm_track=-1;bgm_loop={};bgm_serial+=1
