extends Node
## Autoload in the isolated Windows release runner only, never in a product PCK.
var out := OS.get_environment("BACKEND_OUTPUT").replace("\\","/")
var host
var nav
var map
var sheets
var report := {"ok":false,"checks":{},"routes":{},"screens":{}}
var limit := 0
var ended := false
var reopening := OS.get_environment("BACKEND_CASE")=="routes-reopen"

func _enter_tree() -> void:
	if not out.contains("/r40native/release/") or OS.get_user_data_dir().replace("\\","/")!=out.path_join("roaming/Wingless/Candidate-20261212-RC02") or AudioServer.get_driver_name()!="Dummy":
		get_tree().quit(10)
		return
	process_mode=Node.PROCESS_MODE_ALWAYS
	limit = Time.get_ticks_msec()+125000
	get_tree().node_added.connect(func(node:Node)->void:
		if node.scene_file_path=="res://formal/player.tscn":
			host=node)
	_run.call_deferred()

func _process(_delta: float) -> void:
	if not ended and limit>0 and Time.get_ticks_msec()>limit:
		check("timeout",false)
		end()

func save() -> void:
	var file:=FileAccess.open(out.path_join("result.json"),FileAccess.WRITE)
	file.store_string(JSON.stringify(report,"\t"))
	file.close()

func check(key:String,value:bool) -> bool:
	report.checks[key]=value
	save()
	return value

func end() -> void:
	if ended:return
	ended=true
	report.ok=(reopening or report.routes.size()==7) and not report.checks.values().has(false) and not report.screens.values().has(false)
	save()
	get_tree().quit(0)

func settle(seconds:=.25)->void:
	await get_tree().create_timer(seconds).timeout

func snap(key:String)->void:
	await settle()
	await RenderingServer.frame_post_draw
	report.screens[key]=get_window().get_texture().get_image().save_jpg(out.path_join(key+".jpg"),.95)==OK
	save()

func press(button:BaseButton)->void:
	if button==null or not button.is_visible_in_tree() or button.disabled:
		check("missing_"+str(button),false)
		return
	var w:=get_window()
	var pos:=w.get_stretch_transform()*w.global_canvas_transform*button.get_global_rect().get_center()
	var motion:=InputEventMouseMotion.new()
	motion.position=pos
	motion.global_position=pos
	w.push_input(motion)
	await get_tree().process_frame
	for down:bool in [true,false]:
		var event:=InputEventMouseButton.new()
		event.button_index=MOUSE_BUTTON_LEFT
		event.pressed=down
		event.position=pos
		event.global_position=pos
		w.push_input(event)
		await get_tree().process_frame
	await settle(.09)

func wait_kind(requested: Array,duration:=12000)->bool:
	var until:=Time.get_ticks_msec()+duration
	while Time.get_ticks_msec()<until and (host._state.get("kind") not in requested or host._overlay!=null):
		await get_tree().process_frame
	return host._state.get("kind") in requested and host._overlay==null

func return_map()->void:
	if host._overlay!=null:
		host._close_overlay()
	await get_tree().process_frame
	if host._playing:
		host._show_title()
		await settle(.25)
	if host._overlay==null:
		host._open_title_flow("common")
	await settle(.18)

