extends RefCounted
const FastSound := preload("res://fast/sound.gd")
## Bounded OT source SE wrappers, not generic voice/BGM controls.
## Fresh source context must be supplied by the session/host; never infer
## configuration from static cue data. Source-native guard and loaded buffers
## are distinct from the physical AudioStreamPlayer.
const ACTION := "audio.ot_source_se"
const STATE_META := "_ot_se_state"
const FLOOR_GAIN := 0.0001
const HELPER := {
	"one_shot":130904, "one_shot_stop":132560,
	"loop_start":132872, "loop_fade_in":133232, "loop_fade_out":133540,
	"loop_stop":133708, "one_shot_wait":134288,
}
const STREAM_REFERENCE_GRADE := "godot_ogg_stream_decoder_reference_not_native_H666_ring"
const STREAM_REFERENCE_PINS := {"s01_04a.sob:6460":{"use_id":6319,"asset_key":"OT:SE.LPK/se911.ogg","sha256":"693a6e3ee056ea1551abd821ce570ea60eb85051d977ab8325353eaa1c4775fc","path":"res://media/69/693a6e3ee056ea1551abd821ce570ea60eb85051d977ab8325353eaa1c4775fc.ogg"},"s03_15h.sob:4164":{"use_id":42292,"asset_key":"OT:SE.LPK/se902.ogg","sha256":"7bf4ac6c2f06e20bc87128f8a20305a279f4a0aa0022e45010837c014a04d221","path":"res://media/7b/7bf4ac6c2f06e20bc87128f8a20305a279f4a0aa0022e45010837c014a04d221.ogg"},"s03c_01c.sob:3856":{"use_id":44552,"asset_key":"OT:SE.LPK/se901.ogg","sha256":"a3a0bfe708915d5289e5cb3fdaff59c5eefd9fee78fc50419d28926d2550a8d2","path":"res://media/a3/a3a0bfe708915d5289e5cb3fdaff59c5eefd9fee78fc50419d28926d2550a8d2.ogg"}}
const PLAY := ["one_shot","loop_start","loop_fade_in"]
const LOOPS := ["loop_start","loop_fade_in","loop_fade_out","loop_stop"]


