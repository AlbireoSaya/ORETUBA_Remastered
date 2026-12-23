extends RefCounted

const Flow = preload("res://formal/vendor/flow_navigation.gd")
const Layout = preload("res://formal/navigation_layout.gd")
const PartPool = preload("res://formal/navigation_parts.gd")
const SCHEMA := "formal-navigation-history/3"
const WHOLE_PART_SCHEMA := "formal-navigation-history/2"
const RUNTIME_PARTS := ["state", "stack", "event", "resume", "stage_entry_context",
	"lighting_state_v1", "stage_span_visit", "whole_upgrade_visit_v1", "approx_visit_v1"]
const PRESENTATION_PARTS := ["stage", "sounds", "ot_se_state", "ot_reference_g850",
	"ot_source_textbox", "ota_visual", "ot_chapter_voice"]
const LEGACY_SCHEMA := "formal-navigation-history/1"
const PREVIEW_LIMIT := 8
const MISAKI_START := "OT:s01_14j2.sob"
const MISAKI_DONOR := "OTV:S01_14J2"
const MISAKI_ENTRY := "OTV:M01_01"
const MISAKI_FIRST_EDGE := "OT:s01_14j2.sob@SOB_CODE:6644:splice:OTV:S01_14J2"
const MISAKI_SECOND_EDGE := "OTV:S01_14J2@PSV_BYTE:18919:jump:OTV:M01_01"

var catalog_ready := false
var pages: Array[Dictionary] = []
var epoch := ""
var _flow := Flow.new()
var _members: Dictionary = {}
var _layouts: Dictionary = {}
var _nodes: Dictionary = {}
var _edges: Dictionary = {}
var _edges_by_source: Dictionary = {}
var _visits: Dictionary = {}
var _traversed: Dictionary = {}
var _observed_pairs: Dictionary = {}
var _rows: Dictionary = {}
var _order: Array[String] = []
var _frames: Dictionary = {}
var _frame_candidates: Dictionary = {}
var _parts := PartPool.new()
var _pending: Dictionary = {}
var _misaki_pending := false
var _misaki_joined := false


func configure(directory: String) -> bool:
	if catalog_ready:
		return true
	if not _flow.load_catalog(directory):
		return false
	var views: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(directory.path_join("视图.json")))
	var placements := {}
	for page: Dictionary in views["views"]:
		var page_id: String = page["id"]
		pages.append({"id": page_id, "label": page["label"]})
		placements[page_id] = page["nodes"]
		for placement: Dictionary in page["nodes"]:
			_add_member(placement["node_id"], page_id)
	for row: Dictionary in _read_jsonl(directory.path_join("节点.jsonl")):
		_nodes[row["node_id"]] = row["scope"] == "selected"
	for row: Dictionary in _read_jsonl(directory.path_join("连接证据.jsonl")):
		_add_edge(row)
	for row: Dictionary in _read_jsonl(directory.path_join("亚衣流程补充.jsonl")):
		_add_edge(row)
		var placement: Dictionary = row["placement"]
		var page_id: String = placement["view"]
		_add_member(row["from"], page_id)
		placements[page_id].append({"node_id": row["from"], "column": placement["column"], "row": placement["row"]})
	var candidates := _edges.values()
	for page_id: String in placements:
		_layouts[page_id] = Layout.arrange(placements[page_id], candidates)
	catalog_ready = not pages.is_empty() and not _nodes.is_empty() and not _edges.is_empty()
	return catalog_ready


func begin_epoch(next_epoch: String) -> bool:
	if not catalog_ready or next_epoch.is_empty():
		return false
	if epoch == next_epoch:
		return true
	if not _flow.begin_epoch(next_epoch):
		return false
	epoch = next_epoch
	_pending.clear()
	_misaki_pending = false
	for node_id: String in _visits:
		var visit: Dictionary = _visits[node_id]
		_flow.note_visit(epoch, node_id, {"title": visit["title"], "preview_key": node_id})
		_flow.bind_bookmark(epoch, node_id, node_id)
	for edge_id: String in _traversed:
		var edge: Dictionary = _edges[edge_id]
		_flow.note_transition(epoch, edge_id, edge["from"], str(edge["to"]))
	return true


