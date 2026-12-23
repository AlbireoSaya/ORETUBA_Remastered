extends Control

signal slot_hovered(slot: Dictionary, anchor: Rect2)
signal slot_selected(slot: Dictionary)
signal cross_requested(page_id: String, node_id: String)

const NODE_SIZE := Vector2(106.0, 48.0)
const CELL := Vector2(132.0, 76.0)
const MARGIN := Vector2(23.0, 25.0)
const MIN_ZOOM := 0.64
const MAX_ZOOM := 2.4
const DRAG_THRESHOLD := 7.0
const WARM := Color(1.0, 0.84, 0.68)
const MUTED := Color(0.48, 0.52, 0.59)

var _slots: Dictionary = {}
var _links: Array = []
var _cross_links: Dictionary = {}
var _content_extent := Vector2.ZERO
var _origin := Vector2.ZERO
var _zoom := 1.0
var _hover := ""
var _press := Vector2.ZERO
var _press_origin := Vector2.ZERO
var _press_slot := ""
var _pressed := false
var _dragging := false
var _style_seen: StyleBoxFlat
var _style_locked: StyleBoxFlat
var _style_hover: StyleBoxFlat
var _style_live: StyleBoxFlat
var _style_cross: StyleBoxFlat
var _current_id := ""
var _vertical: VScrollBar


func _ready() -> void:
	clip_contents = true
	mouse_filter = Control.MOUSE_FILTER_STOP
	_style_seen = _style(Color(0.11, 0.18, 0.20), Color(0.41, 0.67, 0.65))
	_style_locked = _style(Color(0.080, 0.100, 0.138), Color(0.21, 0.26, 0.33))
	_style_hover = _style(Color(0.21, 0.23, 0.27), WARM)
	_style_live = _style(Color(0.18, 0.16, 0.16), Color(0.95, 0.7, 0.5))
	_style_cross = _style(Color(0.14, 0.22, 0.24), Color(0.46, 0.72, 0.69))
	mouse_exited.connect(clear_pointer)
	resized.connect(func() -> void:
		_constrain()
		queue_redraw()
	)


func set_view(projection: Dictionary, camera: Dictionary, current_id: String) -> void:
	clear_pointer()
	_slots.clear()
	_cross_links.clear()
	_content_extent = Vector2.ZERO
	_current_id = current_id
	for slot: Dictionary in projection.get("placements", []):
		var origin := Vector2(slot["column"], slot["row"]) * CELL + MARGIN
		var rect := Rect2(origin, NODE_SIZE)
		_slots[slot["slot_id"]] = {"data": slot, "rect": rect}
		_content_extent = _content_extent.max(rect.end + MARGIN)
	_links = projection.get("links", [])
	for link: Dictionary in projection.get("cross_links", []):
		var id: String = link["from_slot"]
		if not _cross_links.has(id):
			_cross_links[id] = []
		_cross_links[id].append(link)
	_zoom = camera.get("zoom", 1.0)
	var anchor_x := float(projection.get("primary_column", 0)) * CELL.x + MARGIN.x + NODE_SIZE.x * 0.5
	_origin = camera.get("origin", Vector2(size.x * 0.5 - anchor_x * _zoom, 0))
	_constrain()
	queue_redraw()


func camera() -> Dictionary:
	return {"zoom": _zoom, "origin": _origin}


func bind_vertical_scrollbar(bar: VScrollBar) -> void:
	_vertical = bar
	bar.focus_mode = Control.FOCUS_NONE
	bar.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	bar.mouse_force_pass_scroll_events = false
	bar.step = 0.0
	var track := _style(Color(0.07, 0.095, 0.13), Color(0.35, 0.38, 0.46), 7)
	var thumb := _style(Color(0.31, 0.37, 0.44), Color(0.51, 0.55, 0.61), 7)
	var active := _style(Color(0.49, 0.44, 0.39), Color(0.93, 0.76, 0.60), 7)
	bar.add_theme_stylebox_override("scroll", track)
	bar.add_theme_stylebox_override("scroll_focus", track)
	bar.add_theme_stylebox_override("grabber", thumb)
	bar.add_theme_stylebox_override("grabber_highlight", active)
	bar.add_theme_stylebox_override("grabber_pressed", active)
	bar.mouse_entered.connect(clear_pointer)
	bar.gui_input.connect(_vertical_input)
	bar.value_changed.connect(_vertical_panned)
	_constrain()


func zoom_by(factor: float) -> void:
	_zoom_at(size * 0.5, factor)


func focus_node(node_id: String) -> void:
	for slot: Dictionary in _slots.values():
		if slot["data"].get("node_id") != node_id:
			continue
		var rect: Rect2 = slot["rect"]
		clear_pointer()
		_origin = size * 0.5 - rect.get_center() * _zoom
		_constrain()
		queue_redraw()
		return


