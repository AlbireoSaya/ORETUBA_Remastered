extends Node
var out = OS.get_environment("E5_OUT").replace("\\","/").simplify_path()
var old = OS.get_environment("E5_REV")=="hf2"
var mode = OS.get_environment("E5_MODE")
var events
var checks = {}
var facts = {}
var p
var title
var gallery
const NEW_CARD = "recall:OT:s03_24.sob"
const ORIGINAL = "recall:OT:s04_03b.sob"
var frames = []
var last = ""
var end_run = false

func mark(tag, data={}):
	data.merge({"event":tag,"ms":Time.get_ticks_msec(),"frame":Engine.get_process_frames()})
	events.store_line(JSON.stringify(data))
	events.flush()

func check(tag,test):
	checks[tag]=test
	if not test: mark("FAIL",{"name":tag})

func _enter_tree():
	var user=OS.get_user_data_dir().replace("\\","/").simplify_path()
	if "/E5/tests/" not in out or user!=out.path_join("roaming/Wingless/Candidate-20261212-RC02") or DisplayServer.get_name()!="Windows" or not OS.has_feature("template_release"):
		get_tree().quit(9)
		return
	events=FileAccess.open(out.path_join("events.jsonl"),FileAccess.WRITE)
	mark("boot",{"user":user})
	get_tree().node_added.connect(added)
	RenderingServer.frame_post_draw.connect(drawn)
	run.call_deferred()

func added(n):
	if n.scene_file_path=="res://formal/title_startup.tscn":
		title=n.get_node("Title")
	if n.scene_file_path=="res://formal/player.tscn":
		p=n

func send_key(code):
	for down in [true,false]:
		var e=InputEventKey.new()
		e.pressed=down
		e.keycode=code
		e.physical_keycode=code
		get_tree().root.push_input(e,true)

func click(xy,button=MOUSE_BUTTON_LEFT):
	var motion=InputEventMouseMotion.new()
	motion.position=xy
	motion.global_position=xy
	get_tree().root.push_input(motion,true)
	for down in [true,false]:
		var e=InputEventMouseButton.new()
		e.position=xy
		e.global_position=xy
		e.button_index=button
		e.pressed=down
		get_tree().root.push_input(e,true)

func tap(node):
	click(node.get_global_transform_with_canvas()*(node.size*.5))

func step():
	if not is_instance_valid(p):return ""
	var ref=p._reference(p._state)
	return str(ref.get("scene",""))+"/"+str(ref.get("step",""))

func finish():
	if end_run:return
	end_run=true
	var f=FileAccess.open(out.path_join("result.json"),FileAccess.WRITE)
	var ok=not checks.values().has(false)
	var size=get_tree().root.size
	f.store_string(JSON.stringify({"user":OS.get_user_data_dir(),"ok":ok,"checks":checks,"facts":facts,"size":[size.x,size.y],"frames":frames},"  "))
	f.close()
	get_tree().quit(0 if ok else 7)

func wait_ms(t):
	await get_tree().create_timer(t*.001).timeout

func drawn():
	if end_run:return
	if Time.get_ticks_msec()>108000:
		check("timeout",false)
		finish()
		return
	if not is_instance_valid(p) or not p.is_node_ready():return
	if mode in ["note","pages","question"]:
		var notice=p.get_node_or_null("Story/ReadingNote")
		if notice and notice.is_visible_in_tree():
			frames.append([notice.shown_at,Time.get_ticks_msec()-notice.shown_at,notice.modulate.a,step()])
	var current=[p._state.get("kind",""),step(),p._gallery_recall.active(),p._playing]
	if str(current)!=last:
		mark("state",{"data":current})
		last=str(current)

func rect(node):
	var r=node.get_global_rect()
	return [r.position.x,r.position.y,r.size.x,r.size.y]

