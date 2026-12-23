extends RefCounted
## External check using native gallery commands and r1l Dummy time. No seek,
## writes to runtime state, replacement voice clock, or replacement actor.
var _viewer
var _checks := 0
var _failures: Array[String] = []
var _trace := {}


func _check(good: bool, note: String) -> void:
	_checks += 1
	if not good:
		_failures.append(note)


func _ease(x: float) -> float:
	x = clampf(x, 0.0, 1.0)
	return x * x * (3.0 - 2.0 * x)


func _mark(label: String, actor: String, active: bool, check_face := true) -> Dictionary:
	var s: Dictionary = _viewer.state()
	var a: Dictionary = s.audio
	var frame: Dictionary = _viewer._stage._slots[0]._last
	var face: Dictionary = s.stage.get("face", {})
	var elapsed := float(a.elapsed)
	var mouth := float(a.mouth)
	var speech := float(frame.get("speech", -1))
	var weighted := maxf(mouth, _ease(elapsed / 0.115) * _ease((float(a.duration) - elapsed) / 0.14)) if active else 0.0
	_check(a.character_id == actor and a.active == active and a.enabled == s.voice, label + " identity")
	_check(absf(frame.mouth - mouth) < 0.00001 and absf(speech - weighted) < 0.00001, label + " weight")
	_check(a.playing == (active and not s.paused), label + " transport")
	if check_face and not s.original:
		_check(face.get("can_speak", false) and absf(float(face.get("speech", -1)) - speech) < 0.00001, label + " face")
	if s.original:
		_check(face.is_empty() and s.stage.original, label + " original")
	_trace[label] = {"current": s.id, "shown": s.stage.id, "active": a.active, "voice": a.voice_id,
		"playing": a.playing, "enabled": a.enabled, "paused": s.paused, "time": elapsed,
		"mouth": mouth, "weight": speech, "face": face.get("speech", null), "original": s.original}
	return _trace[label]


func _advance(count: int, dt := 0.05) -> void:
	for n in count:
		_viewer.tick(dt)


func _pick(id: String) -> void:
	_check(_viewer.choose("portrait:" + id), "pick " + id)
	_viewer.tick(0.0)


func _out() -> Dictionary:
	return {"ok": _failures.is_empty(), "failures": _failures, "checks": _checks, "trace": _trace}


func run(host) -> Dictionary:
	var was_processing: bool = host.main.is_processing()
	host.main.set_process(false)
	host.main.action("gallery")
	_viewer = host.main.get_node_or_null("Gallery")
	if _viewer == null or _viewer.tab != "portraits":
		_check(false, "portrait gallery")
		host.main.set_process(was_processing)
		return _out()
	_pick("bok01")
	_advance(1)
	var lead := _mark("lead", "bok", true)
	_check(lead.weight > 0 and lead.weight < 1 and lead.mouth == 0, "gradual lead")
	_advance(9)
	var gap := _mark("punctuation", "bok", true)
	_check(gap.mouth == 0 and gap.weight == 1, "active line during silent interval")
	await host.key(KEY_F4)
	_advance(3)
	var stopped := _mark("pause", "bok", true)
	_check(stopped.paused and stopped.time == gap.time, "pause holds cursor")
	await host.key(KEY_PERIOD)
	var step := _mark("step", "bok", true)
	_check(step.paused and absf(step.time - stopped.time - 1.0 / 60.0) < 0.000001, "one step only")
	_pick("bok01a")
	var other := _mark("expression", "bok", true)
	_check(other.time == step.time and other.paused, "same actor expression")
	await host.key(KEY_F2)
	_mark("original", "bok", true)
	_check(_viewer.original, "original toggle")
	await host.key(KEY_F2)
	_mark("dynamic", "bok", true)
	_check(not _viewer.original, "dynamic toggle")
	await host.key(KEY_V)
	var off := _mark("muted", "bok", false)
	_check(not off.enabled and off.weight == 0 and off.mouth == 0, "V mute clears weight even at zero mouth")
	await host.key(KEY_V)
	var armed := _mark("armed", "bok", true)
	_check(armed.enabled and armed.paused and armed.time == 0, "V rearm while paused")
	await host.key(KEY_R)
	var restart := _mark("restart", "bok", true)
	_check(restart.time == 0 and not restart.paused, "R restarts and resumes")
	_viewer.tick(0.0)
	_advance(35)
	_advance(1, 0.03)
	var peak := _mark("peak", "bok", true)
	_check(peak.mouth > 0.89 and peak.weight == 1, "recorded BOK peak")
	_viewer.search_for("bok01b")
	_viewer.submit_search("bok01b")
	var found := _mark("search", "bok", true)
	_check(found.current == "portrait:bok01b" and found.time == peak.time, "same actor search")
	_viewer.search_for("")
	_advance(13)
	var tail := _mark("tail", "bok", true)
	_check(tail.weight > 0 and tail.weight < 1 and tail.mouth == 0, "gradual release")
	_advance(3)
	var ended := _mark("finished", "bok", false)
	_pick("bok01")
	var kept := _mark("next-silent", "bok", false)
	_check(ended.enabled and kept.time == ended.time and kept.weight == 0, "no default replay after end")
	_pick("hiy07c")
	_advance(7)
	var initial := _mark("hiy", "hiy", true)
	await host.key(KEY_F4)
	_pick("hiy07")
	_check(_viewer.stage_info.pose_pending, "new pose pending")
	for n in 9:
		_viewer.command("step")
		var change := _mark("cut-%02d" % (n + 1), "hiy", true)
		_check(change.shown == ("portrait:hiy07c" if n < 8 else "portrait:hiy07"), "cut %d" % n)
		_check(absf(change.time - initial.time - (n + 1) / 60.0) < 0.000001, "no restart on pose %d" % n)
	_pick("ban01")
	_viewer.command("auto")
	_advance(82)
	var auto := _mark("auto", "ban", true)
	_check(auto.current == "portrait:ban01a" and auto.time > 4 and auto.mouth == 0 and auto.weight == 1, "same actor autoplay")
	_advance(82)
	var third := _mark("auto-finished", "ban", false)
	_check(third.current == "portrait:ban01b" and third.time > 8, "no autoplay rewind")
	_pick("y0301")
	var silent := _mark("unvoiced", "y0301", false, false)
	await host.key(KEY_V)
	_check(silent.voice.is_empty() and silent.enabled == _viewer.trial.voice and silent.weight == 0, "unvoiced V ignored")
	_pick("ban01")
	_advance(6)
	_mark("before-exit", "ban", true)
	var player: WeakRef = weakref(_viewer._voice._player)
	_viewer.command("cg")
	_check(_viewer.tab == "cg" and _viewer.audio_info.is_empty() and not _viewer._voice.snapshot().active, "CG silent")
	_viewer.command("portraits")
	_advance(3)
	_mark("return", "ban", true)
	_viewer.command("back")
	await host._frames(4)
	_check(player.get_ref() == null and host.state().is_empty(), "exit releases player")
	host.main.set_process(was_processing)
	return _out()
