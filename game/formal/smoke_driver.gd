extends RefCounted

const DATA := preload("res://formal/data_paths.gd")
const STORAGE := preload("res://formal/player_storage.gd")
const THREE_VISUALS := preload("res://formal/smoke_three_visuals.gd")
const FIRST_CHOICE := "s01_02c.sob"
const FIRST_LINE := "s01_01a.sob"
const SCENE_BUDGET := 550
const CHAPTER_CLASSROOM := "res://media/c4/c47140d9a38e92bfc78e86fdaccdbbfd44fe6689f864f358bb4788d4766aebb6.png"
const CHAPTER_ASUKA := "res://media/eb/ebf623448ff1098cdfbb82af04f80fc380af21b4467c566735b2ad2cc7c2ff87.png"
const CHAPTER_KAZUMA := "res://media/ed/ed5762028f35089bcc22b3f8810ed167ee508cf1d30f8645f111fc8ff724f49a.png"
const OLD_EFFECT_FINGERPRINTS := ["872cf90b", "05d0636d", "7023b744", "57ad04ed", "4899fc21", "6398c6e1d"];
const OPENING_BGM := [
	"res://media/ea/ea09e8203484a06b4268e97e4951ecb8c5d97c317998c8cbed8d41e2255df1f7.ogg",
	"res://media/db/dbf7cdfe993b3fab468be3d05c5aac5d4dd11a1a0efe87a331d25c396ce3d9eb.ogg",
]
const SCHOOL_BGM := [
	"res://media/df/dfbd399d4a7a392218cbae4581a46f62b0172957fd30ff73ea26eabe51574532.ogg",
	"res://media/65/6547c98de2886bb22def4213c05fc8e65fac85457e6ce7620bc8bbbe080132e6.ogg",
]
const KAZUMA_BGM := [
	"res://media/fb/fb963d3ffd25c5ea0bf7874e6ce0cd25fb37387a1980d3bbe3a919586baeb178.ogg",
	"res://media/ab/ab772c2f5515bf26dc110487a6af3690b2adc4266d23bb94a059f1f51dcbedad.ogg",
]
const FIRST_BRANCHES := {
	"row-0": "s01_02d1.sob",
	"row-1": "s01_02d2.sob",
}

var _game: Control
var _view: Viewport
var _navigation: Control
var _mode := ""
var _out := ""
var _ok := true
var _evidence := {}
var _action_issues: Array[Dictionary] = []
var _film_natural := true
var _mixer := AudioEffectCapture.new()


func run(player: Control) -> void:
	_game = player
	_view = player.get_viewport()
	_navigation = player.get_node("Navigation")
	_mode = _argument("--formal-smoke=")
	_out = _argument("--formal-evidence-dir=")
	_film_natural = not OS.get_cmdline_user_args().has("--formal-skip-film")
	var profile := OS.get_environment("WINGLESS_FORMAL_TEST_PROFILE")
	var user_path := ProjectSettings.globalize_path("user://")
	if profile.is_empty() or not _normalized(user_path).begins_with(_normalized(profile) + "/"):
		push_error("FORMAL_SMOKE requires an isolated user:// profile")
		player.get_tree().quit(2)
		return
	var expected_root := OS.get_executable_path().get_base_dir().path_join("formal_data")
	if _out.is_empty() or not DirAccess.dir_exists_absolute(_out) or _normalized(DATA.root()) != _normalized(expected_root):
		push_error("FORMAL_SMOKE requires evidence directory and the real distribution data root")
		player.get_tree().quit(2)
		return

	_evidence = {"mode": _mode, "runs": [], "checks": [], "media_issues": [], "screens": []}
	var stage: Control = player._presentation
	stage.media_issue.connect(_record_media_issue)
	if player.has_signal("presentation_completed"):
		player.presentation_completed.connect(_record_presentation)
	_mixer.buffer_length = 2.0
	AudioServer.add_bus_effect(0, _mixer)
	await _layout()
	_check(_game.get_node("Title").visible, "normal title is visible")
	await _capture("title")
	if _mode != "resume-main":
		_click(_game.get_node("Title/Artwork/Menu/Button1"))
		await _layout()
		_check(_product("main") != null, "main product is present at the real title")
		if _game._flow_diagnostics():
			_check(_product("after-story") != null and _product("np-asuka") != null, "diagnostic product entries remain available")
	match _mode:
		"main":
			await _main()
		"resume-main":
			await _resume_main()
		"r07-four-fixes", "r07-visual-three":
			await _four_fixes()
		"after-story", "np-asuka":
			await _side_product()
		_:
			_check(false, "unsupported formal test entry: " + _mode)

	_evidence.media_issues = _action_issues
	_evidence["status"] = "passed" if _ok else "failed"
	var file := FileAccess.open(_out.path_join("result.json"), FileAccess.WRITE)
	if file == null:
		push_error("FORMAL_SMOKE cannot write result")
		_ok = false
	else:
		file.store_line(JSON.stringify(_evidence, "\t"))
		file.close()
	print("FORMAL_SMOKE_%s %s" % ["OK" if _ok else "FAIL", _mode])
	await _game.get_tree().create_timer(0.30).timeout
	player.get_tree().quit(0 if _ok else 1)


