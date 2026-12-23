extends Control

signal slot_hovered(slot: Dictionary, anchor: Rect2)
signal slot_selected(slot: Dictionary)
signal cross_requested(page_id: String, node_id: String)
signal zoom_changed(value: float)
signal hover_requested
signal down_requested

const CHAPTER = preload("res://flowchart/art/nodes/styleboxes/chapter.tres")
const BRANCH = preload("res://flowchart/art/nodes/styleboxes/branch.tres")
const CURRENT = preload("res://flowchart/art/nodes/styleboxes/current.tres")
const LOCK = preload("res://flowchart/art/nodes/textures/marker_lock.png")
const PAPER := Color("#f6eedf")
const INK := Color("#172c47")
const LINE := Color("#465d74")
const RED := Color("#a53d2c")
const LIGHT_TEXT := Color("#fff2de")
const FRONTIER_LINE := Color("#998f80")
const CHECK_GREEN := Color("#168046")
const CHECK_GREEN_ON_DARK := Color("#74df9a")
const CROSS_RED := Color("#b2352d")
const MUTED_INK := Color("#454545")
const GRAYSCALE_SHADER := """
shader_type canvas_item;

void fragment() {
	float gray = dot(COLOR.rgb, vec3(0.2126, 0.7152, 0.0722));
	COLOR.rgb = vec3(gray);
}
"""

const MIN_ZOOM := 0.64
const MAX_ZOOM := 2.4
const ZOOM_STEP := 1.15
const WHEEL_STEP := 74.0
const SCROLL_SECONDS := 0.17
const DRAG_THRESHOLD := 7.0
const CARD_HEIGHT := 78.0
const ROW_PITCH := 128.0
const COLUMN_PITCH := 236.0
const WIDE_ROW_PITCH := 454.0
const MARGIN := 36.0
const TITLE_SIZE := 24
const MARK_SIZE_DIFFERENCE := 5
const MARK_GAP := 8.0

var _slots: Dictionary = {}
var _links: Array[Dictionary] = []
var _cross_links: Dictionary = {}
var _current_id := ""
var _bounds := Rect2()
var _primary_x := 0.0
var _origin := Vector2.ZERO
var _zoom := 1.0
var _pan: Tween
var _pan_target := 0.0
var _vertical: VScrollBar
var _world: Node2D
var _muted_artwork: Node2D
var _font := SystemFont.new()
var _hover := ""
var _pressed := false
var _dragging := false
var _press := Vector2.ZERO
var _press_origin := Vector2.ZERO
var _press_target := Vector2i(-1, -1)
var _slot_order: Array[String] = []


func _ready() -> void:
	clip_contents = true
	mouse_filter = MOUSE_FILTER_STOP
	mouse_force_pass_scroll_events = false
	_font.font_names = PackedStringArray(["Microsoft YaHei", "Noto Sans CJK SC", "SimHei"])
	_world = Node2D.new()
	_world.name = "GraphArtwork"
	_world.draw.connect(_draw_world)
	add_child(_world)
	_muted_artwork = Node2D.new()
	_muted_artwork.name = "MutedCardArtwork"
	_muted_artwork.show_behind_parent = true
	var grayscale := Shader.new()
	grayscale.code = GRAYSCALE_SHADER
	var skin_filter := ShaderMaterial.new()
	skin_filter.shader = grayscale
	_muted_artwork.material = skin_filter
	_muted_artwork.draw.connect(_draw_muted_artwork)
	_world.add_child(_muted_artwork)
	mouse_exited.connect(_leave_canvas)
	get_window().focus_exited.connect(clear_pointer)
	resized.connect(_viewport_resized)
	visibility_changed.connect(_on_visibility_changed)
	_apply_origin(_origin)


