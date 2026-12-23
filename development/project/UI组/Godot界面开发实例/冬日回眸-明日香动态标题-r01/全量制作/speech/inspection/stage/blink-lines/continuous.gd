extends RefCounted
## Production clock and input paths. No injected closure, blink, joy or gaze.
const BOX := [
	Rect2i(254, 75, 302, 250), Rect2i(741, 210, 467, 350),
	Rect2i(480, 140, 252, 275), Rect2i(688, 254, 312, 264),
	Rect2i(166, 140, 263, 284), Rect2i(279, 172, 233, 410),
	Rect2i(748, 269, 458, 342), Rect2i(596, 309, 615, 380),
	Rect2i(579, 112, 325, 290), Rect2i(271, 287, 696, 415),
	Rect2i(160, 138, 274, 304), Rect2i(412, 384, 616, 303),
	Rect2i(492, 224, 462, 246), Rect2i(260, 173, 322, 298),
	Rect2i(770, 140, 200, 150), Rect2i(184, 235, 200, 150),
	Rect2i(1030, 250, 200, 150), Rect2i(461, 501, 200, 150),
	Rect2i(566, 176, 312, 181)
]
const GROUP := [0.80, 2.34, 3.75, 5.52]
var _h
var _m
var _index: FileAccess
var _errors: Array[String] = []
var _counts := {}
var _count := 0

func _check(ok: bool, where: String) -> void:
	if not ok and _errors.size() < 30:
		_errors.append(where)

func _save(img: Image, box: Rect2i, prefix: String, k: int, meta: Dictionary) -> void:
	var label := "%s-%02d.png" % [prefix, k]
	var dest: String = _h.out.path_join(label)
	_check(img.get_region(box).save_png(dest) == OK, label)
	meta.merge({"clip": prefix, "frame": k, "file": label, "sha256": FileAccess.get_sha256(dest),
		"rect": [box.position.x, box.position.y, box.size.x, box.size.y]})
	_index.store_line(JSON.stringify(meta))
	_count += 1
	_counts[prefix] = int(_counts.get(prefix, 0)) + 1

func _record(box: Rect2i, prefix: String, k: int, meta: Dictionary) -> void:
	await _h._frames(2)
	var frame: Image = _h.root.get_texture().get_image()
	_check(frame.get_size() == Vector2i(1440,1080), "screen")
	_save(frame, box, prefix, k, meta)

func _title(idx: int, who: int, mode: String, cue: float, length: int) -> void:
	var scene: String = _m.SCENE_IDS[idx]
	var prefix: String = scene + ("-%d" % who if idx == 14 else "") + "-" + mode
	_m.motion.reset()
	_m.motion.clock = cue
	_m.original = mode == "art"
	_m.probe_pose({})
	if mode == "B":
		await _h.key(KEY_B)
		_m._apply(0.0)
	var peak := 0.0
	for k in length:
		if k > 0:
			_m._process(1.0 / 60.0)
		var s: Dictionary = _m.probe_state()
		_check(s.scene_index == idx and not s.transition and not s.paused and not s.title, prefix + " scene")
		_check(absf(s.t - cue - k / 60.0) < 1.0e-6, prefix + " time")
		var a := 0.0
		var b := 0.0
		if mode != "art":
			var layer = _m._active._layers[-1]
			if idx == 14:
				a = float(layer._eyes[2 * who].get_shader_parameter(&"blink"))
				b = float(layer._eyes[2 * who + 1].get_shader_parameter(&"blink"))
			elif idx >= 2:
				a = float(layer._eyes[0].get_shader_parameter(&"closure")) if layer.visible else (1.0 if idx == 10 else 0.0)
				b = a if layer._eyes.size() == 1 or not layer.visible else float(layer._eyes[1].get_shader_parameter(&"closure"))
			elif idx == 1:
				a = float(layer._near.get_shader_parameter(&"blink"))
				b = float(layer._far.get_shader_parameter(&"blink"))
			else:
				a = maxf(float(layer._face.get_shader_parameter(&"blink")), float(layer._face.get_shader_parameter(&"joy")))
				b = a
			peak = maxf(peak, minf(a,b))
			if k == length - 1 or (k == 0 and mode != "wake"):
				_check(maxf(a,b) < 0.003, prefix + " open " + str(k))
		await _record(BOX[idx + who], prefix, k, {"scene": scene, "who": who, "mode":mode,
			"t": s.t, "blink":s.blink, "joy":s.joy, "lids":[a,b], "manual":s.get("manual_blink", 0.0)})
	_check(peak > 0.995 or mode == "art", prefix + " peak")
	_index.flush()