static func run(host, location: Dictionary, action: Dictionary, context_provider: Variant = {}) -> Dictionary:
	var args: Dictionary = action.get("args", {})
	var op: String = args.get("operation", "")
	var site: int = _source_site(location, action, op)
	if site < 0:
		return _fail("ot_se_source_position_unbound", -1)
	var slot := int(args.get("audio_slot", -1))
	if slot != (6 if op in LOOPS else 8):
		return _fail("ot_se_slot_unbound", site)
	if op in PLAY and not _valid_request(location, args, site, op):
		return _fail("ot_se_request_unbound", site)
	if op in PLAY and int(args.read_mode)==1 and not _stream_identity(str(location.get("scene","")),site,args):
		return _fail("ot_se_stream_reference_pin_unbound",site)
	if op in ["loop_fade_in","loop_fade_out"] and not _duration_valid(args):
		return _fail("ot_se_duration_unbound", site)
	# These loop wrappers write/clear G851 before their G905/config gates.
	# Do not attach a generic source_gate that skips the whole action.
	if op in LOOPS and args.has("source_gate"):
		return _fail("ot_se_loop_guard_must_not_skip_state_write", site)
	var ctx := _context(context_provider)
	if not _word(ctx,"G905"):
		return _fail("ot_se_context_G905_unbound", site)
	if op in ["loop_start","loop_fade_in"]:
		_remember_loop(host, args, location, site)
	elif op in ["loop_fade_out","loop_stop"]:
		_state(host)["loop_request"] = {}
	if int(ctx.G905) != 0:
		return _ok("original_seek_suppressed", site, slot)
	# A muted history presenter must still remember the source loop request;
	# it must not play, wait for or modify a separate audible presenter.
	if host._muted:
		return _ok("muted", site, slot)
	if op in PLAY:
		if not ctx.get("sound_enabled") is bool:
			return _fail("ot_se_context_sound_setting_unbound", site)
		if op == "one_shot":
			if not _skip_known(ctx):
				return _fail("ot_se_context_skip_unbound", site)
			if _skip(ctx):
				return _ok("original_skip_suppressed", site, slot)
		if not ctx.sound_enabled:
			return _ok("original_config_suppressed", site, slot)
		if not _base_volume_valid(ctx):
			return _fail("ot_se_context_volume_unbound", site)
		if int(args.read_mode)==1:
			# Explicit user-approved reference mode only. Godot decodes the
			# verified OGG stream; no native H666 disk/ring/driver semantics.
			if ctx.get("reference_mode")!="reference_approximate" or not _stream_ogg_ready(host,args):
				return _fail("ot_se_stream_reference_backend_unavailable",site)
		return _play(host, args, site, slot, float(ctx.base_volume_db), op)
	match op:
		"loop_stop","one_shot_stop":
			var player: AudioStreamPlayer = host._audio.get(_channel(slot))
			if player != null and not _owned(player,slot):
				return _fail("ot_se_slot_owner_unverified",site)
			_stop_keep_buffer(host, slot)
			return _ok("stopped_buffer_retained", site, slot)
		"loop_fade_out":
			var channel := _channel(slot)
			var player: AudioStreamPlayer = host._audio.get(channel)
			if player == null:
				return _ok("already_stopped", site, slot)
			if not _owned(player, slot):
				return _fail("ot_se_slot_owner_unverified", site)
			# H672 cancels old H671, resets baseline 100, then starts
			# the new fade without replacing the file or replaying.
			_cancel_fade(host, channel, player)
			_start_fade(host, channel, player, _duration(args), 100, 0, true)
			return _ok("fading_out", site, slot)
		"one_shot_wait":
			return await _wait_one_shot(host, site, context_provider)
	return _fail("ot_se_operation_unbound", site)


static func _source_site(location: Dictionary, action: Dictionary, op: String) -> int:
	var origin: Dictionary = action.get("origin", {}).get("site", {})
	if (location.get("source") != "OT" or location.get("step") != action.get("id") or
			action.get("command") != ACTION or not HELPER.has(op) or origin.get("coordinate") != "SOB_CODE"
			or not _word(origin,"offset") or int(origin.offset) < 0 or not _word(origin,"callee")
			or int(origin.callee) != HELPER[op]):
		return -1
	return int(origin.offset)


static func _valid_request(location: Dictionary, args: Dictionary, site: int, op: String) -> bool:
	if not _word(args,"use_id") or int(args.use_id) <= 0 or not _word(args,"read_mode") or int(args.read_mode) not in [0,1]:
		return false
	if op == "loop_fade_in" and int(args.read_mode) != 0:
		return false
	var orig := str(args.get("original_path","")).replace("\\","/")
	if not orig.to_lower().begins_with("se/") or not orig.to_lower().ends_with(".ogg") or orig.contains("..") or orig.count("/") != 1:
		return false
	if str(args.get("asset_key","")) != "OT:SE.LPK/" + orig.get_file().to_lower():
		return false
	if args.get("original_missing",false):
		# Explicit user/source contract SE23; never bless an absent local
		# asset as an original decode failure.
		return (op == "one_shot" and int(args.read_mode) == 0 and location.get("scene") == "s04_13b.sob"
			and site == 3572 and int(args.use_id) == 53462 and orig.to_lower() == "se/se23.ogg"
			and str(args.get("path","")).is_empty())
	return _valid_media_path(str(args.get("path","")))


static func _stream_identity(scene:String,site:int,args:Dictionary)->bool:
	var pin:Dictionary=STREAM_REFERENCE_PINS.get("%s:%d"%[scene,site],{})
	return not pin.is_empty() and args.get("reference_streaming_approximation")==true and args.get("reference_stream_source_scene")==scene and args.get("use_id")==pin.use_id and args.get("asset_key")==pin.asset_key and args.get("path")==pin.path and args.get("reference_media_sha256")==pin.sha256 and args.get("read_mode")==1

