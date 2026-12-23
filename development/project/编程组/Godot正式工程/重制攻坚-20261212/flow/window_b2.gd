extends SceneTree
## Isolated Windows template probe. Exercises the real title, selector and graph.
var out := OS.get_environment("A1_OUT")
var checks := {}
var facts := {}
var wanted := Vector2i(1280,960)
var deadline := 0
var player
var nav
var screen
var pages := []

func _initialize() -> void:
	deadline = Time.get_ticks_msec()+120000
	var parts := OS.get_environment("A1_SIZE").split("x")
	if parts.size()==2:
		wanted = Vector2i(int(parts[0]),int(parts[1]))
	_run.call_deferred()

func _wait(frames: int) -> void:
	for i in frames:
		await process_frame

func _snap(file: String) -> void:
	for i in 5:
		await process_frame
	await create_timer(.36).timeout
	if DisplayServer.get_name()!="headless":
		await RenderingServer.frame_post_draw
		var image := root.get_texture().get_image()
		checks["png_"+file] = image!=null and not image.is_empty() and image.save_png(out.path_join(file+".png"))==OK

func _exit() -> void:
	checks["final_size"] = root.size==wanted
	var data := {"ok":not checks.values().has(false),"checks":checks,"size":[root.size.x,root.size.y],"facts":facts}
	var f := FileAccess.open(out.path_join("result.json"),FileAccess.WRITE)
	f.store_line(JSON.stringify(data,"\t"))
	f.close()
	print("H12_FLOW_PROBE ",JSON.stringify(data))
	quit(0 if data.ok else 1)

