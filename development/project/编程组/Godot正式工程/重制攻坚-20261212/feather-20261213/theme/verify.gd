extends SceneTree

var failures := 0
var checks := 0

func _initialize() -> void:
	run.call_deferred()

func check(ok: bool, label: String) -> void:
	checks += 1
	if not ok:
		failures += 1
		print("FAIL ",label)

func hover(node:Control, label:String) -> void:
	var motion := InputEventMouseMotion.new()
	motion.position = node.get_global_transform_with_canvas() * (node.size*.5)
	motion.global_position = motion.position
	root.push_input(motion,true)
	if root.gui_get_hovered_control() != node:
		print("miss ",label," ",motion.position," hovered ",root.gui_get_hovered_control())
	await create_timer(0.74).timeout
	for popup in node.get_children(true):
		if popup is PopupPanel:
			for child in popup.get_children(true):
				if child is Label and child.theme_type_variation == &"TooltipLabel":
					var style = popup.get_theme_stylebox("panel")
					print("tip ", label, " ", child.text," ",popup.size, " ", style.bg_color.to_html(), " ", child.get_theme_color("font_color").to_html()," ",child.get_theme_font_size("font_size"))
					check(child.text == node.tooltip_text and style.bg_color == Color("#fffbf2") and style.shadow_size == 5 and child.get_theme_color("font_color") == Color("#213f60") and child.get_theme_font_size("font_size")==18, label)
					return
	check(false, label+" popup not created")

func popup_ok(menu:PopupMenu, label:String) -> void:
	var skin = menu.get_theme_stylebox("panel")
	print("menu ", label," ", menu.item_count," ", skin.bg_color.to_html()," hover ",menu.get_theme_color("font_hover_color").to_html()," check ",menu.get_theme_icon("radio_checked").get_size())
	check(skin.bg_color == Color("#fffbf2") and skin.shadow_size == 6 and menu.get_theme_color("font_color")==Color("#213f60") and menu.get_theme_icon("radio_checked").get_width() == 18, label)

