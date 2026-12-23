extends RefCounted
const OTA_PERSON := {"ota/12_2a#26": 2, "ota/12_2b#19": 2, "ota/13_1b#180": 2, "ota/13_3a#70": 2, "ota/13_4a#29": 2, "ota/13_4d#43": 2, "ota/14_1a#21": 2, "ota/14_2a#42": 2, "ota/14_2a#59": 2, "ota/14_2a#62": 2, "ota/14_2a#63": 2, "ota/14_2a#152": 2, "ota/14_3b#13": 2, "ota/14_3b#142": 2, "ota/14_4c#51": 2, "ota/14_4c#53": 2, "ota/14_7a#67": 2, "ota/24_1a#4": 2, "ota/24_1b#9": 1, "ota/24_1b#14": 2, "ota/24_1b#16": 1, "ota/24_1b#17": 1, "ota/24_1b#21": 1, "ota/24_1b#24": 1, "ota/24_1b#26": 1, "ota/24_1b#28": 1, "ota/24_2b#7": 1, "ota/24_2b#9": 1, "ota/24_2b#12": 1, "ota/24_2b#16": 1, "ota/24_2b#18": 1, "ota/24_2b#20": 1, "ota/24_2b#22": 1, "ota/24_2b#29": 1, "ota/24_2b#33": 1, "ota/24_2b#34": 2, "ota/24_2b#37": 1, "ota/24_2b#39": 1, "ota/24_2b#42": 1, "ota/24_2b#46": 1, "ota/24_2b#70": 2, "ota/24_2b#72": 2, "ota/24_2b#74": 2, "ota/24_2b#96": 2, "ota/24_2b#106": 2, "ota/24_2c#5": 1, "ota/24_2c#11": 1, "ota/24_2c#15": 1, "ota/24_2c#17": 1, "ota/24_2c#19": 1, "ota/24_2c#22": 1, "ota/24_2c#28": 1, "ota/24_2c#63": 2, "ota/24_2d#4": 1, "ota/24_2d#6": 1, "ota/24_2d#8": 1, "ota/24_2d#10": 1, "ota/24_2d#12": 1, "ota/24_2d#14": 1, "ota/24_2d#15": 1, "ota/24_2d#39": 2, "ota/24_3c#33": 1, "ota/24_3c#37": 1, "ota/24_3c#40": 1, "ota/24_3c#42": 1, "ota/24_3c#44": 1, "ota/24_3c#46": 1, "ota/24_3c#48": 1, "ota/24_3c#50": 1, "ota/24_3c#53": 1, "ota/24_3c#58": 1, "ota/24_3c#60": 1, "ota/24_3c#62": 1, "ota/24_3d#41": 1, "ota/24_3d#43": 1, "ota/24_3d#47": 1, "ota/24_3d#49": 1, "ota/24_3d#53": 1, "ota/24_3d#55": 1, "ota/24_3d#57": 1, "ota/24_3d#59": 1, "ota/24_3d#61": 1, "ota/24_3d#63": 1, "ota/24_3d#65": 1, "ota/24_3d#66": 1, "ota/24_3d#67": 1, "ota/24_3d#69": 1, "ota/24_3d#72": 1, "ota/24_3e#5": 2, "ota/24_3e#58": 1, "ota/24_3e#62": 1, "ota/24_3e#63": 1, "ota/24_3e#65": 1, "ota/24_3e#67": 1, "ota/24_3e#69": 1, "ota/24_3e#72": 1, "ota/24_3e#74": 1, "ota/24_3e#76": 1, "ota/24_3e#81": 1, "ota/24_3e#86": 1, "ota/24_3e#88": 1, "ota/24_3e#90": 1, "ota/24_3e#94": 1, "ota/24_3e#96": 1, "ota/24_3e#98": 1, "ota/24_3e#100": 1, "ota/24_3e#104": 1, "ota/24_3e#106": 1, "ota/24_3e#108": 1, "ota/24_3e#110": 1, "ota/24_3e#112": 1, "ota/24_3e#114": 1, "ota/24_4b#49": 1, "ota/24_4b#51": 1, "ota/24_4b#53": 1, "ota/24_4b#55": 1, "ota/24_4b#57": 1, "ota/24_4b#59": 1, "ota/24_4b#61": 1, "ota/24_4b#63": 1, "ota/24_4b#65": 1, "ota/24_4b#67": 1, "ota/24_4b#69": 1, "ota/24_4b#72": 1, "ota/24_4b#74": 1, "ota/41_2#42": 2, "ota/41_4#30": 2, "ota/41_4#68": 2, "ota/41_4#76": 2, "ota/42_2#26": 2, "ota/42_2#28": 2, "ota/42_2#37": 1, "ota/42_2#41": 1, "ota/42_2#47": 1, "ota/42_2#50": 1, "ota/42_2#54": 1, "ota/42_2#56": 1, "ota/42_2#58": 1, "ota/42_2#59": 1, "ota/42_2#60": 1, "ota/42_2#68": 1, "ota/42_2#77": 1, "ota/42_2#79": 1, "ota/42_2#82": 1, "ota/42_2#84": 1, "ota/62_1a#9": 2}
const OTA_MENU_NAME := {"OTA:24_1b@ota:24_1b:1914": "row-0", "OTA:24_2b@ota:24_2b:1823": "row-0", "OTA:24_2c@ota:24_2c:1517": "row-0", "OTA:24_2d@ota:24_2d:1536": "row-0", "OTA:24_3c@ota:24_3c:1609": "row-1", "OTA:24_3d@ota:24_3d:1568": "row-1", "OTA:24_3e@ota:24_3e:1776": "row-1", "OTA:24_4b@ota:24_4b:1708": "row-1"}
const FastData := preload("res://fast/data.gd")
## An execution document proves *where* we are. The pinned manuscript proves
## *what* to display there. Keep both independent of mutable history rows.
const Data := preload("res://formal/data_paths.gd")
const Pin := preload("res://formal/manuscript_pin.gd")
const ROOT := "manuscript-r01"
const MAX_SCENES := 6
# Only these two saved texts predate the content-addressed 12/11 correction.
# Their speaker, execution reference and all non-text fields are still checked.
const EARLIER_OT := {
	"s01_01a.sob:line-69": "0bcc48cb10dc0e321df6b9ceb89e1da2488e2b6a96f43916374f27497c3d0172",
	"s04_09a.sob:line-574": "568a808c8a73fb8b38b51c114f75d723cfb44d9f5e7b71c1dd447dab9e2a567b",
}
static var _directory := ""
static var _index := {}
static var _chapters := {}
static var _supplements := {}
static var _groups := {}
static var _scenes := {}
static var _recent: Array[String] = []
static var last_error := ""

