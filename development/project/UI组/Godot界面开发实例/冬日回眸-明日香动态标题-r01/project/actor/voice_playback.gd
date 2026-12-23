extends RefCounted
## One voice take per classroom visit or replay. The director owns time, even
## in a fixed-step capture. The audio device never drives the pose or lips.

const WAVE := "res://actor/voice/asuka.wav"
const CURVE := "res://actor/voice/asuka_curve.gd"
const CURVE_HZ := 100
const CHECK_INTERVAL := 0.25
const MAX_DRIFT := 0.085

var available := false
var enabled := true
var _player: AudioStreamPlayer
var _levels := PackedFloat32Array()
var _duration := 0.0
var _origin := 0.0
var _started := false
var _check_at := 0.0
var _latency := 0.0
var _live := false


func setup(host: Node, seconds: float) -> void:
	# Keep both resources optional. Loading is scoped to this short-lived stage.
	if not ResourceLoader.exists(WAVE) or not ResourceLoader.exists(CURVE):
		return
	var track := load(WAVE) as AudioStreamWAV
	var curve := load(CURVE) as Script
	if not track or not curve or absf(track.get_length() - seconds) > 0.01:
		return
	if track.loop_mode != AudioStreamWAV.LOOP_DISABLED:
		return
	var data := curve.get_script_constant_map()
	var values: Variant = data.get("VALUES")
	if data.get("HZ") != CURVE_HZ or not values is Array:
		return
	if values.size() != roundi(seconds * CURVE_HZ) + 1:
		return
	for value in values:
		if not (value is float or value is int) or not is_finite(value) or value < 0.0 or value > 1.0:
			return
	_levels = PackedFloat32Array(values)
	_duration = seconds
	_player = AudioStreamPlayer.new()
	_player.name = "AsukaVoice"
	_player.stream = track
	host.add_child(_player)
	_live = AudioServer.get_driver_name() != "Dummy"
	_latency = AudioServer.get_output_latency() if _live else 0.0
	available = true


func stop() -> void:
	if available and _started:
		_player.stop()
	_started = false


func restart(t: float, on: bool) -> void:
	stop()
	_origin = t
	enabled = on


func _active(elapsed: float) -> bool:
	return available and enabled and elapsed >= 0.0 and elapsed < _duration


func sample(t: float) -> float:
	var elapsed := t - _origin
	if not _active(elapsed):
		return 0.0
	var offset := elapsed * CURVE_HZ
	var i := mini(floori(offset), _levels.size() - 2)
	return lerpf(_levels[i], _levels[i + 1], offset - i)


func tick(t: float) -> void:
	var elapsed := t - _origin
	if not _active(elapsed):
		stop()
		return
	if not _started:
		# The first draw and any expensive resources have settled. Never start
		# audio in snapshot(), or rewind a naturally finished take in this loop.
		_player.play(elapsed)
		_started = true
		_check_at = elapsed + CHECK_INTERVAL
	elif _live and elapsed >= _check_at and _player.playing:
		_check_at = elapsed + CHECK_INTERVAL
		var device := _player.get_playback_position() + AudioServer.get_time_since_last_mix()
		# A prolonged frame stall can exceed the director's 100 ms delta cap.
		# Correct only a real discontinuity, keeping ordinary mixer jitter alone.
		if absf(device - _latency - elapsed) > MAX_DRIFT:
			_player.seek(minf(elapsed + _latency, _duration))


func state(t: float) -> Dictionary:
	var elapsed := t - _origin
	var playing := available and _player.playing
	return {
		"voice": enabled and available, "voice_available": available,
		"voice_clock": elapsed, "voice_active": _active(elapsed),
		"voice_playing": playing,
		"voice_time": _player.get_playback_position() if playing else 0.0,
	}
