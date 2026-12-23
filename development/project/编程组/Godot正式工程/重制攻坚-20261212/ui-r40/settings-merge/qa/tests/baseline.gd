extends Node
## Only the private, disposable release host may launch this probe.
var folder := OS.get_environment("BACKEND_OUTPUT").replace("\\","/")
var player
var result := {"ok":false,"tests":{},"screens":[]}
var deadline := 0

func _enter_tree() -> void:
	if not folder.contains("/Wingless-Settings-20261220/qa/") or OS.get_user_data_dir().replace("\\","/")!=folder.path_join("roaming/Wingless/Candidate-20261212-RC02") or AudioServer.get_driver_name()!="Dummy":
		get_tree().quit(10)
		return
	process_mode = Node.PROCESS_MODE_ALWAYS
	deadline = Time.get_ticks_msec()+95000
	get_tree().node_added.connect(func(n: Node) -> void:
		if n.scene_file_path == "res://formal/player.tscn": player=n)
	drive.call_deferred()

func _process(_delta: float) -> void:
	if deadline>0 and Time.get_ticks_msec()>deadline:
		check("timeout",false)
		finish()

func check(id: String, ok: bool) -> void:
	result.tests[id] = ok
	report()

func report() -> void:
	var file := FileAccess.open(folder.path_join("result.json"),FileAccess.WRITE)
	file.store_string(JSON.stringify(result,"\t"))
	file.close()

func finish() -> void:
	result.ok = not false in result.tests.values()
	report()
	get_tree().quit(0)

func wait_s(seconds: float) -> void:
	await get_tree().create_timer(seconds).timeout

func snap(label: String) -> void:
	await wait_s(.25)
	await RenderingServer.frame_post_draw
	var image := get_window().get_texture().get_image()
	if image==null or image.save_png(folder.path_join(label+".png"))!=OK:
		check("frame_"+label,false)
		return
	result.screens.append(label)

func click(pos: Vector2,button:=MOUSE_BUTTON_LEFT) -> void:
	var w:=get_window()
	var xy:=w.get_stretch_transform()*w.global_canvas_transform*pos
	var motion:=InputEventMouseMotion.new()
	motion.position=xy
	motion.global_position=xy
	w.push_input(motion)
	await get_tree().process_frame
	for down: bool in [true,false]:
		var event:=InputEventMouseButton.new()
		event.position=xy
		event.global_position=xy
		event.button_index=button
		event.pressed=down
		w.push_input(event)
		await get_tree().process_frame

func press(b: Control) -> void:
	await click(b.get_global_rect().get_center())

func key(code:Key,win:Window=get_window())->void:
	for down:bool in [true,false]:
		var e:=InputEventKey.new()
		e.keycode=code
		e.physical_keycode=code
		e.pressed=down
		win.push_input(e)
		await get_tree().process_frame

func describe(root:Control)->Array:
	var nodes:=[]
	for n:Control in root.find_children("*","Control",true,false):
		if not n.is_visible_in_tree():continue
		var r:=n.get_global_rect()
		var item:={"name":str(n.name),"path":str(root.get_path_to(n)),"class":n.get_class(),"box":[r.position.x,r.position.y,r.size.x,r.size.y],"focus":n.focus_mode,"tooltip":n.tooltip_text}
		if n is Button or n is Label:item.text=n.text
		if n is BaseButton:
			item.disabled=n.disabled
			if n.toggle_mode:item.pressed=n.button_pressed
		if n is OptionButton:
			item.options=[]
			item.selected=n.selected
			for i in n.item_count:item.options.append(n.get_item_text(i))
		if n is Range:item.range=[n.min_value,n.max_value,n.value]
		nodes.append(item)
	return nodes

func drive()->void:
	while not is_instance_valid(player) or not player.is_node_ready() or not player._title_data_initialized or not player._available or player._progress_modes.busy:
		await get_tree().process_frame
	await wait_s(.58)
	var ui=player._ui
	var prefs=ui.preferences
	await press(ui.artwork.get_node("Menu/Button6"))
	await wait_s(.35)
	check("settings_entry",prefs.is_visible_in_tree())
	if not prefs.is_visible_in_tree():
		finish()
		return
	result.pages={}
	for i in prefs.ORDER:
		await press(prefs._tabs[i])
		check("page_"+str(i),prefs._pages[i].is_visible_in_tree())
		if i in [0,1,2,3,4,8]:await snap("page"+str(i))
		result.pages[str(i)]={"name":prefs.TABS[i],"items":describe(prefs._pages[i])}
	await press(prefs.get_node("Advanced"))
	await snap("advanced")
	var card:Panel=player.get_node("Settings/Card")
	check("old_card",card.is_visible_in_tree())
	result.card=describe(card)
	var menu:MenuButton=card.get_node("NPSettings")
	var pop:=menu.get_popup()
	result.np={}
	for k:String in player._np_settings_menus:
		var sub:PopupMenu=player._np_settings_menus[k]
		var r:={"label":player.NP_SETTINGS_LABELS[k],"default":player.NP_ORIGINAL_DEFAULTS[k],"items":[]}
		for i in sub.item_count:r.items.append([sub.get_item_text(i),sub.is_item_checked(i)])
		result.np[k]=r
	report()
	await press(menu)
	await snap("asuka")
	result.popup={"visible":pop.visible,"embedded":pop.is_embedded(),"size":str(pop.size)}
	if pop.visible:
		pop.set_focused_item(0)
		await click(Vector2(728,173))
		await wait_s(.4)
		await snap("asuka-choices")
		for k:String in player._np_settings_menus:
			var sub:PopupMenu=player._np_settings_menus[k]
			result.np[k].visible=sub.visible
			if sub.visible:sub.hide()
		pop.hide()
	await wait_s(.16)
	if OS.get_environment("BACKEND_CASE")=="legacy":
		for k in ["VoiceContinue","ReferenceAudio","ReferenceEffects","ReferenceEffectHeld"]:
			await press(card.get_node(k))
		for k in ["CreditsPresentation","ReferenceEffectModifier"]:
			var opt:OptionButton=card.get_node(k)
			opt.select(1-opt.selected)
			opt.item_selected.emit(opt.selected)
		for k in player._np_settings_menus:
			player._np_settings_menus[k].id_pressed.emit(2 if player.NP_ORIGINAL_DEFAULTS[k] else 1)
		card.get_node("MasterVolume").value=46
		await wait_s(.4)
		result.changed=describe(card)
		result.np_runtime=player._session._np_settings.duplicate()
		result.settings_path=player.settings_path()
		await snap("legacy")
	await press(card.get_node("Close"))
	await wait_s(.35)
	result.back={"prefs":prefs.is_visible_in_tree(),"old":card.is_visible_in_tree()}
	finish()

