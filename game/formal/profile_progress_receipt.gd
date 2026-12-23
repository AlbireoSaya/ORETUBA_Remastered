extends RefCounted

const Domain := preload("res://formal/progress_domain.gd")
const FILE_NAME := "profile.progress.receipt"
const FORMAT := 0x57505203
const HASH_BYTES := 32
const HEADER_BYTES := 8 + HASH_BYTES
const KEY_DIRECTORY := ".profile-progress-key-v1"
const KEY_FILE := "receipt.key"
const KEY_BYTES := 32
const KEY_FILE_MODE := FileAccess.UNIX_READ_OWNER | FileAccess.UNIX_WRITE_OWNER
const KEY_DIRECTORY_MODE := KEY_FILE_MODE | FileAccess.UNIX_EXECUTE_OWNER
const MAX_PAYLOAD_BYTES := 4 * 1024 * 1024
const MAX_PROGRESS_DEPTH := 32
const NON_DATA_TYPES := [TYPE_OBJECT, TYPE_CALLABLE, TYPE_SIGNAL, TYPE_RID]


# The caller supplies a fresh fingerprint of every active and archived profile
# candidate and separately checks the selected header before consuming progress.
static func read_receipt(rules: String, family: Dictionary, root := "") -> Dictionary:
	if root.is_empty():
		root = Domain.save_root()
	if rules.is_empty() or not _valid_family(family, root):
		return {}
	var payload := read_authenticated(root.path_join(FILE_NAME), FORMAT, MAX_PAYLOAD_BYTES)
	if payload.is_empty():
		return {}
	var record: Variant = bytes_to_var(payload)
	if not record is Dictionary or record.get("rules") != rules \
			or record.get("family") != family or not record.get("generation") is Dictionary \
			or not record.get("progress") is Dictionary or not record.get("needs_persist") is bool:
		return {}
	var carries_migration: bool = record.has("migration_digest")
	if record.size() != (6 if carries_migration else 5) or (carries_migration \
			and (not record.needs_persist or not _valid_digest(record.migration_digest))):
		return {}
	if not _valid_generation(record.generation, family, root) or not _data_only(record.progress, 0):
		return {}
	var result := {"generation": record.generation, "progress": record.progress,
		"needs_persist": record.needs_persist}
	if carries_migration:
		result.migration_digest = record.migration_digest
	return result


# Only the successfully completed formal load and history preparation may call
# this method. A receipt contains no history, restore objects, or save payloads.
static func write_receipt(rules: String, family: Dictionary, generation: Dictionary,
		progress: Dictionary, needs_persist: bool, migration_digest := "", publish := Callable(), root := "") -> bool:
	if root.is_empty():
		root = Domain.save_root()
	if rules.is_empty() or not _valid_family(family, root) or not _valid_generation(generation, family, root) \
			or not _data_only(progress, 0):
		return false
	var record := {"rules": rules, "family": family, "generation": generation,
		"progress": progress, "needs_persist": needs_persist}
	if not migration_digest.is_empty():
		if not needs_persist or not _valid_digest(migration_digest):
			return false
		record.migration_digest = migration_digest
	return write_authenticated(root.path_join(FILE_NAME), var_to_bytes(record), FORMAT, MAX_PAYLOAD_BYTES, publish)


static func read_authenticated(path: String, format_tag: int, limit: int) -> PackedByteArray:
	var directory := _receipt_directory(path.get_base_dir())
	if directory == null or not directory.file_exists(path.get_file()) or directory.is_link(path.get_file()):
		return PackedByteArray()
	var key := _read_key(_key_directory(path.get_base_dir()))
	if key.is_empty():
		return PackedByteArray()
	return _verified_body(path, key, format_tag, limit)


static func write_authenticated(path: String, payload: PackedByteArray, format_tag: int, limit: int,
		publish := Callable()) -> bool:
	var root := path.get_base_dir()
	if root not in [Domain.PERSONAL_ROOT, Domain.CLEARED_ROOT]:
		return false
	var mode := Domain.PERSONAL if root == Domain.PERSONAL_ROOT else Domain.CLEARED
	if Domain.begin_write(mode).is_empty():
		return false
	var published := _write_authenticated(path, payload, format_tag, limit, publish)
	Domain.finish_write()
	return published


