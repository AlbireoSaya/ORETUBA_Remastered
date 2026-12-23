extends SceneTree
## Release's private desktop only. No screenshots, video or sound capture.
const TARGET := "OT:s01_13d.sob"
var checks := {}
var facts := {}
var out: String
var wanted: Vector2i
var deadline: int
var player
var nav

func _initialize() -> void:
	out = OS.get_environment("A1_OUT").replace("\\","/")
	var profile := OS.get_user_data_dir().replace("\\","/")
	var dimensions := OS.get_environment("A1_SIZE").split("x")
	if out.is_empty() or not profile.begins_with(out+"/roaming/") or dimensions.size()!=2 or DisplayServer.get_name()=="headless":
		quit(2)
		return
	wanted = Vector2i(int(dimensions[0]),int(dimensions[1]))
	deadline = Time.get_ticks_msec()+120000
	run.call_deferred()


func settle(frames: int=4) -> void:
	for i in frames:
		await process_frame


func finish() -> void:
	checks["window"] = DisplayServer.get_name()!="headless" and OS.has_feature("template_release")
	checks["size"] = root.size==wanted
	var result := {"ok":not checks.values().has(false),"checks":checks,"facts":facts,"size":[root.size.x,root.size.y]}
	var file := FileAccess.open(out.path_join("result.json"),FileAccess.WRITE)
	if file==null:
		quit(3)
		return
	file.store_line(JSON.stringify(result,"\t"))
	file.close()
	print("CHAPTERS ",JSON.stringify(result))
	quit(0 if result.ok else 1)


func run() -> void:
	var scene = load(ProjectSettings.get_setting("application/run/main_scene")).instantiate()
	root.add_child(scene)
	await settle(3)
	var title = scene.get_node("Title")
	if title.has_method("dismiss_startup_notice"):
		title.dismiss_startup_notice()
	await settle()
	while Time.get_ticks_msec()<deadline:
		if is_instance_valid(current_scene) and current_scene.has_method("_open_title_flow") and current_scene._title_data_initialized:
			player = current_scene
			break
		await process_frame
	checks["title"] = is_instance_valid(player) and player._available
	if not checks.title:
		finish()
		return
	root.size = wanted
	await settle()
	nav = player._navigation
	var screen = nav._flow_screen
	var button = player.get_node("Title/Artwork/Menu/Button4")
	checks["flow_button"] = button.tooltip_text=="流程图" and button.is_visible_in_tree()
	button.pressed.emit()
	await settle()
	checks["entry"] = nav.is_visible_in_tree() and screen.is_open()
	if not checks.entry:
		finish()
		return
	if not screen._book.cleared():
		checks["locked_personal"] = not player.chapter_offer(TARGET).get("available",false)
		screen.get_node("ProgressMode").pressed.emit()
		await settle(2)
		checks["progress_prompt"] = screen._sheets.mode=="Progress"
		if not checks.progress_prompt:
			finish()
			return
		screen._sheets.sheet.get_node("Accept").pressed.emit()
		while Time.get_ticks_msec()<deadline and (not screen.is_open() or not screen._book.cleared()):
			await process_frame
		await settle(5)
	checks["cleared"] = screen.is_open() and screen._book.cleared() and player.chapter_offer(TARGET).get("available",false)
	if not checks.cleared:
		finish()
		return
	root.size = wanted
	facts["directory_page"] = nav._history.route_canonical_page(TARGET)
	if not screen._book.expanded():
		screen._switch_catalog(true)
		await settle()
	checks["expanded"] = screen._book.expanded()
	# This card belongs to Kyo's main page and requires row-0 of the 13b fork.
	checks["browse"] = screen.browse_chapter("kyo",TARGET)
	await settle()
	facts["cursor"] = screen._canvas.cursor
	if not checks.browse:
		finish()
		return
	var before := var_to_bytes(nav.export_history())
	screen._canvas.activate("card")
	await settle(2)
	checks["prompt"] = nav.has_confirmation() and nav._pending_chapter==TARGET and not player._playing
	if not checks.prompt:
		finish()
		return
	nav._cancel.pressed.emit()
	await settle(2)
	checks["cancel"] = not nav.has_confirmation() and not player._playing and before==var_to_bytes(nav.export_history())
	screen._canvas.activate("card")
	await settle(2)
	checks["repeat"] = nav.has_confirmation() and nav._pending_chapter==TARGET and not nav._accept.disabled
	if not checks.repeat:
		finish()
		return
	nav._accept.pressed.emit()
	await settle(5)
	var limit := mini(Time.get_ticks_msec()+16000,deadline)
	while Time.get_ticks_msec()<limit and player.current_state().get("kind")!="line":
		await process_frame
	var live: Dictionary=player.current_state()
	facts["reference"] = live.get("reference",{})
	facts["manuscript_id"] = live.get("manuscript_id","")
	checks["entered"] = player._playing and player._story.is_visible_in_tree() and not nav.is_visible_in_tree()
	checks["first_line"] = live.get("kind")=="line" and facts.reference=={"source":"OT","scene":"s01_13d.sob","step":"line-13"}
	checks["manuscript"] = facts.manuscript_id=="ot/s01_13d#3"
	finish()

