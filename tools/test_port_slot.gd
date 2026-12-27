extends SceneTree
## Only run inside the throwaway profile created by the companion test.
const Storage = preload("res://formal/player_storage.gd")
const Menu = preload("res://formal/cleared_chapter_select.gd")
const Paths = preload("res://formal/data_paths.gd")
const ENTRY = "OT:s01_04f1.sob"


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	var flags := OS.get_cmdline_user_args()
	var first := "--qa-write-slot" in flags
	var approved := "--qa-profile=" + OS.get_user_data_dir().simplify_path()
	if approved not in flags or not FileAccess.file_exists("user://.temporary-profile"):
		printerr("Missing disposable test directory")
		quit(2)
		return
	if Storage.save_root() != "user://formal-saves" \
			or (first and DirAccess.dir_exists_absolute(Storage.save_root())):
		printerr("Unexpected save directory")
		quit(2)
		return
	var ok := false
	if change_scene_to_file(ProjectSettings.get_setting("application/run/main_scene")) == OK:
		var until := Time.get_ticks_msec() + 100000
		while Time.get_ticks_msec() < until:
			await process_frame
			if current_scene == null or current_scene.name != "FormalPlayer" \
					or not current_scene.get("_title_data_initialized"):
				continue
			if current_scene._ui._slot_scan != null or current_scene._ui._slot_domain.is_empty():
				continue
			ok = _check(current_scene, first)
			current_scene.notification(Node.NOTIFICATION_WM_CLOSE_REQUEST)
			current_scene.queue_free()
			break
	for i in 12:
		await process_frame
	print("TITLE SLOT ", "write" if first else "reload", " ", "PASS" if ok else "FAIL")
	quit(0 if ok else 1)


func _check(player: Node, first: bool) -> bool:
	var key := Storage.slot_key(1)
	var more := player.get_node("Title/Artwork/Menu/Button2") as Button
	print("TITLE SLOT available=", player._available, " disabled=", more.disabled)
	if not player._available or more.disabled != first:
		return false
	if first:
		if not player._session._prepare() or not player._ensure_full_presentation():
			printerr("Could not prepare the player")
			return false
		var menu := Menu.new()
		if not menu.configure(Paths.flow_dir(), Paths.root().path_join("prelude-chapters")):
			printerr("Could not read the chapter index")
			return false
		var choice: Dictionary = menu.selection(ENTRY, null, {})
		if choice.get("kind") != "bookmark" or not player._valid_bookmark(choice.bookmark):
			printerr("Missing bookmark ", choice.get("kind"))
			return false
		player._current_product = choice.bookmark.product
		var outcome: Dictionary = player._write_slot(key, choice.bookmark)
		if outcome.status != "saved":
			printerr("Slot write failed ", outcome.status)
			return false
	var read: Dictionary = player._read_slot(key)
	var payload: Dictionary = read.get("payload", {})
	var marker: Dictionary = payload.get("bookmark", {})
	var reference: Dictionary = marker.get("runtime", {}).get("reference", {})
	var valid: bool = player._valid_bookmark(marker)
	print("TITLE SLOT valid=", valid, " schema=", payload.get("schema"), " scene=", reference.get("scene"))
	return payload.get("schema") == player.SAVE_SCHEMA and valid \
		and reference.get("scene") == "s01_04f1.sob"
