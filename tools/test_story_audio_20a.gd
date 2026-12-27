extends SceneTree
## Dynamic source pins from installed data, no user save or active output.
const Paths := preload("res://formal/data_paths.gd")
const Catalog := preload("res://formal/presentation_catalog.gd")
const Host := preload("res://formal/presentation.gd")
const Runtime := preload("res://formal/otr_audio_runtime.gd")
const Visual := preload("res://formal/otr_visual_live_session.gd")
var checks := 0
var failures := 0


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	quit(1)
	if AudioServer.get_driver_name() != "Dummy":
		return
	var host := Host.new()
	root.add_child(host)
	host._catalog = Catalog.open(Paths.root())
	host._audio_suspended = true
	var audio := Runtime.new()
	var manifest: Dictionary = Catalog.FastData.document(Paths.manifest_path())
	if audio.configure(Paths.root(), manifest) and audio.bind_owner("old", "same_owner"):
		_exercise(host, audio)
	audio.clear(host)
	host.free()
	Catalog.FastArt.release()
	print("OTR 20a checks=", checks, " failures=", failures)
	if checks == 19 and failures == 0:
		quit(0)


func _exercise(host, audio: Runtime) -> void:
	var pin := {"epoch": "old", "source_owner": "same_owner", "commits": Visual._20a_expected_commits("line-72")}
	var next := {"epoch": "new", "source_owner": "same_owner"}
	var loc := {"epoch": pin.epoch, "visit_id": "visit"}
	var ctx := {"settings": {"App_F63": 1, "manager_20A": 0, "manager_1FC": 256, "bgm_enabled": 1, "bgm_word": 256}}
	# A prepared, inactive lane has the same retained buffer as a finished one-shot.
	var old := audio.program.lookup(Runtime.MID_20A_SE + "8197")
	var song := audio.program.lookup(Runtime.MID_20A_BGM)
	if old.is_empty() or song.is_empty() or not audio._request_se(host, old, loc, ctx).ok:
		return
	if not audio._request_bgm(host, song, loc, ctx).ok:
		return
	var value := {"sounds": host._parked_sounds.duplicate(true), "otr_source_audio_cache": audio.snapshot(host)}
	var cache: Dictionary = value.otr_source_audio_cache
	var lane: Dictionary = cache.lanes[8]
	var remain := audio.save_20a_bgm_fade()
	audio.clear(host)
	_check(value.sounds.has(Runtime.BG) and not value.sounds.has("otr:se:8") and not lane.active, "fixture")
	_check(audio.can_resume_20a(host, value, pin, remain), "idle before first cue")
	cache.lanes = {}
	_check(audio.can_resume_20a(host, value, pin, remain), "no prior cue")
	cache.lanes = {9: lane}
	_check(not audio.can_resume_20a(host, value, pin, remain), "other lane")
	cache.lanes = {8: lane}
	for change: Dictionary in [{"owner": "other"}, {"active": true}, {"script_named": false},
			{"script_source_pc": 15158}, {"source_pc": 15158}, {"script_media": {}},
			{"media": {}}, {"source_selector": 1}, {"script_mode_word": 1}, {"source_mode_word": 1}]:
		cache.lanes[8] = lane.merged(change, true)
		_check(not audio.can_resume_20a(host, value, pin, remain), "tampered " + change.keys()[0])
	cache.lanes[8] = lane
	value.sounds["otr:se:8"] = {"path": lane.media.path, "position": 0.0, "volume_db": 0.0, "loop": false}
	_check(not audio.can_resume_20a(host, value, pin, remain), "unexpected SE")
	value.sounds.erase("otr:se:8")
	for line: String in ["line-95", "line-101"]:
		var late := pin.merged({"commits": Visual._20a_expected_commits(line)}, true)
		_check(not audio.can_resume_20a(host, value, late, remain), "old cue after " + line)
	_check(audio.resume_20a(host, value, pin, next, remain), "resume")
	_check(audio.track == 32 and audio.retained_buffers.has(8) and audio.save_20a_bgm_fade() == remain
		and host._audio.keys() == [Runtime.BG] and host._parked_sounds.keys() == [Runtime.BG], "music only")


func _check(ok: bool, key: String) -> void:
	checks += 1
	if not ok:
		failures += 1
		printerr("FAIL ", key)
