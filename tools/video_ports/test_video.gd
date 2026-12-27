extends SceneTree
## Use a 96x64 synthetic clip with no audio track. No assets are needed.
var player := VideoStreamPlayer.new()
var size_seen := false
var finished := false


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	if not ClassDB.can_instantiate(&"FFmpegVideoStream"):
		printerr("FFmpegVideoStream missing")
		quit(1)
		return
	root.add_child(player)
	player.finished.connect(func(): finished = true)
	var stream := ClassDB.instantiate(&"FFmpegVideoStream") as VideoStream
	stream.file = "res://silent.mp4"
	player.stream = stream
	player.play()
	var deadline := Time.get_ticks_msec() + 10000
	while not finished and Time.get_ticks_msec() < deadline:
		await process_frame
		var tex := player.get_video_texture()
		if tex != null and tex.get_size() == Vector2(96, 64) and player.stream_position > 0.05:
			size_seen = true
	player.stop()
	player.stream = null
	player.queue_free()
	await process_frame
	await process_frame
	print("Silent MP4 ", "PASS" if size_seen and finished else "FAIL")
	quit(0 if size_seen and finished else 1)
