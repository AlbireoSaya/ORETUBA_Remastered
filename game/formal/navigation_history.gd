extends RefCounted

const Domain := preload("res://formal/progress_domain.gd")
const Flow = preload("res://formal/vendor/flow_navigation.gd")
const Chapters := preload("res://formal/navigation_chapter_directory.gd")
const PreludePicture := preload("res://formal/prelude_flow_picture.gd")
const InternalRead := preload("res://formal/prelude_internal_read.gd")
const PreludeTraversals := preload("res://formal/prelude_flow_traversals.gd")

var _prelude_traversals: PreludeTraversals
var progress_mode: String
var prelude_traversals_ok := true
const Layout = preload("res://formal/navigation_layout.gd")
const PartPool = preload("res://formal/navigation_parts.gd")
const PreludeLog := preload("res://formal/prelude_read_log.gd")
const Rows := preload("res://formal/navigation_row_archive.gd")
const ScriptTextFormat := preload("res://formal/script_text_format.gd")
const SCHEMA := "formal-navigation-history/4"
const PREVIOUS_SCHEMA := "formal-navigation-history/3"
const WHOLE_PART_SCHEMA := "formal-navigation-history/2"
const RUNTIME_PARTS := ["state", "stack", "event", "resume", "stage_entry_context",
	"lighting_state_v1", "stage_span_visit", "whole_upgrade_visit_v1", "approx_visit_v1"]
const PRESENTATION_PARTS := ["stage", "sounds", "ot_se_state", "ot_reference_g850",
	"ot_source_textbox", "ota_visual", "ot_chapter_voice"]
const LEGACY_SCHEMA := "formal-navigation-history/1"
const PREVIEW_LIMIT := 8
const EXPORTED_PREFIX_LIMIT := 4
const EXPORTED_TAIL_LIMIT := 4 * 1024 * 1024
const RECENT_READ_KEY := "recent_read_chapters_v1"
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
var _display_members: Dictionary = {}
var _display_cells: Dictionary = {}
var _prelude_lines: Dictionary = {}
var _prelude_live_marks: Dictionary = {}
var _prelude_log: PreludeLog
var _entry_available := Callable()
var _aya_01e_seen := false

const AYA_REJECT_BODY := "OTR:s03c_01d2.tob"
const AYA_SHARED_BODY := "OT:s03c_01e.sob"
const AYA_REJECT_REJOIN := "OTR:s03c_01d2.tob@TOB:4121:canon-OT:s03c_01e.sob"

var _chapter_directory: Chapters
var _layouts: Dictionary = {}
var _nodes: Dictionary = {}
var _edges: Dictionary = {}
var _edges_by_source: Dictionary = {}
var _visits: Dictionary = {}
var _traversed: Dictionary = {}
var _observed_pairs: Dictionary = {}
var _row_archive := Rows.new()
var _rows: Dictionary = {}
var _order: Array[String] = []
var _line_index := LineIndex.new()
var _recent_read_chapters := {}
var _frames: Dictionary = {}
var _frame_candidates: Dictionary = {}
var _parts := PartPool.new()
var _admitted_prefix: Dictionary = {}
# A few actual exports can prove a row/part count pair. Their block contents
# must still match the live archive; keeping an export cannot authorize a file.
var _exported_prefixes: Array[Dictionary] = []
var _pending: Dictionary = {}
var _misaki_pending := false
var _misaki_joined := false


var _prepare_preview := Callable()


# These positions are derived from admitted rows only. They follow the
# archive across a prepared handoff and are never serialized into a save.
class LineIndex:
	var last_node := ""
	var last_by_node := {}
	var steps := {}
	var np_by_epoch := {}


static func _index_line(lines: LineIndex, row: Dictionary, index: int) -> void:
	var node: String = row.node_id
	lines.last_node = node
	lines.last_by_node[node] = index
	if not lines.steps.has(node):
		lines.steps[node] = {}
	lines.steps[node][row.step] = index
	# The NP credits driver numbers only NP pages from the current epoch.
	if node.begins_with("NP:"):
		var identity := _line_identity(row.id)
		if identity.is_empty() or not identity[0] is String or identity[2] != node or identity[3] != row.step:
			return
		var pages: Dictionary = lines.np_by_epoch.get_or_add(identity[0], {})
		pages[row.id] = pages.size()


func _init(mode := "") -> void:
	progress_mode = Domain.active_mode() if mode.is_empty() else mode
	_prelude_traversals = PreludeTraversals.new(progress_mode)
	_prelude_log = PreludeLog.new(progress_mode)


