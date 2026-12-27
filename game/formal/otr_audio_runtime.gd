extends RefCounted
const FastSound := preload("res://fast/sound.gd")
## Separate OTR logical device bank. No OT source flag/slot aliasing.
const Source=preload("res://formal/otr_audio_source_program.gd")
const Settings=preload("res://formal/otr_audio_reference_context.gd")
const BG="otr:bgm"
const OUT="otr:bgm:out"
var program=Source.new()
var epoch:String=""
var source_owner:String=""
var serial:int=0
var track:int=-1 # story ctx+4BC track request, not physical play state
var bgm:Dictionary={}
var lanes:Dictionary={}
var retained_buffers:Dictionary={} # actual decoded reference streams, not native pointers
var fades:Dictionary={}
var consumed:Dictionary={}
var last_receipts:Array=[]
func configure(root:String,manifest:Dictionary)->bool:return program.configure(root,manifest)
func bind_owner(e:String,owner:String)->bool:
 if e.is_empty() or owner.is_empty() or (not epoch.is_empty() and (epoch!=e or source_owner!=owner)):return false
 epoch=e;source_owner=owner;return true
func _se(slot:int)->String:return "otr:se:"+str(slot)
func _slot(v:Variant)->int:return 8 if v==null else (9 if v==1 else (11 if v==3 else -1))
func _receipt(row:Dictionary,location:Dictionary,status:String,detail:Dictionary={})->Dictionary:
 var x={"ok":true,"status":status,"program_id":row.id,"source":"OTR","scene":row.scene,"source_pc":int(row.origin_site.start),"epoch":location.epoch,"visit_id":location.visit_id,"source_owner":source_owner,"fidelity":"reference_audio_approximate_device_gain"}
 x.merge(detail,true);last_receipts.append(x.duplicate(true));return x
func _bad(reason:String)->Dictionary:return {"ok":false,"status":reason}
func _ctx(provider:Variant)->Dictionary:
 var v:Variant=provider.call() if provider is Callable and provider.is_valid() else provider
 return v if v is Dictionary else {}
func _same_context(c:Dictionary,loc:Dictionary,row:Dictionary)->bool:
 if c.get("schema")!="otr-source-audio-context/1" or c.get("source")!="OTR" or c.get("epoch")!=epoch or c.get("source_owner")!=source_owner or c.get("visit_id")!=loc.get("visit_id") or c.get("scene")!=row.scene or c.get("source_pc")!=row.origin_site.start or c.get("record_sha256")!=row.origin_site.sha256:return false
 var s=Settings.new()
 return c.get("settings") is Dictionary and s.configure(c.settings)
func _valid_loc(loc:Dictionary,row:Dictionary)->bool:
 return not epoch.is_empty() and not source_owner.is_empty() and loc.get("source")=="OTR" and loc.get("scene")==row.scene and loc.get("step")==row.id and loc.get("epoch")==epoch and loc.get("visit_id") is String and not loc.visit_id.is_empty()
func _stream(host,p:Dictionary)->AudioStream:
 if host._catalog==null:return null
 var q:String=host._catalog.physical_path(p.path)
 if q.is_empty() or not FastSound.exists(q) or FastSound.hash_file(q)!=p.sha256:return null
 var stream:AudioStream=host._catalog.audio(p.path)
 return stream if stream is AudioStreamOggVorbis and stream.get_length()>0 else null
func _decode(host,p:Dictionary)->bool:return _stream(host,p)!=null
func _owner_player(host,ch:String)->AudioStreamPlayer:
 var p:AudioStreamPlayer=host._audio.get(ch)
 return p if is_instance_valid(p) and p.get_meta("otr_audio_owner","")==source_owner and p.get_meta("otr_audio_epoch","")==epoch else null
func _foreign(host,ch:String)->bool:return host._audio.has(ch) and _owner_player(host,ch)==null
func _move_player(host,from:String,to:String,p:AudioStreamPlayer)->void:
 host._audio[to]=p
 host._audio_paths[to]=host._audio_paths[from]
 host._audio.erase(from)
 host._audio_paths.erase(from)
 if host._parked_sounds.has(from):
  host._parked_sounds[to]=host._parked_sounds[from]
  host._parked_sounds.erase(from)
 p.set_meta("otr_audio_owner",source_owner)
 p.set_meta("otr_audio_epoch",epoch)

