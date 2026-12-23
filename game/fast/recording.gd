extends Node
## Movie Maker, Wingless RC02. Events carry the next zero-based drawn frame.
## Auto advances dialogue through the game's own reader. No skip or global input.

const FPS := 60

var player: Node
var report: FileAccess
var phase := ""
var title_frame := -1
var start_frame := -1
var stage_frame := 0
var previous_ref := ""
var voice_last := -1
var glyph_ready := -1
var op_first := -1
var poem_cursor := 0
var movie_previous := ""
var movie_sample := -1
var last_cinema_input := -100
var last_story_input := -100
var counted_lines := 0
var ended := false
var job: Dictionary
var entry: Dictionary
var boundary: Dictionary
var entered: Array = []
var scene_key: Array = []
var segment_start := -1
var segments: Array = []
var movie_complete := {}
var movie_live := 0.0
var ending_frame := -1
var exit_ref: Dictionary
var started := false
var stop_path := ""
var choice_key := ""
var capture_active := false
var capture_start: Array
var captured_lines := 0
var movies: Array = []
var open_movie: Dictionary
var last_line_ref: Dictionary
var last_line_identity := ""
var menu_cursor := 0
var menu_frame := -1
var checkpoint_written := false
var alternate_lead := -1
var age_count := {}
var age_phase_last := -1
var age_hold_frame := -1
var expected_age_safe_line := ""
var last_completed_by_scene := {}
var active_credit := ""
var last_credit_frame := -1
var active_credit_reference := {}
var np_exit_confirmed := false
var native_credit_observed: Array = []
var prelude_cut := -1
var repick_started := false
var repick_accepted := false
var sample_offsets: Array = []
var sampled_offsets := {}
var completed_lines: Dictionary
var required_line_steps: Dictionary = {}
var matched_line_counts: Dictionary = {}
var age_confirmed := false
var output := OS.get_environment("WINGLESS_RECORD").replace("\\", "/").simplify_path()
var checkpoint_key := ""
var page_cursor := -1
var page_index := -1
var page_count := 0
var pages_drawn := 0
var auto_attempt := -1
var auto_edges := 0
var manual_edges := 0
var chapter_frame := -1
var chapter_id := ""
var tracks: Array = []
var open_tracks := {}
var age_checks := 0
var poem_receipt := false
var stop_at_line := false
var completion_part := 0
var completion_frame := -1
var completion_frozen := -1
var completion_photos := 0
var completion_returned := false
var waiting_choice_frame := -1


func _enter_tree() -> void:
	if output.is_empty() or output == ".":
		output = OS.get_environment("J1_OUT").replace("\\", "/").simplify_path()
	var profile := OS.get_user_data_dir().replace("\\", "/").simplify_path()
	var suffix := "Wingless/Candidate-20261212-RC02"
	if not output.is_absolute_path() or not profile in [output.path_join("roaming").path_join(suffix),
			output.path_join("appdata").path_join(suffix)] or DisplayServer.get_name() != "Windows" \
			or AudioServer.get_driver_name() != "Dummy" or AudioServer.get_mix_rate() != 48000:
		get_tree().quit.call_deferred(4)
		return
	stop_path = output.path_join("STOP")
	job = JSON.parse_string(FileAccess.get_file_as_string(output.path_join("job.json")))
	entry = job["entry"]
	boundary = job["stop"]
	capture_start = job.get("capture_start", [])
	for sample_offset: Variant in job.get("raw_qa_frame_offsets", []):
		sample_offsets.append(int(sample_offset))
	report = FileAccess.open(output.path_join("timeline.jsonl"), FileAccess.WRITE)
	if report == null:
		get_tree().quit.call_deferred(4)
		return
	if not _prepare_step_plan():
		_finish("invalid or inconsistent ordered line plan", 31)
		return
	get_tree().process_frame.connect(_sample)
	get_tree().node_added.connect(_attached)
	_log("start", {"viewport": [get_viewport().size.x, get_viewport().size.y], "audio_driver": AudioServer.get_driver_name(),
		"fixed_fps": FPS, "user": ProjectSettings.globalize_path("user://"), "process_id": OS.get_process_id()})

func _prepare_step_plan() -> bool:
	if not job.has("required_line_steps"):
		return true
	var plan: Variant = job.required_line_steps
	var counts: Variant = job.get("required_completed_lines")
	var tails: Variant = job.get("required_last_lines")
	var scenes: Variant = job.get("expected_scenes")
	if not plan is Dictionary or plan.is_empty() or not counts is Dictionary or not tails is Dictionary or not scenes is Array:
		return false
	for key: Variant in plan:
		if not key is String or not plan[key] is Array or not counts.has(key) or not tails.has(key):
			return false
		var pair := Array(key.split(":", true, 1))
		var steps: Array = plan[key]
		if pair.size() != 2 or scenes.count(pair) != 1 or steps.is_empty() or counts[key] != steps.size() or tails[key] != steps.back():
			return false
		var seen := {}
		for step: Variant in steps:
			if not step is String or step.is_empty() or seen.has(step):
				return false
			seen[step] = true
		matched_line_counts[key] = 0
	required_line_steps = plan
	return true


func _match_step(scene: String, reference: Dictionary) -> bool:
	if not required_line_steps.has(scene):
		return true
	var expected: Array = required_line_steps[scene]
	var index: int = matched_line_counts[scene]
	var actual := "%s:%s" % [reference.get("source", ""), reference.get("scene", "")]
	if actual != scene or index >= expected.size() or reference.get("step") != expected[index]:
		return false
	matched_line_counts[scene] = index + 1
	return true


func _all_steps_matched() -> bool:
	for key: String in required_line_steps:
		if matched_line_counts[key] != required_line_steps[key].size():
			return false
	return true


func _attached(node: Node) -> void:
	if node.has_signal("flow_named_handoff") and node.has_signal("source_state_changed"):
		node.flow_named_handoff.connect(_prelude_handoff)
	if node.scene_file_path != "res://formal/player.tscn" or not node.has_signal("ready_to_play"):
		return
	player = node
	player.ready_to_play.connect(_ready_player)
	player.state_changed.connect(_state)
	player.presentation_completed.connect(_receipt)