func configure(directory: String, prepare_preview := Callable(), chapter_directory_path := "") -> bool:
	_prepare_preview = prepare_preview
	if catalog_ready:
		return true
	var selected: Chapters
	if not chapter_directory_path.is_empty():
		selected = Chapters.new()
		if not selected.load_file(chapter_directory_path):
			return false
	var view_override: Array = selected.views if selected != null else []
	var pending_nodes: Dictionary = selected.pending_nodes if selected != null else {}
	var source_views := []
	if not _flow.load_catalog(directory, view_override, pending_nodes, source_views):
		return false
	_chapter_directory = selected
	# Use this History's own validated catalog, including supplemental edges.
	# Reopening the JSON here could also mix two different file generations.
	for page: Dictionary in source_views:
		for placement: Dictionary in page["nodes"]:
			_add_member(placement["node_id"], page["id"])
	for row: Dictionary in _flow._nodes.values():
		_nodes[row["node_id"]] = row["scope"] == "selected"
	_edges = _flow._edges
	var candidates := _edges.values()
	for row: Dictionary in candidates:
		_index_edge(row)
	if _chapter_directory != null:
		for page: Dictionary in _chapter_directory.views:
			var page_id: String = page["id"]
			var ids := {}
			for placement: Dictionary in page["nodes"]:
				var id: String = placement["node_id"]
				_display_members[id] = [page_id]
				var cell := Vector2i(int(placement["column"]), int(placement["row"]))
				ids[cell] = id
			_display_cells[page_id] = ids
		candidates.append_array(_chapter_directory.layout_edges)
		_prelude_traversals.bind(_chapter_directory.layout_edges, _chapter_directory.picture_sources)
		prelude_traversals_ok = _prelude_traversals.load_saved()
	else:
		_display_members = _members
	# Preserve edge order within each page, including shared diagnostic nodes.
	var by_page := {}
	for edge: Dictionary in candidates:
		for page_id: String in _display_members.get(edge["from"], []):
			by_page.get_or_add(page_id, []).append(edge)
	for page: Dictionary in _flow._views.values():
		var page_id: String = page["id"]
		pages.append({"id": page_id, "label": ScriptTextFormat.ota_title(page["label"])})
		_layouts[page_id] = Layout.arrange(page["nodes"], by_page.get(page_id, []))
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
	var chapter: String = _chapter_directory.location(node_id, runtime).get("node_id", node_id) if _chapter_directory != null else node_id
	var row_id := JSON.stringify([epoch, visit_id, node_id, step])
	if _rows.has(row_id):
		_note_latest_read(chapter)
		return true
	var packed := _pack_bookmark(bookmark)
	if not _record_line(row_id, {"id": row_id, "node_id": node_id, "step": step,
		"segment": JSON.stringify([epoch, visit_id]), "speaker": speaker,
		"text": body, "bookmark": packed}):
		return false
	_note_latest_read(chapter)
	if _chapter_directory != null and _members.has(node_id) and not _visits.has(node_id):
		# A source engine may publish its first stable checkpoint at the
		# first fully displayed line. Preserve the actual visit snapshot.
		_record_visit(node_id, {"title": _chapter_directory.title(node_id, runtime), "bookmark": packed})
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
		if _chapter_directory != null:
			var id: String = _display_cells[page_id][cell]
			_set_product_slot(slot, id)
		if not slot["locked"] and slot.get("preview_read", true):
			visible_slots[slot["node_id"]] = slot["slot_id"]
	if _chapter_directory != null:
		var readable_tokens := {}
		for token: String in visible_slots.values():
			readable_tokens[token] = true
		projection["links"] = projection["links"].filter(func(link: Dictionary) -> bool:
			return readable_tokens.has(link["from_slot"]) and readable_tokens.has(link["to_slot"]))
	projection["primary_column"] = layout["primary_column"]
	var cross_links: Array[Dictionary] = []
	var duplicate_links: Dictionary = {}
	for link: Dictionary in projection["links"]:
		duplicate_links[JSON.stringify([link["from_slot"], link["to_slot"]])] = true
	for occurrence: Array in _route_occurrences():
		var from_id: String = occurrence[0]
		var to_id: Variant = occurrence[1]
		if (not visible_slots.has(from_id) or not _visits.has(to_id)
				or (_chapter_directory != null and not _frames.has(to_id))):
			continue
		if visible_slots.has(to_id):
			var link := {"from_slot": visible_slots[from_id], "to_slot": visible_slots[to_id]}
			var identity := JSON.stringify([link["from_slot"], link["to_slot"]])
			if not duplicate_links.has(identity):
				duplicate_links[identity] = true
				projection["links"].append(link)
			continue
		for target_page: String in _display_members.get(to_id, []):
			var identity := JSON.stringify([from_id, to_id, target_page])
			if duplicate_links.has(identity):
				continue
			duplicate_links[identity] = true
			cross_links.append({"from_slot": visible_slots[from_id], "to_page": target_page, "to_node": to_id})
	if page_id == "prelude" and _chapter_directory != null:
		for pair: Array in _prelude_traversals.earned_pairs():
			if not visible_slots.has(pair[0]) or not visible_slots.has(pair[1]):
				continue
			var from_slot: String = visible_slots[pair[0]]
			var to_slot: String = visible_slots[pair[1]]
			if not duplicate_links.has(JSON.stringify([from_slot, to_slot])):
				projection["links"].append({"from_slot": from_slot, "to_slot": to_slot})
	projection["cross_links"] = cross_links
	return projection


func _route_occurrences() -> Array:
	var occurrences: Array = _observed_pairs.values()
	for edge_id: String in _traversed:
		var edge: Dictionary = _edges[edge_id]
		occurrences.append([edge["from"], edge["to"]])
	if _misaki_joined:
		occurrences.append([MISAKI_START, MISAKI_ENTRY])
	if _aya_01e_seen:
		occurrences.append([AYA_REJECT_BODY, AYA_SHARED_BODY])
	return occurrences


func route_traversal_index() -> Dictionary:
	var result := {}
	for occurrence: Array in _route_occurrences() + _prelude_traversals.earned_pairs():
		if occurrence[1] is String:
			result.get_or_add(occurrence[0], {})[occurrence[1]] = true
	return result


func has_route_edge(edge_id: String) -> bool:
	return _traversed.has(edge_id)


func route_slot(id: String) -> Dictionary:
	var slot := {}
	_set_product_slot(slot, id)
	return slot


func route_canonical_page(id: String) -> String:
	return _chapter_directory.location(id).get("page", "")


func bind_entry_availability(check: Callable) -> void:
	_entry_available = check


func entry_by_id(id: String) -> Dictionary:
	return _chapter_directory.entries_by_id.get(id, {}).duplicate(false) if _chapter_directory != null else {}


func note_aya_01e_body(epoch_id: String, previous: Dictionary, current: Dictionary) -> bool:
	if _chapter_directory == null or _aya_01e_seen or not _is_current(epoch_id) \
			or scene_id(previous) != AYA_REJECT_BODY or scene_id(current) != AYA_SHARED_BODY \
			or previous.get("step") != AYA_REJECT_REJOIN or current.get("flow_aya_01e") != AYA_REJECT_REJOIN \
			or not _visits.has(AYA_REJECT_BODY) or not _visits.has(AYA_SHARED_BODY):
		return false
	_aya_01e_seen = true
	return true


func _set_product_slot(slot: Dictionary, id: String) -> void:
	var read: bool = _frames.has(id) or _prelude_lines.has(id) or _prelude_log.has_node(id)
	var route: Dictionary = _chapter_directory.entries_by_node.get(id, {})
	var may_enter: bool = not route.is_empty() and _entry_available.is_valid() and _entry_available.call(route)
	if not read and not may_enter:
		for key in ["node_id", "title", "can_jump", "preview_key"]:
			slot.erase(key)
		slot["locked"] = true
		return
	slot["locked"] = false
	slot["node_id"] = id
	slot["title"] = _chapter_directory.title(id)
	slot["preview_read"] = read
	var stored: bool = _prelude_log.has_node_checkpoint(id)
	slot["can_jump"] = read and (_visits.has(id) or _prelude_live_marks.has(id) or stored)
	if stored:
		slot["stored_prelude"] = true
	elif _prelude_live_marks.has(id):
		slot["live_prelude"] = true
	elif may_enter:
		slot["entry_id"] = route["id"]


