extends SceneTree
## Headless cancellation test for the same warm resource set used at handoff.
var refs := []
var early := false


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	early = "exit" in OS.get_cmdline_user_args()
	var warm := preload("res://formal/main_opening_script_cache.gd").new()
	warm.start(self)
	if warm._pending.size() != 20:
		print("FAILED cache startup ", warm._pending.size())
		quit(2)
		return
	print("requests ",warm._pending.size())
	root.tree_exiting.connect(_on_exit.bind(warm))
	if early:
		quit()
		return
	# Real live consumers can load a path while the worker is still running.
	for path: String in warm.PATHS:
		var script: Script = load(path)
		if script == null or not script.can_instantiate():
			quit(3)
			return
		refs.append(script)
	for iteration in range(120):
		if warm._pending.is_empty():
			break
		await process_frame
	quit()


func _on_exit(warm: RefCounted) -> void:
	var checks := 0
	for script in refs:
		if script in warm._resident:
			checks += 1
	print("done ", {"early":early,"same":checks,"pending":warm._pending.size(),"resident":warm._resident.size()})
	if not warm._pending.is_empty() or warm._resident.size()!=20 or (not early and checks!=20):
		push_error("FAILED drain and reuse")
