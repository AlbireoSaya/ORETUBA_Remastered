extends "res://formal/vendor/execution_store.gd"
const FastArchive := preload("res://fast/archive.gd")

const Compiled := preload("res://formal/ota_compiled_program.gd")
const Data := preload("res://formal/data_paths.gd")

const ENTRIES := {
 "11_2a": {
  "old": "83e16808c3026ed8fc0bf9d0c57d1efba9631cc60ccab607ecae57abd5cfd373",
  "sha256": "b14f5d75abc1614f59dac9e0bcb6a818adaff3c966227428c5a0ffe70f624fae",
  "file": "ota-test/11_2a.json"
 },
 "13_3c0": {
  "old": "0c29f54691bc27a272d315c540f27dcf9879585dbecf81a8d46977557a19f61c",
  "sha256": "fac9d407d89587617a2a1bc1bf7fb868d7516f8f4a2fe2ad3cd255f7d26623e1",
  "file": "ota-test/13_3c0.json"
 },
 "13_3c1": {
  "old": "c3629e348e2cd0596afdeb8ef8d30a5eb446fe03bc463752e101587f726e6d4f",
  "sha256": "003562cf8fdeb2f9c051b8482009a9f89aa789ad36d92e0235d072c0f8e24868",
  "file": "ota-test/13_3c1.json"
 },
 "13_3c2": {
  "old": "b702759060233dee667dd155af69284dcd10a8536563839093fdfe40e19b1ef5",
  "sha256": "b379a77d4e6ce79add78934815943753bb3b448622734515200e69cd2c0a344f",
  "file": "ota-test/13_3c2.json"
 }
}

var _legacy_entries := {}

func open_manifest(path: String, text_root: String) -> bool:
	_legacy_entries.clear()
	if not super.open_manifest(path, text_root):
		return false
	if _install_overlay():
		return true
	# An error after a partial overlay invalidates both revisions.
	_clear_manifest()
	_legacy_entries.clear()
	return false


func _install_overlay() -> bool:
	var index := Compiled.read_index(Data.root())
	if not index.ok:
		return _fail(index.error)
	if Compiled.active():
		for name: String in index.scenes:
			var base: Dictionary = _scene_files.get("OTA", {}).get(name, {})
			if base.is_empty():
				return _fail("OTA 累计场缺少原 r07 的场身份：" + name)
			_legacy_entries[name] = base
			_scene_files.OTA[name] = index.scenes[name]
		return true
	for name: String in ENTRIES:
		var original: Dictionary = _scene_files.get("OTA", {}).get(name, {})
		var replacement: Dictionary = ENTRIES[name]
		if original.get("sha256") != replacement.old or FastArchive.get_sha256(_pack_root.path_join(replacement.file)) != replacement.sha256:
			return _fail("OTA 隔离场指纹不匹配：" + name)
		_scene_files.OTA[name] = replacement
	return true


func load_scene(source: String, scene: String, revision := "") -> Dictionary:
	if source != "OTA" or not revision.is_empty() or not _legacy_entries.has(scene):
		return super.load_scene(source, scene, revision)
	var selected: Dictionary = _scene_files.OTA[scene]
	var file := String(selected.pack_root).path_join(selected.file)
	var doc := _validate_scene(_read_object(file, selected.sha256), source, scene, file)
	if doc.is_empty():
		return doc
	var base: Dictionary = _legacy_entries[scene]
	var old := _read_object(_pack_root.path_join(base.file), base.sha256)
	if not old.get("entry") is String or old.entry.is_empty():
		return _fail_object("OTA 累计场旧入口无法核对：" + scene)
	var content := Compiled.attach(doc, old.entry, selected)
	if content.is_empty():
		return _fail_object("OTA 累计场索引已失效，请重新加载：" + scene)
	return content