func note_prelude_read(reference: Dictionary, view: Dictionary, mark: Dictionary) -> bool:
	var id := scene_id(reference)
	if _chapter_directory == null \
			or not reference.get("step") is String or reference["step"].is_empty() \
			or not view.get("text") is String or view["text"].is_empty() \
			or not view.get("speaker", "") is String or not view.get("epoch") is String \
			or view["epoch"].is_empty() or not view.get("visit_id") is String or view["visit_id"].is_empty():
		return false
	if not InternalRead.label(id).is_empty():
		_prelude_log.note(reference, view, "")
		return false
	if not _chapter_directory.pending_nodes.has(id):
		return false
	_prelude_log.note(reference, view, _chapter_directory.picture_sources.get(id, ""))
	_note_latest_read(id)
	_prelude_traversals.note_read(reference, view)
	var frames: Array = _prelude_lines.get(id, [])
	var picture: Variant = view.get("picture")
	var has_picture := PreludePicture.valid(picture, reference, _chapter_directory.picture_sources.get(id, ""))
	if not mark.is_empty() and mark.get("epoch") == view["epoch"] and mark.get("reference") == reference:
		_prelude_live_marks[id] = mark.duplicate(true)
	for frame: Dictionary in frames:
		if frame["reference"] == reference:
			if has_picture and not frame.has("picture") and frame["text"] == view["text"] and frame["speaker"] == view.get("speaker", ""):
				frame["picture"] = picture.duplicate(true)
				return true
			return false
	if frames.size() >= PREVIEW_LIMIT:
		var incomplete := frames.find_custom(func(stored: Dictionary) -> bool: return not stored.has("picture"))
		if not has_picture or incomplete < 0:
			return false
		frames.remove_at(incomplete)
	var frame := {"reference": reference.duplicate(false), "speaker": view.get("speaker", ""),
		"text": view["text"]}
	if has_picture:
		frame["picture"] = picture.duplicate(true)
	frames.append(frame)
	_prelude_lines[id] = frames
	return true


func prelude_frame_needed(reference: Dictionary) -> bool:
	var id := scene_id(reference)
	if _chapter_directory == null or not _chapter_directory.picture_sources.has(id):
		return false
	var frames: Array = _prelude_lines.get(id, [])
	for frame: Dictionary in frames:
		if frame["reference"] == reference:
			return not frame.has("picture")
	return frames.size() < PREVIEW_LIMIT or frames.any(func(stored: Dictionary) -> bool: return not stored.has("picture"))


func prelude_live_mark_needed(reference: Dictionary) -> bool:
	var id := scene_id(reference)
	return (_chapter_directory != null and _chapter_directory.pending_nodes.has(id)
		and not _prelude_live_marks.has(id))


func clear_prelude_tickets() -> void:
	_prelude_live_marks.clear()
	_prelude_traversals.reset_visit()


func note_prelude_named_handoff(receipt: Dictionary) -> void:
	_prelude_traversals.note_handoff(receipt)


func reset_prelude_traversal() -> void:
	_prelude_traversals.reset_visit()


func prelude_traversal_count() -> int:
	return _prelude_traversals.count()


func flush_prelude_traversals() -> bool:
	return _prelude_traversals.flush()


func prelude_read_archive() -> Dictionary:
	return _prelude_lines.duplicate(true)


func put_prelude_read_archive(archive: Dictionary) -> bool:
	if _chapter_directory == null:
		return archive.is_empty()
	var valid := true
	for id: Variant in archive:
		if not id is String or not _chapter_directory.pending_nodes.has(id) or not archive[id] is Array:
			valid = false
			continue
		var existing: Array = _prelude_lines.get(id, [])
		for frame: Variant in archive[id]:
			if existing.size() >= PREVIEW_LIMIT:
				valid = false
				break
			if not frame is Dictionary or not frame.get("reference") is Dictionary \
					or scene_id(frame["reference"]) != id or not frame.reference.get("step") is String \
					or not frame.get("speaker") is String or not frame.get("text") is String \
					or frame["text"].is_empty():
				valid = false
				continue
			var reference: Dictionary = frame["reference"]
			if existing.any(func(item: Dictionary) -> bool: return item["reference"] == reference):
				valid = false
				continue
			var row := {"reference": reference.duplicate(false), "speaker": frame["speaker"], "text": frame["text"]}
			if PreludePicture.valid(frame.get("picture"), reference, _chapter_directory.picture_sources.get(id, "")):
				row["picture"] = frame["picture"].duplicate(true)
			elif frame.has("picture"):
				valid = false
			existing.append(row)
		if not existing.is_empty():
			_prelude_lines[id] = existing
	return valid


func load_prelude_log() -> bool:
	return _chapter_directory == null or _prelude_log.load_records(_chapter_directory.picture_sources)


func flush_prelude_log() -> bool:
	return _prelude_log.flush()


func prelude_log_size() -> int:
	return _prelude_log.size()


func prelude_log_entry(index: int, with_title := true, locked := Callable()) -> Dictionary:
	var row: Dictionary = _prelude_log.entry(index)
	if row.is_empty():
		return row
	var scene: String = row.node_id.trim_prefix("Prelude:")
	var ref := {"source": "Prelude", "scene": scene, "step": row.step}
	if locked.is_valid() and locked.call(ref):
		return {"age_locked": true}
	var display := ScriptTextFormat.history_line(ref, row)
	if display.is_empty():
		return {}
	row.merge(display, true)
	row["favorite_key"] = JSON.stringify(["prelude-intake", "Prelude", scene, row.step])
	if with_title and _chapter_directory != null:
		var title := InternalRead.label(row.node_id)
		row["title"] = _chapter_directory.title(row.node_id) if title.is_empty() else title
	return row


func prelude_stored_node(id: String) -> Dictionary:
	if _chapter_directory == null:
		return {}
	return _prelude_log.node_checkpoint(id, _chapter_directory.picture_sources.get(id, ""))


