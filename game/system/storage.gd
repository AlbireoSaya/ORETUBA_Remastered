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
const INK := Color("#143b5c")
const RED := Color("#1676ae")
const MUTED := Color("#486981")
const RULER := Color("#a7c4d880")
const EMPTY := Color("#e9f5fbcf")
const BANKS := ["手动", "快速", "自动"]
var hub
var bank := 0
var _quick_visible := 6
var _tabs: Array[Button] = []
var _memo: Button
var _lock: Button
var _star: Button
var _remove: Button
var _heading_save: Control
var _heading_load: Control
var _mode_label: Button
var _page_pick: Button
var _slot_domain := ""
var _last := [0, 0, 0]
var _bold: FontVariation
var _slots: Array[Dictionary] = []
var _rows: Array[Button] = []
var _preview_provider := Callable()
var _selected := 0
var _mode := "save"
var _can_save := true
var _mode_switch: Button
var _detail_number: Label
var _detail_time: Label
var _detail_line: Label
var _previous_page: Button
var _next_page: Button
var _save_reason: Label
var _primary: Button
var _latest: Button
var _expand: Button
var _load_tab: Button
var _newest := -1



func _ready() -> void:
	prepare_layout()


func prepare_layout() -> void:
	if not _rows.is_empty():
		return
	if theme and not theme.default_font:
		theme.default_font = H.system_face(PackedStringArray(["Microsoft YaHei", "Noto Sans CJK SC", "SimHei"]))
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
	return "%03d" % (index+1) if bank==0 else ("Q" if bank==1 else "A")+"%02d" % (index+1)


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
	var view:=Store.DirectoryView.new()
	for i in range(12, _quick_visible, -1):
		if Store.view_exists(view,"quick-%02d" % i):
			_quick_visible = i
			break
	var receipt := get_node_or_null("Receipt") as Label
	if receipt != null:
		H.rect(receipt,390,103,298,71)
		H.font(receipt,16,H.RED,"sans")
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
	var focus := get_viewport().gui_get_focus_owner()
	if _rows.has(focus) and event.is_pressed() and (event is InputEventKey or event is InputEventJoypadButton):
		var delta := -1 if event.is_action("ui_left") else 1 if event.is_action("ui_right") else -3 if event.is_action("ui_up") else 3 if event.is_action("ui_down") else 0
		if delta != 0:
			var target := _selected+delta
			if target >= 0 and target < _limit():
				if floori(target/6.0) != _page_index():
					_selected = target
					_render_page(false)
				else:
					_choose_row(target%6)
				_rows[target%6].grab_focus()
				get_viewport().set_input_as_handled()
			return
		if event.is_action_pressed("ui_accept") and focus == _rows[_selected%6]:
			_submit()
			get_viewport().set_input_as_handled()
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
	_heading_save = _headline("保存进度","Save")
	_heading_load = _headline("读取进度","Load")
	_fill(self,"HeaderRule",Rect2(49,98,1182,1),RULER)
	_panel(self,"ModeTray",Rect2(510,24,260,51),Color("#d6e7f16e"))
	_mode_switch = _button(self,"ModeSwitch",Rect2(515,28,125,43),"存档","check",_set_mode.bind("save"))
	_mode_switch.toggle_mode = true
	_mode_switch.icon = H.icon("save",19)
	_load_tab = _button(self,"LoadMode",Rect2(640,28,125,43),"读档","check",_set_mode.bind("load"))
	_load_tab.toggle_mode = true
	_load_tab.icon = H.icon("load",19)
	_mode_label = _button(self,"Domain",Rect2(923,26,162,48),"","back",_switch_domain)
	_mode_label.icon = H.icon("swap",18)
	var help := _button(self,"Help",Rect2(1088,26,44,48),"","back",func() -> void:
		if hub != null: hub.help_page("save"))
	help.icon = H.icon("help",23)
	help.tooltip_text = "操作帮助"
	var back := _button(self,"Back",Rect2(1140,26,91,48),"返回","back",cancel)
	back.icon = H.icon("back",19)
	for i in BANKS.size():
		var b := _button(self,"Bank%d" % i,Rect2(49+117*i,119,105,46),BANKS[i],"tab",_switch_bank.bind(i))
		b.toggle_mode = true
		b.set_meta("ui_tone","page")
		_tabs.append(b)
	_latest = _button(self,"Recent",Rect2(1041,120,126,46),"最新档","back",_jump_latest)
	_latest.icon = H.icon("clock",19)
	var prefs := _button(self,"ProgressSettings",Rect2(1183,120,48,46),"","back",_progress_settings)
	prefs.icon = H.icon("settings",21)
	prefs.tooltip_text = "存档与进度设置"

