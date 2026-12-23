extends RefCounted
## Run from the guarded test scene before the gallery starts.
const Stage := preload("res://motion/actors/stage.gd")
const Job := preload("res://motion/actors/forecast.gd")
const DT := 1.0 / 60.0
var _host: SceneTree
var _stage: Stage
var _rows: Dictionary
var _errors: Array[String] = []
var _report := {"weights": [], "cut": [], "mix": [], "frames": {}}


func _check(ok: bool, detail: String) -> void:
	if not ok:
		_errors.append(detail)


func _pick(name: String, now := false) -> void:
	_stage.select(_rows["portrait:" + name], now)


func _tick(t: float, dt: float, mouth: float, speech: float, extra := {}) -> Dictionary:
	var state := {"t": t, "voice": true, "mouth": mouth, "speech": speech}
	state.merge(extra, true)
	_stage.tick(dt, state)
	return _stage.snapshot()


func _check_face(tag: String, speech: float, mouth: float, slot := 0) -> void:
	var s := _stage.snapshot(slot)
	var input: Dictionary = _stage._slots[slot]._last
	var shown := float(s.face.get("speech", -1.0))
	_report.weights.append([tag, s.id, slot, input.get("speech"), shown, s.mouth])
	_check(s.ready and is_equal_approx(float(input.get("speech", -1.0)), speech)
		and is_equal_approx(shown, speech) and is_equal_approx(s.mouth, mouth), tag)


func _stamp(tag: String) -> String:
	await _host._frames(2)
	var value: String = _host.stamp()
	_report.frames[tag] = value
	return value


func _no_step() -> void:
	_pick("hiy07c", true)
	_check_face("before first tick", 0.0, 0.0)
	_stage.tick(0.0, {"t": 0.81, "mouth": 0.0, "voice": true})
	_check_face("no envelope", 0.0, 0.0)
	var silence := await _stamp("silence")
	var live := _tick(0.81, 0.0, 0.0, 1.0)
	_check_face("between syllables", 1.0, 0.0)
	var pause := await _stamp("pause")
	_tick(0.81, 0.0, 0.0, 1.0, {"paused": true})
	_check_face("frozen line", 1.0, 0.0)
	_check(await _stamp("frozen") == pause, "no moving mouth while paused")
	_tick(0.81, 0.0, 0.92, 1.0, {"voice": false, "paused": true})
	_check_face("muted", 0.0, 0.0)
	_check(await _stamp("muted") == silence, "mute restores exact same phase")
	_tick(0.81, 0.0, 0.0, 0.45)
	_check_face("partial envelope", 0.45, 0.0)
	_tick(0.81, 0.0, 0.0, 0.0)
	_check_face("line ended", 0.0, 0.0)
	_check(await _stamp("ended") == silence, "end restores exact same phase")
	var raw := _tick(0.81, 0.0, 0.0, 0.0, {"original": true})
	_check(raw.face.is_empty() and raw.original, "F2 raw image")
	var original := await _stamp("raw")
	_tick(0.81, 0.0, 0.81, 0.8, {"original": true})
	_check(await _stamp("raw_talking") == original, "raw ignores voice")
	_tick(0.81, 0.0, 0.0, 1.0)
	_check_face("F2 returns to current signal", 1.0, 0.0)
	_check(await _stamp("restored") == pause, "F2 restores current signal")
	_report.hiy_kind = live.face.get("speech_kind", "")
	_report.hiy_pause_pixels_changed = pause != silence


func _cast() -> void:
	_stage.select_slot(1, _rows["portrait:ban01"], Vector2(1032,1081), true)
	_tick(1.0, 0.0, 0.77, 1.05)
	_check_face("main", 1.0, 0.77)
	_check_face("listener", 0.0, 0.0, 1)
	_tick(1.0, 0.0, 0.77, 0.7, {"slots": {1: {"speech": 0.42, "mouth": 0.31}}})
	_check_face("main with second track", 0.7, 0.77)
	_check_face("independent track", 0.42, 0.31, 1)
	_tick(1.0, 0.0, 0.77, -0.6)
	_check_face("independent track removed", 0.0, 0.0, 1)
	_check_face("low clamp", 0.0, 0.77)
	_stage.clear_slot(1)
	await _host._frames(2)


