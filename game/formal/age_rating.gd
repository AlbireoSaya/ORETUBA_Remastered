extends RefCounted

const FlowSource = preload("res://formal/flow_source_entry.gd")
const Bath = preload("res://formal/ot_bath_rating.gd")
const SCHEMA := "wingless-age-rating/1"
const RULES := "age-rating-r01.json"
const PICTURE := "age-intermission.png"
const SETTINGS := "user://content-rating.cfg"
const NOTE := "此内容在全年龄模式下不可直接打开。"
const SAVE_NOTE := "此存档暂不能在全年龄模式下恢复。可切回 R18 或选择其他存档。"
const SOURCES := ["OT","OTA","OTR","OTV","Prelude","NP"]

var ready := false
var _scenes: Dictionary = {}
var _chapter_ids: Dictionary = {}
var _protected_gallery_entries: Dictionary = {}
var _protected_gallery_assets: Dictionary = {}
var _protected_recalls: Dictionary = {}
var _prelude_chapter_ids: Dictionary = {}
var _safe_gallery_entries: Dictionary = {}
var _safe_recalls: Dictionary = {}
var _mirror_entry := false


static func saved_preference() -> bool:
	var config := ConfigFile.new()
	return config.load(SETTINGS) == OK and config.get_value("content","all_ages",false) == true


static func store_preference(enabled: bool) -> bool:
	var config := ConfigFile.new()
	config.set_value("content","all_ages",enabled)
	var staging := SETTINGS + ".next"
	if config.save(staging) != OK:
		return false
	return DirAccess.rename_absolute(ProjectSettings.globalize_path(staging),ProjectSettings.globalize_path(SETTINGS)) == OK


func configure(root: String) -> bool:
	ready = false
	var path := root.path_join(RULES)
	if not FileAccess.file_exists(path):
		return false
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	return install_rules(data)


func install_rules(data: Variant) -> bool:
	ready = false
	if not data is Dictionary or data.get("schema") != SCHEMA or not data.get("scenes") is Dictionary:
		return false
	var scenes: Dictionary = {}
	var destinations: Array[Dictionary] = []
	var definitions: Dictionary = data.scenes
	var supplement: bool = data.get("version") == "r05" and definitions.has("OT:s04_05e.sob")
	var mirror_entry: bool = supplement and not definitions.has(Bath.MIRROR)
	if supplement:
		definitions = definitions.merged({Bath.BATH: Bath.bath_interval(), Bath.MIRROR: Bath.mirror_interval()})
	for id: String in definitions:
		if not _scene_id_valid(id):
			return false
		var scene: Variant = definitions[id]
		if not scene is Dictionary or not scene.get("ranges",[]) is Array:
			return false
		var by_step: Dictionary = {}
		for item: Variant in scene.get("ranges",[]):
			if not item is Dictionary or not item.get("start") is String or item.start.is_empty():
				return false
			var resume: Dictionary = _resume_reference(id,item.get("resume"))
			if resume.is_empty():
				return false
			var paths: Variant = item.get("steps",[])
			if not paths is Array:
				return false
			var native: Variant = item.get("native_resume",{})
			var carry: Variant = item.get("carry_safe_stage",false)
			var predecessor: Variant = item.get("carry_source_predecessor","")
			if not native is Dictionary or not carry is bool or not predecessor is String:
				return false
			if not predecessor.is_empty() and (id != _reference_scene(resume) or not id.begins_with("OT:") or predecessor not in paths + [item.start]):
				return false
			var record := {"start":item.start,"resume":resume,"scene":id,
				"native_resume":native,"carry_safe_stage":carry,"carry_source_predecessor":predecessor}
			destinations.append(resume)
			for step: Variant in paths + [item.start]:
				if not step is String or step.is_empty() or (by_step.has(step) and by_step[step] != record):
					return false
				by_step[step] = record
		if by_step.is_empty() and scene.get("full") != true:
			return false
		scenes[id] = {"by_step":by_step,"full":scene.get("full") == true}
	var chapter_ids := _string_set(data.get("chapter_ids",[]))
	var entries := _string_set(data.get("gallery_entries",[]))
	var assets := _string_set(data.get("gallery_assets",[]))
	var recalls := _string_set(data.get("recall_entries",[]))
	var prelude := _string_set(data.get("prelude_chapters",[]))
	var safe_gallery := _string_set(data.get("all_ages_gallery_entries",[]))
	var safe_recalls := _string_set(data.get("all_ages_recall_entries",[]))
	if not chapter_ids.ok or not entries.ok or not assets.ok or not recalls.ok or not prelude.ok or not safe_gallery.ok or not safe_recalls.ok:
		return false
	# A destination belongs to a range. A long range has many step
	# keys, all pointing to its single, already validated record.
	for destination: Dictionary in destinations:
		if not _protected_interval(scenes,destination).is_empty():
			return false
	_scenes = scenes
	_mirror_entry = mirror_entry
	_chapter_ids = chapter_ids.items
	_protected_gallery_entries = entries.items
	_protected_gallery_assets = assets.items
	_protected_recalls = recalls.items
	_prelude_chapter_ids = prelude.items
	_safe_gallery_entries = safe_gallery.items
	_safe_recalls = safe_recalls.items
	# The gallery displays raw pictures. In the story the mirror is
	# composited with steam. Do not block its stage instructions.
	for rule: Array in Bath.PICTURES.values():
		_protected_gallery_entries[rule[1]] = true
	var rules := Bath.asset_rules()
	for asset: String in rules:
		if rules[asset] == Bath.HIDDEN:
			_protected_gallery_assets[asset] = true
	ready = true
	return true


