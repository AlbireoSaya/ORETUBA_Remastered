extends RefCounted
const FastData := preload("res://fast/data.gd")
const Refusal := preload("res://formal/otr_refusal.gd")

const Manuscript := preload("res://formal/manuscript.gd")
const SCHEMA := "vn-execution/1"
const OT_TITLE_TEXT_FILE := "工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/剧本/scene_ot.jsonl"
const OT_TITLE_TEXT_WINDOWS := {
	"e2138d43a454821a9542733881211a8ea5e17785f45599c9b84b95390a9cbed7": [1573, 31838, "da9872c544e979468da9c9bd66d81a250911ea74e15b49033e3ea49f587f8c6c"],
	"cc47004822c9cb1fc2bfd04070d7a3ff89a9e2f7685be93e2585fde3deab8dad": [25155009, 212708, "396805a64cdca1b8c67c9bb9d3e6827967c61c248a160240a71e2dac7fcac94a"],
}
const NP_R10_SHA := "528a2c9de65cad52d4759383f6c04df24a701bb93b9a2f6a0268e65776ff3733"
const STEP_KINDS := ["line", "action", "parallel", "choice", "jump", "branch", "dispatch", "call", "return", "end", "blocked"]

var last_error := ""
var _pack_root := ""
var _text_root := ""
var _entry: Dictionary = {}
var _scene_files: Dictionary = {}
var _cached_text_ref: Dictionary = {}
var _cached_text: Dictionary = {}
var _reader := preload("res://fast/manuscript.gd").new()
var _np_r10_view: RefCounted


func open_manifest(path: String, text_root: String) -> bool:
	_reader.reset()
	last_error = ""
	var manifest := _read_object(path)
	if manifest.get("schema") != SCHEMA or not manifest.get("scenes") is Array:
		return _fail("Invalid execution manifest: %s" % path)
	if not _is_target(manifest.get("entry")) or not manifest["entry"].has("step"):
		return _fail("Manifest entry must name a source, scene, and step")
	var entries: Dictionary = {}
	for item in manifest["scenes"]:
		if not item is Dictionary or not _has_strings(item, ["source", "scene", "file"]):
			return _fail("Invalid scene index record")
		if not _relative_file(item["file"]):
			return _fail("Scene file path must be relative: %s" % item["file"])
		var group: Dictionary = entries.get_or_add(item["source"], {})
		if group.has(item["scene"]):
			return _fail("Duplicate scene index: %s" % str(item))
		group[item["scene"]] = {"file": item["file"], "sha256": item.get("sha256", "")}
	var target: Dictionary = manifest["entry"]
	if not entries.get(target["source"], {}).has(target["scene"]):
		return _fail("Manifest entry points to an unknown scene")
	_pack_root = path.get_base_dir()
	_text_root = text_root
	_entry = target
	_indexed_steps = []
	_step_positions = {}
	_indexed_count = -1
	_scene_files = entries
	_cached_text_ref = {}
	_cached_text = {}
	return true


func entry() -> Dictionary:
	return _entry.duplicate(true)


func install_np_r10_view(view: RefCounted) -> void:
	_np_r10_view = view


func load_scene(source: String, scene: String, revision := "") -> Dictionary:
	last_error = ""
	if not revision.is_empty():
		if source != "NP" or revision != NP_R10_SHA or _np_r10_view == null:
			return _fail_object("Unknown execution view: %s / %s" % [source, revision])
		var projected: Dictionary = _np_r10_view.call("load_scene", scene)
		if projected.get("np_r10_sha256") != revision:
			return _fail_object("NP r10 scene is outside the admitted graph: %s" % scene)
		return _validate_scene(projected, source, scene, scene)
	var entry_data: Dictionary = _scene_files.get(source, {}).get(scene, {})
	if entry_data.is_empty():
		return _fail_object("Unknown scene: %s / %s" % [source, scene])
	var path: String = entry_data["file"]
	var data := _read_object(_pack_root.path_join(path), entry_data["sha256"])
	return _validate_scene(data, source, scene, path)


