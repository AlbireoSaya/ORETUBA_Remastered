extends SceneTree

func _initialize() -> void:
	call_deferred("_probe")

func _probe() -> void:
	var arguments := OS.get_cmdline_user_args()
	if arguments.size() != 1:
		push_error("Expected the absolute path to the OP2 OGV.")
		quit(2)
		return
	var path: String = arguments[0]
	var stream := ResourceLoader.load(path, "VideoStreamTheora") as VideoStreamTheora
	if stream == null:
		push_error("ResourceLoader could not open the OP2 as VideoStreamTheora.")
		quit(3)
		return
	var player := VideoStreamPlayer.new()
	get_root().add_child(player)
	player.stream = stream
	player.play()
	var deadline := Time.get_ticks_msec() + 5000
	while player.stream_position < 0.20 and Time.get_ticks_msec() < deadline:
		await process_frame
	var texture := player.get_video_texture()
	var playable := player.is_playing() and player.stream_position >= 0.20
	var size_ok := texture != null and texture.get_size() == Vector2(800, 600)
	var receipt := {
		"engine": Engine.get_version_info().string,
		"loader": stream.get_class(),
		"width": texture.get_width() if texture != null else 0,
		"height": texture.get_height() if texture != null else 0,
		"stream_position_seconds": player.stream_position,
		"verified": playable and size_ok,
	}
	print(JSON.stringify(receipt))
	player.stop()
	quit(0 if receipt.verified else 4)

