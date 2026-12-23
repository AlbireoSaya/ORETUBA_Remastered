extends SceneTree

func _initialize() -> void:
	call_deferred("check_title")

func check_title() -> void:
	var data := preload("res://formal/data_paths.gd")
	if not FileAccess.file_exists(data.manifest_path()) or not ClassDB.class_exists("WinglessRaster"):
		printerr("Runtime data or WinglessRaster missing")
		quit(2)
		return
	var title := load(ProjectSettings.get_setting("application/run/main_scene")).instantiate() as Node
	root.add_child(title)
	for frame in 40:
		await process_frame
	var ready := title.has_node("Title/Artwork/Menu/Button2") and not bool(title.get("_load_failed"))
	print("Title loaded ",ready,", viewport ",root.size,", native ",ClassDB.class_exists("WinglessRaster"))
	title.notification(Node.NOTIFICATION_WM_CLOSE_REQUEST)
	title.queue_free()
	for frame in 10:
		await process_frame
	quit(0 if ready else 1)
