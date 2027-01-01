extends Control
const Paint := preload("res://fast/map_paint.gd")
## Modal sheets share the chart's focus and projection. Only Navigation may authorize a story restore.
const H := preload("res://formal/ui/h12.gd")
const UI := preload("res://flowchart/flow_ui.gd")
const Book := preload("res://flowchart/flow_library.gd")
const After := preload("res://formal/flow_ota_good_ending_guide.gd")
const ORDER := ["asuka","kyo","hiyoko","naru","ai","kobato","misaki"]
var _auto := false
var _origin := ""
var _failure := ""
var last_result := {}
var screen
var book: Book
var sheet: Panel
var mode := ""
var _restore: Control
var _back := Callable()
var _initial: Control
var _scroll: ScrollContainer
var _list: VBoxContainer
var _empty: Label
var _search: LineEdit
var _focusables: Array[Control] = []
var _ring_buttons: Array[Button] = []
var _blocked := []
var _veil: ColorRect

func bind_screen(parent: Control) -> void:
	screen = parent
	book = screen._book
	set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	mouse_force_pass_scroll_events = false
	_veil = ColorRect.new()
	add_child(_veil)
	_veil.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_veil.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_veil.color = Color("#0e243d64")
	_veil.material = UI.veil_material()
	hide()

func _frame(id: String, title: String, sub: String, width: int, height: int, back := Callable()) -> void:
	var animate := not visible or mode != id
	if not visible:
		_restore = get_viewport().gui_get_focus_owner()
		_blocked.clear()
		for sibling: Node in screen.get_children():
			if sibling != self and sibling is Control:
				_blocked.append([sibling,sibling.focus_behavior_recursive])
				sibling.focus_behavior_recursive = Control.FOCUS_BEHAVIOR_DISABLED
		screen.clear_pointer()
		show()
	_clear_sheet()
	mode = id
	_back = back
	sheet = Panel.new()
	sheet.name = id
	add_child(sheet)
	H.rect(sheet,(1280-width)*.5,(960-height)*.5,width,height)
	sheet.add_theme_stylebox_override("panel",H.box(H.PAPER,Color("#8ca6b6"),1,8,18))
	sheet.mouse_filter = MOUSE_FILTER_STOP
	UI.sheet_header(sheet,title,sub,44 if id=="QuickEntry" else 40)
	_action("Close","",Rect2(width-82,23,44,44),_return,"close","flat",23,"关闭")
	if animate:
		H.fade_in(sheet,.18)

# Match the manuscript's max-height on the scroll region. A short page takes
# only the measured height of its rows, group captions, shadows and footer.
func _fit_rows(limit: float, below: float, minimum := 0.) -> float:
	var content := 0.
	var count := 0
	var gap := _list.get_theme_constant("separation")
	for row: Control in _list.get_children():
		if row.visible:
			if count>0:
				content += gap
			count += 1
			content += row.get_combined_minimum_size().y
	_scroll.size.y = clampf(ceilf(content)+9.,minimum,limit)
	var y := _scroll.position.y+_scroll.size.y
	sheet.size.y = y+below
	sheet.position.y = roundf((960.-sheet.size.y)*.5)
	return y

func _clear_sheet() -> void:
	if is_instance_valid(sheet):
		remove_child(sheet)
		sheet.queue_free()
	sheet = null
	_scroll = null
	_list = null
	_search = null
	_initial = null
	_back = Callable()
	_focusables.clear()
	_ring_buttons.clear()

func _return() -> void:
	cancel()

func cancel() -> bool:
	if not visible:
		return false
	if mode=="Guide" and _preferences_back.is_valid():
		var resume:=_preferences_back
		dismiss()
		resume.call()
		return true
	if _back.is_valid():
		_back.call()
	else:
		dismiss()
	return true

func dismiss() -> bool:
	_preferences_back=Callable()
	if not visible:
		return false
	_clear_sheet()
	hide()
	mode = ""
	for entry: Array in _blocked:
		if is_instance_valid(entry[0]):
			entry[0].focus_behavior_recursive = entry[1]
	_blocked.clear()
	if is_instance_valid(_restore) and _restore.is_visible_in_tree() and (not _restore is BaseButton or not _restore.disabled):
		_restore.grab_focus()
	_restore = null
	return true

