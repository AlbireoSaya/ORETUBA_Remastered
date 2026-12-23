extends Control
## H r12: one live projection, nine routes, independent cameras for story sections.
signal closed
signal hover_requested
signal down_requested
signal active_page_changed(page_id: String)
signal slot_requested(slot: Dictionary)
signal slot_hovered(slot: Dictionary, anchor: Rect2)

const H := preload("res://formal/ui/h12.gd")
const Book := preload("res://flowchart/flow_library.gd")
const UI := preload("res://flowchart/flow_ui.gd")
const Canvas := preload("res://flowchart/flow_canvas.gd")
const Mini := preload("res://flowchart/flow_minimap.gd")
const Sheets := preload("res://flowchart/flow_sheets.gd")
const Voice := preload("res://flowchart/flow_guide_voices.gd")
const After := preload("res://formal/flow_ota_good_ending_guide.gd")
const PORT := Rect2(49,200,906,597)
const ROUTES := ["common","asuka","kyo","misaki","hiyoko","naru","ai","kobato","prelude"]
const LEGEND := [["◇ 当前章",H.RED],["✓ 已选择",Book.GREEN],["× 未选择",H.RED],["┄ 待探索",H.MUTED],["◆ 攻略推荐",Book.BLUE],["◆ 新 CG",Book.GOLD]]
var _provider
var _book := Book.new()
var _canvas := Canvas.new()
var _minimap := Mini.new()
var _sheets := Sheets.new()
var _voice := Voice.new()
var _page_cameras := {}
var _section_memory := {}
var _route_names := {}
var _route_buttons := {}
var _active_page := ""
var _section_id := ""
var _camera_key := ""
var _sections: Array[Dictionary] = []
var _section := {}
var _view := {}
var _legend: Array[Label] = []
var _target_hero: TextureRect
var _guide_name: Label
var _guide_label: Label
var _guide_arrow: TextureRect
var _status: Label
var _jump_previous: Button
var _jump_next: Button
var _guide_button: Button
var _domain: Button
var _section_button: Button
var _section_name: Label
var _section_title: Label
var _zoom: Button
var _latest: Button
var _locate: Button
var _hint: Button
var _quick: Button
var _more: Button
var _catalog: Array[Button] = []
var _last_current := ""
var _progress_page := ""
var _notice_token := 0

