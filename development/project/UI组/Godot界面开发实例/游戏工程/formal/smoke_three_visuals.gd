extends RefCounted

const SCENE := "s01_02a.sob"
const BG43 := "ot:pic.lpk/bg43.elg"
const EC28 := "ot:pic.lpk/ec28.elg"
const CIN027 := "ot:chr.lpk/cin027.elg"
const TARGETS := {
	"line-288": ["title-before", "愿世界和平。", ""],
	"line-298": ["title-after", "巨大的玻璃箱里，洒满了像是睡魔化身的春日阳光。", ""],
	"line-311": ["machine-before", "站在入口旁的自动售货机前这样想着。", ""],
	"line-320": ["machine-center", "一边从自己钱包里补上不够的硬币，我在自动售货机前弯了三次腰。", ""],
	"line-325": ["machine-after", "然后抱着三瓶受托的东西", ""],
	"line-634": ["kazuma-first", "别摆出那么难看的反应啊，俺家羽田君都显得可怜了", "和马"],
	"line-935": ["kazuma-later", "都到这份上了还害什么羞啊", "和马"],
}

var _driver: RefCounted
var _host: Node
var _view: Viewport
var _game: Control
var _results: Dictionary


func run(driver: RefCounted, host: Node) -> void:
	_driver = driver
	_host = host
	_view = driver._view
	_game = driver._game
	_results = {}
	_driver._evidence["visual_samples"] = _results
	var stage: Control = host.get("_stage")
	var box: Rect2 = stage._scaled_rect(Rect2(0, 0, 800, 600), Vector2(800, 600))
	_driver._evidence["stage_window"] = {"viewport": str(_view.get_visible_rect().size),
		"window": str(_game.get_window().size), "presentation": str(stage.size), "native_stage": str(box)}
	_driver._check(_game.get_window().size == Vector2i(1280, 720) and stage.size == Vector2(1280, 720)
		and box.is_equal_approx(Rect2(160, 0, 960, 720)), "same 1280×720 window preserves the 4:3 stage")

	await _walk("fresh", "line-935", TARGETS.keys())
	_assert_motion("fresh", ["title-edges", "title-full", "title-center-out", "machine-in", "machine-out"])

	if await _driver._load(3):
		_check_position("line-288", "old title boundary")
		await _walk("old-title", "line-298", ["line-288", "line-298"])
		_assert_motion("old-title", ["title-edges", "title-full", "title-center-out"])
	if await _driver._load(4):
		_check_position("line-320", "old machine line")
		await _walk("old-machine", "line-325", ["line-320", "line-325"])
		_assert_motion("old-machine", ["machine-out"])
	for slot in [5, 6]:
		if await _driver._load(slot):
			var step := "line-634" if slot == 5 else "line-935"
			_check_position(step, "old Kazuma slot %s" % slot)
			await _sample_line("old", step)

	if await _jump_through_graph():
		await _walk("flow", "line-935", TARGETS.keys())
		_assert_motion("flow", ["title-edges", "title-full", "title-center-out", "machine-in", "machine-out"])


func _walk(group: String, target: String, wanted: Array) -> void:
	var deadline := Time.get_ticks_msec() + 125000
	var handled := ""
	while Time.get_ticks_msec() < deadline:
		var state: Dictionary = _driver._state()
		if state.get("kind") in ["blocked", "title", "choice", "end"]:
			_driver._report_stop(state)
			break
		if state.get("source") == "OT" and state.get("scene") == SCENE:
			await _sample_motion(group)
		state = _driver._state()
		var is_scene: bool = state.get("source") == "OT" and state.get("scene") == SCENE
		var step := str(state.get("step", ""))
		if state.get("kind") == "line":
			var marker: String = _driver._ref_key(state)
			if handled != marker:
				handled = marker
				if is_scene and step in wanted:
					await _sample_line(group, step)
				if is_scene and step == target:
					break
			_driver._key(KEY_SPACE)
		await _view.get_tree().process_frame
	_check_position(target, group + " playback")
	for step in wanted:
		_driver._check(_results.has(group + "-" + TARGETS[step][0]), group + " captures the actual " + step)


func _check_position(step: String, label: String) -> void:
	var state: Dictionary = _driver._state()
	_driver._check(_driver._identity(state, "OT", SCENE, step) and state.get("kind") == "line",
		label + " is at the requested source line")


func _frame() -> Dictionary:
	var presentation: Dictionary = _host.snapshot()
	return presentation.get("stage", {})


func _background(stage: Dictionary) -> String:
	return str(stage.get("background", {}).get("asset", {}).get("asset_key", "")).to_lower()


