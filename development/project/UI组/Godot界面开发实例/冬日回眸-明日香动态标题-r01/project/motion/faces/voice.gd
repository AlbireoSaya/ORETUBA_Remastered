extends RefCounted
## Only speech follows the sound device. Poses keep the gallery clock.
## Dummy output and paused frame steps use the supplied frame delta.

const INDEX := "res://motion/voices/index.json"
const RESOURCES := "res://motion/voices/"
const ASUKA := "res://actor/voice/asuka.wav"

var _index: Dictionary = {}
var _player: AudioStreamPlayer
var _live := false
var _latency := 0.0
var _started := false
var _actor := ""
var _voice := ""
var _enabled := false
var _duration := 0.0
var _hz := 0.0
var _levels := PackedFloat32Array()
var _elapsed := 0.0
var _mouth := 0.0


static func _json(path: String) -> Variant:
	if not path.begins_with(RESOURCES) or path.contains("..") or not FileAccess.file_exists(path):
		return null
	return JSON.parse_string(FileAccess.get_file_as_string(path))


func setup(host: Node) -> void:
	stop()
	if not is_instance_valid(_player):
		_player = AudioStreamPlayer.new()
		_player.name = "PortraitVoice"
		host.add_child(_player)
	var catalog: Variant = _json(INDEX)
	_index = catalog if catalog is Dictionary else {}
	_live = AudioServer.get_driver_name() != "Dummy"
	_latency = AudioServer.get_output_latency() if _live else 0.0


func _silence() -> void:
	if _started and is_instance_valid(_player):
		_player.stop()
	_started = false


func stop() -> void:
	_silence()
	if is_instance_valid(_player):
		_player.stream = null
	_actor = ""
	_voice = ""
	_enabled = false
	_duration = 0.0
	_elapsed = 0.0
	_mouth = 0.0
	_levels.clear()


func select(row: Dictionary, enabled: bool) -> void:
	# Called only on a new actor, V or R. A new pose of this same actor must
	# not rewind the audio. No display-name, filename or prefix fallback.
	stop()
	_enabled = enabled
	_actor = str(row.get("actor_id",row.get("character_id","")))
	if row.has("character_id") and str(row.character_id) != _actor:
		_actor = ""
	if not is_instance_valid(_player) or _actor.is_empty() or not row.get("eligible", true):
		return
	var entry: Variant = _index.get(_actor)
	if not entry is Dictionary:
		return
	var path := str(entry.get("audio", ""))
	var identifier := str(entry.get("voice_id", ""))
	var original := _actor == "asu" and identifier == "ASU1159" and path == ASUKA
	if identifier.is_empty() or (not original and not path.begins_with(RESOURCES)) or path.contains(".."):
		return
	if not ResourceLoader.exists(path):
		return
	var sound := load(path) as AudioStream
	if sound is AudioStreamWAV:
		if sound.loop_mode != AudioStreamWAV.LOOP_DISABLED:
			return
	elif sound is AudioStreamOggVorbis:
		if sound.loop:
			return
	else:
		return
	var length := sound.get_length()
	var rate := float(entry.get("hz", 0.0))
	if not is_finite(length) or not is_finite(rate) or length <= 0.0 or rate != 100.0:
		return
	if absf(length - float(entry.get("duration", 0.0))) > 0.04:
		return
	var series: Variant = _json(str(entry.get("curve", "")))
	if not series is Array or series.size() < 2 or absf(series.size() - 1 - length * rate) > 2.0:
		return
	for value in series:
		if not (value is float or value is int) or not is_finite(value) or value < 0.0 or value > 1.0:
			return
	_levels = PackedFloat32Array(series)
	_player.stream = sound
	_duration = length
	_hz = rate
	_voice = identifier


func _active() -> bool:
	return _enabled and not _voice.is_empty() and (_elapsed < _duration or (_live and _started))


func _sample() -> float:
	var x := _elapsed * _hz
	if x < 0.0 or x >= _levels.size() - 1:
		return 0.0
	var i := floori(x)
	var opening := lerpf(_levels[i], _levels[i + 1], x - i)
	return 0.0 if opening < 0.000001 else opening


func tick(delta: float, paused: bool) -> float:
	if _live and _started:
		if not is_instance_valid(_player) or not _player.playing:
			_elapsed = _duration
			_started = false
		elif not paused:
			# Never skip or repeat speech to catch up with the animation.
			# Clamp to the mixed position if audio stalls between callbacks.
			var mixed := _player.get_playback_position()
			var pending := maxf(0.0, _latency - AudioServer.get_time_since_last_mix())
			_elapsed = clampf(mixed - pending, _elapsed, _duration)
	if paused or not _live:
		_elapsed += maxf(delta, 0.0)
	var active := _active()
	_mouth = _sample() if active else 0.0
	if paused or not active or not is_instance_valid(_player):
		_silence()
	elif not _started:
		_player.play(_elapsed)
		_started = true
	return _mouth


func snapshot() -> Dictionary:
	var playing := is_instance_valid(_player) and _player.playing
	return {
		"character_id": _actor, "voice_id": _voice,
		"enabled": _enabled, "available": not _voice.is_empty(),
		"playing": playing, "active": _active(), "elapsed": _elapsed,
		"duration": _duration, "mouth": _mouth,
		"voice_time": _player.get_playback_position() if playing else 0.0,
	}
