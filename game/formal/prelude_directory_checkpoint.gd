extends "res://formal/prelude_opening.gd"
## Prepare a directory rewind in independent source and device owners. Stage
## materialization runs under a hidden canvas and all its audio stays paused.

# Only these exact registry bytes attest the two unused entry projections.
const PROBED_REGISTRY_SHA := "e0339d45ce0aae9aa65b6dc336e5fdea5047b47a2d27df631a14db3cef94bdc6"

var _preparing_directory := false
var _confirmed_checkpoint: Dictionary
var _prepared_line: Dictionary
var _scratch: CanvasLayer


# gameinit checks the opening script before dispatching the selected chapter.
# This private owner never enters buru01. Its compiled registry pins the exact
# execution, stage and external routing data accepted by the full registration.
# An ordinary opening still registers the scene and builds its runnable cursor.
func _opening_script_ready() -> bool:
	if not _preparing_directory or Shell.REG_SHA != PROBED_REGISTRY_SHA:
		return super._opening_script_ready()
	var reference: Variant = _confirmed_checkpoint.get("reference")
	if reference is Dictionary and reference.get("scene") is String:
		_shell.start_checkpoint_read(reference.scene)
	_pictures.start_checkpoint_background(_confirmed_checkpoint)
	var entry: Dictionary = _shell.scene_index.get(SCENE, {})
	if (entry.get("execution", {}).get("sha256") != "d0cc3b969e418e25d7100ce639b082ba885cd284ac0f3c18b3cf6e33cbf00b13"
			or entry.get("stage_program", {}).get("sha256") != "4bd7507ecf0b4d0ac61d75e757b8177d3d0414ee749990e65e0da58003d99065"):
		return super._opening_script_ready()
	return (not _shell._configured_registry_path.is_empty() and FastIntegrity.file(_shell._configured_registry_path) == Shell.REG_SHA
		and entry.source_sha256 == _contract.sites.buru01["0"].source_sha256
		and _shell._pin(entry.execution) and _shell._pin(entry.stage_program)
		and _shell._pin(_shell.registry.execution_manifest)
		and _shell._pin(_shell.registry.external_owner_override_review.review)
		and _shell._pin(_shell.registry.external_owner_override_review.source_program))


# An already-read line in a later scene uses the chapter entry solely for
# MAIN's H0. Verify its exact source inputs here. The target is separately
# registered, and the named original call and return are still executed.
func _unentered_checkpoint_chapter(chapter: String, checkpoint: Dictionary) -> Dictionary:
	if (not _preparing_directory or not is_instance_valid(_scratch) or _canvas != _scratch
			or is_instance_valid(_stage) or chapter != "p01_01a.sob" or Shell.REG_SHA != PROBED_REGISTRY_SHA
			or not checkpoint.get("stage") is Dictionary or not checkpoint.get("audio") is Dictionary
			or _checkpoint_item(checkpoint, _product_row).is_empty() or checkpoint.reference.scene == chapter):
		return {}
	var entry: Dictionary = _shell.scene_index.get(chapter, {})
	if (entry.get("stage_adapter") != "p01" or entry.get("stage_program", {}).get("sha256") !=
			"1f913386184f5f29e33a67607aee675ef5140ccf254f70cb1ad0e9a49e9e0654"
			or FastIntegrity.file(_shell._configured_registry_path) != PROBED_REGISTRY_SHA
			or not _shell._pin(entry.stage_program) or not _shell._pin(entry.execution)
			or not _shell._pin(_shell.registry.mapping) or not _shell._pin(_shell.registry.execution_manifest)):
		return {}
	var adapter := load("res://candidate_stage_p01.gd") as Script
	if adapter == null or not adapter.can_instantiate() or adapter.get_base_script() == null:
		return {}
	var pins: Dictionary = adapter.get_base_script().get_script_constant_map().get("ProgramPins", {})
	var pin: Dictionary = pins.get(chapter, {})
	if (pin.get("sha256") != entry.stage_program.sha256 or pin.get("row_count") != entry.stage_rows
			or pin.get("source_sha256") != entry.source_sha256):
		return {}
	return {"ok": true, "scene": chapter, "source_sha256": entry.source_sha256, "entry": entry.entry}


func _defer_chapter_stage(checkpoint: Dictionary) -> bool:
	if (not _preparing_directory or not is_instance_valid(_scratch) or _canvas != _scratch
			or is_instance_valid(_stage) or not checkpoint.get("stage") is Dictionary
			or not checkpoint.get("audio") is Dictionary or _checkpoint_item(checkpoint, _product_row).is_empty()):
		return false
	var scene: String = _shell.scene_name
	var origin: Dictionary = _shell.scene_index.get(scene, {})
	var adapter: String = origin.get("stage_adapter", "")
	if adapter not in ["p01", "p020304", "02", "03"]:
		return false
	# The chapter entry is still an admitted source frame. These adapters
	# validate the program and open the mapping before building their local table.
	var script := load("res://candidate_stage_%s.gd" % adapter) as Script
	if script == null or not script.can_instantiate() or script.get_base_script() == null:
		return false
	var pins: Dictionary = script.get_base_script().get_script_constant_map().get("ProgramPins", {})
	var pin: Dictionary = pins.get(scene, {})
	if (pin.is_empty() or pin.source_sha256 != origin.source_sha256
			or pin.sha256 != origin.stage_program.sha256 or pin.row_count != _shell.stage_rows.size()
			or not _shell._pin(origin.stage_program)):
		return false
	var program: Variant = JSON.parse_string(FileAccess.get_file_as_string(_shell.base.path_join(origin.stage_program.file)))
	if (not program is Dictionary or program.get("schema") != "prelude-source-stage-program/1"
			or program.get("scene") != scene or program.get("source_sha256") != pin.source_sha256):
		return false
	var mapping_path: String = _shell.base.path_join(_shell.registry.mapping.file)
	var mapping := FileAccess.open(mapping_path, FileAccess.READ)
	if mapping == null:
		return false
	mapping.close()
	return not pin.has("mapping_sha256") or (program.get("mapping_sha256") == pin.mapping_sha256
		and FastIntegrity.file(mapping_path) == pin.mapping_sha256)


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
	_confirmed_checkpoint = mark
	_preparing_directory = true
	var directory_shell:=_shell
	directory_shell.start_directory_read(paths.source,mark)
	await begin(paths.source, data_root, paths.opening, _scratch, label, profile, allowed)
	directory_shell.finish_directory_read()
	if directory_shell!=_shell:directory_shell.discard_checkpoint_read()
	_shell.discard_checkpoint_read()
	_pictures.discard_checkpoint_background()
	_confirmed_checkpoint = {}
	_preparing_directory = false
	source_state_changed.disconnect(accept)
	return not _prepared_line.is_empty() and _active and _paused


func close() -> void:
	_shell.finish_directory_read()
	_shell.discard_checkpoint_read()
	_pictures.discard_checkpoint_background()
	super.close()


func _exit_tree() -> void:
	_shell.finish_directory_read()
	_shell.discard_checkpoint_read()
	_pictures.discard_checkpoint_background()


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
