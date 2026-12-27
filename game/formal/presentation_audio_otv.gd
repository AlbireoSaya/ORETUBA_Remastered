extends RefCounted
const FastData := preload("res://fast/data.gd")

const PcmPreflight := preload("res://formal/otv_pcm_preflight.gd")
## OTV original AWB BGM two owned lanes. Source frame counts/loop fields retained.
## Native device mixing curves unavailable; linear gain tween is approved approximation.
const L4="otv:bgm:4"
const L5="otv:bgm:5"
const FLOOR_GAIN=0.0001
const OWNER_META="otv_bgm_descriptor"
const FADE_META="otv_bgm_fade"
const LOGICAL_META="otv_bgm_current"
static func media_check(host,descriptor:Dictionary)->bool:
 return PcmPreflight.matches(host._catalog, str(descriptor.get("file", "")), descriptor, int(descriptor.get("frames", 0))) \
  or _validated_wave(host,descriptor)!=null
static func _validated_wave(host,t:Dictionary)->AudioStreamWAV:
 if host._catalog==null:return null
 var path:String=host._catalog.physical_path(t.get("file",""))
 var record:=FastData.wave_info(path)
 if not record.is_empty():
  if int(record[0])!=int(t.get("bytes",-1)) or path.get_file().get_basename()!=t.get("sha256"):return null
 else:
  if path.is_empty() or not FileAccess.file_exists(path):return null
  if FileAccess.get_size(path)!=int(t.get("bytes",-1)) or FileAccess.get_sha256(path)!=t.get("sha256"):return null
 var wave:AudioStreamWAV
 if record.is_empty():
  # A legacy resource may be shared and needs a private loop descriptor.
  var stream:AudioStream=host._catalog.audio(t.file)
  if not stream is AudioStreamWAV:return null
  wave=stream.duplicate()
 else:
  # Each enrolled packet is authenticated and creates a one-use stream.
  wave=host._take_otv_song(path,record) if host.has_method("_take_otv_song") else FastData.wave(path)
 if wave==null:return null
 if wave.stereo!=(t.channels==2) or wave.mix_rate!=int(t.sample_rate) or wave.format!=AudioStreamWAV.FORMAT_16_BITS:return null
 if record.is_empty():
  if wave.data.size()!=int(t.frames)*int(t.channels)*2:return null
 elif int(record[6])!=int(t.frames) or roundi(wave.get_length()*wave.mix_rate)!=int(t.frames):return null
 wave.loop_mode=AudioStreamWAV.LOOP_FORWARD if t.loop_enabled else AudioStreamWAV.LOOP_DISABLED
 if t.loop_enabled:
  # Source raw AWB last included sample stays untouched in descriptor.
  # Godot PCM wrap boundary is an exclusive frame index.
  wave.loop_begin=int(t.source_loop_start)
  wave.loop_end=int(t.source_loop_end_inclusive)+1
 return wave
static func run(host,plan,location:Dictionary,action:Dictionary)->Dictionary:
 var pin:Dictionary=plan.resolve(location,action)
 if pin.is_empty():return {"ok":false,"status":"otv_bgm_source_pin_mismatch"}
 var args:Dictionary=pin.args;var site:int=pin.site
 if args.operation=="stop":
  host.set_meta(LOGICAL_META,-1)
  for lane:String in [L4,L5]:
   if int(args.div)==0:host._stop_sound(lane)
   elif _active(host,lane):_fade(host,lane,float(args.fade_ms)/1000.0)
  return _ok("stopped" if int(args.div)==0 else "stop_submitted",site,{"div":int(args.div),"logical_cue":-1})
 if host._muted:
  host.set_meta(LOGICAL_META,int(args.cue))
  return _ok("muted",site,{"cue":int(args.cue),"logical_cue":int(args.cue)})
 var wave:=_validated_wave(host,pin.track)
 if wave==null:return {"ok":false,"status":"otv_bgm_exact_wave_unavailable","site":site}
 # Source chooses incoming lane from current lane-4 player state, not static cue.
 var incoming:=L5 if _active(host,L4) else L4
 var outgoing:=L4 if incoming==L5 else L5
 if _active(host,outgoing):
  if not _fading(host,outgoing):
   if int(args.div)==0:host._stop_sound(outgoing)
   else:_fade(host,outgoing,float(args.fade_ms)/1000.0)
 # Re-request restarts incoming from 0 even when logical cue unchanged.
 host._stop_sound(incoming)
 var p:=_start(host,incoming,pin.track,wave,0.0,0.0)
 if p==null:return {"ok":false,"status":"otv_bgm_player_unavailable","site":site}
 host.set_meta(LOGICAL_META,int(args.cue))
 return _ok("playing",site,{"cue":int(args.cue),"logical_cue":int(args.cue),"incoming_slot":4 if incoming==L4 else 5,"outgoing_slot":4 if outgoing==L4 else 5,"div":int(args.div),"fade_ms":int(args.fade_ms),"source_loop_start":pin.track.source_loop_start,"source_loop_end_inclusive":pin.track.source_loop_end_inclusive,"target_wrap_end_exclusive":wave.loop_end,"new_playback_start":0.0})
