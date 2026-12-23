extends SceneTree
## Fixture for the child service. Supply the typed parent on the isolated Prelude
## player, then verify that the real bridge, file, player and decoder all agree.
const Player=preload("res://formal/player.tscn")
const L=preload("res://formal/ui/ending/library.gd")
const Movie=preload("res://formal/prelude_main_movieplay.gd")
const Opening=preload("res://formal/prelude_opening.gd")

func _initialize() -> void:call_deferred("_run")

func _run() -> void:
	if DisplayServer.get_name()!="headless" or not ProjectSettings.globalize_path("user://").replace("\\","/").contains("/翼重制攻坚-20261212/finale/light/"):
		quit(5)
		return
	var player=Player.instantiate()
	root.add_child(player)
	current_scene=player
	if not player.has_method("_begin_product"):
		quit(7)
		return
	while not player._title_data_initialized:await process_frame
	player._begin_product(Opening.PRODUCT)
	for frame in 20:await process_frame
	var data:=L.Paths.root()
	var helper:=Movie.new()
	var parent:={"source":"Prelude","scene":"main.sob","main_source_sha256":Movie.MAIN_SHA,"pc":2880,
		"epoch":"test-op03","visit_id":"1","frame_id":"test-only","generation":1,"old_G0":0,"actual_main_resume_pc":2500}
	var plan:={"status":"original_movie_service_required","source":"Prelude","main_source_sha256":Movie.MAIN_SHA,
		"scene":"movieplay.sob","call_pc":2880,"resume_pc":2896}
	var ticket:=helper.ready(plan,parent,FileAccess.get_file_as_bytes(data.get_base_dir().path_join("prelude-source/small/解包/SCRIPT/main.sob")),
		FileAccess.get_file_as_bytes(data.path_join("prelude-chapter-finish/source/movieplay.sob")),player._presentation._catalog)
	Engine.time_scale=6
	var result:Dictionary=await helper.dispatch(ticket,player._run_prelude_movie_request,func():return parent)
	var profile:Dictionary=player._session.profile()
	var seen:=L.marked(profile,L.SEEN,"op03")
	var unlocked:=L.unlocked(profile,player.Storage.active_mode())
	var report:={"fixture":"child service with provisional parent, 6x accelerated","ticket":ticket.get("status",""),
		"status":result.get("status",""),"decoder":result.get("source_disposition",""),"reason":result.get("reason",""),
		"video_sha":result.get("video_sha256",""),"seen":seen,"unlocked":unlocked,
		"ok":seen and unlocked.is_empty() and result.get("source_disposition")=="natural" and result.get("video_sha256")==L.film("op03").sha}
	var f:=FileAccess.open(OS.get_environment("A1_OUT").path_join("op03.json"),FileAccess.WRITE)
	f.store_string(JSON.stringify(report,"  "))
	f.close()
	print("OP03 ",JSON.stringify(report))
	player._show_title()
	for frame in 3:await process_frame
	quit(0 if report.ok else 1)

