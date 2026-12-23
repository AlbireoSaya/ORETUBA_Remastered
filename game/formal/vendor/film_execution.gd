extends RefCounted

const SCHEMA := "vn-film-contract/1"
const FRAME_FIELDS := ["epoch", "visit_id", "frame_id"]

var last_error := ""
var _entries: Dictionary = {}
var _active: Dictionary = {}
var _claimed: Dictionary = {}
var _serial := 0


func open_contract(path: String, execution_tree_sha256: String) -> bool:
	last_error = ""
	if not _active.is_empty():
		return _error("Finish or abandon the old visit before reloading")
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return _error("Cannot read film contract")
	var data = JSON.parse_string(file.get_as_text())
	file.close()
	if not data is Dictionary or data.get("schema") != SCHEMA or data.get("execution_tree_sha256") != execution_tree_sha256:
		return _error("Film contract and execution tree do not match")
	if not data.get("entries") is Dictionary or data["entries"].is_empty():
		return _error("Film contract has no entries")
	_entries = data["entries"]
	_claimed.clear()
	return true


func find_at(cursor: Dictionary) -> Array:
	var matches := []
	for id in _entries:
		if _entries[id]["scope"] != "out_of_product_reference" and same_cursor(_entries[id]["trigger"], cursor):
			matches.append(id)
	return matches


func contract_for(id: String) -> Dictionary:
	return _entries.get(id, {}).duplicate(true)


func media_receipt(catalog: Dictionary, media: Dictionary) -> Dictionary:
	last_error = ""
	if catalog.get("schema") != "vn-final-oped-resources/1" or not catalog.get("movies") is Array:
		return _failure("Missing the verified film resource manifest")
	var matches: Array = catalog["movies"].filter(func(item):
		return item is Dictionary and _compatible_media(media, item)
	)
	if matches.size() != 1:
		return _failure("Expected one verified medium for the exact source key")
	return matches[0].duplicate(true)


func begin(id: String, cursor: Dictionary, frame: Dictionary, state: Dictionary,
		asset_receipt: Dictionary, adapter_id: String = "") -> Dictionary:
	last_error = ""
	if not _active.is_empty():
		return _failure("Another film owns the presentation port")
	var entry: Dictionary = _entries.get(id, {})
	if entry.is_empty() or entry["scope"] == "out_of_product_reference" or not same_cursor(entry["trigger"], cursor):
		return _failure("Film does not belong to this original source cursor or product scope")
	if not _valid_frame(frame):
		return _failure("Missing owning epoch, visit, or original frame")
	var claim := JSON.stringify([id, frame["epoch"], frame["visit_id"], frame["frame_id"]])
	if _claimed.has(claim):
		return _failure("The original request was already processed in this visit")
	for condition in entry["predicates"]:
		if entry.has("early_bypass_field") and condition.get("field") == entry["early_bypass_field"] and _predicate(condition, state) == false:
			_claimed[claim] = true
			return _complete(entry, "native_gate", entry["resume"])
	for requirement in entry["requires"]:
		if state.get(requirement) != true:
			return _failure("Missing original presentation prerequisite: %s" % requirement)
	for condition in entry["predicates"]:
		var passed = _predicate(condition, state)
		if passed == null:
			return _failure("Missing or malformed source gate")
		if not passed:
			_claimed[claim] = true
			if entry.get("use_original_non_taken_branch") == true:
				return {"disposition": "original_branch", "writes": []}
			var bypass: Dictionary = entry.get("bypass", {})
			for outcome in entry.get("gate_rejections", []):
				if condition.get("field") == outcome["field"]:
					bypass = outcome
					break
			var reason: String = bypass.get("reason", "setting_off" if condition.get("op") == "and_nonzero" or condition.get("field") == "original_movie_settings_allowed" else "native_gate")
			return _complete(entry, reason, bypass.get("resume", entry["resume"]))
	var mode: String = entry["mode"]
	var media = entry["media"]
	if not adapter_id.is_empty():
		for adapter in entry.get("adapters", []):
			if adapter["id"] == adapter_id:
				mode = "adapted_credits"
				media = adapter["media"]
		if mode != "adapted_credits" or state.get("explicit_product_selection") != true:
			return _failure("The requested replacement is not approved for this route")
	if mode != "native_credits" and not _compatible_media(media, asset_receipt):
		return _failure("No compatible film receipt for the exact source resource key")
	var seen_field: String = entry["playback"].get("input_seen_field", "")
	var seen = state.get(seen_field, null)
	if not seen_field.is_empty() and not _whole(seen):
		return _failure("Original viewing state is unavailable")
	_serial += 1
	_claimed[claim] = true
	_active = {"id": id, "token": "%d:%s" % [_serial, id], "frame": frame.duplicate(true),
		"mode": mode, "started": false, "skip": false, "claim": claim,
		"repeat": seen != null and (seen == 1 if entry["playback"].get("input_seen_rule") == "equals_one" else seen != 0)}
	return {"disposition": "start", "token": _active["token"], "mode": mode,
		"media": media, "resource_path": asset_receipt.get("resource_path"), "backend": asset_receipt.get("backend", "theora"),
		"stop_native_credits_audio": mode == "adapted_credits", "playback": entry["playback"].duplicate(true)}


