extends RefCounted

const DATA_DIR := "user://system-trial-v1"
const PREVIEW_SIZE := Vector2i(640, 480)
const SLOTS_PER_PAGE := 6
const PAGE_COUNT := 20
const SLOT_COUNT := SLOTS_PER_PAGE * PAGE_COUNT
const PREVIEW_CACHE_LIMIT := 12

var _directory := DATA_DIR
var _temporary := false
var _session_records: Dictionary = {}
var _preview_cache: Dictionary = {}
var _preview_lru: Array[int] = []


func _init() -> void:
	for argument in OS.get_cmdline_user_args():
		if argument == "--preview-system" or argument.begins_with("--preview-system="):
			_temporary = true
		elif argument.begins_with("--system-test-id="):
			var name := argument.get_slice("=", 1)
			if not name.is_empty() and name.is_valid_identifier():
				_directory = DATA_DIR + "-tests/" + name


func bind_preview_session(tree: SceneTree) -> void:
	if not _temporary:
		return
	const SESSION_KEY := "trial_system_preview_records"
	if not tree.has_meta(SESSION_KEY):
		tree.set_meta(SESSION_KEY, {})
	_session_records = tree.get_meta(SESSION_KEY)


static func preview_page() -> String:
	for argument in OS.get_cmdline_user_args():
		if argument == "--preview-system":
			return "voice"
		if argument.begins_with("--preview-system="):
			return argument.get_slice("=", 1)
	return ""


func slots(include_previews := true) -> Array:
	var items: Array = []
	for index in SLOT_COUNT:
		var entry := _read_slot_summary(_slot_name(index))
		if include_previews and not entry.is_empty():
			entry.texture = slot_preview(index)
		items.append(entry)
	return items


func slot(index: int) -> Dictionary:
	if index < 0 or index >= SLOT_COUNT:
		return {}
	return _read_slot(_slot_name(index))


func slot_preview(index: int) -> Texture2D:
	if _preview_cache.has(index):
		_preview_lru.erase(index)
		_preview_lru.push_back(index)
		return _preview_cache[index]

	var data := slot(index)
	if data.is_empty():
		return null
	var texture := _load_preview(data.get("preview_png", ""))
	_preview_cache[index] = texture
	_preview_lru.push_back(index)
	if _preview_lru.size() > PREVIEW_CACHE_LIMIT:
		_preview_cache.erase(_preview_lru.pop_front())
	return texture


func reset_slot_previews() -> void:
	_preview_cache.clear()
	_preview_lru.clear()


func save_slot(index: int, data: Dictionary) -> Error:
	if index < 0 or index >= SLOT_COUNT:
		return ERR_INVALID_PARAMETER
	var result := _write_slot(_slot_name(index), data)
	if result == OK:
		_preview_cache.erase(index)
		_preview_lru.erase(index)
	return result


func quick_slot() -> Dictionary:
	return _read_slot("quick.json")


func save_quick_slot(data: Dictionary) -> Error:
	return _write_slot("quick.json", data)


func settings() -> Dictionary:
	return _read("settings.json")


func save_settings(values: Dictionary) -> Error:
	return _write("settings.json", values)


func seed_preview(pages: Array) -> void:
	if not _temporary or not _session_records.is_empty():
		return
	# The static samples preview different landmarks from the design layout.
	var samples := [
		["14", "柳木原街景", "阳光落在街边的招牌上。"],
		["44", "餐馆外景", "门铃响过，店里还剩一桌客人。"],
		["24", "午后的房间", "窗外很亮，稿纸被风掀起一角。"],
	]
	for index in mini(pages.size(), samples.size()):
		var sample: Array = samples[index]
		var path := "res://system/assets/storage-preview/bg%s.webp" % sample[0]
		var texture := load(path) as Texture2D
		var image: Image = texture.get_image() if texture else null
		var record := create_record(index, pages[index], [index], [], image)
		record.title = "示例 · %s" % sample[1]
		record.line = sample[2]
		record.time = "示例记录"
		save_slot(index, record)