func _ready_player() -> void:
	if not player.all_ages_enabled():
		_finish("all-ages setting was not loaded", 3)
		return
	player._h12_chapter.visibility_changed.connect(_chapter_card)
	var viewport := get_viewport()
	var client := DisplayServer.window_get_size()
	if Engine.max_fps != 0 or DisplayServer.window_get_vsync_mode() != DisplayServer.VSYNC_DISABLED:
		_finish("offline output throttled by display preferences", 3)
		return
	_log("title_ready", {"vsync":DisplayServer.window_get_vsync_mode(),"cap":Engine.max_fps,"client": [client.x, client.y], "viewport": [viewport.size.x, viewport.size.y],
		"all_ages": player.all_ages_enabled(), "mix_rate": AudioServer.get_mix_rate(),
		"auto_voice": player._ui.values.get("auto_voice"), "auto_delay": player._ui.values.get("auto_delay"),
		"skip_seen_movies": player._ui.values.get("skip_seen_movies")})
	if client != Vector2i(1440, 1080) or viewport.size != Vector2i(1440, 1080):
		_finish("unexpected game raster", 3)
		return
	title_frame = _frame()
	if entry.kind=="menu" or (entry.kind=="title" and capture_start.is_empty()):
		_arm_movie()
	phase = "title" if entry["kind"] == "title" else "entering"
	if entry["kind"] == "menu":
		phase = "menu"
		start_frame = title_frame
		menu_frame = title_frame
	if phase == "entering":
		_open_bookmark.call_deferred()


func _open_bookmark() -> void:
	while not player._title_data_initialized or player._progress_modes.busy:
		await get_tree().process_frame
	if entry["kind"] == "chapter" and player.progress_mode_state().active != "cleared":
		player.request_progress_mode("cleared")
		while player.progress_mode_state().busy:
			await get_tree().process_frame
		await get_tree().process_frame
		if player.progress_mode_state().active != "cleared" or not player.all_ages_enabled():
			_finish("cleared all-ages chapter domain unavailable", 4)
			return
	var before_sync := _frame()
	await get_tree().process_frame
	while not ended and _frame() % 16 != 0:
		await get_tree().process_frame
	if ended or not is_instance_valid(player):
		return
	_log("mixer_boundary", {"kind": entry["kind"], "waited": _frame()-before_sync, "phase": _frame()%16})
	if entry["kind"] == "slot":
		var key: String = entry.get("key", "latest_quick")
		if key == "latest_quick":
			key = player._ui.system_hub.latest_quick()
		if key.is_empty() or not entry.has("expected_reference"):
			_finish("missing verified bookmark identity", 4)
			return
		_log("bookmark_open", {"kind": "slot", "key": key})
		if not player._restore_slot(key, player._read_slot(key)):
			_finish("actual save could not be restored", 4)
			return
		var ref: Dictionary = player._reference(player.current_state())
		if entry.has("expected_reference") and [ref.get("source"), ref.get("scene"), ref.get("step")] != entry["expected_reference"]:
			_log("unexpected_restore_reference", {"reference": ref, "expected": entry["expected_reference"]})
			_finish("restored slot did not return to the authorized real source page", 4)
			return
		_log("bookmark_result", {"kind": "slot", "reference": ref, "ok": true})
		if entry.get("replay_confirmed_log_page", false) and not await _reenter_confirmed_log_page(ref):
			_finish("ordinary slot did not permit re-entry through its original read log", 4)
			return
	elif entry["kind"] == "chapter":
		var chapter_id: String = entry["chapter_id"]
		_log("bookmark_open", {"kind": "chapter", "chapter_id": chapter_id})
		if entry.get("preserve_chapter_request_lead", false):
			alternate_lead = _frame()
			_arm_movie()
			_log("chapter_request_lead", {"chapter_id": chapter_id})
		var result: Dictionary = await player.chapter_requested(chapter_id)
		_log("bookmark_result", result)
		if not result.get("ok", false):
			_finish("chapter bank refused the requested real chapter", 4)
			return
	else:
		_finish("menu capture needs a specified supported input sequence", 4)
		return
	phase = "story"


func _reenter_confirmed_log_page(ref: Dictionary) -> bool:
	player._open_navigation(false)
	var nav: Control = player._navigation
	if not nav.visible:
		return false
	var history: RefCounted = nav._history
	var row_id := ""
	for index in range(history.history_size() - 1, -1, -1):
		var identity: String = history.log_row_id(index)
		var fields: Variant = JSON.parse_string(identity)
		if fields is Array and fields.size() == 4 and fields[2] == ref.source + ":" + ref.scene and fields[3] == ref.step:
			row_id = identity
			break
	if row_id.is_empty():
		return false
	var prior_epoch: Variant = player.current_state().get("epoch")
	nav._choose_line(row_id)
	await get_tree().process_frame
	if not nav.has_confirmation() or not _enabled(nav._accept):
		return false
	_click(nav._accept, "confirm_exact_original_read_log_page")
	for index in range(12):
		await get_tree().process_frame
		if not nav.visible and player.current_state().get("epoch") != prior_epoch:
			var next: Dictionary = player._reference(player.current_state())
			var ok: bool = [next.get("source"), next.get("scene"), next.get("step")] == [ref.source, ref.scene, ref.step]
			_log("log_reentry", {"reference": next, "exact_page": ok, "epoch_changed": true})
			return ok
	return false