func _classroom(pose: int, expression: int, manual: bool) -> void:
	var mode := "B" if manual else "auto"
	var prefix := "room-%d-%d-%s" % [pose, expression, mode]
	var cue := 2.0 if manual else 0.8
	_m.probe_pose({"actor":true, "t":cue, "pose":pose, "voice":false})
	for press in (expression if expression != 0 else 3):
		await _h.key(KEY_RIGHT)
	await _h.key(KEY_F4)
	_m._actor.tick(0.0)
	if manual:
		await _h.key(KEY_B)
	var peak := 0.0
	for k in 27:
		if k > 0:
			_m._process(1.0 / 60.0)
		var s: Dictionary = _m.probe_state().actor_state
		_check(not s.auto and not s.paused and not s.voice and s.expression == expression and s.expression_mix > 0.9999 and int(s.pose_mix) == pose, prefix + " control")
		_check(absf(s.t - cue - k / 60.0) < 1.0e-6, prefix + " time")
		var blink := float(_m._actor._rig._face._paint.get_shader_parameter(&"blink"))
		peak = maxf(peak, blink)
		_check(absf(blink - s.blink) < 1.0e-5 and (k not in [0,26] or blink < 0.003), prefix + " shader")
		await _record(BOX[18], prefix, k, {"scene":"room","pose":pose,"expression":expression,
			"mode":mode,"t":s.t,"blink":s.blink,"lids":[blink,blink]})
	_check(peak > 0.995, prefix + " peak")
	_index.flush()

func run(host) -> Dictionary:
	_h = host
	_m = host.main
	_index = FileAccess.open(host.out.path_join("stageblink.jsonl"), FileAccess.WRITE)
	if _index == null:
		return {"ok":false,"failures":["index"]}
	var original_process: bool = _m.is_processing()
	_m.set_process(false)
	_m.title = false
	_m.panel = false
	_m.paused = false
	_m.wire = false
	for idx in 15:
		_m.scene_index = idx
		_m.motion.reset()
		_m.motion.clock = 0.0
		_m.original = false
		_m.probe_pose({})
		await _h._frames(3)
		for who in (4 if idx == 14 else 1):
			await _title(idx,who,"art",0.0,1)
			var cue: float = GROUP[who] if idx == 14 else (9.58 if idx == 10 else 0.8)
			var duration := 17 if idx == 1 else 27
			await _title(idx,who,"auto",cue,duration)
			await _title(idx,who,"B",6.7 if idx == 14 else 2.0,duration)
			if idx == 0 or idx == 7:
				await _title(idx,who,"joy",4.63,73)
			if idx == 10:
				await _title(idx,who,"wake",0.77,57)
	for pose in 2:
		for face in 3:
			await _classroom(pose,face,false)
			await _classroom(pose,face,true)
	for i in 4:
		var path: String = _m._actor._rig._face.SOURCES[i]
		var im: Image = (load(path) as Texture2D).get_image()
		if im.is_compressed():
			_check(im.decompress() == OK, path)
		var area := Rect2i(300,144,280,216) if i < 2 else Rect2i(Vector2i.ZERO,im.get_size())
		_save(im, area, "room-art", i, {"scene":"room","mode":"art","source":path})
	_index.close()
	_m.title = true
	_m.original = false
	_m.scene_index = 0
	_m.motion.reset()
	_m.motion.clock = 0.0
	_m.probe_pose({})
	_m.set_process(original_process)
	_check(_count == 1501, "rows " + str(_count))
	return {"ok":_errors.is_empty(), "failures":_errors, "counts":_counts, "total":_count,
		"sha256":FileAccess.get_sha256(host.out.path_join("stageblink.jsonl"))}
