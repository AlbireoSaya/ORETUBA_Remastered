extends Control
## Transparent 1440 x 1080 stage. Only tick() advances a requested pose.
## No engine timer, input hook or shared animation state survives an exit.

const Slot := preload("res://motion/actors/slot.gd")
const Forecast := preload("res://motion/actors/forecast.gd")
const INDEX := "res://motion/portraits/index.json"
const CENTER := Vector2(720, 1081)

var _loaded := false
var _profiles := {}
var _slots := {}
var _forecast: Forecast


func _init() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	clip_contents = true
	size = Vector2(1440, 1080)


func _load_profiles() -> void:
	_loaded = true
	if not FileAccess.file_exists(INDEX):
		return
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(INDEX))
	if not data is Dictionary or not data.get("portraits") is Array:
		return
	for item: Dictionary in data.portraits:
		_profiles[item.id] = item


func select(row: Dictionary, immediate := false) -> void:
	select_slot(0, row, CENTER, immediate)


func select_slot(slot: int, row: Dictionary, anchor: Vector2, immediate := false) -> void:
	if not _loaded:
		_load_profiles()
	if not _slots.has(slot):
		var actor := Slot.new()
		actor.name = "Actor%d" % slot
		actor.phase = fposmod(slot * 1.717, 39.40)
		_slots[slot] = actor
		add_child(actor)
	var current: Slot = _slots[slot]
	current.position += anchor - current.anchor
	current.anchor = anchor
	var data: Dictionary = _profiles.get(row.get("id", ""), row)
	var prepared := {}
	if slot == 0 and _forecast:
		if not immediate:
			prepared = _forecast.take(row, data.get("body", {}))
		_drop_forecast()
	current.request(row, data, immediate, prepared)


func prepare_pose(row: Dictionary) -> bool:
	_drop_forecast()
	var id := str(row.get("id", ""))
	if not is_inside_tree() or not _profiles.has(id) or not row.get("eligible", false) or not row.has("file"):
		return true
	var current := snapshot()
	if not current.ready or current.pose_pending or current.id == id:
		return true
	var source: Dictionary = _profiles.get(current.id, {})
	var data: Dictionary = _profiles[id]
	var who := str(source.get("character_id", ""))
	if who.is_empty() or who != str(data.get("character_id", "")) or who != str(row.get("character_id", "")) \
			or not data.get("eligible", false) or data.get("quality") == "static":
		return true
	var body: Dictionary = data.get("body", {})
	var bind_body: bool = id not in Slot.BACK and id not in Slot.CHIN and body != source.get("body")
	var job := Forecast.new()
	if not job.start(get_tree(), row, body, bind_body):
		return false
	_forecast = job
	return true


func _drop_forecast() -> void:
	if _forecast:
		_forecast.cancel()
		_forecast = null


func _exit_tree() -> void:
	_drop_forecast()


func clear_slot(slot: int) -> void:
	if slot == 0:
		_drop_forecast()
	if _slots.has(slot):
		var actor: Slot = _slots[slot]
		_slots.erase(slot)
		actor.hide()
		actor.queue_free()


func tick(delta: float, state: Dictionary) -> void:
	var overrides: Dictionary = state.get("slots", {})
	for slot: int in _slots:
		var params := state
		if slot != 0 or overrides.has(slot):
			params = state.duplicate()
			if slot != 0:
				params.mouth = 0.0
				params.speech = 0.0
				params.blink = false
			params.merge(overrides.get(slot, {}), true)
		_slots[slot].advance(maxf(0.0, delta), params)


func snapshot(slot := 0) -> Dictionary:
	var result: Dictionary = _slots[slot].snapshot() if _slots.has(slot) else {
		"ready": false, "mode": "static", "id": "", "target": "", "pose_pending": false,
	}
	result.slot_count = _slots.size()
	return result


func stage_at(src: Vector2, slot := 0) -> Vector2:
	return _slots[slot].stage_at(src) if _slots.has(slot) else Vector2.ZERO
