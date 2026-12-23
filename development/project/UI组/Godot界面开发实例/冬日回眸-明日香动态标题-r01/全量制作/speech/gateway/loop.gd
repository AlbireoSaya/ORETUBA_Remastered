extends RefCounted
## Isolated UI and timing tests. Drive the view normally using Dummy audio.
var _g
var _host
var _trace := {}
var _failures: Array[String] = []
var _checks := 0
var _draws := 0
var _meter_draws := 0


func _paint() -> void:
	_draws += 1


func _check(ok: bool, message: String) -> void:
	_checks += 1
	if not ok:
		_failures.append(message)


func _select(id: String) -> void:
	_check(_g.choose("portrait:" + id), "select " + id)
	_g.tick(0.0)


func _advance(n: int) -> void:
	for i in n:
		_g.tick(0.05)


func _record(tag: String) -> Dictionary:
	var state: Dictionary = _g.state()
	var a: Dictionary = state.audio
	var progress: ColorRect = _g._sheet._progress
	var shown: bool = a.active and not state.full
	var ended: bool = state.voice and a.available and not a.active
	_check(progress.visible == shown and _g.line_finished() == ended, tag + " indicator")
	if shown:
		_check(progress.size.x == roundi(118 * float(a.elapsed) / float(a.duration)), tag + " position")
	_check(a.playing == (a.active and not state.paused), tag + " player")
	var row := {"loop": _g.repeat_voice, "enabled": state.voice, "active": a.active, "playing": a.playing,
		"paused": state.paused, "art": state.original, "clip": a.voice_id, "time": a.elapsed,
		"motion": state.t, "mouth": a.mouth, "character": a.character_id, "id": state.id,
		"px": progress.size.x if shown else -1, "again": ended, "auto": state.auto}
	_trace[tag] = row
	return row


func _shot(tag: String) -> void:
	await _host._frames(2)
	_host.shot("listen-" + tag, _trace[tag].duplicate())


func _mouse(point: Vector2) -> void:
	var move := InputEventMouseMotion.new()
	move.position = point
	move.global_position = point
	Input.parse_input_event(move)
	await _host._frames(2)
	for pressed: bool in [true, false]:
		var e := InputEventMouseButton.new()
		e.position = point
		e.global_position = point
		e.button_index = MOUSE_BUTTON_LEFT
		e.pressed = pressed
		Input.parse_input_event(e)
		await _host._frames(2)


func _out() -> Dictionary:
	return {"checks": _checks, "ok": _failures.is_empty(), "failures": _failures,
		"trace": _trace, "page_draws_during_progress": _meter_draws}