func _action(key: String, title: String, rect: Rect2, callback: Callable, icon := "", kind := "normal", pixels := 21,
		hint := "", parent: Control = null) -> Button:
	var b := UI.button(screen,parent if parent else sheet,key,title,rect,callback,icon,kind,pixels,hint)
	_focusables.append(b)
	return b

func _ready_focus(ctrl: Control) -> void:
	_initial = ctrl
	if is_instance_valid(ctrl) and ctrl.is_visible_in_tree() and (not ctrl is Button or not ctrl.disabled):
		ctrl.grab_focus()
	elif sheet:
		sheet.get_node("Close").grab_focus()

func _rows(rect: Rect2, gap := 0) -> void:
	_scroll = ScrollContainer.new()
	sheet.add_child(_scroll)
	_scroll.name = "ListScroll"
	_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_scroll.follow_focus = true
	var bar := _scroll.get_v_scroll_bar()
	bar.add_theme_stylebox_override("scroll",H.box(Color("#64859e18"),Color.TRANSPARENT,0,3))
	for style in ["grabber","grabber_highlight","grabber_pressed"]:
		bar.add_theme_stylebox_override(style,H.box(Color("#809badb3") if style=="grabber" else H.RED,Color.TRANSPARENT,0,3))
	_scroll.position = rect.position
	_scroll.size = rect.size
	_list = VBoxContainer.new()
	_list.name = "Rows"
	_scroll.add_child(_list)
	_list.add_theme_constant_override("separation",gap)
	_list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_list.custom_minimum_size.x = rect.size.x-18.

func _row(key: String, caption: String, height: float, callback: Callable, active := false) -> Button:
	var width := _list.custom_minimum_size.x
	var b := _action(key,"",Rect2(0,0,width,height),callback,"","flat",20,"",_list)
	b.custom_minimum_size = Vector2(width,height)
	b.accessibility_name = caption
	b.set_meta("search",caption.to_lower())
	UI.row_style(b,active)
	return b

func quick() -> void:
	_frame("QuickEntry","快速跳转","",888,620)
	UI.caption(sheet,"只定位个人线起点，保留阅读位置、已读记录与攻略目标。",Rect2(40,104,808,49),21)
	var focus: Button
	for i in ORDER.size():
		var id: String = ORDER[i]
		var entry := book.entry(id)
		var name_text: String = screen._route_names[id]
		var b := _action("Entry_"+id,"",Rect2(40+(i%2)*411,174+floori(i/2.)*86,396,76),_jump.bind(id),"","flat",20)
		UI.row_style(b,false)
		b.disabled = entry.is_empty()
		b.accessibility_name = name_text
		UI.route_portrait(b,id,Rect2(12,4,68,68))
		UI.caption(b,name_text,Rect2(103,0,240,76),24)
		H.pic(b,H.icon("right",18),Rect2(356,29,18,18),H.MUTED)
		if focus==null and not b.disabled:
			focus = b
	UI.rule(sheet,Vector2(40,525),Vector2(847,525),false)
	_action("Cancel","取消",Rect2(744,545,104,46),_return,"","flat",19)
	_ready_focus(focus)

func _jump(id: String) -> void:
	var entry := book.entry(id)
	dismiss()
	if entry.is_empty() or not screen._show_page(id,"main",entry.slot_id,true,true):
		screen.notice("当前没有可定位的章节")

