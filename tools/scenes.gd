extends SceneTree

# Load from the editable project, without invoking the game's main scene.
func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	var items = JSON.parse_string(FileAccess.get_file_as_string(args[0]))
	var failures := 0
	var loaded := 0
	for path in items:
		var res = ResourceLoader.load("res://" + path)
		if res == null or (res is PackedScene and res.get_state().get_node_count() < 1):
			printerr("Unavailable ",path)
			failures += 1
			continue
		loaded += 1
		if args.size() > 1 and not args[1].begins_with("--") and (res is PackedScene or path.ends_with(".tres")):
			var dst: String = args[1].path_join(items[path][0])
			DirAccess.make_dir_recursive_absolute(dst.get_base_dir())
			if ResourceSaver.save(res, dst) != OK:
				failures += 1
	if args.size() > 1 and not args[1].begins_with("--"):
		var cfg := ConfigFile.new()
		if cfg.load("res://project.godot") != OK:
			quit(3)
			return
		var fp := FileAccess.open(args[1].path_join("project.binary"), FileAccess.WRITE)
		fp.store_buffer("ECFG".to_ascii_buffer())
		var count := 0
		for section in cfg.get_sections():
			if section != "":
				count += cfg.get_section_keys(section).size()
		fp.store_32(count)
		for section in cfg.get_sections():
			if section == "":
				continue
			for key in cfg.get_section_keys(section):
				fp.store_pascal_string(section + "/" + key)
				var payload := var_to_bytes(cfg.get_value(section, key))
				fp.store_32(payload.size())
				fp.store_buffer(payload)
		fp.close()
	for original in ["gallery/art/bg13b.jpg","gallery/art/bg41.jpg","gallery/art/bg47.jpg","system/sample/bg13a.jpg"]:
		if not ResourceLoader.exists("res://" + original) or load("res://" + original) == null:
			failures += 1
			printerr("Unresolved ", original)
	print("CHECK ",loaded," resources, ",failures," failures")
	quit(1 if failures else 0)
