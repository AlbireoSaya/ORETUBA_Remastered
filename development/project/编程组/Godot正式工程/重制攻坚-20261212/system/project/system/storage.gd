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
const H = preload("res://formal/ui/h12.gd")
const Sheet = preload("res://system/sheet.gd")
const Store = preload("res://formal/player_storage.gd")
const INK := Color("#213f60")
const RED := Color("#ad3746")
const MUTED := Color("#576f80")
const RULER := Color("#b5c3c7")
const EMPTY := Color("#f1f0e9")
const BANKS := ["手动", "快速", "自动"]
var hub
var bank := 0
var _quick_visible := 6
var _tabs: Array[Button] = []
var _memo: Button
var _lock: Button
var _star: Button
var _star_full: Texture2D
var _remove: Button
var _heading_save: Control
var _heading_load: Control
var _mode_label: Button
var _page_pick: Button
var _slot_domain := ""
var _last := [0, 0, 0]
var _detail: Control
var _blank: Label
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



func _ready() -> void:
	get_node("Surround").hide()
	_bold = FontVariation.new()
	_bold.base_font = H.hui()
	_bold.variation_embolden = 0.2
	H.paper(self)
	_build_header()
	_build_preview()
	_build_index()
	_build_footer()


func key_at(index: int) -> String:
	if bank == 1:
		return Store.QUICK_KEY if index == 0 else "quick-%02d" % (index + 1)
	return "auto-%02d" % (index + 1) if bank == 2 else Store.slot_key(index + 1)


func _number(index: int) -> String:
	return ["", "Q", "A"][bank] + "%03d" % (index + 1)


func _limit() -> int:
	if bank == 1:
		return _quick_visible
	return SLOT_COUNT if bank == 0 else 6


func _pages() -> int:
	return ceili(_limit() / float(SLOTS_PER_PAGE))


func _blocked() -> bool:
	return not is_visible_in_tree() or _slot_domain != Store.active_mode() or not can_process()


func open_storage(mode: String, slots: Array, initial_slot: int = 0,
		can_save: bool = true, preview_provider := Callable()) -> void:
	# Reducing the quick rotation does not hide an existing save.
	_quick_visible = hub.quick_capacity() if hub != null else 6
	for i in range(12, _quick_visible, -1):
		if Store.has_revision("quick-%02d" % i):
			_quick_visible = i
			break
	_mode = mode
	_can_save = can_save
	_preview_provider = preview_provider
	if _slot_domain != Store.active_mode():
		_slot_domain = Store.active_mode()
		_last = [0, 0, 0]
		bank = 0
		initial_slot = 0
	if hub != null and not hub.ui.values.remember_page:
		bank = 0
		initial_slot = 0
	_selected = clampi(initial_slot, 0, _limit() - 1)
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
	if hub != null and Store.active_mode() == _slot_domain:
		hub.remember_page(bank,_selected)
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
	close()
	closed.emit()


func _input(event: InputEvent) -> void:
	if _blocked():
		return
	if event is InputEventKey and event.pressed and event.keycode in [KEY_PAGEUP, KEY_PAGEDOWN]:
		_change_page(-1 if event.keycode == KEY_PAGEUP else 1)
		get_viewport().set_input_as_handled()
		return
	if not event is InputEventMouseButton:
		return
	if event.button_index not in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]:
		return
	var point: Vector2 = get_global_transform_with_canvas().affine_inverse() * event.position
	if not Rect2(Vector2.ZERO, size).has_point(point):
		return
	if event.pressed and (event.button_mask & MOUSE_BUTTON_MASK_LEFT) == 0:
		if hub == null or hub._wheel_ready(event):
			_change_page(-1 if event.button_index == MOUSE_BUTTON_WHEEL_UP else 1)
	get_viewport().set_input_as_handled()



