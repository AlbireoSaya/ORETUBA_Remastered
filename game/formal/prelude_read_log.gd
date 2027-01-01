extends RefCounted

const Domain := preload("res://formal/progress_domain.gd")
const Rows := preload("res://formal/navigation_row_archive.gd")
const Storage := preload("res://formal/player_storage.gd")
const InternalRead := preload("res://formal/prelude_internal_read.gd")
const KEY := "prelude-read-log"
const SCHEMA := "prelude-read-log/1"
const MAX_CHECKPOINT_BYTES := 256 * 1024

var _mode: String
var _rows := Rows.new()
var _ids: Dictionary = {}
var _first_by_node: Dictionary = {}
var _internal_lines: Dictionary = {}
var _last_by_node: Dictionary = {}
var _positions_by_step := {}
var _dirty := false


func _init(mode := "") -> void:
	_mode = Domain.active_mode() if mode.is_empty() else mode


func size() -> int:
	return _rows.size()


func has_node(id: String) -> bool:
	return _last_by_node.has(id) and InternalRead.label(id).is_empty()


func last_index(node: String) -> int:
	return _last_by_node.get(node, -1)


func line_positions(node: String, step: String) -> Array:
	return _positions_by_step.get(node, {}).get(step, []).duplicate()


static func _index_line(positions: Dictionary, node: String, step: String, index: int) -> void:
	positions.get_or_add(node, {}).get_or_add(step, []).append(index)


func has_node_checkpoint(id: String) -> bool:
	return _first_by_node.has(id)


func note(reference: Dictionary, view: Dictionary, expected_source_sha: String) -> bool:
	var node := "Prelude:" + str(reference.get("scene", ""))
	var step: String = reference.step
	var internal := not InternalRead.label(node).is_empty()
	var source: Variant = view.get("internal_source")
	var identity := node + "\n" + step
	if internal and (_internal_lines.has(identity) or not InternalRead.admitted(node, step, source)):
		return false
	var id := JSON.stringify([view.epoch, view.visit_id, node, step])
	if _ids.has(id):
		return false
	var checkpoint: Variant = view.get("checkpoint", {})
	if internal or not checkpoint is Dictionary or not _matches(checkpoint, node, step, expected_source_sha):
		checkpoint = {}
	elif var_to_bytes(checkpoint).size() > MAX_CHECKPOINT_BYTES:
		checkpoint = {}
	var row := {"id": id, "node_id": node, "step": step,
		"speaker": view.get("speaker", ""), "text": view.text, "checkpoint": checkpoint}
	if internal:
		row["internal_source"] = source.duplicate(false)
	var index := _rows.size()
	if not _rows.append(row):
		return false
	_ids[id] = index
	_last_by_node[node] = index
	_index_line(_positions_by_step, node, step, index)
	if internal:
		_internal_lines[identity] = true
	if not checkpoint.is_empty() and not _first_by_node.has(node):
		_first_by_node[node] = index
	_dirty = true
	return true


func entry(index: int) -> Dictionary:
	var row: Dictionary = _rows.row(index)
	if not row.has("id"):
		return {}
	return {"id": row.id, "node_id": row.node_id, "step": row.step, "speaker": row.speaker, "text": row.text,
		"can_jump": not row.checkpoint.is_empty()}


func contains(id: String) -> bool:
	return _ids.has(id)


func line_reference(id: String) -> Dictionary:
	var row := _rows.row(_ids.get(id, -1))
	if row.get("id") != id:
		return {}
	return {"source": "Prelude", "scene": row.node_id.trim_prefix("Prelude:"), "step": row.step}


func line_checkpoint(id: String, expected_source_sha: String, for_voice := false) -> Dictionary:
	var row: Dictionary = _rows.row(_ids.get(id, -1))
	if row.is_empty() or row.id != id:
		return {}
	return _checkpoint(row, row.node_id, expected_source_sha, for_voice)


func node_checkpoint(node: String, expected_source_sha: String) -> Dictionary:
	var row: Dictionary = _rows.row(_first_by_node.get(node, -1))
	return _checkpoint(row, node, expected_source_sha)