func _ready() -> void:
	set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	mouse_filter = MOUSE_FILTER_STOP
	mouse_force_pass_scroll_events = false
	H.paper(self)
	H.heading(self,"流程图","Flowchart")
	_button("HelpButton","",Rect2(1047,47,44,49),_open_help,"help","flat",26,"本页帮助")
	_button("ReturnButton","返回",Rect2(1122,47,109,49),cancel,"back","flat",26)
	UI.rule(self,Vector2(1109,53),Vector2(1109,90),false)
	_domain = _button("ProgressMode","我的进度",Rect2(648,49,148,46),_change_domain,"swap","flat",21,"切换进度")
	_domain.icon_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_domain.alignment = HORIZONTAL_ALIGNMENT_CENTER
	for i in 2:
		_catalog.append(_button("ByRoute" if i==0 else "FullCatalog","按路线" if i==0 else "完整目录",
			Rect2(697+i*92,49,90+i*16,43),_switch_catalog.bind(i==1),"","flat",20))
		var tab := _catalog[i]
		tab.draw.connect(func() -> void:
			if not tab.get_meta("selected",false): return
			var right := tab.size.x-14.
			tab.draw_colored_polygon(PackedVector2Array([Vector2(14,41),Vector2(right-5,39),Vector2(right,40.5),Vector2(24,43),Vector2(15,42.5)]),H.RED))
	_section_button = _button("Sections","",Rect2(49,143,479,49),_open_directory.bind(true),"down","flat",21,"章节选择")
	_section_button.icon_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_section_name = UI.caption(_section_button,"",Rect2(5,0,180,49),29,H.RED)
	_section_title = UI.caption(_section_button,"",Rect2(194,0,240,49),21)
	_section_button.draw.connect(func() -> void:
		var x := _section_title.position.x-13
		_section_button.draw_line(Vector2(x,10),Vector2(x,39),H.RULE,1.))
	_hint = _button("GoodEnd","好结局提示",Rect2(370,148,180,39),_toggle_hint,"star","soft",18)
	_quick = _button("QuickJump","快速跳转",Rect2(635,148,173,39),_quick_jump,"","normal",21)
	_quick.icon = UI.plane()
	_quick.add_theme_constant_override("icon_max_width",21)
	_quick.add_theme_color_override("icon_normal_color",H.RED)
	_quick.add_theme_color_override("icon_hover_color",Color("#ffdda5"))
	_quick.add_theme_color_override("icon_focus_color",H.RED)
	_more = _button("QuickMore","",Rect2(771,148,37,39),_open_quick,"down","normal",17,"选择其他个人线")
	H.pic(_quick,H.icon("down",16),Rect2(142,11,16,16),H.MUTED).name = "Arrow"
	for b in [_quick,_more]:
		b.add_theme_stylebox_override("normal",H.box(Color("#f9faf2"),Color("#829ead"),1,2,2))
		b.add_theme_stylebox_override("hover",H.box(Color("#254965"),H.DEEP,1,2,2))
		b.add_theme_stylebox_override("pressed",H.box(Color("#973f48"),H.RED,1,2))
	_quick.mouse_entered.connect(func() -> void: _quick.get_node("Arrow").self_modulate=H.PAPER)
	_quick.mouse_exited.connect(func() -> void: _quick.get_node("Arrow").self_modulate=H.MUTED)
	UI.rule(self,Vector2(825,151),Vector2(825,184),false)
	_button("Directory","章节目录",Rect2(834,146,120,43),_open_directory.bind(false),"find","flat",19,"搜索标题或编号")
	_canvas.name = "Graph"
	add_child(_canvas)
	_canvas.position = PORT.position
	_canvas.size = PORT.size
	_canvas.slot_selected.connect(_select)
	_canvas.slot_hovered.connect(func(slot: Dictionary, bounds: Rect2) -> void:
		slot_hovered.emit(slot, Rect2(PORT.position+bounds.position,bounds.size)))
	_canvas.chapter_action.connect(_chapter_action)
	_canvas.browsing.connect(_anchor)
	_canvas.hover_requested.connect(hover_requested.emit)
	_canvas.down_requested.connect(down_requested.emit)
	_canvas.zoom_changed.connect(_zoom_changed)
	_canvas.zoom_requested.connect(_show_mini)
	_canvas.camera_changed.connect(_camera_changed)
	_minimap.name = "FlowMinimap"
	add_child(_minimap)
	_minimap.mouse_filter = MOUSE_FILTER_IGNORE
	var lx := 49.
	for i in LEGEND.size():
		var w := ceilf(H.sans().get_string_size("┄ 目录连接" if i==3 else LEGEND[i][0],HORIZONTAL_ALIGNMENT_LEFT,-1,16).x)+4.
		_legend.append(UI.caption(self,LEGEND[i][0],Rect2(lx,803,w,42),16,LEGEND[i][1],"sans"))
		lx += w+12.
	UI.caption(self,"拖动平移　Ctrl ＋ 滚轮缩放",Rect2(721,801,234,42),15,H.MUTED,"sans",HORIZONTAL_ALIGNMENT_RIGHT)
	UI.rule(self,Vector2(978,143),Vector2(978,841))
	UI.ruler(self,"路线",Rect2(995,144,235,34))
	_build_routes()
	_button("ZoomOut","",Rect2(49,872,45,50),_canvas.zoom_by.bind(-1.),"minus","flat",22,"缩小")
	_zoom = _button("Zoom","74%",Rect2(94,872,82,50),_canvas.zoom_by.bind(0.),"","flat",22,"恢复 74%")
	H.font(_zoom,22,H.INK,"georgia")
	_button("ZoomIn","",Rect2(176,872,45,50),_canvas.zoom_by.bind(1.),"plus","flat",22,"放大")
	_button("MiniMap","",Rect2(226,872,48,50),_toggle_mini,"map","flat",24,"章节小地图")
	UI.caption(self,"跳转选项",Rect2(326,872,104,50),21)
	_jump_previous = _button("PreviousChoice","",Rect2(423,872,46,50),_near.bind(-1),"up","flat",23,"上一个选项章节")
	_jump_next = _button("NextChoice","",Rect2(472,872,46,50),_near.bind(1),"down","flat",23,"下一个选项章节")
	_latest = _button("Latest","最新进度",Rect2(563,871,174,52),_locate_latest,"clock","normal",22)
	_locate = _button("Locate","定位当前章",Rect2(780,871,190,52),_locate_current,"locate","normal",22)
	_guide_button = _button("Guide","攻略模式",Rect2(1034,867,197,61),_open_guide,"compass","normal",22)
	_target_hero = UI.route_portrait(_guide_button,"asuka",Rect2(18,11,39,39))
	_guide_label = UI.caption(_guide_button,"攻略模式",Rect2(69,5,86,23),18,H.PAPER,"hui",HORIZONTAL_ALIGNMENT_CENTER)
	_guide_name = UI.caption(_guide_button,"",Rect2(69,27,86,27),21,Color("#f8dba5"),"hui",HORIZONTAL_ALIGNMENT_CENTER)
	_guide_arrow = H.pic(_guide_button,H.icon("right",21),Rect2(158,20,21,21),H.PAPER)
	add_child(_voice)
	_status = UI.caption(self,"",Rect2(261,732,492,47),18,H.PAPER,"sans",HORIZONTAL_ALIGNMENT_CENTER)
	_status.add_theme_stylebox_override("normal",H.box(Color("#183b58ed"),H.PAPER,1,4,5))
	_status.hide()
	_sheets.name = "FlowSheets"
	add_child(_sheets)
	_sheets.bind_screen(self)
	visibility_changed.connect(_visibility)
	hide()