func set_view(projection: Dictionary, saved_camera: Dictionary, current_id: String = "") -> void:
	clear_pointer()
	_slots.clear()
	_slot_order.clear()
	_links.clear()
	_cross_links.clear()
	_current_id = current_id
	var placements: Array = projection.get("placements", [])
	var frontier: Array = projection.get("frontier_slot_ids", [])
	placements = placements.filter(func(slot: Dictionary) -> bool:
		return not slot.get("locked", true) or frontier.has(slot.get("slot_id")))
	var row_lanes := _row_lanes(placements)
	var rows := row_lanes.keys()
	rows.sort()
	var compact_rows := {}
	for row_index in rows.size():
		compact_rows[rows[row_index]] = row_index
	_primary_x = float(projection.get("primary_column", 0)) * COLUMN_PITCH
	_bounds = Rect2()
	for slot: Dictionary in placements:
		var slot_id: String = str(slot.get("slot_id", ""))
		if slot_id.is_empty() or _slots.has(slot_id):
			continue
		var row := int(slot.get("row", 0))
		var column := int(slot.get("column", 0))
		var locked: bool = slot.get("locked", true)
		var choice_state: String = slot.get("choice_state", "")
		var data: Dictionary = slot
		var caption := ""
		if locked:
			data = {"slot_id": slot_id, "column": column, "row": row, "locked": true}
		else:
			caption = str(slot.get("title", ""))
		var shared_row: bool = row_lanes[row].size() > 1
		var max_width := 420.0 if shared_row else 786.0
		var mark_space := _mark_space(choice_state, TITLE_SIZE)
		var caption_width := _font.get_string_size(caption, HORIZONTAL_ALIGNMENT_LEFT, -1, TITLE_SIZE).x
		var width := clampf(ceilf(caption_width + mark_space) + 226.0, 364.0, max_width)
		var center_x := _column_center(column, row_lanes[row])
		var rect := Rect2(center_x - width * 0.5, compact_rows[row] * ROW_PITCH + MARGIN, width, CARD_HEIGHT)
		_slots[slot_id] = {"data": data, "rect": rect, "index": _slot_order.size(), "outgoing": 0,
			"choice_state": choice_state}
		_slot_order.append(slot_id)
		_bounds = _bounds.merge(rect) if _bounds.has_area() else rect
	if _bounds.has_area():
		_bounds = _bounds.grow(MARGIN)
	_build_edges(projection)
	_build_captions()
	_zoom = clampf(float(saved_camera.get("zoom", 1.0)), MIN_ZOOM, MAX_ZOOM)
	_apply_origin(saved_camera.get("origin", Vector2(size.x * 0.5 - _primary_x * _zoom, -_bounds.position.y * _zoom)))
	zoom_changed.emit(_zoom)


func camera() -> Dictionary:
	return {"zoom": _zoom, "origin": _origin}


func slot_rect(slot_id: String) -> Rect2:
	if not _slots.has(slot_id):
		return Rect2()
	var rect: Rect2 = _slots[slot_id]["rect"]
	return Rect2(_origin + rect.position * _zoom, rect.size * _zoom)


func focus_node(node_id: String) -> void:
	if node_id.is_empty():
		return
	for slot_id: String in _slot_order:
		if _slots[slot_id]["data"].get("node_id", "") == node_id:
			focus_slot(slot_id)
			return


func focus_slot(slot_id: String, top_offset: float = -1.0) -> void:
	if not _slots.has(slot_id):
		return
	clear_pointer()
	var rect: Rect2 = _slots[slot_id]["rect"]
	var origin := size * 0.5 - rect.get_center() * _zoom
	if top_offset >= 0.0:
		origin.y = top_offset - rect.position.y * _zoom
	_apply_origin(origin)


func zoom_by(factor: float) -> void:
	_zoom_at(size * 0.5, factor)


func bind_vertical_scrollbar(bar: VScrollBar) -> void:
	if _vertical == bar:
		return
	if is_instance_valid(_vertical):
		_vertical.gui_input.disconnect(_vertical_input)
		_vertical.value_changed.disconnect(_vertical_panned)
		_vertical.mouse_entered.disconnect(_clear_hover)
	_vertical = bar
	if not is_instance_valid(bar):
		return
	bar.focus_mode = FOCUS_NONE
	bar.mouse_default_cursor_shape = CURSOR_POINTING_HAND
	bar.mouse_force_pass_scroll_events = false
	bar.step = 0.0
	var track := _bar_box(Color("#e8ddcb"), Color("#d0bfa6"))
	var thumb := _bar_box(Color("#647d98"), Color("#4a617e"))
	var highlight := _bar_box(Color("#435d7a"), Color("#243954"))
	bar.add_theme_stylebox_override("scroll", track)
	bar.add_theme_stylebox_override("scroll_focus", track)
	bar.add_theme_stylebox_override("grabber", thumb)
	bar.add_theme_stylebox_override("grabber_highlight", highlight)
	bar.add_theme_stylebox_override("grabber_pressed", _bar_box(INK, INK))
	bar.mouse_entered.connect(_clear_hover)
	bar.gui_input.connect(_vertical_input)
	bar.value_changed.connect(_vertical_panned)
	_sync_scrollbar()