func directory(sections: bool, all := false) -> void:
	if sections:
		_frame("Sections","切换篇章","",888,713)
		_rows(Rect2(40,112,808,480))
		var focus: Button
		for i in screen._sections.size():
			var s: Dictionary = screen._sections[i]
			var b := _row("Section_%d"%i,s.label,70,_section_selected.bind(s.id),s.id==screen._section_id)
			b.disabled = s.locked
			if not s.locked:
				UI.art(b,s.key,Rect2(14,4,68,62))
				UI.caption(b,"%d 章"%s.count,Rect2(654,0,80,70),17,H.MUTED,"sans",HORIZONTAL_ALIGNMENT_RIGHT)
				if s.id==screen._section_id:
					focus = b
			UI.wrapped(b,s.label,Rect2(107,0,543,70),23,H.MUTED if s.locked else H.INK)
			H.pic(b,H.icon("lock" if s.locked else "right",18),Rect2(758,26,18,18),H.MUTED)
		var bottom := _fit_rows(566.,108.,70.)
		_action("Cancel","取消",Rect2(738,bottom+20,110,46),_return,"","flat",19)
		_ready_focus(focus)
		return
	_frame("Directory","完整目录" if all else "章节目录","",888,742)
	_search = LineEdit.new()
	_search.name = "Search"
	sheet.add_child(_search)
	H.font(_search,19,H.INK,"sans")
	_search.placeholder_text = "搜索章节、角色或来源"
	_search.clear_button_enabled = true
	_search.add_theme_color_override("font_placeholder_color",H.MUTED)
	_search.add_theme_color_override("caret_color",H.INK)
	_search.add_theme_color_override("clear_button_color",H.MUTED)
	_search.add_theme_color_override("clear_button_color_pressed",H.RED)
	_search.add_theme_color_override("selection_color",H.RED)
	for key: String in ["normal","focus"]:
		var style := H.box(Color("#ffffff9f"),H.RED if key=="focus" else H.RULE,1,5)
		style.content_margin_left = 45
		style.content_margin_right = 9
		_search.add_theme_stylebox_override(key,style)
	H.rect(_search,40,111,808,45)
	H.pic(sheet,H.icon("find",20),Rect2(53,123,20,20),H.MUTED)
	_search.text_changed.connect(_filter)
	_search.text_submitted.connect(_submit_search)
	_focusables.append(_search)
	_empty = UI.caption(sheet,"没有找到匹配章节",Rect2(40,345,808,85),23,H.MUTED,"hui",HORIZONTAL_ALIGNMENT_CENTER)
	_rows(Rect2(40,172,808,462))
	var entries := {}
	for page: String in screen.ROUTES:
		if not all and page != screen._active_page:
			continue
		if not book.nav._route_atlas._views.has(page):
			continue
		var label: String = screen._route_names[page]
		if page!="prelude":
			label += "线"
		for item: Dictionary in book.nav._route_atlas._views[page].placements:
			if not all and item.section_id != screen._section_id:
				continue
			var node: String = item.node_id
			if entries.has(node):
				entries[node].set_meta("search",str(entries[node].get_meta("search"))+" "+label)
				continue
			if not book.allowed(node):
				continue
			var number := Book.chapter_no(item)
			var source := node.get_slice(":",0)
			var origin: String = Book.ORIGIN.get(source,source)
			var title: String = book.nav._history.chapter_title(node)
			var text := " ".join([number,origin,source,label,title])
			if node == Book.JOINT:
				text += " 有大家的声援，我们身上就会发生奇迹哦"
			var b := _row("Chapter_%d"%entries.size(),text,57,_browse.bind(page,node),book.nav._current==node)
			entries[node] = b
			b.set_meta("node_id",node)
			UI.caption(b,number,Rect2(14,0,39,57),17,H.RED,"roman")
			UI.caption(b,origin,Rect2(56,0,87,57),15,H.INK,"sans")
			UI.caption(b,title,Rect2(145,0,495,57),22)
			UI.caption(b,label,Rect2(646,0,135,57),16,H.INK,"sans",HORIZONTAL_ALIGNMENT_RIGHT)
	UI.rule(sheet,Vector2(40,645),Vector2(848,645),false)
	_action("Cancel","取消",Rect2(600,666,98,43),_return,"","flat",18)
	_action("SwitchCatalog","按路线" if all else "完整目录",Rect2(705,666,143,43),directory.bind(false,not all),"swap","red",18)
	_filter("")
	_ready_focus(_search)

