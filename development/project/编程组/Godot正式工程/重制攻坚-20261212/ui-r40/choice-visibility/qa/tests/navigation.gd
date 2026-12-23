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
	get_window().push_input(motion)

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
	"pointer":str(last_pointer),"chapter":a._chapter.is_visible_in_tree(),"confirm":game._confirm.visible,"history":game._navigation.history_size()}

func shoot(tag:String,s:Dictionary)->void:
	if mem.has(tag) or mem.size()>=34:return
	mem[tag]=get_window().get_texture().get_image()
	data.shots[tag]=s

func observe()->void:
	if not armed or done:return
	var s:=state()
	var sig:=str([s.scene,s.kind,s.confirm,s.disabled,s.dialogue,s.prev,s.next])
	if sig!=last_sig:
		last_sig=sig
		data.trace.append(s)
		report()

func _process(_dt:float)->void:
	if Time.get_ticks_msec()>99000:finish("timeout")

func photo(tag:String)->void:
	await RenderingServer.frame_post_draw
	shoot(tag,state())
	report()

func button(b:Button)->void:
	if b.disabled or not b.is_visible_in_tree():
		finish("unavailable "+str(b.name))
		return
	click(b.get_global_rect().get_center()*9./8.)
	await pause(.32)

func drive()->void:
	while not is_instance_valid(game) or not game.is_node_ready() or not game._title_data_initialized or not game._available or game._progress_modes.busy:await get_tree().process_frame
	await pause(.55)
	var nav=game._navigation
	var map=nav._flow_screen
	var a=game._ui.actions
	for b:Button in a._choice_jumps:
		b.pressed.connect(func()->void:data.signals.append([Time.get_ticks_msec(),str(b.name)]))
	a.action_requested.connect(func(action:String)->void:data.signals.append([Time.get_ticks_msec(),action]))
	game._open_title_flow("common")
	await pause(.42)
	if not map.browse_chapter("common","OT:s01_02c.sob"):
		finish("map failed")
		return
	await pause(.25)
	var loc:String=map._canvas.located
	data.loc=loc
	map._select(map._canvas._slots[loc].data)
	await pause(.2)
	if not nav.has_confirmation():
		finish("no confirmation")
		return
	nav._confirm_jump()
	while not game._playing or game._overlay!=null or game._state.get("kind")!="line":await get_tree().process_frame
	armed=true
	await pause(.45)
	await photo("entry")
	while game._state.get("kind")!="choice" or game._ui.reader.pending_choice():
		if game._state.get("kind")=="line" or game._ui.reader.pending_choice():
			for k in 5:
				game._advance()
				if game._state.get("kind")!="line":break
		elif game._h12_chapter.visible:click(center)
		elif game._state.get("kind")=="blocked":
			finish("blocked")
			return
		await get_tree().process_frame
	await pause(.45)
	await photo("choice")
	data.chosen=game._state.options[0].id
	await game._choose(data.chosen)
	while game._state.get("kind")!="line":await get_tree().process_frame
	await pause(.45)
	await photo("reached")
	await button(a._choice_jumps[0])
	if not game._confirm.visible or game._confirm.dialog_text!="回到上一选项？":
		finish("previous not confirmed")
		return
	await photo("previous-confirm")
	await button(game._confirm.get_ok_button())
	await pause(.42)
	await photo("previous-target")
	if game._state.get("kind")!="choice":
		finish("previous target wrong")
		return
	await button(a._buttons[4])
	var history=nav._speech_log
	if not history.visible or not history.total>0:
		finish("no history")
		return
	await photo("history")
	var row=history._rows.get_child(0)
	await button(row.get_node("Jump"))
	if not nav.has_confirmation():
		finish("no log jump")
		return
	await button(nav._accept)
	await pause(.7)
	await photo("log-target")
	await button(a._choice_jumps[1])
	if not game._confirm.visible or game._confirm.dialog_text!="前往下一选项？":
		finish("next not confirmed")
		return
	await photo("next-confirm")
	await button(game._confirm.get_ok_button())
	await pause(.42)
	await photo("next-target")
	if game._state.get("kind")!="choice":
		finish("next target wrong")
		return
	finish()
