extends Control
## A transient overview of the geometry already drawn by the flowchart.

const DISPLAY_SECONDS := 1.5
const PADDING := 18.0
const PANEL_FILL := Color("#f8fbf1d6")
const PANEL_RIM := Color("#7a97aa")
const MAP_CARD := Color("#406a90")
const MUTED_CARD := Color("#66615b")
const LOCKED_CARD := Color("#96836b")
const CURRENT_CARD := Color("#ad3746")
const VIEW_FILL := Color(0.92, 0.60, 0.18, 0.16)
const VIEW_RIM := Color("#ad3746")

var pinned := false
var _panel := StyleBoxFlat.new()
var _hide_timer: Timer
var _bounds := Rect2()
var _view := Rect2()
var _cards: Dictionary = {}
var _paths: Array[Dictionary] = []
var _row_pitch := 0.0


func _ready() -> void:
	# It is a single painted control. The timer adds no GUI targets.
	mouse_filter = MOUSE_FILTER_IGNORE
	focus_mode = FOCUS_NONE
	_panel.bg_color = PANEL_FILL
	_panel.border_color = PANEL_RIM
	_panel.set_border_width_all(1)
	_panel.set_corner_radius_all(2)
	_hide_timer = Timer.new()
	_hide_timer.one_shot = true
	_hide_timer.ignore_time_scale = true
	_hide_timer.timeout.connect(func() -> void:
		if not pinned:
			dismiss())
	add_child(_hide_timer)
	resized.connect(queue_redraw)
	hide()


func reveal(geometry: Dictionary, viewport: Rect2) -> void:
	set_map(geometry, viewport)
	if not _bounds.has_area():
		dismiss()
		return
	show()
	_hide_timer.start(DISPLAY_SECONDS)


func dismiss() -> void:
	pinned = false
	_hide_timer.stop()
	hide()
	_bounds = Rect2()
	_view = Rect2()
	_cards = {}
	_paths = []


func set_map(geometry: Dictionary, viewport: Rect2) -> void:
	_bounds = geometry["bounds"]
	_cards = geometry["cards"]
	_paths = geometry["paths"]
	_row_pitch = geometry["row_pitch"]
	set_viewport_rect(viewport)


func set_viewport_rect(viewport: Rect2) -> void:
	_view = viewport
	queue_redraw()


func _map_transform() -> Transform2D:
	var inset := minf(PADDING, minf(size.x, size.y) * 0.1)
	var usable := size - Vector2.ONE * inset * 2.0
	var limits := usable / _bounds.size
	var fit := minf(limits.x, limits.y)
	# Widen a very thin axis to keep branches distinguishable. The viewport and
	# every original point use the same transform, including in long directories.
	var map_scale := Vector2(fit, fit).max(limits * Vector2(0.32, 0.50))
	var center := size * 0.5
	if map_scale.y * _row_pitch < 1.0:
		# Align a dense central column to a pixel center instead of splitting it across two columns.
		center.x = floorf(center.x) + 0.5
	return Transform2D(Vector2(map_scale.x, 0.0), Vector2(0.0, map_scale.y),
		center - _bounds.get_center() * map_scale)


func _draw() -> void:
	if not _bounds.has_area() or size.x <= 0.0 or size.y <= 0.0:
		return
	draw_style_box(_panel, Rect2(Vector2.ZERO, size))
	var transform := _map_transform()
	var visible := _bounds.intersection(_view)
	var frame := transform * visible
	if visible.has_area():
		draw_rect(frame, VIEW_FILL)
	var row_spacing := transform.y.y * _row_pitch
	var thin_stroke_scale := clampf(row_spacing * 0.26, 0.30, 0.66)
	for active: bool in [false, true]:
		for edge: Dictionary in _paths:
			if (edge.get("active") == true) == active:
				_draw_edge(edge, transform, thin_stroke_scale)
	# Dense routes can place consecutive chapters only a pixel apart.
	var radius := clampf(row_spacing * 0.53, 0.55, 2.2)
	for card: Dictionary in _cards.values():
		var color := MAP_CARD
		if card["current"]:
			color = CURRENT_CARD
		elif card["muted"]:
			color = MUTED_CARD
		elif card["locked"]:
			color = LOCKED_CARD
		draw_circle(transform * card["center"], radius, color, true, -1.0, true)
	if visible.has_area():
		draw_rect(frame, VIEW_RIM, false, 1.5)


func _draw_edge(edge: Dictionary, transform: Transform2D, thin_stroke_scale: float) -> void:
	# Keep the main graph's bends. Extend only the ends, where chapter cards
	# have become dots and the line would otherwise stop short of its chapter.
	var path := PackedVector2Array([transform * _cards[edge["from_slot"]]["center"]])
	for point: Vector2 in edge["points"]:
		path.append(transform * point)
	path.append(transform * _cards[edge["to_slot"]]["center"])
	var color: Color = edge["color"]
	var emphasized: bool = edge.get("active") == true or edge["dashed"]
	var width := float(edge["width"]) * (0.66 if emphasized else thin_stroke_scale)
	if edge["dashed"]:
		for i in range(1, path.size()):
			var length := path[i - 1].distance_to(path[i])
			if length > 0.0:
				draw_dashed_line(path[i - 1], path[i], color, width, clampf(length / 3.0, 0.65, 2.8), true, true)
	else:
		draw_polyline(path, color, width, true)