func note_visit(event_epoch: String, reference: Dictionary, bookmark: Dictionary) -> bool:
	var node_id := scene_id(reference)
	if not _is_current(event_epoch) or not _members.has(node_id) or not _is_bookmark(bookmark):
		return false
	if _visits.has(node_id):
		return true
	var title := str(reference.get("title", "")).strip_edges()
	if title.is_empty():
		var scene: String = reference["scene"]
		title = scene.get_slice(":", scene.count(":")).get_basename()
	if not _matching_bookmark(bookmark, node_id):
		return false
	return _record_visit(node_id, {"title": title, "bookmark": _pack_bookmark(bookmark)})


func note_line(event_epoch: String, item: Dictionary, bookmark: Dictionary) -> bool:
	if not _is_current(event_epoch) or not _is_bookmark(bookmark):
		return false
	var raw_reference: Variant = item.get("reference", item)
	if not raw_reference is Dictionary:
		return false
	var reference: Dictionary = raw_reference
	var node_id := scene_id(reference)
	if not _nodes.get(node_id, false):
		return false
	var step := str(reference.get("step", item.get("step", "")))
	var visit_id := str(item.get("visit_id", reference.get("visit_id", "")))
	var body: Variant = item.get("text")
	var speaker: Variant = item.get("speaker", "")
	if step.is_empty() or not body is String or body.is_empty() or not speaker is String:
		return false
	var runtime: Dictionary = bookmark["runtime"]
	if not _matching_bookmark(bookmark, node_id) or not _matching_line(runtime, step, body):
		return false
	var row_id := JSON.stringify([epoch, visit_id, node_id, step])
	if _rows.has(row_id):
		return true
	_record_line(row_id, {"id": row_id, "node_id": node_id, "step": step,
		"segment": JSON.stringify([epoch, visit_id]), "speaker": speaker,
		"text": body, "bookmark": _pack_bookmark(bookmark)})
	return true


func note_transition(event_epoch: String, edge_id: String, from_id: String, to_id: String) -> bool:
	if not _is_current(event_epoch):
		return false
	var pending_donor := _misaki_pending
	_misaki_pending = false
	if from_id == to_id:
		return false
	if edge_id.is_empty():
		var matches: Array = _edges_by_source.get(from_id, {}).get(to_id, [])
		if matches.is_empty():
			return false
		if matches.size() > 1:
			# The observed endpoints are certain even when the host cannot name
			# which of several original edge records it just executed.
			_remember_pair(from_id, to_id)
			return true
		edge_id = matches[0]
	if not _flow.note_transition(epoch, edge_id, from_id, to_id):
		return false
	_traversed[edge_id] = true
	_misaki_pending = edge_id == MISAKI_FIRST_EDGE and _visits.has(MISAKI_START)
	if pending_donor and edge_id == MISAKI_SECOND_EDGE and _visits.has(MISAKI_ENTRY):
		_misaki_joined = true
	return true


func project_view(page_id: String) -> Dictionary:
	var projection: Dictionary = _flow.project_view(page_id)
	if projection.is_empty():
		return projection
	var layout: Dictionary = _layouts[page_id]
	var cells: Dictionary = layout["cells"]
	var visible_slots: Dictionary = {}
	for slot: Dictionary in projection["placements"]:
		var cell := Vector2i(int(slot["column"]), int(slot["row"]))
		var arranged: Vector2i = cells[cell]
		slot["column"] = arranged.x
		slot["row"] = arranged.y
		if not slot["locked"]:
			visible_slots[slot["node_id"]] = slot["slot_id"]
	projection["primary_column"] = layout["primary_column"]
	var cross_links: Array[Dictionary] = []
	var duplicate_links: Dictionary = {}
	for link: Dictionary in projection["links"]:
		duplicate_links[JSON.stringify([link["from_slot"], link["to_slot"]])] = true
	var occurrences: Array = _observed_pairs.values()
	for edge_id: String in _traversed:
		var edge: Dictionary = _edges[edge_id]
		occurrences.append([edge["from"], edge["to"]])
	if _misaki_joined:
		occurrences.append([MISAKI_START, MISAKI_ENTRY])
	for occurrence: Array in occurrences:
		var from_id: String = occurrence[0]
		var to_id: Variant = occurrence[1]
		if not visible_slots.has(from_id) or not _visits.has(to_id):
			continue
		if visible_slots.has(to_id):
			var link := {"from_slot": visible_slots[from_id], "to_slot": visible_slots[to_id]}
			var identity := JSON.stringify([link["from_slot"], link["to_slot"]])
			if not duplicate_links.has(identity):
				duplicate_links[identity] = true
				projection["links"].append(link)
			continue
		for target_page: String in _members.get(to_id, []):
			var identity := JSON.stringify([from_id, to_id, target_page])
			if duplicate_links.has(identity):
				continue
			duplicate_links[identity] = true
			cross_links.append({"from_slot": visible_slots[from_id], "to_page": target_page, "to_node": to_id})
	projection["cross_links"] = cross_links
	return projection


