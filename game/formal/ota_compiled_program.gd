extends RefCounted
const FastArchive := preload("res://fast/archive.gd")

const BodyFormat := preload("res://formal/ota_body_format.gd")
const StateAdmission := preload("res://formal/ota_state_source_admission.gd")
const Author := preload("res://formal/ota_author_addendum.gd")
const ROOT := "ota-compiled-r01"
const INDEX_SHA := "bc41552563c262275ab58e3ba0c4b319dff0d8f7f886e9cca6a36aab5da9b7ca"
const TREE_SHA := "15b2541274d9397acfe1f75697ff9672514654be0853c6e3330a2230695df7c0"
const STAFF_SCENE_SHA := "f556b3a5fcbbaf595d0cf455381b984a6b71a97de0e040acaea1899fc9f39914"
const SYSTEM_SCENES := ["config1", "config2", "extra", "eyecatch", "func_lib", "gallery",
	"gameinit", "gamereset", "logo", "main", "movieplay", "navel04", "saveload", "title", "user_var"]
const VISUAL_OPS := [37, 38, 39, 40, 41, 42, 43, 45, 47, 48, 49, 50, 56, 57, 58, 59, 60, 61, 63, 64, 71, 74, 75, 76, 78, 79, 82, 86, 90, 92, 95, 96, 97, 99, 100, 104, 105, 106, 107, 108, 109, 110, 111]
const AUDIO_PENDING_OPS := [20, 116, 119, 120, 124, 125]
const AUDIO_PROMOTIONS := [20, 116, 120]
const PENDING_COMMANDS := ["ota.original_pending", "ota.native_graph.unimplemented", "ota.route13.unimplemented",
	"ota.route14.unimplemented", "ota.chapter_source_action_pending"]

static var _scenes: Dictionary = {}
static var _identity: Dictionary = {}
static var _manifest_path := ""


static func _clear_index() -> void:
	_scenes = {}
	_identity = {}
	_manifest_path = ""


static func read_index(directory: String) -> Dictionary:
	var path := directory.path_join(ROOT).path_join("manifest.json")
	var author := Author.configure(directory, path)
	if not author.ok:
		_clear_index()
		return author
	if _manifest_path == path and FastArchive.get_sha256(path) == INDEX_SHA:
		return {"ok": true, "scenes": _scenes}
	_clear_index()
	if not FastArchive.file_exists(path):
		return {"ok": true, "scenes": {}}
	if FastArchive.get_sha256(path) != INDEX_SHA:
		return {"ok": false, "error": "OTA 累计场表与冻结清单不符。"}
	var doc: Variant = JSON.parse_string(FastArchive.get_file_as_string(path))
	if not doc is Dictionary or doc.get("schema") != "vn-execution/1" or doc.get("scene_tree_sha256") != TREE_SHA:
		return {"ok": false, "error": "OTA 累计场树不匹配。"}
	var entries := {}
	for row: Dictionary in doc.get("scenes", []):
		var scene: String = row.scene
		if scene in SYSTEM_SCENES:
			continue
		var file: String = row.file
		if row.get("source") != "OTA" or entries.has(scene) or not file.begins_with("scenes/OTA-") \
				or file.get_file() != file.trim_prefix("scenes/") or not file.ends_with(".json"):
			return {"ok": false, "error": "OTA 累计场表存在无效的原场条目。"}
		entries[scene] = {"file": file, "sha256": row.sha256, "pack_root": path.get_base_dir()}
		entries[scene].make_read_only()
	if entries.size() != 172:
		return {"ok": false, "error": "OTA 累计场表缺少正文场。"}
	if entries.get("sr", {}).get("sha256") != STAFF_SCENE_SHA:
		return {"ok": false, "error": "OTA 鉴赏职员表的原场身份不符。"}
	entries.make_read_only()
	_scenes = entries
	_manifest_path = path
	return {"ok": true, "scenes": entries}