func _run()->void:
	while not is_instance_valid(host) or not host.is_node_ready() or not host._title_data_initialized:
		await get_tree().process_frame
	nav=host._navigation
	map=nav._flow_screen
	sheets=map._sheets
	await settle(.5)
	check("ready",host._available and nav._history.progress_mode=="cleared")
	host._open_title_flow("common")
	await snap("map")
	if not check("title_flow",host._overlay==nav and map.is_open() and map._active_page=="common"):
		end()
		return
	if reopening:
		await _reopen()
		end()
		return
	await press(map._guide_button)
	if not check("wheel",sheets.mode=="Guide"):
		end()
		return
	await press(sheets.sheet.get_node("Hero_asuka"))
	check("locked",nav.guide_state.phase==0 and nav.flow_guide_hero()=="asuka" and sheets.sheet.get_node("Auto").disabled)
	await snap("locked")
	await press(sheets.sheet.get_node("Done"))
	var saved:=str(nav.actual_route_rows())
	map._open_quick()
	await snap("quick")
	await press(sheets.sheet.get_node("Entry_kyo"))
	check("quick",map._active_page=="kyo" and not host._playing and nav.guide_state.phase==0 and nav.flow_guide_hero()=="asuka" and saved==str(nav.actual_route_rows()))
	map._show_page("common","main")
	for sid:String in map._canvas._slot_order:
		var card:Dictionary=map._canvas._slots[sid].data
		if card.get("locked",true) or card.get("choice_options",[]).is_empty():continue
		var found:=false
		for opt:Dictionary in card.choice_options:
			if opt.get("recommended",false):found=true
		if not found:continue
		map._chapter_action(sid,"choices")
		await snap("branch")
		for b:Node in sheets._list.get_children():
			if b is Button and not b.disabled:
				await press(b)
				break
		var undo:Button=sheets.sheet.get_node_or_null("ResetTrial")
		check("trial",is_instance_valid(undo) and saved==str(nav.actual_route_rows()) and not host._playing)
		if is_instance_valid(undo):await press(undo)
		check("undo",not sheets.sheet.has_node("ResetTrial") and saved==str(nav.actual_route_rows()))
		sheets.dismiss()
		break
	check("branch_seen",report.checks.has("undo"))
	map._open_catalog()
	await snap("catalog")
	sheets._search.text=nav._history.chapter_title(nav.guide_state.JOINT)
	sheets._filter(sheets._search.text)
	await settle()
	var joint:Button
	for item:Node in sheets._list.get_children():
		if item.visible and item.get_meta("node_id","")==nav.guide_state.JOINT:
			joint=item
			break
	if not check("search_joint",is_instance_valid(joint)):
		end()
		return
	await press(joint)
	await snap("joint")
	var id:String=map._canvas.located
	if not check("joint_located",map._canvas._slots.has(id) and map._canvas._slots[id].data.get("node_id")==nav.guide_state.JOINT):
		end()
		return
	map._select(map._canvas._slots[id].data)
	await snap("confirm")
	if not check("jump_requires_confirm",nav.has_confirmation() and not host._playing):
		end()
		return
	nav._confirm_jump()
	var ok:=await wait_kind(["line","choice"])
	await snap("reached")
	if not check("joint_enter",ok and nav.guide_state.phase==1 and nav._current_source==nav.guide_state.JOINT):
		end()
		return
	host._open_navigation(true)
	map._open_guide()
	await snap("unlocked")
	check("unlocked_unfolded",not sheets.sheet.get_node("Auto").disabled and map._show_mode=="none")
	await press(sheets.sheet.get_node("GuideOff"))
	check("reset",nav.flow_guide_hero().is_empty() and saved==str(nav.actual_route_rows()) and nav.guide_state.phase==1)
	await snap("free")
	await press(sheets.sheet.get_node("Hero_asuka"))
	await press(sheets.sheet.get_node("Done"))
	host._close_overlay()
	await settle(.3)
	await _finish_joint()
	await return_map()
	await _folds()
	for hero:String in sheets.ORDER:
		await _try_route(hero)
		await return_map()
	await _write_domains()
	end()

func _finish_joint()->void:
	var until:=Time.get_ticks_msec()+26000
	while Time.get_ticks_msec()<until and nav.guide_state.phase==1:
		if host._state.get("kind")=="line" or host._ui.reader.pending_choice():
			for i in 6:
				host._advance()
				if host._state.get("kind")!="line":break
		elif host._state.get("kind")=="choice":
			var opts:Array=host._state.options
			var selected:Dictionary={}
			for i in opts.size():
				if opts[i].get("enabled",true) and not map.h12_option_flags(host._state,i).get("recommended",false):
					selected=opts[i]
					break
			await snap("manual_choice")
			if selected.is_empty():
				for opt:Dictionary in opts:
					if opt.get("enabled",true):
						selected=opt
						break
			if selected.is_empty():break
			report.manual=selected.id
			await host._choose(selected.id)
		elif host._state.get("kind")=="blocked":break
		await get_tree().process_frame
	report.after_joint={"phase":nav.guide_state.phase,"kind":host._state.get("kind"),"node":nav._current_source,"step":host._state.get("step"),"rows":nav.actual_route_rows()}
	check("completed",nav.guide_state.phase==2)
	check("manual",report.has("manual") and report.after_joint.rows.get("OT:s04_05i.sob@native-choice-21940")==report.manual)
	await snap("completed")

