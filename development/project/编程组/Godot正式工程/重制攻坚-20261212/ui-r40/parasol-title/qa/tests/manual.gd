extends Node
## QA autoload for the existing isolated Windows host. No game methods are
## invoked to advance a route, open a menu, confirm a dialog or play a sound.
var folder := OS.get_environment("BACKEND_OUTPUT").replace("\\","/")
var kind := OS.get_environment("BACKEND_CASE")
var data := {"ok":false,"events":[],"states":{},"photos":{},"rings":{},"play":[],"signals":[],"issues":[]}
var player
var startup
var art
var cached := {}
var players := {}
var plays := {}
var track:AudioEffectCapture
var done := false
var action := "boot"
var last_pointer := Vector2(850,390)

func _enter_tree() -> void:
	var profile := OS.get_user_data_dir().replace("\\","/")
	if not folder.contains("/Wingless-Parasol-20261219/qa/") or profile != folder.path_join("roaming/Wingless/Candidate-20261212-RC02") or AudioServer.get_driver_name() != "Dummy":
		get_tree().quit(20)
		return
	data.profile = profile
	data.audio = AudioServer.get_driver_name()
	data.rate = AudioServer.get_mix_rate()
	data["case"] = kind
	get_tree().node_added.connect(_watch)
	process_mode = Node.PROCESS_MODE_ALWAYS
	drive.call_deferred()

func _watch(n:Node) -> void:
	if n.scene_file_path == "res://formal/player.tscn":player=n
	if n.scene_file_path.ends_with("/title_startup.tscn"):startup=n
	if n is AudioStreamPlayer:players[n.get_instance_id()]=n
	if n.name==&"ParasolAudio" and n.has_signal("played"):
		if not n.is_connected("played",_played):n.connect("played",_played)

func _played(cue:String,gain:float)->void:
	observe_audio()
	data.signals.append({"action":action,"cue":cue,"gain":gain,"t":Time.get_ticks_msec()})

func report(final:=false) -> void:
	var f := FileAccess.open(folder.path_join("result.json" if final else "progress.json"),FileAccess.WRITE)
	f.store_string(JSON.stringify(data,"\t"))
	f.close()

func mark(label:String) -> void:
	action=label
	data.events.append([label,Time.get_ticks_msec(),track.get_frames_available() if track else -1])

func require(test:bool, label:String) -> bool:
	if not test:
		data.issues.append(label)
		report()
	return test

func observe_audio() -> void:
	for id in players.keys():
		var p:AudioStreamPlayer = players[id] if is_instance_valid(players[id]) else null
		if not p:
			players.erase(id)
			continue
		if not p.is_inside_tree() or p.bus != &"FormalInterface" or not p.playing:continue
		var sound := p.get_stream_playback()
		if sound == null or plays.get(id,-1) == sound.get_instance_id():continue
		plays[id] = sound.get_instance_id()
		data.play.append({"t":Time.get_ticks_msec(),"action":action,"path":str(p.get_path()),
			"id":str(sound.get_instance_id()),"gain":p.volume_linear,"length":p.stream.get_length(),
			"frame":Engine.get_process_frames(),"pos":p.get_playback_position()})

func _process(_delta:float) -> void:
	if done:return
	if Time.get_ticks_msec()>80000:
		data.issues.append("timeout at "+action)
		finish()
		return
	observe_audio()
	if is_instance_valid(art) and art.is_inside_tree() and art.is_node_ready():
		for i in 2:
			var name:String = ["StartRing","ContinueRing"][i]
			var ring := art.get_node_or_null(name) as Control
			if ring == null:continue
			var state = data.rings.get_or_add(name,{})
			var busy:bool=art._busy[i]
			var alpha:=ring.modulate.a
			if busy and not state.has("loading"):
				state.loading=Time.get_ticks_msec()
				state.center=str(ring.get_global_rect().get_center()*9./8.)
				state.transparent_input=ring.mouse_filter==Control.MOUSE_FILTER_IGNORE
			if busy and alpha>0. and alpha<1.:state.get_or_add("fade_in",Time.get_ticks_msec())
			if busy and alpha>=.999:state.get_or_add("on",Time.get_ticks_msec())
			if not busy:state.get_or_add("resolved",Time.get_ticks_msec())
			if not busy and alpha>0. and alpha<1.:state.get_or_add("fade_out",Time.get_ticks_msec())
			if not ring.visible:state.get_or_add("hidden",Time.get_ticks_msec())