func _four_fixes() -> void:
	_evidence["source_bgm_requests"] = []
	_game.state_changed.connect(_record_source_bgm_request)
	var product := _product("main")
	if not _check(product != null and not product.disabled, "main game is available at the real title"):
		return
	_click(product)
	var host: Control = _game._presentation
	var deadline := Time.get_ticks_msec() + 20000
	while not host.movie_active() and Time.get_ticks_msec() < deadline:
		await _game.get_tree().process_frame
	var animated := _state()
	if not _check(animated.get("kind") == "action" and host.movie_active() and _active_video(_game) == null, "the authentic first animated opening is being presented"):
		_report_stop(animated)
		return
	_evidence["animated_opening"] = _brief(animated)
	await _capture("hotfix-animated-opening")
	var point := Vector2(940, 630)
	_click_at(point)
	_key(KEY_SPACE)
	await _layout()
	_check(_ref_key(_state()) == _ref_key(animated), "left mouse and Space are consumed by the animated opening")
	_mouse_button_at(point, MOUSE_BUTTON_RIGHT, true)
	await _layout()
	_check(_ref_key(_state()) == _ref_key(animated), "a right press alone does not skip the animated opening")
	_mouse_button_at(point, MOUSE_BUTTON_RIGHT, false)

	var video: VideoStreamPlayer
	deadline = Time.get_ticks_msec() + 20000
	while Time.get_ticks_msec() < deadline:
		video = _active_video(_game)
		if video != null and video.stream_position >= 0.55:
			break
		if _state().get("kind") in ["blocked", "line", "end"]:
			break
		await _game.get_tree().process_frame
	if not _check(video != null and video.stream_position >= 0.55 and video.get_video_texture() != null, "right release skips the opening to the physically decoded OP"):
		_report_stop(_state())
		return

	var movie := _state()
	_evidence["op1_during"] = {"reference": movie.get("reference"), "position": video.stream_position,
		"path": str(video.stream.get("file")), "size": str(video.get_video_texture().get_size())}
	await _capture("hotfix-op1-before-right-click")
	_write_hotfix_marker("op: render sample complete")
	_click_at(point)
	_write_hotfix_marker("op: left pair delivered")
	_key(KEY_SPACE)
	_write_hotfix_marker("op: Space pair delivered")
	_mouse_button_at(point, MOUSE_BUTTON_WHEEL_DOWN, true)
	_mouse_button_at(point, MOUSE_BUTTON_WHEEL_DOWN, false)
	_write_hotfix_marker("op: wheel delivered")
	await _layout()
	_check(video.is_playing() and _ref_key(_state()) == _ref_key(movie), "the playing OP consumes left mouse, Space and wheel input")
	_mouse_button_at(point, MOUSE_BUTTON_LEFT, true)
	_mouse_button_at(point, MOUSE_BUTTON_RIGHT, true)
	_write_hotfix_marker("op: left hold and right press delivered")
	await _layout()
	_check(video.is_playing() and _ref_key(_state()) == _ref_key(movie), "a right press alone does not skip the OP")
	_write_hotfix_marker("op: before right release")
	_mouse_button_at(point, MOUSE_BUTTON_RIGHT, false)
	_write_hotfix_marker("op: right release handler returned")
	var line := await _next_kind(["line", "blocked", "end"], 15)
	_write_hotfix_marker("op: next visible " + _ref_key(line))
	if not _check(_identity(line, "OT", FIRST_LINE, "line-13") and line.get("kind") == "line", "right release returns from the OP to the first real line"):
		_report_stop(line)
		return
	var old_history := int(_navigation.history_size())
	var before_text: int = _game.get_node("Story/Dialogue/Message").visible_characters
	_mouse_button_at(point, MOUSE_BUTTON_LEFT, false)
	await _layout()
	var after_text: int = _game.get_node("Story/Dialogue/Message").visible_characters
	_check(_ref_key(_state()) == _ref_key(line) and int(_navigation.history_size()) == old_history,
		"a held left release from the movie cannot advance the new dialogue")
	_check(before_text < 0 or after_text >= 0, "a held left release from the movie cannot complete typewriting")
	_write_hotfix_marker("story: held left release consumed")
	await _capture("hotfix-first-line")
	if _mode == "r07-visual-three":
		await THREE_VISUALS.new().run(self, host)
		return
	await _verify_start_track(host)
	await _sample_ot_anchors()


func _write_hotfix_marker(message: String) -> void:
	var path := _out.path_join("progress.log")
	var mode := FileAccess.READ_WRITE if FileAccess.file_exists(path) else FileAccess.WRITE
	var file := FileAccess.open(path, mode)
	if file != null:
		file.seek_end()
		file.store_line("%s %s" % [Time.get_ticks_msec(), message])
		file.close()


func _verify_start_track(host: Node) -> void:
	var original: Dictionary = host.snapshot()
	var old_save := _stored_slot(6)
	var old_bgm: Dictionary = old_save.get("bookmark", {}).get("presentation", {}).get("sounds", {}).get("bgm", {})
	var old_identity := str(old_bgm.get("path", ""))
	_check(not old_identity.is_empty() and old_identity not in OPENING_BGM, "legacy first-line slot contains the pre-fix song")
	_evidence["opening_source_bgm"] = {
		"fresh": original,
		"legacy_on_disk": {"reference": old_save.get("bookmark", {}).get("runtime", {}).get("reference"), "bgm": old_bgm},
	}
	_assert_opening_song(original, "fresh first line")
	await _write_opening_pcm(host)

	_read_next()
	await _layout()
	if not await _load(6):
		return
	var legacy: Dictionary = host.snapshot()
	_evidence.opening_source_bgm["legacy_loaded"] = legacy
	_check(_identity(_state(), "OT", FIRST_LINE, "line-13"), "the old saved slot loads at its real first line")
	_assert_opening_song(legacy, "legacy slot")
	_check(_frame_identity(legacy) == _frame_identity(original), "legacy slot restores the corrected first-line frame")
	await _capture("hotfix-opening-legacy-load")

	_key(KEY_F)
	await _layout()
	var graph: Control = _navigation.get_node("FlowDesign/FlowScreen/Graph")
	var projection: Dictionary = _navigation.project_view(_selected_flow_page())
	var hit := {}
	for tile: Dictionary in projection.get("placements", []):
		if str(tile.get("node_id", "")).ends_with(FIRST_LINE) and tile.get("can_jump", false):
			hit = tile
			break
	if not _check(_navigation.visible and not hit.is_empty(), "opening scene is jumpable from the real flow chart"):
		return
	_click_at(_graph_point(graph, hit))
	var confirmation := _navigation.get_node("Confirm")
	if not _check(confirmation.visible, "opening flow jump has a confirmation"):
		return
	_click(confirmation.get_node("Card/Accept"))
	var restored := await _next_kind(["line", "blocked", "end"], 15)
	var flow: Dictionary = host.snapshot()
	_evidence.opening_source_bgm["flow_reentry"] = flow
	_check(not _navigation.visible and _identity(restored, "OT", FIRST_LINE, "line-13"), "flow jump restores the original first line")
	_assert_opening_song(flow, "flow reentry")
	_check(_frame_identity(flow) == _frame_identity(original), "flow jump restores the corrected first-line frame")
	await _capture("hotfix-opening-flow-reentry")


func _assert_opening_song(display: Dictionary, context: String) -> void:
	var track: Dictionary = display.get("sounds", {}).get("bgm", {})
	_check(str(track.get("path", "")) in OPENING_BGM, context + " plays the original BGM53, Your Theme")


func _frame_identity(display: Dictionary) -> Array:
	var stage: Dictionary = display.get("stage", {})
	return [stage.get("background", {}).get("asset", {}).get("files", {}).get("main"), stage.get("layers", {}).keys()]


