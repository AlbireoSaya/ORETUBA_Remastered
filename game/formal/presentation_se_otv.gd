extends RefCounted
const FastData := preload("res://fast/data.gd")

const PcmPreflight := preload("res://formal/otv_pcm_preflight.gd")
## Exact source task positions, two SE lane owners, real WAV playback.
## Original CRI timing/native mix not device-proven; target linear gain approximate.
const L6="otv:se:6"
const L7="otv:se:7"
const OWNER="otv_se_descriptor"
const IDENTITIES="otv_se_identities"
const FADE="otv_se_fade"
static func media_check(host,t:Dictionary)->bool:
 return PcmPreflight.matches(host._catalog, str(t.get("path", "")), t, int(t.get("effective_frames", 0))) \
  or _wave(host,t)!=null
static func _wave(host,t:Dictionary)->AudioStreamWAV:
 if host._catalog==null:return null
 var path:String=host._catalog.physical_path(t.path)
 var record:=FastData.wave_info(path)
 if not record.is_empty():
  if int(record[0])!=int(t.get("bytes",-1)) or path.get_file().get_basename()!=t.get("sha256"):return null
 else:
  if path.is_empty() or not FileAccess.file_exists(path) or FileAccess.get_sha256(path)!=t.sha256:return null
  var f:=FileAccess.open(path,FileAccess.READ)
  if f==null or f.get_length()!=int(t.bytes):return null
 var wave:AudioStreamWAV
 if record.is_empty():
  # A legacy resource may be shared and needs a private loop descriptor.
  var stream:AudioStream=host._catalog.audio(t.path)
  if not stream is AudioStreamWAV:return null
  wave=stream.duplicate()
 else:
  # Each enrolled packet is authenticated and creates a one-use stream.
  wave=FastData.wave(path)
 if wave==null:return null
 # Current exact selected WAV already stores effective trimmed sample frame count.
 # Godot decoder may reduce higher bit depth to supported PCM16; retain source hash and metadata.
 if wave.stereo!=(t.channels==2) or wave.mix_rate!=int(t.sample_rate) or wave.format!=AudioStreamWAV.FORMAT_16_BITS:return null
 if record.is_empty():
  if wave.data.size()!=int(t.effective_frames)*int(t.channels)*2:return null
 elif int(record[6])!=int(t.effective_frames) or roundi(wave.get_length()*wave.mix_rate)!=int(t.effective_frames):return null
 wave.loop_mode=AudioStreamWAV.LOOP_FORWARD if t.loop_enabled else AudioStreamWAV.LOOP_DISABLED
 if t.loop_enabled:
  wave.loop_begin=int(t.source_loop_start);wave.loop_end=int(t.source_loop_end_inclusive)+1
 return wave
