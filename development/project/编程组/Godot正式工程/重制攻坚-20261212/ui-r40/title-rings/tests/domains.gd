extends Node
## Runtime observer and input driver for the private release host only.
var folder := OS.get_environment("BACKEND_OUTPUT").replace("\\","/")
var result := {"ok":false,"events":[],"frames":{}}
var start_screen
var player
var output_file:FileAccess
const Store = preload("res://formal/player_storage.gd")

func _enter_tree() -> void:
	if not folder.contains("/r40native/release/") or OS.get_user_data_dir().replace("\\","/")!=folder.path_join("roaming/Wingless/Candidate-20261212-RC02") or AudioServer.get_driver_name()!="Dummy":
		get_tree().quit(10)
		return
	get_tree().node_added.connect(func(n:Node) -> void:
		if n.scene_file_path=="res://formal/player.tscn":player=n
		if n.scene_file_path.ends_with("title_startup.tscn"):start_screen=n)
	process_mode=Node.PROCESS_MODE_ALWAYS
	drive.call_deferred()

func report(final:=false) -> void:
	output_file=FileAccess.open(folder.path_join("result.json" if final else "progress.json"),FileAccess.WRITE)
	output_file.store_string(JSON.stringify(result,"\t"))
	output_file.close()

func drive() -> void:
	while not is_instance_valid(player) or not player._title_data_initialized:
		await get_tree().process_frame
	var success := true
	for mode in ["cleared","personal","cleared"]:
		if Store.active_mode() != mode:
			player.request_progress_mode(mode)
		while player._progress_modes.busy:
			await get_tree().process_frame
		await get_tree().create_timer(0.6).timeout
		var art=player._ui.artwork
		var b: Button=art.get_node("Menu/Button2")
		var latest: String=player._ui.system_hub.latest_slot()
		var row={"mode":Store.active_mode(),"latest":latest,"disabled":b.disabled,
			"busy":art._busy.duplicate(),"spinning":art._rings[1].visible,"status":player.progress_mode_state()}
		result.events.append(row)
		report()
		success=success and row.mode==mode and b.disabled==(mode=="personal") and latest.is_empty()==b.disabled and not row.spinning and not art._busy[0] and not art._busy[1]
	result.ok=success
	report(true)
	get_tree().quit()
