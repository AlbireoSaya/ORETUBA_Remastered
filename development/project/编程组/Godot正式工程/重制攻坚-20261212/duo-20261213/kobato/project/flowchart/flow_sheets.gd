extends Control
## Modal sheets share the chart's focus and projection. Only Navigation may authorize a story restore.
const H := preload("res://formal/ui/h12.gd")
const UI := preload("res://flowchart/flow_ui.gd")
const Book := preload("res://flowchart/flow_library.gd")
const After := preload("res://formal/flow_ota_good_ending_guide.gd")
const FACES := "res://flowchart/art/guide_faces/"
# The full square stays intact. Allow for each cut-out's outline and the
# rotation and extra width of the focused ticket on the diagonal.
const DUO_RECTS := {
	"asuka": Rect2(163,155,236,236), "kyo": Rect2(171,175,220,220),
	"misaki": Rect2(165,155,232,232), "hiyoko": Rect2(171,157,224,224),
	"naru": Rect2(163,157,228,228), "ai": Rect2(175,163,212,212),
	"kobato": Rect2(163,171,236,236),
}
const ORDER := ["asuka","kyo","misaki","hiyoko","naru","ai","kobato"]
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
var _hero: TextureRect
var _hero_back: ColorRect
var _duos: Dictionary[String, Texture2D] = {}
var _hero_name: Label
var _wash: GradientTexture2D
var _ring: Control
var _ring_buttons: Array[Button] = []
var _hover_chip: Button
var _before_hover: Control
var _prev_scroll := 0
var _context := ""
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
	_veil.color = Color("#0e243d80")
	_veil.material = UI.veil_material()
	hide()

func _frame(id: String, title: String, sub: String, width: int, height: int, back := Callable()) -> void:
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
	sheet.add_theme_stylebox_override("panel",H.box(H.PAPER,Color("#8ca6b6"),1,4,18))
	sheet.mouse_filter = MOUSE_FILTER_STOP
	UI.sheet_header(sheet,title,sub,44 if id=="QuickEntry" else 40)
	_action("Close","",Rect2(width-87,31,48,48),_return,"close","flat",23,"关闭")
	H.fade_in(sheet,.24)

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
	_hover_chip = null
	_before_hover = null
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
	_duos.clear()

func _return() -> void:
	cancel()

func cancel() -> bool:
	if not visible:
		return false
	if _back.is_valid():
		_back.call()
	else:
		dismiss()
	return true

func dismiss() -> bool:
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
	_frame("QuickEntry","快速跳转","Personal routes",876,810)
	var available := 0
	var focus: Button
	var selected: Button
	for i in ORDER.size():
		var id: String = ORDER[i]
		var label: String = screen._route_names[id]
		var info := book.entry(id)
		var opened := not info.is_empty()
		var row := _action("Entry_"+id,"",Rect2(44,161+i*78,788,78),_jump.bind(id),"","flat",23)
		UI.row_style(row,id == screen._active_page and opened)
		row.disabled = not opened
		row.accessibility_name = label+("线起点" if opened else "线尚未解锁")
		var pic := UI.art(row,id,Rect2(9,9,59,59))
		pic.pivot_offset = pic.size*.5
		pic.rotation_degrees = -3.
		pic.modulate.a = 1. if opened else .5
		UI.caption(row,label,Rect2(86,0,155,78),25,H.INK if opened else H.MUTED)
		UI.rule(row,Vector2(246,15),Vector2(246,63),false)
		if opened:
			available += 1
			if not focus: focus = row
			if id == screen._active_page: selected = row
			UI.caption(row,"№ "+Book.chapter_no(info),Rect2(267,0,89,78),19,H.RED,"roman")
			UI.wrapped(row,info.title,Rect2(360,3,380,72),22)
			H.pic(row,H.icon("right"),Rect2(751,27,23,23),H.MUTED)
		else:
			H.pic(row,H.icon("lock"),Rect2(267,27,23,23),H.MUTED)
			UI.caption(row,"尚未解锁",Rect2(304,0,280,78),17,H.MUTED,"sans")
	H.pic(sheet,UI.plane(),Rect2(44,117,23,23),H.RED)
	UI.caption(sheet,"选择角色，定位到个人线的第一章。" if available else "当前进度尚未解锁个人线。",Rect2(78,103,735,51),18,H.MUTED,"sans")
	UI.rule(sheet,Vector2(44,160),Vector2(831,160))
	H.pic(sheet,H.icon("info"),Rect2(46,741,22,22),H.MUTED)
	UI.caption(sheet,"仅定位章卡，阅读进度和攻略目标保持不变。" if available else "可切换至全通关进度查看全部入口。",
		Rect2(79,725,530,54),17,H.MUTED,"sans")
	var action: Button
	if not available and book.player_available() and not book.cleared():
		action = _action("Switch","切换进度",Rect2(640,729,190,47),domain,"swap","red")
	else:
		action = _action("Back","返回",Rect2(696,729,136,47),_return,"back")
	_ready_focus(selected if selected else focus if focus else action)

