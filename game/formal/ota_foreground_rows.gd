extends RefCounted
## The five foreground rows on each of the two OTA story pages.

const Compiled := preload("res://formal/ota_compiled_program.gd")
const ROWS := 5
const RANK_FIRST := 20000
const RANK_STEP := 100
const RANK_LAST := 20400
const ANCHOR_X := {0: 400, 1: 200, 2: 600}
const BASE_X := 400
const BASE_Y := 600
const CANVAS_WIDTH := 800
const CANVAS_HEIGHT := 600
const MOTION_X := {"c": 400, "l": 200, "r": 600, "l<2": 150, "r>2": 650, "r>6": 750, "r>20": 1100}
const MOTION_FORMS := ["c", "!l", "F c_", "l<2_", "r>2", "_", "_ _ _", "r", "l"]
const IMMEDIATE_FORMS := ["r>20", "B r>6", "l<2", "r>2"]
const MAX_ACTOR_SEGMENT_MS := 60000
const ACTOR_X_MODIFIERS := {"$": Vector2i(50, 25), "[": Vector2i(50, 50), "]": Vector2i(50, 0)}
const ACTOR_Y_MODIFIERS := {"_": Vector2i(50, 0), "%": Vector2i(50, 25), "^": Vector2i(50, 50)}
const ORIGINAL_ACTOR_ANCHOR := {"c": 400, "l": 200, "r": 600}
static var _opening_point_pattern := RegEx.create_from_string("^(c|l|r|d|i?![lrcd]?)?((?:[<>+-][0-9]{0,3})*)$")
static var _opening_offset_pattern := RegEx.create_from_string("([<>+-])([0-9]{0,3})")
static var _opening_time_pattern := RegEx.create_from_string("^(0|[1-9][0-9]{0,4})(.*)$")
static var _opening_alpha_pattern := RegEx.create_from_string("^O([0-9]{1,3})(.*)$")
static var _opening_alpha_suffix := RegEx.create_from_string("^(.*)O([0-9]{1,3})$")
static var _opening_zoom_pattern := RegEx.create_from_string("Z([0-9]+(?:\\.[0-9]+)?)")
static var _opening_rotation_pattern := RegEx.create_from_string("R([+-]?[0-9]+(?:\\.[0-9]+)?)")
static var _bitmap_generation := 0


static func requires_display_settle(pages: Array, front: int, opcode: int, values: Array) -> bool:
	if opcode in [78, 79, 80, 81, 82, 90, 102]:
		return true
	if opcode != 73 or values.size() != 5:
		return false
	var page := _physical_page(front, values[3])
	var row: Dictionary = pages[page].rows.get(str(_number(values[0], -1)), {})
	# A clean same-name -1 reload has no effect on the pending display.
	var name := str(values[1]).to_upper() if values[1] is String else ""
	var placement := _number(values[2], -1)
	return placement >= 0 or not _live(row) or row.get("name") != name or row.get("dirty", false)


static func apply(pages: Array, front: int, pc: int, opcode: int, values: Array,
		location: Dictionary, args: Dictionary, catalog) -> Dictionary:
	var scene: Variant = location.get("scene")
	var compiled := Compiled.owns(location)
	var admitted: bool = Compiled.admits_site(location, "ota.chapter_visual", pc) if compiled \
		else (scene in ["11_1b", "11_2a"] or (scene == "11_1a" and opcode == 80))
	if location.get("source") != "OTA" or not admitted:
		return _fail(pc, "foreground_outside_bound_scene")
	match opcode:
		73, 102:
			return _material(pages, front, pc, opcode, values, location, args, catalog)
		78, 79:
			if values.size() != 3 or _number(values[1], -1) not in [0, 1] or values[2] != null:
				return _fail(pc, "foreground_rank_arguments")
			var target := _physical_page(front, values[1])
			return _reorder(pages[target].rows, target, pc, _number(values[0], -1),
				RANK_FIRST if opcode == 78 else RANK_LAST)
		80:
			if values.size() != 2 or _number(values[0], -1) not in [0, 1] or values[1] != -1:
				return _fail(pc, "foreground_clear_group_unbound")
			var target := _physical_page(front, values[0])
			_clear_rows(pages[target].rows)
			return _ok(pc, [target], "cleared")
		81, 82:
			if not compiled and scene == "11_2a" and pc == 9143 and opcode == 81:
				return _sway_11_2a(pages[front].rows, pc, values, args)
			if compiled and opcode == 81:
				var motion := _opening_actor_plan(values)
				if not motion.is_empty():
					var page := _physical_page(front, motion.page)
					return _opening_actor_motion(pages[page].rows, page, pc, motion, args)
			if compiled and opcode == 82:
				var immediate := _opening_actor_instant(pages, front, pc, values)
				if not immediate.is_empty():
					return immediate
			return _control(pages, front, pc, opcode, values, args)
		85:
			if values.size() != 4 or values[1] != null or values[2] != null \
					or _number(values[0], 0) not in range(ROWS) or _number(values[3], -1) not in [0, 1]:
				return _fail(pc, "foreground_wait_arguments")
			var slot := _number(values[0], 0)
			var rows: Dictionary = pages[front].rows
			var row: Dictionary = rows.get(str(slot), {})
			# Original 436e63 clears a retained looping row before attempting any wait.
			if row.get("job", {}).get("repeat", false) and cancel_at_end(rows, slot, row):
				return _ok(pc, [front], "complete")
			return _ok(pc, [], "waiting" if busy(pages, front, values[0]) else "complete")
		90:
			if not values.is_empty():
				return _fail(pc, "foreground_copy_arguments")
			_copy_front(pages, front)
			var copied := _ok(pc, [front, 1 - front], "copied")
			copied["copy_background"] = {"from": front, "to": 1 - front}
			return copied
	return _fail(pc, "foreground_opcode_unbound")


