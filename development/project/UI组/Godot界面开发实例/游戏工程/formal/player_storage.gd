extends RefCounted

const LegacyNavigation := preload("res://formal/navigation_legacy_payload.gd")

# Alternate revisions so an interrupted write always leaves the previous readable save.
const ROOT := "user://formal-saves"
const FORMAT_V1 := 0x57534601
const FORMAT := 0x57534602
const MANIFEST := "7471d9d09bde0336a5f4d36472a1c8caad5728f05de3de4a237e951b1fd98f69"
const HEADER_BYTES := 12
const MAX_METADATA_BYTES := 4096
const MAX_PAYLOAD_BYTES := 384 * 1024 * 1024
const MAX_DECODED_BYTES := 768 * 1024 * 1024


static func slot_key(index: int) -> String:
	return "slot-%02d" % index


static func metadata(key: String) -> Dictionary:
	var candidates := _candidates(key)
	return candidates[0] if not candidates.is_empty() else {}


static func read(key: String) -> Dictionary:
	for candidate: Dictionary in _candidates(key):
		var binary := _verified_payload(candidate)
		if binary.is_empty():
			continue
		if candidate.format == FORMAT:
			binary = binary.decompress(candidate.decoded_bytes, FileAccess.COMPRESSION_ZSTD)
		if binary.size() != candidate.decoded_bytes:
			continue
		var migration := LegacyNavigation.read(binary)
		if migration.has("payload"):
			if not migration.payload.is_empty():
				return migration.payload
			continue
		var value: Variant = bytes_to_var(binary)
		if value is Dictionary:
			return value
	return {}


static func write(key: String, payload: Dictionary, summary: Dictionary = {}) -> bool:
	var decoded := var_to_bytes(payload)
	if decoded.is_empty() or decoded.size() > MAX_DECODED_BYTES:
		return false
	var binary := decoded.compress(FileAccess.COMPRESSION_ZSTD)
	if binary.is_empty() or binary.size() > MAX_PAYLOAD_BYTES:
		return false
	var candidates := _candidates(key)
	var sequence := 1 if candidates.is_empty() else int(candidates[0].sequence) + 1
	var prior_path := ""
	for candidate: Dictionary in candidates:
		if not _verified_payload(candidate).is_empty():
			prior_path = candidate.path
			break
	var suffix := "b" if prior_path.ends_with(".a.save") else "a"
	var destination := _path(key, suffix)
	var temporary := "%s.%d.%d.tmp" % [destination, OS.get_process_id(), Time.get_ticks_usec()]
	if DirAccess.make_dir_recursive_absolute(ROOT) != OK:
		return false
	var header := summary.duplicate()
	header.merge({"sequence": sequence, "manifest": MANIFEST, "hash": _digest(binary),
		"decoded_bytes": decoded.size()}, true)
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


static func _candidates(key: String) -> Array[Dictionary]:
	var candidates: Array[Dictionary] = []
	for suffix: String in ["a", "b"]:
		var header := _read_metadata(_path(key, suffix))
		if not header.is_empty():
			candidates.append(header)
	candidates.sort_custom(func(left: Dictionary, right: Dictionary) -> bool:
		return int(left.sequence) > int(right.sequence))
	return candidates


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
