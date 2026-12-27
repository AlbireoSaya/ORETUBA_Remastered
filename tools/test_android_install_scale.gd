extends SceneTree
## Run through test_android_install_scale.py in a disposable host profile.
const Install := preload("res://ports/data_install.gd")
const Launcher := preload("res://ports/android_bundle.gd")
const Paths := preload("res://formal/data_paths.gd")


func _initialize() -> void:
	quit(_run())


func _run() -> int:
	var args := OS.get_cmdline_user_args()
	if args.size() != 2:
		return 2
	var root := OS.get_user_data_dir()
	var content := root.path_join("content")
	var i := args[0].to_int()
	if i == -1:
		if not Install.installed(content) or not Paths.select_content(content):
			return 3
		if not FileAccess.file_exists(Paths.manifest_path()):
			return 4
		print("PASS installed data on a fresh launch")
		return 0
	var plan := Install._plan()
	var state := Install.status(content)
	if not state.ok or state.ready or state.completed != i or i >= plan.parts.size():
		return 5
	var part: Dictionary = plan.parts[i]
	var target := root.path_join(".wingless-download-" + part.sha256 + ".part")
	if DirAccess.rename_absolute(args[1], target) != OK:
		return 6
	# This harness verifies already-cached input. No network requests.
	if FileAccess.get_size(target) != int(part.bytes):
		return 7
	var task := Install.new()
	if i == 0:
		var paused := task.install(target, content, func(n: int, _total: int): return n < 1024 * 1024)
		if paused.ok or Install.status(content).completed != 0 or Install.installed(content):
			return 9
		print("PASS interrupted import stays private")
	if i + 1 == state.total:
		var paused := task.install(target, content, Callable(),
			func(n: int, _total: int): return n < 1024 * 1024)
		if paused.ok or Install.status(content).completed != i or Install.installed(content):
			return 10
		print("PASS interrupted final check stays private")
	# The signed client's worker must recognize and verify the complete cache,
	# run its space check, publish this part, and remove the committed input.
	var launcher := Launcher.new()
	var result := launcher._transfer(part, target, content, i)
	launcher.free()
	if not result.ok or result.completed != i + 1 or result.ready != (i + 1 == state.total):
		printerr(result)
		return 11
	if result.ready != Install.installed(content) or FileAccess.file_exists(target):
		return 12
	print("PASS cached part ", i + 1, "/", state.total)
	return 0
