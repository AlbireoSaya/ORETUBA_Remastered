extends SceneTree
## Run with a complete beta1 or the staged Android installation, not the source-only checkout.
## test_bath_bgm.gd covers cue timing, restoration and silence. Here, also check
## that each nominal track still opens the expected stream in the mounted banks.
const Paths := preload("res://formal/data_paths.gd")
const Catalog := preload("res://formal/presentation_catalog.gd")
const Repair := preload("res://formal/chapter_av_restore.gd")
const Sound := preload("res://fast/sound.gd")
const TRACKS := {
	71: [
		["fef90a61f0eb30ae3bcc094bd61d8de66993ec4f156c8677d19be9a3a41b1323", 109.80574],
		["b054e7abde3be73a39024bdf25b01f45acbad4983e9126b0486532e147ebf357", 82.28800],
	],
	72: [
		["fa9a8e7ca2cebf62a5a31942128fa5716ac6bd1900bd6fa56ce93a09cc5b991d", 7.74469],
		["dca2a7b3f316a532a362f174a82932fd1a2f784976ad1b54899df779f3589a6b", 131.61479],
	],
	1: [
		["366a07161e14b619a06b542b7823c8c553a05079cd090ebf77f2f751e0921145", 64.05045],
		["7fda6dfb62df158b8479b03e49e490ef8631faf5c45cceb73caa458b13afc384", 64.00005],
	],
}
var checked := {}


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	var ok := check_streams()
	Sound.close()
	print("BGM media ", "PASS" if ok else "FAIL", " streams=", checked.size())
	quit(0 if ok else 1)


func check_streams() -> bool:
	var config = Repair.new()
	config.configure(Paths.root(), true, true)
	var catalog = Catalog.prepare_private(Paths.root())
	if not catalog.error.is_empty():
		printerr(catalog.error)
		return false
	for scene in ["s04_05d.sob", "s04_05h.sob"]:
		config._prepare_scene(scene, true, false)
		var cues: Dictionary = config._music.get(scene, {})
		if cues.is_empty():
			return false
		for cue in cues.values():
			if cue.mode != "playing":
				continue
			if not TRACKS.has(cue.track) or not cue.loop_enabled:
				return false
			for key in ["intro", "loop"]:
				var expected: Array = TRACKS[cue.track][0 if key == "intro" else 1]
				var id: String = expected[0]
				var uri: String = cue.get(key, "")
				if uri != "res://media/%s/%s.ogg" % [id.left(2), id]:
					return false
				if not checked.has(id):
					if not _check_stream(catalog, uri, id, expected[1]):
						printerr("Incorrect BGM ", scene, " ", cue.track, " ", key)
						return false
					checked[id] = true
					print("BGM ", cue.track, " ", key, " verified")
	return checked.size() == 6 and Sound._fails == 0


func _check_stream(catalog, uri: String, id: String, expected: float) -> bool:
	var path: String = catalog.physical_path(uri)
	if Sound.locate(path) < 0 or Sound.hash_file(path) != id:
		return false
	var stream = catalog.audio(uri)
	if not stream is AudioStreamOggVorbis or absf(stream.get_length() - expected) > 0.001:
		return false
	# Exercise the real decoder and seek without output to an audio device.
	var playback: AudioStreamPlayback = stream.instantiate_playback()
	if playback == null:
		return false
	playback.start(expected / 3.0)
	var frames := playback.mix_audio(1.0, 2048)
	var active := playback.is_playing()
	playback.stop()
	if frames.size() != 2048 or not active:
		return false
	var peak := 0.0
	for sample: Vector2 in frames:
		if not sample.is_finite():
			return false
		peak = maxf(peak, sample.length_squared())
	return peak > 0.0
