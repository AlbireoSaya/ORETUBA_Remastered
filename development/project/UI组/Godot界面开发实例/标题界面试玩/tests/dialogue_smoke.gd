extends SceneTree

const DIALOGUE = preload("res://dialogue/dialogue.tscn")
const TITLE := "res://title.tscn"
const EVIDENCE := "res://test_evidence/dialogue-icons-r03"
const ICON_SHEET := "res://dialogue/assets/dialogue_icons_r02.png"
const REPLAY := Vector2(1094, 762)
const FAVORITE := Vector2(1190, 762)
const AUTO := Vector2(1094, 870)
const FAST := Vector2(1190, 870)
const STAGE := Vector2(640, 468)

var _failed := false
var _sounds: Array[String] = []
var _screenshot := ""
var _evidence := EVIDENCE


func _initialize() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--dialogue-evidence-dir="):
			_evidence = arg.trim_prefix("--dialogue-evidence-dir=")
	_run.call_deferred()


func _run() -> void:
	root.size = Vector2i(1280, 960)
	if OS.get_cmdline_user_args().has("--exercise-title"):
		await _from_title()
		return

	change_scene_to_packed(DIALOGUE)
	await scene_changed
	var demo := current_scene
	demo.sound_requested.connect(_receive_sound)
	demo.screenshot_saved.connect(_receive_screenshot)
	_check(demo.get_node("Hover").stream.resource_path == "res://assets/hover_soft.wav", "Soft hover sample is bound")
	_check(demo.get_node("Down").stream.resource_path == "res://assets/down.wav", "Original down sample is bound")
	_check(not demo.has_node("Click"), "Dialogue has no release feedback player")
	_check(demo.page_index == 0, "Direct launch opens the first page")
	_check_icon(demo, 0, Vector2(0, 0), "Replay loads revised normal icon")
	_check_icon(demo, 2, Vector2(0, 192), "Auto loads revised normal icon")
	for index in 3:
		var line: Label = demo.get_node("Line%d" % (index + 1))
		_check(not line.text.is_empty() and line.get_minimum_size().x <= line.size.x, "Complete line %d" % (index + 1))
	await _capture("normal")

	var hint := demo.get_node("Actions/NameHint") as ColorRect
	_move(REPLAY)
	_move(REPLAY + Vector2(3, 0))
	_check(_sounds == ["hover"], "Hover plays once despite motion within the cell")
	_check(hint.visible and hint.get_global_rect().end.y < 709.0, "Top tooltip opens above the grid")
	_check(hint.get_child(0).text == "重听", "Replay keeps its tooltip")
	_check_icon(demo, 0, Vector2(384, 0), "Replay loads revised hover icon")
	await _capture("hover")
	_button(REPLAY, true)
	_check(_sounds == ["hover", "down"], "A press plays down only")
	_check_icon(demo, 0, Vector2(768, 0), "Replay loads revised pressed icon")
	_check(hint.size == Vector2(76, 28) and hint.material.get_shader_parameter("pressed"), "Pressed tooltip darkens and contracts")
	await _capture("pressed")
	_move(Vector2(1030, REPLAY.y), MOUSE_BUTTON_MASK_LEFT)
	_button(Vector2(1030, REPLAY.y), false)
	_check(_sounds == ["hover", "down"] and not hint.visible and demo.page_index == 0, "Dragging away cancels sound and advancement")

	_click(REPLAY)
	_check(_sounds == ["hover", "down", "hover", "down"], "Valid release adds no feedback sound")
	_check(demo.get_node("Voice").playing, "Replay requests the actual sample WAV")
	_check(hint.size == Vector2(78, 30) and not hint.material.get_shader_parameter("pressed"), "Release restores hover tooltip")
	_button(REPLAY, false)
	_check(_sounds.size() == 4 and demo.page_index == 0, "An extra release is silent")
	var voice := demo.get_node("Voice") as AudioStreamPlayer
	voice.stop()
	voice.stream = null
	demo.page_index = 99
	_click(REPLAY)
	_check(not voice.playing and voice.stream == null, "Missing sample leaves the voice player idle")
	demo.page_index = 0

	_click(FAVORITE)
	_check(_atlas(demo, 1).atlas.resource_path.ends_with("star_selected.png"), "Favorite becomes solid")
	_check(hint.visible and not hint.material.get_shader_parameter("pressed"), "Favorite release leaves the tooltip in hover")
	_move(AUTO)
	_check(hint.get_global_rect().position.y > 923.0 and hint.get_global_rect().end.y < 960.0, "Bottom tooltip opens below the grid without clipping")
	_check(hint.get_child(0).text == "自动", "Auto keeps its tooltip")
	_check_icon(demo, 2, Vector2(384, 192), "Auto loads revised hover icon")
	_button(AUTO, true)
	_check_icon(demo, 2, Vector2(768, 192), "Auto loads revised pressed icon")
	_check(demo.reading_mode.is_empty(), "Auto press does not start the mode")
	_button(AUTO, false)
	_move(STAGE)
	_check(demo.reading_mode == "自动" and _atlas(demo, 2).region.position.x == 384, "Auto remains gold off hover")
	_check(demo.get_node("ReadingTimer").time_left > 3.0, "Auto schedules a slow advance")
	await _capture("selected-auto")
	_click(FAST)
	_move(STAGE)
	_check(demo.reading_mode == "快进" and _atlas(demo, 2).region.position.x == 0 and _atlas(demo, 3).region.position.x == 576, "Fast replaces auto and stays gold")
	await demo.get_node("ReadingTimer").timeout
	await process_frame
	_check(demo.page_index == 1, "Fast mode advances the sample pages")
	_click(FAST)
	_check(demo.reading_mode.is_empty() and demo.get_node("ReadingTimer").is_stopped(), "Second fast click stops advancement")

	var sidebar := demo.get_node("Sidebar") as Control
	_move(Vector2(1268, 760))
	await _wait_for_sidebar(sidebar)
	await _capture("sidebar")
	var log_row := Vector2(1164, 106)
	var outside := Vector2(1030, 106)
	var before_sidebar := _sounds.size()
	_move(log_row)
	_move(log_row + Vector2(2, 0))
	_check(_sounds.slice(before_sidebar) == ["hover"], "Sidebar pointer enter plays hover once")
	_button(log_row, true)
	_check(_sounds.slice(before_sidebar) == ["hover", "down"], "Sidebar press plays down once")
	_move(outside, MOUSE_BUTTON_MASK_LEFT)
	_button(outside, false)
	_check(_sounds.slice(before_sidebar) == ["hover", "down"] and not demo.get_node("SpeechLog").visible, "Sidebar drag-out release is silent and cancels")
	_click(log_row)
	_check(_sounds.slice(before_sidebar) == ["hover", "down", "hover", "down"], "Valid sidebar release adds no feedback sound")
	_check(demo.get_node("SpeechLog").visible and not sidebar.visible and demo.page_index == 1, "Sidebar log consumes its click and opens the log page")
	demo.get_node("SpeechLog").dismiss()
	_check(sidebar.visible, "Dismiss restores sidebar access")
	_click(STAGE)
	_check(demo.page_index == 2, "A visual-novel click advances outside button cells")
	_check(float(demo.get_node("InkGlass").material.get_shader_parameter("name_right")) > 220.0, "Longer name widens the ink edge")
	await _sidebar_click(176.0)
	var flow: Control = demo.get_node_or_null("SystemPanels/Flowchart")
	_check(flow != null and flow.is_open(), "Flow action opens the interactive workflow page")
	if flow != null:
		flow.cancel()
	# Live save, load and settings actions are exercised with isolated data in system_integration_smoke.gd.

	if OS.get_cmdline_user_args().has("--capture"):
		await _sidebar_click(316.0)
		await RenderingServer.frame_post_draw
		await process_frame
		var screenshot_panel := demo.get_node("ScreenshotPanel") as Control
		_check(screenshot_panel.visible and not sidebar.visible and _screenshot.is_empty(),
			"Screenshot opens its preview without writing a PNG")
		screenshot_panel.cancel()
	# Allow the audio driver to release the short button samples before shutdown.
	await create_timer(0.45).timeout
	if not _failed:
		print("PASS dialogue: revised replay and auto icons in three states, sustained gold auto, audio stages, canceled release, sidebar, flow and screenshot")
	quit(1 if _failed else 0)


