extends Control
## Flowchart frame used by the independent demo and by a projected route provider.

signal closed
signal hover_requested
signal down_requested
signal active_page_changed(page_id: String)
signal slot_requested(slot: Dictionary)
signal slot_hovered(slot: Dictionary, anchor: Rect2)

const FlowCanvas = preload("res://flowchart/flow_canvas.gd")
const FlowData = preload("res://flowchart/flow_data.gd")
const SystemButton = preload("res://system/system_button.gd")
const ROUTE_ART := {
	"asuka": preload("res://flowchart/art/routes/asuka.png"),
	"kyo": preload("res://flowchart/art/routes/kyo.png"),
	"hiyoko": preload("res://flowchart/art/routes/hiyoko.png"),
	"naru": preload("res://flowchart/art/routes/naru.png"),
	"ai": preload("res://flowchart/art/routes/ai.png"),
	"kobato": preload("res://flowchart/art/routes/kobato.png"),
	"misaki": preload("res://flowchart/art/routes/misaki.png"),
}
const INK := Color("#1c304a")
const RED := Color("#a64131")
const MUTED := Color("#716455")
const PAPER := Color("#fbf3e3")
const BORDER := Color("#a29483")
const VIEWPORT_AREA := Rect2(25, 117, 967, 681)

var _provider: Object
var _canvas: Control
var _route_bar: Control
var _zoom: Label
var _locate: Button
var _active_page := ""
var _page_cameras := {}
var _route_buttons := {}
var _route_marks := {}
var _route_indicators := {}
var _body_font := SystemFont.new()
var _bold_font := SystemFont.new()


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	mouse_force_pass_scroll_events = false
	_body_font.font_names = PackedStringArray(["Microsoft YaHei", "Microsoft YaHei UI", "Noto Sans CJK SC", "SimHei"])
	_bold_font.font_names = _body_font.font_names
	_bold_font.font_weight = 700
	if not _provider:
		_provider = FlowData.new()
	_build_frame()
	_build_routes()
	hide()


func set_flow_data(provider: Object) -> void:
	if provider == _provider:
		if is_node_ready() and _route_buttons.is_empty():
			_build_routes()
		return
	_provider = provider
	_active_page = ""
	_page_cameras.clear()
	if is_node_ready():
		_build_routes()
		if is_open():
			open_flow()


func open_flow(preferred_page: String = "") -> void:
	if _route_buttons.is_empty():
		return
	var target := preferred_page
	var reopening := not is_open()
	if target.is_empty():
		target = _active_page if not _active_page.is_empty() else str(_provider.current_page_id())
	if not _route_buttons.has(target):
		target = str(_route_buttons.keys().front())
	show()
	if reopening or target != _active_page:
		_show_page(target)


func close() -> void:
	if not is_open():
		return
	_remember_camera()
	clear_pointer()
	var focus := get_viewport().gui_get_focus_owner()
	if focus and is_ancestor_of(focus):
		focus.release_focus()
	hide()


func cancel() -> void:
	if is_open():
		close()
		closed.emit()


func is_open() -> bool:
	return is_visible_in_tree()


func active_page_id() -> String:
	return _active_page


func refresh_page() -> void:
	if not _active_page.is_empty():
		_show_page(_active_page)


func clear_pointer() -> void:
	if _canvas:
		_canvas.clear_pointer()