func _folds()->void:
	if nav.guide_state.phase!=2:return
	map._show_page("asuka","main")
	check("folded",map._show_mode=="folded" and map._canvas._slots.has("folded-common"))
	await snap("folded")
	map._toggle_middle()
	check("middle",map._show_mode=="middle" and map._canvas._slots.has("folded-common"))
	await snap("middle")
	map._show_page("kyo","main")
	await snap("kyo")
	check("kyo_both",map._canvas._slots.has("kyo/main/OT:s01_14g1.sob") and map._canvas._slots.has("kyo/main/OT:s01_14g2.sob") and map._canvas._slots.has("folded-common"))
	var target:String=nav._route_atlas._views["kyo"].placements[0].node_id
	check("search_hidden",map.browse_chapter("kyo",target) and map._show_mode=="expanded")
	await snap("expanded")
	map._show_page("prelude")
	check("extra_unfolded",map._show_mode=="none")

func _try_route(hero:String)->void:
	if not map.is_open():
		check(hero+"_map",false)
		return
	map._open_guide()
	await press(sheets.sheet.get_node("Hero_"+hero))
	if not check(hero+"_can_auto",nav.flow_guide_hero()==hero and not sheets.sheet.get_node("Auto").disabled):
		sheets.dismiss()
		return
	await press(sheets.sheet.get_node("Auto"))
	if hero=="asuka":await snap("auto")
	await press(sheets.sheet.get_node("Done"))
	var r:Dictionary=sheets.last_result.duplicate(true)
	report.routes[hero]=r
	var expected:String=nav._route_atlas._entry_nodes[hero]
	if not check(hero+"_restore",r.get("ok",false) and r.get("node_id")==expected):
		await snap(hero+"_error")
		sheets.dismiss()
		return
	var matched:=true
	for id:String in r.choices:
		if nav._choice_proof.scoped_selected_row(id,str(host._state.get("epoch","")))!=r.choices[id]:
			matched=false
	check(hero+"_choices",matched and not r.choices.is_empty())
	var live:=await wait_kind(["line","choice"],10000)
	r["actual"]=host._node_id(host._reference(host._state))
	r["kind"]=host._state.get("kind")
	r["epoch"]=host._state.get("epoch")
	check(hero+"_entry",live and host._playing and r.actual==expected)
	check(hero+"_stopped",not sheets._auto and not sheets.visible and not host._applying_route)
	await snap("route_"+hero)

func _switch_domain(target:String)->bool:
	if not map.is_open():
		check(target+"_map_open",false)
		return false
	await press(map._domain)
	if not check(target+"_prompt",sheets.mode=="Progress"):return false
	await press(sheets.sheet.get_node("Accept"))
	var until:=Time.get_ticks_msec()+15000
	while Time.get_ticks_msec()<until and (nav._history.progress_mode!=target or not map.is_open() or host._progress_modes.busy):
		await get_tree().process_frame
	await settle(.25)
	return check(target+"_switched",map.is_open() and nav.guide_state.domain==target and nav._history.progress_mode==target and not host._progress_modes.busy)

func _write_domains()->void:
	if not await _switch_domain("personal"):return
	check("personal_unreached",nav.guide_state.phase==0 and nav.flow_guide_hero().is_empty() and nav.guide_state.folds.is_empty())
	map._open_guide()
	await press(sheets.sheet.get_node("Hero_kyo"))
	await snap("personal_kyo")
	check("personal_locked",nav.flow_guide_hero()=="kyo" and sheets.sheet.get_node("Auto").disabled)
	await press(sheets.sheet.get_node("Done"))
	if not await _switch_domain("cleared"):return
	await _check_cleared("switchback")

func _check_cleared(prefix:String)->void:
	check(prefix+"_target",nav.guide_state.phase==2 and nav.flow_guide_hero()=="misaki")
	check(prefix+"_folds",nav.guide_state.display_mode("asuka","main")=="middle" and nav.guide_state.display_mode("kyo","main")=="expanded" and nav.guide_state.display_mode("naru","main")=="folded" and nav.guide_state.display_mode("prelude","main")=="none")
	map._show_page("asuka","main")
	check(prefix+"_live_map",map._show_mode=="middle")
	await snap(prefix+"_asuka")
	report[prefix]={"phase":nav.guide_state.phase,"hero":nav.flow_guide_hero(),"folds":nav.guide_state.folds.duplicate(),"domain":nav.guide_state.domain,"rev":nav.guide_state._rev}

