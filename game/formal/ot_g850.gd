extends RefCounted
const FastArchive := preload("res://fast/archive.gd")
const FastArt := preload("res://fast/art.gd")

const FILE := "g850-r05-ot.json"
const SETTING := "h9_3_2"
const SLOT := "se:7"
const STATE_KEY := "g850_line_sound"
const OWNER_META := &"ot_g850_call"
const SOURCE := "OT"
const SCENE := "s01_02a.sob"
const MODULE_SHA := "1179d8b9f9e62fc15fb07480813c861cd742fbb9793b67ea75f9b0c3c2463ee9"
const HELPER_SHA := "cf164153e49b20668dd365c054ecc3af2e22b28f4c2ebe9ef0f06dc31a55338c"
const CONTRACT := [
	[14012, "line-320", 14044, 14076, "line-311", 13728, "se623.ogg"],
	[36468, "line-833", 36500, 36532, "line-830", 36428, "se815.ogg"],
]

var last_error := ""
var _by_previous: Dictionary = {}
var _by_line: Dictionary = {}
var _by_legacy: Dictionary = {}
var _migrations: Dictionary = {}


func configure(root: String, manifest: Dictionary) -> bool:
	last_error = ""
	_by_previous.clear()
	_by_line.clear()
	_by_legacy.clear()
	_migrations.clear()
	var path := root.path_join(FILE)
	if not FastArt.exists(path):
		return true
	var data: Variant = JSON.parse_string(FastArchive.get_file_as_string(path))
	if not data is Dictionary or data.get("schema") != "wingless-ot-g850/1" \
			or data.get("source") != SOURCE or data.get("scene") != SCENE \
			or data.get("scene_tree_sha256") != manifest.get("scene_tree_sha256") \
			or data.get("module_sha256") != MODULE_SHA or not data.get("rows") is Array \
			or data["rows"].size() != CONTRACT.size() or not data.get("legacy_bookmarks") is Array \
			or data["legacy_bookmarks"].size() not in [2, 3]:
		return _fail("G850 正文音效数据版本无法核对。")
	var scene_sha := ""
	for row: Dictionary in manifest["scenes"]:
		if _owns(row):
			scene_sha = row.get("sha256", "")
			break
	if scene_sha.is_empty() or data.get("scene_sha256") != scene_sha:
		return _fail("G850 正文音效场指纹无法核对。")
	var helper: Variant = data.get("helper")
	if not helper is Dictionary or helper.get("module_sha256") != HELPER_SHA or helper.get("setting") != SETTING \
			or helper.get("entry") != 11324 or helper.get("read") != 23996 \
			or helper.get("config_native") != 24048 or helper.get("load_slot") != 24124 \
			or helper.get("play_slot") != 24176 or helper.get("deny_clear") != 24208 \
			or helper.get("completion_retire") != 26096 or helper.get("completion_clear") != 26120:
		return _fail("G850 原正文字等待的播放或退场位置无法核对。")
	for i in CONTRACT.size():
		var expected: Array = CONTRACT[i]
		var row: Variant = data["rows"][i]
		if not row is Dictionary or not _valid_binding(row, expected):
			return _fail("G850 原调用取件不符合固定预约、正文及等待点。")
		_by_previous[row["previous_line"]] = row
		_by_line[row["line"]] = row
		_by_legacy[row["old_step"]] = row
	for row: Variant in data["legacy_bookmarks"]:
		if not _valid_migration(row) or _migrations.has(row["line"]):
			return _fail("G850 旧档音槽迁移的原位身份不完整。")
		_migrations[row["line"]] = row
	return true


func _valid_binding(row: Dictionary, expected: Array) -> bool:
	var key := "OT:SE.LPK/" + str(expected[6])
	var digest: Variant = row.get("sha256")
	if not digest is String or digest.length() != 64 or not digest.is_valid_hex_number(false):
		return false
	var product := "legacy_game:story_assets/se__ot_" + str(expected[6])
	var old_step := "g08:ot_s01_02a:stage[30]" if expected[0] == 14012 else "g08:ot_s01_02a:stage[87]"
	var path := "res://media/r05/objects/%s/%s.ogg" % [digest.left(2), digest]
	var identity := "g850:%s:%d:%s" % [SCENE, expected[0], key]
	return _owns(row) and row.get("module_sha256") == MODULE_SHA and row.get("use_id") == null \
		and row.get("slot") == 7 and row.get("reservation_pc") == expected[0] and row.get("line") == expected[1] \
		and row.get("h462_pc") == expected[2] and row.get("wait_pc") == expected[3] \
		and row.get("previous_line") == expected[4] and row.get("previous_wait_pc") == expected[5] \
		and row.get("call_id") == identity and row.get("asset_key") == key and row.get("path") == path \
		and row.get("canonical_id") == ("file-sha256-" + digest) and row.get("old_step") == old_step \
		and row.get("old_product_asset") == product


