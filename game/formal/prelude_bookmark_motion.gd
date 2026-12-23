extends RefCounted

const Task := preload("res://prelude_motion_task.gd")
const Model := preload("res://prelude_motion_model.gd")
const BACKGROUND := {
	"pan": ["from_origin", "to_origin"], "swing": ["from_origin"],
	"legacy_zoom": ["from_scale", "to_scale", "from_center", "to_center", "from_angle", "to_angle"],
	"native_rotation": ["from_scale", "to_scale", "from_offset", "to_offset", "from_angle", "to_angle"],
	"rotation_native": ["from", "to"],
}


static func capture(stage) -> Dictionary:
	var actor := {}
	for key: String in stage.motions:
		var work: Dictionary = stage.motions[key]
		if not work.task is Task:
			return {}
		actor[key] = {"index": work.index, "slot": work.slot, "task": work.task.snapshot()}
	return {"actor": actor, "background": stage.background_tasks.duplicate(true), "zoom": stage.actor_zooms.duplicate(true)}


static func has_tasks(saved: Dictionary) -> bool:
	return not saved.actor.is_empty() or not saved.background.is_empty() or not saved.zoom.is_empty()


static func prepare(saved: Variant, stage, pages: Array, clock: float) -> Dictionary:
	var output := {"actor": {}, "background": {}, "zoom": {}}
	if saved is Dictionary and saved.is_empty():
		return output
	if not saved is Dictionary or saved.size() != 3 or not _table(saved.get("actor"), 32) \
			or not _table(saved.get("background"), 2) or not _table(saved.get("zoom"), 32):
		return {}
	for key: Variant in saved.actor:
		var item: Variant = saved.actor[key]
		if not _actor_key(item, key, pages, stage) or not item.get("task") is Dictionary:
			return {}
		var wire: Dictionary = item.task
		if not _task_valid(wire, stage.rows, item.slot, clock):
			return {}
		var task := Task.new({}, {}, {})
		if not task.restore_snapshot(wire):
			return {}
		output.actor[key] = {"index": item.index, "slot": item.slot, "task": task}
	for index: Variant in saved.background:
		var work: Variant = saved.background[index]
		if not index is int or not index in [0, 1] or pages[index].background.has("solid") \
				or not _interval(work, clock) or not _background(work):
			return {}
		output.background[index] = work.duplicate(true)
	for key: Variant in saved.zoom:
		var item: Variant = saved.zoom[key]
		if not _actor_key(item, key, pages, stage) or not _interval(item, clock) \
				or not _number(item.get("scale")) or item.scale <= 0.0:
			return {}
		output.zoom[key] = item.duplicate(true)
	return output


static func _table(value: Variant, cap: int) -> bool:
	return value is Dictionary and value.size() <= cap


static func _number(value: Variant) -> bool:
	return (value is int or value is float) and is_finite(float(value))


static func _point(value: Variant) -> bool:
	return value is Vector2 and value.is_finite()


static func valid_rotation(value: Variant) -> bool:
	return value is Dictionary and _number(value.get("scale")) and value.scale > 0.0 \
		and _number(value.get("angle_degrees")) and _point(value.get("offset"))


static func _background(work: Dictionary) -> bool:
	var kind: String = work.get("kind", "legacy_zoom")
	if not BACKGROUND.has(kind):
		return false
	for key: String in BACKGROUND[kind]:
		var value: Variant = work.get(key)
		if key in ["from", "to"]:
			if not valid_rotation(value):
				return false
		elif key.ends_with("origin") or key.ends_with("center") or key.ends_with("offset"):
			if not _point(value):
				return false
		elif not _number(value):
			return false
	return (not work.has("ease") or work.ease in [0, 1]) and (not work.has("linear") or work.linear is bool)


static func _interval(value: Variant, clock: float) -> bool:
	return value is Dictionary and _number(value.get("start")) and value.start >= 0.0 and value.start <= clock \
		and _number(value.get("duration_ms")) and value.duration_ms > 0.0


static func _actor_key(value: Variant, key: Variant, pages: Array, stage) -> bool:
	return (value is Dictionary and key is String and value.get("index") is int and value.index in [0, 1]
		and value.get("slot") is int and key == stage._motion_key(value.index, value.slot)
		and (pages[value.index].actors.has(value.slot) or pages[value.index].actors.has(str(value.slot))))


static func _int_pair(value: Variant) -> bool:
	return value is Array and value.size() == 2 and value[0] is int and value[1] is int


static func _task_valid(wire: Dictionary, rows: Dictionary, slot: int, clock: float) -> bool:
	if wire.get("schema") != "ot-motion-task-model/1" or not wire.get("geometry") is Dictionary \
			or not _int_pair(wire.geometry.get("origin")) or not _int_pair(wire.geometry.get("size")) \
			or wire.geometry.get("screen") != [800, 600] or not _int_pair(wire.get("segment_origin")) \
			or not wire.get("table") is Array or not wire.table.is_empty() or not wire.get("active") is bool \
			or not wire.get("started") is bool or not wire.get("index") is int \
			or not wire.get("start_ms") is int or wire.start_ms < 0 or wire.start_ms > clock \
			or (wire.get("last_tick") != null and (not wire.last_tick is int or wire.last_tick > clock)) \
			or not wire.get("segment_alpha") is int or not wire.segment_alpha in range(256) \
			or not wire.get("approximation_reasons") is Array or not wire.get("sample_fidelity") is String \
			or not wire.get("pending_reason") is String or not wire.get("forced_pending_retire") is bool \
			or not wire.get("last_numeric_complete") is bool:
		return false
	for key in ["initial", "state"]:
		var state: Variant = wire.get(key)
		if not state is Dictionary or not _int_pair(state.get("position")) or not state.get("alpha") is int \
				or not state.alpha in range(256):
			return false
	for row: Dictionary in rows.values():
		if row.get("method") != "actor_motion" or row.get("args", {}).get("slot") != slot:
			continue
		var plan := Model.compile_motion(row.args.motion, int(row.args.duration_ms))
		if plan.get("ok") == true and plan == wire.get("plan"):
			return true
	return false