func adopt_product_bgm(host)->Dictionary:
 # The generic BGM bus is the outgoing physical sound only. Its file does
 # not establish an R track number or an original save-state descriptor.
 var p:AudioStreamPlayer=host._audio.get("bgm")
 if not is_instance_valid(p) or not (p.playing or host._audio_suspended):return {}
 if host._audio.has(BG) or not host._audio_paths.has("bgm"):return _bad("otr_audio_product_bgm_overlap_unverified")
 var fade:Tween=host._sound_fades.get("bgm")
 if fade!=null:fade.kill()
 host._sound_fades.erase("bgm")
 var successor:String=host._bgm_successor
 host._bgm_successor=""
 _move_player(host,"bgm",BG,p)
 if not successor.is_empty():p.set_meta("otr_outgoing_successor",successor)
 return {"ok":true,"uri":host._audio_paths[BG],"device_role":"outgoing_product_player"}

func _start(host,ch:String,media:Dictionary,loop:bool,volume:float,offset:float=0)->AudioStreamPlayer:
 if _foreign(host,ch) or not _decode(host,media):return null
 var p:AudioStreamPlayer=host._start_sound(ch,media.path,loop,offset,volume)
 if p!=null:
  p.set_meta("otr_audio_owner",source_owner);p.set_meta("otr_audio_epoch",epoch)
 return p
func _cancel_fade(ch:String)->void:fades.erase(ch)
func _stop(host,ch:String)->void:
 _cancel_fade(ch)
 if _owner_player(host,ch)!=null:host._stop_sound(ch)
func _fade(host,ch:String,duration:int,target:float,stop_at_end:bool,restore:float)->void:
 _cancel_fade(ch)
 var p=_owner_player(host,ch)
 if p==null:return
 serial+=1;var stamp=serial
 if duration<=0:
  p.volume_db=target
  if stop_at_end:_stop(host,ch)
  return
 fades[ch]={"serial":stamp,"duration_ms":duration,"stop":stop_at_end,"target_db":target,"restore_db":restore}
 _fade_task(host,ch,p,stamp,duration,target,stop_at_end,restore)
func _fade_task(host,ch:String,p:AudioStreamPlayer,stamp:int,duration:int,target:float,stop_at_end:bool,restore:float)->void:
 var initial=p.volume_db;var elapsed=0.0
 while fades.get(ch,{}).get("serial")==stamp and _owner_player(host,ch)==p and (p.playing or host._audio_suspended) and elapsed<float(duration):
  await host.get_tree().process_frame
  if not is_instance_valid(host) or not is_instance_valid(p):
   if fades.get(ch,{}).get("serial")==stamp:fades.erase(ch)
   return
  if not host._paused and not host._audio_suspended:
   elapsed+=host.get_process_delta_time()*1000.0
   if fades.get(ch,{}).get("serial")==stamp:fades[ch]["elapsed_ms"]=elapsed
   p.volume_db=linear_to_db(maxf(0.00001,lerpf(db_to_linear(initial),db_to_linear(target),clampf(elapsed/float(duration),0,1))))
 if fades.get(ch,{}).get("serial")!=stamp:return
 fades.erase(ch)
 if _owner_player(host,ch)==p:
  p.volume_db=restore if stop_at_end else target
  if stop_at_end:
   # Stop/rewind retains the selected lane descriptor. Godot's host removes
   # the actual player, but the logical buffer pin and initial gain survive.
   _stop(host,ch)
   if ch.begins_with("otr:se:"):
    var slot:int=int(ch.get_slice(":",2))
    if lanes.has(slot):lanes[slot]["active"]=false
func _bgm_finished(host,p:AudioStreamPlayer,stamp:int)->void:
 if bgm.get("serial")!=stamp or bgm.get("phase")!="intro" or bgm.get("owner")!=source_owner:return
 var pin:Dictionary=bgm.get("loop_media",{})
 if not pin.is_empty() and not host._muted:
  var fade:Dictionary=fades.get(BG,{}).duplicate(true)
  var remaining=maxi(0,int(fade.get("duration_ms",0)-fade.get("elapsed_ms",0)))
  var vol:float=p.volume_db if is_instance_valid(p) else float(bgm.volume_db)
  var next=_start(host,BG,pin,true,vol if remaining>0 else float(bgm.volume_db))
  if next!=null:
   bgm["phase"]="loop"
   if remaining>0:_fade(host,BG,remaining,float(bgm.volume_db),false,float(bgm.volume_db))
  else:bgm["phase"]="decode_failed"