func history_size() -> int:
	return _order.size()


func log_entry(index: int) -> Dictionary:
	if index < 0 or index >= _order.size():
		return {}
	var row: Dictionary = _rows[_order[index]]
	return {"id": row["id"], "node_id": row["node_id"],
		"title": _visits.get(row["node_id"], {}).get("title", row["node_id"]),
		"speaker": row["speaker"], "text": row["text"]}


func preview_frames(node_id: String) -> Array:
	var frames: Array[Dictionary] = []
	for saved: Dictionary in _frames.get(node_id, {}).get("frames", []):
		var bookmark := _live_bookmark(_rows[saved["row_id"]]["bookmark"])
		frames.append({"step": saved["step"], "speaker": saved["speaker"], "text": saved["text"],
			"reference": bookmark["runtime"].get("reference", {}).duplicate(false),
			"presentation": bookmark["presentation"]})
	return frames


func request_node(node_id: String) -> bool:
	if not _pending.is_empty():
		return false
	var ticket := _flow.request_jump(node_id)
	if ticket.is_empty():
		return false
	_pending = {"epoch": epoch, "ticket": ticket}
	return true


func request_line(row_id: String) -> bool:
	if epoch.is_empty() or not _pending.is_empty() or not _rows.has(row_id):
		return false
	_pending = {"epoch": epoch, "row_id": row_id}
	return true


func confirm() -> Dictionary:
	var pending := _pending
	_pending = {}
	if pending.is_empty() or pending["epoch"] != epoch:
		return {}
	if pending.has("row_id"):
		var row: Dictionary = _rows.get(pending["row_id"], {})
		if row.is_empty():
			return {}
		var bookmark := _live_bookmark(row["bookmark"]).duplicate(true)
		bookmark["line"] = {"text": row["text"], "speaker": row["speaker"],
			"node_id": row["node_id"], "step": row["step"]}
		return {"bookmark": bookmark, "replay_voice": true}
	var target: Dictionary = _flow.confirm_jump(pending["ticket"])
	if target.is_empty() or not _visits.has(target["bookmark_id"]):
		return {}
	var visit: Dictionary = _visits[target["bookmark_id"]]
	return {"bookmark": _live_bookmark(visit["bookmark"]).duplicate(true), "replay_voice": false}


func cancel() -> void:
	_pending.clear()
	_flow.cancel_jump()


func export_history(for_storage := false) -> Dictionary:
	var ordered_rows: Array[Dictionary] = []
	for row_id: String in _order:
		ordered_rows.append(_rows[row_id])
	return {"schema": SCHEMA, "visits": _visits.duplicate(true),
		"traversed": _traversed.keys(), "observed_pairs": _observed_pairs.values().duplicate(true),
		"rows": ordered_rows if for_storage else ordered_rows.duplicate(true), "parts": _parts.export_blocks(), "misaki_joined": _misaki_joined}


func import_history(saved: Dictionary) -> bool:
	var plan := prepare_history(saved)
	if plan.is_empty():
		return false
	commit_prepared_history(plan)
	return true


