extends Node
var out = OS.get_environment("G7_OUT").replace("\\","/").simplify_path()
var mode = OS.get_environment("G7_MODE")
var events
var checks = {}
var facts = {}
var p
var title
var frames = []
var stage=""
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
	if "/G7/tests/" not in out or user!=out.path_join("roaming/Wingless/Candidate-20261212-RC02") or DisplayServer.get_name()!="Windows" or not OS.has_feature("template_release"):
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
	if Time.get_ticks_msec()>132000:
		check("timeout",false)
		finish()
		return
	if not is_instance_valid(p) or not p.is_node_ready():return
	if stage=="school":
		var kind=p._state.get("kind","")
		var here=step()
		var hud=p.get_node_or_null("Story/ChoiceJumps")
		if not hud:return
		var state=[kind,here,p._state.get("action",{}).get("command",""),hud.is_visible_in_tree(),hud.get_node("Chapter").is_visible_in_tree(),hud.get_node("ToolStrip").is_visible_in_tree(),hud.get_node("QuickMenu").is_visible_in_tree(),p._dialogue.is_visible_in_tree()]
		frames.append([Engine.get_process_frames(),Time.get_ticks_msec()]+state)
	if p._playing and mode=="verify":
		var notice=p.get_node_or_null("Story/ReadingNote")
		if notice and notice.is_visible_in_tree():
			frames.append([notice.shown_at,Time.get_ticks_msec()-notice.shown_at,notice.modulate.a,step(),Engine.get_process_frames()])
	var current=[p._state.get("kind",""),step(),p._gallery_recall.active(),p._playing]
	if str(current)!=last:
		mark("state",{"data":current})
		last=str(current)

func run():
	while not is_instance_valid(title) or not title.is_node_ready() or title.startup_notice_active():await get_tree().process_frame
	await wait_ms(230)
	if mode in ["sticker","mip"]:await sticker()
	else:await opening_note()
	finish()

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
	if mode=="school":await school()
	elif mode=="verify":await verify_states()
	else:await sky()
func motion(xy):
	var m=InputEventMouseMotion.new()
	m.position=xy
	m.global_position=xy
	m.relative=Vector2(1,1)
	get_tree().root.push_input(m,true)

func capture(tag):
	await RenderingServer.frame_post_draw
	var img=get_tree().root.get_texture().get_image()
	check("image_"+tag,img!=null and not img.is_empty() and img.get_size()==Vector2i(1280,960) and img.save_png(out.path_join(tag+".png"))==OK)
	mark("image",{"tag":tag,"step":step()})

func sky():
	if not checks.story_started:return
	motion(Vector2(1275,500))
	var hud=p.get_node("Story/ChoiceJumps")
	var msg=p._message
	await wait_ms(900)
	var until=Time.get_ticks_msec()+6100
	while Time.get_ticks_msec()<until and (p._ui.feedback.visible or (msg.visible_characters>=0 and msg.visible_characters<msg.get_total_character_count())):
		await get_tree().process_frame
	await wait_ms(310)
	var text=msg.get_parsed_text()
	facts.first_line=text
	facts.header=hud.get_node("Chapter").text
	check("full",not text.is_empty() and (msg.visible_characters<0 or msg.visible_characters>=msg.get_total_character_count()))
	check("clean",not p._ui.feedback.visible and not p._ui.reader.reading_note.visible and hud.is_visible_in_tree() and hud.get_node("Chapter").is_visible_in_tree() and hud.get_node("ToolStrip").is_visible_in_tree() and p._dialogue.is_visible_in_tree())
	mark("sky",{"text":text,"header":facts.header,"count":msg.visible_characters,"total":msg.get_total_character_count(),"feedback":p._ui.feedback.visible})
	if step()=="s01_01a.sob/line-13" and checks.clean:await capture("sky")
	var prev=hud.get_node("PreviousChoice")
	var next=hud.get_node("NextChoice")
	var menu=hud.get_node("QuickMenu")
	check("locked",prev.disabled and next.disabled and not menu.disabled)
	tap(menu)
	await wait_ms(350)
	check("quick_menu",p._ui.sidebar._target_open)
	p._ui.close_sidebar()
	await wait_ms(350)
	tap(p._ui.actions._buttons[9])
	await wait_ms(210)
	check("hidden",not hud.is_visible_in_tree() and not p._dialogue.is_visible_in_tree())
	send_key(KEY_ENTER)
	await wait_ms(320)
	check("restored",hud.is_visible_in_tree() and p._dialogue.is_visible_in_tree() and step()=="s01_01a.sob/line-13")


const Book=preload("res://flowchart/flow_library.gd")
const KEYS=["asuka","kyo","hiyoko","naru","ai","kobato","misaki"]

