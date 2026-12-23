extends Node
var out = OS.get_environment("D4_OUT").replace("\\","/").simplify_path()
var old = OS.get_environment("D4_REV")=="hf1"
var mode = OS.get_environment("D4_MODE")
var events
var checks = {}
var facts = {}
var p
var title
var stage = ""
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
	if "/D4/tests/" not in out or user!=out.path_join("roaming/Wingless/Candidate-20261212-RC02") or DisplayServer.get_name()!="Windows" or not OS.has_feature("template_release"):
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

func shot(tag):
	if OS.get_environment("D4_REV")=="r05" and mode in ["ui","school"]:return
	var img=get_tree().root.get_texture().get_image()
	check("image_"+tag,img!=null and not img.is_empty() and img.save_png(out.path_join(tag+".png"))==OK)

func step():
	if not is_instance_valid(p):return ""
	var ref=p._reference(p._state)
	return str(ref.get("scene",""))+"/"+str(ref.get("step",""))

func drawn():
	if end_run:return
	if Time.get_ticks_msec()>116000:
		check("timeout",false)
		finish()
		return
	if not is_instance_valid(p) or not p.is_node_ready():return
	var kind=p._state.get("kind","")
	var here=step()
	var hud=p.get_node_or_null("Story/ChoiceJumps")
	if not hud:return
	var state=[kind,here,p._state.get("action",{}).get("command",""),hud.is_visible_in_tree(),hud.get_node("Chapter").is_visible_in_tree(),hud.get_node("ToolStrip").is_visible_in_tree(),hud.get_node("QuickMenu").is_visible_in_tree(),p._dialogue.is_visible_in_tree()]
	if str(state)!=last:
		mark("state",{"data":state})
		last=str(state)
	if stage=="otv":
		var row=p._state.get("action",{}).get("args",{}).get("row",{})
		var img=row.get("fields_first_occurrence",{}).get("Image",[])
		var offset=int(row.get("site",{}).get("offset",-1))
		var view=p._session._otv_candidate_view
		var eye=view.stage_pilot._eye_state.get("mode",-1) if view!=null else -2
		frames.append([Engine.get_process_frames(),Time.get_ticks_msec(),kind,here,offset,row.get("kind",""),img,eye,hud.is_visible_in_tree(),p._h12_chapter.visible])
		if offset==2452 and eye==1 and not facts.has("card") and OS.get_environment("D4_REV")!="r04":
			facts.card=here
			shot("card")
	if stage=="school":
		frames.append([Engine.get_process_frames(),Time.get_ticks_msec()]+state)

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

func run():
	while not is_instance_valid(title) or not title.is_node_ready():await get_tree().process_frame
	var start=title.get_node("Artwork/Menu/Button1")
	await RenderingServer.frame_post_draw
	var notice_at=Time.get_ticks_msec()
	var seen=false
	var exposures=[]
	var sampled=false
	while is_instance_valid(title) and title.startup_notice_active():
		seen=true
		var elapsed=Time.get_ticks_msec()-notice_at
		var n=title.get_node_or_null("StartupNotice")
		if n:
			exposures.append([elapsed,n.modulate.a,n.get_node("Paper").modulate.a if n.has_node("Paper") else -1])
			if not old and mode=="ui" and not sampled and elapsed>=850:
				shot("splash")
				var labels=[]
				for label in n.find_children("*","Label",true,false):
					labels.append([label.text,str(label.get_global_rect()),label.get_theme_font("font").get_instance_id(),label.get_theme_font_size("font_size")])
				facts.splash_labels=labels
				check("two_labels",labels.size()==2 and "耳机" in labels[0][0] and "自动" in labels[1][0] and labels[0][2]==labels[1][2] and labels[0][3]==labels[1][3])
				check("no_enter_button",n.find_children("*","Button",true,false).is_empty())
				sampled=true
		if old and elapsed>200:click(Vector2(460,340))
		if elapsed>13000:
			check("notice_automatic",false)
			finish()
			return
		await RenderingServer.frame_post_draw
	facts.exposures=exposures
	facts.notice_ms=Time.get_ticks_msec()-notice_at
	check("notice",seen)
	if mode=="ui" and not old:
		check("splash_fades",sampled and exposures.size()>3 and exposures[0][2]>.01 and exposures[-1][2]<.01 and exposures[0][1]>.99 and exposures[-1][1]<.1 and facts.notice_ms>=1750 and facts.notice_ms<4600)
	mark("title",{"elapsed":facts.notice_ms})
	await wait_ms(430)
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
	if mode=="school":await school()
	if mode=="ui":
		await exercise_ui()
		await audio_and_tooltip()
	if mode=="launch":await ota()
	if mode=="menus":await menus()
	if mode=="otv":await otv()
	finish()