func prepare_history(saved: Dictionary) -> Dictionary:
	if not catalog_ready:
		return {}
	if saved.is_empty():
		return {"empty": true}
	var schema: Variant = saved.get("schema")
	if schema not in [SCHEMA, WHOLE_PART_SCHEMA, LEGACY_SCHEMA]:
		return {}
	var visits: Variant = saved.get("visits")
	var transitions: Variant = saved.get("traversed")
	var pairs: Variant = saved.get("observed_pairs", [])
	var rows: Variant = saved.get("rows")
	var compact: bool = schema == SCHEMA
	var parts: Variant = saved.get("parts", []) if schema != LEGACY_SCHEMA else []
	var joined: Variant = saved.get("misaki_joined", false)
	if (not visits is Dictionary or not transitions is Array or not pairs is Array
			or not rows is Array or not joined is bool):
		return {}
	var block_index := {}
	var values: Array
	var adopt_blocks := compact and parts is Dictionary and _parts.size() == 0
	if compact and parts is Dictionary:
		# Validation needs the shape of bookmark fields and the exact event
		# kind/text of each line. It does not need all nested stage objects.
		var events := {}
		for row: Variant in rows:
			if row is Dictionary and row.get("bookmark") is Dictionary and row.bookmark.get("runtime") is Dictionary:
				var event: Variant = row.bookmark.runtime.get("event")
				if event is int:
					events[event] = true
		var scan := PartPool.validate_blocks(parts, events, adopt_blocks)
		if scan.is_empty():
			return {}
		parts = scan.reader
		values = scan.values
		block_index = scan.buckets
	else:
		if not parts is Array or (compact and not PartPool.validate(parts)):
			return {}
		values = PartPool.shallow_values(parts) if compact else parts
	if joined and (not visits.has(MISAKI_START) or not visits.has(MISAKI_ENTRY)
			or not transitions.has(MISAKI_FIRST_EDGE) or not transitions.has(MISAKI_SECOND_EDGE)):
		return {}
	for node_id: Variant in visits:
		var visit: Variant = visits[node_id]
		if not node_id is String or not _members.has(node_id) or not visit is Dictionary:
			return {}
		var bookmark := _unpack_bookmark(visit.get("bookmark"), values)
		if not visit.get("title") is String or not _matching_bookmark(bookmark, node_id):
			return {}
	for edge_id: Variant in transitions:
		if not edge_id is String or not _edges.has(edge_id):
			return {}
	for pair: Variant in pairs:
		if (not pair is Array or pair.size() != 2 or not pair[0] is String or not pair[1] is String
				or _edges_by_source.get(pair[0], {}).get(pair[1], []).size() < 2):
			return {}
	for row: Variant in rows:
		if not _validate_row(row, values):
			return {}

	return {"visits": visits, "transitions": transitions, "pairs": pairs, "rows": rows,
		"compact": compact, "parts": parts, "values": [] if compact else values, "joined": joined,
		"adopt_blocks": adopt_blocks, "block_index": block_index}


func commit_prepared_history(plan: Dictionary) -> void:
	if plan.get("empty") == true:
		return
	var visits: Dictionary = plan.visits
	var transitions: Array = plan.transitions
	var pairs: Array = plan.pairs
	var rows: Array = plan.rows
	var compact: bool = plan.compact
	var parts: Variant = plan.parts
	var values: Array = plan.values
	var joined: bool = plan.joined
	var ids := PackedInt32Array()
	if compact:
		if plan.adopt_blocks and _parts.size() == 0:
			_parts.adopt(parts, plan.block_index)
		else:
			ids = _parts.merge(parts)
	# Restoration may load history before the first game epoch. The model
	# binds the imported entries on the next real begin_epoch.
	for node_id: String in visits:
		if not _visits.has(node_id):
			var visit: Dictionary = visits[node_id]
			_record_visit(node_id, {"title": visit["title"],
				"bookmark": _import_bookmark(visit["bookmark"], values, compact, ids)})
	for edge_id: String in transitions:
		if not _traversed.has(edge_id):
			if not epoch.is_empty():
				var edge: Dictionary = _edges[edge_id]
				_flow.note_transition(epoch, edge_id, edge["from"], str(edge["to"]))
			_traversed[edge_id] = true
	for pair: Array in pairs:
		_remember_pair(pair[0], pair[1])
	for row: Dictionary in rows:
		if not _rows.has(row["id"]):
			var local := row.duplicate(false)
			local["bookmark"] = _import_bookmark(row["bookmark"], values, compact, ids)
			_record_line(row["id"], local)
	# A slot can carry proof that one already-read row needs a source
	# correction. Its source adapter must independently admit the live row.
	var repair: Dictionary = plan.get("verified_row_repair", {})
	var repair_id: String = repair.get("id", "")
	var apply: Callable = repair.get("apply", Callable())
	if not repair_id.is_empty() and apply.is_valid() and _rows.has(repair_id):
		var prior: Dictionary = _rows[repair_id]
		var corrected: Dictionary = apply.call(_live_bookmark(prior["bookmark"]))
		if not corrected.is_empty():
			_rows[repair_id] = prior.merged({"bookmark": _pack_bookmark(corrected)}, true)
	_misaki_pending = false
	_misaki_joined = _misaki_joined or joined
	cancel()


