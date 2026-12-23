extends SceneTree
## In-process fault fixtures mutate only the test's decoded index. No file changes.
const L=preload("res://formal/ui/ending/library.gd")
const Film=preload("res://formal/ui/ending/film.gd")
const Movie=preload("res://formal/presentation_movie.gd")
const Source=preload("res://formal/controls_ot.gd")
var checks:={}
var current:Film
var reply:={}
var decoder:Movie

func _initialize() -> void:call_deferred("_run")

func _try(options:Dictionary,args:Dictionary) -> void:
	reply={}
	current=Film.new()
	root.add_child(current)
	reply=await current.run("hiyoko",options,args,decoder)

func _wait(kind:String) -> void:
	var start:=Time.get_ticks_msec()
	while Time.get_ticks_msec()-start<9000:
		if kind=="failed" and current._failed:return
		if kind=="frame" and decoder._started and decoder.active():return
		if kind=="reply" and not reply.is_empty():return
		await process_frame

func _button(code:Key) -> void:
	var key:=InputEventKey.new()
	key.keycode=code
	key.pressed=true
	current.handle_input(key)

func _run() -> void:
	if DisplayServer.get_name()!="headless" or not ProjectSettings.globalize_path("user://").replace("\\","/").contains("/翼重制攻坚-20261212/B2/finale/light/"):
		quit(5)
		return
	var controls:=Source.new()
	controls._film_entries=JSON.parse_string(FileAccess.get_file_as_string(L.Paths.root().path_join("影片合同-r01.json"))).entries
	var loc:={"source":"OT","scene":"s02_15c.sob"}
	var state:={"profile":{"credits_presentation":"original"},"ot":{"parent":{"stack_frame_id":"fixture"}}}
	var request:={"film_id":"ot.credits.sr_02"}
	var r:Dictionary=controls._service(loc,{"id":"ot-3195:s02_15c.sob:credits"},state,"fixture","1","ot-credits",request.duplicate())
	checks["explicit_staff"]=not r.action.args.has("adapter_media") and r.action.args.film_id==request.film_id
	state.profile.credits_presentation="subtitled_mp4"
	r=controls._service(loc,{"id":"ot-3195:s02_15c.sob:credits"},state,"fixture","1","ot-credits",request.duplicate())
	var media:Dictionary=r.action.args.get("adapter_media",{})
	checks["dedicated_media"]=L.match_cue(loc,media)=="hiyoko" and r.action.args.adapter_id=="same_character_japanese_ed"
	checks["false_positive_rejected"]=L.match_cue(loc,media.merged({"use_id":581531},true)).is_empty() and L.match_cue({"source":"OT","scene":"s01_17a.sob"},media).is_empty()
	decoder=Movie.new()
	root.add_child(decoder)
	var row:=L.film("hiyoko")
	var old_path:String=row.file
	row.file="ending-r12/_missing_fixture.mp4"
	_try({}, {})
	await _wait("failed")
	checks["missing_file_waits"]=current._failed and reply.is_empty() and not decoder.active()
	_button(KEY_ESCAPE)
	await _wait("reply")
	checks["explicit_failure_skip"]=reply.get("abandoned_before_start")==true and reply.get("did_start")==false and reply.get("failure_before_skip")=="file_unavailable" and reply.get("released")==true
	current.retire()
	row.file="ending-r12/hiy26.jpg"
	_try({"skip_seen_movies":true},{"seen":true,"h12_seen_film":false})
	await _wait("failed")
	checks["reject_wrong_content"]=current._failed and not decoder.active()
	row.file=old_path
	current._decide(true)
	await _wait("frame")
	checks["recovered"]=decoder._started and decoder.active() and reply.is_empty()
	checks["native_word_not_a_film"]=not current._automatic
	_button(KEY_SPACE)
	checks["paused"]=decoder._video.paused
	_button(KEY_M)
	var volume:Variant=decoder._video.get("volume")
	print("MUTE requested=",current._muted," active=",decoder.active()," db=",decoder._video.volume_db," linear=",volume)
	checks["muted"]=current._muted and (is_zero_approx(float(volume)) if volume!=null else decoder._video.volume_db<=-80.0)
	_button(KEY_S)
	await _wait("reply")
	checks["paused_skip"]=reply.get("state")=="cancelled" and reply.get("did_start")==true and not decoder.active()
	current.retire()
	checks["pause_released"]=not decoder._paused
	await process_frame
	_try({"skip_seen_movies":true},{"h12_seen_film":true})
	await _wait("reply")
	checks["seen_auto_skip"]=current._automatic and reply.get("state")=="cancelled" and reply.get("did_start")==true and not decoder.active()
	current.retire()
	await process_frame
	var summary:={"ok":not checks.values().has(false),"checks":checks}
	var out:=FileAccess.open(OS.get_environment("A1_OUT").path_join("contract.json"),FileAccess.WRITE)
	out.store_string(JSON.stringify(summary,"  "))
	out.close()
	print("CONTRACT ",JSON.stringify(summary))
	quit(0 if summary.ok else 1)

