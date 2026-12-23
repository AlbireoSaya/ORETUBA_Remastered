extends Control

signal closed
signal hover_requested
signal down_requested

const PointerTarget = preload("res://dialogue/pointer_target.gd")
const REPLAY_ATLAS = preload("res://dialogue/assets/dialogue_icons_r02.png")
const OPENING_ROWS := 6
const TEXT_WIDTH := 952.0
const NAME_SIZE := 25
const TEXT_SIZE := 27
const LINE_TOP := 35.0
const LINE_SPACING := 2
const MIN_ROW_HEIGHT := 108.0
const ROW_GAP := 5.0
const WHEEL_STEP := 74.0
const SCROLL_SECONDS := 0.17
const CREAM := Color(0.96, 0.94, 0.89)
const GOLD := Color(1.0, 0.85, 0.57)
const BLUE := Color(0.68, 0.76, 0.82)

@onready var _scroll: Control = $Scroll
@onready var _rows: Control = $Scroll/Rows

var _entries: Array[Dictionary] = []
var _max_offset := 0.0
var _target_offset := 0.0
var _scroll_tween: Tween


func _ready() -> void:
	var close_button := _text_button(Rect2(1110, 93, 62, 54), "×", 43, dismiss, self)
	close_button.name = "Close"
	var close_label := close_button.get_child(0) as Label
	var bold := FontVariation.new()
	bold.base_font = get_theme_default_font()
	bold.variation_embolden = 1.1
	close_label.add_theme_font_override("font", bold)
	close_label.add_theme_color_override("font_color", Color.WHITE)

func present(entries: Array[Dictionary]) -> void:
	_stop_scroll()
	_entries = entries
	_build_rows()
	show()


func dismiss() -> void:
	if not visible:
		return
	_stop_scroll()
	hide()
	closed.emit()


func _input(event: InputEvent) -> void:
	if not is_visible_in_tree() or event is not InputEventMouseButton:
		return
	if event.button_index != MOUSE_BUTTON_WHEEL_UP and event.button_index != MOUSE_BUTTON_WHEEL_DOWN:
		return
	var point: Vector2 = _scroll.get_global_transform_with_canvas().affine_inverse() * event.position
	if event.pressed and Rect2(Vector2.ZERO, _scroll.size).has_point(point):
		var direction := -1.0 if event.button_index == MOUSE_BUTTON_WHEEL_UP else 1.0
		var factor: float = event.factor if event.factor > 0.0 else 1.0
		_scroll_by(direction * WHEEL_STEP * factor)
	get_viewport().set_input_as_handled()


func _scroll_by(delta: float) -> void:
	var current := -_rows.position.y
	var anchor := _target_offset
	if not is_equal_approx(current, _target_offset) and signf(_target_offset - current) != signf(delta):
		anchor = current
	var destination := clampf(anchor + delta, 0.0, _max_offset)
	if is_equal_approx(destination, _target_offset):
		return
	_stop_scroll()
	_target_offset = destination
	_scroll_tween = create_tween().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	_scroll_tween.tween_property(_rows, "position:y", -destination, SCROLL_SECONDS)


func _stop_scroll() -> void:
	if _scroll_tween and _scroll_tween.is_valid():
		_scroll_tween.kill()


func _row_height(text: String) -> float:
	var face := get_theme_default_font()
	var text_height := face.get_multiline_string_size(
		text, HORIZONTAL_ALIGNMENT_LEFT, TEXT_WIDTH, TEXT_SIZE, -1,
		TextServer.BREAK_MANDATORY | TextServer.BREAK_WORD_BOUND | TextServer.BREAK_ADAPTIVE).y
	var extra_lines := maxi(0, roundi(text_height / face.get_height(TEXT_SIZE)) - 1)
	return maxf(MIN_ROW_HEIGHT, LINE_TOP + ceilf(text_height) + extra_lines * LINE_SPACING + 3.0)


func _build_rows() -> void:
	for child in _rows.get_children():
		_rows.remove_child(child)
		child.queue_free()
	var y := 0.0
	for index in _entries.size():
		var height := _row_height(_entries[index].text)
		_add_row(_entries[index], index, y, height)
		y += height + ROW_GAP
	var total_height := maxf(0.0, y - ROW_GAP)
	_rows.size = Vector2(_scroll.size.x, total_height)
	_max_offset = _latest_offset(total_height)
	_target_offset = _max_offset
	_rows.position.y = -_max_offset


func _latest_offset(total_height: float) -> float:
	for index in range(maxi(0, _entries.size() - OPENING_ROWS), _entries.size()):
		var row := _rows.get_child(index) as Control
		if total_height - row.position.y <= _scroll.size.y:
			return row.position.y
	# A quote taller than the viewport can be read from its last line back to its first.
	return maxf(0.0, total_height - _scroll.size.y)


func _add_row(entry: Dictionary, index: int, y: float, height: float) -> void:
	var row := Control.new()
	row.name = "Entry%d" % index
	row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	row.position = Vector2(0.0, y)
	row.size = Vector2(_scroll.size.x, height)
	_rows.add_child(row)

	var speaker := _label(Rect2(98, 0, TEXT_WIDTH, LINE_TOP), "【%s】" % entry.speaker, NAME_SIZE, row)
	speaker.name = "Speaker"
	speaker.add_theme_color_override("font_color", Color(0.93, 0.84, 0.72))
	var quote := _label(Rect2(98, LINE_TOP, TEXT_WIDTH, height - LINE_TOP), entry.text, TEXT_SIZE, row, true)
	quote.name = "Line"
	quote.vertical_alignment = VERTICAL_ALIGNMENT_TOP
	quote.add_theme_constant_override("line_spacing", LINE_SPACING)

	var jump := _pointer(Rect2(4, (height - 56.0) * 0.5, 56, 56), row)
	jump.name = "Jump"
	var icon := TextureRect.new()
	icon.name = "Icon"
	icon.mouse_filter = Control.MOUSE_FILTER_IGNORE
	icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	icon.size = jump.size
	jump.add_child(icon)
	var tiles: Array[AtlasTexture] = []
	for state in 3:
		var tile := AtlasTexture.new()
		tile.atlas = REPLAY_ATLAS
		tile.region = Rect2(state * 384, 0, 192, 192)
		tile.filter_clip = true
		tiles.append(tile)
	icon.texture = tiles[0]
	jump.visual_state_changed.connect(func(state: int) -> void: icon.texture = tiles[state])


func _label(bounds: Rect2, text: String, font_size: int, parent: Control, wrap := false) -> Label:
	var label := Label.new()
	if wrap:
		label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label.position = bounds.position
	label.size = bounds.size
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	label.text = text
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.add_theme_font_size_override("font_size", font_size)
	label.add_theme_color_override("font_color", CREAM)
	parent.add_child(label)
	return label


func _pointer(bounds: Rect2, parent: Control) -> Control:
	var button := PointerTarget.new()
	button.position = bounds.position
	button.size = bounds.size
	button.hover_requested.connect(hover_requested.emit)
	button.down_requested.connect(down_requested.emit)
	parent.add_child(button)
	return button


func _text_button(bounds: Rect2, text: String, font_size: int, action: Callable, parent: Control) -> Control:
	var button := _pointer(bounds, parent)
	var caption := _label(Rect2(Vector2.ZERO, bounds.size), text, font_size, button)
	caption.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	var rest := Color.WHITE if text == "×" else CREAM
	button.visual_state_changed.connect(func(state: int) -> void:
		caption.add_theme_color_override("font_color", [rest, GOLD, BLUE][state]))
	button.activated.connect(action)
	return button