static func active() -> bool:
	return not _scenes.is_empty()


static func owns(ref: Dictionary) -> bool:
	return is_same(ref.get("source"), "OTA") and ref.get("scene") is String and _scenes.has(ref.scene)


static func resource_canonical(resource: Dictionary) -> String:
	var legacy: String = resource.get("r05", {}).get("canonical_id", "")
	var binding: Dictionary = resource.get("asset_binding", {})
	var proven_hd: bool = binding.get("status") == "selected_hd" and binding.get("reason") == "verified_hd_original_site"
	var exact: String = binding.get("canonical_id", "") if binding.get("status") == "selected_original" or proven_hd else ""
	if not legacy.is_empty() and not exact.is_empty() and legacy != exact:
		return ""
	return exact if not exact.is_empty() else legacy


static func attach(scene: Dictionary, old_entry: String, selected: Dictionary) -> Dictionary:
	var name: String = scene.scene
	# A store opened before a failed reload cannot register its old scenes
	# against a later index, even if it has the same path and fingerprints.
	if not is_same(_scenes.get(name), selected):
		return {}
	var admitted := {}
	var formats := BodyFormat.annotations(scene)
	for step: Dictionary in scene.steps:
		var origin: Dictionary = step.get("origin", {})
		var site: Variant = origin.get("site")
		if _native_action(name, step, formats.records) and origin.get("system") == "OTA" \
				and site is Dictionary and site.get("coordinate") == "TOB_FILE":
			admitted[step.id] = {"origin": origin.duplicate(true), "command": _runtime_command(step, formats.records)}
	_identity[name] = admitted
	var content := scene.duplicate(false)
	content["ota_compiled_r01"] = selected.sha256
	content["ota_legacy_entry"] = old_entry
	content["ota_format"] = formats
	return content


static func admits(ref: Dictionary, action: Dictionary) -> bool:
	if not owns(ref) or not ref.get("step") is String or not is_same(ref.step, action.get("id")):
		return false
	var registered: Dictionary = _identity.get(ref.scene, {}).get(ref.step, {})
	return not registered.is_empty() and is_same(action.get("native_dispatched"), true) \
		and action.get("origin") is Dictionary and action.origin == registered.origin \
		and is_same(action.get("command"), registered.command)


static func admits_site(ref: Dictionary, command: String, pc: int) -> bool:
	if not owns(ref) or not is_same(ref.get("step"), "ota:%s:%d" % [ref.scene, pc]):
		return false
	var registered: Dictionary = _identity.get(ref.scene, {}).get(ref.step, {})
	return registered.get("command") == command and registered.get("origin", {}).get("site", {}).get("offset") == pc