func pause(s:float) -> void:
	await get_tree().create_timer(s).timeout

func photo(label:String,cache:=false) -> void:
	await RenderingServer.frame_post_draw
	var pic:=get_window().get_texture().get_image()
	if label=="ready" and pic.get_size()==Vector2i(1920,1080):
		require(pic.get_region(Rect2i(240,0,1440,1080)).save_png(folder.path_join("title.png"))==OK,"native title region")
	data.photos[label]={"time":Time.get_ticks_msec(),"size":str(pic.get_size())}
	if cache:
		cached[label]=pic
	else:
		require(pic.save_png(folder.path_join(label+".png"))==OK,"save "+label)

func state(label:String) -> Dictionary:
	observe_audio()
	var focus:=get_window().gui_get_focus_owner()
	var s:={"t":Time.get_ticks_msec(),"focus":str(focus.get_path()) if focus else "","buttons":[],
		"visible":art.is_visible_in_tree(),"status":art.get_node("Status").is_visible_in_tree(),
		"products":[],"confirm":false,"overlay":"","playing":false,"master_db":AudioServer.get_bus_volume_db(0)}
	for b:Button in art.get_node("Menu").get_children():
		s.buttons.append([str(b.name),str(b.accessibility_name),b.disabled,str(b.get_global_rect().get_center()*9./8.)])
	var ui:=AudioServer.get_bus_index("FormalInterface")
	if ui>=0:
		s.ui_db=AudioServer.get_bus_volume_db(ui)
		s.ui_mute=AudioServer.is_bus_mute(ui)
		s.send=str(AudioServer.get_bus_send(ui))
	if is_instance_valid(player) and player.is_node_ready() and player._title_data_initialized:
		s.available=player._available
		s.overlay=str(player._overlay.name) if is_instance_valid(player._overlay) else ""
		s.confirm=player._confirm.visible
		s.playing=player._playing
		s.operation=player._ui.values.get("operation_sound",true)
		s.hover=player._ui.values.get("hover_sound",true)
		s.ui_volume=player._ui.values.get("ui_volume",1.)
		s.looking=player._title.get("_looking")
		s.backdrop=player.get_node("Title/Backdrop").is_visible_in_tree()
		for b:Button in player._products.get_children():
			if b.is_visible_in_tree() and not b.disabled:s.products.append(str(b.get_meta("product_id")))
		if s.overlay=="Slots":
			s.slots=player._ui.storage._rows.size()
			s.mode=player._ui.storage._mode
		if s.playing and player._state.get("kind")=="line":
			var ref:Dictionary=player._reference(player._state)
			s.line=[ref.get("scene"),ref.get("step")]
			s.content=player._ui.reader.pages.full().sha256_text()
	if is_instance_valid(art) and art.has_node("ParasolAudio"):
		var listener = art.get_node("ParasolAudio")
		if is_instance_valid(listener._fx):
			s.legacy_played = listener._fx._played.duplicate()
			s.automatic_load_frame = listener._title_load_frame
	data.states[label]=s
	report()
	return s

func where(xy:Vector2)->Vector2:
	return get_window().get_stretch_transform()*get_window().global_canvas_transform*(xy*8./9.)

func point(xy:Vector2) -> void:
	if where(xy)==last_pointer:return
	var motion:=InputEventMouseMotion.new()
	motion.relative=where(xy)-last_pointer
	motion.screen_relative=motion.relative
	last_pointer=where(xy)
	motion.position=where(xy)
	motion.global_position=motion.position
	get_window().push_input(motion)

func click(xy:Vector2,mouse:=MOUSE_BUTTON_LEFT) -> void:
	point(xy)
	for down:bool in [true,false]:
		var e:=InputEventMouseButton.new()
		e.button_index=mouse
		e.pressed=down
		e.position=where(xy)
		e.global_position=e.position
		get_window().push_input(e)

