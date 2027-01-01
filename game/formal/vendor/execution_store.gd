extends "res://execution_index.gd"
const Refusal := preload("res://formal/otr_refusal.gd")

const Manuscript := preload("res://formal/manuscript.gd")
const OT_TITLE_TEXT_FILE := "工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/剧本/scene_ot.jsonl"
const OT_TITLE_TEXT_WINDOWS := {
	"e2138d43a454821a9542733881211a8ea5e17785f45599c9b84b95390a9cbed7": [1573, 31838, "da9872c544e979468da9c9bd66d81a250911ea74e15b49033e3ea49f587f8c6c"],
	"cc47004822c9cb1fc2bfd04070d7a3ff89a9e2f7685be93e2585fde3deab8dad": [25155009, 212708, "396805a64cdca1b8c67c9bb9d3e6827967c61c248a160240a71e2dac7fcac94a"],
}
const NP_R10_SHA := "528a2c9de65cad52d4759383f6c04df24a701bb93b9a2f6a0268e65776ff3733"

var _np_r10_view: RefCounted


# A projection can add, delete or replace steps after validation. Key the
# accelerator by the actual array, never only by scene ID or saved cursor.
var _indexed_steps: Array = []
var _step_positions := {}
var _indexed_count := -1


func _clear_manifest() -> void:
	super()
	_np_r10_view = null
	_indexed_steps = []
	_step_positions = {}
	_indexed_count = -1


func open_manifest(path: String, text_root: String) -> bool:
	return _open_index(path, text_root)


func install_np_r10_view(view: RefCounted) -> void:
	_np_r10_view = view


func load_scene(source: String, scene: String, revision := "") -> Dictionary:
	last_error = ""
	if not revision.is_empty():
		if source != "NP" or revision != NP_R10_SHA or _np_r10_view == null:
			return _fail_object("Unknown execution view: %s / %s" % [source, revision])
		var projected: Variant = _np_r10_view.call("load_scene", scene)
		if not projected is Dictionary or not is_same(projected.get("np_r10_sha256"), revision):
			return _fail_object("NP r10 scene is outside the admitted graph: %s" % scene)
		return _validate_scene(projected, source, scene, scene)
	return _load_scene(source, scene, {})


func _position(steps: Array, step_id: String) -> int:
	if is_same(_indexed_steps, steps) and _indexed_count == steps.size():
		var hit: int = _step_positions.get(step_id, -1)
		if hit >= 0:
			var found: Variant = steps[hit]
			if found is Dictionary and is_same(found.get("id"), step_id):
				return hit
	_indexed_steps = steps
	_indexed_count = steps.size()
	_step_positions = {}
	for i in steps.size():
		var step: Variant = steps[i]
		if not step is Dictionary or not step.get("id") is String:
			_indexed_count = -1
			return -1
		var key: String = step.id
		if not _step_positions.has(key):
			_step_positions[key] = i
	return _step_positions.get(step_id, -1)


func step_at(scene: Dictionary, step_id: String) -> Dictionary:
	last_error = ""
	var steps: Variant = scene.get("steps")
	if not steps is Array:
		return _fail_object("Missing scene steps")
	var index := _position(steps, step_id)
	if index >= 0:
		return steps[index]
	return _fail_object("Unknown step: %s" % step_id)


func next_reference(scene: Dictionary, step_id: String, option_id: String = "") -> Dictionary:
	last_error = ""
	var steps: Variant = scene.get("steps")
	if not steps is Array:
		return _fail_object("Missing scene steps")
	var index := _position(steps, step_id)
	if index >= 0:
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
				if scene.get("np_r10_sha256") == NP_R10_SHA:
					return _checked_target(step.get("np_next"))
				if index + 1 >= steps.size():
					return _fail_object("Missing terminal step after: %s" % step_id)
				return {"source": scene["source"], "scene": scene["scene"], "step": steps[index + 1]["id"]}
	return _fail_object("Unknown step: %s" % step_id)


func _verify_destination(checked: Dictionary, scene: Dictionary) -> Dictionary:
	var revision: Variant = scene.get("np_r10_sha256", "")
	if not revision is String:
		return _fail_object("Invalid execution view")
	var destination := load_scene(checked["source"], checked["scene"], revision)
	if destination.is_empty():
		return {}
	if checked.has("step") and step_at(destination, checked["step"]).is_empty():
		return {}
	return checked


func read_line(scene: Dictionary, step: Dictionary) -> Dictionary:
	last_error = ""
	if not is_same(step.get("kind"), "line") or not _has_strings(scene, ["source", "scene"]) or not _has_strings(step, ["id"]):
		return _fail_object("Invalid execution line identity")
	var row := Manuscript.line(scene.source, scene.scene, step.id)
	if row.is_empty():
		return _fail_object(Manuscript.last_error)
	if row.text.is_empty():
		return _fail_object("脚本空位不能当作台词 " + row.id)
	if step.has("otr_refusal"):
		var result := Refusal.read(scene, step, row)
		return result if not result.is_empty() else _fail_object("亚衣拒绝支原位核对失败。")
	var body := _evidence_line(scene, step)
	if body.is_empty():
		return {}
	if not Manuscript.legacy_matches(row, body.text, body.speaker):
		return _fail_object("剧本原位与执行依据不一致 " + row.id)
	Manuscript.apply_line(body, row)
	return body


func _window_digest(reference: Dictionary) -> String:
	var expected: String = reference["sha256"]
	if reference["file"] == OT_TITLE_TEXT_FILE:
		# Two length-preserving text corrections keep the published execution and stage pins valid.
		var revision: Array = OT_TITLE_TEXT_WINDOWS.get(expected, [])
		if not revision.is_empty() and int(reference.offset) == revision[0] and int(reference.length) == revision[1]:
			expected = revision[2]
	return expected


func _visible_line(text: Variant, speaker: Variant, step: Dictionary) -> Dictionary:
	var result := super(text, speaker, step)
	if not result.is_empty() and step.get("np_line") is Dictionary:
		result["np_line"] = step["np_line"].duplicate(true)
	return result