static func run(host,plan,location:Dictionary,action:Dictionary)->Dictionary:
 var pin:Dictionary=plan.resolve(location,action)
 if pin.is_empty():return {"ok":false,"status":"otv_se_source_pin_mismatch"}
 var args:Dictionary=pin.args;var site:int=pin.site
 var ids:Dictionary=_identities(host)
 if args.operation=="stop":
  var matched:Array=[]
  for lane:String in [L6,L7]:
   if int(args.cue)!=-1 and ids.get(lane,-1)!=args.cue:continue
   if ids.has(lane) or host._audio.has(lane):matched.append(6 if lane==L6 else 7)
   if _active(host,lane) and args.div>0:_fade(host,lane,float(args.fade_ms)/1000.0,0.0,true)
   else:host._stop_sound(lane)
   ids.erase(lane)
  host.set_meta(IDENTITIES,ids)
  return _ok("stop_submitted",site,{"selector":int(args.cue),"matched_slots":matched,"div":int(args.div),"fade_ms":int(args.fade_ms)})
 if host._muted:return _ok("muted",site,{"cue":int(args.cue)})
 var wave:=_wave(host,pin.track)
 if wave==null:return {"ok":false,"status":"otv_se_exact_wave_unavailable","site":site}
 var lane:=L7 if _active(host,L6) else L6
 host._stop_sound(lane)
 var p:=_start(host,lane,pin.track,wave,0.0,linear_to_db(0.0001) if int(args.div)>0 else 0.0)
 if p==null:return {"ok":false,"status":"otv_se_player_unavailable","site":site}
 ids[lane]=int(args.cue);host.set_meta(IDENTITIES,ids)
 if int(args.div)>0:_fade(host,lane,float(args.fade_ms)/1000.0,1.0,false)
 var result:Dictionary={"cue":int(args.cue),"audio_slot":6 if lane==L6 else 7,"source_wait":int(args.wait),"source_div":int(args.div),"fade_ms":int(args.fade_ms),"source_effective_frames":pin.track.effective_frames,"source_loop_start":pin.track.source_loop_start,"source_loop_end_inclusive":pin.track.source_loop_end_inclusive,"target_wrap_end_exclusive":wave.loop_end}
 if args.wait==1:
  if pin.track.loop_enabled:return {"ok":false,"status":"otv_se_unproved_loop_wait","site":site}
  var gen:int=host._generation
  while gen==host._generation and host._audio.get(lane)==p and _active(host,lane):
   await host.get_tree().process_frame
  if gen!=host._generation:return {"ok":false,"status":"otv_se_wait_superseded","site":site}
  # Natural completion retains logical cue identity, as observed in original.
  return _ok("complete",site,result)
 return _ok("playing",site,result)
static func _identities(host)->Dictionary:return host.get_meta(IDENTITIES,{}).duplicate(true)
static func _active(host,lane:String)->bool:
 var p:AudioStreamPlayer=host._audio.get(lane)
 return is_instance_valid(p) and (p.playing or p.has_meta("play_on_resume"))
static func _start(host,lane:String,t:Dictionary,w:AudioStreamWAV,offset:float,db:float)->AudioStreamPlayer:
 if host._muted or w==null:return null
 var p:=AudioStreamPlayer.new();p.stream=w;p.volume_db=db
 if not Engine.has_meta(&"wingless_movie_recording"):p.bus="FormalEffect"
 p.set_meta(OWNER,t.duplicate(true));p.set_meta("loop",t.loop_enabled);p.set_meta("start_frame",Engine.get_process_frames());p.set_meta("start_offset",offset)
 host.add_child(p);host._audio[lane]=p;host._audio_paths[lane]=t.path
 if host._audio_suspended:
  p.set_meta("play_on_resume",offset);host._parked_sounds[lane]={"path":t.path,"position":offset,"loop":t.loop_enabled,"volume_db":db,OWNER:t.duplicate(true)}
 else:p.play(offset)
 if not t.loop_enabled:p.finished.connect(Callable(host,"_retire_sound").bind(lane,p),CONNECT_ONE_SHOT)
 return p
static func _fade(host,lane:String,duration:float,target:float,retire:bool)->void:
 var p:AudioStreamPlayer=host._audio.get(lane)
 if not is_instance_valid(p):return
 var old:Tween=host._sound_fades.get(lane)
 if old!=null and old.is_valid():old.kill()
 host._sound_fades.erase(lane);p.remove_meta(FADE)
 if duration<=0.0:
  if retire:host._stop_sound(lane)
  else:p.volume_db=linear_to_db(maxf(target,0.0001))
  return
 var tween:=p.create_tween();host._sound_fades[lane]=tween;p.set_meta(FADE,{"duration":duration,"target":target,"retire":retire})
 tween.tween_method(_gain.bind(p),db_to_linear(p.volume_db),target,duration)
 tween.tween_callback(_fade_done.bind(host,lane,p,retire))
 if host._audio_suspended:tween.pause()
static func _gain(g:float,p:AudioStreamPlayer)->void:
 if is_instance_valid(p):p.volume_db=linear_to_db(maxf(g,0.0001))
static func _fade_done(host,lane:String,p:AudioStreamPlayer,retire:bool)->void:
 if host._audio.get(lane)!=p:return
 host._sound_fades.erase(lane);p.remove_meta(FADE)
 if retire:host._stop_sound(lane)