func products(which):
	tap(title.get_node("Artwork/Products"))
	await wait_ms(280)
	var box=title.get_node("Card/Products")
	var back=title.get_node("Card/Actions/Back")
	var paper=title.get_node_or_null("Card/Paper")
	var data={"box":rect(box),"back":rect(back),"rows":[],"ids":title._buttons.keys(),"paper":rect(paper) if paper else [],"early":not is_instance_valid(p)}
	var valid=box.is_visible_in_tree() and back.is_visible_in_tree() and not back.disabled
	for child in box.get_children():
		valid=valid and child.is_visible_in_tree() and not child.disabled and child.text!=""
		data.rows.append([child.text,rect(child)])
	facts[which]=data
	mark(which,data.duplicate(true))
	check(which+"_phase",data.early==(which=="early"))
	check(which+"_entries",valid and data.ids==(["main","prelude-intake","replay"] if old else ["main","prelude-intake"]) and box.get_child_count()==data.ids.size())
	if not old:
		var gap=back.get_global_rect().position.y-box.get_child(-1).get_global_rect().end.y
		check(which+"_layout",gap>=12 and gap<46 and paper and paper.get_global_rect().encloses(box.get_global_rect()) and paper.get_global_rect().encloses(back.get_global_rect()) and box.get_child(1).position.y>=box.get_child(0).size.y)
	tap(back)
	await wait_ms(250)
	check(which+"_closed",not box.is_visible_in_tree() and title.get_node("Artwork/Menu/Button5").is_visible_in_tree())

func button(node,label):
	for b in node.get_children():
		if b is Button and (b.text==label or b.accessibility_name==label):return b
	return null

func press(node):
	if not is_instance_valid(node) or node.disabled or not node.is_visible_in_tree():
		mark("unusable",{"node":str(node)})
		return false
	tap(node)
	await wait_ms(210)
	return true

func ids():
	return gallery._items.map(func(r):return r.id)

func card(slot):
	for b in gallery._content.get_children():
		if b is Button and b.visible and b.size==Vector2(296,213) and abs(b.position.x-(52+315*(slot%3)))<2 and abs(b.position.y-(155+230*floori(slot/3.)))<20:return b
	return null

func opened():
	return gallery._items.filter(func(r):return not r.variants.is_empty()).map(func(r):return r.id)

func page(index):
	for i in 3:
		if gallery._view().page==index:break
		send_key(KEY_PAGEDOWN if index>gallery._view().page else KEY_PAGEUP)
		await wait_ms(180)
	return gallery._view().page==index

func run():
	while not is_instance_valid(title) or not title.is_node_ready() or title.startup_notice_active():await get_tree().process_frame
	await wait_ms(180)
	if mode in ["note","pages","question"]:
		await opening_note()
		finish()
		return
	if mode in ["seed","fresh"]:
		await products("early")
		tap(title.get_node("Artwork/Menu/Button5"))
	while not is_instance_valid(p) or not p.is_node_ready() or not p._title_data_initialized:await get_tree().process_frame
	await wait_ms(450)
	gallery=p._ui.gallery
	check("title",p._available and title==p._title and p.progress_mode_state().active=="personal")
	if mode in ["seed","fresh"]:
		check("handoff",p._overlay==gallery and gallery.visible)
		if gallery.visible:send_key(KEY_ESCAPE)
		await wait_ms(350)
	await products("formal")
	check("age_off",p.request_age_mode(false) and not p.all_ages_enabled())
	if mode.begins_with("gate"):
		await play_gate()
		finish()
		return
	if mode=="seed":
		var profile=p._session.profile().duplicate(true)
		profile.get_or_add("ot_flags",{})["681"]=1
		profile.ot_flags["689"]=1
		p._session.load_profile(profile)
		p._profile_dirty=true
		check("write_hf2",p._flush_profile() and p._session.profile().ot_flags.get("681")==1)
	elif mode=="cleared":
		p.request_progress_mode("cleared")
		while p.progress_mode_state().busy:await get_tree().process_frame
		await wait_ms(220)
		check("cleared",p.progress_mode_state().active=="cleared" and p._available)
	tap(title.get_node("Artwork/Menu/Button5"))
	await wait_ms(470)
	await press(button(gallery._content,"场景回想"))
	check("recall_tab",gallery.visible and p._overlay==gallery and gallery._tab=="recall")
	var expected=JSON.parse_string(FileAccess.get_file_as_string(out.path_join("legacy.json")))
	if not old:expected.append(NEW_CARD)
	check("recall_order",ids()==expected)
	facts.all=ids()
	facts.unlocked=opened()
	mark("all",{"unlocked":opened(),"total":ids().size()})
	if old:
		check("seed_access",opened()==[ORIGINAL] and not gallery._favorite(ORIGINAL) and gallery.recall_entry(NEW_CARD).is_empty())
		if await page(1) and card(3):
			await press(button(card(3),"收藏"))
		check("old_favorite",gallery._favorite(ORIGINAL))
	else:
		await candidate()
	await wait_ms(200)
	finish()


