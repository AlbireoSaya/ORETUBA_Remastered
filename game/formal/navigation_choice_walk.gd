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
	_reset(epoch)


func _reset(epoch: String) -> void:
	_epoch = epoch
	_walk_id = ""
	_position = -1
	_on_choice = false
	_entries.clear()


func note_menu(bookmark: Dictionary) -> bool:
	var identity := _identity(bookmark)
	if identity.is_empty() or bookmark.has(PRELUDE) or bookmark.runtime.get("epoch") != _epoch:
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
	# Remove a different continuation even when the new bookmark is too
	# large to keep. The caller also needs to persist a truncation alone.
	var diverged := next < _entries.size()
	if diverged:
		_branch_at(next)
	var saved := bookmark.duplicate(true)
	saved.erase(CURSOR)
	var bytes := var_to_bytes(saved).size()
	if bytes > ENTRY_BYTES:
		return diverged
	var retained := 0
	for index in next:
		retained += int(_entries[index].bytes)
	if retained + bytes > ARCHIVE_BYTES:
		return diverged
	if _walk_id.is_empty():
		_walk_id = Crypto.new().generate_random_bytes(16).hex_encode()
	_entries.append({"identity": identity, "bookmark": saved, "accepted": "", "bytes": bytes})
	_position = next
	_on_choice = true
	return true


func _branch_at(size: int) -> void:
	# A log entry on a discarded branch may have exactly the same position
	# as a later choice. Keep the common prefix but retire the old cursors.
	_entries.resize(size)
	_walk_id = Crypto.new().generate_random_bytes(16).hex_encode() if size > 0 else ""


func leave_menu(option_id: String) -> void:
	if not _on_choice or _position < 0:
		return
	var row: Dictionary = _entries[_position]
	if row.accepted != option_id:
		if not row.accepted.is_empty():
			_branch_at(_position + 1)
		# A save in progress can still refer to the previous answer.
		_entries[_position] = row.merged({"accepted": option_id}, true)
	_on_choice = false


func can_jump(direction: int) -> bool:
	var index := _target(direction)
	return index >= 0 and index < _entries.size()


func target(direction: int) -> Dictionary:
	if not can_jump(direction):
		return {}
	var index := _target(direction)
	var result: Dictionary = _entries[index].bookmark.duplicate(true)
	result[CURSOR] = _cursor_at(index, true)
	return result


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
		if not mark.on_choice or (restored.get("kind") == "choice" \
				and _entries[mark.position].identity == _event_identity(restored)):
			_epoch = epoch
			_position = mark.position
			_on_choice = mark.on_choice
			return
	_reset(epoch)


func snapshot() -> Dictionary:
	if _entries.is_empty() or _entries[0].bookmark.has(PRELUDE):
		return {}
	return {"walk": _walk_id, "entries": _entries.duplicate(true)}


func _storage_view() -> Dictionary:
	# Only the synchronous serializer borrows these rows. They are detached
	# on admission and never edited in place. Gameplay always gets a copy.
	if _entries.is_empty() or _entries[0].bookmark.has(PRELUDE):
		return {}
	return {"walk": _walk_id, "entries": _entries.duplicate()}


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
	var entries: Array[Dictionary] = []
	for row: Variant in raw.entries:
		if not row is Dictionary or not row.get("bookmark") is Dictionary or not row.get("identity") is Array \
				or not row.get("accepted") is String or row.accepted.length() > 256 \
				or row.bookmark.has(CURSOR) or row.bookmark.has(PRELUDE) or not row.get("bytes") is int:
			return {}
		var bytes: int = row.bytes
		if bytes <= 0 or bytes > ENTRY_BYTES or archive_bytes + bytes > ARCHIVE_BYTES:
			return {}
		var identity := _identity(row.bookmark)
		if identity.is_empty() or row.identity != identity:
			return {}
		# NP also supports cancelling a source menu with Escape.
		if not row.accepted.is_empty() and not (identity[0] == "NP" and row.accepted == "original_cancel") \
				and not identity[3].any(func(item: Array): return item[0] == row.accepted):
			return {}
		if var_to_bytes(row.bookmark).size() != bytes:
			return {}
		archive_bytes += bytes
		entries.append({"identity": identity, "bookmark": row.bookmark.duplicate(true),
			"accepted": row.accepted, "bytes": bytes})
	return {"walk": raw.walk, "entries": entries}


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


static func _event_identity(reference: Dictionary, options: Variant = null) -> Array:
	if options == null:
		options = reference.get("options")
	var ref: Variant = reference.get("reference", reference)
	if not ref is Dictionary or not options is Array or options.is_empty():
		return []
	var identity: Array = [ref.get("source", ""), ref.get("scene", ""), ref.get("step", "")]
	if identity.any(func(field: Variant) -> bool: return not field is String or field.is_empty()):
		return []
	var rows := []
	for option: Variant in options:
		if not option is Dictionary or not option.get("id") is String or option.id.is_empty() \
				or not option.get("enabled", false) is bool:
			return []
		rows.append([option.id, option.get("enabled", false)])
	identity.append(rows)
	return identity
