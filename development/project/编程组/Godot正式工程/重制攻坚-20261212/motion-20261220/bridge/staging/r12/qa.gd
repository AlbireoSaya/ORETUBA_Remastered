extends RefCounted
## Post-story only. A hidden isolated presentation and the two approved OT audio
## resources exercise the production player lifecycle. This is not timing proof.
const FIRST := "res://media/20/208b345cd195c49f6b76f099f589ebe45bdd06cab23e59db03cbc514713d19ed.ogg"
const NEXT := "res://media/68/683051b6851d9bb9710ee52c3b844821477f4c0f8b6bdb497772a20ee05f363a.ogg"
const OFFSET := 0.7459410429000854
const QUIET := -100.0
var failures: Array = []
var seen: Array = []
var traces: Array = []
var verdict := 3


class AudioOnly extends "res://formal/presentation.gd":
	func _ready() -> void:
		set_process(false)
		hide()
		mouse_filter = Control.MOUSE_FILTER_IGNORE


class Tracks extends RefCounted:
	var approved := {}
	func audio(path: String) -> AudioStream:
		return approved.get(path)


func _expect(ok: bool, label: String) -> void:
	seen.append(label)
	if not ok:
		failures.append(label)


func _status() -> int:
	return verdict


func _stamp(p: Variant, label: String) -> void:
	var src: Variant = p._audio.get("voice")
	var row := {"at":label, "frame":Engine.get_process_frames(), "pending":not p._portrait_voice.is_empty(),
		"hook":p._portrait_voice.has("callback"), "suspended":p._audio_suspended}
	if is_instance_valid(src):
		row.merge({"id":str(src.get_instance_id()), "playing":src.playing,
			"position":src.get_playback_position(), "offset":src.get_meta("start_offset", -1.0),
			"volume_db":src.volume_db, "path":p._audio_paths.get("voice",""), "page_voice":p._voice_path,
			"start":src.get_meta("start_frame",-1), "stream":str(src.stream.get_instance_id()) if src.stream else ""})
	traces.append(row)


func _arm(p: Variant, label: String) -> int:
	var src: AudioStreamPlayer = p._start_sound("voice",FIRST,false,OFFSET,QUIET,false,{},_status)
	if src == null:
		_expect(false,label+"-voice")
		return 0
	var id := src.get_instance_id()
	p._resume_portrait_voice(id)
	_expect(not src.playing and p._portrait_voice.has("callback"),label+"-waiting")
	_stamp(p,label)
	return id


func _after(host: Node) -> void:
	await RenderingServer.frame_post_draw
	await host.get_tree().process_frame


