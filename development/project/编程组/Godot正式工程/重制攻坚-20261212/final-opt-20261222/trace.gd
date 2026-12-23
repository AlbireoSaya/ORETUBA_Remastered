extends RefCounted
## QA-only local file inventory. The final pack never includes this shim.
static var paths := {}

static func mark(path: String) -> void:
	paths[path] = paths.get(path, 0) + 1


static func file_exists(path: String) -> bool:
	mark(path)
	return FileAccess.file_exists(path)


static func get_sha256(path: String) -> String:
	mark(path)
	return FileAccess.get_sha256(path)


static func get_file_as_bytes(path: String) -> PackedByteArray:
	mark(path)
	return FileAccess.get_file_as_bytes(path)


static func get_file_as_string(path: String) -> String:
	mark(path)
	return FileAccess.get_file_as_string(path)


static func open(path: String, flags: FileAccess.ModeFlags) -> FileAccess:
	mark(path)
	return FileAccess.open(path, flags)
