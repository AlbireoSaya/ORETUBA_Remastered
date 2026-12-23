extends SceneTree
## Isolated Player test. Fixture archives are mounted before the game starts.

const GAME := "res://formal/player.tscn"
const PAGES := ["共通线", "渡来明日香线", "山科京线", "玉泉日和子线", "凤鸣线",
	"香田亚衣线", "羽田小鸠线", "林田美咲线", "前奏诗"]
const PRELUDE := ["p01_01a.sob", "p02_01a.sob", "p03_01a.sob",
	"02_01a.sob", "03_01a.sob", "p04_01a.sob"]
const ROOTS := {"asuka": ["OTA:11_1a", "NP:np-v101-bgi1539:data01100.arc:a01_a0"],
	"kyo": ["OTA:61_2a"], "hiyoko": ["OTA:12_1a"], "naru": ["OTA:13_1a"],
	"ai": [], "kobato": ["OTA:14_1a"], "misaki": ["OTA:21_1a"]}

var player
var nav
var results: Dictionary = {}
var case_name := ""
var output_path := ""


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	case_name = _argument("flow-case")
	output_path = _argument("flow-result")
	if case_name.is_empty() or not output_path.is_absolute_path():
		quit(2)
		return
	var allowed := OS.get_environment("SYS_UI_REVIEW_APPDATA").simplify_path().replace("\\", "/").trim_suffix("/") + "/"
	var actual := ProjectSettings.globalize_path("user://").simplify_path().replace("\\", "/")
	if allowed.length() <= 3 or not actual.to_lower().begins_with(allowed.to_lower()):
		_finish("user_directory_not_isolated")
		return
	results["user_directory"] = actual
	player = (load(GAME) as PackedScene).instantiate()
	var ready := [false]
	player.ready_to_play.connect(func() -> void: ready[0] = true)
	root.add_child(player)
	if not await _until(func() -> bool: return ready[0], 30000):
		_finish("title_initialization")
		return
	nav = player._navigation
	nav.entry_requested.connect(func(entry_id: String) -> void: results["accepted_entry_id"] = entry_id)
	nav._accept.pressed.connect(func() -> void: results["accept_button_pressed"] = true)
	nav._accept.gui_input.connect(_observe_accept_mouse)
	var normal := _normal_title()
	results["title_controls"] = normal
	if case_name in ["missing-directory", "valid-directory"]:
		var flow: Button = player.get_node_or_null("Title/Card/Actions/Flow")
		results["data_error"] = not player._available and player._title_status.text.contains("正式数据缺失")
		results["legacy_entries_absent"] = normal
		results["flow_disabled"] = flow != null and flow.disabled
		if case_name == "valid-directory":
			results["data_ready"] = player._available and player._title_status.text.is_empty()
			_finish("" if results["data_ready"] and normal and flow != null and not flow.disabled else "reference_data_not_ready")
			return
		_finish("" if results["data_error"] and normal and results["flow_disabled"] else "missing_directory_was_accepted")
		return
	if _argument("flow-fullscreen") == "yes" and not await _settings_fullscreen():
		_finish("settings_fullscreen_switch")
		return
	if not normal or not await _click(player.get_node("Title/Card/Actions/Flow")) or not nav.visible:
		_finish("normal_title_flow")
		return
	results["nine_pages"] = nav._history.pages.map(func(page: Dictionary) -> String: return page["label"])
	if results["nine_pages"] != PAGES:
		_finish("nine_pages")
		return
	if case_name == "prelude-matrix":
		results["matrix"] = []
		var first := _argument("flow-prelude-first")
		await _fresh_prelude(int(first) if first.is_valid_int() else 0)
	elif case_name.begins_with("prelude-"):
		await _fresh_prelude(int(case_name.trim_prefix("prelude-")))
	elif case_name in ["legacy-ota", "legacy-np"]:
		await _legacy_slot()
	elif case_name in ["asuka-ota", "asuka-np", "kyo", "hiyoko", "naru", "kobato", "misaki"]:
		await _earned_entry()
	else:
		_finish("unknown_case")