func _sample() -> void:
	if ended:
		return
	if not sample_offsets.is_empty() and alternate_lead >= 0:
		_sample_original_raster()
	if Engine.get_process_frames() % 15 == 0 and (FileAccess.file_exists(stop_path) or FileAccess.file_exists(output.get_base_dir().path_join("STOP"))):
		_finish("coordinator stopped the recording", 20)
		return
	if _frame() % 600 == 0:
		_log("heartbeat", {"phase": phase, "scope_active": capture_active, "lines": counted_lines, "scene": scene_key})
	if title_frame < 0 or not is_instance_valid(player):
		return
	age_checks += 1
	if not player.all_ages_enabled() or not player._ui.values.get("auto_voice", true) \
			or player._ui.values.get("skip_seen_movies", false) or player._ui.mode == "快进" \
			or not player._force_skip_keys.is_empty() or not player._chapter_modifier_keys.is_empty():
		_finish("all-ages, voice wait or no-skip policy changed", 22)
		return
	if _frame() - title_frame >= int(job["max_raster_seconds"]) * FPS:
		_finish("assigned timeline limit reached", 21)
		return
	if ending_frame >= 0:
		_observe_movie(exit_ref)
		_observe_native_credit(exit_ref)
		if _frame() - ending_frame >= 12:
			_finish("exact recorded source boundary", 0)
		return
	if phase == "entering":
		return
	if phase == "menu":
		_play_menu()
		return
	if phase == "title":
		if _frame() - title_frame >= 45:
			var button: Control = player._ui.artwork.get_node_or_null("Menu/Button%d" % int(entry.get("title_button", 1)))
			if _enabled(button):
				phase = "products"
				start_frame = title_frame
				_click(button, "title_start")
		return
	if phase == "products":
		if player._playing:
			phase = "story"
			_log("entered_main_directly", {})
			return
		for item: Node in player._products.get_children():
			if item.get_meta("product_id", "") == entry.get("product", "main") and _enabled(item):
				phase = "story"
				_click(item, "start_product")
				break
		return

	if not player.all_ages_enabled():
		_finish("all-ages mode stopped being active", 22)
		return
	var state: Dictionary = player.current_state()
	var reference: Dictionary = player._reference(state)
	var kind: String = state.get("kind", "")
	_audio(reference)
	if player._h12_chapter.visible:
		if not player._h12_chapter._automatic and chapter_frame >= 0 \
				and _frame() - chapter_frame >= ceili(FPS * float(player._ui.values.auto_delay)) \
				and _frame() - last_story_input > FPS:
			last_story_input = _frame()
			_enter("continue_chapter_after_display")
		return

	if kind in ["blocked", "block", "error"]:
		_log("unexpected_state", {"reference": reference, "detail": state.get("reason", "")})
		_finish("source playback stopped unexpectedly", 23)
		return
	_observe_movie(reference)
	_observe_native_credit(reference)
	if not active_credit.is_empty():
		return
	if player._presentation.movie_active() or player._cinema_owns_input():
		var permitted: Array = job.get("allowed_cinematic_confirms", [])
		var pin := "%s:%s:%s" % [reference.get("source"), reference.get("scene"), reference.get("step")]
		var normal_confirmation: bool = pin in permitted and movie_previous.is_empty()
		if not player._presentation.native_credits_active() and normal_confirmation \
				and _frame() - last_cinema_input >= 50 and player._presentation.cinematic_confirmation_ready():
			last_cinema_input = _frame()
			_enter("cinematic_normal_confirmation")
		return
	if kind == "end" and job.get("completion_return", false):
		_handle_completion(reference)
		return
	var repick: Dictionary = job.get("prelude_repick", {})
	if not capture_active and not repick.is_empty() and not repick_accepted:
		if repick_started:
			if player._confirm.visible and _enabled(player._confirm.get_ok_button()):
				if player._confirm.dialog_text != repick.get("confirm_text", "返回章节选择？"):
					_finish("Prelude chapter-return confirm showed a different real prompt", 24)
					return
				repick_accepted = true
				_click(player._confirm.get_ok_button(), "prelude_return_to_real_chapter_picker")
			return
		if kind == "line" and [reference.get("source"), reference.get("scene"), reference.get("step")] == repick.get("from"):
			var title_button: Control = player.get_node_or_null("Story/Toolbar/Title")
			var voice := _voice_track(reference)
			if _enabled(title_button) and not (is_instance_valid(voice) and voice.playing):
				repick_started = true
				_click(title_button, "prelude_open_actual_chapter_return_confirmation")
			return
	if kind == "action" and reference.get("source") == "NP" and not np_exit_confirmed:
		var gate: Dictionary = job.get("np_ending_confirmation", {})
		if not gate.is_empty() and reference.get("scene") == gate.get("scene") \
				and reference.get("step") == gate.get("step"):
			var np: Variant = player._presentation.get("_np_r10")
			var waiting: Dictionary = np.get("_waiter") if is_instance_valid(np) else {}
			if waiting.get("mode") == "ending_page":
				np_exit_confirmed = true
				_log("np_ending_page_confirm", {"reference": reference, "mode": waiting["mode"]})
				_enter("confirm_original_np_ending_page_after_credits")
			return
	if kind == "prelude_service":
		var picker: String = state.get("prelude_phase", "")
		var picks: Dictionary = job.get("prelude_picks", {})
		if picks.has(picker):
			_pick_prelude(picker, picks[picker], reference)
		return
	if kind == "age_intermission":
		var scene_id := ":".join(PackedStringArray(scene_key))
		var plans: Dictionary = job.get("age_replacements", {})
		var approved: Array = plans.get(scene_id, [])
		var number := int(age_count.get(scene_id, 0))
		if not age_confirmed and (number >= approved.size() or not state.get("can_continue", false)
				or reference.get("step") != approved[number].get("source_step")):
			_finish("unapproved or unavailable all-ages source replacement", 27)
			return
		var overlay: Variant = player.get("_age_screen")
		if not is_instance_valid(overlay) or not overlay.visible or overlay._texture.texture == null:
			_finish("all-ages card could not be displayed", 27)
			return
		var protected_np_voice: bool = reference.get("source") == "NP" and player._presentation.np_r10_voice_active()
		var voice: AudioStreamPlayer = player._presentation._audio.get("voice")
		if (is_instance_valid(voice) and voice.playing) or protected_np_voice:
			_finish("protected presentation exposed an active voice channel", 27)
			return
		# This particular card's native Auto uses wall time. Pause it through
		# the player's A binding and wait in recorded frames at full opacity.
		if not age_confirmed and player._ui.mode == "自动":
			_key(KEY_A, "hold_all_ages_card_for_recorded_read_time")
			if player._ui.mode == "自动":
				_finish("all-ages hold was not accepted", 27)
				return
		var overlay_phase := int(overlay.phase)
		if overlay_phase != age_phase_last:
			age_phase_last = overlay_phase
			_log("age_overlay_phase", {"reference": reference, "phase": overlay_phase})
			if overlay_phase == 2:
				age_hold_frame = _frame()
			elif overlay_phase > 2 and not age_confirmed:
				_finish("all-ages card faded before its full reading time", 27)
				return
		var hold_frames := maxi(100, ceili(FPS * float(player._ui.values.auto_delay)))
		if not age_confirmed and overlay_phase == 2 and age_hold_frame >= 0 and _frame() - age_hold_frame >= hold_frames:
			var resume: Dictionary = player._session._age_pending.get("resume", {})
			var expected: String = approved[number].get("resume_step", "")
			if resume.is_empty() or (not expected.is_empty() and resume.get("step") != expected):
				_finish("native all-ages resume does not match the plan", 27)
				return
			_log("age_confirm", {"reference": reference, "protected_voice_active": false,
					"planned_resume": expected, "native_resume": resume, "held_frames": _frame() - age_hold_frame})
			age_confirmed = true
			age_count[scene_id] = number + 1
			expected_age_safe_line = str(approved[number].get("first_safe_line", ""))
			_enter("acknowledge_all_ages_replacement")
		return
	if kind == "choice":
		var choice_id := str(reference.get("step", ""))
		var choice_visit := "%s/%s/%s" % [reference.get("scene"), reference.get("visit_id"), choice_id]
		if choice_key == choice_visit:
			if _frame() - last_story_input > 3 * FPS:
				_finish("selected choice did not transfer", 24)
			return
		if player._ui.reader.pending_choice():
			if _frame() - stage_frame >= ceili(FPS * player._ui.reader.delay()) and not player._chapter_voice_busy():
				stage_frame = _frame()
				_log("choice_prompt_page", {"reference": reference, "cursor": player._ui.reader.pages.cursor()})
				_enter("advance_fully_visible_choice_prompt")
			return
		if waiting_choice_frame < 0:
			waiting_choice_frame = _frame()
		if _frame() - waiting_choice_frame < 110 or player._chapter_voice_busy():
			return
		var choice_plan: Dictionary = job.get("choices", {})
		if not choice_plan.has(choice_id):
			_finish("unexpected choice without a source-authorized row", 24)
			return
		var option: Variant = choice_plan[choice_id]
		if option is Dictionary and (option.get("source", reference.source) != reference.source
				or option.get("scene", reference.scene) != reference.scene):
			_finish("choice appeared under a different source than the approved row", 24)
			return
		var row := int(option.get("row", -1) if option is Dictionary else option)
		var candidate: Control = player._choice_rows.get_node_or_null("Option%d" % (row + 1))
		if row < 0 or not _enabled(candidate):
			_finish("source-authorized choice row is not enabled", 24)
			return
		var option_id := str(candidate.get_meta("option_id", ""))
		if option is Dictionary and option.has("option_id") and option["option_id"] != option_id:
			_finish("enabled option does not match approved source identity", 24)
			return
		last_story_input = _frame()
		choice_key = choice_visit
		if not capture_active and choice_id == job.get("lead_choice", ""):
			alternate_lead = _frame()
			_arm_movie()
		_log("choice_confirm", {"reference": reference, "row": row, "option_id": option_id,
				"text_sha256": candidate.text.sha256_text()})
		_click(candidate, "select_" + choice_id + "_row_" + str(row))
		return
	if kind != "line":
		return
	var message: RichTextLabel = player._message
	var glyphs := message.get_total_character_count()
	if not message.is_visible_in_tree() or glyphs <= 0:
		return
	var pages: RefCounted = player._ui.reader.pages
	var cursor: int = pages.cursor()
	if cursor != page_cursor:
		var index: int = pages._readable.find(pages.page)
		var restored_lead: bool = page_index < 0 and entry["kind"] == "slot" and counted_lines == 1 and not capture_active
		if index < 0 or (not restored_lead and index != page_index + 1) or (page_index >= 0 and glyph_ready < 0):
			_finish("reader skipped an unrevealed page", 29)
			return
		page_cursor = cursor
		page_index = index
		page_count = pages.page_count()
		glyph_ready = -1
		stage_frame = _frame()
		_log("dialogue_page", {"reference": reference, "page": index + 1, "pages": page_count, "cursor": cursor})
	var chapter: Dictionary = player._chapter_line
	var native_auto: bool = reference.get("source") not in ["Prelude", "NP"] and not stop_at_line \
			and (chapter.is_empty() or chapter.get("auto_allowed", false))
	if not native_auto and player._ui.mode == "自动" and (chapter.is_empty() or player._chapter_text.phase != "before_glyph"):
		_key(KEY_A, "stop_auto_at_explicit_hold")
		if player._ui.mode == "自动":
			_finish("could not hold a protected or terminal page", 29)
			return
	if native_auto and player._ui.mode != "自动" and auto_attempt < 0 \
			and (chapter.is_empty() or player._chapter_text.phase != "before_glyph"):
		auto_attempt = _frame()
		_key(KEY_A, "enable_native_auto")
		var active: bool = player._ui.mode == "自动"
		if active:
			auto_edges += 1
		_log("native_auto", {"reference": reference, "active": active, "delay": player._ui.reader.delay()})
	var voice := _voice_track(reference)
	var own_voice: bool = is_instance_valid(voice) and voice.playing and voice.stream != null
	var np_voice: bool = reference.get("source") == "NP" and player._presentation.np_r10_voice_active()
	var busy: bool = own_voice or np_voice or player._chapter_voice_busy()
	if busy:
		if voice_last < 0:
			_log("voice_playing", {"reference": reference, "stream_seconds": voice.stream.get_length() if own_voice else null,
					"voice_path": voice.stream.resource_path if own_voice else "", "np_source_voice": np_voice})
		voice_last = _frame()
	if message.visible_characters >= 0 and message.visible_characters < glyphs:
		return
	if glyph_ready < 0:
		glyph_ready = _frame()
		pages_drawn += 1
		_log("dialogue_fully_visible", {"reference": reference, "glyphs": glyphs, "page": page_index + 1,
				"pages": page_count, "text_sha256": message.get_parsed_text().sha256_text()})
	if busy:
		return
	var last_page: bool = not pages.more() and page_index + 1 == page_count
	if last_page and last_line_identity != previous_ref:
		last_line_identity = previous_ref
		var scene_id := ":".join(PackedStringArray(scene_key))
		if capture_active:
			if not _match_step(scene_id, reference):
				var index: int = matched_line_counts[scene_id]
				var expected: Array = required_line_steps[scene_id]
				_log("unexpected_line_step", {"reference": reference, "scene": scene_id,
						"ordinal": index + 1, "expected": expected[index] if index < expected.size() else null})
				_finish("kept line differs from the ordered source plan", 31)
				return
			completed_lines[scene_id] = int(completed_lines.get(scene_id, 0)) + 1
			last_line_ref = reference
			last_completed_by_scene[scene_id] = reference.get("step")
		_log("line_complete", {"reference": reference, "last_voice_frame": voice_last,
				"fully_visible_frame": glyph_ready, "pages": page_count, "kept": capture_active})
		var checkpoint: Dictionary = job.get("checkpoint_at", {})
		if not checkpoint_written and not checkpoint.is_empty() and reference.get("source") == checkpoint.get("source") \
				and reference.get("scene") == checkpoint.get("scene") and reference.get("step") == checkpoint.get("step"):
			checkpoint_key = player._ui.system_hub.next_quick()
			var result: Dictionary = player.request_quick_storage("save")
			checkpoint_written = result.get("status") == "saved" and not checkpoint_key.is_empty() \
					and player._ui.system_hub.latest_quick() == checkpoint_key
			_log("legitimate_checkpoint", {"reference": reference, "saved": checkpoint_written, "key": checkpoint_key,
					"result": result.get("status")})
			if not checkpoint_written:
				_finish("approved continuous checkpoint could not be written", 26)
				return
	if player._ui.mode == "自动":
		return
	# Some controllers have a private voice player or prohibit Auto.
	if not chapter.is_empty() and player._chapter_text.phase != "wait":
		return
	if _frame() < glyph_ready + ceili(FPS * player._ui.reader.delay()) or _frame() < voice_last + 15 \
			or _frame() - last_story_input < 24:
		return
	if last_page and stop_at_line:
		_close_segment(_frame() + 1)
		ending_frame = _frame() + 1
		exit_ref = reference
		_log("boundary", {"reference": reference, "end_frame_exclusive": ending_frame})
		return
	manual_edges += 1
	last_story_input = _frame()
	_enter("advance_after_reading_and_voice")