func _write_opening_pcm(host: Node) -> void:
	var audio_nodes: Dictionary = host.get("_audio")
	var player: AudioStreamPlayer = audio_nodes.get("bgm")
	if not _check(is_instance_valid(player) and player.playing, "first-line BGM is running in a real stream player"):
		return
	# Route only the active track through a unity-gain tap that still feeds the master output.
	var tap := AudioEffectCapture.new()
	tap.buffer_length = 3
	AudioServer.add_bus()
	var bus_index := AudioServer.get_bus_count() - 1
	AudioServer.set_bus_name(bus_index, &"Formal BGM proof")
	AudioServer.set_bus_send(bus_index, &"Master")
	AudioServer.add_bus_effect(bus_index, tap)
	var previous_bus := player.bus
	player.bus = &"Formal BGM proof"
	await _game.get_tree().create_timer(2.2).timeout
	if is_instance_valid(player):
		player.bus = previous_bus
	var frames := tap.get_buffer(tap.get_frames_available())
	AudioServer.remove_bus(bus_index)
	var stereo := PackedByteArray()
	stereo.resize(frames.size() * 4)
	var peak := 0.0
	for index in range(frames.size()):
		var sample: Vector2 = frames[index]
		peak = maxf(peak, maxf(absf(sample.x), absf(sample.y)))
		stereo.encode_s16(index * 4, roundi(clampf(sample.x, -1.0, 1.0) * 32767.0))
		stereo.encode_s16(index * 4 + 2, roundi(clampf(sample.y, -1.0, 1.0) * 32767.0))
	var recording := AudioStreamWAV.new()
	recording.format = AudioStreamWAV.FORMAT_16_BITS
	recording.mix_rate = roundi(AudioServer.get_mix_rate())
	recording.stereo = true
	recording.data = stereo
	var output := _out.path_join("hotfix-opening-bgm53.wav")
	_check(frames.size() >= recording.mix_rate * 2 and peak > 0.001 and recording.save_to_wav(output) == OK,
		"real isolated BGM has over two seconds of nonzero PCM")
	_evidence.opening_source_bgm["pcm"] = {"file": output, "frames": frames.size(), "peak": peak, "mix_rate": recording.mix_rate}


func _sample_ot_anchors() -> void:
	var notes := {
		"line-91": {"name": "hotfix-school-month", "text": "连名字都还没记全", "speaker": "", "music": "BGM05", "tracks": SCHOOL_BGM},
		"line-935": {"name": "hotfix-kazuma-asuka", "text": "都到这份上了还害什么羞啊", "speaker": "和马", "music": "BGM07", "tracks": KAZUMA_BGM},
	}
	_evidence["ot_feedback_samples"] = {}
	_evidence["ot_bgm_changes"] = []
	var host: Control = _game._presentation
	var last_audio := {}
	var last_line := ""
	var deadline := Time.get_ticks_msec() + 180000
	while Time.get_ticks_msec() < deadline:
		var state := _state()
		var scene := str(state.get("scene", ""))
		var step := str(state.get("step", ""))
		if state.get("kind") in ["blocked", "title", "end", "choice"]:
			_report_stop(state)
			break
		if scene in ["s01_01a.sob", "s01_02a.sob"]:
			var presentation: Dictionary = host.snapshot()
			var sounds: Dictionary = presentation.get("sounds", {})
			var bgm: Dictionary = sounds.get("bgm", {})
			var key := str(bgm.get("path", ""))
			if not last_audio.has("path") or key != last_audio.path:
				last_audio = {"path": key, "reference": state.get("reference"), "timed_ms": Time.get_ticks_msec()}
				_evidence.ot_bgm_changes.append(last_audio)
			if scene == "s01_02a.sob" and state.get("kind") == "line" and notes.has(step) and not _evidence.ot_feedback_samples.has(step):
				var note: Dictionary = notes[step]
				var message: RichTextLabel = _game.get_node("Story/Dialogue/Message")
				var speaker: Label = _game.get_node("Story/Dialogue/Speaker")
				await _game.get_tree().create_timer(0.55).timeout
				var reveal_until := Time.get_ticks_msec() + 5000
				while message.visible_characters >= 0 and message.visible_characters < message.get_total_character_count() and Time.get_ticks_msec() < reveal_until:
					await _game.get_tree().process_frame
				presentation = host.snapshot()
				await _capture(note.name)
				_check(_ref_key(state) == _ref_key(_state()) and note.text in message.text and speaker.text == note.speaker,
					"the rendered frame still shows the exact reported line and speaker: " + step)
				_check(message.visible_characters < 0 or message.visible_characters >= message.get_total_character_count(),
					"the reported line is fully shown in the rendered frame: " + step)
				_evidence.ot_feedback_samples[step] = {"reference": _state().get("reference"), "text": message.text, "speaker": speaker.text,
					"stage": presentation.get("stage", {}), "sounds_on_entry": sounds, "sounds": presentation.get("sounds", {}),
					"expected_track": note.music, "digital_mix_peak": _audio_peak()}
				_check(key in note.tracks and FileAccess.file_exists(DATA.root().path_join(key.trim_prefix("res://"))),
					"the expected physical " + note.music + " is active at the reported line: " + step)
				_check_reported_frame(presentation, step)
		if _evidence.ot_feedback_samples.size() == notes.size() and scene != "s01_02a.sob":
			break
		var id := _ref_key(state)
		if state.get("kind") == "line" and id != last_line:
			last_line = id
			_read_next()
		await _game.get_tree().process_frame
	_check(_evidence.ot_feedback_samples.size() == notes.size(), "normal reading reaches both reported scene samples")
	var opening_stopped := false
	for row: Dictionary in _evidence.ot_bgm_changes:
		if row.get("reference", {}).get("scene") == FIRST_LINE and row.get("path") == "":
			opening_stopped = true
	_check(opening_stopped, "the Your Theme track retires at the original opening-scene stop")
	var requested := {}
	for row: Dictionary in _evidence.source_bgm_requests:
		if row.get("track") != null and row.get("fade_ms") != null:
			requested[row.get("step", "")] = [int(row.track), int(row.fade_ms)]
	var expected := {"native-bgm-868": [53, 0], "native-bgm-5796": [0, 1200], "native-bgm-3536": [5, 1000],
		"native-bgm-38968": [7, 0], "native-bgm-43368": [10, 1000], "native-bgm-51940": [0, 1200]}
	for cue in expected:
		_check(requested.get(cue) == expected[cue], "production requested the source music cue " + cue)


func _record_source_bgm_request(event: Dictionary) -> void:
	var action: Dictionary = event.get("action", {})
	if action.get("command") != "audio.ot_source_bgm":
		return
	var args: Dictionary = action.get("args", {})
	_evidence.source_bgm_requests.append({"scene": event.get("scene"), "step": action.get("id", event.get("step")),
		"operation": args.get("operation"), "track": args.get("track"), "fade_ms": args.get("fade_ms")})