static func _sway_11_2a(rows: Dictionary, pc: int, values: Array, args: Dictionary) -> Dictionary:
	if values != [0, "$", 100, null, null, null]:
		return _fail(pc, "foreground_11_2a_sway_arguments")
	var row: Dictionary = rows.get("0", {})
	if not _live(row):
		return _ok(pc, [], "empty_row")
	if not row.get("rect") is Array:
		return _fail(pc, "foreground_saved_geometry_unbound")
	row.erase("job")
	if not args.get("foreground_motion_enabled", true):
		return _ok(pc, [], "motion_off")
	row["job"] = {"from": row.rect.duplicate(), "to": row.rect.duplicate(),
		"segment_ms": 100, "segments": 1, "bounce": false, "sway_x": 25.0,
		"elapsed_ms": 0.0, "primed": false, "rank_at_end": 0}
	return _ok(pc, [], "registered")


static func _opening_actor_plan(values: Array) -> Dictionary:
	if values.size() != 6 or _number(values[3], 0) not in [0, 1] or _number(values[4], 0) != 0 \
			or _number(values[5], 0) not in [0, 1] \
			or not values[1] is String or _number(values[0], -1) not in range(ROWS):
		return {}
	var loop := _number(values[5], 0) == 1
	if loop and values[1].length() >= 48:
		return {}
	var tokens: PackedStringArray = values[1].split(" ", false)
	if tokens.is_empty():
		return {}
	var rank := 0
	var duration := _number(values[2], 500)
	var event_rank := 0
	var points: Array[Dictionary] = []
	for original in tokens:
		var token := original
		var timing := _opening_time_pattern.search(token)
		if timing != null:
			duration = timing.get_string(1).to_int()
			token = timing.get_string(2)
			if token.is_empty():
				continue
		if token.begins_with("F") or token.begins_with("B"):
			event_rank = RANK_FIRST if token.begins_with("F") else RANK_LAST
			token = token.substr(1)
			if points.is_empty():
				rank = event_rank
				event_rank = 0
			if token.is_empty():
				continue
		if duration < 0 or duration > MAX_ACTOR_SEGMENT_MS:
			return {}
		var authored := _opening_actor_point(token)
		if authored.is_empty():
			return {}
		authored.merge({"duration": maxi(1, duration), "rank": event_rank})
		points.append(authored)
		event_rank = 0
	if points.is_empty() and (rank == 0 or loop):
		return {}
	return {"slot": int(values[0]), "page": _number(values[3], 0), "rank": rank, "points": points,
		"repeat": loop, "final_rank": event_rank}