func _filter(value: String) -> void:
	var count := 0
	var needle := value.strip_edges().to_lower()
	for b: Button in _list.get_children():
		b.visible = needle.is_empty() or str(b.get_meta("search")).contains(needle)
		count += int(b.visible)
	_empty.visible = count==0
	_scroll.scroll_vertical = 0

func _submit_search(_value: String) -> void:
	for b: Button in _list.get_children():
		if b.visible and not b.disabled:
			b.grab_focus()
			return

func _section_selected(id: String) -> void:
	dismiss()
	screen._show_page(screen._active_page,id)
	screen._canvas.grab_focus()

func targets(slot: Dictionary) -> void:
	_frame("RouteTargets","转至个人路线","Routes",710,636)
	_rows(Rect2(38,116,627,466))
	var start: Button
	for item: Dictionary in slot.route_targets:
		var id: String = item.view
		var title: String = screen._route_names[id]
		var row := _row("Target_"+id,title,74,_browse.bind(id,item.node_id))
		UI.route_portrait(row,id,Rect2(18,13,47,47))
		UI.caption(row,title,Rect2(96,0,400,74),24)
		H.pic(row,H.icon("right"),Rect2(555,25,23,23),H.MUTED)
		if start==null: start=row
	_fit_rows(466.,39.)
	_ready_focus(start)

func _browse(page: String, node: String) -> void:
	if not screen.browse_chapter(page,node):
		dismiss()
		screen.notice("该章节暂不可定位")