func route(key):
	var rail=gallery._content.get_children().filter(func(c):return c is Button and c.visible and c.position.x>1000 and c.size.x==203)
	mark("rail",{"labels":rail.map(func(c):return c.accessibility_name)})
	var i=["all","asuka","kyo","misaki","hiyoko","naru","ai","kobato","other"].find(key)
	if rail.size()==9:await press(rail[i])
	check("filter_"+key,gallery._view().filter==key and gallery._view().page==0)

func candidate():
	if not checks.recall_order:return
	await route("naru")
	check("not_naru",NEW_CARD not in ids() and not ids().is_empty())
	await route("other")
	facts.shared=ids()
	check("shared",ids().size()==2 and ids()[1]==NEW_CARD and card(1)!=null)
	await route("all")
	check("last_page",await page(2) and card(8)!=null)
	if not checks.last_page:return
	if mode=="fresh":
		check("zero_locked",opened().is_empty() and gallery.recall_entry(NEW_CARD).is_empty() and card(8).disabled and not gallery._cache.has(NEW_CARD))
		tap(card(8))
		await wait_ms(250)
		p._start_gallery_recall(NEW_CARD)
		await wait_ms(240)
		check("locked_cannot_launch",gallery.visible and not p._playing and not p.has_node("SystemSheet") and p._overlay==gallery)
		return
	await opened_flow()


func opened_flow():
	var row=gallery.recall_entry(NEW_CARD)
	check("new_entry",row.get("label")=="奈落往事" and row.gates==[["ot_flags",681]] and row.title_gate==[1,1,20] and row.routes==["common"] and card(8).accessibility_name==row.label and gallery._cache.has(NEW_CARD) and not card(8).disabled)
	if not checks.new_entry:return
	if mode=="cleared":
		check("all_open",opened()==ids() and opened().size()==27)
		await route("other")
		await replay(1,"shared_exit",NEW_CARD,false)
	else:
		check("migrated_unlocks",opened()==[ORIGINAL,NEW_CARD] and p._session.profile().ot_flags.get("681")==1 and p._session.profile().ot_flags.get("689")==1)
		check("old_marks_present",gallery._favorite(ORIGINAL) and gallery._favorite(NEW_CARD)==(mode=="reload"))
		if mode=="migrate":
			await press(button(card(8),"收藏"))
			check("new_mark",gallery._favorite(NEW_CARD))
		await press(button(gallery._content,"只看收藏"))
		check("saved_marks",ids()==[ORIGINAL,NEW_CARD] and gallery._view().only)
		await press(button(gallery._content,"只看收藏"))
		if mode=="migrate":
			if await page(1):await replay(3,"original",ORIGINAL,false)
			else:check("old_page",false)
			if await page(2):await replay(8,"natural",NEW_CARD,true)
			else:check("new_page",false)
	if not gallery.visible:return
	check("age_on",p.request_age_mode(true) and p.all_ages_enabled())
	await wait_ms(330)
	facts.age_ids=ids()
	p._start_gallery_recall(NEW_CARD)
	await wait_ms(320)
	check("age_gate",gallery.visible and p._overlay==gallery and not p._playing and NEW_CARD not in ids() and gallery.recall_entry(NEW_CARD).is_empty() and not gallery._cache.has(NEW_CARD))
	check("age_off_again",p.request_age_mode(false))
	await wait_ms(300)
	check("age_restored",NEW_CARD in opened() and (mode=="cleared" or gallery._favorite(NEW_CARD)))

