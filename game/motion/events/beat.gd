extends RefCounted
## Read only the actual Prelude music stream of the owning stage.
## No global player lookup, new stream, channel action, or audio bus change.
const Bridge := preload("res://motion/bridge.gd")
const CLOCK_52 := "57c0d6bb1ef482eca59305538f01b4ed3acbc0821737aba03c3b8cbf79c0b9c9"
const INTRO_49 := "744741f6b90f9a8584aba4f29d4a40c6ccd66d559cbbaf7f5682e98869280286"
const CLOCK_49 := "ce29a97b77a07cce830f63cf4656efff86247530a28e13a7098c96d2f9374010"
# Live drum drift in the loop. Values are offsets in beats at the centres
# of successive eight-beat phrases, plus one neighbour at either end.
const DRIFT_49 := [
	-.030, -.006,.003,.021,.118,.259, .319,.328,.364,.332,.349,
	.381,.420,.398,.414,.389, .449,.525,.542,.433,.380,
	.372,.308,.306,.327,.378, .362,.295,.201,.083,-.030, -.006,
]

# Transfer only the timing, never an audio stream, artwork or owner reference.
# A differently loaded stage, other picture or later gallery visit cannot inherit it.
static var _last_scene := ""
static var _last_stage := 0
static var _last_measure := 0.
static var _last_stamp := 0
static var _output_latency := -1.

static func _remember(stage: Node, scene: String, now: float) -> float:
	_last_scene = scene
	_last_stage = stage.get_instance_id()
	_last_measure = now
	_last_stamp = _clock_usec()
	return now

static func continuation(node: Node, scene: String, speed: float) -> float:
	if _last_stage == 0 or _last_scene != scene or not is_instance_id_valid(_last_stage):
		return 0.
	var stage := instance_from_id(_last_stage) as Node
	if not is_instance_valid(stage) or not stage.is_ancestor_of(node):
		return 0.
	var delta := float(_clock_usec()-_last_stamp)*.000001
	return _last_measure + delta*speed if delta >= 0. and delta < 4. else 0.

static func sample(node: Node, scene: String) -> float:
	if scene not in ["p02_01a.sob","p02_01e.sob"] or not is_instance_valid(node):
		return -1.
	var bridge: Variant = Bridge._owner(node)
	if not is_instance_valid(bridge):
		return -1.
	var host: Variant = bridge.get("_host")
	if not is_instance_valid(host):
		return -1.
	var opening: Variant = host.get("_prelude_opening")
	if not is_instance_valid(opening) or opening.is_queued_for_deletion():
		return -1.
	var stage: Variant = opening.get("_stage")
	if not is_instance_valid(stage) or not stage.is_ancestor_of(node):
		return -1.
	var runtime: Variant = opening.get("_audio")
	if not is_instance_valid(runtime) or not runtime.has_method("player"):
		return -1.
	var player: AudioStreamPlayer = runtime.player("bgm")
	if not is_instance_valid(player) or player.stream == null:
		return -1.
	if not player.playing and not player.stream_paused:
		return -1.
	var tag := str(runtime.current_paths.get("bgm",""))
	var at := player.get_playback_position()
	# Avoid a mix-block sawtooth. Freeze the correction while paused.
	if Engine.has_meta(&"wingless_movie_recording"):
		_output_latency = 0.
	elif _output_latency < 0. or _last_stage != stage.get_instance_id():
		_output_latency = maxf(0.,AudioServer.get_output_latency())
	if not player.stream_paused and not Engine.has_meta(&"wingless_movie_recording"):
		at += AudioServer.get_time_since_last_mix()
	at = maxf(0.,at-_output_latency)
	if scene == "p02_01a.sob" and runtime.bgm_track == 52 and tag == CLOCK_52:
		# 144 beats in 61.7143 s, with the accent just before the grid.
		return _remember(stage,scene,at * (140./60.) + .040)
	if scene == "p02_01e.sob" and runtime.bgm_track == 49:
		if tag == INTRO_49:
			return _remember(stage,scene,at * (10./5.7266875))
		if tag == CLOCK_49:
			var beat := fposmod(at * (240./137.7451875),240.)
			var index := beat * .125 + .5
			var k := int(index)
			var drift := lerpf(float(DRIFT_49[k]),float(DRIFT_49[k+1]),index-float(k))
			return _remember(stage,scene,10. + beat - drift)
	return -1.

static func _clock_usec() -> int:
	if Engine.has_meta(&"wingless_movie_recording"):
		return floori(float(Engine.get_frames_drawn()) * (1000000.0/60.0))
	return Time.get_ticks_usec()