func clear_pointer() -> void:
	_pressed = false
	_dragging = false
	_press_target = Vector2i(-1, -1)
	_stop_pan()
	_clear_hover()
	mouse_default_cursor_shape = CURSOR_ARROW


func _row_lanes(placements: Array) -> Dictionary:
	var rows: Dictionary = {}
	for slot: Dictionary in placements:
		var row := int(slot.get("row", 0))
		var lane := int(slot.get("column", 0))
		if not rows.has(row):
			rows[row] = []
		var lanes: Array = rows[row]
		if not lanes.has(lane):
			lanes.append(lane)
	return rows


func _column_center(column: int, lanes: Array) -> float:
	if lanes.size() == 1:
		return column * COLUMN_PITCH
	lanes.sort()
	var gap := INF
	for i in range(1, lanes.size()):
		gap = minf(gap, lanes[i] - lanes[i - 1])
	# Broaden only the rows whose neighbouring lanes would otherwise collide.
	var middle := (float(lanes.front()) + float(lanes.back())) * 0.5
	var stride := maxf(COLUMN_PITCH, WIDE_ROW_PITCH / gap)
	return middle * COLUMN_PITCH + (column - middle) * stride


func _build_edges(projection: Dictionary) -> void:
	var seen: Dictionary = {}
	for edge: Dictionary in projection.get("links", []):
		var source: String = str(edge.get("from_slot", ""))
		var destination: String = str(edge.get("to_slot", ""))
		var pair := [source, destination]
		if not edge.get("traversed", true) or source == destination or seen.has(pair):
			continue
		if not _unlocked(source) or not _unlocked(destination):
			continue
		seen[pair] = true
		_slots[source]["outgoing"] += 1
		var points := _route_link(_slots[source]["rect"], _slots[destination]["rect"])
		_links.append({"points": points, "bounds": _link_bounds(points), "current": _is_current(_slots[destination]["data"])})
	for edge: Dictionary in projection.get("frontier_links", []):
		var source: String = edge.get("from_slot", "")
		var destination: String = edge.get("to_slot", "")
		var pair := [source, destination]
		if not _unlocked(source) or not _slots.has(destination) or _unlocked(destination) or seen.has(pair):
			continue
		seen[pair] = true
		var points := _route_link(_slots[source]["rect"], _slots[destination]["rect"])
		_links.append({"points": points, "bounds": _link_bounds(points), "current": false, "frontier": true})
	for edge: Dictionary in projection.get("cross_links", []):
		var source: String = str(edge.get("from_slot", ""))
		var page: String = str(edge.get("to_page", ""))
		var node: String = str(edge.get("to_node", ""))
		if not edge.get("traversed", true) or not _unlocked(source) or page.is_empty() or node.is_empty():
			continue
		var marker := {"to_page": page, "to_node": node}
		if not _cross_links.has(source):
			_cross_links[source] = []
		if not _cross_links[source].has(marker):
			_cross_links[source].append(marker)