func _normal_title() -> bool:
	var actions: Node = player.get_node("Title/Card/Actions")
	var listed := []
	for product: Node in player.get_node("Title/Card/Products").get_children():
		if product.has_meta("product_id"):
			listed.append(product.get_meta("product_id"))
	results["normal_product_ids"] = listed
	return (actions.has_node("Load") and actions.has_node("Settings") and actions.has_node("Flow")
		and "main" in listed and not listed.any(func(id: String) -> bool:
			return id.begins_with("trial-") or id in ["after-story", "np-asuka"]))


func _settings_fullscreen() -> bool:
	var window: Window = player.get_window()
	var observation := {"mode_before": window.mode, "client_before": str(window.size)}
	results["fullscreen"] = observation
	if not await _click(player.get_node("Title/Card/Actions/Settings")):
		return false
	var picker: OptionButton = player._settings.get_node("Card/WindowMode")
	var full := picker.get_item_index(1)
	if full < 0 or not await _click(picker):
		return false
	var popup := picker.get_popup()
	observation["settings_menu_visible"] = popup.visible
	if not popup.visible:
		return false
	popup.set_focused_item(full)
	for down: bool in [true, false]:
		var enter := InputEventKey.new()
		enter.keycode = KEY_ENTER
		enter.physical_keycode = KEY_ENTER
		enter.pressed = down
		Input.parse_input_event(enter)
		Input.flush_buffered_events()
		await process_frame
	if not await _until(func() -> bool: return window.mode == Window.MODE_FULLSCREEN, 5000):
		return false
	await process_frame
	var native := DisplayServer.window_get_size(window.get_window_id())
	var display := DisplayServer.screen_get_size(window.current_screen)
	observation["mode"] = window.mode
	observation["client"] = [native.x, native.y]
	observation["monitor"] = [display.x, display.y]
	observation["logical_canvas"] = [window.content_scale_size.x, window.content_scale_size.y]
	observation["logical_to_native"] = str(window.get_final_transform())
	observation["setting_selected"] = picker.get_selected_id() == 1
	var saved := ConfigFile.new()
	observation["setting_saved"] = saved.load("user://settings.cfg") == OK \
		and saved.get_value("display", "fullscreen", false) == true
	return native == display and observation["setting_selected"] and observation["setting_saved"] \
		and await _click(player._settings.get_node("Card/Close")) and not player._settings.visible


