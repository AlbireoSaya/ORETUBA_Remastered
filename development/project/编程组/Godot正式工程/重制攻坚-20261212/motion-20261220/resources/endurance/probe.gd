extends Node
## Standalone observer autoloaded from a private host. Never instantiate a motion service here.
const IDS := ["","asu21","nar13","mis74a"]
const PHASES := ["boot","title_wait","title_hold","controls","cancel_wait","resume","body_hold","return","post_cancel"]
const WIDTH := 8
const CAP := 40000
var rootdir := OS.get_environment("ENDURANCE_ROOT").replace("\\","/").simplify_path()
var suite := OS.get_environment("ENDURANCE_CASE")
var cycles := int(OS.get_environment("ENDURANCE_COUNT"))
var intro := suite == "intro-low"
var low := suite != "pair-off"
var game
var bridge
var panel
var ui
var rows := PackedInt64Array()
var n := 0
var round_id := 0
var phase := 0
var done := false
var ready_gate := false
var seen := ""
var seen_id := 0
var seen_texture := 0
var captured := {}
var first_duet := 0
var page_watch := []
var retired := []
var waits := []
var samples := []
var latest_sample := 0
var actions := []
var deadline := 0
var t0 := 0
var unix0 := 0.0
var hook_us := 0
var expected_line := "s01_01a.sob/line-13" if intro else "s01_02a.sob/line-938"
var pins: Dictionary
var resource
var actor
var title

func _enter_tree():
	var user := OS.get_user_data_dir().replace("\\","/").simplify_path()
	var exe := OS.get_executable_path().replace("\\","/").simplify_path()
	if not rootdir.begins_with("X:/") or not rootdir.contains("/Wingless-FullMotion-20261219/formal/resources/endurance/") or user!=rootdir.path_join("roaming/Wingless/Candidate-20261212-RC02") or exe!=rootdir.path_join("host/Wingless.exe") or DisplayServer.get_name()!="Windows" or AudioServer.get_driver_name()!="Dummy" or not OS.has_feature("template_release") or FileAccess.file_exists("res://__diagnostic__/not_for_release.json") or not OS.get_cmdline_user_args().is_empty() or OS.has_environment("WINGLESS_FORMAL_TEST_PROFILE"):
		get_tree().quit(9)
		return
	process_mode=Node.PROCESS_MODE_ALWAYS
	t0=Time.get_ticks_usec()
	unix0=Time.get_unix_time_from_system()
	deadline=t0+int(OS.get_environment("ENDURANCE_SECONDS"))*1000000
	if not suite in ["pair-low","pair-off","intro-low"] or cycles!=8 or deadline<=t0 or deadline>t0+235000000:
		get_tree().quit(9)
		return
	var fp:=FileAccess.open(rootdir.path_join("pid.txt"),FileAccess.WRITE)
	if fp==null:
		get_tree().quit(9)
		return
	fp.store_string(str(OS.get_process_id()))
	fp.close()
	rows.resize(CAP*WIDTH)
	pins=JSON.parse_string(OS.get_environment("ENDURANCE_PINS"))
	if pins.size()<12:
		finish("runtime identifiers")
		return
	for path in pins:
		if FileAccess.get_sha256("res://"+path)!=pins[path]:
			finish("runtime drift")
			return
	get_tree().node_added.connect(added)
	RenderingServer.frame_post_draw.connect(draw)
	call_deferred("drive")

func added(node):
	if node.scene_file_path=="res://formal/player.tscn":
		game=node
		get_tree().node_added.disconnect(added)

func _process(_delta):
	if not done and deadline>0 and Time.get_ticks_usec()>deadline:
		finish("time limit "+PHASES[phase])

func finish(reason:String=""):
	if done:
		return
	done=true
	var data={"ok":reason.is_empty(),"error":reason,"pid":OS.get_process_id(),"case":suite,
		"start_us":t0,"start_unix":unix0,"end_us":Time.get_ticks_usec(),"end_unix":Time.get_unix_time_from_system(),
		"frames":n,"cols":WIDTH,"scenes":IDS,"phases":PHASES,"round":round_id,"actions":actions,
		"samples":samples,"hook_us":hook_us,"pending_refs":waits.size(),"unclaimed_layers":captured.size(),"releases":retired,"pins":pins}
	var f:=FileAccess.open(rootdir.path_join("frames.bin"),FileAccess.WRITE)
	if f!=null:
		rows.resize(n*WIDTH)
		f.store_buffer(rows.to_byte_array())
		f.close()
	var out:=FileAccess.open(rootdir.path_join("result.json"),FileAccess.WRITE)
	if out!=null:
		out.store_string(JSON.stringify(data,"",false,true))
		out.close()
	get_tree().quit(0 if reason.is_empty() else 1)

func mark(label:String,details={}):
	actions.append([Time.get_ticks_usec(),round_id,n,label,details])

