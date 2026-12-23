extends RefCounted
const FastArchive := preload("res://fast/archive.gd")
const Pictures := preload("res://formal/ot_picture_calls.gd")
## A closed capability table for original OT stage actions. It must be supplied
## together with the matching, independently reviewed source overlay and scene
## manifest. A recognized opcode is not by itself authority to dispatch it.
const FILE := "presentation-ot-stage-capabilities-v1.json"
const SCHEMA := "wingless-ot-stage-capability/1"
const COMMAND := "ot.stage_visual"
const WAIT_COMPLETE := ["wait", "wait_actor", "flash"]
const FIELDS := {
	"copy": [],
	"prepare": ["asset_key", "color", "clear", "group"],
	"shot": ["asset_key", "color", "clear", "group", "duration_ms"],
	"present": ["duration_ms"],
	"clear_back": [],
	"clear": ["duration_ms"],
	"actor": ["slot", "asset_key", "x", "position", "direct", "present", "duration_ms", "clip_to_canvas", "group"],
	"move": ["slot", "x", "position", "duration_ms"],
	"wait": ["include_quake"],
	"wait_actor": ["slot"],
	"flash": ["color", "duration_ms"],
	"quake": ["x", "y", "duration_ms", "background_only"],
	"quake_end": [],
	"haze_begin": ["group", "wave", "span", "period_ms", "hold_ms", "rise_ms", "fall_ms", "fill_edge", "priority", "source_effect_option"],
	"haze_end": ["group", "property"],
	"haze_stop": ["group"],
}
var last_error := ""
var _root := ""
var _scenes := {}
var _verified_files := {}


func configure(data_root: String, manifest_override: Dictionary = {}) -> bool:
	last_error = ""
	_root = data_root.simplify_path()
	_scenes.clear()
	_verified_files.clear()
	var path := _root.path_join(FILE)
	if not FastArchive.file_exists(path):
		return true # old builds do not gain capabilities merely by installing host
	var table: Variant = _read(path)
	var manifest: Variant = manifest_override if not manifest_override.is_empty() else _read(_root.path_join("执行稿/r07/manifest.json"))
	if not table is Dictionary or not manifest is Dictionary:
		return _fail("ot_stage_capability_unreadable")
	if table.get("schema") != SCHEMA or not table.get("scenes") is Array \
			or not manifest.get("scenes") is Array or not _hex_sha(table.get("scene_tree_sha256")) \
			or table.get("scene_tree_sha256") != manifest.get("scene_tree_sha256"):
		return _fail("ot_stage_capability_tree_mismatch")
	var pins := {}
	for row: Variant in manifest["scenes"]:
		if row is Dictionary and row.get("source") == "OT":
			if not row.get("scene") is String or pins.has(row["scene"]):
				return _fail("ot_stage_capability_duplicate_manifest_scene")
			pins[row["scene"]] = row
	var approved := {}
	for row: Variant in table["scenes"]:
		if not row is Dictionary or row.get("source") != "OT" or not row.get("scene") is String:
			return _fail("ot_stage_capability_bad_scene")
		var scene: String = row["scene"]
		if approved.has(scene) or not pins.has(scene) or not row.get("actions") is Array or row["actions"].is_empty():
			return _fail("ot_stage_capability_unknown_scene")
		var pin: Dictionary = pins[scene]
		if not _hex_sha(row.get("scene_sha256")) or row["scene_sha256"] != pin.get("sha256"):
			return _fail("ot_stage_capability_scene_mismatch")
		var relative: Variant = pin.get("file")
		if not relative is String or not _safe_relative(relative, "scenes/"):
			return _fail("ot_stage_capability_scene_path_invalid")
		var scene_file := _root.path_join("执行稿/r07").path_join(relative)
		if not FastArchive.file_exists(scene_file) or FastArchive.get_sha256(scene_file) != row["scene_sha256"]:
			return _fail("ot_stage_capability_scene_bytes_mismatch")
		var actions := {}
		var sites := {}
		for entry: Variant in row["actions"]:
			if not entry is Dictionary or not _valid_entry(entry):
				return _fail("ot_stage_capability_invalid_action")
			var site: Dictionary = entry["origin_site"]
			var site_key := "%d:%d" % [int(site.offset), int(site.get("order", 0))]
			if actions.has(entry.id) or sites.has(site_key):
				return _fail("ot_stage_capability_duplicate_action")
			actions[entry.id] = entry.duplicate(true)
			sites[site_key] = true
		approved[scene] = actions
	_scenes = approved
	return true


