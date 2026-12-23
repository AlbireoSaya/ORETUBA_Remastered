extends RefCounted
## Only the original named edge is portable. Live frame keys come from Opening.
const Routes := preload("res://formal/prelude_chapter_routes.gd")
const Domain := preload("res://formal/progress_domain.gd")
const Paper := preload("res://formal/prelude_bookmark_paper.gd")
const SOURCE := "Prelude"
const EDGE := "source_entry_edge"
const CLEARED_REJOIN_SCENES := ["02_03g4.sob", "03_03d.sob", "03_03k.sob"]


static func capture_from_frame(frame: Dictionary, context: Dictionary, flags: Dictionary, routes) -> Dictionary:
	if context.get("source") != SOURCE or not Routes.owns_chapter(frame, context) \
			or not _live_frame(frame, context.get("epoch"), context.get("visit_id")):
		return {}
	var scene: String = frame.scene
	var chapter: int = int(frame.get("chapter_row", -1))
	var own: Dictionary = _chapter(routes, chapter)
	if own.is_empty():
		return {}
	if own.target_scene == scene:
		return {"ok":true} if not frame.has(EDGE) and context.get("source_sha256") == own.entry.source_sha256 else {}
	# Only the verified original dispatch can put this field on a live frame.
	if not frame.has(EDGE):
		return {}
	var pin := _resolve(routes, own, scene, frame[EDGE], flags)
	return {"ok":true, EDGE:_edge_identity(pin)} if not pin.is_empty() and pin.target.source_sha256 == context.get("source_sha256") else {}


static func attest_restore(target: Dictionary, wire: Dictionary, chapter_row: int,
		routes, main: PackedByteArray) -> Dictionary:
	if target.get("source") != SOURCE or not target.get("scene") is String or not target.get("step") is String \
			or target.step.is_empty() or target != wire.get("reference") or not wire.get("identity") is Dictionary \
			or not wire.get("flags") is Dictionary or wire.identity.get("chapter_row") != chapter_row:
		return {}
	var own := _chapter(routes, chapter_row)
	if own.is_empty():
		return {}
	var original: Dictionary = routes.entry(chapter_row, {"scene":own.target_scene,
		"source_sha256":own.entry.source_sha256}, main)
	if original.is_empty():
		return {}
	var scene: String = target.scene
	if Paper.has_payload(wire.get("stage")):
		if scene != Paper.SCENE or Domain.active_mode() != Domain.CLEARED or not Paper.valid_saved_page(wire):
			return {}
		# Only the source donor imports an active quake. Normal player saves
		# wait for transient stage work to end before capturing the paper phase.
		if wire.stage.has("paper_quake") and Routes.digest(var_to_bytes(wire)) != Paper.BOOKMARK_SHA:
			return {}
	var base := {"ok":true, "target_scene":scene, "chapter_row":chapter_row, EDGE:{}}
	if scene == own.target_scene:
		if wire.has(EDGE) or wire.identity.get("source_sha256") != own.entry.source_sha256:
			return {}
		base["origin"] = "original_main_h0"
		return base
	if wire.has(EDGE) and (not wire[EDGE] is Dictionary or wire[EDGE].is_empty()):
		return {}
	var pin := _resolve(routes, own, scene, wire.get(EDGE, {}), wire.flags)
	if pin.is_empty() or pin.target.source_sha256 != wire.identity.get("source_sha256"):
		return {}
	base[EDGE] = _edge_identity(pin)
	base["origin"] = "archived_source_edge" if wire.has(EDGE) else "proved_legacy_source_edge"
	return base


static func commit_to_frame(frame: Dictionary, plan: Dictionary, epoch: String, visit_id: String) -> bool:
	if plan.get("ok") != true or not _live_frame(frame, epoch, visit_id) \
			or frame.get("chapter_row") != plan.get("chapter_row") or not plan.get("target_scene") is String \
			or not plan.get(EDGE) is Dictionary:
		return false
	var edge: Dictionary = plan[EDGE]
	# A chapter start has a genuine MAIN parent and no named incoming edge.
	if edge.is_empty():
		if plan.get("origin") != "original_main_h0":
			return false
		frame.erase(EDGE)
	else:
		if edge.get("target_scene") != plan.target_scene or plan.get("origin") not in ["archived_source_edge", "proved_legacy_source_edge"]:
			return false
		frame[EDGE] = edge.duplicate(true)
	frame["scene"] = plan.target_scene
	return true


