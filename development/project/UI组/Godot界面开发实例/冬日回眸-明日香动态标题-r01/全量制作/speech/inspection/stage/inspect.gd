extends RefCounted
## Read-only inspection from the isolated title. No install, patch or save hooks.
var _host
var _errors: Array[String] = []
var _checks := 0
var _scenes := {}
var _classroom := {}
var _keys := []
var _clock := []


func _test(ok: bool, label: String) -> void:
	_checks += 1
	if not ok:
		_errors.append(label)


func _state() -> Dictionary:
	return _host.main.probe_state()


func _actor() -> Dictionary:
	return _state().actor_state


func _key(code: int) -> void:
	await _host.key(code)


func _draw(values: Dictionary, wait := 3) -> String:
	_host.main.probe_pose(values)
	await _host._frames(wait)
	return _host.stamp()


func _titles() -> void:
	for i in 15:
		var id: String = _host.main.SCENE_IDS[i]
		var hashes := {}
		for show: bool in [false, true]:
			var v := {"t": 2.07, "scene_index": i, "title": show, "original": false, "panel": false}
			hashes["title" if show else "clear"] = await _draw(v, 4)
			var s := _state()
			_test(s.scene_id == id and s.scene_index == i and s.title == show and not s.transition, "settled " + id)
			_test(s.resident_scenes.size() <= 4 and not s.ready_modules.is_empty(), "resident " + id)
			hashes.modules = s.ready_modules
		var neutral := {"t": 4.0, "scene_index": i, "title": false, "original": false, "panel": false,
			"blink": 0.0, "manual_blink": 0.0, "breath": 0.0, "neck_breath": 0.0, "hand_breath": 0.0,
			"wind": 0.9, "hair": 0.0, "scarf": 0.0, "joy": 0.0, "smile": 0.0}
		hashes.neutral = await _draw(neutral)
		for part: String in ["blink", "breath", "hair"]:
			var x := neutral.duplicate()
			match part:
				"blink":
					x.blink = 1.0
					x.manual_blink = 1.0
				"breath":
					x.breath = 1.0
					x.neck_breath = 1.0
					x.hand_breath = 1.0
				"hair":
					x.hair = 1.0
					x.scarf = 1.0
			hashes[part] = await _draw(x)
		var v := {"t": 4.0, "scene_index": i, "title": false, "original": false,
			"panel": false, "blink": 1.0, "manual_blink": 1.0, "wind": 0.9,
			"breath": -0.85, "neck_breath": -0.85, "hand_breath": -0.85, "joy": 0.0, "smile": 0.0}
		hashes.closed = await _draw(v)
		_test(hashes.title != hashes.clear and hashes.closed != hashes.clear, "frame change " + id)
		_host.shot("lid-" + id, {"id": id, "t": 4.0, "pose": v})
		_scenes[id] = hashes


func _compare_classic() -> void:
	var frames := {}
	for n in [0,57,135,236,300,308,309,312,462,600,608,609,618,749]:
		frames[str(n)] = await _draw({"actor": true, "voice": true, "t": float(n) / 60.0}, 2)
		var a := _actor()
		_test(a.ready and a.voice and a.paused and not a.voice_playing, "snapshot %d" % n)
	_classroom.frames = frames
	for n in [185,278,474,561,890,1020]:
		var elapsed := float(n) / 100.0
		var active := await _draw({"actor": true, "voice": true, "t": elapsed}, 2)
		var a := _actor()
		var info := {"t": elapsed, "mouth": a.mouth, "pose": a.pose_mix, "expression": a.expression, "active": active}
		_host.shot("speech-%04d" % n, info.duplicate())
		info.rest = await _draw({"actor": true, "voice": false, "t": elapsed}, 2)
		_test(a.mouth > 0.8 and info.rest != active, "mouth %d" % n)
		_classroom[str(n)] = info
	await _draw({}, 2)


func _switch(code: int, expected: int) -> void:
	await _key(code)
	var deadline := Time.get_ticks_msec() + 6000
	while Time.get_ticks_msec() < deadline:
		var s := _state()
		if not s.transition and s.scene_index == expected:
			break
		OS.delay_msec(1)
		await _host._frames()
	await _host._frames(2)
	var scene := _state()
	_test(not scene.transition and scene.scene_index == expected and not scene.actor, "key to %d" % expected)
	_keys.append([code, expected, scene.scene_index, scene.scene_id, scene.resident_scenes.size(), scene.t])