func _check_reported_frame(presentation: Dictionary, step: String) -> void:
	var stage: Dictionary = presentation.get("stage", {})
	_check(stage.get("background", {}).get("asset", {}).get("files", {}).get("main") == CHAPTER_CLASSROOM,
		"real canvas restored the original BG41E classroom at " + step)
	var layers: Dictionary = stage.get("layers", {})
	if step == "line-91":
		_check(layers.is_empty(), "classroom narration contains no retained standee")
		var active_assets: Array = [stage.get("background")]
		if float(stage.get("previous_alpha", 0.0)) > 0.001:
			active_assets.append(stage.get("previous_background"))
		if float(stage.get("eye_amount", 0.0)) > 0.001:
			active_assets.append(stage.get("eye_asset"))
		var serialized := JSON.stringify(active_assets)
		var clean := true
		for hash_prefix: String in OLD_EFFECT_FINGERPRINTS:
			clean = clean and not serialized.contains(hash_prefix)
		_check(clean, "classroom narration contains no carried blood or eye effect")
		var noise: Dictionary = stage.get("background", {}).get("args", {}).get("source_noise", {})
		_check(int(noise.get("amount", 0)) == 96 and noise.get("asset", {}).get("asset_key") == "OT:SYS.LPK/noise.elg",
			"the classroom still draws the original intensity-96 noise")
	else:
		var identities: Array = []
		var geometry := {}
		for layer: Dictionary in layers.values():
			if float(layer.get("opacity", 1.0)) > 0.001:
				var path: String = layer.get("asset", {}).get("files", {}).get("main", "")
				identities.append(path)
				geometry[path] = layer.get("rect", [])
		_check(identities.size() == 2 and CHAPTER_ASUKA in identities and CHAPTER_KAZUMA in identities,
			"Kazuma line displays one original Asuka and one original Kazuma")
		_check(_same_rect(geometry.get(CHAPTER_ASUKA, []), [372, 59, 473, 541])
			and _same_rect(geometry.get(CHAPTER_KAZUMA, []), [24, 15, 321, 585]),
			"both visible actors settle at their original rectangle")


func _same_rect(actual: Array, expected: Array) -> bool:
	if actual.size() != expected.size():
		return false
	for index in range(expected.size()):
		if absf(float(actual[index]) - float(expected[index])) > 0.5:
			return false
	return true


func _main() -> void:
	var product := _product("main")
	if not _check(product != null and not product.disabled, "main product starts from the title"):
		return
	_click(product)
	var movie := await _observe_movie()
	if not _check(movie, "OP1 real movie painted and playback clock advanced"):
		return
	var first := await _next_kind(["line", "blocked", "end"], 25)
	if not _check(_identity(first, "OT", FIRST_LINE, "line-13"), "normal OP1 return opens OT s01_01a line-13"):
		_report_stop(first)
		return
	_evidence["first_line"] = _brief(first)
	await _capture("main-first-line")

	if not await _reach_first_choice():
		return
	var active_before := _read_state_snapshot()
	if not await _save(1):
		return
	var recorded := _stored_slot(1)
	var playing: Dictionary = active_before.get("bookmark", {}).get("presentation", {}).get("sounds", {})
	var saved_sounds: Dictionary = recorded.get("bookmark", {}).get("presentation", {}).get("sounds", {})
	_check(playing.has("bgm") and saved_sounds.has("bgm"), "opening Save preserves the running background music")
	await _verify_choice_outcomes()


func _open_title_item(label: String) -> bool:
	for item in _game.get_node("Title/Artwork/Menu").get_children():
		if item is Button and item.accessibility_name == label and item.is_visible_in_tree() and not item.disabled:
			_click(item)
			await _layout()
			return true
	return _check(false, "missing active title item: " + label)


func _resume_main() -> void:
	if not await _open_title_item("系统设置"):
		return
	var display := _game.get_node_or_null("Settings/Preferences/Display") as Control
	if not _check(display != null and display.is_visible_in_tree(), "title opens display preferences"):
		return
	var credits := display.find_child("credits_presentation", true, false)
	var original := credits.get_node_or_null("Option0") as Button if credits != null else null
	var video := credits.get_node_or_null("Option1") as Button if credits != null else null
	if _check(original != null and video != null and original.is_visible_in_tree() and video.is_visible_in_tree(),
			"title setting offers original staff roll and video replacement"):
		_check(video.button_pressed and not original.button_pressed, "character video is selected by default in a fresh profile")
	await _capture("title-credits-setting")
	_click(_game.get_node("Settings/Preferences/Back"))
	await _layout()
	if not await _open_title_item("读取存档"):
		return
	var button := _game.get_node_or_null("Slots/Storage/IndexPaper/Slot1") as Button
	if not _check(button != null and button.is_visible_in_tree() and not button.disabled,
			"the real title can load the isolated verified first-choice save"):
		return
	_click(button)
	_click(_game.get_node("Slots/Storage/Submit"))
	await _layout()
	var prompt := _game.get_node_or_null("SystemSheet")
	if prompt != null:
		var accept := prompt.find_child("Accept", true, false) as Button
		if not _check(accept != null and accept.text == "读取" and accept.is_visible_in_tree(), "confirm the load only"):
			return
		_click(accept)
		await _layout()
	var choice := await _next_kind(["choice", "blocked", "end"], 25)
	if not _check(_identity(choice, "OT", FIRST_CHOICE, "native-choice-15612") and choice.get("kind") == "choice", "real title load restores first choice"):
		_report_stop(choice)
		return
	await _verify_choice_outcomes()


func _verify_choice_outcomes() -> void:
	var choice := _state()
	_evidence["choice"] = _brief(choice)
	await _capture("main-first-choice")
	var saved := _stored_slot(1)
	_evidence["choice_snapshot_before"] = saved
	var scene_count := int(_navigation.history_size())
	if not await _branch("row-0"):
		return
	if not await _load(1):
		return
	var restored := _state()
	_check(_brief(restored) == _brief(choice), "loading the first choice restores the exact source, scene, step and menu")
	_check(int(_navigation.history_size()) >= scene_count, "loaded slot recovers the existing dialogue history")
	_check_restored_snapshot(saved, _read_state_snapshot())
	await _capture("main-restored-choice")
	if not await _branch("row-1"):
		return
	await _verify_voiced_save()
	await _inspect_navigation()