func _button(key: String, text: String, rect: Rect2, callback: Callable, icon := "", kind := "flat", px := 22, hint := "") -> Button:
	return UI.button(self,self,key,text,rect,callback,icon,kind,px,hint)

func _build_routes() -> void:
	if _provider == null or not _route_buttons.is_empty():
		return
	for page: Dictionary in _provider.page_catalog():
		_route_names[page.id] = str(page.label).trim_suffix("线") if page.id in Book.SHORT or page.id=="common" else page.label
	var y := 182.
	for i in ROUTES.size():
		var id: String = ROUTES[i]
		if not _route_names.has(id):
			continue
		if i in [1,4,5,7,8]:
			UI.rule(self,Vector2(1002,y+3),Vector2(1223,y+3),false)
			y += 12
		var b := _button("Route_"+id,"",Rect2(995,y,235,60),_switch_page.bind(id),"","tab",24,_route_names[id])
		_route_buttons[id] = b
		UI.route_portrait(b,id,Rect2(16,6.5,47,47))
		var label := UI.caption(b,_route_names[id],Rect2(77,0,154,60),24)
		label.name = "Caption"
		y += 65
	# The provider may arrive after _ready. Keep the input shield above late route tabs.
	if _sheets.get_parent() == self:
		move_child(_sheets,-1)

func set_flow_data(provider: Object) -> void:
	if _provider != provider:
		_provider = provider
		_page_cameras.clear()
		_section_memory.clear()
	_book.bind(provider)
	if is_node_ready():
		_build_routes()

func is_open() -> bool:
	return is_visible_in_tree()

func active_page_id() -> String:
	return _active_page