func slot_rect(slot_id: String) -> Rect2:
	if not _slots.has(slot_id):
		return Rect2()
	var rect: Rect2 = _slots[slot_id]["rect"]
	return Rect2(_origin + rect.position * _zoom, rect.size * _zoom)


func clear_pointer() -> void:
	_pressed = false
	_dragging = false
	_press_slot = ""
	_clear_hover()


func _gui_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion:
		if _pressed:
			if not _dragging and event.position.distance_to(_press) >= DRAG_THRESHOLD:
				_dragging = true
				_clear_hover()
			if _dragging:
				_origin = _press_origin + event.position - _press
				_constrain()
				queue_redraw()
		else:
			_update_hover(event.position)
		accept_event()
		return
	if not event is InputEventMouseButton:
		return
	match event.button_index:
		MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN:
			if event.pressed:
				var factor := pow(1.15, maxf(1.0, event.factor))
				_zoom_at(event.position, factor if event.button_index == MOUSE_BUTTON_WHEEL_UP else 1.0 / factor)
				if _pressed:
					_press = event.position
					_press_origin = _origin
					_dragging = true
				else:
					_update_hover(event.position)
			accept_event()
		MOUSE_BUTTON_LEFT:
			if event.pressed:
				_pressed = true
				_dragging = false
				_press = event.position
				_press_origin = _origin
				_press_slot = _hit_slot(_press)
			elif _pressed:
				var click := not _dragging and not _press_slot.is_empty() and _press_slot == _hit_slot(event.position)
				_pressed = false
				_dragging = false
				_press_slot = ""
				if click:
					_select_at(event.position)
				_update_hover(event.position)
			accept_event()


func _zoom_at(point: Vector2, factor: float) -> void:
	var old_zoom := _zoom
	_zoom = clampf(_zoom * factor, MIN_ZOOM, MAX_ZOOM)
	_origin = point - (point - _origin) * (_zoom / old_zoom)
	_clear_hover()
	_constrain()
	queue_redraw()


func _constrain() -> void:
	var extent := _content_extent * _zoom
	var remaining := size - extent
	_origin.x = remaining.x * 0.5 if remaining.x >= 0.0 else clampf(_origin.x, remaining.x, 0.0)
	_origin.y = remaining.y * 0.5 if remaining.y >= 0.0 else clampf(_origin.y, remaining.y, 0.0)
	if _vertical == null:
		return
	_vertical.set_block_signals(true)
	_vertical.max_value = maxf(extent.y, size.y)
	_vertical.page = size.y
	_vertical.set_value_no_signal(maxf(-_origin.y, 0.0))
	_vertical.set_block_signals(false)


func _vertical_panned(value: float) -> void:
	clear_pointer()
	_origin.y = -value
	_constrain()
	queue_redraw()


func _vertical_input(event: InputEvent) -> void:
	if not event is InputEventMouseButton or event.button_index not in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]:
		return
	if event.pressed:
		var factor := pow(1.15, maxf(1.0, event.factor))
		var point := Vector2(size.x, clampf(event.position.y, 0.0, size.y))
		_zoom_at(point, factor if event.button_index == MOUSE_BUTTON_WHEEL_UP else 1.0 / factor)
	_vertical.accept_event()


func _hit_slot(point: Vector2) -> String:
	if not Rect2(Vector2.ZERO, size).has_point(point):
		return ""
	for slot_id: String in _slots:
		if slot_rect(slot_id).has_point(point):
			return slot_id
	return ""


func _update_hover(point: Vector2) -> void:
	var id := _hit_slot(point)
	if id == _hover:
		return
	_hover = id
	queue_redraw()
	var target: Dictionary = _slots.get(id, {})
	slot_hovered.emit(target.get("data", {}), slot_rect(id))


func _clear_hover() -> void:
	if _hover.is_empty():
		return
	_hover = ""
	queue_redraw()
	slot_hovered.emit({}, Rect2())


func _select_at(point: Vector2) -> void:
	var slot_id := _hit_slot(point)
	if slot_id.is_empty():
		return
	var rect := slot_rect(slot_id)
	var links: Array = _cross_links.get(slot_id, [])
	for index in links.size():
		if _badge_rect(rect, index).has_point(point):
			cross_requested.emit(links[index]["to_page"], links[index]["to_node"])
			return
	slot_selected.emit(_slots[slot_id]["data"])


