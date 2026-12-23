extends SceneTree
## Mixed pointer / keyboard / gamepad regression against the actual guide dialog.
const Nav := preload("res://formal/navigation.gd")
const Paths := preload("res://formal/data_paths.gd")
const FX := preload("res://formal/ui/interface_audio.gd")
var checks := {}
var trace := []
var opens := 0
var nav
var chart
var sheets

func _initialize() -> void:
	_run.call_deferred()

func key(code: Key) -> void:
	for down in [true,false]:
		var event := InputEventKey.new()
		event.keycode = code
		event.pressed = down
		root.push_input(event,true)

func pad(code: JoyButton) -> void:
	for down in [true,false]:
		var event := InputEventJoypadButton.new()
		event.button_index = code
		event.pressure = 1.0 if down else 0.0
		event.pressed = down
		root.push_input(event,true)

func move(point: Vector2) -> void:
	var event := InputEventMouseMotion.new()
	event.global_position = point
	event.position = point
	root.push_input(event,true)

func verify(step: String, role: String) -> void:
	var focus := root.gui_get_focus_owner()
	var expected: String = chart._route_names[role] if role else "自由探索"
	var marked: Array = sheets._ring_buttons.filter(func(b):return b.get_meta("aim",false))
	checks[step] = focus!=null and focus.name=="Hero_"+role and sheets._hero_name.text==expected and marked==[focus]
	trace.append([step,focus.name if focus else "",sheets._hero_name.text,nav.flow_guide_hero()])

func _run() -> void:
	root.size=Vector2i(1280,960)
	nav=Nav.new()
	root.add_child(nav)
	await process_frame
	if not nav.configure(Paths.flow_dir(),Paths.root(),Callable(),null,Paths.flow_dir().path_join("chapter-directory-r01.json")):
		quit(2)
		return
	if AudioServer.get_bus_index(FX.BUS)<0:
		AudioServer.add_bus()
		AudioServer.set_bus_name(AudioServer.bus_count-1,FX.BUS)
	FX.install(nav,nav)
	nav.bind_cleared_chapters(func():return true,func(_id):return {"available":true})
	nav.bind_entry_availability(func(e):return e.kind=="prelude")
	nav.bind_flow_guide_context(func():return {"1":0,"2":0,"3":0,"681":0})
	nav.bind_flow_guide_gallery(func():return {},func():return "cleared",func(_n):return false)
	nav.begin_epoch("flow-b2-r02")
	nav.open_flow("common")
	await process_frame
	chart=nav._flow_screen
	sheets=chart._sheets
	chart._guide_button.pressed.connect(func():opens+=1)
	var before:=var_to_bytes(nav.export_history())
	key(KEY_G)
	await process_frame
	await process_frame
	checks["g_once"]=opens==1 and FX._live._bank.has("guide") and FX._live._bank.guide.playing and not FX._live._bank.has("ok")
	verify("free","")
	key(KEY_RIGHT)
	await process_frame
	verify("right","asuka")
	move(sheets._ring_buttons[3].get_global_rect().get_center())
	await process_frame
	verify("hover","naru")
	move(Vector2(436,519))
	await process_frame
	verify("leave","asuka")
	checks["not_committed"]=nav.flow_guide_hero()==""
	key(KEY_ENTER)
	await process_frame
	checks["enter"]=nav.flow_guide_hero()=="asuka" and not sheets.visible
	chart._guide_button.pressed.emit()
	await process_frame
	verify("selected","asuka")
	key(KEY_RIGHT)
	await process_frame
	verify("kyo","kyo")
	move(sheets._ring_buttons[3].get_global_rect().get_center())
	await process_frame
	verify("hover_again","naru")
	move(Vector2(436,519))
	await process_frame
	verify("return","kyo")
	pad(JOY_BUTTON_A)
	await process_frame
	checks["pad_accept"]=nav.flow_guide_hero()=="kyo" and not sheets.visible
	key(KEY_G)
	await process_frame
	move(sheets._ring_buttons[2].get_global_rect().get_center())
	await process_frame
	verify("hover_on_enter","hiyoko")
	key(KEY_ENTER)
	await process_frame
	checks["hover_accept"]=nav.flow_guide_hero()=="hiyoko" and not sheets.visible
	move(Vector2(436,519))
	key(KEY_G)
	await process_frame
	move(sheets._ring_buttons[3].get_global_rect().get_center())
	await process_frame
	key(KEY_RIGHT)
	await process_frame
	move(Vector2(436,519))
	await process_frame
	verify("navigate_during_hover","ai")
	move(sheets._ring_buttons[3].get_global_rect().get_center())
	await process_frame
	key(KEY_RIGHT)
	key(KEY_LEFT)
	await process_frame
	move(Vector2(436,519))
	await process_frame
	verify("navigate_back_during_hover","naru")
	# The standalone Navigation host lacks Player._return_from_overlay,
	# so use the same cancel entry point the player calls on Escape.
	checks["cancel_handled"]=chart.cancel_modal()
	await process_frame
	checks["cancel"]=not sheets.visible and nav.flow_guide_hero()=="hiyoko"
	checks["history"]=before==var_to_bytes(nav.export_history())
	var result: Dictionary={"ok":not checks.values().has(false),"checks":checks,"trace":trace}
	print("FLOW_MIXED ",JSON.stringify(result))
	nav.queue_free()
	await process_frame
	await process_frame
	quit(0 if result.ok else 1)