func _outgoing_intro_finished(host,p:AudioStreamPlayer,successor:String)->void:
 if _owner_player(host,OUT)!=p or not fades.has(OUT):return
 var fade:Dictionary=fades[OUT]
 var remaining:=maxi(0,int(fade.duration_ms-fade.get("elapsed_ms",0)))
 if remaining==0:return
 var volume:=p.volume_db
 var next:AudioStreamPlayer=host._start_sound(OUT,successor,true,0.0,volume)
 if next==null:return
 next.set_meta("otr_audio_owner",source_owner)
 next.set_meta("otr_audio_epoch",epoch)
 _fade(host,OUT,remaining,-100.0,true,float(fade.restore_db))

func _request_bgm(host,row:Dictionary,loc:Dictionary,c:Dictionary,offset_seconds:=0.0)->Dictionary:
 var v: Array=row.source_operand_values;var n:int=int(v[0])
 var ms:int=0 if v[1]==null else int(v[1]) # exact source 06A blank numeric submission zero
 var st:Dictionary=c.settings
 if _foreign(host,BG) or _foreign(host,OUT):return _bad("otr_audio_foreign_bgm")
 # A configuration-denied request still updates the actual script story
 # track request, separate from native audio device playback.
 if n>0 and int(st.bgm_enabled)==1 and not host._muted:
  for m:Dictionary in row.media:
   if not _decode(host,m):return _bad("otr_audio_bgm_media_unavailable")
 var outgoing_product:=adopt_product_bgm(host)
 if not outgoing_product.is_empty() and not outgoing_product.ok:return outgoing_product
 track=n
 _stop(host,OUT)
 serial+=1;var stamp=serial
 var prior=_owner_player(host,BG)
 if prior!=null and ms>0:
  # Preserve the playing stream clock while the incoming track starts.
  var successor:String=prior.get_meta("otr_outgoing_successor","")
  if successor.is_empty() and bgm.get("phase")=="intro":
   successor=bgm.get("loop_media",{}).get("path","")
  _cancel_fade(BG)
  _move_player(host,BG,OUT,prior)
  _fade(host,OUT,ms,-100.0,true,prior.volume_db)
  if not prior.get_meta("loop",false) and not successor.is_empty():
   prior.set_meta("otr_outgoing_successor",successor)
   prior.finished.connect(_outgoing_intro_finished.bind(host,prior,successor),CONNECT_ONE_SHOT)
 else:_stop(host,BG)
 bgm={"track":n,"serial":stamp,"owner":source_owner,"phase":"stopped","source_row_id":row.id}
 if n==0:return _receipt(row,loc,"otr_bgm_stop_requested",{"track":track,"fade_ms":ms,"outgoing_product":outgoing_product})
 if int(st.bgm_enabled)!=1 or host._muted:
  bgm.phase="configuration_denied";return _receipt(row,loc,"otr_bgm_config_denied",{"track":track})
 var intro:Dictionary=row.media[0];var split:bool=row.media.size()==2
 var db:=Settings.db(int(st.bgm_word))
 var player=_start(host,BG,intro,not split,db if ms==0 else -100.0,offset_seconds)
 if player==null:return _bad("otr_audio_bgm_decode_failed")
 bgm.merge({"phase":"intro" if split else "loop","intro_media":intro,"loop_media":row.media[1] if split else intro,"volume_db":db},true)
 if split:player.finished.connect(func():_bgm_finished(host,player,stamp),CONNECT_ONE_SHOT)
 if ms>0:_fade(host,BG,ms,db,false,db)
 return _receipt(row,loc,"otr_bgm_playing",{"track":track,"fade_ms":ms,"phase":bgm.phase,"outgoing_product":outgoing_product})
