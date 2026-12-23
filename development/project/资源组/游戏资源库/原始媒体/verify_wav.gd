extends SceneTree

func _initialize() -> void:
	var checks: Array = []
	for absolute_path in OS.get_cmdline_user_args():
		var data := AudioStreamWAV.load_from_file(absolute_path)
		if data == null or data.get_length() <= 0.0:
			printerr("cannot load ", absolute_path)
			quit(1)
			return
		checks.append({
			"path": absolute_path.get_file(),
			"length_seconds": data.get_length(),
			"rate": data.mix_rate,
			"stereo": data.stereo,
			"format": data.format,
			"decoded_bytes": data.data.size(),
		})
	print(JSON.stringify(checks))
	quit()
