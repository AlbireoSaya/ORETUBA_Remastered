extends SceneTree
## Isolated headless test. No recorder is mounted, no file is written and
## no stream is played. Exercise the production bus routing before playback.
const Clock := preload("res://fast/clock.gd")
const Presentation := preload("res://formal/presentation.gd")
const Note := preload("res://formal/ui/h12_reading_note.gd")
const MODE := &"wingless_movie_recording"


class Silence:
	static func audio(_path: String) -> AudioStreamWAV:
		var stream := AudioStreamWAV.new()
		var samples := PackedByteArray()
		samples.resize(1024)
		samples.fill(0)
		stream.data = samples
		return stream


class SilentNP extends "res://formal/np_r10_audio.gd":
	func _stream(_row: Dictionary) -> AudioStream:
		return Silence.audio("")

	func _playback_stream(original: AudioStream, _loop: bool) -> AudioStream:
		return original


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	quit(1)
	if Engine.has_meta(MODE) or AudioServer.get_driver_name() != "Dummy" or not Engine.get_write_movie_path().is_empty():
		return
	var clock := Clock.new()
	var before := AudioServer.bus_count
	for bus in ["FormalVoice", "FormalEffect"]:
		if AudioServer.get_bus_index(bus) < 0:
			AudioServer.add_bus()
			AudioServer.set_bus_name(AudioServer.bus_count - 1, bus)
	var ok := clock._setup_bgm() and _routes(false) and clock.bgm_count == 0
	Engine.set_meta(MODE, true)
	node_added.connect(clock._bgm_added)
	ok = ok and _routes(true) and clock.bgm_count == 6 and clock._bgm_check()
	node_added.disconnect(clock._bgm_added)
	Engine.remove_meta(MODE)
	clock.free()
	while AudioServer.bus_count > before:
		AudioServer.remove_bus(AudioServer.bus_count - 1)
	print("Silent playback routing and note clock ", "PASS" if ok else "FAIL")
	if ok and _sources():
		print("PASS capture sources on disk and in memory")
		quit(0)


func _sources() -> bool:
	for key: String in Clock.SCRIPTS:
		var path := "res://" + key
		var script := load(path) as GDScript
		var expected: String = Clock.SCRIPTS[key].patched_sha256
		if script == null or script.resource_path != path or FileAccess.get_sha256(path) != expected \
				or script.source_code.sha256_text() != expected:
			printerr("Capture input mismatch ", path)
			return false
	return Clock.SCRIPTS.size() == 4


func _routes(managed: bool) -> bool:
	var host := Presentation.new()
	root.add_child(host)
	host._catalog = Silence.new()
	host._audio_suspended = true
	var ok := true
	for row in [["voice", "FormalVoice", "FormalVoice"], ["se:1", "FormalEffect", "FormalEffect"],
			["otr:se:2", "FormalEffect", "Master"], ["bgm", "FormalMusic", "J1Music70"],
			["bgm:out", "FormalMusic", "J1Music70"], ["otr:bgm", "FormalMusic", "J1MusicRaw70"],
			["otr:bgm:out", "FormalMusic", "J1MusicRaw70"]]:
		var player := host._start_sound(row[0], "silent", false, 0.0, 0.0)
		ok = _check(player, row[2] if managed else row[1]) and ok
	var np := SilentNP.new()
	np.configure(host, Callable())
	for row in [["24", "voice", "FormalVoice", "FormalVoice"], ["16", "once", "FormalEffect", "Master"],
			["4", "loop", "FormalEffect", "Master"], ["0", "intro", "FormalMusic", "J1MusicRaw70"],
			["1", "loop", "FormalMusic", "J1MusicRaw70"]]:
		var slot := np._slot({}, [{}], row[1], 1.0)
		ok = np._install(row[0], slot, 0.0, false) and _check(slot.player, row[3] if managed else row[2]) and ok
	np.reset()
	var note := Note.new()
	note.attach(host)
	var start := Time.get_ticks_msec()
	note.present("test")
	note._process(0.1)
	note.configure({"note_duration": 4.0, "note_hover_pause": true})
	ok = ok and is_equal_approx(note._elapsed, 0.1) and note._duration == 4.0
	note.present("test")
	ok = ok and note._elapsed == 0.0 and note._pages[0].visible
	if managed:
		ok = ok and note.shown_at == floori(float(Engine.get_process_frames()) * 1000.0 / 60.0)
	else:
		ok = ok and note.shown_at >= start and note.shown_at <= Time.get_ticks_msec()
	host.free()
	return ok


func _check(player: AudioStreamPlayer, expected: String) -> bool:
	return player != null and not player.playing and player.bus == expected \
		and player.has_meta("j1_music_registered") == expected.begins_with("J1")