func replay(slot,tag,id,natural):
	var index=gallery._view().page
	var route_id=gallery._view().filter
	var profile=p._session.profile().duplicate(true)
	if not await press(card(slot)):check(tag+"_tile",false);return
	var sheet=p.get_node_or_null("SystemSheet")
	var ok=sheet and sheet.visible and gallery._view().picked==id and gallery.recall_entry(id).label in sheet.card.get_node("Body").text
	check(tag+"_confirm",ok)
	if not ok:return
	if natural:
		send_key(KEY_ESCAPE)
		await wait_ms(320)
		check("cancel",not p.has_node("SystemSheet") and gallery.visible and not p._playing and gallery._view().page==index)
		await press(card(slot))
		sheet=p.get_node_or_null("SystemSheet")
		if not sheet:check("reconfirm",false);return
	await press(sheet.accept)
	var until=Time.get_ticks_msec()+18000
	while p._gallery_recall.active() and p._state.get("kind")!="line" and Time.get_ticks_msec()<until:
		await get_tree().process_frame
	await wait_ms(260)
	var first=step()
	mark(tag,{"first":first,"kind":p._state.get("kind"),"active":p._gallery_recall.active()})
	facts[tag+"_first"]=first
	var exit_button=p.get_node_or_null("Story/ChoiceJumps/EndReplay")
	check(tag+"_first",p._gallery_recall.active() and p._playing and p._dialogue.is_visible_in_tree() and exit_button and exit_button.is_visible_in_tree() and first==("s04_03b.sob/line-13" if id==ORIGINAL else "s03_24.sob/line-16"))
	if not p._gallery_recall.active():return
	if not natural:await press(exit_button)
	else:
		p._ui.values["text_speed"]=1.
		var seen=[]
		until=Time.get_ticks_msec()+53000
		while p._gallery_recall.active() and Time.get_ticks_msec()<until:
			if p._state.get("kind")=="line":
				if not seen.has(step()):seen.append(step())
				send_key(KEY_ENTER)
			elif p._state.get("kind") in ["blocked","choice"]:break
			await wait_ms(65)
		facts.natural_lines=seen
		check("reached_end",seen.size()>15 and seen[-1]=="s03_24.sob/line-108" and not p._gallery_recall.active())
	await wait_ms(380)
	check(tag+"_returned",not p._playing and not p._gallery_recall.active() and gallery.visible and p._overlay==gallery and gallery._tab=="recall" and gallery._view().page==index and gallery._view().filter==route_id and gallery._view().picked==id and card(slot) and not card(slot).disabled)
	check(tag+"_profile",p._session.profile()==profile)
	mark("after_"+tag,{"view":gallery._view().duplicate(),"gallery":gallery.visible,"playing":p._playing})

