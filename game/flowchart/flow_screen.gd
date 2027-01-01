extends Control
## Watercolor route map: one live projection, nine routes, independent cameras for story sections.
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
const Sheets := preload("res://flowchart/flow_sheets.gd")
const Voice := preload("res://flowchart/flow_guide_voices.gd")
const After := preload("res://formal/flow_ota_good_ending_guide.gd")
const PORT := Rect2(49,184,910,620)
const ROUTES := ["common","asuka","kyo","misaki","hiyoko","naru","ai","kobato","prelude"]
const LEGEND := [["◇ 当前章",H.RED],["● 已选择",Color("#204876")],["× 未选择",H.RED],["┄ 待探索",H.MUTED],["◆ 攻略推荐",Book.BLUE],["◆ 新 CG",Book.GOLD]]
var _provider
var _book := Book.new()
var _canvas := Canvas.new()
var _fold: Button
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
var _section_title: Label
var _zoom: Button
var _latest: Button
var _locate: Button
var _hint: Button
var _quick: Button
var _show_mode := "none"
var _last_current := ""
var _progress_page := ""
var _notice_token := 0
var _wing := 0.0
var _gestures: Label
var _ruler: Control

func _ready() -> void:
	set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	mouse_filter = MOUSE_FILTER_STOP
	mouse_force_pass_scroll_events = false
	H.paper(self).material.set_shader_parameter("full_width_rules",true)
	H.heading(self,"流程图","Flowchart")
	_button("HelpButton","",Rect2(1087,27,45,45),_open_help,"help","flat",22,"本页帮助")
	_button("ReturnButton","返回",Rect2(1145,27,86,45),cancel,"back","flat",19)
	_domain = _button("ProgressMode","我的进度",Rect2(940,27,149,45),_change_domain,"swap","flat",19,"切换进度")
	_section_button = _button("Sections","",Rect2(49,119,355,48),_open_directory.bind(true),"","flat",20,"切换篇章")
	H.pic(_section_button,H.icon("book",22),Rect2(5,13,22,22),H.INK).name = "Book"
	_section_title = UI.wrapped(_section_button,"",Rect2(38,0,278,48),25)
	_section_title.name = "Title"
	H.pic(_section_button,H.icon("down",17),Rect2(323,16,17,17),H.INK).name = "Arrow"
	_hint = _button("GoodEnd","好结局提示",Rect2(391,123,178,40),_toggle_hint,"star","soft",17)
	_fold = _button("Fold","折叠共通线",Rect2(415,123,146,40),_toggle_fold,"up","normal",17)
	_quick = _button("QuickJump","快速跳转",Rect2(575,123,127,40),_open_quick,"","soft",18)
	_quick.icon = UI.plane()
	UI.center_label(_quick)
	_button("Directory","章节目录",Rect2(708,123,123,40),_open_directory.bind(false),"find","flat",18,"搜索本篇章")
	_button("FullCatalog","完整目录",Rect2(835,123,124,40),_open_catalog,"list","flat",18,"搜索全部开放章节")
	_canvas.name = "Graph"
	add_child(_canvas)
	_canvas.position = PORT.position
	_canvas.size = PORT.size
	_canvas.slot_selected.connect(_select)
	_canvas.slot_hovered.connect(func(slot: Dictionary, bounds: Rect2) -> void:
		slot_hovered.emit(slot, Rect2(_canvas.position+bounds.position,bounds.size)))
	_canvas.chapter_action.connect(_chapter_action)
	_canvas.browsing.connect(_anchor)
	_canvas.hover_requested.connect(hover_requested.emit)
	_canvas.down_requested.connect(down_requested.emit)
	_canvas.zoom_changed.connect(_zoom_changed)
	var lx := 49.
	for i in LEGEND.size():
		var w := ceilf(H.sans().get_string_size(LEGEND[i][0],HORIZONTAL_ALIGNMENT_LEFT,-1,16).x)+5.
		_legend.append(UI.caption(self,LEGEND[i][0],Rect2(lx,816,w,40),16,LEGEND[i][1],"sans"))
		lx += w+10.
	_gestures = UI.caption(self,"拖动平移　Ctrl ＋ 滚轮缩放",Rect2(711,816,248,40),14,H.MUTED,"sans",HORIZONTAL_ALIGNMENT_RIGHT)
	_ruler = Control.new()
	_ruler.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_ruler)
	_ruler.size = H.Frame.DESIGN
	UI.ruler(_ruler,"路线",Rect2(989,159,242,40))
	_build_routes()
	_button("ZoomOut","",Rect2(48,891,45,50),_canvas.zoom_by.bind(-1.),"minus","flat",21,"缩小")
	_zoom = _button("Zoom","74%",Rect2(94,891,69,50),_canvas.zoom_by.bind(0.),"","flat",19,"恢复 74%")
	_button("ZoomIn","",Rect2(164,891,45,50),_canvas.zoom_by.bind(1.),"plus","flat",21,"放大")
	_jump_previous = _button("PreviousChoice","上一选项",Rect2(214,891,125,50),_near.bind(-1),"up","flat",19)
	_jump_next = _button("NextChoice","下一选项",Rect2(345,891,125,50),_near.bind(1),"down","flat",19)
	_latest = _button("Latest","最新进度",Rect2(711,891,130,50),_locate_latest,"clock","flat",19)
	_locate = _button("Locate","定位当前章",Rect2(843,891,149,50),_locate_current,"locate","flat",19)
	_guide_button = _button("Guide","",Rect2(998,886,233,61),_open_guide,"","red",19,"攻略模式")
	_target_hero = UI.route_portrait(_guide_button,"asuka",Rect2(15,4,52,53))
	_guide_label = UI.caption(_guide_button,"攻略模式",Rect2(72,2,116,29),21,Color.WHITE,"hui",HORIZONTAL_ALIGNMENT_CENTER)
	_guide_name = UI.caption(_guide_button,"",Rect2(63,31,143,26),15,Color("#e2f7ff"),"sans",HORIZONTAL_ALIGNMENT_CENTER)
	_guide_arrow = H.pic(_guide_button,H.icon("right",18),Rect2(202,21,18,18),Color.WHITE)
	add_child(_voice)
	_status = UI.caption(self,"",Rect2(261,732,492,47),18,H.PAPER,"sans",HORIZONTAL_ALIGNMENT_CENTER)
	_status.add_theme_stylebox_override("normal",H.box(Color("#183b58ed"),H.PAPER,1,4,5))
	_status.hide()
	_sheets.name = "FlowSheets"
	add_child(_sheets)
	_sheets.bind_screen(self)
	H.Frame.watch(self, _layout_map)
	visibility_changed.connect(_visibility)
	hide()