func _valid_migration(row: Variant) -> bool:
	if not row is Dictionary or row.get("channel") != "se:0":
		return false
	match row.get("line"):
		"line-935":
			return row.get("h462_pc") == 41096 and row.get("action") == "retire_old_after_wait" \
				and row.get("old_path") == "res://media/df/dfda5f5cbcbc029c1c13269c9aa72a31f87472d457921ba5e15c0ff3b73522d7.ogg"
		"line-320":
			return row.get("h462_pc") == 14044 and row.get("action") == "replace_by_same_line_owner" \
				and row.get("old_path") == "res://media/d0/d039a582c501d722babc8590c07897d7fa648dbb3940fb74e0bbcef7af0d2080.ogg"

		"line-833":
			return row.get("h462_pc") == 36500 and row.get("action") == "replace_by_same_line_owner" \
				and row.get("old_path") == "res://media/df/dfda5f5cbcbc029c1c13269c9aa72a31f87472d457921ba5e15c0ff3b73522d7.ogg"
	return false


func _fail(reason: String) -> bool:
	last_error = reason
	return false


static func _owns(reference: Dictionary) -> bool:
	return reference.get("source") == SOURCE and reference.get("scene") == SCENE


func suppress_legacy(reference: Dictionary, step: Dictionary) -> bool:
	if not _owns(reference) or step.get("id") != reference.get("step") \
			or step.get("command") != "audio.se_play" or step.get("priority") != "production_fallback" \
			or step.get("origin", {}).get("system") != "legacy_production":
		return false
	var binding: Dictionary = _by_legacy.get(step["id"], {})
	return not binding.is_empty() and step.get("media", {}).get("product_asset") == binding["old_product_asset"]


func leave_scene(state: Dictionary) -> void:
	if state.get("ot") is Dictionary:
		state["ot"].erase(STATE_KEY)


func note_line_accepted(state: Dictionary, reference: Dictionary, receipt: Dictionary) -> void:
	if not _owns(reference) or not state.get("ot") is Dictionary:
		return
	# H667 and the clear instruction conclude the outgoing source wait. A
	# normal Godot advance corresponds to the zero-return reading path.
	var ot: Dictionary = state["ot"]
	ot.erase(STATE_KEY)
	var binding: Dictionary = _by_previous.get(reference.get("step"), {})
	var return_value: Variant = receipt.get("ot_wait_return", 0)
	if not binding.is_empty() and return_value == 0:
		ot[STATE_KEY] = {"phase": "passed_previous_wait", "call_id": binding["call_id"]}


func prepare_line(state: Dictionary, reference: Dictionary, step: Dictionary, line: Dictionary) -> void:
	if not _owns(reference) or not state.get("ot") is Dictionary:
		return
	var ot: Dictionary = state["ot"]
	var prior: Variant = ot.get(STATE_KEY)
	ot.erase(STATE_KEY)
	var binding: Dictionary = _by_line.get(reference.get("step"), {})
	if binding.is_empty() or not prior is Dictionary or prior.get("phase") != "passed_previous_wait" \
			or prior.get("call_id") != binding["call_id"] \
			or step.get("origin", {}).get("site", {}).get("source_address") != binding["h462_pc"] - 4:
		return
	# The script writes G850 at reservation_pc before H462 enqueues the line.
	# Player presentation consumes the registered name in the following wait.
	ot[STATE_KEY] = {"phase": "registered", "call_id": binding["call_id"], "pc": int(binding["reservation_pc"])}
	line["ot_g850_call_id"] = binding["call_id"]


func binding_at(reference: Dictionary) -> Dictionary:
	return _by_line.get(reference.get("step"), {}) if _owns(reference) else {}


func registered(state: Dictionary, reference: Dictionary) -> Dictionary:
	var binding := binding_at(reference)
	if binding.is_empty():
		return binding
	var ot: Variant = state.get("ot")
	if not ot is Dictionary:
		return {}
	var pending: Variant = ot.get(STATE_KEY)
	return binding if pending is Dictionary and pending.get("phase") == "registered" \
		and pending.get("call_id") == binding["call_id"] else {}


func note_wait_result(state: Dictionary, reference: Dictionary, result: String) -> void:
	var binding := registered(state, reference)
	if binding.is_empty():
		return
	var ot: Dictionary = state["ot"]
	if result == "denied":
		ot.erase(STATE_KEY)
	else:
		ot[STATE_KEY]["phase"] = "waiting"
		ot[STATE_KEY]["result"] = result