func _headline(cn: String, en: String) -> Control:
	var heading := Control.new()
	add_child(heading)
	heading.mouse_filter = MOUSE_FILTER_IGNORE
	H.rect(heading,49,16,339,68)
	H.pic(heading,H.sticker("bird"),Rect2(0,11,46,46))
	H.label(heading,cn,Rect2(59,0,205,68),40,H.INK,"hui",HORIZONTAL_ALIGNMENT_LEFT,4)
	H.label(heading,en,Rect2(257,6,81,62),20,H.MUTED,"roman")
	return heading

func _progress_settings() -> void:
	if _blocked() or hub == null:
		return
	hub.open_storage_settings(_mode,_selected)

func _switch_domain() -> void:
	if not _blocked() and hub != null:
		hub.switch_from_storage()

func _build_preview() -> void:
	_fill(self,"DetailRule",Rect2(49,790,1182,1),RULER)
	_detail_number = _label(self,"DetailNumber",Rect2(55,797,62,65),"",20,MUTED,H.roman(false))
	_detail_time = _label(self,"DetailTime",Rect2(117,797,211,65),"",16,MUTED,H.sans())
	_detail_line = _label(self,"DetailLine",Rect2(336,797,826,65),"",19,INK,H.sans())
	_detail_line.mouse_filter = MOUSE_FILTER_PASS
	_expand = _button(self,"Expand",Rect2(1179,808,45,43),"","back",_expand_record)
	_expand.icon = H.icon("full",19)
	_expand.tooltip_text = "展开存档详情"

func _expand_record() -> void:
	if _blocked() or _slots[_selected].is_empty():
		return
	var entry := _slots[_selected]
	var sheet = Sheet.create(self,"存档详情　"+_number(_selected),"","",Callable(),684,"")
	sheet.prior = _rows[_selected % SLOTS_PER_PAGE]
	sheet.cancel.text = "返回档位"
	sheet.cancel.icon = H.icon("back",20)
	var preview := _texture(sheet.card,"Preview",Rect2(41,112,333,250))
	preview.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	preview.texture = entry.get("texture")
	if preview.texture == null:
		var missing := _label(sheet.card,"Missing",Rect2(41,112,333,250),_missing(entry),20,MUTED)
		missing.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		missing.add_theme_stylebox_override("normal",H.box(EMPTY,H.RULE,1,8))
	var title := sheet.label("",Rect2(393,108,286,86),24) as Label
	title.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	title.clip_text = true
	title.text = str(entry.get("title",""))
	if title.get_line_count() > 2:
		title.add_theme_font_size_override("font_size", 20)
		title.max_lines_visible = 2
		title.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
		title.mouse_filter = MOUSE_FILTER_PASS
		title.tooltip_text = title.text
	var who: String = str(entry.get("speaker",""))
	_label(sheet.card,"Speaker",Rect2(393,198,286,35),who,19,INK,H.sans())
	_label(sheet.card,"Stamp",Rect2(393,237,285,32),_stamp(entry),17,MUTED,H.sans())
	_scroll_text(sheet.card,"Memo",str(entry.get("memo","")),Rect2(393,274,286,94),18)
	_scroll_text(sheet.card,"Dialogue",str(entry.get("line","")),Rect2(44,392,632,170),21)