static func main_entry_target(frame: Dictionary, routes) -> bool:
	var own := _chapter(routes, int(frame.get("chapter_row", -1)))
	return not own.is_empty() and own.target_scene == frame.get("scene")


static func _chapter(routes, row: int) -> Dictionary:
	if routes == null:
		return {}
	var table: Array = routes._contract.get("chapter_table", [])
	if row < 0 or row >= table.size() or table[row].get("row") != row:
		return {}
	return table[row]


static func _live_frame(frame: Dictionary, epoch: Variant, visit: Variant) -> bool:
	return epoch is String and not epoch.is_empty() and visit is String and not visit.is_empty() \
		and frame.get("epoch") == epoch and frame.get("visit_id") == visit \
		and frame.get("id") is String and not frame.id.is_empty() \
		and frame.get("caller_frame_id") is String and not frame.caller_frame_id.is_empty() \
		and frame.get("source") == SOURCE and frame.get("kind") == "H0" \
		and frame.get("call_pc") == Routes.CHAPTER_CALL and frame.get("resume_pc") == Routes.CHAPTER_RETURN \
		and frame.get("argument_bytes") == 4 and frame.get("chapter_row") is int


static func _resolve(routes, chapter: Dictionary, target: String, claimed: Variant, flags: Dictionary) -> Dictionary:
	if not claimed is Dictionary:
		return {}
	var selected: Variant = claimed.get("choice_row")
	if not claimed.is_empty():
		var required_fields := 6 if claimed.has("choice_row") else 5
		if claimed.size() != required_fields or claimed.get("target_scene") != target or not claimed.get("scene") is String:
			return {}
		if claimed.has("choice_row") and (not selected is int or selected < 0):
			return {}
		for key: String in ["H50_pc","H1_pc","completion_pc"]:
			if not claimed.get(key) is int:
				return {}
	var graph := {}
	for edge: Dictionary in routes._contract.get("named_forward_handoffs", []):
		var scene: String = edge.prepare.scene
		if not graph.has(scene):
			graph[scene] = []
		graph[scene].append(edge)
	var paths := _paths_to(chapter.target_scene, target, graph)
	if paths.is_empty():
		return {}
	var distinct := {}
	for path: Dictionary in paths:
		distinct[str(path.last.dispatch.scene) + "/" + str(path.last.dispatch.pc)] = path.last
	var found := {}
	if selected is int:
		var ordinary: Dictionary = claimed.duplicate()
		ordinary.erase("choice_row")
		for edge: Dictionary in distinct.values():
			if (_edge_identity(edge) == ordinary
					and edge.choice_rows.any(func(row: Variant) -> bool: return row == selected)
					and flags.get("184") == selected and _source_edge(routes, edge)):
				return edge.merged({"bound_choice_row": selected}, true)
		return {}
	if distinct.size() == 1 and distinct.values()[0].choice_rows.is_empty():
		found = distinct.values()[0]
	else:
		var original := _choice_tape(flags)
		if original.is_empty():
			return _cleared_rejoin(routes, target, claimed, flags, paths)
		var matched := {}
		for path: Dictionary in paths:
			var rows: Array = path.choices
			if rows.is_empty() or rows.size() > original.size() or original.slice(original.size() - rows.size()) != rows:
				continue
			matched[str(path.last.dispatch.scene) + "/" + str(path.last.dispatch.pc)] = path.last
		if matched.size() != 1:
			return {}
		found = matched.values()[0]
	if (not claimed.is_empty() and claimed != _edge_identity(found)) or not _source_edge(routes, found):
		return {}
	if found.choice_rows.size() == 1:
		# A legacy wire reaches here only after its original choice tape selected
		# that exact named predecessor. Preserve that row for the stage check.
		return found.merged({"bound_choice_row": int(found.choice_rows[0])}, true)
	return found


# Those rejoin modules clear G92 on entry at H131136 @8 when G177 is zero.
# G184 and the first G91 slot retain the just-executed menu row. Check both
# original edges on the same route before using that residual choice proof.
static func _cleared_rejoin(routes, target: String, claimed: Dictionary, flags: Dictionary,
		paths: Array[Dictionary]) -> Dictionary:
	if (target not in CLEARED_REJOIN_SCENES or claimed.is_empty() or Domain.active_mode() != Domain.CLEARED
			or flags.get("177") != 0 or flags.get("92") != 0 or flags.get("179") != 0):
		return {}
	var row: Variant = flags.get("184")
	var slots: Variant = flags.get("91")
	if (not row is int or row < 0 or not slots is Array or slots.size() != 16 or slots[0] != row
			or not slots.all(func(value: Variant) -> bool: return value is int and value >= 0 and value <= 4294967295)):
		return {}
	for path: Dictionary in paths:
		var incoming: Dictionary = path.last
		var menu: Dictionary = path.previous
		if (not menu.is_empty() and incoming.choice_rows.is_empty() and _edge_identity(incoming) == claimed
				and menu.target.scene == incoming.prepare.scene
				and menu.choice_rows.any(func(value: Variant) -> bool: return value == row)
				and _source_edge(routes, menu) and _source_edge(routes, incoming)):
			return incoming
	return {}


