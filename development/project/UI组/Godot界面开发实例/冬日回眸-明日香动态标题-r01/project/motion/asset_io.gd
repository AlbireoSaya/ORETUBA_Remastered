extends RefCounted
## The catalogue carries logical PNG keys only. Raw images are read from one
## adjacent data file. No executable code or external path can be supplied by a row.
const INDEX := "res://motion/asset_map.json"
const FILENAME := "AsukaMotion.assets"
const HEADER := "AWINGS01"
static var _lock := Mutex.new()
static var _records := {}
static var _version := ""
static var _length := 0
static var _development := {}

static func _record(row: Dictionary) -> Array:
	if row.get("eligible") != true:
		return []
	var key := str(row.get("file",""))
	_lock.lock()
	if _records.is_empty() and FileAccess.file_exists(INDEX):
		var table: Variant = JSON.parse_string(FileAccess.get_file_as_string(INDEX))
		if table is Dictionary and table.get("format") == HEADER:
			_records = table.get("items",{})
			_version = str(table.get("identity",""))
			_length = int(table.get("bytes",0))
			if OS.has_feature("editor") and OS.has_environment("WINGS_EDITOR_INPUTS"):
				var path := OS.get_environment("WINGS_EDITOR_INPUTS")
				if FileAccess.file_exists(path):
					var sources: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
					if sources is Dictionary and sources.get("identity") == _version:
						_development = sources.get("paths",{})
	var rec: Array = _records.get(key,[])
	_lock.unlock()
	if rec.size() != 6 or not str(row.get("id","")) in rec[5]:
		return []
	if row.has("sha256") and key != "res://motion/assets/%s.blob"%str(row.sha256):
		return []
	return rec

static func _load(row: Dictionary, rec: Array) -> Image:
	if rec.is_empty():
		return null
	if not str(rec[4]).is_empty():
		var source := load(str(rec[4])) as Texture2D
		return source.get_image() if source else null
	var raw: PackedByteArray
	var key := str(row.file)
	if _development.has(key):
		raw = FileAccess.get_file_as_bytes(str(_development[key]))
	else:
		var root := OS.get_executable_path().get_base_dir()
		if OS.has_feature("editor"):
			root = ProjectSettings.globalize_path("res://").path_join("../Windows").simplify_path()
		var f := FileAccess.open(root.path_join(FILENAME),FileAccess.READ)
		if f == null or f.get_length() != _length or f.get_buffer(8).get_string_from_ascii() != HEADER:
			return null
		if f.get_buffer(32).hex_encode() != _version:
			return null
		f.seek(int(rec[0]))
		raw = f.get_buffer(int(rec[1]))
		f.close()
	if raw.size() != int(rec[1]):
		return null
	var ctx := HashingContext.new()
	ctx.start(HashingContext.HASH_SHA256)
	ctx.update(raw)
	if "res://motion/assets/%s.blob"%ctx.finish().hex_encode() != key:
		return null
	var decoded := Image.new()
	if decoded.load_png_from_buffer(raw) != OK or decoded.get_size() != Vector2i(int(rec[2]),int(rec[3])):
		return null
	return decoded

static func image(row: Dictionary) -> Image:
	return _load(row,_record(row))

static func texture(row: Dictionary) -> Texture2D:
	var rec := _record(row)
	if rec.is_empty():
		return null
	if not str(rec[4]).is_empty():
		return load(str(rec[4])) as Texture2D
	var decoded := _load(row,rec)
	return ImageTexture.create_from_image(decoded) if decoded else null