func chapter_locked(node_id: String) -> bool:
	if _mirror_entry and node_id == Bath.MIRROR and not _chapter_ids.has(node_id):
		return false
	if _chapter_ids.has(node_id) or _scenes.has(node_id):
		return true
	var route := FlowSource.ota_route(node_id)
	return not route.is_empty() and _scenes.get("OTA:"+str(route.get("scene","")),{}).get("full") == true


func scene_locked(reference: Dictionary) -> bool:
	return chapter_locked(_reference_scene(reference))


func protected_interval(reference: Dictionary) -> Dictionary:
	return _protected_interval(_scenes,reference)


func mirror_opening(reference: Dictionary) -> bool:
	return _mirror_entry and _reference_scene(reference) == Bath.MIRROR \
		and protected_interval(reference).get("start") == Bath.MIRROR_START


func gallery_entry_locked(entry_id: String) -> bool:
	return _protected_gallery_entries.has(entry_id)


func gallery_asset_locked(asset: String) -> bool:
	return _protected_gallery_assets.has(asset)


func recall_locked(id: String) -> bool:
	return _protected_recalls.has(id) or chapter_locked(id)


func allows_gallery_entry(entry_id: String, kind: String) -> bool:
	if not ready:
		return false
	match kind:
		"picture":
			return _safe_gallery_entries.has(entry_id) and not gallery_entry_locked(entry_id)
		"recall":
			return _safe_recalls.has(entry_id) and not recall_locked(entry_id)
	return false


func is_adult_gallery_entry(entry_id: String) -> bool:
	return gallery_entry_locked(entry_id)


func stage_has_protected_asset(stage: Dictionary) -> bool:
	return _has_protected_asset(stage)


func _has_protected_asset(value: Variant) -> bool:
	if value is Dictionary:
		for field in ["asset_key","asset_path","path","product_asset","resource"]:
			var key: Variant = value.get(field)
			if key is String and gallery_asset_locked(key):
				return true
		for field: Variant in value:
			var item: Variant = value[field]
			if field == "files" and item is Dictionary:
				for address: Variant in item.values():
					if address is String and gallery_asset_locked(address):
						return true
			if (item is Dictionary or item is Array) and _has_protected_asset(item):
				return true
	elif value is Array:
		for item: Variant in value:
			if (item is Dictionary or item is Array) and _has_protected_asset(item):
				return true
	return false


static func _protected_interval(scenes: Dictionary,reference: Dictionary) -> Dictionary:
	var scene: Dictionary = scenes.get(_reference_scene(reference),{})
	if scene.is_empty():
		return {}
	var step: String = str(reference.get("step",""))
	var intervals: Dictionary = scene.by_step
	var interval: Dictionary = intervals.get(step,{})
	if not interval.is_empty():
		return interval.duplicate(true)
	if scene.full and intervals.is_empty():
		return {"start":"","resume":{},"scene":_reference_scene(reference)}
	return {}


static func _reference_scene(reference: Dictionary) -> String:
	return "%s:%s" % [reference.get("source",""),reference.get("scene","")]


static func _resume_reference(id: String,target: Variant) -> Dictionary:
	var boundary: int = id.find(":")
	var result := {"source":id.left(boundary),"scene":id.substr(boundary+1)}
	if target is String and not target.is_empty():
		result["step"] = target
		return result
	if target is Dictionary and target.size() == 3 and target.get("source") is String and target.get("scene") is String \
		and target.get("step") is String and not target.step.is_empty() and _scene_id_valid(_reference_scene(target)):
		return target.duplicate(true)
	return {}


static func _scene_id_valid(id: String) -> bool:
	var delimiter := id.find(":")
	return delimiter > 0 and id.left(delimiter) in SOURCES and delimiter < id.length()-1


static func _string_set(values: Variant) -> Dictionary:
	if not values is Array:
		return {"ok":false}
	var members := {}
	for value: Variant in values:
		if not value is String or value.is_empty():
			return {"ok":false}
		members[value] = true
	return {"ok":true,"items":members}


func prelude_bookmark_locked(mark: Dictionary) -> bool:
	if not ready:
		return true
	var identity: Variant = mark.get("identity")
	if not identity is Dictionary:
		return false
	var id := str(identity.get("chapter_row",""))
	if _prelude_chapter_ids.has(id):
		return true
	var scene := str(identity.get("source_scene",identity.get("scene","")))
	return not scene.is_empty() and chapter_locked("Prelude:"+scene)
