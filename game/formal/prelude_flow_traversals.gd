extends RefCounted
## Only an observed named H50/H1 and readings in its two visits earn a line.

const Domain := preload("res://formal/progress_domain.gd")
const Storage := preload("res://formal/player_storage.gd")
const STORAGE_KEY := "prelude-flow-traversed"
const SCHEMA := "prelude-flow-traversed/1"
const PREFIX := "Prelude:"

var _mode: String
var _original: Dictionary = {}
var _earned: Dictionary = {}
var _last_read: Dictionary = {}
var _pending: Dictionary = {}
var _dirty := false


func _init(mode := "") -> void:
	_mode = Domain.active_mode() if mode.is_empty() else mode


func bind(layout_edges: Array, source_hashes: Dictionary) -> void:
	_original.clear()
	_earned.clear()
	reset_visit()
	_dirty = false
	for edge: Dictionary in layout_edges:
		var from_id: String = edge.get("from", "")
		var to_id: String = edge.get("to", "")
		if (edge.get("kind") != "jump" or edge.get("coordinate") != "SOB_CODE"
				or not from_id.begins_with(PREFIX) or not to_id.begins_with(PREFIX)
				or not source_hashes.has(from_id) or not source_hashes.has(to_id)
				or edge.get("source_sha256") != source_hashes[from_id]):
			continue
		_original[_pair_key(from_id, to_id)] = edge.merged({"target_source_sha256": source_hashes[to_id]})


func reset_visit() -> void:
	_pending = {}
	_last_read = {}


func note_handoff(receipt: Dictionary) -> bool:
	var key: String = _admit(receipt)
	if (key.is_empty() or _last_read.get("node") != receipt.from
			or _last_read.get("epoch") != receipt.epoch or _last_read.get("visit") != receipt.from_visit):
		return false
	if _earned.has(key):
		_pending = {}
	else:
		_pending = {"key": key, "receipt": receipt.duplicate(false), "from_read": _last_read.step}
	_last_read = {}
	return true


func note_read(reference: Dictionary, view: Dictionary) -> void:
	var node: String = PREFIX + str(reference.get("scene", ""))
	var epoch: String = str(view.get("epoch", ""))
	var visit: String = str(view.get("visit_id", ""))
	var step: Variant = reference.get("step")
	if (reference.get("source") != "Prelude" or _visit_index(epoch, visit) < 1
			or not step is String or step.is_empty()):
		return
	if not _pending.is_empty():
		var receipt: Dictionary = _pending.receipt
		if receipt.to == node and receipt.epoch == epoch and receipt.to_visit == visit:
			var value := {"receipt": receipt, "from_read": _pending.from_read, "to_read": step}
			_earned[_pending.key] = value
			_dirty = true
		_pending = {}
	_last_read = {"node": node, "epoch": epoch, "visit": visit, "step": step}


func count() -> int:
	return _earned.size()


func earned_pairs() -> Array:
	var pairs := []
	for value: Dictionary in _earned.values():
		pairs.append([value.receipt.from, value.receipt.to])
	return pairs


func load_saved() -> bool:
	var saved: Dictionary = Storage.read(STORAGE_KEY, _mode)
	if saved.is_empty():
		return not Storage.has_revision(STORAGE_KEY, _mode)
	if saved.get("schema") != SCHEMA or not saved.get("rows") is Array:
		return false
	var valid := true
	for row: Variant in saved.rows:
		if (not row is Dictionary or not row.get("receipt") is Dictionary
				or not row.get("from_read") is String or row.from_read.is_empty()
				or not row.get("to_read") is String or row.to_read.is_empty()):
			valid = false
			continue
		var key: String = _admit(row.receipt)
		if not key.is_empty() and not _earned.has(key):
			_earned[key] = row
		else:
			valid = false
	return valid


func flush() -> bool:
	if not _dirty:
		return true
	if not Storage.write(STORAGE_KEY, {"schema": SCHEMA, "rows": _earned.values()}, {}, _mode):
		return false
	_dirty = false
	return true


func _admit(receipt: Dictionary) -> String:
	if (receipt.get("source") != "Prelude" or receipt.get("authority") != "actual_named_handoff"
			or not receipt.get("from") is String or not receipt.get("to") is String
			or not receipt.get("epoch") is String or not receipt.get("frame_id") is String):
		return ""
	var key := _pair_key(receipt.from, receipt.to)
	var original: Dictionary = _original.get(key, {})
	if original.is_empty() or not receipt.frame_id.begins_with(receipt.epoch + "/frame/"):
		return ""
	for name: String in ["prepare_pc", "dispatch_pc", "return_pc", "destination_pc",
			"source_sha256", "target_source_sha256", "window_sha256"]:
		if receipt.get(name) != original.get(name):
			return ""
	var from_visit: int = _visit_index(receipt.epoch, receipt.get("from_visit"))
	var to_visit: int = _visit_index(receipt.epoch, receipt.get("to_visit"))
	if from_visit < 1 or to_visit != from_visit + 1:
		return ""
	return key


static func _pair_key(from_id: String, to_id: String) -> String:
	return from_id + "\n" + to_id


static func _visit_index(epoch: String, visit: Variant) -> int:
	if epoch.is_empty() or not visit is String or not visit.begins_with(epoch + "/"):
		return -1
	var index: String = visit.trim_prefix(epoch + "/")
	return int(index) if index.length() < 9 and index.is_valid_int() else -1