func resolve(location: Dictionary, action: Dictionary, catalog = null) -> Dictionary:
	if not last_error.is_empty():
		return _rejected(last_error)
	if location.get("source") != "OT" or action.get("kind") != "action" or action.get("command") != COMMAND \
			or action.get("verified_source_cue") != true or action.get("status", "selected") != "selected":
		return _rejected("ot_stage_capability_source_not_verified")
	var scene: Variant = location.get("scene")
	var id: Variant = location.get("step")
	if not scene is String or not id is String or id != action.get("id"):
		return _rejected("ot_stage_capability_reference_mismatch")
	var entry: Dictionary = _scenes.get(scene, {}).get(id, {})
	if entry.is_empty():
		return _rejected("ot_stage_capability_action_unapproved")
	var origin: Variant = action.get("origin")
	if not origin is Dictionary or origin.get("system") != "original_source" or origin.get("site") != entry["origin_site"] or action.get("args") != entry["args"] \
			or action.get("wait") != entry["wait"]:
		return _rejected("ot_stage_capability_selection_mismatch")
	if Pictures.enabled(catalog):
		var approved := Pictures.bind_set(catalog, scene, entry.origin_site, entry.bindings)
		if not approved.ok:
			return _rejected(approved.status).merged({"picture":approved})
		for descriptor: Dictionary in approved.bindings.values():
			if catalog.texture(descriptor) == null:
				return _rejected("ot_picture_rendition_unavailable").merged({"picture":descriptor.image_selection_request})
		return {"ok": true, "status": "ot_stage_capability_approved", "bindings": approved.bindings}
	# Runtime bytes must be available. Imported-only archives can be supported
	# only with a separately reviewed asset proof, not silently substituted.
	for descriptor: Dictionary in entry.bindings.values():
		for relative: String in descriptor.files.values():
			if not _verified_files.has(relative):
				var local := _root.path_join(relative.trim_prefix("res://"))
				if not FastArchive.file_exists(local):
					local = relative
				var expected := relative.get_file().get_basename()
				if not FastArchive.file_exists(local) or FastArchive.get_sha256(local) != expected:
					return _rejected("ot_stage_capability_media_bytes_mismatch")
				_verified_files[relative] = true
	return {"ok": true, "status": "ot_stage_capability_approved", "bindings": entry.bindings.duplicate(true)}


func _valid_entry(entry: Dictionary) -> bool:
	if not entry.get("id") is String or entry.id.is_empty() or not entry.get("origin_site") is Dictionary \
			or not entry.get("args") is Dictionary or not entry.get("bindings") is Dictionary:
		return false
	var site: Dictionary = entry.origin_site
	if site.get("coordinate") != "SOB_CODE" or not _integer(site.get("offset"), 0, 2147483647) \
			or not _integer(site.get("order", 0), 0, 2147483647):
		return false
	var args: Dictionary = entry.args
	var op: Variant = args.get("op")
	if not op is String or not FIELDS.has(op):
		return false
	if entry.get("wait") != ("complete" if op in WAIT_COMPLETE else "none"):
		return false
	for key: Variant in args:
		if key not in FIELDS[op] and key not in ["op", "source_gate", "source_gates"]:
			return false
	if args.has("source_gate") and args.has("source_gates"):
		return false
	if args.has("source_gate"):
		var guard: Variant = args.source_gate
		if not guard is Dictionary or guard.size() != 2 or not _integer(guard.get("flag"), 0, 2147483647) \
				or not _integer(guard.get("equals"), 0, 2147483647):
			return false
	if args.has("source_gates"):
		var guards: Variant = args.source_gates
		if not guards is Array or guards.is_empty():
			return false
		var flags := {}
		for guard: Variant in guards:
			if not guard is Dictionary or guard.size() != 2 or not _integer(guard.get("flag"), 0, 2147483647):
				return false
			if (guard.has("equals") == guard.has("not_equals")) \
					or not _integer(guard.get("equals", guard.get("not_equals")), -2147483648, 2147483647):
				return false
			var flag := int(guard.flag)
			if flags.has(flag):
				return false
			flags[flag] = true
	for key: String in ["clear", "direct", "present", "clip_to_canvas", "include_quake", "background_only"]:
		if args.has(key) and not args[key] is bool:
			return false
	if args.has("color") and not _integer(args.color, 0, 16777215):
		return false
	if args.has("duration_ms") and not _integer(args.duration_ms, 0, 3600000):
		return false
	if op in ["shot", "present", "clear", "move", "quake", "flash"] and not args.has("duration_ms"):
		return false
	if args.has("slot") and not _integer(args.slot, 0, 31):
		return false
	if op in ["actor", "move", "wait_actor"] and not args.has("slot"):
		return false
	for key: String in ["x", "y"]:
		if args.has(key) and not _integer(args[key], -100000, 100000):
			return false
	if args.has("position") and args.position not in ["from_left", "from_right", "center"]:
		return false
	if args.has("x") and args.has("position"):
		return false
	if op == "move" and not args.has("x") and not args.has("position"):
		return false
	if op == "actor" and (args.get("direct", false) and args.get("present", false) or not args.get("asset_key") is String):
		return false
	if op == "quake" and (not args.has("x") or not args.has("y") or args.duration_ms <= 0):
		return false
	if op == "flash" and (not args.has("color") or args.duration_ms < 6):
		return false
	if op in ["haze_begin", "haze_end", "haze_stop"]:
		if not _integer(args.get("group"), 0, 1):
			return false
		if op == "haze_begin":
			if not _numbers(args.get("wave"), 3, -10000, 10000) or float(args.wave[0]) != 1.0 \
					or float(args.wave[1]) != 0.0 or float(args.wave[2]) != 10.0:
				return false
			if not _integer(args.get("span"), 1, 65536) or not _integer(args.get("period_ms"), 1, 3600000) \
					or not _integer(args.get("rise_ms"), 0, 3600000) or not _integer(args.get("fall_ms"), 0, 3600000) \
					or args.get("hold_ms") != 0 or args.get("fill_edge") != 0 or args.get("priority") != 0:
				return false
			if args.has("source_effect_option") and (not _numbers(args.source_effect_option, 2, 0, 6) \
					or args.source_effect_option[0] != 0 or args.source_effect_option[1] != 6):
				return false
	elif args.has("group") and args.group != 1:
		return false
	if op == "haze_end" and args.get("property", 0) != 0:
		return false
	var key: Variant = args.get("asset_key", "")
	if not key is String:
		return false
	if op in ["prepare", "shot"] and ((key.is_empty() and not args.has("color")) or (not key.is_empty() and args.has("color"))):
		return false
	var bindings: Dictionary = entry.bindings
	# Only direct resolved media references; no implicit fallback to chapter or
	# global bindings (which may contain a different version of the same asset).
	if not key.is_empty():
		if bindings.size() != 1 or not bindings.has(key):
			return false
		if not _descriptor(bindings[key]):
			return false
	elif not bindings.is_empty():
		return false
	return true


