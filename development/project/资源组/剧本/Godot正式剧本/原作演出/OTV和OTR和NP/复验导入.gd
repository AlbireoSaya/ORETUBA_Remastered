extends SceneTree


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() != 3:
		printerr("需要 execution_store.gd、逐场预览清单.json、正文目录的路径")
		quit(2)
		return
	var store = load(args[0]).new()
	if not store.open_manifest(args[1], args[2]):
		printerr(store.last_error)
		quit(1)
		return
	var index = JSON.parse_string(FileAccess.get_file_as_string(args[1]))
	var counts := {"OTV": 0, "OTR": 0, "NP": 0}
	var lines := {"OTV": 0, "OTR": 0, "NP": 0}
	var saw_r_reject := false
	for ref in index["scenes"]:
		var source: String = ref["source"]
		var scene: Dictionary = store.load_scene(source, ref["scene"])
		if scene.is_empty():
			printerr(store.last_error)
			quit(1)
			return
		counts[source] += 1
		for step in scene["steps"]:
			if step["kind"] != "line":
				continue
			var body: Dictionary = store.read_line(scene, step)
			if body.is_empty():
				printerr("%s %s: %s" % [ref["scene"], step["id"], store.last_error])
				quit(1)
				return
			lines[source] += 1
			if ref["scene"] == "s03c_01d2.tob" and step["id"] == "native-2140":
				saw_r_reject = step["voice_request"] == "OTR:voice.lpk:ai_5001.ogg"
	if counts != {"OTV": 28, "OTR": 62, "NP": 32} or not saw_r_reject:
		printerr("场景分母或 R 拒绝支语音定位错误")
		quit(1)
		return
	print(JSON.stringify({"scene_files": counts, "line_readbacks": lines, "otr_01d2_ai5001": saw_r_reject}))
	quit(0)
