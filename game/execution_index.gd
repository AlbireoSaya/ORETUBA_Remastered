@abstract
extends RefCounted
## Shared execution index and manuscript checks. The Prelude and formal
## stores own their scene registration rules, projections and step lookups.
const FastData := preload("res://fast/data.gd")

const SCHEMA := "vn-execution/1"
const STEP_KINDS := ["line", "action", "parallel", "choice", "jump", "branch", "dispatch", "call", "return", "end", "blocked"]

var last_error := ""
var _pack_root := ""
var _text_root := ""
var _entry: Dictionary = {}
var _scene_files: Dictionary = {}
var _cached_text_ref: Dictionary = {}
var _cached_text: Dictionary = {}
var _reader := preload("res://fast/manuscript.gd").new()


@abstract func step_at(scene: Dictionary, step_id: String) -> Dictionary
@abstract func _verify_destination(checked: Dictionary, scene: Dictionary) -> Dictionary


# A failed reload must revoke the old entry, scene table and text window.
func _clear_manifest() -> void:
	_reader.reset()
	_pack_root = ""
	_text_root = ""
	_entry = {}
	_scene_files = {}
	_cached_text_ref = {}
	_cached_text = {}


func _open_index(path: String, text_root: String, expected_sha: String = "") -> bool:
	_clear_manifest()
	last_error = ""
	var manifest := _read_object(path, expected_sha)
	if not is_same(manifest.get("schema"), SCHEMA) or not manifest.get("scenes") is Array:
		return _fail("Invalid execution manifest: %s" % path)
	if not _is_target(manifest.get("entry")) or not manifest["entry"].has("step"):
		return _fail("Manifest entry must name a source, scene, and step")
	var entries: Dictionary = {}
	for item in manifest["scenes"]:
		if not item is Dictionary or not _has_strings(item, ["source", "scene", "file"]):
			return _fail("Invalid scene index record")
		if not item.get("sha256", "") is String:
			return _fail("Invalid scene digest: %s" % item["file"])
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
	_scene_files = entries
	return true


func entry() -> Dictionary:
	return _entry.duplicate(true)


func _load_scene(source: String, scene: String, ids: Dictionary) -> Dictionary:
	last_error = ""
	var entry_data: Dictionary = _scene_files.get(source, {}).get(scene, {})
	if entry_data.is_empty():
		return _fail_object("Unknown scene: %s / %s" % [source, scene])
	var path: String = entry_data["file"]
	var data := _read_object(_pack_root.path_join(path), entry_data["sha256"])
	if data.is_empty() and not last_error.is_empty():
		return {}
	return _validate_scene(data, source, scene, path, ids)


func _validate_scene(data: Dictionary, source: String, scene: String, path: String, ids: Dictionary = {}) -> Dictionary:
	if not is_same(data.get("schema"), SCHEMA) or not is_same(data.get("source"), source) or not is_same(data.get("scene"), scene):
		return _fail_object("Scene identity differs from the manifest: %s" % path)
	if not data.get("steps") is Array or not _has_strings(data, ["entry"]):
		return _fail_object("Scene has no valid step sequence: %s" % path)
	var steps: Array = data["steps"]
	for index in range(steps.size()):
		var step: Variant = steps[index]
		if not step is Dictionary or not _has_strings(step, ["id", "kind"]) or step["kind"] not in STEP_KINDS:
			return _fail_object("Malformed scene step: %s" % str(step))
		if ids.has(step["id"]):
			return _fail_object("Duplicate step ID: %s" % step["id"])
		ids[step["id"]] = index
	if not ids.has(data["entry"]):
		return _fail_object("Scene entry step does not exist: %s" % path)
	return data


func _route_target(step: Dictionary, option_id: String) -> Dictionary:
	var step_id: String = step["id"]
	var choice: bool = step["kind"] == "choice"
	var routes: Variant = step.get("options" if choice else "cases")
	if routes is Array:
		for route: Variant in routes:
			if not route is Dictionary or not _has_strings(route, ["id"]):
				return _fail_object("Invalid route in step: %s" % step_id)
			if route["id"] == option_id:
				return _checked_target(route.get("target"))
	if choice:
		return _fail_object("Choice needs a valid option ID: %s" % step_id)
	return _fail_object("Branch needs a case selected by the host: %s" % step_id)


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
	var allowed: Variant = request.get("candidates")
	if request["kind"] == "call":
		if not _is_target(request.get("target")) or not _is_target(request.get("resume")):
			return _fail_object("Missing call or resume destination")
		allowed = [request["target"], request["resume"]]
	if request["kind"] == "branch":
		return _fail_object("Use the branch case ID returned by the host")
	if not allowed is Array or not allowed.has(checked):
		return _fail_object("Host target lies outside the recorded control destinations")
	return _verify_destination(checked, scene)


