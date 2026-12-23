extends Node
## Isolated player probe. Attach as TestProbe autoload after starting the same EXE/PCK.

const REQUIRED := [420, 465, 913, 980, 1014, 1038, 1056, 12972, 13120]
const NO_FILE := [6557, 6657, 6979, 7078]
const EXTRA_VOICE := {5828: [61232, "9281225c0b8d26a4f3e43198a2bcc4a012f46a97880627b407f0e150ea4752bc.ogg"],
	7304: [61243, "5217c04ef94cc3029e0ee32c5f4bfa1563f9e7fe24948df91947874365f537d7.ogg"]}

var game: Control
var output := ""
var mode := "natural"
var graphics := false
var captures := {}
var trace: Array[Dictionary] = []
var inputs: Array[Dictionary] = []
var visits: Array[Dictionary] = []
var audio_errors: Array[Dictionary] = []
var failures: Array[String] = []
var seen_pages := {}
var seen_voice := {}
var track_started := 0
var eye_phases := {}
var receipts := {}
var started := 0
var capture: AudioEffectCapture
var live_trace: FileAccess
var mixed_frames := 0
var nonzero_frames := 0
var peak := 0.0
var blocked := {}
var public_jump := {}
var first_11_2b := {}
var title_11_2b := {}
var fade_outgoing_after_entry := false
var fade_still_active_after_650_ms := false
var ctrl_held := false
var duplicate_check := {}


func _ready() -> void:
	run.call_deferred()


func run() -> void:
	for arg: String in OS.get_cmdline_user_args():
		if arg.begins_with("--out="):
			output = arg.trim_prefix("--out=")
		elif arg.begins_with("--ota-continuous-mode="):
			mode = arg.trim_prefix("--ota-continuous-mode=")
	graphics = DisplayServer.get_name() != "headless"
	if output.is_empty() or mode not in ["natural", "confirm-skip", "initial-fast"]:
		get_tree().quit(2)
		return
	started = Time.get_ticks_msec()
	live_trace = FileAccess.open(output.path_join("A-live.jsonl"), FileAccess.WRITE)
	var tree := get_tree()
	while tree.current_scene == null:
		await tree.process_frame
	game = tree.current_scene
	var session: RefCounted = game.get("_session")
	var presentation: Node = game.get("_presentation")
	session.ota_source_committed.connect(_commit)
	session.entered.connect(_enter)
	game.presentation_completed.connect(_receipt)
	game.state_changed.connect(_state)
	if game.has_signal("ota_safety_returned"):
		game.ota_safety_returned.connect(_rollback)
	capture = AudioEffectCapture.new()
	capture.buffer_length = 0.35
	AudioServer.add_bus_effect(0, capture)
	var products: Container = game.get_node("Title/Card/Products")
	while products.get_child_count() == 0 and _ms() < 15000:
		await tree.process_frame
	var old := "--load-legacy-test" in OS.get_cmdline_user_args()
	if old:
		await _click(game.get_node("Title/Card/Actions/Load"), "title_load")
		var slot := game.get_node_or_null("Slots/Card/Rows/Slot1") as Button
		if slot == null or slot.disabled or not slot.is_visible_in_tree():
			_finish("isolated old slot 01 unavailable")
			return
		await _click(slot, "old_slot_01")
	else:
		var entry: Button
		for item: Button in products.get_children():
			if item.get_meta("product_id", "") == "trial-ota-continuous":
				entry = item
		if entry == null or entry.disabled or not entry.is_visible_in_tree():
			_finish("isolated A product unavailable")
			return
		await _click(entry, "trial_ota_continuous")
	var expected_start := "line-268" if old else "line-272"
	if not _check(game.current_state().get("step") == expected_start, "11_1b entry did not reach " + expected_start):
		_finish()
		return
	while _ms() < 120000 and blocked.is_empty() and first_11_2b.is_empty():
		await tree.process_frame
		_take_audio()
		var event: Dictionary = game.current_state()
		if event.get("kind") == "end" and event.get("scene") == "11_2b":
			break
		if event.get("kind") == "blocked" or event.get("kind") == "end":
			blocked = _position(event)
			break
		if event.get("kind") == "action":
			var cue: Dictionary = event.get("action", {})
			var pc := int(cue.get("origin", {}).get("site", {}).get("offset", -1))
			if event.get("scene") == "11_2a" and pc == 465:
				await _observe_eye(presentation)
			elif event.get("scene") == "11_2a" and pc == 1056:
				await _observe_transition(presentation)
			continue
		if event.get("kind") != "line":
			continue
		if event.get("scene") not in ["11_1b", "11_2a"]:
			_finish("unexpected line before 11_2b: " + str(_position(event)))
			return
		if mode == "initial-fast" and event.get("scene") == "11_1b" \
				and event.get("step") in ["line-271", "line-272"]:
			if not ctrl_held:
				_ctrl(true, "begin_held_fast_during_11_1b_body")
			continue
		var line: Dictionary = event.get("ota_source_line", {})
		var body: RichTextLabel = game.get_node("Story/Dialogue/Message")
		if event.get("scene") == "11_2a" and event.get("step") == "line-2" and not captures.has("bg19"):
			await _frame("bg19")
		if event.get("scene") == "11_2a" and line.get("voice_site", -1) >= 0:
			var active: Dictionary = presentation.get("_audio_paths")
			seen_voice[str(int(line.voice_site))] = {"step": event.step, "path": active.get("voice", ""),
				"current_voice": presentation.get("_voice_path")}
		if body.visible_characters >= 0:
			await _press(KEY_ENTER, "reveal_" + String(event.step))
		if body.visible_characters < 0 and game.current_state().get("step") == event.step:
			await _press(KEY_ENTER, "confirm_" + String(event.step))
	if not blocked.is_empty():
		_finish("blocked before 11_2b: " + str(blocked))
		return
	_check(not first_11_2b.is_empty(), "11_2b first real action timed out")
	if not first_11_2b.is_empty():
		var wait_until := _ms() + 650
		while _ms() < wait_until:
			await tree.process_frame
			_take_audio()
		var channels: Dictionary = presentation.get("_audio_paths")
		fade_still_active_after_650_ms = channels.has("bgm:out")
	_check_results()
	_finish()