static func _stream_ogg_ready(host,args:Dictionary)->bool:
	if host._catalog==null:return false
	var path:String=args.get("path","")
	var physical:String=host._catalog.physical_path(path)
	if physical.is_empty() or not FastSound.exists(physical) or FastSound.hash_file(physical)!=args.get("reference_media_sha256"):return false
	var stream:AudioStream=host._catalog.audio(path)
	return stream is AudioStreamOggVorbis and stream.get_length()>0.0


static func _valid_media_path(p: String) -> bool:
	return p.begins_with("res://media/") and not p.contains("..") and not p.contains("\\") and not p.trim_prefix("res://").contains(":")


static func _duration_valid(args: Dictionary) -> bool:
	return _word(args,"duration_ms") and int(args.duration_ms) >= 0 and int(args.duration_ms) <= 60000


static func _duration(args: Dictionary) -> float:
	var word := int(args.duration_ms)
	return float(1000 if word == 0 else word) / 1000.0


static func _context(provider: Variant) -> Dictionary:
	var value: Variant = provider.call() if provider is Callable and provider.is_valid() else provider
	return value if value is Dictionary else {}


static func _word(ctx: Dictionary, key: String) -> bool:
	var val: Variant = ctx.get(key)
	return val is int or (val is float and is_finite(val) and val == int(val))


static func _skip_known(ctx: Dictionary) -> bool:
	return _word(ctx,"G914") and _word(ctx,"G915") and ctx.get("skip_held") is bool


static func _skip(ctx: Dictionary) -> bool:
	return int(ctx.G914) != 0 or int(ctx.G915) != 0 or ctx.skip_held


static func _base_volume_valid(ctx: Dictionary) -> bool:
	var d: Variant = ctx.get("base_volume_db")
	return (d is int or d is float) and is_finite(float(d)) and float(d) >= -100.0 and float(d) <= 24.0


static func _channel(slot: int) -> String:
	return "se:" + str(slot)


static func _owned(player: AudioStreamPlayer, slot: int) -> bool:
	return is_instance_valid(player) and int(player.get_meta("ot_se_slot",-1)) == slot


static func _state(host) -> Dictionary:
	if not host.has_meta(STATE_META):
		host.set_meta(STATE_META, {"loop_request":{}, "buffers":{}, "one_shot_activity_hint":false})
	return host.get_meta(STATE_META)


static func _descriptor(args: Dictionary, site: int, slot: int) -> Dictionary:
	var desc:Dictionary={"slot":slot, "site":site, "use_id":int(args.use_id), "read_mode":int(args.read_mode),
		"path":str(args.get("path","")), "asset_key":str(args.asset_key), "original_path":str(args.original_path),
		"loop":slot==6, "original_missing":args.get("original_missing",false)}
	if int(args.read_mode)==1:
		for key:String in ["reference_streaming_approximation","reference_stream_source_scene","reference_media_sha256"]:desc[key]=args.get(key)
		desc["reference_streaming_grade"]=STREAM_REFERENCE_GRADE
	return desc


static func _remember_loop(host, args: Dictionary, location: Dictionary, site: int) -> void:
	var req := _descriptor(args,site,6)
	req["source_scene"] = location["scene"]
	_state(host)["loop_request"] = req
	_state(host)["last_loop_read_mode"] = int(args.read_mode)


static func _release_buffer(host, slot: int) -> void:
	var channel := _channel(slot)
	var old: AudioStreamPlayer = host._audio.get(channel)
	if old != null and _owned(old,slot):
		_cancel_fade(host, channel, old)
	host._stop_sound(channel)
	_state(host)["buffers"].erase(channel)