func prelude_stored_line(id: String, for_voice := false) -> Dictionary:
	var ref := _prelude_log.line_reference(id)
	if _chapter_directory == null or ref.is_empty():
		return {}
	return _prelude_log.line_checkpoint(id, _chapter_directory.picture_sources.get(scene_id(ref), ""), for_voice)


func prelude_entry_for_row(row: int) -> Dictionary:
	if _chapter_directory != null:
		for entry: Dictionary in _chapter_directory.entries_by_id.values():
			if entry.get("kind") == "prelude" and entry.get("row") == row:
				return entry.duplicate(false)
	return {}


func prelude_live_mark(id: String) -> Dictionary:
	return _prelude_live_marks.get(id, {}).duplicate(true)


func has_chapter_directory() -> bool:
	return _chapter_directory != null


func chapter_title(node_id: String) -> String:
	return _chapter_directory.title(node_id) if _chapter_directory != null else ""


func display_location(reference: Dictionary, runtime: Dictionary) -> Dictionary:
	if _chapter_directory == null:
		return {}
	return _chapter_directory.location(scene_id(reference), runtime)


func history_size() -> int:
	return _order.size()


func was_line_read(ref: Dictionary) -> bool:
	var node := scene_id(ref)
	var step: Variant = ref.get("step")
	if node.is_empty() or not step is String or step.is_empty():
		return false
	if ref.source == "Prelude":
		# Prelude records also need a matching manuscript row. Check only
		# visits to this line, including older visits with valid text.
		for index: int in _prelude_log.line_positions(node, step):
			if not prelude_log_entry(index, false).is_empty():
				return true
		return false
	return _line_index.steps.get(node, {}).has(step)


func np_page_index(event_epoch: String, id: String) -> int:
	return _line_index.np_by_epoch.get(event_epoch, {}).get(id, -1)


func _note_latest_read(node: String) -> void:
	if node.is_empty():
		return
	_recent_read_chapters.erase(node)
	_recent_read_chapters[node] = true


func latest_read_chapter(candidates: Dictionary) -> String:
	if candidates.is_empty():
		return ""
	var recent := _recent_read_chapters.keys()
	recent.reverse()
	for node: String in recent:
		if candidates.has(node) and (_frames.has(node) or _prelude_lines.has(node) or _prelude_log.has_node(node)):
			return node
	# Old progress has no common clock. Keep formal rows ahead of Prelude
	# without parsing every line ID or decompressing the Prelude archive.
	if candidates.has(_line_index.last_node) and _frames.has(_line_index.last_node):
		return _line_index.last_node
	var latest := -1
	var chapter := ""
	for node: String in candidates:
		var index: int = _line_index.last_by_node.get(node, -1)
		if index > latest and _frames.has(node):
			latest = index
			chapter = node
	if latest >= 0:
		return chapter
	for node: String in candidates:
		var index := _prelude_log.last_index(node)
		if index > latest:
			latest = index
			chapter = node
	return chapter


func log_entry(index: int, with_title := true, locked := Callable()) -> Dictionary:
	if index < 0 or index >= _order.size():
		return {}
	var row: Dictionary = _row_archive.row(index)
	if row.get("id") != _order[index]:
		return {}
	var node_id: String = row["node_id"]
	var saved: Dictionary = row.bookmark.runtime
	var ref: Dictionary = saved.reference
	# Older archives can contain opaque or stale IDs. Check the validated
	# bookmark before asking the manuscript for any text, speaker or title.
	if locked.is_valid() and locked.call(ref):
		return {"age_locked": true}
	var display := ScriptTextFormat.history_line(ref, row)
	if display.is_empty():
		return {}
	display["id"] = row.id
	display["favorite_key"] = JSON.stringify([row.bookmark.get("product", saved.get("product_id", "")), ref.source, ref.scene, row.step])
	if not with_title:
		return display
	var title: String = _visits.get(node_id, {}).get("title", node_id)
	if _chapter_directory != null:
		var runtime: Dictionary = {}
		if _chapter_directory.ordinary_children.has(node_id):
			runtime = _live_bookmark(row["bookmark"]).get("runtime", {})
		title = _chapter_directory.title(node_id, runtime)
	display["node_id"] = node_id
	display["title"] = ScriptTextFormat.revised_ot_title(title)
	return display


func log_row_id(index: int) -> String:
	return _order[index] if index >= 0 and index < _order.size() else ""


func has_prelude_line(id: String) -> bool:
	return _prelude_log.contains(id)


func log_reference(id: String, prelude: bool) -> Dictionary:
	if prelude:
		return _prelude_log.line_reference(id)
	var row := _row_archive.row(_rows.get(id, -1))
	if row.get("id") != id:
		return {}
	var ref: Dictionary = row.bookmark.runtime.reference
	return {"source": ref.source, "scene": ref.scene, "step": ref.step}


func preview_frames(node_id: String) -> Array:
	if _prelude_lines.has(node_id):
		var captured: Array = _prelude_lines[node_id].filter(func(frame: Dictionary) -> bool: return frame.has("picture"))
		return captured.duplicate(true)
	if not _visits.has(node_id):
		return []
	var saved: Array = _frames.get(node_id, {}).get("frames", [])
	return saved.duplicate()


func prepare_preview_frame(saved: Dictionary) -> Dictionary:
	if not saved.has("row_id"):
		var source := String(saved.get("reference", {}).get("source", ""))
		if source == "Prelude":
			var shown := ScriptTextFormat.history_line(saved.reference, saved)
			return {} if shown.is_empty() else saved.merged(shown, true)
		return saved
	var row: Dictionary = _row_archive.row(_rows.get(saved["row_id"], -1))
	var bookmark := _live_bookmark(row.get("bookmark", {}))
	if bookmark.is_empty():
		return {}
	var runtime: Dictionary = bookmark["runtime"]
	var presentation: Dictionary = bookmark["presentation"]
	if _prepare_preview.is_valid():
		var prepared: Dictionary = _prepare_preview.call(runtime, presentation)
		if prepared.has("failure") or prepared.get("status") == "zz04_legacy_retained_unproved_owner":
			return {}
		presentation = prepared["presentation"]
	var reference: Dictionary = runtime.get("reference", {})
	var display := ScriptTextFormat.history_line(reference, row)
	if display.is_empty():
		return {}
	return display.merged({"step": saved["step"], "reference": reference.duplicate(false), "presentation": presentation})