func _pending_cases(host: Node, p: Variant) -> void:
	var id := _arm(p,"stop")
	if id == 0:
		return
	_expect(p._voice_path.is_empty() and p._audio_paths.voice == FIRST,"prior-line-tail")
	var captured: Dictionary = p._active_sound_snapshot().get("voice",{})
	_expect(captured.get("position") == OFFSET and captured.get("path") == FIRST,"exact-immediate-snapshot")
	var old: Callable = p._portrait_voice.get("callback",Callable())
	p.stop_voice()
	_expect(not p._audio.has("voice") and p._portrait_voice.is_empty() and not RenderingServer.frame_post_draw.is_connected(old),"stop-disconnect")
	await _after(host)
	_expect(not p._audio.has("voice"),"stop-quiet")
	id = _arm(p,"replace")
	old = p._portrait_voice.get("callback",Callable())
	var next: AudioStreamPlayer = p._start_sound("voice",NEXT,false,0.0,QUIET)
	var frame: int = next.get_meta("start_frame")
	_expect(p._portrait_voice.is_empty() and not RenderingServer.frame_post_draw.is_connected(old),"replace-disconnect")
	old.call()
	await _after(host)
	_stamp(p,"replacement")
	_expect(p._audio.get("voice")==next and next.playing and next.get_meta("start_frame")==frame
		and next.get_meta("start_offset")==0.0 and p._audio_paths.voice==NEXT,"no-late-replay")
	p.stop_voice()
	id = _arm(p,"read-again-a")
	old = p._portrait_voice.get("callback",Callable())
	var latest := _arm(p,"read-again-b")
	old.call()
	_expect(id!=latest and p._portrait_voice.get("player")==latest and not p._audio.voice.playing,"old-callback-ignored")
	await _after(host)
	_stamp(p,"read-again-active")
	_expect(p._portrait_voice.is_empty() and p._audio.voice.get_instance_id()==latest and p._audio.voice.playing
		and p._audio.voice.get_meta("start_offset")==OFFSET,"only-second-active")
	p.stop_voice()
	id = _arm(p,"pause")
	old = p._portrait_voice.get("callback",Callable())
	p._set_sound_movie_pause(true)
	_expect(not RenderingServer.frame_post_draw.is_connected(old) and p._parked_sounds.get("voice",{}).get("position")==OFFSET,"park-exact")
	old.call()
	await _after(host)
	_stamp(p,"still-paused")
	_expect(not p._audio.voice.playing and p._portrait_voice.get("player")==id,"no-start-during-menu")
	p._set_sound_movie_pause(false)
	await _after(host)
	_stamp(p,"unpaused")
	_expect(p._audio.voice.volume_db==QUIET and p._audio_paths.voice==FIRST and p._voice_path.is_empty(),"original-volume-and-tail")
	_expect(p._portrait_voice.is_empty() and p._audio.voice.get_instance_id()==id and p._audio.voice.playing
		and p._audio.voice.get_meta("start_offset")==OFFSET,"resume-after-visible")
	frame = p._audio.voice.get_meta("start_frame")
	old.call()
	await _after(host)
	_expect(p._audio.voice.get_meta("start_frame")==frame,"single-resume")
	p.stop_voice()
	id = _arm(p,"stale-state")
	verdict = -1
	_expect(not p._active_sound_snapshot().has("voice"),"same-frame-revocation")
	p._set_sound_movie_pause(true)
	_expect(not p._parked_sounds.has("voice"),"revoked-before-park")
	p._set_sound_movie_pause(false)
	await _after(host)
	_expect(p._portrait_voice.is_empty() and not p._audio.has("voice"),"stale-cancel")
	verdict = 3
	id = _arm(p,"stale-generation")
	p._generation += 1
	await _after(host)
	_expect(p._portrait_voice.is_empty() and not p._audio.has("voice"),"generation-cancel")
	id = _arm(p,"replace-stream")
	var changed: AudioStreamPlayer = p._audio.voice
	changed.stream = p._catalog.audio(NEXT)
	await _after(host)
	_expect(p._portrait_voice.is_empty() and p._audio.voice==changed and not changed.playing,"different-stream-untouched")
	p.stop_voice()
	verdict = 0
	var direct: AudioStreamPlayer = p._start_sound("voice",FIRST,false,OFFSET,QUIET,false,{},_status)
	p._resume_portrait_voice(direct.get_instance_id())
	_expect(direct.playing and p._portrait_voice.is_empty(),"no-actor-no-draw-wait")
	p.stop_voice()
	verdict = 3
	var normal: AudioStreamPlayer = p._start_sound("voice",FIRST,false,OFFSET,QUIET)
	_expect(normal.playing and p._portrait_voice.is_empty(),"standard-voice-immediate")
	p.stop_voice()
	var fx: AudioStreamPlayer = p._start_sound("se:7",FIRST,false,0.0,QUIET,false,{},_status)
	var music: AudioStreamPlayer = p._start_sound("bgm",NEXT,false,0.0,QUIET,false,{},_status)
	id = _arm(p,"other-lanes")
	_expect(fx.playing and music.playing and p._portrait_voice.get("player")==id,"effect-and-music-independent")
	p.stop_voice()
	_expect(p._audio.get("se:7")==fx and p._audio.get("bgm")==music and fx.playing and music.playing,"voice-stop-is-local")
	p._stop_sound("se:7")
	p._stop_sound("bgm")
	await _after(host)
	_expect(p._audio.is_empty() and p._audio_paths.is_empty() and p._portrait_voice.is_empty(),"retired")


func execute(host: Node, player: Variant) -> Dictionary:
	if not is_instance_valid(host) or not is_instance_valid(player) or player._playing or player._overlay!=null \
			or not player._ui.artwork.is_visible_in_tree() or player._presentation._catalog==null:
		return {"ok":false,"errors":["title-required"]}
	var catalog := Tracks.new()
	for path: String in [FIRST,NEXT]:
		var source: AudioStream = player._presentation._catalog.audio(path)
		if source == null or source.get_length() < 5.0:
			return {"ok":false,"errors":["approved-track-unavailable"]}
		var copied: AudioStream = source.duplicate()
		if copied == null or copied.get_instance_id()==source.get_instance_id() or copied.get_length()<5.0:
			return {"ok":false,"errors":["private-audio-unavailable"]}
		catalog.approved[path] = copied
	var p := AudioOnly.new()
	p._catalog = catalog
	host.add_child(p)
	await _pending_cases(host,p)
	var quit_id := _arm(p,"exit")
	var quit: Callable = p._portrait_voice.get("callback",Callable())
	p.free()
	_expect(quit_id!=0 and not RenderingServer.frame_post_draw.is_connected(quit),"tree-exit-detached")
	_expect(not player._playing and player._overlay==null and player._ui.artwork.is_visible_in_tree(),"title-preserved")
	return {"ok":failures.is_empty(),"errors":failures,"checked":seen,"trace":traces,
		"scope":"isolated audio lifecycle, injected readiness only"}