func _build_frame() -> void:
	_patch(Rect2(0, 0, 1280, 960), Color("#e6dbcb"))
	_panel(Rect2(24, 24, 1232, 912), _flat(Color("#f8f0e1"), Color("#b1a48e"), 1, 0))
	_patch(Rect2(1013, 26, 241, 804), Color("#f0e5d3"))
	_patch(Rect2(1012, 25, 1, 806), Color("#cabc9f"))
	_patch(Rect2(49, 116, 1184, 1), Color("#b5a88e"))
	_patch(Rect2(54, 58, 4, 36), RED)
	_label("流程图", Rect2(72, 46, 233, 58), 39, true)
	_label("路线", Rect2(1032, 55, 203, 40), 25, true)

	_canvas = FlowCanvas.new()
	_canvas.name = "Graph"
	_canvas.position = VIEWPORT_AREA.position
	_canvas.size = VIEWPORT_AREA.size
	add_child(_canvas)
	_canvas.zoom_changed.connect(_update_zoom)
	_canvas.slot_selected.connect(func(slot: Dictionary) -> void: slot_requested.emit(slot))
	_canvas.slot_hovered.connect(_forward_slot_hover)
	_canvas.cross_requested.connect(_browse_cross_link)
	_canvas.hover_requested.connect(hover_requested.emit)
	_canvas.down_requested.connect(down_requested.emit)
	var scroll := VScrollBar.new()
	scroll.name = "GraphVerticalScroll"
	scroll.position = Vector2(993, 135)
	scroll.size = Vector2(11, 649)
	add_child(scroll)
	_canvas.bind_vertical_scrollbar(scroll)
	_patch(Rect2(49, 800, 936, 1), Color("#dacdb6"))
	_label("滚轮上下滚动　·　Ctrl + 滚轮缩放", Rect2(51, 802, 932, 26), 15).add_theme_color_override("font_color", MUTED)

	_route_bar = Control.new()
	_route_bar.name = "Routes"
	_route_bar.position = Vector2(1031, 143)
	_route_bar.size = Vector2(210, 571)
	_route_bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_route_bar)

	_patch(Rect2(26, 831, 1228, 103), Color("#f1e6d4"))
	_patch(Rect2(24, 831, 1232, 1), Color("#b2a388"))
	var back := _button(self, "ReturnButton", "‹ 返回", Rect2(55, 858, 119, 45))
	back.pressed.connect(cancel)
	_panel(Rect2(421, 858, 191, 45), _flat(PAPER, BORDER, 1))
	_patch(Rect2(466, 859, 1, 43), Color("#c4b7a3"))
	_patch(Rect2(567, 859, 1, 43), Color("#c4b7a3"))
	var less := _button(self, "ZoomOutButton", "−", Rect2(421, 858, 45, 45), null, true)
	var more := _button(self, "ZoomInButton", "+", Rect2(568, 858, 44, 45), null, true)
	less.pressed.connect(func() -> void: _canvas.zoom_by(1.0 / 1.15))
	more.pressed.connect(func() -> void: _canvas.zoom_by(1.15))
	_zoom = _label("100%", Rect2(467, 858, 100, 45), 18)
	_zoom.name = "ZoomValue"
	_zoom.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_zoom.add_theme_color_override("font_color", MUTED)
	_locate = _button(self, "LocateCurrentButton", "定位当前章", Rect2(1049, 858, 193, 45))
	_locate.pressed.connect(_locate_current)


func _build_routes() -> void:
	for old in _route_bar.get_children():
		_route_bar.remove_child(old)
		old.queue_free()
	_route_buttons.clear()
	_route_marks.clear()
	_route_indicators.clear()
	var pages: Array = _provider.page_catalog()
	for row in pages.size():
		var page: Dictionary = pages[row]
		var id := str(page["id"])
		var card: Texture2D = ROUTE_ART.get(id)
		var caption := "" if card else str(page["label"])
		var bounds := Rect2(0, row * 65, 210, 51)
		var button := _button(_route_bar, "Route_" + id, caption, bounds, card)
		button.toggle_mode = true
		button.pressed.connect(_choose_page.bind(id))
		_route_buttons[id] = button
		if card:
			var outline := Panel.new()
			outline.size = bounds.size
			outline.mouse_filter = Control.MOUSE_FILTER_IGNORE
			outline.add_theme_stylebox_override("panel", _flat(Color.TRANSPARENT, RED, 2))
			outline.hide()
			button.add_child(outline)
			_route_indicators[id] = outline
		else:
			button.alignment = HORIZONTAL_ALIGNMENT_LEFT
			var mark := ColorRect.new()
			mark.color = Color("#49627d")
			mark.position = Vector2(10, 10)
			mark.size = Vector2(3, 31)
			mark.mouse_filter = Control.MOUSE_FILTER_IGNORE
			button.add_child(mark)
			_route_marks[id] = mark
			var arrow := Polygon2D.new()
			arrow.color = RED
			arrow.polygon = PackedVector2Array([Vector2(180, 21), Vector2(187, 26), Vector2(180, 31)])
			arrow.hide()
			button.add_child(arrow)
			_route_indicators[id] = arrow