func _scroll_text(parent: Control,id: String,words: String,bounds: Rect2,px: int) -> void:
	var text := RichTextLabel.new()
	text.name = id
	text.text = words
	text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	text.add_theme_font_override("normal_font",H.sans())
	text.add_theme_color_override("default_color",INK)
	text.add_theme_font_size_override("normal_font_size",px)
	text.add_theme_constant_override("line_separation",4)
	text.position = bounds.position
	text.size = bounds.size
	text.focus_mode = FOCUS_ALL
	parent.add_child(text)

func _build_index() -> void:
	var index_paper := _panel(self,"IndexPaper",Rect2(49,184,1182,586),Color.TRANSPARENT)
	for i in SLOTS_PER_PAGE:
		var row := _button(index_paper,"Slot%d" % (i+1),Rect2(401*(i%3),302*floori(i/3.0),380,283),"","card",_choose_row.bind(i))
		row.toggle_mode = true
		_rows.append(row)
		UI._skin(row,H.box(Color("#fcfeffed"),Color("#bed5e17d"),1,12,3),H.box(Color("#f2faff"),Color("#85bedc"),2,12,4),H.box(Color("#eef9ff"),Color("#2286bd"),2,12,4),INK,INK)
		var mat := _panel(row,"ThumbnailMat",Rect2(8,9,364,188),EMPTY)
		mat.add_theme_stylebox_override("panel",H.box(EMPTY,Color.TRANSPARENT,0,7))
		var thumbnail := _texture(row,"Thumbnail",Rect2(8,9,364,188))
		thumbnail.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		var missing := _label(row,"EmptyDash",Rect2(17,17,346,174),"",21,MUTED,H.sans())
		missing.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		H.pic(row,H.svg('<path fill="#0b2744" fill-opacity=".8" d="M0 0H66L59 16 66 32H0Z"/>',66,32,"0 0 66 32"),Rect2(8,155,66,32))
		var number := _label(row,"Number",Rect2(9,155,58,32),"",20,Color.WHITE,H.roman())
		number.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		_label(row,"SlotTitle",Rect2(20,199,227,43),"",24,INK)
		_label(row,"SlotTime",Rect2(20,240,344,33),"",16,MUTED,H.sans())
		var badge := _label(row,"Latest",Rect2(247,213,46,25),"最新",15,Color.WHITE,H.sans())
		badge.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		badge.add_theme_stylebox_override("normal",H.box(H.RED,H.RED,0,3))
		H.pic(row,H.icon("heart",20),Rect2(307,214,19,19),Color("#c87b51")).name = "Fav"
		H.pic(row,H.icon("lock",20),Rect2(340,214,19,19),MUTED).name = "Lock"

func _build_footer() -> void:
	_fill(self,"FooterRule",Rect2(49,872,1182,1),RULER)
	_previous_page = _button(self,"PreviousPage",Rect2(49,893,43,46),"","back",_change_page.bind(-1))
	_next_page = _button(self,"NextPage",Rect2(258,893,43,46),"","back",_change_page.bind(1))
	_previous_page.tooltip_text = "上一页"
	_next_page.tooltip_text = "下一页"
	_previous_page.icon = H.icon("left",19)
	_next_page.icon = H.icon("right",19)
	_page_pick = _button(self,"PagePick",Rect2(97,893,155,46),"","back",_pick_page)
	_page_pick.icon = H.icon("down",17)
	_page_pick.icon_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_page_pick.tooltip_text = "页码直达"
	_memo = _button(self,"Memo",Rect2(335,893,189,46),"","back",_mark.bind("memo"))
	_memo.icon = H.icon("pen",19)
	_memo.clip_text = true
	_memo.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	_star = _button(self,"Star",Rect2(530,893,112,46),"收藏","back",_mark.bind("starred"))
	_star.icon = H.icon("heart",19)
	_lock = _button(self,"Protect",Rect2(649,893,135,46),"保护","back",_mark.bind("protected"))
	_lock.icon = H.icon("lock",19)
	_remove = _button(self,"Remove",Rect2(792,893,46,46),"","back",_mark.bind("remove"))
	_remove.icon = H.icon("bin",19)
	_save_reason = _label(self,"SaveReason",Rect2(855,880,166,72),"",16,MUTED,H.sans())
	_save_reason.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_primary = _button(self,"Submit",Rect2(1045,891,186,49),"","primary",_submit)
	_primary.add_theme_font_size_override("font_size",22)