static func _play(host, args: Dictionary, site: int, slot: int, base_db: float, op: String) -> Dictionary:
	var channel := _channel(slot)
	var path: String = args.get("path","")
	var old: AudioStreamPlayer = host._audio.get(channel)
	if old != null and not _owned(old,slot):
		return _fail("ot_se_slot_owner_unverified",site)
	# Guard new host-integrity failure before altering the existing lane.
	if not args.get("original_missing",false) and host._catalog.physical_path(path).is_empty():
		return _fail("ot_se_host_media_not_bound", site)
	# H665/H666 replacement always releases former primary before opening.
	_release_buffer(host, slot)
	if args.get("original_missing",false):
		return _ok("original_open_failed_no_primary", site, slot)
	var fade := op == "loop_fade_in"
	var player: AudioStreamPlayer = host._start_sound(channel, path, slot==6, 0.0, _db(base_db,0 if fade else 100))
	if player == null:
		# Device/host decoder failure is not attested original missing.
		return _fail("ot_se_host_decode_failed_no_primary", site)
	var desc := _descriptor(args,site,slot)
	desc["base_db"] = base_db
	player.set_meta("ot_se_slot",slot)
	player.set_meta("ot_se_descriptor",desc)
	player.set_meta("ot_se_base_db",base_db)
	player.set_meta("ot_se_gain_percent",0 if fade else 100)
	var retained := desc.duplicate(true)
	retained["stream"] = player.stream
	_state(host)["buffers"][channel] = retained
	if slot == 8:
		_state(host)["one_shot_activity_hint"] = true
	if fade:
		_start_fade(host,channel,player,_duration(args),0,100,false)
	var receipt:=_ok("loop_fading_in" if fade else "playing",site,slot)
	if int(args.read_mode)==1:
		receipt.merge({"reference_streaming_grade":STREAM_REFERENCE_GRADE,"native_h666_ring_verified":false,"read_mode":1})
	return receipt


static func _db(base_db: float, percent: int) -> float:
	return base_db + linear_to_db(maxf(float(percent)/100.0,FLOOR_GAIN))


static func _gain(player: AudioStreamPlayer, percent: float) -> void:
	if not is_instance_valid(player):
		return
	# Original observed controller field is integer percent 0..100.
	var word := clampi(floori(percent + 0.00001),0,100)
	player.set_meta("ot_se_gain_percent",word)
	player.volume_db = _db(float(player.get_meta("ot_se_base_db",0.0)),word)


static func _cancel_fade(host, channel: String, player: AudioStreamPlayer) -> void:
	var tween: Tween = host._sound_fades.get(channel)
	if tween != null:
		tween.kill()
	host._sound_fades.erase(channel)
	if player.has_meta("ot_se_fade"):
		player.remove_meta("ot_se_fade")
	# H669 and reverse H672 restore saved controller baseline immediately.
	_gain(player,100)


static func _start_fade(host,channel: String,player: AudioStreamPlayer,duration: float,from: int,target: int,stop: bool) -> void:
	_gain(player,from)
	if duration <= 0.0:
		_gain(player,target)
		if stop:
			_stop_keep_buffer(host,int(player.get_meta("ot_se_slot",-1)))
		return
	var tween := player.create_tween()
	host._sound_fades[channel] = tween
	player.set_meta("ot_se_fade",{"duration":duration,"target_percent":target,"stop":stop})
	tween.tween_method(_tween_gain.bind(player),float(from),float(target),duration)
	tween.tween_callback(_fade_done.bind(host,channel,player,stop))
	if host._audio_suspended:
		tween.pause()


## tween_method supplies value first, so bind player after it.
static func _tween_gain(percent:float,player:AudioStreamPlayer) -> void:
	_gain(player,percent)


static func _fade_done(host,channel: String,player: AudioStreamPlayer,stop: bool) -> void:
	if not is_instance_valid(player) or host._audio.get(channel) != player:
		return
	host._sound_fades.erase(channel)
	if player.has_meta("ot_se_fade"):
		player.remove_meta("ot_se_fade")
	if stop:
		_stop_keep_buffer(host,int(player.get_meta("ot_se_slot",-1)))
	else:
		_gain(player,100)


