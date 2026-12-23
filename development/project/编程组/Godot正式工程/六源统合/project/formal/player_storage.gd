extends RefCounted

const LegacyNavigation := preload("res://formal/navigation_legacy_payload.gd")
const Custody := preload("res://formal/save_history_custody.gd")
const Rows := preload("res://formal/navigation_row_archive.gd")

# Alternate revisions so an interrupted write always leaves the previous readable save.
const ROOT := "user://formal-saves"
const ORIGINALS := ROOT + "/before-row-history-v4"
const ROW_HISTORY_REVISION := 4
const FORMAT_V1 := 0x57534601
const FORMAT := 0x57534602
const MANIFEST := "7471d9d09bde0336a5f4d36472a1c8caad5728f05de3de4a237e951b1fd98f69"
const HEADER_BYTES := 12
const MAX_METADATA_BYTES := 4096
const MAX_PAYLOAD_BYTES := 384 * 1024 * 1024
const MAX_DECODED_BYTES := 768 * 1024 * 1024

const VERIFIED_REVISION_LIMIT := 16
static var _verified_revisions: Dictionary = {}


static func slot_key(index: int) -> String:
	return "slot-%02d" % index


static func metadata(key: String) -> Dictionary:
	var candidates := _candidates(key)
	if candidates.is_empty():
		candidates = _candidates(key, true)
	return candidates[0] if not candidates.is_empty() else {}


static func read(key: String) -> Dictionary:
	return _read(key, {}, false).get("payload", {})


static func read_profile(key: String) -> Dictionary:
	return _read(key, {}, true)


static func read_slot(key: String, custody: Dictionary) -> Dictionary:
	return _read(key, custody, false)


static func _read(key: String, custody: Dictionary, identify_profile: bool) -> Dictionary:
	var candidates := _candidates(key)
	candidates.append_array(_candidates(key, true))
	for candidate: Dictionary in candidates:
		var binary := _decoded_payload(candidate, _verified_payload(candidate))
		if binary.is_empty():
			continue
		if not custody.is_empty():
			var bookmark := Custody.inspect(binary, false, custody)
			if not bookmark.is_empty():
				return {"payload": bookmark, "reuses_loaded_history": true}
		var payload := _decode_payload(binary)
		if not payload.is_empty():
			_remember_readable(candidate)
			return _admitted_payload(payload, binary, identify_profile)
	return {}


static func _decoded_payload(candidate: Dictionary, compressed: PackedByteArray) -> PackedByteArray:
	if compressed.is_empty():
		return PackedByteArray()
	var binary := compressed.decompress(candidate.decoded_bytes, FileAccess.COMPRESSION_ZSTD) \
		if candidate.format == FORMAT else compressed
	return binary if binary.size() == candidate.decoded_bytes else PackedByteArray()


static func _decode_payload(binary: PackedByteArray) -> Dictionary:
	var migration := LegacyNavigation.read(binary)
	var value: Variant = migration.payload if migration.has("payload") else bytes_to_var(binary)
	return value if value is Dictionary and _valid_history_container(value) else {}


static func _readability_key(candidate: Dictionary) -> String:
	return "%d:%d:%s" % [candidate.format, candidate.decoded_bytes, candidate.hash.hex_encode()]


static func _remember_readable(candidate: Dictionary) -> void:
	var key := _readability_key(candidate)
	if _verified_revisions.has(key):
		return
	if _verified_revisions.size() == VERIFIED_REVISION_LIMIT:
		_verified_revisions.erase(_verified_revisions.keys()[0])
	_verified_revisions[key] = true


static func _can_read_revision(candidate: Dictionary) -> bool:
	var compressed := _verified_payload(candidate)
	if compressed.is_empty():
		return false
	if _verified_revisions.has(_readability_key(candidate)):
		return true
	var binary := _decoded_payload(candidate, compressed)
	if binary.is_empty() or _decode_payload(binary).is_empty():
		return false
	_remember_readable(candidate)
	return true


