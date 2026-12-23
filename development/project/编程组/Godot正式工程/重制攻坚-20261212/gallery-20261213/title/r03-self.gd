extends SceneTree
const Notes = preload("res://formal/ui/h12_notes.gd")
var fail := 0

func _initialize()->void:
	run.call_deferred()

func check(ok:bool,what:String)->void:
	if not ok:fail+=1
	print("E5 ", "PASS " if ok else "FAIL ",what)

func geometry(title,where:String)->void:
	var card=title.get_node("Card")
	var products=card.get_node("Products")
	var paper=card.get_node("Paper").get_global_rect()
	var back=card.get_node("Actions/Back").get_global_rect()
	var keys=[]
	var good=paper.encloses(back)
	var last=0.
	for b in products.get_children():
		keys.append(b.get_meta("product_id",""))
		good=good and paper.encloses(b.get_global_rect()) and b.get_global_rect().position.y>=last
		last=b.get_global_rect().end.y
	print("E5 bounds ",where," paper ",paper," back ",back," end ",last," ids ",keys)
	check(good and keys==["main","prelude-intake"] and back.position.y-last>=16 and back.position.y-last<36 and not title.has_product("replay"),where+" no dead row")
	check(products.get_child(0).has_focus(),where+" first focus")

func run()->void:
	if DisplayServer.get_name()!="headless" or not ProjectSettings.globalize_path("user://").replace(String.chr(92),"/").contains("/翼重制攻坚-20261212/E5/title/light/"):
		quit(6)
		return
	var p=load("res://formal/player.tscn").instantiate()
	root.add_child(p)
	current_scene=p
	var t=p._title
	var initial=t.read_early_products()
	t.show_products()
	await process_frame
	await process_frame
	geometry(t,"early")
	var legacy=initial.duplicate()
	legacy.append({"id":"replay","label":"old"})
	t.set_products(legacy,false)
	check(not t.has_product("replay"),"filter stale entry")
	p._title_product_requested("main")
	var revision=p._startup_intent
	p._title_product_requested("replay")
	check(not p._title_data_initialized and p._pending_title_product=="main" and p._startup_intent==revision,"queued main not overwritten")
	p._cancel_pending_title_product()
	if not p._title_data_initialized:await p.ready_to_play
	await process_frame
	await process_frame
	check(p._available and not p._playing and p._pending_title_product.is_empty(),"stale startup")
	t.show_products()
	await process_frame
	await process_frame
	geometry(t,"ready")
	t.product_selected.emit("replay")
	check(not p._playing and p._overlay==null,"stale product signal")
	t.get_node("Card/Actions/Back").pressed.emit()
	await process_frame
	check(t.get_node("Artwork").is_visible_in_tree() and t.get_node("Artwork/Menu/Button1").has_focus(),"back")
	var gallery=p._ui.gallery
	t.get_node("Artwork/Menu/Button5").pressed.emit()
	await process_frame
	check(p._overlay==gallery and gallery.is_visible_in_tree(),"gallery")
	p._close_overlay()
	p._all_ages=true
	check(p.age_recall_locked("recall:OT:s03_24.sob") and p.age_recall_locked("unknown"),"safe allowlist")
	p._all_ages=false
	p._session.set_age_rating(p._age_rating,false)
	p._playing=true
	p._title.hide()
	p._story.show()
	p._current_product="main"
	var skip={"command":"ot.chapter01_scskip","args":{"chapter_pc":368}}
	p._state={"kind":"action","source":"OT","scene":"s01_01a.sob","action":skip}
	p._show_chapter_skip("fake",skip)
	await process_frame
	await process_frame
	var rows=p._choice_rows
	check(rows.get_child_count()==2 and rows.get_child(1).has_focus() and p._choice.is_visible_in_tree() and p._choice.get_node("StoryPaper").visible and p._choice.get_global_rect().encloses(p._choice.get_node("Prompt").get_global_rect()),"read skip and default")
	p._set_choice_layout(true)
	check(not p._choice.has_node("StoryPaper") and p._choice.get_rect()==Rect2(0,88,1280,541),"normal choice restored")
	p._choice.hide()
	p._chapter_skip_menu={}
	p._present({"kind":"gallery","scene":"gallery.sob","token":"stale"})
	check(p._playing and p._state.kind=="action" and not p._choice.visible,"ignore unrelated old receipt")
	var receipt=p._session.open_ot_replay_gallery(0,7,true)
	check(receipt.get("kind")=="gallery" and receipt.get("slots",[]).size()==12,"real OT menu API")
	p._age_screen.show()
	p._age_carry={"test":true}
	for token in ["","old",null]:
		p._present(receipt.merged({"token":token},true))
	check(p._age_screen.visible and p._age_carry=={"test":true} and p._playing,"mismatch preserves age gate")
	p._age_screen.retire()
	p._age_carry={}
	p._present(receipt)
	await process_frame
	check(not p._playing and p._overlay==gallery and gallery.is_visible_in_tree() and gallery._tab=="recall" and not p._session.replay_projection_active() and not p._choice.is_visible_in_tree(),"legacy OT receipt exits to recall")
	p._close_overlay()
	check(not p.has_method("_show_replay_gallery") and not p.has_method("_start_replay_gallery"),"old UI removed")
	await notes(p)
	await stale(p,receipt)
	print("E5 done ",fail)
	quit(1 if fail else 0)