static func _opening_actor_point(token: String) -> Dictionary:
	if token.is_empty():
		return {}
	var alpha := -1
	var fade := _opening_alpha_pattern.search(token)
	if fade != null:
		alpha = fade.get_string(1).to_int()
		token = fade.get_string(2)
	else:
		fade = _opening_alpha_suffix.search(token)
		if fade != null:
			alpha = fade.get_string(2).to_int()
			token = fade.get_string(1)
	if alpha > 255:
		return {}
	var zoom: Variant = null
	var turns: Variant = null
	var zoom_word := _opening_zoom_pattern.search(token)
	if zoom_word != null:
		zoom = zoom_word.get_string(1).to_float()
		token = token.substr(0, zoom_word.get_start()) + token.substr(zoom_word.get_end())
	var rotation_word := _opening_rotation_pattern.search(token)
	if rotation_word != null:
		turns = rotation_word.get_string(1).to_float()
		token = token.substr(0, rotation_word.get_start()) + token.substr(rotation_word.get_end())
	var horizontal := Vector2i.ZERO
	var vertical := Vector2i.ZERO
	for marker: String in ACTOR_X_MODIFIERS:
		horizontal += ACTOR_X_MODIFIERS[marker] * token.count(marker)
		token = token.replace(marker, "")
	for marker: String in ACTOR_Y_MODIFIERS:
		vertical += ACTOR_Y_MODIFIERS[marker] * token.count(marker)
		token = token.replace(marker, "")
	var point := _opening_point_pattern.search("" if token == "<>" else token)
	if point == null:
		return {}
	var offset := Vector2i.ZERO
	for component in _opening_offset_pattern.search_all(point.get_string(2)):
		var scale := 25 if component.get_string(2).is_empty() else component.get_string(2).to_int() * 25
		match component.get_string(1):
			"<": offset.x -= scale
			">": offset.x += scale
			"-": offset.y -= scale
			"+": offset.y += scale
	return {"placement": point.get_string(1), "offset": offset, "horizontal": horizontal,
		"vertical": vertical, "alpha": alpha, "zoom": zoom, "turns": turns}


static func _opening_actor_instant(pages: Array, front: int, pc: int, values: Array) -> Dictionary:
	if values.size() != 4 or not values[1] is String or values[3] != null \
			or _number(values[2], -1) not in [0, 1] or _number(values[0], -1) not in range(ROWS):
		return {}
	var tokens: PackedStringArray = values[1].split(" ", false)
	if tokens.is_empty():
		return {}
	var rank := 0
	if tokens[0].begins_with("F") or tokens[0].begins_with("B"):
		rank = RANK_FIRST if tokens[0].begins_with("F") else RANK_LAST
		tokens[0] = tokens[0].substr(1)
		if tokens[0].is_empty():
			tokens.remove_at(0)
	if tokens.size() == 2 and (tokens[1].begins_with("+") or tokens[1].begins_with("-")):
		tokens = PackedStringArray([tokens[0] + tokens[1]])
	if tokens.size() > 1 or (tokens.is_empty() and rank == 0):
		return {}
	var point := {} if tokens.is_empty() else _opening_actor_point(tokens[0])
	if not tokens.is_empty() and point.is_empty():
		return {}
	var page := _physical_page(front, values[2])
	var rows: Dictionary = pages[page].rows
	var slot := int(values[0])
	var row: Dictionary = rows.get(str(slot), {})
	if not _live(row):
		return _ok(pc, [], "empty_row")
	if not row.get("origin") is Array or not row.get("dimensions") is Array:
		return _fail(pc, "foreground_saved_geometry_unbound")
	row.erase("job")
	row["dirty"] = false
	if rank != 0:
		_set_rank(rows, slot, rank)
	if not point.is_empty():
		_place(row, _opening_destination(row, _anchor(row), point))
		if point.alpha >= 0:
			row["opacity"] = float(point.alpha) / 255.0
		if point.zoom != null or point.turns != null:
			var current: Dictionary = row.get("actor_transform", {})
			_store_transform(row, point.zoom if point.zoom != null else current.get("zoom", 1.0),
				point.turns if point.turns != null else float(current.get("rotation_steps", 0)) / 512.0)
	return _ok(pc, [page], "applied")