static func _write_authenticated(path: String, payload: PackedByteArray, format_tag: int, limit: int,
		publish: Callable) -> bool:
	if payload.is_empty() or payload.size() > limit:
		return false
	var token := Crypto.new().generate_random_bytes(16)
	if token.size() != 16:
		return false
	var temporary := "%s.%d.%s.tmp" % [path, OS.get_process_id(), token.hex_encode()]
	var directory := _receipt_directory(path.get_base_dir())
	if directory == null or directory.is_link(path.get_file()) or directory.dir_exists(path.get_file()):
		return false
	var file := FileAccess.open(temporary, FileAccess.WRITE)
	if file == null:
		return false
	var key_directory := _key_directory(path.get_base_dir())
	var key := _key_for_publish(key_directory)
	var digest := _digest(payload, key, format_tag)
	var stored := digest.size() == HASH_BYTES and file.store_32(format_tag) and file.store_32(payload.size()) \
		and file.store_buffer(digest) and file.store_buffer(payload)
	file.flush()
	stored = stored and file.get_error() == OK
	file.close()
	# Publish only verified, closed staging files. Windows can remove an existing
	# destination while renaming, so an interrupted replacement may be a miss.
	var published := false
	if stored and _verified_body(temporary, key, format_tag, limit) == payload and _read_key(key_directory) == key:
		published = publish.call(temporary, path) if publish.is_valid() else DirAccess.rename_absolute(temporary, path) == OK
	if FileAccess.file_exists(temporary):
		DirAccess.remove_absolute(temporary)
	return published


static func _key_directory(root: String) -> String:
	return KEY_DIRECTORY if root == Domain.PERSONAL_ROOT else KEY_DIRECTORY + "-cleared"


static func _receipt_directory(root: String) -> DirAccess:
	if root not in [Domain.PERSONAL_ROOT, Domain.CLEARED_ROOT]:
		return null
	var user := DirAccess.open("user://")
	if user == null or user.is_link(root.get_file()):
		return null
	return DirAccess.open(root)


static func _verified_body(path: String, key: PackedByteArray, format_tag := FORMAT, limit := MAX_PAYLOAD_BYTES) -> PackedByteArray:
	var length := FileAccess.get_size(path)
	if length <= HEADER_BYTES or length > HEADER_BYTES + limit:
		return PackedByteArray()
	var file := FileAccess.open(path, FileAccess.READ)
	var payload_bytes := length - HEADER_BYTES
	if file == null or file.get_length() != length or file.get_32() != format_tag or file.get_32() != payload_bytes:
		return PackedByteArray()
	var digest := file.get_buffer(HASH_BYTES)
	var payload := file.get_buffer(payload_bytes)
	if payload.size() != payload_bytes or file.get_length() != length \
			or digest.size() != HASH_BYTES or not Crypto.new().constant_time_compare(_digest(payload, key, format_tag), digest):
		return PackedByteArray()
	return payload


static func _digest(payload: PackedByteArray, key: PackedByteArray, format_tag := FORMAT) -> PackedByteArray:
	if key.size() != KEY_BYTES:
		return PackedByteArray()
	var format := PackedByteArray()
	format.resize(4)
	format.encode_u32(0, format_tag)
	var context := HMACContext.new()
	if context.start(HashingContext.HASH_SHA256, key) != OK or context.update(format) != OK \
			or context.update(payload) != OK:
		return PackedByteArray()
	return context.finish()


static func _uses_unix_key_permissions() -> bool:
	return OS.has_feature("linux") or OS.has_feature("bsd") or OS.has_feature("macos") or OS.has_feature("ios")


static func _read_key(directory_name := KEY_DIRECTORY) -> PackedByteArray:
	var user := DirAccess.open("user://")
	if user == null or user.is_link(directory_name) or not user.dir_exists(directory_name):
		return PackedByteArray()
	var directory_path := "user://".path_join(directory_name)
	var directory := DirAccess.open(directory_path)
	if directory == null or directory.is_link(KEY_FILE) or not directory.file_exists(KEY_FILE):
		return PackedByteArray()
	var path := directory_path.path_join(KEY_FILE)
	if _uses_unix_key_permissions() and (FileAccess.get_unix_permissions(directory_path) != KEY_DIRECTORY_MODE \
			or FileAccess.get_unix_permissions(path) != KEY_FILE_MODE):
		return PackedByteArray()
	if FileAccess.get_size(path) != KEY_BYTES:
		return PackedByteArray()
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null or file.get_length() != KEY_BYTES:
		return PackedByteArray()
	var key := file.get_buffer(KEY_BYTES)
	return key if key.size() == KEY_BYTES and file.get_length() == KEY_BYTES else PackedByteArray()


