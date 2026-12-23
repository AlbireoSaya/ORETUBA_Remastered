extends SceneTree
const FX = preload("res://formal/ui/interface_audio.gd")
var checks := 0
var failures := 0
var p
var fx

func _initialize() -> void:
	run.call_deferred()

func check(ok, label):
	checks += 1
	if not ok:
		failures += 1
		print("FAIL ",label)

func move(button):
	var at = button.get_global_transform_with_canvas() * (button.size*.5)
	var m = InputEventMouseMotion.new()
	m.position=at
	m.global_position=at
	m.relative=Vector2(2,1)
	root.push_input(m,true)
	return at

func tap(button):
	var at = move(button)
	for down in [true,false]:
		var e = InputEventMouseButton.new()
		e.position=at
		e.global_position=at
		e.button_index=MOUSE_BUTTON_LEFT
		e.pressed=down
		root.push_input(e,true)

func filter_button(group, caption):
	for child in group.get_children():
		if child is Button and child.is_visible_in_tree() and child.accessibility_name==caption and not child.is_queued_for_deletion():
			return child
	return null

func active():
	var playing = []
	for k in fx._bank:
		if fx._bank[k].playing: playing.append(k)
	return playing

func check_tap(button, key, what):
	var before = fx._played.get(key,-1)
	tap(button)
	await process_frame
	print(what," -> ",key," ",fx._played," playing=",active())
	check(fx._played.get(key,-1)>before,what+" played "+key)
	check(active().size()<=1,what+" overlap")

func verify_hover(button, label):
	await create_timer(.35).timeout
	var prior = fx._played.get("hover",-1)
	move(button)
	await process_frame
	print("motion ",label," ",fx._last_motion," ",fx._played," ",root.gui_get_hovered_control()," playing=",active())
	check(root.gui_get_hovered_control()==button,label+" pointer")
	check(fx._played.get("hover",-1)>prior and active()==["hover"],label+" hover")

