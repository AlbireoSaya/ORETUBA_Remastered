extends Control
## Reusable modal paper card for walkthrough tips and dialogue annotations.

signal closed
signal hover_requested
signal down_requested

const UI = preload("res://system/system_ui.gd")
const SmoothScroll = preload("res://system/smooth_scroll.gd")
const BACKPLATE = preload("res://system/help/art/help_backplate.png")
const DEFAULT_SEEN_STORAGE := "user://help-first-visit.cfg"
const PANEL_LIMIT := Vector2(640.0, 416.0)
const INK := Color("#23364d")
const RED := Color("#a23929")
const PALE := Color("#fff8e9")

var _seen_storage := DEFAULT_SEEN_STORAGE
var _session_seen: Dictionary = {}
var _first_page := ""
var _eat_right_up := false
var _eat_cancel_up := false
var _eat_accept_up := false
var _font := SystemFont.new()
var _headline_font := SystemFont.new()
var _panel: Panel
var _stamp: Panel
var _question: Label
var _title: Label
var _header_rule: ColorRect
var _scroll: ScrollContainer
var _body: Label
var _close: Button


func _ready() -> void:
	_font.font_names = PackedStringArray(["Microsoft YaHei", "Noto Sans CJK SC", "SimHei"])
	_headline_font.font_names = _font.font_names
	_headline_font.font_weight = 700
	_build_panel()
	resized.connect(_place_panel)
	_place_panel()


func set_seen_storage(path: String) -> void:
	if path == _seen_storage:
		return
	_seen_storage = path
	_session_seen.clear()


func open_help(title: String, body: String) -> bool:
	if visible or body.strip_edges().is_empty():
		return false
	_first_page = ""
	_present(title, body, "关闭")
	return true


func offer_first_visit(page_id: String, title: String, body: String) -> bool:
	page_id = page_id.strip_edges()
	if visible or page_id.is_empty() or body.strip_edges().is_empty() or _has_seen(page_id):
		return false
	_first_page = page_id
	_present(title, body, "知道了")
	return true


func close(acknowledged: bool = false) -> void:
	if not visible:
		return
	var page_id := _first_page
	_first_page = ""
	_scroll.stop_scroll()
	hide()
	if acknowledged and not page_id.is_empty():
		_remember(page_id)
	closed.emit()


func handle_modal_input(event: InputEvent) -> bool:
	if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_RIGHT:
		if _eat_right_up and not event.pressed:
			_eat_right_up = false
			return _consume_input()
		if is_visible_in_tree():
			_consume_input()
			if event.pressed:
				_eat_right_up = true
				close()
			return true
	if _eat_cancel_up and event.is_action_released("ui_cancel"):
		_eat_cancel_up = false
		return _consume_input()
	if _eat_accept_up and event.is_action_released("ui_accept"):
		_eat_accept_up = false
		return _consume_input()
	if not is_visible_in_tree():
		return false
	if event.is_action_pressed("ui_cancel"):
		_eat_cancel_up = true
		_consume_input()
		close()
	elif event.is_action_pressed("ui_accept"):
		_eat_accept_up = true
		_consume_input()
		close(true)
	elif event is InputEventKey:
		_consume_input()
		if event.pressed:
			_scroll_key(event.keycode)
	elif event is InputEventAction or event is InputEventJoypadButton or event is InputEventJoypadMotion:
		_consume_input()
	# The active GUI receives left button and wheel events normally. A host that
	# processes raw input can use the return value to skip its own bindings.
	return true


func _input(event: InputEvent) -> void:
	handle_modal_input(event)


func _consume_input() -> bool:
	get_viewport().set_input_as_handled()
	return true


func _scroll_key(keycode: Key) -> void:
	var bar := _scroll.get_v_scroll_bar()
	match keycode:
		KEY_PAGEUP:
			_scroll.scroll_to_offset(bar.value - _scroll.size.y * 0.8, true)
		KEY_PAGEDOWN:
			_scroll.scroll_to_offset(bar.value + _scroll.size.y * 0.8, true)
		KEY_HOME:
			_scroll.scroll_to_offset(bar.min_value, true)
		KEY_END:
			_scroll.scroll_to_offset(bar.max_value - bar.page, true)
		KEY_UP:
			_scroll.scroll_to_offset(bar.value - 52.0, true)
		KEY_DOWN:
			_scroll.scroll_to_offset(bar.value + 52.0, true)


func _present(title: String, body: String, action: String) -> void:
	_title.text = title if not title.strip_edges().is_empty() else "温馨提示"
	_body.text = body
	_close.text = action
	_scroll.scroll_to_offset(0.0)
	var host := get_parent()
	if host:
		host.move_child(self, -1)
	show()


func _has_seen(page_id: String) -> bool:
	if _session_seen.has(page_id):
		return true
	if _seen_storage.is_empty():
		return false
	var config := ConfigFile.new()
	return config.load(_seen_storage) == OK and config.get_value("seen", page_id, false) == true


