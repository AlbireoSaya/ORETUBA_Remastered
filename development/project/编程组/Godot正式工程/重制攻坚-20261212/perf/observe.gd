extends Node

var out: FileAccess
var title
var start
var seen := {}
var last := 0
var gaps := []
var clicked := false
var init := 0
var skip := false
var first := ""
var last_state := ""

func _enter_tree():
	out = FileAccess.open(OS.get_environment("PERF_OUT").path_join("events.jsonl"), FileAccess.WRITE)
	init = Time.get_ticks_msec()
	mark("boot", {"user": OS.get_user_data_dir(), "pid": OS.get_process_id()})
	get_tree().node_added.connect(added)
	if DisplayServer.get_name() == "headless":
		get_tree().process_frame.connect(drawn)
	else:
		RenderingServer.frame_post_draw.connect(drawn)

func added(node):
	if node.scene_file_path == "res://formal/title_startup.tscn":
		mark("startup_loaded")
		title = node.get_node("Title")
		node.ready.connect(started)
	if node.scene_file_path == "res://formal/player.tscn":
		mark("install_player")
		node.ready_to_play.connect(func():mark("ready_to_play"))
		node.state_changed.connect(state)
		node.presentation_completed.connect(receipt)

func started():
	start = title.get_node("Artwork/Menu/Button1")
	start.pressed.connect(func(): mark("pressed"))
	mark("startup_added")

func state(data):
	var kind = str(data.get("kind", ""))
	var scene = str(data.get("scene",""))
	var action = str(data.get("action",{}).get("command",""))
	mark("state:" + scene + ":" + kind + ":" + action)

func receipt(result):
	mark("receipt:" + str(result.get("status","")), {"ok":result.get("ok"), "status":result.get("status")})

func mark(key, data = {}):
	if key in seen: return
	seen[key] = Time.get_ticks_msec()
	data.merge({"key":key,"time":Time.get_unix_time_from_system(),"us":Time.get_ticks_usec(),"frame":Engine.get_process_frames()})
	out.store_line(JSON.stringify(data))
	out.flush()

func click(pos,button):
	var m = InputEventMouseMotion.new()
	m.position = pos
	m.global_position = pos
	get_tree().root.push_input(m, true)
	for down in [true,false]:
		var ev = InputEventMouseButton.new()
		ev.button_index = button
		ev.pressed = down
		ev.position = pos
		ev.global_position = pos
		ev.button_mask = (1 << (button-1)) if down else 0
		get_tree().root.push_input(ev,true)

func drawn():
	var t := Time.get_ticks_msec()
	if last: gaps.append(t-last)
	if last and t - last > 250:
		mark("stall:" + str(gaps.size()),{"ms":t-last})
	last = t
	if not is_instance_valid(start): return
	var p = title.get_parent()
	if title.has_method("startup_notice_active") and title.startup_notice_active():
		if t - init > 5000: finish(4)
		if not "notice" in seen:
			mark("notice")
			click(Vector2(460, 340),1)
		return
	if not "click" in seen and start.is_visible_in_tree() and not start.disabled:
		mark("title_draw", {"size":str(start.size),"path":str(p.name)})
		var delay := int(OS.get_environment("PERF_DELAY"))
		if t - seen.title_draw < delay: return
		mark("click")
		click(start.get_global_transform_with_canvas()* (start.size * 0.5),1)
	if not title.is_visible_in_tree(): mark("title_out")
	var early = p.has_method("_try_opening")
	if early:
		for path in p._opening._pending:
			if ResourceLoader.load_threaded_get_status(path) == ResourceLoader.THREAD_LOAD_LOADED:
				mark("loaded:"+path)
		if p._player_requested and ResourceLoader.load_threaded_get_status(p.PLAYER_SCENE)==ResourceLoader.THREAD_LOAD_LOADED:
			mark("player_scene")
	var display = p._opening._presentation if early else p._presentation
	if not early:
		mark("player")
		if p._available: mark("available")
	if display:
		var work = display._opening_preparation
		if work:
			var phase = work.data.status().phase
			if phase != last_state:
				last_state = phase
				mark("load:" + str(phase))
		var movie = display._movie
		if movie and movie._op_mode and movie._background and movie._background.texture and movie._background.is_visible_in_tree() and movie._bgm.stream and movie._bgm.playing:
			mark("opening", {"steps":movie._op_stages.duplicate(), "pc":movie._op_pcs.duplicate(),"early":early})
			if not skip and t - seen.opening >= 120:
				skip = true
				mark("skip")
				click(Vector2(420,360),2)
	if not early:
		var kind = p._state.get("kind","")
		if kind == "action" and p._state.get("action",{}).get("command") == "video.play" and display.movie_active():
			mark("video")
			if t - seen.video > 150 and not "skip_video" in seen:
				mark("skip_video")
				click(Vector2(420,360),2)
		if kind == "line" and p._message.is_visible_in_tree() and p._message.text.length() and p._message.visible_characters != 0:
			var fingerprint = str(p._message.text).sha256_text()
			if first.is_empty():
				first = fingerprint
				mark("line",{"hash":first, "visible":p._message.visible_characters, "step":str(p._reference(p._state).get("step",""))})
				click(Vector2(420,360),1)
			elif first != fingerprint:
				mark("advanced",{"hash":fingerprint})
				finish(0)
			elif t - seen.line > 180 and not "confirm2" in seen:
				mark("confirm2",{"visible":p._message.visible_characters})
				click(Vector2(420,360),1)
	if t - init > 51000:
		mark("timeout",{"early":early,"title":title.visible,"kind":str(p._state.get("kind","")) if not early else "-"})
		finish(3)

func finish(code):
	mark("end",{"gaps_ms":gaps})
	get_tree().quit(code)