func _validate_scene(data: Dictionary, source: String, scene: String, path: String) -> Dictionary:
	if data.get("schema") != SCHEMA or data.get("source") != source or data.get("scene") != scene:
		return _fail_object("Scene identity differs from the manifest: %s" % path)
	if not data.get("steps") is Array or not _has_strings(data, ["entry"]):
		return _fail_object("Scene has no valid step sequence: %s" % path)
	var ids: Dictionary = {}
	for step in data["steps"]:
		if not step is Dictionary or not _has_strings(step, ["id", "kind"]) or step["kind"] not in STEP_KINDS:
			return _fail_object("Malformed scene step: %s" % str(step))
		if ids.has(step["id"]):
			return _fail_object("Duplicate step ID: %s" % step["id"])
		ids[step["id"]] = true
	if not ids.has(data["entry"]):
		return _fail_object("Scene entry step does not exist: %s" % path)
	return data


# A projection can add, delete or replace steps after validation. Key the
# accelerator by the actual array, never only by scene ID or saved cursor.
var _indexed_steps: Array = []
var _step_positions := {}
var _indexed_count := -1


func _position(steps: Array, step_id: String) -> int:
	if is_same(_indexed_steps, steps) and _indexed_count == steps.size():
		var hit: int = _step_positions.get(step_id, -1)
		if hit >= 0 and steps[hit].get("id") == step_id:
			return hit
	_indexed_steps = steps
	_indexed_count = steps.size()
	_step_positions = {}
	for i in steps.size():
		var key: String = steps[i]["id"]
		if not _step_positions.has(key):
			_step_positions[key] = i
	return _step_positions.get(step_id, -1)


func step_at(scene: Dictionary, step_id: String) -> Dictionary:
	last_error = ""
	var steps: Array = scene.get("steps", [])
	var index := _position(steps, step_id)
	if index >= 0:
		return steps[index]
	return _fail_object("Unknown step: %s" % step_id)


func next_reference(scene: Dictionary, step_id: String, option_id: String = "") -> Dictionary:
	last_error = ""
	var steps: Array = scene.get("steps", [])
	var index := _position(steps, step_id)
	if index >= 0:
		var step: Dictionary = steps[index]
		match step["kind"]:
			"end", "blocked":
				return {}
			"jump":
				return _checked_target(step.get("target"))
			"choice":
				for option in step.get("options", []):
					if option["id"] == option_id:
						return _checked_target(option.get("target"))
				return _fail_object("Choice needs a valid option ID: %s" % step_id)
			"branch":
				for candidate in step.get("cases", []):
					if candidate["id"] == option_id:
						return _checked_target(candidate.get("target"))
				return _fail_object("Branch needs a case selected by the host: %s" % step_id)
			"dispatch", "call", "return":
				return _fail_object("Host control is required before leaving: %s" % step_id)
			_:
				if scene.get("np_r10_sha256") == NP_R10_SHA:
					return _checked_target(step.get("np_next"))
				if index + 1 >= steps.size():
					return _fail_object("Missing terminal step after: %s" % step_id)
				return {"source": scene["source"], "scene": scene["scene"], "step": steps[index + 1]["id"]}
	return _fail_object("Unknown step: %s" % step_id)


func control_request(scene: Dictionary, step_id: String) -> Dictionary:
	var step := step_at(scene, step_id)
	if step.is_empty():
		return {}
	if step["kind"] not in ["branch", "dispatch", "return", "call"]:
		return _fail_object("Step is not host control: %s" % step_id)
	if step["kind"] in ["dispatch", "return"] and (
		not _has_strings(step, ["resolver"]) or not step.get("args") is Dictionary
	):
		return _fail_object("Missing host resolver or its arguments: %s" % step_id)
	return step.duplicate(true)


func accept_host_target(scene: Dictionary, step_id: String, target: Dictionary) -> Dictionary:
	var request := control_request(scene, step_id)
	if request.is_empty():
		return {}
	if request["kind"] == "return":
		return _fail_object("A return requires the observed caller frame")
	var checked := _checked_target(target)
	if checked.is_empty():
		return {}
	var allowed: Array = request.get("candidates", [])
	if request["kind"] == "call":
		allowed = [request["target"], request["resume"]]
	if request["kind"] == "branch":
		return _fail_object("Use the branch case ID returned by the host")
	if allowed.is_empty() or not allowed.has(checked):
		return _fail_object("Host target lies outside the recorded control destinations")
	return _verify_destination(checked, scene.get("np_r10_sha256", ""))