func correct(image,key):
	return image is TextureRect and image.is_visible_in_tree() and image.texture==Book.art(key) and image.material==null and image.stretch_mode==TextureRect.STRETCH_KEEP_ASPECT_CENTERED

func sticker_count(node):
	var seen=[]
	for c in node.find_children("*","TextureRect",true,false):
		if not c.is_visible_in_tree():continue
		for key in KEYS:
			if correct(c,key) and not seen.has(key):seen.append(key)
	return seen

func clear_pointer():
	motion(Vector2(1273,523))
	await wait_ms(420)

func sticker():
	while not is_instance_valid(p) or not p.is_node_ready() or not p._title_data_initialized:await get_tree().process_frame
	await wait_ms(300)
	check("setup",p._available and p.request_age_mode(true) and p.all_ages_enabled() and p.progress_mode_state().active=="personal")
	if not checks.setup:return
	tap(title.get_node("Artwork/Menu/Button4"))
	await wait_ms(650)
	var nav=p._navigation
	var flow=nav._flow_screen
	check("flow",flow and flow.is_open() and p._overlay==nav)
	if not checks.flow:return
	await clear_pointer()
	check("default_page",flow.active_page_id()=="common")
	if mode=="mip":
		await mipmaps(flow)
		return
	if checks.default_page:await capture("flow")
	for key in KEYS:
		var btn=flow._route_buttons[key]
		check("route_"+key,sticker_count(btn)==[key] and not btn.disabled)
	var guide=flow._guide_button
	check("guide_enabled",not guide.disabled)
	tap(guide)
	await wait_ms(310)
	await clear_pointer()
	var sheets=flow._sheets
	check("guide",sheets.visible and sheets.mode=="Guide" and sheets._ring_buttons.size()==8)
	if checks.guide:
		await capture("guide")
		facts.wheel=sticker_count(sheets._ring)
		check("wheel",facts.wheel.size()==7)
		for id in KEYS:
			if not sheets.visible:
				tap(guide)
				await wait_ms(260)
			var pick=sheets._ring.get_node_or_null("Hero_"+id)
			if not pick:check("pick_"+id,false);break
			if id=="asuka":
				motion(pick.get_global_transform_with_canvas()*(pick.size*.5))
				await wait_ms(280)
				check("hover_asuka",pick.is_hovered() and pick.get_meta("aim",false) and "明日香" in sheets._hero_name.text and sheets._hero.is_visible_in_tree())
				if checks.hover_asuka:await capture("asuka")
			tap(pick)
			await wait_ms(260)
			check("pick_"+id,not sheets.visible and nav.flow_guide_hero()==id and correct(flow._target_hero,id))
		await clear_pointer()
		await capture("chosen")
	for key in ["asuka","kyo"]:
		tap(flow._route_buttons[key])
		await wait_ms(330)
		check("switch_"+key,flow.active_page_id()==key and flow._route_buttons[key].get_meta("selected",false))
		if key=="kyo":await flow_edge(flow._route_buttons[key])
	tap(flow.get_node("ReturnButton"))
	await wait_ms(470)
	check("flow_back",p._overlay==null and title.is_visible_in_tree())
	if not checks.flow_back:return
	tap(title.get_node("Artwork/Menu/Button6"))
	await wait_ms(570)
	var pref=p._ui.preferences
	if not pref.is_visible_in_tree():check("preferences",false);return
	tap(pref._tabs[4])
	await wait_ms(430)
	await clear_pointer()
	facts.voices=sticker_count(pref._pages[4])
	check("voice",pref._active==4 and facts.voices.size()==7)
	if pref._active==4:await capture("voices")
	pref.cancel()
	await wait_ms(520)
	tap(title.get_node("Artwork/Menu/Button5"))
	await wait_ms(550)
	var album=p._ui.gallery
	check("cg_locked",album.is_visible_in_tree() and album._all_ages and album._tab=="cg" and album._items.all(func(row):return row.variants.is_empty()))
	if checks.cg_locked:
		facts.gallery=sticker_count(album._content)
		check("gallery",facts.gallery.size()==7)
		await clear_pointer()
		await capture("gallery")
		for child in album._content.get_children():
			if child is Button and child.accessibility_name=="结局鉴赏":
				tap(child)
				break
		await clear_pointer()
		if album._tab=="shelf" and album._shelf=="":await capture("endings")