func _run() -> void:
	var scene = load(ProjectSettings.get_setting("application/run/main_scene")).instantiate()
	root.add_child(scene)
	await _wait(3)
	var title = scene.get_node("Title")
	if title.has_method("dismiss_startup_notice"):
		title.dismiss_startup_notice()
	checks["notice_closed"] = not title.startup_notice_active()
	await _wait(3)
	while Time.get_ticks_msec()<deadline:
		if is_instance_valid(current_scene) and current_scene.has_method("_open_title_flow") and current_scene._title_data_initialized:
			player = current_scene
			break
		await process_frame
	checks["title"] = is_instance_valid(player) and player._available
	if not checks.title:
		_exit()
		return
	root.size = wanted
	await _wait(4)
	facts["size_before_progress"] = [root.size.x,root.size.y]
	checks["size"] = root.size==wanted
	checks["window"] = DisplayServer.get_name()!="headless"
	nav = player._navigation
	screen = nav._flow_screen
	var title_button = player.get_node("Title/Artwork/Menu/Button4")
	checks["title_button"] = title_button.tooltip_text == "流程图" and title_button.is_visible_in_tree()
	title_button.pressed.emit()
	await _wait(4)
	checks["entry"] = nav.is_visible_in_tree() and nav._mode=="flow" and screen.is_open() and screen._route_buttons.size()==9
	if not checks.entry:
		_exit()
		return
	facts["progress_initial"] = player.progress_mode_state().active
	checks["default_zoom"] = is_equal_approx(screen._canvas._zoom,.74)
	var marks_ok := true
	for key: String in ["common","asuka","kyo","misaki","hiyoko","naru","ai","kobato","ot","ota","otr","otv","np","prelude"]:
		var asset: Texture2D = screen._book.art(key)
		marks_ok = marks_ok and asset!=null and asset.get_width()>74 and asset.get_height()>35
	checks["full_size_marks"] = marks_ok
	if not screen._book.cleared():
		screen.get_node("ProgressMode").pressed.emit()
		await _wait(2)
		checks["domain_confirmation"] = screen._sheets.mode=="Progress"
		if not checks.domain_confirmation:
			_exit()
			return
		screen._sheets.sheet.get_node("Accept").pressed.emit()
		while Time.get_ticks_msec()<deadline and (not screen.is_open() or not screen._book.cleared()):
			await process_frame
		await _wait(5)
	checks["cleared"] = screen.is_open() and screen._book.cleared()
	if not checks.cleared:
		facts["progress_error"] = player.progress_mode_state().message
		_exit()
		return
	facts["size_after_progress"] = [root.size.x,root.size.y]
	if root.size!=wanted:
		root.size = wanted
	await _wait(5)
	checks["domain_size"] = root.size==wanted
	screen.get_node("FullCatalog").pressed.emit()
	await _wait(2)
	checks["full"] = screen._book.expanded()
	var before := var_to_bytes(nav.export_history())
	screen.get_node("QuickJump").pressed.emit()
	await _wait(3)
	checks["quick"] = screen._sheets.mode=="QuickEntry" and not screen._sheets.sheet.get_node("Entry_naru").disabled
	checks["shield"] = screen._sheets.get_index()>screen.get_node("Route_naru").get_index()
	await _snap("quick")
	screen._sheets.sheet.get_node("Entry_naru").pressed.emit()
	await _wait(5)
	checks["naru"] = screen._active_page=="naru" and screen._section_id=="main" and screen._canvas.cursor.ends_with("/OT:s03_16a.sob")
	await _snap("entry")
	screen._canvas._update_hover(screen._canvas.slot_rect(screen._canvas.cursor).get_center(),false)
	await create_timer(.63).timeout
	checks["preview"] = nav._preview.is_visible_in_tree() and nav._preview.size.x==298
	await _snap("preview")
	screen.clear_pointer()
	checks["preview_off"] = not nav._preview.visible
	screen.get_node("Directory").pressed.emit()
	await _wait(3)
	screen._sheets._search.text = "184"
	screen._sheets._search.text_changed.emit("184")
	await _wait(3)
	checks["search"] = screen._sheets.mode=="Directory" and not screen._sheets._empty.visible
	await _snap("directory")
	screen.cancel_modal()
	screen.get_node("Guide").pressed.emit()
	await _wait(3)
	checks["guide"] = screen._sheets.mode=="Guide" and screen._sheets._ring_buttons.size()==8
	screen._sheets._ring_buttons[3].grab_focus()
	await _snap("guide")
	screen._sheets._ring_buttons[3].pressed.emit()
	await _wait(3)
	checks["guide_committed"] = nav.flow_guide_hero()=="naru"
	checks["common"] = screen.browse_chapter("common","OT:s01_02e.sob",true)
	await _wait(5)
	checks["choices"] = screen._sheets.mode=="Branch"
	if not checks.choices:
		_exit()
		return
	checks["short_sheet"] = screen._sheets.sheet.size.y<505 and absf(screen._sheets.sheet.get_rect().get_center().y-480.)<=1.
	await _snap("options")
	var row: Button
	for button in screen._sheets._list.get_children():
		if button is Button and not button.disabled:
			row = button
			break
	checks["trial_available"] = row!=null
	if not row:
		_exit()
		return
	var menu: String = row.get_meta("menu_id")
	var oid: String = row.get_meta("option_id")
	row.pressed.emit()
	await _wait(2)
	checks["trial_prompt"] = screen._sheets.mode=="TrialPrompt"
	screen._sheets.sheet.get_node("Accept").pressed.emit()
	await _wait(4)
	checks["trial_mark"] = nav._route_atlas._overrides.get("common",{}).get(menu)==oid
	screen.dismiss_choice_popup()
	await _snap("trial")
	var cursor: String = screen._canvas.cursor
	screen._chapter_action(cursor,"choices")
	await _wait(2)
	screen._sheets.sheet.get_node("ResetTrial").pressed.emit()
	await _wait(2)
	screen.dismiss_choice_popup()
	checks["trial_reset"] = not nav._route_atlas._overrides.get("common",{}).has(menu)
	checks["clean_history"] = before==var_to_bytes(nav.export_history())
	screen._canvas.activate("card")
	await _wait(2)
	checks["jump_prompt"] = nav.has_confirmation()
	await _snap("chapter-confirm")
	if nav.has_confirmation():
		nav.cancel_confirmation()
	checks["cancel_clean"] = before==var_to_bytes(nav.export_history()) and not nav.has_confirmation()
	checks["ota"] = screen.browse_chapter("prelude","OTA:24_4e")
	if checks.ota:
		screen.get_node("Sections").pressed.emit()
		await _snap("sections")
		screen.cancel_modal()
		if not screen._view.get("story_guide",{}).get("enabled",false):
			screen._toggle_hint()
		screen._chapter_action(screen._canvas.cursor,"choices")
		checks["ota_hint"] = screen._sheets.mode=="Branch" and screen._sheets.sheet.has_node("GoodHint")
		await _snap("score")
		screen.cancel_modal()
		screen._toggle_hint()
	checks["common_cards"] = screen.browse_chapter("common","OT:s01_02c.sob")
	await create_timer(2.).timeout
	await _snap("common")
	checks["still_clean"] = before==var_to_bytes(nav.export_history())
	_exit()

