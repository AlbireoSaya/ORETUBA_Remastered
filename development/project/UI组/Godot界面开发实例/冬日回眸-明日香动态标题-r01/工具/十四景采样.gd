# External Godot SceneTree. WINGS14 covers the original two and thirteen additional scenes.
extends SceneTree

const IDS := ["asu21","asu20","miy01","miy05","hiy10a","hiy09","nar25","nar13","ai_36a","ai_38","kob28a","kob27","mis76","mis74a","tl2_bg1"]
var main: Node
var out := OS.get_environment("ASUKA_OUTPUT").replace("\\","/")
var mode := OS.get_environment("ASUKA_CASE")
var scenes: Array[int] = []
var cases := OS.get_environment("W14_CASES").split(",",false)
var count := int(OS.get_environment("ASUKA_FRAMES"))
var records: Dictionary = {}
var errors: Array[String] = []
var details: Dictionary = {}
var points: Dictionary = {}

func _initialize() -> void:
	call_deferred("_run")

func _run() -> void:
	var profile := OS.get_user_data_dir().replace("\\","/")
	if out.is_empty() or not profile.to_lower().begins_with(out.to_lower()+"/roaming/"):
		quit(2)
		return
	details = {"mode":mode,"profile":profile,"renderer":RenderingServer.get_video_adapter_name()}
	points=JSON.parse_string(FileAccess.get_file_as_string(OS.get_environment("W14_COORDS")))
	for scene in OS.get_environment("W14_SCENES").split(",",false):
		if not scene.is_valid_int() or int(scene)<0 or int(scene)>=IDS.size():
			quit(3)
			return
		scenes.append(int(scene))
	details.scenes = scenes
	details.reference={}
	root.size=Vector2i(1440,1080)
	await _frames(3)
	if root.get_texture().get_size()!=Vector2(1440,1080):
		quit(5)
		return
	var start := Time.get_ticks_usec()
	var packed := load("res://main.tscn") as PackedScene
	main = packed.instantiate()
	root.add_child(main)
	current_scene = main
	details.ready_us = Time.get_ticks_usec()-start
	await _frames(1)
	details.draw_us = Time.get_ticks_usec()-start
	await _frames(4)
	if not main.has_method("probe_pose") or not main.has_method("probe_state"):
		quit(6)
		return
	match mode:
		"sample":
			for idx in scenes:
				for which in cases:
					await _sample(idx,which)
		"asu":
			await _asu()
		"movie":
			await _movie()
		"perf":
			await _perf()
		"controls":
			await _controls()
		"panels":
			await _panel_keys()
			await _key(KEY_F1,8)
			await _panels()
		_:
			errors.append("Unknown case")
	var fp := FileAccess.open(out+"/probe.json",FileAccess.WRITE)
	fp.store_string(JSON.stringify({"details":details,"records":records,"errors":errors},"\t"))
	fp.close()
	quit(0 if errors.is_empty() else 1)

func _frames(n: int) -> void:
	for i in n: await RenderingServer.frame_post_draw

func _event(code: int, down: bool) -> void:
	var ev := InputEventKey.new()
	ev.physical_keycode=code
	ev.keycode=code
	ev.pressed=down
	Input.parse_input_event(ev)

func _key(code: int, wait_frames:=3) -> void:
	_event(code,true)
	await _frames(1)
	_event(code,false)
	await _frames(wait_frames)

func _settle(idx: int) -> void:
	for i in 360:
		var s: Dictionary=main.probe_state()
		if s.scene_index == idx and not s.transition:
			await _frames(2)
			return
		await _frames(1)
	errors.append("Not settled: "+IDS[idx])

func _check(idx: int, state: Dictionary) -> void:
	if int(state.get("scene_index",-1))!=idx or str(state.get("scene_id","")).to_lower()!=IDS[idx] or state.get("transition",false):
		errors.append("Expected %s, actual %s, transition %s" % [IDS[idx],state.get("scene_id","?"),state.get("transition",false)])

func _save(label: String, idx: int, full:=true) -> void:
	var img := root.get_texture().get_image()
	var status := img.save_png(out+"/"+label+".png") if full else img.save_jpg(out+"/"+label+".jpg",0.97)
	if status != OK: errors.append("File write: "+label)
	var state: Dictionary=main.probe_state()
	_check(idx,state)
	if idx==14: state.people=_quartet()
	elif idx>=2: state.mesh=_points(idx)
	records[label]=state