func _fresh_prelude(row: int) -> void:
	if row < 0 or row >= PRELUDE.size() or nav.history_size() != 0:
		_finish("fresh_start")
		return
	results["requested_chapter_row"] = row
	for page: String in ROOTS:
		for node: String in ROOTS[page]:
			if _slot(page, node).has("entry_id"):
				_finish("premature_after_story")
				return
	if not await _select_page("prelude"):
		_finish("prelude_page")
		return
	for scene: String in PRELUDE:
		var offer := _slot("prelude", "Prelude:" + scene)
		if not offer.has("entry_id"):
			_finish("initial_prelude_entries")
			return
	var node_id: String = "Prelude:" + PRELUDE[row]
	var offer := _slot("prelude", node_id)
	if offer.get("preview_read") != false or offer.get("can_jump") == true:
		_finish("fresh_prelude_granted_read")
		return
	for key: String in ["accepted_entry_id", "accept_button_pressed", "accept_control_mouse", "keyboard_confirmed", "mouse_confirmed"]:
		results.erase(key)
	if not await _aim(offer):
		_finish("prelude_hover")
		return
	var miniature = nav._preview
	if not miniature.visible or not miniature._locked.visible or miniature._scene.visible \
			or miniature._dialogue.visible or miniature._stage != null:
		_finish("unread_image_or_text")
		return
	var before: Dictionary = nav._graph.camera()
	if not await _graph_click(offer) or not nav.has_confirmation() or not await _click(nav._cancel) \
			or nav.has_confirmation() or nav._graph.camera() != before or player._playing:
		_finish("cancel_moved_or_started")
		return
	results["cancel_kept_camera"] = true
	_checkpoint("front_page_cancel_and_camera")
	if not await _graph_click(offer):
		_finish("show_confirmation")
		return
	results["requested_entry_before_accept"] = nav._pending_entry
	if not await _click(nav._accept):
		_finish("confirm_entry")
		return
	results["mouse_confirmed"] = results.get("accept_button_pressed") == true
	if not results["mouse_confirmed"] and nav.has_confirmation():
		var focused: Control = nav.get_viewport().gui_get_focus_owner()
		if focused != nav._accept:
			await _press_key(KEY_LEFT)
		focused = nav.get_viewport().gui_get_focus_owner()
		if focused == nav._accept:
			await _press_key(KEY_ENTER)
		results["keyboard_confirmed"] = results.get("accept_button_pressed") == true
	_checkpoint("confirmed_start")
	if not player._playing:
		_finish("controller_did_not_accept_entry")
		return
	if not await _until(func() -> bool:
			var state: Dictionary = player.current_state()
			return state.get("kind") == "blocked" or (
				state.get("kind") == "line" and state.get("source") == "Prelude"), 55000):
		_finish("prelude_first_source_line")
		return
	var reached: Dictionary = player.current_state()
	if reached.get("kind") == "blocked":
		_finish("prelude_native_block")
		return
	_checkpoint("first_source_line")
	results["first_line_reference"] = reached.get("reference")
	var entries: Array = player._prelude_opening.evidence().get("trace", [])
	results["prelude_original_call"] = entries.any(func(event: Dictionary) -> bool:
		return (event.get("kind") == "call" and event.get("scene") == "main.sob" and event.get("pc") == 2476
			and event.get("details", {}).get("child") == PRELUDE[row]))
	if reached.get("scene") != PRELUDE[row] or not results["prelude_original_call"]:
		_finish("wrong_native_entry")
		return
	# Entering/rendering a first page has not run the original wait's read branch.
	if _slot("prelude", node_id).get("preview_read") == true:
		_finish("arrival_counted_as_read")
		return
	if not await _accept_current_read() or not await _until(func() -> bool:
			return _slot("prelude", node_id).get("preview_read") == true, 25000):
		_finish("actual_read_not_published")
		return
	results["read_only_after_confirm"] = true
	_checkpoint("first_source_read")
	var matrix := case_name == "prelude-matrix"
	if DisplayServer.get_name() != "headless" and (not matrix or row == 3) \
			and not await _held_prelude_picture(node_id, reached["reference"]):
		_finish("read_prelude_picture_or_silence")
		return
	if matrix:
		var read_after: Dictionary = player.current_state().get("reference", {})
		var recap := {"chapter_row": row, "first": reached["reference"], "next": read_after,
			"mouse_confirmed": results["mouse_confirmed"], "keyboard_confirmed": results.get("keyboard_confirmed", false),
			"main_h0": results["prelude_original_call"]}
		if row == 3 and DisplayServer.get_name() != "headless":
			if not results.get("preview", {}).get("non_uniform", false):
				_finish("prelude_map_picture_uniform")
				return
			recap["picture"] = results["preview"]
		if not await _return_to_nine_page():
			_finish("prelude_return_to_flow")
			return
		recap["original_return"] = results["chapter_return"]["original"]
		results["matrix"].append(recap)
		if row + 1 < PRELUDE.size():
			await _fresh_prelude(row + 1)
			return
		var hardware_ready: bool = results["matrix"].all(func(record: Dictionary) -> bool: return record["mouse_confirmed"])
		_finish("" if hardware_ready else "mouse_confirmation_unproved")
		return
	var mouse_ok := true
	if nav.visible:
		mouse_ok = await _exercise_mouse(_slot("prelude", node_id))
	_finish("zoom_or_vertical_scroll" if not mouse_ok else "" if results["mouse_confirmed"] else "mouse_confirmation_unproved")