func _checkpoint(row: Dictionary, node: String, expected_source_sha: String, for_voice := false) -> Dictionary:
	var saved: Dictionary = row.get("checkpoint", {})
	if row.get("node_id") != node or not _matches(saved, node, row.get("step", ""), expected_source_sha):
		return {}
	if for_voice:
		return {"reference": saved.reference, "identity": saved.identity, "audio": saved.get("audio", {})}
	return saved.duplicate(true)


static func _matches(saved: Dictionary, node: String, step: String, source_sha: String) -> bool:
	var ref: Variant = saved.get("reference")
	var pin: Variant = saved.get("identity")
	return (saved.get("schema") in ["prelude-chapter-checkpoint/1", "prelude-chapter-checkpoint/2"]
		and ref is Dictionary and pin is Dictionary and ref.get("source") == "Prelude"
		and not source_sha.is_empty() and pin.get("source_sha256") == source_sha
		and node == "Prelude:" + str(ref.get("scene", "")) and ref.get("step") == step
		and pin.get("chapter_row") is int and pin.chapter_row in range(6))


func flush() -> bool:
	if not _dirty:
		return true
	var payload: Variant = _rows.for_storage()
	if payload == null or not Storage.write(KEY, {"schema": SCHEMA, "rows": payload}, {}, _mode):
		return false
	_dirty = false
	return true


func load_records(picture_sources: Dictionary) -> bool:
	var saved := Storage.read(KEY, _mode)
	if saved.is_empty():
		return not Storage.has_revision(KEY, _mode)
	return _restore_records(saved, picture_sources)


func _restore_records(saved: Dictionary, picture_sources: Dictionary) -> bool:
	if saved.get("schema") != SCHEMA:
		return false
	var archive: RefCounted = Rows.open(saved.get("rows"))
	if archive == null:
		return false
	var ids := {}
	var last := {}
	var positions := {}
	var first := {}
	var internal_lines := {}
	var rejected := []
	for i: int in archive.size():
		var row: Dictionary = archive.row(i)
		var node: Variant = row.get("node_id")
		var id: Variant = row.get("id")
		var internal: bool = node is String and not InternalRead.label(node).is_empty()
		var has_fields: bool = (node is String and id is String and not ids.has(id)
			and row.get("step") is String and row.get("speaker") is String and row.get("text") is String
			and not row.text.is_empty() and row.get("checkpoint") is Dictionary)
		var address: Variant = JSON.parse_string(id) if has_fields else null
		if not address is Array or address.size() != 4 or address[2] != node or address[3] != row.step \
				or not address[0] is String or address[0].is_empty() or not address[1] is String or address[1].is_empty():
			if not internal:
				return false
			rejected.append(i)
			continue
		if internal:
			var identity: String = node + "\n" + row.step
			if (internal_lines.has(identity) or not row.checkpoint.is_empty()
					or not InternalRead.admitted(node, row.step, row.get("internal_source"))):
				rejected.append(i)
				continue
			internal_lines[identity] = true
		elif not picture_sources.has(node):
			return false
		# Count only admitted rows, including when older internal rows are
		# dropped and the archive is compacted below.
		last[node] = ids.size()
		_index_line(positions, node, row.step, ids.size())
		ids[id] = i
		if not internal and not first.has(node) and _matches(row.checkpoint, node, row.step, picture_sources[node]):
			first[node] = i
	if not rejected.is_empty():
		var usable := Rows.new()
		var rejected_ids := {}
		for declined: int in rejected:
			rejected_ids[declined] = true
		for old_index: int in archive.size():
			if rejected_ids.has(old_index):
				continue
			var kept: Dictionary = archive.row(old_index)
			ids[kept.id] = usable.size()
			if first.get(kept.node_id) == old_index:
				first[kept.node_id] = usable.size()
			if not usable.append(kept):
				return false
		archive = usable
	archive.clear_cache()
	_rows = archive
	_ids = ids
	_internal_lines = internal_lines
	_last_by_node = last
	_positions_by_step = positions
	_first_by_node = first
	_dirty = false
	return true
