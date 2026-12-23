extends RefCounted

const SCHEMA := "wingless-cue-overlay/1"
const OTAChapter = preload("res://formal/side_ota_chapter_program.gd")
const FILES := ["presentation-visual-chapter01-v2.json", "presentation-audio-chapter01.json",
	"presentation-ota-11_1a.json"]
const LEGACY_SKIP := "omit_legacy_cue"
const VERIFIED_CUE := "verified_source_cue"

var last_error := ""
var _patches: Dictionary = {}
var ota := OTAChapter.new()


func configure(directory: String, manifest: Dictionary) -> bool:
	last_error = ""
	_patches.clear()
	if not ota.configure(directory, manifest):
		return _fail(ota.error)
	var hashes := {}
	for row: Dictionary in manifest["scenes"]:
		hashes[_scene_key(row)] = row["sha256"]

	for leaf: String in FILES:
		if ota.active and leaf == "presentation-ota-11_1a.json":
			continue
		var path := directory.path_join(leaf)
		if not FileAccess.file_exists(path):
			continue
		var bytes := FileAccess.get_file_as_bytes(path)
		var data: Variant = JSON.parse_string(bytes.get_string_from_utf8().trim_prefix("\ufeff"))
		if not data is Dictionary or data.get("schema") != SCHEMA \
				or data.get("scene_tree_sha256") != manifest.get("scene_tree_sha256") \
				or not data.get("scenes") is Array:
			return _fail("%s 的演出合同版本或场景树不匹配。" % leaf)
		var hash := HashingContext.new()
		hash.start(HashingContext.HASH_SHA256)
		hash.update(bytes)
		var digest := hash.finish().hex_encode()
		var keys := {}
		for patch: Variant in data["scenes"]:
			if not patch is Dictionary or not patch.get("source") is String or not patch.get("scene") is String:
				return _fail("%s 含无效的源、场标识。" % leaf)
			var key := _scene_key(patch)
			if keys.has(key) or not hashes.has(key) or patch.get("scene_sha256") != hashes[key] \
					or not patch.get("before") is Array or not patch.get("suppress") is Array:
				return _fail("%s 的场级摘要、动作范围或基线不符：%s" % [leaf, key])
			keys[key] = true
			_patches.get_or_add(key, []).append({"data": patch, "sha256": digest})
	return true


func apply(scene: Dictionary) -> Dictionary:
	last_error = ""
	if ota.owns(scene):
		var projected := ota.apply(scene)
		last_error = ota.error if projected.is_empty() else ""
		return projected
	var key := _scene_key(scene)
	if not _patches.has(key):
		return scene

	var ids := {}
	for step: Dictionary in scene["steps"]:
		ids[step["id"]] = step

	var suppressed := {}
	var by_anchor := {}
	var sites := {}
	var new_ids := {}
	for step: Dictionary in scene["steps"]:
		if step.get("kind") == "action" and _valid_action(step, scene["source"]):
			sites[_source_order(step)] = true
	var signature := ""
	for input: Dictionary in _patches[key]:
		var patch: Dictionary = input["data"]
		signature += input["sha256"]
		for id: Variant in patch["suppress"]:
			if not id is String or not ids.has(id) or suppressed.has(id) or not _old_presentation(ids[id]):
				return _invalid_scene(key, "不能停用未声明的制作轨动作 " + str(id))
			suppressed[id] = true
		for slot: Variant in patch["before"]:
			if not slot is Dictionary or not slot.get("anchor") is String or not ids.has(slot["anchor"]) \
					or not slot.get("actions") is Array or slot["actions"].is_empty():
				return _invalid_scene(key, "补充演出缺少既有步骤锚")
			var actions: Array = by_anchor.get_or_add(slot["anchor"], [])
			for action: Variant in slot["actions"]:
				if not action is Dictionary or not _valid_action(action, scene["source"]):
					return _invalid_scene(key, "只允许已核原位动作进入演出调度")
				var site := _source_order(action)
				if ids.has(action["id"]) or new_ids.has(action["id"]) or sites.has(site):
					return _invalid_scene(key, "步骤 ID 或原坐标顺序重复 " + action["id"])
				new_ids[action["id"]] = true
				sites[site] = true
				var verified: Dictionary = action.duplicate(false)
				verified[VERIFIED_CUE] = true
				actions.append(verified)

	var steps: Array = []
	var leading := {}
	var last_site := Vector2i(-1, -1)
	var previous_line := -1
	var upcoming := _upcoming_source_offsets(scene["steps"])
	for index in scene["steps"].size():
		var step: Dictionary = scene["steps"][index]
		var id: String = step["id"]
		if by_anchor.has(id):
			var cues: Array = by_anchor[id]
			cues.sort_custom(_compare_cues)
			leading[id] = cues[0]["id"]
			for cue: Dictionary in cues:
				var site := _source_order(cue)
				if _precedes(site, last_site):
					return _invalid_scene(key, "跨锚点动作原坐标倒序 " + cue["id"])
				if previous_line >= 0 and site.x < previous_line:
					return _invalid_scene(key, "原位动作晚于对应原正文入队 " + cue["id"])
				if upcoming[index] >= 0 and site.x > upcoming[index]:
					return _invalid_scene(key, "原位动作早于对应原正文入队 " + cue["id"])
				last_site = site
				steps.append(cue)
		if step.get("kind") == "line" and _step_source_offset(step) >= 0:
			previous_line = _step_source_offset(step)
		if suppressed.has(id):
			var skipped := step.duplicate(false)
			skipped[LEGACY_SKIP] = true
			steps.append(skipped)
		else:
			if step.get("kind") == "action" and _valid_action(step, scene["source"]):
				var native_site := _source_order(step)
				if _precedes(native_site, last_site):
					return _invalid_scene(key, "补充动作倒置了既有原位演出 " + id)
				last_site = native_site
			steps.append(step)

	var result := scene.duplicate(false)
	result["steps"] = steps
	result["cue_leading"] = leading
	result["cue_revision"] = signature.sha256_text()
	return result