func _return_to_nine_page() -> bool:
	var observation := {}
	results["chapter_return"] = observation
	if nav.visible and not await _click(nav._flow_screen.get_node("ReturnButton")):
		observation["stopped_at"] = "navigation_close"
		return false
	observation["after_close"] = {"nav": nav.visible, "overlay": player._overlay != null}
	if not await _until(func() -> bool:
			return player.current_state().get("kind") == "line" and player._message.visible_characters < 0, 15000):
		observation["stopped_at"] = "next_page_reveal"
		observation["visible_characters"] = player._message.visible_characters
		return false
	var title: Button = player.get_node("Story/Toolbar/Title")
	observation["toolbar"] = {"visible": title.is_visible_in_tree(), "disabled": title.disabled}
	var title_pressed := [false]
	title.pressed.connect(func() -> void: title_pressed[0] = true, CONNECT_ONE_SHOT)
	if not await _click(title):
		observation["stopped_at"] = "toolbar_title"
		return false
	var modal: Window = player._confirm
	observation["toolbar_mouse_pressed"] = title_pressed[0]
	var toolbar_hover := title.get_viewport().gui_get_hovered_control()
	observation["toolbar_hover"] = str(toolbar_hover.get_path()) if toolbar_hover != null else ""
	if not modal.visible:
		title.grab_focus()
		await _press_key(KEY_ENTER)
	observation["toolbar_pressed"] = title_pressed[0]
	observation["offered"] = modal.visible
	if not modal.visible:
		return false
	var confirmed := [false]
	modal.confirmed.connect(func() -> void: confirmed[0] = true, CONNECT_ONE_SHOT)
	var yes: Button = player._confirm.get_ok_button()
	var center := yes.get_global_transform_with_canvas() * (yes.size * 0.5)
	var viewport := yes.get_viewport()
	var move := InputEventMouseMotion.new()
	move.position = center
	move.global_position = center
	viewport.push_input(move, true)
	await process_frame
	var hover := viewport.gui_get_hovered_control()
	observation["modal_hover"] = str(hover.get_path()) if hover != null else ""
	for down: bool in [true, false]:
		var button := InputEventMouseButton.new()
		button.position = center
		button.global_position = center
		button.button_index = MOUSE_BUTTON_LEFT
		button.pressed = down
		viewport.push_input(button, true)
	await process_frame
	observation["mouse_confirmed"] = confirmed[0]
	if modal.visible and not confirmed[0]:
		yes.grab_focus()
		for down: bool in [true, false]:
			var enter := InputEventKey.new()
			enter.keycode = KEY_ENTER
			enter.physical_keycode = KEY_ENTER
			enter.pressed = down
			viewport.push_input(enter, true)
		await process_frame
	observation["confirmed"] = confirmed[0]
	if not confirmed[0]:
		return false
	var returned := await _until(func() -> bool:
		return not player._playing and nav.visible and nav._flow_screen.active_page_id() == "prelude", 15000)
	var native: Dictionary = player._prelude_opening.evidence()
	var original := {}
	for event: Dictionary in native["trace"]:
		if event["kind"] == "product_chapter_return":
			original["ret"] = {"scene": event["scene"], "pc": event["pc"], "details": event["details"]}
		elif event["kind"] == "product_chapter_owner_released" and event["pc"] == 2500:
			original["released_surfaces"] = event["details"]["two_actual_surfaces"]
	observation["original"] = original
	return returned and original.get("ret", {}).get("scene") == PRELUDE[int(results["requested_chapter_row"])] \
		and original["ret"]["details"]["resume_pc"] == 2492 and original["ret"]["details"]["after_cleanup_pc"] == 2500 \
		and original.get("released_surfaces") == 2


func _held_prelude_picture(node_id: String, original: Dictionary) -> bool:
	var frames: Array = nav._history.preview_frames(node_id)
	if frames.is_empty() or frames[0].get("reference") != original or not frames[0].has("picture"):
		return false
	if not await _until(func() -> bool:
		return player.current_state().get("kind") == "line" and player.current_state().get("reference") != original, 30000):
		return false
	var active: Dictionary = player.current_state()
	var record: Dictionary = frames[0]["picture"]
	if record.get("reference") != original or not await _click(player.get_node("Story/Toolbar/Flow")) \
			or not await _select_page("prelude") or not await _aim(_slot("prelude", node_id)):
		return false
	var picture: TextureRect = nav._preview._held_prelude_picture
	var quiet: bool = nav._preview._stage == null
	var same_reference: bool = player.current_state().get("reference") == active.get("reference")
	var visible: bool = picture.visible and picture.texture != null
	var paired: bool = visible and picture.texture.get_size() == Vector2(192, 144) \
		and nav._preview._message.text == frames[0]["text"] and same_reference and quiet
	var non_uniform := false
	if visible:
		var pixels := picture.texture.get_image()
		if pixels != null and not pixels.is_empty():
			var center := pixels.get_pixel(96, 72)
			for sample: Vector2i in [Vector2i(12, 12), Vector2i(176, 18), Vector2i(24, 120), Vector2i(166, 118)]:
				non_uniform = non_uniform or pixels.get_pixelv(sample) != center
	await _mouse_move(nav._flow_screen.get_node("ReturnButton").get_global_transform_with_canvas() * (nav._flow_screen.get_node("ReturnButton").size * 0.5))
	var left: bool = not nav._preview.visible and picture.texture == null
	results["preview"] = {"same_source_reference": same_reference, "image_sha256": record.get("image_sha256"),
		"source_display_pc": record.get("display_pc"), "original_picture_record": record.get("record_sha256"),
		"muted_stage_only": quiet, "actual_texture": visible, "non_uniform": non_uniform,
		"left_released": left, "record_bytes": record["image"].size()}
	return paired and left