func _button(key: String, text: String, rect: Rect2, callback: Callable, icon := "", kind := "flat", px := 22, hint := "") -> Button:
	return UI.button(self,self,key,text,rect,callback,icon,kind,px,hint)

func _layout_map() -> void:
	var wing := -H.Frame.bounds(self).position.x
	var shift := wing - _wing
	if is_zero_approx(shift):
		return
	_wing = wing
	# The enlarged map keeps the same world point under its centre. Move
	# both the live camera and remembered section cameras by the same amount.
	_canvas.resize_port(PORT.grow_individual(wing,0,wing,0))
	for camera: Dictionary in _page_cameras.values():
		if camera.has("origin"):
			camera.origin.x += shift
	for node: Control in [$H12Heading, _section_button, $ZoomOut, _zoom, $ZoomIn, _jump_previous, _jump_next]:
		node.position.x -= shift
	for label: Label in _legend:
		label.position.x -= shift
	for node: Control in [_domain, $HelpButton, $ReturnButton, _quick, $Directory, $FullCatalog,
			_ruler, _gestures, _latest, _locate, _guide_button]:
		node.position.x += shift
	for button: Button in _route_buttons.values():
		button.position.x += shift


func _build_routes() -> void:
	if _provider == null or not _route_buttons.is_empty():
		return
	var pages: Array = _provider.page_catalog()
	if pages.is_empty():
		return
	for page: Dictionary in pages:
		_route_names[page.id] = str(page.label).trim_suffix("线") if page.id in Book.SHORT or page.id=="common" else page.label
	_route_names["prelude"] = "额外剧情"
	for i in ROUTES.size():
		var id: String = ROUTES[i]
		if not _route_names.has(id):
			continue
		var b := _button("Route_"+id,"",Rect2(989+_wing,201+i*72.5,243,72.5),_switch_page.bind(id),"","tab",23,_route_names[id])
		_route_buttons[id] = b
		UI.route_portrait(b,id,Rect2(10,3,65,66))
		var label := UI.caption(b,_route_names[id],Rect2(86,0,156,72),23)
		label.name = "Caption"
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
	_page_cameras.clear()
	_section_memory.clear()
	_camera_key = ""
	_last_current = ""
	refresh_page()