func accept_host_return(scene: Dictionary, step_id: String, target: Dictionary,
		active_frame: Dictionary, observed_frame: Dictionary) -> Dictionary:
	var request := control_request(scene, step_id)
	if request.get("kind") != "return":
		return _fail_object("The step is not a native return")
	var checked := _checked_target(target)
	if checked.is_empty():
		return {}
	var allowed: Array = request.get("candidates", [])
	if allowed.is_empty() or not allowed.has(checked):
		return _fail_object("Return target is outside the recorded caller destinations")
	var frame_keys := ["epoch", "visit_id", "stack_frame_id"]
	if not _has_strings(active_frame, frame_keys) or not _has_strings(observed_frame, frame_keys):
		return _fail_object("Return needs the active and observed caller-frame identities")
	for field in frame_keys:
		if active_frame[field] != observed_frame[field]:
			return _fail_object("Return refers to another visit or caller frame")
	var callee := {"source": scene["source"], "scene": scene["scene"]}
	if active_frame.get("callee") != callee or observed_frame.get("callee") != callee:
		return _fail_object("Return references a different callee")
	if active_frame.get("resume") != checked or observed_frame.get("resume") != checked:
		return _fail_object("Return did not observe the saved caller resume position")
	return _verify_destination(checked, scene.get("np_r10_sha256", ""))


func _verify_destination(checked: Dictionary, revision := "") -> Dictionary:
	var destination := load_scene(checked["source"], checked["scene"], revision)
	if destination.is_empty():
		return {}
	if checked.has("step") and step_at(destination, checked["step"]).is_empty():
		return {}
	return checked


func plan_ot_choice(scene: Dictionary, step_id: String, flow: Object, epoch: String, row: int,
		flags: Dictionary, live_row_enabled: bool) -> Dictionary:
	var request := control_request(scene, step_id)
	if request.get("resolver") != "ot.plan_choice" or not flow.has_method("plan_ot_choice"):
		return _fail_object("The step needs a different host resolver")
	var args: Dictionary = request["args"]
	var plan: Dictionary = flow.call("plan_ot_choice", epoch, args["node_id"], int(args["menu_offset"]), row,
		flags, live_row_enabled)
	if plan.is_empty():
		return _fail_object("The live menu does not admit this choice")
	for candidate in request["candidates"]:
		if "%s:%s" % [candidate["source"], candidate["scene"]] == plan["target"]:
			var target := accept_host_target(scene, step_id, candidate)
			if target.is_empty():
				return {}
			plan["target"] = target
			return plan
	return _fail_object("Original choice target is outside the execution pack")


func read_line(scene: Dictionary, step: Dictionary) -> Dictionary:
	last_error = ""
	if step.get("kind") != "line" or not _has_strings(scene, ["source", "scene"]) or not _has_strings(step, ["id"]):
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


# Only for source-evidence checks and controls that retain original operands.
func _evidence_line(scene: Dictionary, step: Dictionary) -> Dictionary:
	last_error = ""
	if step.get("kind") != "line":
		return _fail_object("Text can only be read from a line step")
	if _has_strings(step, ["text"]) and step.get("speaker") is String:
		return _visible_line(step["text"], step["speaker"], step)
	if not step.get("line_ref") is Dictionary:
		return _fail_object("Line has no manuscript reference")
	var reference: Dictionary = step["line_ref"]
	if reference.has("file"):
		var row := _read_text_window(reference)
		if row.is_empty():
			return {}
		var text: Variant = row
		for key in String(reference["text_field"]).split("."):
			if not text is Dictionary:
				return _fail_object("Manuscript field does not exist: %s" % reference["text_field"])
			text = text.get(key)
		var trailing = reference.get("trim_trailing")
		if text is String and trailing is String:
			text = text.trim_suffix(trailing)
		var field = reference.get("speaker_field")
		var speaker = step.get("speaker", row.get(field, "") if field is String else "")
		return _visible_line(text, speaker, step)
	var text_source = step.get("text_source", scene.get("text_source"))
	if not text_source is Dictionary:
		return _fail_object("Scene has no manuscript location")
	var document := _read_text_window(text_source)
	if document.is_empty():
		return {}
	if document.get("scene_id") != text_source["legacy_scene_id"] or not document.get("lines") is Array:
		return _fail_object("Manuscript scene identity differs from the index")
	var seq = reference.get("seq")
	if not _is_whole(seq) or seq < 1 or seq > document["lines"].size():
		return _fail_object("Manuscript sequence is outside its scene")
	var line: Dictionary = document["lines"][int(seq) - 1]
	for key in ["seq", "lineno", "index"]:
		if not reference.has(key) or not line.has(key) or line[key] != reference[key]:
			return _fail_object("Manuscript row identity differs: %s" % key)
	return _visible_line(line.get("cn"), line.get("speaker"), step)


