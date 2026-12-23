extends SceneTree
## Actual player in release/light.py's isolated profile. Here every entry goes through the UI jump prompt.
var result := {"ok":false,"checks":{},"targets":{}}
var player
var nav
var screen
var deadline := 0
var desktop := false
var requested := Vector2i(1280,960)

func _resize(stage: String) -> void:
	result["screens"][stage]=[root.size.x,root.size.y]
	if root.size!=requested:
		root.size=requested
	for i in 5:
		await process_frame
	result.checks["window_"+stage]=root.size==requested
const PICKS := {
	"OT":["common","OT:s01_02e.sob"],
	"OTR":["ai","OTR:s03c_06a.tob"],
	"OTV":["misaki","OTV:M07_01"],
	"OTA":["prelude","OTA:24_4e"],
	"NP":["asuka","NP:np-v101-bgi1539:data01100.arc:a01_b0"],
	"Prelude":["prelude","Prelude:p02_01b.sob"]
}

func _initialize() -> void:
	deadline = Time.get_ticks_msec()+125000
	desktop = DisplayServer.get_name()!="headless"
	if desktop:
		result["screens"]={}
		var dims := OS.get_environment("A1_SIZE").split("x")
		if dims.size()==2:
			requested=Vector2i(int(dims[0]),int(dims[1]))
	_run.call_deferred()

func _save() -> void:
	if desktop:
		result["size"]=[root.size.x,root.size.y]
		result.checks["window_final"]=root.size==requested
	result.ok = not result.checks.values().has(false)
	var output := FileAccess.open(OS.get_environment("A1_OUT").path_join("result.json" if desktop else "integration.json"),FileAccess.WRITE)
	output.store_line(JSON.stringify(result,"\t"))
	output.close()
	print("FLOW_INTEGRATION ",JSON.stringify(result))
	quit(0 if result.ok else 1)