func _observe_movie() -> bool:
	var video: VideoStreamPlayer
	var animated_sample := Time.get_ticks_msec() + 5000
	var deadline := Time.get_ticks_msec() + 235000
	while Time.get_ticks_msec() < deadline:
		video = _active_video(_game)
		if video != null and video.stream_position > 0.6:
			break
		var state := _state()
		if state.get("kind") in ["blocked", "line", "end"]:
			_report_stop(state)
			return false
		if animated_sample > 0 and Time.get_ticks_msec() > animated_sample:
			animated_sample = 0
			await _capture("main-scripted-opening")
		await _game.get_tree().process_frame
	if video == null or video.stream_position <= 0.6:
		_report_stop(_state())
		return false
	var start := video.stream_position
	var video_texture := video.get_video_texture()
	if video_texture == null:
		return false
	var submits := [0]
	var count_changed := func() -> void: submits[0] += 1
	video_texture.changed.connect(count_changed)
	var measure_start := Time.get_ticks_msec()
	_mixer.clear_buffer()
	await _game.get_tree().create_timer(1.5).timeout
	var measure_duration := float(Time.get_ticks_msec() - measure_start) / 1000.0
	video_texture.changed.disconnect(count_changed)
	var advanced := video.stream_position
	if advanced <= start:
		return false
	var movie_surface: Vector2 = video_texture.get_size()
	var peak := _audio_peak()
	_evidence["op1"] = {
		"position_start": start, "position_later": advanced, "gain_peak": peak, "natural": _film_natural,
		"path": str(video.stream.get("file")), "texture": [movie_surface.x, movie_surface.y],
		"player_rect": str(video.get_global_rect()),
		"frame_probe_from_startup_ms": Time.get_ticks_msec(), "engine_render_fps": Engine.get_frames_per_second(),
		"texture_submissions": submits[0], "texture_submission_hz": float(submits[0]) / measure_duration,
		"texture_sampling_seconds": measure_duration,
	}
	_check(movie_surface == Vector2(1920, 1080), "OP1 is the full 1920x1080 finalized frame")
	_check(peak > 0.00001, "OP1 contributes actual audio to the mixer")
	_check(submits[0] >= 25, "OP1 presented a sustained sequence of distinct texture submissions")
	await _capture("main-op1")
	if not _film_natural:
		_key(KEY_ESCAPE)
		return true
	var subtitle_time := 34.0
	var subtitle_deadline := Time.get_ticks_msec() + 65000
	while video.is_playing() and video.stream_position < subtitle_time and Time.get_ticks_msec() < subtitle_deadline:
		await _game.get_tree().process_frame
	if video.is_playing():
		_evidence.op1["subtitle_frame_seconds"] = video.stream_position
		_evidence.op1["subtitle_frame_from_startup_ms"] = Time.get_ticks_msec()
		_evidence.op1["subtitle_frame_engine_render_fps"] = Engine.get_frames_per_second()
		await _capture("main-op1-subtitles")
	var returned := await _next_kind(["line", "blocked", "end"], 215, false)
	_evidence.op1["return"] = _brief(returned)
	return returned.get("kind") == "line" and not video.is_playing()


func _reach_first_choice() -> bool:
	var deadline := Time.get_ticks_msec() + SCENE_BUDGET * 1000
	var last_line := ""
	var last_scene := ""
	var observed_voice := false
	var observed_audio := false
	var lines := 0
	while Time.get_ticks_msec() < deadline:
		var current := _state()
		match current.get("kind", ""):
			"line":
				var reference := _ref_key(current)
				if reference != last_line:
					last_line = reference
					lines += 1
					var scene := str(current.get("scene", ""))
					if scene != last_scene:
						last_scene = scene
						_evidence.runs.append(_brief(current))
						print("FORMAL_SCENE %s" % reference)
					var replay: BaseButton = _game.get_node("Story/Dialogue/Replay")
					if not replay.disabled and not observed_voice:
						observed_voice = true
						_mixer.clear_buffer()
						await _game.get_tree().create_timer(0.40).timeout
						var peak := _audio_peak()
						observed_audio = peak > 0.00001
						_evidence["first_voice"] = {"reference": _brief(current), "digital_peak": peak}
						await _capture("main-voiced-line")
					await _layout()
				_read_next()
			"choice":
				_evidence["lines_before_first_choice"] = int(_navigation.history_size())
				_evidence["sampled_line_positions"] = lines
				_check(observed_voice and observed_audio, "at least one actual audio mix sampled on a voiced story line")
				return _check(_identity(current, "OT", FIRST_CHOICE) and current.get("step") == "native-choice-15612"
					and _choice_button("row-0") != null and _choice_button("row-1") != null, "both actual options reached in the first native choice")
			"blocked", "end", "title":
				_report_stop(current)
				return _check(false, "story did not reach the first native choice")
		await _game.get_tree().process_frame
	_report_stop(_state())
	return _check(false, "bounded story playback reached its first-choice time limit")


func _branch(option: String) -> bool:
	var button := _choice_button(option)
	if not _check(button != null and not button.disabled, "first fork option is enabled: " + option):
		return false
	await _layout()
	_click(button)
	var landed := await _next_kind(["line", "blocked", "end"], 35)
	var accepted := _identity(landed, "OT", FIRST_BRANCHES[option])
	_check(accepted, "first fork " + option + " lands in " + FIRST_BRANCHES[option])
	var branch_snapshot := _read_state_snapshot()
	_evidence[option] = {"state": _brief(landed), "snapshot": branch_snapshot}
	if not accepted:
		_report_stop(landed)
		return false
	await _capture("main-" + option)
	_read_next()
	await _layout()
	var next := _state()
	_check(next.get("kind") in ["line", "action"] and _ref_key(next) != _ref_key(landed), "post-choice dialogue keeps advancing: " + option)
	var selected: Dictionary = _flags(branch_snapshot)
	var entrance: Dictionary = _flags(_evidence.get("choice_snapshot_before", {}))
	if not selected.is_empty():
		var index := 1 if option == "row-1" else 0
		_check(int(selected.get("913", -1)) == index and int(selected.get("372", -1)) == 1, "first fork applies the original row and guard flags")
		if index == 1:
			_check(int(selected.get("791", 0)) == int(entrance.get("791", 0)) + 1, "original row 1 score increments G791")
	return true


func _select_sidebar(index: int) -> bool:
	var sidebar: Control = _game._ui.sidebar
	if not _check(sidebar.is_visible_in_tree(), "story sidebar is available"):
		return false
	var edge := sidebar.get_global_transform_with_canvas() * Vector2(sidebar.size.x - 1.0, sidebar.size.y * 0.5)
	_pointer(edge)
	var slide: Tween = sidebar._slide
	if slide != null:
		await slide.finished
	var row: Control = sidebar._rows[index]
	_click(row)
	return true