static func _failure(message: String) -> Dictionary:
	last_error = message
	return {}

static func _root() -> String:
	if _directory.is_empty():
		_directory = Data.root().path_join(ROOT)
	return _directory

static func _read(file: String, digest: String, schema: String) -> Dictionary:
	if digest.length() != 64:
		return _failure("重译剧本的摘要不完整。")
	var value: Variant = FastData.document(_root().path_join(file),digest)
	if value == null:
		return _failure("重译剧本校验不符 " + file)


	if not value is Dictionary or value.get("schema") != schema:
		return _failure("重译剧本格式无效 " + file)
	return value

static func _steps(source: String, scene: String) -> Dictionary:
	var key := source + ":" + scene
	if _scenes.has(key):
		if _recent.back() != key:
			_recent.erase(key)
			_recent.append(key)
		return _scenes[key]
	if _index.is_empty():
		var index := _read("index.json", Pin.INDEX_SHA, "wingless-manuscript/1")
		if not index.get("scenes") is Dictionary:
			return {}
		_index = index.scenes
	var descriptor: Variant = _index.get(source, {}).get(scene)
	if not descriptor is Dictionary or not descriptor.get("file") is String \
			or not descriptor.get("sha256") is String:
		return _failure("重译剧本缺少场景 " + key)
	var file: String = descriptor.file
	var prefix := "scenes/" + ("otp" if source == "Prelude" else source.to_lower()) + "/"
	if source == "OT" and file.begins_with("scenes/ot_extra/"):
		prefix = "scenes/ot_extra/"
	if not file.begins_with(prefix) or not file.ends_with(".json") \
			or file.get_file() != file.trim_prefix(prefix) or ":" in file or "\\" in file:
		return _failure("重译剧本场景路径无效 " + key)
	var doc := _read(file, descriptor.sha256, "wingless-scene/1")
	if doc.is_empty():
		return {}
	if doc.get("source") != source or doc.get("scene") != scene or not doc.get("steps") is Dictionary:
		return _failure("重译剧本场景身份有误 " + key)
	if _recent.size() >= MAX_SCENES:
		_scenes.erase(_recent.pop_front())
	_recent.append(key)
	_scenes[key] = doc.steps
	return doc.steps

