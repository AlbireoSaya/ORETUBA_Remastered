extends SceneTree

func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	if not ProjectSettings.load_resource_pack(args[0]):
		quit(2)
		return
	var root := args[1]
	var jobs = JSON.parse_string(FileAccess.get_file_as_string(args[2]))
	var errors := 0
	for dest in jobs:
		var source: String = jobs[dest]
		var path: String = root.path_join(dest)
		DirAccess.make_dir_recursive_absolute(path.get_base_dir())
		if dest.ends_with(".wav"):
			# QOA has no lossless WAV export. Require the matched production inputs.
			if not FileAccess.file_exists(path):
				printerr("Provide matching original WAV ", dest)
				errors += 1
			continue
		if FileAccess.file_exists(path):
			continue
		var resource = ResourceLoader.load("res://" + source)
		var err := ERR_INVALID_DATA
		if resource is PackedScene or resource is Theme or resource is StyleBox:
			err = ResourceSaver.save(resource, path)
		elif resource is Texture2D:
			var img: Image = resource.get_image()
			if img != null:
				if img.is_compressed():
					img.decompress()
				err = img.save_png(path)
		elif resource is FontFile:
			var fd := FileAccess.open(path, FileAccess.WRITE)
			if fd:
				fd.store_buffer(resource.data)
				fd.close()
				err = OK
		elif resource is AudioStreamWAV:
			err = resource.save_to_wav(path)
		if err != OK:
			printerr("Failed ", dest, " ", source, " ", err)
			errors += 1
	print("RESTORE ",jobs.size()," failures ",errors)
	quit(1 if errors else 0)