func _build_captions() -> void:
	for id: String in _slot_order:
		var cached: Dictionary = _slots[id]
		var slot: Dictionary = cached["data"]
		var current := _is_current(slot)
		var branch: bool = not slot["locked"] and (slot.get("is_branch", slot.get("branch", false)) or cached["outgoing"] > 1)
		var skin: StyleBoxTexture = CURRENT if current else (BRANCH if branch else CHAPTER)
		cached["skin"] = skin
		var rect: Rect2 = cached["rect"]
		var choice_state: String = cached["choice_state"]
		if slot["locked"]:
			if choice_state == "not_chosen":
				var mark_px := TITLE_SIZE - MARK_SIZE_DIFFERENCE
				cached["mark_px"] = mark_px
				cached["mark_pos"] = rect.get_center() + Vector2(18.0 + MARK_GAP,
					(_font.get_ascent(mark_px) - _font.get_descent(mark_px)) * 0.5)
			continue
		var left := skin.get_margin(SIDE_LEFT)
		var width := rect.size.x - left - skin.get_margin(SIDE_RIGHT)
		var shape := _shape_title(str(slot.get("title", "")), width, choice_state)
		var paragraph: TextParagraph = shape["paragraph"]
		cached["title"] = paragraph
		var title_pos := rect.position + Vector2(left, (CARD_HEIGHT - paragraph.get_size().y) * 0.5)
		cached["title_pos"] = title_pos
		if not _mark_text(choice_state).is_empty() and paragraph.get_line_count() > 0:
			var last_line := mini(paragraph.get_line_count(), 2) - 1
			var baseline := paragraph.get_line_ascent(last_line)
			for line in range(last_line):
				baseline += paragraph.get_line_size(line).y
			var text_width := minf(paragraph.get_line_size(last_line).x, paragraph.width)
			cached["mark_pos"] = title_pos + Vector2(text_width + MARK_GAP, baseline)
			cached["mark_px"] = int(shape["pixels"]) - MARK_SIZE_DIFFERENCE


func _mark_text(choice_state: String) -> String:
	match choice_state:
		"chosen": return "✓"
		"not_chosen": return "×"
	return ""


func _mark_space(choice_state: String, title_px: int) -> float:
	var mark := _mark_text(choice_state)
	if mark.is_empty():
		return 0.0
	return MARK_GAP + _font.get_string_size(mark, HORIZONTAL_ALIGNMENT_LEFT, -1, title_px - MARK_SIZE_DIFFERENCE).x


func _shape_title(caption: String, width: float, choice_state: String) -> Dictionary:
	var paragraph := TextParagraph.new()
	paragraph.break_flags = TextServer.BREAK_MANDATORY | TextServer.BREAK_WORD_BOUND | TextServer.BREAK_ADAPTIVE
	const MIN_SIZE := 16
	for px in range(TITLE_SIZE, MIN_SIZE - 1, -1):
		paragraph.clear()
		paragraph.width = width - _mark_space(choice_state, px)
		paragraph.add_string(caption, _font, px)
		if paragraph.get_line_count() <= 2 and paragraph.get_size().y <= CARD_HEIGHT - 10.0:
			return {"paragraph": paragraph, "pixels": px}
	paragraph.max_lines_visible = 2
	paragraph.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	return {"paragraph": paragraph, "pixels": MIN_SIZE}


func _is_current(slot: Dictionary) -> bool:
	if slot.get("locked", true):
		return false
	if not _current_id.is_empty():
		return slot.get("node_id", "") == _current_id
	return slot.get("current", false)


func _unlocked(slot_id: String) -> bool:
	return _slots.has(slot_id) and not _slots[slot_id]["data"]["locked"]


func _gui_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion:
		_pointer_motion(event.position)
		accept_event()
		return
	if not event is InputEventMouseButton:
		return
	match event.button_index:
		MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN:
			_wheel(event, event.position)
			accept_event()
		MOUSE_BUTTON_LEFT:
			if event.pressed:
				_begin_press(event.position)
			else:
				_end_press(event.position)
			accept_event()


func _pointer_motion(point: Vector2) -> void:
	if _pressed:
		if not _dragging and point.distance_to(_press) >= DRAG_THRESHOLD:
			_dragging = true
			_press_target = Vector2i(-1, -1)
			_clear_hover()
			mouse_default_cursor_shape = CURSOR_DRAG
		if _dragging:
			_apply_origin(_press_origin + point - _press)
		elif _press_target != _hit_target(point):
			_press_target = Vector2i(-1, -1)
			_clear_hover()
	else:
		_update_hover(point)


func _begin_press(point: Vector2) -> void:
	_stop_pan()
	_pressed = true
	_dragging = false
	_press = point
	_press_origin = _origin
	_press_target = _hit_target(point)
	if _press_target.x >= 0 and _unlocked(_slot_order[_press_target.x]):
		down_requested.emit()
	_request_artwork()