func request_node(node_id: String) -> bool:
	if _chapter_directory != null and not _frames.has(node_id):
		return false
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


# Inspect one already-recorded line without changing the current jump request.
func read_confirmed_line_bookmark(row_id: String, for_voice := false) -> Dictionary:
	var index: Variant = _rows.get(row_id)
	if not index is int or index < 0 or index >= _order.size() or _order[index] != row_id:
		return {}
	var row: Dictionary = _row_archive.row(index)
	if row.get("id") != row_id or not row.get("bookmark") is Dictionary:
		return {}
	if for_voice:
		return _verify_line_bookmark(row_id, row, _voice_bookmark(row["bookmark"]), false)
	return _verify_line_bookmark(row_id, row, _live_bookmark(row["bookmark"]))


func _verify_line_bookmark(row_id: String, row: Dictionary, bookmark: Dictionary, copy := true) -> Dictionary:
	if bookmark.is_empty():
		return {}
	var identity := _line_identity(row_id)
	if identity.is_empty() or row.get("id") != row_id \
			or row.get("node_id") != identity[2] or row.get("step") != identity[3]:
		return {}
	if not _matching_bookmark(bookmark, row["node_id"]):
		return {}
	var runtime: Dictionary = bookmark["runtime"]
	if runtime.get("epoch") != identity[0] or runtime.get("visit_id") != identity[1] \
			or not _matching_line(runtime, row["step"], row["text"]):
		return {}
	if not copy:
		return bookmark
	bookmark = bookmark.duplicate(true)
	bookmark["line"] = {"text": row["text"], "speaker": row["speaker"],
		"node_id": row["node_id"], "step": row["step"]}
	return bookmark


static func _line_identity(id: String) -> Array:
	# A legacy identifier can be opaque. An invalid key must not emit a
	# parser error for every attempt to look up a voice or preview.
	var parser := JSON.new()
	if parser.parse(id) != OK or not parser.data is Array or parser.data.size() != 4:
		return []
	return parser.data


func confirm() -> Dictionary:
	var pending := _pending
	_pending = {}
	if pending.is_empty() or pending["epoch"] != epoch:
		return {}
	if pending.has("row_id"):
		var row: Dictionary = _row_archive.row(_rows.get(pending["row_id"], -1))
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
	var rows: Variant = _row_archive.for_storage() if for_storage else _row_archive.materialize()
	var saved := {"schema": SCHEMA if for_storage else PREVIOUS_SCHEMA, "visits": _visits.duplicate(true),
		"traversed": _traversed.keys(), "observed_pairs": _observed_pairs.values().duplicate(true),
		"rows": rows, "parts": _parts.export_blocks(), "misaki_joined": _misaki_joined,
		"aya_01e_seen": _aya_01e_seen}
	if not _recent_read_chapters.is_empty():
		saved[RECENT_READ_KEY] = _recent_read_chapters.keys()
	if for_storage:
		_remember_exported_prefix(saved)
	return saved


func _remember_exported_prefix(saved: Dictionary) -> void:
	if (_admitted_prefix.is_empty() or not saved.rows is Dictionary or not saved.parts is Dictionary
			or saved.rows.blocks.is_empty()):
		return
	var metadata := _export_metadata(saved)
	if metadata.is_empty():
		return
	var counts := [saved.rows.count, saved.parts.count]
	var owners := [_row_archive.get_instance_id(), _parts._prefix.get_instance_id()]
	for prior: Dictionary in _exported_prefixes:
		if prior.counts == counts and prior.owners == owners and prior.metadata == metadata:
			return
	var row_tail := _export_tail(saved.rows.blocks)
	var part_tail := _export_tail(saved.parts.blocks)
	if row_tail.is_empty() or part_tail.is_empty():
		return
	_exported_prefixes.append({"counts": counts, "owners": owners, "metadata": metadata,
		"row_tail": row_tail, "part_tail": part_tail})
	if _exported_prefixes.size() > EXPORTED_PREFIX_LIMIT:
		_exported_prefixes.pop_front()


static func _export_metadata(saved: Dictionary) -> PackedByteArray:
	# These are the fields History consumes. Navigation validates choice marks separately.
	return _export_digest(var_to_bytes([saved.get("visits"), saved.get("traversed"), saved.get("observed_pairs", []),
		saved.get("misaki_joined", false), saved.get("aya_01e_seen", false)]))


static func _export_digest(bytes: PackedByteArray) -> PackedByteArray:
	var context := HashingContext.new()
	if bytes.is_empty() or context.start(HashingContext.HASH_SHA256) != OK or context.update(bytes) != OK:
		return PackedByteArray()
	return context.finish()


static func _export_tail(blocks: Array) -> Array:
	if blocks.is_empty():
		return [0]
	var block: Dictionary = blocks.back()
	var bytes: PackedByteArray = block.bytes
	if bytes.is_empty() or bytes.size() > EXPORTED_TAIL_LIMIT:
		return []
	var digest := _export_digest(bytes)
	return [blocks.size(), block.count, block.decoded_bytes, digest] if digest.size() == 32 else []


static func _matches_exported_blocks(incoming: Array, sealed: Array, tail: Array) -> bool:
	if incoming.size() != tail[0] or incoming.size() > sealed.size() + 1:
		return false
	# All but the terminal block were already sealed at export. The terminal
	# block may have grown or sealed since, so compare its original signature.
	for index in range(incoming.size() - 1):
		var block: Dictionary = incoming[index]
		var old: Dictionary = sealed[index]
		if block.count != old.count or block.decoded_bytes != old.decoded_bytes or block.bytes != old.bytes:
			return false
	return _export_tail(incoming) == tail


func _matches_exported_prefix(saved: Dictionary, rows: RefCounted, parts: PartPool.PackedBlockSet) -> bool:
	if _admitted_prefix.is_empty() or _exported_prefixes.is_empty() or not saved.get("rows") is Dictionary:
		return false
	if rows.size() > _row_archive.size() or parts.count > _parts.size():
		return false
	var counts := [rows.size(), parts.count]
	var owners := [_row_archive.get_instance_id(), _parts._prefix.get_instance_id()]
	for candidate: Dictionary in _exported_prefixes:
		if (candidate.counts == counts and candidate.owners == owners and candidate.metadata == _export_metadata(saved)
				and _matches_exported_blocks(rows._blocks, _row_archive._blocks, candidate.row_tail)
				and _matches_exported_blocks(parts.blocks, _parts._prefix.blocks, candidate.part_tail)):
			return true
	return false