static func scene_id(reference: Dictionary) -> String:
	var source: Variant = reference.get("source")
	var scene: Variant = reference.get("scene")
	if not source is String or not scene is String or source.is_empty() or scene.is_empty():
		return ""
	return source + ":" + scene


func _record_visit(node_id: String, visit: Dictionary) -> bool:
	if not epoch.is_empty():
		if not _flow.note_visit(epoch, node_id, {"title": visit["title"], "preview_key": node_id}):
			return false
		_flow.bind_bookmark(epoch, node_id, node_id)
	_visits[node_id] = visit
	return true


func _record_line(row_id: String, row: Dictionary) -> void:
	_rows[row_id] = row
	_order.append(row_id)
	var node_id: String = row["node_id"]
	if _frames.get(node_id, {}).get("frames", []).size() >= PREVIEW_LIMIT:
		_frame_candidates.erase(node_id)
		return
	var segment: String = row.get("segment", "")
	if segment.is_empty():
		var legacy_key: Variant = JSON.parse_string(row_id)
		if legacy_key is Array and legacy_key.size() == 4:
			segment = JSON.stringify(legacy_key.slice(0, 2))
	var candidate: Dictionary = _frame_candidates.get(node_id, {})
	if candidate.is_empty() or candidate["segment"] != segment:
		candidate = {"segment": segment, "frames": []}
		_frame_candidates[node_id] = candidate
	var frames: Array = candidate["frames"]
	for frame: Dictionary in frames:
		if frame["step"] == row["step"]:
			return
	frames.append({"step": row["step"], "speaker": row["speaker"], "text": row["text"],
		"row_id": row_id})
	if frames.size() > _frames.get(node_id, {}).get("frames", []).size():
		_frames[node_id] = candidate


func _validate_row(row: Variant, parts: Array) -> bool:
	if not row is Dictionary:
		return false
	for field in ["id", "node_id", "step", "speaker", "text"]:
		if not row.get(field) is String:
			return false
	if (row["id"].is_empty() or row["step"].is_empty() or row["text"].is_empty()
			or not _nodes.get(row["node_id"], false) or not row.get("segment", "") is String):
		return false
	var bookmark := _unpack_bookmark(row.get("bookmark"), parts)
	if not _matching_bookmark(bookmark, row["node_id"]):
		return false
	return _matching_line(bookmark["runtime"], row["step"], row["text"])


func _is_bookmark(bookmark: Variant) -> bool:
	return (bookmark is Dictionary and bookmark.get("runtime") is Dictionary
		and not bookmark["runtime"].is_empty() and bookmark.get("presentation") is Dictionary)


func _matching_bookmark(bookmark: Dictionary, node_id: String) -> bool:
	return (_is_bookmark(bookmark) and bookmark["runtime"].get("reference") is Dictionary
		and scene_id(bookmark["runtime"]["reference"]) == node_id)


func _matching_line(runtime: Dictionary, step: String, body: String) -> bool:
	var event: Variant = runtime.get("event")
	return event is Dictionary and event.get("kind") == "line" and event.get("text") == body and runtime["reference"].get("step") == step