func _observe_eye(presentation: Node) -> void:
	var stage: RefCounted = presentation.get("_ota_original_stage")
	if stage == null:
		return
	var eye: RefCounted = stage.get("_eye")
	if eye == null or not eye.active():
		return
	var live: Dictionary = eye.current_state()
	var phase: String = live.phase
	if eye_phases.has(phase):
		return
	eye_phases[phase] = {"ms": _ms(), "state": live}
	if mode == "natural" and phase == "hold":
		await _frame("eye-hold")
	if mode == "confirm-skip" and phase in ["cross_in", "hold", "cross_out"]:
		await _press(KEY_ENTER, "eye_" + phase)


func _observe_transition(presentation: Node) -> void:
	if captures.has("bg19-transition"):
		return
	var stage: RefCounted = presentation.get("_ota_original_stage")
	if stage == null:
		return
	var current: Dictionary = stage.snapshot()
	var pending: Dictionary = current.get("display", {})
	if pending.is_empty() or float(pending.elapsed) < 0.20:
		return
	await _frame("bg19-transition")


func _state(event: Dictionary) -> void:
	var where := _position(event)
	if where.scene == "11_2a" and where.kind == "line":
		seen_pages[event.step] = where.pc
	if where.scene == "11_2b" and first_11_2b.is_empty():
		first_11_2b = where
		fade_outgoing_after_entry = game.get("_presentation").get("_audio_paths").has("bgm:out")
	if where.kind == "blocked":
		blocked = where
	if where.scene in ["11_1b", "11_2a", "11_2b"]:
		_append_trace({"event": "state", "at": where})