static func line(source: String, scene: String, step: String) -> Dictionary:
	last_error = ""
	var record: Variant = _steps(source, scene).get(step)
	if not record is Dictionary or not record.get("text") is String or not record.get("speaker") is String \
			or not record.get("id") is String or record.id.is_empty():
		if last_error.is_empty():
			_failure("重译剧本缺少句位 %s:%s@%s" % [source,scene,step])
		return {}
	if source=="OTA" and OTA_PERSON.has(record.id):
		var shown:Dictionary=record.duplicate(false)
		match OTA_PERSON[record.id]:
			1:shown.speaker="鹰志"
			2:shown.text=shown.text.replace("汰架示","鹰志")
		return shown
	return record

static func lookup(ref: Dictionary) -> Dictionary:
	for field: String in ["source", "scene", "step"]:
		if not ref.get(field) is String or ref[field].is_empty():
			return _failure("剧本定位信息不完整。")
	return line(ref.source, ref.scene, ref.step)

static func _digest_matches(digest: String, accepted: Variant) -> bool:
	return accepted == digest or (accepted is Array and accepted.has(digest))

static func legacy_matches(record: Dictionary, text: String, speaker: String) -> bool:
	return _digest_matches(text.sha256_text(), record.get("legacy_sha256")) \
		and _digest_matches(speaker.sha256_text(), record.get("legacy_speaker_sha256"))

static func matches_legacy_page(event: Dictionary, body: Dictionary, page: Dictionary) -> bool:
	var ref: Dictionary = event.get("reference", event)
	var record := lookup(ref)
	return not record.is_empty() and page.get("text_sha256") is String \
		and _digest_matches(page.text_sha256, record.get("legacy_sha256")) and saved_matches(ref, body, record)

static func saved_matches(ref: Dictionary, event: Dictionary, record: Dictionary) -> bool:
	if record.is_empty() or not event.get("text") is String or not event.get("speaker") is String:
		return false
	if event.has("manuscript_id") and event.manuscript_id != record.id:
		return false
	if event.text == record.text and event.speaker == record.speaker:
		return true
	if ref.get("source")=="OTA" and ref.get("scene") is String and ref.get("step") is String:
		var prior:Dictionary=_steps("OTA",ref.scene).get(ref.step,{})
		if prior.get("id")==record.id and prior.get("speaker")==event.speaker and prior.get("text")==event.text:
			return true
	# RC01 saved a manuscript ID with the earlier quotation. History may
	# store only the body. Both must match this exact OT step and speaker.
	if ref.get("source") == "OT" and ref.get("scene") == "s01_01a.sob" and ref.get("step") == "line-17" \
			and record.id == "ot/s01_01a#5" and event.speaker == record.speaker \
			and event.text.sha256_text() == "2a784c65a1c54b6fd3c0cc97e0f1dd1cea1b98ccdd399df87aa187d64ec607cf":
		return true
	if event.has("manuscript_id"):
		return false
	if legacy_matches(record, event.text, event.speaker):
		return true
	return ref.get("source") == "OT" and EARLIER_OT.get(str(ref.scene) + ":" + str(ref.step)) == event.text.sha256_text() \
		and _digest_matches(event.speaker.sha256_text(), record.get("legacy_speaker_sha256"))

# h12_cursor counts code points in the stored, unmarked line. Only an
# authenticated RC01 bookmark with this precise B2 successor changes offsets.
static func restore_cursor(bookmark: Dictionary, restored: Dictionary, offset: int) -> int:
	if offset <= 0 or bookmark.get("h12_cursor") != offset or restored.get("kind") != "line" \
			or restored.get("manuscript_id") != "ot/s01_01a#5":
		return offset
	var runtime: Dictionary = bookmark.get("runtime", {})
	var saved: Dictionary = runtime.get("event", {})
	var ref: Dictionary = runtime.get("reference", {})
	if saved.get("kind") != "line" or saved.get("manuscript_id") != restored.manuscript_id \
			or ref.get("source") != "OT" or ref.get("scene") != "s01_01a.sob" or ref.get("step") != "line-17":
		return offset
	for event: Dictionary in [saved, restored]:
		var at: Dictionary = event.get("reference", {})
		if at.get("source") != ref.source or at.get("scene") != ref.scene or at.get("step") != ref.step:
			return offset
	var row := lookup(ref)
	if row.is_empty() or saved.get("text") == row.text or restored.get("text") != row.text \
			or restored.get("speaker") != row.speaker or not saved_matches(ref, saved, row):
		return offset
	var previous: String = saved.text
	var start := previous.find("ぼく")
	if start < 0 or offset <= start or offset > previous.length() or previous.replace("ぼく", "僕(boku)") != row.text:
		return offset
	if offset < start + "ぼく".length():
		return start
	return offset + row.text.length() - previous.length()

