extends RefCounted
## Only typed, original audio calls may choose an equivalent retained object.
const Address := preload("res://formal/media_address.gd")
const FILE := "audio-payload-r01.json"
const SHA := "00be7761cc18bc7e90403a0a6728fde37a9ffff58452c890662b3ef19941914e"
const BASE := "f4d303ff517b1856d6fe48a1270736bedd59de511a075100eb4f735049f3279e"
const HEX := "0123456789abcdef"

var _entries := {}
var _legacy_voice := {}


func configure(root: String) -> bool:
	_entries.clear()
	_legacy_voice.clear()
	var path := root.path_join(FILE)
	if not FileAccess.file_exists(path):
		return true
	if FileAccess.get_sha256(path) != SHA:
		return false
	var doc: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not doc is Dictionary or doc.get("schema") != "wingless-verified-audio-payload/1" \
			or doc.get("r07_baseline_pck") != BASE or not doc.get("entries") is Array:
		return false
	var retired_paths := {}
	var target_paths := {}
	for row: Variant in doc.entries:
		if not row is Dictionary or not _valid_row(row):
			return false
		var owner: Dictionary = row.owner
		var request := _identity(row.old_uri, owner)
		if _entries.has(request):
			return false
		_entries[request] = row
		retired_paths[row.old_uri] = true
		target_paths[row.read_uri] = true
		if row.get("legacy_unique_page_voice") == true:
			if owner.source != "OTA" or owner.role != "voice_line" or _legacy_voice.has(row.old_uri) \
					or not row.get("story_step") is String or not row.story_step.begins_with("line-"):
				return false
			_legacy_voice[row.old_uri] = {"owner": owner, "step": row.story_step}
	for chosen: String in target_paths:
		if retired_paths.has(chosen):
			return false
	return true


func admission(catalog, uri: String, owner: Dictionary, supplied_sha := "", supplied_bytes := -1) -> Dictionary:
	var row: Dictionary = _entries.get(_identity(uri, owner), {})
	if row.is_empty() or (not supplied_sha.is_empty() and row.old_sha256 != supplied_sha) \
			or (supplied_bytes != -1 and row.old_bytes != supplied_bytes):
		return {}
	var file: String = catalog.physical_path(row.read_uri)
	if file.is_empty():
		return {}
	# Leave verified_part, physical_path and all byte identity checks strict.
	var part: Dictionary = catalog.verified_picture_part(file, row.read_sha256, row.read_bytes, null)
	if part.is_empty():
		return {}
	return part.merged({"old_uri": uri, "old_sha256": row.old_sha256, "old_bytes": row.old_bytes,
		"read_uri": row.read_uri, "encoded_sha256": row.encoded_sha256, "group": int(row.group)})


func legacy_page_voice(uri: String, reference: Dictionary, persisted_carry: bool) -> Dictionary:
	if reference.get("source") != "OTA" or str(reference.get("scene", "")).is_empty():
		return {}
	# Each enrolled old URI has one original page owner. A recorded active
	# page voice can carry beyond that page, as it did before storage sharing.
	var proved: Dictionary = _legacy_voice.get(uri, {})
	if proved.is_empty() or (not persisted_carry and (reference.get("scene") != proved.owner.scene
			or reference.get("step") != proved.step)):
		return {}
	return proved.owner.duplicate()


static func owner(source: String, scene: String, site: int, role: String, use: int, asset: String) -> Dictionary:
	return {"source": source, "scene": scene, "site": site, "role": role, "use_id": use, "asset_key": asset}


static func restored_ot_music(reference: Dictionary, channel: String, sound: Dictionary) -> Dictionary:
	if channel != "bgm" or reference.get("source") != "OT" or reference.get("scene") != "s01_02a.sob" \
			or reference.get("step") != "line-935" or sound.get("ot_track") != 7 \
			or sound.get("ot_site") != 38968 or sound.get("loop") != false:
		return {}
	return owner("OT", "s01_02a.sob", 38968, "bgm_intro", -1, "OT:BGM.LPK/bgm07a.ogg")


static func _identity(uri: String, who: Dictionary) -> String:
	return JSON.stringify([uri, who.get("source"), who.get("scene"), int(who.get("site", -1)),
		who.get("role"), int(who.get("use_id", -1)), who.get("asset_key")])


static func _valid_row(row: Dictionary) -> bool:
	var old: Variant = row.get("old_uri")
	var read: Variant = row.get("read_uri")
	if not old is String or not read is String or old == read:
		return false
	var source_file := Address.suffix(old)
	var target_file := Address.suffix(read)
	if source_file.get_extension() != "ogg" or target_file.get_extension() != "ogg" \
			or source_file.get_file().get_basename() != row.get("old_sha256") \
			or target_file.get_file().get_basename() != row.get("read_sha256") \
			or row.old_sha256 == row.read_sha256 or not _positive_int(row.get("old_bytes")) \
			or not _positive_int(row.get("read_bytes")) or not _positive_int(row.get("group")) \
			or not _valid_sha(row.get("encoded_sha256")) or not _valid_sha(row.get("pcm_sha256")):
		return false
	var who: Variant = row.get("owner")
	return who is Dictionary and who.get("source") in ["OT", "OTA"] \
		and who.get("scene") is String and not who.scene.is_empty() and _positive_int(who.get("site")) \
		and who.get("role") in ["bgm_intro", "voice_line"] \
		and (who.get("use_id") == -1 or _positive_int(who.get("use_id"))) \
		and who.get("asset_key") is String and not who.asset_key.is_empty()


static func _positive_int(value: Variant) -> bool:
	return (value is int or value is float) and value > 0 and value == floorf(float(value))


static func _valid_sha(value: Variant) -> bool:
	if not value is String or value.length() != 64:
		return false
	for digit: String in value:
		if not HEX.contains(digit):
			return false
	return true