func _neutral() -> Dictionary:
	return {"t":4.0,"dt":0.0,"gaze":Vector2.ZERO,"head":Vector2.ZERO,"blink":0.0,"breath":0.0,
		"exhale":0.0,"wind":0.0,"hair":0.0,"scarf":0.0,"snow":0.0,"mist":0.0,"smile":0.0,"joy":0.0,
		"neck_breath":0.0,"hand_breath":0.0,"lean":0.0,"reaction":0.0}

func _pose(idx: int, key: String, p: Dictionary) -> void:
	p.scene_index=idx
	p.title=p.get("title",false)
	p.original=p.get("original",false)
	p.panel=p.get("panel",false)
	main.probe_pose(p)
	await _frames(4)
	_save(IDS[idx]+"-"+key,idx)

func _sample(idx: int, which: String) -> void:
	var p := _neutral()
	match which:
		"natural": p={"t":4.0}
		"ambient","ambient-off","fog","fog-off":
			var level:=0.0 if which.ends_with("-off") else 1.0
			p={"t":1.70 if which.begins_with("fog") else 4.0,"snow":level,"mist":level}
		"title": p={"t":2.07,"title":true}
		"panel": p={"t":2.07,"title":true,"panel":true}
		"original": p.original=true
		"wire": p.wire=true
		"joy":
			p.t=5.1
			p.joy=1.0
			p.smile=0.8
		"neutral": pass
		"inhale","exhale":
			var sign_value := 1.0 if which=="inhale" else -1.0
			for key in ["breath","neck_breath","hand_breath"]: p[key]=sign_value
		"left","right","feather-left","feather-right":
			p.t=4.0 if which.ends_with("right") else 2.4
			p.wind=1.0 if which.ends_with("right") else -1.0
			p.hair=1.5
			p.scarf=1.5
			if which.begins_with("feather-"): p.snow=1.5
		"air":
			p.t=2.07
			p.mist=1.5
			p.snow=1.5
			p.wind=0.85
		_:
			if which.begins_with("at-"):
				p={"t":float(which.trim_prefix("at-"))/100.0}
			elif which.begins_with("ms-"):
				p={"t":float(which.trim_prefix("ms-"))/1000.0}
			elif which.begins_with("blink-"):
				p.blink=float(which.trim_prefix("blink-"))/100.0
			else:
				errors.append("Unknown case "+which)
				return
	await _pose(idx,which,p)
	if which=="original": await _direct_reference(idx)

func _asu() -> void:
	for idx in [1,0]:
		await _pose(idx,"title",{"t":2.07 if idx==0 else 1.72,"title":true})
		await _sample(idx,"original")
		await _sample(idx,"neutral")
		await _pose(idx,"natural",{"t":4.0})
		await _pose(idx,"breeze",{"t":3.12})
		await _pose(idx,"joy" if idx==0 else "breath",{"t":5.15 if idx==0 else 1.70})
		await _pose(idx,"blink",{"t":0.955 if idx==0 else 0.90})
		await _pose(idx,"reopen",{"t":1.075})
		await _pose(idx,"later",{"t":10.3})

func _movie() -> void:
	await _key(KEY_3,35)
	await _settle(2)
	if not errors.is_empty(): return
	var seq := 0
	var release := 0
	for idx in scenes:
		var duration := count + (60 if idx==14 else 0)
		for i in duration:
			var code := 0
			if seq>0 and i==0: code = KEY_RIGHT
			if (idx==2 and i==74) or (idx==14 and i==duration-88): code = KEY_H
			if release!=0: _event(release,false)
			if code!=0: _event(code,true)
			release=code
			await _frames(1)
			var im := root.get_texture().get_image()
			if im.save_jpg(out+"/frames/frame%05d.jpg"%seq,0.99)!=OK:
				errors.append("Frame write "+str(seq))
				return
			var state: Dictionary=main.probe_state()
			if (i>60 and int(state.get("scene_index",-1))!=idx) or int(state.get("scene_index",-1))<2:
				errors.append("Unexpected playback scene "+str(seq))
				return
			if i%6==0 or i==duration-1:
				if state.scene_index==14:
					state.people = _quartet()
				elif state.scene_index>=2:
					state.mesh = _points(state.scene_index)
				records[seq]=state
			seq+=1
	details.frames=seq

func _points(idx: int) -> Dictionary:
	var active: Node=main.get("_active")
	var body:=active.get_node_or_null("Stage/body")
	var row: Dictionary={}
	if body!=null and body.has_method("offset_at"):
		for label in points[IDS[idx]]:
			var xy: Array=points[IDS[idx]][label]
			var v: Vector2=body.call("offset_at",Vector2(xy[0],xy[1]))
			row[label]=[v.x,v.y]
	return row