static func apply_line(target: Dictionary, record: Dictionary) -> void:
	target.text = record.text
	target.speaker = record.speaker
	target["manuscript_id"] = record.id

# A cue addition has its own signature. The base cue revision remains the
# immutable identity of historical stage visits, including whole-scene saves.
static func supplement(scene: String, base_sha: String) -> Dictionary:
	last_error = ""
	if _supplements.is_empty():
		var doc := _read("supplement.json", Pin.SUPPLEMENT_SHA, "wingless-supplement/1")
		if not doc.get("scenes") is Dictionary:
			return _failure("补显原位表不完整。")
		_supplements = doc.scenes
	if not _supplements.has(scene):
		return {}
	var patch: Dictionary = _supplements[scene]
	if patch.get("scene_sha256") != base_sha or patch.get("scene") != scene or patch.get("source") != "OT":
		return _failure("补显原位与执行场景不符 " + scene)
	return patch.merged({"suppress": []})

static func chapter(node_id: String) -> Dictionary:
	var split := node_id.find(":")
	if split <= 0:
		return {}
	if _chapters.is_empty():
		var doc := _read("chapters.json", Pin.CHAPTERS_SHA, "wingless-chapters/1")
		if not doc.get("scenes") is Dictionary:
			return {}
		_chapters = doc.scenes
	return _chapters.get(node_id.left(split), {}).get(node_id.substr(split + 1), {}).duplicate()

static func menu(group: String, previous_ota:=false) -> Dictionary:
	last_error = ""
	if _groups.is_empty():
		var doc := _read("choices.json", Pin.CHOICES_SHA, "wingless-choices/1")
		if not doc.get("groups") is Dictionary:
			return {}
		_groups = doc.groups
	var shown:Dictionary=_groups.get(group, {}).duplicate(true)
	if not previous_ota and OTA_MENU_NAME.has(group) and shown.get("options",{}).get(OTA_MENU_NAME[group])=="汰架示":
		shown.options[OTA_MENU_NAME[group]]="鹰志"
	return shown

static func group_for(ref: Dictionary) -> String:
	return "%s:%s@%s" % [ref.get("source", ""), ref.get("scene", ""), ref.get("step", "")]

static func localize_menu(event: Dictionary, branch: Dictionary = {}, previous_ota:=false) -> bool:
	var ref: Dictionary = branch if not branch.is_empty() else event.get("reference", event)
	var group := group_for(ref)
	var copy := menu(group, previous_ota)
	if copy.is_empty():
		# Separately generated engine confirmations have no script options.
		if not last_error.is_empty():
			return false
		var generated: bool = ref.get("source") == "NP" and event.get("options", []).all(
			func(option): return not str(option.get("id", "")).begins_with("row-"))
		if not generated:
			_failure("重译剧本缺少选项 " + group)
		return generated
	var seen := {}
	for option: Dictionary in event.get("options", []):
		if seen.has(option.get("id")):
			_failure("重译选项出现重复原位 " + group)
			return false
		seen[option.get("id")] = true
		var label: Variant = copy.get("options", {}).get(option.get("id"))
		if not label is String or label.is_empty():
			_failure("重译选项缺少原位 " + group + "/" + str(option.get("id")))
			return false
		if option.has("age_original_text"):
			option.age_original_text = label
		if not option.has("age_original_enabled"):
			option.text = label
		if option.has("label"):
			option.label = label
	if seen.size() != copy.get("options", {}).size():
		_failure("重译选项的数量与原选单不一致 " + group)
		return false
	if copy.get("prompt") is String:
		event["prompt"] = copy.prompt
	if copy.has("prompt_speaker"):
		event["prompt_speaker"] = copy.prompt_speaker
	return true


# Some precompiled chapter cards stored JSON integer fields as int. A binary
# Dictionary comparison rejects their float counterparts. Keep object keys,
# row order, strings and booleans exact and only bridge lossless integers.
static func same_source_value(saved: Variant, original: Variant, depth := 0) -> bool:
	if depth > 32:
		return false
	if typeof(saved) != typeof(original):
		if saved is int and original is float:
			return absf(original) <= 9007199254740991.0 and float(saved) == original
		if original is int and saved is float:
			return absf(saved) <= 9007199254740991.0 and saved == float(original)
		return false
	if original is Dictionary:
		if saved.size() != original.size():
			return false
		for key: Variant in original:
			if not saved.has(key) or not same_source_value(saved[key], original[key], depth + 1):
				return false
		return true
	if original is Array:
		if saved.size() != original.size():
			return false
		for i: int in original.size():
			if not same_source_value(saved[i], original[i], depth + 1):
				return false
		return true
	return saved == original
