extends Control

signal closed
signal hover_requested
signal down_requested
signal slot_requested(index: int)
signal mode_changed(mode: String, index: int)

const UI = preload("res://system/system_ui.gd")
const SLOTS_PER_PAGE := 6
const PAGE_COUNT := 20
const SLOT_COUNT := SLOTS_PER_PAGE * PAGE_COUNT
const INK := Color("#1c304a")
const RED := Color("#a64131")
const SLATE := Color("#495565")
const MUTED := Color("#716455")
const RULER := Color("#b1a48e")
const PAPER := Color("#f8f0e1")
const PALE_PAPER := Color("#fbf3e3")
const INDEX_PAPER := Color("#f0e5d3")
const EMPTY := Color("#eee4d5")

var _bold: FontVariation
var _slots: Array[Dictionary] = []
var _rows: Array[Button] = []
var _preview_provider := Callable()
var _selected := 0
var _mode := "save"
var _can_save := true
var _heading: Label
var _mode_switch: Button
var _preview: TextureRect
var _placeholder: Label
var _detail_number: Label
var _detail_title: Label
var _detail_time: Label
var _detail_line: Label
var _previous_page: Button
var _next_page: Button
var _page_number: Label
var _save_reason: Label
var _primary: Button
var _confirmation: ColorRect
var _confirm_heading: Label


func _ready() -> void:
	_bold = FontVariation.new()
	_bold.base_font = get_theme_default_font()
	_bold.variation_embolden = 0.75
	_panel(self, "PaperFrame", Rect2(24, 24, 1232, 912), PAPER, RULER)
	_build_header()
	_build_preview()
	_build_index()
	_build_footer()
	_build_confirmation()


func open_storage(mode: String, slots: Array, initial_slot: int = 0,
		can_save: bool = true, preview_provider := Callable()) -> void:
	_mode = mode
	_can_save = can_save
	_preview_provider = preview_provider
	_selected = clampi(initial_slot, 0, SLOT_COUNT - 1)
	_confirmation.hide()
	refresh_slots(slots)
	show()


func refresh_slots(slots: Array) -> void:
	_slots.clear()
	for index in SLOT_COUNT:
		var entry: Variant = slots[index] if index < slots.size() else {}
		_slots.append(entry.duplicate() if entry is Dictionary else {})
	_render_page()


func selected_slot() -> int:
	return _selected


func close() -> void:
	_confirmation.hide()
	hide()
	_preview_provider = Callable()
	_preview.texture = null
	for row in _rows:
		var thumbnail := row.get_node("Thumbnail") as TextureRect
		thumbnail.texture = null
	_slots.clear()


func cancel() -> void:
	if not visible:
		return
	if _confirmation.visible:
		_confirmation.hide()
		return
	close()
	closed.emit()


func _input(event: InputEvent) -> void:
	if not is_visible_in_tree() or not event is InputEventMouseButton:
		return
	if event.button_index not in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]:
		return
	var point: Vector2 = get_global_transform_with_canvas().affine_inverse() * event.position
	if not Rect2(Vector2.ZERO, size).has_point(point):
		return
	if event.pressed and not _confirmation.visible and (event.button_mask & MOUSE_BUTTON_MASK_LEFT) == 0:
		_change_page(-1 if event.button_index == MOUSE_BUTTON_WHEEL_UP else 1)
	get_viewport().set_input_as_handled()


func _build_header() -> void:
	_fill(self, "TitleAccent", Rect2(53, 57, 4, 37), RED)
	_heading = _label(self, "Heading", Rect2(70, 43, 126, 61), "", 42, INK, _bold)
	_mode_switch = _button(self, "ModeSwitch", Rect2(174, 53, 127, 44), "", "tab", _switch_mode)
	_mode_switch.add_theme_font_size_override("font_size", 20)
	_fill(self, "HeaderRule", Rect2(49, 116, 1185, 1), RULER)


func _build_preview() -> void:
	_panel(self, "PreviewShadow", Rect2(57, 151, 664, 504), Color("#85786740"))
	_panel(self, "PreviewPaper", Rect2(53, 147, 664, 504), PALE_PAPER, RULER)
	_panel(self, "PreviewMat", Rect2(64, 158, 642, 482), EMPTY, RULER)
	_preview = _texture(self, "Preview", Rect2(65, 159, 640, 480))
	_placeholder = _label(self, "PreviewPlaceholder", Rect2(65, 159, 640, 480), "", 30, MUTED)
	_placeholder.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER

	_panel(self, "DetailPaper", Rect2(53, 673, 664, 124), PALE_PAPER, RULER)
	_detail_number = _label(self, "DetailNumber", Rect2(69, 682, 50, 42), "", 21, RED, _bold)
	_detail_title = _label(self, "DetailTitle", Rect2(126, 679, 388, 45), "", 28, INK, _bold)
	_detail_time = _label(self, "DetailTime", Rect2(518, 682, 182, 39), "", 16, MUTED)
	_detail_time.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_fill(self, "DetailRule", Rect2(69, 731, 631, 1), RULER)
	_detail_line = _label(self, "DetailLine", Rect2(69, 742, 631, 43), "", 21, SLATE)