func _end_press(point: Vector2) -> void:
	if not _pressed:
		return
	var target := _hit_target(point)
	var valid := not _dragging and target.x >= 0 and target == _press_target
	_pressed = false
	_dragging = false
	_press_target = Vector2i(-1, -1)
	_update_hover(point)
	_request_artwork()
	if not valid:
		return
	var slot_id := _slot_order[target.x]
	if not _unlocked(slot_id):
		return
	if target.y >= 0:
		var marker: Dictionary = _cross_links[slot_id][target.y]
		cross_requested.emit(marker["to_page"], marker["to_node"])
	else:
		slot_selected.emit(_slots[slot_id]["data"])


func _hit_target(point: Vector2) -> Vector2i:
	if not Rect2(Vector2.ZERO, size).has_point(point):
		return Vector2i(-1, -1)
	var world_point := (point - _origin) / _zoom
	for id: String in _slot_order:
		var slot: Dictionary = _slots[id]
		var rect: Rect2 = slot["rect"]
		if not rect.has_point(world_point):
			continue
		var markers: Array = _cross_links.get(id, [])
		for index in markers.size():
			if _badge_rect(rect, index).has_point(world_point):
				return Vector2i(slot["index"], index)
		return Vector2i(slot["index"], -1)
	return Vector2i(-1, -1)


func _update_hover(point: Vector2) -> void:
	var target := _hit_target(point)
	var id := _slot_order[target.x] if target.x >= 0 else ""
	mouse_default_cursor_shape = CURSOR_POINTING_HAND if _unlocked(id) else CURSOR_ARROW
	if id == _hover:
		return
	_hover = id
	_request_artwork()
	if id.is_empty():
		slot_hovered.emit({}, Rect2())
	else:
		if _unlocked(id):
			hover_requested.emit()
		slot_hovered.emit(_slots[id]["data"], slot_rect(id))


func _clear_hover() -> void:
	if _hover.is_empty():
		return
	_hover = ""
	slot_hovered.emit({}, Rect2())
	_request_artwork()


func _leave_canvas() -> void:
	_press_target = Vector2i(-1, -1)
	_clear_hover()
	mouse_default_cursor_shape = CURSOR_ARROW


func _wheel(event: InputEventMouseButton, point: Vector2) -> void:
	if not event.pressed:
		return
	if _pressed:
		_pressed = false
		_dragging = false
		_press_target = Vector2i(-1, -1)
	_clear_hover()
	mouse_default_cursor_shape = CURSOR_ARROW
	var magnitude := event.factor if event.factor > 0.0 else 1.0
	var direction := 1.0 if event.button_index == MOUSE_BUTTON_WHEEL_UP else -1.0
	if event.ctrl_pressed or Input.is_key_pressed(KEY_CTRL):
		_zoom_at(point, pow(ZOOM_STEP, direction * magnitude))
	else:
		_pan_y(WHEEL_STEP * direction * magnitude)


func _pan_y(delta: float) -> void:
	var anchor := _origin.y
	if _pan and signf(_pan_target - _origin.y) == signf(delta):
		anchor = _pan_target
	var target := _constrained(Vector2(_origin.x, anchor + delta)).y
	if _pan and is_equal_approx(target, _pan_target):
		return
	_stop_pan()
	if is_equal_approx(_origin.y, target):
		return
	_pan_target = target
	_pan = create_tween().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	_pan.tween_method(_pan_frame, _origin.y, target, SCROLL_SECONDS)
	_pan.finished.connect(_pan_finished)


func _pan_frame(y: float) -> void:
	_apply_origin(Vector2(_origin.x, y))


func _pan_finished() -> void:
	_pan = null


func _stop_pan() -> void:
	if _pan:
		_pan.kill()
		_pan = null
	_pan_target = _origin.y


func _zoom_at(point: Vector2, factor: float) -> void:
	if factor <= 0.0:
		return
	clear_pointer()
	var previous := _zoom
	_zoom = clampf(_zoom * factor, MIN_ZOOM, MAX_ZOOM)
	if is_equal_approx(previous, _zoom):
		return
	_apply_origin(point - (point - _origin) * (_zoom / previous))
	zoom_changed.emit(_zoom)


func _apply_origin(origin: Vector2) -> void:
	_origin = _constrained(origin)
	if is_instance_valid(_world):
		_world.position = _origin
		_world.scale = Vector2.ONE * _zoom
	_request_artwork()
	_sync_scrollbar()


