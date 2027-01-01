extends RefCounted
## Original OTA background camera records on each logical page's +150 slot.

const VIEW := Vector2(800, 600)
const STEP := 25

var _waiting := false
var _can_interrupt := false
var _interrupted := false


func start(stage, pc: int, values: Array, fast: bool) -> Dictionary:
	if values.size() != 7 or not values[0] is String or not values[1] is int or int(values[1]) <= 0 \
			or values.slice(2, 5) != [null, null, null] or values[5] not in [null, 0, 1] or values[6] != null:
		return stage._fail(pc, "ota_original_camera_recipe_unbound")
	var index: int = stage._page(values[5])
	var background: TextureRect = stage._backgrounds[index]
	var page: Dictionary = stage._pages[index]
	if background.texture == null:
		return stage._fail(pc, "ota_original_camera_background_unbound")
	var points := trajectory(values[0], page.camera, background.size)
	if points.is_empty():
		return stage._fail(pc, "ota_original_camera_direction_unbound")
	var duration_ms: int = values[1]
	page.erase("pan")
	if fast:
		_place(stage, index, points.back())
		return stage._ok(pc, "applied").merged({"page": index, "camera": points.back()})
	page["pan"] = {"points": points, "segment_ms": duration_ms, "elapsed_ms": 0.0, "started": false}
	return stage._ok(pc, "registered").merged({"page": index, "duration_ms": (points.size() - 1) * duration_ms})


func place(stage, pc: int, values: Array) -> Dictionary:
	if values.size() != 2 or not values[0] is String or values[1] not in [null, 0, 1]:
		return stage._fail(pc, "ota_original_viewport_anchor_unbound")
	var index: int = stage._page(values[1])
	var background: TextureRect = stage._backgrounds[index]
	if background.texture == null:
		return stage._fail(pc, "ota_original_camera_background_unbound")
	var points := trajectory(values[0], stage._pages[index].camera, background.size)
	if points.size() != 2:
		return stage._fail(pc, "ota_original_viewport_anchor_unbound")
	stage._pages[index].erase("pan")
	_place(stage, index, points[1])
	return stage._ok(pc, "applied").merged({"page": index, "camera": points[1]})


func wait(stage, pc: int, values: Array, fast: bool) -> Dictionary:
	if values.size() != 2 or values[0] not in [null, 0, 1] or values[1] not in [null, 0, 1]:
		return stage._fail(pc, "ota_original_camera_wait_unbound")
	var index: int = stage._page(values[0])
	if not stage._pages[index].has("pan"):
		return stage._ok(pc, "complete").merged({"page": index, "waited": false})
	var serial: int = stage._serial
	_waiting = true
	_can_interrupt = values[1] == 1
	_interrupted = false
	var skip := _can_interrupt and fast
	var stopped := false
	while serial == stage._serial and stage._pages[index].has("pan"):
		await stage._stage.get_tree().process_frame
		if serial == stage._serial and not stage._paused and (skip or _interrupted) and stage._pages[index].has("pan"):
			if not stage._trail.interrupt(stage, index) and not stage._numeric.detach(stage, index):
				stage._pages[index].erase("pan")
			stopped = true
			break
	if serial != stage._serial:
		return stage._fail(pc, "superseded")
	clear()
	return stage._ok(pc, "complete").merged({"page": index, "waited": true, "interrupted": stopped})


func stop(stage, pc: int, values: Array) -> Dictionary:
	if values.size() != 1 or values[0] not in [null, 0, 1]:
		return stage._fail(pc, "ota_original_camera_stop_unbound")
	var index: int = stage._page(values[0])
	var removed: bool = stage._trail.interrupt(stage, index) or stage._numeric.detach(stage, index) \
		or stage._pages[index].erase("pan")
	return stage._ok(pc, "applied").merged({"page": index, "interrupted": removed})


func tick(stage, delta: float) -> void:
	for index in 2:
		var page: Dictionary = stage._pages[index]
		var pan: Dictionary = page.get("pan", {})
		if pan.is_empty() or pan.get("mode", "camera") != "camera":
			continue
		if not pan.has("points"):
			_tick_legacy(stage, index, pan, delta)
			continue
		if not pan.started:
			pan.started = true
			continue
		var points: Array = pan.points
		var duration_ms: int = pan.segment_ms
		pan.elapsed_ms = minf(pan.elapsed_ms + delta * 1000.0, duration_ms * (points.size() - 1))
		var elapsed := floori(pan.elapsed_ms)
		_place(stage, index, at(points, duration_ms, elapsed))
		if elapsed >= duration_ms * (points.size() - 1):
			page.erase("pan")


func _tick_legacy(stage, index: int, pan: Dictionary, delta: float) -> void:
	pan.elapsed = minf(pan.elapsed + delta, pan.duration)
	var start: Vector2 = pan.from
	_place(stage, index, start.lerp(pan.to, pan.elapsed / pan.duration).floor())
	if pan.elapsed >= pan.duration:
		stage._pages[index].erase("pan")


func request_input(event: InputEvent) -> bool:
	if not _waiting or not _can_interrupt or _interrupted or event.is_canceled() or event.is_echo() or not event.is_pressed():
		return false
	var key := event as InputEventKey
	var mouse := event as InputEventMouseButton
	var confirm := (key != null and key.keycode in [KEY_ENTER, KEY_KP_ENTER]) \
		or (mouse != null and mouse.button_index == MOUSE_BUTTON_LEFT)
	if confirm:
		_interrupted = true
	return confirm


func clear_input() -> void:
	_interrupted = false


func clear() -> void:
	_waiting = false
	_can_interrupt = false
	clear_input()


static func trajectory(control: String, origin: Vector2, dimensions: Vector2) -> Array[Vector2]:
	var points: Array[Vector2] = [origin]
	var current := origin
	var far := (dimensions - VIEW).max(Vector2.ZERO)
	var parts := control.split(" ", false)
	if parts.is_empty() or parts.size() > 2:
		return []
	for part: String in parts:
		match part:
			"l": current.x = 0
			"r": current.x = far.x
			"u": current.y = 0
			"d": current.y = far.y
			"c": current = (far * 0.5).floor()
			_:
				if part.length() < 2 or part[0] not in ["<", ">", "+", "-"] \
						or not part.substr(1).is_valid_int() or int(part.substr(1)) <= 0:
					return []
				var step := STEP * int(part.substr(1))
				match part[0]:
					"<": current.x -= step
					">": current.x += step
					"+": current.y += step
					"-": current.y -= step
		points.append(current)
	return points


static func at(points: Array, duration_ms: int, elapsed_ms: int) -> Vector2:
	if elapsed_ms >= duration_ms * (points.size() - 1):
		return points.back()
	var part := floori(float(elapsed_ms) / duration_ms)
	var residue := elapsed_ms - part * duration_ms
	var position: Vector2 = (points[part] * (duration_ms - residue) + points[part + 1] * residue) / duration_ms
	return Vector2(int(position.x), int(position.y))


static func _place(stage, index: int, camera: Vector2) -> void:
	stage._pages[index].camera = camera
	stage._backgrounds[index].position = -camera