func notes(p)->void:
	p._playing=true
	p._title.hide()
	p._story.show()
	p._current_product="main"
	var n=p.get_node("Story/ReadingNote")
	var body:Label=n.get_node("Body")
	var j=p.get_node("Story/ChoiceJumps")
	var ui=p._ui
	ui.values["dialogue_notes"]=true
	ui.values["reduce_motion"]=false
	ui.reader.apply()
	await create_timer(.55).timeout
	var line={"kind":"line","source":"OT","scene":"s01_01a.sob","step":"line-17"}
	p._state=line.merged({"step":"line-16"},true)
	p._dialogue.show()
	p._toolbar.show()
	p.state_changed.emit(p._state)
	await create_timer(.48).timeout
	p._state=line
	p._toolbar_input.synchronize(line,{},true)
	p._toolbar.show()
	p._dialogue.show()
	p.state_changed.emit(line)
	var t:int=n.shown_at
	print("E5 first ",Time.get_ticks_msec()," start ",t," shown ",n.visible," count ",body.text.length())
	await create_timer(.24).timeout
	print("E5 later ",Time.get_ticks_msec()," start ",n.shown_at," shown ",n.visible," count ",body.text.length())
	check(n.is_visible_in_tree() and body.text==Notes.NOTES[Notes.BOKU] and n.modulate.a==1.,"real boku")
	print("E5 geom ",n.position," ",n.size," ",body.size," ",body.get_line_count())
	check(j.is_visible_in_tree() and j.get_node("Chapter").is_visible_in_tree() and j.get_node("ToolStrip").is_visible_in_tree(),"line hud")
	check(n.mouse_filter==Control.MOUSE_FILTER_IGNORE and body.get_mouse_filter_with_override()==Control.MOUSE_FILTER_IGNORE and body.get_focus_mode_with_override()==Control.FOCUS_NONE,"note passes input")
	ui.reader.apply()
	p._message.visible_characters=1
	p.state_changed.emit(line)
	check(n.shown_at==t,"apply and repeat")
	p._message.visible_characters=-1
	ui.actions._buttons[11].pressed.emit()
	await process_frame
	var sheet=p.get_node_or_null("SystemSheet")
	check(sheet!=null and sheet.is_visible_in_tree() and sheet.card.get_node("Body").text==Notes.NOTES[Notes.BOKU],"manual opens original")
	if sheet:sheet.dismiss()
	await process_frame
	await process_frame
	check(not p.has_node("SystemSheet") and t==n.shown_at,"manual does not restart")
	ui.reader.pages.begin("这是分页自测。".repeat(65))
	ui.reader.advance_page()
	check(n.shown_at==t and n.visible,"page")
	var action={"kind":"action","source":"OT","scene":"s01_01a.sob","action":{"command":"ot.stage_approx"}}
	p._state=action
	p._toolbar_input.synchronize(action,{},true)
	p._toolbar.hide()
	p._dialogue.hide()
	p.state_changed.emit(action)
	await process_frame
	check(n.shown_at==t and n.is_visible_in_tree(),"action")
	check(j.is_visible_in_tree() and j.get_node("QuickMenu").get_mouse_filter_with_override()==Control.MOUSE_FILTER_IGNORE and j.get_node("QuickMenu").get_focus_mode_with_override()==Control.FOCUS_NONE,"action hud stable locked")
	line=line.merged({"step":"line-18"},true)
	p._state=line
	p._toolbar_input.synchronize(line,{},true)
	p._toolbar.show()
	p._dialogue.show()
	p.state_changed.emit(line)
	check(n.shown_at==t and n.is_visible_in_tree() and ui.actions._hint=="","next line")
	check(j.is_visible_in_tree() and j.get_node("QuickMenu").get_mouse_filter_with_override()!=Control.MOUSE_FILTER_IGNORE,"menu mouse restored")
	var q=n.get_node("Question")
	var point=q.get_global_transform_with_canvas()*(q.size*.5)
	var snap=p._state.duplicate(true)
	tap(point)
	await process_frame
	var detail=p.get_node_or_null("SystemSheet")
	var boku:=false
	if detail!=null:
		for label in detail.card.get_children():
			if label is Label and label.text=="boku":boku=true
	check(detail!=null and detail.card.get_node("Body").text==Notes.NOTES[Notes.BOKU] and boku and snap==p._state and ui.actions._hint=="","old question opens original and preserves line")
	if detail:detail.dismiss()
	await process_frame
	await process_frame
	check(n.shown_at==t and n.visible,"question preserves timer")
	p._hide_story_dialogue()
	check(not n.visible and not j.visible,"active hide")
	p._restore_story_dialogue()
	check(n.shown_at==t and n.visible and j.visible,"active restore")
	await create_timer(.22).timeout
	line=line.merged({"annotation":"两字"},true)
	p._state=line
	p.state_changed.emit(line)
	var second:int=n.shown_at
	check(second>t and body.text=="两字" and n.modulate.a>.95,"replace in place")
	print("E5 short ",n.size)
	while Time.get_ticks_msec()-second<2800:await process_frame
	check(n.visible and n.modulate.a>0 and n.modulate.a<1.,"independent fade")
	while Time.get_ticks_msec()-second<3100:await process_frame
	check(not n.visible and n.shown_at==-1,"deadline")
	p.state_changed.emit(line)
	check(not n.visible and not n.is_processing(),"expired repeat stays hidden")
	var new_line=line.merged({"step":"line-20","line":{"annotation":"另一条注释"}},true)
	p._state=new_line
	p.state_changed.emit(new_line)
	check(body.text=="另一条注释" and p._story.get_node("ReadingNote")==n,"new nested annotation shares node")
	ui.values["dialogue_notes"]=false
	ui.reader.apply()
	check(not n.visible and not ui.actions._buttons[11].visible and ui.actions._hint=="","disable notes")
	ui.values["dialogue_notes"]=true
	ui.values["reduce_motion"]=true
	ui.reader.apply()
	p.state_changed.emit(new_line)
	check(n.is_visible_in_tree() and n.modulate.a==1. and ui.actions._buttons[11].visible,"reduced motion")
	p._take_cinema_input("test")
	check(not n.visible and n.shown_at==-1,"movie clears")
	p._cinema_token=null
	p.state_changed.emit(new_line)
	p._state={"kind":"line","source":"OT","scene":"s01_04o.sob","step":"line-9"}
	p.state_changed.emit(p._state)
	check(not n.visible,"scene changes")
	p._state=new_line
	p.state_changed.emit(new_line)
	p._show_title(true,false)
	check(not n.visible and n.shown_at==-1 and not p._story.is_visible_in_tree(),"title clears")