static func _stop_keep_buffer(host,slot:int) -> void:
	var channel := _channel(slot)
	var player: AudioStreamPlayer = host._audio.get(channel)
	if player != null and _owned(player,slot):
		_cancel_fade(host,channel,player)
		var desc: Dictionary = player.get_meta("ot_se_descriptor",{}).duplicate(true)
		if not desc.is_empty():
			desc["stream"] = player.stream
			_state(host)["buffers"][channel] = desc
		host._stop_sound(channel)
	if slot==8:
		_state(host)["one_shot_activity_hint"] = false


static func _wait_one_shot(host,site:int,context_provider:Variant) -> Dictionary:
	var generation: int = host._generation
	while generation == host._generation:
		var ctx := _context(context_provider)
		if not _word(ctx,"G905") or not _skip_known(ctx):
			return _fail("ot_se_wait_context_unbound",site)
		if int(ctx.G905)!=0:
			return _ok("original_seek_suppressed",site,8)
		if _skip(ctx):
			var old: AudioStreamPlayer = host._audio.get("se:8")
			if old != null and not _owned(old,8):
				return _fail("ot_se_slot_owner_unverified",site)
			_stop_keep_buffer(host,8)
			return _ok("original_skip_stopped",site,8)
		var player: AudioStreamPlayer = host._audio.get("se:8")
		if player == null:
			return _ok("natural_or_no_primary",site,8)
		if not _owned(player,8):
			return _fail("ot_se_slot_owner_unverified",site)
		if not player.playing and not player.has_meta("play_on_resume") and int(player.get_meta("start_frame",-1)) != Engine.get_process_frames():
			retire(host,"se:8",player)
			return _ok("natural_or_no_primary",site,8)
		if not context_provider is Callable or not context_provider.is_valid():
			return _fail("ot_se_wait_requires_live_context",site)
		await host.get_tree().process_frame
	return _fail("superseded",site)


## Host _retire_sound must delegate here before BGM successor handling.
## True means this player/channel belongs to the OT SE companion.
static func retire(host,channel:String,player:AudioStreamPlayer) -> bool:
	if not is_instance_valid(player) or not player.has_meta("ot_se_slot"):
		return false
	var slot := int(player.get_meta("ot_se_slot",-1))
	if slot not in [6,8] or channel != _channel(slot):
		return false
	if host._audio.get(channel) == player:
		_stop_keep_buffer(host,slot)
	return true


static func snapshot_fields(player:AudioStreamPlayer,tween:Tween) -> Dictionary:
	if not is_instance_valid(player) or not player.has_meta("ot_se_slot"):
		return {}
	var result := {"ot_se_slot":int(player.get_meta("ot_se_slot")), "ot_se_descriptor":player.get_meta("ot_se_descriptor",{}).duplicate(true),
		"ot_se_base_db":float(player.get_meta("ot_se_base_db",0.0)), "ot_se_gain_percent":int(player.get_meta("ot_se_gain_percent",100))}
	if player.has_meta("ot_se_fade") and tween != null and tween.is_valid():
		var fade:Dictionary = player.get_meta("ot_se_fade").duplicate()
		fade.duration = maxf(0.0,float(fade.duration)-tween.get_total_elapsed_time())
		result["ot_se_fade"] = fade
	return result


static func restore_fields(host,channel:String,player:AudioStreamPlayer,fields:Dictionary) -> void:
	if player == null or not fields.has("ot_se_slot"):
		return
	var slot := int(fields.ot_se_slot)
	if slot not in [6,8] or channel != _channel(slot):
		return
	var desc: Dictionary = fields.get("ot_se_descriptor",{}).duplicate(true)
	if not _valid_media_path(str(desc.get("path",""))):
		return
	if int(desc.get("read_mode",0))==1 and (not _stream_identity(str(desc.get("reference_stream_source_scene","")),int(desc.get("site",-1)),desc) or not player.stream is AudioStreamOggVorbis):return
	player.set_meta("ot_se_slot",slot)
	player.set_meta("ot_se_descriptor",desc)
	player.set_meta("ot_se_base_db",float(fields.get("ot_se_base_db",0.0)))
	var percent := clampi(int(fields.get("ot_se_gain_percent",100)),0,100)
	_gain(player,percent)
	var kept := desc.duplicate(true)
	kept["stream"] = player.stream
	_state(host)["buffers"][channel] = kept
	var fade:Dictionary = fields.get("ot_se_fade",{})
	if not fade.is_empty():
		_start_fade(host,channel,player,maxf(0.0,float(fade.duration)),percent,int(fade.target_percent),bool(fade.stop))


