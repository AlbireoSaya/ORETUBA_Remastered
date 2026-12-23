extends Control

# The two poses share a clock and a face. Only this screen owns its resources.
const Motion := preload("res://motion.gd")
const Uniform := preload("res://actor/rig/rig.gd")
const Shortcuts := preload("res://actor/shortcuts.gd")
const Voice := preload("res://actor/voice_playback.gd")
const Classroom := preload("res://actor/classroom.gdshader")
const ART := "res://art/actor/background/bg41.png"
const LOOP := 12.5
const POSE_DELAY := 0.150
# Account for the rounding of repeated 1/60 s clock advances at a cue.
const CLOCK_EPS := 1.0e-9
const CHANGE := 0.23
const EXPRESSIONS := 3

var _motion := Motion.new()
var _voice := Voice.new()
var _rig: Node2D
var _keys: Control
var _last: Dictionary = {}
var _paused := false
var _wire := false
var _automatic := true
var _first_frame := true

var _pose := 0
var _shown_pose := 0
var _pose_due := 0.0
var _expression := 0
var _prev_expression := 0
var _expression_at := -1.0
var _join: Dictionary = {}


func setup() -> bool:
	mouse_filter = Control.MOUSE_FILTER_STOP
	clip_contents = true
	var art := load(ART) as Texture2D
	if art == null:
		push_error("Missing classroom " + ART)
		return false
	var room := TextureRect.new()
	room.name = "Classroom"
	room.texture = art
	room.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	room.size = size
	room.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	room.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var lens := ShaderMaterial.new()
	lens.shader = Classroom
	room.material = lens
	add_child(room)
	_rig = Uniform.new()
	_rig.name = "Asuka"
	add_child(_rig)
	_rig.call("setup")
	_keys = Shortcuts.new()
	_keys.name = "Shortcuts"
	_keys.size = size
	_keys.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_keys.hide()
	add_child(_keys)
	_voice.setup(self, LOOP)
	visibility_changed.connect(_on_visibility_changed)
	_restart()
	_present(0.0)
	return true


func _on_visibility_changed() -> void:
	if not is_visible_in_tree():
		_voice.stop()


func _restart() -> void:
	_voice.restart(0.0, _voice.enabled)
	_motion = Motion.new()
	# Indoor light and air. The face layer takes its smile from the original
	# figure, so a CG-specific smiling cue must never suppress its blink.
	_motion.set_amount("smile", 0.0)
	_motion.set_amount("wind", 0.38)
	_join.clear()
	_pose = 0
	_shown_pose = 0
	_pose_due = 0.0
	_paused = false
	_automatic = true
	_first_frame = true


func _score(t: float) -> void:
	# Repeat the gestures without resetting the respiration or gaze oscillators.
	var x := fposmod(t, LOOP)
	var start := t - x
	# Rebuild the cue from the clock so seeking and replay need no timers.
	if x + CLOCK_EPS < 5.0:
		_pose = 0
		_shown_pose = 0
		_pose_due = start
	elif x + CLOCK_EPS < 10.0:
		_pose = 1
		_shown_pose = 0
		_pose_due = start + 5.0 + POSE_DELAY
	else:
		_pose = 0
		_shown_pose = 1
		_pose_due = start + 10.0 + POSE_DELAY

	if x < 2.15:
		_expression = 0
		_prev_expression = 0
		_expression_at = start - CHANGE
	elif x < 3.85:
		_expression = 2
		_prev_expression = 0
		_expression_at = start + 2.15
	elif x < 7.65:
		_expression = 1
		_prev_expression = 2
		_expression_at = start + 3.85
	else:
		_expression = 0
		_prev_expression = 1
		_expression_at = start + 7.65


func _change_expression(step: int, t: float) -> void:
	_automatic = false
	_expression = posmod(_expression + step, EXPRESSIONS)
	_expression_at = t - CHANGE if _paused else t
	_join.clear()
	var a := int(_last.prev_expression)
	var b := int(_last.expression)
	var blend := float(_last.expression_mix)
	_prev_expression = a if blend <= 0.0 else b
	if _paused or a == b or blend <= 0.0 or blend >= 1.0:
		return

	# Eyes and lips use asymmetric curves. Retain the same ordered pair even
	# when reversing, starting at its exact last blend instead of a still.
	var toward_b := b == _expression or (a != _expression and blend >= 0.40)
	_prev_expression = b if toward_b else a
	var end_blend := 1.0 if toward_b else 0.0
	var span := CHANGE * sqrt(absf(end_blend - blend))
	if _prev_expression != _expression:
		# For a third face, settle the dominant one within the first 55 ms
		# of this change. Only the latest destination survives a rapid tap.
		span = minf(span, 0.055)
	_join = {"a": a, "b": b, "blend": blend, "goal": end_blend, "until": t + span}