func _build_index() -> void:
	var index_paper := _panel(self, "IndexPaper", Rect2(746, 147, 481, 650), INDEX_PAPER, RULER)
	_label(index_paper, "IndexTitle", Rect2(17, 9, 435, 34), "档位", 22, INK, _bold)
	_fill(index_paper, "IndexRule", Rect2(17, 48, 447, 1), RULER)
	for index in SLOTS_PER_PAGE:
		var row := _button(index_paper, "Slot%d" % (index + 1), Rect2(10, 59 + index * 97, 461, 91),
			"", "card", _choose_row.bind(index))
		row.toggle_mode = true
		_rows.append(row)
		_label(row, "Number", Rect2(15, 13, 38, 63), "", 16, MUTED)
		_panel(row, "ThumbnailMat", Rect2(60, 10, 94, 71), EMPTY, RULER)
		_texture(row, "Thumbnail", Rect2(61, 11, 92, 69))
		var dash := _label(row, "EmptyDash", Rect2(61, 11, 92, 69), "—", 18, MUTED)
		dash.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		_label(row, "SlotTitle", Rect2(174, 13, 268, 35), "", 21, INK, _bold)
		_label(row, "SlotTime", Rect2(174, 48, 268, 24), "", 16, MUTED)


func _build_footer() -> void:
	_panel(self, "FooterPaper", Rect2(25, 831, 1230, 104), INDEX_PAPER)
	_fill(self, "FooterRule", Rect2(25, 830, 1230, 1), RULER)
	var back := _button(self, "Back", Rect2(54, 861, 118, 46), "‹ 返回", "tab", cancel)
	back.add_theme_font_size_override("font_size", 20)
	_previous_page = _button(self, "PreviousPage", Rect2(461, 861, 116, 46), "‹ 上一页", "tab", _change_page.bind(-1))
	_page_number = _label(self, "PageNumber", Rect2(578, 861, 124, 46), "", 20, INK, _bold)
	_page_number.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_next_page = _button(self, "NextPage", Rect2(703, 861, 116, 46), "下一页 ›", "tab", _change_page.bind(1))
	_save_reason = _label(self, "SaveReason", Rect2(874, 834, 354, 28), "进入剧情后可保存", 16, RED)
	_save_reason.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_primary = _button(self, "Submit", Rect2(1026, 863, 201, 45), "", "primary", _submit)
	_primary.add_theme_font_size_override("font_size", 25)


func _build_confirmation() -> void:
	_confirmation = _fill(self, "Overwrite", Rect2(0, 0, 1280, 960), Color("#1d223879"))
	_confirmation.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_confirmation.mouse_filter = Control.MOUSE_FILTER_STOP
	var card := _panel(_confirmation, "Prompt", Rect2(365, 358, 550, 244), PAPER, RULER)
	_fill(card, "Accent", Rect2(0, 0, 550, 3), RED)
	_confirm_heading = _label(card, "PromptTitle", Rect2(30, 24, 490, 52), "", 28, INK, _bold)
	_label(card, "PromptText", Rect2(30, 83, 490, 54), "该档位已有进度，保存后将替换原档。", 20, SLATE)
	_button(card, "Keep", Rect2(229, 161, 136, 48), "取消", "secondary", cancel)
	_button(card, "Replace", Rect2(379, 161, 141, 48), "覆盖", "primary", _accept_overwrite)
	_confirmation.hide()


func _switch_mode() -> void:
	if _confirmation.visible:
		return
	_mode = "load" if _mode == "save" else "save"
	_render_selection()
	mode_changed.emit(_mode, _selected)


func _change_page(offset: int) -> void:
	if _confirmation.visible:
		return
	var old_page := _page_index()
	var target_page := clampi(old_page + offset, 0, PAGE_COUNT - 1)
	if target_page == old_page:
		return
	_selected = target_page * SLOTS_PER_PAGE + _selected % SLOTS_PER_PAGE
	_render_page()


func _page_index() -> int:
	return floori(float(_selected) / SLOTS_PER_PAGE)


func _render_page() -> void:
	var page := _page_index()
	var page_start := page * SLOTS_PER_PAGE
	for row_index in SLOTS_PER_PAGE:
		_render_row(row_index, page_start + row_index)
	_page_number.text = "%02d / %02d" % [page + 1, PAGE_COUNT]
	_previous_page.disabled = page == 0
	_next_page.disabled = page == PAGE_COUNT - 1
	_render_selection()