func _build_header() -> void:
	var help := func() -> void:
		if hub != null:
			hub.help_page("save")
	_heading_save = H.heading(self, "保存进度", "Save", help, cancel)
	_heading_load = H.heading(self, "读取进度", "Load", help, cancel)
	_mode_label = _button(self, "Domain", Rect2(652, 47, 184, 48), "", "tab", _switch_domain)
	_mode_label.icon = H.icon("swap",19)
	_mode_label.alignment = HORIZONTAL_ALIGNMENT_LEFT
	H.font(_mode_label,19,H.MUTED)
	for i in BANKS.size():
		var b := _button(self, "Bank%d" % i, Rect2(49 + 88*i, 151, 81, 45), BANKS[i], "tab", _switch_bank.bind(i))
		b.toggle_mode = true
		b.set_meta("ui_tone","page")
		_tabs.append(b)
	_page_pick = _button(self, "PagePick", Rect2(417, 151, 128, 45), "", "back", _pick_page)
	_page_pick.icon = H.icon("down", 19)
	_page_pick.alignment = HORIZONTAL_ALIGNMENT_LEFT
	_page_pick.icon_alignment = HORIZONTAL_ALIGNMENT_RIGHT


func _switch_domain() -> void:
	if not _blocked() and hub != null:
		hub.switch_from_storage()


func _build_preview() -> void:
	_fill(self, "DetailRule", Rect2(573, 151, 1, 680), RULER)
	_blank = _label(self, "Vacant", Rect2(602, 525, 616, 128), "", 28, MUTED)
	_blank.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	var envelope := _texture(_blank, "Envelope", Rect2(252, -145, 112, 112))
	envelope.texture = H.icon("mail", 112)
	envelope.self_modulate = Color("#90adb7")
	_detail = Control.new()
	add_child(_detail)
	_detail.mouse_filter = MOUSE_FILTER_IGNORE
	var photo := _panel(_detail, "Photo", Rect2(610, 166, 598, 431), Color.WHITE)
	photo.add_theme_stylebox_override("panel", H.box(Color.WHITE, Color("#b7ac9466"), 1, 2, 12))
	photo.pivot_offset = photo.size/2.0
	photo.rotation_degrees = 1.2
	_panel(photo, "Mat", Rect2(14, 14, 570, 357), EMPTY)
	_preview = _texture(photo, "Preview", Rect2(14, 14, 570, 357))
	_preview.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	_placeholder = _label(photo, "PreviewPlaceholder", Rect2(14,14,570,357), "暂无预览", 26, MUTED)
	_placeholder.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	var tape := _fill(photo, "Tape", Rect2(209,-11,173,39), Color("#f1d396a6"))
	tape.rotation_degrees = -5
	_detail_number = _label(photo, "DetailNumber", Rect2(-10,40,102,43), "", 23, Color.WHITE)
	_detail_number.add_theme_stylebox_override("normal", H.box(RED, RED, 0, 1, 3))
	_detail_number.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_detail_number.rotation_degrees = -5
	_detail_number.add_theme_font_override("font", H.roman())
	_detail_title = _label(photo, "DetailTitle", Rect2(16,373,565,52), "", 25, INK, _bold)
	_detail_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_detail_time = _label(_detail, "DetailTime", Rect2(633,615,582,42), "", 18, MUTED)
	H.pic(_detail,H.icon("clock",18),Rect2(608,627,18,18),MUTED)
	_detail_time.add_theme_font_override("font", H.sans())
	_detail_line = _label(_detail, "DetailLine", Rect2(612,662,596,94), "", 23, INK)
	_detail_line.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_detail_line.max_lines_visible = 3
	_detail_line.vertical_alignment = VERTICAL_ALIGNMENT_TOP
	_detail_line.add_theme_constant_override("line_spacing",4)
	_detail_line.mouse_filter = MOUSE_FILTER_PASS
	_fill(_detail, "MemoRule", Rect2(608,770,604,1), RULER)
	_lock = _button(_detail,"Protect",Rect2(608,784,55,48),"","tab",_mark.bind("protected"))
	_star = _button(_detail,"Star",Rect2(671,784,55,48),"","tab",_mark.bind("starred"))
	_memo = _button(_detail,"Memo",Rect2(740,784,390,48),"","back",_mark.bind("memo"))
	_remove = _button(_detail,"Remove",Rect2(1151,784,55,48),"","tab",_mark.bind("remove"))
	_lock.icon = H.icon("lock")
	_star.icon = H.icon("star")
	_memo.icon = H.icon("pen")
	_remove.icon = H.icon("bin")
	_star.toggle_mode = true
	for b in [_star,_lock]:
		var clear := H.box(Color.TRANSPARENT,H.RULE,0)
		UI._skin(b,clear,clear,clear,H.INK,Color("#d79731") if b==_star else H.RED)
	_lock.toggle_mode = true
	_memo.clip_text = true
	_memo.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	_memo.alignment = HORIZONTAL_ALIGNMENT_LEFT
	_star.tooltip_text = "收藏档位"
	_remove.tooltip_text = "删除档位"