func _exercise_mouse(offer: Dictionary) -> bool:
	if not await _aim(offer):
		return false
	var graph = nav._graph
	var where: Vector2 = graph.get_global_transform_with_canvas() * graph.slot_rect(offer["slot_id"]).get_center()
	var before: Dictionary = graph.camera()
	var wheel := InputEventMouseButton.new()
	wheel.position = _native_point(where)
	wheel.global_position = wheel.position
	wheel.ctrl_pressed = true
	wheel.button_index = MOUSE_BUTTON_WHEEL_UP
	wheel.pressed = true
	root.push_input(wheel)
	await process_frame
	var zoomed: Dictionary = graph.camera()
	if zoomed.get("zoom") <= before.get("zoom"):
		return false
	var bar: VScrollBar = nav._flow_screen.get_node("GraphVerticalScroll")
	var track := bar.get_global_rect()
	var range_span := bar.max_value - bar.min_value
	results["slider_values"] = {"min": bar.min_value, "max": bar.max_value, "before": bar.value,
		"page": bar.page, "track": [track.position.x, track.position.y, track.size.x, track.size.y]}
	if range_span <= bar.page:
		return false
	var thumb_y := track.position.y + (bar.value - bar.min_value + bar.page * 0.5) / range_span * track.size.y
	var thumb := Vector2(track.get_center().x, thumb_y)
	var drag_y := track.position.y + 17.0 if bar.value > (range_span - bar.page) * 0.5 else track.end.y - 17.0
	await _mouse_move(thumb)
	var value_before := bar.value
	await _mouse_button(thumb, true)
	var target := Vector2(thumb.x, drag_y)
	await _mouse_move(target, MOUSE_BUTTON_MASK_LEFT)
	await _mouse_button(target, false)
	results["mouse_zoom"] = [before["zoom"], zoomed["zoom"]]
	results["slider_values"]["after"] = bar.value
	results["slider_values"]["grab"] = [thumb.x, thumb.y]
	results["slider_values"]["destination"] = [target.x, target.y]
	results["slider_moved_camera"] = graph.camera().get("origin") != zoomed.get("origin")
	var current: Dictionary = graph.camera()
	var origin: Vector2 = current["origin"]
	return results["slider_moved_camera"] and not is_equal_approx(value_before, bar.value) and is_equal_approx(origin.y, -bar.value)


func _earned_entry() -> void:
	var page := "asuka" if case_name.begins_with("asuka-") else case_name
	var expected: Array = ROOTS[page]
	if not await _select_page(page):
		_finish("earned_page")
		return
	for node: String in expected:
		if not _slot(page, node).has("entry_id"):
			_finish("legitimate_completed_route_unavailable")
			return
	for candidate: String in _argument("flow-locked").split(",", false):
		if candidate not in ROOTS:
			_finish("bad_case_parameters")
			return
		for node: String in ROOTS[candidate]:
			if _slot(candidate, node).has("entry_id"):
				_finish("other_branch_unlocked")
				return
	var target: String = expected[1] if case_name == "asuka-np" else expected[0]
	var offer := _slot(page, target)
	if not await _graph_click(offer) or not await _click(nav._accept):
		_finish("earned_route_not_clickable")
		return
	var source := target.get_slice(":", 0)
	if not await _until(func() -> bool:
			var state: Dictionary = player.current_state()
			return state.get("kind") == "line" and state.get("source") == source, 120000):
		_finish("earned_first_source_line")
		return
	var first: Dictionary = player.current_state()
	results["first_line_reference"] = first.get("reference")
	results["source_route"] = offer["entry_id"]
	_finish("" if str(first.get("scene")) == target.substr(source.length() + 1) else "wrong_earned_route")