func school():
	p._ui.values["text_speed"]=1.
	var goal="s01_02a.sob/line-79"
	var until=Time.get_ticks_msec()+94000
	while Time.get_ticks_msec()<until and step()!=goal:
		if p._h12_chapter.visible:
			mark("chapter",{"heading":p._h12_chapter.heading})
			send_key(KEY_ENTER)
		elif p._state.get("kind")=="line":
			if step()=="s01_02a.sob/line-14":
				await wait_ms(350)
				stage="school"
				await wait_ms(230)
			send_key(KEY_ENTER)
		elif p._state.get("kind") in ["blocked","choice"]:break
		await wait_ms(70)
	await wait_ms(550)
	facts.final=step()
	facts.text=p._message.get_parsed_text()
	check("target",step()==goal and "击退异族的袭击" in facts.text and "午休" in facts.text)
	if not checks.target:return
	if not old:shot("school")
	facts.target_frames=frames.size()
	while Time.get_ticks_msec()<until and step()!="s01_02a.sob/line-101":
		if p._state.get("kind")=="line":
			send_key(KEY_ENTER)
		await wait_ms(220)
	await wait_ms(400)
	stage=""
	check("followup",step()=="s01_02a.sob/line-101")
	if not old:
		var menu=p.get_node("Story/ChoiceJumps/QuickMenu")
		tap(menu)
		await wait_ms(240)
		check("post_transition_interactive",p._ui.sidebar._target_open)
		p._ui.close_sidebar()
		await wait_ms(220)
	var flips=[]
	var hidden=0
	var actions=0
	for i in frames.size():
		var r=frames[i]
		if i>0 and r[5]!=frames[i-1][5]:flips.append([r[0],r[1],r[5]])
		if not (r[5] and r[6] and r[7] and r[8]):hidden+=1
		if r[2]=="action":actions+=1
		if i==facts.target_frames-1:
			facts.to_target={"count":i+1,"actions":actions,"hidden":hidden,"flips":flips.duplicate(true)}
	facts.merge({"flips":flips,"count":frames.size(),"actions":actions,"hidden":hidden})
	check("transition",actions>0 and frames.size()>=5)
	check("visibility",hidden>0 and flips.size()>=2 if old else hidden==0)
func to_fifth():
	var limit=Time.get_ticks_msec()+8000
	while step()!="s01_01a.sob/line-17" and Time.get_ticks_msec()<limit:
		send_key(KEY_ENTER)
		await wait_ms(130)
	check("fifth",step()=="s01_01a.sob/line-17" and "僕(boku)" in p._ui.reader.pages.full())

