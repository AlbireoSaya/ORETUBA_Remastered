extends Control

signal stage_selected(stage: String)

const Story = preload("res://story.gd")
const NodePreview = preload("res://node_preview.gd")
const CURRENT_COLOR := Color(1.0, 0.8, 0.61)
const VISITED_COLOR := Color(0.66, 0.84, 0.79)
const UNSEEN_COLOR := Color(0.65, 0.68, 0.73)
const MIN_ZOOM := 0.58
const MAX_ZOOM := 2.5
const ZOOM_STEP := 1.16
const DRAG_THRESHOLD := 8.0

@export var current_style: StyleBox
@export var visited_style: StyleBox
@export var unseen_style: StyleBox

@onready var close_button: Button = $Card/Close
@onready var card: Panel = $Card
@onready var map_view: Control = $Card/Viewport
@onready var board: Control = $Card/Viewport/Canvas
@onready var links: Control = $Card/Viewport/Canvas/Links
@onready var vertical: VScrollBar = $Card/ScrollVertical
@onready var horizontal: HScrollBar = $Card/ScrollHorizontal
@onready var confirmation: Control = $Confirm
@onready var yes: Button = $Confirm/Card/Yes
@onready var no: Button = $Confirm/Card/No
@onready var tiles := {
	"Common": $Card/Viewport/Canvas/Common,
	"Fork": $Card/Viewport/Canvas/Fork,
	"Alley": $Card/Viewport/Canvas/Alley,
	"Station": $Card/Viewport/Canvas/Station,
	"AlleyEnd": $Card/Viewport/Canvas/AlleyEnd,
	"StationEnd": $Card/Viewport/Canvas/StationEnd,
}

var _current := ""
var _visited: Dictionary = {}
var _pointer_down := false
var _dragging := false
var _press_point := Vector2.ZERO
var _press_origin := Vector2.ZERO
var _press_stage := ""
var _pending_stage := ""
var _preview_stage := ""
var _preview: NodePreview


func _ready() -> void:
	_preview = NodePreview.new()
	_preview.name = "Preview"
	add_child(_preview)
	move_child(_preview, confirmation.get_index())
	get_window().mouse_exited.connect(_hide_preview)
	yes.pressed.connect(_confirm_jump)
	no.pressed.connect(cancel_confirmation)
	links.draw.connect(_draw_links)
	for stage: String in tiles:
		var tile: Button = tiles[stage]
		tile.pressed.connect(_request_jump.bind(stage))
	var alley_title: Label = tiles["Alley"].get_node("Title")
	var station_title: Label = tiles["Station"].get_node("Title")
	alley_title.text = Story.ROUTES[Story.ROUTE_ORDER[0]]["choice"]
	station_title.text = Story.ROUTES[Story.ROUTE_ORDER[1]]["choice"]
	map_view.resized.connect(_constrain_board)
	horizontal.value_changed.connect(_set_horizontal_pan)
	vertical.value_changed.connect(_set_vertical_pan)
	_refresh()


func mark_current(stage: String) -> void:
	if _current == stage:
		return
	_current = stage
	_visited[stage] = true
	_refresh()


func can_jump_to(stage: String) -> bool:
	return _visited.has(stage)


func _request_jump(stage: String) -> void:
	if confirm_open() or not can_jump_to(stage):
		return
	_pending_stage = stage
	_hide_preview()
	clear_drag()
	confirmation.show()
	no.grab_focus()


func confirm_open() -> bool:
	return confirmation.visible


func cancel_confirmation() -> void:
	if not confirm_open():
		return
	_pending_stage = ""
	confirmation.hide()
	close_button.grab_focus()


func _confirm_jump() -> void:
	var stage := _pending_stage
	cancel_confirmation()
	if can_jump_to(stage):
		stage_selected.emit(stage)


func open() -> void:
	show()
	close_transients()
	_constrain_board()
	close_button.grab_focus()


func close_transients() -> void:
	clear_drag()
	_hide_preview()
	cancel_confirmation()


func clear_drag() -> void:
	_pointer_down = false
	_dragging = false
	_press_stage = ""


