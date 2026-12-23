extends SceneTree

const Canvas = preload("res://flowchart/flow_canvas.gd")
const FlowData = preload("res://flowchart/flow_data.gd")

var _canvas: Control
var _bar: VScrollBar
var _hovered: Dictionary = {}
var _selected: Array[String] = []
var _crossed: Array[Array] = []
var _down := 0
var _hover_sound := 0
var _failures := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	root.size = Vector2i(1280, 960)
	_canvas = Canvas.new()
	_canvas.position = Vector2(24, 116)
	_canvas.size = Vector2(988, 714)
	root.add_child(_canvas)
	_bar = VScrollBar.new()
	_bar.position = Vector2(1013, 116)
	_bar.size = Vector2(12, 714)
	root.add_child(_bar)
	_canvas.bind_vertical_scrollbar(_bar)
	_canvas.slot_hovered.connect(func(slot: Dictionary, _anchor: Rect2) -> void: _hovered = slot)
	_canvas.slot_selected.connect(func(slot: Dictionary) -> void: _selected.append(slot.slot_id))
	_canvas.cross_requested.connect(func(page: String, node: String) -> void: _crossed.append([page, node]))
	_canvas.hover_requested.connect(func() -> void: _hover_sound += 1)
	_canvas.down_requested.connect(func() -> void: _down += 1)
	await process_frame
	var projection := _projection()
	_canvas.set_view(projection, {}, "node:3")
	_check(_canvas._slots.size() == 326, "Long projection contains all 326 slots")
	_check(_canvas._links.size() == 4, "Only four unique traversed unlocked edges were drawn")
	_check(_canvas._slots["slot1"].skin == Canvas.BRANCH, "Two walked branch edges select branch art")
	_check(_canvas._slots["slot3"].skin == Canvas.CURRENT, "Current by ID uses current card art")
	var left: Rect2 = _canvas.slot_rect("left")
	var right: Rect2 = _canvas.slot_rect("right")
	_check(not left.intersects(right) and left.position.y == right.position.y, "Branch card bounds stay separated in their row")
	var paragraph: TextParagraph = _canvas._slots["left"].title
	_check(paragraph.get_line_count() == 2 and paragraph.get_size().y <= Canvas.CARD_HEIGHT - 10.0, "Long branch title wraps to two full lines")

	_canvas.focus_slot("slot0", 36.0)
	var first: Rect2 = _canvas.slot_rect("slot0")
	_check(is_equal_approx(first.position.y, 36.0), "Explicit top edge location")
	_click(first.get_center())
	_check(_hovered.locked and not _hovered.has("title") and not _hovered.has("node_id"), "Locked hover only exposes anonymous placement")
	_check(_selected.is_empty() and _down == 0 and _hover_sound == 0, "Locked click stays silent and inert")

	var branch: Rect2 = _canvas.slot_rect("slot1")
	var badge: Vector2 = branch.end - Vector2(21, 18)
	_click(badge)
	_check(_crossed == [["next", "chapter:next"]] and _selected.is_empty(), "Cross-page badge independently activates once")
	_click(branch.get_center())
	_check(_selected == ["slot1"] and _down == 2, "Card body has distinct selection and two press events")
	await process_frame

	var start: Vector2 = _canvas.camera().origin
	_wheel(Vector2(600, 300), MOUSE_BUTTON_WHEEL_DOWN)
	_check(_hovered.is_empty() and _canvas.camera().zoom == 1.0, "Ordinary wheel clears hover and does not zoom")
	await create_timer(0.05).timeout
	var intermediate: float = _canvas.camera().origin.y
	_check(intermediate < start.y and intermediate > start.y - 74.0, "Ordinary wheel had an intermediate animated frame")
	_wheel(Vector2(600, 300), MOUSE_BUTTON_WHEEL_DOWN)
	await create_timer(0.20).timeout
	_check(is_equal_approx(_canvas.camera().origin.y, start.y - 148.0), "Quick same-direction wheel accumulates")
	_wheel(Vector2(600, 300), MOUSE_BUTTON_WHEEL_DOWN)
	await create_timer(0.05).timeout
	var reverse_at: float = _canvas.camera().origin.y
	_wheel(Vector2(600, 300), MOUSE_BUTTON_WHEEL_UP, 0.5)
	await create_timer(0.20).timeout
	_check(is_equal_approx(_canvas.camera().origin.y, reverse_at + 37.0), "High precision reverse starts from displayed offset")

	_canvas.focus_node("node:25")
	_wheel(Vector2(660, 318), MOUSE_BUTTON_WHEEL_DOWN, 3.0)
	await create_timer(0.05).timeout
	var point := Vector2(660.0, 318.0)
	var before: Dictionary = _canvas.camera()
	var fixed_world: Vector2 = (point - before.origin) / before.zoom
	_wheel(point, MOUSE_BUTTON_WHEEL_UP, 0.5, true)
	var after: Dictionary = _canvas.camera()
	var after_world: Vector2 = (point - after.origin) / after.zoom
	_check(fixed_world.distance_to(after_world) < 0.01, "Ctrl high precision zoom anchors to the pointer after cancelling pan")
	await create_timer(0.25).timeout
	_check((_canvas.camera().origin as Vector2).distance_to(after.origin) < 0.01, "No stale pan pulls back after zoom")
	_canvas.zoom_by(100.0)
	_check(_canvas.camera().zoom == Canvas.MAX_ZOOM, "Maximum zoom cap")
	_canvas.zoom_by(0.00001)
	_check(_canvas.camera().zoom == Canvas.MIN_ZOOM, "Minimum zoom cap")
	_canvas.set_view(projection, after, "node:3")
	_check((_canvas.camera().origin as Vector2).distance_to(after.origin) < 0.01 and _canvas.camera().zoom == after.zoom, "Page camera restores origin and zoom")

	_canvas.focus_node("node:25")
	var card: Rect2 = _canvas.slot_rect("slot25")
	var inside := card.get_center()
	_wheel(inside, MOUSE_BUTTON_WHEEL_DOWN)
	await create_timer(0.04).timeout
	_move(inside)
	_button(inside, true)
	var drag_origin: Vector2 = _canvas.camera().origin
	_move(inside + Vector2(65, 58), MOUSE_BUTTON_MASK_LEFT)
	_button(inside + Vector2(65, 58), false)
	_check((_canvas.camera().origin as Vector2).distance_to(drag_origin + Vector2(65, 58)) < 0.01, "Horizontal and vertical drag cancels pending wheel")
	_check(_selected.size() == 1 and _crossed.size() == 1, "Dragging never emits a new selection")

	_wheel(inside, MOUSE_BUTTON_WHEEL_DOWN, 2000.0)
	await create_timer(0.23).timeout
	var bottom: Rect2 = _canvas.slot_rect("slot323")
	var maximum := _bar.max_value - _bar.page
	_check(_bar.value == maximum and bottom.end.y <= _canvas.size.y, "Huge page reaches last row and scrollbar maximum")
	_wheel(inside, MOUSE_BUTTON_WHEEL_UP, 2000.0)
	await create_timer(0.23).timeout
	_check(is_zero_approx(_bar.value) and _canvas.slot_rect("slot0").position.y > 0.0, "Huge page returns to top")
	_bar.value = maximum
	_check(_canvas.slot_rect("slot323").end.y <= _canvas.size.y, "External vertical scrollbar directly pans bottom")
	_wheel(inside, MOUSE_BUTTON_WHEEL_UP, 4.0)
	await create_timer(0.05).timeout
	var stored: Dictionary = _canvas.camera()
	_canvas.set_view({"placements": []}, {})
	await create_timer(0.24).timeout
	_check(_canvas.camera().origin == Vector2.ZERO, "Switching page stops old pan")
	_canvas.set_view(projection, stored, "node:3")
	await create_timer(0.24).timeout
	_check((_canvas.camera().origin as Vector2).distance_to(stored.origin) < 0.01, "Returning to page preserves its displayed position")
	_verify_demo_branch()
	_verify_frontier()
	print("Flow canvas: slots=%d edges=%d zoom=%.3f animated_frame=%.3f bottom_bar=%.3f failures=%d" % [
		_canvas._slots.size(), _canvas._links.size(), _canvas.camera().zoom, intermediate, maximum, _failures
	])
	quit(0 if _failures == 0 else 1)