func _legacy_slot() -> void:
	var page := "asuka"
	for node: String in ROOTS[page]:
		if _slot(page, node).has("entry_id"):
			_finish("legacy_trial_manufactured_new_clear")
			return
	if not await _click(nav._flow_screen.get_node("ReturnButton")) or not await _click(player.get_node("Title/Card/Actions/Load")):
		_finish("normal_legacy_load_menu")
		return
	var slot := _argument("flow-slot")
	if slot.is_empty():
		slot = "1"
	if not await _click(player.get_node("Slots/Card/Rows/Slot" + slot)):
		_finish("legacy_read_button")
		return
	var source := "OTA" if case_name == "legacy-ota" else "NP"
	if not await _until(func() -> bool:
			return player.current_state().get("kind") == "line" and player.current_state().get("source") == source, 45000):
		_finish("legacy_unchanged_original_position")
		return
	var loaded: Dictionary = player.current_state()
	var reference: Dictionary = loaded["reference"]
	var given: String = _argument("flow-step")
	if not given.is_empty() and reference.get("step") != given:
		_finish("legacy_wrong_step")
		return
	results["legacy_restore_reference"] = reference
	_checkpoint("legacy_slot_loaded")
	if not await _click(player.get_node("Story/Toolbar/Flow")) or not await _select_page(page):
		_finish("legacy_flow_after_cold_load")
		return
	for node: String in ROOTS[page]:
		if _slot(page, node).has("entry_id"):
			_finish("legacy_archive_unlocked_other_work")
			return
	var id: String = reference["source"] + ":" + reference["scene"]
	var recalled := _slot(page, id)
	if not await _select_page("common") or not await _click(nav._flow_screen.get_node("LocateCurrentButton")) \
			or nav._flow_screen.active_page_id() != page:
		_finish("legacy_locate_current")
		return
	if not await _aim(recalled):
		_finish("legacy_preview_unreachable")
		return
	var preview: Control = nav._preview
	var frames: Array = nav._history.preview_frames(id)
	var active_preview := bool(preview.visible and not preview._locked.visible and not frames.is_empty())
	var actual_text: bool = not frames.is_empty() and preview._message.text == frames[0].get("text")
	var muted: bool = preview._stage == null or bool(preview._stage._muted)
	var return_button: Control = nav._flow_screen.get_node("ReturnButton")
	await _mouse_move(return_button.get_global_rect().get_center())
	var released: bool = not preview.visible and preview._stage == null and preview._held_prelude_picture.texture == null
	results["legacy_preview"] = {"visible": active_preview, "actual_text": actual_text, "muted": muted,
		"released": released, "player_reference_unchanged": player.current_state().get("reference") == reference}
	if not results["legacy_preview"].values().all(func(value: bool) -> bool: return value):
		_finish("legacy_preview_state_or_release")
		return
	var camera: Dictionary = nav._graph.camera()
	if not await _graph_click(recalled) or not await _click(nav._cancel) \
			or nav.has_confirmation() or player.current_state().get("reference") != reference:
		_finish("legacy_cancel_changed_story")
		return
	results["legacy_cancel_camera_kept"] = camera == nav._graph.camera()
	if not results["legacy_cancel_camera_kept"]:
		_finish("legacy_cancel_moved_camera")
		return
	if not recalled.get("can_jump", false) or not recalled.get("preview_read", false) \
			or not await _graph_click(recalled) or not await _click(nav._accept):
		_finish("legacy_historical_bookmark")
		return
	if not await _until(func() -> bool: return not nav.visible and player.current_state().get("scene") == reference["scene"], 45000):
		_finish("legacy_historical_not_restored")
		return
	results["legacy_historical_reference"] = player.current_state().get("reference")
	_checkpoint("legacy_chapter_bookmark_committed")
	if not await _until(func() -> bool:
		var state: Dictionary = player.current_state()
		return state.get("kind") == "blocked" or (
			state.get("kind") == "line" and state.get("scene") == reference["scene"]), 25000) \
		or player.current_state().get("kind") != "line":
		_finish("legacy_original_chapter_entry_did_not_reach_line")
		return
	results["legacy_chapter_first_line_reference"] = player.current_state().get("reference")
	_checkpoint("legacy_chapter_first_line")
	if not await _legacy_log(id):
		_finish("legacy_read_line_jump")
		return
	_finish("")