func exercise_ui():
	await to_fifth()
	var ui=p._ui
	var hud=p.get_node("Story/ChoiceJumps")
	await wait_ms(420)
	check("original_controls",hud.get_node("Chapter").has_node("Diamond") and hud.get_node("ToolStrip") is ColorRect and not hud.has_node("ChapterFeather"))
	check("manual_only",not p.has_node("Story/ReadingNote") and ui.actions._buttons[11].is_visible_in_tree() and "僕" in ui.actions._hint)
	var limit=Time.get_ticks_msec()+1900
	while step()=="s01_01a.sob/line-17" and Time.get_ticks_msec()<limit:
		send_key(KEY_ENTER)
		await wait_ms(130)
	check("advance",step()=="s01_01a.sob/line-19")
	tap(ui.actions._buttons[9])
	await wait_ms(180)
	check("hide",not hud.is_visible_in_tree() and not p._dialogue.is_visible_in_tree())
	send_key(KEY_ENTER)
	await wait_ms(180)
	check("restore",hud.is_visible_in_tree() and p._dialogue.is_visible_in_tree() and step()=="s01_01a.sob/line-19")
	tap(ui.actions._buttons[4])
	await wait_ms(580)
	var nav=p._navigation
	var logs=nav._speech_log
	check("log",p._overlay==nav and logs.is_visible_in_tree() and not hud.is_visible_in_tree())
	var jump
	for item in logs._window.values():
		if "僕(boku)" in item.entry.get("text","") and item.row.has_node("Jump"):
			jump=item.row.get_node("Jump")
	check("jump_icon",is_instance_valid(jump))
	if not jump:return
	for method in ["escape","right","cancel","accept"]:
		tap(jump)
		await wait_ms(350)
		var sheet=nav.get_node_or_null("Confirm/LogJump")
		check("modal_"+method,nav.has_confirmation() and sheet!=null and sheet.is_visible_in_tree() and not nav._confirm_card.is_visible_in_tree() and nav._cancel.has_focus())
		if not checks["modal_"+method]:return
		if method=="escape":
			shot("confirm")
			send_key(KEY_ESCAPE)
		elif method=="right":click(Vector2(420,360),MOUSE_BUTTON_RIGHT)
		elif method=="cancel":tap(nav._cancel)
		else:tap(nav._accept)
		await wait_ms(380)
		if method!="accept":
			check("canceled_"+method,not nav.has_confirmation() and p._overlay==nav and logs.is_visible_in_tree() and step()=="s01_01a.sob/line-19")
			if not checks["canceled_"+method]:return
	check("jumped",p._overlay==null and step()=="s01_01a.sob/line-17" and hud.is_visible_in_tree())
	if not checks.jumped:return
	var info=ui.actions._buttons[11]
	tap(info)
	await wait_ms(320)
	var manual=p.get_node_or_null("SystemSheet")
	check("manual",manual!=null and manual.is_visible_in_tree() and "僕" in manual.card.get_node("Body").text)
	if manual:
		send_key(KEY_ESCAPE)
		await wait_ms(280)
	check("manual_close",p.get_node_or_null("SystemSheet")==null and step()=="s01_01a.sob/line-17")
	send_key(KEY_F)
	await wait_ms(420)
	if p._overlay==nav:
		var view=nav.project_view(nav.current_page_id())
		for item in view.get("placements",[]):
			if item.get("locked",true):continue
			nav._choose_slot(item)
			if nav.has_confirmation():break
		await wait_ms(320)
		check("flow",nav.has_confirmation() and nav._confirm_card.is_visible_in_tree() and nav._confirm_card.has_node("Manuscript") and not nav.get_node("Confirm/LogJump").is_visible_in_tree())
		if nav.has_confirmation():nav.cancel_confirmation()
		await wait_ms(120)
		nav.close()
		await wait_ms(260)
	else:check("flow",false)


func audio_and_tooltip():
	var ui=p._ui
	var fx=ui.get_node("InterfaceAudio")
	var hud=p.get_node("Story/ChoiceJumps")
	var menu=hud.get_node("QuickMenu")
	var e=InputEventMouseMotion.new()
	e.position=menu.get_global_transform_with_canvas()*(menu.size*.5)
	e.global_position=e.position
	get_tree().root.push_input(e,true)
	await wait_ms(930)
	var tip=[]
	for sub in menu.get_children(true):
		if sub is PopupPanel and sub.visible:
			for label in sub.get_children(true):
				if label is Label:
					tip.append([label.text,label.get_theme_font_size("font_size"),label.get_theme_color("font_color").to_html(false),sub.get_theme_stylebox("panel").bg_color.to_html(false)])
	facts.tooltip=tip
	check("tip",not tip.is_empty() and tip[0]==["快捷菜单",18,"213f60","fffbf2"])
	tap(menu)
	await wait_ms(330)
	check("quick_menu",ui.sidebar._target_open)
	ui.close_sidebar()
	await wait_ms(330)
	tap(ui.actions._buttons[8])
	await wait_ms(470)
	var prefs=ui.preferences
	check("settings_active",prefs.is_visible_in_tree() and prefs._tabs.size()==9)
	if not checks.settings_active:return
	var bus=AudioServer.get_bus_index(&"FormalInterface")
	var trace=[]
	var clicks=true
	var before_page=fx._played.get("page",-1)
	var before_hover=fx._played.get("hover",-1)
	var prev=-1
	for i in [1,2,3,4,5,6,7,8,0]:
		var btn=prefs._tabs[i]
		tap(btn)
		await get_tree().process_frame
		var at=fx._played.get("settings_tab",-1)
		var tab=fx._bank.get("settings_tab")
		if tab==null:
			check("tab_stream",false)
			return
		var hovering=fx._bank.has("hover") and fx._bank.hover.playing
		trace.append([i,prefs._active,at,tab.get_instance_id(),tab.playing,hovering,tab.max_polyphony])
		clicks=clicks and prefs._active==i and at>prev and tab.get_instance_id()==trace[0][3] and tab.max_polyphony==1 and not hovering
		prev=at
	facts.tab_trace=trace
	var key=fx._bank.settings_tab
	facts.tab_mix=[key.pitch_scale,key.volume_db,key.bus,key.stream.resource_path]
	check("tabs",clicks and fx._played.get("page",-1)==before_page and fx._played.get("hover",-1)==before_hover)
	check("tab_mix",is_equal_approx(key.pitch_scale,.83) and is_equal_approx(key.volume_db,-3.) and key.bus==&"FormalInterface" and key.stream.resource_path.ends_with("hover.wav"))
	prefs._change("ui_volume",0.)
	tap(prefs._tabs[3])
	await wait_ms(100)
	check("mute",AudioServer.is_bus_mute(bus) and not key.playing and fx._played.get("settings_tab",-1)==prev)
	prefs._change("ui_volume",.5)
	tap(prefs._tabs[5])
	await get_tree().process_frame
	check("half_volume",not AudioServer.is_bus_mute(bus) and abs(AudioServer.get_bus_volume_db(bus)-linear_to_db(.5))<.01 and fx._played.settings_tab>prev)
	var last_tab=fx._played.settings_tab
	prefs._change("ui_volume",1.)
	prefs.cancel()
	await wait_ms(370)
	tap(ui.actions._buttons[6])
	await wait_ms(420)
	if ui.storage.is_visible_in_tree():
		tap(ui.storage._tabs[1])
		await wait_ms(140)
		check("normal_page",fx._played.get("page",-1)>before_page and fx._played.settings_tab==last_tab and fx._bank.page.stream.resource_path.ends_with("page.wav") and fx._bank.page!=key and fx._bank.page.pitch_scale==1.)
		ui.storage.cancel()
		await wait_ms(280)
	else:check("normal_page",false)

