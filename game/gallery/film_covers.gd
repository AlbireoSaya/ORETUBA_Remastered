extends RefCounted
## One film page is either verified external ending photos or built-in
## opening art. The latter may use the same resource for several cards.
const H := preload("res://formal/ui/h12.gd")
const Library := preload("res://formal/ui/ending/library.gd")
const ART := {"op1":"ef10", "op2":"bg13b", "op03":"bg41", "ota":"bg47", "op00":"bg41", "np":"bg13b"}

var _photos: Library.PhotoBatch
var _pending := {}
var _ready := {}
var small := false


func _init(keys: Array[String], compact: bool) -> void:
	if keys.is_empty():
		return
	if keys[0] in Library.PEOPLE:
		small = compact
		_photos = Library.prepare_photos(keys, small)
		return
	for key: String in keys:
		var name: String = ART.get(key, "")
		if name.is_empty():
			continue
		if name == "ef10":
			_ready[key] = H.twin()
			continue
		var path := "res://gallery/art/" + name + ".jpg"
		if _pending.has(path):
			_pending[path].append(key)
		elif ResourceLoader.exists(path):
			if not OS.has_environment("WINGLESS_CAPTURE_MANAGED") and not ResourceLoader.has_cached(path) \
					and ResourceLoader.load_threaded_request(path, "Texture2D") == OK:
				_pending[path] = [key]
			else:
				_ready[key] = load(path) as Texture2D
		elif OS.has_feature("editor") and FileAccess.file_exists(path):
			_ready[key] = ImageTexture.create_from_image(Image.load_from_file(path))


func deferred() -> bool:
	return _photos.group >= 0 if _photos != null else not _pending.is_empty()


func cancel() -> void:
	if _photos != null:
		_photos.cancel()


func waiting() -> bool:
	if _photos != null:
		return _photos.waiting()
	for path: String in _pending:
		if ResourceLoader.load_threaded_get_status(path) == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
			return true
	return false


func join() -> void:
	if _photos != null:
		_photos.join()
	# Pair every successful request with a get, even on close or a page flip.
	for path: String in _pending:
		ResourceLoader.load_threaded_get(path)
	_pending.clear()


func collect(budget_usec: int) -> Dictionary:
	if _photos != null:
		return Library.finish_photos(_photos, budget_usec)
	var textures := _ready
	_ready = {}
	for path: String in _pending.keys():
		if ResourceLoader.load_threaded_get_status(path) == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
			continue
		var texture := ResourceLoader.load_threaded_get(path) as Texture2D
		for key: String in _pending[path]:
			textures[key] = texture
		_pending.erase(path)
	return textures


func finished() -> bool:
	return _photos.finished() if _photos != null else _pending.is_empty()