func _save(slot: int) -> bool:
	if not await _select_sidebar(4):
		return false
	await _layout()
	var button: Button = _game.get_node("Slots/Storage/IndexPaper/Slot%d" % slot)
	_click(button)
	_click(_game.get_node("Slots/Storage/Submit"))
	var note: Label = _game.get_node("Slots/Storage/Receipt")
	var saved := _check(note.text.contains("存档已保存"), "real save menu writes slot %d" % slot)
	_click(_game.get_node("Slots/Storage/Back"))
	await _layout()
	return saved


func _load(slot: int) -> bool:
	if not await _select_sidebar(5):
		return false
	await _layout()
	var button: Button = _game.get_node("Slots/Storage/IndexPaper/Slot%d" % slot)
	if not _check(not button.disabled, "slot remains selectable from the real load menu"):
		return false
	_click(button)
	_click(_game.get_node("Slots/Storage/Submit"))
	await _layout()
	return _check(not _game.get_node("Slots").visible, "load completes and closes the menu")


func _read_state_snapshot() -> Dictionary:
	if _game.has_method("smoke_state_snapshot"):
		return _game.smoke_state_snapshot()
	return {}


func _stored_slot(index: int) -> Dictionary:
	var payload := STORAGE.read(STORAGE.slot_key(index))
	return {"bookmark": payload.get("bookmark", {})}


func _verify_voiced_save() -> void:
	if not await _return_to_voiced_log():
		return
	var replay: BaseButton = _game.get_node("Story/Dialogue/Replay")
	var state := _state()
	if not _check(not replay.disabled and state.get("kind") == "line", "historical scene restores a line with real voice"):
		return
	await _game.get_tree().create_timer(0.30).timeout
	if not await _save(2):
		return
	var disk := _stored_slot(2)
	var channels: Dictionary = disk.get("bookmark", {}).get("presentation", {}).get("sounds", {})
	var saved_voice: Dictionary = channels.get("voice", {})
	_check(not saved_voice.is_empty() and float(saved_voice.get("position", -1)) > 0.02, "disk save records the currently playing voice and nonzero position")
	_check(channels.has("bgm") and not str(channels.get("bgm", {}).get("path", "")).is_empty(), "disk save also records the live BGM")
	var original := _ref_key(state)
	_read_next()
	await _layout()
	if not await _load(2):
		return
	_check(_ref_key(_state()) == original, "loading voiced slot restores the exact line")
	var restored := _read_state_snapshot()
	_check_restored_snapshot(disk, restored, "voiced_slot")
	var sound_after: Dictionary = restored.get("bookmark", {}).get("presentation", {}).get("sounds", {})
	var restored_voice: Dictionary = sound_after.get("voice", {})
	_check(not restored_voice.is_empty() and restored_voice.get("path") == saved_voice.get("path")
		and absf(float(restored_voice.get("position", -1)) - float(saved_voice.get("position", 0))) < 0.35,
		"loading voiced slot resumes its saved track near the saved position")
	await _capture("main-restored-voiced-line")


func _return_to_voiced_log() -> bool:
	var history: Dictionary = _navigation.export_history()
	var rows: Array = history.get("rows", [])
	var row_index := -1
	for index in range(rows.size() - 1, -1, -1):
		var row: Dictionary = rows[index]
		var presentation: Dictionary = row.get("bookmark", {}).get("presentation", {})
		if row.get("node_id") == "OT:s01_02c.sob" and row.get("step") == "line-307" and not str(presentation.get("voice", "")).is_empty():
			row_index = index
			break
	if not _check(row_index >= 0, "real first-route history contains a voiced bookmark"):
		return false
	_key(KEY_L)
	await _layout()
	var scroll: Control = _navigation.get_node("SpeechLog/Scroll")
	var path := "Rows/Line%d/Jump" % row_index
	var older: Button = _navigation.get_node("SpeechLog/Older")
	while not scroll.has_node(path) and not older.disabled:
		_click(older)
		await _layout()
	var jump: Control = scroll.get_node_or_null(path)
	if not _check(jump != null, "voiced bookmark is accessible through the real paginated log"):
		return false
	_navigation._speech_log.show_row(jump.get_parent())
	await _layout()
	_click(jump)
	var confirm := _navigation.get_node("Confirm")
	if not _check(confirm.visible, "voiced log jump confirms with the real UI"):
		return false
	_click(confirm.get_node("Card/Accept"))
	await _layout()
	return _check(not _navigation.visible and _state().get("step") == rows[row_index].get("step"), "log restores the selected voiced bookmark")


func _check_restored_snapshot(before: Dictionary, after: Dictionary, key := "choice_snapshot") -> void:
	_evidence[key + "_before"] = before
	_evidence[key + "_after"] = after
	_check(not before.is_empty() and not after.is_empty(), "read-only state evidence available for save and load")
	_check(not _flags(before).is_empty() and _flags(before) == _flags(after), "slot restores original source flags")
	var old_media: Dictionary = before.get("bookmark", {}).get("presentation", {})
	var new_media: Dictionary = after.get("bookmark", {}).get("presentation", {})
	var old_stage: Dictionary = old_media.get("stage", {})
	var new_stage: Dictionary = new_media.get("stage", {})
	_check(not old_stage.is_empty() and old_stage == new_stage, "slot restores background, layers and fade")
	var same_sounds: bool = old_media.get("sounds", {}).size() == new_media.get("sounds", {}).size()
	for channel: String in old_media.get("sounds", {}):
		same_sounds = same_sounds and old_media.sounds[channel].get("path") == new_media.get("sounds", {}).get(channel, {}).get("path")
	_check(old_media.get("voice") == new_media.get("voice") and same_sounds, "slot restores audio identity and active channels")


func _flags(snapshot: Dictionary) -> Dictionary:
	return snapshot.get("bookmark", {}).get("runtime", {}).get("state", {}).get("ot", {}).get("flags", {})


