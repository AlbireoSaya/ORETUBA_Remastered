extends Node
## Godot owns these real resources. Their retirement is a source-compatible
## lifecycle, rather than an implementation of the original device internals.

var _stage: Control
var _dialogue: Control
var _audio: Node
var _surfaces: Array[Control] = []
var _presses := {}
var _accept_input := false


func adopt(stage: Control, dialogue: Control, audio: Node) -> bool:
	if not is_instance_valid(dialogue) or not is_instance_valid(audio) or not _bind_stage(stage):
		return false
	_dialogue = dialogue
	_audio = audio
	_presses.clear()
	_accept_input = true
	return true


func replace_stage(stage: Control) -> bool:
	# The same dialogue and audio owners continue receiving physical input.
	if (not _accept_input or not is_instance_valid(_stage)
			or not is_instance_valid(_dialogue) or not is_instance_valid(_audio)):
		return false
	return _bind_stage(stage)


func _bind_stage(stage: Control) -> bool:
	if not is_instance_valid(stage):
		return false
	var displays: Array = stage.get("displays")
	if displays.size() != 2 or displays[0] == displays[1]:
		return false
	for node: Variant in displays:
		if not node is TextureRect or not stage.is_ancestor_of(node) or not node.is_inside_tree():
			return false
	_stage = stage
	_surfaces.assign(displays)
	return true


func observe(event: InputEvent) -> void:
	if not _accept_input:
		return
	var key := ""
	if event is InputEventKey and not event.echo:
		key = "key/%d/%d" % [event.device, event.physical_keycode if event.physical_keycode != 0 else event.keycode]
	elif event is InputEventMouseButton and event.button_index in [MOUSE_BUTTON_LEFT, MOUSE_BUTTON_RIGHT]:
		key = "button/%d/%d" % [event.device, event.button_index]
	if not key.is_empty():
		if event.is_pressed() and not event.is_canceled():
			_presses[key] = true
		else:
			_presses.erase(key)


func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT:
		_presses.clear()


func retirement_state() -> Dictionary:
	if not is_instance_valid(_stage):
		return {}
	var frame: Dictionary = _stage.snapshot()
	var channels := []
	for name: String in _audio.players:
		var channel: AudioStreamPlayer = _audio.player(name)
		if is_instance_valid(channel) and channel.playing:
			channels.append(name)
	return {
		"motion_slots": frame.get("active_motion_slots", []),
		"transition": frame.get("transition_active", false),
		"quake": frame.get("quake_active", false),
		"background_tasks": frame.get("active_background_tasks", []),
		"actor_zoom_tasks": frame.get("active_actor_zooms", []),
		"audio_fades": _audio.fades.keys(),
		"audio_body_owned": not _audio.body_owner.is_empty(),
		"audio_pending": not _audio.pending.is_empty(),
		"audio_playing": channels,
		"held_input": _presses.keys(),
	}


func _is_busy(frame: Dictionary) -> bool:
	return (frame.transition or frame.quake or frame.audio_body_owned or frame.audio_pending
		or not frame.motion_slots.is_empty() or not frame.background_tasks.is_empty()
		or not frame.actor_zoom_tasks.is_empty() or not frame.audio_fades.is_empty() or not frame.held_input.is_empty())


func retire_from_wrapper(still_current: Callable) -> Dictionary:
	if not still_current.is_valid() or not still_current.call() or not is_instance_valid(_stage) or _surfaces.size() != 2:
		return {}
	var before := retirement_state()
	var steps := 0
	var state := before
	while _is_busy(state):
		await get_tree().process_frame
		if not still_current.call() or not is_instance_valid(_stage):
			return {}
		state = retirement_state()
		steps += 1
	var bound := []
	for surface: Control in _surfaces:
		if not is_instance_valid(surface) or not surface.is_inside_tree():
			return {}
		bound.append({"instance": surface.get_instance_id(), "panel_visible": surface.visible})
		surface.hide()
	_dialogue.hide()
	var focus := get_viewport().gui_get_focus_owner()
	if is_instance_valid(focus) and (_dialogue == focus or _dialogue.is_ancestor_of(focus)):
		focus.release_focus()
	var scene_id := _stage.get_instance_id()
	_stage.queue_free()
	await _stage.tree_exited
	if not still_current.call():
		return {}
	_surfaces.clear()
	_stage = null
	_accept_input = false
	_presses.clear()
	return {"ok": true, "basis": "godot_lifecycle_approximation", "before": before,
		"ready_for_return": state, "waited_frames": steps, "released_stage": scene_id,
		"released_surfaces": bound, "audio_untouched_active_channels": state.audio_playing}