func _jump(id: String) -> void:
	var target := book.entry(id)
	if target.is_empty() or not screen.browse_chapter(id,target.node_id):
		screen.notice("该章节暂不可定位")
		dismiss()

func directory(sections: bool) -> void:
	var names := {"common":"Common","asuka":"Asuka","kyo":"Miyako","hiyoko":"Hiyoko","naru":"Naru","ai":"Ai","kobato":"Kobato","misaki":"Misaki","prelude":"Extras"}
	_frame("Sections" if sections else "Directory","章节选择" if sections else "章节目录",
		names[screen._active_page],705,827)
	_search = LineEdit.new()
	_search.name = "Search"
	sheet.add_child(_search)
	H.font(_search,20,H.INK,"sans")
	_search.placeholder_text = "搜索标题或编号"
	_search.max_length = 40
	_search.clear_button_enabled = true
	_search.add_theme_color_override("font_placeholder_color",H.MUTED)
	_search.add_theme_color_override("caret_color",H.INK)
	_search.add_theme_color_override("clear_button_color",H.MUTED)
	_search.add_theme_color_override("clear_button_color_pressed",H.RED)
	_search.add_theme_color_override("selection_color",H.INK)
	_search.add_theme_stylebox_override("normal",StyleBoxEmpty.new())
	var focus := H.box(Color.TRANSPARENT,H.RED,0,0)
	focus.border_width_bottom = 2
	focus.expand_margin_bottom = 7
	_search.add_theme_stylebox_override("focus",focus)
	H.rect(_search,91,103,561,50)
	H.pic(sheet,H.icon("find"),Rect2(56,115,21,21),H.MUTED)
	UI.rule(sheet,Vector2(40,160),Vector2(665,160),false)
	_search.text_changed.connect(_filter)
	_search.text_submitted.connect(_submit_search)
	_focusables.append(_search)
	_empty = UI.caption(sheet,"没有找到匹配章节",Rect2(40,305,625,85),23,H.MUTED,"hui",HORIZONTAL_ALIGNMENT_CENTER)
	_rows(Rect2(40,174,625,538))
	if sections:
		for i in screen._sections.size():
			var s: Dictionary = screen._sections[i]
			var number := "%02d" % (i+1)
			var b := _row("Section_%d"%i,number+" "+s.label,68,_section_selected.bind(s.id),s.id==screen._section_id)
			b.disabled = s.locked
			if not s.locked:
				UI.art(b,s.key,Rect2(11,9,83,49))
				UI.caption(b,number,Rect2(108,0,36,67),20,H.RED,"roman")
				UI.caption(b,"%d 章"%s.count,Rect2(509,0,62,67),16,H.MUTED,"sans",HORIZONTAL_ALIGNMENT_RIGHT)
			else:
				b.set_meta("search","")
			UI.wrapped(b,s.label,Rect2(148,0,357,67),22,H.INK if not s.locked else H.MUTED)
			H.pic(b,H.icon("lock" if s.locked else "right"),Rect2(589,25,17,17),H.MUTED)
	else:
		for i in screen._canvas._slot_order.size():
			var sid: String = screen._canvas._slot_order[i]
			var card: Dictionary = screen._canvas._slots[sid].data
			var number := Book.chapter_no(card)
			var caption: String = "尚未解锁" if card.locked else card.title
			var b := _row("Chapter_%d"%i,number+" "+caption,68,_chapter_selected.bind(sid),sid==screen._canvas.cursor)
			b.disabled = card.locked
			if not card.locked:
				UI.art(b,Book.sticker(card),Rect2(11,9,83,49))
				UI.caption(b,number,Rect2(106,0,44,67),20,H.RED,"roman")
				if not card.get("choice_options",[]).is_empty():
					UI.caption(b,"有选项",Rect2(518,0,61,67),16,H.MUTED,"sans")
			else:
				b.set_meta("search","")
			UI.wrapped(b,caption,Rect2(156,0,355,67),22,H.INK if not card.locked else H.MUTED)
			H.pic(b,H.icon("lock" if card.locked else "locate"),Rect2(589,25,17,17),H.MUTED)
	if not sections:
		_action("SwitchSection","切换篇章",Rect2(490,730,175,47),directory.bind(true),"book")
	_filter("")
	_ready_focus(_search)

