"""Flowchart UI and an independently persisted, non-playing route selection."""
from paths import *
from overlay import edit,read,block,add
PIN_BEFORE='3a568769bef97c915180fd80615c9ee6ae8633fd75ff5680ba999e0ea458757a'
MAP='const MapRoute := preload("res://fast/map_route.gd")\n'
PAINT='const Paint := preload("res://fast/map_paint.gd")\n'

def guide_state(t):
    t=edit(t,'var hero := ""','var hero := ""\nvar mapped := {}')
    t=edit(t,'\tfolds = record.get("folds",{})','''	folds = record.get("folds",{})
	var saved:Variant=record.get("plan",{})
	mapped=saved if permits_auto() and hero in HEROES and _valid_map(saved) else {}''')
    t=edit(t,'\t\thero = target','\t\thero = target\n\t\tmapped={}')
    t=edit(t,'"hero":hero,"folds":folds','"hero":hero,"folds":folds,"plan":mapped')
    return t+'\n'+read('mapstate.gdpart')

def runner(t):
    # The chart and the actual jump share precisely one path optimizer.
    # Only the confirmed jump materializes the input and chapter state.
    t=edit(t,'func _solve(graph, guide,','static func _solve(graph, guide,')
    t=edit(t,'# Topologically sorted formal DAG. Prefer an already accepted selection over\n# a different winning alternative. A graph preview is never a selection.',
'''# First cover the most compatible menus in a winning prefix. Break ties
# by keeping existing choices, then by the shortest transition count. The
# next state index always decreases and the graph has no cycles.''')
    t=edit(t,'\t\t\tvar score: int = cost[j]+1','''			var score: int = cost[j]+1
			if not menu.is_empty():
				score -= (graph.menus.size()+1)*graph._states.size()''')
    return t+'\n'+read("mapselect.gdpart")

def atlas(t):
    t=add(t,MAP+'var itinerary := {}\n')
    t=edit(t,'\tpages = catalog','\titinerary = {}\n\tpages = catalog')
    t=edit(t,'\tvar states: Dictionary = proof.node_states()','''	var states: Dictionary = proof.node_states()
	if not itinerary.is_empty():
		MapRoute.mark_branches(states,proof,itinerary.rows)''')
    t=edit(t,'\t\tif locating:\n\t\t\tif slot.locked:', '''		if page==itinerary.get("hero","") and id==itinerary.get("entry","") and placement.section_kind=="main":
			# Exactly one source-checked start may be offered in personal mode.
			# Keep real read status. It is not a free chapter catalog entitlement.
			if slot.locked:
				slot["node_id"]=id
				slot["title"]=history._chapter_directory.title(id)
				slot["preview_read"]=false
				slot["locked"]=false
			slot["planned_entry"]=true
			slot["can_jump"]=true
		if locating:
			if slot.locked:''')
    t=edit(t,'\t\tif not admitted and not cleared:', '''		var planned:String=itinerary.get("rows",{}).get(menu,"")
		if not admitted and not cleared and planned.is_empty():''')
    t=edit(t,'\t\t\t\t"selected": current == row.id,','\t\t\t\t"mapped":planned==row.id, "selected": current == row.id,')
    t=edit(t,'return _overrides.get(page, {}).get(menu, proof.selected_row(menu))','''var manual: Dictionary=_overrides.get(page,{})
	if manual.has(menu):return manual[menu]
	var plan: Dictionary=itinerary.get("rows",{})
	if plan.has(menu):return plan[menu]
	return proof.selected_row(menu)''')
    return t