static func _opening_actor_motion(rows: Dictionary, page: int, pc: int, motion: Dictionary, args: Dictionary) -> Dictionary:
	var slot: int = motion.slot
	var row: Dictionary = rows.get(str(slot), {})
	if not _live(row):
		return _ok(pc, [], "empty_row")
	if not row.get("origin") is Array or not row.get("dimensions") is Array or not row.get("rect") is Array:
		return _fail(pc, "foreground_saved_geometry_unbound")
	row.erase("job")
	row["dirty"] = motion.repeat
	var instant: bool = not args.get("foreground_motion_enabled", true) \
		or (args.get("initial_fast", false) and not motion.repeat)
	var rank: int = motion.rank
	if rank != 0 and not instant:
		_set_rank(rows, slot, rank)
	# Centered points use the bitmap's native origin. A relative point keeps
	# the current vertical anchor and offsets the current horizontal anchor.
	var anchor := _anchor(row)
	var waypoints: Array[Array] = []
	var excursions: Array[int] = []
	var vertical_leads: Array[int] = []
	var sways: Array[Array] = []
	var duration := 0
	var spans: Array[int] = []
	var rank_events: Array[Array] = []
	var initial_alpha := roundi(float(row.get("opacity", 1.0)) * 255.0)
	var alpha_points: Array[int] = [initial_alpha]
	var alpha := initial_alpha
	var fades := false
	var transform: Dictionary = row.get("actor_transform", {})
	var zoom: float = transform.get("zoom", 1.0)
	var turns := float(transform.get("rotation_steps", 0)) / 512.0
	var transforms: Array[Array] = [[zoom, turns]]
	var transformed := false
	for point: Dictionary in motion.points:
		anchor = _opening_destination(row, anchor, point)
		waypoints.append(_rectangle(row, anchor))
		excursions.append(point.vertical.x)
		vertical_leads.append(point.vertical.y)
		sways.append([point.horizontal.x, point.horizontal.y])
		if point.rank != 0:
			rank_events.append([duration, point.rank])
		if point.get("alpha", -1) >= 0:
			alpha = int(point.alpha)
			fades = true
		alpha_points.append(alpha)
		if point.zoom != null:
			zoom = float(point.zoom)
			transformed = true
		if point.turns != null:
			turns = float(point.turns)
			transformed = true
		transforms.append([zoom, turns])
		spans.append(point.duration)
		duration += int(point.duration)
	if motion.final_rank != 0:
		rank_events.append([duration, motion.final_rank])
	if instant:
		if not rank_events.is_empty():
			rank = int(rank_events.back()[1])
		if rank != 0:
			_set_rank(rows, slot, rank)
		_place(row, anchor)
		if fades:
			row["opacity"] = float(alpha) / 255.0
		if transformed:
			_store_transform(row, zoom, turns)
		return _ok(pc, [page], "applied_immediately")
	var last: Array = row.rect.duplicate() if waypoints.is_empty() else waypoints.back()
	row["job"] = {"from": row.rect.duplicate(), "to": last, "waypoints": waypoints,
		"vertical_excursions": excursions, "vertical_leads": vertical_leads, "horizontal_excursions": sways,
		"segment_ms": 0 if spans.is_empty() else spans[0], "segments": waypoints.size(),
		"spans": spans, "total_ms": duration, "rank_events": rank_events,
		"elapsed_ms": 0.0, "primed": false, "rank_at_end": 0, "repeat": motion.repeat}
	if motion.repeat and (rank != 0 or not rank_events.is_empty()):
		row.job["cycle_rank"] = rank
		row.job["cycle_rank_events"] = rank_events.duplicate(true)
	if fades:
		row.job["alpha_points"] = alpha_points
	if transformed:
		row.job["transform_points"] = transforms
	return _ok(pc, [page] if rank != 0 else [], "registered")


static func _opening_destination(row: Dictionary, anchor: Vector2i, point: Dictionary) -> Vector2i:
	var placement: String = point.placement
	if placement.begins_with("i!"):
		placement = placement.substr(1)
	if ORIGINAL_ACTOR_ANCHOR.has(placement):
		anchor = Vector2i(ORIGINAL_ACTOR_ANCHOR[placement], BASE_Y)
	elif placement == "!r":
		anchor = Vector2i(BASE_X + CANVAS_WIDTH - int(row.origin[0]), BASE_Y)
	elif placement == "!l":
		anchor = Vector2i(BASE_X - int(row.origin[0]) - int(row.dimensions[0]), BASE_Y)
	elif placement == "!c":
		anchor = Vector2i(BASE_X, BASE_Y + CANVAS_HEIGHT - int(row.origin[1]))
	elif placement == "!d" or placement == "!":
		anchor.y = BASE_Y + CANVAS_HEIGHT - int(row.origin[1])
	elif placement == "d":
		anchor.y = BASE_Y + CANVAS_HEIGHT - int(row.dimensions[1]) - int(row.origin[1])
	return anchor + point.offset