func play_gate():
	var flag="377" if mode=="gatechain" else mode.trim_prefix("gate")
	var checkpoints=[]
	var scene="s01_02f2.sob" if flag=="377" else "s01_04n.sob"
	var next="s01_03a.sob" if flag=="377" else "s01_04o.sob"
	var end=scene+("/line-453" if flag=="377" else "/line-430")
	if flag=="457":
		scene="s01_13c1.sob"
		next="s01_13d.sob"
		end=scene+"/line-558"
	var id="recall:OT:"+scene
	var row=p._session.cleared_chapter_selection("OT:"+scene,"cleared")
	check("available",row.get("kind")=="bookmark" and row.get("available")==true)
	if not checks.available:return
	var restored=p._restore_cleared_chapter(row,false)
	var prior=p._session.profile().get("ot_flags",{}).get(flag,0)
	facts.before=prior
	mark("personal_entry",{"flag":flag,"prior":prior,"ref":step(),"restored":restored.get("ok")})
	check("isolated_entry",restored.get("ok")==true and prior==0 and p.progress_mode_state().active=="personal" and not p._replay_projection_active() and step().begins_with(scene+"/"))
	if not checks.isolated_entry:return
	p._ui.values["text_speed"]=1.
	var control=InputEventKey.new()
	control.keycode=KEY_CTRL
	control.physical_keycode=KEY_CTRL
	control.pressed=true
	get_tree().root.push_input(control,true)
	var seen=0
	var deadline=Time.get_ticks_msec()+80000
	var sample=""
	var reached=false
	while Time.get_ticks_msec()<deadline:
		if flag=="457" and step().begins_with("s01_14a.sob/"):next="s01_14a.sob"
		if step().begins_with(next+"/"):break
		if p._h12_chapter.visible:send_key(KEY_ENTER)
		elif p._state.get("kind")=="line":
			if sample!=step():
				sample=step()
				seen+=1
				if sample==end:reached=true
			if mode=="gatechain" and checkpoints.size()<2 and sample.get_slice("line-",1).to_int()>=[349,380][checkpoints.size()]:
				control.pressed=false
				get_tree().root.push_input(control,true)
				await wait_ms(270)
				var position=step()
				var key=p.Storage.slot_key(1+checkpoints.size())
				var bookmark=p._bookmark()
				var slot=p._write_slot(key,bookmark)
				var read=p._read_slot(key)
				var accepted=p._restore_slot(key,read)
				await wait_ms(620)
				var restored_bookmark=p._bookmark()
				var retained=step()==position and p._session.profile().get("ot_flags",{}).get("377",0)==0
				var new_epoch=bookmark.runtime.epoch!=restored_bookmark.runtime.epoch
				checkpoints.append({"key":key,"step":position,"write":slot.status,"restore":accepted,"same":retained,"new_epoch":new_epoch})
				mark("reload_slot",checkpoints[-1].duplicate())
				check("slot_"+key,slot.status=="saved" and accepted and retained and new_epoch)
				if not checks["slot_"+key]:return
				control.pressed=true
				get_tree().root.push_input(control,true)
			if p._force_skip_keys.is_empty():send_key(KEY_ENTER)
		elif p._state.get("kind") in ["blocked","end","choice"]:break
		await get_tree().process_frame
	control.pressed=false
	get_tree().root.push_input(control,true)
	if mode=="gatechain":
		facts.slots=checkpoints
		check("both_slots",checkpoints.size()==2)
	var final=step()
	await wait_ms(440)
	check("transition",final.begins_with(next+"/") and p.progress_mode_state().active=="personal" and not p._replay_projection_active())
	var flag_value=p._session.profile().get("ot_flags",{}).get(flag,0)
	var ok=p._flush_profile()
	var file=p.Storage.read(p.PROFILE_KEY,"personal")
	var saved=file.get("progress",{}).get("ot_flags",{}).get(flag,0)
	facts.transit={"flag":flag,"value":flag_value,"saved":saved,"last":sample,"seen":seen,"reached_line":reached,"next":final,"saved_file":not file.is_empty()}
	mark("transit",facts.transit.duplicate(true))
	check("write_ok",ok and not file.is_empty())
	check("unlocked",flag_value==1 and saved==1)
	if not checks.transition:return
	p._show_title(true,true)
	await wait_ms(440)
	if p._overlay!=null:p._close_overlay()
	await wait_ms(320)
	p._ui._title_action(4)
	await wait_ms(330)
	await press(button(gallery._content,"场景回想"))
	check("gallery_live",gallery.is_visible_in_tree() and id in opened() and not gallery.recall_entry(id).is_empty())

func opening_note():
	var start=title.get_node("Artwork/Menu/Button1")
	if is_instance_valid(p) and p.is_node_ready():
		start=p.get_node("Title/Artwork/Menu/Button1")
	check("title_usable",is_instance_valid(start) and start.is_visible_in_tree() and not start.disabled)
	if not checks.title_usable:finish();return
	tap(start)
	var last_skip=0
	var first=""
	while true:
		await get_tree().process_frame
		if is_instance_valid(p) and p.is_node_ready() and p._state.get("kind")=="line":
			first=step()
			break
		if Time.get_ticks_msec()-last_skip>650:
			var display
			if is_instance_valid(p) and p.is_node_ready():display=p._presentation
			elif is_instance_valid(title):display=title.get_parent()._opening._presentation
			if display and display.movie_active():
				click(Vector2(420,360),MOUSE_BUTTON_RIGHT)
				last_skip=Time.get_ticks_msec()
	check("story_started",first=="s01_01a.sob/line-13")
	mark("first",{"step":first})
	if mode=="pages":await note_pages()
	elif mode=="question":await question_click()
	else:await check_note()

func to_fifth():
	var limit=Time.get_ticks_msec()+8000
	while step()!="s01_01a.sob/line-17" and Time.get_ticks_msec()<limit:
		send_key(KEY_ENTER)
		await wait_ms(130)
	check("fifth",step()=="s01_01a.sob/line-17" and "僕(boku)" in p._ui.reader.pages.full())

