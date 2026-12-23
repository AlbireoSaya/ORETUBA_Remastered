extends RefCounted
## Write a complete config next to its destination. Never truncate the live file on failure.

static func commit(config: ConfigFile, path: String) -> bool:
	if path.is_empty():
		return false
	var parent := DirAccess.open(path.get_base_dir())
	if parent == null or parent.is_link(path.get_file()) or parent.dir_exists(path.get_file()):
		return false
	var stage := "%s.%s.new" % [path, Crypto.new().generate_random_bytes(12).hex_encode()]
	var bytes := config.encode_to_text().to_utf8_buffer()
	var file := FileAccess.open(stage, FileAccess.WRITE)
	if file == null:
		return false
	var success := file.store_buffer(bytes)
	file.flush()
	success = success and file.get_error() == OK
	file.close()
	if success and FileAccess.get_file_as_bytes(stage) == bytes and DirAccess.rename_absolute(stage, path) == OK:
		return true
	DirAccess.remove_absolute(stage)
	return false


static func set_option(path: String, section: String, key: String, value: Variant) -> bool:
	var config := ConfigFile.new()
	if path.is_empty() or config.load(path) not in [OK, ERR_FILE_NOT_FOUND]:
		return false
	config.set_value(section, key, value)
	return commit(config, path)
