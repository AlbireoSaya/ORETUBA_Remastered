extends SceneTree

func _initialize() -> void:
	var fname := OS.get_environment("A1_OUT").path_join("result.json")
	var size := OS.get_environment("A1_SIZE").split("x")
	var requested := Vector2i(int(size[0]), int(size[1]))
	var scene: Node = load(ProjectSettings.get_setting("application/run/main_scene")).instantiate()
	root.add_child(scene)
	root.size = requested
	for frame in range(5):
		await process_frame
	var checks := {"is_template":OS.has_feature("template_release"),"has_title":scene.has_node("Title"),
		"real_window":DisplayServer.get_name() != "headless", "size":root.size == requested}
	var record := {"ok":not checks.values().has(false),"checks":checks,"profile":OS.get_user_data_dir(),
		"size":[root.size.x,root.size.y],"display":DisplayServer.get_name(),"package":OS.get_executable_path(),
		"data":preload("res://formal/data_paths.gd").root()}
	var file := FileAccess.open(fname,FileAccess.WRITE)
	file.store_line(JSON.stringify(record))
	file.close()
	quit(0 if record.ok else 1)