func read_native_line(scene: Dictionary, step_id: String) -> Dictionary:
	last_error = ""
	for step in scene.get("native_lines", []):
		if step["id"] == step_id:
			return read_line(scene, step)
	return _fail_object("Native line is not admitted for this scene: %s" % step_id)


func _read_text_window(reference: Dictionary) -> Dictionary:
	if reference == _cached_text_ref and not _cached_text.is_empty():
		return _cached_text
	if not _has_strings(reference, ["file", "sha256"]) or not _relative_file(reference["file"]):
		return _fail_object("Invalid manuscript path or digest")
	var offset = reference.get("offset")
	var length = reference.get("length")
	if not _is_whole(offset) or not _is_whole(length) or offset < 0 or length <= 0:
		return _fail_object("Invalid manuscript byte window")
	var file := _reader.at(_text_root.path_join(reference["file"]))
	if file == null:
		return _fail_object("Cannot open manuscript: %s" % reference["file"])
	if int(offset) > file.get_length() or int(length) > file.get_length() - int(offset):
		return _fail_object("Manuscript byte window exceeds the file")
	file.seek(int(offset))
	var bytes := file.get_buffer(int(length))
	var hash := HashingContext.new()
	hash.start(HashingContext.HASH_SHA256)
	hash.update(bytes)
	var expected: String = reference["sha256"]
	if reference["file"] == OT_TITLE_TEXT_FILE:
		# Two length-preserving text corrections keep the published execution and stage pins valid.
		var revision: Array = OT_TITLE_TEXT_WINDOWS.get(expected, [])
		if not revision.is_empty() and int(offset) == revision[0] and int(length) == revision[1]:
			expected = revision[2]
	if bytes.size() != int(length) or hash.finish().hex_encode() != expected:
		return _fail_object("Manuscript changed. Rebuild the execution index for: %s" % reference["file"])
	var value = JSON.parse_string(bytes.get_string_from_utf8().trim_prefix("\ufeff"))
	if not value is Dictionary:
		return _fail_object("Manuscript byte window is not a JSON object")
	_cached_text_ref = reference.duplicate(true)
	_cached_text = value
	return value


func _visible_line(text: Variant, speaker: Variant, step: Dictionary) -> Dictionary:
	if not text is String or text.is_empty() or not speaker is String:
		return _fail_object("Manuscript text or speaker field is invalid")
	var result := {"text": text, "speaker": speaker}
	for key in ["voice", "voice_request", "voice_gate"]:
		if step.has(key):
			result[key] = step[key]
	if step.get("np_line") is Dictionary:
		result["np_line"] = step["np_line"].duplicate(true)
	return result


func _checked_target(target: Variant) -> Dictionary:
	if not _is_target(target):
		return _fail_object("Incomplete branch target")
	return target.duplicate(true)


func _is_target(value: Variant) -> bool:
	if not value is Dictionary or not _has_strings(value, ["source", "scene"]):
		return false
	if value.has("coordinate") or value.has("site"):
		return not value.has("step") and _has_strings(value, ["coordinate"]) and _is_whole(value.get("site")) and value["site"] >= 0
	return _has_strings(value, ["step"])


func _has_strings(value: Dictionary, keys: Array) -> bool:
	for key in keys:
		if not value.get(key) is String or value[key].strip_edges().is_empty():
			return false
	return true


func _relative_file(path: String) -> bool:
	if path.is_absolute_path() or ":" in path or "\\" in path:
		return false
	for part in path.split("/"):
		if part.is_empty() or part == "." or part == "..":
			return false
	return true


func _is_whole(value: Variant) -> bool:
	return value is int or (value is float and is_finite(value) and value == floorf(value))


func _read_object(path: String, expected_sha: String = "") -> Dictionary:
	var data: Variant = FastData.document(path, expected_sha)
	if data == null:
		if not expected_sha.is_empty():
			return _fail_object("Execution scene digest mismatch: %s" % path)
		return _fail_object("Cannot open execution JSON: %s" % path)
	if not data is Dictionary:
		return _fail_object("Execution JSON must be an object: %s" % path)
	return data


func _fail(message: String) -> bool:
	last_error = message
	return false


func _fail_object(message: String) -> Dictionary:
	last_error = message
	return {}