func _request_se(host,row:Dictionary,loc:Dictionary,c:Dictionary)->Dictionary:
 var v:Array=row.source_operand_values;var slot=_slot(v[1]);var ch=_se(slot);var st:Dictionary=c.settings
 if slot<0 or _foreign(host,ch):return _bad("otr_audio_foreign_se_slot")
 var p:Dictionary=row.media[0]
 var prior:Dictionary=lanes.get(slot,{}).duplicate(true)
 # App off updates the script cache without touching the device. Keep
 # prior buffer and any separately owned active task; the real source
 # settings application may have stopped them at its own event.
 if int(st.App_F63)!=1 or host._muted:
  prior.merge({"script_media":p,"script_mode_word":v[3],"script_named":true,"script_source_pc":int(row.origin_site.start),"script_row_id":row.id,"owner":source_owner},true)
  lanes[slot]=prior
  return _receipt(row,loc,"otr_se_app_denied",{"physical_slot":slot,"cache_registered":true})
 var decoded:AudioStream=_stream(host,p)
 if decoded==null:return _bad("otr_audio_se_media_unavailable")
 # Same physical lane only: release old player and cancel old fade before
 # installing exact new buffer, then apply current manager device permission.
 _stop(host,ch);retained_buffers.erase(slot);retained_buffers[slot]=decoded
 lanes[slot]={"media":p,"script_media":p,"script_mode_word":v[3],"source_mode_word":v[3],"source_selector":v[1],"active":false,"script_named":true,"script_source_pc":int(row.origin_site.start),"script_row_id":row.id,"initial_word":int(st.manager_1FC),"source_pc":int(row.origin_site.start),"owner":source_owner}
 if int(st.manager_20A)!=1:return _receipt(row,loc,"otr_se_manager_denied",{"physical_slot":slot,"buffer_prepared":true})
 # Source mode1 passes true to native play service; the reference adapter
 # represents that sustained request as a Godot looping stream.
 var player=_start(host,ch,p,v[3]==1,Settings.db(int(st.manager_1FC)))
 if player==null:return _bad("otr_audio_se_decode_failed")
 retained_buffers[slot]=player.stream
 lanes[slot]["active"]=true
 var owner_stamp:String=source_owner;var epoch_stamp:String=epoch;var pc=int(row.origin_site.start)
 player.finished.connect(func():
  if source_owner==owner_stamp and epoch==epoch_stamp and lanes.get(slot,{}).get("source_pc")==pc:
   lanes[slot]["active"]=false
   _cancel_fade(ch),CONNECT_ONE_SHOT)
 return _receipt(row,loc,"otr_se_playing",{"physical_slot":slot,"device_mode":v[3],"source_initial_word":int(st.manager_1FC)})
# Explicit actual Config2 source setting application, not an implicit
# observation of a saved option. App F70 changes current live buffer gain;
# the separately sampled manager default stays unchanged.
func apply_current_se_volume(host,e:String,owner:String,settings:Dictionary)->bool:
 var conf=Settings.new()
 if e!=epoch or owner!=source_owner or not conf.configure(settings):return false
 for slot:int in [8,9,11]:
  var player=_owner_player(host,_se(slot))
  if player!=null:player.volume_db=Settings.db(int(settings.App_F70))
 return true