func note_restored_wait(state: Dictionary, reference: Dictionary, setting: int, active: bool) -> void:
	var binding := binding_at(reference)
	if binding.is_empty() or not state.get("ot") is Dictionary:
		return
	var ot: Dictionary = state["ot"]
	if setting == 0:
		ot.erase(STATE_KEY)
	elif active:
		ot[STATE_KEY] = {"phase": "waiting", "result": "restored",
			"call_id": binding["call_id"], "pc": int(binding["reservation_pc"])}


static func play_at_wait(host, reference: Dictionary, binding: Dictionary, setting: int) -> String:
	if binding.is_empty():
		return "unreserved"
	if setting == 0:
		return "denied"
	if host._muted:
		return "muted"
	var path: String = binding["path"]
	var local: String = host._catalog.physical_path(path)
	if local.is_empty() or FastArt.source_sha(local) != binding["sha256"]:
		host._issue(reference, binding, "audio", "ot_g850_original_file_unavailable")
		return "missing"
	var player: AudioStreamPlayer = host._start_sound(SLOT, path, false, 0.0, 0.0)
	if player == null:
		host._issue(reference, binding, "audio", "ot_g850_original_decode_failed")
		return "decode_failed"
	player.set_meta(OWNER_META, binding["call_id"])
	return "playing"


static func finish_wait(host, binding: Dictionary) -> void:
	if binding.is_empty():
		return
	var player: AudioStreamPlayer = host._audio.get(SLOT)
	if player != null and player.get_meta(OWNER_META, "") == binding["call_id"]:
		host._stop_sound(SLOT)



func is_build16_legacy_active_track(value: Dictionary, runtime: Dictionary) -> bool:
	if runtime.has("reference_audio_mode") or runtime.has("normal_source_history_v1") \
			or runtime.has("whole_upgrade_visit_v1"):
		return false
	var location: Dictionary = runtime.get("reference", {})
	if not _owns(location) or runtime.get("product_id") != "main" or runtime.get("event", {}).get("kind") != "line":
		return false
	var flags: Dictionary = runtime.get("state", {}).get("ot", {}).get("flags", {})
	if flags.get("905") != 0 or flags.get("892") != 0 or flags.has("914") or flags.has("915"):
		return false
	var migration: Dictionary = _migrations.get(location.get("step"), {})
	if migration.get("action") != "replace_by_same_line_owner":
		return false
	var tracks: Dictionary = value.get("sounds", {})
	var saved: Variant = tracks.get("se:0")
	if tracks.has(SLOT) or not saved is Dictionary or saved.get("path") != migration["old_path"] \
			or saved.get("loop") != false or saved.has("ot_se_descriptor"):
		return false
	var offset: Variant = saved.get("position")
	return (offset is float or offset is int) and is_finite(float(offset)) and offset >= 0


func repair_snapshot(value: Dictionary, runtime: Dictionary, setting: int) -> Dictionary:
	var reference: Dictionary = runtime.get("reference", {})
	if not _owns(reference) or runtime.get("event", {}).get("kind") != "line":
		return value
	var migration: Dictionary = _migrations.get(reference.get("step"), {})
	var binding := binding_at(reference)
	var sounds: Dictionary = value.get("sounds", {})
	var current: Variant = sounds.get(SLOT)
	var old: Variant = sounds.get(migration.get("channel", ""))
	var old_matches: bool = old is Dictionary and old.get("path") == migration.get("old_path") and old.get("loop") == false
	var deny_current: bool = setting == 0 and current is Dictionary and not binding.is_empty() \
		and current.get("path") == binding["path"]
	if not old_matches and not deny_current:
		return value

	var repaired := value.duplicate(true)
	var tracks: Dictionary = repaired["sounds"]
	if deny_current:
		tracks.erase(SLOT)
	if old_matches:
		tracks.erase(migration["channel"])
		if migration["action"] == "replace_by_same_line_owner" and setting != 0 \
				and runtime.get("reference_audio_mode", "") == "" \
				and not binding.is_empty() and not tracks.has(SLOT):
			var converted: Dictionary = old.duplicate(true)
			converted["path"] = binding["path"]
			tracks[SLOT] = converted
	return repaired


static func tag_restored_sound(host, binding: Dictionary) -> bool:
	if binding.is_empty() or host._audio_paths.get(SLOT) != binding["path"]:
		return false
	var player: AudioStreamPlayer = host._audio.get(SLOT)
	if player == null:
		return false
	player.set_meta(OWNER_META, binding["call_id"])
	return true
