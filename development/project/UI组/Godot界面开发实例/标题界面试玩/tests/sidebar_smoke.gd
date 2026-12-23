extends SceneTree

const SIDEBAR := preload("res://dialogue/sidebar.tscn")
const FULL_OFFSET := 206.0

var _sidebar: Control
var _hover_count := 0
var _down_count := 0
var _underlay_clicks := 0
var _actions: Array[String] = []
var _failures := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	root.content_scale_size = Vector2i(1280, 960)
	root.size = Vector2i(1280, 960)
	var underlay := Control.new()
	underlay.size = Vector2(1280, 960)
	underlay.gui_input.connect(_count_underlay_input)
	root.add_child(underlay)
	_sidebar = SIDEBAR.instantiate()
	root.add_child(_sidebar)
	_sidebar.hover_requested.connect(func() -> void: _hover_count += 1)
	_sidebar.down_requested.connect(func() -> void: _down_count += 1)
	_sidebar.action_requested.connect(func(action: String) -> void: _actions.append(action))
	await process_frame

	var reference := ["日志", "流程图", "设置", "截图", "存档", "读档", "快速存档", "快速读档"]
	var centers := [106.0, 176.0, 246.0, 316.0, 410.0, 480.0, 550.0, 620.0]
	var first := Vector2(1100, centers[0])
	var second := Vector2(1100, centers[1])
	_check(_sidebar.mouse_filter == Control.MOUSE_FILTER_IGNORE, "Sidebar root allows other controls through")
	_check(not _panel().visible and _offset() == FULL_OFFSET, "Rows start hidden offscreen")
	_motion(Vector2(1247, 10))
	_check(not _panel().visible, "Pixel left of trigger leaves sidebar hidden")
	_motion(Vector2(1248, 10))
	_check(_panel().visible and _row(0).get_global_rect().position.x == 1280.0, "Rightmost 32 pixels trigger from offscreen at the top")
	_motion(first)
	_button(first, true)
	_button(first, false)
	_check(_underlay_clicks == 1 and _hover_count == 0 and _down_count == 0, "An offscreen row cannot intercept a click")
	_motion(Vector2(1268, 106))
	await _wait_for_offset(25.0, 188.0)
	_check(is_equal_approx(_row(0).get_global_rect().position.x, 1074.0 + _offset()), "The hitbox moves with the grouped art")
	var mid_slide := _offset()
	var moving_hit := Vector2(1268, 106)
	_check(_hover_count == 1 and _state(0) == 1, "A stationary pointer over an arriving row hovers once")
	_button(moving_hit, true)
	_check(_down_count == 1 and _state(0) == 2, "A visible moving row accepts a press at its current position")
	await _wait_for_offset(0.0, 0.0)
	_check(mid_slide > 0.0 and _offset() == 0.0, "The panel travels left and stops at the original position")
	_check(_hover_count == 1 and _state(0) == 2, "Animation does not repeat hover or disarm a steady press")
	_button(moving_hit, false)
	_check(_actions == ["日志"] and _state(0) == 1, "A matched release activates a row once after it settles")
	_actions.clear()
	_down_count = 0

	for index in reference.size():
		_check(_row(index).is_visible_in_tree(), "All eight rows open")
		var bounds := _row(index).get_global_rect()
		_check(bounds.get_center().y == centers[index], "Layout uses approved row centers")
		_check(bounds.end.x == 1276.0, "Layout keeps a four-pixel right margin")

	_motion(Vector2(1100, 140))
	var hover_before := _hover_count
	var old_crop: Rect2 = _row(0).texture.region
	_motion(first)
	_motion(first + Vector2(1, 0))
	_check(_hover_count == hover_before + 1 and _state(0) == 1, "Entering requests hover once")
	_check(_row(0).texture.region.position.y == old_crop.position.y, "Hover uses the same source row")
	_button(first, true)
	_check(_down_count == 1 and _state(0) == 2 and _actions.is_empty(), "Press requests audio and displays pressed art")
	_motion(Vector2(1050, 106), MOUSE_BUTTON_MASK_LEFT)
	_check(_state(0) == 0, "Moving out clears pressed art")
	_motion(first, MOUSE_BUTTON_MASK_LEFT)
	_button(first, false)
	_check(_actions.is_empty(), "Re-entry cannot activate a canceled press")
	_button(first, true)
	_motion(second, MOUSE_BUTTON_MASK_LEFT)
	_button(second, false)
	_check(_actions.is_empty() and _down_count == 2, "Releasing on a different row cannot activate it")

	for index in reference.size():
		var center := Vector2(1100 if index % 2 == 0 else 1255, centers[index])
		_motion(center)
		_check(_state(index) == 1, "Both label and circle are hover targets")
		_button(center, true)
		_check(_state(index) == 2, "Each row selects pressed art before release")
		_button(center, false)
		_check(_state(index) == 1, "Release returns to hover")
		_button(center, false)
	_check(_actions == reference and _down_count == 10, "Each row issues exactly one expected action")
	_check(_underlay_clicks == 1, "Sidebar clicks do not leak to controls underneath")

	_motion(Vector2(1100, 360))
	await create_timer(1.6).timeout
	_check(_offset() == 0.0, "Gap between the groups holds the sidebar open")
	var below := Vector2(1130, 860)
	_motion(below)
	_button(below, true)
	_button(below, false)
	_check(_underlay_clicks == 2, "The dialog button area receives clicks")
	await create_timer(1.32).timeout
	_check(_offset() == 0.0, "Exit waits at the open position during the delay")
	_motion(Vector2(1265, 940))
	await create_timer(0.30).timeout
	_check(_offset() == 0.0, "Returning to the trigger strip cancels the pending close")

	_motion(below)
	var left_at := Time.get_ticks_msec()
	await _wait_for_offset(0.01, 100.0, 1900)
	var exit_started_after := Time.get_ticks_msec() - left_at
	_check(exit_started_after >= 1470 and exit_started_after <= 1740, "Exit starts after about 1.5 seconds")
	await _wait_for_offset(30.0, 170.0)
	var reversal_offset := _offset()
	_motion(Vector2(1265, 940))
	_check(_offset() == reversal_offset, "Re-entry during exit preserves the current offset")
	await _wait_for_offset(0.0, reversal_offset - 0.1)
	_check(_offset() < reversal_offset, "Re-entry reverses direction")
	await _wait_for_offset(0.0, 0.0)
	_check(_panel().visible and _offset() == 0.0, "Reversed panel reaches its open position")

	_motion(below)
	await _wait_for_offset(FULL_OFFSET, FULL_OFFSET, 1950)
	_check(not _panel().visible, "A continuous departure slides fully out")
	_motion(Vector2(1279, 959))
	_check(_panel().visible, "Right edge triggers even at the bottom of the window")
	_sidebar.hide()
	_sidebar.show()
	await create_timer(0.30).timeout
	_check(not _panel().visible and _offset() == FULL_OFFSET, "Hiding the sidebar clears an in-flight slide")

	if _failures == 0:
		print("PASS sidebar: grouped slide, stationary hover, moving hitboxes, %d ms exit delay, smooth reversal, eight actions and drag-out cancellation" % exit_started_after)
	quit(1 if _failures else 0)


