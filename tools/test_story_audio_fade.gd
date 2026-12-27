extends SceneTree
## Exercise the installed split track under Dummy with playback parked.
## Simulate only its EOF signal and review the real fade and lane ownership.
const Paths := preload("res://formal/data_paths.gd")
const Catalog := preload("res://formal/presentation_catalog.gd")
const Prelude := preload("res://formal/prelude_opening.gd")
const SCENE := "03_03f.sob"
var failures := 0
var checks := 0


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	var ok := await _exercise()
	quit(0 if ok else 1)


func _exercise() -> bool:
	if AudioServer.get_driver_name() != "Dummy":
		return false
	var data := Paths.root()
	var owner := Prelude.new()
	root.add_child(owner)
	owner._catalog = Catalog.open(data)
	owner._opening_root = data
	owner._data_root = data
	owner._chapter_root = data.path_join("prelude-chapters")
	owner._finish_root = data.path_join("prelude-chapter-finish")
	owner._product_chapters_enabled = true
	if not owner._prepare_audio():
		owner.free()
		return false
	var audio = owner._audio
	var part: Dictionary = audio.lookup(SCENE, 1052)
	var stop: Dictionary = audio.lookup(SCENE, 3912)
	var next: Dictionary = audio.lookup(SCENE, 5212)
	var ctx := {"scene": SCENE, "epoch": "test", "visit_id": "test", "G176": 0, "G177": 0,
		"bgm_enabled": true, "bgm_gain_db": 0.0}
	for retiring: bool in [false, true]:
		audio.clear()
		audio.set_paused(false)
		var result: Dictionary = audio._bgm(part, ctx)
		if result.get("status") != "source_bgm_playing" or result.get("fade_ms") != 10000:
			owner.free()
			return false
		var lane := "bgm_out" if retiring else "bgm"
		var music: AudioStreamPlayer = audio.player("bgm")
		var length := music.stream.get_length() * 1000.0
		_check(length > 9300.0 and length < 9400.0 and not music.stream.loop, "intro")
		music.volume_db = -6.7
		if retiring:
			_check(audio._bgm(stop, ctx).status == "source_bgm_stop_requested", "stop")
			music = audio.player(lane)
		if not audio.fades.has(lane):
			owner.free()
			return false
		var before: Dictionary = audio.fades[lane].duplicate(true)
		var gain := music.volume_db
		audio.set_paused(true)
		music.finished.emit()
		_check(music.stream.loop and audio.current_paths[lane] == part.media[1].sha256, lane + " successor")
		_check(audio.fades.get(lane, {}) == before and is_equal_approx(music.volume_db, gain), lane + " fade")
		_check(music.stream_paused, lane + " pause")
		await process_frame
		_check(audio.fades.get(lane, {}) == before and is_equal_approx(music.volume_db, gain), lane + " parked timing")
		_check(audio._bgm(next, ctx).status == "source_bgm_playing", "replacement")
		_check(not audio.fades.has(lane) and audio.current_paths.bgm == next.media[0].sha256 \
			and not audio.current_paths.has("bgm_out"), "old lane retired")
	audio.clear()
	owner.free()
	Catalog.FastArt.release()
	print("Prelude fade checks=", checks, " failures=", failures)
	return checks == 15 and failures == 0


func _check(ok: bool, key: String) -> void:
	checks += 1
	if not ok:
		failures += 1
		printerr("FAIL ", key)