func _build_index() -> void:
	var index_paper := _panel(self, "IndexPaper", Rect2(49,211,492,622), Color.TRANSPARENT)
	for index in SLOTS_PER_PAGE:
		var row := _button(index_paper, "Slot%d" % (index + 1), Rect2(0, index * 105, 492, 95),
			"", "card", _choose_row.bind(index))
		row.toggle_mode = true
		_rows.append(row)
		_fill(row, "Accent", Rect2(-2,8,5,80), RED)
		var number := _label(row, "Number", Rect2(3,13,63,68), "", 21, MUTED)
		number.add_theme_font_override("font", H.roman())
		number.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		_fill(row, "Rule", Rect2(68,18,1,60), RULER)
		_panel(row, "ThumbnailMat", Rect2(82,11,99,74), EMPTY, RULER)
		_texture(row, "Thumbnail", Rect2(85,14,93,68))
		var dash := _texture(row, "EmptyDash", Rect2(115,32,32,32))
		dash.texture = H.icon("mail",32)
		dash.self_modulate = Color("#849cb0")
		_label(row, "SlotTitle", Rect2(195,12,241,38), "", 22, INK)
		var clock := _label(row, "SlotTime", Rect2(195,52,243,32), "", 16, MUTED)
		clock.add_theme_font_override("font", H.sans())
		_texture(row,"Flag",Rect2(451,34,27,27))


func _build_footer() -> void:
	_previous_page = _button(self,"PreviousPage",Rect2(188,878,46,46),"","back",_change_page.bind(-1))
	_next_page = _button(self,"NextPage",Rect2(352,878,46,46),"","back",_change_page.bind(1))
	_previous_page.tooltip_text = "上一页"
	_next_page.tooltip_text = "下一页"
	_previous_page.icon = H.icon("left")
	_next_page.icon = H.icon("right")
	_next_page.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_page_number = _label(self,"PageNumber",Rect2(235,878,116,46),"",22,INK)
	_page_number.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_page_number.add_theme_font_override("font", H.roman(false))
	_save_reason = _label(self,"SaveReason",Rect2(551,878,358,46),"",19,RED)
	_save_reason.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_mode_switch = _button(self,"ModeSwitch",Rect2(978,878,121,46),"","secondary",_switch_mode)
	_mode_switch.icon = H.icon("swap")
	_primary = _button(self,"Submit",Rect2(1112,878,119,46),"","primary",_submit)
	_primary.add_theme_font_size_override("font_size",24)