func _reopen()->void:
	await _check_cleared("reopened")
	if not await _switch_domain("personal"):return
	check("reopened_personal",nav.guide_state.phase==0 and nav.flow_guide_hero()=="kyo" and nav.guide_state.folds.is_empty() and map._show_mode=="none")
	report.personal={"phase":nav.guide_state.phase,"hero":nav.flow_guide_hero(),"folds":nav.guide_state.folds.duplicate(),"domain":nav.guide_state.domain,"rev":nav.guide_state._rev}
	await snap("reopened_personal")
	if not await _switch_domain("cleared"):return
	await _check_cleared("reopened_switchback")
	await _contrary()

func _contrary()->void:
	map._show_page("common","main")
	map._open_guide()
	await press(sheets.sheet.get_node("Hero_asuka"))
	await press(sheets.sheet.get_node("Hint"))
	await press(sheets.sheet.get_node("Done"))
	var result:Dictionary=await host.chapter_requested("OT:s01_03b.sob")
	if not check("manual_restore",result.get("ok",false)):return
	host._close_overlay()
	var until:=Time.get_ticks_msec()+42000
	while Time.get_ticks_msec()<until:
		if host._state.get("kind")=="line" or host._ui.reader.pending_choice():
			for i in 6:
				host._advance()
				if host._state.get("kind")!="line":break
		elif host._state.get("kind")=="choice":
			var opts:Array=host._state.options
			var selected:Dictionary={}
			var marked:Dictionary={}
			for i in opts.size():
				if not opts[i].get("enabled",true):continue
				if map.h12_option_flags(host._state,i).get("recommended",false):
					marked=opts[i]
				else:
					selected=opts[i]
			await snap("contrary")
			if not check("hint_distinguishes",not selected.is_empty() and not marked.is_empty()):return
			var step:String=host._state.step
			var menu:String=host._node_id(host._reference(host._state))+"@"+step
			await host._choose(selected.id)
			await settle(.3)
			report.hint={"menu":menu,"blue":marked.id,"manual":selected.id,"accepted":nav._choice_proof.selected_row(menu)}
			check("manual_nonrecommended",report.hint.manual==report.hint.accepted and report.hint.manual!=report.hint.blue)
			await snap("contrary_chosen")
			if report.checks.manual_nonrecommended:
				await _replace_live_choice(menu,marked.id)
			return
		elif host._state.get("kind")=="blocked":break
		await get_tree().process_frame
	check("manual_choice_reached",false)

func _replace_live_choice(menu:String,correct:String)->void:
	var stable := false
	var until := Time.get_ticks_msec()+17000
	while Time.get_ticks_msec()<until:
		await get_tree().process_frame
		if host._h12_chapter.visible:
			for down:bool in [true,false]:
				var event:=InputEventKey.new()
				event.keycode=KEY_SPACE
				event.physical_keycode=KEY_SPACE
				event.pressed=down
				get_window().push_input(event)
				await get_tree().process_frame
			continue
		var player_state:Dictionary=host._state
		if player_state.get("kind")!="line" or player_state.get("scene")!="s01_03c2.sob" or host._overlay!=null:
			continue
		var mark:Dictionary=host._session.snapshot()
		if mark.is_empty() or not mark.has("visit_id") or player_state.get("visit_id")!=mark.visit_id or mark.get("epoch")!=nav._history.epoch:
			continue
		var reference:Dictionary=mark.reference
		var current:Dictionary=host._session.current()
		if current.get("visit_id")!=mark.visit_id or current.get("kind")!="line":continue
		if ["source","scene","step"].all(func(key:String)->bool: return reference.get(key)==player_state.get(key) and reference.get(key)==current.get(key)):
			stable=true
			break
	if not stable:
		var state:Dictionary=host._state
		var mark:Dictionary=host._session.snapshot()
		report.stabilize={"kind":state.get("kind"),"state":host._reference(state),"session":mark.get("reference"),"visit":mark.get("visit_id"),"display_visit":state.get("visit_id"),"epoch":mark.get("epoch")==nav._history.epoch}
	if not check("manual_continued",stable):return
	host._open_navigation(true)
	if not check("live_map",map.is_open() and host._playing and nav.flow_guide_hero()=="asuka"):return
	await _rollback_cases(menu)
	var progress:Dictionary=host._session.profile().duplicate(true)
	var visits:Dictionary=nav._history._visits.duplicate(false)
	map._open_guide()
	if not check("live_can_auto",not sheets.sheet.get_node("Auto").disabled):return
	await press(sheets.sheet.get_node("Auto"))
	await press(sheets.sheet.get_node("Done"))
	var receipt:Dictionary=sheets.last_result.duplicate(true)
	report.recalculated=receipt
	if not check("live_receipt",receipt.get("ok",false)):return
	check("live_real_conflict",receipt.choices.get(menu)==correct and nav._choice_proof.selected_row(menu)==correct)
	check("live_previous_kept",nav._choice_proof.was_chosen(menu,report.hint.manual))
	check("live_no_awards",host._session.profile()==progress)
	var unearned:Array=[]
	for node:String in nav._history._visits:
		if not visits.has(node) and node!=receipt.node_id:unearned.append(node)
	report.added=unearned
	check("live_no_fake_visits",unearned.is_empty())
	check("live_asuka_entry",host._node_id(host._reference(host._state))=="OT:s01_14j1.sob" and not sheets._auto and not host._applying_route)
	await snap("recalculated")