func started(token: String, frame: Dictionary, confirmed_media_start: bool) -> Dictionary:
	last_error = ""
	if not _matches(token, frame) or _active["started"] or not confirmed_media_start:
		return _failure("Film start needs a first acknowledgement from the same owner")
	_active["started"] = true
	return {"acknowledged": true, "writes": _entries[_active["id"]]["policy"]["start_writes"].duplicate(true)}


func request_skip(token: String, frame: Dictionary, input: String, original_input_ack: bool) -> bool:
	last_error = ""
	if not _matches(token, frame) or not _active["started"] or _active["skip"] or not original_input_ack:
		return _error("Original skip input is not available to this media owner")
	var rule: Dictionary = _entries[_active["id"]]["policy"]
	var allowed: Array = rule["input"]
	if _active["repeat"]:
		allowed = allowed + rule["repeat_input"]
	if input not in allowed:
		return _error("Original input gate rejected the trigger")
	_active["skip"] = true
	return true


func finish(token: String, frame: Dictionary, receipt: Dictionary) -> Dictionary:
	last_error = ""
	if not _matches(token, frame):
		return _failure("Stale film completion")
	var entry: Dictionary = _entries[_active["id"]]
	var reason: String = receipt.get("reason", "")
	if _active["mode"] == "native_credits":
		if reason != "native_returned" or not same_cursor(entry["native_boundary"], receipt.get("native_boundary", {})):
			return _failure("Native credits need the original program's return or wait-boundary receipt")
	else:
		if entry["playback"].has("wait_fence") and not same_cursor(entry["playback"]["wait_fence"], receipt.get("fence", {})):
			return _failure("Film has not reached its original wait fence")
		if reason == "ended" and (not _active["started"] or receipt.get("released") != true):
			return _failure("No natural end and release for the active film")
		if reason == "skipped" and (not _active["skip"] or receipt.get("released") != true):
			return _failure("No permitted skip and release for the active film")
		if reason == "native_open_error" and (not entry.get("native_open_error_allowed", false)
				or _active["started"] or receipt.get("original_open_failure_ack") != true):
			return _failure("An unbound or unstarted asset is not an original open failure")
		if reason not in ["ended", "skipped", "native_open_error"]:
			return _failure("Media acknowledgement does not authorize a return")
		if _active["mode"] == "adapted_credits" and receipt.get("original_parent_boundary_ack") != true:
			return _failure("Adapted credits require the original parent return boundary")
	var result := _complete(entry, reason, entry["resume"])
	_active = {}
	return result


func abandon(token: String, frame: Dictionary) -> bool:
	if not _matches(token, frame):
		return false
	if not _active["started"]:
		_claimed.erase(_active["claim"])
	_active = {}
	return true


func _complete(entry: Dictionary, reason: String, resume: Dictionary) -> Dictionary:
	var writes := []
	for write in entry["policy"]["complete_writes"]:
		if reason in write["when"]:
			writes.append(write.duplicate(true))
	return {"disposition": "resume", "reason": reason, "resume": resume.duplicate(true),
		"writes": writes, "after_resume": entry.get("after_resume"),
		"completion_owned_by_native": entry.get("completion_owned_by_native", false)}


func _matches(token: String, frame: Dictionary) -> bool:
	return not _active.is_empty() and _active["token"] == token and _active["frame"] == frame


func same_cursor(left: Dictionary, right: Dictionary) -> bool:
	for key in ["source", "scene", "coordinate", "site"]:
		if not left.has(key) or not right.has(key) or left[key] != right[key]:
			return false
	return true


func _valid_frame(frame: Dictionary) -> bool:
	for key in FRAME_FIELDS:
		if not frame.get(key) is String or frame[key].is_empty():
			return false
	return true


func _compatible_media(media: Variant, receipt: Dictionary) -> bool:
	if not media is Dictionary or receipt.get("source") != media["source"] or receipt.get("asset_key") != media["asset_key"]:
		return false
	var path = receipt.get("resource_path")
	if not path is String or not path.begins_with("res://") or ".." in path.split("/"):
		return false
	if receipt.get("backend") == "mp4_plugin":
		var hash = receipt.get("sha256")
		return path.get_extension().to_lower() == "mp4" and hash is String and hash.length() == 64 and hash == receipt.get("source_movie_sha256")
	return path.get_extension().to_lower() == "ogv" and receipt.get("runtime_verified") == true


func _predicate(condition: Dictionary, state: Dictionary) -> Variant:
	if condition["op"] == "eq":
		var field: String = condition["field"]
		if not state.has(field) or ((condition["value"] is bool) != (state[field] is bool)):
			return null
		return state[field] == condition["value"]
	if condition["op"] == "and_nonzero":
		var values: Array = condition["fields"].map(func(field): return state.get(field))
		if not _whole(values[0]) or not _whole(values[1]):
			return null
		return (int(values[0]) & int(values[1])) != 0
	return null


func _whole(value: Variant) -> bool:
	return value is int or (value is float and is_finite(value) and value == floorf(value))


func _error(message: String) -> bool:
	last_error = message
	return false


func _failure(message: String) -> Dictionary:
	last_error = message
	return {}