func accept_host_return(scene: Dictionary, step_id: String, target: Dictionary,
		active_frame: Dictionary, observed_frame: Dictionary) -> Dictionary:
	var request := control_request(scene, step_id)
	if request.get("kind") != "return":
		return _fail_object("The step is not a native return")
	var checked := _checked_target(target)
	if checked.is_empty():
		return {}
	var allowed: Variant = request.get("candidates")
	if not allowed is Array or not allowed.has(checked):
		return _fail_object("Return target is outside the recorded caller destinations")
	var frame_keys := ["epoch", "visit_id", "stack_frame_id"]
	if not _has_strings(active_frame, frame_keys) or not _has_strings(observed_frame, frame_keys):
		return _fail_object("Return needs the active and observed caller-frame identities")
	for field in frame_keys:
		if active_frame[field] != observed_frame[field]:
			return _fail_object("Return refers to another visit or caller frame")
	var callee := {"source": scene["source"], "scene": scene["scene"]}
	for frame in [active_frame, observed_frame]:
		if not frame.get("callee") is Dictionary or frame.callee != callee:
			return _fail_object("Return references a different callee")
		if not frame.get("resume") is Dictionary or frame.resume != checked:
			return _fail_object("Return did not observe the saved caller resume position")
	return _verify_destination(checked, scene)


func plan_ot_choice(scene: Dictionary, step_id: String, flow: Object, epoch: String, row: int,
		flags: Dictionary, live_row_enabled: bool) -> Dictionary:
	var request := control_request(scene, step_id)
	if not is_same(request.get("resolver"), "ot.plan_choice") or not is_instance_valid(flow) \
			or not flow.has_method("plan_ot_choice"):
		return _fail_object("The step needs a different host resolver")
	var args: Variant = request.get("args")
	if not args is Dictionary or not _has_strings(args, ["node_id"]) or not _is_whole(args.get("menu_offset")) \
			or not request.get("candidates") is Array:
		return _fail_object("Invalid choice menu: %s" % step_id)
	var plan: Variant = flow.call("plan_ot_choice", epoch, args["node_id"], int(args["menu_offset"]), row,
		flags, live_row_enabled)
	if not plan is Dictionary or not _has_strings(plan, ["target"]):
		return _fail_object("The live menu does not admit this choice")
	for candidate in request["candidates"]:
		if not _is_target(candidate):
			return _fail_object("Invalid choice destination: %s" % step_id)
		if "%s:%s" % [candidate["source"], candidate["scene"]] == plan["target"]:
			var target := accept_host_target(scene, step_id, candidate)
			if target.is_empty():
				return {}
			var result: Dictionary = plan.duplicate()
			result["target"] = target
			return result
	return _fail_object("Original choice target is outside the execution pack")


func read_line(scene: Dictionary, step: Dictionary) -> Dictionary:
	return _evidence_line(scene, step)


# The formal store also checks the translated row before presenting it.
func _evidence_line(scene: Dictionary, step: Dictionary) -> Dictionary:
	last_error = ""
	if not is_same(step.get("kind"), "line"):
		return _fail_object("Text can only be read from a line step")
	if _has_strings(step, ["text"]) and step.get("speaker") is String:
		return _visible_line(step["text"], step["speaker"], step)
	if not step.get("line_ref") is Dictionary:
		return _fail_object("Line has no manuscript reference")
	var reference: Dictionary = step["line_ref"]
	if reference.has("file"):
		if not _has_strings(reference, ["text_field"]):
			return _fail_object("Missing manuscript text field")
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
	if not _has_strings(text_source, ["legacy_scene_id"]) or not is_same(document.get("scene_id"), text_source.legacy_scene_id) \
			or not document.get("lines") is Array:
		return _fail_object("Manuscript scene identity differs from the index")
	var seq = reference.get("seq")
	if not _is_whole(seq) or seq < 1 or seq > document["lines"].size():
		return _fail_object("Manuscript sequence is outside its scene")
	var line: Variant = document["lines"][int(seq) - 1]
	if not line is Dictionary:
		return _fail_object("Invalid manuscript row")
	for key in ["seq", "lineno", "index"]:
		# Some legacy lines explicitly carry a null index in both records.
		if key == "index" and reference.has(key) and line.has(key) and reference[key] == null and line[key] == null:
			continue
		if not _is_whole(reference.get(key)) or not _is_whole(line.get(key)) or line[key] != reference[key]:
			return _fail_object("Manuscript row identity differs: %s" % key)
	return _visible_line(line.get("cn"), line.get("speaker"), step)


func read_native_line(scene: Dictionary, step_id: String) -> Dictionary:
	last_error = ""
	var lines: Variant = scene.get("native_lines")
	if lines is Array:
		for step: Variant in lines:
			if not step is Dictionary or not step.get("id") is String:
				return _fail_object("Invalid native line")
			if step["id"] == step_id:
				return read_line(scene, step)
	return _fail_object("Native line is not admitted for this scene: %s" % step_id)


func _window_digest(reference: Dictionary) -> String:
	return reference["sha256"]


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
	if offset > file.get_length() or length > file.get_length() - int(offset):
		return _fail_object("Manuscript byte window exceeds the file")
	file.seek(int(offset))
	var bytes := file.get_buffer(int(length))
	var hash := HashingContext.new()
	hash.start(HashingContext.HASH_SHA256)
	hash.update(bytes)
	if bytes.size() != int(length) or hash.finish().hex_encode() != _window_digest(reference):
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
