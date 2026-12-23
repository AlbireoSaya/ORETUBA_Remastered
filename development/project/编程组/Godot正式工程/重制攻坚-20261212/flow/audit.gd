extends SceneTree
const Navigation = preload("res://formal/navigation.gd")
const Paths = preload("res://formal/data_paths.gd")
const Ages = preload("res://formal/age_rating.gd")
const Text = preload("res://formal/script_text_format.gd")
const Book = preload("res://flowchart/flow_library.gd")
const Geometry = preload("res://flowchart/flow_geometry.gd")
const Progress = preload("res://formal/flow_product_progress.gd")
const H = preload("res://formal/ui/h12.gd")
var root_dir := OS.get_environment("A1_OUT")
var nav
var screen
var graph
var ref := {}
var failures: Array[String] = []
var counts := {}
var details := {}
var full := false
var age := false
var ages := Ages.new()
var dest := ""

func _initialize() -> void:
	_audit.call_deferred()

func check(ok: bool, key: String, item := "") -> void:
	counts[key] = counts.get(key,0)+1
	if not ok:
		if failures.size()<16: print("FAIL ",key," ",item)
		failures.append(key+" "+item)

func _save() -> void:
	var record := {"ok":failures.is_empty(),"counts":counts,"details":details,"failures":failures}
	var output := FileAccess.open(root_dir.path_join("audit.json"),FileAccess.WRITE)
	output.store_line(JSON.stringify(record,"\t"))
	output.close()
	print("FLOW_A1 ",JSON.stringify({"ok":record.ok,"counts":counts,"failures":failures.size(),"details":details}))
	nav.queue_free()
	await process_frame
	await process_frame
	quit(0 if failures.is_empty() else 1)

func _key(key: Key, ctrl := false) -> void:
	for down in [true,false]:
		var e := InputEventKey.new()
		e.keycode = key
		e.pressed = down
		e.ctrl_pressed = ctrl
		root.push_input(e,true)

func _pad(code: JoyButton) -> void:
	for down in [true,false]:
		var e := InputEventJoypadButton.new()
		e.button_index=code
		e.pressed=down
		root.push_input(e,true)

func _mouse(point: Vector2, down: bool) -> void:
	var e := InputEventMouseButton.new()
	e.button_index=MOUSE_BUTTON_LEFT
	e.position=point
	e.global_position=point
	e.pressed=down
	root.push_input(e,true)

func _move(point: Vector2, dragged := false) -> void:
	var e := InputEventMouseMotion.new()
	e.position=point
	e.global_position=point
	e.button_mask=MOUSE_BUTTON_MASK_LEFT if dragged else 0
	root.push_input(e,true)

func _input_test() -> void:
	var id := "OT:s01_02e.sob"
	screen.browse_chapter("common",id)
	await process_frame
	await process_frame
	var first: String = graph.cursor
	var center: Vector2 = graph.slot_rect(first).get_center()
	check(graph.has_focus(),"graph_focus")
	_key(KEY_DOWN)
	check(graph.cursor!=first,"keyboard_down")
	_key(KEY_UP)
	check(graph.cursor==first,"keyboard_up")
	_key(KEY_C)
	check(screen._sheets.mode=="Branch","keyboard_choices")
	screen.cancel_modal()
	_pad(JOY_BUTTON_X)
	check(screen._sheets.mode=="Branch","pad_choices")
	screen.cancel_modal()
	_pad(JOY_BUTTON_RIGHT_SHOULDER)
	check(graph.cursor!=first,"pad_next")
	screen.browse_chapter("common",id)
	await process_frame
	_key(KEY_F,true)
	check(screen._sheets.mode=="Directory","ctrl_find")
	await process_frame
	var guard: String=graph.cursor
	var at: Vector2=screen.get_node("QuickJump").get_global_rect().get_center()
	_move(at)
	_mouse(at,true)
	_mouse(at,false)
	check(screen._sheets.mode=="Directory" and graph.cursor==guard,"modal_blocks_mouse")
	var route_p: Vector2=screen.get_node("Route_naru").get_global_rect().end-Vector2(7.,18.)
	_move(route_p)
	_mouse(route_p,true)
	_mouse(route_p,false)
	var saved_camera: Dictionary = graph.camera()
	for code in [MOUSE_BUTTON_WHEEL_UP,MOUSE_BUTTON_WHEEL_DOWN]:
		var wheel := InputEventMouseButton.new()
		wheel.button_index=code
		wheel.position=Vector2(56,258)
		wheel.global_position=wheel.position
		wheel.pressed=true
		wheel.ctrl_pressed=code==MOUSE_BUTTON_WHEEL_UP
		root.push_input(wheel,true)
	check(screen._sheets.mode=="Directory" and graph.cursor==guard and screen._active_page=="common" and saved_camera==graph.camera(),"modal_blocks_routes_and_scroll")
	screen.cancel_modal()
	await process_frame
	var global: Vector2=graph.get_global_transform()*center
	_move(global)
	_mouse(global,true)
	_move(global+Vector2(0,-90),true)
	_mouse(global+Vector2(0,-90),false)
	check(not nav.has_confirmation() and absf(graph.slot_rect(first).get_center().y-center.y+90.)<1.,"drag_no_launch")
	graph.focus_slot(first)
	var query: Vector2=graph.get_global_transform()*(center+Vector2(graph.slot_rect(first).size.x*.5,0))
	_move(query)
	_mouse(query,true)
	_mouse(query,false)
	check(screen._sheets.mode=="Branch" and not nav.has_confirmation(),"mouse_badge")
	screen.cancel_modal()
	await process_frame
	_move(global)
	_mouse(global,true)
	_mouse(global,false)
	check(nav.has_confirmation(),"mouse_card")
	nav.cancel_confirmation()
	screen.clear_pointer()
	await process_frame