func import_history(saved: Dictionary) -> bool:
	var plan := prepare_history(saved)
	if plan.is_empty():
		return false
	commit_prepared_history(plan)
	return true


func prepare_history(saved: Dictionary, wanted_line_id := "", remember_verified_rows := false,
		integrity := {}) -> Dictionary:
	# Storage uses the integrity marker only for failures within the packed data.
	# Navigation can still decline a readable history based on the current catalog.
	if not catalog_ready:
		return {}
	if saved.is_empty():
		return {"empty": true}
	var schema: Variant = saved.get("schema")
	if schema not in [SCHEMA, PREVIOUS_SCHEMA, WHOLE_PART_SCHEMA, LEGACY_SCHEMA]:
		return {}
	var visits: Variant = saved.get("visits")
	var transitions: Variant = saved.get("traversed")
	var pairs: Variant = saved.get("observed_pairs", [])
	var rows: RefCounted = Rows.open(saved.get("rows"), remember_verified_rows)
	var compact: bool = schema in [SCHEMA, PREVIOUS_SCHEMA]
	var parts: Variant = saved.get("parts", []) if schema != LEGACY_SCHEMA else []
	var joined: Variant = saved.get("misaki_joined", false)
	var aya_seen: Variant = saved.get("aya_01e_seen", false)
	var recent: Variant = saved.get(RECENT_READ_KEY, [])
	if not recent is Array or recent.size() > _display_members.size():
		recent = []
	if not aya_seen is bool:
		return {}
	if (not visits is Dictionary or not transitions is Array or not pairs is Array
			or rows == null or not joined is bool):
		return {}
	var block_index := {}
	var values: Array
	var part_reader: PartPool.PackedBlockSet
	var required_parts := PackedByteArray()
	var line_texts := {}
	if compact and parts is Dictionary:
		part_reader = PartPool.PackedBlockSet.new()
		if not part_reader.open(parts):
			integrity["corrupt"] = true
			return {}
	else:
		if not parts is Array or (compact and not PartPool.validate(parts)):
			integrity["corrupt"] = true
			return {}
		values = PartPool.shallow_values(parts) if compact else parts
	var adopt_blocks := part_reader != null and _parts.size() == 0
	if joined and (not visits.has(MISAKI_START) or not visits.has(MISAKI_ENTRY)
			or not transitions.has(MISAKI_FIRST_EDGE) or not transitions.has(MISAKI_SECOND_EDGE)):
		return {}
	if aya_seen and (not visits.has(AYA_REJECT_BODY) or not visits.has(AYA_SHARED_BODY)):
		return {}
	if part_reader != null:
		if (schema == SCHEMA and wanted_line_id.is_empty() and not remember_verified_rows
				and (_matches_admitted_prefix(rows, part_reader, visits, transitions, pairs, joined, aya_seen)
					or _matches_exported_prefix(saved, rows, part_reader))):
			return {"retained_prefix": self, "unique_rows": true, "visits": visits.duplicate(true),
				"transitions": transitions.duplicate(false), "pairs": pairs.duplicate(true),
				"rows": rows, "compact": true, "parts": part_reader, "values": [],
				"joined": joined, "adopt_blocks": false, "prepared_line_bookmark": {}, "aya_01e_seen": aya_seen,
				RECENT_READ_KEY: recent.duplicate()}
		if required_parts.resize(part_reader.count) != OK:
			return {}
	var certify_prefix: bool = (remember_verified_rows and schema == SCHEMA and saved.get("rows") is Dictionary
		and adopt_blocks and epoch.is_empty())
	var visit_proof := {}
	if certify_prefix:
		visits = visits.duplicate(true)
		transitions = transitions.duplicate(true)
		pairs = pairs.duplicate(true)
	for node_id: Variant in visits:
		var visit: Variant = visits[node_id]
		if not node_id is String or not _members.has(node_id) or not visit is Dictionary:
			return {}
		if not visit.get("title") is String:
			return {}
		var bookmark: Variant = visit.get("bookmark")
		if part_reader != null:
			var limit := _require_packed_bookmark(bookmark, node_id, required_parts, integrity)
			if limit < 0:
				return {}
			if certify_prefix:
				visit_proof[node_id] = [var_to_bytes(visit), limit]
		elif not _matching_bookmark(_unpack_bookmark(bookmark, values), node_id):
			return {}
	for edge_id: Variant in transitions:
		if not edge_id is String or not _edges.has(edge_id):
			return {}
	for pair: Variant in pairs:
		if (not pair is Array or pair.size() != 2 or not pair[0] is String or not pair[1] is String
				or _edges_by_source.get(pair[0], {}).get(pair[1], []).size() < 2):
			return {}
	var first_row_by_id := {}
	var unique_rows := true
	var requested_row := {}
	var stage_row_index := adopt_blocks and _rows.is_empty() and _frames.is_empty() and _frame_candidates.is_empty()
	var archived_order: Array[String] = []
	var archived_lines := LineIndex.new()
	var archived_frames := {}
	var archived_candidates := {}
	var row_ends: PackedInt32Array = rows.sealed_block_ends() if certify_prefix else PackedInt32Array()
	var row_part_limits := PackedInt32Array()
	var row_part_limit := 0
	for index in rows.size():
		var row: Dictionary = rows.row(index)
		if part_reader != null:
			var limit := _require_packed_row(row, required_parts, line_texts, integrity)
			if limit < 0:
				return {}
			if certify_prefix:
				row_part_limit = maxi(row_part_limit, limit)
				if index + 1 == row_ends[row_part_limits.size()]:
					row_part_limits.append(row_part_limit)
		elif not _validate_row(row, values):
			return {}
		var id: String = row.id
		if id == wanted_line_id and requested_row.is_empty():
			requested_row = row
		if first_row_by_id.has(id):
			unique_rows = false
			if stage_row_index:
				stage_row_index = false
				archived_order.clear()
				archived_lines = null
				archived_frames.clear()
				archived_candidates.clear()
		else:
			first_row_by_id[id] = index
			if stage_row_index:
				archived_order.append(id)
				_index_line(archived_lines, row, index)
				_record_preview(archived_frames, archived_candidates, id, row)
	rows.finish_verification()
	if part_reader != null:
		# The row pass records only the checks that depend on a packed part.
		# Resolve them during the complete part-block validation pass.
		var scan := PartPool.validate_history_blocks(part_reader, required_parts, line_texts,
			adopt_blocks, remember_verified_rows)
		if scan.is_empty():
			integrity["corrupt"] = true
			return {}
		parts = part_reader
		block_index = scan.buckets
	var prepared_line := {}
	if not requested_row.is_empty():
		var checkpoint: Dictionary
		if compact:
			var cache := {}
			var part := func(index: int) -> Variant: return PartPool.part(parts, index, cache)
			checkpoint = _unpack_with(requested_row["bookmark"], part)
		else:
			checkpoint = _unpack_bookmark(requested_row["bookmark"], values)
		prepared_line = _verify_line_bookmark(wanted_line_id, requested_row, checkpoint)

	var plan := {"unique_rows": unique_rows, "visits": visits, "transitions": transitions, "pairs": pairs, "rows": rows,
		"compact": compact, "parts": parts, "values": [] if compact else values, "joined": joined,
		"adopt_blocks": adopt_blocks, "block_index": block_index, "prepared_line_bookmark": prepared_line,
		"aya_01e_seen": aya_seen, RECENT_READ_KEY: recent.duplicate()}
	if stage_row_index:
		plan.row_index = {"archive": rows, "by_id": first_row_by_id, "order": archived_order,
			"lines": archived_lines, "frames": archived_frames, "candidates": archived_candidates}
		if certify_prefix:
			plan.admitted_prefix = {"rows": rows.sealed_blocks(), "row_part_limits": row_part_limits,
				"parts": part_reader.blocks.duplicate(true), "visits": visit_proof}
	return plan


