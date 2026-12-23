extends RefCounted
## The visible source menu supplies the restore point. A flowchart choice or
## legacy visited edge never supplies a runtime or a stage snapshot.

const KEY := "reached_choice_walk_v1"
const CURSOR := "reached_choice_cursor_v1"
const PRELUDE := "prelude_choice_lease"
const LIMIT := 96
const ENTRY_BYTES := 512 * 1024
const ARCHIVE_BYTES := 4 * 1024 * 1024

var _walk_id := ""
var _epoch := ""
var _position := -1
var _on_choice := false
var _entries: Array[Dictionary] = []


func begin(epoch: String) -> void:
	if epoch.is_empty() or epoch == _epoch:
		return
	_epoch = epoch
	_walk_id = ""
	_position = -1
	_on_choice = false
	_entries.clear()


func note_menu(bookmark: Dictionary) -> bool:
	var identity := _identity(bookmark)
	if identity.is_empty() or bookmark.runtime.get("epoch") != _epoch:
		return false
	return _note_menu(identity, bookmark)


func note_prelude_menu(mark: Dictionary, event: Dictionary) -> bool:
	var identity := _event_identity(event)
	if identity.is_empty() or identity[0] != "Prelude" or event.get("epoch") != _epoch \
			or mark.get("epoch") != _epoch or not mark.get("reference") is Dictionary \
			or _event_identity(mark.reference, event.options) != identity:
		return false
	return _note_menu(identity, {PRELUDE: mark})


func _note_menu(identity: Array, bookmark: Dictionary) -> bool:
	if _on_choice and _position >= 0 and _entries[_position].identity == identity:
		return false
	var next := _position + 1
	if next < _entries.size() and _entries[next].identity == identity:
		_position = next
		_on_choice = true
		return false
	if next >= LIMIT:
		return false
	var saved := bookmark.duplicate(true)
	saved.erase(CURSOR)
	var bytes := var_to_bytes(saved).size()
	if bytes > ENTRY_BYTES:
		return false
	var retained := 0
	for index in next:
		retained += int(_entries[index].bytes)
	if retained + bytes > ARCHIVE_BYTES:
		return false
	if _walk_id.is_empty():
		_walk_id = Crypto.new().generate_random_bytes(16).hex_encode()
	_entries.resize(next)
	_entries.append({"identity": identity, "bookmark": saved, "accepted": "", "bytes": bytes})
	_position = next
	_on_choice = true
	return true


func leave_menu(option_id: String) -> void:
	if not _on_choice or _position < 0:
		return
	var row: Dictionary = _entries[_position]
	if not row.accepted.is_empty() and row.accepted != option_id:
		_entries.resize(_position + 1)
	row.accepted = option_id
	_on_choice = false


func can_jump(direction: int) -> bool:
	var index := _target(direction)
	return index >= 0 and index < _entries.size()


func target(direction: int) -> Dictionary:
	if not can_jump(direction):
		return {}
	var index := _target(direction)
	return _entries[index].bookmark.merged({CURSOR: _cursor_at(index, true)})


func cursor() -> Dictionary:
	return _cursor_at(_position, _on_choice) if not _walk_id.is_empty() else {}


func _cursor_at(index: int, is_choice: bool) -> Dictionary:
	return {"walk": _walk_id, "position": index, "on_choice": is_choice}


func contains(mark: Variant) -> bool:
	if not mark is Dictionary or _walk_id.is_empty() or mark.get("walk") != _walk_id \
			or not mark.get("position") is int or not mark.get("on_choice") is bool:
		return false
	return mark.position >= -1 and mark.position < _entries.size() and (not mark.on_choice or mark.position >= 0)


func resume(mark: Variant, epoch: String, restored: Dictionary) -> void:
	if contains(mark):
		var actual := _event_identity(restored)
		if not mark.on_choice or (_entries[mark.position].identity == actual and restored.get("kind") == "choice"):
			_epoch = epoch
			_position = mark.position
			_on_choice = mark.on_choice
			return
	begin(epoch)


func snapshot() -> Dictionary:
	if not _entries.is_empty() and _entries[0].bookmark.has(PRELUDE):
		return {}
	return {"walk": _walk_id, "entries": _entries.duplicate(true)} if not _walk_id.is_empty() else {}


func adopt(saved: Dictionary) -> void:
	_walk_id = saved.walk
	_entries.assign(saved.entries)
	_position = -1
	_on_choice = false


static func prepare(raw: Variant) -> Dictionary:
	if not raw is Dictionary or not raw.get("walk") is String or raw.walk.length() != 32 \
			or not raw.get("entries") is Array or raw.entries.is_empty() or raw.entries.size() > LIMIT:
		return {}
	var archive_bytes := 0
	for row: Variant in raw.entries:
		if not row is Dictionary or not row.get("bookmark") is Dictionary or not row.get("identity") is Array \
				or not row.get("accepted") is String or row.accepted.length() > 256 \
				or row.identity != _identity(row.bookmark) or row.identity.is_empty():
			return {}
		var bytes := var_to_bytes(row.bookmark).size()
		archive_bytes += bytes
		if bytes > ENTRY_BYTES or row.get("bytes") != bytes or archive_bytes > ARCHIVE_BYTES:
			return {}
	return raw.duplicate(true)


func _target(direction: int) -> int:
	if direction == -1:
		return _position - 1 if _on_choice else _position
	return _position + 1 if direction == 1 else -1


static func _identity(bookmark: Dictionary) -> Array:
	var runtime: Variant = bookmark.get("runtime")
	if not runtime is Dictionary or not bookmark.get("presentation") is Dictionary \
			or not bookmark.get("product") is String or bookmark.product != runtime.get("product_id") \
			or not runtime.get("epoch") is String or not runtime.get("event") is Dictionary \
			or not runtime.get("reference") is Dictionary:
		return []
	var event: Dictionary = runtime.event
	if event.get("kind") != "choice" or not event.get("options") is Array or event.options.is_empty():
		return []
	return _event_identity(runtime.reference, event.options)


static func _event_identity(reference: Dictionary, options: Array = []) -> Array:
	if options.is_empty():
		options = reference.get("options", [])
	var ref: Dictionary = reference.get("reference", reference)
	var identity: Array = [ref.get("source", ""), ref.get("scene", ""), ref.get("step", "")]
	if identity.any(func(field: Variant) -> bool: return not field is String or field.is_empty()):
		return []
	var rows := []
	for option: Variant in options:
		if not option is Dictionary or not option.get("id") is String:
			return []
		rows.append([option.id, option.get("enabled", false)])
	identity.append(rows)
	return identity