static func _material(pages: Array, front: int, pc: int, opcode: int, values: Array,
		location: Dictionary, args: Dictionary, catalog) -> Dictionary:
	if values.size() != 5 or values[4] != null:
		return _fail(pc, "foreground_material_arguments")
	var slot := _number(values[0], -1)
	var placement := _number(values[2], -1)
	if opcode == 102 and placement > 2:
		# The original centre and left are explicit cases. Its remaining nonnegative values use the right seat.
		placement = 2
	if slot not in range(ROWS) or placement not in [-1, 0, 1, 2]:
		return _fail(pc, "foreground_material_index")
	if opcode == 73 and _number(values[3], -1) not in [0, 1]:
		return _fail(pc, "foreground_material_page")
	var target := 1 - front if opcode == 102 else _physical_page(front, values[3])
	var name := str(values[1]).to_upper() if values[1] is String else ""
	var art := {}
	if not name.is_empty():
		art = _image(location, args, "portrait_image" if opcode == 102 else "foreground_image", name, catalog)
		if art.is_empty():
			return _fail(pc, "foreground_original_geometry_or_media_missing")

	if opcode == 102:
		_copy_front(pages, front)
	var rows: Dictionary = pages[target].rows
	var row := _row(rows, slot)
	if name.is_empty():
		_clear_row(rows, slot)
	elif row.get("name") != name or row.get("dirty", false) or not _live(row):
		# The original bitmap loader inserts a reloaded row in front of its own page and group.
		_set_rank(rows, slot, RANK_FIRST)
		# Reload owns a new bitmap, but takes its anchor from this logical row.
		row.erase("job")
		row.erase("actor_tone")
		row.erase("actor_blur_radius")
		row.erase("actor_transform")
		row.merge(art, true)
		_bitmap_generation += 1
		row["bitmap_identity"] = "%s:%d:%d" % [location.scene, pc, _bitmap_generation]
		row["name"] = name
		row["opacity"] = 1.0
		row["dirty"] = false
		_place(row, _anchor(row))
	if not name.is_empty() and placement >= 0:
		row.erase("job")
		_place(row, Vector2i(ANCHOR_X[placement], BASE_Y))
	var result := _ok(pc, [target], "cleared" if name.is_empty() else "prepared")
	if opcode == 102:
		var supplied := _number(values[3], 0)
		result["display_ms"] = (300 if supplied == 0 else supplied) if args.get("foreground_cross_enabled", true) else 0
		result["copy_background"] = {"from": front, "to": target}
		result["dirty_pages"] = [front, target]
		result["status"] = "display_ready"
	return result


static func _control(pages: Array, front: int, pc: int, opcode: int, values: Array, args: Dictionary) -> Dictionary:
	var expected_len := 6 if opcode == 81 else 4
	if values.size() != expected_len or not values[1] is String:
		return _fail(pc, "foreground_control_arguments")
	var slot := _number(values[0], -1)
	var form: String = values[1]
	if slot not in range(ROWS):
		return _fail(pc, "foreground_control_row")
	if opcode == 81 and (form not in MOTION_FORMS or values[3] != null or values[4] != null or values[5] != null \
			or _number(values[2], -1) not in [100, 200, 300]):
		return _fail(pc, "foreground_motion_form_unbound")
	if opcode == 82 and (form not in IMMEDIATE_FORMS or values[3] != null or _number(values[2], -1) not in [0, 1]):
		return _fail(pc, "foreground_immediate_form_unbound")
	var target := front if opcode == 81 else _physical_page(front, values[2])
	var rows: Dictionary = pages[target].rows
	var row: Dictionary = rows.get(str(slot), {})
	if not _live(row):
		return _ok(pc, [], "empty_row")
	if not row.get("origin") is Array or not row.get("dimensions") is Array or not row.get("rect") is Array:
		return _fail(pc, "foreground_saved_geometry_unbound")
	row.erase("job")
	row["dirty"] = false
	if form.begins_with("B "):
		_set_rank(rows, slot, RANK_LAST)
		form = form.trim_prefix("B ")
	if form.begins_with("F "):
		_set_rank(rows, slot, RANK_FIRST)
		form = form.trim_prefix("F ")
	var slices := form.split(" ", false)
	var first: String = slices[0]
	var finish_at := _destination(row, first)
	var finish_rect := _rectangle(row, finish_at)
	if opcode == 82 or args.get("foreground_motion_enabled", true) == false:
		_place(row, finish_at)
		return _ok(pc, [target], "applied")
	row["job"] = {"from": row["rect"].duplicate(), "to": finish_rect,
		"segment_ms": _number(values[2], 300), "segments": slices.size(), "bounce": first.ends_with("_"),
		"elapsed_ms": 0.0, "primed": false, "rank_at_end": RANK_FIRST if values[1].begins_with("F ") else 0}
	return _ok(pc, [target], "registered")


static func _destination(row: Dictionary, form: String) -> Vector2i:
	if form == "_":
		return _anchor(row)
	var origin := _vector(row["origin"])
	var dimensions := _vector(row["dimensions"])
	if form == "!l":
		return Vector2i(BASE_X - origin.x - dimensions.x, BASE_Y)
	var x: int = MOTION_X[form.trim_suffix("_")]
	return Vector2i(x, BASE_Y)


static func _reorder(rows: Dictionary, page: int, pc: int, slot: int, rank: int) -> Dictionary:
	if slot not in range(ROWS):
		return _fail(pc, "foreground_rank_row")
	if not _live(rows.get(str(slot), {})):
		return _ok(pc, [], "empty_row")
	var row: Dictionary = rows[str(slot)]
	row.erase("job")
	row["dirty"] = false
	_set_rank(rows, slot, rank)
	return _ok(pc, [page], "ranked")