func _side_product() -> void:
	var native_source := "OTA" if _mode == "after-story" else "NP"
	var button := _product(_mode)
	if not _check(button != null and not button.disabled, "side product has a selectable title button"):
		return
	_click(button)
	var reached := await _next_kind(["line", "choice", "blocked", "end", "title"], 210)
	_evidence["product_first_yield"] = _brief(reached)
	if not _check(reached.get("source") == native_source and reached.get("kind") in ["line", "choice"], "side product reaches its own real player-visible point"):
		_report_stop(reached)
		return
	await _capture("product-" + _mode)
	if not await _save(1):
		return
	var first := _ref_key(reached)
	if reached.get("kind") == "line":
		_read_next()
		await _layout()
	if not await _load(1):
		return
	_check(_ref_key(_state()) == first and _state().get("kind") == reached.get("kind"), "side product save restores position")
	var choice := await _first_side_choice(native_source)
	if choice.get("kind") != "choice":
		_report_stop(choice)
		_check(false, "side product reaches a player choice")
		return
	_evidence["product_choice"] = _brief(choice)
	await _capture("product-choice")
	var option_button := _enabled_choice()
	if not _check(option_button != null, "side product presents a real enabled option"):
		return
	_click(option_button)
	var next := await _next_kind(["line", "choice", "blocked", "end", "title"], 120)
	_evidence["product_after_choice"] = _brief(next)
	_check(_ref_key(next) != _ref_key(choice) and next.get("source") == native_source and next.get("kind") in ["line", "choice"], "side product choice reaches its actual continuation")
	await _capture("product-after-choice")


func _first_side_choice(native_source: String) -> Dictionary:
	var deadline := Time.get_ticks_msec() + 255000
	var last_scene := ""
	var last_line := ""
	var observed_opening := false
	while Time.get_ticks_msec() < deadline:
		var state := _state()
		match state.get("kind", ""):
			"choice", "blocked", "end", "title":
				return state
			"line":
				if state.get("source") != native_source:
					return state
				var scene := str(state.get("scene", ""))
				if scene != last_scene:
					last_scene = scene
					_evidence.runs.append(_brief(state))
					print("FORMAL_SCENE " + _ref_key(state))
				var reference := _ref_key(state)
				if reference != last_line:
					last_line = reference
					await _layout()
				_read_next()
			"action":
				if not _film_natural and not observed_opening:
					var video := _active_video(_game)
					if video != null and video.stream_position > 1.0 and video.get_video_texture() != null:
						observed_opening = true
						_evidence["product_skipped_movie"] = {
							"elapsed": video.stream_position, "from": _brief(state),
							"path": str(video.stream.get("file")),
						}
						await _capture("product-movie-before-skip")
						_key(KEY_ESCAPE)
		await _game.get_tree().process_frame
	return _state()


func _enabled_choice() -> Button:
	for button in _game.get_node("Story/Choice/Scroll/Rows").get_children():
		if button is Button and button.visible and not button.disabled:
			return button
	return null


func _state() -> Dictionary:
	return _game.current_state()


func _next_kind(kinds: Array[String], seconds: int, retry := true) -> Dictionary:
	var deadline := Time.get_ticks_msec() + seconds * 1000
	while Time.get_ticks_msec() < deadline:
		var state := _state()
		if state.get("kind") in kinds:
			return state
		if not retry and state.get("kind") == "title":
			return state
		await _game.get_tree().process_frame
	return _state()


func _active_video(node: Node) -> VideoStreamPlayer:
	if node is VideoStreamPlayer and node.is_playing():
		return node
	for child in node.get_children():
		var found := _active_video(child)
		if found != null:
			return found
	return null


func _audio_peak() -> float:
	var available := _mixer.get_frames_available()
	if available == 0:
		return 0.0
	var peak := 0.0
	for frame in _mixer.get_buffer(available):
		peak = maxf(peak, maxf(absf(frame.x), absf(frame.y)))
	return peak


func _capture(name: String) -> void:
	await _layout()
	await RenderingServer.frame_post_draw
	var texture := _view.get_texture()
	var image := texture.get_image()
	if _check(image != null and not image.is_empty(), "rendered frame exists: " + name):
		var file := name + ".png"
		if _check(image.save_png(_out.path_join(file)) == OK, "saved rendered frame: " + name):
			_evidence.screens.append(file)


func _product(id: String) -> Button:
	return _meta_button(_game.get_node("Title/Card/Products"), "product_id", id)


func _choice_button(id: String) -> Button:
	return _meta_button(_game.get_node("Story/Choice/Scroll/Rows"), "option_id", id)


func _meta_button(parent: Node, key: String, id: String) -> Button:
	for child in parent.get_children():
		if child is Button and child.get_meta(key, "") == id:
			return child
	return null


func _record_media_issue(issue: Dictionary) -> void:
	_action_issues.append(issue.duplicate(true))
	if _action_issues.size() <= 8:
		print("FORMAL_MEDIA_ISSUE " + JSON.stringify(issue))


func _record_presentation(receipt: Dictionary) -> void:
	var keys := ["status", "kind", "did_start", "did_attempt_open", "asset_key", "use_id", "operation_id", "reason"]
	if "did_start" not in receipt and "did_attempt_open" not in receipt and not str(receipt.get("operation_id", "")).contains("opening"):
		return
	var row := {}
	for key in keys:
		if receipt.has(key):
			row[key] = receipt[key]
	if not _evidence.has("presentation_receipts"):
		_evidence["presentation_receipts"] = []
	_evidence.presentation_receipts.append(row)


func _identity(state: Dictionary, source: String, scene: String, step := "") -> bool:
	return state.get("source") == source and state.get("scene") == scene and (step.is_empty() or state.get("step") == step)


func _ref_key(state: Dictionary) -> String:
	return "%s/%s/%s" % [state.get("source", ""), state.get("scene", ""), state.get("step", "")]


func _brief(state: Dictionary) -> Dictionary:
	return {"kind": state.get("kind"), "reference": state.get("reference"), "reason": state.get("reason"), "options": state.get("options")}


func _report_stop(state: Dictionary) -> void:
	_evidence["stop"] = _brief(state)
	print("FORMAL_STOP " + JSON.stringify(_brief(state)))


func _check(condition: bool, label: String) -> bool:
	_evidence.checks.append({"ok": condition, "label": label})
	if not condition:
		_ok = false
		print("FORMAL_CHECK_FAILED " + label)
	return condition


func _argument(prefix: String) -> String:
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with(prefix):
			return argument.trim_prefix(prefix)
	return ""


func _normalized(path: String) -> String:
	return path.replace("\\", "/").trim_suffix("/").to_lower()


func _layout() -> void:
	await _game.get_tree().process_frame
	await _game.get_tree().process_frame


func _read_next() -> void:
	var message: RichTextLabel = _game.get_node("Story/Dialogue/Message")
	if message.visible_characters >= 0:
		_key(KEY_SPACE)
	_key(KEY_SPACE)


func _key(code: Key) -> void:
	var event := InputEventKey.new()
	event.keycode = code
	event.pressed = true
	_view.push_input(event, true)
	var released: InputEventKey = event.duplicate()
	released.pressed = false
	_view.push_input(released, true)