func open_flow(preferred_page := "") -> void:
	_build_routes()
	if _route_buttons.is_empty():
		return
	_book.bind(_provider)
	var target := preferred_page
	var current: String = _provider.current_page_id()
	if target.is_empty():
		target = _active_page if not _active_page.is_empty() else current
	if not _route_buttons.has(target):
		target = "common"
	show()
	H.fade_in(self)
	# A fresh playhead takes precedence, while a second look preserves the player's camera.
	if preferred_page.is_empty() and _provider._current != _last_current and _book.ready() and _book.allowed(_provider._current):
		var source_page: String = _provider._current_display_page
		if not _provider._route_atlas.contains_chapter(source_page,_provider._current) and _provider._route_atlas.contains_chapter(_active_page,_provider._current):
			source_page = _active_page
		if browse_chapter(source_page if not source_page.is_empty() else current,_provider._current):
			_last_current = _provider._current
			return
	_show_page(target)

func close() -> void:
	_remember()
	dismiss_choice_popup()
	clear_pointer()
	_voice.stop()
	hide()

func _visibility() -> void:
	if not is_open():
		dismiss_choice_popup()
		_minimap.dismiss()
		_voice.stop()
		_status.hide()

func cancel() -> void:
	if not cancel_modal():
		close()
		closed.emit()

func cancel_modal() -> bool:
	return _sheets.cancel()

func dismiss_choice_popup() -> bool:
	return _sheets.dismiss() if _sheets.is_inside_tree() else false

func clear_pointer() -> void:
	if is_node_ready():
		_canvas.clear_pointer()

func refresh_page() -> void:
	if is_open() and not _active_page.is_empty():
		_show_page(_active_page,_section_id)

func reset_age_view() -> void:
	if _provider._route_atlas != null:
		_provider._route_atlas.reset_choices()
	dismiss_choice_popup()
	_canvas._paint.clear()
	_canvas.clear_pointer()
	_minimap.dismiss()
	_page_cameras.clear()
	_section_memory.clear()
	_camera_key = ""
	_last_current = ""
	refresh_page()

func reset_progress_view() -> void:
	dismiss_choice_popup()
	_canvas._paint.clear()
	_canvas.clear_pointer()
	_minimap.dismiss()
	_page_cameras.clear()
	_section_memory.clear()
	_active_page = ""
	_section_id = ""
	_camera_key = ""
	_last_current = ""
	_section = {}
	_view = {}
	_sections.clear()
	if is_open():
		open_flow()

func _remember() -> void:
	if not _camera_key.is_empty():
		_page_cameras[_camera_key] = _canvas.camera()

func _switch_page(page: String) -> void:
	if page != _active_page:
		_show_page(page)

func _show_page(page: String, section_id := "", destination := "", carry_zoom := false, entry := false) -> bool:
	if not _route_buttons.has(page) or not is_open():
		return false
	var next: Dictionary = _provider.project_view(page)
	if next.is_empty():
		return false
	var choices := _book.section_list(next)
	var section := {}
	if not destination.is_empty():
		for s: Dictionary in choices:
			if s.items.any(func(item: Dictionary) -> bool: return item.slot_id==destination and not item.locked):
				section = s
				break
		if section.is_empty():
			return false
	else:
		var wanted: String = section_id if not section_id.is_empty() else _section_memory.get(page,"")
		for s: Dictionary in choices:
			if not s.locked and (section.is_empty() or s.id == wanted):
				section = s
		if section.is_empty() and not choices.is_empty():
			section = choices[0]
	if section.is_empty():
		return false
	_remember()
	_active_page = page
	_section = section
	_sections = choices
	_view = next
	_section_id = section.id
	_section_memory[page] = section.id
	_camera_key = str([_book.cleared(),_book.expanded(),page,section.id])
	var saved: Dictionary = _page_cameras.get(_camera_key,{}).duplicate()
	var first := saved.is_empty()
	if carry_zoom:
		saved.zoom = _canvas._zoom
	var projection := _book.projection_for(_view,section)
	var current: String = _provider.current_slot_id(page)
	_canvas.set_view(projection,saved,current)
	var focus := destination
	if focus.is_empty() and first:
		focus = current if _canvas._slots.has(current) else _book.nearest_read(section)
		if focus.is_empty() and _book.cleared():
			for card: Dictionary in projection.placements:
				if card.get("personal_entry",false):
					focus = card.slot_id
					entry = true
					break
	if not focus.is_empty():
		_canvas.focus_slot(focus,72. if entry and is_equal_approx(_canvas._zoom,.74) else 0.)
	if not destination.is_empty():
		_canvas.grab_focus()
		_canvas.land(destination)
	_minimap.dismiss()
	_update_tools()
	active_page_changed.emit(page)
	return true