func _verify_demo_branch() -> void:
	var data := FlowData.new()
	var page: Dictionary = data.project_view("prelude")
	_canvas.set_view(page, {}, "Prelude:03_03e.sob")
	_canvas.focus_slot("prelude-032", 46.0)
	var visible := Rect2(Vector2.ZERO, _canvas.size)
	var left: Rect2 = _canvas.slot_rect("prelude-034")
	var right: Rect2 = _canvas.slot_rect("prelude-035")
	var current: Rect2 = _canvas.slot_rect("prelude-037")
	_check(visible.encloses(left) and visible.encloses(right) and visible.encloses(current), "Actual prelude's fork and current chapter fully fit at 100%")
	_check(right.position.x - left.end.x >= 26.0, "Actual branch leaves room for connector lines")
	var wide_row: Array[Rect2] = []
	for slot: Dictionary in page.placements:
		if slot.row == 25:
			wide_row.append(_canvas.slot_rect(slot.slot_id))
	_check(wide_row.size() == 3, "Actual prelude includes its earlier triple-card row")
	for i in wide_row.size():
		for j in range(i + 1, wide_row.size()):
			_check(not wide_row[i].intersects(wide_row[j]), "Crowded earlier row expands only as needed")
	print("Prelude preview: branch bounds %.1f..%.1f and %.1f..%.1f; current bottom %.1f" % [
		left.position.x, left.end.x, right.position.x, right.end.x, current.end.y,
	])


