extends SceneTree
## Isolated, full-size synthetic installation invoked by test_data_scale.py.
const Install := preload("res://ports/data_install.gd")
var _verified := 0
var _all := 0


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() != 2 or ProjectSettings.get_setting("application/config/name") != "Synthetic WLD scale":
		quit(2)
		return
	_all = int(args[1])
	quit(0 if _run(args[0]) else 1)


func _verify(done: int, total: int) -> bool:
	if done < _verified or total != _all:
		return false
	_verified = done
	return true


func _run(parent: String) -> bool:
	var folder := parent.path_join("volumes")
	var user := OS.get_user_data_dir()
	if not user.begins_with(parent + "/"):
		return false
	var root_path := user.path_join("content")
	var files := PackedStringArray()
	for name in DirAccess.get_files_at(folder):
		files.append(folder.path_join(name))
	files.reverse()
	var count: int = Install.status(root_path).total
	var order := Install.ordered(files, root_path)
	if order.size() != count or count < 2:
		return false
	for i in count:
		var result := Install.new().install(order[i], root_path, Callable(), _verify)
		if not result.ok or result.completed != i + 1 or result.ready != (i == count - 1):
			printerr("WLD failed ", result)
			return false
		print("WLD ", i + 1, "/", count)
	Install.release_plan()
	if not Install.installed(root_path) or not Install.is_ready(root_path) or _verified != _all:
		return false
	print("PASS synthetic WLD ", _verified, " bytes")
	return true