func _constrained(origin: Vector2) -> Vector2:
	if not _bounds.has_area():
		return Vector2.ZERO
	return Vector2(
		_constrain_axis(origin.x, size.x, _bounds.position.x, _bounds.end.x),
		_constrain_axis(origin.y, size.y, _bounds.position.y, _bounds.end.y)
	)


func _constrain_axis(offset: float, viewport: float, start: float, finish: float) -> float:
	var extent := (finish - start) * _zoom
	if extent <= viewport:
		return (viewport - extent) * 0.5 - start * _zoom
	return clampf(offset, viewport - finish * _zoom, -start * _zoom)


func _request_artwork() -> void:
	if is_instance_valid(_world):
		_world.queue_redraw()
		_muted_artwork.queue_redraw()


func _sync_scrollbar() -> void:
	if not is_instance_valid(_vertical):
		return
	var was_blocked := _vertical.is_blocking_signals()
	_vertical.set_block_signals(true)
	_vertical.max_value = maxf(_bounds.size.y * _zoom, size.y)
	_vertical.page = size.y
	_vertical.set_value_no_signal(maxf(-_origin.y - _bounds.position.y * _zoom, 0.0))
	_vertical.set_block_signals(was_blocked)


func _vertical_panned(value: float) -> void:
	clear_pointer()
	_apply_origin(Vector2(_origin.x, -value - _bounds.position.y * _zoom))


func _vertical_input(event: InputEvent) -> void:
	if not event is InputEventMouseButton:
		return
	if event.button_index == MOUSE_BUTTON_LEFT and event.pressed:
		clear_pointer()
	elif event.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]:
		var global_point: Vector2 = _vertical.get_global_transform_with_canvas() * event.position
		var point: Vector2 = get_global_transform_with_canvas().affine_inverse() * global_point
		_wheel(event, Vector2(clampf(point.x, 0.0, size.x), clampf(point.y, 0.0, size.y)))
		_vertical.accept_event()


func _viewport_resized() -> void:
	clear_pointer()
	_apply_origin(_origin)
	queue_redraw()


func _on_visibility_changed() -> void:
	if not is_visible_in_tree():
		clear_pointer()


func _draw() -> void:
	draw_rect(Rect2(Vector2.ZERO, size), PAPER)


func _draw_world() -> void:
	var visible_area := Rect2(-_origin / _zoom, size / _zoom)
	for edge: Dictionary in _links:
		if visible_area.intersects(edge["bounds"]):
			var color := FRONTIER_LINE if edge.get("frontier", false) else (RED if edge["current"] else LINE)
			_draw_link(edge["points"], color)
	for id: String in _slot_order:
		var slot: Dictionary = _slots[id]
		var rect: Rect2 = slot["rect"]
		if visible_area.intersects(rect):
			_draw_card(id, slot, rect)


func _draw_muted_artwork() -> void:
	var visible_area := Rect2(-_origin / _zoom, size / _zoom)
	for slot: Dictionary in _slots.values():
		if slot["choice_state"] == "not_chosen" and visible_area.intersects(slot["rect"]):
			var rect: Rect2 = slot["rect"]
			_muted_artwork.draw_style_box(slot["skin"], rect)
			if slot["data"]["locked"]:
				_muted_artwork.draw_texture_rect(LOCK, _lock_rect(rect), false)


func _lock_rect(rect: Rect2) -> Rect2:
	return Rect2(rect.get_center() - Vector2(18.0, 18.0), Vector2(36.0, 36.0))