func _handle_completion(reference: Dictionary) -> void:
	var panel: Control = player._completion
	if boundary["kind"] != "title" or not panel.is_visible_in_tree() or is_instance_valid(panel._film):
		_finish("no authorized story completion panel", 30)
		return
	var photo: Control = panel._photo
	var part: Control = photo if is_instance_valid(photo) else panel._page
	if not is_instance_valid(part) or not part.is_visible_in_tree():
		_finish("completion panel lacks its native photograph or summary", 30)
		return
	if part.get_instance_id() != completion_part:
		completion_part = part.get_instance_id()
		completion_frame = _frame()
		completion_frozen = -1
		_log("completion_display", {"reference": reference, "photo": is_instance_valid(photo),
				"stamp": panel._stamp, "terminal": panel._terminal})
	var delay := ceili(FPS * float(player._ui.values.auto_delay))
	if is_instance_valid(photo):
		if photo._error or not photo.has_node("Original"):
			_finish("missing original completion photograph", 30)
			return
		# The photo consumes the first key as a skip until frozen.
		if not photo.frozen or photo._released:
			return
		if completion_frozen < 0:
			completion_frozen = _frame()
			_log("completion_photo_ready", {"reference": reference, "key": photo._key})
		if _frame() - completion_frozen < delay or _frame() - completion_frame < 4 * FPS:
			return
		completion_photos += 1
		_enter("confirm_finished_story_photograph")
		return
	if completion_returned:
		if _frame() - last_story_input > 2 * FPS:
			_finish("completion page did not return to title", 30)
		return
	if _frame() - completion_frame < delay:
		return
	var candidates: Array[Button] = []
	for item: Node in part.find_children("*", "Button", true, false):
		if _enabled(item) and item.text in ["标题", "返回标题"]:
			candidates.append(item)
	if candidates.size() != 1 or completion_photos < 1:
		_finish("ambiguous completion return or missing photograph", 30)
		return
	last_story_input = _frame()
	completion_returned = true
	_log("completion_return", {"reference": reference, "photos": completion_photos, "button": candidates[0].text})
	_click(candidates[0], "story_completion_to_title")


