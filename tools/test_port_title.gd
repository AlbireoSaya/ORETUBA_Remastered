extends SceneTree
## Run a title test alongside this script against an exported Wingless PCK.

func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	if args.is_empty() or args[0] not in ["test_title_reserve", "test_title_routes", "test_title_exit"]:
		printerr("Expected test_title_reserve, test_title_routes or test_title_exit after --")
		quit(2)
		return
	# --script skips the launcher's _ready. Bind UIDs before the test's preloads.
	var entry := load("res://portable.gd") as Script
	if entry == null or not entry.can_instantiate():
		quit(2)
		return
	var launcher: Control = entry.new()
	var bound: bool = launcher.call("_bind_uids")
	launcher.free()
	if not bound:
		printerr("Could not bind Wingless resource UIDs.")
		quit(2)
		return
	var tools := (get_script() as Script).resource_path.get_base_dir()
	var target := load(tools.path_join(args[0] + ".gd")) as Script
	if target == null or not target.can_instantiate():
		quit(2)
		return
	print("Bound base resource table for ", args[0])
	call_deferred("set_script", target)
	call_deferred("_initialize")
