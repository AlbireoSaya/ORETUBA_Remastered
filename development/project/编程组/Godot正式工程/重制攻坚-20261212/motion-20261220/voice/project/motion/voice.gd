extends Node
## Follows only the already-running formal line. No player, bus or stream writes.
const Motion := preload("res://motion/bridge.gd")
const Map := preload("res://motion/voice/roster.gd")
const DATA := "res://motion/voice/curves.bin"
const HEADER := 32
const RECORD := 40
const ZERO := {"active":false, "character_id":"", "mouth":0.0, "level":0.0,
	"speech":0.0, "position":0.0}

var _host
var _enabled := false
var _paused := false
var _loaded := false
var _bytes := PackedByteArray()
var _key := ""
var _who := ""
var _src := ""
var _person := ""
var _offset := 0
var _length := 0
var _frame := -1
var _player_id := 0
var _sample: Dictionary = ZERO


func setup(host: Node) -> void:
	_host = host


func configure(policy: Dictionary) -> void:
	_enabled = policy.get("mode", "static") in ["low","standard","high"] and policy.get("voice",false) == true
	reset("configure")
	if not _enabled:
		_bytes = PackedByteArray()
		_loaded = false


func set_paused(value: bool) -> void:
	_paused = value
	if value:
		reset("pause")


func reset(_reason: String = "") -> void:
	_frame = -1
	_player_id = 0
	_sample = ZERO
	_key = ""
	_who = ""
	_src = ""
	_person = ""
	_offset = 0
	_length = 0


func active_count() -> int:
	return int(_frame == Engine.get_process_frames() and _sample.get("active",false))


func _silence() -> Dictionary:
	if _frame >= 0:
		_frame = -1
		_sample = ZERO
	return ZERO


func _load_data() -> void:
	_loaded = true
	var file := FileAccess.open(DATA,FileAccess.READ)
	if file == null or file.get_length() != Map.SIZE:
		return
	var payload := file.get_buffer(Map.SIZE)
	file.close()
	if payload.size() != Map.SIZE or payload.slice(0,8).get_string_from_ascii() != "WNGVCE01":
		return
	if payload.decode_u32(8) != Map.COUNT or payload.decode_u32(12) != Map.HZ:
		return
	var digest := HashingContext.new()
	if digest.start(HashingContext.HASH_SHA256) != OK or digest.update(payload) != OK:
		return
	if digest.finish().hex_encode() == Map.SHA256:
		_bytes = payload


func _resolve(digest: String, who: String, source: String) -> bool:
	if digest == _key and who == _who and source == _src:
		return _length > 0
	reset("clip")
	_key = digest
	_who = who
	_src = source
	if digest.length()!=64 or not digest.is_valid_hex_number(false):
		return false
	var actor_index: int = Map.SPEAKERS.get(who,-1)
	var source_index: int = Map.SOURCES.find(source)
	if actor_index < 0 or source_index < 0:
		return false
	if not _loaded:
		_load_data()
	if _bytes.is_empty():
		return false
	# Full byte identity. One bounded search on clip change, no per-frame I/O.
	var lo := 0
	var hi: int = Map.COUNT
	var key := digest.hex_decode()
	if key.size()!=32:
		return false
	while lo < hi:
		var mid := (lo+hi) >> 1
		var at := HEADER + RECORD * mid
		var order := 0
		for j in 32:
			order = int(_bytes[at+j]) - int(key[j])
			if order != 0:
				break
		if order < 0:
			lo = mid+1
		elif order > 0:
			hi = mid
		else:
			if _bytes[at+38] != actor_index or (_bytes[at+39] & (1 << source_index)) == 0:
				return false
			var start := _bytes.decode_u32(at+32)
			var size := _bytes.decode_u16(at+36)
			if size < 1 or start < HEADER + Map.COUNT * RECORD or start + size > _bytes.size():
				return false
			# An admitted original may be entirely silent. Never signal speech for it.
			var voiced := false
			for k in range(start,start+size):
				if _bytes[k] != 0:
					voiced = true
					break
			if not voiced:
				return false
			_offset = start
			_length = size * 2
			_person = Map.ACTORS[actor_index]
			return true
	return false


func _level(n: int) -> float:
	if n < 0 or n >= _length:
		return 0.0
	var value := int(_bytes[_offset+(n >> 1)])
	return float((value >> ((n & 1) * 4)) & 15) / 15.0


func _audible_bus(bus: StringName) -> bool:
	var idx := AudioServer.get_bus_index(bus)
	return idx >= 0 and not AudioServer.is_bus_mute(idx) and AudioServer.get_bus_volume_db(idx) > -79.99