func _wait_live(host,row:Dictionary,loc:Dictionary,provider:Variant,bgm_wait:bool)->Dictionary:
 var ch=BG if bgm_wait else _se(8)
 if bgm_wait and track<0:return _bad("otr_audio_story_track_unbound")
 var initial:=_ctx(provider)
 var preceding:String=initial.get("se_wait_preceding_request","")
 var reference_lane:=not bgm_wait and not preceding.is_empty()
 var expected_media:= ""
 if reference_lane:
  var prior:=program.lookup(preceding)
  if row.source_operand_values!=[null,0.0,1.0] or prior.get("scene")!=row.scene or prior.get("method")!="otr_se_request" \
   or prior.origin_site.start>=row.origin_site.start or prior.source_operand_values.slice(1)!=[null,null,null] \
   or not consumed.has("%s:%s"%[loc.visit_id,preceding]) or lanes.get(8,{}).get("script_row_id")!=preceding:
   return _bad("otr_audio_wait_preceding_device_unbound")
  expected_media=prior.media[0].path
 var max_frames=0
 while true:
  var c=_ctx(provider)
  if not _same_context(c,loc,row) or not c.get("pump_alive") is bool or not c.get("cancel_pressed") is bool:return _bad("otr_audio_wait_context_unbound")
  if not c.pump_alive:return _bad("otr_audio_source_pump_exit")
  if not bgm_wait:
   var native_cancel:=false
   if reference_lane:
    # A normal body wait uses the physically proven one-shot and live
    # Player cancel input. It does not synthesize retail context words.
    if c.get("se_wait_preceding_request")!=preceding or lanes.get(8,{}).get("script_row_id")!=preceding:
     return _bad("otr_audio_wait_preceding_device_changed")
    if _owner_player(host,ch)!=null and host._audio_paths.get(ch)!=expected_media:
     return _bad("otr_audio_wait_preceding_media_changed")
   else:
    if not c.get("ctx_64F2_slot8") is int or not c.get("ctx_755C") is int or not c.get("ctx_4F4") is bool:return _bad("otr_audio_se_wait_source_state_unbound")
    native_cancel=c.ctx_64F2_slot8!=0 or c.ctx_755C!=0 or c.ctx_4F4
   if native_cancel or c.cancel_pressed:
    _stop(host,ch)
    if lanes.has(8):lanes[8].active=false
    return _receipt(row,loc,"otr_se_wait_cancelled",{"physical_slot":8,"preceding_request":preceding})
  elif c.cancel_pressed:
   # Proven original skip stops saved number zero only; otherwise settle
   # the current fade endpoint without guessing a new track.
   if track==0:_stop(host,BG);_stop(host,OUT)
   else:
    _stop(host,OUT);_cancel_fade(BG)
    var p=_owner_player(host,BG)
    if p!=null:p.volume_db=float(bgm.get("volume_db",p.volume_db))
   return _receipt(row,loc,"otr_bgm_wait_skipped",{"track":track})
  var busy=(fades.has(BG) or fades.has(OUT)) if bgm_wait else (_owner_player(host,ch)!=null and _owner_player(host,ch).playing)
  if not busy:
   if not bgm_wait and lanes.has(8):lanes[8].active=false
   return _receipt(row,loc,"otr_bgm_wait_complete" if bgm_wait else "otr_se_wait_complete",
    {"physical_slot":8,"preceding_request":preceding} if not bgm_wait else {"track":track})
  await host.get_tree().process_frame
  max_frames+=1
  if max_frames>100000:return _bad("otr_audio_wait_safety_bound")
 return _bad("otr_audio_wait_unreachable")
func run(host,location:Dictionary,id:String,provider:Variant)->Dictionary:
 var row=program.lookup(id)
 if row.is_empty() or not _valid_loc(location,row):return _bad("otr_audio_site_or_owner_unbound")
 var c=_ctx(provider)
 if not _same_context(c,location,row):return _bad("otr_audio_actual_source_context_unbound")
 var once="%s:%s"%[location.visit_id,id]
 if consumed.has(once):return _bad("otr_audio_duplicate_source_site")
 var v:Array=row.source_operand_values
 var r:Dictionary
 match row.method:
  "otr_bgm_request":r=_request_bgm(host,row,location,c)
  "otr_se_request":r=_request_se(host,row,location,c)
  "otr_bgm_fade_wait":r=await _wait_live(host,row,location,provider,true)
  "otr_se_wait":r=await _wait_live(host,row,location,provider,false)
  "otr_se_clear_active":
   var slot=_slot(v[0]);var ch=_se(slot)
   if _foreign(host,ch):return _bad("otr_audio_foreign_se_slot")
   _stop(host,ch)
   if lanes.has(slot):lanes[slot].active=false;lanes[slot].script_named=false
   r=_receipt(row,location,"otr_se_cleared_buffer_retained",{"physical_slot":slot})
  "otr_se_fade_stop":
   var ch=_se(11)
   if _foreign(host,ch):return _bad("otr_audio_foreign_se_slot")
   var duration:int=1000 if v[0]==null or v[0]==0 else int(v[0])
   var initial:float=Settings.db(int(lanes.get(11,{}).get("initial_word",c.settings.manager_1FC)))
   _fade(host,ch,duration,-100.0,true,initial)
   if _owner_player(host,ch)==null and lanes.has(11):lanes[11].active=false
   r=_receipt(row,location,"otr_se_fade_stop_registered",{"physical_slot":11,"duration_ms":duration})
  _:return _bad("otr_audio_method_unbound")
 if r.get("ok")==true:consumed[once]=true
 return r
func clear(host)->void:
 for ch:String in [BG,OUT,_se(8),_se(9),_se(11)]:_stop(host,ch)
 fades.clear();lanes.clear();retained_buffers.clear();consumed.clear();bgm.clear();last_receipts.clear();epoch="";source_owner="";track=-1;serial+=1