static func _set_rank(rows: Dictionary, slot: int, rank: int) -> void:
	var selected := _row(rows, slot)
	var before: int = selected["rank"]
	if before == rank:
		return
	for index in ROWS:
		if index == slot:
			continue
		var other := _row(rows, index)
		var current: int = other["rank"]
		if rank == RANK_LAST and current > before:
			other["rank"] = current - RANK_STEP
		elif rank == RANK_FIRST and current < before:
			other["rank"] = current + RANK_STEP
	selected["rank"] = rank


static func busy(pages: Array, front: int, selection: Variant) -> bool:
	var slot := _number(selection, 0)
	var row: Dictionary = pages[front].rows.get(str(slot), {})
	return row.has("job")


static func finish(pages: Array, front: int, selection: Variant) -> Array[int]:
	var rows: Dictionary = pages[front].rows
	var slot := _number(selection, 0)
	return [front] if cancel_at_end(rows, slot, rows.get(str(slot), {})) else []


static func cancel_at_end(rows: Dictionary, slot: int, row: Dictionary) -> bool:
	if not row.get("job") is Dictionary:
		return false
	var job: Dictionary = row.job
	var length: int = job.get("total_ms", int(job.segment_ms) * int(job.segments))
	job["repeat"] = false
	job["primed"] = true
	_tick_row(rows, slot, row, maxf(0.0, float(length) - float(job.elapsed_ms)))
	row["dirty"] = false
	return not row.has("job")


static func tick(pages: Array, delta_ms: float) -> Array[int]:
	var changed: Array[int] = []
	for index in pages.size():
		var rows: Dictionary = pages[index].rows
		var dirty := false
		for slot in ROWS:
			var row: Dictionary = rows.get(str(slot), {})
			if row.has("job"):
				dirty = _tick_row(rows, slot, row, maxf(0.0, delta_ms)) or dirty
		if dirty:
			changed.append(index)
	return changed


static func _tick_row(rows: Dictionary, slot: int, row: Dictionary, delta_ms: float) -> bool:
	var job: Dictionary = row["job"]
	var duration: int = job["segment_ms"]
	var length: int = job.get("total_ms", duration * int(job["segments"]))
	if not job["primed"] and length > 0:
		job["primed"] = true
		return false
	job["elapsed_ms"] += delta_ms
	var elapsed := int(job["elapsed_ms"])
	var rank_events: Array = job.get("rank_events", [])
	while not rank_events.is_empty() and int(rank_events[0][0]) <= elapsed:
		_set_rank(rows, slot, int(rank_events.pop_front()[1]))
	if elapsed >= length and job.get("repeat", false) and length > 0:
		job["elapsed_ms"] = fposmod(job.elapsed_ms, float(length))
		elapsed = int(job.elapsed_ms)
		job["from"] = job.to.duplicate()
		if job.has("alpha_points"):
			job.alpha_points[0] = job.alpha_points.back()
		if job.has("transform_points"):
			job.transform_points[0] = job.transform_points.back()
		if job.has("cycle_rank_events"):
			job["rank_events"] = job.cycle_rank_events.duplicate(true)
			if job.cycle_rank != 0:
				_set_rank(rows, slot, int(job.cycle_rank))
			rank_events = job.rank_events
			while not rank_events.is_empty() and int(rank_events[0][0]) <= elapsed:
				_set_rank(rows, slot, int(rank_events.pop_front()[1]))
	if elapsed >= length:
		row["rect"] = job["to"].duplicate()
		if job.has("alpha_points"):
			row["opacity"] = float(job.alpha_points.back()) / 255.0
		if job.has("transform_points"):
			var final_transform: Array = job.transform_points.back()
			_store_transform(row, final_transform[0], final_transform[1])
		_sync_anchor(row)
		if job["rank_at_end"] != 0:
			_set_rank(rows, slot, job["rank_at_end"])
		row.erase("job")
		return true
	if job.has("waypoints"):
		_tick_waypoints(row, job, elapsed, duration)
		return true
	var fraction := float(elapsed % duration) / float(duration)
	var progress := float(elapsed) / float(length)
	var height := 0.0
	if job["bounce"]:
		height = 100.0 * minf(fraction, 1.0 - fraction)
	var start: Array = job["from"]
	var end: Array = job["to"]
	# Same-version 11_2a@9143: left at one quarter, right at three quarters.
	var sway := float(job.get("sway_x", 0.0)) * (absf(fposmod(fraction * 4.0 + 1.0, 4.0) - 2.0) - 1.0)
	row["rect"] = [int(lerpf(start[0], end[0], progress) + sway),
		int(lerpf(start[1], end[1], progress) + height), end[2], end[3]]
	_sync_anchor(row)
	return true


