extends RefCounted
const FastArt := preload("res://fast/art.gd")
## Lookup-only resource layer. The caller must authorize the active artwork first.
## No caller controls a physical file path, offset, codec, or allocation size.

const Contract := preload("res://motion/resources/contract.gd")
const Paths := preload("res://formal/data_paths.gd")
const INDEX := "res://motion/resources/index.json"
const PACKAGE := "WinglessMotion.assets"
const HEADER := "WMOTION1"
const MIB := 1048576
const LIMITS := {"static":0, "low":8*MIB, "standard":24*MIB, "high":48*MIB}
const FORMAL := ["", "image-library/objects/", "gallery-catalog/objects/", "media/", "chapter-entry/pictures/"]

# Mutable state is confined to the presentation thread. Workers receive one
# immutable image descriptor. They neither use nor populate the cache.
static var _table: Dictionary = {}
static var _attempted := false
static var _verified_catalog: Dictionary = {}
static var _mode := "static"
static var _header_state := 0
static var _lru: Dictionary = {}
static var _used := 0
static var _peak := 0
static var _hits := 0
static var _native_hits := 0
static var _misses := 0
static var _failures := 0


static func configure(mode: String) -> void:
	var next_mode := mode if LIMITS.has(mode) else "static"
	if _mode != next_mode:
		clear()
		_mode = next_mode


static func clear() -> void:
	trim_cache()
	_table = {}
	_attempted = false
	_header_state = 0


static func trim_cache() -> void:
	# Active actors keep their texture references and verified descriptors.
	_lru.clear()
	_used = 0


static func available() -> bool:
	if _mode == "static" or not _ready_table():
		return false
	if _header_state != 0:
		return _header_state > 0
	var f := FileAccess.open(_package_path(), FileAccess.READ)
	_header_state = -1
	if f != null and f.get_length() == Contract.BYTE_LENGTH:
		if f.get_buffer(8).get_string_from_ascii() == HEADER and f.get_buffer(32).hex_encode() == Contract.INDEX_SHA:
			_header_state = 1
	return _header_state > 0


static func stats() -> Dictionary:
	return {"mode":_mode,"entries":_lru.size(),"bytes":_used,"limit":LIMITS[_mode],
		"peak":_peak,"hits":_hits,"native_hits":_native_hits,"misses":_misses,"failures":_failures}


static func _sha(bytes: PackedByteArray) -> String:
	return preload("res://fast/integrity.gd").digest(bytes)


static func _ready_table() -> bool:
	if _attempted:
		return not _table.is_empty()
	_attempted = true
	var f := FileAccess.open(INDEX, FileAccess.READ)
	if f == null or f.get_length() < 1 or f.get_length() > MIB:
		return false
	var data := f.get_buffer(f.get_length())
	f.close()
	if _sha(data) != Contract.INDEX_SHA:
		return false
	if not _verified_catalog.is_empty():
		_table=_verified_catalog
		return true
	var value: Variant = JSON.parse_string(data.get_string_from_utf8())
	if not value is Dictionary or value.get("v") != 1:
		return false
	for k in ["images", "art", "regions", "refs", "sizes"]:
		if not value.get(k) is Dictionary:
			return false
	_seal_index(value)
	_verified_catalog=value
	_table=value
	return true


static func _seal_index(row:Variant)->void:
	if row is Dictionary:
		for k:Variant in row:_seal_index(row[k])
		row.make_read_only()
	elif row is Array:
		for child:Variant in row:_seal_index(child)
		row.make_read_only()


static func digest_for(id: String) -> String:
	if _mode == "static" or not _ready_table():
		return ""
	return str(_table.refs.get(id, ""))


static func _registered(row: Dictionary) -> String:
	if row.get("eligible") != true or not str(row.get("id","")).begins_with("portrait:"):
		return ""
	var sha := digest_for(str(row.get("id","")))
	if sha.is_empty() or row.get("sha256",sha) != sha:
		return ""
	if row.get("file","") != "res://motion/assets/" + sha + ".blob":
		return ""
	return sha


static func _cached(key: String) -> Resource:
	if not _lru.has(key):
		return null
	var pair: Array = _lru[key]
	_lru.erase(key)
	_lru[key] = pair
	_hits += 1
	return pair[0] as Resource


static func _store(key: String, value: Resource, bytes: int) -> void:
	var budget: int = LIMITS[_mode]
	if bytes < 1 or bytes > budget or value == null:
		return
	if _lru.has(key):
		_used -= int(_lru[key][1])
		_lru.erase(key)
	while _used + bytes > budget and not _lru.is_empty():
		var oldest: String = _lru.keys()[0]
		_used -= int(_lru[oldest][1])
		_lru.erase(oldest)
	_lru[key] = [value, bytes]
	_used += bytes
	_peak = maxi(_used, _peak)


static func _block(path: String, offset: int, count: int, expected: String) -> PackedByteArray:
	if count < 1 or count > 8*MIB or offset < 0:
		return PackedByteArray()
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		return PackedByteArray()
	if offset > 0:
		if offset < 40 or f.get_length() != Contract.BYTE_LENGTH or offset+count > Contract.BYTE_LENGTH:
			return PackedByteArray()
		if f.get_buffer(8).get_string_from_ascii() != HEADER or f.get_buffer(32).hex_encode() != Contract.INDEX_SHA:
			return PackedByteArray()
		f.seek(offset)
	elif f.get_length() != count:
		return PackedByteArray()
	var raw := f.get_buffer(count)
	f.close()
	if raw.size() != count or _sha(raw) != expected:
		return PackedByteArray()
	return raw