func run(host) -> Dictionary:
	_host = host
	var running: bool = host.main.is_processing()
	host.main.set_process(false)
	host.main.action("gallery")
	host.main.gallery_command("portraits")
	_g = host.main.get_node_or_null("Gallery")
	if _g == null or _g.tab != "portraits":
		_check(false, "portrait gallery")
		host.main.set_process(running)
		return _out()
	_select("bok01")
	await host._frames(3)
	var sheet = _g._sheet
	_check(not _g.repeat_voice and _g.trial.voice, "default disabled")
	_check(sheet._at(Vector2(91,1022)) == "repeat" and sheet._at(Vector2(849,955)) == "voice", "page hit areas")
	_check(sheet._at(Vector2(1027,936)) == "replay" and sheet._progress.mouse_filter == Control.MOUSE_FILTER_IGNORE, "R hit area and nonblocking meter")
	var font: Font = sheet._font
	for label: String in ["循环试听  开  T", "循环试听  关  T", "循环待命  T", "再听  R"]:
		var replay := label == "再听  R"
		_check(font.get_string_size(label, HORIZONTAL_ALIGNMENT_LEFT, -1, 21 if replay else 19).x <= (115 if replay else 176), label)
	_advance(8)
	var silent := _record("silence")
	await host._frames(2)
	sheet.draw.connect(_paint)
	for i in 8:
		_advance(1)
		await host._frames()
	_meter_draws = _draws
	var active := _record("playing")
	_check(active.px > silent.px and active.mouth == 0 and active.playing and not active.again, "progress during speech pause")
	_check(_meter_draws <= 1, "meter must not redraw the sheet every tick")
	await _shot("playing")
	_advance(36)
	var ended := _record("ended")
	_check(ended.again and not ended.active and ended.enabled and ended.px == -1, "finished with V still enabled")
	await _shot("ended")
	await host.key(KEY_T)
	var on := _record("enabled")
	_check(on.loop and on.playing and on.time == 0 and on.motion == ended.motion, "T replays finished line only")
	_advance(18)
	var prior := _record("looping")
	await _shot("looping")
	_select("bok01a")
	var same := _record("expression")
	_check(same.time == prior.time and same.loop and same.clip == prior.clip, "expression uninterrupted")
	_advance(32)
	var rest := _record("rest")
	_advance(15)
	var gap := _record("gap")
	_check(rest.again and gap.again and not gap.playing, "natural interval")
	_advance(1)
	var next := _record("repeat")
	_check(next.time == 0 and next.playing and absf(next.motion - rest.motion - 0.8) < 0.000001, "one natural restart after 0.8s")
	_advance(6)
	await _mouse(Vector2(95,1020))
	var off := _record("off")
	_check(not off.loop and off.playing and absf(off.time - 0.3) < 0.000001, "mouse stops further loops only")
	await host.key(KEY_T)
	var resumed := _record("on-midline")
	_check(resumed.loop and resumed.time == off.time, "T leaves a running line alone")
	_advance(43)
	await host.key(KEY_F4)
	var frozen := _record("paused")
	_advance(20)
	var held := _record("held")
	_check(held.paused and held.time == frozen.time and held.px == frozen.px, "paused position")
	for i in 3:
		await host.key(KEY_PERIOD)
	_advance(30)
	var stepped := _record("stepped")
	_check(stepped.paused and stepped.again and absf(stepped.time - frozen.time - 0.05) < 0.000001, "no restart on paused steps")
	await host.key(KEY_T)
	await host.key(KEY_T)
	_advance(5)
	var armed := _record("armed")
	_check(armed.again and armed.loop and armed.time == stepped.time, "armed but silent while paused")
	await host.key(KEY_F4)
	var resumed_loop := _record("resumed")
	_check(resumed_loop.playing and resumed_loop.time == 0 and resumed_loop.loop, "resume starts one pending listen")
	_advance(11)
	await host.key(KEY_V)
	_advance(74)
	var muted := _record("muted")
	_check(not muted.playing and not muted.active and not muted.again and muted.loop and not muted.enabled, "mute wins over loop")
	await _shot("muted")
	await host.key(KEY_V)
	var rearmed := _record("rearmed")
	_check(rearmed.playing and rearmed.time == 0 and rearmed.loop, "V starts once")
	await host.key(KEY_F2)
	_advance(5)
	await host.key(KEY_H)
	var hidden := _record("hidden")
	_check(hidden.art and hidden.playing and hidden.px == -1, "hidden and original")
	await host.key(KEY_H)
	var original := _record("original")
	_check(original.art and original.px > 0, "restore voice meter")
	await host.key(KEY_R)
	var reset := _record("R")
	_check(not reset.art and reset.playing and reset.time == 0 and reset.motion == 0 and reset.loop, "original R semantics")
	await host.key(KEY_F)
	await host.key(KEY_T)
	await host.key(KEY_BACKSPACE)
	await host.key(KEY_ESCAPE)
	_check(_g.repeat_voice, "T in search is text")
	_select("hiy07c")
	_advance(19)
	var a := _record("hiy")
	_select("hiy07")
	_advance(4)
	var b := _record("pose")
	_check(_g.stage_info.id == "portrait:hiy07" and b.clip == a.clip and absf(b.time - a.time - 0.2) < 0.000001, "same actor pose uninterrupted")
	_select("ban01i")
	await host.key(KEY_A)
	_advance(83)
	var waiting := _record("long-line")
	_check(waiting.auto and waiting.playing and waiting.time > 4 and waiting.character == "ban", "finish long current line")
	_advance(73)
	var crossed := _record("long-cross")
	_check(crossed.auto and crossed.character == "bok" and crossed.playing and crossed.time < 0.5, "next actor after long line")
	_select("bok01b")
	await host.key(KEY_A)
	_advance(70)
	var short := _record("short-line")
	_check(short.auto and short.again and short.loop and not short.active, "next actor has priority over loop")
	_advance(14)
	var changed := _record("short-cross")
	_check(changed.auto and changed.character == "chi" and changed.playing, "no delay on short cross")
	_select("y0301")
	_advance(74)
	var unvoiced := _record("unvoiced")
	_check(unvoiced.clip.is_empty() and not unvoiced.active and unvoiced.loop and unvoiced.px == -1, "no false playback")
	await host.key(KEY_T)
	await host.key(KEY_T)
	_check(not _g.repeat_voice, "disable dormant loop and no new unvoiced loop")
	_select("ban01")
	await host.key(KEY_T)
	_check(_g.repeat_voice, "rearmed before CG")
	_g.command("cg")
	await host.key(KEY_T)
	_check(not _g.repeat_voice and _g.audio_info.is_empty() and not sheet._progress.visible, "CG unaffected")
	_g.command("portraits")
	_check(not _g.repeat_voice, "return to portraits resets loop")
	await host.key(KEY_T)
	var player: WeakRef = weakref(_g._voice._player)
	_g.command("back")
	await host._frames(4)
	_check(player.get_ref() == null and host.state().is_empty(), "exit releases loop")
	host.main.action("gallery")
	_g = host.main.get_node_or_null("Gallery")
	_check(_g != null and not _g.repeat_voice and _g.trial.voice, "reopen default")
	host.main.gallery_command("back")
	await host._frames(3)
	host.main.set_process(running)
	return _out()