func _legacy_log(node_id: String) -> bool:
	if not await _click(player.get_node("Story/Toolbar/Log")):
		return false
	if not nav.visible or nav._mode != "log":
		return false
	var chosen := -1
	var line: Dictionary = {}
	for index in range(nav.history_size() - 1, -1, -1):
		var record: Dictionary = nav._history.log_entry(index)
		if record.get("node_id") == node_id:
			chosen = index
			line = record
			break
	if chosen < 0:
		return false
	var target_page := chosen / 32
	while nav._log_page > target_page:
		if not await _click(nav._older):
			return false
	var row: Control = nav._rows.get_node_or_null("Line%d/Jump" % chosen)
	if row == null:
		return false
	nav._scroll.ensure_control_visible(row)
	await process_frame
	if not await _click(row) or not nav.has_confirmation() or not await _click(nav._accept):
		return false
	var key: Variant = JSON.parse_string(line["id"])
	if not key is Array or key.size() != 4 or not await _until(func() -> bool:
		return not nav.visible and player.current_state().get("reference", {}).get("step") == key[3], 35000):
		return false
	results["legacy_line_reference"] = player.current_state().get("reference")
	return true


func _accept_current_read() -> bool:
	var next: Control = player._next
	if not await _until(func() -> bool: return player._message.visible_characters < 0, 20000):
		if not await _click(next):
			return false
	return await _click(next)


func _slot(page: String, node_id: String) -> Dictionary:
	for slot: Dictionary in nav.project_view(page).get("placements", []):
		if slot.get("node_id") == node_id:
			return slot
	return {}


func _select_page(id: String) -> bool:
	var hit: bool = await _click(nav._flow_screen.get_node_or_null("Routes/Route_" + id)) and nav._flow_screen.active_page_id() == id
	if results.has("fullscreen"):
		var hovered: Control = player.get_viewport().gui_get_hovered_control()
		results["fullscreen"]["page_selected"] = nav._flow_screen.active_page_id()
		results["fullscreen"]["page_hovered"] = str(hovered.get_path()) if hovered != null else ""
	return hit


func _aim(slot: Dictionary) -> bool:
	var graph = nav._graph
	if slot.is_empty() or nav._flow_screen.active_page_id().is_empty():
		return false
	graph.focus_node(slot["node_id"])
	await process_frame
	var point: Vector2 = graph.get_global_transform_with_canvas() * graph.slot_rect(slot["slot_id"]).get_center()
	await _mouse_move(point)
	return point.is_finite()


func _graph_click(slot: Dictionary) -> bool:
	if not await _aim(slot):
		return false
	var graph = nav._graph
	var point: Vector2 = graph.get_global_transform_with_canvas() * graph.slot_rect(slot["slot_id"]).get_center()
	await _mouse_click(point)
	return nav.has_confirmation()


func _click(control: Control) -> bool:
	if not is_instance_valid(control) or not control.is_visible_in_tree() or control.get("disabled") == true:
		return false
	var center := control.get_global_transform_with_canvas() * (control.size * 0.5)
	await _mouse_move(center)
	if control == nav._accept:
		var hovered: Control = control.get_viewport().gui_get_hovered_control()
		var focused: Control = control.get_viewport().gui_get_focus_owner()
		var absolute := control.get_global_rect().get_center()
		results["accept_mouse_geometry"] = {"center_canvas": [center.x, center.y],
			"center_control_global": [absolute.x, absolute.y], "hover": str(hovered.get_path()) if hovered != null else "",
			"focus": str(focused.get_path()) if focused != null else ""}
		if _argument("flow-mouse") == "cross-frame":
			await _mouse_button(center, true)
			await _mouse_move(center, MOUSE_BUTTON_MASK_LEFT)
			await _mouse_button(center, false)
			return true
	await _mouse_click(center)
	return true