func _quartet() -> Array:
	var active: Node=main.get("_active")
	var body:=active.get_node_or_null("Stage/group_body")
	var faces:=active.get_node_or_null("Painting/OriginalCoordinates/group")
	var state: Array=[]
	if body!=null and faces!=null:
		var cues: PackedVector4Array=body.get("_breath")
		var eyes: Array=faces.get("_eyes")
		for n in 4:
			state.append([cues[n].x,cues[n].y,cues[n].z,cues[n].w,eyes[2*n].get_shader_parameter(&"blink")])
	return state

func _cache() -> Array:
	var held: Array = []
	for key in IDS.slice(2)+["kob28","miy05a","nar25a","nar13b","nar13c","kob27a"]:
		if ResourceLoader.has_cached("res://art/routes/"+key+".png"):
			held.append(key)
	return held

func _perf() -> void:
	var trace: Array = []
	var prev_node: WeakRef
	var prev_texture: WeakRef
	for idx in range(16):
		var at := idx%15
		var row := {"idx":at}
		if idx>0:
			var onset := Time.get_ticks_usec()
			var previous := onset
			var intervals := PackedInt64Array()
			var resident_max := 0
			var changed := false
			var end := -1
			for tick in range(180):
				if tick<2: _event(KEY_RIGHT,tick==0)
				await _frames(1)
				var now := Time.get_ticks_usec()
				intervals.append(now-previous)
				previous=now
				var p: Dictionary=main.probe_state()
				resident_max=maxi(resident_max,p.resident_scenes.size())
				if p.transition:
					changed = true
				elif changed and end<0 and p.scene_index==at:
					end=now-onset
					if tick>4: break
			row.reveal_us = end
			row.peak_stages=resident_max
			row.intervals_us=intervals
		await _frames(10)
		if prev_node!=null:
			row.released_stage = prev_node.get_ref()==null
			row.released_texture = prev_texture.get_ref()==null
		prev_node=null
		prev_texture=null
		if at>=2:
			var active: Node = main.get("_active")
			prev_node=weakref(active)
			prev_texture=weakref(active.get_node("Painting/OriginalCoordinates/Artwork").texture)
		var before: Dictionary=main.probe_state()
		_check(at,before)
		var times:=PackedInt64Array()
		var start:=Time.get_ticks_usec()
		var last:=start
		for i in count:
			await _frames(1)
			var tick:=Time.get_ticks_usec()
			times.append(tick-last)
			last=tick
		row.frame_us=times
		row.fps=1e6*count/(last-start)
		row.render_bytes=Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED)
		row.nodes=Performance.get_monitor(Performance.OBJECT_NODE_COUNT)
		row.resources=Performance.get_monitor(Performance.OBJECT_RESOURCE_COUNT)
		row.cached_routes=_cache()
		row.state=before
		trace.append(row)
	details.trace=trace

func _menu_probe() -> void:
	var menu := main.get_node("TitleMenu")
	var trace := []
	for op in ["hover","press","release"]:
		if op=="hover":
			var move := InputEventMouseMotion.new()
			move.position=Vector2(1305,662)
			move.global_position=move.position
			Input.parse_input_event(move)
		else:
			var ev:=InputEventMouseButton.new()
			ev.button_index=MOUSE_BUTTON_LEFT
			ev.pressed=op=="press"
			ev.position=Vector2(1305,662)
			ev.global_position=ev.position
			Input.parse_input_event(ev)
		for i in 8:
			await _frames(1)
			var node: Sprite2D=menu.get("_text")[1]
			var state: Vector2=node.material.get_shader_parameter("state")
			trace.append([op,i+1,state.x,state.y,node.position.y])
			if i==5: _save("menu-"+op,0)
	details.menu_trace=trace
	if int(main.probe_state().notice)>=0:
		await _key(KEY_ESCAPE)
	var leave:=InputEventMouseMotion.new()
	leave.position=Vector2(1040,400)
	leave.global_position=leave.position
	Input.parse_input_event(leave)
	await _frames(8)

