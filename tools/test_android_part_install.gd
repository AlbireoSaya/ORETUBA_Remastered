extends SceneTree
## One import per process. test_android_part_install.py owns the isolated project.
const Install := preload("res://ports/data_install.gd")
var _progress := {}
var _pause := ""


func _record(done: int, total: int, phase: String) -> bool:
	_progress[phase] = [done, total]
	return phase != _pause or done < Install.BLOCK


func _check_paths(user: String, root: String) -> bool:
	var local := Install._storage_path(root)
	var sibling := (user + "-other").path_join("content")
	if local != "user://content" or local.get_base_dir() != "user://" \
			or Install._storage_path(local) != local or Install._storage_path(sibling) != sibling \
			or not Install._stage(root, Install._plan()).begins_with("user://.content-install-"):
		return false
	for bad: String in [user + "//content", user + "/./content", user + "/cache/../content",
			"user:///content", "user://../content", "user://cache/content", "content", root + "/"]:
		if Install.status(bad).ok or Install.installed(bad):
			return false
	return true


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	var root := args[0].path_join("content")
	var path := args[1]
	var user := OS.get_user_data_dir()
	if args[3] == "private":
		root = user.path_join("content")
		if not user.begins_with(args[0] + "/") or not _check_paths(user, root):
			printerr("Unexpected private storage routing or path validation.")
			quit(1)
			return
		var part: Dictionary = Install._plan().parts[path.get_file().to_int()]
		var name := ".wingless-download-%s.part" % part.sha256
		var cache := user.path_join(name)
		# Leave deliberately linked fixtures alone, even if the target exists.
		if not DirAccess.open("user://").is_link(name):
			if DirAccess.copy_absolute(path, cache) != OK:
				quit(1)
				return
			var source := Install._open_part(cache)
			if not source or source.get_path() != "user://" + name:
				printerr("Cached part did not use the native backend.")
				quit(1)
				return
			source.close()
		path = cache
	_pause = args[2]
	var copy := _record.bind("copy")
	var verify := _record.bind("verify")
	var result := Install.new().install(path, root, copy, verify)
	Install.release_plan()
	var installed := Install.installed(root)
	if installed and not Install.CONTENT_SHA256.is_empty() and not Install._cached.is_empty():
		printerr("The signed receipt should allow startup without parsing the download layout.")
		quit(1)
		return
	print(JSON.stringify({"result": result, "progress": _progress, "user": user,
			"status": Install.status(root), "installed": installed}))
	quit()