func reset_progress_view() -> void:
	dismiss_choice_popup()
	_canvas._paint.clear()
	_canvas.clear_pointer()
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
		_show_page(page,"main")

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
			if s.items.any(func(item: Dictionary) -> bool: return item.slot_id==destination and (not item.locked or entry or item.slot_id.ends_with(Book.JOINT))):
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
	var projection := _book.projection_for(_view,section)
	_show_mode = _book.fold_graph(projection,section,destination if not entry else "")
	_camera_key = str([_book.cleared(),page,section.id,_show_mode])
	var saved: Dictionary = _page_cameras.get(_camera_key,{}).duplicate()
	var first := saved.is_empty()
	if carry_zoom:
		saved.zoom = _canvas._zoom
	var current: String = _provider.current_slot_id(page)
	_canvas.set_view(projection,saved,current)
	var folded := _canvas._slots.has(Book.BUNDLE)
	var focus := destination
	if focus.is_empty() and first:
		if folded:
			focus = Book.BUNDLE
		else:
			focus = current if _canvas._slots.has(current) else _book.nearest_read(section)
			if focus.is_empty() and not _canvas._slot_order.is_empty():
				focus = _canvas._slot_order[0]
	if not focus.is_empty() and _canvas._slots.has(focus):
		var top := folded and (_canvas._slot_order.find(focus) <= 2 or entry)
		if top:
			_canvas.focus_slot(Book.BUNDLE,25.+57.*_canvas.ratio()-PORT.size.y*.5)
			_canvas.cursor = focus
		else:
			_canvas.focus_slot(focus,96.-PORT.size.y*.5 if _canvas._slot_order.find(focus)==0 else 0.)
		if not destination.is_empty():
			_canvas.located = focus
	if not destination.is_empty() and not _sheets.visible:
		_canvas.grab_focus()
		_canvas.land(destination)
	_update_tools()
	active_page_changed.emit(page)
	return true

func _update_tools() -> void:
	var marker: Label=_legend[-1]
	marker.text="◆ "+_book.cg_label()
	marker.size.x=ceilf(H.sans().get_string_size(marker.text,HORIZONTAL_ALIGNMENT_LEFT,-1,16).x)+5.
	_domain.text = "全通关进度" if _book.cleared() else "我的进度"
	UI.center_label(_domain)
	_domain.disabled = not _book.player_available()
	for id: String in _route_buttons:
		UI.route_style(_route_buttons[id],id==_active_page)
	var heading := "附篇" if _active_page=="prelude" else str(_route_names[_active_page])+("线" if _active_page in Book.SHORT else "")
	_section_title.text = heading+"　·　"+_section.label
	_hint.visible = _section.id == After.SECTION_ID and _view.has("story_guide")
	_hint.text = "好结局提示 · " + ("开" if _view.get("story_guide",{}).get("enabled",false) else "关")
	_hint.accessibility_name=_hint.text
	UI.center_label(_hint)
	_fold.visible = _show_mode!="none"
	_fold.text = "折叠共通线" if _show_mode=="expanded" else "展开共通线"
	_fold.icon = H.icon("up" if _show_mode=="expanded" else "down",18)
	UI.center_label(_fold)
	var width := 340. if _hint.visible else 354. if _fold.visible else 514.
	var px := 25
	while px>16 and H.hui().get_string_size(_section_title.text,HORIZONTAL_ALIGNMENT_LEFT,-1,px).x>width-78.:
		px -= 1
	_section_button.size.x = minf(width,H.hui().get_string_size(_section_title.text,HORIZONTAL_ALIGNMENT_LEFT,-1,px).x+78.)
	H.font(_section_title,px,H.INK)
	_section_title.size = Vector2(_section_button.size.x-76,48)
	_section_button.get_node("Arrow").position.x = _section_button.size.x-27
	_section_button.tooltip_text = "选择篇章　"+_section.label
	var hero: String = _provider.flow_guide_hero()
	var engaged := not hero.is_empty()
	_guide_button.disabled = not _provider.flow_guide_available()
	_guide_button.accessibility_name = "攻略模式" + ("　"+Book.SHORT[hero] if engaged else "")
	_target_hero.texture = H.sticker(hero) if engaged else H.icon("map",48)
	_target_hero.position = Vector2(15,4) if engaged else Vector2(31,18)
	_target_hero.size = Vector2(52,53) if engaged else Vector2(24,24)
	_guide_label.position.y = 2 if engaged else 16
	_guide_name.visible = engaged
	_guide_name.text = Book.SHORT.get(hero,"")+(" · 自动选择" if has_map() else " · 仅提示")
	_locate.disabled = not _provider.can_locate_current() or not _book.allowed(_provider._current)
	_latest.disabled = _book.latest_read(_active_page,_section).is_empty()
	_anchor(_canvas.cursor)

