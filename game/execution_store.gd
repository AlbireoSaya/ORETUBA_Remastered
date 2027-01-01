extends "res://execution_index.gd"
## Prelude openings bind a scene and its immutable step lookup to the
## approved registry. A reload clears that scene but keeps registration on.
var _registered_access := false
var _registered_scene: Dictionary = {}
var _registered_steps: Dictionary = {}


func _clear_manifest() -> void:
	super()
	clear_registered_scene()


func open_manifest(path: String, text_root: String, expected_sha: String = "") -> bool:
	return _open_index(path, text_root, expected_sha)


func clear_registered_scene() -> void:
	_registered_scene = {}
	_registered_steps = {}


func load_registered_scene(source: String, scene: String, path: String, expected_sha: String) -> Dictionary:
	_registered_access = true
	clear_registered_scene()
	last_error = ""
	var manifest_row: Dictionary = _scene_files.get(source, {}).get(scene, {})
	if expected_sha.length() != 64 or manifest_row.get("sha256") != expected_sha \
			or _pack_root.path_join(manifest_row["file"]).simplify_path() != path.simplify_path():
		return _fail_object("Scene registration differs from the execution manifest: %s" % scene)
	var step_index: Dictionary = {}
	var document := _load_scene(source, scene, step_index)
	if document.is_empty():
		return {}
	if not preload("res://fast/seal.gd").apply(document,false):_freeze_value(document)
	step_index.make_read_only()
	_registered_scene = document
	_registered_steps = step_index
	return document


func _freeze_value(value: Variant) -> void:
	if value is Dictionary:
		for key in value:
			_freeze_value(value[key])
		value.make_read_only()
	elif value is Array:
		for item in value:
			_freeze_value(item)
		value.make_read_only()


func load_scene(source: String, scene: String) -> Dictionary:
	return _load_scene(source, scene, {})


func _is_registered_scene(scene: Dictionary) -> bool:
	return not _registered_scene.is_empty() and is_same(scene, _registered_scene)


func _find_step_index(scene: Dictionary, step_id: String) -> int:
	if _is_registered_scene(scene):
		return _registered_steps.get(step_id, -1)
	var steps: Variant = scene.get("steps")
	if not steps is Array:
		return -1
	for index in steps.size():
		var step: Variant = steps[index]
		if not step is Dictionary or not step.get("id") is String:
			return -1
		if step.id == step_id:
			return index
	return -1


func step_at(scene: Dictionary, step_id: String) -> Dictionary:
	last_error = ""
	var index := _find_step_index(scene, step_id)
	if index < 0:
		return _fail_object("Unknown step: %s" % step_id)
	return scene["steps"][index]


func next_reference(scene: Dictionary, step_id: String, option_id: String = "") -> Dictionary:
	last_error = ""
	var index := _find_step_index(scene, step_id)
	if index < 0:
		return _fail_object("Unknown step: %s" % step_id)
	var steps: Array = scene["steps"]
	var step: Dictionary = steps[index]
	match step["kind"]:
		"end", "blocked":
			return {}
		"jump":
			return _checked_target(step.get("target"))
		"choice", "branch":
			return _route_target(step, option_id)
		"dispatch", "call", "return":
			return _fail_object("Host control is required before leaving: %s" % step_id)
		_:
			if index + 1 >= steps.size():
				return _fail_object("Missing terminal step after: %s" % step_id)
			return {"source": scene["source"], "scene": scene["scene"], "step": steps[index + 1]["id"]}


func control_request(scene: Dictionary, step_id: String) -> Dictionary:
	if _registered_access and not _is_registered_scene(scene):
		return _fail_object("Host control requires the registered execution scene")
	return super(scene, step_id)


func _verify_destination(checked: Dictionary, scene: Dictionary) -> Dictionary:
	var destination := scene
	if not _is_registered_scene(scene) or checked["source"] != scene["source"] or checked["scene"] != scene["scene"]:
		destination = load_scene(checked["source"], checked["scene"])
	if destination.is_empty():
		return {}
	if checked.has("step") and step_at(destination, checked["step"]).is_empty():
		return {}
	return checked