func _update_tools() -> void:
	_domain.text = "全通关进度" if _book.cleared() else "我的进度"
	_domain.position.x = 539. if _book.cleared() else 649.
	for style in ["normal","hover","pressed","hover_pressed","disabled"]:
		_domain.get_theme_stylebox(style).content_margin_left = 2
		_domain.get_theme_stylebox(style).content_margin_right = 5
	_domain.disabled = not _book.player_available()
	for i in 2:
		_catalog[i].visible = _book.cleared()
		var active := (i==1)==_book.expanded()
		_catalog[i].set_meta("selected",active)
		_catalog[i].add_theme_color_override("font_color",H.RED if active else H.INK)
		_catalog[i].queue_redraw()
	for id: String in _route_buttons:
		var b: Button = _route_buttons[id]
		var active := id==_active_page
		UI.route_style(b,active)
	_section_name.text = _route_names[_active_page]+("线" if _active_page in Book.SHORT else "")
	_section_name.size.x = H.hui().get_string_size(_section_name.text,HORIZONTAL_ALIGNMENT_LEFT,-1,29).x+6.
	_section_title.text = _section.label
	_hint.visible = _section.id == After.SECTION_ID and _view.has("story_guide")
	_hint.text = "好结局提示 · " + ("开" if _view.get("story_guide",{}).get("enabled",false) else "关")
	_section_title.position.x = _section_name.size.x+34.
	var section_width := H.hui().get_string_size(_section.label,HORIZONTAL_ALIGNMENT_LEFT,-1,21).x
	_section_button.size.x = minf(310. if _hint.visible else 550.,_section_title.position.x+section_width+54.)
	_section_title.size.x = maxf(32.,_section_button.size.x-_section_title.position.x-38.)
	_section_button.tooltip_text = "章节选择　"+_section.label
	_more.visible = _active_page in Book.SHORT
	_quick.get_node("Arrow").visible = not _more.visible
	_quick.size.x = 136. if _more.visible else 173.
	for style in ["normal","hover","pressed","hover_pressed","disabled"]:
		_quick.get_theme_stylebox(style).content_margin_left = 12
		_quick.get_theme_stylebox(style).content_margin_right = 8 if _more.visible else 30
	_quick.tooltip_text = "定位到本线起点" if _more.visible else "选择个人线起点"
	var hero: String = _provider.flow_guide_hero()
	var engaged := not hero.is_empty()
	_guide_button.disabled = not _provider.flow_guide_available()
	H.button(_guide_button,"dark" if engaged else "normal",20 if engaged else 22)
	_guide_button.text = "" if engaged else "攻略模式"
	_guide_button.accessibility_name = "攻略模式" + ("　"+Book.SHORT[hero] if engaged else "")
	_guide_button.icon = null if engaged else H.icon("compass")
	_guide_button.add_theme_constant_override("h_separation",12)
	UI.center_label(_guide_button)
	for child in [_target_hero,_guide_label,_guide_name,_guide_arrow]:
		child.visible = engaged
	if engaged:
		_target_hero.texture = Book.art(hero,true)
		_guide_name.text = Book.SHORT[hero]
		_guide_button.add_theme_stylebox_override("normal",H.box(Color("#214566"),Color("#224764"),1,3,2))
	for i in [4,5]:
		_legend[i].visible = engaged
	_legend[3].text = "┄ 目录连接" if _book.expanded() else "┄ 待探索"
	_locate.disabled = not _provider.can_locate_current() or not _book.allowed(_provider._current)
	_latest.disabled = _book.latest_read(_active_page,_section).is_empty()
	_anchor(_canvas.cursor)
	if _canvas._slot_order.is_empty():
		notice("阅读相应剧情后解锁")