func ota():
	var scene="34_1"
	var row=preload("res://formal/ota_notice_data.gd").ROWS[scene]
	var id="ota:%s:%d"%[scene,row.site]
	var ref={"source":"OTA","scene":scene,"step":id}
	var action={"id":id,"origin":{"system":"OTA","source_sha256":row.tob,"site":{"coordinate":"TOB_FILE","offset":row.site,"record_sha256":row.record}},"args":{"stage":"modal","se_enabled":false}}
	var view=preload("res://formal/ota_notice_view.gd").new()
	get_tree().root.add_child(view)
	view.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	view.run(p._presentation,ref,action)
	await wait_ms(420)
	check("ota_notice",view.active() and view._canvas.has_node("Card/Chapter") and view._button.is_visible_in_tree())
	if checks.ota_notice:shot("ota")
	view.cancel()
	view.queue_free()

func menus():
	# Keep the real session at its first line. A non-session token permits the
	# real buttons to dispatch their receipts, without any story unlock or jump.
	var caught=[]
	p.presentation_completed.connect(func(r):
		if r.has("ui_action"):caught.append([r.ui_action,r.get("chapter_pc"),r.get("input_origin")]))
	var rows=p._choice_rows
	var prompt=p._choice.get_node("Prompt")
	await wait_ms(260)
	for choice in [1,0]:
		var token="D4 UI test "+str(choice)
		var skip={"command":"ot.chapter01_scskip","args":{"chapter_pc":368}}
		p._state={"kind":"action","source":"OT","scene":"s01_01a.sob","action":skip,"token":token}
		p._action_token=token
		p._dialogue.hide()
		p._show_chapter_skip(token,skip)
		await wait_ms(370)
		check("skip_layout_"+str(choice),p._choice.is_visible_in_tree() and p._choice.has_node("StoryPaper") and "跳过" in prompt.text and rows.get_child_count()==2 and rows.get_child(1).has_focus() and not rows.get_child(0).disabled and not rows.get_child(1).disabled and p._choice.get_global_rect().encloses(rows.get_global_rect()) and not p.get_node("Story/ChoiceJumps").is_visible_in_tree())
		if choice==1:
			if OS.get_environment("D4_REV")=="r04":shot("skip")
			send_key(KEY_ENTER)
		else:tap(rows.get_child(0))
		await wait_ms(310)
		check("skip_callback_"+str(choice),not caught.is_empty() and caught[-1]==[choice,368,"control"] and not p._choice.visible and p._chapter_skip_menu.is_empty() and step()=="s01_01a.sob/line-13")
	facts.skip_receipts=caught
	p._show_title(true,false)
	await wait_ms(370)
	if p._all_ages:p.request_age_mode(false)
	p._start_replay_gallery()
	await wait_ms(520)
	var page_facts=[]
	for page in [0,1,0]:
		var count=rows.get_child_count()
		if p._state.get("kind")!="gallery" or count<3:
			mark("gallery_missing",{"state":p._state.get("kind"),"count":count})
			check("gallery_available",false)
			return
		var pg=rows.get_child(count-2)
		var back=rows.get_child(count-1)
		var all_locked=true
		for k in count-2:
			var slot=rows.get_child(k)
			all_locked=all_locked and slot.disabled and slot.get_focus_mode_with_override()==Control.FOCUS_NONE and ("未解锁" in slot.text or "暂不可播放" in slot.text)
		var paper=p._choice.get_global_rect()
		var within=Rect2(0,0,1280,960).encloses(paper) and paper.encloses(p._choice_scroll.get_global_rect()) and paper.encloses(pg.get_global_rect()) and paper.encloses(back.get_global_rect())
		check("prompt_"+str(page_facts.size()),paper.encloses(prompt.get_global_rect()) and prompt.get_global_rect().end.x<=paper.end.x-24)
		page_facts.append([str(prompt.get_global_rect()),page,p._state.get("page"),count-2,all_locked,str(paper),str(pg.get_global_rect()),str(back.get_global_rect()),pg.has_focus(),prompt.text])
		check("gallery_"+str(page_facts.size()),p._state.get("page")==page and all_locked and p._choice.has_node("StoryPaper") and within and pg.has_focus() and not back.disabled and pg.text==("下一页" if page==0 else "上一页"))
		if page_facts.size()==1:
			shot("replay")
			var before=p._state.token
			tap(rows.get_child(0))
			await wait_ms(220)
			check("locked",p._state.get("kind")=="gallery" and p._state.token==before)
			tap(pg)
		elif page_facts.size()==2:
			send_key(KEY_ENTER)
		else:tap(back)
		await wait_ms(480)
	facts.gallery=page_facts
	check("gallery_back",not p._playing and p._title.is_visible_in_tree() and not p._choice.is_visible_in_tree())