func _choose_page(page_id: String) -> void:
	if page_id != _active_page:
		_show_page(page_id)
	else:
		_route_buttons[page_id].set_pressed_no_signal(true)


func _show_page(page_id: String) -> void:
	if not _route_buttons.has(page_id):
		return
	_remember_camera()
	clear_pointer()
	var changed := _active_page != page_id
	_active_page = page_id
	for id in _route_buttons:
		var button: Button = _route_buttons[id]
		button.set_pressed_no_signal(id == page_id)
		if _route_indicators.has(id):
			_route_indicators[id].visible = id == page_id
		if _route_marks.has(id):
			_route_marks[id].color = RED if id == page_id else Color("#49627d")
			button.add_theme_font_override("font", _bold_font if id == page_id else _body_font)
	var projection: Dictionary = _provider.project_view(page_id)
	var current_slot := str(_provider.current_slot_id(page_id))
	var current_node := ""
	for item: Dictionary in projection.get("placements", []):
		if str(item.get("slot_id", "")) == current_slot and not current_slot.is_empty():
			current_node = str(item.get("node_id", ""))
			break
	var saved: Dictionary = _page_cameras.get(page_id, {})
	_canvas.set_view(projection, saved, current_node)
	if saved.is_empty() and not current_slot.is_empty():
		_position_initial_camera(projection, current_slot)
	_update_zoom(float(_canvas.camera().get("zoom", 1.0)))
	var current_page := str(_provider.current_page_id())
	_locate.disabled = current_page.is_empty() or str(_provider.current_slot_id(current_page)).is_empty()
	if changed:
		active_page_changed.emit(page_id)


func _position_initial_camera(projection: Dictionary, current_slot: String) -> void:
	if _provider is FlowData and _active_page == "prelude":
		# Show the demonstration's fork through its current chapter.
		var earliest_row := 0
		for item: Dictionary in projection.get("placements", []):
			if str(item.get("slot_id", "")) == current_slot:
				earliest_row = maxi(0, int(item.row) - 4)
				break
		var first := {}
		for item: Dictionary in projection.get("placements", []):
			if item.get("visited", false) and int(item.row) >= earliest_row and (first.is_empty() or item.row < first.row):
				first = item
		if not first.is_empty():
			_canvas.focus_slot(str(first.slot_id), 46.0)
			return
	_canvas.focus_slot(current_slot)


func _remember_camera() -> void:
	if not _active_page.is_empty():
		_page_cameras[_active_page] = _canvas.camera().duplicate()


func _locate_current() -> void:
	var page_id := str(_provider.current_page_id())
	if page_id.is_empty() or not _route_buttons.has(page_id):
		return
	var slot_id := str(_provider.current_slot_id(page_id))
	if slot_id.is_empty():
		return
	if _active_page != page_id:
		_show_page(page_id)
	_canvas.focus_slot(slot_id)


func _browse_cross_link(page_id: String, node_id: String) -> void:
	if _route_buttons.has(page_id):
		if _active_page != page_id:
			_show_page(page_id)
		_canvas.focus_node(node_id)


func _update_zoom(scale_factor: float) -> void:
	if _zoom:
		_zoom.text = "%d%%" % roundi(scale_factor * 100.0)


func _forward_slot_hover(slot: Dictionary, anchor: Rect2) -> void:
	if not slot.is_empty():
		anchor.position += _canvas.position
	slot_hovered.emit(slot, anchor)