func run():
	if DisplayServer.get_name()!="headless" or AudioServer.get_driver_name()!="Dummy" or "/E5/sound/" not in OS.get_user_data_dir().replace("\\","/"):
		quit(9)
		return
	print("ISOLATION ",OS.get_user_data_dir())
	root.size=Vector2i(1280,960)
	var startup=load("res://formal/title_startup.tscn").instantiate()
	root.add_child(startup)
	startup.set_process(false)
	var panel=startup.get_node("Title")
	panel.dismiss_startup_notice()
	var art=panel.get_node("Artwork")
	await process_frame
	move(art.get_node("Menu/Button1"))
	await process_frame
	check(not is_instance_valid(FX._live) and not art.has_node("Click"),"startup silent")
	startup.set_process(true)
	while current_scene==null and is_instance_valid(startup) and not startup._load_failed:
		await process_frame
	p=current_scene
	if p==null:
		quit(8)
		return
	while not p._title_data_initialized: await process_frame
	var lost=[]
	for id in Node.get_orphan_node_ids():
		var item=instance_from_id(id)
		if item is ColorRect and item.get_parent()==null: lost.append(id)
	print("orphan ColorRects after title handoff ",lost)
	check(lost.is_empty(),"no unattached title sheets")
	fx=FX._live
	check(fx._host==p and p._available and panel.get_parent()==p,"real title handoff")
	var settings=art.get_node("Menu/Button6")
	await verify_hover(settings,"title")
	await verify_hover(art.get_node("Menu/Button1"),"single second title move")
	await verify_hover(settings,"single third title move")
	var was_hover=fx._played.get("hover",-1)
	await create_timer(.4).timeout
	move(settings)
	settings.mouse_entered.emit()
	await process_frame
	check(fx._played.get("hover",-1)==was_hover,"stationary title event silent")
	await check_tap(settings,"paper","title settings")
	check(p._overlay==p._settings,"settings shown")
	await check_tap(p._ui.preferences.get_node("Nav2"),"settings_tab","settings tab")
	check(p._ui.preferences._active==2,"settings selected")
	p._close_overlay()
	await process_frame
	var flow=art.get_node("Menu/Button4")
	await check_tap(flow,"paper","title flow")
	var fs=p._navigation._flow_screen
	check(fs.visible and fs.has_node("Route_asuka"),"real flow")
	if fs.visible and fs.has_node("Route_asuka"):
		var route=fs.get_node("Route_asuka")
		await verify_hover(route,"route")
		await check_tap(route,"page","route Asuka")
		check(fs._active_page=="asuka","route selected")
		var kyo=fs.get_node("Route_kyo")
		kyo.grab_focus()
		for down in [true,false]:
			var e=InputEventKey.new()
			e.keycode=KEY_ENTER
			e.physical_keycode=KEY_ENTER
			e.pressed=down
			root.push_input(e,true)
		await process_frame
		check(fs._active_page=="kyo" and active()==["page"],"keyboard route")
		p._close_overlay()
		await process_frame
	await check_tap(art.get_node("Menu/Button5"),"paper","title gallery")
	var g=p._ui.gallery
	check(g.visible and g._content.has_node("Filter_asuka"),"real gallery")
	if g.visible and g._content.has_node("Filter_asuka"):
		var filter=g._content.get_node("Filter_asuka")
		await verify_hover(filter,"gallery")
		await check_tap(filter,"page","gallery filter")
		check(g._view().filter=="asuka","gallery selected")
		var history=fx._played.duplicate()
		await create_timer(.36).timeout
		g._refresh()
		await process_frame
		filter_button(g._content,"渡来明日香").mouse_entered.emit()
		await process_frame
		check(fx._played==history,"rebuild and stationary cursor silent")
		await check_tap(filter_button(g._content,"山科京"),"page","gallery rapid Kyo")
		await check_tap(filter_button(g._content,"玉泉日和子"),"page","gallery rapid Hiyoko")
		p._close_overlay()
		await process_frame
	check(FX.TONES.size()==14 and not FX.audition("settings_tab"),"14 public auditions")
	for key in FX.TONES:
		check(FX.audition(key) and fx._solo==key and active()==[key],"solo "+key)
		var voice=fx._bank[key]
		var expected=FX.SOFT.get(key,[key,1.,0.])
		print("voice ",key," ",voice.stream.resource_path," pitch ",voice.pitch_scale," db ",voice.volume_db," bus ",voice.bus)
		check(voice.stream.resource_path=="res://assets/h12_audio/"+expected[0]+".wav" and voice.bus==FX.BUS and is_equal_approx(voice.pitch_scale,expected[1]) and is_equal_approx(voice.volume_db,expected[2]),"mapping "+key)
		check(not voice.stream.resource_path.ends_with("/page.wav"),"no old page "+key)
	check(FX.audition("all") and active().is_empty(),"second audition stops")
	await process_frame
	FX.cue("page")
	FX.cue("paper")
	FX.cue("ok")
	check(active()==["page"],"one action per frame")
	await process_frame
	FX.cue("ok")
	check(active()==["ok"],"confirm replaces navigation")
	for bus in [FX.BUS,&"Master"]:
		var idx=AudioServer.get_bus_index(bus)
		AudioServer.set_bus_mute(idx,true)
		FX.sync_mix()
		check(active().is_empty() and not FX.audition("page"),str(bus)+" mute")
		AudioServer.set_bus_mute(idx,false)
		var db=AudioServer.get_bus_volume_db(idx)
		AudioServer.set_bus_volume_db(idx,-80.)
		check(not FX.audition("paper"),str(bus)+" minimum")
		AudioServer.set_bus_volume_db(idx,db)
	var page = load("res://formal/ui/audio_sheet.gd").new()
	p.add_child(page)
	page.set_process_input(false)
	page._note = Label.new()
	page._mix = Button.new()
	page.add_child(page._note)
	page.add_child(page._mix)
	page._toggle()
	page._listen("page")
	check("开启音效" in page._note.text and fx._quiet and page._mix.text == "开启音效","local mute hint")
	check(not FX.audition("ok") and fx._quiet,"local mute retained")
	page._toggle()
	check(page._note.text==page.HINT and not fx._quiet,"local mute hint clears")
	page.queue_free()
	check(FX.audition("page") and active()==["page"],"unmute")
	FX.stop_audition()
	print("E5_SOUND checks=",checks," failures=",failures)
	current_scene=null
	p.queue_free()
	await create_timer(.3).timeout
	quit(1 if failures else 0)