static func _paths_to(first: String, target: String, graph: Dictionary) -> Array[Dictionary]:
	var found: Array[Dictionary] = []
	var remaining: Array[Dictionary] = [{"scene":first,"trail":[first],"choices":[],"last":{},"previous":{}}]
	while not remaining.is_empty():
		var current: Dictionary = remaining.pop_back()
		if current.scene == target:
			if not current.last.is_empty():
				found.append(current)
			continue
		for edge: Dictionary in graph.get(current.scene, []):
			var next: String = edge.target.scene
			if current.trail.has(next):
				continue
			if edge.choice_rows.is_empty():
				remaining.append({"scene":next,"trail":current.trail + [next],"choices":current.choices,
					"last":edge,"previous":current.last})
			else:
				for row: Variant in edge.choice_rows:
					remaining.append({"scene":next,"trail":current.trail + [next],"choices":current.choices + [int(row)],
						"last":edge,"previous":current.last})
	return found


static func _choice_tape(flags: Dictionary) -> Array:
	var slots: Variant = flags.get("91")
	if not slots is Array or slots.size() != 16:
		return []
	for key: String in ["177","179","92"]:
		if not flags.get(key) is int or flags[key] < 0 or flags[key] > 4294967295:
			return []
	var count: int = flags["92"]
	var cursor: int = flags["179"]
	if count > 16 or cursor > count:
		return []
	for row: Variant in slots:
		if not row is int or row < 0 or row > 4294967295:
			return []
	var replay := (int(flags["177"]) & int(cursor != count)) != 0
	return slots.slice(0, cursor if replay else count)


static func _edge_identity(row: Dictionary) -> Dictionary:
	var identity := {"scene":row.prepare.scene, "target_scene":row.target.scene, "H50_pc":int(row.prepare.pc),
		"H1_pc":int(row.dispatch.pc), "completion_pc":int(row.ret_after_handoff.pc)}
	if row.get("bound_choice_row") is int:
		identity["choice_row"] = row.bound_choice_row
	return identity


static func _source_edge(routes, row: Dictionary) -> bool:
	var prepare: Dictionary = row.prepare
	var dispatch: Dictionary = row.dispatch
	var completion: Dictionary = row.ret_after_handoff
	var target: Dictionary = row.target
	if prepare.scene != dispatch.scene or prepare.scene != completion.scene \
			or prepare.source_sha256 != dispatch.source_sha256 or prepare.source_sha256 != completion.source_sha256 \
			or int(dispatch.pc) <= int(prepare.pc) or int(completion.pc) != int(dispatch.pc) + 24 or int(target.pc) != 0:
		return false
	var source: PackedByteArray = routes.source_bytes(prepare.scene, prepare.source_sha256)
	var following: PackedByteArray = routes.source_bytes(target.scene, target.source_sha256)
	if not _raw(source, prepare, 16, 5) or not _raw(source, dispatch, 16, 5) \
			or not _raw(source, completion, 4, 1) or not _raw(following, target, 8, 6):
		return false
	var offset := Routes.code_start(source)
	# SOB call words store H indexes one-based. Family word zero is H.
	return source.decode_u32(offset + int(prepare.pc) + 4) == 51 and source.decode_u32(offset + int(prepare.pc) + 8) == 0 \
		and source.decode_u32(offset + int(dispatch.pc) + 4) == 2 and source.decode_u32(offset + int(dispatch.pc) + 8) == 0


static func _raw(bytes: PackedByteArray, site: Dictionary, size: int, opcode: int) -> bool:
	return site.get("coordinate") == "SOB_CODE" \
		and Routes.code_sha(bytes, int(site.pc), int(site.pc) + size) == site.get("span_sha256") \
		and bytes.decode_u32(Routes.code_start(bytes) + int(site.pc)) == opcode