func state():
	if not game._playing:
		return ""
	if game._state.get("kind")!="line" or game._overlay!=null or game._h12_chapter.visible:
		return ""
	if not game._message.is_visible_in_tree() or game._message.visible_characters==0 or game._message.text.is_empty():
		return ""
	var ref:Dictionary=game._reference(game._state)
	return str(ref.get("scene",""))+"/"+str(ref.get("step",""))

func menu():
	if not is_instance_valid(game) or not game.is_node_ready() or not game._title_data_initialized or not game._available or game._progress_modes.busy:
		return false
	var nav=game.get_node_or_null("Title/Artwork/Menu/Button2")
	var busy=game._title.has_method("startup_notice_active") and game._title.startup_notice_active()
	return not game._playing and game._overlay==null and not game._confirm.visible and not game.has_node("SystemSheet") and is_instance_valid(nav) and nav.is_visible_in_tree() and not nav.disabled and not busy

func stats():
	if not is_instance_valid(resource):
		resource=bridge.get_node_or_null("resources")
	return resource.stats() if is_instance_valid(resource) else {}

func sample(label:String):
	var t:=Time.get_ticks_usec()
	var b:Dictionary=bridge.snapshot()
	var r:Dictionary=stats()
	var v:=RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_VIDEO_MEM_USED)
	var z:=RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TEXTURE_MEM_USED)
	var s={"label":label,"t":t,"unix":Time.get_unix_time_from_system(),"round":round_id,"frame":n,
		"phase":PHASES[phase],"visible":seen,"line":state(),"bridge":b,"assets":r,
		"nodes":get_tree().get_node_count(),"textures":z,"video":v,"focus":get_window().has_focus(),
		"window":str(get_window().size),"viewport":str(get_window().get_visible_rect().size),
		"fps_cap":Engine.max_fps,"vsync":DisplayServer.window_get_vsync_mode(),"unreleased":waits.size()}
	if not is_instance_valid(title):
		title=bridge.get_node_or_null("title")
	if is_instance_valid(title):
		s["title"]=title.snapshot()
	if not is_instance_valid(actor):
		actor=bridge.get_node_or_null("actors")
	if is_instance_valid(actor):
		var actors=[]
		for entry in actor.snapshot().actors:
			actors.append([str(entry.get("character_id","")),str(entry.get("id","")),str(entry.get("mode","")),entry.get("ready",false)])
		s["actors"]=actors
	var stage=game._presentation._stage
	if is_instance_valid(stage) and game._playing:
		var keys=[]
		for i in stage._sprite_data:
			var path=str(stage._sprite_data[i].get("asset",{}).get("asset_key",""))
			if path.contains(":CHR.LPK/"):
				keys.append(path)
		s["stage"]=keys
	var cat=game._presentation._catalog
	if is_instance_valid(cat) and is_instance_valid(cat._pictures):
		var pics=cat._pictures
		s["base_cache"]=[cat._textures.size(),pics._textures.size(),pics._recent.size(),pics._composition_base_bytes]
	samples.append(s)
	if r.get("peak",0)>8388608 or r.get("failures",0)!=0 or r.get("rejected",0)!=0:
		finish("resource fault or overshoot")
	return s

func retire(t,group,old,items):
	for entry in items:
		waits.append([t,round_id,group,old,entry[0],entry[1]])

func releases(t):
	for i in range(waits.size()-1,-1,-1):
		var w=waits[i]
		if w[5].get_ref()==null:
			retired.append([w[0],t,w[1],w[2],w[3],w[4]])
			waits.remove_at(i)
		elif t-w[0]>3500000:
			finish("live after release "+str(w[2])+" "+str(w[4]))
			return

func remember_layer(part):
	# Painting.prepare clears the source dictionary before showing the page.
	# Capture only weak references at attachment, before the shader handoff.
	if not str(part.name).begins_with("MotionPainting") or part.get_script()==null or part.get_script().resource_path!="res://motion/title/painting.gd":
		return
	var id=part.get_instance_id()
	if captured.has(id) or id==seen_id or part._textures.is_empty():
		return
	var refs=[]
	if part._page=="asu21":
		for tex in part._textures.values():
			refs.append(["texture",weakref(tex)])
	captured[id]=refs

func stage_pair():
	var stage=game._presentation._stage
	if not is_instance_valid(stage):
		return false
	var mask:=0
	for key in stage._sprite_data:
		var node=stage._sprite_nodes.get(key)
		if not is_instance_valid(node) or not node.is_visible_in_tree() or node.modulate.a<=0 or node.texture==null:
			continue
		var path=str(stage._sprite_data[key].get("asset",{}).get("asset_key","")).to_lower()
		if path=="ot:chr.lpk/asu08d.elg":
			mask |= 1
		elif path=="ot:chr.lpk/kaz01b.elg":
			mask |= 2
	return mask==3