func run() -> void:
	if DisplayServer.get_name() != "headless" or AudioServer.get_driver_name() != "Dummy" or "/D4/theme/" not in OS.get_user_data_dir().replace("\\","/"):
		quit(9)
		return
	print("ISOLATION ",OS.get_user_data_dir())
	root.size = Vector2i(1280,960)
	var startup = load("res://formal/title_startup.tscn").instantiate()
	root.add_child(startup)
	startup.set_process(false)
	var title = startup.get_node("Title")
	title.dismiss_startup_notice()
	await process_frame
	await process_frame
	await hover(title.get_node("Artwork/Help"), "title")
	var shared = startup.theme
	startup.set_process(true)
	while current_scene == null and is_instance_valid(startup) and not startup._load_failed:
		await process_frame
	if current_scene == null:
		quit(8)
		return
	var player = current_scene
	check(player.scene_file_path=="res://formal/player.tscn" and title.get_parent()==player,"title/player handoff")
	await process_frame
	await process_frame
	await create_timer(.4).timeout
	var current_title = player.get_node("Title")
	current_title.dismiss_startup_notice()
	check(player.theme == shared, "same title/player resource")
	current_title.hide()
	player._story.show()
	player._dialogue.show()
	var actions = player._ui.actions
	actions.set_note("test")
	actions.show()
	await process_frame
	await hover(actions.get_node("Action11"), "player annotation")
	player._story.hide()
	var pref = player._ui.preferences
	var advanced = player.get_node("Settings/Card")
	player.get_node("Settings").show()
	advanced.hide()
	pref.show()
	await process_frame
	await hover(pref.get_node("H12Heading/Help"), "preferences with local theme")
	popup_ok(advanced.get_node("WindowMode").get_popup(),"window mode")
	popup_ok(advanced.get_node("CreditsPresentation").get_popup(),"credits")
	popup_ok(player._navigation._speech_log.people.get_popup(),"log speaker filter")
	check(player._navigation._speech_log.search.shortcut_keys_enabled, "log search shortcuts")
	check(player._ui.storage.theme.get_font_size("font_size","TooltipLabel")==18,"storage local font")
	if advanced.has_node("NPSettings"):
		popup_ok(advanced.get_node("NPSettings").get_popup(),"NP")
	else:
		check(false,"missing NPSettings")
	for key in player._np_settings_menus:
		popup_ok(player._np_settings_menus[key], "NP/"+key)
	var flow = player._navigation._flow_screen
	var previous_page = flow._active_page
	flow._active_page = "common"
	flow._sheets.directory(true)
	var edit = flow._sheets._search
	check(edit.get_theme_stylebox("focus").border_width_bottom == 2 and edit.get_theme_color("font_selected_color")==Color("#fffbf2"),"chapter search focus and selection")
	var edit_menu = edit.get_menu()
	popup_ok(edit_menu,"native line edit")
	check(edit.context_menu_enabled and edit.shortcut_keys_enabled and edit_menu.get_item_index(LineEdit.MENU_COPY)>=0 and edit_menu.get_item_index(LineEdit.MENU_PASTE)>=0, "edit commands retained")
	flow._sheets.dismiss()
	flow._active_page = previous_page
	var fx = load("res://formal/ui/interface_audio.gd")
	var audio = fx._live
	check(fx.TONES.size()==14 and not fx.audition("settings_tab"), "14 public tones")
	for i in 9:
		var tab = pref.get_node("Nav%d"%i)
		check(tab.get_meta("ui_no_hover",false) and tab.get_meta("ui_tone") == "settings_tab","nav %d"%i)
		var before = audio._played.get("hover",-1)
		tab.mouse_entered.emit()
		check(before == audio._played.get("hover",-1),"hover suppressed %d"%i)
	var nav = pref.get_node("Nav1")
	audio._last_click = -500
	audio._last_hover = -500
	check(audio._play("hover"), "start ordinary hover")
	nav.pressed.emit()
	nav.pressed.emit()
	await process_frame
	var tap = audio._bank.get("settings_tab")
	check(tap != null and tap.playing and not audio._bank.hover.playing and pref._active==1,"tab starts once and hover stopped")
	if tap != null:
		print("sound ", tap.stream.resource_path," ",tap.stream.get_length()," pitch ",tap.pitch_scale," dB ",tap.volume_db," bus ",tap.bus)
		check(is_equal_approx(tap.volume_db,-3.0) and is_equal_approx(tap.pitch_scale,.83) and tap.bus==fx.BUS and tap != audio._bank.hover and tap.stream==audio._bank.hover.stream, "private tone player")
		var first = tap.get_stream_playback()
		pref.get_node("Nav2").pressed.emit()
		await process_frame
		check(not first.is_playing() and tap.playing and pref._active==2, "no overlap on rapid changes")
		check(audio._play("settings_tab") and not audio._play("settings_tab"), "frame de-duplication")
		for bus in [fx.BUS,&"Master"]:
			var idx = AudioServer.get_bus_index(bus)
			AudioServer.set_bus_mute(idx,true)
			fx.sync_mix()
			check(not tap.playing and not audio._play("settings_tab"),str(bus)+" mute")
			AudioServer.set_bus_mute(idx,false)
			var db = AudioServer.get_bus_volume_db(idx)
			AudioServer.set_bus_volume_db(idx,-80)
			await process_frame
			check(not audio._play("settings_tab"),str(bus)+" volume")
			AudioServer.set_bus_volume_db(idx,db)
		check(fx.audition("page") and audio._solo=="page" and audio._bank.page.stream.resource_path.ends_with("/page.wav") and audio._bank.page.pitch_scale == 1.0 and audio._bank.page.volume_db == 0.0,"unmodified page")
		check(fx.audition("hover") and audio._solo=="hover" and not audio._bank.page.playing and audio._bank.hover.volume_db==0.0 and audio._bank.hover.pitch_scale==1.0,"audition isolation")
		check(fx.audition("hover") and audio._solo=="" and not audio._bank.hover.playing,"repeat audition toggles off")
	print("D4_THEME checks=",checks," failures=",failures)
	current_scene = null
	player.queue_free()
	await create_timer(.25).timeout
	quit(1 if failures else 0)

