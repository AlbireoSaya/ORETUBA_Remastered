extends SceneTree


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() < 2:
		quit(2)
		return
	var game_root: String = args[0]
	for index in range(1, args.size()):
		var relative: String = args[index]
		var path := game_root.path_join(relative)
		var result: Dictionary
		if relative.get_extension() == "ogg":
			result = probe_vorbis(path)
		else:
			result = probe_texture(path)
		if result.is_empty():
			printerr("unable to load ", relative)
			quit(3)
			return
		result["path"] = relative
		print("G08 ", JSON.stringify(result))
	quit()


func probe_texture(path: String) -> Dictionary:
	var image := Image.load_from_file(path)
	if image == null or image.is_empty():
		return {}
	var texture := ImageTexture.create_from_image(image)
	if texture == null:
		return {}
	return {"texture_size": [texture.get_width(), texture.get_height()]}


func probe_vorbis(path: String) -> Dictionary:
	var stream := AudioStreamOggVorbis.load_from_file(path)
	if stream == null or stream.get_length() <= 0.0:
		return {}
	var playback := stream.instantiate_playback()
	if playback == null:
		return {}
	playback.start()
	var count := 0
	var peak := 0.0
	for block in range(128):
		var frames := playback.mix_audio(1.0, 1024)
		count += frames.size()
		for sample in frames:
			peak = maxf(peak, maxf(absf(sample.x), absf(sample.y)))
		if peak > 0.0 or not playback.is_playing():
			break
	playback.stop()
	if count == 0 or peak <= 0.0:
		return {}
	return {"stream_class": stream.get_class(), "duration_seconds": stream.get_length(),
		"mixed_frames": count, "peak": peak}
