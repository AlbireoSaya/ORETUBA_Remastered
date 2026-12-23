extends SceneTree


func _initialize() -> void:
	call_deferred("run")


func run() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() != 2:
		push_error("Expected a probe plan path and receipt path")
		quit(2)
		return
	var plan = JSON.parse_string(FileAccess.get_file_as_string(args[0]))
	if not plan is Dictionary or not plan.get("files") is Array:
		push_error("Invalid probe plan")
		quit(2)
		return
	var rows: Array[Dictionary] = []
	for item in plan["files"]:
		rows.append(await probe(item))
	var output := FileAccess.open(args[1], FileAccess.WRITE)
	if output == null:
		push_error("Cannot write the probe receipt")
		quit(2)
		return
	output.store_string(JSON.stringify({
		"engine": Engine.get_version_info(),
		"display_driver": DisplayServer.get_name(),
		"audio_driver": AudioServer.get_driver_name(),
		"files": rows,
	}, "\t") + "\n")
	output.close()
	quit()


func probe(item: Dictionary) -> Dictionary:
	var path: String = item["path"]
	var row := {"path": path, "kind": item["kind"]}
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		row["result"] = "open_failed"
		row["open_error"] = FileAccess.get_open_error()
		return row
	row["bytes"] = file.get_length()
	row["header_hex"] = file.get_buffer(16).hex_encode()
	file.close()
	row["file_sha256"] = FileAccess.get_sha256(path)
	if row["file_sha256"].is_empty():
		row["result"] = "hash_failed"
		return row
	match item["kind"]:
		"image":
			probe_image(path, item, row)
		"audio":
			probe_audio(path, row)
		"video":
			await probe_video(path, row)
		_:
			row["result"] = "raw_only"
	return row


func probe_image(path: String, item: Dictionary, row: Dictionary) -> void:
	var image := Image.load_from_file(path)
	if image == null or image.is_empty():
		row["result"] = "decode_failed"
		return
	var texture := ImageTexture.create_from_image(image)
	var control := TextureRect.new()
	control.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	control.stretch_mode = TextureRect.STRETCH_SCALE
	control.texture = texture
	root.add_child(control)
	var logical_size: Array = item["logical_size"]
	var origin: Array = item["origin"]
	control.size = Vector2(logical_size[0], logical_size[1])
	control.position = Vector2(origin[0], origin[1])
	row["texture_size"] = [control.texture.get_width(), control.texture.get_height()]
	row["rect_size"] = [control.size.x, control.size.y]
	row["rect_position"] = [control.position.x, control.position.y]
	row["scales_full_texture"] = control.stretch_mode == TextureRect.STRETCH_SCALE
	control.free()
	image.convert(Image.FORMAT_RGBA8)
	var context := HashingContext.new()
	context.start(HashingContext.HASH_SHA256)
	context.update(image.get_data())
	row["rgba8_sha256"] = context.finish().hex_encode()
	row["image_size"] = [image.get_width(), image.get_height()]
	row["result"] = "image_loaded"


func probe_audio(path: String, row: Dictionary) -> void:
	var stream: AudioStream
	match path.get_extension().to_lower():
		"ogg", "oga":
			stream = AudioStreamOggVorbis.load_from_file(path)
		"wav":
			stream = AudioStreamWAV.load_from_file(path)
		"mp3":
			stream = AudioStreamMP3.load_from_file(path)
		_:
			row["result"] = "audio_loader_unavailable"
			return
	if stream == null or stream.get_length() <= 0.0:
		row["result"] = "decode_failed"
		return
	row["stream_class"] = stream.get_class()
	row["duration_seconds"] = stream.get_length()
	var playback := stream.instantiate_playback()
	if playback == null:
		row["result"] = "instantiate_failed"
		return
	playback.start()
	var frame_count := 0
	var peak := 0.0
	for block in range(128):
		var frames := playback.mix_audio(1.0, 1024)
		frame_count += frames.size()
		for sample in frames:
			peak = maxf(peak, maxf(absf(sample.x), absf(sample.y)))
		if peak > 0.0 or not playback.is_playing():
			break
	playback.stop()
	row["mixed_frames"] = frame_count
	row["peak"] = peak
	row["result"] = "audio_loaded" if frame_count > 0 else "mix_failed"


func probe_video(path: String, row: Dictionary) -> void:
	var player := VideoStreamPlayer.new()
	root.add_child(player)
	var stream := VideoStreamTheora.new()
	stream.file = path
	player.stream = stream
	player.play()
	await create_timer(0.35).timeout
	var texture := player.get_video_texture()
	var size := Vector2.ZERO if texture == null else texture.get_size()
	row["video_texture_size"] = [size.x, size.y]
	row["stream_position"] = player.stream_position
	row["result"] = "video_loaded" if size.x > 0 and size.y > 0 and player.stream_position > 0 else "video_rejected"
	player.stop()
	player.free()