func _node_at_cursor() -> String:
	return graph._slots.get(graph.cursor,{}).get("data",{}).get("node_id","")

func _pan_regression() -> void:
	var start := "OT:s01_02e.sob"
	var facts := []
	for fast in [false,true]:
		screen.browse_chapter("common",start)
		await process_frame
		var pos: Vector2 = graph.get_global_transform()*Vector2(342,351)
		for i in (1 if fast else 16):
			var wheel := InputEventMouseButton.new()
			wheel.button_index=MOUSE_BUTTON_WHEEL_DOWN
			wheel.position=pos
			wheel.global_position=pos
			wheel.pressed=true
			wheel.factor=125. if fast else 1.
			root.push_input(wheel,true)
			await process_frame
		await create_timer(.36).timeout
		var anchor: String = graph.centered_slot_id()
		var expected: String = graph._slots[anchor].data.node_id
		var nearby: Dictionary = nav.locate_flow_choice("common",1,anchor)
		check(graph.cursor==anchor and expected!=start and graph.has_focus(),"wheel_visible_anchor",expected)
		check(expected==("OT:s03_03f.sob" if fast else "OT:s01_04e.sob"),"wheel_expected_center",expected)
		_key(KEY_ENTER)
		check(nav.has_confirmation() and nav._pending_chapter==expected,"wheel_enter",nav._pending_chapter)
		nav.cancel_confirmation()
		await process_frame
		check(graph.has_focus() and graph.cursor==anchor and not nav.has_confirmation(),"wheel_cancel_focus")
		if fast:
			_pad(JOY_BUTTON_RIGHT_SHOULDER)
		else:
			screen.get_node("NextChoice").pressed.emit()
		await create_timer(.26).timeout
		facts.append({"fast":fast,"center":expected,"next":_node_at_cursor()})
		check(_node_at_cursor()==("OT:s03_03i.sob" if fast else "OT:s01_04l.sob"),"wheel_expected_next",_node_at_cursor())
		check(not nearby.is_empty() and graph.cursor==nearby.get("slot_id"),"wheel_next",str(facts[-1]))
		_pad(JOY_BUTTON_LEFT_SHOULDER)
		await create_timer(.26).timeout
		check(graph.cursor==nav.locate_flow_choice("common",-1,nearby.slot_id).get("slot_id"),"previous_from_new_anchor")
	details["manual_navigation"]=facts
	screen.browse_chapter("common",start)
	var p: Vector2=graph.get_global_transform()*Vector2(410,520)
	_move(p)
	_mouse(p,true)
	_move(p-Vector2(0,474),true)
	_mouse(p-Vector2(0,474),false)
	check(not nav.has_confirmation() and graph.cursor==graph.centered_slot_id() and _node_at_cursor()!=start,"drag_retains_visible_anchor")
	graph._vertical.value=graph._vertical.max_value*.41
	check(graph.cursor==graph.centered_slot_id() and _node_at_cursor()!=start,"scrollbar_visible_anchor")
	var selected: String=graph.cursor
	graph.zoom_by(1)
	check(graph.cursor==selected,"zoom_keeps_visible_selection")
	graph.zoom_by(0)
	var touch := InputEventPanGesture.new()
	touch.position=graph.get_global_transform()*Vector2(410,265)
	touch.delta=Vector2(0,20)
	root.push_input(touch,true)
	await process_frame
	check(graph.cursor==graph.centered_slot_id() and graph.cursor!=selected,"trackpad_visible_anchor")
	for boundary in [0,-1]:
		var edge: String=graph._slot_order[boundary]
		screen.focus_card(edge)
		await create_timer(.25).timeout
		var button: Button = screen.get_node("PreviousChoice" if boundary==0 else "NextChoice")
		check(graph.cursor==edge and button.disabled and graph.has_focus() and Rect2(Vector2.ZERO,graph.size).intersects(graph.slot_rect(edge)),"edge_exact_focus",edge)
	var split: Array=graph._slot_order.filter(func(k):return graph._slots[k].rect.size.x==392.)
	check(split.size()>=2,"split_fixture")
	if split.size()>=2:
		for pair in split.slice(0,2):
			screen.focus_card(pair)
			await create_timer(.25).timeout
			check(graph.cursor==pair and Rect2(Vector2.ZERO,graph.size).encloses(graph.slot_rect(pair)),"split_exact_focus",pair)
	screen.browse_chapter("common",start)

