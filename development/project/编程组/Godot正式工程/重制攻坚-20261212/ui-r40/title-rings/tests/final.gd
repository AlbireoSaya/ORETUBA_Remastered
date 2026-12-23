extends Node
## Runtime observer and input driver for the private release host only.
var folder := OS.get_environment("BACKEND_OUTPUT").replace("\\","/")
var result := {"ok":false,"events":[],"frames":{}}
var start_screen
var player
var output_file:FileAccess
const Store = preload("res://formal/player_storage.gd")

func _enter_tree() -> void:
	if not folder.contains("/r40native/release/") or OS.get_user_data_dir().replace("\\","/")!=folder.path_join("roaming/Wingless/Candidate-20261212-RC02") or AudioServer.get_driver_name()!="Dummy":
		get_tree().quit(10)
		return
	get_tree().node_added.connect(func(n:Node) -> void:
		if n.scene_file_path=="res://formal/player.tscn":player=n
		if n.scene_file_path.ends_with("title_startup.tscn"):start_screen=n)
	process_mode=Node.PROCESS_MODE_ALWAYS
	drive.call_deferred()

func report(final:=false) -> void:
	output_file=FileAccess.open(folder.path_join("result.json" if final else "progress.json"),FileAccess.WRITE)
	output_file.store_string(JSON.stringify(result,"\t"))
	output_file.close()

func click(xy: Vector2,mouse:=MOUSE_BUTTON_LEFT) -> void:
	var window:=get_window()
	var where:=window.get_stretch_transform()*window.global_canvas_transform*(xy*8./9.)
	var motion:=InputEventMouseMotion.new()
	motion.position=where
	motion.global_position=where
	window.push_input(motion)
	for down:bool in [true,false]:
		var e:=InputEventMouseButton.new()
		e.button_index=mouse
		e.pressed=down
		e.position=where
		e.global_position=where
		window.push_input(e)

func keypress(code:Key) -> void:
	for down:bool in [true,false]:
		var e:=InputEventKey.new()
		e.keycode=code
		e.physical_keycode=code
		e.pressed=down
		get_window().push_input(e)

var prior:=0
var ready_at:=0
var clicked:=0
var stage:=0
var last_tick:=0
var peak:=0
var kind:=OS.get_environment("BACKEND_CASE")
var done:=false
var op_at:=0
var saved_poem:=false
var saved_op:=false
func mark(text):
	result.events.append([Time.get_ticks_msec(),text])
	report()
var art
var earlier := {}
var captures := {}
func watch(tag:String,value):
	if not earlier.has(tag) and value:
		earlier[tag]=Time.get_ticks_msec()
		mark(tag)
		return true
	return false