func _machine_rect(stage: Dictionary) -> Array:
	for layer: Dictionary in stage.get("layers", {}).values():
		if str(layer.get("asset", {}).get("asset_key", "")).to_lower() == CIN027:
			return layer.get("rect", [])
	return []


func _sample_motion(group: String) -> void:
	var stage := _frame()
	var chapter: Dictionary = stage.get("chapter01", {})
	var progress := float(chapter.get("phase", 1.0))
	var wipe := str(chapter.get("transition", {}).get("wipe", ""))
	var background := _background(stage)
	var prior: Dictionary = chapter.get("prior", {})
	var title_revealed := (background == EC28 and (wipe.is_empty() or progress >= 0.97)
		or (wipe == "center_out" and progress < 0.08 and _background(prior) == EC28))
	if title_revealed and not _results.has(group + "-title-full"):
		await _record(group + "-title-full", false)
	if progress > 0.16 and progress < 0.87:
		if wipe == "edges_in" and background == EC28 and not _results.has(group + "-title-edges"):
			await _record(group + "-title-edges", false)
		elif wipe == "center_out" and background == BG43 and not _results.has(group + "-title-center-out"):
			await _record(group + "-title-center-out", false)
	var rect := _machine_rect(stage)
	if rect.size() != 4:
		return
	var x := float(rect[0])
	if x > 560 and x < 745 and not _results.has(group + "-machine-in"):
		await _record(group + "-machine-in", true)
	elif x < -60 and x > -245 and not _results.has(group + "-machine-out"):
		await _record(group + "-machine-out", true)


func _sample_line(group: String, step: String) -> void:
	var note: Array = TARGETS[step]
	var message: RichTextLabel = _game.get_node("Story/Dialogue/Message")
	var speaker: Label = _game.get_node("Story/Dialogue/Speaker")
	var deadline := Time.get_ticks_msec() + 6000
	while Time.get_ticks_msec() < deadline:
		await _sample_motion(group)
		var reveal := message.visible_characters < 0 or message.visible_characters >= message.get_total_character_count()
		var rect := _machine_rect(_frame())
		var settled := true
		if step == "line-320":
			settled = _same_rect(rect, [248, 98, 304, 404])
		elif step == "line-325":
			settled = rect.is_empty() or _same_rect(rect, [-304, 98, 304, 404])
		if reveal and settled:
			break
		await _view.get_tree().process_frame

	var label := group + "-" + str(note[0])
	var stage := await _record(label, step in ["line-320", "line-325"])
	if not _results.has(label):
		return
	_results[label]["text"] = message.text
	_results[label]["speaker"] = speaker.text
	_check_position(step, label)
	_driver._check(str(note[1]) in message.text and String(note[2]) == speaker.text,
		label + " shows the exact requested dialogue and speaker")
	match step:
		"line-288":
			_driver._check(_background(stage) != EC28, label + " is before the title card")
		"line-298":
			_driver._check(_background(stage) == BG43, label + " settles on the complete BG43 after the title")
			_driver._check(_source_full_frame(stage), label + " uses the complete 1920×1440 source raster")
		"line-311":
			_driver._check(_machine_rect(stage).is_empty(), label + " is before machine entry")
		"line-320":
			_driver._check(_same_rect(_machine_rect(stage), [248, 98, 304, 404]), label + " shows centered CIN027 at native size")
		"line-325":
			var rect := _machine_rect(stage)
			_driver._check(rect.is_empty() or _same_rect(rect, [-304, 98, 304, 404]), label + " shows no remaining visible machine")
		"line-634", "line-935":
			_check_cast(stage, label, step)


func _check_cast(stage: Dictionary, label: String, step: String) -> void:
	var actors := {}
	for layer: Dictionary in stage.get("layers", {}).values():
		if float(layer.get("opacity", 1.0)) <= 0.001:
			continue
		var asset: Dictionary = layer.get("asset", {})
		var key := str(asset.get("asset_key", "")).to_lower()
		if "/asu" in key or "/kaz" in key:
			actors.get_or_add(key, []).append(layer.get("rect", []))
	var expected := {"ot:chr.lpk/kaz01a.elg": [246, 15, 398, 585]}
	if step == "line-935":
		expected = {"ot:chr.lpk/asu08d.elg": [372, 59, 473, 541], "ot:chr.lpk/kaz01b.elg": [24, 15, 321, 585]}
	var correct := actors.size() == expected.size()
	for key in expected:
		var positions: Array = actors.get(key, [])
		correct = correct and positions.size() == 1 and _same_rect(positions[0], expected[key])
	_driver._check(correct, label + " uses the original cast and rectangles at this exact line")