func _bookmarks_regression(unique: Dictionary) -> void:
	var mismatches := {}
	for chapter: String in unique:
		var canonical: String = nav._history.route_canonical_page(chapter)
		var page: String = screen._book.page_for("",chapter)
		check(not page.is_empty() and nav._route_atlas.contains_chapter(page,chapter),"automatic_page",chapter)
		if canonical!=page:
			mismatches[chapter]=[canonical,page]
			check(screen._book.page_for(canonical,chapter)==page,"old_directory_fallback",chapter)
	details["directory_repairs"]=mismatches
	for page in ["","common","kyo"]:
		check(screen.browse_chapter(page,"OT:s01_13d.sob") and _node_at_cursor()=="OT:s01_13d.sob" and screen._active_page=="kyo","real_kyo_directory",page)
	var first := "OT:s01_02e.sob"
	var latest := "OT:s01_02f1.sob"
	var other := "OT:s01_04l.sob"
	var menu := first+"@native-choice-20960"
	var secondary := other+"@native-choice-19192"
	var masked := ""
	for card: Dictionary in nav._route_atlas._views.asuka.placements:
		if card.section_id=="main" and ages.chapter_locked(card.node_id):
			masked=card.node_id
			break
	check(not masked.is_empty(),"rated_fixture")
	var route_results := []
	for all_read in [false,true]:
		if screen._book.expanded(): screen._switch_catalog(false)
		full=all_read
		nav._route_atlas.reset_choices()
		nav._history._frames.clear()
		nav._history._recent_read_chapters.clear()
		nav._latest_chapters.clear()
		screen._show_page("asuka","main")
		var empty_anchor: String = graph.cursor
		screen._locate_latest()
		check(graph.cursor==empty_anchor and screen._latest.disabled and not nav.has_confirmation(),"empty_history_safe")
		for chapter: String in [other,first,latest]:
			nav._history._frames[chapter]={"frames":[]}
			nav._history._note_latest_read(chapter)
		screen.browse_chapter("common",first)
		check(nav.select_flow_choice("common",graph.cursor,menu,"row-1"),"sibling_preview")
		screen.browse_chapter("asuka",other)
		check(nav.select_flow_choice("asuka",graph.cursor,secondary,"row-0"),"same_page_compatible_preview")
		var original := var_to_bytes(nav.export_history())
		var guide: String = nav.flow_guide_hero()
		for action in ["latest","current","rated","reopen"]:
			screen.browse_chapter("asuka",first)
			check(nav.select_flow_choice("asuka",graph.cursor,menu,"row-1"),"incompatible_preview",action)
			screen.refresh_page()
			var key: String = "asuka/main/"+latest
			check(not graph._slots.has(key) and not screen._latest.disabled,"preview_hides_read",action)
			if action=="latest":
				check(nav._latest_chapter("asuka")==latest and screen._book.nearest_read(screen._section)==graph.cursor,"hidden_latest_is_newer")
				if full:
					screen._switch_catalog(true)
					screen._locate_latest()
					check(_node_at_cursor()==latest and nav._route_atlas._overrides.asuka.get(menu)=="row-1","catalog_keeps_compatible_preview")
					screen._switch_catalog(false)
					check(not graph._slots.has(key) and not screen._latest.disabled,"back_to_filtered_view")
				screen.get_node("Latest").pressed.emit()
			elif action=="rated":
				nav._history._frames[masked]={"frames":[]}
				nav._history._note_latest_read(masked)
				age=true
				original=var_to_bytes(nav.export_history())
				check(not screen.browse_chapter("asuka",masked),"age_reject_target")
				screen._locate_latest()
				age=false
			else:
				nav.set_current_reference({"source":"OT","scene":"s01_02f1.sob","step":"test"})
				if action=="reopen":
					nav._current_display_page="asuka"
					screen._last_current=""
					nav.close()
					nav.open_flow()
				else:
					screen.refresh_page()
					check(not screen.get_node("Locate").disabled,"current_enabled_hidden",action)
					screen.get_node("Locate").pressed.emit()
				check(graph._slots[graph.cursor].data.get("current",false),"current_highlight",action)
				nav.clear_current_reference()
			var active: Dictionary=nav._route_atlas._overrides.get("asuka",{})
			var row := {"all":all_read,"action":action,"target":_node_at_cursor(),"page":screen._active_page}
			route_results.append(row)
			check(_node_at_cursor()==latest and screen._active_page=="asuka","hidden_target_restored",str(row))
			check(not active.has(menu) and active.get(secondary)=="row-0" and nav._route_atlas._overrides.get("common",{}).get(menu)=="row-1","only_conflicts_removed",action)
			check(nav.flow_guide_hero()==guide and var_to_bytes(nav.export_history())==original and nav._choice_proof.selected_row(menu)=="row-0","restore_preserves_progress",action)
	details["restored_targets"]=route_results
	full=true
	nav._history._frames.clear()
	nav._history._recent_read_chapters.clear()
	nav._latest_chapters.clear()
	nav._route_atlas.reset_choices()
	screen._switch_catalog(true)