func _pose() -> void:
	_tick(1.1, 0, 0, 0.8)
	_check(_stage.prepare_pose(_rows["portrait:hiy07"]), "same person prediction accepted")
	var until := Time.get_ticks_msec() + 5000
	while Job._active and Time.get_ticks_msec() < until:
		await _host._frames(1)
	var job := _stage._forecast
	_check(job != null and Job._active == null and not job._ready.is_empty(), "ready prediction")
	_check_face("prediction cannot speak", 0.8, 0.0)
	_pick("hiy07")
	_check(job != null and not job._published.try_wait(), "matching prediction consumed")
	_check(_stage.snapshot().pose_wait == 0.15, "full 150 ms after prefetch")
	for i in range(1, 10):
		var weight := float(10-i)/10.0
		var amount := 0.0 if i < 9 else 0.53
		var now := _tick(1.1 + i*DT, DT, amount, weight)
		_report.cut.append([i, now.id, now.pose_wait, now.mouth, now.face.get("speech")])
		_check(now.id == ("portrait:hiy07c" if i < 9 else "portrait:hiy07"), "pose endpoint " + str(i))
		_check(now.pose_pending == (i < 9) and absf(now.pose_wait-(9-i)*DT) < 0.000001, "pose deadline " + str(i))
		_check_face("waiting " + str(i), weight, amount)
		if i == 3:
			var paused := _tick(1.1+i*DT, 0.0, 0.0, 0.26, {"paused": true, "blink": true})
			_check(paused.pose_wait == now.pose_wait and paused.blink > 0.9, "hold and blink")
			_check_face("change envelope while paused", 0.26, 0.0)
	_pick("hiy07c")
	_tick(1.25 + 5*DT, 5*DT, 0.44, 0.95)
	_pick("hiy07")
	var kept := _tick(1.5, 0.17, 0.0, 0.67)
	_check(kept.id == "portrait:hiy07" and not kept.pose_pending, "rapid reverse")
	_check_face("after reverse", 0.67, 0.0)


func _expression(first: String, second: String) -> void:
	_pick(first, true)
	_check_face(first + " first frame reset", 0.0, 0.0)
	_tick(0.41, 0.0, 0.34, 0.8)
	_pick(second)
	var middle := _tick(0.525, 0.115, 0.0, 0.65)
	_check(not middle.pose_pending and absf(middle.expression_mix-0.5) < 0.000001, first + " 230 ms")
	var old: Variant = _stage._slots[0]._prior
	_check_face(first + " middle", 0.65, 0.0)
	var before: Dictionary = old.face.snapshot() if old else {}
	_check(is_equal_approx(float(before.get("speech", -1.0)), 0.65), first + " prior face")
	_tick(0.525, 0.0, 0.0, 0.15)
	_check_face(first + " zero step", 0.15, 0.0)
	var after: Dictionary = old.face.snapshot() if old else {}
	_check(is_equal_approx(float(after.get("speech", -1.0)), 0.15), first + " prior zero step")
	var final := _tick(0.64, 0.115, 0.82, 1.0)
	_report.mix.append([first, second, middle.expression_mix, before.get("speech"), after.get("speech"), final.expression_mix])
	_check(final.expression_mix == 1.0 and _stage._slots[0]._prior == null, first + " expression done")
	_check_face(second + " end", 1.0, 0.82)


func exercise(host: SceneTree, rows: Dictionary) -> Dictionary:
	_host = host
	_rows = rows
	_stage = Stage.new()
	host.root.add_child(_stage)
	await _no_step()
	await _cast()
	await _pose()
	_expression("ban01", "ban01c")
	_expression("bok01", "bok01a")
	_pick("asu02", true)
	_stage.tick(0.0, {"t": 1.1, "mouth": 0.53, "voice": true})
	_check_face("legacy opening without speech", 0.0, 0.53)
	_check(_stage.snapshot().face.get("cut", false), "Asuka uses original expression")
	_pick("y0301", true)
	var silent := _tick(0.45, 0.0, 0.0, 0.0)
	_check(silent.mouth == 0.0 and _stage._slots[0]._last.speech == 0.0, "silent actor")
	_stage.hide()
	await _host._frames(2)
	_check(_stage.snapshot().t == silent.t and _stage._slots[0]._last.speech == 0.0, "no autonomous clock while hidden")
	var released := weakref(_stage) as WeakRef
	_stage.queue_free()
	await host._frames(3)
	_check(not released.get_ref() and Job._active == null, "released")
	_report.ok = _errors.is_empty()
	_report.errors = _errors
	return _report
