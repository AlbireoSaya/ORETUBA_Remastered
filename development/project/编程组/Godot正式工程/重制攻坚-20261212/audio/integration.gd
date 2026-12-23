extends SceneTree
const FX := preload("res://formal/ui/interface_audio.gd")
var checks := {}
var host
var fx

func _initialize() -> void:
	if DisplayServer.get_name() != "headless" or "/audio/light/" not in OS.get_user_data_dir().replace("\\","/").to_lower():
		quit(2)
		return
	run.call_deferred()

func check(label: String, value: bool) -> void:
	checks[label] = value
	if not value:
		print("FAILED ", label)

func settle(n:=2) -> void:
	for i in n:
		await process_frame

func recent() -> Array:
	return fx._played.keys().filter(func(k):return fx._played[k] >= Engine.get_process_frames()-2)

func run() -> void:
	host = load("res://formal/player.tscn").instantiate()
	root.add_child(host)
	current_scene = host
	await settle(5)
	fx = FX._live
	var ui = host._ui
	var settings = ui.preferences
	var nav = host._navigation
	check("installed",is_instance_valid(fx) and fx.get_parent()==ui)
	check("old_players_retired", not ui.artwork.has_node("Click") and not "_hover_sound" in nav and not "down_sound" in ui)
	check("no_startup_press",fx._played.is_empty())
	host._title.dismiss_startup_notice()
	await settle(4)
	ui.artwork._photo.pressed.emit()
	await settle()
	check("photo_only_page",recent()==["page"])
	await settle()
	ui.artwork.get_node("Menu/Button6").pressed.emit()
	await settle()
	check("title_opens_system_once",host._overlay==host._settings and recent()==["paper"])
	await settle()
	settings._tabs[3].pressed.emit()
	await settle()
	check("tab_page_only",settings._active==3 and recent()==["page"])
	await settle()
	settings._sound_list.pressed.emit()
	await settle()
	var modal = host.get_node_or_null("SystemSheet")
	check("actual_sheet_opened",modal!=null and recent()==["paper"])
	if modal!=null:
		var list = modal.get_node("AudioList")
		list._rows.all.pressed.emit()
		await settle()
		check("modal_preview_isolated",fx._solo=="all" and recent()==["all"])
		await settle()
		modal.cancel.pressed.emit()
		await settle()
		check("modal_back_only",fx._solo.is_empty() and not fx._bank.all.playing and recent()==["back"])
		await settle()
		settings._sound_list.pressed.emit()
		await settle()
		modal = host.get_node("SystemSheet")
		modal.card.get_node("VolumeSettings").pressed.emit()
		await settle()
		check("return_volume",host._overlay==host._settings and settings._active==3 and settings._pages[3].is_ancestor_of(root.gui_get_focus_owner()))
	await settle()
	settings._change("se_volume",0.0)
	settings._change("master_volume",0.7)
	settings._change("ui_volume",0.4)
	var master := AudioServer.get_bus_index("Master")
	var bus := AudioServer.get_bus_index(FX.BUS)
	FX.cue("finish")
	check("independent_mixer",fx._bank.finish.playing and is_equal_approx(db_to_linear(AudioServer.get_bus_volume_db(master)),0.7) and is_equal_approx(db_to_linear(AudioServer.get_bus_volume_db(bus)),0.4) and AudioServer.is_bus_mute(AudioServer.get_bus_index("FormalEffect")))
	settings._change("ui_volume",0.0)
	check("ui_mute_interrupt",not fx._bank.finish.playing and not AudioServer.is_bus_mute(master))
	settings._change("ui_volume",1.0)
	FX.cue("all")
	settings._change("master_volume",0.0)
	check("master_mute_interrupt",not fx._bank.all.playing and AudioServer.is_bus_mute(master))
	settings._change("master_volume",1.0)
	settings._change("mute_unfocused",true)
	FX.cue("finish")
	ui.system_hub._notification(Node.NOTIFICATION_WM_WINDOW_FOCUS_OUT)
	check("blur_stop",not fx._bank.finish.playing and AudioServer.is_bus_mute(master))
	ui.system_hub._notification(Node.NOTIFICATION_WM_WINDOW_FOCUS_IN)
	check("focus_no_tail",not fx._bank.finish.playing and not AudioServer.is_bus_mute(master))
	await settle(4)
	host._close_overlay()
	await settle()
	check("exit_settings_back",recent()==["back"])
	await settle()
	host._replay.pressed.emit()
	ui.actions._buttons[0].pressed.emit()
	await settle()
	check("proxy_replay_quiet",recent().is_empty())
	nav._set_notice("此句语音暂不可播放。")
	check("navigation_issue",recent()==["issue"])
	await settle(4)
	host._save_slot("test-invalid")
	check("bad_save_never_success",recent()==["issue"])
	var result := {"ok":not checks.values().has(false),"checks":checks,"played":fx._played}
	var file := FileAccess.open(OS.get_environment("APPDATA").path_join("actual.json"), FileAccess.WRITE)
	file.store_line(JSON.stringify(result,"  "))
	file.close()
	print("AUDIO PLAYER ",result.ok," ",result)
	host.queue_free()
	await settle(4)
	quit(0 if result.ok else 1)