func _follow(player: AudioStreamPlayer, digest: String, who: String, source: String) -> Dictionary:
	if not is_instance_valid(player) or not player.playing or player.stream_paused or player.stream == null:
		return _silence()
	if player.volume_db <= -79.99 or player.bus != &"FormalVoice" or not _audible_bus(&"FormalVoice") or not _audible_bus(&"Master"):
		return _silence()
	if not _resolve(digest,who,source):
		return _silence()
	var frame := Engine.get_process_frames()
	var instance := player.get_instance_id()
	var pos: float = player.get_playback_position()
	if frame == _frame and instance == _player_id and pos == _sample.get("position"):
		return _sample
	var duration: float = player.stream.get_length()
	if not is_finite(pos) or not is_finite(duration) or pos < 0.0 or pos >= duration:
		return _silence()
	var point: float = pos * Map.HZ
	if absf(float(_length - 1) / Map.HZ - duration) > 0.08 or point >= float(_length):
		return _silence()
	var first := floori(point)
	var value := lerpf(_level(first),_level(first+1),point-float(first))
	var weight := smoothstep(0.0,0.10,minf(pos,duration-pos))
	_frame = frame
	_player_id = instance
	_sample = {"active":true, "character_id":_person, "mouth":value, "level":value,
		"speech":weight, "position":pos}
	return _sample



func _prelude(who: String) -> Dictionary:
	var opening = _host._prelude_opening
	if not is_instance_valid(opening) or opening._paused or not opening._voice_enabled:
		return _silence()
	var audio = opening._audio
	if not is_instance_valid(audio):
		return _silence()
	var page: Dictionary = opening._page
	if page.get("step") != _host._reference(_host._state).get("step"):
		return _silence()
	var original: String = page.get("voice",{}).get("source_original_sha256","")
	if original.is_empty() or audio.current_paths.get("5","") != original or page.get("speaker") != who:
		return _silence()
	var player: AudioStreamPlayer = audio.player("5")
	if not is_instance_valid(player):
		return _silence()
	var evidence: Dictionary = player.get_meta("prelude_audio_resolution",{})
	if evidence.get("source_original_sha256") != original:
		return _silence()
	return _follow(player,str(evidence.get("resolved_byte_sha256","")),who,"Prelude")


func _np(pres, body: Dictionary, who: String) -> Dictionary:
	var line: Dictionary = body.get("np_line",{})
	var use: Variant = line.get("voice_setup_use_id")
	if use == null or line.get("voice_policy") != "use_preceding_source_request_result":
		return _silence()
	var np = pres._np_r10
	if not is_instance_valid(np) or not is_instance_valid(np._audio):
		return _silence()
	var audio = np._audio
	var slot: Dictionary = audio._lanes.get("24",{})
	if audio._muted or audio._paused or slot.get("stage")!="voice" or slot.get("request") != audio._last_voice:
		return _silence()
	var rows: Array = slot.get("rows",[])
	if rows.size()!=1 or int(rows[0].get("use_id",-1)) != int(use) or rows[0].get("role")!="story_voice":
		return _silence()
	var parts: Array = rows[0].get("parts",[])
	if parts.size()!=1:
		return _silence()
	var key: String = parts[0].get("byte_sha256",parts[0].get("sha256",""))
	return _follow(slot.get("player"),key,who,"NP")


func snapshot() -> Dictionary:
	if _paused or not _enabled or not is_instance_valid(_host) or not _host.has_method("_reference"):
		return _silence()
	if not _host._playing or _host._restoring or _host._overlay != null or _host._confirm.visible:
		return _silence()
	if _host._ui.mode == "快进" or not _host._force_skip_keys.is_empty() or not _host._chapter_modifier_keys.is_empty():
		return _silence()
	var state: Dictionary = _host._state
	if state.get("kind") != "line" or not _host._age_rating.ready:
		return _silence()
	var body: Dictionary = state.get("line",state)
	var who: String = _host._raw_speaker
	if who.is_empty() or body.get("speaker",state.get("speaker","")) != who or body.get("voice_allowed",true) == false:
		return _silence()
	var ref: Dictionary = Motion.story_context(_host)
	if ref.is_empty() or _host._age_rating.scene_locked(ref):
		return _silence()
	var source: String = ref.get("source","")
	var current: Dictionary = state.get("reference",{})
	for part in ["source","scene","step"]:
		if ref.get(part,"").is_empty() or ref.get(part) != current.get(part,state.get(part,"")):
			return _silence()
	if source=="Prelude":
		return _prelude(who)
	var pres = _host._presentation
	if not is_instance_valid(pres) or pres._paused or pres._muted or pres._audio_suspended:
		return _silence()
	if source=="NP" and state.has("np_r10_sha256"):
		return _np(pres,body,who)
	var path: String = pres._voice_path
	if path.is_empty() or pres._audio_paths.get("voice","") != path:
		return _silence()
	var player: AudioStreamPlayer = pres._audio.get("voice")
	if not is_instance_valid(player):
		return _silence()
	if player.has_meta("audio_payload_part"):
		var payload: Dictionary = player.get_meta("audio_payload_part")
		if payload.get("old_uri") != path:
			return _silence()
		path = payload.get("read_uri","")
	return _follow(player,path.get_file().get_basename(),who,source)