func _draw() -> void:
	var clip := Rect2(Vector2.ZERO, size)
	draw_rect(clip, Color(0.048, 0.063, 0.09))
	_draw_grid()
	for link: Dictionary in _links:
		_draw_link(slot_rect(link["from_slot"]), slot_rect(link["to_slot"]))
	var font := get_theme_default_font()
	for id: String in _slots:
		var rect := slot_rect(id)
		if not clip.intersects(rect):
			continue
		var slot: Dictionary = _slots[id]["data"]
		if slot["locked"]:
			draw_style_box(_style_hover if id == _hover else _style_locked, rect)
			_draw_lock(rect.get_center())
			continue
		var style := _style_seen
		if id == _hover:
			style = _style_hover
		elif slot["node_id"] == _current_id:
			style = _style_live
		draw_style_box(style, rect)
		var left := rect.position.x + 7.0 * _zoom
		var name_size := maxi(10, roundi(15.0 * _zoom))
		var source_size := maxi(8, roundi(11.0 * _zoom))
		var caption := _ellipsize(font, slot["title"], rect.size.x - 14.0 * _zoom, name_size)
		draw_string(font, Vector2(left, rect.position.y + 22.0 * _zoom), caption,
			HORIZONTAL_ALIGNMENT_LEFT, -1.0, name_size, Color(0.94, 0.91, 0.85))
		draw_string(font, Vector2(left, rect.position.y + 37.0 * _zoom), str(slot["node_id"]).get_slice(":", 0),
			HORIZONTAL_ALIGNMENT_LEFT, -1.0, source_size, WARM)
		var links: Array = _cross_links.get(id, [])
		for index in links.size():
			var badge := _badge_rect(rect, index)
			draw_style_box(_style_cross, badge)
			draw_string(font, badge.position + Vector2(4.0, 10.5) * _zoom, "↗",
				HORIZONTAL_ALIGNMENT_LEFT, -1.0, source_size, Color(0.75, 0.94, 0.90))


func _draw_grid() -> void:
	var span := 30.0 * _zoom
	var grid_color := Color(0.22, 0.27, 0.32, 0.33)
	for index in range(ceili(size.x / span) + 1):
		var x := fposmod(_origin.x, span) + index * span
		draw_line(Vector2(x, 0), Vector2(x, size.y), grid_color)
	for index in range(ceili(size.y / span) + 1):
		var y := fposmod(_origin.y, span) + index * span
		draw_line(Vector2(0, y), Vector2(size.x, y), grid_color)


func _draw_link(source: Rect2, destination: Rect2) -> void:
	var first := source.get_center()
	var last := destination.get_center()
	var diff := last - first
	var sign_x := signf(diff.x)
	var sign_y := signf(diff.y)
	var bend: PackedVector2Array
	if is_zero_approx(diff.y):
		first.x += sign_x * source.size.x * 0.5
		last.x -= sign_x * destination.size.x * 0.5
		var middle := (first.x + last.x) * 0.5
		bend = PackedVector2Array([first, Vector2(middle, first.y), Vector2(middle, last.y), last])
	else:
		first.y += sign_y * source.size.y * 0.5
		last.y -= sign_y * destination.size.y * 0.5
		var middle := (first.y + last.y) * 0.5
		bend = PackedVector2Array([first, Vector2(first.x, middle), Vector2(last.x, middle), last])
	var color := Color(0.43, 0.67, 0.65, 0.85)
	draw_polyline(bend, color, maxf(1.25, 1.8 * _zoom), true)
	var arrow := (last - bend[2]).normalized() * 6.5 * _zoom
	draw_colored_polygon(PackedVector2Array([last, last - arrow + arrow.orthogonal() * 0.65,
		last - arrow - arrow.orthogonal() * 0.65]), color)


func _draw_lock(center: Vector2) -> void:
	var shackle_center := center - Vector2(0, 4) * _zoom
	draw_arc(shackle_center, 5.0 * _zoom, PI, TAU, 13, MUTED, 1.5, true)
	draw_rect(Rect2(center - Vector2(7, 4) * _zoom, Vector2(14, 11) * _zoom), MUTED, false, 1.5)


func _badge_rect(rect: Rect2, index: int) -> Rect2:
	return Rect2(rect.end - Vector2(21.0 + index * 17.0, 19.0) * _zoom, Vector2(16.0, 14.0) * _zoom)


func _ellipsize(font: Font, caption: String, width: float, font_size: int) -> String:
	if font.get_string_size(caption, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x <= width:
		return caption
	var trimmed := caption
	while not trimmed.is_empty():
		trimmed = trimmed.left(-1)
		if font.get_string_size(trimmed + "…", HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x <= width:
			break
	return trimmed + "…"


func _style(fill: Color, outline: Color, radius: int = 6) -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = fill
	style.border_color = outline
	style.set_border_width_all(1)
	style.set_corner_radius_all(radius)
	return style