func tap(point:Vector2)->void:
	var motion=InputEventMouseMotion.new()
	motion.position=point
	motion.global_position=point
	root.push_input(motion,true)
	for pressed in [true,false]:
		var mouse=InputEventMouseButton.new()
		mouse.position=point
		mouse.global_position=point
		mouse.button_index=MOUSE_BUTTON_LEFT
		mouse.pressed=pressed
		root.push_input(mouse,true)

func stale(p,receipt:Dictionary)->void:
	p.request_age_mode(false)
	p.request_progress_mode("cleared")
	var limit=Time.get_ticks_msec()+32000
	while p._progress_modes.busy and Time.get_ticks_msec()<limit:await process_frame
	await process_frame
	check(p.Storage.active_mode()=="cleared" and p._ensure_full_presentation(),"isolated cleared")
	var g=p._ui.gallery
	p._open_overlay(g)
	g._tab_click("recall")
	await process_frame
	var id="recall:OT:s03_24.sob"
	var before=p._session.profile().duplicate(true)
	Engine.time_scale=10
	p._start_gallery_recall(id)
	limit=Time.get_ticks_msec()+82000
	var seen:=false
	var lines:=0
	while p._playing and Time.get_ticks_msec()<limit:
		if p._state.kind=="line":
			lines+=1
			if not seen:
				var prior=p._state.duplicate(true)
				var source=p._session.current()
				p._present(receipt)
				seen=p._gallery_recall.active() and p._playing and p._state==prior and p._session.current()==source and p._overlay==null
				check(seen,"active OT rejects actual older receipt")
			p._advance()
		elif p._state.kind not in ["action"]:
			print("E5 unexpected ",p._state.kind)
			break
		await process_frame
	Engine.time_scale=1.
	print("E5 native replay cycles ",lines)
	check(seen and not p._playing and not p._gallery_recall.active() and p._overlay==g and g._tab=="recall" and p._session.profile()==before,"actual OT normal return")
	if p._playing:p._finish_gallery_recall()
	p._close_overlay()
