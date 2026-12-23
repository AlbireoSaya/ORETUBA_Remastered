extends SceneTree
## Mounted Player control behavior with bounded local story events; no writes outside isolated test data.
var host
var ui
var checks := {}
var replies := []
func _initialize() -> void:
	if DisplayServer.get_name()!="headless" or not OS.get_user_data_dir().replace("\\","/").to_lower().contains("/core/light/"):
		quit(2)
		return
	call_deferred("_run")

func mark(tag:String,ok:bool) -> void:
	checks[tag]=ok
	if not ok:printerr("CHECK_FAILED ",tag)

func _line(id:String) -> Dictionary:
	return {"kind":"line","source":"fixture","scene":"resume","step":id,"text":"看得见街角的灯光。","speaker":"明日香"}

func _choice() -> Dictionary:
	return {"kind":"choice","source":"fixture","scene":"resume","step":"menu","options":[{"id":"a","text":"沿着小路走"},{"id":"b","text":"到车站去"}]}

func _modes(mode:String,enabled:bool,case_id:String,restore:bool=false,unread:bool=false) -> void:
	ui.local_read_mode=""
	ui.values.skip_read_only=false
	ui.values.resume_auto_after_choice=enabled
	ui.values.resume_skip_after_choice=enabled
	host._present(_line("old"))
	ui.toggle_reading_mode(mode)
	mark(case_id+"_armed",ui.mode==mode)
	host._present(_choice())
	mark(case_id+"_pause",ui.mode.is_empty() and host._choice.visible)
	ui.tick(.01)
	mark(case_id+"_hold",ui.mode.is_empty() and host._state.kind=="choice")
	ui.values.skip_read_only=unread
	host._present(_line("next"),restore)
	ui.tick(.01)
	var expected:=mode if enabled and not restore and not unread else ""
	mark(case_id+"_resume",ui.mode==expected and not ui.system_hub._choice_pending and host._state.step=="next")
	ui.local_read_mode=""
	ui.values.skip_read_only=false

func _transition(kind:String) -> void:
	host._present(_line("stale"))
	var state=host._state
	var card=host._h12_chapter
	card.cue("OT:s01_02a.sob","OT:s01_02b.sob")
	var pending:={"kind":"line","source":"OT","scene":"s01_02b.sob"}
	mark(kind+"_held",card.hold(pending,false))
	card.pending={}
	var previous:int=host._message.visible_characters
	host._advance()
	host._choose("stale")
	mark(kind+"_guard",host._message.visible_characters==previous and card.visible and is_same(state,host._state))
	for down in [true,false]:
		var e
		match kind:
			"mouse":
				e=InputEventMouseButton.new()
				e.button_index=MOUSE_BUTTON_LEFT
				e.position=Vector2(700,500)
			"controller":
				e=InputEventJoypadButton.new()
				e.button_index=JOY_BUTTON_A
			_:
				e=InputEventKey.new()
				e.keycode=KEY_ENTER
				e.physical_keycode=KEY_ENTER
		e.pressed=down
		Input.parse_input_event(e)
		await process_frame
	mark(kind+"_released",not card.visible and host._story.visible and is_same(host._state,state))
	if card.visible:card.release()

func _run() -> void:
	host=load("res://formal/player.tscn").instantiate()
	root.add_child(host)
	current_scene=host
	var deadline:=Time.get_ticks_msec()+65000
	while not host._title_data_initialized:
		if Time.get_ticks_msec()>deadline:
			printerr("Player timeout")
			quit(1)
			return
		await process_frame
	mark("available",host._available and host._ensure_full_presentation())
	ui=host._ui
	for caption:String in ["无边框","窗口"]:
		ui._setting_changed("window_mode",caption)
		ui._sync_window_settings()
		mark("window_"+caption,host._settings.mode_name()==caption and ui.values.window_mode==caption and root.borderless==(caption=="无边框"))
	host.quick_storage_finished.connect(func(id,action,status,message):replies.append([id,action,status,message]))
	for opts in [[true,true],[true,false],[false,true]]:
		host._quick_load_owner=130+replies.size()
		host._quick_cancel_requested=not opts[0]
		host._finish_quick_input(opts[0],opts[1])
	mark("backup_receipt",replies[0]==[130,"load","loaded","快速档最新记录已损坏，已从备份读取。"])
	mark("regular_receipt",replies[1]==[131,"load","loaded","已读取快速存档。"])
	mark("cancel_receipt",replies[2]==[132,"load","failed","已取消快速读档。"] and host._quick_load_owner==0)
	ui.values.auto_save="关闭"
	ui.values.reduce_motion=true
	ui._apply_preferences()
	host._title.hide()
	host._story.show()
	host._dialogue.show()
	host._playing=true
	_modes("自动",true,"auto")
	_modes("快进",true,"skip")
	_modes("自动",false,"manual")
	_modes("快进",false,"manual_skip")
	_modes("自动",true,"restore",true)
	_modes("快进",true,"unread",false,true)
	for device:String in ["key","controller","mouse"]:
		await _transition(device)
	host._playing=false
	host._state={}
	current_scene=null
	host.queue_free()
	host=null
	ui=null
	await create_timer(.4).timeout
	var result:=not checks.values().has(false)
	var output:=FileAccess.open(OS.get_environment("APPDATA").path_join("integration.json"),FileAccess.WRITE)
	output.store_string(JSON.stringify({"ok":result,"checks":checks},"  "))
	output.close()
	print("INTEGRATION_R02 ",result," checks=",checks.size())
	quit(0 if result else 1)