static func snapshot_fields(p:AudioStreamPlayer,t:Tween)->Dictionary:
 if not is_instance_valid(p) or not p.has_meta(OWNER):return {}
 var d:Dictionary={OWNER:p.get_meta(OWNER).duplicate(true)}
 if p.has_meta(FADE) and t!=null and t.is_valid():
  var f:Dictionary=p.get_meta(FADE).duplicate(true);f.duration=maxf(0.0,float(f.duration)-t.get_total_elapsed_time());d[FADE]=f
 return d
static func restore_lane(host,plan,lane:String,sound:Dictionary,identity:Variant)->bool:
 if lane not in [L6,L7] or host._muted or not sound.get(OWNER) is Dictionary:return false
 var d:Dictionary=sound[OWNER];var key:=str(int(d.get("cue",-1)))
 if not plan.tracks.has(key) or plan.tracks[key]!=d or sound.get("path")!=d.path or sound.get("loop")!=d.loop_enabled or (identity!=null and identity!=d.cue):return false
 var pos:Variant=sound.get("position");var db:Variant=sound.get("volume_db")
 if not (pos is int or pos is float) or not is_finite(float(pos)) or pos<0 or pos>float(d.effective_frames)/float(d.sample_rate) or not (db is int or db is float) or not is_finite(float(db)):return false
 var w:=_wave(host,d)
 if w==null:return false
 var ids:Dictionary=_identities(host)
 host._stop_sound(lane);var p:=_start(host,lane,d,w,float(pos),float(db))
 if p==null:return false
 if identity!=null:ids[lane]=int(identity)
 host.set_meta(IDENTITIES,ids)
 if sound.has(FADE):
  var f:Variant=sound[FADE]
  if not f is Dictionary or not (f.get("duration") is int or f.get("duration") is float) or not is_finite(float(f.duration)) or f.duration<0.0 or f.get("target") not in [0.0,1.0] or not f.get("retire") is bool:
   host._stop_sound(lane);ids.erase(lane);host.set_meta(IDENTITIES,ids);return false
  _fade(host,lane,float(f.duration),float(f.target),f.retire)
 return true
static func clear(host)->void:
 for l:String in [L6,L7]:host._stop_sound(l)
 host.set_meta(IDENTITIES,{})
static func _ok(status:String,site:int,meta:Dictionary)->Dictionary:return {"ok":true,"status":"otv_se_"+status,"site":site,"grade":"source_slot_wait_loop_timing_preserved_target_device_gain_approximate"}.merged(meta)

## Reference donor service already owns its actual SE600 in legacy slot6.
## Transfer the *same* player within Presentation without replay; no native
## cross-namespace token claim. Admission caller must prove live donor receipt.
static func adopt_reference_donor(host,plan,admit:Dictionary)->bool:
 if admit.get("exact_donor_ack")!=true or admit.get("source")!="OTV" or admit.get("scene")!="M01_01" or host._audio.has(L6) or host._audio.has(L7) or not plan.tracks.has("600"):return false
 var old_lane:="se:6";var p:AudioStreamPlayer=host._audio.get(old_lane)
 var t:Dictionary=plan.tracks["600"]
 if not is_instance_valid(p) or host._audio_paths.get(old_lane)!=t.path or host._sound_fades.has(old_lane) or not _active(host,old_lane):return false
 if _wave(host,t)==null:return false
 var old_finished:=Callable(host,"_retire_sound").bind(old_lane,p)
 if p.finished.is_connected(old_finished):p.finished.disconnect(old_finished)
 p.finished.connect(Callable(host,"_retire_sound").bind(L6,p),CONNECT_ONE_SHOT)
 host._audio[L6]=p;host._audio_paths[L6]=host._audio_paths[old_lane]
 host._audio.erase(old_lane);host._audio_paths.erase(old_lane)
 p.set_meta(OWNER,t.duplicate(true))
 if host._parked_sounds.has(old_lane):
  host._parked_sounds[L6]=host._parked_sounds[old_lane];host._parked_sounds.erase(old_lane)
 var ids:Dictionary=_identities(host);ids[L6]=600;host.set_meta(IDENTITIES,ids)
 return true