func _chapter_card() -> void:
	if ended or not player._h12_chapter.visible:
		return
	var ref: Dictionary = player._reference(player._h12_chapter.pending)
	chapter_frame = _frame()
	chapter_id = player._node_id(ref)
	if capture_start.is_empty() or capture_start==[ref.get("source",""),ref.get("scene","")]:
		_arm_movie()
	_log("chapter_card", {"reference": ref, "automatic": player._h12_chapter._automatic})
	if capture_active and boundary["kind"] == "before_scene" and _matches(ref):
		if not str(boundary.get("step", "")).is_empty() and boundary["step"] != ref.get("step"):
			_finish("chapter card does not lead to the expected step", 28)
			return
		_close_segment(chapter_frame)
		ending_frame = chapter_frame
		exit_ref = ref
		_log("boundary", {"reference": ref, "end_frame_exclusive": ending_frame, "before_card": true})


func _audio(reference: Dictionary) -> void:
	var live := {}
	var presentation: Node = player._presentation
	for channel: String in presentation._audio:
		var stream: AudioStreamPlayer = presentation._audio[channel]
		if not is_instance_valid(stream) or not stream.playing or stream.stream == null:
			continue
		var path: String = presentation._audio_paths.get(channel, "")
		var uid := "%s/%s/%s/%s" % [channel, stream.get_instance_id(), stream.stream.get_instance_id(), stream.get_meta("start_frame", -1)]
		live[uid] = true
		if not open_tracks.has(uid):
			var record := {"channel": channel, "lane": str(stream.bus), "start": _frame(), "end": _frame() + 1,
				"step": reference.get("step", ""), "scene": reference.get("scene", ""), "path": path,
				"stream": stream.stream.resource_path, "stream_seconds": stream.stream.get_length(),
				"offset": stream.get_playback_position(), "volume_db": stream.volume_db}
			tracks.append(record)
			open_tracks[uid] = record
			_log("audio_start", record.duplicate())
		open_tracks[uid].end = _frame() + 1
	for uid: String in open_tracks.keys():
		if not live.has(uid):
			_log("audio_end", open_tracks[uid].duplicate())
			open_tracks.erase(uid)


func _prelude_handoff(receipt: Dictionary) -> void:
	if ended:
		return
	var required: Dictionary = job.get("required_prelude_handoff", {})
	if not required.is_empty() and receipt.get("from") == required.get("from") and receipt.get("to") == required.get("to"):
		for item: String in required:
			if receipt.get(item) != required[item]:
				_log("unexpected_prelude_handoff", {"observed": receipt, "expected": required})
				_finish("unmatched Preface source handoff", 28)
				return
		if prelude_cut >= 0:
			_finish("original Prelude chapter handoff was observed more than once", 28)
			return
		prelude_cut = _frame()
	_log("prelude_named_handoff", {"receipt": receipt, "is_approved_cut": prelude_cut == _frame()})


func _pick_prelude(picker: String, plan: Dictionary, reference: Dictionary) -> void:
	if reference.get("scene") != plan.get("scene") or reference.get("step") != plan.get("step"):
		_finish("Prelude picker does not match the approved original controller", 24)
		return
	var key := "%s/%s/%s" % [reference.get("visit_id"), reference.get("step"), picker]
	if key == choice_key:
		return
	var host: Node = player._prelude_opening
	var button: Node = host._service_panel.find_child(str(plan["button"]), true, false)
	if not _enabled(button):
		return
	if plan.has("source_row") and button.get_meta("prelude_source_row", -1) != plan["source_row"]:
		_finish("Prelude picker row has a different original identity", 24)
		return
	choice_key = key
	if plan.get("preserve_launch_lead", false):
		alternate_lead = _frame()
		_arm_movie()
		_log("chapter_request_lead", {"chapter_id": plan.get("chapter_id", "")})
	_log("prelude_picker_confirm", {"reference": reference, "phase": picker, "button": plan["button"]})
	_click(button, "prelude_picker_" + picker)


func _voice_track(reference: Dictionary) -> AudioStreamPlayer:
	if reference.get("source") == "Prelude" and is_instance_valid(player._prelude_opening):
		return player._prelude_opening._voice
	return player._presentation._audio.get("voice")