func branch(id: String, last_row := "") -> void:
	if not screen._canvas._slots.has(id):
		dismiss()
		return
	var card: Dictionary = screen._canvas._slots[id].data
	if card.locked or card.get("choice_options",[]).is_empty():
		dismiss()
		return
	_frame("Branch","章节选项","",888,822)
	var number:=Book.chapter_no(card)
	if not number.is_empty():
		UI.caption(sheet,"№ "+number,Rect2(231,25,133,44),20,H.MUTED,"roman")
	var hero:String=book.nav.flow_guide_hero()
	var story:bool=screen._section_id==After.SECTION_ID and screen._view.has("story_guide")
	if Book.SHORT.has(hero) and not story:
		UI.route_portrait(sheet,hero,Rect2(568,11,62,62))
		UI.caption(sheet,"攻略 · "+Book.SHORT[hero],Rect2(644,20,147,49),21,H.INK)
	UI.wrapped(sheet,card.title,Rect2(40,88,808,72),27)
	_rows(Rect2(38,162,812,533),8)
	var groups := {}
	for opt: Dictionary in card.choice_options:
		groups.get_or_add(opt.menu_id,[]).append(opt)
	var can_reset := false
	var first: Button
	var n := 0
	for menu: String in groups:
		n += 1
		if groups.size()>1:
			var cap := H.label(_list,"第 %d 组选项"%n,Rect2(0,0,794,30),18,H.MUTED,"hui",HORIZONTAL_ALIGNMENT_CENTER)
			cap.custom_minimum_size.y = 30
		var i := 0
		var current:=false
		for opt:Dictionary in groups[menu]:
			if opt.get("selected",false):current=true
		for opt: Dictionary in groups[menu]:
			i += 1
			var trial: bool = opt.get("trial",false)
			var selected: bool = opt.get("selected",false) or (not current and opt.get("visited",false))
			var kind: String = opt.get("guide_kind","")
			var gold := kind in ["cg","branch_cg"]
			var cg_caption: String = Book.GLYPHS[kind] if gold else ""
			var blue := bool(opt.get("recommended",false)) or kind in ["required","story_score","story_required"]
			var caption: String = Book.GLYPHS[kind] if kind.begins_with("story_") else "攻略推荐"
			var detail: String = "试选" if trial else "需前置" if not opt.enabled and not selected else ""
			var width := 688.-(127. if blue else 0.)-(Paint.cg_width(cg_caption)+9. if gold else 0.)-(66. if not detail.is_empty() else 0.)
			var para := TextParagraph.new()
			para.width = width-4.
			para.break_flags = TextServer.BREAK_GRAPHEME_BOUND | TextServer.BREAK_MANDATORY
			para.add_string(opt.text,Paint.typeface(selected),23)
			# Label includes fallback font line metrics that a TextParagraph
			# can omit. Reserve enough room for every wrapped line.
			var lines := para.get_line_count()
			var height := maxf(74.,ceilf(maxf(para.get_size().y+28.,lines*34.+12.)))
			var text := "%s %s %s %s %s" % [opt.text,"已选" if selected else "",caption if blue else "",cg_caption,detail]
			var b := _row("Choice_%d_%d"%[n,i],text,height,_commit_trial.bind(id,opt))
			b.disabled = not opt.enabled or trial
			b.set_meta("option_id",opt.id)
			b.set_meta("menu_id",menu)
			b.set_meta("selected",selected)
			Paint.option(b,i,{"blue":blue,"gold":gold,"cg_caption":cg_caption,"caption":caption,"text":opt.text,"selected":selected,"detail":detail},height,width,book)
			if trial:can_reset=true
			if not b.disabled and (first==null or last_row==menu+"|"+opt.id):
				first = b
	var y := _fit_rows(521.,139.)
	var note := "深色为已选。试选只改变流程图标记，不影响存档。"
	if screen.has_map() and Book.SHORT.has(hero) and not story:
		note = "已按%s线好结局设置。试选可随时撤销，不影响存档。"%Book.SHORT[hero] if first else "已按%s线好结局设置。"%Book.SHORT[hero]
	UI.caption(sheet,note,Rect2(42,y,804,47),16,H.MUTED,"sans")
	UI.rule(sheet,Vector2(40,y+51),Vector2(848,y+51),false)
	if can_reset:
		_action("ResetTrial","撤销试选",Rect2(40,y+70,149,45),_undo.bind(id),"loop","normal",18)
	if story:
		_action("GoodHint","好结局提示 · "+("开" if screen._view.story_guide.enabled else "关"),Rect2(481,y+70,209,45),_hint.bind(id),"star","soft",18)
	else:
		var btn := _action("Guide","攻略目标",Rect2(540,y+70,148,45),guide.bind(id),"map","normal",18)
		btn.disabled = not book.nav.flow_guide_available()
	var done:=_action("Done","完成",Rect2(704,y+70,144,45),_return,"check","red",18)
	var focus_box:=H.box(Color.TRANSPARENT,Color("#72b7de"),1,9)
	focus_box.set_expand_margin_all(3)
	done.add_theme_stylebox_override("focus",focus_box)
	_ready_focus(first if first and not last_row.is_empty() else done)


func _hint(id: String) -> void:
	screen._toggle_hint()
	branch(id)

func _undo(id: String) -> void:
	if book.ready() and screen._canvas._slots.has(id):
		book.nav._route_atlas.undo_trials(screen._active_page,id,book.nav._choice_proof)
		screen.refresh_page()
		branch(id)

func _commit_trial(id: String, option: Dictionary) -> void:
	if not book.ready() or not book.nav.select_flow_choice(screen._active_page,id,option.menu_id,option.id):
		dismiss()
		screen.notice("本组选项暂不可试选")
		return
	screen.refresh_page()
	branch(id,option.menu_id+"|"+option.id)

var _preferences_back:=Callable()

func guide(return_id := "", preferences_back:=Callable()) -> void:
	book.nav.prepare_flow_guide()
	_preferences_back=preferences_back
	_auto = screen.has_map()
	_origin = return_id
	_failure = ""
	last_result = {}
	_draw_guide()

