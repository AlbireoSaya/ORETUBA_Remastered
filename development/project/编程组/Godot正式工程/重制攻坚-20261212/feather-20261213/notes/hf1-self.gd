extends SceneTree
const Notes = preload("res://formal/ui/h12_notes.gd")
const H = preload("res://formal/ui/h12.gd")
var fail := 0
func _initialize() -> void:
	run.call_deferred()

func check(value: bool, test: String) -> void:
	if not value: fail += 1
	print("D4 ", "PASS " if value else "FAIL ",test)

func run() -> void:
	var p = load("res://formal/player.tscn").instantiate()
	root.add_child(p)
	await p.ready_to_play
	check(p._available,"available")
	await process_frame
	p._playing=true
	p._title.hide()
	p._story.show()
	p._current_product="main"
	var j=p.get_node("Story/ChoiceJumps")
	var ui=p._ui
	ui.values["dialogue_notes"]=true
	ui.values["reduce_motion"]=true
	ui.reader.apply()
	var line={"kind":"line","source":"OT","scene":"s01_01a.sob","step":"line-17"}
	p._state=line
	p._toolbar_input.synchronize(line,{},true)
	p._toolbar.show()
	p._dialogue.show()
	p.state_changed.emit(line)
	await create_timer(.22).timeout
	check(not p._story.has_node("ReadingNote") and not p.has_node("SystemSheet") and ui.actions._hint==Notes.NOTES[Notes.BOKU] and ui.actions._buttons[11].is_visible_in_tree(),"manual note only")
	ui.actions._buttons[11].pressed.emit()
	await process_frame
	var sheet=p.get_node_or_null("SystemSheet")
	check(sheet!=null and sheet.is_visible_in_tree() and sheet.card.get_node("Body").text==Notes.NOTES[Notes.BOKU],"manual opens")
	if sheet: sheet.dismiss()
	await process_frame
	check(not p.has_node("SystemSheet"),"manual closes")
	ui.values["dialogue_notes"]=false
	ui.reader.apply()
	check(not ui.actions._buttons[11].visible and ui.actions._hint=="","manual settings off")
	ui.values["dialogue_notes"]=true
	ui.reader.apply()
	check(j.is_visible_in_tree() and j.get_node("Chapter").is_visible_in_tree() and j.get_node("ToolStrip").is_visible_in_tree() and j.get_node("ToolStrip") is ColorRect,"HF1 line hud")
	ui.reader.pages.begin("这是分页自测。".repeat(65))
	ui.reader.advance_page()
	check(j.is_visible_in_tree() and not p._story.has_node("ReadingNote"),"page")
	var action={"kind":"action","source":"OT","scene":"s01_01a.sob","action":{"command":"ot.stage_approx"}}
	p._state=action
	p._toolbar_input.synchronize(action,{},true)
	p._toolbar.hide()
	p._dialogue.hide()
	p.state_changed.emit(action)
	var steady:=true
	for i in 18:
		await process_frame
		steady=steady and j.is_visible_in_tree() and j.get_node("Chapter").is_visible_in_tree() and j.get_node("ToolStrip").is_visible_in_tree()
	check(steady and j.get_node("QuickMenu").get_mouse_filter_with_override()==Control.MOUSE_FILTER_IGNORE and j.get_node("QuickMenu").get_focus_mode_with_override()==Control.FOCUS_NONE,"action hud stable locked")
	line=line.merged({"step":"line-18"},true)
	p._state=line
	p._toolbar_input.synchronize(line,{},true)
	p._toolbar.show()
	p._dialogue.show()
	p.state_changed.emit(line)
	check(j.is_visible_in_tree() and j.get_node("QuickMenu").get_mouse_filter_with_override()!=Control.MOUSE_FILTER_IGNORE and ui.actions._hint=="","menu mouse restored")
	p._hide_story_dialogue()
	check(not j.visible,"active hide")
	p._restore_story_dialogue()
	check(j.visible,"active restore")
	p._state=action
	p._state.action.command="ot.native_eyecatch"
	p._toolbar.hide()
	p.state_changed.emit(p._state)
	check(not j.visible,"eyecatch")
	p._state.action.command="ot.stage_approx"
	p.state_changed.emit(p._state)
	check(not j.visible,"before first readable")
	p._show_title(false,false)
	check(not p._story.is_visible_in_tree(),"title")
	p._playing=true
	p._title.hide()
	p._story.show()
	p._choice.show()
	var slots=[]
	for i in range(12):
		slots.append({"index":i,"page":0,"label":"S01_02F2","unlocked":false,"enabled":false,"H699_action":19+i})
	var menu={"kind":"gallery","slots":slots,"page":0,"token":"TEST"}
	p._state=menu
	p._show_replay_gallery(menu)
	await process_frame
	await process_frame
	var rows=p._choice_rows
	print("D4 gallery ",p._choice.get_rect()," ",p._choice_scroll.get_rect()," ",rows.get_minimum_size()," ",rows.get_child(13).get_global_rect())
	check(rows.get_child_count()==14 and rows.get_child(0).disabled and "未解锁" in rows.get_child(0).text and not "S01" in rows.get_child(0).text and rows.get_child(13).get_global_rect().end.y<=960.,"gallery locks and geometry")
	slots[0].unlocked=true
	slots[0].enabled=true
	slots[1].unlocked=true
	p._show_replay_gallery(menu)
	await process_frame
	check(not rows.get_child(0).disabled and not "S01" in rows.get_child(0).text and rows.get_child(1).disabled and "暂不可播放" in rows.get_child(1).text,"admitted and held")
	menu.page=1
	menu.slots=slots.slice(0,2)
	p._show_replay_gallery(menu)
	await process_frame
	await process_frame
	check(rows.get_child_count()==4 and rows.get_child(2).text=="上一页" and p._choice.size.y<400,"page two")
	var skip={"command":"ot.chapter01_scskip","args":{"chapter_pc":368}}
	p._state={"kind":"action","source":"OT","scene":"s01_01a.sob","action":skip}
	p._show_chapter_skip("fake",skip)
	await process_frame
	await process_frame
	check(rows.get_child_count()==2 and rows.get_child(1).has_focus() and p._choice.visible and p._choice.get_node("StoryPaper").visible and p._choice_scroll.get_global_rect().end.y<960,"skip paper and default")
	p._set_choice_layout(true)
	check(not p._choice.has_node("StoryPaper") and p._choice.get_rect()==Rect2(0,88,1280,541),"standalone restored")
	p._playing=false
	print("D4 done ",fail)
	quit(1 if fail else 0)