static func create_record(
	index: int, page: Dictionary, visited: Array, favorites: Array, image: Image
) -> Dictionary:
	var now := Time.get_datetime_dict_from_system()
	var stamp := "%04d.%02d.%02d  %02d:%02d" % [now.year, now.month, now.day, now.hour, now.minute]
	var preview := ""
	if image and not image.is_empty():
		var bitmap := image.duplicate()
		bitmap.resize(PREVIEW_SIZE.x, PREVIEW_SIZE.y, Image.INTERPOLATE_LANCZOS)
		preview = Marshalls.raw_to_base64(bitmap.save_png_to_buffer())
	return {
		"version": 1,
		"page": index,
		"history": visited.duplicate(),
		"favorites": favorites.duplicate(),
		"title": "【%s】" % page.speaker,
		"line": page.lines[0] if not page.lines.is_empty() else "",
		"time": stamp,
		"preview_png": preview,
	}


func _slot_name(index: int) -> String:
	return "slot-%d.json" % (index + 1)


func _read_slot(name: String) -> Dictionary:
	var data := _read(name)
	return data if _valid_slot(data) else {}


func _read_slot_summary(name: String) -> Dictionary:
	if not _temporary:
		var file := FileAccess.open(_directory.path_join(name), FileAccess.READ)
		if file == null:
			return {}
		var first_line := file.get_line()
		if first_line.ends_with(",") and file.get_position() < file.get_length():
			var head: Variant = JSON.parse_string(first_line.trim_suffix(",") + "}")
			if head is Dictionary and _valid_slot(head):
				return _slot_summary(head)

	# Older files are a single JSON line with the thumbnail stored inline.
	var data := _read_slot(name)
	return _slot_summary(data) if not data.is_empty() else {}


func _valid_slot(data: Dictionary) -> bool:
	if data.get("version") != 1 or not (data.get("page") is float or data.get("page") is int):
		return false
	for key in ["title", "line", "time"]:
		if not data.get(key) is String:
			return false
	return true


func _slot_summary(data: Dictionary) -> Dictionary:
	return {"title": data.title, "line": data.line, "time": data.time}


func _write_slot(name: String, data: Dictionary) -> Error:
	if not _temporary and FileAccess.file_exists(_directory.path_join(name)) and _read_slot(name).is_empty():
		return ERR_FILE_CORRUPT
	return _write(name, data, true)


func _read(name: String) -> Dictionary:
	if _temporary:
		return _session_records.get(name, {}).duplicate(true)
	var path := _directory.path_join(name)
	if not FileAccess.file_exists(path):
		return {}
	var value: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	return value if value is Dictionary else {}


func _write(name: String, value: Dictionary, is_slot := false) -> Error:
	if _temporary:
		_session_records[name] = value.duplicate(true)
		return OK
	var error := DirAccess.make_dir_recursive_absolute(_directory)
	if error != OK:
		return error

	var path := _directory.path_join(name)
	var staged := "%s.%d.%d.tmp" % [path, OS.get_process_id(), Time.get_ticks_usec()]
	var stream := FileAccess.open(staged, FileAccess.WRITE)
	if stream == null:
		return FileAccess.get_open_error()
	stream.store_string(_encode_slot(value) if is_slot else JSON.stringify(value))
	stream.flush()
	error = stream.get_error()
	stream.close()
	if error == OK:
		error = DirAccess.rename_absolute(staged, path)
	if error != OK:
		DirAccess.remove_absolute(staged)
	return error


func _encode_slot(data: Dictionary) -> String:
	# Keep the original JSON schema. The first line contains the fields needed by
	# the index, so listing 120 slots avoids reading the thumbnail payloads.
	var head := {}
	var rest := data.duplicate()
	for key in ["version", "page", "title", "line", "time"]:
		if rest.has(key):
			head[key] = rest[key]
			rest.erase(key)
	if rest.is_empty():
		return JSON.stringify(head)
	return JSON.stringify(head).trim_suffix("}") + ",\n" + JSON.stringify(rest).trim_prefix("{")


func _load_preview(encoded: Variant) -> Texture2D:
	if not encoded is String or encoded.is_empty() or encoded.length() > 2097152:
		return null
	var png := Marshalls.base64_to_raw(encoded)
	if png.size() < 24 or png.slice(0, 8) != PackedByteArray([137, 80, 78, 71, 13, 10, 26, 10]):
		return null
	var width := (png[16] << 24) | (png[17] << 16) | (png[18] << 8) | png[19]
	var height := (png[20] << 24) | (png[21] << 16) | (png[22] << 8) | png[23]
	if Vector2i(width, height) not in [PREVIEW_SIZE, Vector2i(384, 288)]:
		return null
	var image := Image.new()
	if image.load_png_from_buffer(png) != OK:
		return null
	return ImageTexture.create_from_image(image)