# Deliberately corrupt private copies after authorization. Exercise the original
# restore and stage-install paths without any production test flag or hook.
func _rollback_cases(menu:String)->void:
	var prepared:Dictionary=host._session.prepare_guide_route(nav._route_atlas,nav._guide,"asuka",nav.actual_route_rows())
	if not check("rollback_prepared",prepared.get("ok",false)):return
	var active:Dictionary=nav.guide_rollback_prefix(host._session.snapshot())
	check("live_scope_before",active.has(menu) and active[menu]==report.hint.manual and active.size()<nav.actual_route_rows().size())
	var witness:=""
	for hero:String in sheets.ORDER:
		var marks:Dictionary=nav._guide.recommend(hero,active,nav._current_source,host._flow_guide_flags(),active)
		if not marks.is_empty():
			witness=hero
			break
	check("witness",not witness.is_empty())
	if not witness.is_empty() and witness!=nav.flow_guide_hero():
		nav.set_flow_guide_hero(witness)
	report.rollback={}
	for cause:String in ["runtime","stage"]:
		var bad:Dictionary=prepared.row.bookmark.duplicate(true)
		if cause=="runtime":
			bad.runtime.schema="invalid-in-isolated-probe"
		else:
			bad.presentation["otr_20a_live_v1"]={"checkpoint":{}}
		var before:Dictionary=_location()
		host._applying_route=true
		var accepted:bool=host._restore_bookmark(bad,true,Callable(),{},{},true,false,"",true)
		host._applying_route=false
		var after:Dictionary=_location()
		var old_epoch:String=before.epoch
		var rebased:String=after.epoch
		before.erase("epoch")
		after.erase("epoch")
		check(cause+"_refused",not accepted and old_epoch!=rebased and rebased==nav._history.epoch)
		check(cause+"_prefix",after.prefix==active and before.prefix==active and before.hints==after.hints and not before.hints.is_empty())
		check(cause+"_onscreen",before==after and nav.visible and host._overlay==nav)
		report.rollback[cause]={"before":before,"after":after,"fresh_epoch":old_epoch!=rebased,"hint_target":witness}
		save()
		await snap("rollback_"+cause)
	if nav.flow_guide_hero()!="asuka":
		nav.set_flow_guide_hero("asuka")

func _location()->Dictionary:
	var bookmark:Dictionary=host._session.snapshot()
	var prefix:Dictionary=nav.guide_rollback_prefix(bookmark)
	var stage:Dictionary=host._presentation.snapshot().get("stage",{})
	return {"epoch":bookmark.get("epoch",""),"prefix":prefix,"hints":nav._flow_guide_recommendations(nav.flow_guide_hero(),true).duplicate(true),
		"source":nav._current_source,"kind":host._state.get("kind",""),"visit":bookmark.get("visit_id"),"step":host._state.get("step",""),
		"cursor":nav.reached_choices.cursor(),"page":host._ui.reader.pages.cursor(),"body":host._message.text.sha256_text(),
		"image":JSON.stringify(stage.get("background",{}).get("asset",{})).sha256_text(),"profile":JSON.stringify(host._session.profile()).sha256_text(),
		"evidence":nav.actual_route_rows()}