static func _package_path() -> String:
	return Paths.content_dir().path_join(PACKAGE)


static func _descriptor(sha: String) -> Dictionary:
	if _mode == "static" or sha.is_empty() or not _ready_table():
		return {}
	var row: Array = _table.images.get(sha, [])
	if row.size() != 5:
		return {}
	var source := int(row[0])
	var size := Vector2i(int(row[2]), int(row[3]))
	var off := int(row[4])
	if source < 0 or source >= FORMAL.size() or (source == 0) != (off > 0):
		return {}
	if size.x < 1 or size.y < 1 or size.x > 4096 or size.y > 4096 or size.x*size.y > 4194304:
		return {}
	var path := _package_path()
	if source != 0:
		var subdir: String = FORMAL[source]
		if source != 4:
			subdir += sha.left(2) + "/"
		path = Paths.root().path_join(subdir + sha + ".png")
	return {"path":path,"sha":sha,"offset":off,"bytes":int(row[1]),"size":size,"native":source!=0}


static func decode(desc: Dictionary) -> Image:
	# Worker-safe. Descriptor is obtained on the owner thread from the pinned index.
	if desc.is_empty():
		return null
	if desc.native:
		var row := FastArt.info(desc.path)
		if not row.is_empty():
			if int(row[0]) != int(desc.bytes) or desc.sha != desc.path.get_file().get_basename() or not FastArt.verified(desc.path, row):
				return null
			var master := FastArt.decode(desc.path)
			return master if master != null and master.get_size() == desc["size"] else null
	var raw := _block(desc.path, desc.offset, desc.bytes, desc.sha)
	if raw.is_empty():
		return null
	var image := Image.new()
	if image.load_png_from_buffer(raw) != OK or image.get_size() != desc["size"]:
		return null
	return image


static func _existing(desc: Dictionary) -> Texture2D:
	if desc.is_empty():
		return null
	var hit := _cached(desc.sha) as Texture2D
	if hit != null:
		return hit
	if desc.native:
		# No inactive catalogue is opened, and borrowed textures do not become LRU pins.
		var script_ref := load("res://formal/presentation_catalog.gd") as Script
		if script_ref != null and script_ref.has_method("cached_motion_texture"):
			hit = script_ref.call("cached_motion_texture", Paths.root(), desc.sha, desc["size"]) as Texture2D
			if hit != null and Vector2i(hit.get_size()) == desc["size"]:
				_native_hits += 1
				return hit
	_misses += 1
	return null


static func _upload(desc: Dictionary, source: Image) -> Texture2D:
	if _mode == "static" or desc.is_empty() or source == null or source.get_size() != desc["size"]:
		_failures += 1
		return null
	var texture := ImageTexture.create_from_image(source)
	_store(desc.sha, texture, source.get_width()*source.get_height()*4)
	return texture


static func _texture(sha: String) -> Texture2D:
	var desc := _descriptor(sha)
	if desc.is_empty():
		return null
	var hit := _existing(desc)
	if hit != null:
		return hit
	return _upload(desc,decode(desc))


static func texture_for(id: String) -> Texture2D:
	return _texture(digest_for(id)) if id.begins_with("portrait:") else null


static func texture(row: Dictionary) -> Texture2D:
	return _texture(_registered(row))


static func image(row: Dictionary) -> Image:
	# A mutable, unshared CPU image is returned for legacy composition callers.
	return decode(_descriptor(_registered(row)))


static func small(path: String) -> Texture2D:
	if not path.begins_with("res://art/actor/face/") or _mode == "static" or not _ready_table():
		return null
	return _texture(str(_table.art.get(path,"")))


static func title_descriptor(path: String) -> Dictionary:
	if _mode == "static" or not path.begins_with("res://art/") or path.begins_with("res://art/actor/") or not _ready_table():
		return {}
	return _descriptor(str(_table.art.get(path,"")))


static func region(row: Dictionary, box: Rect2i) -> Image:
	if _mode == "static" or not _ready_table() or row.get("eligible") != true:
		return null
	var id := str(row.get("id",""))
	var spec: Array = _table.regions.get(id,[])
	if spec.size() != 9 or not box.has_area():
		return null
	if int(spec[1]) == 1:
		if row.get("recipe_id","") != spec[0] or not str(row.get("file","")).is_empty():
			return null
	elif _registered(row) != spec[0]:
		return null
	var full: Array = _table.sizes.get(id,[])
	if full.size() != 2 or (row.has("size") and row["size"] != full):
		return null
	var rect := Rect2i(int(spec[2]),int(spec[3]),int(spec[4]),int(spec[5]))
	if not rect.has_area() or not Rect2i(0,0,int(full[0]),int(full[1])).encloses(rect) or not rect.encloses(box):
		return null
	var bytes := rect.size.x*rect.size.y*4
	if bytes > 2*MIB:
		return null
	var key := "region:" + str(spec[8]) + ":" + str(rect.size.x)
	var source := _cached(key) as Image
	if source == null:
		_misses += 1
		var packed := _block(_package_path(),int(spec[6]),int(spec[7]),str(spec[8]))
		if packed.is_empty():
			_failures += 1
			return null
		var raw := packed.decompress(bytes,FileAccess.COMPRESSION_DEFLATE)
		if raw.size() != bytes:
			_failures += 1
			return null
		source = Image.create_from_data(rect.size.x,rect.size.y,false,Image.FORMAT_RGBA8,raw)
		if source == null:
			_failures += 1
			return null
		_store(key,source,bytes)
	return source.get_region(Rect2i(box.position-rect.position,box.size))
