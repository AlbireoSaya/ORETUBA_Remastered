extends SceneTree
## Run headless with --audio-driver Dummy and the installed data roots.
## Inspect real player routing before playback, including suspended/restored lanes.
const Paths := preload("res://formal/data_paths.gd")
const Catalog := preload("res://formal/presentation_catalog.gd")
const Host := preload("res://formal/presentation.gd")
const NP := preload("res://formal/np_r10_audio.gd")
const NPAccess := preload("res://formal/np_r10_media_access.gd")
const NPCredits := preload("res://formal/np_r10_presentation.gd")
const Prelude := preload("res://formal/prelude_audio_runtime.gd")
const OTV := preload("res://formal/presentation_audio_otv.gd")
const SE := preload("res://formal/presentation_se_otv.gd")
const MUSIC := "FormalMusic"
const EFFECT := "FormalEffect"
const VOICE := "FormalVoice"
const CAPTURE := &"wingless_movie_recording"
var checks := 0
var failures := 0


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	quit(1)
	if AudioServer.get_driver_name() != "Dummy" or Engine.has_meta(CAPTURE):
		printerr("Run in an isolated Dummy session.")
		return
	for bus: String in [MUSIC, EFFECT, VOICE, "FormalMovie"]:
		if AudioServer.get_bus_index(bus) < 0:
			AudioServer.add_bus()
			AudioServer.set_bus_name(AudioServer.bus_count - 1, bus)
		AudioServer.set_bus_mute(AudioServer.get_bus_index(bus), bus != VOICE)
	var catalog := Catalog.open(Paths.root())
	var media := NPAccess.new()
	media.configure(catalog)
	var effect := {}
	for row: Dictionary in media._rows.values():
		if row.get("role") == "se_single" and row.get("selection_status") == "selected_original":
			effect = row
			break
	if not catalog.error.is_empty() or effect.is_empty() or media.audio(effect).is_empty():
		printerr("Installed story data is unavailable.")
		return
	_check_lanes(catalog, media, effect, false)
	# Before the offline clock takes over, the independent lanes must retain
	# their original targets and registration keys. No recorder is started.
	Engine.set_meta(CAPTURE, true)
	_check_lanes(catalog, media, effect, true)
	Engine.remove_meta(CAPTURE)
	Catalog.FastArt.release()
	print("Story sound routing checks=", checks, " failures=", failures)
	if checks == 60 and failures == 0:
		quit(0)


func _check_lanes(catalog, media, effect: Dictionary, capture: bool) -> void:
	var host := Host.new()
	root.add_child(host)
	host._catalog = catalog
	host._audio_suspended = true
	var bg := "Master" if capture else MUSIC
	var se := "Master" if capture else EFFECT
	_check("layered credits", host._credits._bgm, bg)
	_check("staff roll", host._staff._bgm, bg)
	var credits := NPCredits.new()
	root.add_child(credits)
	_check("NP credits", credits._credit_player, bg)
	var prelude := Prelude.new()
	root.add_child(prelude)
	for key: String in ["bgm", "bgm_out", "5", "6", "7", "8"]:
		_check("Prelude " + key, prelude._player(key), VOICE if key == "5" else bg if key.begins_with("bgm") else se)
	var path: String = Host.AudioSE.STREAM_REFERENCE_PINS.values().front().path
	for key: String in ["voice", "bgm", "bgm:out", "se:7", "se:8", "otr:bgm", "otr:bgm:out", "otr:se:8", "otr:se:9", "otr:se:11"]:
		var player := host._start_sound(key, path, false, 0.0, -6.0)
		var expected := VOICE if key == "voice" else MUSIC if key.begins_with("bgm") else EFFECT
		if key.begins_with("otr:"):
			expected = bg if key.begins_with("otr:bgm") else se
		_check(key, player, expected, key if capture and "bgm" in key else "")
		if player != null and player.volume_db != -6.0:
			failures += 1
	var wave := AudioStreamWAV.new()
	for key: String in [OTV.L4, OTV.L5]:
		var song := OTV._start(host, key, {"loop_enabled": true, "file": ""}, wave, 0.0, 0.0)
		_check(key, song, bg)
		if song == null or not song.has_meta(OTV.OWNER_META):
			failures += 1
	for key: String in [SE.L6, SE.L7]:
		_check(key, SE._start(host, key, {"loop_enabled": true, "path": ""}, wave, 0.0, 0.0), se)
	var np := NP.new()
	np.configure(host, media.audio)
	for key: String in ["0", "1", "4", "16", "17", "18", "24"]:
		var stage := "loop" if int(key) in NP.PAIR_LANES else "voice" if key == "24" else "short"
		var slot := np._slot({}, [effect], stage, 1.0)
		if not np._install(key, slot, 0.0, false):
			failures += 1
			continue
		var song := key in ["0", "1"]
		_check("NP " + key, slot.player, bg if song else VOICE if key == "24" else se,
			"np:bgm:" + key if capture and song else "")
	np.reset()
	prelude.free()
	credits.free()
	host.free()


func _check(label: String, player: AudioStreamPlayer, bus: String, tag := "") -> void:
	checks += 1
	if player == null or player.playing or player.bus != bus or player.get_meta("j1_story_music", "") != tag:
		printerr(label, " expected ", bus, " got ", player.bus if player else "missing")
		failures += 1
	elif AudioServer.is_bus_mute(AudioServer.get_bus_index(player.bus)) != (bus in [MUSIC, EFFECT]):
		failures += 1