func _mark(field: String) -> void:
	if _blocked() or bank == 2 or _slots[_selected].is_empty() or _slots[_selected].get("damaged",false) or _slots[_selected].get("damaged_peer",false):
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
	if field == "memo" and entry.get("preview_hidden",false):
		return
	if field == "remove":
		Sheet.create(self, "删除档位 %s？" % _number(_selected), "该档位的进度和备注将从列表中清除。", "删除", write.bind(true))
	elif field == "memo":
		var panel = Sheet.create(self, "档位备注", "", "完成", Callable(), 335,"Memo")
		var edit: LineEdit = panel.editor(str(entry.get("memo","")),48,"写下想记住的一句话，最多 48 字")
		H.rect(edit,42,117,635,90)
		panel.on_accept = func() -> void: write.call(edit.text)
	else:
		write.call(not entry.get(field, false))


func _set_mode(next: String) -> void:
	if next == _mode or (next == "save" and not _can_save) or (next == "load" and _load_tab.disabled):
		_render_selection()
		return
	_switch_mode()

func _switch_mode() -> void:
	if _blocked():
		return
	_mode = "load" if _mode == "save" else "save"
	_render_selection()
	mode_changed.emit(_mode, _selected)


func _switch_bank(index: int, initial_slot := -1) -> void:
	if _blocked():
		return
	_last[bank] = _selected
	bank = index
	_selected = clampi(_last[bank] if initial_slot < 0 else initial_slot, 0, _limit() - 1)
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
	var current := _page_index()
	var target_page := clampi(current + offset, 0, _pages()-1)
	if offset != 0 and target_page == current:
		return
	var focus_row := _rows.has(get_viewport().gui_get_focus_owner())
	_selected = mini(target_page * SLOTS_PER_PAGE + _selected % SLOTS_PER_PAGE, _limit() - 1)
	_render_page(false)
	if focus_row:
		_rows[_selected % SLOTS_PER_PAGE].grab_focus()


func _page_index() -> int:
	return floori(float(_selected) / SLOTS_PER_PAGE)


func _missing(entry: Dictionary) -> String:
	if entry.get("preview_hidden"):
		return "预览已隐藏"
	if entry.get("damaged"):
		return "存档无法读取"
	return "＋" if entry.is_empty() else "未保存画面"

func _stamp(entry: Dictionary) -> String:
	return str(entry.get("time","")).left(19).replace("-",".").replace("T"," ")

func _jump_latest() -> void:
	if _blocked() or _newest < 0:
		return
	_refresh_latest()
	if _newest >= 0:
		_selected = _newest
	_render_page(false)
	_rows[_selected%SLOTS_PER_PAGE].grab_focus()

func _refresh_latest() -> void:
	if hub != null:
		var key: String = hub._pick([bank],false,true)
		_newest = -1 if key.is_empty() else maxi(0,key.get_slice("-",1).to_int()-1)
		if _newest >= _limit():
			_newest = -1