func _record(label: String, check_clip: bool) -> Dictionary:
	await RenderingServer.frame_post_draw
	var stage := _frame()
	var image := _view.get_texture().get_image()
	var filename := label + ".png"
	if not _driver._check(image != null and not image.is_empty() and image.save_png(_driver._out.path_join(filename)) == OK,
			label + " captures an actual window frame"):
		return stage
	_driver._evidence.screens.append(filename)
	var presentation: Dictionary = _host.snapshot()
	var row := {"reference": _driver._state().get("reference"), "stage": stage, "screenshot": filename,
		"sounds": presentation.get("sounds", {})}
	if check_clip:
		var fringe := _margin_peak(image)
		row["nonblack_side_margin_peak"] = fringe
		_driver._check(fringe <= 0.025, label + " leaves both 160-pixel pillarboxes clear of machine pixels")
	_results[label] = row
	return stage


func _margin_peak(image: Image) -> float:
	if image.get_size() != Vector2i(1280, 720):
		return 1.0
	var peak := 0.0
	for y in range(96, 478):
		for x in range(158):
			var left := image.get_pixel(x, y)
			var right := image.get_pixel(1122 + x, y)
			peak = maxf(peak, maxf(maxf(left.r, maxf(left.g, left.b)), maxf(right.r, maxf(right.g, right.b))))
	return peak


func _same_rect(actual: Array, expected: Array) -> bool:
	return _driver._same_rect(actual, expected)


func _source_full_frame(stage: Dictionary) -> bool:
	var raw: Array = stage.get("background", {}).get("asset", {}).get("geometry", {}).get("raster_size", [])
	return raw.size() == 2 and int(raw[0]) == 1920 and int(raw[1]) == 1440


func _assert_motion(group: String, events: Array[String]) -> void:
	for event in events:
		var row: Dictionary = _results.get(group + "-" + event, {})
		var stage: Dictionary = row.get("stage", {})
		var motion := false
		if event == "title-full":
			motion = not row.is_empty()
		elif event.begins_with("title-"):
			var info: Dictionary = stage.get("chapter01", {})
			var phase := float(info.get("phase", 1.0))
			var wipe := str(info.get("transition", {}).get("wipe", ""))
			var expected_wipe := "edges_in" if event == "title-edges" else "center_out"
			motion = phase > 0.0 and phase < 1.0 and wipe == expected_wipe and _source_full_frame(stage)
		else:
			var rect := _machine_rect(stage)
			if rect.size() == 4:
				var x := float(rect[0])
				motion = x > 496.0 and x < 800.0 if event == "machine-in" else x > -304.0 and x < 0.0
		_driver._check(motion, group + " renders the real motion phase " + event)


func _jump_through_graph() -> bool:
	var navigation: Control = _driver._navigation
	var before: Dictionary = _driver._state()
	_driver._click(_game.get_node("Story/Toolbar/Flow"))
	await _driver._layout()
	var graph: Control = navigation.get_node("Card/Graph")
	var map: Dictionary = navigation.project_view(_driver._selected_flow_page())
	var hit := {}
	for tile: Dictionary in map.get("placements", []):
		if str(tile.get("node_id", "")).ends_with(SCENE) and tile.get("can_jump", false):
			hit = tile
			break
	if not _driver._check(navigation.visible and not hit.is_empty(), "real flow chart offers the visited OT scene"):
		return false
	_driver._click_at(_driver._graph_point(graph, hit))
	var confirm: Control = navigation.get_node("Confirm")
	if not _driver._check(confirm.visible, "real flow chart asks before reentry"):
		return false
	_driver._click(confirm.get_node("Card/Accept"))
	var deadline := Time.get_ticks_msec() + 15000
	var state: Dictionary = _driver._state()
	while Time.get_ticks_msec() < deadline:
		state = _driver._state()
		if not navigation.visible and state.get("kind") in ["line", "blocked", "end"] and _driver._ref_key(before) != _driver._ref_key(state):
			break
		await _view.get_tree().process_frame
	_driver._evidence["visual_flow_return"] = {"target": hit.get("node_id"),
		"before": _driver._brief(before), "after": _driver._brief(state), "overlay_visible": navigation.visible}
	return _driver._check(not navigation.visible and state.get("kind") == "line" and _driver._identity(state, "OT", SCENE)
		and _driver._ref_key(before) != _driver._ref_key(state), "confirmed flow jump returns to the old OT scene entry")
