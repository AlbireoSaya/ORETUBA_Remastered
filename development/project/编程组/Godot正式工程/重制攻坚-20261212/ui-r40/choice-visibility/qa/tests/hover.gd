extends Node
var folder:=OS.get_environment("BACKEND_OUTPUT").replace("\\","/")
var kind:=OS.get_environment("BACKEND_CASE")
var data:={"ok":false,"trace":[],"shots":{},"clicks":[],"signals":[],"errors":[]}
var game
var armed:=false
var done:=false
var last_sig:=""
var last_pointer:=Vector2(850,390)
var center:=Vector2(751,445)
var touched:={}
var mem:={}
var since:=0
var shot_due:=0
var line_stamp:=0
var last_line:=""
var phase1:=false
var phase2:=false

func _enter_tree()->void:
	if not folder.contains("/Wingless-Choice-20261220/qa/") or OS.get_user_data_dir().replace("\\","/")!=folder.path_join("roaming/Wingless/Candidate-20261212-RC02") or AudioServer.get_driver_name()!="Dummy":
		get_tree().quit(10)
		return
	process_mode=Node.PROCESS_MODE_ALWAYS
	get_tree().node_added.connect(func(n:Node)->void:
		if n.scene_file_path=="res://formal/player.tscn":game=n)
	RenderingServer.frame_post_draw.connect(observe)
	drive.call_deferred()

func report()->void:
	var file:=FileAccess.open(folder.path_join("result.json"),FileAccess.WRITE)
	file.store_string(JSON.stringify(data,"\t"))
	file.close()

func finish(issue:="")->void:
	if done:return
	done=true
	if issue!="":data.errors.append(issue)
	for tag in mem:
		if mem[tag].save_png(folder.path_join(tag+".png"))!=OK:data.errors.append("png "+str(tag))
	data.ok=data.errors.is_empty()
	report()
	get_tree().quit(0 if data.ok else 11)

func pause(t:float)->void:
	await get_tree().create_timer(t).timeout

func where(xy:Vector2)->Vector2:
	return get_window().get_stretch_transform()*get_window().global_canvas_transform*(xy*8./9.)

func point(xy:Vector2) -> void:
	var motion:=InputEventMouseMotion.new()
	motion.relative=where(xy)-last_pointer
	motion.screen_relative=motion.relative
	last_pointer=where(xy)
	motion.position=where(xy)
	motion.global_position=motion.position
	Input.parse_input_event(motion)
	Input.flush_buffered_events()

func click(xy:Vector2) -> void:
	point(xy)
	data.clicks.append([Time.get_ticks_msec(),str(xy),last_sig])
	for down:bool in [true,false]:
		var e:=InputEventMouseButton.new()
		e.button_index=MOUSE_BUTTON_LEFT
		e.pressed=down
		e.position=where(xy)
		e.global_position=e.position
		get_window().push_input(e)

func state()->Dictionary:
	var r:Dictionary=game._reference(game._state)
	var a=game._ui.actions
	var prev:Button=a._choice_jumps[0]
	var next:Button=a._choice_jumps[1]
	var focus:=get_window().gui_get_focus_owner()
	var hovered:=get_window().gui_get_hovered_control()
	return {"t":Time.get_ticks_msec(),"frame":Engine.get_process_frames(),"scene":str(r.get("scene","")),"step":str(r.get("step","")),"kind":str(game._state.get("kind","")),
	"cmd":str(game._state.get("action",{}).get("command","")),"dialogue":game._dialogue.is_visible_in_tree(),"alpha":game._dialogue.modulate.a,
	"menu":a._menu.is_visible_in_tree(),"prev":prev.is_visible_in_tree(),"next":next.is_visible_in_tree(),"disabled":[prev.disabled,next.disabled],
	"strip":a._strip_shown,"hold":a._choice_jump_layer.mouse_behavior_recursive==Control.MOUSE_BEHAVIOR_DISABLED,
	"focus":str(focus.get_path()) if focus else "","hover":str(hovered.get_path()) if hovered else "",
	"pointer":str(last_pointer),"local":str(a.get_local_mouse_position()),"hot":a.get_local_mouse_position().y>265.,"chapter":a._chapter.is_visible_in_tree(),"confirm":game._confirm.visible,"history":game._navigation.history_size()}

