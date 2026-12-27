extends SceneTree
## godot --headless --path game --script ../tools/test_ota_background_restore.gd -- --formal-data-root=/absolute/path/to/formal_data
## Requires the beta1 runtime data. Test all bank rows, including those
## superseded by real menu entries. These counts are pages, not visible bugs.
const Paths := preload("res://formal/data_paths.gd")
const Menu := preload("res://formal/cleared_chapter_select.gd")
const Presentation := preload("res://formal/presentation.gd")
const Restore := preload("res://formal/ota_background_restore.gd")

var menu := Menu.new()
var show := Presentation.new()
var entries := 0
var common := 0
var fixed := [0, 0]
var preserved := [0, 0]
var empty := [0, 0]


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	root.add_child(show)
	show.size = Vector2(1440, 1080)
	var ok := _check_bank()
	show.free()
	quit(0 if ok else 1)


func _check_bank() -> bool:
	if not menu.configure(Paths.flow_dir(), Paths.root().path_join("prelude-chapters")) \
			or not show.configure(Paths.root(), true) or show._catalog.picture_library_status() != "active":
		printerr("Could not load beta1 data at ", Paths.root())
		return false
	for id: String in menu._bookmarks._entries:
		if not id.begins_with("OTA:"):
			continue
		entries += 1
		var row: Dictionary = menu._bookmarks._entries[id]
		var mark: Dictionary = bytes_to_var(row.data.decompress(row.size, FileAccess.COMPRESSION_ZSTD))
		var original := var_to_bytes(mark)
		if not _check_entry(mark) or original != var_to_bytes(mark):
			printerr("OTA background verification failed at ", id)
			return false
	print("OTA entries=", entries, " common=", common, " fixed(front,back)=", fixed,
			" preserved=", preserved, " empty=", empty)
	return entries == 162 and common == 3 and fixed == [70, 51] \
			and preserved == [67, 61] and empty == [17, 42]


func _check_entry(mark: Dictionary) -> bool:
	var catalog = show._catalog
	var ref: Dictionary = mark.runtime.reference
	var old_stage: Dictionary = mark.presentation.stage
	if not old_stage.background.is_empty():
		var prepared := show._prepare_restore_value(mark.presentation, ref)
		if prepared.is_empty() or catalog.texture(prepared.stage.background.asset) == null \
				or prepared.stage.background.args != old_stage.background.args \
				or Restore.common_stage(catalog, old_stage, ref.merged({"scene": "other"}, true)) != old_stage \
				or Restore.common_stage(catalog, old_stage, ref.merged({"source": "OT"}, true)) != old_stage:
			return false
		common += 1
	var saved: Dictionary = mark.presentation.get("ota_visual", {})
	if saved.is_empty():
		return true
	var stage = show._ota_stage()
	stage.restore(saved, catalog, ref)
	if stage._front != saved.front or stage._job != saved.display:
		return false
	for i in 2:
		var side := 0 if i == saved.front else 1
		var old: Dictionary = saved.pages[i].background
		var live: Dictionary = stage._pages[i].background
		if stage._pages[i].camera != saved.pages[i].camera or stage._pages[i].color != saved.pages[i].color:
			return false
		if old.is_empty():
			if not live.is_empty() or stage._backgrounds[i].texture != null:
				return false
			empty[side] += 1
			continue
		if stage._backgrounds[i].texture == null or old.geometry != live.geometry or old.files != live.files:
			return false
		var prior: Dictionary = catalog.restore_picture_asset(old, "background_image", "OTA")
		prior = catalog.restore_platform_snapshot(prior, "OTA", "ota_saved_page_background")
		if catalog.texture(prior) != null:
			if live != prior:
				return false
			preserved[side] += 1
		else:
			if not live.has("image_selection_request") or Restore.restore(catalog, live, ref) != live:
				return false
			fixed[side] += 1
		if side == 0 and ref.scene == "11_3c" and not _guards(catalog, old, live, ref):
			return false
		if side == 0 and ref.scene == "11_3b1":
			# The other choice already has a precise request for this inherited
			# image. Compare the approved renditions, not just the file name.
			var other: Dictionary = menu._bookmarks._entries["OTA:11_3b2"]
			var control: Dictionary = bytes_to_var(other.data.decompress(other.size, FileAccess.COMPRESSION_ZSTD))
			var pages: Dictionary = control.presentation.ota_visual
			var exact: Dictionary = pages.pages[pages.front].background.image_selection_request
			var expected: Dictionary = catalog.picture_selection_record(exact)
			var actual: Dictionary = catalog.picture_selection_record(live.image_selection_request)
			if expected.is_empty() or actual.get("rendition") != expected.rendition:
				return false
		if side == 0 and ref.scene == "12_3a1" and live.image_selection_request.scene != "12_3a0":
			return false
	return true


func _guards(catalog, old: Dictionary, live: Dictionary, ref: Dictionary) -> bool:
	var request: Dictionary = live.image_selection_request
	if request.site != "tob:517" or request.role != "named_scene_image" \
			or Restore.restore(catalog, old, ref.merged({"source": "OT"}, true)) != old:
		return false
	var from_text: Dictionary = JSON.parse_string(JSON.stringify(old))
	if Restore.restore(catalog, from_text, ref).get("image_selection_request") != request:
		return false
	var resized := old.duplicate(true)
	resized.geometry.native_size[0] += 1
	for changed: Dictionary in [resized, old.merged({"files": {"main": "res://media/wrong.png"}}, true),
			old.merged({"operation": "replace_rgba"}, true), old.merged({"asset_key": "ota:pic.lpk:bg43.elg"}, true)]:
		if Restore.restore(catalog, changed, ref) != changed:
			return false
	return true