func _switch_catalog(expanded: bool) -> void:
	if _provider.set_cleared_catalog_expanded(expanded):
		_show_page(_active_page,_section_id,"",true)

func _anchor(_id: String) -> void:
	_jump_previous.disabled = _neighbor(-1).is_empty()
	_jump_next.disabled = _neighbor(1).is_empty()

func _neighbor(step: int) -> String:
	var i := _canvas._slot_order.find(_canvas.cursor)
	while i+step >= 0 and i+step < _canvas._slot_order.size():
		i += step
		var id := _canvas._slot_order[i]
		if not _canvas._slots[id].data.get("choice_options",[]).is_empty():
			return id
	return ""

func _near(step: int) -> void:
	var id := _neighbor(step)
	if not id.is_empty():
		focus_card(id)

func focus_card(id: String) -> void:
	if _canvas._slots.has(id) and not _canvas._slots[id].data.locked:
		_canvas.grab_focus()
		_canvas.focus_slot(id,0.,true)

func _locate_current() -> void:
	if not is_open() or _sheets.visible or not _book.ready():
		return
	if _book.allowed(_provider._current):
		var target: Dictionary = _provider.locate_current(_active_page)
		if not target.is_empty() and _show_page(target.page_id,"",target.slot_id,true):
			return
	notice("当前没有可定位的章节")

func _locate_latest() -> void:
	if not is_open() or _sheets.visible or not _book.ready():
		return
	var node := _book.latest_read(_active_page,_section)
	if node.is_empty():
		notice("本篇章尚无阅读记录")
	elif not browse_chapter(_active_page,node):
		notice("当前没有可定位的章节")

func browse_chapter(page_id: String, node_id: String, show_choices := false) -> bool:
	var location := _book.locate(page_id,node_id)
	if location.is_empty():
		return false
	dismiss_choice_popup()
	if not _show_page(location.page,"",location.slot_id,true,_book.entry(location.page).get("node_id")==node_id):
		return false
	if show_choices:
		_chapter_action(location.slot_id,"choices")
	return true

func _select(slot: Dictionary) -> void:
	if _sheets.visible or not _provider._flow_can_locate() or not _book.allowed(slot.get("node_id","")):
		return
	if not (slot.get("can_jump",false) or slot.has("entry_id") or slot.get("cleared_catalog",false)):
		notice("这个章节尚无可恢复的位置")
		return
	slot_requested.emit(slot)

func _chapter_action(id: String, action: String) -> void:
	if _sheets.visible or not _canvas._slots.has(id):
		return
	var card: Dictionary = _canvas._slots[id].data
	if card.locked:
		notice("全年龄模式下隐藏此章" if card.get("age_locked",false) else "阅读相应剧情后解锁")
	elif action == "choices" and not card.get("choice_options",[]).is_empty():
		_sheets.branch(id)
	elif action == "targets" and not card.get("route_targets",[]).is_empty():
		_sheets.targets(card)
	else:
		notice("本章暂无可用选项" if action=="choices" else "本章没有转线入口")

func _quick_jump() -> void:
	var entry := _book.entry(_active_page)
	if entry.is_empty() or not browse_chapter(_active_page,entry.node_id):
		_open_quick()

func _open_quick() -> void:
	_sheets.quick()

func _open_directory(sections: bool) -> void:
	_sheets.directory(sections)

func _open_guide() -> void:
	if not _guide_button.disabled:
		_sheets.guide()

func _toggle_hint() -> void:
	if _provider.set_ota_story_guide(not _view.get("story_guide",{}).get("enabled",false)):
		refresh_page()

func _choose_hero(hero: String) -> void:
	if hero != _provider.flow_guide_hero() and not _provider.set_flow_guide_hero(hero):
		notice("攻略资料暂不可用")
		return
	_voice.stop()
	if not hero.is_empty():
		_voice.configure(_provider.flow_guide_voice_root())
		var gain: float = _provider._log_voice_gain.call(Book.SHORT[hero]) if _provider._log_voice_gain.is_valid() else 1.
		var muted: bool = is_instance_valid(_provider._log_voice_presentation) and _provider._log_voice_presentation.get("_muted") == true
		if gain > 0 and not muted:
			_voice.volume_db = linear_to_db(gain)
			_voice.play_hero(hero)
	refresh_page()