func _matches_admitted_prefix(rows: RefCounted, parts: PartPool.PackedBlockSet, visits: Dictionary,
		transitions: Array, pairs: Array, joined: bool, aya_seen: bool) -> bool:
	if (_admitted_prefix.is_empty() or (joined and not _misaki_joined) or (aya_seen and not _aya_01e_seen)
			or not rows.matches_sealed_prefix(_admitted_prefix.rows) or not parts.matches_block_prefix(_admitted_prefix.parts)):
		return false
	# A shorter part prefix still needs every absolute part ID used by the
	# admitted rows and visits included in this slot.
	if parts.count < _admitted_prefix.row_part_limits[rows.sealed_block_ends().size() - 1]:
		return false
	for id: Variant in visits:
		if not id is String or not _visits.has(id) or not _admitted_prefix.visits.has(id) or not visits[id] is Dictionary:
			return false
		var proof: Array = _admitted_prefix.visits[id]
		if parts.count < proof[1] or proof[0].is_empty() or proof[0] != var_to_bytes(visits[id]):
			return false
	for id: Variant in transitions:
		if not id is String or not _edges.has(id) or not _traversed.has(id):
			return false
	for pair: Variant in pairs:
		if (not pair is Array or pair.size() != 2 or not pair[0] is String or not pair[1] is String
				or _edges_by_source.get(pair[0], {}).get(pair[1], []).size() < 2
				or not _observed_pairs.has(JSON.stringify(pair))):
			return false
	return true


func commit_prepared_history(plan: Dictionary) -> void:
	if plan.get("empty") == true:
		return
	if _recent_read_chapters.is_empty():
		for node: Variant in plan.get(RECENT_READ_KEY, []):
			if node is String and _display_members.has(node):
				_note_latest_read(node)
	if (plan.get("retained_prefix") == self and not _admitted_prefix.is_empty()
			and not plan.has("verified_row_repair")):
		_misaki_pending = false
		cancel()
		return
	var visits: Dictionary = plan.visits
	var transitions: Array = plan.transitions
	var pairs: Array = plan.pairs
	var rows: RefCounted = plan.rows
	var compact: bool = plan.compact
	var parts: Variant = plan.parts
	var values: Array = plan.values
	var joined: bool = plan.joined
	_aya_01e_seen = _aya_01e_seen or plan.get("aya_01e_seen") == true
	var ids := PackedInt32Array()
	var adopt_parts: bool = compact and plan.adopt_blocks and _parts.size() == 0
	if compact:
		if adopt_parts:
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
	var adopt_rows: bool = compact and ids.is_empty() and _rows.is_empty() and plan.get("unique_rows") == true
	var row_index: Dictionary = plan.get("row_index", {})
	if adopt_rows:
		_row_archive = rows
	if (adopt_rows and row_index.get("archive") == rows and _frames.is_empty() and _frame_candidates.is_empty()
			and not plan.has("verified_row_repair")):
		_rows = row_index.by_id
		_order = row_index.order
		_line_index = row_index.lines
		_frames = row_index.frames
		_frame_candidates = row_index.candidates
		if adopt_parts and plan.has("admitted_prefix"):
			_admitted_prefix = plan.admitted_prefix.duplicate(true)
	else:
		for index in rows.size():
			var row: Dictionary = rows.row(index)
			if not _rows.has(row["id"]):
				if adopt_rows:
					_record_line(row["id"], row, index)
				else:
					var local := row.duplicate(false)
					local["bookmark"] = _import_bookmark(row["bookmark"], values, compact, ids)
					_record_line(row["id"], local)
	rows.clear_cache()
	# A slot can carry proof that one already-read row needs a source
	# correction. Its source adapter must independently admit the live row.
	var repair: Dictionary = plan.get("verified_row_repair", {})
	var repair_id: String = repair.get("id", "")
	var apply: Callable = repair.get("apply", Callable())
	if not repair_id.is_empty() and apply.is_valid() and _rows.has(repair_id):
		var prior: Dictionary = _row_archive.row(_rows[repair_id])
		var corrected: Dictionary = apply.call(_live_bookmark(prior["bookmark"]))
		if not corrected.is_empty() and _row_archive.replace_row(_rows[repair_id],
				prior.merged({"bookmark": _pack_bookmark(corrected)}, true)):
			_admitted_prefix.clear()
			_exported_prefixes.clear()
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