func _play_menu() -> void:
	if not player.all_ages_enabled():
		_finish("menu capture unexpectedly lost the all ages mode", 22)
		return
	var actions: Array = entry["actions"]
	var operation: Dictionary
	if menu_cursor < actions.size():
		operation = actions[menu_cursor]
		if _frame() - menu_frame < int(operation.get("wait_frames", 60)):
			return
		var kind: String = operation["kind"]
		if kind == "escape":
			_key(KEY_ESCAPE, "menu_escape")
		else:
			var control: Variant = player.get_node_or_null(operation["node"])
			if not control is Control or not control.is_visible_in_tree() or (kind == "click" and not _enabled(control)):
				return
			var point: Vector2 = control.get_global_rect().get_center()
			if kind == "hover":
				var movement := InputEventMouseMotion.new()
				movement.position = point
				movement.global_position = point
				movement.device = InputEvent.DEVICE_ID_EMULATION
				get_viewport().push_input(movement, true)
				_log("menu_hover", {"node": operation["node"], "position": [point.x, point.y]})
			else:
				_click(control, "menu_click_" + str(operation["node"]))
		menu_cursor += 1
		menu_frame = _frame()
	elif _frame() - menu_frame >= int(boundary.get("hold_frames", 120)):
		ending_frame = _frame()
		segments.append({"id": job["job_id"], "kind": "menu", "start_frame": start_frame,
				"end_frame_exclusive": ending_frame})
		_log("boundary", {"end_frame_exclusive": ending_frame, "menu_actions": menu_cursor})


func _matches(reference: Dictionary) -> bool:
	return reference.get("source") == boundary.get("source") and reference.get("scene") == boundary.get("scene")


func _close_segment(at: int) -> void:
	if segment_start >= 0 and at > segment_start:
		segments.append({"id": ":".join(PackedStringArray(scene_key)), "kind": "scene",
				"start_frame": segment_start, "end_frame_exclusive": at})
	segment_start = -1


func _state(state: Dictionary) -> void:
	if ended:
		return
	var reference: Dictionary = player._reference(state)
	var kind: String = state.get("kind", "")
	if ending_frame >= 0:
		return
	if started and boundary["kind"] == "menu" and kind == "prelude_service" \
			and state.get("prelude_phase", "") == boundary.get("phase", ""):
		_close_segment(_frame())
		ending_frame = _frame()
		exit_ref = reference
		_log("boundary", {"reference": reference, "end_frame_exclusive": ending_frame,
				"prelude_phase": state.get("prelude_phase")})
		return
	if kind == "title" and started and boundary["kind"] == "title":
		if job.get("completion_return", false) and (not completion_returned or not player._title.is_visible_in_tree()):
			_finish("completion ended without the expected title menu", 30)
			return
		_close_segment(_frame())
		ending_frame = _frame()
		exit_ref = reference
		_log("boundary", {"reference": reference, "end_frame_exclusive": ending_frame})
		return
	var pair: Array = [reference.get("source", ""), reference.get("scene", "")]
	var pair_id := ":".join(PackedStringArray(pair))
	var current_id := ":".join(PackedStringArray(scene_key))
	var inline_programs: Dictionary = job.get("inline_scenes", {})
	var inline_helper: bool = (capture_active and inline_programs.has(current_id)
			and pair_id in inline_programs[current_id])
	if not inline_helper and not str(pair[0]).is_empty() and not str(pair[1]).is_empty() and pair != scene_key:
		if capture_active and boundary["kind"] == "before_scene" and _matches(reference):
			if not str(boundary.get("step", "")).is_empty() and boundary["step"] != reference.get("step"):
				_log("unexpected_boundary_step", {"reference": reference, "expected": boundary["step"]})
				_finish("natural successor entered at an unexpected source action", 28)
				return
			var cut := _frame()
			if job.has("required_prelude_handoff"):
				if prelude_cut < 0:
					_finish("original Prelude chapter handoff was not observed", 28)
					return
				cut = prelude_cut
			_close_segment(cut)
			ending_frame = cut
			exit_ref = reference
			_log("boundary", {"reference": reference, "end_frame_exclusive": ending_frame})
			return
		var scene_start := chapter_frame if chapter_id == pair_id and chapter_frame >= 0 else _frame()
		chapter_id = ""
		chapter_frame = -1
		_close_segment(scene_start)
		started = true
		var first_kept := not capture_active and (capture_start.is_empty() or pair == capture_start)
		if first_kept:
			_arm_movie()
			if entry["kind"] == "title" and capture_start.is_empty():
				segments.append({"id": "title", "kind": "menu", "start_frame": title_frame,
						"end_frame_exclusive": _frame()})
				start_frame = title_frame
			else:
				start_frame = alternate_lead if alternate_lead >= 0 else scene_start
			capture_active = true
		scene_key = pair
		if not capture_active:
			var pre_roll_steps: Dictionary = job.get("expected_preroll_first_steps", {})
			if pre_roll_steps.has(pair_id) and pre_roll_steps[pair_id] != reference.get("step"):
				_log("unexpected_preroll_source", {"reference": reference, "expected": pre_roll_steps[pair_id]})
				_finish("preroll did not preserve the approved predecessor source context", 28)
				return
		if capture_active:
			var starts: Dictionary = job.get("expected_first_steps", {})
			var scene_id := ":".join(PackedStringArray(scene_key))
			if starts.has(scene_id) and starts[scene_id] != reference.get("step"):
				_log("unexpected_first_step", {"reference": reference, "expected": starts[scene_id]})
				_finish("capture entered the target through a different source context", 28)
				return
			var allowed: Array = job.get("expected_scenes", [])
			if not allowed.is_empty() and (entered.size() >= allowed.size() or pair != allowed[entered.size()]):
				_log("unexpected_scene", {"reference": reference, "expected_sequence": allowed})
				_finish("scenario departed from the approved source order", 28)
				return
			entered.append(pair)
			segment_start = start_frame if first_kept and alternate_lead >= 0 else scene_start
		_log("scene_boundary", {"reference": reference, "first_state_kind": kind, "kept": capture_active, "start_frame": scene_start})
	if kind in ["choice", "age_intermission"]:
		stage_frame = _frame()
		age_confirmed = false
		age_hold_frame = -1
		age_phase_last = -1
		waiting_choice_frame = -1

	var id := JSON.stringify([reference.get("source"), reference.get("scene"), reference.get("visit_id"),
			reference.get("epoch"), reference.get("step")])
	if kind == "line" and id != previous_ref:
		if not expected_age_safe_line.is_empty():
			if reference.get("step") != expected_age_safe_line:
				_finish("first line after the all-ages graphic differed from the approved source", 27)
				return
			_log("age_safe_line", {"reference": reference})
			expected_age_safe_line = ""
		previous_ref = id
		page_cursor = -1
		page_index = -1
		page_count = 0
		auto_attempt = -1
		stop_at_line = boundary["kind"] == "line" and _matches(reference) and reference.get("step") == boundary["step"]
		stage_frame = _frame()
		glyph_ready = -1
		voice_last = -1
		counted_lines += 1
		if capture_active:
			captured_lines += 1
		var voice := _voice_track(reference)
		_log("dialogue", {"reference": reference, "ordinal": counted_lines,
			"voice_active": is_instance_valid(voice) and voice.playing,
			"voice_path": player._presentation._audio_paths.get("voice", ""),
			"source_voice": state.get("voice", {})})
	elif kind in ["action", "choice", "age_intermission", "prelude_service"]:
		var action: Dictionary = state.get("action", {})
		var args: Dictionary = action.get("args", {})
		_log(kind, {"reference": reference, "command": action.get("command", ""),
				"service": args.get("service", ""), "inline": inline_helper})