func _controls() -> void:
	for i in 15:
		var k: int = [KEY_1, KEY_2, KEY_3, KEY_TAB, KEY_4, KEY_TAB, KEY_5, KEY_TAB, KEY_6, KEY_TAB, KEY_7, KEY_TAB, KEY_8, KEY_TAB, KEY_9][i]
		await _switch(k, i)
	await _switch(KEY_TAB, 13)
	await _switch(KEY_PAGEUP, 12)
	await _switch(KEY_PAGEDOWN, 13)
	await _switch(KEY_1, 0)
	await _switch(KEY_LEFT, 14)
	await _switch(KEY_RIGHT, 0)
	await _key(KEY_H)
	_test(not _state().title, "hide title")
	await _key(KEY_F4)
	var now: float = _state().t
	await _host._frames(4)
	_test(_state().paused and _state().t == now, "title freeze")
	await _key(KEY_PERIOD)
	_test(absf(_state().t - now - 1.0/60.0) < 0.000001, "title step")
	await _key(KEY_F2)
	_test(_state().original, "original")
	await _key(KEY_F2)
	await _key(KEY_F4)
	await _key(KEY_H)
	await _key(KEY_F1)
	_test(_state().panel and _state().title, "panel")
	await _key(KEY_ESCAPE)
	_test(not _state().panel and _state().title, "back")
	for key in [KEY_B, KEY_G, KEY_R]:
		await _key(key)
	await _key(KEY_0)
	_test(_state().actor and _actor().voice and _actor().voice_active, "zero entry")
	if not _state().actor:
		return
	await _key(KEY_F4)
	var a := _actor()
	await _host._frames(3)
	_test(a.paused and not a.voice_playing and a.t == _actor().t, "freeze classroom")
	await _key(KEY_TAB)
	for n in 9:
		await _key(KEY_PERIOD)
		var step := _actor()
		_test(step.paused and not step.voice_playing and step.pose_mix == (0.0 if n < 8 else 1.0)
			and absf(step.voice_clock - a.voice_clock - (n + 1) / 60.0) < 0.000001, "quiet step %d" % n)
	await _key(KEY_V)
	_test(not _actor().voice and _actor().mouth == 0, "mute")
	await _key(KEY_R)
	_test(not _actor().voice and _actor().auto and _actor().pose_mix == 0.0 and not _actor().paused, "muted R")
	await _key(KEY_V)
	_test(_actor().voice and _actor().voice_active, "unmute")
	await _key(KEY_R)
	_test(_actor().voice and _actor().voice_clock < 0.35 and _actor().voice_playing, "voiced R")
	await _key(KEY_ESCAPE)
	_test(not _state().actor and _state().scene_index == 0 and _state().title, "return")
	await _key(KEY_0)
	await _switch(KEY_9, 14)
	await _key(KEY_0)
	await _key(KEY_0)
	_test(not _state().actor and _state().scene_index == 14, "zero return")


func _listen() -> void:
	await _key(KEY_0)
	await _key(KEY_R)
	var start := Time.get_ticks_usec()
	while _state().actor and Time.get_ticks_usec() - start < 16500000:
		var a := _actor()
		_clock.append([Time.get_ticks_usec() - start, a.t, a.voice_clock, a.voice_time, a.voice_playing, a.voice_active, a.mouth, a.pose_mix, a.pose_pending])
		if a.t > 13.1:
			break
		await _host._frames()
	_test(not _clock.is_empty() and _clock[-1][1] > 13.0, "natural duration")
	await _key(KEY_ESCAPE)
	_test(not _state().actor, "natural exit")


func run(host) -> Dictionary:
	_host = host
	var was_processing: bool = host.main.is_processing()
	if "stageclock" in host.cases:
		host.main.set_process(true)
		await _listen()
	else:
		host.main.set_process(false)
		await _titles()
		await _compare_classic()
		host.main.set_process(true)
		await _controls()
	host.main.set_process(was_processing)
	return {"ok": _errors.is_empty(), "failures": _errors, "checks": _checks,
		"titles": _scenes, "classroom": _classroom, "switches": _keys, "clock": _clock}