static func _active(host,lane:String)->bool:
 var p:AudioStreamPlayer=host._audio.get(lane)
 return is_instance_valid(p) and (p.playing or p.has_meta("play_on_resume"))
static func _fading(host,lane:String)->bool:
 var t:Tween=host._sound_fades.get(lane)
 return t!=null and t.is_valid()
static func _start(host,lane:String,descriptor:Dictionary,wave:AudioStreamWAV,offset:float,db:float)->AudioStreamPlayer:
 if host._muted or wave==null:return null
 var p:=AudioStreamPlayer.new()
 if not Engine.has_meta(&"wingless_movie_recording"):p.bus="FormalMusic"
 p.stream=wave;p.volume_db=db
 p.set_meta(OWNER_META,descriptor.duplicate(true));p.set_meta("loop",descriptor.loop_enabled)
 p.set_meta("start_frame",Engine.get_process_frames());p.set_meta("start_offset",offset)
 host.add_child(p);host._audio[lane]=p;host._audio_paths[lane]=descriptor.file
 if host._audio_suspended:
  p.set_meta("play_on_resume",offset)
  host._parked_sounds[lane]={"path":descriptor.file,"position":offset,"loop":descriptor.loop_enabled,"volume_db":db,OWNER_META:descriptor.duplicate(true)}
 else:p.play(offset)
 if not descriptor.loop_enabled:p.finished.connect(Callable(host,"_retire_sound").bind(lane,p),CONNECT_ONE_SHOT)
 return p
static func _fade(host,lane:String,duration:float)->void:
 if _fading(host,lane):return
 var p:AudioStreamPlayer=host._audio.get(lane)
 if not is_instance_valid(p):return
 if duration<=0.0:host._stop_sound(lane);return
 var tween:=p.create_tween()
 host._sound_fades[lane]=tween
 p.set_meta(FADE_META,{"duration":duration})
 tween.tween_method(_gain.bind(p),db_to_linear(p.volume_db),0.0,duration)
 tween.tween_callback(_retire_fade.bind(host,lane,p))
 if host._audio_suspended:tween.pause()
static func _gain(v:float,p:AudioStreamPlayer)->void:
 if is_instance_valid(p):p.volume_db=linear_to_db(maxf(v,FLOOR_GAIN))
static func _retire_fade(host,lane:String,p:AudioStreamPlayer)->void:
 if host._audio.get(lane)!=p:return
 host._sound_fades.erase(lane)
 if is_instance_valid(p):p.remove_meta(FADE_META)
 host._stop_sound(lane)
static func snapshot_fields(p:AudioStreamPlayer,tween:Tween)->Dictionary:
 if not is_instance_valid(p) or not p.has_meta(OWNER_META):return {}
 var result:Dictionary={OWNER_META:p.get_meta(OWNER_META).duplicate(true)}
 if p.has_meta(FADE_META) and tween!=null and tween.is_valid():
  result[FADE_META]={"duration":maxf(0.0,float(p.get_meta(FADE_META).duration)-tween.get_total_elapsed_time())}
 return result
static func restore_lane(host,plan,lane:String,sound:Dictionary)->bool:
 # Legacy restore has no source lane authority; only typed, verified descriptors.
 if lane not in [L4,L5] or not sound.get(OWNER_META) is Dictionary or host._muted:return false
 var descriptor:Dictionary=sound[OWNER_META]
 var key:=str(int(descriptor.get("cue",-1)))
 if not plan.tracks.has(key) or plan.tracks[key]!=descriptor or sound.get("path")!=descriptor.file or sound.get("loop")!=descriptor.loop_enabled:return false
 var pos:Variant=sound.get("position");var db:Variant=sound.get("volume_db")
 if not (pos is int or pos is float) or not is_finite(float(pos)) or pos<0 or pos>float(descriptor.frames)/float(descriptor.sample_rate) or not (db is int or db is float) or not is_finite(float(db)):return false
 var wave:=_validated_wave(host,descriptor)
 if wave==null:return false
 host._stop_sound(lane)
 var p:=_start(host,lane,descriptor,wave,float(pos),float(db))
 if p==null:return false
 if sound.has(FADE_META):
  var fade:Variant=sound[FADE_META]
  if not fade is Dictionary or not (fade.get("duration") is int or fade.get("duration") is float) or not is_finite(float(fade.duration)) or fade.duration<0.0:
   host._stop_sound(lane);return false
  _fade(host,lane,float(fade.duration))
 return true
static func logical_current(host)->int:return int(host.get_meta(LOGICAL_META,-1))
static func clear(host)->void:
 host._stop_sound(L4);host._stop_sound(L5)
 host.set_meta(LOGICAL_META,-1)
static func _ok(status:String,site:int,extra:Dictionary)->Dictionary:
 return {"ok":true,"status":"otv_bgm_"+status,"site":site,"grade":"source_ownership_loop_timing_exact_target_gain_approximate"}.merged(extra)