func snapshot(host:Variant=null)->Dictionary:
 # Logical original cache and story requested number, not a native device
 # playback offset claim. Native save replay remains a separately gated path.
 var saved:Dictionary={"schema":"otr-source-audio-reference-state/1","source_owner":source_owner,"epoch":epoch,
  "track":track,"bgm":bgm.duplicate(true),"lanes":lanes.duplicate(true),"grade":"logical_reference_state_not_native_save_replay"}
 if host!=null:
  saved["live_fades"]=fades.duplicate(true)
  var outgoing:=_owner_player(host,OUT)
  if outgoing!=null:saved["outgoing_successor"]=outgoing.get_meta("otr_outgoing_successor","")
 return saved

const MID_20A_BGM := "otr-source:s03c_20a.tob:12321"
const MID_20A_SE := "otr-source:s03c_20a.tob:"

func save_20a_bgm_fade() -> int:
 var fade: Dictionary = fades.get(BG,{})
 return maxi(0,ceili(float(fade.get("duration_ms",0))-float(fade.get("elapsed_ms",0))))

func _20a_saved_sound(host, sound: Variant, pin: Dictionary, loop: bool) -> bool:
 if not sound is Dictionary or sound.get("path")!=pin.get("path") or not sound.get("loop") is bool or sound.loop!=loop:
  return false
 var pos: Variant = sound.get("position")
 var vol: Variant = sound.get("volume_db")
 if not (pos is int or pos is float) or not (vol is int or vol is float):
  return false
 if not is_finite(float(pos)) or not is_finite(float(vol)) or pos<0 or vol< -100.0 or vol>0.0:
  return false
 var stream:=_stream(host,pin)
 return stream!=null and pos<stream.get_length()

func can_resume_20a(host, value: Dictionary, checkpoint: Dictionary, remaining: int) -> bool:
 var saved: Variant = value.get("otr_source_audio_cache")
 if not saved is Dictionary or saved.get("schema")!="otr-source-audio-reference-state/1":
  return false
 if saved.get("epoch")!=checkpoint.epoch or saved.get("source_owner")!=checkpoint.source_owner or saved.get("track")!=32:
  return false
 var music: Variant = saved.get("bgm")
 var channels: Dictionary = value.sounds
 if channels.has(OUT) or not music is Dictionary or music.get("track")!=32 or music.get("owner")!=checkpoint.source_owner or music.get("source_row_id")!=MID_20A_BGM:
  return false
 var src: Dictionary = program.lookup(MID_20A_BGM)
 if src.is_empty() or src.media.size()!=2:
  return false
 var phase: String = music.get("phase","")
 if phase=="configuration_denied":
  if channels.has(BG) or remaining!=0:return false
 elif phase in ["intro","loop"]:
  var vol: Variant = music.get("volume_db")
  if not (vol is int or vol is float) or not is_finite(float(vol)) or vol< -100.0 or vol>0.0:
   return false
  if music.get("intro_media")!=src.media[0] or music.get("loop_media")!=src.media[1]:
   return false
  if not _20a_saved_sound(host,channels.get(BG),src.media[1 if phase=="loop" else 0],phase=="loop"):
   return false
 else:
  return false
 var se: Variant = saved.get("lanes")
 if not se is Dictionary or se.size()>1:
  return false
 var slot := _se(8)
 var pc: int = 15858 if checkpoint.commits.has("otr-visual-20a-se:15858") else 15158 if checkpoint.commits.has("otr-visual-20a-se:15158") else -1
 if pc<0:
  # Before the first art-page cue, the earlier one-shot may have finished
  # while its buffer is still cached. It must never restart on resume.
  for channel in channels:
   if str(channel).begins_with("otr:se:"):return false
  if se.is_empty():return true
  var prior: Variant = se.get(8)
  if not prior is Dictionary or prior.get("active",false)!=false or (prior.has("media") and not prior.has("active")):
   return false
  if prior.get("script_mode_word")!=null or prior.get("source_mode_word")!=null:
   return false
  pc=8197
 var source: Dictionary = program.lookup(MID_20A_SE+str(pc))
 var lane: Variant = se.get(8)
 if source.is_empty() or not lane is Dictionary or lane.get("owner")!=checkpoint.source_owner:
  return false
 if lane.get("script_named")!=true or lane.get("script_source_pc")!=pc or lane.get("script_row_id")!=source.id or lane.get("script_media")!=source.media[0]:
  return false
 if lane.has("media") and (lane.media!=source.media[0] or lane.get("source_pc")!=pc or lane.get("source_selector")!=null):
  return false
 if not channels.has(slot):
  return true # Completed or device-disabled. Never issue a new SE.
 return lane.get("active")==true and lane.has("media") and _20a_saved_sound(host,channels[slot],source.media[0],false)