func _record_line(row_id: String, row: Dictionary, index := -1) -> bool:
	if index == -1:
		index = _row_archive.size()
		if not _row_archive.append(row):
			push_error("Cannot retain the read line in the navigation archive")
			return false
	_rows[row_id] = index
	_order.append(row_id)
	_index_line(_line_index, row, index)
	_record_preview(_frames, _frame_candidates, row_id, row)
	return true


static func _record_preview(best_frames: Dictionary, candidates: Dictionary, row_id: String, row: Dictionary) -> void:
	var node_id: String = row["node_id"]
	if best_frames.get(node_id, {}).get("frames", []).size() >= PREVIEW_LIMIT:
		candidates.erase(node_id)
		return
	var segment: String = row.get("segment", "")
	if segment.is_empty():
		var legacy_key := _line_identity(row_id)
		if not legacy_key.is_empty():
			segment = JSON.stringify(legacy_key.slice(0, 2))
	var candidate: Dictionary = candidates.get(node_id, {})
	if candidate.is_empty() or candidate["segment"] != segment:
		candidate = {"segment": segment, "frames": []}
		candidates[node_id] = candidate
	var frames: Array = candidate["frames"]
	for frame: Dictionary in frames:
		if frame["step"] == row["step"]:
			return
	frames.append({"step": row["step"], "speaker": row["speaker"], "text": row["text"],
		"row_id": row_id})
	if frames.size() > best_frames.get(node_id, {}).get("frames", []).size():
		best_frames[node_id] = candidate


func _valid_row_fields(row: Dictionary) -> bool:
	return _valid_row_shape(row) and _nodes.get(row.node_id, false)


static func _valid_row_shape(row: Dictionary) -> bool:
	for field in ["id", "node_id", "step", "speaker", "text"]:
		if not row.get(field) is String:
			return false
	return (not row.id.is_empty() and not row.step.is_empty() and not row.text.is_empty()
		and row.get("segment", "") is String)


func _validate_row(row: Dictionary, parts: Array) -> bool:
	if not _valid_row_fields(row):
		return false
	var bookmark := _unpack_bookmark(row.get("bookmark"), parts)
	return _matching_bookmark(bookmark, row.node_id) and _matching_line(bookmark.runtime, row.step, row.text)


func _require_packed_row(row: Dictionary, requirements: PackedByteArray, line_texts: Dictionary,
		integrity: Dictionary) -> int:
	if not _valid_row_shape(row):
		integrity["corrupt"] = true
		return -1
	if not _nodes.get(row.node_id, false):
		return -1
	var limit := _require_packed_bookmark(row.get("bookmark"), row.node_id, requirements, integrity)
	if limit < 0:
		return -1
	var runtime: Dictionary = row.bookmark.runtime
	var event: Variant = runtime.get("event")
	if not event is int:
		if not _matching_line(runtime, row.step, row.text):
			integrity["corrupt"] = true
			return -1
		return limit
	if runtime.reference.get("step") != row.step or line_texts.get(event, row.text) != row.text:
		integrity["corrupt"] = true
		return -1
	line_texts[event] = row.text
	requirements[event] |= PartPool.REQUIRED_LINE
	return limit


func _require_packed_bookmark(bookmark: Variant, node_id: String, requirements: PackedByteArray,
		integrity: Dictionary) -> int:
	if not bookmark is Dictionary or not _is_bookmark(bookmark) or not bookmark.runtime.get("reference") is Dictionary:
		integrity["corrupt"] = true
		return -1
	if scene_id(bookmark.runtime.reference) != node_id:
		return -1
	var limit := _require_packed_fields(bookmark.runtime, RUNTIME_PARTS, requirements, 0)
	if limit >= 0:
		limit = _require_packed_fields(bookmark.presentation, PRESENTATION_PARTS, requirements, limit)
	if limit < 0:
		integrity["corrupt"] = true
	return limit


static func _require_packed_fields(fields: Dictionary, keys: Array, requirements: PackedByteArray, limit: int) -> int:
	for key: String in keys:
		if not fields.has(key):
			continue
		var value: Variant = fields[key]
		var list := key == "stack"
		if value is int:
			if fields.is_typed_value() or value < 0 or value >= requirements.size():
				return -1
			var wanted := PartPool.REQUIRED_ARRAY if list else PartPool.REQUIRED_DICTIONARY
			var existing := requirements[value] & (PartPool.REQUIRED_ARRAY | PartPool.REQUIRED_DICTIONARY)
			if existing != 0 and existing != wanted:
				return -1
			requirements[value] |= wanted
			limit = maxi(limit, value + 1)
		elif not (value is Array if list else value is Dictionary):
			return -1
	return limit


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
			runtime[field] = _parts.intern_field("runtime."+field,value)
	for field: String in PRESENTATION_PARTS:
		var value: Variant = presentation.get(field)
		if value is Dictionary or value is Array:
			presentation[field] = _parts.intern_field("presentation."+field,value)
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


func _voice_bookmark(bookmark: Dictionary) -> Dictionary:
	if not _is_bookmark(bookmark):
		return {}
	var runtime: Dictionary = bookmark["runtime"]
	var presentation: Dictionary = bookmark["presentation"]
	var reference: Variant = runtime.get("reference")
	if not reference is Dictionary:
		return {}
	var np: bool = reference.get("source") == "NP"
	var voice: Variant = presentation.get("voice")
	if not np and (not voice is String or not voice.begins_with("res://media/")):
		return {}
	var source := {"reference": reference, "epoch": runtime.get("epoch"), "visit_id": runtime.get("visit_id")}
	var audio := {}
	if np:
		source["stack"] = runtime.get("stack")
		source["np_r10_sha256"] = runtime.get("np_r10_sha256")
		audio["np_r10_visual"] = presentation.get("np_r10_visual")
	source["event"] = runtime.get("event")
	audio["voice"] = voice
	if presentation.has("ot_chapter_voice"):
		audio["ot_chapter_voice"] = presentation["ot_chapter_voice"]
	var cache := {}
	var lookup := func(index: int) -> Variant: return _parts.live_part(index, cache)
	return _unpack_with({"runtime": source, "presentation": audio}, lookup)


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


func _index_edge(row: Dictionary) -> void:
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