func _enter(reference: Dictionary, snapshot: Dictionary) -> void:
	var cursor: Dictionary = snapshot.get("native_cursor", {})
	var visit := {"scene": reference.get("scene"), "step": reference.get("step"),
		"visit": reference.get("visit_id"), "pc": cursor.get("site", -1), "ms": _ms()}
	visits.append(visit)
	if reference.get("scene") == "11_2b" and cursor.get("site") == 600:
		public_jump = visit


func _commit(where: Dictionary, detail: Dictionary) -> void:
	var position: Dictionary = where.duplicate(true)
	_append_trace({"event": "committed", "ms": _ms(), "at": position, "detail": detail})
	if where.get("scene") == "11_2b" and where.get("site") == 600 and detail.get("phase") == "state_write":
		var local: Dictionary = game.get("_session").snapshot().get("state", {}).get("side", {}).get("OTA", {})
		title_11_2b = {"site": 600, "scene": local.get("source_scene"), "title": local.get("source_scene_title"),
			"record_sha256": where.get("record_sha256")}
	if where.get("scene") == "11_2a":
		var site := int(where.get("site", -1))
		receipts.get_or_add(site, []).append({"ms": _ms(), "detail": detail,
			"visit": game.get("_session").current().get("visit_id")})
		if site == 913 and detail.get("status") == "playing":
			track_started += 1
			if ctrl_held:
				_ctrl.call_deferred(false, "release_held_fast_after_913")


func _receipt(value: Dictionary) -> void:
	var event: Dictionary = game.current_state()
	var where := _position(event)
	if where.scene == "11_2a" or value.get("ok") != true:
		_append_trace({"event": "presentation", "at": where, "detail": value})
	if where.scene == "11_2a" and where.pc == 913 and value.get("ok") == true:
		_replay_old_receipt.call_deferred(str(event.get("token", "")), value.duplicate(true))
	if value.get("status") in ["audio_unavailable", "voice_unavailable"]:
		audio_errors.append({"at": where, "detail": value})


func _replay_old_receipt(token: String, receipt: Dictionary) -> void:
	var session: RefCounted = game.get("_session")
	var before: Dictionary = session.current()
	var presentation: Node = game.get("_presentation")
	var channels: Dictionary = presentation.get("_audio")
	var player_before: AudioStreamPlayer = channels.get("bgm")
	var after: Dictionary = session.complete(token, receipt)
	duplicate_check = {"token": token, "current_token": before.get("token"),
		"unchanged_cursor": before == after, "same_live_player": player_before != null and player_before == channels.get("bgm")}
	_append_trace({"event": "stale_receipt_probe", "at": _position(after), "detail": duplicate_check})


func _rollback(failed: Dictionary, restored: Dictionary) -> void:
	blocked = _position(failed)
	_append_trace({"event": "safety_return", "at": blocked, "restored": _position(restored)})


func _append_trace(row: Dictionary) -> void:
	trace.append(row)
	if live_trace != null:
		live_trace.store_line(JSON.stringify(row))
		live_trace.flush()


func _position(event: Dictionary) -> Dictionary:
	var cursor: Dictionary = event.get("native_cursor", {})
	return {"scene": event.get("scene", ""), "kind": event.get("kind", ""), "step": event.get("step", ""),
		"pc": cursor.get("site", -1), "visit": event.get("visit_id", ""),
		"reason": event.get("reason", ""), "ms": _ms()}


