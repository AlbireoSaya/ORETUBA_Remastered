extends RefCounted
const FastArchive := preload("res://fast/archive.gd")
## All routes are offered independently of personal visits. Selection still
## requires a verified original menu entry or a packaged restore position.

const Directory := preload("res://formal/navigation_chapter_directory.gd")
const FlowSourceEntry := preload("res://formal/flow_source_entry.gd")
const OTAGalleryRows := preload("res://formal/ota_gallery_rows.gd")
const OTACompiled := preload("res://formal/ota_compiled_program.gd")
const PreludeGate := preload("res://formal/prelude_six_chapter_gate.gd")
const BookmarkBank := preload("res://formal/chapter_entry/bookmark_bank.gd")
const DIRECTORY_SHA := "e242a19207434d7c1301edac433d6e765d7dffb6824b372c6a4763aece8942f3"
const MANIFEST_SHA := "7471d9d09bde0336a5f4d36472a1c8caad5728f05de3de4a237e951b1fd98f69"
const OPENING := "OT:s00_00.sob"
const DOMAIN := "cleared"
const UNAVAILABLE := "这章的原入口暂时无法载入。"

var _directory := Directory.new()
var _prelude := PreludeGate.new()
var _bookmarks := BookmarkBank.new()
var _prelude_ready := false
var _loaded := false


func configure(flow_root: String, prelude_root: String) -> bool:
	if _loaded:
		return true
	var path := flow_root.path_join("chapter-directory-r01.json")
	var data_root := flow_root.get_base_dir()
	if (FastArchive.get_sha256(path) != DIRECTORY_SHA
			or FastArchive.get_sha256(data_root.path_join("执行稿/r07/manifest.json")) != MANIFEST_SHA
			or not _directory.load_file(path)):
		return false
	_prelude_ready = _prelude.bind(prelude_root)
	_bookmarks.configure(data_root, DIRECTORY_SHA, _directory)
	_loaded = true
	return true


func listing(store: Object, profile: Dictionary) -> Array[Dictionary]:
	var result: Array[Dictionary] = []
	for page: Dictionary in _directory.views:
		for placement: Dictionary in page.nodes:
			result.append(offer(placement.node_id, store, profile))
	return result


func offer(id: String, store: Object, profile: Dictionary) -> Dictionary:
	if not _loaded or _directory.ordinary_children.has(id) or _directory.prelude_services.has(id):
		return {}
	var chapter: Dictionary = _directory.chapters.get(id, {})
	if chapter.is_empty():
		return {}
	var row := {"id": id, "node_id": id, "page": chapter.page, "label": chapter.title,
		"kind": "unavailable", "product": "", "available": false, "reason": UNAVAILABLE}
	var original := _original_entry(id, chapter, store, profile)
	if not original.is_empty():
		return row.merged(original, true).merged({"available": true, "reason": ""}, true)
	var bookmark := _bookmarks.offer(id)
	if not bookmark.is_empty():
		row.merge(bookmark, true)
		row.available = true
		row.reason = ""
		if row.kind == "prelude_checkpoint":
			row.product = "prelude-intake"
	return row


func selection(id: String, store: Object, profile: Dictionary) -> Dictionary:
	var row := offer(id, store, profile)
	if row.get("kind") not in ["prelude_checkpoint", "bookmark"]:
		return row
	var resolved := _bookmarks.resolve(id, _directory.chapters[id], _directory.picture_sources.get(id, ""))
	if resolved.is_empty():
		row.available = false
		row.reason = UNAVAILABLE
	else:
		row.merge(resolved, true)
	return row


func _original_entry(id: String, chapter: Dictionary, store: Object, profile: Dictionary) -> Dictionary:
	var route: Dictionary = _directory.entries_by_node.get(id, {})
	var scene: String = id.trim_prefix(id.get_slice(":", 0) + ":")
	if route.get("kind") == "prelude":
		if _prelude_ready and _prelude.entry(route.row).get("scene") == route.scene:
			return {"kind": "prelude", "product": "prelude-intake", "flow_entry": route.duplicate(false)}
	elif not route.is_empty() and FlowSourceEntry.known(route.id) and FlowSourceEntry.allowed(route.id, profile):
		return {"kind": "flow_entry", "product": "np-asuka" if route.id == FlowSourceEntry.NP_ENTRY else "after-story",
			"flow_entry": route.duplicate(false)}
	if id.begins_with("OTA:") and OTACompiled.active():
		var gallery: Dictionary = OTAGalleryRows.ENTRIES.get(scene, {})
		var flags: Dictionary = profile.get("side_ota", {})
		if not gallery.is_empty() and FlowSourceEntry.Additional.word(flags, "249") != 0 \
				and FlowSourceEntry.Additional.word(flags, str(gallery.flag)) != 0:
			return {"kind": "ota_gallery", "product": "after-story", "gallery_scene": scene}
	if id == OPENING:
		var step: Variant = chapter.get("entry_step")
		var target: Dictionary = store.entry()
		if target == {"source": "OT", "scene": scene, "step": step}:
			return {"kind": "chapter", "product": "main", "target": target.duplicate(false)}
	return {}