func _filter(value: String) -> void:
	var count := 0
	var needle := value.strip_edges().to_lower()
	for b: Button in _list.get_children():
		b.visible = needle.is_empty() or (not b.disabled and str(b.get_meta("search")).contains(needle))
		count += int(b.visible)
	_empty.visible = count==0
	var sections := mode=="Sections"
	var end_y := _fit_rows(538.,51. if sections else 116.,85.)
	_empty.position.y = 174.+(_scroll.size.y-_empty.size.y)*.5
	if not sections:
		sheet.get_node("SwitchSection").position.y = end_y+33.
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

func _chapter_selected(id: String) -> void:
	dismiss()
	screen.focus_card(id)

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
	_context = id
	_frame("Branch","章节选项","Choices",794,822)
	UI.art(sheet,Book.sticker(card),Rect2(42,108,93,50))
	UI.caption(sheet,Book.chapter_no(card),Rect2(146,96,58,74),20,H.RED,"roman")
	UI.wrapped(sheet,card.title,Rect2(194,97,553,72),26)
	_rows(Rect2(42,174,704,538),14)
	var groups := {}
	for opt: Dictionary in card.choice_options:
		groups.get_or_add(opt.menu_id,[]).append(opt)
	var can_reset := false
	var first: Button
	var n := 0
	for menu: String in groups:
		n += 1
		if groups.size() > 1:
			var cap := H.label(_list,"第 %d 组选项"%n,Rect2(0,0,674,34),19,H.MUTED,"hui",HORIZONTAL_ALIGNMENT_CENTER)
			cap.custom_minimum_size.y = 34
		var i := 0
		for opt: Dictionary in groups[menu]:
			i += 1
			var trial: bool = opt.get("trial",false)
			var visited: bool = opt.get("visited",false)
			var kind: String = opt.get("guide_kind","")
			var mark: String = Book.GLYPHS.get(kind,"")
			var gold := kind=="cg"
			var blue := not mark.is_empty() and not gold
			var ink := H.PAPER if blue else Color("#674016") if gold else H.INK if opt.enabled else H.MUTED
			var text_width := 592. - (107. if not mark.is_empty() else 0.) - (81. if visited else 0.) - (62. if trial else 0.)
			var para := TextParagraph.new()
			para.width = text_width
			para.break_flags = TextServer.BREAK_GRAPHEME_BOUND | TextServer.BREAK_MANDATORY
			para.add_string(opt.text,H.hui(),24)
			var height := maxf(73.,ceilf(para.get_size().y)+30.)
			var b := _action("Choice_%d_%d"%[n,i],"",Rect2(0,0,691,height),_trial_ask.bind(id,opt),"","flat",21,"",_list)
			b.custom_minimum_size = Vector2(691,height)
			b.accessibility_name = "%s %s %s %s" % [opt.text, "已选" if visited else "",mark,"试选" if trial else ""]
			b.disabled = not opt.enabled or trial
			b.set_meta("option_id",opt.id)
			b.set_meta("menu_id",menu)
			var fill := Color("#285d8c") if blue else Color("#ffda7f") if gold else Color("#fffdf4")
			var style := H.box(fill,H.RED if trial else Color("#a9b7b9"),2 if trial else 1,0,2)
			style.shadow_color = Color("#87784940")
			style.shadow_offset = Vector2(0,2)
			for key: String in ["normal","disabled"]:
				b.add_theme_stylebox_override(key,style)
			b.add_theme_stylebox_override("hover",H.box(fill.lightened(.08),H.RED,2,3,3))
			b.add_theme_stylebox_override("pressed",H.box(fill.darkened(.1),H.RED,2,3))
			if blue or gold:
				_recommendation(b,gold)
			b.draw.connect(_option_outline.bind(b,trial))
			b.add_theme_stylebox_override("focus",StyleBoxEmpty.new())
			b.add_theme_stylebox_override("hover_pressed",H.box(fill.darkened(.1),H.RED,2,1))
			UI.caption(b,"%02d"%i,Rect2(20,0,36,height),20,ink,"roman")
			UI.wrapped(b,opt.text,Rect2(58,0,text_width,height),24,ink)
			var x := 64.+text_width
			if visited:
				UI.caption(b,"✓ 已选",Rect2(x,0,77,height),15,ink,"sans")
				x += 81.
			if trial:
				UI.caption(b,"试选",Rect2(x,0,58,height),16,ink,"sans")
				x += 62.
				can_reset = true
			if not mark.is_empty():
				UI.caption(b,"◆ "+mark,Rect2(x,0,105,height),18,Color("#dcf9ff") if blue else ink,"sans")
			H.pic(b,H.icon("check" if trial else "right" if opt.enabled else "lock"),Rect2(668,height*.5-10,20,20),ink)
			if not b.disabled and (first==null or last_row==menu+"|"+opt.id):
				first = b
	var footer_y := _fit_rows(548.,125.)+40.
	UI.rule(sheet,Vector2(40,footer_y-21),Vector2(754,footer_y-21),false)
	if screen._section_id==After.SECTION_ID and screen._view.has("story_guide"):
		_action("GoodHint","好结局提示 · "+("开" if screen._view.story_guide.enabled else "关"),Rect2(39,footer_y,231,50),_hint.bind(id),"star","soft",20)
	else:
		var hero: String = book.nav.flow_guide_hero()
		var text: String = "攻略模式" if hero.is_empty() else Book.SHORT[hero]+" · 攻略中"
		var guide_link := _action("Guide",text if hero.is_empty() else "",Rect2(39,footer_y,244,50),guide.bind(id),"compass" if hero.is_empty() else "","flat",22)
		guide_link.disabled = not book.nav.flow_guide_available()
		if not hero.is_empty():
			guide_link.accessibility_name = text
			UI.route_portrait(guide_link,hero,Rect2(1,4,42,42))
			UI.caption(guide_link,text,Rect2(59,0,181,50),22)
	var reset := _action("ResetTrial","撤销试选",Rect2(434,footer_y,166,47),_undo.bind(id),"loop")
	reset.disabled = not can_reset
	_action("Done","完成",Rect2(619,footer_y,135,47),_return,"check","red")
	_ready_focus(first if first and not last_row.is_empty() else sheet.get_node("Close"))

