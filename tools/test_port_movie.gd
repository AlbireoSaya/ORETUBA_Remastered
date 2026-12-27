extends SceneTree
## Launch with generated fixtures via test_port_movie.py, never game media.
const Stream := preload("res://ports/movie_stream.gd")
const Movie := preload("res://formal/presentation_movie.gd")
var _failures := 0
var _player: Control


func _initialize() -> void:
	_run.call_deferred()


func _check(ok: bool, name: String) -> void:
	if not ok:
		printerr("FAIL ", name)
		_failures += 1


func _simulate_error() -> void:
	while _player.active():
		if _player.get("_frame_submissions") >= 2:
			_player.get("_video").stream.set_meta(&"wingless_decode_failed", true)
			return
		await process_frame


func _pause_and_skip() -> void:
	for frame in 300:
		await process_frame
		if not _player.active():
			return
		if _player.get("_frame_submissions") < 2:
			continue
		_player.set_paused(true)
		var count: int = _player.get("_frame_submissions")
		for tick in 4:
			await process_frame
		_check(_player.get("_frame_submissions") == count, "paused player")
		_player.set_paused(false)
		_check(_player.skip("player_skip"), "request skip")
		return


func _audio_tail(path: String) -> void:
	if AudioServer.get_driver_name() != "Dummy":
		_check(false, "run channel marker tests only under Dummy")
		return
	var capture := AudioEffectCapture.new()
	capture.buffer_length = 4.0
	var slot := AudioServer.get_bus_effect_count(0)
	AudioServer.add_bus_effect(0, capture)
	var receipt: Dictionary = await _player.play_file(path, {}, {})
	await create_timer(0.12).timeout
	var frames := capture.get_buffer(capture.get_frames_available())
	AudioServer.remove_bus_effect(0, slot)
	var left := 0
	var right := 0
	for frame: Vector2 in frames:
		left += int(absf(frame.x) > 0.15)
		right += int(absf(frame.y) > 0.15)
	var scale := AudioServer.get_mix_rate() / 48000.0
	print("Audio tail left=", left, " right=", right, " mix_rate=", AudioServer.get_mix_rate())
	_check(receipt.get("state") == "ended" and receipt.get("released", false), "natural completion")
	_check(capture.get_discarded_frames() == 0, "capture overflow")
	_check(absf(left - 2400 * scale) < 12 and absf(right - 4832 * scale) < 12,
			"decoder must submit both markers beyond the last picture")


func _measure_continuity(path: String, fps: int) -> void:
	if AudioServer.get_driver_name() != "Dummy":
		_check(false, "channel markers require the Dummy mixer")
		return
	var original_fps := Engine.max_fps
	Engine.max_fps = fps
	await create_timer(0.35).timeout
	var capture := AudioEffectCapture.new()
	capture.buffer_length = 14.0
	var index := AudioServer.get_bus_effect_count(0)
	AudioServer.add_bus_effect(0, capture)
	var start_us := Time.get_ticks_usec()
	var start_frame := Engine.get_process_frames()
	var receipt: Dictionary = await _player.play_file(path, {}, {})
	var elapsed_us := Time.get_ticks_usec() - start_us
	var count := Engine.get_process_frames() - start_frame
	await create_timer(0.2).timeout
	var frames := capture.get_buffer(capture.get_frames_available())
	AudioServer.remove_bus_effect(0, index)
	Engine.max_fps = original_fps

	var rate := AudioServer.get_mix_rate()
	var pulses := PackedInt32Array()
	var gaps := PackedInt32Array()
	var last_left := -1
	var last_right := -1
	var left := 0
	var right := 0
	for i in frames.size():
		if absf(frames[i].x) > 0.15:
			if last_left < 0 or i - last_left > rate * 0.15:
				pulses.append(i)
			last_left = i
			left += 1
		if absf(frames[i].y) > 0.15:
			if last_right >= 0 and i - last_right > 18:
				gaps.append(i - last_right - 1)
			last_right = i
			right += 1
	# The only intended silences in the right channel precede the last two
	# pulses. Log all intervals so even a split or missing tail is visible.
	var drift := pulses[-1] - pulses[0] - roundi(5.5 * rate) if pulses.size() == 12 else 0
	print("Audio continuity ", JSON.stringify({
		"fps": fps, "actual_fps": snappedf(count * 1000000.0 / maxi(1, elapsed_us), 0.1),
		"rate": rate, "left": left, "right": right, "pulses": pulses.size(),
		"drift_frames": drift if pulses.size() == 12 else null, "gaps_frames": gaps,
		"discarded": capture.get_discarded_frames(),
	}))
	_check(receipt.get("state") == "ended" and receipt.get("released", false), "continuity playback")
	_check(capture.get_discarded_frames() == 0 and right > 0 and pulses.size() == 12,
			"need 12 reference pulses, nonempty right channel and no capture overrun")


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	var path := args[1]
	var decoder := args[2]
	var stream := Stream.open(path)
	if stream == null or Stream.decoder(stream) != decoder:
		printerr("Expected ", decoder, " got ", stream)
		quit(1)
		return
	_check(Stream.accepts(decoder) and not Stream.accepts("UnknownPlayer"), "known receipts")
	_player = Movie.new()
	root.add_child(_player)
	_player.size = Vector2(640,480)
	for skip in [false, true, false]:
		if skip:
			_pause_and_skip.call_deferred()
		var receipt: Dictionary = await _player.play_file(path, {"allow_player_skip":true}, {})
		_check(receipt.get("ok",false) and receipt.get("did_start",false) and receipt.get("released",false)
			and receipt.get("input_released",false) and receipt.get("decoder") == decoder
			and receipt.get("state") == ("cancelled" if skip else "ended")
			and receipt.get("raster_width") == 160 and receipt.get("raster_height") == 96
			and receipt.get("texture_submissions",0) > 1, str(receipt))
		_check(not _player.active() and _player.get("_video").stream == null, "movie cleanup")
		await process_frame
	_simulate_error.call_deferred()
	var broken: Dictionary = await _player.play_file(path, {}, {})
	_check(not broken.get("ok", true) and broken.get("did_start", false)
		and broken.get("status") == "native_decode_error" and broken.get("released", false),
		"failed decode reported as complete: " + str(broken))
	await process_frame
	if decoder == "FFmpegVideoStream" and args.size() >= 4 and args[3].get_file() == "tail.mp4":
		await _audio_tail(args[3])
		if args.size() == 5 and args[4].get_file() == "continuous.mp4":
			for fps in [60, 24, 15]:
				await _measure_continuity(args[4], fps)
	if decoder == "VideoStreamTheora":
		var altered := FileAccess.open(path.get_basename() + ".ogv", FileAccess.READ_WRITE)
		altered.store_8(0)
		altered.close()
		var mismatch := Stream.open(path)
		_check(mismatch == null or Stream.decoder(mismatch) != decoder, "reject altered companion")
	_player.free()
	await process_frame
	if not _failures:
		print("PASS ", decoder, " natural end, pause, skip, cleanup, replay, decoder error")
	quit(1 if _failures else 0)