func has_map() -> bool:
	return _provider._route_atlas!=null and not _provider._route_atlas.itinerary.is_empty()

func show_route_start(result: Dictionary) -> bool:
	if not result.get("ok",false) or not has_map():return false
	_sheets.dismiss()
	# A retained zoom or cursor on a previous visit must not hide the start.
	var page: String=result.hero
	_remember()
	_camera_key=""
	_page_cameras.erase(str([_book.cleared(),page,"main","folded"]))
	_page_cameras.erase(str([_book.cleared(),"common","main","folded"]))
	if not _show_page(page,"main",result.slot_id,false,true):return false
	_canvas.grab_focus()
	return _canvas._slots.has(result.slot_id) and _show_mode=="folded"

func _toggle_fold() -> void:
	if _show_mode == "none":
		return
	var expand := _show_mode != "expanded"
	_provider.guide_state.fold(_active_page,"expanded" if expand else "folded")
	var cut := _book.boundary(_active_page,_section_id)
	_show_page(_active_page,_section_id,cut.at if expand else "",true)
	if not expand:
		_focus_bundle()

func _toggle_middle() -> void:
	if not _canvas._slots.has(Book.BUNDLE):
		return
	_provider.guide_state.fold(_active_page,"folded" if _show_mode=="middle" else "middle")
	_show_page(_active_page,_section_id,"",true)
	_focus_bundle()

func _focus_bundle() -> void:
	_canvas.focus_slot(Book.BUNDLE,25.+57.*_canvas.ratio()-PORT.size.y*.5)
	_canvas.located = Book.BUNDLE
	_canvas.grab_focus()

func _open_catalog() -> void:
	_sheets.directory(false,true)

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
		_chapter_action(id,"choices")

func focus_card(id: String) -> void:
	if _canvas._slots.has(id) and not _canvas._slots[id].data.locked:
		_canvas.grab_focus()
		_canvas.focus_slot(id,0.,true)
		_canvas.located = id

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
	_canvas.located = slot.get("slot_id","")
	_canvas.queue_redraw()
	slot_requested.emit(slot)

func _chapter_action(id: String, action: String) -> void:
	if _sheets.visible or not _canvas._slots.has(id):
		return
	if id == Book.BUNDLE:
		if action == "bridge" and _canvas._slots[id].data.bridge>0:
			_toggle_middle()
		else:
			_toggle_fold()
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

func h12_option_flags(state: Dictionary,index: int,menu_hints:Variant=null) -> Dictionary:
	return _book.story_flags(state,index,menu_hints)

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
			KEY_J: _open_quick()
			KEY_EQUAL,KEY_PLUS,KEY_KP_ADD: _canvas.zoom_by(1.)
			KEY_MINUS,KEY_KP_SUBTRACT: _canvas.zoom_by(-1.)
			KEY_0,KEY_KP_0: _canvas.zoom_by(0.)
			_: return
		get_viewport().set_input_as_handled()
	elif event is InputEventJoypadButton and event.pressed and event.button_index in [JOY_BUTTON_LEFT_SHOULDER,JOY_BUTTON_RIGHT_SHOULDER]:
		_near(-1 if event.button_index==JOY_BUTTON_LEFT_SHOULDER else 1)
		get_viewport().set_input_as_handled()