func _pack_bookmark(bookmark: Dictionary) -> Dictionary:
	var packed := bookmark.duplicate(false)
	var runtime: Dictionary = bookmark["runtime"].duplicate(false)
	var presentation: Dictionary = bookmark["presentation"].duplicate(false)
	for field: String in RUNTIME_PARTS:
		var value: Variant = runtime.get(field)
		if value is Dictionary or value is Array:
			runtime[field] = _parts.intern(value)
	for field: String in PRESENTATION_PARTS:
		var value: Variant = presentation.get(field)
		if value is Dictionary or value is Array:
			presentation[field] = _parts.intern(value)
	packed["runtime"] = runtime
	packed["presentation"] = presentation
	return packed


func _import_bookmark(bookmark: Dictionary, values: Array, compact: bool,
		ids: PackedInt32Array) -> Dictionary:
	if not compact:
		return _pack_bookmark(_unpack_bookmark(bookmark, values))
	if ids.is_empty():
		return bookmark
	var packed := bookmark.duplicate(false)
	var runtime: Dictionary = bookmark["runtime"].duplicate(false)
	var presentation: Dictionary = bookmark["presentation"].duplicate(false)
	for field: String in RUNTIME_PARTS:
		if runtime.get(field) is int:
			runtime[field] = ids[runtime[field]]
	for field: String in PRESENTATION_PARTS:
		if presentation.get(field) is int:
			presentation[field] = ids[presentation[field]]
	packed["runtime"] = runtime
	packed["presentation"] = presentation
	return packed


func _live_bookmark(bookmark: Dictionary) -> Dictionary:
	var cache := {}
	var lookup := func(index: int) -> Variant: return _parts.live_part(index, cache)
	return _unpack_with(bookmark, lookup)


func _unpack_bookmark(bookmark: Variant, parts: Array) -> Dictionary:
	var lookup := func(index: int) -> Variant:
		return parts[index] if index >= 0 and index < parts.size() else null
	return _unpack_with(bookmark, lookup)


func _unpack_with(value: Variant, lookup: Callable) -> Dictionary:
	if not _is_bookmark(value):
		return {}
	var bookmark: Dictionary = value.duplicate(false)
	var runtime: Dictionary = value["runtime"].duplicate(false)
	var presentation: Dictionary = value["presentation"].duplicate(false)
	for field: String in RUNTIME_PARTS:
		if runtime.get(field) is int:
			runtime[field] = lookup.call(runtime[field])
		if runtime.has(field) and not (runtime[field] is Array if field == "stack" else runtime[field] is Dictionary):
			return {}
	for field: String in PRESENTATION_PARTS:
		if presentation.get(field) is int:
			presentation[field] = lookup.call(presentation[field])
		if presentation.has(field) and not presentation[field] is Dictionary:
			return {}
	bookmark["runtime"] = runtime
	bookmark["presentation"] = presentation
	return bookmark


func _is_current(event_epoch: String) -> bool:
	return not epoch.is_empty() and epoch == event_epoch


func _add_member(node_id: String, page_id: String) -> void:
	if not _members.has(node_id):
		_members[node_id] = []
	if not _members[node_id].has(page_id):
		_members[node_id].append(page_id)


func _add_edge(row: Dictionary) -> void:
	_edges[row["edge_id"]] = row
	var from_id: String = row["from"]
	var to_id: Variant = row.get("to")
	if not to_id is String:
		return
	if not _edges_by_source.has(from_id):
		_edges_by_source[from_id] = {}
	var destinations: Dictionary = _edges_by_source[from_id]
	if not destinations.has(to_id):
		destinations[to_id] = []
	destinations[to_id].append(row["edge_id"])


func _remember_pair(from_id: String, to_id: String) -> void:
	var endpoints := [from_id, to_id]
	_observed_pairs[JSON.stringify(endpoints)] = endpoints


func _read_jsonl(path: String) -> Array[Dictionary]:
	var records: Array[Dictionary] = []
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return records
	while not file.eof_reached():
		var line := file.get_line().strip_edges()
		if not line.is_empty():
			var row: Variant = JSON.parse_string(line)
			if row is Dictionary:
				records.append(row)
	return records