static var _sweep: Shader

# r05 .optionLine blue/gold and @keyframes passing. Keep the highlight below
# live text and the preview/focus dashes above the background.
func _recommendation(b: Button, gold: bool) -> void:
	if not _sweep:
		_sweep = Shader.new()
		_sweep.code = """shader_type canvas_item;
render_mode unshaded;
uniform bool gold;
uniform bool reduced;
uniform vec2 extent;
void fragment(){
	vec2 pixel=UV*extent;
	vec2 axis=gold ? vec2(.848048,.529919) : vec2(.642788,.766044);
	float t=dot(pixel,axis)/dot(extent,axis);
	vec3 ink;
	if(gold){
		ink=mix(vec3(1.,.776,.322),vec3(1.,.933,.702),smoothstep(0.,.34,t));
		ink=mix(ink,vec3(1.,.843,.467),smoothstep(.34,.35,t));
		ink=mix(ink,vec3(.929,.675,.224),smoothstep(.35,.68,t));
		ink=mix(ink,vec3(1.,.875,.545),smoothstep(.68,.69,t));
		ink=mix(ink,vec3(1.,.859,.525),smoothstep(.69,1.,t));
	}else{
		ink=mix(vec3(.141,.306,.475),vec3(.204,.424,.604),smoothstep(0.,.38,t));
		ink=mix(ink,vec3(.235,.506,.690),smoothstep(.38,.39,t));
		ink=mix(ink,vec3(.204,.392,.569),smoothstep(.39,.62,t));
		ink=mix(ink,vec3(.129,.290,.459),smoothstep(.62,.63,t));
	}
	if(!reduced){
		float travel=mix(-.78,.78,smoothstep(.17,.6,fract(TIME/(gold?6.08:3.04))));
		vec2 beam=vec2(.920505,.390731);
		float u=dot(pixel-vec2(travel*extent.x,0.),beam)/dot(extent,beam);
		ink=mix(ink,vec3(1.),(gold?.40:.144)*max(0.,1.-abs(u-.49)/.13));
	}
	COLOR*=vec4(ink,1.);
}"""
	var film := ColorRect.new()
	b.add_child(film)
	film.name = "Recommendation"
	film.mouse_filter = Control.MOUSE_FILTER_IGNORE
	film.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	film.offset_left=3
	film.offset_top=3
	film.offset_right=-3
	film.offset_bottom=-3
	var mat := ShaderMaterial.new()
	mat.shader = _sweep
	mat.set_shader_parameter("gold",gold)
	mat.set_shader_parameter("reduced",H.reduced)
	mat.set_shader_parameter("extent",b.size)
	film.material = mat