func _observe_accept_mouse(event: InputEvent) -> void:
	if not event is InputEventMouseButton or event.button_index != MOUSE_BUTTON_LEFT:
		return
	var observed: Array = results.get_or_add("accept_control_mouse", [])
	observed.append({"pressed": event.pressed, "x": event.position.x, "y": event.position.y})


func _press_key(key: Key) -> void:
	for down: bool in [true, false]:
		var event := InputEventKey.new()
		event.keycode = key
		event.physical_keycode = key
		event.pressed = down
		root.push_input(event)
		await process_frame


func _mouse_click(point: Vector2) -> void:
	for down: bool in [true, false]:
		_push_mouse_button(point, down)
	await process_frame


func _mouse_button(point: Vector2, down: bool) -> void:
	_push_mouse_button(point, down)
	await process_frame


func _push_mouse_button(point: Vector2, down: bool) -> void:
	var click := InputEventMouseButton.new()
	point = _native_point(point)
	click.position = point
	click.global_position = point
	click.button_index = MOUSE_BUTTON_LEFT
	click.pressed = down
	root.push_input(click)


func _mouse_move(point: Vector2, mask := 0) -> void:
	var motion := InputEventMouseMotion.new()
	point = _native_point(point)
	motion.position = point
	motion.global_position = point
	motion.button_mask = mask
	root.push_input(motion)
	await process_frame


func _native_point(canvas_point: Vector2) -> Vector2:
	var window: Window = player.get_window()
	return window.get_final_transform() * canvas_point if window.mode == Window.MODE_FULLSCREEN else canvas_point


func _until(ready: Callable, time_ms: int) -> bool:
	var deadline := Time.get_ticks_msec() + time_ms
	while Time.get_ticks_msec() < deadline:
		if ready.call():
			return true
		await process_frame
	return false


func _argument(key: String) -> String:
	var prefix := "--%s=" % key
	for arg: String in OS.get_cmdline_user_args():
		if arg.begins_with(prefix):
			return arg.trim_prefix(prefix)
	return ""


func _checkpoint(phase: String) -> void:
	var path := output_path.get_basename() + ".trace.jsonl"
	var writer := FileAccess.open(path, FileAccess.READ_WRITE if FileAccess.file_exists(path) else FileAccess.WRITE)
	if writer == null:
		return
	writer.seek_end()
	var state: Dictionary = player.current_state()
	writer.store_line(JSON.stringify({"phase": phase, "time_ms": Time.get_ticks_msec(), "kind": state.get("kind"),
		"source": state.get("source"), "scene": state.get("scene"), "step": state.get("step"),
		"playing": player._playing, "navigation": nav.visible, "confirm": nav.has_confirmation(),
		"notice": nav._notice.text}))
	writer.close()


func _finish(failure: String) -> void:
	results["case"] = case_name
	results["failure"] = failure
	var state: Dictionary = player.current_state()
	results["last_kind"] = state.get("kind")
	results["last_reason"] = state.get("reason", state.get("message"))
	results["last_scene"] = state.get("scene")
	results["last_source"] = state.get("source")
	results["last_step"] = state.get("step")
	results["prelude_preflight"] = state.get("prelude_preflight")
	if is_instance_valid(player):
		results["playing"] = player._playing
		results["overlay"] = str(player._overlay.name) if is_instance_valid(player._overlay) else ""
	if is_instance_valid(player) and player._prelude_opening != null:
		var diagnostics: Dictionary = player._prelude_opening.evidence()
		var sequence: Array = diagnostics.get("trace", [])
		results["prelude_tail"] = sequence.slice(maxi(0, sequence.size() - 14))
		results["prelude_cursor"] = diagnostics.get("cursor")
	results["last_reference"] = player.current_state().get("reference")
	results["renderer"] = DisplayServer.get_name()
	var out := FileAccess.open(output_path, FileAccess.WRITE)
	if out == null:
		quit(2)
		return
	out.store_string(JSON.stringify(results, "  "))
	out.close()
	quit(0 if failure.is_empty() else 2)