func draw():
	if done:
		return
	var t:=Time.get_ticks_usec()
	if n>=CAP:
		finish("frame capacity")
		return
	var current:=""
	var shown_node
	var count:=0
	var line:=""
	var playing:=false
	var worker:=false
	var pending:=false
	if is_instance_valid(game) and game.is_node_ready():
		var live_panel=game.get_node_or_null("Title")
		if is_instance_valid(live_panel) and (not is_instance_valid(panel) or panel!=live_panel):
			panel=live_panel
			if not panel.child_entered_tree.is_connected(remember_layer):
				panel.child_entered_tree.connect(remember_layer)
		if is_instance_valid(panel):
			for part in panel.get_children():
				if str(part.name).begins_with("MotionPainting"):
					remember_layer(part)
				if not part is CanvasItem or not part.is_visible_in_tree():
					continue
				if part.has_meta("title_id") or str(part.name).begins_with("MotionPainting"):
					count+=1
					current=str(part.get_meta("title_id","?"))
					shown_node=part
		playing=game._playing
		if current!="" and (not game._title_data_initialized or playing or not intro or current not in IDS or current!=game._ui.values.get("motion_title","") or game._progress_modes.busy):
			finish("stale or unapproved title "+current)
			return
		if count>1:
			finish("overlapping title layers")
			return
		if ready_gate:
			if not game.all_ages_enabled():
				finish("rating")
				return
			line=state()
			if line!="" and line!=expected_line:
				finish("changed ordinary scene")
				return
			if not intro and round_id>0 and line==expected_line and first_duet!=round_id and stage_pair():
				first_duet=round_id
				mark("duet_draw",t)
			if not is_instance_valid(resource):
				resource=bridge.get_node_or_null("resources")
			if is_instance_valid(resource):
				worker=resource._job!=null
				pending=resource._ticket>=0
	if current!=seen or (current!="" and seen_id!=shown_node.get_instance_id()):
		if not page_watch.is_empty():
			retire(t,"page",seen,page_watch)
			page_watch.clear()
		if current!="":
			if shown_node._page!=current or not is_instance_valid(shown_node._art):
				finish("invalid title backing")
				return
			seen_id=shown_node.get_instance_id()
			seen_texture=shown_node._art.get_instance_id()
			page_watch.append(["node",weakref(shown_node)])
			if current=="asu21" and captured.get(seen_id,[]).size()!=3:
				finish("unobserved title handoff")
				return
			page_watch.append_array(captured.get(seen_id,[]))
			captured.erase(seen_id)
		else:
			seen_id=0
			seen_texture=0
		mark("visibility",[seen,current,seen_id,seen_texture])
		seen=current
	if not waits.is_empty():
		releases(t)
	if done:
		return
	var i:=n*WIDTH
	rows[i]=t
	rows[i+1]=round_id
	rows[i+2]=phase
	rows[i+3]=IDS.find(current)
	rows[i+4]=int(playing)
	rows[i+5]=int(line!="")
	rows[i+6]=int(worker)
	rows[i+7]=int(pending)
	n+=1
	if ready_gate and t>=latest_sample:
		sample("periodic")
		latest_sample=t+1000000
	hook_us+=Time.get_ticks_usec()-t

func until(predicate:Callable,ms:int=6500):
	var stop:=Time.get_ticks_msec()+ms
	while not done and Time.get_ticks_msec()<stop:
		if predicate.call():
			return true
		await get_tree().process_frame
	return not done and predicate.call()

func wait_ms(ms):
	if not done:
		await get_tree().create_timer(float(ms)/1000.0).timeout

func click(control):
	if done:
		return false
	if not is_instance_valid(control) or not control.is_visible_in_tree() or (control is BaseButton and control.disabled):
		finish("unavailable control "+PHASES[phase])
		return false
	var v=control.get_viewport()
	var xy=control.get_global_transform_with_canvas()*(control.size*.5)
	var move:=InputEventMouseMotion.new()
	move.position=xy
	move.global_position=xy
	v.push_input(move,true)
	for down in [true,false]:
		var e:=InputEventMouseButton.new()
		e.position=xy
		e.global_position=xy
		e.pressed=down
		e.button_index=MOUSE_BUTTON_LEFT
		e.button_mask=MOUSE_BUTTON_MASK_LEFT if down else 0
		v.push_input(e,true)
	return true

func confirm():
	await wait_ms(390)
	if done:
		return
	if game.has_node("SystemSheet"):
		click(game.get_node("SystemSheet").accept)
	elif game._confirm.visible:
		click(game._confirm.get_ok_button())

func nav(i):
	return panel.get_node("Artwork/Menu/Button"+str(i))

func displayed(target):
	return menu() and seen==target and (not intro or (is_instance_valid(title) and not title.snapshot().paused))