func _mark(field: String) -> void:
	if _blocked():
		return
	var entry := _slots[_selected]
	var key := key_at(_selected)
	var revision: int = entry.get("sequence", -1)
	var mode := _slot_domain
	var write := func(value: Variant) -> void:
		if not Store.annotate(key, field, value, revision, mode):
			if hub != null:
				hub.ui.storage_feedback("未能更新档位，请检查写入权限后重试。")
		elif hub != null:
			if field == "remove":
				hub.ui._show_feedback("档位已清空。",false,["档位已清空","可在此保存新的阅读位置","mail"])
			else:
				hub.ui.storage_feedback("档位信息已更新。")
		_render_page()
	if field == "remove":
		Sheet.create(self, "删除档位 %s？" % _number(_selected), "该档位的进度和备注将从列表中清除。", "删除", write.bind(true))
	elif field == "memo":
		var panel = Sheet.create(self, "档位备注", "", "完成", Callable(), 335,"Memo")
		var edit: LineEdit = panel.editor(str(entry.get("memo","")),20,"写下想记住的一句话，最多 20 字")
		H.rect(edit,42,117,635,90)
		panel.on_accept = func() -> void: write.call(edit.text)
	else:
		write.call(not entry.get(field, false))


func _switch_mode() -> void:
	if _blocked():
		return
	_mode = "load" if _mode == "save" else "save"
	_render_selection()
	mode_changed.emit(_mode, _selected)


func _switch_bank(index: int) -> void:
	if _blocked():
		return
	_last[bank] = _selected
	bank = index
	_selected = clampi(_last[bank], 0, _limit() - 1)
	_render_page()


func _pick_page() -> void:
	if _blocked():
		return
	var sheet = Sheet.create(self, "选择页码", "", "", Callable(), 444,"Pages")
	sheet.cancel.text = "返回"
	for i in _pages():
		var jump := func() -> void:
			sheet.dismiss()
			_change_page(i - _page_index())
		sheet.button("%02d" % (i+1), Rect2(49+(i%5)*127,108+floori(i/5.0)*61,113,47), jump, "red" if i == _page_index() else "normal")


func _change_page(offset: int) -> void:
	if _blocked():
		return
	var target_page := clampi(_page_index() + offset, 0, _pages()-1)
	_selected = mini(target_page * SLOTS_PER_PAGE + _selected % SLOTS_PER_PAGE, _limit() - 1)
	_render_page()


func _page_index() -> int:
	return floori(float(_selected) / SLOTS_PER_PAGE)


func _render_page() -> void:
	var page := _page_index()
	for i in BANKS.size():
		_tabs[i].set_pressed_no_signal(bank == i)
	for i in SLOTS_PER_PAGE:
		var index := page*SLOTS_PER_PAGE+i
		var row := _rows[i]
		var entry := _slots[index]
		row.visible = index < _limit()
		row.get_node("Number").text = _number(index)
		row.get_node("SlotTitle").text = entry.get("title","空档位")
		var stamp := str(entry.get("time","No data"))
		if stamp.length()>=16 and stamp[4] == "-" and stamp[7] == "-" and stamp[13] == ":":
			stamp = stamp.substr(5,5).replace("-",".")+"　 "+stamp.substr(11,5)
		row.get_node("SlotTime").text = ("部分损坏　" if entry.get("damaged_peer") else "备份　" if entry.get("backup_recovered") else "") + stamp
		row.get_node("Thumbnail").texture = entry.get("texture")
		row.get_node("EmptyDash").visible = not entry.has("texture")
		var flag: TextureRect = row.get_node("Flag")
		flag.visible = not entry.is_empty()
		flag.texture = H.icon("lock" if entry.get("protected") else "star" if entry.get("starred") else "right",27)
		flag.self_modulate = RED if entry.get("protected") else Color("#b57221") if entry.get("starred") else RULER
	_page_pick.text = "第 %02d 页" % (page + 1)
	_page_number.text = "%02d  /  %02d" % [page + 1, _pages()]
	_previous_page.disabled = page == 0
	_next_page.disabled = page >= _pages() - 1
	_render_selection()


func _choose_row(index: int) -> void:
	if not _blocked() and _rows[index].visible:
		_selected = _page_index() * SLOTS_PER_PAGE + index
		_render_selection()