static func normalize(scene: Dictionary) -> Dictionary:
	var doc := scene.duplicate(false)
	var steps: Array = scene.steps.duplicate(false)
	var formats: Dictionary = scene.get("ota_format", {})
	var formatted_lines: Dictionary = formats.get("by_step", {})
	var format_records: Dictionary = formats.get("records", {})
	var voice_pages := {}
	for line: Dictionary in steps:
		if line.get("kind") == "line":
			var named: Variant = line.get("ota_page", {}).get("voice_site")
			if (named is float or named is int) and int(named) >= 0:
				voice_pages[int(named)] = line.id
	for index in steps.size():
		var action: Dictionary = steps[index]
		if formatted_lines.has(action.id):
			action = action.duplicate(true)
			action["ota_page"]["body_format"] = formatted_lines[action.id].duplicate(true)
			steps[index] = action
			continue
		var origin: Dictionary = action.get("origin", {})
		var site: Variant = origin.get("site")
		if not site is Dictionary or not _native_action(scene.scene, action, format_records) or not action.get("args") is Dictionary:
			continue
		action = action.duplicate(true)
		var args: Dictionary = action.args
		action["native_dispatched"] = true
		if action.has("command") or format_records.has(action.id):
			action["command"] = _runtime_command(action, format_records)
		if action.get("command") == "ota.chapter_state":
			action["resolver"] = "ota.chapter_state_at"
		if format_records.has(action.id):
			args["body_format"] = format_records[action.id].duplicate(true)
		if args.has("performance") and args.performance == null:
			args["performance"] = {}
		var resources: Array = args.get("resources", [])
		for resource_index in resources.size():
			var item: Variant = resources[resource_index]
			if item is Dictionary and item.get("source") is Dictionary and item.has("exact_catalog"):
				resources[resource_index] = item.source.duplicate(true)
		if site.get("opcode") == 24 and voice_pages.has(int(site.offset)):
			args["story_step"] = voice_pages[int(site.offset)]
		steps[index] = action
	doc["steps"] = steps
	var leading: Dictionary = doc.get("cue_leading", {}).duplicate(true)
	if not str(doc.get("ota_legacy_entry", "")).is_empty() and not leading.has(doc.ota_legacy_entry):
		leading[doc.ota_legacy_entry] = doc.entry
	doc["cue_leading"] = leading
	if not doc.has("cue_revision"):
		doc["cue_revision"] = doc.ota_compiled_r01
	return doc


static func _native_action(scene: String, step: Dictionary, format_records: Dictionary) -> bool:
	if step.get("native_dispatched") == true or format_records.has(step.id) or StateAdmission.verified_unmarked_write(scene, step):
		return true
	var origin: Dictionary = step.get("origin", {})
	var site: Variant = origin.get("site")
	if step.get("command") != "ota.chapter_source_action_pending" or not site is Dictionary:
		return false
	var raw: Variant = site.get("opcode")
	if not (raw is int or (raw is float and floorf(raw) == raw)):
		return false
	var opcode := int(raw)
	var args: Dictionary = step.get("args", {})
	var record: String = site.get("record_sha256", "")
	var source: String = origin.get("source_sha256", "")
	return step.get("kind") == "action" and origin.get("system") == "OTA" and site.get("coordinate") == "TOB_FILE" \
		and record.length() == 64 and record.is_valid_hex_number(false) \
		and source.length() == 64 and source.is_valid_hex_number(false) \
		and (opcode in AUDIO_PROMOTIONS or opcode in VISUAL_OPS) \
		and args.get("rule") == "tob.%d" % opcode and args.get("parameters") is Array \
		and args.get("guard", {}).get("kind") == "always" and args.get("guard", {}).get("value") == 1


static func _runtime_command(step: Dictionary, format_records: Dictionary) -> String:
	var original := str(step.get("command", ""))
	if format_records.has(step.id):
		return "ota.chapter_body_format"
	if not original in PENDING_COMMANDS:
		return original
	var origin: Dictionary = step.get("origin", {})
	var site: Dictionary = origin.get("site", {})
	var raw_opcode: Variant = site.get("opcode")
	if not (raw_opcode is int or (raw_opcode is float and floorf(raw_opcode) == raw_opcode)):
		return original
	var opcode := int(raw_opcode)
	if opcode in AUDIO_PENDING_OPS and step.get("args", {}).get("rule") == "tob.%d" % opcode:
		return "audio.ota_chapter"
	if opcode in VISUAL_OPS:
		return "ota.chapter_visual"
	if opcode == 4:
		return "ota.chapter_state"
	return original


static func step_for_site(scene: Dictionary, pc: int) -> String:
	for step: Dictionary in scene.get("steps", []):
		var site: Variant = step.get("origin", {}).get("site")
		if site is Dictionary and site.get("coordinate") == "TOB_FILE" and site.get("offset") == pc:
			return step.id
		var page: Dictionary = step.get("ota_page", {})
		if pc in [page.get("wait_pc"), page.get("literal_pc"), page.get("mark_pc")]:
			return step.id
	return ""