func _verify_frontier() -> void:
	_canvas.set_view({
		"placements": [
			{"slot_id": "start", "column": 0, "row": 0, "title": "分支", "locked": false},
			{"slot_id": "chosen", "column": -1, "row": 8, "title": "我总是被谁把每个洞都……啊——！咿呀——！",
				"locked": false, "choice_state": "chosen"},
			{"slot_id": "rejected", "column": 0, "row": 8, "title": "Protected", "node_id": "protected:raw",
				"locked": true, "choice_state": "not_chosen"},
			{"slot_id": "parallel", "column": 1, "row": 8, "locked": true},
			{"slot_id": "hidden", "column": 0, "row": 18, "locked": true},
		],
		"frontier_slot_ids": ["rejected", "parallel"],
		"links": [{"from_slot": "start", "to_slot": "chosen", "traversed": true}],
		"frontier_links": [
			{"from_slot": "start", "to_slot": "rejected"},
			{"from_slot": "start", "to_slot": "parallel"},
			{"from_slot": "rejected", "to_slot": "hidden"},
		],
	}, {})
	_check(_canvas._slots.size() == 4 and not _canvas.slot_rect("hidden").has_area(),
		"Only open slots and the first step of each parallel branch occupy a row")
	_check(_canvas._links.size() == 3 and not _canvas._links[0].has("frontier")
		and _canvas._links[1].get("frontier") and _canvas._links[2].get("frontier"),
		"Frontier lines use their own state and stop before deeper branches")
	var first: Rect2 = _canvas._slots["start"]["rect"]
	var chosen: Dictionary = _canvas._slots["chosen"]
	var rejected: Dictionary = _canvas._slots["rejected"]
	var lock: Dictionary = rejected["data"]
	_check(is_equal_approx(chosen["rect"].position.y - first.position.y, Canvas.ROW_PITCH),
		"Hidden rows leave no empty scrolling space")
	_check(chosen.has("mark_pos") and chosen["mark_px"] <= Canvas.TITLE_SIZE - 5
		and (chosen["title"] as TextParagraph).get_line_count() == 2,
		"A long branch caption keeps its smaller mark after the second line")
	_check(rejected.get("choice_state") == "not_chosen" and rejected.has("mark_pos")
		and _canvas._muted_artwork.material is ShaderMaterial, "Rejected art passes through the grayscale filter with a separate mark")
	_check(lock["locked"] and not lock.has("node_id") and not lock.has("title")
		and not _canvas._slots["parallel"].has("mark_pos"), "Anonymous locks stay private and parallel unlocks have no choice mark")


func _projection() -> Dictionary:
	var placements: Array[Dictionary] = []
	for row in 324:
		placements.append({
			"slot_id": "slot%d" % row, "node_id": "node:%d" % row, "column": 0, "row": row,
			"title": "黄金之鹰传说八十五章～茨瓦伊城堡的攻防～" if row == 24 else "章节%d" % row,
			"locked": row == 0
		})
	placements[14].column = -2
	placements[15].column = 2
	placements.append({"slot_id": "left", "node_id": "node:left", "column": -1, "row": 2,
		"title": "我总是被谁把每个洞都……啊——！咿呀——！", "locked": false})
	placements.append({"slot_id": "right", "node_id": "node:right", "column": 1, "row": 2,
		"title": "契合度检查失败", "locked": false})
	var edges := [
		{"from_slot": "slot1", "to_slot": "left"},
		{"from_slot": "slot1", "to_slot": "right", "traversed": true},
		{"from_slot": "left", "to_slot": "slot3"},
		{"from_slot": "right", "to_slot": "slot3"},
		{"from_slot": "right", "to_slot": "slot3"},
		{"from_slot": "slot0", "to_slot": "slot1", "traversed": true},
		{"from_slot": "slot3", "to_slot": "slot4", "traversed": false}
	]
	return {"placements": placements, "links": edges, "frontier_slot_ids": ["slot0"], "cross_links": [
		{"from_slot": "slot1", "to_page": "next", "to_node": "chapter:next"}
	], "primary_column": 0}


func _wheel(local: Vector2, index: int, factor: float = 1.0, ctrl: bool = false) -> void:
	_button(local, true, index, factor, ctrl)


func _click(local: Vector2) -> void:
	_move(local)
	_button(local, true)
	_button(local, false)


func _move(local: Vector2, mask: int = 0) -> void:
	var event := InputEventMouseMotion.new()
	event.position = local + _canvas.position
	event.global_position = event.position
	event.button_mask = mask
	root.push_input(event, true)


func _button(local: Vector2, pressed: bool, index: int = MOUSE_BUTTON_LEFT, factor: float = 1.0, ctrl: bool = false) -> void:
	var event := InputEventMouseButton.new()
	event.position = local + _canvas.position
	event.global_position = event.position
	event.button_index = index
	event.factor = factor
	event.ctrl_pressed = ctrl
	event.pressed = pressed
	root.push_input(event, true)


func _check(condition: bool, message: String) -> void:
	if not condition:
		printerr("FAIL: ", message)
		_failures += 1