func resume_20a(host, value: Dictionary, checkpoint: Dictionary, visit: Dictionary, remaining: int) -> bool:
 if not can_resume_20a(host,value,checkpoint,remaining) or not bind_owner(visit.epoch,visit.source_owner):
  return false
 var saved: Dictionary = value.otr_source_audio_cache
 var sounds: Dictionary = value.sounds
 track=32
 serial+=1
 var stamp:=serial
 bgm=saved.bgm.merged({"serial":stamp,"owner":source_owner},true)
 lanes=saved.lanes.duplicate(true)
 if sounds.has(BG) and not host._muted:
  var sound: Dictionary=sounds[BG]
  var intro: bool=bgm.phase=="intro"
  var player:=_start(host,BG,bgm.intro_media if intro else bgm.loop_media,sound.loop,sound.volume_db,sound.position)
  if player==null:return false
  if intro:player.finished.connect(func():_bgm_finished(host,player,stamp),CONNECT_ONE_SHOT)
  if remaining>0:_fade(host,BG,remaining,bgm.volume_db,false,bgm.volume_db)
 elif sounds.has(BG):
  bgm.phase="configuration_denied"
 if lanes.has(8):
  var lane: Dictionary=lanes[8]
  lane.active=false
  if lane.has("media"):
   var stream:=_stream(host,lane.media)
   if stream==null:return false
   retained_buffers[8]=stream
  var slot:=_se(8)
  if sounds.has(slot) and not host._muted:
   var sound: Dictionary=sounds[slot]
   var player:=_start(host,slot,lane.media,sound.loop,sound.volume_db,sound.position)
   if player==null:return false
   lane.active=true
   player.finished.connect(func():
    if epoch==visit.epoch and source_owner==visit.source_owner and lanes.get(8,{}).get("source_pc")==lane.source_pc:
     lanes[8].active=false,CONNECT_ONE_SHOT)
 return true