func _option_outline(b: Button, trial: bool) -> void:
	if trial or b.is_hovered() or b.has_focus():
		var points := [Vector2(2,2),Vector2(b.size.x-2,2),b.size-Vector2(2,2),Vector2(2,b.size.y-2)]
		for i in 4:
			b.draw_dashed_line(points[i],points[(i+1)%4],Color("#c26343"),2.,5.)

func _hint(id: String) -> void:
	screen._toggle_hint()
	branch(id)

func _undo(id: String) -> void:
	if book.ready() and screen._canvas._slots.has(id):
		book.nav._route_atlas.undo_trials(screen._active_page,id,book.nav._choice_proof)
		screen.refresh_page()
		branch(id)

func _trial_ask(id: String, option: Dictionary) -> void:
	if option.get("trial",false) or not option.enabled:
		return
	var no := branch.bind(id,option.menu_id+"|"+option.id)
	_frame("TrialPrompt","试选这个分支？","Preview",750,393,no)
	UI.wrapped(sheet,option.text,Rect2(47,103,655,105),24)
	UI.caption(sheet,"在流程图上查看走向。已读和选择记录保持不变。",Rect2(47,219,654,42),18,H.MUTED,"sans")
	var reject := _action("Cancel","取消",Rect2(337,292,164,55),_return,"back")
	_action("Accept","试选",Rect2(520,292,174,55),_commit_trial.bind(id,option),"check","red")
	_ready_focus(reject)