func _draw_guide(focus := "") -> void:
	var back := branch.bind(_origin) if not _origin.is_empty() else Callable()
	_frame("Guide","攻略模式","",1031,710,back)
	var hero: String = book.nav.flow_guide_hero()
	var locked: bool = not book.nav.guide_state.permits_auto()
	var usable: bool = book.nav.can_apply_guide(hero)
	if not usable:
		_auto = false
	var center := Vector2(280,345)
	_paint_medallion(center,hero)
	var selected: Button
	for i in 8:
		var id: String = ORDER[i] if i < ORDER.size() else ""
		var angle := i*TAU/8.
		var pos := center+Vector2(188.*sin(angle),-184.*cos(angle))
		var chip := _action("Hero_"+id if not id.is_empty() else "GuideOff","",Rect2(pos-Vector2(56,55),Vector2(112,110)),_pick_hero.bind(id),"","flat",19)
		chip.accessibility_name = screen._route_names.get(id,"重置")
		_ring_buttons.append(chip)
		_draw_chip(chip,id,id==hero)
		if id==hero:
			selected = chip
	UI.ruler(sheet,"攻略目标",Rect2(572,174,415,32))
	var title := UI.caption(sheet,screen._route_names.get(hero,"自由探索"),Rect2(572,215,415,69),39,H.INK,"hui",HORIZONTAL_ALIGNMENT_CENTER)
	title.add_theme_font_override("font",H.tracked(H.hui(),3))
	var details: String = "通关共通线第 166 章后解锁。" if locked else "请先选择一位攻略目标。" if hero.is_empty() else \
			"按好结局设置选项，定位到"+Book.SHORT[hero]+"线起点。" if usable else \
			"需先满足本篇三条路线的通关条件。" if hero=="kobato" else "当前进度暂时无法使用此路线。"
	_mode_button(false,"仅提示","标出攻略推荐和"+book.cg_label()+"，由你决定如何选择。",true)


	_mode_button(true,"自动选择",details,usable)
	var message := _failure
	if message.is_empty():
		if locked:
			message = "在第 166 章做出选择，进入下一章后即可使用。"
		elif _auto:
			message = "完成后折叠共通线，停留在流程图。请自行选章进入。"
		elif hero.is_empty():
			message = "已清除攻略目标。选择左侧角色可重新开启。"
		else:
			UI.caption(sheet,"◆ 攻略推荐",Rect2(572,514,102,34),16,Book.BLUE,"sans")
			UI.caption(sheet,"◆ "+book.cg_label(),Rect2(674,514,96,34),16,Book.GOLD,"sans")
			UI.caption(sheet,"两种提示可同时出现。",Rect2(772,514,215,34),16,H.INK,"sans")
	if not message.is_empty():
		UI.wrapped(sheet,message,Rect2(572,499,415,62),16,H.INK if _failure.is_empty() else Book.GOLD,"sans").name = "GuideNote"
	UI.rule(sheet,Vector2(44,618),Vector2(987,618),false)
	UI.caption(sheet,"重置清除攻略目标与自动选项，保留阅读进度和实际选择。",Rect2(44,639,760,46),16,H.INK,"sans")
	_action("Done","完成",Rect2(861,639,126,44),_accept_guide,"check","red",19)
	_ready_focus(sheet.get_node(focus) if not focus.is_empty() else selected)

static var _mask: Shader
func _paint_medallion(center: Vector2,hero: String) -> void:
	if _mask==null:
		_mask = Shader.new()
		_mask.code = """shader_type canvas_item;
render_mode unshaded;
void fragment(){
	vec2 p = UV - .5;
	vec3 ink = texture(TEXTURE,p * vec2(.76,.99) + .5).rgb;
	float r = length(p);
	float sun = 1.-smoothstep(.268,.271,r);
	COLOR = vec4(mix(mix(ink,vec3(1.),.06),vec3(1.),sun*.84),1.-smoothstep(.436,.5,r));
}"""
	var medallion := H.pic(sheet,H.twin(),Rect2(center-Vector2(191,191),Vector2(382,382)))
	var mat := ShaderMaterial.new()
	mat.shader = _mask
	medallion.material = mat
	var circle := Control.new()
	sheet.add_child(circle)
	circle.mouse_filter = Control.MOUSE_FILTER_IGNORE
	H.rect(circle,center.x-203,center.y-203,406,406)
	circle.draw.connect(func() -> void:
		for radius: float in [103.,107.,184.,190.]:
			circle.draw_arc(Vector2(203,203),radius,0,TAU,150,Color("#a2c2d78b"),1.,true))
	var width := 180. if not hero.is_empty() else 114.
	UI.art(sheet,hero if not hero.is_empty() else "bird",Rect2(center-Vector2.ONE*width*.5,Vector2.ONE*width))