func check_note():
	await to_fifth()
	var ui=p._ui
	var note=p.get_node_or_null("Story/ReadingNote")
	var hud=p.get_node("Story/ChoiceJumps")
	if not note:check("note_present",false);return
	await wait_ms(670)
	await RenderingServer.frame_post_draw
	shot("fifth")
	var tape=note.get_node("Tape")
	var question=note.get_node("Question")
	var at=tape.get_global_transform()*tape.pivot_offset
	facts.tape_center=[at.x,at.y]
	check("joint",abs(at.y-p._dialogue.get_global_rect().position.y)<14 and tape.is_visible_in_tree() and question.is_visible_in_tree() and question.position.x>note.size.x-50 and question.position.y<15)
	check("original_hud",hud.get_node("Chapter").has_node("Diamond") and not hud.has_node("ChapterFeather"))
	var body=note.get_node("Body")
	check("note_present",note.is_visible_in_tree() and body.text==ui.actions._hint and "僕" in body.text)
	var area=note.get_global_rect()
	facts.note_area=str(area)
	check("note_geometry",area.position.x>640 and abs(area.end.y-p._dialogue.get_global_rect().position.y)<16 and area.end.x<1280 and body.get_minimum_size().y<=body.size.y)
	var ts=note.shown_at
	var limit=Time.get_ticks_msec()+1900
	while step()=="s01_01a.sob/line-17" and Time.get_ticks_msec()<limit:
		send_key(KEY_ENTER)
		await wait_ms(130)
	check("advance_keeps_note",note.is_visible_in_tree() and note.shown_at==ts and step()=="s01_01a.sob/line-19")
	while note.is_visible_in_tree() and Time.get_ticks_msec()<ts+4300:await get_tree().process_frame
	facts.note_total_ms=Time.get_ticks_msec()-ts
	check("timeout_3s",not note.is_visible_in_tree() and abs(facts.note_total_ms-3000)<220)
	facts.samples=frames.size()
	var rising=false
	var falling=false
	for item in frames:
		if item[1]<260 and item[2]>0 and item[2]<1:rising=true
		if item[1]>2600 and item[2]>0 and item[2]<1:falling=true
	check("note_fades",rising and falling)
	await wait_ms(190)

func shot(tag):
	if mode not in ["note","pages","question"] or step()!="s01_01a.sob/line-17" or p._overlay!=null or not p._playing or not p._dialogue.is_visible_in_tree():check("safe_opening",false);return
	var img=get_tree().root.get_texture().get_image()
	check("shot_"+tag,img!=null and not img.is_empty() and img.save_png(out.path_join(tag+".png"))==OK)

