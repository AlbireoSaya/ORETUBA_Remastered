extends SceneTree

const Presentation = preload("res://formal/presentation.gd")
var _host: Control


func _initialize() -> void:
	call_deferred("_verify")


func _verify() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() != 3:
		_finish(false, "expected data root and OT/OTA cue files")
		return
	var host := Presentation.new()
	_host = host
	root.add_child(host)
	if not host.configure(args[0]):
		_finish(false, "production presentation media configuration failed")
		return
	var ot := _action(args[1], "s01_02e.sob", "original-bgm-8772")
	var ota := _action(args[2], "11_1a", "original-ota-bgm-141")
	var ota_stop := _first_stop(args[2])
	if ot.is_empty() or ota.is_empty() or ota_stop.is_empty():
		_finish(false, "missing selected music probe actions")
		return
	var result: Dictionary = await host._execute(_location(ot), ot)
	if result.get("track") != 83 or host._bgm_successor != ot["args"]["loop"]:
		_finish(false, "OT original A/B dispatch differs")
		return
	result = await host._execute(_location(ota), ota)
	if result.get("track") != 53 or host._bgm_successor != ota["args"]["loop"]:
		_finish(false, "OTA original A/B dispatch differs")
		return
	var main: AudioStreamPlayer = host._audio["bgm"]
	var intro_pcm := _peak(main.stream)
	var loop_pcm := _peak(host._catalog.audio(ota["args"]["loop"]))
	if intro_pcm <= 0.0 or loop_pcm <= 0.0:
		_finish(false, "native intro or loop Ogg produced empty PCM")
		return
	var rejected: Dictionary = await host._execute(_location(ota).merged({"scene": "54_1"}, true), ota)
	if rejected.get("status") != "ota_music_source_position_unbound" or host._audio["bgm"] != main:
		_finish(false, "wrong-source action changed the audio owner")
		return
	result = await host._execute(_location(ota), ota)
	if result.get("status") != "retained" or host._audio["bgm"] != main:
		_finish(false, "same OTA track restarted")
		return
	main.seek(maxf(0.0, main.stream.get_length() - 0.06))
	var limit := Time.get_ticks_msec() + 3000
	while Time.get_ticks_msec() < limit and host._audio_paths.get("bgm") != ota["args"]["loop"]:
		await process_frame
	var loop_owner: AudioStreamPlayer = host._audio.get("bgm")
	if (loop_owner == null or host._audio_paths.get("bgm") != ota["args"]["loop"]
			or loop_owner.get_meta("loop") != true or not host._bgm_successor.is_empty()):
		_finish(false, "intro completion did not hand off to repeatable loop")
		return
	result = await host._execute(_location(ota_stop), ota_stop)
	if result.get("status") != "fading_out" or not host._audio.has("bgm:out"):
		_finish(false, "OTA asynchronous fade did not retain the outgoing owner")
		return
	result = await host._execute(_location(ota_stop), ota_stop)
	if result.get("status") != "stopped" or host._audio.has("bgm:out"):
		_finish(false, "second OTA zero-track request left outgoing audio")
		return
	_finish(true, "OT83, OTA53, PCM for both parts, completion to loop, same-track retention, scene identity rejection and OTA stop/clear")


func _location(action: Dictionary) -> Dictionary:
	return {"source": action["origin"]["system"], "scene": action["origin"]["locator"], "step": action["id"]}


func _action(path: String, scene: String, action_id: String) -> Dictionary:
	var doc: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(path))
	for row: Dictionary in doc["scenes"]:
		if row["scene"] != scene:
			continue
		for slot: Dictionary in row["before"]:
			for action: Dictionary in slot["actions"]:
				if action["id"] == action_id:
					return action
	return {}


func _first_stop(path: String) -> Dictionary:
	var doc: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(path))
	for row: Dictionary in doc["scenes"]:
		for slot: Dictionary in row["before"]:
			for action: Dictionary in slot["actions"]:
				if action["args"]["operation"] == "stop" and int(action["args"]["fade_ms"]) > 0:
					return action
	return {}


func _peak(stream: AudioStream) -> float:
	if stream == null:
		return 0.0
	var playback := stream.instantiate_playback()
	playback.start()
	var peak := 0.0
	for block in range(128):
		for sample: Vector2 in playback.mix_audio(1.0, 1024):
			peak = maxf(peak, maxf(absf(sample.x), absf(sample.y)))
		if peak > 0.0 or not playback.is_playing():
			break
	playback.stop()
	return peak


func _finish(ok: bool, details: String) -> void:
	print(JSON.stringify({"ok": ok, "checks": details}))
	if is_instance_valid(_host):
		_host.queue_free()
		await create_timer(0.2).timeout
	quit(0 if ok else 1)