func _draw_chip(chip: Button,id: String,active: bool) -> void:
	for key: String in ["normal","hover","pressed","hover_pressed","disabled","focus"]:
		chip.add_theme_stylebox_override(key,StyleBoxEmpty.new())
	var picture: Control
	if id.is_empty():
		chip.draw.connect(func() -> void:
			chip.draw_circle(Vector2(56,41),32,H.PAPER)
			chip.draw_arc(Vector2(56,41),32,0,TAU,64,H.RULE,1.5,true))
		picture = H.pic(chip,H.icon("loop",36),Rect2(39,24,34,34),H.RED)
	else:
		var size := 94. if active else 86.
		picture = UI.route_portrait(chip,id,Rect2(56.-size*.5,85.-size,size,size))
	var caption := UI.caption(chip,Book.SHORT.get(id,"重置"),Rect2(14,82,84,28),19,Color.WHITE if active else H.INK,"hui",HORIZONTAL_ALIGNMENT_CENTER)
	caption.add_theme_stylebox_override("normal",H.box(H.RED if active else Color("#ffffffbd"),Color.TRANSPARENT,0,14))
	chip.draw.connect(func() -> void:
		if chip.has_focus() or chip.is_hovered():
			chip.draw_arc(Vector2(56,40),45,0,TAU,92,Color("#3b9ed54a"),3.,true))
	var y := picture.position.y
	chip.mouse_entered.connect(func() -> void: picture.position.y = y-4.)
	chip.mouse_exited.connect(func() -> void: picture.position.y = y)

func _mode_button(auto: bool,title: String,caption: String,enabled: bool) -> void:
	var chosen := auto==_auto
	var b := _action("Auto" if auto else "Hint","",Rect2(572,300+104*int(auto),415,92),_choose_mode.bind(auto),"","flat",20)
	b.disabled = not enabled
	b.accessibility_name = title+"　"+caption
	for key: String in ["normal","hover","pressed","hover_pressed","focus","disabled"]:
		var over := not key in ["normal","disabled"]
		var bg := Color("#dbf1ff") if chosen else Color("#ffffffa3")
		b.add_theme_stylebox_override(key,H.box(bg,H.RED if over else Color("#84b9d6") if chosen else H.RULE,1,5))
	b.draw.connect(func() -> void:
		b.draw_arc(Vector2(27,31),9.,0.,TAU,48,H.RED if chosen else H.RULE,1.4,true)
		if chosen:
			b.draw_circle(Vector2(27,31),5.,H.RED))
	UI.caption(b,title,Rect2(51,10,96,40),22,H.INK,"sans")
	if not enabled:
		H.pic(b,H.icon("lock",16),Rect2(148,22,16,16),H.MUTED)
		b.modulate.a = .72
	UI.wrapped(b,caption,Rect2(51,44,353,39),16,H.INK,"sans")

func _choose_mode(auto: bool) -> void:
	if auto and not book.nav.can_apply_guide(book.nav.flow_guide_hero()):return
	_auto = auto
	_failure = ""
	_draw_guide("Auto" if auto else "Hint")

func _pick_hero(hero: String) -> void:
	_auto = false
	_failure = ""
	screen._choose_hero(hero)
	_draw_guide()