## Read the saved script cache exactly; no saved Godot playback offset is
## interpreted as original device seek. Original native save-mode and
## fade operands must be supplied by an actual source-control owner.
func restore_source_cache(host,saved:Dictionary,context:Dictionary)->Dictionary:
 if not epoch.is_empty() or not source_owner.is_empty():return _bad("otr_audio_restore_requires_retired_prior_owner")
 if saved.get("schema")!="otr-source-audio-reference-state/1" or context.get("schema")!="otr-source-audio-restore-context/1" or context.get("old_epoch")!=saved.get("epoch") or context.get("old_source_owner")!=saved.get("source_owner") or not saved.get("source_owner") is String or saved.source_owner.is_empty():return _bad("otr_audio_restore_owner_unbound")
 if not context.get("epoch") is String or context.epoch.is_empty() or not context.get("source_owner") is String or context.source_owner.is_empty() or context.epoch==saved.epoch or not context.get("source_save_mode") in [0,1]:return _bad("otr_audio_restore_mode_unbound")
 var cfg=Settings.new()
 if not context.get("settings") is Dictionary or not cfg.configure(context.settings):return _bad("otr_audio_restore_settings_unbound")
 var st:Dictionary=cfg.settings;var mode:int=int(context.source_save_mode)
 if not Settings._word(saved.get("track"),0,65535) or context.get("source_story_track")!=saved.track or not saved.get("bgm") is Dictionary or not saved.get("lanes") is Dictionary:return _bad("otr_audio_restore_story_track_unbound")
 var track_row=program.lookup(str(saved.bgm.get("source_row_id","")))
 if track_row.get("method")!="otr_bgm_request" or int(track_row.source_operand_values[0])!=int(saved.track):return _bad("otr_audio_restore_bgm_pin_invalid")
 var fade:int=0
 if mode==0:
  if not context.get("source_bgm_restore_fade_ms") in [0,1000,2000]:return _bad("otr_audio_restore_fade_unbound")
  fade=int(context.source_bgm_restore_fade_ms)
  if saved.track>0 and int(st.bgm_enabled)==1 and not host._muted:
   for m:Dictionary in track_row.media:
    if not _decode(host,m):return _bad("otr_audio_restore_bgm_media_unbound")
 var named:Dictionary={}
 for k:Variant in saved.lanes:
  var slot:int=int(k)
  if slot not in [8,9,11] or named.has(slot) or not saved.lanes[k] is Dictionary:return _bad("otr_audio_restore_slot_invalid")
  var lane:Dictionary=saved.lanes[k]
  if not lane.get("script_named") is bool:return _bad("otr_audio_restore_script_cache_invalid")
  if not lane.script_named:continue
  var r=program.lookup(str(lane.get("script_row_id","")))
  if r.get("method")!="otr_se_request" or _slot(r.source_operand_values[1])!=slot or lane.get("script_media")!=r.media[0] or lane.get("script_mode_word")!=r.source_operand_values[3]:return _bad("otr_audio_restore_source_pin_invalid")
  if int(st.App_F63)==1 and not host._muted and not _decode(host,r.media[0]):return _bad("otr_audio_restore_se_media_unbound")
  named[slot]=r
 for ch:String in [BG,OUT,_se(8),_se(9),_se(11)]:
  if host._audio.has(ch):return _bad("otr_audio_restore_foreign_current_device")
 if not bind_owner(context.epoch,context.source_owner):return _bad("otr_audio_restore_owner_unbound")
 track=int(saved.track)
 var replies:Array=[]
 # Mode1 is original no BGM submission. In a reference load following
 # explicit retirement, we do not invent the old physical BGM pointer.
 bgm={"track":track,"owner":source_owner,"source_row_id":track_row.id,"phase":"restore_mode1_no_request" if mode==1 else "stopped"}
 if mode==0 and track>0 and int(st.bgm_enabled)==1 and not host._muted:
  serial+=1;var stamp=serial;var intro:Dictionary=track_row.media[0];var split:bool=track_row.media.size()==2;var vol:float=Settings.db(int(st.bgm_word))
  var player=_start(host,BG,intro,not split,vol if fade==0 else -100.0)
  if player==null:
   clear(host);return _bad("otr_audio_restore_bgm_decode_failed")
  bgm.merge({"serial":stamp,"phase":"intro" if split else "loop","intro_media":intro,"loop_media":track_row.media[1] if split else intro,"volume_db":vol},true)
  if split:player.finished.connect(func():_bgm_finished(host,player,stamp),CONNECT_ONE_SHOT)
  if fade>0:_fade(host,BG,fade,vol,false,vol)
 replies.append({"track":track,"source_save_mode":mode,"status":bgm.phase})
 for slot:int in [8,9,11]:
  if not named.has(slot):continue # empty source cache does not re-request
  var r:Dictionary=named[slot];var media:Dictionary=r.media[0];var v:Array=r.source_operand_values
  var lane={"script_media":media,"script_named":true,"script_mode_word":v[3],"script_source_pc":int(r.origin_site.start),"script_row_id":r.id,"owner":source_owner,"active":false}
  if int(st.App_F63)!=1 or host._muted:
   lanes[slot]=lane;replies.append({"slot":slot,"status":"app_denied_cache_only"});continue
  var decoded:AudioStream=_stream(host,media)
  if decoded==null:
   clear(host);return _bad("otr_audio_restore_se_decode_failed")
  retained_buffers[slot]=decoded
  lane.merge({"media":media,"source_mode_word":v[3],"source_selector":v[1],"source_pc":int(r.origin_site.start),"initial_word":int(st.manager_1FC)},true);lanes[slot]=lane
  if int(st.manager_20A)==0:
   replies.append({"slot":slot,"status":"manager_denied_buffer_prepared"});continue
  var player=_start(host,_se(slot),media,v[3]==1,Settings.db(int(st.manager_1FC)))
  if player==null:
   clear(host);return _bad("otr_audio_restore_se_play_failed")
  retained_buffers[slot]=player.stream;lanes[slot].active=true
  var owner_stamp:String=source_owner;var epoch_stamp:String=epoch;var pc=int(r.origin_site.start)
  player.finished.connect(func():
   if source_owner==owner_stamp and epoch==epoch_stamp and lanes.get(slot,{}).get("source_pc")==pc:
    lanes[slot]["active"]=false;_cancel_fade(_se(slot)),CONNECT_ONE_SHOT)
  replies.append({"slot":slot,"status":"source_named_cache_re_requested","source_mode_word":v[3]})
 return {"ok":true,"status":"otr_audio_reference_cache_restored","source_save_mode":mode,"source_owner":source_owner,"epoch":epoch,"receipts":replies,"fidelity":"source_named_cache_reference_re_request_not_native_physical_resume"}