# Save copies cannot authorize receipts on another installation. Publish the
# private key as a non-empty directory so competing creators keep one winner.
static func _key_for_publish(key_directory := KEY_DIRECTORY) -> PackedByteArray:
	var key := _read_key(key_directory)
	if not key.is_empty():
		return key
	var user := DirAccess.open("user://")
	if user == null or user.is_link(key_directory):
		return PackedByteArray()
	if user.dir_exists(key_directory) or user.file_exists(key_directory):
		return _read_key(key_directory)
	var crypto := Crypto.new()
	var token := crypto.generate_random_bytes(16)
	key = crypto.generate_random_bytes(KEY_BYTES)
	if token.size() != 16 or key.size() != KEY_BYTES:
		return PackedByteArray()
	var name := "%s.%d.%s.tmp" % [key_directory, OS.get_process_id(), token.hex_encode()]
	if user.make_dir(name) != OK:
		return PackedByteArray()
	var temporary := "user://".path_join(name)
	var path := temporary.path_join(KEY_FILE)
	if _store_key(temporary, path, key) and _read_key(name) == key \
			and not user.is_link(key_directory) and user.rename(name, key_directory) == OK:
		return _read_key(key_directory)
	if user.dir_exists(name):
		DirAccess.remove_absolute(path)
		user.remove(name)
	return _read_key(key_directory)


static func _store_key(directory: String, path: String, key: PackedByteArray) -> bool:
	var private_mode := _uses_unix_key_permissions()
	if private_mode and FileAccess.set_unix_permissions(directory, KEY_DIRECTORY_MODE) != OK:
		return false
	var file := FileAccess.open(path, FileAccess.WRITE)
	if file == null:
		return false
	var stored := (not private_mode or FileAccess.set_unix_permissions(path, KEY_FILE_MODE) == OK) \
		and file.store_buffer(key)
	file.flush()
	stored = stored and file.get_error() == OK
	file.close()
	return stored


static func _generation_path(path: String, root: String, archived: bool) -> bool:
	var directory := root.path_join("before-row-history-v4/profile") if archived else root
	return path.get_base_dir() == directory and path.get_file() in ["profile.a.save", "profile.b.save"]


static func _valid_family(family: Dictionary, root: String) -> bool:
	if family.is_empty() or family.size() > 5:
		return false
	for path: Variant in family:
		if not path is String or (not _generation_path(path, root, false) and not _generation_path(path, root, true)
				and path != root.path_join("before-row-history-v4/profile/complete")) \
				or not _valid_digest(family[path]):
			return false
	return true


static func _valid_digest(digest: Variant) -> bool:
	if not digest is String or digest.length() != 2 * HASH_BYTES:
		return false
	for digit: String in digest:
		if not "0123456789abcdef".contains(digit):
			return false
	return true


static func _valid_generation(generation: Dictionary, family: Dictionary, root: String) -> bool:
	if generation.size() != 9 or generation.get("key") != "profile" or not generation.get("archived") is bool \
			or not generation.get("path") is String or not family.has(generation.path) \
			or not generation.get("hash") is PackedByteArray or generation.hash.size() != HASH_BYTES:
		return false
	if generation.archived:
		if not _generation_path(generation.path, root, true) or not family.has(root.path_join("before-row-history-v4/profile/complete")):
			return false
	elif not _generation_path(generation.path, root, false):
		return false
	for field: String in ["sequence", "format", "decoded_bytes", "payload_bytes", "metadata_bytes"]:
		var value: Variant = generation.get(field)
		if not value is int or value < 1:
			return false
	return true


static func _data_only(value: Variant, depth: int) -> bool:
	if depth > MAX_PROGRESS_DEPTH or typeof(value) in NON_DATA_TYPES:
		return false
	if value is Dictionary:
		if value.get_typed_key_builtin() in NON_DATA_TYPES or value.get_typed_value_builtin() in NON_DATA_TYPES:
			return false
		for key: Variant in value:
			if not _data_only(key, depth + 1) or not _data_only(value[key], depth + 1):
				return false
	elif value is Array:
		if value.get_typed_builtin() in NON_DATA_TYPES:
			return false
		for item: Variant in value:
			if not _data_only(item, depth + 1):
				return false
	return true