func _from_title() -> void:
	change_scene_to_file(TITLE)
	await scene_changed
	_move(STAGE)
	_button(STAGE, true)
	await process_frame
	_check(current_scene.scene_file_path == TITLE, "Title press alone does not enter dialogue")
	_button(STAGE, false)
	await scene_changed
	_check(current_scene.scene_file_path == "res://dialogue/dialogue.tscn", "Title release opens the dialogue scene")
	_check(current_scene.page_index == 0, "Entry release does not advance the dialogue")
	_button(STAGE, false)
	_check(current_scene.page_index == 0, "Unpaired release in the new scene is ignored")
	_click(STAGE)
	_check(current_scene.page_index == 1, "A new click advances exactly once")
	if not _failed:
		print("PASS title entry: button activation reaches the first page without carrying its release into dialogue")
	quit(1 if _failed else 0)


func _atlas(demo: Node, index: int) -> AtlasTexture:
	return demo.get_node("Actions/Action%d/Icon" % index).texture


func _check_icon(demo: Node, index: int, origin: Vector2, term: String) -> void:
	var tile := _atlas(demo, index)
	_check(tile.atlas.resource_path == ICON_SHEET and tile.region == Rect2(origin, Vector2(192, 192)), term)


func _sidebar_click(y: float) -> void:
	_move(Vector2(1268, y))
	await _wait_for_sidebar(current_scene.get_node("Sidebar"))
	_click(Vector2(1164, y))