func _valid_action(action: Dictionary, source: String) -> bool:
	if action.get("kind") != "action" or not action.get("id") is String or action["id"].is_empty() \
			or not action.get("command") is String or action["command"].is_empty() \
			or not action.get("args") is Dictionary or action.get("wait") not in ["none", "complete"]:
		return false
	if action.get("status", "selected") != "selected" or action.get("priority") == "production_fallback":
		return false
	var gate: Variant = action["args"].get("source_gate")
	if gate != null and (not gate is Dictionary or not _nonnegative_integer(gate.get("flag")) \
			or not _nonnegative_integer(gate.get("equals"))):
		return false
	var origin: Variant = action.get("origin")
	if not origin is Dictionary or not origin.get("site") is Dictionary:
		return false
	var site: Dictionary = origin["site"]
	var coordinate := "TOB_FILE" if source == "OTA" else "SOB_CODE"
	if source == "OTA" and origin.get("system") != source:
		return false
	return site.get("coordinate") == coordinate and _nonnegative_integer(site.get("offset")) \
		and _nonnegative_integer(site.get("order", 0))


func _upcoming_source_offsets(steps: Array) -> PackedInt32Array:
	var result := PackedInt32Array()
	result.resize(steps.size())
	var next := -1
	for index in range(steps.size() - 1, -1, -1):
		var step: Dictionary = steps[index]
		if step.get("kind") in ["line", "jump", "dispatch", "return", "end", "blocked"]:
			var offset := _step_source_offset(step)
			if offset >= 0:
				next = offset
		result[index] = next
	return result


func _step_source_offset(step: Dictionary) -> int:
	var site: Variant = step.get("origin", {}).get("site")
	if site is Dictionary:
		var offset: Variant = site.get("source_address", site.get("offset"))
		return int(offset) if _nonnegative_integer(offset) else -1
	if step.get("origin", {}).get("coordinate") == "SOB_CODE" and _nonnegative_integer(site):
		return int(site)
	return -1


func _old_presentation(step: Dictionary) -> bool:
	return step.get("kind") in ["action", "parallel"] and step.get("priority") == "production_fallback" \
		and step.get("origin", {}).get("system") == "legacy_production"


func _source_order(action: Dictionary) -> Vector2i:
	var site: Dictionary = action["origin"]["site"]
	return Vector2i(int(site["offset"]), int(site.get("order", 0)))


func _compare_cues(a: Dictionary, b: Dictionary) -> bool:
	return _precedes(_source_order(a), _source_order(b))


func _precedes(a: Vector2i, b: Vector2i) -> bool:
	return a.x < b.x or (a.x == b.x and a.y < b.y)


func _scene_key(value: Dictionary) -> String:
	return "%s:%s" % [value["source"], value["scene"]]


func _nonnegative_integer(value: Variant) -> bool:
	return (value is int or (value is float and value == floorf(value))) and value >= 0 and value <= 2147483647


func _invalid_scene(key: String, reason: String) -> Dictionary:
	_fail(key + " " + reason)
	return {}


func _fail(message: String) -> bool:
	last_error = message
	return false