static func _tick_waypoints(row: Dictionary, job: Dictionary, elapsed: int, duration: int) -> void:
	var segment := 0
	var part := elapsed
	if job.has("spans"):
		var spans: Array = job.spans
		while part >= int(spans[segment]):
			part -= int(spans[segment])
			segment += 1
		duration = int(spans[segment])
	else:
		@warning_ignore("integer_division")
		segment = elapsed / duration
		part = elapsed % duration
	var waypoints: Array = job.waypoints
	var start: Array = job.from if segment == 0 else waypoints[segment - 1]
	var target: Array = waypoints[segment]
	var signed_extent: int = job.vertical_excursions[segment]
	var extent := absi(signed_extent)
	# The source motion kernel rounds each arithmetic result to single
	# precision before truncating the position toward zero.
	var rounded := PackedFloat32Array([float(part) / duration, 0.0, 0.0, 0.0])
	rounded[1] = (target[0] - start[0]) * rounded[0]
	rounded[2] = (target[1] - start[1]) * rounded[0]
	rounded[3] = (2 * extent) * rounded[0]
	rounded[1] = start[0] + rounded[1]
	rounded[2] = start[1] + rounded[2]
	var vertical_lead: int = job.vertical_leads[segment] if job.has("vertical_leads") else (extent if signed_extent < 0 else 0)
	var vertical := _sway_displacement(int(rounded[3]), extent, vertical_lead)
	var horizontal := 0
	if job.has("horizontal_excursions"):
		var sway: Array = job.horizontal_excursions[segment]
		if sway[0] != 0:
			rounded[3] = 2 * sway[0] * rounded[0]
			horizontal = _sway_displacement(int(rounded[3]), sway[0], sway[1])
	if job.has("alpha_points"):
		var from_alpha: int = job.alpha_points[segment]
		rounded[3] = (int(job.alpha_points[segment + 1]) - from_alpha) * rounded[0]
		rounded[3] += from_alpha
		row["opacity"] = float(int(rounded[3])) / 255.0
	if job.has("transform_points"):
		var before: Array = job.transform_points[segment]
		var after: Array = job.transform_points[segment + 1]
		var blend := PackedFloat32Array([(after[0] - before[0]) * rounded[0], (after[1] - before[1]) * rounded[0]])
		blend[0] += before[0]
		blend[1] += before[1]
		_store_transform(row, blend[0], blend[1])
	row["rect"] = [int(rounded[1]) + horizontal, int(rounded[2]) + vertical, target[2], target[3]]
	_sync_anchor(row)


static func _sway_displacement(travel: int, distance: int, lead: int) -> int:
	if travel <= 2 * lead:
		return -travel if travel <= lead else travel - 2 * lead
	var remaining := travel - 2 * lead
	var right := distance - lead
	return remaining if remaining <= right else 2 * right - remaining


static func _store_transform(row: Dictionary, zoom: float, turns: float) -> void:
	var native_steps := PackedFloat32Array([turns * 512.0])
	row["actor_transform"] = {"zoom": zoom, "rotation_steps": int(native_steps[0])}


static func apply_render_transform(node: TextureRect, row: Dictionary) -> void:
	var state: Dictionary = row.get("actor_transform", {})
	var zoom: float = state.get("zoom", 1.0)
	var steps: int = state.get("rotation_steps", 0)
	var pivot := Vector2.ZERO
	if not state.is_empty():
		pivot = Vector2(BASE_X, BASE_Y) - Vector2(row.origin[0], row.origin[1])
	# The original rotates around the pivot after scaling it along with the bitmap.
	node.position += (zoom - 1.0) * pivot
	node.pivot_offset = pivot
	node.scale = Vector2(zoom, zoom)
	node.rotation = -TAU * float(steps) / 512.0


static func restore_legacy_order(rows: Dictionary) -> void:
	# Old snapshots lack the original reload ordering and its history. This pair is
	# fixed between CIN238's registration at 4221 and its removal from this shot.
	var cut_in: Dictionary = rows.get("3", {})
	var actor: Dictionary = rows.get("0", {})
	if cut_in.get("asset_key") == "ota:chr.lpk:cin238.elg" \
			and str(cut_in.get("bitmap_identity", "")).begins_with("13_3d:4221:") \
			and actor.get("asset_key") == "ota:chr.lpk:har02i.elg" \
			and _live(cut_in) and _live(actor) \
			and int(cut_in.get("rank", RANK_FIRST + 3 * RANK_STEP)) > int(actor.get("rank", RANK_FIRST)):
		_set_rank(rows, 3, RANK_FIRST)


static func draw_rows(rows: Dictionary) -> Dictionary:
	var output := {}
	for key: Variant in rows:
		var row: Dictionary = rows[key]
		if _live(row) and row.get("rect") is Array and row["rect"].size() == 4:
			output[key] = {"asset": row["asset"], "rect": row["rect"], "opacity": row.get("opacity", 1.0),
				"rank": row.get("rank", RANK_FIRST + RANK_STEP * int(row.get("z", 0)))}
	return output