func _accept_guide() -> void:
	if mode!="Guide" or not visible or sheet.get_node("Done").disabled:return
	if not _auto:
		if not book.nav.clear_route_plan():
			_failure="流程图设置暂时无法保存。"
			_draw_guide("Hint")
			return
		screen.refresh_page()
		cancel()
		return
	if not book.nav.can_apply_guide(book.nav.flow_guide_hero()) or not book.player_available():
		_failure=book.nav.guide_unavailable()
		_draw_guide("Hint")
		return
	sheet.get_node("Done").disabled = true
	last_result = book.host.apply_guide_route(book.nav.flow_guide_hero())
	if last_result.get("ok",false):
		if not screen.show_route_start(last_result):
			screen.notice("无法定位个人线起点")
		return
	if visible:
		_auto=false
		_failure = last_result.get("message","暂时无法设置这条路线。")
		_draw_guide("Hint")


func domain() -> void:
	var name_mode := "个人进度" if book.cleared() else "全通关进度"
	_frame("Progress","切换进度","Progress",761,407)
	UI.caption(sheet,"切换到"+name_mode+"？",Rect2(51,112,652,60),31)
	var message := "两套进度的存档、已读和鉴赏记录相互独立。"
	if book.host._playing:
		message += "系统会先保存当前位置，切换后退出当前剧情。"
	UI.wrapped(sheet,message,Rect2(51,181,652,88),19,H.MUTED,"sans")
	var reject := _action("Cancel","取消",Rect2(342,305,165,55),_return,"back")
	_action("Accept","切换",Rect2(527,305,180,55),_confirm_domain,"swap","red")
	_ready_focus(reject)

func _confirm_domain() -> void:
	dismiss()
	screen._confirm_domain()

func help() -> void:
	_frame("Help","流程图帮助","Flowchart",800,608)
	var lines := [
		"拖动或滚轮平移，按住 Ctrl 滚轮缩放。点百分比恢复 74%。",
		"按 Ctrl＋F 搜章，J 快速定位个人线起点，G 打开攻略轮盘。",
		"方向键浏览章卡，按 C 或手柄 X 查看章节选项，按 R 或手柄 Y 查看转线入口。肩键切换选项章节。",
		"试选只改变图上的分支。再次打开章节选项即可撤销。",
		"点击章卡或按确认键后，需再次确认才会跳转剧情。"]
	for i in lines.size():
		UI.wrapped(sheet,lines[i],Rect2(49,111+i*77,702,75),21)
	_ready_focus(_action("Done","返回",Rect2(570,520,178,53),_return,"back"))

func handle_input(event: InputEvent) -> void:
	if not visible or not event.is_pressed() or event.is_canceled():
		return
	var focus := get_viewport().gui_get_focus_owner()
	if mode == "Guide" and focus in _ring_buttons and event is InputEventJoypadButton and event.button_index == JOY_BUTTON_A:
		get_viewport().set_input_as_handled()
		focus.pressed.emit()
		return
	var tab: bool = event is InputEventKey and event.keycode==KEY_TAB
	var first: bool = event is InputEventKey and event.keycode==KEY_HOME
	var last: bool = event is InputEventKey and event.keycode==KEY_END
	var prev := event.is_action_pressed("ui_up",true)
	var next := event.is_action_pressed("ui_down",true)
	var left := event.is_action_pressed("ui_left",true)
	var right := event.is_action_pressed("ui_right",true)
	if focus is LineEdit and not (tab or prev or next):
		return
	if not (tab or first or last or prev or next or left or right):
		return
	var controls: Array = _focusables.filter(func(c: Control) -> bool:
		return c.is_visible_in_tree() and (not c is BaseButton or not c.disabled))
	if (left or right) and mode == "Guide" and focus in _ring_buttons:
		controls = _ring_buttons.duplicate()
	elif not tab and mode == "QuickEntry" and not (left or right):
		var rows: Array = controls.filter(func(c: Control) -> bool: return str(c.name).begins_with("Entry_"))
		if not rows.is_empty(): controls = rows
	if controls.is_empty():
		return
	var n := controls.find(focus)
	n += -1 if prev or left or (tab and event.shift_pressed) else 1
	var control: Control = controls[0 if first else -1 if last else posmod(n,controls.size())]
	control.grab_focus()
	if _scroll != null and _scroll.is_ancestor_of(control):
		_scroll.ensure_control_visible(control)
	get_viewport().set_input_as_handled()