func _commit_trial(id: String, option: Dictionary) -> void:
	if not book.ready() or not book.nav.select_flow_choice(screen._active_page,id,option.menu_id,option.id):
		dismiss()
		screen.notice("本组选项暂不可试选")
		return
	screen.refresh_page()
	if screen._canvas._slots.has(id):
		var menus := {}
		for row: Dictionary in screen._canvas._slots[id].data.get("choice_options",[]):
			menus[row.menu_id] = true
		if menus.size()>1:
			branch(id,option.menu_id+"|"+option.id)
			return
	dismiss()
	screen.focus_card(id)
	screen.notice("已标出试选分支，仅供预览")


func guide(return_id := "") -> void:
	var back := branch.bind(return_id) if not return_id.is_empty() else Callable()
	_frame("Guide","攻略模式","Route guide",1050,724,back)
	_ring = Control.new()
	sheet.add_child(_ring)
	H.rect(_ring,40,120,562,562)
	_ring.mouse_filter = MOUSE_FILTER_IGNORE
	_ring.draw.connect(_compass)
	var seal := H.pic(_ring,H.icon("seal",420),Rect2(85,85,393,393),Color("#aa625b74"))
	seal.pivot_offset = seal.size*.5
	seal.rotation_degrees = 22.5
	var circle := ColorRect.new()
	_ring.add_child(circle)
	circle.mouse_filter = MOUSE_FILTER_IGNORE
	H.rect(circle,169,169,224,224)
	var mat := ShaderMaterial.new()
	var shader := Shader.new()
	shader.code = """shader_type canvas_item;
void fragment(){
	float d=length(UV-.5)*224.;
	vec3 c=mix(vec3(.71,.86,.925),vec3(.91,.957,.93),UV.y);
	c=mix(c,vec3(1.,.992,.957),smoothstep(105.,106.,d));
	c=mix(c,vec3(.349,.522,.647),smoothstep(110.,111.,d));
	COLOR*=vec4(c,1.-smoothstep(111.,112.,d));
}"""
	mat.shader = shader
	circle.material = mat
	_hero_back = circle
	_hero = H.pic(_ring,null,Rect2(175,175,212,212))
	_hero_name = UI.caption(sheet,"自由探索",Rect2(643,180,372,69),38,H.INK,"hui",HORIZONTAL_ALIGNMENT_CENTER)
	UI.ruler(sheet,"攻略目标",Rect2(662,145,335,40))
	var lines := [["◆　路线推荐","查看更接近目标结局的选项。",Book.BLUE],["◆　新 CG","在不偏离攻略目标的前提下，提示有新画面的分支。",Book.GOLD],["◇　试选分支","只改变图上的预览，已经读过的剧情和选择记录保持原样。",H.INK]]
	for i in lines.size():
		var y: float = [264.,353.,468.][i]
		UI.rule(sheet,Vector2(662,y),Vector2(997,y))
		UI.caption(sheet,lines[i][0],Rect2(662,y+6,335,39),19,lines[i][2],"sans")
		UI.wrapped(sheet,lines[i][1],Rect2(662,y+45,335,61),18,H.MUTED,"sans").vertical_alignment = VERTICAL_ALIGNMENT_TOP
	_action("GuideOff","关闭攻略提示",Rect2(662,598,335,47),_guide_pick.bind("",return_id),"loop")
	var chosen: String = book.nav.flow_guide_hero()
	var heroes := Book.GEO.PERSONAL_PAGES+[""]
	var initial: Button
	for i in heroes.size():
		var id: String = heroes[i]
		var center := Vector2(281,281)+Vector2.UP.rotated(i*PI/4.)*219.
		var rect := Rect2(center-Vector2(55,58),Vector2(111,116))
		var b := _action("Hero_"+id,"",rect,_guide_pick.bind(id,return_id),"","normal",21,"",_ring)
		_ring_buttons.append(b)
		b.accessibility_name = "重置攻略" if id.is_empty() else screen._route_names[id]
		b.pivot_offset = rect.size*.5
		b.set_meta("hero",id)
		b.draw.connect(_ticket.bind(b))
		var ring := H.box(Color.TRANSPARENT,Color("#36729c"),2,1)
		ring.draw_center = false
		ring.set_expand_margin_all(2.)
		b.add_theme_stylebox_override("focus",ring)
		b.add_theme_stylebox_override("hover",H.box(Color("#fff1dd"),H.RED,1,0,6))
		b.add_theme_stylebox_override("pressed",H.box(Color("#f4dec1"),H.RED,1,0))
		b.add_theme_stylebox_override("hover_pressed",H.box(Color("#f4dec1"),H.RED,1,0))
		if not id.is_empty():
			UI.route_portrait(b,id,Rect2(20,9,69,69))
		else:
			H.pic(b,H.icon("loop",43),Rect2(34,21,43,43),H.MUTED)
		UI.caption(b,Book.SHORT.get(id,"重置"),Rect2(3,78,104,34),22,H.RED if chosen==id else H.INK,"hui",HORIZONTAL_ALIGNMENT_CENTER).name = "HeroName"
		b.focus_entered.connect(_paint_hero.bind(id))
		b.mouse_entered.connect(_hover_hero.bind(b))
		b.mouse_exited.connect(_leave_hero.bind(b))
		if chosen == id:
			initial = b
	sheet.get_node("Close").focus_entered.connect(_paint_hero.bind(chosen))
	sheet.get_node("GuideOff").focus_entered.connect(_paint_hero.bind(""))
	_ready_focus(initial)