func press(control:Control) -> void:
	if require(control.is_visible_in_tree(),"visible before "+action):
		click(control.get_global_rect().get_center()*9./8.)

func key(code:Key,shift:=false) -> void:
	for down:bool in [true,false]:
		var e:=InputEventKey.new()
		e.keycode=code
		e.physical_keycode=code
		e.pressed=down
		e.shift_pressed=shift
		get_window().push_input(e)

func row(i:int)->Vector2:
	return Vector2(171.,420.+(i-1)*70.)

func finish() -> void:
	if done:return
	done=true
	observe_audio()
	if track:
		var count:=track.get_frames_available()
		data.mix={"frames":count,"discarded":track.get_discarded_frames(),"pushed":track.get_pushed_frames()}
		if count>0:
			var out:=FileAccess.open(folder.path_join("mix.f32"),FileAccess.WRITE)
			out.store_buffer(track.get_buffer(count).to_byte_array())
			out.close()
		for i in AudioServer.get_bus_effect_count(0):
			if AudioServer.get_bus_effect(0,i)==track:
				AudioServer.remove_bus_effect(0,i)
				break
	for name in cached:
		require(cached[name].save_png(folder.path_join(name+".png"))==OK,"write "+name)
	data.ok=data.issues.is_empty()
	report(true)
	get_tree().quit(0 if data.ok else 3)

func drive() -> void:
	while not is_instance_valid(startup) or not startup.is_node_ready():await get_tree().process_frame
	art=startup._artwork
	mark("title")
	var identity:int=art.get_instance_id()
	if kind in ["cold","saved"]:
		await pause(.38)
		await photo("dual",true)
		await pause(.32)
		await photo("rotate",true)
	if kind=="queued":
		await pause(.44)
		mark("queued")
		state("before")
		click(row(2))
	if kind=="early":
		await pause(.43)
		mark("early-start")
		click(row(1))
		await poem()
		finish()
		return
	while not is_instance_valid(player) or not player.is_node_ready() or not player._title_data_initialized or not player._available or player._progress_modes.busy:
		await get_tree().process_frame
	mark("ready")
	await pause(.68)
	if not require(is_instance_valid(art) and player.get_node("Title/Artwork").get_instance_id()==identity,"same title after handoff"):
		finish()
		return
	state("ready")
	var badge:Control=art.get_node("Art/Version" if art.has_node("Art/Version") else "Version")
	data.viewport={"size":str(get_window().size),"logical":str(get_window().content_scale_size),"global":str(get_window().global_canvas_transform),
		"stretch":str(get_window().get_stretch_transform()),"badge_transform":str(badge.get_screen_transform()),
		"badge_rect":str(badge.get_global_rect()),"badge_filter":badge.texture_filter,"art_filter":art.texture_filter}
	if kind in ["cold","saved","menus"]:
		await photo("ready")
		print("PARASOL READY ",kind," ",Time.get_ticks_msec())
	if kind=="menus":await menus()
	if kind in ["saved","resume","queued","slot"]:await restore()
	if kind=="start":
		mark("start")
		click(row(1))
		await poem()
	if kind in ["audio","quiet","muted","nohover","zero"]:await audio()
	finish()

func menus() -> void:
	mark("disabled")
	click(row(2))
	await pause(.30)
	state("disabled")
	mark("keyboard-down")
	key(KEY_DOWN)
	await pause(.30)
	state("down")
	mark("keyboard-up")
	key(KEY_UP)
	await pause(.30)
	state("up")
	mark("hide")
	key(KEY_H)
	await pause(.36)
	state("hidden")
	await photo("hidden")
	mark("show")
	key(KEY_ESCAPE)
	await pause(.40)
	state("unhidden")
	mark("tab")
	key(KEY_TAB,true)
	await pause(.30)
	state("tab")
	for i in 2:
		var tag:="logo"+str(i+1)
		mark(tag)
		click(Vector2(225,130 if i==0 else 266))
		await pause(.52)
		state(tag)
		if i==0:await photo("products")
		mark(tag+"-back")
		if i==0:press(player.get_node("Title/Card/Actions/Back"))
		else:key(KEY_ESCAPE)
		await pause(.47)
		state(tag+"-back")
	for i in [3,4,5,6,7]:
		var tag:="menu"+str(i)
		mark(tag+"-hover")
		point(row(i))
		await pause(.31)
		state(tag+"-hover")
		mark(tag)
		if i==6:key(KEY_ENTER)
		else:click(row(i))
		await pause(.81)
		state(tag)
		if i==7:await photo("quit")
		mark(tag+"-back")
		key(KEY_ESCAPE)
		await pause(.64)
		state(tag+"-back")
	mark("window")
	key(KEY_F11)
	await pause(.9)
	state("window")
	await photo("window")