static func _copy_front(pages: Array, front: int) -> void:
	# Source op90 and the pre-copy phase of 102 retire tasks before cloning.
	var rows: Dictionary = pages[front].rows
	for row: Dictionary in rows.values():
		if row.erase("job"):
			row["dirty"] = false
	pages[1 - front]["rows"] = rows.duplicate(true)


static func _clear_rows(rows: Dictionary) -> void:
	for index in ROWS:
		_clear_row(rows, index)


static func _clear_row(rows: Dictionary, slot: int) -> void:
	var row := _row(rows, slot)
	rows[str(slot)] = {"rank": int(row["rank"]), "anchor": [BASE_X, BASE_Y], "dirty": false}


static func _row(rows: Dictionary, slot: int) -> Dictionary:
	var row: Dictionary = rows.get_or_add(str(slot), {"rank": RANK_FIRST + slot * RANK_STEP,
		"anchor": [BASE_X, BASE_Y], "dirty": false})
	if not row.has("rank"):
		row["rank"] = RANK_FIRST + RANK_STEP * int(row.get("z", slot))
	return row


static func _image(location: Dictionary, args: Dictionary, role: String, name: String, catalog) -> Dictionary:
	for media: Dictionary in args.get("resources", []):
		if media.get("kind") != "image" or media.get("role") != role \
				or media.get("asset_key") != "ota:chr.lpk:" + name.to_lower() + ".elg":
			continue
		var wanted := {"asset_key": media["asset_key"], "use_id": media["use_id"], "site": media["site"], "role": role}
		var row: Dictionary = catalog.find(location, wanted, "image", true)
		if row.get("status") != "staged":
			return {}
		if Compiled.owns(location):
			var expected := Compiled.resource_canonical(media)
			if expected.is_empty() or row.get("r05_canonical_id") != expected:
				return {}
		elif location.get("scene") == "11_2a":
			var expected: String = media.get("r05", {}).get("canonical_id", "")
			if expected.is_empty() or row.get("r05_canonical_id") != expected:
				return {}
		elif row.get("reason") != "r05_selected_original":
			return {}
		var asset: Dictionary = catalog.descriptor(row)
		var request: Variant = asset.get("image_selection_request")
		if request is Dictionary:
			var exact: Dictionary = asset.merged({"asset_key": media["asset_key"]})
			var admitted: Dictionary = catalog.admit_pc_portrait(exact, request)
			if admitted.has("scoped_pc_portrait"):
				asset = admitted
		var geometry: Dictionary = asset.get("geometry", {})
		var origin: Variant = geometry.get("native_origin")
		var size: Variant = geometry.get("native_size")
		if not origin is Array or origin.size() != 2 or not size is Array or size.size() != 2 \
				or size[0] <= 0 or size[1] <= 0 or catalog.texture(asset) == null:
			return {}
		return {"asset": asset, "asset_key": media["asset_key"], "origin": origin.duplicate(),
			"dimensions": size.duplicate()}
	return {}


static func _live(row: Dictionary) -> bool:
	return row.get("asset") is Dictionary and not row["asset"].is_empty()


static func _anchor(row: Dictionary) -> Vector2i:
	return _vector(row.get("anchor", [BASE_X, BASE_Y]))


static func _sync_anchor(row: Dictionary) -> void:
	var xy: Array = row["rect"]
	var source := _vector(row["origin"])
	row["anchor"] = [int(xy[0]) - source.x + BASE_X, int(xy[1]) - source.y + BASE_Y]


static func _place(row: Dictionary, anchor: Vector2i) -> void:
	row["anchor"] = [anchor.x, anchor.y]
	row["rect"] = _rectangle(row, anchor)


static func _rectangle(row: Dictionary, anchor: Vector2i) -> Array:
	var source := _vector(row["origin"])
	var dimensions := _vector(row["dimensions"])
	return [source.x + anchor.x - BASE_X, source.y + anchor.y - BASE_Y, dimensions.x, dimensions.y]


static func _vector(pair: Array) -> Vector2i:
	return Vector2i(int(pair[0]), int(pair[1]))


static func _physical_page(front: int, logical: Variant) -> int:
	return front if _number(logical, 0) == 0 else 1 - front


static func _number(value: Variant, fallback: int) -> int:
	return int(value) if value is int or value is float else fallback


static func _ok(pc: int, dirty: Array, status: String) -> Dictionary:
	return {"ok": true, "site": pc, "status": status, "dirty_pages": dirty}


static func _fail(pc: int, reason: String) -> Dictionary:
	return {"ok": false, "site": pc, "status": reason}
