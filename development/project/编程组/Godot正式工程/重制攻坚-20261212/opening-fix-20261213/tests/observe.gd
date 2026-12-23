extends Node
var out
var title
var start
var mode = OS.get_environment("CASE_MODE")
var folder = OS.get_environment("CASE_DIR")
var seen = {}
var last = ""
var first = ""
var tick = 0

func mark(key,data={}):
	seen[key]=tick
	data.merge({"key":key,"ms":Time.get_ticks_msec(),"frame":Engine.get_process_frames()})
	out.store_line(JSON.stringify(data))
	out.flush()

func send(key,action):
	if key in seen:return
	mark(key,{"action":action})
	var file = FileAccess.open(folder.path_join("commands").path_join(key),FileAccess.WRITE)
	file.store_string(action)
	file.close()

func _enter_tree():
	out=FileAccess.open(folder.path_join("events.jsonl"),FileAccess.WRITE)
	mark("boot",{"user":OS.get_user_data_dir(),"pid":OS.get_process_id()})
	get_tree().node_added.connect(added)
	RenderingServer.frame_post_draw.connect(drawn)

func added(n):
	if n.scene_file_path=="res://formal/title_startup.tscn":
		title=n.get_node("Title")
		n.ready.connect(started)
	if n.scene_file_path=="res://formal/player.tscn":
		mark("player")
		n.presentation_completed.connect(receipt)

func started():
	start=title.get_node("Artwork/Menu/Button1")
	start.pressed.connect(func():mark("pressed"))

func receipt(r):
	mark("receipt",{"status":r.get("status"),"ok":r.get("ok"),"pcs":r.get("source_opening_pcs",[]),"stages":r.get("source_opening_stage_pcs",[]),"breaks":r.get("source_opening_input_breaks",[])})

func movie_done(r):
	mark("movie_done",{"status":r.get("status"),"ok":r.get("ok"),"cancel":r.get("cancel_input"),"seen":r.get("old_G0_movie_seen"),"frames":r.get("texture_submissions"),"fps":r.get("observed_texture_fps"),"first_frame_ms":r.get("first_frame_ms")})

func drawn():
	tick=Time.get_ticks_msec()
	if tick>({"video":285000,"natural":700000,"rule":100000}.get(mode,51000)):
		mark("timeout")
		get_tree().quit(3)
		return
	if not is_instance_valid(start):return
	var p=title.get_parent()
	var early=p.has_method("_try_opening")
	if title.has_method("startup_notice_active") and title.startup_notice_active():
		send("notice","click 460 340")
		return
	if start.is_visible_in_tree() and not start.disabled and (mode!="postload" or (not early and p._available)):
		var xy=start.get_global_transform_with_canvas()*(start.size*0.5)
		send("start","click %s %s"%[xy.x,xy.y])
	if "down" in seen:
		if Input.is_physical_key_pressed(KEY_CTRL):
			if not "held" in seen:mark("held")
		elif "held" in seen and not "released" in seen:mark("released")
	var display=p._opening._presentation if early else p._presentation
	if not display:return
	var movie=display._movie
	if movie and movie._op_mode and movie._background and movie._background.texture and movie._background.is_visible_in_tree() and movie._bgm.stream and movie._bgm.playing:
		if not "opening" in seen:
			mark("opening",{"early":early,"seen":movie._args.get("seen")})
			movie.finished.connect(movie_done)
		var phase=str([movie._op_pcs.size(),movie._op_stages.size(),movie._op_wait_live])
		if last!=phase:
			last=phase
			mark("phase",{"pcs":movie._op_pcs.duplicate(),"stages":movie._op_stages.duplicate(),"text":movie._op_wait_live,"motion":movie._motion!=null and movie._motion.is_valid(),"held":Input.is_physical_key_pressed(KEY_CTRL),"alpha":movie._background.modulate.a,"children":movie._surface.get_child_count(),"layers":movie._op_layers.size()})
		if movie._op_wait_live and not "first_poem" in seen:mark("first_poem")
		if mode in ["early","brief"] and tick-seen.opening>=100:send("down","down")
		if not movie._op_stages.is_empty() and movie._op_stages.back()==8520:
			mark("white",{"size":str(movie._background.size),"position":str(movie._background.position),"surface":str(movie._surface.size),"sweep":movie._background.material.get_shader_parameter("sweep"),"held":Input.is_physical_key_pressed(KEY_CTRL)})
			if mode=="rule" and movie._background.material.get_shader_parameter("sweep")>0.25:send("down2","down")
		if not movie._op_stages.is_empty() and movie._op_stages.back()==8716:
			for layer in movie._op_frozen:
				if layer.texture and layer.texture.get_size()==Vector2.ONE and layer.material:
					mark("pinned",{"sweep":layer.material.get_shader_parameter("sweep"),"size":str(layer.size),"held":Input.is_physical_key_pressed(KEY_CTRL)})
			if mode=="rule":
				send("up2","up")
				if movie._op_wait_live:
					if not "continued" in seen:mark("continued",{"frozen":movie._op_frozen.size(),"held":Input.is_physical_key_pressed(KEY_CTRL)})
					if tick-seen.continued>350:send("poemskip","right 420 360")
		if mode=="rule" and movie._op_pcs.size()>=5:send("up","up")
		if "first_poem" in seen and tick-seen.first_poem>=(1150 if mode=="late" else 150):
			if mode=="right":send("poemskip","right 420 360")
			elif mode!="natural":send("down","down")
		if mode in ["release","brief"] and "held" in seen and tick-seen.held>240:
			send("up","up")
		if mode in ["release","brief"] and "released" in seen and tick-seen.released>1100:
			send("poemskip","right 420 360")
	elif "down" in seen and mode!="hold":
		send("up","up")
	if early:return
	var kind=p._state.get("kind","")
	if kind=="blocked":
		if not "blocked" in seen:
			mark("blocked",{"reason":p._state.get("reason"),"step":p._reference(p._state).get("step"),"heading":p._status_heading.text,"note":p._status_note.text})
		if tick-seen.blocked>300:get_tree().quit(2)
	if kind=="action" and p._state.get("action",{}).get("command")=="video.play" and display.movie_active():
		if not "video_started" in seen:mark("video_started")
		if mode not in ["video","natural"] and tick-seen.video_started>300:send("video","right 420 360")
	if kind=="line" and p._message.is_visible_in_tree() and p._message.text.length() and p._message.visible_characters!=0:
		if mode=="hold":send("up","up")
		var fingerprint=str(p._message.text).sha256_text()
		if first.is_empty():
			first=fingerprint
			mark("line",{"hash":first,"step":p._reference(p._state).get("step"),"read_only":p._ui.values.get("skip_read_only"),"children":movie._surface.get_child_count() if movie and movie._surface else -1})
		elif first!=fingerprint:
			if not "advanced" in seen:mark("advanced",{"hash":fingerprint,"step":p._reference(p._state).get("step")})
			if tick-seen.advanced>250:get_tree().quit(0)
		elif tick-seen.line>240:
			var i=mini(4,int((tick-seen.line)/300)+1)
			send("line"+str(i),"click 420 360")