func _render_selection() -> void:
	for i in SLOTS_PER_PAGE:
		var selected := i == _selected % SLOTS_PER_PAGE
		_rows[i].set_pressed_no_signal(selected)
		_rows[i].get_node("Accent").visible = selected
		_rows[i].get_node("Number").add_theme_color_override("font_color",Color("#7b5555"))
		var title: Label = _rows[i].get_node("SlotTitle")
		title.add_theme_color_override("font_color",RED if selected else MUTED if title.text=="空档位" else INK)
	var entry := _slots[_selected]
	var empty := entry.is_empty()
	var locked: bool = entry.get("protected", false)
	var damaged: bool = entry.get("damaged", false)
	var read_only: bool = entry.get("damaged_peer",false)
	var saving := _mode == "save"
	var retired_quick: bool = bank == 1 and hub != null and _selected >= hub.quick_capacity()
	_mode_label.text = "全通关进度" if _slot_domain == "cleared" else "我的进度"
	_heading_save.visible = saving
	_heading_load.visible = not saving
	_mode_switch.text = "读档" if saving else "存档"
	_primary.text = "保存" if saving else "读取"
	_primary.icon = H.icon("save" if saving else "load")
	_primary.disabled = (not _can_save or read_only or retired_quick or locked or bank == 2 or damaged) if saving else (empty or damaged)
	_save_reason.text = "同槽有损坏记录，只供读取" if read_only else "自动档只供读取" if bank == 2 else "轮换范围外，只供读取" if retired_quick else "该档位已保护" if locked else "存档无法读取" if damaged else ""
	_save_reason.visible = saving
	_blank.visible = empty
	_blank.text = "空档位　%s\n%s" % [_number(_selected), "保存当前阅读位置" if saving and not _primary.disabled else "暂时没有可读取的进度"]
	_detail.visible = not empty
	_preview.texture = entry.get("texture")
	_placeholder.visible = not _preview.texture
	_detail_number.text = _number(_selected)
	_detail_title.text = str(entry.get("title", ""))
	_detail_title.tooltip_text = _detail_title.text
	_detail_title.mouse_filter = MOUSE_FILTER_PASS
	_detail_time.text = ("同槽另有损坏记录，仅供读取　" if read_only else "备份记录　" if entry.get("backup_recovered") else "") + str(entry.get("time", "")) + "　　 " + str(entry.get("speaker", ""))
	_detail_line.text = str(entry.get("line", ""))
	_detail_line.tooltip_text = _detail_line.text
	_lock.disabled = damaged or read_only
	_lock.set_pressed_no_signal(locked)
	_lock.tooltip_text = "解除保护" if locked else "保护档位"
	_star.disabled = damaged or read_only
	_star.set_pressed_no_signal(entry.get("starred",false))
	_star.tooltip_text = "取消收藏" if _star.button_pressed else "收藏档位"
	if _star.button_pressed:
		if _star_full == null:
			_star_full = H.svg('<path fill="white" d="%s"/>' % H.V.PATHS.star,24,24,"0 0 24 24")
		_star.icon = _star_full
	else:
		_star.icon = H.icon("star")
	_remove.disabled = locked or damaged or read_only
	_memo.disabled = damaged or read_only
	_remove.tooltip_text = "同槽另有损坏记录，请保留文件并另选档位。" if read_only else "删除档位"
	_memo.text = str(entry.get("memo", ""))
	if _memo.text.is_empty():
		_memo.text = "添加备注"
	_memo.tooltip_text = _memo.text


func _submit() -> void:
	if not _primary.disabled and not _blocked():
		slot_requested.emit(_selected)



func _button(parent: Control, node_name: String, bounds: Rect2, caption: String, variant: String, action: Callable) -> Button:
	var button := UI.make_button(caption, variant)
	button.name = node_name
	button.position = bounds.position
	button.size = bounds.size
	button.focus_mode = Control.FOCUS_ALL
	if variant == "primary":
		button.add_theme_font_override("font",_bold)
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
	label.add_theme_font_override("font", H.hui())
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