func _descriptor(value: Variant) -> bool:
	if not value is Dictionary or not value.get("files") is Dictionary or not value.get("geometry") is Dictionary:
		return false
	var operation: Variant = value.get("operation")
	if operation not in ["file", "replace_rgba", "source_over"]:
		return false
	var files: Dictionary = value.files
	if files.is_empty():
		return false
	if operation == "file":
		if files.size() != 1 or not files.has("main"):
			return false
	elif files.size() != 2 or not (files.has("main") or files.has("base") or files.has("master")) \
			or not (files.has("patch") or files.has("component") or files.has("overlay")):
		return false
	# Media object names are SHA256 from the source package. Restrict to the
	# approved local media tree and compare actual bytes before opening image.
	for path: Variant in files.values():
		if not path is String or not path.begins_with("res://media/"):
			return false
		var relative: String = path.trim_prefix("res://")
		if not _safe_relative(relative, "media/") or relative.split("/").size() != 3 \
				or not _hex_sha(relative.get_file().get_basename()) or relative.get_extension().to_lower() != "png" \
				or relative.get_slice("/", 1) != relative.get_file().left(2):
			return false
	var geometry: Dictionary = value.geometry
	if not _numbers(geometry.get("native_origin"), 2, -100000, 100000) \
			or not _numbers(geometry.get("native_size"), 2, 1, 100000) \
			or not _numbers(geometry.get("raster_size"), 2, 1, 100000):
		return false
	if operation != "file":
		var rect: Variant = geometry.get("patch_rect")
		if rect == null and value.get("runtime_binding") is Dictionary:
			rect = value.runtime_binding.get("patch_rect")
		if not _numbers(rect, 4, 0, 100000) or rect[2] <= rect[0] or rect[3] <= rect[1]:
			return false
	return true


func _integer(value: Variant, minimum: int, maximum: int) -> bool:
	return (value is int or value is float) and float(value) == floorf(float(value)) and value >= minimum and value <= maximum


func _numbers(value: Variant, count: int, minimum: int, maximum: int) -> bool:
	if not value is Array or value.size() != count:
		return false
	for member: Variant in value:
		if not _integer(member, minimum, maximum):
			return false
	return true


func _hex_sha(value: Variant) -> bool:
	if not value is String or value.length() != 64:
		return false
	for digit: String in value:
		if not "0123456789abcdef".contains(digit):
			return false
	return true


func _safe_relative(value: String, prefix: String) -> bool:
	return value.begins_with(prefix) and not value.contains("..") and not value.contains("\\") and not value.contains(":")


func _read(path: String) -> Variant:
	return JSON.parse_string(FastArchive.get_file_as_string(path)) if FastArchive.file_exists(path) else null


func _fail(reason: String) -> bool:
	_scenes.clear()
	last_error = reason
	return false


func _rejected(reason: String) -> Dictionary:
	return {"ok": false, "status": reason}
