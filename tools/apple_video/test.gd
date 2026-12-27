extends SceneTree
const AppleStream := preload("res://apple_video.gd")
var _finished := 0
var _frames := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	if GDExtensionManager.load_extension("res://test.gdextension") != GDExtensionManager.LOAD_STATUS_OK:
		quit(1)
		return
	var path := ProjectSettings.globalize_path("res://色块.mp4")
	var ok := _test_reader(path) and await _test_failures() and await _test_player(path)
	if ok:
		print("Verified VideoStream playback, frames ", _frames)
	quit(0 if ok else 1)


func _test_failures() -> bool:
	var player := VideoStreamPlayer.new()
	root.add_child(player)
	var stream := AppleStream.new()
	stream.file = ProjectSettings.globalize_path("res://invalid.mp4")
	player.stream = stream
	player.play()
	if player.is_playing() or not stream.get_meta(&"wingless_decode_failed", false):
		return false
	if OS.has_feature("linux"):
		for kind in ["video", "audio"]:
			stream.file = ProjectSettings.globalize_path("res://bad-%s-色块.mp4" % kind)
			player.play()
			if not player.is_playing() or stream.get_meta(&"wingless_decode_failed", true):
				printerr("Unexpected startup failure for ", kind)
				return false
			for i in 30:
				await process_frame
				if not player.is_playing():
					break
			if player.is_playing() or not stream.get_meta(&"wingless_decode_failed", false):
				printerr("Missing failure signal for ", kind)
				return false
	player.stream = null
	player.queue_free()
	await process_frame
	print("Verified broken input handling")
	return true


func _test_reader(path: String) -> bool:
	var reader := ClassDB.instantiate(&"WinglessAppleVideo") as RefCounted
	if reader == null or reader.get_reference_count() != 1:
		printerr("Invalid reader or reference count")
		return false
	var duration: Variant = reader.call("open_movie", path, 0.0)
	if not duration is float or duration < 0.5 or duration > 0.8:
		printerr("Invalid duration ", duration)
		return false
	var video: Variant = reader.call("next_frame", 0.0)
	var audio: Variant = reader.call("next_audio")
	if not video is PackedByteArray or video.size() != 8+64*48*4:
		printerr("No video")
		return false
	if not audio is PackedByteArray or audio.is_empty() or audio.size() % 8 != 0:
		printerr("No audio")
		return false
	return true


func _test_player(path: String) -> bool:
	var player := VideoStreamPlayer.new()
	root.add_child(player)
	player.finished.connect(func(): _finished += 1)
	var stream := AppleStream.new()
	stream.file = path
	player.stream = stream
	var texture := player.get_video_texture()
	if not texture:
		return false
	texture.changed.connect(func(): _frames += 1)
	player.play()
	if not player.is_playing() or texture.get_size() != Vector2(64, 48):
		printerr("No first frame")
		return false
	player.paused = true
	var paused := player.stream_position
	await process_frame
	await process_frame
	if player.stream_position != paused:
		return false
	player.paused = false
	player.stream_position = 0.2
	if absf(player.stream_position - 0.2) > 0.001:
		printerr("Seek failed")
		return false
	player.stop()
	if player.is_playing() or _finished != 0:
		return false
	player.play()
	for tick in 180:
		await process_frame
		if _finished:
			break
	var ok: bool = not player.is_playing() and _finished == 1 and _frames >= 4 and player.stream_position >= 0.5 \
		and not stream.get_meta(&"wingless_decode_failed", true)
	if not ok:
		printerr("Unexpected playback ", _finished, " ", _frames, " ", player.stream_position)
	player.stop()
	player.stream = null
	player.queue_free()
	await process_frame
	return ok
