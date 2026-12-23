extends "res://formal/prelude_opening.gd"
## Prepare a directory rewind in independent source and device owners. Stage
## materialization runs under a hidden canvas and all its audio stays paused.

var _preparing_directory := false
var _prepared_line: Dictionary
var _scratch: CanvasLayer


func prepare_directory_checkpoint(data_root: String, profile: Dictionary, allowed: Dictionary,
		reader: RichTextLabel) -> bool:
	var paths := roots(data_root)
	var mark: Dictionary = allowed.get("read_checkpoint", {})
	if paths.is_empty() or mark.is_empty() or is_instance_valid(_scratch):
		return false
	_scratch = CanvasLayer.new()
	_scratch.hide()
	add_child(_scratch)
	var dialogue := Control.new()
	_scratch.add_child(dialogue)
	var label := RichTextLabel.new()
	label.add_theme_font_override("normal_font", reader.get_theme_font("normal_font"))
	dialogue.add_child(label)

	var accept := func(state: Dictionary) -> void:
		if state.get("kind") == "line" and state.get("prelude_restored") == true 				and state.get("reference") == mark.get("reference"):
			_prepared_line = state
	source_state_changed.connect(accept)
	_preparing_directory = true
	await begin(paths.source, data_root, paths.opening, _scratch, label, profile, allowed)
	_preparing_directory = false
	source_state_changed.disconnect(accept)
	return not _prepared_line.is_empty() and _active and _paused


func _prepare_audio() -> bool:
	if not super._prepare_audio():
		return false
	if _preparing_directory:
		set_paused(true)
	return true


func mount_directory_checkpoint(canvas: CanvasLayer, reader: RichTextLabel) -> bool:
	var dialogue := reader.get_parent() as Control
	if (_prepared_line.is_empty() or not is_instance_valid(_scratch) or not _active or not _paused
			or not is_instance_valid(_stage) or _stage.get_parent() != _scratch
			or not is_instance_valid(canvas) or not canvas.is_inside_tree() or not reader.is_inside_tree()
			or not is_instance_valid(_finish) or not _finish.adopt(_stage, dialogue, _audio)):
		return false
	_stage.hide()
	_stage.reparent(canvas, false)
	_canvas = canvas
	_message = reader
	_dialogue = dialogue
	_fit_stage()
	_scratch.queue_free()
	_scratch = null
	return true


func publish_directory_checkpoint() -> void:
	var restored := _prepared_line
	_prepared_line = {}
	_stage.show()
	source_state_changed.emit(restored)