func _choice_receipt_test(menus: Dictionary) -> void:
	var id := "OT:s01_02e.sob@native-choice-20960"
	var ref_id := "OT:s01_02e.sob"
	var src: Array=menus[id]
	var opts := []
	for entry: Dictionary in src:
		opts.append({"text":entry.text,"id":entry.native_id,"enabled":true})
	var event := {"kind":"choice","epoch":"flow-h12-test","visit_id":"10","source":"OT","scene":"s01_02e.sob","step":"native-choice-20960","options":opts}
	var rejected := event.duplicate(true)
	rejected.options[0].text += "!"
	nav.stage_player_choice(rejected,"row-0")
	var advanced := event.duplicate()
	advanced.kind="line"
	advanced.step="after"
	check(not nav.finish_player_choice(advanced),"reject_mismatched_row")
	nav.stage_player_choice(event,"row-0")
	check(nav.finish_player_choice(advanced),"record_true_choice")
	var flags: Dictionary=screen.h12_option_flags(event,0)
	check(flags.visited and not screen.h12_option_flags(event,1).visited,"story_actual_choice")
	screen.browse_chapter("common",ref_id)
	var row: Dictionary=graph._slots[graph.cursor].data
	var saved := var_to_bytes(nav.export_history())
	check(row.choice_options[0].visited and not row.choice_options[1].visited,"chart_actual_choice")
	check(nav.select_flow_choice("common",graph.cursor,id,"row-1"),"preview_other_row")
	screen.refresh_page()
	row=graph._slots[graph.cursor].data
	check(row.choice_options[0].visited and not row.choice_options[0].trial and row.choice_options[1].trial and not row.choice_options[1].visited,"history_and_trial")
	check(saved==var_to_bytes(nav.export_history()),"true_history_unchanged")
	nav._route_atlas.undo_trials("common",graph.cursor,nav._choice_proof)
	check(nav._guide_cg!=null,"cg_loaded")
	if nav._guide_cg != null:
		var unvisited := func(_n):return false
		var gold: bool=nav._guide_cg.has_new_cg(id,"row-1",{},"personal",unvisited)
		check(gold,"admitted_cg_hint")
		check(not nav._guide_cg.has_new_cg(id,"row-0",{},"personal",unvisited) and not nav._guide_cg.has_new_cg(id,"row-1",{},"cleared",unvisited),"cg_nonmatching")
	var leads := {}
	for name: String in ref.entries:
		if nav.flow_guide_hero()!=name:
			nav.set_flow_guide_hero(name)
		var result: Dictionary=nav._flow_guide_recommendations("common")
		var found := 0
		for menu: String in result:
			for opt: String in result[menu]:
				if result[menu][opt]=="required":
					found+=1
		leads[name]=found
	details["required_by_route"]=leads
	check(leads.values().any(func(a):return a>0),"required_guide")
	var eligible := {}
	for name: String in ref.entries:
		var most := 0
		for profile: String in nav._guide._root_by_flags:
			var root_flags := {"1":int(profile[0]),"2":int(profile[1]),"3":int(profile[2]),"681":int(profile[3])}
			var routes: Dictionary = nav._guide.recommend(name,{},"",root_flags,{})
			var count := 0
			for group: Dictionary in routes.values():
				count += group.values().count("required")
			most=maxi(most,count)
		eligible[name]=most
		var witness: Dictionary = ref.guide_samples[name]
		var guide: Dictionary = nav._guide.recommend(name,witness.prefix,witness.scene,witness.flags,witness.prefix)
		check(guide.get(witness.menu,{}).get(witness.row)=="required","admitted_route_state",name+" "+witness.scene)
	details["eligible_max_by_route"]=eligible
	details["eligible_roots"]=nav._guide._root_by_flags.size()

