extends SceneTree

func _initialize() -> void:
	call_deferred("_verify")


func _verify() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() not in [4, 5]:
		_fail("expected manifest, overlay directory, base media, added media, and optional source")
		return
	var manifest := _json(args[0])
	var loader = load("res://session_cues.gd").new()
	if not loader.configure(args[1], manifest):
		_fail(loader.last_error)
		return
	var source := args[4] if args.size() == 5 else "OT"
	var overlay := _json(args[1].path_join("presentation-original-bgm-%s.json" % source.to_lower()))
	var patches := {}
	for patch: Dictionary in overlay["scenes"]:
		patches[patch["scene"]] = patch
	var counted := 0
	var opened := {}
	for item: Dictionary in manifest["scenes"]:
		if item["source"] != source or not patches.has(item["scene"]):
			continue
		var doc := _json(args[0].get_base_dir().path_join(item["file"]))
		var output: Dictionary = loader.apply(doc)
		if output.is_empty():
			_fail(loader.last_error)
			return
		var originals := []
		for step: Dictionary in doc["steps"]:
			originals.append(step["id"])
		var restored_ids := []
		var patch: Dictionary = patches[item["scene"]]
		for step: Dictionary in output["steps"]:
			if step.get(loader.VERIFIED_CUE) != true:
				restored_ids.append(step["id"])
				if (step.get(loader.LEGACY_SKIP) == true) != patch["suppress"].has(step["id"]):
					_fail("legacy anchor treatment differs " + step["id"])
					return
				continue
			counted += 1
			for key: String in ["intro", "loop"]:
				var path: String = step["args"].get(key, "")
				if path.is_empty() or opened.has(path):
					continue
				var relative := path.trim_prefix("res://")
				var physical := args[2].path_join(relative)
				if not FileAccess.file_exists(physical):
					physical = args[3].path_join(relative)
				var stream := AudioStreamOggVorbis.load_from_file(physical)
				if stream == null or stream.get_length() <= 0:
					_fail("original Ogg could not be decoded " + physical)
					return
				opened[path] = true
		if originals != restored_ids:
			_fail("r07 anchors changed " + item["scene"])
			return
	print(JSON.stringify({"ok": true, "source": source, "scenes": patches.size(), "projected_steps": counted, "audio_files_opened": opened.size()}))
	quit(0)


func _json(path: String) -> Dictionary:
	return JSON.parse_string(FileAccess.get_file_as_string(path).trim_prefix("\\ufeff"))


func _fail(reason: String) -> void:
	printerr(reason)
	quit(1)