static func _admitted_payload(value: Dictionary, binary: PackedByteArray, identify_profile: bool) -> Dictionary:
	var result := {"payload": value}
	if identify_profile:
		result["custody"] = Custody.inspect(binary, true)
	return result


static func _valid_history_container(payload: Dictionary) -> bool:
	var history: Variant = payload.get("history")
	return not history is Dictionary or history.get("schema") != LegacyNavigation.ROW_SCHEMA \
		or Rows.fully_decodable(history.get("rows"))


static func write(key: String, payload: Dictionary, summary: Dictionary = {}) -> bool:
	if not _valid_history_container(payload):
		return false
	var history: Variant = payload.get("history")
	var packed_rows: bool = history is Dictionary and history.get("schema") == LegacyNavigation.ROW_SCHEMA
	if packed_rows and not _preserve_original_revisions(key):
		return false
	var candidates := _candidates(key)
	var sequence := 1 if candidates.is_empty() else int(candidates[0].sequence) + 1
	var prior_path := ""
	for candidate: Dictionary in candidates:
		if _can_read_revision(candidate):
			prior_path = candidate.path
			break
	var decoded := var_to_bytes(payload)
	if decoded.is_empty() or decoded.size() > MAX_DECODED_BYTES:
		return false
	var binary := decoded.compress(FileAccess.COMPRESSION_ZSTD)
	if binary.is_empty() or binary.size() > MAX_PAYLOAD_BYTES:
		return false
	var suffix := "b" if prior_path.ends_with(".a.save") else "a"
	var destination := _path(key, suffix)
	var temporary := "%s.%d.%d.tmp" % [destination, OS.get_process_id(), Time.get_ticks_usec()]
	if DirAccess.make_dir_recursive_absolute(ROOT) != OK:
		return false
	var header := summary.duplicate()
	header.merge({"sequence": sequence, "manifest": MANIFEST, "hash": _digest(binary),
		"decoded_bytes": decoded.size()}, true)
	if packed_rows:
		header["row_history_revision"] = ROW_HISTORY_REVISION
	var encoded := var_to_bytes(header)
	if encoded.is_empty() or encoded.size() > MAX_METADATA_BYTES:
		return false
	var file := FileAccess.open(temporary, FileAccess.WRITE)
	if file == null:
		return false
	file.store_32(FORMAT)
	file.store_32(encoded.size())
	file.store_32(binary.size())
	file.store_buffer(encoded)
	file.store_buffer(binary)
	file.flush()
	var succeeded := file.get_error() == OK
	file.close()
	var verified := _read_metadata(temporary)
	if not succeeded or verified.is_empty() or _verified_payload(verified).is_empty():
		DirAccess.remove_absolute(temporary)
		return false
	if FileAccess.file_exists(destination) and DirAccess.remove_absolute(destination) != OK:
		DirAccess.remove_absolute(temporary)
		return false
	if DirAccess.rename_absolute(temporary, destination) != OK:
		DirAccess.remove_absolute(temporary)
		return false
	return true


static func _path(key: String, suffix: String) -> String:
	return "%s/%s.%s.save" % [ROOT, key, suffix]


static func _candidates(key: String, archived := false) -> Array[Dictionary]:
	var candidates: Array[Dictionary] = []
	var directory := ORIGINALS.path_join(key) if archived else ROOT
	if archived and not FileAccess.file_exists(directory.path_join("complete")):
		return candidates
	for suffix: String in ["a", "b"]:
		var path := directory.path_join("%s.%s.save" % [key, suffix])
		var header := _read_metadata(path)
		if not header.is_empty():
			candidates.append(header)
	candidates.sort_custom(func(left: Dictionary, right: Dictionary) -> bool:
		return int(left.sequence) > int(right.sequence))
	return candidates