func _render_row(row_index: int, slot_index: int) -> void:
	var row := _rows[row_index]
	var entry := _slots[slot_index]
	var empty := entry.is_empty()
	row.get_node("Number").text = "%02d" % (slot_index + 1)
	row.get_node("SlotTitle").text = "空档位" if empty else str(entry.get("title", ""))
	row.get_node("SlotTitle").add_theme_color_override("font_color", MUTED if empty else INK)
	row.get_node("SlotTime").text = str(entry.get("time", ""))
	var thumbnail := row.get_node("Thumbnail") as TextureRect
	thumbnail.texture = entry.get("texture") as Texture2D
	if not empty and not thumbnail.texture and _preview_provider.is_valid():
		thumbnail.texture = _preview_provider.call(slot_index) as Texture2D
	row.get_node("EmptyDash").visible = not thumbnail.texture


func _choose_row(row_index: int) -> void:
	_selected = _page_index() * SLOTS_PER_PAGE + row_index
	_render_selection()


func _render_selection() -> void:
	var selected_row := _selected % SLOTS_PER_PAGE
	for index in SLOTS_PER_PAGE:
		var selected := index == selected_row
		_rows[index].set_pressed_no_signal(selected)
		_rows[index].get_node("Number").add_theme_color_override("font_color", RED if selected else MUTED)
	var entry := _slots[_selected]
	var empty := entry.is_empty()
	var thumbnail := _rows[selected_row].get_node("Thumbnail") as TextureRect
	_preview.texture = thumbnail.texture
	_placeholder.visible = not _preview.texture
	_placeholder.text = "空档位" if empty else "预览暂不可用"
	_detail_number.text = "%02d" % (_selected + 1)
	_detail_title.text = "空档位" if empty else str(entry.get("title", ""))
	_detail_time.text = str(entry.get("time", ""))
	var saving := _mode == "save"
	_heading.text = "存档" if saving else "读档"
	_mode_switch.text = "⇄ 读档" if saving else "⇄ 存档"
	_primary.text = "保存" if saving else "读取"
	_save_reason.visible = saving and not _can_save
	if empty:
		if saving:
			_detail_line.text = "选择「保存」写入当前进度。" if _can_save else ""
		else:
			_detail_line.text = "请选择已有存档。"
	else:
		_detail_line.text = str(entry.get("line", ""))
	_primary.disabled = (saving and not _can_save) or (not saving and empty)


func _submit() -> void:
	if _primary.disabled or _confirmation.visible:
		return
	if _mode == "save" and not _slots[_selected].is_empty():
		_confirm_heading.text = "覆盖档位 %02d？" % (_selected + 1)
		_confirmation.show()
	else:
		slot_requested.emit(_selected)


func _accept_overwrite() -> void:
	if _confirmation.visible and not _primary.disabled:
		_confirmation.hide()
		slot_requested.emit(_selected)


func _button(parent: Control, node_name: String, bounds: Rect2, caption: String, variant: String, action: Callable) -> Button:
	var button := UI.make_button(caption, variant)
	button.name = node_name
	button.position = bounds.position
	button.size = bounds.size
	button.focus_mode = Control.FOCUS_NONE
	button.add_theme_font_override("font", _bold)
	parent.add_child(button)
	UI.wire_feedback(button, hover_requested.emit, down_requested.emit)
	button.pressed.connect(action)
	return button


func _label(parent: Control, node_name: String, bounds: Rect2, caption: String, pixels: int, color: Color, face: Font = null) -> Label:
	var label := Label.new()
	label.name = node_name
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	label.clip_text = true
	label.text = caption
	label.add_theme_color_override("font_color", color)
	label.add_theme_font_size_override("font_size", pixels)
	if face:
		label.add_theme_font_override("font", face)
	label.position = bounds.position
	label.size = bounds.size
	parent.add_child(label)
	return label


func _panel(parent: Control, node_name: String, bounds: Rect2, color: Color, border := Color.TRANSPARENT) -> Panel:
	var panel := Panel.new()
	panel.name = node_name
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var style := StyleBoxFlat.new()
	style.bg_color = color
	if border != Color.TRANSPARENT:
		style.border_color = border
		style.set_border_width_all(1)
	panel.add_theme_stylebox_override("panel", style)
	panel.position = bounds.position
	panel.size = bounds.size
	parent.add_child(panel)
	return panel


func _texture(parent: Control, node_name: String, bounds: Rect2) -> TextureRect:
	var picture := TextureRect.new()
	picture.name = node_name
	picture.mouse_filter = Control.MOUSE_FILTER_IGNORE
	picture.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	picture.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	picture.position = bounds.position
	picture.size = bounds.size
	parent.add_child(picture)
	return picture


func _fill(parent: Control, node_name: String, bounds: Rect2, color: Color) -> ColorRect:
	var fill := ColorRect.new()
	fill.name = node_name
	fill.color = color
	fill.mouse_filter = Control.MOUSE_FILTER_IGNORE
	fill.position = bounds.position
	fill.size = bounds.size
	parent.add_child(fill)
	return fill