func _present(dt: float, shot: Dictionary = {}) -> void:
	var t: float = _motion.clock
	if _automatic:
		_score(t)
	var p := _motion.sample(t, dt, true, _wire)
	# A small lift of the mouth corners, independent of smiling-eye cues.
	p.smile = (1.0 - cos(1.18 * t + 0.21 * sin(0.74 * t))) * (0.146 + 0.024 * cos(0.59 * t))
	# The old portrait keeps breathing until the cue is due. Only the body
	# changes here. Expression, speech and eyelids follow the same live clock.
	if t + CLOCK_EPS >= _pose_due:
		_shown_pose = _pose
	var joined := float(_join.get("until", _expression_at))
	if t < joined:
		p.prev_expression = _join.a
		p.expression = _join.b
		p.expression_mix = lerpf(_join.blend, _join.goal, smoothstep(_expression_at, joined, t))
	else:
		p.prev_expression = _prev_expression
		p.expression = _expression
		p.expression_mix = 1.0 if _prev_expression == _expression else smoothstep(joined, _expression_at + CHANGE, t)
	if shot.has("expression"):
		p.prev_expression = int(shot.expression)
		p.expression_mix = 1.0
	p.mouth = _voice.sample(t)
	for key in shot:
		if p.has(key) and key != "t" and key != "dt":
			p[key] = shot[key]
	# Snapshots may pin a complete drawing to inspect a time on either side
	# of the cut. Legacy pose_mix input can only select the nearest endpoint.
	if shot.has("pose") or shot.has("pose_mix"):
		_pose = int(float(shot.get("pose", shot.get("pose_mix", 0))) >= 0.5)
		_shown_pose = _pose
		_pose_due = t
	p.pose = _pose
	p.pose_mix = float(_shown_pose)
	p.pose_pending = _shown_pose != _pose
	p.pose_wait = maxf(0.0, _pose_due - t) if p.pose_pending else 0.0
	p.mouth = clampf(float(p.mouth), 0.0, 1.0)
	_keys.call("set_voice", _voice.available and _voice.enabled)
	_rig.call("apply_frame", p)
	_last = p


func tick(delta: float) -> void:
	if _first_frame:
		_first_frame = false
		if not _paused:
			_voice.tick(_motion.clock)
		return
	if not _paused:
		var dt := minf(delta, 0.1)
		_motion.advance(dt, false)
		_voice.tick(_motion.clock)
		_present(dt)


func handle_key(key: int) -> void:
	var t: float = _motion.clock
	var dt := 0.0
	match key:
		KEY_LEFT, KEY_RIGHT:
			# Freeze the score at its current targets. The other gesture may
			# finish normally, and breathing and blinking keep their own clock.
			_change_expression(1 if key == KEY_RIGHT else -1, t)
		KEY_TAB:
			_automatic = false
			# Toggle the intent, so a second tap during the wait cancels it.
			# Pausing holds the deadline on the motion clock, including here.
			_pose = 1 - _pose
			_pose_due = t if _pose == _shown_pose else t + POSE_DELAY
		KEY_B:
			_motion.trigger("blink", _paused)
		KEY_F3:
			_wire = not _wire
		KEY_F4:
			_paused = not _paused
		KEY_PERIOD, KEY_KP_PERIOD:
			_paused = true
			dt = 1.0 / 60.0
			_motion.advance(dt, false)
		KEY_H:
			_keys.visible = not _keys.visible
		KEY_V:
			# Re-arm only the voice. Manual poses and a frozen frame survive.
			_voice.restart(t, not _voice.enabled)
		KEY_R:
			_restart()
		_:
			return
	if _paused:
		_voice.stop()
	_keys.call("set_paused", _paused)
	_present(dt)


func snapshot(values: Dictionary) -> void:
	_restart()
	_voice.restart(0.0, bool(values.get("voice", true)))
	_motion.clock = maxf(0.0, float(values.get("t", 0.0)))
	_paused = true
	_wire = bool(values.get("wire", false))
	_keys.visible = bool(values.get("hints", false))
	_keys.call("set_paused", true)
	_present(0.0, values)


func state() -> Dictionary:
	var result := _last.duplicate()
	result.merge(_voice.state(_motion.clock), true)
	result.merge({
		"ready": not _last.is_empty(), "auto": _automatic, "paused": _paused,
		"hints": _keys.visible, "expressions": EXPRESSIONS, "poses": 2,
		"background": ART,
	}, true)
	return result