static func _preserve_original_revisions(key: String) -> bool:
	var destination := ORIGINALS.path_join(key)
	if DirAccess.dir_exists_absolute(destination):
		return FileAccess.file_exists(destination.path_join("complete"))
	var paths: Array[String] = []
	var has_old := false
	for suffix: String in ["a", "b"]:
		var path := _path(key, suffix)
		if FileAccess.file_exists(path):
			paths.append(path)
			if _read_metadata(path).get("row_history_revision") != ROW_HISTORY_REVISION:
				has_old = true
	if not has_old:
		return true
	var temporary := "%s.%d.%d.tmp" % [destination, OS.get_process_id(), Time.get_ticks_usec()]
	if DirAccess.make_dir_recursive_absolute(temporary) != OK:
		return false
	var hashes := {}
	for path: String in paths:
		var name := path.get_file()
		var copy := temporary.path_join(name)
		var digest := FileAccess.get_sha256(path)
		if digest.is_empty() or DirAccess.copy_absolute(path, copy) != OK \
				or FileAccess.get_sha256(copy) != digest or FileAccess.get_sha256(path) != digest:
			_discard_original_staging(temporary, paths)
			return false
		hashes[name] = digest
	var marker := FileAccess.open(temporary.path_join("complete"), FileAccess.WRITE)
	if marker == null:
		_discard_original_staging(temporary, paths)
		return false
	marker.store_var(hashes)
	marker.flush()
	var marked := marker.get_error() == OK
	marker.close()
	if marked and DirAccess.rename_absolute(temporary, destination) == OK:
		return true
	_discard_original_staging(temporary, paths)
	return FileAccess.file_exists(destination.path_join("complete"))


static func _discard_original_staging(temporary: String, paths: Array[String]) -> void:
	for path: String in paths:
		var copy := temporary.path_join(path.get_file())
		if FileAccess.file_exists(copy):
			DirAccess.remove_absolute(copy)
	var marker := temporary.path_join("complete")
	if FileAccess.file_exists(marker):
		DirAccess.remove_absolute(marker)
	DirAccess.remove_absolute(temporary)


static func _read_metadata(path: String) -> Dictionary:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null or file.get_length() < HEADER_BYTES:
		return {}
	var format := file.get_32()
	if format not in [FORMAT_V1, FORMAT]:
		return {}
	var metadata_bytes := file.get_32()
	var payload_bytes := file.get_32()
	if metadata_bytes < 1 or metadata_bytes > MAX_METADATA_BYTES:
		return {}
	if payload_bytes < 1 or payload_bytes > MAX_PAYLOAD_BYTES:
		return {}
	if HEADER_BYTES + metadata_bytes + payload_bytes != file.get_length():
		return {}
	var stored: Variant = bytes_to_var(file.get_buffer(metadata_bytes))
	if not stored is Dictionary or stored.get("manifest") != MANIFEST:
		return {}
	if not stored.get("sequence") is int or not stored.get("hash") is PackedByteArray:
		return {}
	if stored.sequence < 1 or stored.hash.size() != 32:
		return {}
	var decoded_bytes: Variant = payload_bytes if format == FORMAT_V1 else stored.get("decoded_bytes")
	if not decoded_bytes is int or decoded_bytes < 1 or decoded_bytes > MAX_DECODED_BYTES:
		return {}
	stored.path = path
	stored.format = format
	stored.metadata_bytes = metadata_bytes
	stored.payload_bytes = payload_bytes
	stored.decoded_bytes = decoded_bytes
	return stored


static func _digest(binary: PackedByteArray) -> PackedByteArray:
	var context := HashingContext.new()
	context.start(HashingContext.HASH_SHA256)
	context.update(binary)
	return context.finish()


static func _verified_payload(candidate: Dictionary) -> PackedByteArray:
	var file := FileAccess.open(candidate.path, FileAccess.READ)
	if file == null:
		return PackedByteArray()
	file.seek(HEADER_BYTES + int(candidate.metadata_bytes))
	var binary := file.get_buffer(candidate.payload_bytes)
	if binary.size() == candidate.payload_bytes and _digest(binary) == candidate.hash:
		return binary
	return PackedByteArray()