def navigation(t):
    t=add(t,MAP+'var _pending_map := ""\n')
    t=edit(t,'\t\tvar slot_resolver := Callable(self, "_catalog_slot") if cleared else Callable()\n\t\tvar route :=','\t\tMapRoute.project(self)\n\t\tvar slot_resolver := Callable(self, "_catalog_slot") if cleared else Callable()\n\t\tvar route :=')
    t=block(t,'func can_apply_guide(hero: String)','func actual_route_rows()',read('mapnav.gdpart'))
    t=edit(t,'var recommendations := _flow_guide_recommendations(page_id)','var recommendations := MapRoute.map_hints(self)')
    t=edit(t,'if slot.get("locked", false) or not option.enabled:\n\t\t\t\tcontinue\n\t\t\tvar kind: String = recommendations', '''if slot.get("locked", false):
				continue
			var kind: String = recommendations''')
    t=edit(t,'if gallery_ready and not _guide_hero.is_empty():','if gallery_ready and not _guide_hero.is_empty() and (option.enabled or option.get("mapped",false)):')
    t=edit(t,'''				if _guide_cg.call("has_new_cg", option.menu_id, option.id, profile, mode, _guide_visited, host):
					option["guide_kind"] = "cg"''','''				if mode == _history.progress_mode:
					var mark: String = _guide_cg.choice_hint(option.menu_id,option.id,profile,mode,_guide_visited,host)
					if not mark.is_empty():
						option["guide_kind"] = mark''')
    t=edit(t,'\t_pending_chapter = ""\n','\t_pending_chapter = ""\n\t_pending_map = ""\n')
    t=edit(t,'\tvar prompt := "跳转至《%s》？',r'''	if slot.get("planned_entry",false):
		var node:String=slot.get("node_id","")
		if not _flow_can_locate() or not mapped_entry(node) or _flow_screen.active_page_id()!=_guide_hero:return
		_pending_map=node
		_arrival.prepare(node,_arrival_root)
		_ask("按攻略选项从《%s》进入个人线？\n未保存的进度可能丢失。" % str(slot.get("title","本章")))
		return
	var prompt := "跳转至《%s》？''')
    t=edit(t,'\tif not _pending_chapter.is_empty() and _cleared_offer(','''	if not _pending_map.is_empty():
		_confirm_mapped_entry()
		return
	if not _pending_chapter.is_empty() and _cleared_offer(''')
    return t

def player(t):
    # Guide state is stable for one menu refresh. Resolve the path once per
    # menu instead of scanning the entire decision history for every row.
    t=edit(t,'func _refresh_story_choice_guide() -> void:', 'func _refresh_story_choice_guide(before_layout:=false) -> void:')
    t=edit(t,'_refresh_story_choice_guide()\n\t_set_choice_layout(true)','_refresh_story_choice_guide(true)\n\t_set_choice_layout(true)')
    t=edit(t,'_navigation._flow_screen.h12_option_flags(_state,button.get_index())','_navigation._flow_screen.h12_option_flags(_state,button.get_index(),fallback)')
    # A catalog entitlement or the separate After Story ending suggestions
    # do not enable gameplay badges. Keep the ordinary visit record intact.
    t=edit(t,'var fallback:Dictionary = {} if replay else _navigation.story_choice_recommendations(_reference(_state))','''var guided:=not replay and not _navigation.flow_guide_hero().is_empty()
	var fallback:Dictionary = _navigation.story_choice_recommendations(_reference(_state)) if guided else {}''')
    t=edit(t,'\t\tStoryChoiceStyle.update_guide(button,recommended,flags.get("visited",false),kind)', '''		StoryChoiceStyle.update_guide(button,recommended,flags.get("visited",false),kind,
			_ui.values.get("reduce_flash",false),flags.get("selected",flags.get("visited",false)),flags)
	if not before_layout and _choice_rows.standalone:_choice_rows.refresh()''')
    t=edit(t,'StoryChoiceStyle.update_guide(button,recommended,flags.get("visited",false),kind,','StoryChoiceStyle.update_guide(button,guided and recommended,flags.get("visited",false),kind if guided else "",')
    return block(t,'# Called only by the explicit confirmation in the flowchart.','func _bind_gallery(',read('mapplayer.gdpart'))