func handle_pointer(event: InputEvent) -> bool:
	var pointer := event as InputEventMouse
	if pointer == null or confirm_open():
		return false

	var point := map_view.get_global_transform_with_canvas().affine_inverse() * pointer.position
	var inside := Rect2(Vector2.ZERO, map_view.size).has_point(point)
	var left_held := (pointer.button_mask & MOUSE_BUTTON_MASK_LEFT) != 0
	if event is InputEventMouseMotion:
		if not _pointer_down:
			_update_preview(point, inside and not left_held)
			return false
		_move_drag(point)
		if _dragging or not inside or _stage_at(point) != _preview_stage:
			_hide_preview()
		return true

	var button := event as InputEventMouseButton
	if button == null:
		return false
	match button.button_index:
		MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN:
			if inside or _over_scrollbar(pointer.position):
				if button.pressed:
					var steps := button.factor if button.factor > 0.0 else 1.0
					var zoom_in := button.button_index == MOUSE_BUTTON_WHEEL_UP
					_zoom_at(point.clamp(Vector2.ZERO, map_view.size), steps if zoom_in else -steps)
					if _pointer_down:
						_press_point = point
						_press_origin = board.position
						_dragging = true
					_update_preview(point, inside and not _pointer_down and not left_held)
				return true
		MOUSE_BUTTON_LEFT:
			if button.pressed and inside:
				_pointer_down = true
				_dragging = false
				_press_point = point
				_press_origin = board.position
				_press_stage = _stage_at(point)
				if _press_stage != _preview_stage:
					_hide_preview()
				return true
			if button.pressed:
				_hide_preview()
			if not button.pressed and _pointer_down:
				_release_pointer(point, inside)
				return true
	return false


func _update_preview(point: Vector2, inside: bool) -> void:
	var stage := _stage_at(point) if inside else ""
	if stage.is_empty():
		_hide_preview()
		return
	_position_preview(stage)
	if _preview_stage == stage:
		return
	_preview_stage = stage
	_preview.start(stage, can_jump_to(stage))


func _hide_preview() -> void:
	if _preview_stage.is_empty():
		return
	_preview_stage = ""
	_preview.stop()


func _position_preview(stage: String) -> void:
	var map_area := Rect2(card.position + map_view.position, map_view.size)
	var target := _visible_tile_rect(stage, map_area)
	var preview_size := NodePreview.PREVIEW_SIZE
	var center := target.get_center()
	var gap := 14.0
	var candidates := [
		Vector2(target.end.x + gap, center.y - preview_size.y * 0.5),
		Vector2(target.position.x - preview_size.x - gap, center.y - preview_size.y * 0.5),
		Vector2(center.x - preview_size.x * 0.5, target.end.y + gap),
		Vector2(center.x - preview_size.x * 0.5, target.position.y - preview_size.y - gap),
	]
	var low := Vector2(gap, map_area.position.y)
	var high := size - preview_size - Vector2.ONE * gap
	var best_cost := INF
	for candidate: Vector2 in candidates:
		var placement := candidate.clamp(low, high)
		var rect := Rect2(placement, preview_size)
		var cost := rect.intersection(target).get_area() * 5.0
		for other: String in tiles:
			if other != stage:
				cost += rect.intersection(_visible_tile_rect(other, map_area)).get_area()
		if cost < best_cost:
			best_cost = cost
			_preview.position = placement


func _visible_tile_rect(stage: String, map_area: Rect2) -> Rect2:
	var tile: Rect2 = tiles[stage].get_rect()
	var top_left := map_area.position + board.position + tile.position * board.scale
	return Rect2(top_left, tile.size * board.scale).intersection(map_area)


func _over_scrollbar(point: Vector2) -> bool:
	for bar: ScrollBar in [horizontal, vertical]:
		var local := bar.get_global_transform_with_canvas().affine_inverse() * point
		if Rect2(Vector2.ZERO, bar.size).has_point(local):
			return true
	return false


func _move_drag(point: Vector2) -> void:
	var delta := point - _press_point
	if not _dragging and delta.length() < DRAG_THRESHOLD:
		return
	_dragging = true
	_move_board(_press_origin + delta)


func _release_pointer(point: Vector2, inside: bool) -> void:
	var stage := _press_stage
	var clicked := inside and not _dragging and (point - _press_point).length() < DRAG_THRESHOLD
	clear_drag()
	if clicked and can_jump_to(stage) and stage == _stage_at(point):
		var tile: Button = tiles[stage]
		tile.pressed.emit()