func _render_page(refresh_latest := true) -> void:
	var page := _page_index()
	for i in BANKS.size():
		_tabs[i].set_pressed_no_signal(bank == i)
	# The badge is a snapshot of this bank. Page turns still read all
	# visible records. Refresh on open, bank change, edits and explicit
	# reloads. Jumping to the latest save rechecks it before moving.
	if refresh_latest:
		_refresh_latest()
	_latest.disabled = _newest < 0
	for i in SLOTS_PER_PAGE:
		var index := page*SLOTS_PER_PAGE+i
		var row := _rows[i]
		var entry := _slots[index]
		row.visible = index < _limit()
		row.get_node("Number").text = _number(index)
		row.get_node("SlotTitle").text = entry.get("title","空档位")
		var stamp := _stamp(entry)
		if stamp.length() >= 16:
			stamp = stamp.substr(5,11)
		var who := str(entry.get("speaker","")).left(10)
		var note := "部分损坏　" if entry.get("damaged_peer") else "备份　" if entry.get("backup_recovered") else ""
		if who != "":
			note += who + "　·　"
		row.get_node("SlotTime").text = "尚未保存" if entry.is_empty() else note+stamp
		row.get_node("Thumbnail").texture = entry.get("texture")
		var missing: Label = row.get_node("EmptyDash")
		missing.text = _missing(entry)
		missing.visible = not entry.has("texture")
		missing.add_theme_font_size_override("font_size",40 if entry.is_empty() else 19)
		row.get_node("Latest").visible = index == _newest and not entry.is_empty() and not entry.get("damaged", false)
		row.get_node("Fav").visible = entry.get("starred",false)
		row.get_node("Lock").visible = entry.get("protected",false)
		row.accessibility_name = _number(index)+"　"+row.get_node("SlotTitle").text+("　已保护" if entry.get("protected") else "")
	_page_pick.text = "%02d　/　%02d" % [page+1,_pages()]
	_page_pick.disabled = _pages() == 1
	_previous_page.disabled = page == 0
	_next_page.disabled = page >= _pages()-1
	_render_selection()

func _choose_row(index: int) -> void:
	if not _blocked() and _rows[index].visible:
		_selected = _page_index()*SLOTS_PER_PAGE+index
		_render_selection()

func _render_selection() -> void:
	for i in SLOTS_PER_PAGE:
		_rows[i].set_pressed_no_signal(i == _selected%SLOTS_PER_PAGE)
	var entry := _slots[_selected]
	var empty := entry.is_empty()
	var locked: bool = entry.get("protected",false)
	var damaged: bool = entry.get("damaged",false)
	var read_only: bool = entry.get("damaged_peer",false)
	var saving := _mode == "save"
	var retired: bool = bank == 1 and hub != null and _selected >= hub.quick_capacity()
	_mode_label.text = "全通关进度" if _slot_domain == "cleared" else "我的进度"
	_heading_save.visible = saving
	_heading_load.visible = not saving
	_mode_switch.set_pressed_no_signal(saving)
	_load_tab.set_pressed_no_signal(not saving)
	_load_tab.disabled = hub != null and not hub.ui.can_load()
	_mode_switch.disabled = not _can_save
	_primary.text = ("保存　" if saving else "读取　")+_number(_selected)
	_primary.icon = H.icon("save" if saving else "load",20)
	_primary.disabled = (not _can_save or read_only or retired or locked or bank == 2 or damaged) if saving else (empty or damaged or _load_tab.disabled)
	_save_reason.text = ""
	if damaged:
		_save_reason.text = "存档损坏，请选择其他进度"
	elif read_only:
		_save_reason.text = "同槽有损坏记录，只供读取"
	elif saving:
		if not _can_save:
			_save_reason.text = "当前位置无法存档"
		elif bank == 2 or retired:
			_save_reason.text = "自动档只供读取" if bank == 2 else "轮换范围外，不可覆盖"
		elif locked:
			_save_reason.text = "已保护，解除保护后才能覆盖"
	elif empty:
		_save_reason.text = "暂无进度可读取"
	_detail_time.text = _stamp(entry)
	_detail_number.text = _number(_selected)
	_detail_line.text = str(entry.get("line","此处还没有存档。")).replace("\n","　")
	_detail_line.tooltip_text = _detail_line.text
	_expand.visible = not empty
	var immutable := empty or damaged or read_only or bank == 2
	_lock.disabled = immutable
	_lock.text = "解除保护" if locked else "保护"
	_star.disabled = immutable
	_star.text = "已收藏" if entry.get("starred",false) else "收藏"
	_star.add_theme_color_override("icon_normal_color",Color("#b96a37") if entry.get("starred") else INK)
	_remove.disabled = locked or immutable
	_memo.disabled = immutable or entry.get("preview_hidden",false)
	_remove.tooltip_text = "自动档只读" if bank == 2 else "已保护，不能删除" if locked else "删除档位"
	_memo.text = str(entry.get("memo",""))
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
	button.add_theme_font_size_override("font_size",19 if variant != "tab" else 24)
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
