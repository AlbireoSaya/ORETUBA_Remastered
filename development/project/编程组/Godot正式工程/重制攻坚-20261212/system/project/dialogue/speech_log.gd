extends Control

signal closed
signal hover_requested
signal down_requested

const H = preload("res://formal/ui/h12.gd")
const Sheet = preload("res://system/sheet.gd")
var hub
const PointerTarget = preload("res://dialogue/pointer_target.gd")
const UI = preload("res://system/system_ui.gd")
const Pages = preload("res://dialogue/h12_pages.gd")
var _measure: RichTextLabel
const OPENING_ROWS := 6
const TEXT_WIDTH := 754.0
const NAME_SIZE := 24
const TEXT_SIZE := 24
const LINE_TOP := 19.0
const LINE_SPACING := 6
const MIN_ROW_HEIGHT := 98.0
const ROW_GAP := 0.0
const WHEEL_STEP := 74.0
const SCROLL_SECONDS := 0.17
const CREAM := Color("#213f60")
const GOLD := Color("#ad3746")
const BLUE := Color("#346789")

@onready var _scroll: Control = $Scroll
@onready var _rows: Control = $Scroll/Rows

var _entries: Array[Dictionary] = []
var _max_offset := 0.0
var _target_offset := 0.0
var _scroll_tween: Tween


func _ready() -> void:
	$Dim.hide()
	$Ink.hide()
	$Title.hide()
	H.paper(self)
	var help := func() -> void:
		if hub != null:
			hub.help_page("log")
	H.heading(self,"台词日志","Backlog",help,dismiss)
	H.rect(_scroll,49,211,1182,620)
	_measure = _quote_label(self)
	_measure.name = "TextMetrics"
	_measure.hide()
	_scroll.mouse_filter = MOUSE_FILTER_STOP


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
		_scroll_by(direction * WHEEL_STEP * factor * get_meta("wheel_scale",1.0))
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
	if H.reduced:
		_rows.position.y = -destination
		return
	_scroll_tween = create_tween().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	_scroll_tween.tween_property(_rows, "position:y", -destination, SCROLL_SECONDS)


func _stop_scroll() -> void:
	if _scroll_tween and _scroll_tween.is_valid():
		_scroll_tween.kill()


func _quote_label(parent: Control) -> RichTextLabel:
	var quote := RichTextLabel.new()
	quote.name = "Line"
	quote.mouse_filter = MOUSE_FILTER_IGNORE
	quote.scroll_active = false
	quote.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	quote.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	quote.add_theme_stylebox_override("normal",StyleBoxEmpty.new())
	quote.add_theme_stylebox_override("focus",StyleBoxEmpty.new())
	quote.add_theme_constant_override("line_separation",LINE_SPACING)
	H.font(quote,TEXT_SIZE,H.INK)
	parent.add_child(quote)
	quote.size = Vector2(TEXT_WIDTH,1)
	return quote


func _row_height(text: String, speaker := "") -> float:
	# Measure with the exact same font runs, wrapping and fallbacks as the row.
	Pages.set_story_text(_measure,text)
	var content := float(_measure.get_content_height())
	if speaker.length() > 6:
		var width := 164
		var size := H.hui().get_multiline_string_size(speaker,HORIZONTAL_ALIGNMENT_LEFT,width,NAME_SIZE,-1,
			TextServer.BREAK_MANDATORY | TextServer.BREAK_WORD_BOUND | TextServer.BREAK_ADAPTIVE)
		content = maxf(content,size.y+8.0)
	return maxf(MIN_ROW_HEIGHT,2*LINE_TOP+ceilf(content))


func _build_rows() -> void:
	for child in _rows.get_children():
		_rows.remove_child(child)
		child.queue_free()
	var y := 0.0
	for index in _entries.size():
		var height := _row_height(_entries[index].text,str(_entries[index].get("speaker","")))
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
	var row := _row_shell("Entry%d" % index)
	row.position = Vector2(0.0, y)
	row.size = Vector2(_scroll.size.x, height)
	_populate_row(entry, row)


func _row_shell(row_name: String) -> Control:
	var row := Control.new()
	row.name = row_name
	row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_rows.add_child(row)
	return row


func _populate_row(entry: Dictionary, row: Control) -> void:
	var height := row.size.y
	var middle := (height-46)/2
	row.mouse_filter = MOUSE_FILTER_PASS
	row.draw.connect(func() -> void:
		if row.get_meta("warm",false):
			row.draw_rect(Rect2(Vector2.ZERO,Vector2(1168,height)),Color("#fff8e7"))
		row.draw_dashed_line(Vector2(0,height-1),Vector2(1168,height-1),Color("#879eaf8c"),1,3))
	row.mouse_entered.connect(func() -> void:
		row.set_meta("warm",true)
		row.queue_redraw())
	row.mouse_exited.connect(func() -> void:
		row.set_meta("warm",false)
		row.queue_redraw())
	var who := str(entry.get("speaker",""))
	var speaker := _label(Rect2(76,6,164,height-12),"旁白" if who.is_empty() else who,NAME_SIZE,row,true)
	speaker.name = "Speaker"
	speaker.add_theme_color_override("font_color",Color("#687d87") if who.is_empty() or who=="旁白" else H.RED)
	UI.avatar(row,who,Rect2(11,middle-5,56,56))
	var quote := _quote_label(row)
	H.rect(quote,252,LINE_TOP,TEXT_WIDTH,height-2*LINE_TOP)
	Pages.set_story_text(quote,entry.text)
	var sound := H.pic(row,H.icon("sound",23),Rect2(1027,middle+11,23,23),Color(H.INK,0.33))
	sound.name = "Sound"
	var heart := H.pic(row,H.icon("heart",23),Rect2(1075,middle+11,23,23),Color(H.INK,0.33))
	heart.name = "NoFavorite"
	var jump := _pointer(Rect2(1111,middle,46,46),row)
	jump.name = "Jump"
	H.pic(jump,H.icon("back",23),Rect2(11,11,23,23),H.INK)
	jump.visual_state_changed.connect(func(state: int) -> void:
		jump.get_child(0).self_modulate = [H.INK,H.RED,H.DEEP][state])


func _label(bounds: Rect2, text: String, font_size: int, parent: Control, wrap := false) -> Label:
	var label := Label.new()
	if wrap:
		label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label.position = bounds.position
	label.size = bounds.size
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	label.text = text
	label.add_theme_font_override("font",H.hui())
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