func _wait_for_sidebar(sidebar: Control) -> void:
	var rows := sidebar.get_node("Rows") as Control
	var deadline := Time.get_ticks_msec() + 900
	while rows.position.x != 0.0 and Time.get_ticks_msec() < deadline:
		await process_frame
	_check(rows.is_visible_in_tree() and rows.position.x == 0.0, "Sidebar completes entry before testing a settled click")


func _receive_sound(kind: String) -> void:
	_sounds.append(kind)


func _receive_screenshot(path: String) -> void:
	_screenshot = path


func _click(point: Vector2) -> void:
	_move(point)
	_button(point, true)
	var before_release := _sounds.size()
	_button(point, false)
	_check(_sounds.size() == before_release, "Release does not request a feedback sound")


func _move(point: Vector2, mask := 0) -> void:
	var event := InputEventMouseMotion.new()
	event.position = point
	event.global_position = point
	event.button_mask = mask
	root.push_input(event, true)


func _button(point: Vector2, pressed: bool) -> void:
	var event := InputEventMouseButton.new()
	event.position = point
	event.global_position = point
	event.button_index = MOUSE_BUTTON_LEFT
	event.pressed = pressed
	event.button_mask = MOUSE_BUTTON_MASK_LEFT if pressed else 0
	root.push_input(event, true)


func _capture(name: String) -> void:
	var args := OS.get_cmdline_user_args()
	if not args.has("--capture") and not (name == "normal" and args.has("--capture-normal")):
		return
	await RenderingServer.frame_post_draw
	await RenderingServer.frame_post_draw
	DirAccess.make_dir_recursive_absolute(_evidence)
	var result := root.get_texture().get_image().save_png(_evidence.path_join("%s.png" % name))
	_check(result == OK, "Capture %s" % name)


func _check(condition: bool, term: String) -> void:
	if not condition:
		_failed = true
		printerr("FAIL: " + term)