func restore() -> void:
	if kind=="slot":
		mark("load")
		click(row(3))
		await pause(.75)
		state("slots")
		mark("choose")
		press(player._ui.storage._rows[1])
		await pause(.50)
		data.slot=player._ui.storage.key_at(player._ui.storage.selected_slot())
		mark("submit")
		press(player._ui.storage._primary)
	elif kind!="queued":
		mark("continue")
		click(row(2))
	await pause(.72)
	state("continue")
	if player.has_node("SystemSheet"):
		mark("sheet-accept")
		press(player.get_node("SystemSheet").accept)
	elif player._confirm.visible:
		mark("accept")
		press(player._confirm.get_ok_button())
	var cutoff:=Time.get_ticks_msec()+23000
	while Time.get_ticks_msec()<cutoff and (not player._playing or player._state.get("kind")!="line" or player._h12_chapter.visible or player._overlay!=null):
		await pause(.12)
	await pause(.58)
	var line:=state("restored")
	if not require(line.get("line",[])==["s01_01a.sob","line-13"],"isolated start line restored"):return
	mark("home")
	press(player._ui.actions._buttons[10])
	await pause(.40)
	state("home")
	if player._confirm.visible:
		mark("return-accept")
		press(player._confirm.get_ok_button())
	cutoff=Time.get_ticks_msec()+8000
	while Time.get_ticks_msec()<cutoff and (player._playing or not art.is_visible_in_tree()):await pause(.10)
	await pause(.7)
	var returned:=state("returned")
	if returned.visible and not returned.playing:await photo("returned")

func poem() -> void:
	var cutoff:=Time.get_ticks_msec()+23000
	while Time.get_ticks_msec()<cutoff:
		var presentation
		if is_instance_valid(player) and player.is_node_ready():presentation=player._presentation
		elif is_instance_valid(startup):presentation=startup._opening._presentation
		if presentation!=null and presentation.movie_active():
			var movie=presentation._movie
			if movie._sequence and movie._args.get("scene")=="op.sob" and movie._started:
				mark("poem")
				await pause(3.8)
				data.poem={"scene":movie._args.get("scene"),"steps":movie._op_pcs.size(),"layers":movie._op_layers.size(),"skip":movie._sequence_skip}
				if data.poem.scene=="op.sob" and data.poem.steps>0 and not data.poem.skip:
					await photo("poem")
				return
		await pause(.1)
	require(false,"expected the opening poem")

func audio() -> void:
	track=AudioEffectCapture.new()
	track.buffer_length=12.0
	AudioServer.add_bus_effect(0,track)
	mark("still")
	await pause(.48)
	mark("keyboard")
	key(KEY_DOWN)
	await pause(.56)
	state("keyboard")
	mark("mouse")
	point(row(6))
	await pause(.58)
	state("mouse")
	mark("same")
	point(row(6)+Vector2(16,-2))
	await pause(.52)
	mark("open")
	click(row(6)+Vector2(16,-2))
	await pause(.85)
	state("settings")
	mark("back")
	key(KEY_ESCAPE)
	await pause(.72)
	state("returned")
	mark("dialog")
	key(KEY_ESCAPE)
	await pause(.70)
	state("dialog")
	mark("cancel")
	key(KEY_ESCAPE)
	await pause(.64)
	state("cancel")
	mark("logo")
	point(Vector2(209,128))
	await pause(.48)
	mark("select")
	click(Vector2(209,128))
	await pause(.63)
	state("select")
	mark("dismiss")
	key(KEY_ESCAPE)
	await pause(.65)
	state("dismiss")
	mark("end")