func flow_edge(b):
	# Only inspect the left edge of the selected route on an empty all-ages profile.
	# No gallery pixels are accessed. Never save an image from this probe.
	if not p.all_ages_enabled() or p.progress_mode_state().active!="personal" or p._overlay!=p._navigation:return
	await RenderingServer.frame_post_draw
	var r=b.get_global_rect()
	var pixels=get_tree().root.get_texture().get_image()
	var found=Rect2i()
	var n=0
	for x in range(-7,11):
		for y in range(-4,int(b.size.y)+4):
			var c=pixels.get_pixel(int(r.position.x)+x,int(r.position.y)+y)
			if c.r>.52 and c.r>c.g*1.5 and c.r>c.b*1.35:
				if n==0:found=Rect2i(x,y,1,1)
				else:found=found.merge(Rect2i(x,y,1,1))
				n+=1
	facts.kyo={"box":str(r),"stripe":[found.position.x,found.position.y,found.size.x,found.size.y],"pixels":n,"focused":b.has_focus()}
	mark("kyo",facts.kyo.duplicate())
	check("flow_stripe",found==Rect2i(0,0,5,60) and n==found.get_area())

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
	await clear_pointer()
	await capture("school")
	facts.target_frames=frames.size()
	while Time.get_ticks_msec()<until and step()!="s01_02a.sob/line-101":
		if p._state.get("kind")=="line":
			send_key(KEY_ENTER)
		await wait_ms(220)
	await wait_ms(400)
	stage=""
	check("followup",step()=="s01_02a.sob/line-101")
	if checks.followup:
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
	check("visibility",hidden==0 and flips.is_empty())
	if checks.followup:await asuka_log()

func asuka_log():
	var ctrl=InputEventKey.new()
	ctrl.keycode=KEY_CTRL
	ctrl.physical_keycode=KEY_CTRL
	ctrl.pressed=true
	get_tree().root.push_input(ctrl,true)
	var deadline=Time.get_ticks_msec()+58000
	while Time.get_ticks_msec()<deadline and step().begins_with("s01_02a.sob/") and p._state.get("kind") not in ["choice","blocked"]:
		if p._state.get("kind")=="line" and int(step().get_slice("line-",1))>=915:break
		await get_tree().process_frame
	ctrl.pressed=false
	get_tree().root.push_input(ctrl,true)
	await wait_ms(490)
	facts.stop=step()
	check("classroom",step().begins_with("s01_02a.sob/line-") and int(step().get_slice("line-",1)) in range(907,939))
	if not checks.classroom:return
	tap(p._ui.actions._buttons[4])
	await wait_ms(650)
	await clear_pointer()
	var logs=p._navigation._speech_log
	check("log",p._overlay==p._navigation and logs.is_visible_in_tree())
	if not checks.log:return
	var visible=false
	for item in logs._window.values():
		if item.entry.get("speaker","")!="明日香":continue
		var a=item.row.get_node_or_null("Avatar")
		if correct(a,"asuka"):
			var r=a.get_global_rect()
			mark("avatar",{"box":str(r)})
			if r.position.y>100 and r.end.y<890:visible=true
	check("log_asuka",visible)
	if visible:await capture("log")

func to_fifth():
	var limit=Time.get_ticks_msec()+8000
	while step()!="s01_01a.sob/line-17" and Time.get_ticks_msec()<limit:
		send_key(KEY_ENTER)
		await wait_ms(130)
	check("fifth",step()=="s01_01a.sob/line-17" and "僕(boku)" in p._ui.reader.pages.full())

func wait_age(ts,age):
	while Time.get_ticks_msec()-ts<age:await get_tree().process_frame

func inspect_note():
	await to_fifth()
	var note=p.get_node_or_null("Story/ReadingNote")
	if not checks.fifth or not note:check("note_instance",false);return
	var ts=note.shown_at
	var body=note.get_node("Body")
	var label=body.text
	var uid=note.get_instance_id()
	facts.first=ts
	await wait_age(ts,400)
	check("fifth_auto",note.is_visible_in_tree() and body.text==p._ui.actions._hint and "僕" in label and note.modulate.a>.98)
	var limit=Time.get_ticks_msec()+1540
	while step()=="s01_01a.sob/line-17" and Time.get_ticks_msec()<limit:
		send_key(KEY_ENTER)
		await wait_ms(120)
	check("advance",step()=="s01_01a.sob/line-19" and note.shown_at==ts and note.is_visible_in_tree() and body.text==label)
	await wait_age(ts,3270)
	facts.after_3s=Time.get_ticks_msec()-ts
	check("visible_past_3s",note.shown_at==ts and note.is_visible_in_tree() and note.modulate.a>.99 and body.text==label)
	if not checks.visible_past_3s:return
	mark("past_three",{"age":facts.after_3s,"location":step()})
	if mode=="verify":
		await expiry(note,ts,true)
		check("no_input_after_expiry",step()=="s01_01a.sob/line-19" and not p.has_node("SystemSheet"))
		return