func shoot(tag:String,s:Dictionary)->void:
	if mem.has(tag) or mem.size()>=48:return
	mem[tag]=get_window().get_texture().get_image()
	data.shots[tag]=s

func observe()->void:
	if not armed or done:return
	var s:=state()
	var sig:=str([s.scene,s.step,s.kind,s.cmd,s.dialogue,s.menu,s.prev,s.next,s.hold,s.strip,s.chapter,s.confirm])
	if sig!=last_sig:
		last_sig=sig
		data.trace.append(s)
		report()
	var scene2:bool=s.scene=="s01_02a.sob"
	if s.kind=="line":
		if last_line!=s.scene+s.step:
			last_line=s.scene+s.step
			line_stamp=s.t
		if s.t-line_stamp>=530 and (scene2 or s.step=="line-115"):
			shoot(s.scene.left(7)+"-"+s.step,s)
	elif scene2 or s.scene=="s01_01a.sob" and last_line.ends_with("line-115"):
		var key:String=s.scene.left(7)+"-"+s.step.replace(":","-")
		if s.kind=="action" and not s.dialogue and s.menu:
			if not touched.has(key):
				touched[key]=s.t
				if s.step.get_slice(":",2) in ["1280","3216","3440"]:
					shoot(key+"-first",s)
			if s.t-touched[key]>=215:shoot(key+"-held",s)
			if s.t-touched[key]>=1550:shoot(key+"-late",s)
			if s.t-touched[key]>=3700:shoot(key+"-end",s)

func _process(_dt:float)->void:
	if Time.get_ticks_msec()>154000:finish("timeout")

func drive()->void:
	while not is_instance_valid(game) or not game.is_node_ready() or not game._title_data_initialized or not game._available or game._progress_modes.busy:await get_tree().process_frame
	await pause(.66)
	click(Vector2(171,490))
	await pause(.73)
	if game.has_node("SystemSheet"):click(game.get_node("SystemSheet").accept.get_global_rect().get_center()*9./8.)
	elif game._confirm.visible:click(game._confirm.get_ok_button().get_global_rect().get_center()*9./8.)
	while not game._playing or game._state.get("kind")!="line" or game._h12_chapter.visible or game._overlay!=null:await get_tree().process_frame
	await pause(.54)
	var initial:=state()
	if initial.scene!="s01_01a.sob" or initial.step!="line-13":
		finish("bad donor "+str(initial))
		return
	var a=game._ui.actions
	data.toolbar=a._toolbar_mode
	data.start=initial
	for b:Button in a._choice_jumps:
		b.pressed.connect(func()->void:data.signals.append([Time.get_ticks_msec(),str(b.name)]))
	a.action_requested.connect(func(action:String)->void:data.signals.append([Time.get_ticks_msec(),action]))
	armed=true
	await pause(.1)
	point(Vector2(470,1047))
	await pause(.2)
	shoot("control-in",state())
	point(center)
	await pause(.2)
	shoot("control-out",state())
	while not done:
		var s:=state()
		if kind=="hover" and s.kind=="action" and not s.dialogue and s.menu:
			if not phase1 and s.scene=="s01_01a.sob":
				phase1=true
				await exercise("before3")
			if not phase2 and s.scene=="s01_02a.sob" and last_line.ends_with("line-14"):
				phase2=true
				await exercise("after4")
			await pause(.055)
			continue
		if s.kind=="line" and s.dialogue:
			if s.scene=="s01_02a.sob" and s.step=="line-81":
				await pause(.9)
				if kind=="hover":
					point(Vector2(470,1047))
					await pause(.21)
					shoot("return-in",state())
					point(center)
					await pause(.21)
					shoot("return-out",state())
					if not (phase1 and phase2):data.errors.append("missing action exercise")
				finish()
				return
			if s.scene=="s01_02a.sob" or int(s.step.trim_prefix("line-"))>=109:await pause(.85)
			click(center)
		elif game._h12_chapter.visible:click(center)
		await pause(.14)



func exercise(label:String)->void:
	await pause(.16)
	point(center)
	await pause(.15)
	shoot(label+"-out",state())
	for i in 2:
		var target:=Vector2(470 if i==0 else 627,1047)
		point(target)
		await pause(.16)
		var tag:=label+"-in-"+str(i)
		shoot(tag,state())
		click(target)
		await pause(.15)
		shoot(tag+"-clicked",state())
	point(center)
	await pause(.15)
	shoot(label+"-left",state())