func _click(control: Control) -> void:
	_click_at(control.get_global_rect().get_center())


func _click_at(point: Vector2) -> void:
	_pointer(point)
	for down in [true, false]:
		_mouse_button_at(point, MOUSE_BUTTON_LEFT, down)


func _mouse_button_at(point: Vector2, button: MouseButton, down: bool) -> void:
	var event := InputEventMouseButton.new()
	event.device = InputEvent.DEVICE_ID_EMULATION
	event.button_index = button
	event.position = point
	event.global_position = point
	event.pressed = down
	_view.push_input(event, true)


func _pointer(point: Vector2) -> void:
	var event := InputEventMouseMotion.new()
	# Viewport input does not move the Windows or X11 system cursor.
	event.device = InputEvent.DEVICE_ID_EMULATION
	event.position = point
	event.global_position = point
	_view.push_input(event, true)


func _inspect_navigation() -> void:
	var saved_count := int(_navigation.history_size())
	var position := _ref_key(_state())
	_key(KEY_F)
	await _layout()
	var graph: Control = _navigation.get_node("FlowDesign/FlowScreen/Graph")
	_check(_navigation.visible and graph.visible, "formal flow chart opens with the story shortcut")
	await _capture("main-flow")
	var page_id := _selected_flow_page()
	var projection: Dictionary = _navigation.project_view(page_id)
	var hit := _visible_slot(projection, graph, true, false)
	if _check(not hit.is_empty(), "the view contains a real locked tile"):
		var preview := _navigation.get_node("Preview")
		_pointer(_graph_point(graph, hit))
		_check(await _wait_for_flow_preview(preview, true), "locked hover shows no unvisited scene")
		await _capture("main-flow-locked-preview")
		hit = _visible_slot(projection, graph, false, true)
		if _check(not hit.is_empty(), "the view contains an already visited playable tile"):
			var point := _graph_point(graph, hit)
			_pointer(point)
			_check(await _wait_for_flow_preview(preview, false), "visited hover renders an independent excerpt")
			await _capture("main-flow-visited-preview")
			_click_at(point)
			var confirmation := _navigation.get_node("Confirm")
			_check(confirmation.visible, "visited branch offers a confirmation")
			_click(confirmation.get_node("Card/Cancel"))
			_check(not confirmation.visible and _navigation.visible and _ref_key(_state()) == position, "cancelling flow jump preserves game position")
	_check(int(_navigation.history_size()) == saved_count, "flow hover and cancel leave main history intact")
	if _mode == "resume-main":
		await _exercise_graph_scroll(graph)
	_click(_navigation.get_node("FlowDesign/FlowScreen/ReturnButton"))

	_key(KEY_L)
	await _layout()
	var rows := _navigation.get_node("SpeechLog/Scroll/Rows")
	if not _check(_navigation.visible and rows.get_child_count() > 0, "real dialogue log opens with historical records"):
		return
	await _capture("main-log")
	var row: Control = rows.get_child(0)
	_navigation._speech_log.show_row(row)
	await _layout()
	var jump: Control = row.get_node("Jump")
	_click(jump)
	var confirmation := _navigation.get_node("Confirm")
	_check(confirmation.visible, "historical line offers a confirmation")
	_click(confirmation.get_node("Card/Cancel"))
	_check(not confirmation.visible and _navigation.visible and _ref_key(_state()) == position, "cancelling log jump preserves game position")
	_click(jump)
	_check(confirmation.visible, "log confirmation can be reopened")
	_click(confirmation.get_node("Card/Accept"))
	await _layout()
	_check(not _navigation.visible and _state().get("kind") == "line", "accepted log jump restores a real line")
	_check(int(_navigation.history_size()) == saved_count, "confirmed log jump preserves already-read entries without duplication")
	await _capture("main-log-restored")


func _wait_for_flow_preview(preview: Control, locked: bool) -> bool:
	var deadline := Time.get_ticks_msec() + 2000
	while not (preview.visible and preview.get_node("Locked").visible == locked
			and preview.get_node("Scene").visible != locked):
		if Time.get_ticks_msec() >= deadline:
			return false
		await _game.get_tree().process_frame
	return true


func _selected_flow_page() -> String:
	return _navigation._flow_screen.active_page_id()


func _visible_slot(projection: Dictionary, graph: Control, locked: bool, jumpable: bool) -> Dictionary:
	for tile: Dictionary in projection.get("placements", []):
		if tile.get("locked") != locked or (jumpable and not tile.get("can_jump", false)):
			continue
		var rect: Rect2 = graph.slot_rect(tile["slot_id"])
		if rect.size.x > 0 and Rect2(Vector2.ZERO, graph.size).grow(-8).has_point(rect.get_center()):
			return tile
	return {}


func _graph_point(graph: Control, tile: Dictionary) -> Vector2:
	var rect: Rect2 = graph.slot_rect(tile["slot_id"])
	return graph.get_global_transform() * rect.get_center()


func _exercise_graph_scroll(graph: Control) -> void:
	var bar: VScrollBar = _navigation.get_node_or_null("FlowDesign/FlowScreen/GraphVerticalScroll")
	if not _check(bar != null and bar.visible and bar.max_value > bar.page, "vertical map visibly overflows using its right-hand scrollbar"):
		return
	var before: Vector2 = graph.camera()["origin"]
	var old_value := bar.value
	var rect := bar.get_global_rect()
	var thumb := rect.size.y * bar.page / maxf(bar.max_value - bar.min_value, 1.0)
	var ratio := (bar.value - bar.min_value) / maxf(bar.max_value - bar.page - bar.min_value, 1.0)
	var y := rect.position.y + thumb * 0.5 + (rect.size.y - thumb) * ratio
	var from := Vector2(rect.get_center().x, y)
	var finish := from + Vector2(0, -42.0 if ratio > 0.5 else 42.0)
	_pointer(from)
	_mouse_button_at(from, MOUSE_BUTTON_LEFT, true)
	var move := InputEventMouseMotion.new()
	move.device = InputEvent.DEVICE_ID_EMULATION
	move.position = finish
	move.global_position = finish
	move.relative = finish - from
	move.button_mask = MOUSE_BUTTON_MASK_LEFT
	_view.push_input(move, true)
	_mouse_button_at(finish, MOUSE_BUTTON_LEFT, false)
	await _layout()
	var after: Vector2 = graph.camera()["origin"]
	_check(absf(bar.value - old_value) > 2.0 and absf(after.y - before.y) > 2.0, "dragging the visible scrollbar pans the actual map")
	await _capture("main-flow-scrolled")