# The focused chip is the single source of truth for the portrait, caption
# and confirm action. Pointer hover borrows focus, without changing progress.
func _hover_hero(chip: Button) -> void:
	if mode!="Guide" or not chip.is_inside_tree() or not chip.is_visible_in_tree():
		return
	var focus := get_viewport().gui_get_focus_owner()
	if focus == chip:
		return
	if focus != _hover_chip:
		_before_hover = focus
	_hover_chip = chip
	chip.grab_focus()

func _leave_hero(chip: Button) -> void:
	if _hover_chip!=chip:
		return
	var previous := _before_hover
	_before_hover = null
	_hover_chip = null
	# Keyboard/gamepad navigation during a hover already chose a new focus.
	if chip.has_focus() and is_instance_valid(previous) and previous.is_visible_in_tree():
		previous.grab_focus()

func _ticket(b: Button) -> void:
	var active: bool = b.get_meta("aim",false)
	var ink := Color("#bf6056") if active else Color("#9aabb7")
	var corners := [Vector2(5,5),Vector2(b.size.x-5,5),b.size-Vector2(5,5),Vector2(5,b.size.y-5)]
	for i in 4:
		b.draw_dashed_line(corners[i],corners[(i+1)%4],ink,1.,3.)

func _compass() -> void:
	var at := Vector2(281,281)
	_wash = GradientTexture2D.new()
	var texture := _wash
	texture.gradient = Gradient.new()
	texture.gradient.colors = PackedColorArray([Color("#cee6eb"),Color("#fffaf0")])
	texture.gradient.add_point(.62,Color("#fffaf0"))
	texture.gradient.add_point(.99,Color("#fffaf0"))
	texture.gradient.set_color(3,Color("#fffaf000"))
	texture.fill = GradientTexture2D.FILL_RADIAL
	texture.fill_from = Vector2(.5,.5)
	texture.fill_to = Vector2(1.,.5)
	texture.width = 444
	texture.height = 444
	_ring.draw_texture_rect(texture,Rect2(59,59,444,444),false)
	_ring.draw_circle(at,234,Color("#b75b5b88"),false,1.,true)
	for i in 112:
		_ring.draw_arc(at,221,TAU*i/112.,TAU*(i+.57)/112.,4,Color("#879fb2"),1.5,true)
	for i in 8:
		_ring.draw_line(at,at+Vector2.UP.rotated((i+.5)*PI/4.)*221,Color("#5f88a550"),1.6,true)