func h12_option_flags(state: Dictionary,index: int) -> Dictionary:
	return _book.story_flags(state,index)

func _change_domain() -> void:
	if _book.player_available():
		_sheets.domain()

func _confirm_domain() -> void:
	var host = _book.host
	var target := "personal" if _book.cleared() else "cleared"
	_progress_page = _active_page
	close()
	closed.emit()
	host.progress_mode_changed.connect(_progress_result)
	var result: Dictionary = host.request_progress_mode(target)
	if not result.busy and not _progress_page.is_empty():
		_progress_result(result)

func _progress_result(result: Dictionary) -> void:
	if result.busy or _progress_page.is_empty():
		return
	var host = _book.host
	host.progress_mode_changed.disconnect(_progress_result)
	var page := _progress_page
	_progress_page = ""
	call_deferred("_resume_domain",page,str(result.message))

func _resume_domain(page: String, message: String) -> void:
	var host = _book.host
	if host._playing:
		host._open_navigation(true)
	else:
		host._open_title_flow(page)
	if is_open() and not message.is_empty():
		notice(message)

func _open_help() -> void:
	_canvas.clear_pointer()
	if _book.player_available() and is_instance_valid(_book.host._ui.get("system_hub")):
		_book.host._ui.system_hub.help_page("flow")
	else:
		_sheets.help()

func notice(message: String) -> void:
	_notice_token += 1
	var token := _notice_token
	_status.text = message
	_status.show()
	H.fade_in(_status,.12)
	await get_tree().create_timer(2.4).timeout
	if token == _notice_token:
		_status.hide()

func _zoom_changed(value: float) -> void:
	_zoom.text = "%d%%" % roundi(value*100)
	get_node("ZoomIn").disabled = value >= Canvas.MAX_ZOOM-.001
	get_node("ZoomOut").disabled = value <= Canvas.MIN_ZOOM+.001

func _show_mini() -> void:
	var h := clampf(_canvas._bounds.size.y/12.,105.,260.)
	H.rect(_minimap,PORT.end.x-153,PORT.end.y-h-22.,131,h)
	_minimap.reveal(_canvas.overview_geometry(),_canvas.overview_viewport())

func _toggle_mini() -> void:
	if _minimap.pinned:
		_minimap.dismiss()
	else:
		_minimap.pinned = true
		_show_mini()

func _camera_changed() -> void:
	if _minimap.visible:
		_minimap.set_viewport_rect(_canvas.overview_viewport())

func _input(event: InputEvent) -> void:
	if not is_open() or _provider.has_confirmation() or not _provider._flow_can_locate():
		return
	if _sheets.visible:
		_sheets.handle_input(event)
		return
	if event is InputEventKey and event.pressed and not event.is_echo():
		match event.keycode:
			KEY_F:
				if not event.ctrl_pressed:
					return
				_open_directory(false)
			KEY_G:
				if not _guide_button.disabled:
					# Reuse the button action and its single guide tone.
					_guide_button.pressed.emit()
			KEY_J: _quick_jump()
			KEY_EQUAL,KEY_PLUS,KEY_KP_ADD: _canvas.zoom_by(1.)
			KEY_MINUS,KEY_KP_SUBTRACT: _canvas.zoom_by(-1.)
			KEY_0,KEY_KP_0: _canvas.zoom_by(0.)
			_: return
		get_viewport().set_input_as_handled()
	elif event is InputEventJoypadButton and event.pressed and event.button_index in [JOY_BUTTON_LEFT_SHOULDER,JOY_BUTTON_RIGHT_SHOULDER]:
		_near(-1 if event.button_index==JOY_BUTTON_LEFT_SHOULDER else 1)
		get_viewport().set_input_as_handled()