func _receipt(receipt: Dictionary) -> void:
	var status: String = receipt.get("status", "")
	if ended:
		return
	if receipt.has("source_opening_pcs"):
		poem_receipt = status == "ended" and receipt.get("source_opening_input_breaks", []).is_empty()
		_log("opening_return", {"status": status, "cues": receipt.source_opening_pcs.size(),
				"input_breaks": receipt.get("source_opening_input_breaks", []).size()})
		if not poem_receipt:
			_finish("opening animation interrupted", 25)
			return
	if receipt.has("texture_submissions") or receipt.has("frame_submissions"):
		_log("movie_return", {"status": status, "submitted":receipt.get("capture_film",{}), "frames_submitted": receipt.get("texture_submissions", receipt.get("frame_submissions"))})
		if status not in ["ended", "natural"] or receipt.get("state", "ended") != "ended" \
				or not receipt.get("did_start", false) or not receipt.get("released", false):
			_finish("movie did not end naturally", 25)
			return
	if not active_credit.is_empty():
		var ref: Dictionary = player._reference(player.current_state())
		_log("native_credit_return", {"driver": active_credit, "reference": ref,
				"status": status, "did_start": receipt.get("did_start"),
				"released": receipt.get("released"), "cancel_input": receipt.get("cancel_input")})


func _observe_movie(reference: Dictionary) -> void:
	if not player._presentation.movie_active():
		if not movie_previous.is_empty():
			_log("movie_gone", {"movie_id": movie_previous, "reference": reference, "last_position": movie_live})
			movie_complete[movie_previous] = movie_live
			if not open_movie.is_empty():
				open_movie["end_frame_exclusive"] = _frame()
				open_movie["last_position"] = movie_live
				movies.append(open_movie)
				open_movie = {}
			movie_previous = ""
			if not _armed_once and Engine.get_write_movie_path().ends_with(".wfr") and ClassDB.class_exists(&"WinglessRaster"):
				ClassDB.class_call_static(&"WinglessRaster",&"arm_movie",false,false)
		return
	var movie: Node = player._presentation.get("_movie")
	if not is_instance_valid(movie):
		return
	var video: Variant = movie.get("_video")
	if not video is VideoStreamPlayer or not video.is_playing() or video.stream == null:
		if movie.get("_op_mode") and movie_previous.is_empty():
			movie_previous = "opening-animation"
			_log("movie_begin", {"movie_id": movie_previous, "reference": reference})
		var cues: Variant = movie.get("_op_pcs")
		if movie_previous == "opening-animation" and cues is Array and cues.size() > poem_cursor:
			poem_cursor = cues.size()
			_log("opening_poem_cue", {"index": poem_cursor, "source_pc": cues.back()})
		return
	var path: String = str(video.stream.get("file"))
	var identity := path.get_file()
	var op: bool = video.get_stream_length() > 65.0 or str(reference.get("scene", "")).to_lower().begins_with("op")
	if identity != movie_previous:
		if not movie_previous.is_empty():
			_log("movie_gone", {"movie_id": movie_previous, "reference": reference})
		movie_previous = identity
		movie_live = 0.0
		movie_sample = -1000
		if op:
			op_first = _frame()
		open_movie = {"id": identity, "kind": "movie", "start_frame": _frame(),
				"resource": path, "stream_seconds": video.get_stream_length()}
		_log("movie_begin", {"movie_id": identity, "reference": reference, "op": op, "first_draw":movie.get("_film_drawn"),
			"stream_seconds": video.get_stream_length(), "stream_position": video.stream_position, "resource": path})
	movie_live = video.stream_position
	if not _armed_once and movie_live>0 and video.get_stream_length()>65.0 and video.get_stream_length()-movie_live<=1.5 \
			and Engine.get_write_movie_path().ends_with(".wfr") and ClassDB.class_exists(&"WinglessRaster"):
		ClassDB.class_call_static(&"WinglessRaster",&"arm_movie",true)
	if _frame() - movie_sample >= FPS * 2:
		movie_sample = _frame()
		_log("movie_sample", {"movie_id": identity, "op": op, "position": video.stream_position,
			"frames_submitted": movie.get("_frame_submissions")})


func _observe_native_credit(reference: Dictionary) -> void:
	var presentation: Node = player._presentation
	var movie: Node = presentation.get("_movie")
	var ota: Variant = presentation.get("_ota_staff")
	var credits: Variant = presentation.get("_credits")
	var staff: Variant = presentation.get("_staff")
	var renderer: Variant
	var driver := ""
	var np: Variant = presentation.get("_np_r10")
	var np_music: AudioStreamPlayer
	if is_instance_valid(np):
		np_music = np.get("_credit_player")
	if player._np_credits_active() or (is_instance_valid(np_music) and np_music.playing):
		driver = "np-r10"
	elif is_instance_valid(ota) and ota.active():
		driver = "ota-native-staff"
		renderer = ota
	elif presentation.native_credits_active():
		if is_instance_valid(movie) and movie.get("_otr_sr05") != null:
			driver = "otr-sr05"
			renderer = movie
		elif is_instance_valid(credits) and credits.active():
			driver = "ot-layered-credits"
			renderer = credits
		elif is_instance_valid(staff) and staff.active():
			driver = "ot-native-staff"
			renderer = staff
		else:
			driver = "native-card-sequence"
			renderer = movie
	if active_credit != driver:
		if not active_credit.is_empty():
			var last: Dictionary = native_credit_observed.back()
			last["end_frame_exclusive"] = _frame()
			last["next"] = reference
			_log("native_credit_end", {"driver": active_credit, "reference": active_credit_reference,
					"next": reference, "released": true, "end_frame_exclusive": _frame()})
		active_credit = driver
		if not driver.is_empty():
			active_credit_reference = reference
			last_credit_frame = _frame() - 120
			native_credit_observed.append({"driver": driver, "reference": reference, "start_frame": _frame()})
			_log("native_credit_begin", native_credit_observed.back().duplicate(true))
	if not driver.is_empty() and _frame() - last_credit_frame >= 120:
		last_credit_frame = _frame()
		var music: AudioStreamPlayer
		var source_path := ""
		var use_id: Variant
		if driver == "np-r10":
			music = np_music
			if is_instance_valid(np):
				var roll: Dictionary = np.get("_credits")
				use_id = roll.get("music_use_id")
		elif driver == "ota-native-staff":
			music = presentation._audio.get("bgm")
			source_path = str(presentation._audio_paths.get("bgm", ""))
		elif is_instance_valid(renderer):
			music = renderer.get("_bgm")
		var playing := is_instance_valid(music) and music.stream != null and music.playing
		if source_path.is_empty() and playing:
			source_path = music.stream.resource_path
		_log("native_credit_sample", {"driver": driver, "reference": reference, "playing_bgm": playing,
				"bgm_seconds": music.get_playback_position() if playing else null,
				"bgm_resource": source_path, "music_original_use_id": use_id})