func _controls() -> void:
	await _frames(8)
	details.reference={}
	_save("start",0,false)
	if "menu" in cases: await _menu_probe()
	await _key(KEY_3,1)
	records["requested"]=main.probe_state()
	await _key(KEY_1,1)
	await _settle(0)
	records["cancelled"]=main.probe_state()
	await _key(KEY_5,1)
	await _key(KEY_TAB,1)
	details.pending_expression=main.probe_state()
	await _key(KEY_1,1)
	await _settle(0)
	await _frames(8)
	records["expression-cancelled"]=main.probe_state()
	details.expression_cache=_cache()
	await _key(KEY_2,8)
	records["halfway"]=main.probe_state()
	await _key(KEY_1,1)
	await _settle(0)
	records["reversed"]=main.probe_state()
	for idx in 15:
		if idx>0:
			_event(KEY_RIGHT,true)
			await _frames(1)
			_event(KEY_RIGHT,false)
			for n in 180:
				if main.probe_state().scene_index==idx: break
				await _frames(1)
			await _frames(10)
			if idx in [2,14]:
				records["reveal-"+IDS[idx]]=main.probe_state()
				root.get_texture().get_image().save_jpg(out+"/reveal-"+IDS[idx]+".jpg",0.97)
			await _settle(idx)
		_save("switch-"+IDS[idx],idx,false)
		if "all" in cases:
			await _key(KEY_H)
			await _key(KEY_F4)
			_save("paused-"+IDS[idx],idx)
			await _frames(18)
			_save("held-"+IDS[idx],idx)
			await _key(KEY_PERIOD)
			_save("step-"+IDS[idx],idx)
			await _key(KEY_F2)
			_save("ref-"+IDS[idx],idx)
			await _direct_reference(idx)
			await _key(KEY_F2)
			_save("back-"+IDS[idx],idx)
			await _key(KEY_F4)
			await _key(KEY_H)
	for row in [[KEY_TAB,13],[KEY_TAB,12],[KEY_9,14],[KEY_PAGEDOWN,0],[KEY_PAGEUP,14],[KEY_LEFT,13],
			[KEY_1,0],[KEY_2,1],[KEY_3,2],[KEY_4,4],[KEY_5,6],[KEY_6,8],[KEY_7,10],[KEY_8,12],[KEY_9,14]]:
		await _key(row[0],30)
		await _settle(row[1])
		var p: Dictionary = main.probe_state()
		_check(row[1],p)
		records["key-%02d-%s"%[records.size(),row[0]]]=p
	await _key(KEY_F1,8)
	_save("group-panel",14)
	if "all" in cases: await _panels()
	await _key(KEY_F1,4)
	await _key(KEY_3,28)
	await _settle(2)
	await _key(KEY_TAB,28)
	await _settle(3)
	_save("miy05-tab",3,false)
	for i in 20:
		await _key(KEY_RIGHT,1)
	await _frames(30)
	await _settle(8)
	_save("rapid-end",8,false)
	await _key(KEY_1,28)
	await _settle(0)
	_save("return-start",0,false)
	if "all" in cases: await _panel_keys()

func _panel_keys() -> void:
	await _key(KEY_F1,8)
	for code in [KEY_DOWN,KEY_DOWN,KEY_RIGHT,KEY_ENTER]: await _key(code,4)
	await _settle(3)
	_save("panel-keys",3,false)
	await _key(KEY_F1,4)
	await _key(KEY_1,28)
	await _settle(0)

func _panels() -> void:
	var studio:=main.get_node("Studio")
	for idx in 15:
		var origin: Vector2=studio.get("_origin")
		var point:=origin+Vector2(340 if idx==14 else 244+192*(idx%2),84+40*(idx>>1))
		var move:=InputEventMouseMotion.new()
		move.position=point
		move.global_position=point
		Input.parse_input_event(move)
		await _frames(2)
		for active in [true,false]:
			var tap:=InputEventMouseButton.new()
			tap.button_index=MOUSE_BUTTON_LEFT
			tap.pressed=active
			tap.position=point
			tap.global_position=point
			Input.parse_input_event(tap)
			await _frames(2)
		await _settle(idx)
		_save("panel-"+IDS[idx],idx,false)
		if not errors.is_empty(): return

func _direct_reference(idx: int) -> void:
	var expected := root.get_texture().get_image().get_data()
	# TL2_BG1 contains partially transparent edge pixels. Composite once on
	# the same clear colour, with the original stage hidden during the check.
	var stage: Control = main.get("_active")
	stage.hide()
	var src := "res://art/routes/"+str(IDS[idx])+".png"
	if idx==0: src="res://art/summer.png"
	if idx==1: src="res://art/asuka.png"
	var sprite:=Sprite2D.new()
	sprite.texture=load(src) as Texture2D
	sprite.centered=false
	sprite.texture_filter=CanvasItem.TEXTURE_FILTER_LINEAR
	sprite.scale=Vector2(1440,1080)/sprite.texture.get_size()
	sprite.z_index=200
	root.add_child(sprite)
	await _frames(2)
	var draw:=root.get_texture().get_image().get_data()
	details.reference[IDS[idx]]={"path":src, "equal":draw==expected}
	sprite.queue_free()
	stage.show()
	await _frames(2)