func expiry(note,ts,entering):
	await wait_age(ts,6500)
	check("hold_6_5s",note.shown_at==ts and note.is_visible_in_tree() and note.modulate.a>.99)
	while Time.get_ticks_msec()<ts+7900 and note.is_visible_in_tree():await get_tree().process_frame
	facts.retired=Time.get_ticks_msec()-ts
	check("expires_7s",not note.is_visible_in_tree() and facts.retired>=7000 and facts.retired<7200 and note.shown_at<0)
	var subset=frames.filter(func(row):return row[0]==ts)
	facts.samples=subset.size()
	var rise=false
	var leave=false
	var gaps=0
	var prev=-1
	for row in subset:
		if prev>=0 and row[4]!=prev+1:gaps+=1
		if row[1]<250 and row[2]>0 and row[2]<1:rise=true
		if row[1]>6640 and row[2]>0 and row[2]<1:leave=true
		prev=row[4]
	facts.gaps=gaps
	if entering:check("fade_in",rise)
	check("fade_out",leave)
	check("continuous",gaps==0 and subset.size()>30)
	mark("expiry",facts.duplicate())



var received=[]
func verify_states():
	if not checks.story_started:return
	await wait_ms(2600)
	await clear_pointer()
	var hud=p.get_node("Story/ChoiceJumps")
	var prev=hud.get_node("PreviousChoice")
	var next=hud.get_node("NextChoice")
	var exit_button=hud.get_node("EndReplay")
	var menu=hud.get_node("QuickMenu")
	var ui=p._ui.actions
	facts.method="Synthetic control inputs enabled on first story line only. No progression or replay data loaded."
	var spacing=[next.position.x-prev.position.x-prev.size.x,menu.position.x-next.position.x-next.size.x]
	facts.gaps_px=spacing
	check("spacing",spacing[0]==spacing[1] and spacing[1]>0)
	p.set_process(false)
	ui.set_choice_jump_enabled(true,true,true,true)
	ui.choice_jump_requested.connect(func(delta):received.append(delta))
	prev.grab_focus()
	motion(next.get_global_transform_with_canvas()*(next.size*.5))
	await wait_ms(180)
	check("active",prev.is_visible_in_tree() and next.is_visible_in_tree() and not prev.disabled and not next.disabled)
	check("hover_focus",prev.has_focus() and next.is_hovered())
	if checks.active:await capture("active")
	tap(prev)
	await wait_ms(90)
	tap(next)
	await wait_ms(120)
	facts.choice_signals=received
	check("signals",received==[-1,1] and step()=="s01_01a.sob/line-13")
	ui.set_context("奈落往事",true,"",false,false,"line")
	await clear_pointer()
	check("replay",exit_button.is_visible_in_tree() and not exit_button.disabled and menu.is_visible_in_tree() and not prev.is_visible_in_tree() and not next.is_visible_in_tree() and exit_button.get_global_rect().end.x<menu.get_global_rect().position.x)
	if checks.replay:await capture("replay")
	ui.set_context("序章",false,"",false,false,"line")
	p.set_process(true)
	await wait_ms(160)
	check("disabled_again",prev.disabled and next.disabled and not exit_button.is_visible_in_tree())
	await inspect_note()


func find_image(node,key):
	for c in node.find_children("*","TextureRect",true,false):
		if correct(c,key):return c
	return null

func mipmaps(flow):
	facts.driver=RenderingServer.get_current_rendering_driver_name()
	facts.adapter=RenderingServer.get_video_adapter_name()
	facts.method=RenderingServer.get_current_rendering_method()
	facts.textures={}
	await RenderingServer.frame_post_draw
	for key in KEYS:
		var pic=find_image(flow._route_buttons[key],key)
		check("binding_"+key,pic and pic.texture_filter==CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS)
		if not pic:continue
		var tex=pic.texture
		var image=tex.get_image()
		var direct=RenderingServer.texture_2d_get(tex.get_rid())
		var detail={"class":tex.get_class(),"tex_mips":tex.has_mipmaps(),"image_mips":image.has_mipmaps(),"levels":image.get_mipmap_count(),"rid_levels":direct.get_mipmap_count() if direct!=null else -1,"dimensions":[tex.get_width(),tex.get_height()],"filter":pic.texture_filter}
		facts.textures[key]=detail
		mark("gpu",detail.merged({"key":key}))
		check("chain_"+key,image.has_mipmaps() and detail.levels>0 and detail.rid_levels==detail.levels)
	tap(flow._guide_button)
	await wait_ms(350)
	await RenderingServer.frame_post_draw
	for key in KEYS:
		var pick=flow._sheets._ring.get_node_or_null("Hero_"+key)
		var pic=find_image(pick,key) if pick else null
		check("wheel_binding_"+key,pic and pic.texture_filter==CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS and pic.texture.get_rid()==Book.art(key).get_rid())
