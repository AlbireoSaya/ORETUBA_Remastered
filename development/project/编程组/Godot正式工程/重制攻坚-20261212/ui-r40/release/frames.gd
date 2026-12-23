extends Node
## Runtime observer and input driver for the private release host only.
var folder := OS.get_environment("BACKEND_OUTPUT").replace("\\","/")
var result := {"ok":false,"events":[],"frames":{}}
var player
var output_file:FileAccess
const Store = preload("res://formal/player_storage.gd")

func _enter_tree() -> void:
	if not folder.contains("/r40native/release/") or OS.get_user_data_dir().replace("\\","/")!=folder.path_join("roaming/Wingless/Candidate-20261212-RC02") or AudioServer.get_driver_name()!="Dummy":
		get_tree().quit(10)
		return
	get_tree().node_added.connect(func(n:Node) -> void:
		if n.scene_file_path=="res://formal/player.tscn":player=n)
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

func capture(label:String) -> void:
	await RenderingServer.frame_post_draw
	var w:=get_window()
	var focus:=w.gui_get_focus_owner()
	var data:={"size":str(w.size),"design":str(w.content_scale_size),"mode":w.mode,"focus":str(focus.get_path()) if focus else "","buttons":[]}
	var transform:=w.get_stretch_transform()*w.global_canvas_transform
	data.origin=str(transform*Vector2.ZERO)
	data.scale=str(transform.get_scale())
	for ctrl:Node in w.find_children("*","Button",true,false):
		if ctrl.is_visible_in_tree():
			var p:Vector2=ctrl.get_global_rect().get_center()*9./8.
			data.buttons.append([str(ctrl.name),str(ctrl.text).left(40),str(ctrl.accessibility_name).left(40),ctrl.disabled,roundi(p.x),roundi(p.y)])
	if is_instance_valid(player) and player.is_node_ready():
		data.title=player._title.is_visible_in_tree()
		data.products=[]
		for entry:Button in player._products.get_children():
			if entry.is_visible_in_tree() and not entry.disabled:
				data.products.append(entry.get_meta("product_id"))
		if not data.products.is_empty():
			var card:Control=player._title.get_node("Card")
			var panel:=card.get_global_rect()
			var status:Label=card.get_node("Status")
			var status_box:=status.get_global_rect()
			var listbox:Rect2=player._products.get_global_rect()
			data.panel={"height":panel.size.y,"centered":panel.get_center().distance_to(Vector2(640,480))<1.,
						"single_line":not status.text.is_empty() and status.get_line_count()==1,
						"fits":panel.encloses(status_box) and status_box.position.y>listbox.end.y and status.is_visible_in_tree()}
		data.overlay=str(player._overlay.name) if is_instance_valid(player._overlay) else ""
		data.confirm=player._confirm.visible
		data.playing=player._playing
		data.domain=Store.active_mode()
		data.ready=player._title_data_initialized
		data.history=player._navigation.history_size()
		data.latest=player._ui.system_hub.latest_slot()
		if data.overlay=="Slots":
			var storage=player._ui.storage
			data.storage={"selected":storage.selected_slot(),"mode":storage._mode,"bank":storage.bank,
				"rows":storage._rows.size(),"key":storage.key_at(storage.selected_slot()),"submit":not storage._primary.disabled}
		if player._playing:
			var ref:Dictionary=player._reference(player._state)
			data.line=[ref.get("scene"),ref.get("step")]
			data.kind=player._state.get("kind")
			data.content=player._ui.reader.pages.full().sha256_text()
	var image:=w.get_texture().get_image()
	data.saved=image.save_jpg(folder.path_join(label+".jpg"),.94)
	result.frames[label]=data
	report()

func wait_for(cond:String)->bool:
	var deadline:=Time.get_ticks_msec()+32000
	while Time.get_ticks_msec()<deadline:
		if is_instance_valid(player) and player.is_node_ready():
			match cond:
				"title":
					if player._title_data_initialized and player._available and not player._progress_modes.busy:
						return true
				"start","line":
					if player._playing and player._state.get("kind")=="line" and not player._h12_chapter.visible and player._overlay==null:
						return true
					if cond=="start":
						if player._presentation.movie_active():
							await get_tree().create_timer(.55).timeout
							if player._presentation.movie_active():click(Vector2(720,430),MOUSE_BUTTON_RIGHT)
						elif player._h12_chapter.visible:
							click(Vector2(720,430))
				"saved":
					if Store.has_revision("slot-02") and not player._storage_busy:return true
		await get_tree().create_timer(.15).timeout
	result.failure=cond
	await capture("failure")
	report(true)
	get_tree().quit(21)
	return false

func drive() -> void:
	var plan:Array=JSON.parse_string(FileAccess.get_file_as_string(folder.path_join("launch.json"))).actions
	for item:Array in plan:
		await get_tree().create_timer(item[0]).timeout
		var action:String=item[1]
		result.events.append([Time.get_ticks_msec(),action])
		var arg:=action.get_slice("=",1)
		match action.get_slice("=",0):
			"snap":await capture(arg)
			"click":click(Vector2(arg.get_slice(",",0).to_float(),arg.get_slice(",",1).to_float()))
			"key":keypress(OS.find_keycode_from_string(arg))
			"status":
				# Exercise only the message layout. No media files or title admission are changed.
				player._ui.set_title_issue("请选择篇目。" if arg=="line" else "")
			"wait":
				if not await wait_for(arg):return
			"accept":
				if player.has_node("SystemSheet"):
					click(player.get_node("SystemSheet").accept.get_global_rect().get_center()*9./8.)
				elif player._confirm.visible:
					click(player._confirm.get_ok_button().get_global_rect().get_center()*9./8.)
			"slot":
				var row:Control=player._ui.storage._rows[arg.to_int()-1]
				click(row.get_global_rect().get_center()*9./8.)
			"submit":
				click(player._ui.storage._primary.get_global_rect().get_center()*9./8.)
			"pad":
				for down:bool in [true,false]:
					var pad:=InputEventJoypadButton.new()
					pad.button_index=arg.to_int() as JoyButton
					pad.pressed=down
					get_window().push_input(pad)
			"quit":
				result.ok=true
				report(true)
				get_tree().quit(0)
				return
			"expectexit":
				result.ok=true
				report(true)
			_:
				get_tree().quit(11)
				return
	await get_tree().create_timer(3.).timeout
	result.ok=false
	report(true)
	get_tree().quit(12)