def library(t):
    t=edit(t,'func story_flags(state: Dictionary, index: int) -> Dictionary:', 'func story_flags(state: Dictionary, index: int, menu_hints: Variant=null) -> Dictionary:')
    t=edit(t,'var kind: String = nav.story_choice_recommendations(reference).get(row,"")','''var hints: Dictionary = menu_hints if menu_hints is Dictionary else nav.story_choice_recommendations(reference)
	var kind: String = hints.get(row,"")
	result["route_hint"] = kind
	if kind=="required" and nav._route_atlas!=null:
		for page:Dictionary in nav._route_atlas.pages:
			if page.id==nav.flow_guide_hero():
				result["target"]=page.label
				break''')
    t=edit(t,'result.visited = nav._choice_proof.was_chosen(id,row)','''result.visited = nav._choice_proof.was_chosen(id,row)
	var last: String = nav._choice_proof.selected_row(id)
	result["selected"] = (last==row) if not last.is_empty() else result.visited
	if nav.flow_guide_hero().is_empty():return result''')
    t=edit(t,'"cg":"新 CG"','"cg":"新 CG","branch_cg":"分支 CG"')
    t=edit(t,'''		if nav._guide_cg.has_new_cg(id,row,nav._guide_profile.call(),nav._guide_progress_mode.call(),nav._guide_visited,host):
			kind = "cg"''','''		var mode: String=nav._guide_progress_mode.call()
		if mode==nav._history.progress_mode:
			var mark: String=nav._guide_cg.choice_hint(id,row,nav._guide_profile.call(),mode,nav._guide_visited,host,result)
			if not mark.is_empty():kind=mark''')
    t=edit(t,'func cleared() -> bool:', '''func cg_label() -> String:
	return GLYPHS["branch_cg" if cleared() else "cg"]

func cleared() -> bool:''')
    t=edit(t,'return cleared() or not item.locked','return cleared() or not item.locked or nav.mapped_entry(node)')
    # The common atlas has genuine cross-page connections long before the
    # separation. They identify shared scenes, not personal-route buttons.
    t=block(t,'\t\t# The official provider may expose destination ids','\t\tslot["route_targets"] = targets','''		var targets: Array[Dictionary] = []
		if view.id=="common" and section.id=="main" and int(slot.get("number",0))>166:
			for dst: Dictionary in slot.get("route_targets",[]):
				if dst.view not in SHORT or dst.node_id!=slot.get("node_id",""):continue
				var entrance:Dictionary=entry(dst.view)
				var id:String=entrance.get("node_id","")
				if not id.is_empty() and allowed(id):
					targets.append({"view":dst.view,"node_id":id,"slot_id":entrance.slot_id})
				elif allowed(dst.node_id):
					targets.append(dst)''')
    t=edit(t,'"bridge":span.bridge,"middle":mode=="middle","inside":false,"title":"共通线"', '"bridge":span.bridge,"middle":mode=="middle","inside":false,"title":"共通线","passed":nav.guide_state.phase==2')
    return t

def screen(t):
    t=edit(t,'func h12_option_flags(state: Dictionary,index: int) -> Dictionary:\n\treturn _book.story_flags(state,index)','func h12_option_flags(state: Dictionary,index: int,menu_hints:Variant=null) -> Dictionary:\n\treturn _book.story_flags(state,index,menu_hints)')
    t=edit(t,'["✓ 已选择",Book.GREEN]','["● 已选择",Color("#204876")]')
    t=edit(t,'func _update_tools() -> void:', '''func _update_tools() -> void:
	var marker: Label=_legend[-1]
	marker.text="◆ "+_book.cg_label()
	marker.size.x=ceilf(H.sans().get_string_size(marker.text,HORIZONTAL_ALIGNMENT_LEFT,-1,16).x)+5.''')
    t=edit(t,'Book.SHORT.get(hero,"")+" · 仅提示"','Book.SHORT.get(hero,"")+(" · 自动选择" if has_map() else " · 仅提示")')
    t=edit(t,'func _toggle_fold() -> void:', '''func has_map() -> bool:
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

func _toggle_fold() -> void:''')
    return t

def guide_sheet(t):
    t=block(add(t,PAINT),'func branch(id: String, last_row := "")','func _hint(id: String)',read('mapbranch.gdpart'))
    t=edit(t,'func guide(return_id := "") -> void:\n\t_auto = false','func guide(return_id := "") -> void:\n\t_auto = screen.has_map()')
    t=edit(t,'var locked: bool = book.nav.guide_state.phase < 1','var locked: bool = not book.nav.guide_state.permits_auto()')
    t=block(t,'\tvar details: String = "到达共通线','\t_mode_button(true,"自动选择"', '''	var details: String = "通关共通线第 166 章后解锁。" if locked else "请先选择一位攻略目标。" if hero.is_empty() else \\
			"按好结局设置选项，定位到"+Book.SHORT[hero]+"线起点。" if usable else \\
			"需先满足本篇三条路线的通关条件。" if hero=="kobato" else "当前进度暂时无法使用此路线。"
	_mode_button(false,"仅提示","标出攻略推荐和"+book.cg_label()+"，由你决定如何选择。",true)''')
    t=edit(t,'"◆ 新 CG",Rect2(674,514,80,34)','"◆ "+book.cg_label(),Rect2(674,514,96,34)')
    t=edit(t,'"两种提示可同时出现。",Rect2(754,514,235,34)','"两种提示可同时出现。",Rect2(772,514,215,34)')
    t=edit(t,'message = "第 166 章　有大家的声援，我们身上就会发生奇迹哦"','message = "在第 166 章做出选择，进入下一章后即可使用。"')
    t=edit(t,'message = "点击完成将进入"+Book.SHORT[hero]+"线，替换未保存的共通线进度。"','message = "完成后折叠共通线，停留在流程图。请自行选章进入。"')
    t=edit(t,'重置会清除攻略目标，保留阅读进度与选择记录。','重置清除攻略目标与自动选项，保留阅读进度和实际选择。')
    t=edit(t,'\t_auto = auto\n','\tif auto and not book.nav.can_apply_guide(book.nav.flow_guide_hero()):return\n\t_auto = auto\n')
    t=block(t,'func _accept_guide() -> void:', 'func domain() -> void:', '''func _accept_guide() -> void:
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
		_draw_guide("Hint")''')
    return t