func steady(target,ms):
	phase=1
	if not await until(func():return displayed(target),13500):
		finish("no visible page "+target)
		return false
	phase=2
	await wait_ms(ms)
	if done:
		return false
	if not displayed(target) or not waits.is_empty():
		finish("unstable title")
		return false
	var s=sample("title_"+target)
	var r:Dictionary=s.assets
	if r.get("pending",0)!=0 or r.get("worker_count",0)!=0 or r.get("held_title",0)!=0 or r.get("bytes",0)!=0 or s.bridge.active.actors!=0 or s.bridge.active.events!=0:
		finish("retained work at title")
		return false
	return not done

func partial_refs(refs):
	for tex in resource._out.values():
		refs.append(["partial",weakref(tex)])

func change(target,cancelling):
	phase=3
	var old=-1
	var refs=[]
	if cancelling:
		if not is_instance_valid(resource) or resource._ticket<0 or resource._job==null:
			finish("no outstanding job")
			return false
		old=resource._ticket
		refs.append(["job",weakref(resource._job)])
		mark("intercept",[old,resource._job.done(),resource.stats()])
	if not click(nav(6)):return false
	if not await until(func():return game._overlay==game._settings and ui.is_visible_in_tree()):
		finish("settings")
		return false
	await wait_ms(340)
	if ui._active!=0:
		if not click(ui._tabs[0]):return false
		await wait_ms(260)
	var row=ui._pages[0].find_child("motion_title",true,false)
	if not is_instance_valid(row) or not click(row.get_node_or_null("TitleChoice")):
		finish("title row")
		return false
	if not await until(func():return game.has_node("SystemSheet")):
		finish("choice sheet")
		return false
	await wait_ms(280)
	var panel_choice=game.get_node("SystemSheet").card.get_node_or_null("Title_"+target)
	if cancelling:
		if resource._ticket!=old or seen=="nar13":
			finish("ticket was already published")
			return false
		partial_refs(refs)
		sample("before_cancel")
		retire(Time.get_ticks_usec(),"cancel","nar13",refs)
		mark("cancel",[old,resource.stats()])
	else:
		mark("select",target)
	if not click(panel_choice):return false
	if not await until(func():return game._ui.values.motion_title==target and not game.has_node("SystemSheet")):
		finish("selection did not apply")
		return false
	if cancelling:
		if resource._ticket==old:
			finish("ticket not cancelled")
			return false
		phase=8
		sample("cancel_applied")
		if not await until(func():return waits.is_empty() and resource._job==null,3200):
			finish("cancel did not drain")
			return false
		sample("cancel_drained")
		await wait_ms(740)
		sample("cancel_quiet")
	else:
		await wait_ms(260)
	mark("close",target)
	if not click(ui.get_node_or_null("Back")):return false
	if not await until(menu):
		finish("settings still open")
		return false
	return true

func cycle():
	if intro:
		if not await change("nar13",false):return false
		phase=4
		var partial=round_id%2==0
		if not await until(func():return resource._ticket>=0 and resource._job!=null and (not partial or not resource._out.is_empty()),5000):
			finish("pending page not observed")
			return false
		if not await change("mis74a",true):return false
		if not await steady("mis74a",1300):return false
		if not await change("asu21",false):return false
		if not await steady("asu21",1450):return false
	phase=5
	mark("enter")
	if not click(nav(2)):return false
	await confirm()
	if not await until(func():return state()==expected_line,17500):
		finish("ordinary scene unavailable")
		return false
	phase=6
	await wait_ms(2800 if intro else 4800)
	if done:return false
	var snap=sample("body")
	if not seen.is_empty() or state()!=expected_line or not waits.is_empty() or snap.assets.get("worker_count",0)!=0:
		finish("stale title on story")
		return false
	phase=7
	mark("home")
	if not click(game._ui.actions._buttons[10]):return false
	await confirm()
	if not await until(menu,15000):
		finish("no return")
		return false
	mark("menu")
	if not await steady("asu21" if intro else "",2700 if intro else 3700):return false
	sample("rest")
	return true

func drive():
	if not await until(menu,27000):
		finish("startup")
		return
	ui=game._ui.preferences
	bridge=game.get_node_or_null("MotionBridge")
	if not is_instance_valid(bridge) or not game.all_ages_enabled() or str(game.progress_mode_state().active)!=("cleared" if intro else "personal"):
		finish("wrong profile")
		return
	if game._ui.values.motion_quality!=("low" if low else "off") or game._ui.values.motion_title!=("asu21" if intro else "auto"):
		finish("wrong settings")
		return
	ready_gate=true
	sample("initial")
	if not await steady("asu21" if intro else "",1600):return
	for i in cycles:
		round_id=i+1
		mark("begin")
		if not await cycle():return
		mark("end")
	finish()