func note_pages():
	var ui=p._ui
	tap(ui.actions._buttons[8])
	await wait_ms(330)
	var pref=ui.preferences
	check("settings",pref.is_visible_in_tree())
	if not checks.settings:return
	pref._change("text_size",37)
	pref._change("line_spacing",18)
	pref._change("text_speed",1.)
	await wait_ms(120)
	pref.cancel()
	await wait_ms(250)
	await to_fifth()
	var note=p.get_node("Story/ReadingNote")
	var ts=note.shown_at
	var original=note.get_instance_id()
	var content=note.get_node("Body").text
	check("has_pages",ui.reader.pages.more() and note.is_visible_in_tree())
	send_key(KEY_ENTER)
	await wait_ms(190)
	check("note_on_page2",step()=="s01_01a.sob/line-17" and ui.reader.pages.page==1 and note.shown_at==ts and note.is_visible_in_tree() and note.get_node("Body").text==content)
	var state=p.current_state()
	var replacement=ui.reader.Notes.NOTES["Prelude/p04_02b.sob/prelude:p04_02b.sob:text:9936:0"]
	state["annotation"]=replacement
	if state.has("line"):state.line["annotation"]=replacement
	ui.reader.state_changed(state)
	var reused=note.shown_at
	await wait_ms(120)
	check("singleton_replaced",reused>ts and note.is_visible_in_tree() and note.get_instance_id()==original and note.get_node("Body").text==replacement and p._story.find_children("ReadingNote*","Control",false,false).size()==1 and note.modulate.a>.95)
	ui.reader.state_changed(state)
	await wait_ms(150)
	check("same_note_not_reset",note.shown_at==reused)
	if OS.get_environment("E5_REV")!="r03":shot("long")
	await wait_ms(maxi(0,ts+3120-Time.get_ticks_msec()))
	check("no_old_timeout",note.shown_at==reused and note.is_visible_in_tree() and note.get_node("Body").text==replacement)
	await wait_ms(560)
	check("new_note_expired",not note.is_visible_in_tree())
	var short_note=ui.reader.Notes.NOTES["OT/s03_15b.sob/line-295"]
	state.annotation=short_note
	if state.has("line"):state.line["annotation"]=short_note
	ui.reader.state_changed(state)
	await wait_ms(300)
	if OS.get_environment("E5_REV")=="r02":shot("short")
	check("short",note.is_visible_in_tree() and note.get_node("Body").text==short_note)
	ui.reader.state_changed(p.current_state())
	await wait_ms(250)
	tap(ui.actions._buttons[11])
	await wait_ms(250)
	var manual=p.get_node_or_null("SystemSheet")
	check("manual",manual and manual.is_visible_in_tree() and manual.card.get_node("Body").text==content and step()=="s01_01a.sob/line-17")
	if manual:send_key(KEY_ESCAPE)
	await wait_ms(290)
	check("manual_dismiss",not p.has_node("SystemSheet") and step()=="s01_01a.sob/line-17")
	tap(ui.actions._buttons[8])
	await wait_ms(320)
	pref._change("dialogue_notes",false)
	pref.cancel()
	await wait_ms(240)
	check("notes_disabled",not note.is_visible_in_tree() and not ui.actions._buttons[11].visible)


func question_click():
	p._ui.values["text_speed"]=1.
	await to_fifth()
	var note=p.get_node_or_null("Story/ReadingNote")
	if not note:check("note_available",false);return
	var q=note.get_node_or_null("Question")
	var body=note.get_node("Body")
	var label=body.text
	var ts=note.shown_at
	await wait_ms(360)
	check("question_visible",q is Button and q.is_visible_in_tree() and q.tooltip_text=="查看注释" and q.mouse_filter==Control.MOUSE_FILTER_STOP)
	if not checks.question_visible:return
	var move=InputEventMouseMotion.new()
	move.position=q.get_global_transform_with_canvas()*(q.size*.5)
	move.global_position=move.position
	get_tree().root.push_input(move,true)
	await wait_ms(120)
	check("hover",q.is_hovered() and q.get_theme_stylebox("hover").bg_color.a>0 and q.get_theme_stylebox("normal").bg_color.a==0)
	if OS.get_environment("E5_REV")!="r02":shot("hover")
	var until=Time.get_ticks_msec()+920
	while step()=="s01_01a.sob/line-17" and Time.get_ticks_msec()<until:
		tap(body)
		await wait_ms(135)
	check("paper_advance",step()=="s01_01a.sob/line-19" and note.is_visible_in_tree() and note.shown_at==ts and not p._ui.actions._buttons[11].visible and not p.has_node("SystemSheet"))
	if not checks.paper_advance:return
	tap(q)
	await wait_ms(290)
	var sheet=p.get_node_or_null("SystemSheet")
	check("question_retained",sheet and sheet.is_visible_in_tree() and sheet.card.get_node("Body").text==label and "僕" in label and step()=="s01_01a.sob/line-19")
	if not checks.question_retained:return
	var headings=[]
	for item in sheet.card.get_children():
		if item is Label and item.text in ["僕","boku"]:headings.append(item.text)
	check("original_heading",headings==["僕","boku"])
	check("no_overlap",not note.is_visible_in_tree())
	await wait_ms(maxi(0,ts+3200-Time.get_ticks_msec()))
	check("modal_independent",sheet.is_visible_in_tree() and sheet.card.get_node("Body").text==label and step()=="s01_01a.sob/line-19")
	tap(sheet.cancel)
	await wait_ms(330)
	check("one_click_one_layer",not p.has_node("SystemSheet") and not note.is_visible_in_tree() and step()=="s01_01a.sob/line-19")
	send_key(KEY_ENTER)
	await wait_ms(320)
	check("reading_resumes",step()!="s01_01a.sob/line-19" and not p.has_node("SystemSheet"))