func _panel() -> Control:
	return _sidebar.get_node("Rows")


func _row(index: int) -> TextureRect:
	return _panel().get_node("Row%d" % index)


func _offset() -> float:
	return _panel().position.x


func _wait_for_offset(low: float, high: float, timeout_ms := 1000) -> void:
	var deadline := Time.get_ticks_msec() + timeout_ms
	while (_offset() < low or _offset() > high) and Time.get_ticks_msec() < deadline:
		await process_frame
	_check(_offset() >= low and _offset() <= high, "Animation reaches %.2f..%.2f px (actual %.2f)" % [low, high, _offset()])


func _state(index: int) -> int:
	var x: float = _row(index).texture.region.position.x
	return [32.0, 501.0, 969.0].find(x)


func _check(condition: bool, description: String) -> void:
	if not condition:
		_failures += 1
		printerr("FAIL: " + description)


func _motion(location: Vector2, mask := 0) -> void:
	var event := InputEventMouseMotion.new()
	event.position = location
	event.global_position = location
	event.button_mask = mask
	root.push_input(event, true)


func _button(location: Vector2, pressed: bool) -> void:
	var event := InputEventMouseButton.new()
	event.position = location
	event.global_position = location
	event.button_index = MOUSE_BUTTON_LEFT
	event.button_mask = MOUSE_BUTTON_MASK_LEFT if pressed else 0
	event.pressed = pressed
	root.push_input(event, true)


func _count_underlay_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT and not event.pressed:
		_underlay_clicks += 1
