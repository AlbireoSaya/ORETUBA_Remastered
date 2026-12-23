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
	var path=preload("res://formal/data_paths.gd").root().path_join("stage-program.candidate.json")
	var program=JSON.parse_string(FileAccess.get_file_as_string(path))
	var sample={}
	var passed=[0,0]
	for scene in program.scenes:
		for row in scene.rows:
			if scene.scene=="M01_02" and int(row.site.offset) in [2386,2452,2510,40412,40751,40861]:
				sample[int(row.site.offset)]=row
			if row.kind=="EyeCatch":
				p._story_hud_primed=true
				p._state=stage_event(row,scene.scene)
				var mode=int(row.fields_first_occurrence.Image[0])
				if p._story_hud_context()==(mode==0):
					passed[mode]+=1
	check(passed==[57,11],"all OTV EyeCatch mode 0/1 "+str(passed))
	check(sample[2452].kind=="TimeWait" and sample[2452].fields_first_occurrence.Time==60,"actual OTV wait")
	for bypass in ["Ctrl","快进"]:
		var m1={"kind":"line","source":"OTV","scene":"M01_01","step":"line-59"}
		set_event(p,m1)
		p._h12_chapter.next_id="OTV:M01_02"
		if bypass=="Ctrl":p._force_skip_keys["ctrl"]=true
		else:ui.local_read_mode="快进"
		var first=stage_event(sample[2386],"M01_02")
		check(j.is_visible_in_tree() and not p._h12_chapter.hold(first,false),"OTV bypass "+bypass)
		for k in [2386,2452,2510]:
			set_event(p,stage_event(sample[k],"M01_02"))
			var hidden:bool=not j.is_visible_in_tree()
			for i in (60 if k==2452 else 2):
				p._sync_choice_jump_controls()
				hidden=hidden and not j.is_visible_in_tree() and not p._story_hud_primed
			check(hidden,"OTV chapter "+bypass+" "+str(k))
		p._force_skip_keys.clear()
		ui.local_read_mode=""
		var m2={"kind":"line","source":"OTV","scene":"M01_02","step":"line-2"}
		set_event(p,m2)
		check(j.is_visible_in_tree() and j.get_node("QuickMenu").get_mouse_filter_with_override()!=Control.MOUSE_FILTER_IGNORE,"OTV readable restored "+bypass)
		for k in [40412,40751,40861]:
			set_event(p,stage_event(sample[k],"M01_02"))
			await process_frame
			check(j.is_visible_in_tree() and j.get_node("ToolStrip").is_visible_in_tree() and j.get_node("Chapter").is_visible_in_tree() and j.get_node("QuickMenu").get_mouse_filter_with_override()==Control.MOUSE_FILTER_IGNORE,"OTV split "+bypass+" "+str(k))
	set_event(p,line)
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
	var prompt=p.get_node("Story/Choice/Prompt")
	for turn in 2:
		for page in [0,1,0]:
			menu.page=page
			menu.slots=slots if page==0 else slots.slice(0,2)
			p._state=menu
			p._show_replay_gallery(menu)
			await process_frame
			await process_frame
			var r=prompt.get_global_rect()
			check(r.size==Vector2(188,46) and p._choice.get_global_rect().encloses(r) and r.end.x==942 and prompt.text=="%02d  /  02"%(page+1),"skip to replay "+str(turn)+"/"+str(page)+" "+str(r))
		p._state={"kind":"action","source":"OT","scene":"s01_01a.sob","action":skip}
		p._show_chapter_skip("fake",skip)
		await process_frame
		check(prompt.size==Vector2(606,60) and p._choice.get_global_rect().encloses(prompt.get_global_rect()),"skip reset "+str(turn))
	p._set_choice_layout(true)
	check(not p._choice.has_node("StoryPaper") and p._choice.get_rect()==Rect2(0,88,1280,541),"standalone restored")
	p._playing=false
	print("D4 done ",fail)
	quit(1 if fail else 0)


func stage_event(row:Dictionary,scene:String)->Dictionary:
	return {"kind":"action","source":"OTV","scene":scene,"step":row.id,"action":{"id":row.id,"kind":"action","command":"otv.stage_pilot","args":{"row":row},"wait":"complete","verified_otv_stage_pilot":true}}

func set_event(p,state:Dictionary)->void:
	p._state=state
	p._toolbar_input.synchronize(state,{},true)
	p._toolbar.visible=p._story_toolbar_available()
	p._dialogue.visible=state.kind=="line"
	p.state_changed.emit(state)