# Synthetic receipts target this guard alone. The independent real skipped-credits
# run is performed by the finale package against the same accepted-return path.
func _proof_guard() -> void:
	var step := "ot-3201:s01_19a.sob:close"
	var ref19 := {"source":"OT","scene":"s01_19a.sob","step":step}
	var epoch := "guard-A1"
	var operation := epoch+"/2/"+step+"/ot-main-reset"
	var receipt := {"ok":true,"epoch":epoch,"visit_id":"2","operation_id":operation,"state":"ended","did_start":true,"released":true}
	var pending := {"epoch":epoch,"visit_id":"2","operation_id":operation,"phase":"ot-main-reset","source":"OT","scene":"s01_19a.sob","step":step,"parent_frame_id":"root"}
	var parent := {"source":"OT","scene":"main.sob","offset":1984,"epoch":epoch,"stack_frame_id":"root"}
	var trail := Progress.trail_after_transition({"source":"OT","scene":"s01_18a.sob"},ref19,epoch,"1","2",{})
	var ot := {"parent":parent,"pending":pending,"flags":{"1":1,"480":1,"892":0,"7:1":0}}
	ot[Progress.TRAIL]=trail
	var runtime := {"product_id":"main","replay":false,"epoch":epoch,"visit_id":"2","reference":ref19,"state":{"ot":ot}}
	var event := {"plan":{"kind":"end","title_plan":{"scene":"title.sob","h0":680},"state":{"ot":{"parent":{}}}},
		"action":{"command":"control.service","args":{"service":"ot-main-reset","source":"OT","scene":"main.sob","resume":1984,"reset_resume":128}},"receipt":receipt}
	for film_seen in [0,1]:
		ot.flags["7:1"]=film_seen
		var profile := Progress.accept_return({},runtime,event)
		check(Progress.allows("OTA:61_2a",profile) and not Progress.has_return("asuka",profile) and ot.flags["7:1"]==film_seen,"kyo_credits")
	for field: String in ["1","480","892"]:
		ot.flags[field]=1-ot.flags[field]
		check(Progress.accept_return({},runtime,event).is_empty(),"kyo_reject_flags",field)
		ot.flags[field]=1-ot.flags[field]
	for target in [[runtime,"replay"],[ot,Progress.TRAIL],[pending,"operation_id"],[parent,"epoch"],[receipt,"visit_id"],[ref19,"step"],[receipt,"released"]]:
		var store: Dictionary = target[0]
		var key: String = target[1]
		var original: Variant = store[key]
		store.erase(key)
		check(Progress.accept_return({},runtime,event).is_empty(),"kyo_reject_broken_receipt",key)
		store[key]=original