func _remember(page_id: String) -> void:
	_session_seen[page_id] = true
	if _seen_storage.is_empty():
		return
	var config := ConfigFile.new()
	var status := config.load(_seen_storage)
	if status != OK and status != ERR_FILE_NOT_FOUND:
		push_warning("Help acknowledgement kept for this session because its settings could not be read.")
		return
	config.set_value("seen", page_id, true)
	var staging := "%s.%d.%d.tmp" % [_seen_storage, OS.get_process_id(), Time.get_ticks_usec()]
	status = DirAccess.make_dir_recursive_absolute(_seen_storage.get_base_dir())
	if status == OK:
		status = config.save(staging)
	if status == OK:
		status = DirAccess.rename_absolute(staging, _seen_storage)
	if status != OK:
		if FileAccess.file_exists(staging):
			DirAccess.remove_absolute(staging)
		push_warning("Help acknowledgement could not be written. The page can offer it again after restart.")


func _build_panel() -> void:
	_panel = Panel.new()
	_panel.name = "Panel"
	_panel.mouse_filter = MOUSE_FILTER_STOP
	_panel.mouse_force_pass_scroll_events = false
	var paper := StyleBoxTexture.new()
	paper.texture = BACKPLATE
	paper.texture_margin_left = 27.0
	paper.texture_margin_top = 46.0
	paper.texture_margin_right = 242.0
	paper.texture_margin_bottom = 152.0
	_panel.add_theme_stylebox_override("panel", paper)
	add_child(_panel)

	_stamp = Panel.new()
	_stamp.name = "QuestionStamp"
	_stamp.mouse_filter = MOUSE_FILTER_IGNORE
	var paint := StyleBoxFlat.new()
	paint.bg_color = RED
	paint.set_corner_radius_all(5)
	_stamp.add_theme_stylebox_override("panel", paint)
	_panel.add_child(_stamp)
	_question = _label(_stamp, "Question", 35, PALE, _headline_font)
	_question.text = "?"
	_question.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER

	_title = _label(_panel, "Title", 28, INK, _headline_font)
	_title.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	_header_rule = ColorRect.new()
	_header_rule.name = "HeaderRule"
	_header_rule.mouse_filter = MOUSE_FILTER_IGNORE
	_header_rule.color = Color(0.19, 0.25, 0.34, 0.34)
	_panel.add_child(_header_rule)

	_scroll = SmoothScroll.new()
	_scroll.name = "Scroll"
	_scroll.add_theme_stylebox_override("panel", StyleBoxEmpty.new())
	_scroll.follow_focus = false
	_panel.add_child(_scroll)
	_style_scrollbar(_scroll.get_v_scroll_bar())
	_body = _label(_scroll, "Body", 20, INK, _font)
	_body.size_flags_horizontal = SIZE_EXPAND_FILL
	_body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_body.vertical_alignment = VERTICAL_ALIGNMENT_TOP
	_body.add_theme_constant_override("line_spacing", 7)

	_close = UI.make_button("关闭", "primary")
	_close.name = "Close"
	_close.focus_mode = FOCUS_NONE
	_close.pressed.connect(close.bind(true))
	_panel.add_child(_close)
	UI.wire_feedback(_close, hover_requested.emit, down_requested.emit)


func _label(parent: Control, node_name: String, font_size: int, color: Color, face: Font) -> Label:
	var label := Label.new()
	label.name = node_name
	label.mouse_filter = MOUSE_FILTER_IGNORE
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.add_theme_font_override("font", face)
	label.add_theme_font_size_override("font_size", font_size)
	label.add_theme_color_override("font_color", color)
	parent.add_child(label)
	return label


func _style_scrollbar(bar: VScrollBar) -> void:
	var track := StyleBoxFlat.new()
	track.bg_color = Color("#e3d8c9")
	track.set_corner_radius_all(3)
	track.content_margin_left = 4.0
	track.content_margin_right = 4.0
	var grip := track.duplicate() as StyleBoxFlat
	grip.bg_color = Color("#6a7991")
	var accent := grip.duplicate() as StyleBoxFlat
	accent.bg_color = RED
	bar.add_theme_stylebox_override("scroll", track)
	bar.add_theme_stylebox_override("scroll_focus", track)
	bar.add_theme_stylebox_override("grabber", grip)
	bar.add_theme_stylebox_override("grabber_highlight", accent)
	bar.add_theme_stylebox_override("grabber_pressed", accent)


func _place_panel() -> void:
	var limits := Vector2(maxf(size.x - 52.0, 1.0), maxf(size.y - 52.0, 1.0))
	_panel.size = PANEL_LIMIT.min(limits)
	_panel.position = ((size - _panel.size) * 0.5).round()
	var width := _panel.size.x
	var height := _panel.size.y
	_place(_stamp, Rect2(36.0, 28.0, 46.0, 46.0))
	_place(_question, Rect2(0.0, -1.0, 46.0, 46.0))
	_place(_title, Rect2(98.0, 25.0, maxf(0.0, width - 132.0), 51.0))
	_place(_header_rule, Rect2(36.0, 88.0, maxf(0.0, width - 72.0), 1.0))
	_place(_scroll, Rect2(36.0, 104.0, maxf(0.0, width - 72.0), maxf(0.0, height - 190.0)))
	_place(_close, Rect2(width - 164.0, height - 68.0, 128.0, 42.0))


func _place(control: Control, bounds: Rect2) -> void:
	control.position = bounds.position
	control.size = bounds.size
