extends Node
var root: Window
var folder := OS.get_environment("WFO_OUT")
var test: Dictionary
var report := {}
var player: Node
var startup: Node
var events: FileAccess
var done := false
var started := false
var failures := []
var boot_time := 0
var prior_state := ""
var history := []
var frames := []
var previous := 0

func _enter_tree() -> void:
	if folder.is_empty() or not folder.is_absolute_path():
		return
	root=get_tree().root
	boot_time = Time.get_ticks_usec()
	if OS.get_user_data_dir().replace("\\","/").simplify_path() != folder.path_join("roaming/Wingless/Candidate-20261212-RC02"):
		get_tree().quit(84)
		return
	test = JSON.parse_string(FileAccess.get_file_as_string(folder.path_join("test.json")))
	events = FileAccess.open(folder.path_join("events.jsonl"),FileAccess.WRITE)
	report = {"start":boot_time,"native":ClassDB.class_exists(&"WinglessRaster"),"old":test.baseline}
	if test.baseline:
		_check(ProjectSettings.load_resource_pack(test.game.path_join("Wingless.pck")),"baseline")
		_check(ProjectSettings.load_resource_pack(test.game.path_join("wingless_display_1440.pck")),"baseline display")
	if test.test.has("probes"):
		_check(ProjectSettings.load_resource_pack(test.test.probes),"timing helpers")
	for key: String in test.get("identities",{}):
		_check(FileAccess.get_sha256("res://"+key)==test.identities[key],"version "+key)
	_event("load")
	get_tree().node_added.connect(_added)
	get_tree().process_frame.connect(_tick)


func _event(label: String, meta: Dictionary = {}) -> void:
	var data := {"event":label,"frame":Engine.get_frames_drawn(),"us":Time.get_ticks_usec(),"data":meta}
	events.store_line(JSON.stringify(data))
	events.flush()


func _check(ok: bool, reason: String) -> bool:
	if not ok:
		failures.append(reason)
		_event("failure",{"reason":reason})
	return ok


func _tick() -> void:
	if done:return
	var now := Time.get_ticks_usec()
	if previous>0:
		frames.append(now-previous)
	previous=now
	if now-boot_time > 95000000:
		_check(false,"watchdog")
		_end()
		return
	if is_instance_valid(startup):
		var opening = startup._opening
		var work = startup._title_work
		var signal_id := str([startup._player_requested,opening._pending.size(),work!=null,
			work.busy() if work!=null else false, ResourceLoader.load_threaded_get_status("res://formal/player.tscn") if startup._player_requested else 0,
			startup._staged_player!=null,work.data.status().phase if work!=null else "-"])
		if prior_state!=signal_id:
			prior_state=signal_id
			_event("boot",{"state":signal_id})


func _start() -> void:
	report.title=Time.get_ticks_usec()
	_event("first_title",{"view":str(root.size),"logical":str(root.content_scale_size)})
	await RenderingServer.frame_post_draw
	report.drawn=Time.get_ticks_usec()
	_event("title_drawn")
	if test.test.get("ahead",false):
		startup._request_player()


func _added(node: Node) -> void:
	if node.scene_file_path == "res://formal/title_startup.tscn":
		startup=node
		node.ready.connect(_start)
	if node.scene_file_path == "res://formal/player.tscn" and node.has_signal("ready_to_play"):
		player=node
		_event("player")
		player.ready_to_play.connect(_ready_player)
		player.state_changed.connect(_state)


func _state(state: Dictionary) -> void:
	var ref: Dictionary=player._reference(state)
	var meta: Dictionary={"kind":state.get("kind",""),"scene":ref.get("scene",""),"step":ref.get("step",""),"source":ref.get("source","")}
	history.append(meta)
	_event("change",meta)


func _ready_player() -> void:
	if started:return
	started=true
	report.ready=Time.get_ticks_usec()
	_event("ready")
	_run.call_deferred()


func _run() -> void:
	while not player._title_data_initialized or player._progress_modes.busy:
		await get_tree().process_frame
	report.complete=Time.get_ticks_usec()
	_event("admitted")
	_check(player.all_ages_enabled(),"test restricted to all-ages")
	if test.mode == "basic":
		await get_tree().process_frame
		_end()
		return
	if player.progress_mode_state().active != "cleared":
		player.request_progress_mode("cleared")
		while player.progress_mode_state().busy:
			await get_tree().process_frame
		await get_tree().process_frame
	_check(player.progress_mode_state().active=="cleared" and player.all_ages_enabled(),"progress isolation")
	var t := Time.get_ticks_usec()
	var chapter: Dictionary=await player.chapter_requested(test.chapter)
	report.chapter_us=Time.get_ticks_usec()-t
	report.visual_catalog=player._presentation._ot_approx_program._scene_catalog!=null
	report.cue_catalog=player._session._cues._catalog!=null
	_event("catalogs",{"visual":report.visual_catalog,"cue":report.cue_catalog})
	if not _check(chapter.get("ok",false),"chapter "+test.chapter+" "+str(chapter).left(150)):
		_end()
		return
	for i in 4:
		await get_tree().process_frame
	report.first=Time.get_ticks_usec()
	_event("chapter")
	_end()


func _end() -> void:
	if done:return
	done=true
	if not test.baseline:
		var fast = load("res://fast/art.gd")
		report.art=fast._stats.duplicate()
	report.frames=frames.size()
	report.errors=failures
	report.ok=failures.is_empty() and started
	report.history=history
	var f:=FileAccess.open(folder.path_join("result.json"),FileAccess.WRITE)
	f.store_string(JSON.stringify(report))
	f.close()
	f=FileAccess.open(folder.path_join("frames.json"),FileAccess.WRITE)
	f.store_string(JSON.stringify(frames))
	f.close()
	events.close()
	get_tree().quit(0 if report.ok else 1)