func _enabled(node: Variant) -> bool:
	return node is BaseButton and node.is_visible_in_tree() and not node.disabled


func _click(control: Control, label: String) -> void:
	_mouse(control.get_global_rect().get_center(), MOUSE_BUTTON_LEFT, label, control.get_viewport())


func _mouse(point: Vector2, button: int, label: String, view: Viewport = null) -> void:
	var destination := get_viewport() if view == null else view
	var movement := InputEventMouseMotion.new()
	movement.position = point
	movement.global_position = point
	destination.push_input(movement, true)
	_log("input", {"type": "mouse", "label": label, "button": button, "position": [point.x, point.y]})
	for pressed: bool in [true, false]:
		var click := InputEventMouseButton.new()
		click.position = point
		click.global_position = point
		click.button_index = button
		click.pressed = pressed
		destination.push_input(click, true)


func _enter(label: String) -> void:
	_key(KEY_ENTER, label)


func _key(code: Key, label: String) -> void:
	_log("input", {"type": "key", "key": code, "label": label})
	for pressed: bool in [true, false]:
		var key := InputEventKey.new()
		key.keycode = code
		key.physical_keycode = code
		key.pressed = pressed
		get_viewport().push_input(key, true)


func _finish(reason: String, code: int) -> void:
	if ended:
		return
	ended = true
	if code == 0 and not _all_steps_matched():
		reason = "ordered source plan ended with missing lines"
		code = 31
	if code == 0:
		var required_movie: String = job.get("required_movie", "")
		var movie_ok := required_movie.is_empty()
		for movie: Dictionary in movies:
			if movie.id == required_movie and movie.last_position >= movie.stream_seconds - 0.15:
				movie_ok = true
		var lines_ok := expected_age_safe_line.is_empty() and (not job.has("checkpoint_at") or checkpoint_written)
		var total_completed := 0
		for scene: String in completed_lines:
			total_completed += int(completed_lines[scene])
		if total_completed != captured_lines:
			lines_ok = false
		for identity: String in job.get("required_last_lines", {}):
			if job["required_last_lines"][identity] != last_completed_by_scene.get(identity):
				lines_ok = false
		for identity: String in job.get("age_replacements", {}):
			if int(age_count.get(identity, 0)) != job["age_replacements"][identity].size():
				lines_ok = false
		for identity: String in job.get("required_completed_lines", {}):
			if int(job["required_completed_lines"][identity]) != int(completed_lines.get(identity, 0)):
				lines_ok = false
		if not lines_ok or entered != job.get("expected_scenes", entered) or captured_lines < int(job.get("min_dialogue", 0)) \
				or poem_cursor != int(job.get("required_poem_cues", poem_cursor)) or not movie_ok:
			reason = "source scene, poem, movie or dialogue did not satisfy the approved plan"
			code = 25
	var result := {"reason": reason, "code": code, "op_first": op_first, "start_frame": start_frame,
			"accelerated":ClassDB.class_exists(&"WinglessRaster"),"decode":load("res://fast/art.gd")._stats.duplicate(),
			"end_frame_exclusive": ending_frame, "closed_frame": _frame(), "lines": counted_lines,
			"opening_poem_cues": poem_cursor, "movie_last_positions": movie_complete,
			"end_reference": exit_ref, "scenes": entered, "segments": segments, "movies": movies,
			"captured_lines": captured_lines, "completed_lines": completed_lines, "last_completed_line": last_line_ref,
			"checkpoint_written": checkpoint_written, "checkpoint_key": checkpoint_key, "last_completed_by_scene": last_completed_by_scene,
			"start": start_frame, "end": ending_frame, "fps": FPS, "tracks": tracks,
			"all_ages": is_instance_valid(player) and player.all_ages_enabled(), "age_checks": age_checks,
			"auto_edges": auto_edges, "manual_edges": manual_edges, "pages_drawn": pages_drawn,
			"opening_receipt_observed": poem_receipt, "completion_photos": completion_photos,
			"completion_returned": completion_returned,
			"age_replacements_confirmed": age_count, "native_credits_observed": native_credit_observed}
	if not required_line_steps.is_empty():
		result["matched_line_counts"] = matched_line_counts
		result["line_order_verified"] = code == 0 and _all_steps_matched()
	_log("finish", result)
	var terminal := FileAccess.open(output.path_join("terminal.json"), FileAccess.WRITE)
	terminal.store_string(JSON.stringify(result))
	terminal.close()
	get_tree().quit.call_deferred(code)


func _sample_original_raster() -> void:
	if ended or alternate_lead < 0:
		return
	var drawn := _frame() - 1
	var offset := drawn - alternate_lead
	if offset not in sample_offsets or sampled_offsets.has(offset):
		return
	var image: Image = get_viewport().get_texture().get_image()
	if image == null or image.is_empty():
		_log("raw_gpu_raster_unavailable", {"display_frame": drawn, "offset_from_chapter_lead": offset})
		return
	var filename := "gpu-%05d.png" % offset
	var path := output.path_join(filename)
	if image.save_png(path) == OK:
		sampled_offsets[offset] = true
		_log("raw_gpu_raster", {"file": filename, "display_frame": drawn, "offset_from_chapter_lead": offset,
				"width": image.get_width(), "height": image.get_height()})


func _frame() -> int:
	return Engine.get_frames_drawn()


func _log(kind: String, fields: Dictionary = {}) -> void:
	fields["event"] = kind
	fields["frame"] = _frame()
	fields["process_frame"] = Engine.get_process_frames()
	fields["time_us"] = Time.get_ticks_usec()
	report.store_line(JSON.stringify(fields))
	report.flush()


var _armed_once:=false

func _arm_movie() -> void:
	if _armed_once:return
	_armed_once=true
	if Engine.get_write_movie_path().ends_with(".wfr") and ClassDB.class_exists(&"WinglessRaster"):
		ClassDB.class_call_static(&"WinglessRaster",&"arm_movie")
		_log("movie_armed", {})