func _audit() -> void:
	root.size = Vector2i(1280,960)
	_proof_guard()
	var macron := "ō".unicode_at(0)
	var server := TextServerManager.get_primary_interface()
	check(H.hui().get_rids().any(func(face):return server.font_has_char(face,macron)),"long_o_glyph")
	ref = JSON.parse_string(FileAccess.get_file_as_string(root_dir.path_join("reference.json")))
	nav = Navigation.new()
	root.add_child(nav)
	await process_frame
	var ok: bool = nav.configure(Paths.flow_dir(),Paths.root(),Callable(),null,Paths.flow_dir().path_join("chapter-directory-r01.json"))
	check(ok and nav._route_atlas!=null,"real_atlas")
	if not ok or nav._route_atlas == null:
		await _save()
		return
	check(ages.configure(Paths.root()),"age_data")
	nav.bind_age_mode(func(s):return age and ages.chapter_locked(s), func(r):return age and ages.scene_locked(r))
	nav.bind_cleared_chapters(func():return full,func(id):return {"available":full and not (age and ages.chapter_locked(id))})
	nav.bind_entry_availability(func(e):return e.kind=="prelude")
	nav.bind_flow_guide_context(func():return {"1":0,"2":0,"3":0,"681":0})
	nav.bind_flow_guide_gallery(func():return {},func():return "cleared" if full else "personal",func(_n):return false)
	nav.chapter_requested.connect(func(node):dest=node)
	check(nav.begin_epoch("flow-h12-test"),"begin_epoch")
	screen = nav._flow_screen
	graph = screen._canvas
	for key: String in Book.SOURCES.values()+Book.SHORT.keys()+["common"]:
		var mark := Book.art(key)
		check(mark!=null and mark.get_width()>74 and mark.get_height()>35,"native_mark",key)
	var menus: Dictionary = nav._choice_proof._source_choices.all_menus()
	var compiled: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(Paths.root().path_join("manuscript-r01/choices.json"))).groups
	details["compiled"] = compiled.size()
	details["menu_groups"] = menus.size()
	details["menu_missing"] = compiled.keys().filter(func(k):return not menus.has(k))
	for key: String in compiled:
		var source: Array = menus.get(key,[])
		check(source.size()==compiled[key].options.size(),"menu_size",key)
		for row: Dictionary in source:
			check(row.text==compiled[key].options.get(row.native_id),"compiled_options",key+" "+row.id)
	nav.open_flow()
	await process_frame
	check(screen.is_open() and graph._zoom==.74 and screen._route_buttons.size()==9,"open")
	for id: String in ref.entries:
		check(screen._book.entry(id).is_empty() and not screen.browse_chapter(id,ref.entries[id]),"personal_locks",id)
	screen._open_quick()
	await process_frame
	check(screen._sheets.visible and screen._sheets.mode=="QuickEntry","quick_sheet")
	for id: String in ref.entries:
		check(screen._sheets.sheet.get_node("Entry_"+id).disabled,"quick_locked",id)
	screen.cancel_modal()
	screen._open_directory(false)
	await process_frame
	screen._sheets._filter("没有这个标题")
	check(screen._sheets._empty.visible,"no_result")
	screen.cancel_modal()
	for slot: Dictionary in graph._slots.values():
		if slot.data.locked:
			check(not slot.data.has("title") and not slot.data.has("node_id") and not slot.data.has("choice_options"),"no_spoiler")
	nav.close()
	full = true
	nav.refresh_progress_mode()
	nav.open_flow("common")
	screen._switch_catalog(true)
	await process_frame
	check(screen._book.expanded(),"cleared_directory")
	check(screen._catalog[1].get_meta("selected") and not screen._catalog[0].get_meta("selected"),"catalog_underline")
	check(screen._section_name.text=="共通" and screen._route_buttons.common.get_node("Caption").text=="共通","common_name")
	var blue: Image = graph._paint._gems.blue.get_image()
	var gold: Image = graph._paint._gems.gold.get_image()
	var col_b := blue.get_pixel(96,98)
	var col_g := gold.get_pixel(96,98)
	check(col_b.b>col_b.r+.20 and col_g.r>col_g.b+.20 and col_b.a>.9 and col_g.a>.9,"gem_colors")
	check(blue.get_pixel(0,0).a==0. and gold.get_pixel(0,0).a==0.,"gem_round")
	check(graph.get_node("MapPaper").show_behind_parent and graph.get_node("MapPaper").material.get_shader_parameter("city")!=null,"map_art")
	var preview = nav._preview
	var title = nav._preview_title
	var heading: float = title.set_heading("用来核对多行与静音预览标题的文字",298.,24)
	var owner := func(): return true
	preview.start(false,[],"本模式尚无已读预览",owner)
	check(preview.visible and not preview._scene.visible and title.visible and title.position.y==8. and preview.size.y==67.+heading,"empty_preview")
	preview.stop()
	preview.start(true,[],"",owner)
	check(preview.visible and preview._locked.visible and not title.visible and preview.size.y==79.,"locked_preview")
	preview.stop()
	heading = title.set_heading("试读",298.,24)
	preview.start(false,[{"speaker":"小鸠","text":"试读正文"}],"",owner)
	check(preview._message.text=="试读正文" and preview._dialogue.position.y>=title.position.y+heading and preview.size.x==298 and preview._scene.size==Vector2(274,166),"read_preview")
	preview.stop()
	check(not preview.visible and preview._message.text.is_empty(),"preview_cancel")
	var ui=preload("res://flowchart/flow_ui.gd")
	for at in [Rect2(-10,-8,516,108),Rect2(700,850,392,108),Rect2(400,675,516,108)]:
		var pos: Vector2 = ui.preview_position(at,preview.PREVIEW_SIZE,heading)
		check(Rect2(0,0,1280,960).encloses(Rect2(pos,preview.PREVIEW_SIZE+Vector2(0,heading))),"preview_bounds")
	var seen := {}
	var menu_seen := {}
	var unique := {}
	var cards := 0
	var branches := 0
	var labels := 0
	var visited_sections := 0
	var longest := 0
	var dialog_ids := {}
	var height_extremes := [1100.,0.]
	var prior := var_to_bytes(nav.export_history())
	for page: Dictionary in nav.page_catalog():
		var view: Dictionary = nav.project_view(page.id)
		for section: Dictionary in screen._book.section_list(view):
			var portion: Dictionary = screen._book.projection_for(view,section)
			graph.set_view(portion,{})
			visited_sections+=1
			if section.id.begins_with("OTA:") or section.id.begins_with("Prelude:"):
				check(section.label==Text.chapter(section.id).get("title",""),"section_title",section.id)
			var occupied: Array[Rect2] = []
			for id: String in graph._slot_order:
				var item: Dictionary = graph._slots[id]
				var d: Dictionary = item.data
				var pair: bool = item.rect.size.x==392.
				var expected: String = ref.marks.get(d.node_id,"")
				check(not d.locked and Book.sticker(d)==expected,"stable_sticker",id+" "+Book.sticker(d)+" vs "+expected)
				check(not seen.has(id),"slot_identity",id)
				check(item.rect.size.y==108 and item.rect.size.x in [392.,516.],"metric",id)
				check(not occupied.any(func(box):return box.intersects(item.rect)),"disjoint",id)
				var layout: TextParagraph = graph._paint.shape(d.title,pair)
				longest=maxi(longest,d.title.length())
				check(layout.get_size().y<=68. and layout.get_size().x<=(196. if pair else 250.)+.1,"title_fit",id)
				if not Text.chapter(d.node_id).get("title","").is_empty():
					check(d.title==Text.chapter(d.node_id).title,"runtime_title",id)
				occupied.append(item.rect)
				seen[id]=true
				unique[d.node_id]=true
				cards+=1
				if pair: branches+=1
				if not d.get("choice_options",[]).is_empty() and not dialog_ids.has(d.node_id):
					dialog_ids[d.node_id]=true
					screen._sheets.branch(id)
					var popup: Panel=screen._sheets.sheet
					var content: VBoxContainer=screen._sheets._list
					var expect := minf(548.,content.get_combined_minimum_size().y+9.)
					var height: float=popup.size.y
					# r12/015, 016, 020: center the sheet with a 174px header and 125px footer.
					check(popup.size.x==794. and screen._sheets._scroll.position.y==174. and height <= 847. and is_equal_approx(popup.get_node("Done").get_rect().end.y,height-38.),"branch_geometry",id)
					for row in content.get_children():
						if row is Button:
							for ctrl in row.get_children():
								if ctrl is Label:
									check(ctrl.get_rect().end.x<=row.size.x and ctrl.get_rect().end.y<=row.size.y+1.,"branch_label_bounds",id)
					height_extremes[0]=minf(height_extremes[0],height)
					height_extremes[1]=maxf(height_extremes[1],height)
					check(absf(height-299.-expect)<=1. and absf(popup.get_rect().get_center().y-480.)<1. and popup.get_node("Done").get_rect().end.y<=height-30.,"popup_fit",id+" h="+str(height)+" expect="+str(expect))
					screen.dismiss_choice_popup()
				for opt: Dictionary in d.get("choice_options",[]):
					menu_seen[opt.menu_id]=true
					labels+=1
			for e: Dictionary in graph._links:
				var valid := true
				for i in range(1,e.points.size()):
					var segment := Rect2(e.points[i-1],Vector2.ZERO).expand(e.points[i]).grow(.01)
					for obstacle in occupied:
						if obstacle.intersects(segment): valid=false
				check(valid,"links_clear",e.from_slot+" > "+e.to_slot)
	details["option_height_range"]=height_extremes
	details.merge({"cards":cards,"sections":visited_sections,"chapter_ids":unique.size(),"parallel":branches,"option_displays":labels,"longest":longest,
		"menu_display_count":menu_seen.size(),"menu_not_displayed":menus.keys().filter(func(k):return not menu_seen.has(k))})
	check(cards==ref.cards and unique.size()==ref.unique and visited_sections==ref.part_count,"full_mapping")
	check(menu_seen.size()==compiled.size(),"all_groups_shown")
	screen.refresh_page()
	
	for id: String in ref.entries:
		var entry: Dictionary = screen._book.entry(id)
		check(entry.get("node_id")==ref.entries[id],"entry_id",id)
		check(screen.browse_chapter(id,ref.entries[id]) and graph._slots[graph.cursor].data.get("personal_entry",false),"jump",id)
		check(screen._section_id=="main" and absf(graph.slot_rect(graph.cursor).get_center().y-graph.size.y*.5-72.)<1. and Rect2(Vector2.ZERO,graph.size).encloses(graph.slot_rect(graph.cursor)),"entry_anchor",id)
	screen._show_page("asuka","OTA:11_1a")
	screen._quick_jump()
	check(screen._section_id=="main" and graph.cursor.ends_with("/"+ref.entries.asuka),"from_extra")
	screen._open_guide()
	await process_frame
	screen._sheets._ring_buttons[3].pressed.emit()
	check(nav.flow_guide_hero()=="naru","guide_selected")
	check(screen._target_hero.visible and screen._target_hero.texture==Book.art("naru",true) and screen._guide_name.text=="鸣" and screen._guide_arrow.visible,"footer_portrait")
	check(screen._guide_button.get_meta("ui_tone")=="guide" and screen._quick.get_meta("ui_tone")=="choice" and screen._route_buttons.naru.get_meta("ui_tone")=="page","ui_tones")
	screen.browse_chapter("common","OT:s01_02e.sob")
	var chapter: Dictionary = graph._slots[graph.cursor].data
	var options: Array = chapter.get("choice_options",[])
	details["first_options"] = options.size()
	screen._open_directory(false)
	await process_frame
	screen._sheets._filter(Book.chapter_no(chapter))
	check(not screen._sheets._empty.visible,"number_search")
	screen._sheets._filter(chapter.title)
	check(not screen._sheets._empty.visible,"title_search")
	screen.cancel_modal()
	var old_cursor: String = graph.cursor
	graph.zoom_by(-1)
	check(graph._zoom==.64,"zoom_step")
	screen._quick_jump()
	screen._sheets.sheet.get_node("Entry_ai").pressed.emit()
	check(screen._active_page=="ai" and graph._zoom==.64 and nav.flow_guide_hero()=="naru","zoom_and_goal_preserved")
	for i in 30: graph.zoom_by(-1)
	check(graph._zoom==.34,"minimum")
	for i in 30: graph.zoom_by(1)
	check(graph._zoom==2.4,"maximum")
	graph.zoom_by(0)
	check(graph._zoom==.74,"reset")
	screen.browse_chapter("common","OT:s01_02e.sob",true)
	await process_frame
	if options.size()>0 and screen._sheets.mode=="Branch":
		var row: Button
		for b in screen._sheets._list.get_children():
			if b is Button and not b.disabled:
				row=b
				break
		if row != null:
			var menu: String = row.get_meta("menu_id")
			var oid: String = row.get_meta("option_id")
			row.pressed.emit()
			check(screen._sheets.mode=="TrialPrompt","trial_confirmation")
			screen.cancel_modal()
			check(screen._sheets.mode=="Branch" and not nav._route_atlas._overrides.get("common",{}).has(menu),"trial_cancel")
			await process_frame
			for b in screen._sheets._list.get_children():
				if b is Button and b.get_meta("option_id")==oid:
					b.pressed.emit()
					break
			screen._sheets.sheet.get_node("Accept").pressed.emit()
			check(nav._route_atlas._overrides.get("common",{}).get(menu)==oid,"trial_applied")
			check(graph._slots[old_cursor].data.choice_options.any(func(item):return item.trial and not item.visited),"trial_not_history")
			screen.dismiss_choice_popup()
			screen._chapter_action(old_cursor,"choices")
			screen._sheets.sheet.get_node("ResetTrial").pressed.emit()
			check(not nav._route_atlas._overrides.get("common",{}).has(menu),"undo_trial")
		else: check(false,"missing_interactive_choice")
	else: check(false,"closed_branch")
	screen.dismiss_choice_popup()
	await _input_test()
	await _pan_regression()
	check(prior==var_to_bytes(nav.export_history()),"browse_history_unchanged")
	graph.activate("card")
	check(nav.has_confirmation() and dest.is_empty(),"no_jump_before_confirm")
	check(nav._confirm_card.get_node("Manuscript").visible and nav._confirm_card.size==Vector2(720,345) and nav._cancel.has_focus() and nav._cancel.position.x<nav._accept.position.x,"chapter_confirm")
	nav.cancel_confirmation()
	check(not nav.has_confirmation() and prior==var_to_bytes(nav.export_history()),"cancel_clean")
	graph.activate("card")
	nav._confirm_jump()
	check(dest=="OT:s01_02e.sob","exact_launch_ticket",dest)
	nav.finish_restore(false)
	screen.browse_chapter("prelude","OTA:24_4e",true)
	check(screen._section_id=="OTA:24_1a" and screen._sheets.mode=="Branch","bad_end_choice_anchor")
	screen.dismiss_choice_popup()
	screen._toggle_hint()
	check(screen._view.get("story_guide",{}).get("enabled",false),"good_end_hint")
	screen._open_directory(true)
	check(screen._sheets.sheet.size.x==705 and screen._sheets.sheet.size.y<=763 and screen._sheets._scroll.size.y<=538,"extra_directory")
	screen.cancel_modal()
	screen._chapter_action(graph.cursor,"choices")
	check(screen._sheets.mode=="Branch" and screen._sheets.sheet.has_node("GoodHint"),"good_end_hint_branch")
	if screen._sheets.mode=="Branch":
		var highlights := 0
		for button in screen._sheets._list.get_children():
			if button.has_node("Recommendation"):
				var mat: ShaderMaterial = button.get_node("Recommendation").material
				highlights += 1
				check(not mat.get_shader_parameter("gold"),"ota_hint_blue")
		details.ota_highlights=highlights
		screen.dismiss_choice_popup()
	_choice_receipt_test(menus)
	_bookmarks_regression(unique)
	var ratings := 0
	age=true
	nav.age_mode_changed()
	for p: Dictionary in nav.page_catalog():
		var v: Dictionary = nav.project_view(p.id)
		for section: Dictionary in screen._book.section_list(v):
			var visible: Dictionary = screen._book.projection_for(v,section)
			for card: Dictionary in visible.placements:
				if card.get("age_locked",false):
					ratings+=1
					check(card.locked and not card.has("title") and not card.has("node_id") and not card.has("choice_options"),"rating_mask",card.slot_id)
				else:
					check(not ages.chapter_locked(card.get("node_id","")),"rating_unlocked",card.slot_id)
	check(ratings>0,"rating_has_effect")
	details["masked"]=ratings
	age=false
	nav.age_mode_changed()
	nav.close()
	await _save()

