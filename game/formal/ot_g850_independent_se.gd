extends RefCounted

const MediaAddress := preload("res://formal/media_address.gd")
const SCENE := "s01_02a.sob"
const START_STEP := "chapter01.audio:s01_02a.sob:12956"
const OWNER_LINE := "line-298"
const SLOT := "se:8"
const ORIGINAL := "1f8f8330ca2734c13035f7ad0228ec65016514cf9d7f09a11d545d748f3d0918"
const LEGACY := "res://media/8b/8b88386d999ce3c5f8aa8685c47c78f46f3a933fe8b8ce37d76a002397d75e73.ogg"


static func is_start(reference: Dictionary, action: Dictionary) -> bool:
	var origin: Dictionary = action.get("origin", {})
	var site: Dictionary = origin.get("site", {})
	var media: Dictionary = action.get("media", {})
	return _at(reference, START_STEP) and action.get("id") == START_STEP and action.get("command") == "audio.se_play" \
		and origin.get("system") == "original_source" and site.get("coordinate") == "SOB_CODE" \
		and site.get("offset") == 12956 and site.get("callee") == 130904 and media.get("site") == 12956 \
		and media.get("use_id") == 5089 and media.get("asset_key") == "OT:SE.LPK/se809.ogg"


static func assign_original_slot(action: Dictionary) -> Dictionary:
	# @130904 receives logical short-SE index 0; this helper maps into
	# physical one-shot slot 8. The rest of the original step stays intact.
	return action.merged({"args": action["args"].merged({"channel": 8}, true)}, true)


static func finish_wait(host, reference: Dictionary, g905: Variant) -> void:
	if not _at(reference, OWNER_LINE) or g905 != 0:
		return
	# @13144 wait returns zero, then @13192 issues the matching stop. Do not
	# withdraw any other owner's playback if a different item occupies slot 8.
	if _is_original(host._audio_paths.get(SLOT, "")):
		host._stop_sound(SLOT)


static func repair_snapshot(value: Dictionary, runtime: Dictionary, setting: int) -> Dictionary:
	if not _at(runtime.get("reference", {}), OWNER_LINE) or runtime.get("event", {}).get("kind") != "line":
		return value
	var g905: Variant = runtime.get("state", {}).get("ot", {}).get("flags", {}).get("905")
	if g905 != 0:
		return value
	var sounds: Dictionary = value.get("sounds", {})
	var old: Variant = sounds.get("se:0")
	var source: Variant = sounds.get(SLOT)
	var same_old: bool = old is Dictionary and old.get("loop") == false \
		and (old.get("path") == LEGACY or _is_original(old.get("path", "")))
	var deny_source: bool = setting == 0 and source is Dictionary and _is_original(source.get("path", ""))
	if not same_old and not deny_source:
		return value
	var repaired := value.duplicate(true)
	var tracks: Dictionary = repaired["sounds"]
	if deny_source:
		tracks.erase(SLOT)
	if same_old:
		tracks.erase("se:0")
		if setting != 0 and not tracks.has(SLOT):
			var path := "%s%s/%s.ogg" % [MediaAddress.R05, ORIGINAL.left(2), ORIGINAL]
			tracks[SLOT] = old.merged({"path": path}, true)
	return repaired


static func _at(reference: Dictionary, step: String) -> bool:
	return reference.get("source") == "OT" and reference.get("scene") == SCENE and reference.get("step") == step


static func _is_original(path: String) -> bool:
	return MediaAddress.suffix(path) == "%s/%s.ogg" % [ORIGINAL.left(2), ORIGINAL]