def cards(t):
    t=add(t,PAINT)
    t=edit(t,'[[0,"f3c363"],[54,"ffedbf"],[100,"f3c669"]]','[[0,"fff7ba"],[68,"ffce4b"],[100,"ffb526"]]')
    t=edit(t,'"#b27d2f" if gold','"#cf7907" if gold')
    t=edit(t,'"#ffe2a5" if gold','"#ffb816" if gold')
    t=edit(t,'func shape(title: String, pair: bool) -> TextParagraph:\n\tvar key := [title,pair]', 'func shape(title: String, pair: bool, selected:=false) -> TextParagraph:\n\tvar key := [title,pair,selected]')
    t=edit(t,'paragraph.add_string(title,H.hui(),pixels)','paragraph.add_string(title,Paint.typeface(selected),pixels)')
    t=edit(t,'shape(title,pair)','shape(title,pair,chosen)')
    t=edit(t,'Color("#18766a") if chosen','Color("#164f85") if chosen')
    t=edit(t,'\tif arrival > 0. and not current:', '''	if chosen and not dim:
		c.draw_rect(rect,Color("#54b4fb50"))
		if not current:
			edge=Color("#4584be")
			c.draw_rect(Rect2(rect.position,Vector2(5,rect.size.y)),accent)
	if arrival > 0. and not current:''')
    t=edit(t,'\tparagraph.draw(c.get_canvas_item(),Vector2(x,y+23),ink)','''	if chosen:
		paragraph.draw_outline(c.get_canvas_item(),Vector2(x,y+23),3,Color.WHITE)
	paragraph.draw(c.get_canvas_item(),Vector2(x,y+23),ink)''')
    t=edit(t,'if (dim or chosen) and not d.locked and not current:', 'if dim and not d.locked and not current:')
    t=edit(t,'H.icon("check" if chosen else "close",30)','H.icon("close",30)')
    t=edit(t,'item.guide=="cg",false,hover=="choices"','not item.guide.is_empty(),false,hover=="choices"')
    t=edit(t,'\tc.draw_texture_rect(_gems.gold if gold else _gems.blue,', '''	if gold:
		radius+=1.5
		c.draw_circle(at,radius+4.,Color("#ffcb3a66"),true,-1.,true)
		c.draw_circle(at,radius+1.,Color("#e39008"),true,-1.,true)
	c.draw_texture_rect(_gems.gold if gold else _gems.blue,''')
    t=edit(t,'"共通第 166 章已通过"+','("共通第 166 章已通过" if data.get("passed",false) else "共通线 · 至第 166 章")+')
    return t

def canvas(t):
    t=edit(t,'if option.get("guide_kind","") == "cg":','if option.get("guide_kind","") in ["cg","branch_cg"]:')
    t=add(t,PAINT+'var _lights:Array[ColorRect]=[]\nvar _marked:Array[String]=[]\nvar _steady:=false\n')
    t=edit(t,'\t_slots.clear()\n','''	_slots.clear()
	_marked.clear()
	_steady=Paint.steady(get_parent()._book)
	for light:ColorRect in _lights:Paint.tune(light,_steady)
''')
    t=edit(t,'\t\t_slot_order.append(key)','\t\tif not guide.is_empty():_marked.append(key)\n\t\t_slot_order.append(key)')
    t=edit(t,'\tcamera_changed.emit()','\t_align_lights()\n\tcamera_changed.emit()')
    return t+'\n'+read("maplights.gdpart")

def cg_rules(t):
    t=block(t,'func has_new_cg(', 'static func _access_known(',read('mapcg.gdpart'))
    return edit(t,'## Optional branch CG evidence. The caller first proves the option is enabled\n## and preserves its selected heroine route in the current playthrough.',
                '## Proven branch art is independent from a recommendation. The caller checks option availability.')