func _button(parent: Control, node_name: String, caption: String, bounds: Rect2,
		texture: Texture2D = null, integrated := false) -> Button:
	var button := SystemButton.new()
	button.name = node_name
	button.text = caption
	button.position = bounds.position
	button.size = bounds.size
	button.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	button.add_theme_font_override("font", _body_font)
	button.add_theme_font_size_override("font_size", 19)
	for color_key in ["font_color", "font_hover_color", "font_pressed_color", "font_hover_pressed_color", "font_focus_color"]:
		button.add_theme_color_override(color_key, INK)
	button.add_theme_color_override("font_disabled_color", Color("#817465"))
	var normal: StyleBox
	var over: StyleBox
	var selected: StyleBox
	var selected_over: StyleBox
	var held: StyleBox
	if texture:
		button.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
		normal = _art_skin(texture, Color.WHITE)
		over = _art_skin(texture, Color("#ffeece"))
		selected = _art_skin(texture, Color("#ffe4c5"))
		selected_over = _art_skin(texture, Color("#ffe1bb"))
		held = _art_skin(texture, Color("#cab49b"))
	else:
		normal = _flat(Color.TRANSPARENT, Color.TRANSPARENT, 0) if integrated else _flat(PAPER, BORDER, 1)
		over = _flat(Color("#fcdfc2"), BORDER, 1)
		selected = _flat(Color("#f6ddc9"), RED, 2)
		selected_over = _flat(Color("#f9d3b8"), RED, 2)
		held = _flat(Color("#e1b899"), RED, 1)
	for face in [normal, over, selected, selected_over, held]:
		face.set_content_margin(SIDE_LEFT, 24.0 if parent == _route_bar else 4.0)
		face.set_content_margin(SIDE_RIGHT, 4.0)
		face.set_content_margin(SIDE_TOP, 2.0)
		face.set_content_margin(SIDE_BOTTOM, 2.0)
	button.normal_skin = normal
	button.selected_skin = selected
	button.held_skin = held
	button.add_theme_stylebox_override("normal", normal)
	button.add_theme_stylebox_override("hover", over)
	button.add_theme_stylebox_override("pressed", selected)
	button.add_theme_stylebox_override("hover_pressed", selected_over)
	button.add_theme_stylebox_override("disabled", _flat(Color("#eee1cc"), Color("#b9ab95"), 1))
	button.add_theme_stylebox_override("focus", _flat(Color.TRANSPARENT, RED, 2))
	parent.add_child(button)
	button.mouse_entered.connect(func() -> void:
		if not button.disabled:
			hover_requested.emit())
	button.button_down.connect(down_requested.emit)
	return button


func _flat(fill_color: Color, line_color: Color, width: int, radius := 5) -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = fill_color
	style.border_color = line_color
	style.set_border_width_all(width)
	style.set_corner_radius_all(radius)
	return style


func _art_skin(texture: Texture2D, tint: Color) -> StyleBoxTexture:
	var style := StyleBoxTexture.new()
	style.texture = texture
	style.modulate_color = tint
	return style


func _panel(bounds: Rect2, style: StyleBox) -> void:
	var panel := Panel.new()
	panel.position = bounds.position
	panel.size = bounds.size
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	panel.add_theme_stylebox_override("panel", style)
	add_child(panel)


func _patch(bounds: Rect2, color: Color) -> void:
	var block := ColorRect.new()
	block.position = bounds.position
	block.size = bounds.size
	block.color = color
	block.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(block)


func _label(caption: String, bounds: Rect2, pixels: int, bold := false) -> Label:
	var label := Label.new()
	label.text = caption
	label.position = bounds.position
	label.size = bounds.size
	label.add_theme_font_override("font", _bold_font if bold else _body_font)
	label.add_theme_font_size_override("font_size", pixels)
	label.add_theme_color_override("font_color", INK)
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(label)
	return label