func _run() -> void:
	var first = load(ProjectSettings.get_setting("application/run/main_scene")).instantiate()
	root.add_child(first)
	await process_frame
	first.get_node("Title").dismiss_startup_notice()
	while Time.get_ticks_msec()<deadline:
		if is_instance_valid(current_scene) and current_scene.has_method("_open_title_flow") and current_scene._title_data_initialized:
			player=current_scene
			break
		await process_frame
	result.checks.title = is_instance_valid(player) and player._available
	if not result.checks.title:
		_save()
		return
	if desktop:
		await _resize("personal")
	nav = player._navigation
	screen = nav._flow_screen
	player.get_node("Title/Artwork/Menu/Button4").pressed.emit()
	await process_frame
	result.checks.open=screen.is_open() and nav._mode=="flow"
	var before := var_to_bytes(nav.export_history())
	var personal_before := var_to_bytes(player._session.profile())
	var personal_available: bool = screen._book.entry("naru").is_empty()
	screen.get_node("ProgressMode").pressed.emit()
	await process_frame
	screen.cancel_modal()
	result.checks.progress_cancel = var_to_bytes(nav.export_history())==before and player.progress_mode_state().active=="personal"
	screen.get_node("ProgressMode").pressed.emit()
	screen._sheets.sheet.get_node("Accept").pressed.emit()
	while Time.get_ticks_msec()<deadline and (not screen.is_open() or not screen._book.cleared()):
		await process_frame
	result.checks.switched_to_cleared = screen.is_open() and screen._book.cleared()
	if not result.checks.switched_to_cleared:
		_save()
		return
	if desktop:
		await _resize("cleared")
	var all := {}
	var ready := {}
	var unavailable := []
	for c: Dictionary in player.progress_chapters():
		var source: String = c.id.get_slice(":",0)
		all[source]=all.get(source,0)+1
		if c.available:
			ready[source]=ready.get(source,0)+1
		else:
			unavailable.append(c.id)
	result["chapter_rows"]=all
	result["usable"]=ready
	result["unavailable"]=unavailable
	result.checks["all_offered"]=unavailable.is_empty() and all=={"OT":388,"OTA":166,"OTR":32,"OTV":27,"NP":26,"Prelude":50}
	screen.get_node("HelpButton").pressed.emit()
	await process_frame
	var help = player.get_node_or_null("SystemSheet")
	result.checks["flow_help"]=help!=null and help.is_visible_in_tree() and screen.is_open()
	if help:
		help.cancel.pressed.emit()
		await process_frame
	result.checks["help_returns"]=screen.is_open() and screen.can_process()
	for source: String in PICKS:
		var pair: Array = PICKS[source]
		var node: String = pair[1]
		if not screen.is_open():
			if player._playing:
				player._flow_route_page=""
				player._show_title(true,false)
				await process_frame
				await process_frame
			player.get_node("Title/Artwork/Menu/Button4").pressed.emit()
			await process_frame
		if not screen.is_open():
			result.checks["reopen_"+source]=false
			break
		if not screen._book.expanded():
			screen._switch_catalog(true)
		var stats := {}
		result.targets[source]=stats
		stats["node"]=node
		stats["offer"]=player.chapter_offer(node).get("kind","")
		stats["located"]=screen.browse_chapter(pair[0],node)
		if not stats.located:
			result.checks["located_"+source]=false
			continue
		var actual_history := var_to_bytes(nav.export_history())
		screen._canvas.activate("card")
		stats["prompt"]=nav.has_confirmation()
		nav.cancel_confirmation()
		stats["cancel_clean"]=not nav.has_confirmation() and actual_history==var_to_bytes(nav.export_history())
		screen._canvas.activate("card")
		if nav.has_confirmation():
			nav._accept.pressed.emit()
		var until := Time.get_ticks_msec()+22000
		while Time.get_ticks_msec()<until and (nav._restoring or (player._playing and not player._state.get("kind") in ["line","choice","blocked"])):
			await process_frame
		await process_frame
		var state: Dictionary=player._state
		if state.get("kind")=="action":
			stats["command"]=state.get("action",{}).get("command","")
		var reference: Dictionary=player._reference(state)
		stats["state"]=state.get("kind","")
		stats["actual"]=str(reference.get("source",""))+":"+str(reference.get("scene",""))
		stats["playing"]=player._playing and player._overlay==null
		stats["runtime_current"]=str(nav._current_source)
		stats["notice"]=nav._flow_notice.text if nav._flow_notice.visible else ""
		if stats.state=="blocked": stats["error"]=state.get("reason","")
		result.checks["jump_"+source]=stats.prompt and stats.cancel_clean and stats.playing and stats.state!="blocked" and (stats.actual==node or stats.runtime_current==node)
		result.checks["dialogue_"+source]=stats.playing and stats.state=="line"
		if stats.playing and stats.state=="line":
			player._open_navigation(true)
			await process_frame
			if screen.is_open():
				var same := var_to_bytes(nav.export_history())
				screen._locate_current()
				await process_frame
				var g = screen._canvas
				stats["in_story_current"]=str(g._slots.get(g.cursor,{}).get("data",{}).get("node_id",""))
				stats["ingame_clean"]=same==var_to_bytes(nav.export_history())
				result.checks["live_"+source]=stats.in_story_current==node and stats.ingame_clean
				nav.close()
				await process_frame
			else:
				result.checks["live_"+source]=false
		if player._playing:
			player._flow_route_page = ""
			player._show_title(true,false)
			await process_frame
			await process_frame
		elif nav.visible:
			nav.close()
		print("ENTRY ",source," ",JSON.stringify(stats))
	if not screen.is_open() and not player._playing and not player._overlay:
		player.get_node("Title/Artwork/Menu/Button4").pressed.emit()
		await process_frame
	if screen.is_open() and screen._book.cleared():
		screen.get_node("ProgressMode").pressed.emit()
		await process_frame
		screen._sheets.sheet.get_node("Accept").pressed.emit()
		var return_limit := Time.get_ticks_msec()+16000
		while Time.get_ticks_msec()<return_limit and (not screen.is_open() or screen._book.cleared()):
			await process_frame
		result.checks["roundtrip"]=screen.is_open() and not screen._book.cleared() and personal_available and screen._book.entry("naru").is_empty()
		result.checks["personal_preserved"]=personal_before==var_to_bytes(player._session.profile())
		result.checks["no_drafts"]=nav._route_atlas._overrides.is_empty()
		if desktop:
			await _resize("return")
	else:
		result.checks["roundtrip"]=false
	await create_timer(2.6).timeout
	_save()

