extends Node
var out = OS.get_environment("F6_OUT").replace("\\","/").simplify_path()
var mode = OS.get_environment("F6_MODE")
var events
var checks = {}
var facts = {}
var p
var title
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
	if "/F6/tests/" not in out or user!=out.path_join("roaming/Wingless/Candidate-20261212-RC02") or DisplayServer.get_name()!="Windows" or not OS.has_feature("template_release"):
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
	if Time.get_ticks_msec()>65000:
		check("timeout",false)
		finish()
		return
	if not is_instance_valid(p) or not p.is_node_ready():return
	if p._playing:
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
	await opening_note()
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
	await inspect_note()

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
	if mode=="natural":
		await expiry(note,ts,true)
		check("no_input_after_expiry",step()=="s01_01a.sob/line-19" and not p.has_node("SystemSheet"))
		return
	var q=note.get_node("Question")
	check("question_visible",q is Button and q.is_visible_in_tree() and not q.disabled)
	tap(q)
	await wait_ms(320)
	var sheet=p.get_node_or_null("SystemSheet")
	check("original_detail",sheet and sheet.is_visible_in_tree() and sheet.card.get_node("Body").text==label and step()=="s01_01a.sob/line-19")
	if not checks.original_detail:return
	var headings=[]
	for item in sheet.card.get_children():
		if item is Label and item.text in ["僕","boku"]:headings.append(item.text)
	check("heading",headings==["僕","boku"])
	tap(sheet.cancel)
	await wait_ms(300)
	check("dismiss",not p.has_node("SystemSheet") and step()=="s01_01a.sob/line-19")
	facts.exposed_after_dismiss=note.is_visible_in_tree()
	var state=p.current_state().duplicate(true)
	var reader=p._ui.reader
	var replacement=reader.Notes.NOTES["OT/s03_15b.sob/line-295"]
	state["annotation"]=replacement
	if state.has("line"):state.line["annotation"]=replacement
	reader.state_changed(state)
	var second=note.shown_at
	facts.second=second
	await wait_age(second,300)
	check("replacement",second>ts+3000 and second<ts+6500 and note.get_instance_id()==uid and body.text==replacement and note.is_visible_in_tree() and p._story.find_children("ReadingNote*","Control",false,false).size()==1)
	reader.state_changed(state)
	check("same_not_reset",note.shown_at==second)
	await wait_age(ts,7300)
	facts.past_original=Time.get_ticks_msec()-ts
	check("new_survives",note.is_visible_in_tree() and note.shown_at==second and note.modulate.a>.99 and body.text==replacement)
	mark("replacement_survives",{"old":facts.past_original,"current":Time.get_ticks_msec()-second})
	await expiry(note,second,false)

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