func _process(_delta):
	if done:return
	var t:=Time.get_ticks_msec()
	if prior>0 and t-prior>75:mark(["gap",t-prior])
	if prior>0:peak=maxi(peak,t-prior)
	prior=t
	if is_instance_valid(start_screen) and start_screen.is_node_ready():
		if start_screen._title_work!=null:
			watch("work",true)
			watch("phase:"+str(start_screen._title_work.data.status().get("phase","")),true)
			watch("joined",not start_screen._title_work.busy())
		watch("scripts",start_screen._opening._pending.is_empty())
		watch("scene",(start_screen._staged_player != null) or start_screen._player_requested and ResourceLoader.load_threaded_get_status(start_screen.PLAYER_SCENE)==ResourceLoader.THREAD_LOAD_LOADED)
	if is_instance_valid(art) and art.is_inside_tree():
		for i in 2:
			var ring=art._rings[i]
			watch("fade-in-%d"%i,ring.modulate.a>0 and ring.modulate.a<1 and art._busy[i])
			watch("full-%d"%i,ring.modulate.a>=.999)
			watch("resolved-%d"%i,not art._busy[i])
			watch("fade-out-%d"%i,ring.modulate.a>0 and ring.modulate.a<1 and not art._busy[i])
			if watch("hidden-%d"%i,not ring.visible) and i==1 and art._busy[0] and kind=="empty": picture("single")
		if kind in ["empty","saved"] and ready_at and t-ready_at>800 and not done:
			result.timeline=earlier
			result.disabled=art.get_node("Menu/Button2").disabled
			result.both_visible=not art.get_node("Status").is_visible_in_tree() and art.is_visible_in_tree()
			var ok:bool=result.disabled==(kind=="empty") and result.both_visible and player._available
			for i in 2:
				for e in ["fade-in-","full-","resolved-","fade-out-","hidden-"]:ok=ok and earlier.has(e+str(i))
			done=true
			await RenderingServer.frame_post_draw
			get_window().get_texture().get_image().save_png(folder.path_join("ready.png"))
			for tag in captures:captures[tag].save_png(folder.path_join(tag+".png"))
			end(ok and captures.size()==2)
			return
	if kind in ["handoff","logo"] and is_instance_valid(player) and player.is_node_ready() and not player._title_data_initialized and player._pending_title_product=="main" and not result.has("cancel_sent"):
		result.cancel_sent=true
		mark("handoff_cancel")
		if kind=="logo":
			click(Vector2(385,145))
		else:
			keypress(KEY_ESCAPE)
	if is_instance_valid(player) and player.is_node_ready() and player._title_data_initialized:
		if not ready_at:
			ready_at=t
			mark(["ready",player._available,player._ui.values.skip_seen_movies])
			result.catalog=player._presentation._ot_approx_program._scene_catalog!=null
			result.session=player._session._ready
			result.shared=not player._session._execution_index.is_empty()
		if kind=="damaged" and not result.has("warning"):
			result.warning=player._title_status.text==player.PROFILE_READ_ERROR and not player._shared_opening
		if kind in ["handoff","logo","cancel","change"]:
			if t-ready_at>800:
				var settings:bool=player._overlay==player._settings
				end((kind!="logo" or (result.has("cancel_sent") and player.get_node("Title/Card").is_visible_in_tree())) and (kind!="handoff" or result.has("cancel_sent")) and not player._playing and not player._confirm.visible and settings==(kind=="change") and player._pending_title_product=="")
			return
		if kind=="enabled" and player._state.get("kind")=="line":
			end(player._ui.values.skip_seen_movies and result.get("seen",false))
			return
	var present=null
	if is_instance_valid(player) and player.is_node_ready():present=player._presentation
	elif is_instance_valid(start_screen):present=start_screen._opening._presentation
	if present!=null and present.movie_active():
		var m=present._movie
		if m._sequence and m._args.get("scene")=="op.sob":
			if stage==0:
				stage=t
				result.seen=m._args.get("seen")
				mark(["poem",result.seen])
			if m._started and not last_tick:
				last_tick=t
				mark("first_text")
			if kind=="natural":
				if result.get("steps",0)!=m._op_pcs.size():
					result.steps=m._op_pcs.size()
					mark(["poem_steps",result.steps])
				if last_tick and t-last_tick>3700 and not saved_poem:
					saved_poem=true
					picture("poem")
			elif last_tick and t-last_tick>3700 and not done and kind!="enabled":
				result.steps=m._op_pcs.size()
				result.ok=m._op_pcs.size()>0 and not m._op_layers.is_empty() and not m._sequence_skip
				if kind=="damaged":result.ok=result.ok and result.warning and player._session._ready and player._session._cold_opening_epoch.is_empty()
				if kind=="normal":result.ok=result.ok and result.seen and result.catalog and (result.session or (result.shared and not player._session._cold_opening_epoch.is_empty())) and not player._ui.values.skip_seen_movies
				done=true
				await RenderingServer.frame_post_draw
				get_window().get_texture().get_image().save_jpg(folder.path_join("poem.jpg"),.95)
				end(result.ok)
		elif kind=="natural" and m._started and not m._sequence:
			if not op_at:
				op_at=t
				mark(["op",m._args.get("seen")])
			result.frames_played=m._frame_submissions
			if t-op_at>11000 and not saved_op:
				saved_op=true
				picture("op")
	if kind=="natural" and ready_at and player._state.get("kind")=="line":
		result.promoted=player._session._ready
		mark("prologue")
		result.op_ms=t-op_at
		end(result.promoted and saved_op and saved_poem and result.steps==40 and result.frames_played>300 and result.op_ms>30000 and result.seen and not player._ui.values.skip_seen_movies)
	if t>(610000 if kind=="natural" else 32000):end(false)
func picture(tag):
	await RenderingServer.frame_post_draw
	var err:=get_window().get_texture().get_image().save_jpg(folder.path_join(tag+".jpg"),.95)
	mark([tag+"_image",err])
func end(success:bool):
	done=true
	result.ok=success
	result.peak=peak
	result.ready=ready_at
	result.click=clicked
	result.poem=stage
	result.first_text=last_tick
	report(true)
	get_tree().quit()
func drive():
	while not is_instance_valid(start_screen) or not start_screen.is_node_ready():await get_tree().process_frame
	art=start_screen._artwork
	mark("title")
	if start_screen._title.has_node("StartupNotice") or art.get_node("Status").visible:end(false)
	if kind in ["empty","saved"]:
		for tag in ["dual","rotate"]:
			await get_tree().create_timer(.48).timeout
			await RenderingServer.frame_post_draw
			captures[tag]=get_window().get_texture().get_image()
		return
	if kind in ["early","cancel","change"]:
		await get_tree().create_timer(.28).timeout

	elif kind=="staged":
		while is_instance_valid(start_screen) and start_screen._staged_player==null:await get_tree().process_frame
		mark("staged")
		end(is_instance_valid(start_screen))
		return
	elif kind=="quit":
		while start_screen._title_work==null or not start_screen._title_work.busy():await get_tree().process_frame
		mark("exit_busy")
		end(true)
		return
	elif kind=="immediate":
		while Time.get_ticks_msec()<int(result.events[0][0])+2740:await get_tree().process_frame
	elif kind in ["handoff","logo","instant"]:
		await get_tree().create_timer(.28).timeout
	else:
		while not ready_at:await get_tree().process_frame
		await get_tree().create_timer(.45).timeout
	clicked=Time.get_ticks_msec()
	mark("click")
	click(Vector2(144,938))
	if kind in ["cancel","change"]:
		await get_tree().create_timer(.2).timeout
		if kind=="cancel":keypress(KEY_ESCAPE)
		else:click(Vector2(1104,938))