func otv():
	var sel=p._session.cleared_chapter_selection("OTV:M01_01","cleared")
	check("entry",sel.get("available")==true and sel.get("kind")=="bookmark")
	if not checks.entry:return
	var accepted=p._restore_cleared_chapter(sel,false)
	facts.otv_entry=[sel.bookmark.runtime.reference,accepted]
	mark("restore",{"data":facts.otv_entry})
	check("restored",accepted.get("ok",false))
	if not checks.restored:return
	p._ui.values["text_speed"]=1.
	var deadline=Time.get_ticks_msec()+80000
	var started=false
	var ctrl=InputEventKey.new()
	ctrl.keycode=KEY_CTRL
	ctrl.physical_keycode=KEY_CTRL
	var holding=false
	var crossed=false
	while Time.get_ticks_msec()<deadline:
		if holding and step().begins_with("M01_02/"):
			crossed=not p._force_skip_keys.is_empty()
			ctrl.pressed=false
			get_tree().root.push_input(ctrl,true)
			holding=false
		if p._h12_chapter.visible:
			mark("chapter",{"heading":p._h12_chapter.heading})
			send_key(KEY_ENTER)
		elif p._state.get("kind")=="line":
			if step().begins_with("M01_02/"):break
			if step()=="M01_01/line-59" and not started:
				stage="otv"
				started=true
				await wait_ms(350)
				ctrl.pressed=true
				get_tree().root.push_input(ctrl,true)
				holding=true
				check("ctrl",not p._force_skip_keys.is_empty())
			if not holding:send_key(KEY_ENTER)
		elif p._state.get("kind") in ["choice","blocked","end"]:break
		await wait_ms(90)
	await wait_ms(450)
	stage=""
	facts.last=step()
	facts.source=p._session._otv_source_route
	check("reached",started and facts.source and step().begins_with("M01_02/"))
	var counts={}
	var bad=0
	var active=false
	var restored=false
	var before=false
	for r in frames:
		if r[3]=="M01_01/line-59" and r[8]:before=true
		if r[4]==2386 and r[5]=="EyeCatch" and r[6][0]==1:active=true
		if r[4] in [2386,2452,2510]:
			counts[r[4]]=counts.get(r[4],0)+1
		if r[2]=="line" and r[3].begins_with("M01_02/"):
			active=false
			restored=restored or r[8]
		if active and r[8]:bad+=1
	check("ctrl_bypass",crossed and frames.all(func(x):return not x[9]))
	facts.eye=counts
	facts.leak=bad
	check("all_offsets",counts.size()==3)
	check("chapter_hud",before and restored and bad==0)