func _draw_card(id: String, slot: Dictionary, rect: Rect2) -> void:
	var data: Dictionary = slot["data"]
	var rejected: bool = slot["choice_state"] == "not_chosen"
	if not rejected:
		_world.draw_style_box(slot["skin"], rect)
	var current := _is_current(data)
	if data["locked"]:
		if not rejected:
			_world.draw_texture_rect(LOCK, _lock_rect(rect), false)
	else:
		var title: TextParagraph = slot["title"]
		var title_ink := (Color.WHITE if current else MUTED_INK) if rejected else (LIGHT_TEXT if current else INK)
		title.draw(_world.get_canvas_item(), slot["title_pos"], title_ink)
		var markers: Array = _cross_links.get(id, [])
		for index in markers.size():
			var badge := _badge_rect(rect, index)
			_world.draw_rect(badge, MUTED_INK if rejected else INK)
			_world.draw_string(_font, badge.position + Vector2(5.0, 16.0), "↗", HORIZONTAL_ALIGNMENT_LEFT, -1, 16,
				Color.WHITE if rejected else LIGHT_TEXT)
	if slot.has("mark_pos"):
		var mark_color := CROSS_RED if rejected else (CHECK_GREEN_ON_DARK if current else CHECK_GREEN)
		_world.draw_string(_font, slot["mark_pos"], _mark_text(slot["choice_state"]), HORIZONTAL_ALIGNMENT_LEFT,
			-1, slot["mark_px"], mark_color)
	if id == _hover and not data["locked"]:
		var held: bool = _pressed and _press_target.x == slot["index"]
		_world.draw_rect(rect.grow(-1.0), RED, false, 2.0 if held else 1.3)
		if held:
			_world.draw_rect(rect.grow(-2.0), Color(0.27, 0.09, 0.04, 0.11))


func _badge_rect(rect: Rect2, index: int) -> Rect2:
	var column := index % 4
	var row := floori(index / 4.0)
	return Rect2(rect.end - Vector2(34.0 + column * 28.0, 29.0 + row * 24.0), Vector2(25.0, 22.0))


func _route_link(source: Rect2, destination: Rect2) -> PackedVector2Array:
	var from := source.get_center()
	var to := destination.get_center()
	if is_equal_approx(from.y, to.y):
		var direction := signf(to.x - from.x)
		from.x += direction * (source.size.x * 0.5 + 4.0)
		to.x -= direction * (destination.size.x * 0.5 + 5.0)
		return PackedVector2Array([from, to])
	var direction := signf(to.y - from.y)
	from.y += direction * (source.size.y * 0.5 + 5.0)
	to.y -= direction * (destination.size.y * 0.5 + 6.0)
	if absf(to.y - from.y) <= ROW_PITCH - CARD_HEIGHT:
		if is_equal_approx(from.x, to.x):
			return PackedVector2Array([from, to])
		var middle := (from.y + to.y) * 0.5
		return PackedVector2Array([from, Vector2(from.x, middle), Vector2(to.x, middle), to])
	var exit_y := from.y + direction * 17.0
	var enter_y := to.y - direction * 17.0
	var corridor := _free_lane((from.x + to.x) * 0.5, minf(exit_y, enter_y), maxf(exit_y, enter_y))
	return PackedVector2Array([from, Vector2(from.x, exit_y), Vector2(corridor, exit_y),
			Vector2(corridor, enter_y), Vector2(to.x, enter_y), to])


func _free_lane(preferred: float, top: float, bottom: float) -> float:
	var blockers: Array[Rect2] = []
	var candidates: Array[float] = [preferred]
	for slot: Dictionary in _slots.values():
		var rect: Rect2 = slot["rect"]
		if rect.end.y <= top or rect.position.y >= bottom:
			continue
		blockers.append(rect.grow(9.0))
		candidates.append(rect.position.x - 16.0)
		candidates.append(rect.end.x + 16.0)
	candidates.sort_custom(func(a: float, b: float) -> bool: return absf(a - preferred) < absf(b - preferred))
	for x: float in candidates:
		if not blockers.any(func(rect: Rect2) -> bool: return x >= rect.position.x and x <= rect.end.x):
			return x
	return preferred


func _link_bounds(points: PackedVector2Array) -> Rect2:
	var bounds := Rect2(points[0], Vector2.ZERO)
	for point: Vector2 in points:
		bounds = bounds.expand(point)
	return bounds.grow(9.0)


func _draw_link(points: PackedVector2Array, color: Color) -> void:
	_world.draw_polyline(points, color, 1.8, true)
	var tip := points[-1]
	var arrow := (tip - points[-2]).normalized() * 7.0
	_world.draw_colored_polygon(PackedVector2Array([
		tip, tip - arrow + arrow.orthogonal() * 0.55, tip - arrow - arrow.orthogonal() * 0.55
	]), color)


func _bar_box(fill: Color, border: Color) -> StyleBoxFlat:
	var box := StyleBoxFlat.new()
	box.bg_color = fill
	box.border_color = border
	box.set_border_width_all(1)
	box.set_corner_radius_all(3)
	return box