func _check_results() -> void:
	for site: int in REQUIRED:
		_check(receipts.get(site, []).size() == 1, "original site missing or repeated: " + str(site))
	var eye := _one(465)
	var music := _one(913)
	var box := _one(1014)
	var stage_wait := _one(1056)
	var stop := _one(13120)
	_check(eye.get("return_site") == 913 and eye.get("released") == true and eye.get("layers") == 9,
		"eye did not release nine layers and return to 913")
	var order: Array = music.get("source_request_order", [])
	_check(track_started == 1 and _one_record(465).get("visit") == _one_record(913).get("visit")
		and music.get("selected_track") == 1 and order.size() == 2 and order[0] == 61188 and order[1] == 61187,
		"@913 did not start exact BGM01 pair once in the eye visit")
	_check(duplicate_check.get("token", "") != "" and duplicate_check.get("token") != duplicate_check.get("current_token")
		and duplicate_check.get("unchanged_cursor") == true and duplicate_check.get("same_live_player") == true,
		"receiving the accepted @913 receipt again changed live playback or cursor")
	if mode == "natural":
		_check(eye.get("initial_fast") == false and eye_phases.has_all(["cross_in", "motion", "hold", "cross_out"]),
			"natural eye phases incomplete")
	elif mode == "confirm-skip":
		_check(eye.get("initial_fast") == false and _phase_interrupted(eye, "cross_in")
			and _phase_interrupted(eye, "hold") and _phase_interrupted(eye, "cross_out"),
			"phase-specific confirmation edges were not accepted")
	else:
		_check(eye.get("initial_fast") == true and not eye_phases.has("cross_in"),
			"entry fast gate not taken")
	var crop: Array = box.get("source_rect", [])
	_check(crop.size() == 4 and crop[0] == 0 and crop[1] == 200 and crop[2] == 800 and crop[3] == 600
		and box.get("raster_size") == [1600, 2400],
		"BG19 +8 did not use exact native rectangle")
	_check(stage_wait.get("status") == "complete" and _one(1038).get("duration_ms") == 800 and
		int(_one_record(1056).get("ms", 0)) - int(_one_record(1038).get("ms", 0)) >= 650,
		"original 800 ms transition wait did not run")
	_check(seen_pages.size() == 100 and seen_pages.get("line-2") == 1097
		and seen_pages.get("line-101") == 12972, "11_2a did not display all 100 original pages in scope")
	_check(audio_errors.is_empty() and seen_voice.size() == 53, "original voice actions missing or unavailable")
	var named := 0
	for site: Variant in seen_voice:
		if int(site) in NO_FILE:
			_check(_one(int(site)).get("status") == "no_named_voice_operand" and seen_voice[site].current_voice == "",
				"no-file source instruction reused a previous voice: " + str(site))
		elif not String(seen_voice[site].current_voice).is_empty():
			named += 1
	_check(named == 49, "49 named original voice actions did not reach the live presentation")
	for site: int in EXTRA_VOICE:
		var expected: Array = EXTRA_VOICE[site]
		var sound: Dictionary = seen_voice.get(str(site), {})
		_check(_one(site).get("use_id") == expected[0]
			and str(sound.get("current_voice", "")).ends_with(expected[1]),
			"extra original voice did not use its own media: " + str(site))
	_check(stop.get("fade_ms") == 500 and stop.get("selected_track") == 0, "final original 500 ms BGM stop missing")
	_check(public_jump.get("pc") == 600 and first_11_2b.get("kind") == "end" and first_11_2b.get("pc") == 600
		and title_11_2b.get("scene") == "11_2b" and title_11_2b.get("title") == "近ごろの学園生活",
		"@600 original title did not commit before the test stop")
	_check(fade_outgoing_after_entry and not fade_still_active_after_650_ms,
		"500 ms stop did not outlive the scene jump and retire on its own")
	for row: Dictionary in trace:
		if row.get("at", {}).get("scene") == "11_2b":
			_check(not str(row.at.get("step", "")).begins_with("g08:"),
				"old 11_2b presentation ran before the test stop")


func _phase_interrupted(eye: Dictionary, phase: String) -> bool:
	for row: Dictionary in eye.get("trace", []):
		if row.get("phase") == phase and row.get("interrupted") == true:
			return true
	return false


func _one_record(site: int) -> Dictionary:
	var records: Array = receipts.get(site, [])
	return records[0] if records.size() == 1 else {}


func _one(site: int) -> Dictionary:
	return _one_record(site).get("detail", {})