def story_badge(t):
    # Preserve the old player Button, its own paper shader and keyboard states.
    t=t[:t.index('static func update_guide(')]+read('story_icons.gdpart')
    t=block(t,'\tH.pic(b,H.icon("check",24)','\tvar word:=H.label(b,b.text','')
    t=edit(t,'\tb.resized.connect(_decorate.bind(b))','''	b.resized.connect(_decorate.bind(b))
	b.gui_input.connect(_badge_input.bind(b))
	b.mouse_entered.connect(_show_row.bind(b))
	b.mouse_exited.connect(_hide_hint.bind(b))
	b.visibility_changed.connect(_hide_hint.bind(b))
	b.button_down.connect(_hide_hint.bind(b))''')
    t=edit(t,'\tvar area:=width-2.*edge','''	if split and b.get_meta("h12_recommended",false) and b.get_meta("r40_new_cg",false):
		edge=90.
	var area:=width-2.*edge''')
    t=edit(t,'\tword.add_theme_font_override("font",face)','''	if b.get_meta("story_selected",false):
		var bold:=FontVariation.new()
		bold.base_font=face
		bold.variation_embolden=.57
		face=bold
	word.add_theme_font_override("font",face)''')
    return t

def story_rows(t):
    # Keep both columns where their original gaps suffice. The outermost
    # margin is only 32 pixels. Never clip, reverse or cover a hint to fit it.
    return edit(t,'var first := ceili(n/2.0) if split else n','''if split:
		var boundary := ceili(n/2.0)
		for i in n:
			var notes: Dictionary = get_child(i).get_meta("badge_hints",{})
			if notes.size()>1 or (i>=boundary and not notes.is_empty()):
				split=false
				break
	var first := ceili(n/2.0) if split else n''')

def install(src,new):
    # On an imported progress selector the cleared-domain folder may not
    # exist until the very first save. Only bootstrap a genuinely absent
    # directory at an explicit settings write. Never fall back to personal.
    h='system/hub.gd'
    new[h]=edit(new.get(h,src[h]).decode().replace('\r\n','\n'),'func write_settings(changes: Dictionary) -> bool:\n\t_sync_retry_domain()', '''func write_settings(changes: Dictionary) -> bool:
	if changes.has("formal_ui") and host._overlay==host._settings and host.settings_path().is_empty() \\
			and Store.active_mode()==Store.Domain.CLEARED and Store.Domain.directory_status(Store.Domain.CLEARED_ROOT)=="absent":
		if Store.Domain.begin_write(Store.Domain.CLEARED)==Store.Domain.CLEARED:
			var lease:=Store.Domain.acquire_write_lease(Store.Domain.CLEARED_ROOT)
			if not lease.is_empty():Store.Domain.release_write_lease(lease)
			Store.Domain.finish_write()
	_sync_retry_domain()''').encode()
    new['fast/map_route.gd']=read('fast/map_route.gd').encode()
    paint=edit(read('fast/map_paint.gd'),'@LIGHT@',read('fast/map_light.gdshader'))
    new['fast/map_paint.gd']=edit(paint,'@BEACON@',read('fast/map_beacon.gdshader')).encode()
    for name,fn in [('formal/flow_guide_state',guide_state),('formal/flow_guide_run',runner),
                    ('formal/flow_guide_cg',cg_rules),('formal/ui/story_choice_style',story_badge),('dialogue/h12_rows',story_rows),
                    ('flowchart/flow_canvas',canvas),('flowchart/flow_cards',cards),
                    ('formal/flow_route_atlas',atlas),('formal/navigation',navigation),('formal/player',player),
                    ('flowchart/flow_library',library),('flowchart/flow_screen',screen),('flowchart/flow_sheets',guide_sheet)]:
        k=name+'.gd'
        new[k]=fn(new.get(k,src[k]).decode().replace('\r\n','\n')).encode()
    h='system/help.gd'
    new[h]=edit(new.get(h,src[h]).decode(),'仅提示模式下自行选择。开启自动选择后会按目标路线处理共通线选项。','全通关进度可直接自动选择。我的进度需通关共通第 166 章。定位后自行选章进入。').encode()

def preview(label):
    import re
    assert re.fullmatch(r'[a-zA-Z0-9_-]+',label)
    pk,head,_=pck()
    assert digest(GAME/PCK)==PIN_BEFORE
    src=pk.parse((GAME/PCK).read_bytes())
    new={}
    install(src,new)
    changed=pk.encode(head,new)
    assert pk.parse(changed)==new
    safe_write(QA/'map'/(label+'.pck'),changed)
    print('test overlay',label,len(new),len(changed),sha(changed))
if __name__=='__main__':preview(sys.argv[1])