func _paint_hero(id: String) -> void:
	if mode != "Guide" or not is_instance_valid(_hero):
		return
	_hero_name.text = "自由探索" if id.is_empty() else screen._route_names[id]
	for b in _ring_buttons:
		var active: bool = b.get_meta("hero")==id
		b.set_meta("aim",active)
		b.scale = Vector2.ONE*(1.08 if active and not H.reduced else 1.)
		b.rotation_degrees = -3. if active and not H.reduced else 0.
		b.get_node("HeroName").add_theme_color_override("font_color",H.RED if active else H.INK)
		var stock := H.box(Color("#fff1dd") if active else Color("#fffdf6"),H.RED if active else Color("#8ea7b8"),1,0,8)
		stock.shadow_color = Color("#162c431c")
		stock.shadow_offset = Vector2(0,4)
		b.add_theme_stylebox_override("normal",stock)
		b.queue_redraw()
	_hero_back.visible = not DUO_RECTS.has(id)
	if DUO_RECTS.has(id):
		# Decode only on first focus and keep the texture until this sheet closes.
		if not _duos.has(id):
			_duos[id] = ResourceLoader.load("res://flowchart/art/guide_duos/"+id+".png","Texture2D")
		var box: Rect2 = DUO_RECTS[id]
		_hero.material = null
		_hero.texture = _duos[id]
		_hero.texture_filter = TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
		_hero.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		_hero.self_modulate = Color.WHITE
		_hero.position = box.position
		_hero.size = box.size
		return
	_hero.texture_filter = TEXTURE_FILTER_PARENT_NODE
	_hero.stretch_mode = TextureRect.STRETCH_SCALE
	if id.is_empty():
		_hero.material = null
		_hero.texture = H.icon("compass",140)
		_hero.self_modulate = H.INK
		H.rect(_hero,221,221,120,120)
	else:
		var path := FACES+id+".png"
		var texture: Texture2D
		if ResourceLoader.exists(path):
			texture = load(path)
		elif OS.has_feature("editor") and FileAccess.file_exists(path):
			texture = ImageTexture.create_from_image(Image.load_from_file(path))
		if texture == null:
			texture = Book.art(id)
		_hero.texture = texture
		_hero.self_modulate = Color.WHITE
		H.rect(_hero,175,175,212,212)
		if _hero.material==null:
			var shader := Shader.new()
			shader.code = """shader_type canvas_item;
varying float opacity;
void vertex(){opacity = COLOR.a;}
void fragment() {
	vec2 sample_uv = vec2(.5+(UV.x-.5)*TEXTURE_PIXEL_SIZE.x/(2.19*TEXTURE_PIXEL_SIZE.y),(UV.y-.01)/2.19);
	vec4 pic=texture(TEXTURE,clamp(sample_uv,vec2(0.),vec2(1.)));
	COLOR = vec4(pic.rgb, pic.a * opacity * (1.-smoothstep(.494,.5,length(UV-vec2(.5)))));
}"""
			var material_hero := ShaderMaterial.new()
			material_hero.shader = shader
			_hero.material = material_hero

func _guide_pick(hero: String, origin: String) -> void:
	screen._choose_hero(hero)
	if origin.is_empty():
		dismiss()
	else:
		branch(origin)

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
	if not tab and mode == "Guide" and focus in _ring_buttons:
		controls = _ring_buttons.duplicate()
	elif not tab and mode == "QuickEntry" and not (left or right):
		var rows: Array = controls.filter(func(c: Control) -> bool: return str(c.name).begins_with("Entry_"))
		if not rows.is_empty(): controls = rows
	if controls.is_empty():
		return
	var n := controls.find(focus)
	n += -1 if prev or left or (tab and event.shift_pressed) else 1
	var control: Control = controls[0 if first else -1 if last else posmod(n,controls.size())]
	# Once the user navigates, even a wrap back to the hovered chip is intentional.
	_hover_chip = null
	_before_hover = null
	control.grab_focus()
	if _scroll != null and _scroll.is_ancestor_of(control):
		_scroll.ensure_control_visible(control)
	get_viewport().set_input_as_handled()