func _stage_at(point: Vector2) -> String:
	var board_point := (point - board.position) / board.scale.x
	for stage: String in tiles:
		if tiles[stage].get_rect().has_point(board_point):
			return stage
	return ""


func _zoom_at(point: Vector2, steps: float) -> void:
	var old_scale := board.scale.x
	var new_scale := clampf(old_scale * pow(ZOOM_STEP, steps), MIN_ZOOM, MAX_ZOOM)
	if is_equal_approx(old_scale, new_scale):
		return
	var anchor := (point - board.position) / old_scale
	board.scale = Vector2.ONE * new_scale
	_move_board(point - anchor * new_scale)


func _constrain_board() -> void:
	_move_board(board.position)


func _move_board(position: Vector2) -> void:
	var extent := board.size * board.scale
	var remaining := map_view.size - extent
	for axis in [Vector2.AXIS_X, Vector2.AXIS_Y]:
		if remaining[axis] >= 0.0:
			position[axis] = remaining[axis] * 0.5
		else:
			position[axis] = clampf(position[axis], remaining[axis], 0.0)
	board.position = position

	_set_scroll_range(horizontal, extent.x, map_view.size.x, position.x)
	_set_scroll_range(vertical, extent.y, map_view.size.y, position.y)


func _set_scroll_range(bar: ScrollBar, extent: float, page_size: float, position: float) -> void:
	bar.set_block_signals(true)
	bar.max_value = maxf(extent, page_size)
	bar.page = page_size
	bar.set_value_no_signal(maxf(-position, 0.0))
	bar.set_block_signals(false)


func _set_horizontal_pan(value: float) -> void:
	if horizontal.max_value > horizontal.page:
		board.position.x = -value


func _set_vertical_pan(value: float) -> void:
	if vertical.max_value > vertical.page:
		board.position.y = -value


func _refresh() -> void:
	for stage: String in tiles:
		var tile: Button = tiles[stage]
		var status: Label = tile.get_node("Status")
		tile.disabled = not can_jump_to(stage)
		tile.mouse_default_cursor_shape = CURSOR_ARROW if tile.disabled else CURSOR_POINTING_HAND
		tile.add_theme_stylebox_override("disabled", unseen_style)
		if stage == _current:
			tile.add_theme_stylebox_override("normal", current_style)
			status.add_theme_color_override("font_color", CURRENT_COLOR)
			status.text = "当前位置"
		elif _visited.has(stage):
			tile.add_theme_stylebox_override("normal", visited_style)
			status.add_theme_color_override("font_color", VISITED_COLOR)
			status.text = "已走过"
		else:
			tile.add_theme_stylebox_override("normal", unseen_style)
			status.add_theme_color_override("font_color", UNSEEN_COLOR)
			status.text = "待探索"

	_set_ending_title("AlleyEnd", Story.ROUTE_ORDER[0])
	_set_ending_title("StationEnd", Story.ROUTE_ORDER[1])
	links.queue_redraw()


func _set_ending_title(stage: String, route: String) -> void:
	var title: Label = tiles[stage].get_node("Title")
	title.text = Story.ROUTES[route]["ending"] if _visited.has(stage) else "结局未揭晓"


func _draw_links() -> void:
	_draw_link("Common", "Fork")
	_draw_link("Fork", "Alley")
	_draw_link("Fork", "Station")
	_draw_link("Alley", "AlleyEnd")
	_draw_link("Station", "StationEnd")


func _draw_link(source: String, destination: String) -> void:
	var upper: Rect2 = tiles[source].get_rect()
	var lower: Rect2 = tiles[destination].get_rect()
	var start := Vector2(upper.get_center().x, upper.end.y)
	var finish := Vector2(lower.get_center().x, lower.position.y)
	var bend_y := (start.y + finish.y) * 0.5
	var ink := Color(0.37, 0.42, 0.49)
	if destination == _current:
		ink = CURRENT_COLOR
	elif _visited.has(destination):
		ink = VISITED_COLOR

	links.draw_polyline(PackedVector2Array([
		start, Vector2(start.x, bend_y), Vector2(finish.x, bend_y), finish,
	]), ink, 2.0, true)
	links.draw_polyline(PackedVector2Array([
		finish + Vector2(-4, -7), finish, finish + Vector2(4, -7),
	]), ink, 2.0, true)