static func snapshot_state(host) -> Dictionary:
	var s := _state(host)
	var result := {"loop_request":s.get("loop_request",{}).duplicate(true), "buffers":{},
		"one_shot_activity_hint":s.get("one_shot_activity_hint",false)}
	if s.has("last_loop_read_mode"):
		result["last_loop_read_mode"] = s.last_loop_read_mode
	for channel:String in s.get("buffers",{}):
		var desc:Dictionary = s.buffers[channel].duplicate()
		desc.erase("stream")
		result.buffers[channel] = desc
	return result


## Call after presentation clear and before restoring active AudioStreamPlayers.
## Materialize retained stopped buffers without issuing Play.
static func restore_state(host, fields:Dictionary) -> bool:
	clear_state(host)
	var s := _state(host)
	s["loop_request"] = fields.get("loop_request",{}).duplicate(true)
	s["one_shot_activity_hint"] = bool(fields.get("one_shot_activity_hint",false))
	if fields.has("last_loop_read_mode"):
		s["last_loop_read_mode"] = int(fields.last_loop_read_mode)
	for channel:String in fields.get("buffers",{}):
		if channel not in ["se:6","se:8"]:
			return false
		var desc:Dictionary = fields.buffers[channel].duplicate(true)
		var path:=str(desc.get("path",""))
		if not _valid_media_path(path):
			return false
		if int(desc.get("read_mode",0))==1 and (not _stream_identity(str(desc.get("reference_stream_source_scene","")),int(desc.get("site",-1)),desc) or (not host._muted and not _stream_ogg_ready(host,desc))):return false
		if not host._muted:
			var stream:AudioStream = host._catalog.audio(path)
			if stream == null:
				return false
			desc["stream"] = stream
		s.buffers[channel] = desc
	return true


static func clear_state(host) -> void:
	if host.has_meta(STATE_META):
		host.remove_meta(STATE_META)


## Native seek (not ordinary product snapshot): exact original G851/G852
## reconstructed by replay. At verified target helper +11920 after G905 clear,
## only start remembered loop when original config is enabled; no old progress,
## fade, one-shot playback or auto-advance is synthesized.
static func restore_original_loop(host,context_provider:Variant,site_verified:bool) -> Dictionary:
	var ctx := _context(context_provider)
	if not site_verified or not _word(ctx,"G905") or int(ctx.G905)!=0 or not ctx.get("sound_enabled") is bool:
		return _fail("ot_se_restore_target_unbound",11920)
	var req: Dictionary = _state(host).get("loop_request",{})
	if req.is_empty() or not ctx.sound_enabled or host._muted:
		return _ok("original_restore_no_loop",11920,6)
	if int(req.get("read_mode",-1)) != 0:
		return _fail("ot_se_streamed_restore_unavailable",11920)
	if not _base_volume_valid(ctx) or not _valid_media_path(str(req.get("path",""))):
		return _fail("ot_se_restore_request_unbound",11920)
	# The slot6 descriptor remains from the actual original replayed source
	# caller and use ID; endpoint +11920 is recorded only in the receipt.
	return _play(host,req,int(req.site),6,float(ctx.base_volume_db),"loop_start").merged({"restore_site":11920})


static func _ok(status:String,site:int,slot:int) -> Dictionary:
	return {"ok":true,"status":status,"site":site,"audio_slot":slot}


static func _fail(reason:String,site:int) -> Dictionary:
	return {"ok":false,"status":reason,"reason":reason,"site":site}
