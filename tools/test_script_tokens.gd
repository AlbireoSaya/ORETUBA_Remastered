extends SceneTree
## Load each exported script by its original path without creating scenes or instances.

func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() != 1 and not (args.size() == 2 and args[1] == "--windows"):
		quit(2)
		return
	var names := FileAccess.get_file_as_string(args[0]).split("\n", false)
	if names.is_empty():
		quit(2)
		return
	# Windows ships a UID cache in the PCK. Portable Linux builds restore
	# the UID table in the launcher, whose _ready is skipped by --script.
	if args.size() == 1:
		var launcher: Control = load("res://portable.gd").new()
		var bound: bool = launcher.call("_bind_uids")
		launcher.free()
		if not bound:
			quit(2)
			return
	var loaded: Array[Script] = []
	for name: String in names:
		var path := "res://" + name
		var source := ResourceLoader.load(path, "Script") as Script
		if not source or not source.can_instantiate() or source.resource_path != path:
			printerr("Script load failed ", path)
			quit(1)
			return
		loaded.append(source)
	print("PASS loaded scripts ", loaded.size())
	quit()