func _take_audio() -> void:
	var available := capture.get_frames_available()
	if available <= 0:
		return
	for sample: Vector2 in capture.get_buffer(available):
		var level := maxf(absf(sample.x), absf(sample.y))
		if level > 0.00001:
			nonzero_frames += 1
		peak = maxf(peak, level)
	mixed_frames += available


func _ms() -> int:
	return Time.get_ticks_msec() - started


func _press(code: Key, label: String) -> void:
	inputs.append({"label": label, "key": code, "ms": _ms()})
	for down: bool in [true, false]:
		var key := InputEventKey.new()
		key.keycode = code
		key.physical_keycode = code
		key.pressed = down
		get_tree().root.push_input(key, true)
	await get_tree().process_frame


func _ctrl(down: bool, label: String) -> void:
	ctrl_held = down
	inputs.append({"label": label, "key": KEY_CTRL, "pressed": down, "ms": _ms()})
	var key := InputEventKey.new()
	key.keycode = KEY_CTRL
	key.physical_keycode = KEY_CTRL
	key.location = KEY_LOCATION_LEFT
	key.pressed = down
	get_tree().root.push_input(key, true)


func _click(control: Control, label: String) -> void:
	var point := control.get_global_rect().get_center()
	inputs.append({"label": label, "point": [point.x, point.y], "ms": _ms()})
	for down: bool in [true, false]:
		var mouse := InputEventMouseButton.new()
		mouse.position = point
		mouse.global_position = point
		mouse.button_index = MOUSE_BUTTON_LEFT
		mouse.button_mask = MOUSE_BUTTON_MASK_LEFT if down else 0
		mouse.pressed = down
		get_tree().root.push_input(mouse, true)
		await get_tree().process_frame


func _frame(label: String) -> void:
	captures[label] = {"rendered": false, "ms": _ms()}
	if not graphics:
		return
	await RenderingServer.frame_post_draw
	var image := get_tree().root.get_texture().get_image()
	if image == null or image.is_empty():
		return
	var filename := label + ".png"
	if image.save_png(output.path_join(filename)) == OK:
		captures[label] = {"rendered": true, "file": filename, "ms": _ms()}


func _check(ok: bool, message: String) -> bool:
	if not ok:
		failures.append(message)
	return ok


func _finish(reason := "") -> void:
	if not reason.is_empty():
		failures.append(reason)
	if ctrl_held:
		_ctrl(false, "cleanup_held_fast")
	if live_trace != null:
		live_trace.close()
		live_trace = null
	var serial_receipts := {}
	for site: int in receipts:
		serial_receipts[str(site)] = receipts[site]
	var report := {"task": "ota-ab-20261129-r01/A", "mode": mode, "elapsed_ms": _ms(),
		"success": failures.is_empty(), "failures": failures, "input": inputs, "visits": visits,
		"trace": trace, "captures": captures, "receipts": serial_receipts, "eye_phases": eye_phases,
		"line_count": seen_pages.size(), "pages": seen_pages, "voices": seen_voice, "audio_errors": audio_errors,
		"mixed_audio": {"frames": mixed_frames, "nonzero": nonzero_frames, "peak": peak},
		"bgm01_starts_913": track_started, "next_native": public_jump, "next_visible_action": first_11_2b,
		"next_title_state": title_11_2b, "stale_receipt_probe": duplicate_check,
		"fade_outgoing_at_next_action": fade_outgoing_after_entry, "fade_outgoing_after_650_ms": fade_still_active_after_650_ms,
		"blocked": blocked, "graphical_driver": DisplayServer.get_name()}
	var file := FileAccess.open(output.path_join("A-continuous.json"), FileAccess.WRITE)
	if file != null:
		file.store_string(JSON.stringify(report, "  "))
		file.close()
	print("OTA A ", mode, " ", failures, " pages=", seen_pages.size(), " BGM starts=", track_started)
	get_tree().quit(0 if failures.is_empty() else 1)
