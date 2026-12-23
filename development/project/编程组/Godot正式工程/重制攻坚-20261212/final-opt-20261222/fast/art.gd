extends RefCounted
## Decode on the CPU. Only the presentation thread may publish textures or
## retain decoded images. Speculation never changes an admission decision.
const Data := preload("res://fast/data.gd")
const MIB := 1048576
const CPU_LIMIT := 64 * MIB
const WIRE_LIMIT := 12 * MIB
static var _table := Data.table("art")
static var _running := {}
static var _guards := {}
static var _published := {}
static var _upload_lock:=Mutex.new()
static var _resident := {}
static var _wire := {}
static var _scaled := {}
static var _scaled_size := 0
static var resizes := {"made":0,"reused":0,"peak":0}
static var _ram := 0
static var _bytes := 0
static var _budget := 0
static var _capture := OS.has_environment("WINGLESS_CAPTURE_MANAGED")
static var _stats := {"requested":0, "hits":0, "async_hits":0, "decoded":0, "started":0, "peak":0,"reused_bases":0}


static func info(path: String) -> Array:
	if not path.ends_with(".png") or path.length() < 80:
		return []
	var key := path.get_file().get_basename()
	var row: Array = _table.get(key, [])
	if row.is_empty():
		return []
	var subdir := "/portrait-reuse/" if row[8] == 2 else ("/gallery-catalog/" if row[8] == 1 else "/image-library/")
	return row if path.ends_with(subdir + "objects/" + key.left(2) + "/" + key + ".png") else []


static func _parent(path: String, key: String) -> String:
	return path.get_base_dir().get_base_dir().path_join(key.left(2)).path_join(key + ".png")


static func _packed(path: String) -> String:
	return path.get_basename() + ".webp"


static func exists(path: String) -> bool:
	var row := info(path)
	if row.is_empty():
		return FileAccess.file_exists(path)
	return FileAccess.file_exists(_packed(path)) and (row[6] == "" or FileAccess.file_exists(_packed(_parent(path, row[6]))))


static func _wire_bytes(path: String, row: Array, fresh := false) -> PackedByteArray:
	var main := Thread.is_main_thread()
	if main and not fresh and _wire.has(path):
		return _wire[path]
	var bytes := Data.bounded(_packed(path), row[4], row[5])
	if main:
		if _wire.has(path):
			_bytes -= _wire[path].size()
			_wire.erase(path)
		if bytes.size() > 0 and bytes.size() <= WIRE_LIMIT:
			while not _wire.is_empty() and (_wire.size() >= 10 or _bytes + bytes.size() > WIRE_LIMIT):
				var first: String = _wire.keys()[0]
				_bytes -= _wire[first].size()
				_wire.erase(first)
			_wire[path] = bytes
			_bytes += bytes.size()
	return bytes


static func verified(path: String, row: Array, fresh := false) -> bool:
	if not fresh and Thread.is_main_thread() and _guards.has(path):fresh=true
	# A worker can already have verified the complete patch and its parent.
	# Avoid a second synchronous disk pass on the main thread. Explicit fresh
	# checks (especially restore, gallery and diagnostics) never use this path.
	if not fresh and Thread.is_main_thread() and not row.is_empty() and is_same(row, info(path)):
		if _running.has(path):
			_join(path, true)
		if _resident.has(path):
			return true
	if row.is_empty() or _wire_bytes(path, row, fresh).is_empty():
		return false
	if row[6] == "":
		return true
	var base := _parent(path, row[6])
	var original := info(base)
	return not original.is_empty() and original[6] == "" and original[1] == row[1] and original[2] == row[2] \
		and original[3] == row[3] and not _wire_bytes(base, original, fresh).is_empty()


static func source_sha(path: String) -> String:
	var row := info(path)
	if row.is_empty():
		return Data.Integrity.file(path)
	return path.get_file().get_basename() if verified(path, row, true) else ""


static func _leaf(path: String, row: Array) -> Image:
	var buf := _wire_bytes(path, row)
	var im := Image.new()
	if buf.is_empty() or im.load_webp_from_buffer(buf) != OK or im.is_empty():
		return null
	var format := Image.FORMAT_RGBA8 if row[3] else Image.FORMAT_RGB8
	if im.get_format() != format:
		im.convert(format)
	return im


static func _retain(path: String, im: Image, speculative: bool) -> void:
	if not Thread.is_main_thread() or im == null or _resident.has(path):
		return
	var count := im.get_data_size()
	var limit := CPU_LIMIT / 2 if _capture else CPU_LIMIT
	if count > limit:
		return
	while not _resident.is_empty() and (_resident.size() >= 16 or count + _ram > limit):
		var first: String = _resident.keys()[0]
		_ram -= _resident[first][0].get_data_size()
		_resident.erase(first)
	_resident[path] = [im, speculative]
	_ram += count
	_stats.peak = maxi(_stats.peak, _ram)


static func _copy(im: Image) -> Image:
	# Consumers convert and patch images in place. Never return the retained
	# Image object itself. Godot shares the packed data until it is changed.
	return Image.create_from_data(im.get_width(), im.get_height(), false, im.get_format(), im.get_data())


static func cached_image(path: String) -> Image:
	if not path.is_empty() and Thread.is_main_thread() and _resident.has(path):
		return _copy(_resident[path][0])
	return null


## Back/front pages often share a background at exactly the same raster.
## Store only bilinear results for the current CPU image, before opacity,
## composition and effects. A different crop, frame or raster has a new key.
static func resize_for_page(image: Image, extent: Vector2i) -> Image:
	var size:=extent.x*extent.y*4
	var limit:=(8 if _capture else 18)*MIB
	if not Thread.is_main_thread() or size<512*1024 or size>limit or image.has_mipmaps() or image.get_format()!=Image.FORMAT_RGBA8:
		return preload("res://fast/scale.gd").resize(image,extent)
	var digest:=Data.sha(image.get_data())
	var key:=str(image.get_width(),"/",image.get_height(),"/",extent.x,"/",extent.y,"/",digest)
	if not digest.is_empty() and _scaled.has(key):
		var loaded:Image=_scaled[key]
		_scaled.erase(key)
		_scaled[key]=loaded
		resizes.reused+=1
		return _copy(loaded)
	image=preload("res://fast/scale.gd").resize(image,extent)
	resizes.made+=1
	if digest.is_empty() or image.get_size()!=extent:return image
	while not _scaled.is_empty() and (_scaled_size+size>limit or _scaled.size()>=5):
		var first:String=_scaled.keys()[0]
		_scaled_size-=_scaled[first].get_data_size()
		_scaled.erase(first)
	_scaled[key]=_copy(image)
	_scaled_size+=size
	resizes.peak=maxi(resizes.peak,_scaled_size)
	return image


## An uploaded ImageTexture can otherwise force a synchronous GPU download
## a moment later for page transitions or a foreground crop. Keep only weak
## texture links, using the same byte-capped CPU image pool for pixel data.
static func published(tex: ImageTexture, im:Image, path: String = "") -> void:
	if not Thread.is_main_thread() or tex==null:
		return
	var id:=tex.get_instance_id()
	# The same ImageTexture may have been updated, or its token may
	# already have fallen out of the short table. Replace the CPU image
	# even if a one-shot invalidation ran between the two uploads.
	_unpublished(id)
	if im==null or im.has_mipmaps() or im.is_compressed() or im.get_size()!=Vector2i(tex.get_size()):return
	if not _resident.has(path) or _resident[path][0].get_format()!=im.get_format() or _resident[path][0].get_size()!=im.get_size() or _resident[path][0].get_data()!=im.get_data():
		path="upload:"+str(id)
		_retain(path,_copy(im),false)
	if not _resident.has(path):
		return
	var callback:=_unpublished.bind(id)
	if not tex.changed.is_connected(callback) and tex.changed.connect(callback,CONNECT_ONE_SHOT)!=OK:return
	_upload_lock.lock()
	if _published.size()>=64:
		_published.erase(_published.keys()[0])
	_published[id]=[weakref(tex),path,_resident[path][0].get_instance_id()]
	_upload_lock.unlock()


static func _unpublished(id: int) -> void:
	_upload_lock.lock()
	_published.erase(id)
	_upload_lock.unlock()
	# Signal emission can originate off-thread. Only the main thread
	# owns the byte counts and LRU. An evicted token alone denies access.
	if not Thread.is_main_thread():return
	var key:="upload:"+str(id)
	if _resident.has(key):
		_ram-=_resident[key][0].get_data_size()
		_resident.erase(key)


static func upload_token(texture:Texture2D)->Array:
	if not texture is ImageTexture or not Thread.is_main_thread():return []
	_upload_lock.lock()
	var pair:Array=_published.get(texture.get_instance_id(),[])
	_upload_lock.unlock()
	return pair if pair.size()==3 and pair[0].get_ref()==texture else []


## Refresh only the exact live upload. Never reconstruct, retain a new
## object or reset the speculative flag on the strength of a prediction.
static func touch_picture(texture: Texture2D) -> bool:
	if not texture is ImageTexture or not Thread.is_main_thread():return false
	var token:=upload_token(texture)
	if token.is_empty() or not _resident.has(token[1]) or _guards.has(token[1]):return false
	var entry:Array=_resident[token[1]]
	if entry[0].get_instance_id()!=token[2] or Vector2(entry[0].get_size())!=texture.get_size():return false
	_resident.erase(token[1])
	_resident[token[1]]=entry
	return true


static func pixels(texture: Texture2D) -> Image:
	if texture is ImageTexture and Thread.is_main_thread():
		var pair:=upload_token(texture)
		if not pair.is_empty() and _resident.has(pair[1]):
			var image:Image=_resident[pair[1]][0]
			if image.get_instance_id()==pair[2] and Vector2(image.get_size())==texture.get_size():
				return _copy(image)
	return texture.get_image() if texture != null else null


static func _decode(path: String, row: Array, prepared: Image = null) -> Image:
	var patch := _leaf(path, row)
	if patch == null:
		return null
	var target := Vector2i(int(row[1]), int(row[2]))
	if row[6] == "":
		return patch if patch.get_size() == target else null
	var base := _parent(path, row[6])
	var prior := info(base)
	if prior.is_empty() or prior[6] != "" or prior[3] != row[3] or prior[1] != row[1] or prior[2] != row[2]:
		return null
	var reused := Thread.is_main_thread() and _resident.has(base)
	var original: Image = prepared if prepared!=null else (_resident[base][0] if reused else _leaf(base, prior))
	if original == null or original.get_size() != target:
		return null
	var main := Thread.is_main_thread()
	if main and not reused:
		_retain(base, original, false)
	var image := _copy(original) if main else original
	var slots: Array = row[7]
	if slots.is_empty() or slots.size() % 6 != 0:
		return null
	for i in range(0, slots.size(), 6):
		var box := Rect2i(int(slots[i]), int(slots[i+1]), int(slots[i+2]), int(slots[i+3]))
		var offset := Vector2i(int(slots[i+4]), int(slots[i+5]))
		if not Rect2i(Vector2i.ZERO, patch.get_size()).encloses(box) or not Rect2i(Vector2i.ZERO, target).encloses(Rect2i(offset, box.size)):
			return null
		image.blit_rect(patch, box, offset)
	return image


static func decode(path: String) -> Image:
	var row := info(path)
	if row.is_empty():
		return Image.load_from_file(path)
	if not Thread.is_main_thread():
		return _decode(path, row)
	_stats.requested += 1
	if _running.has(path):
		_join(path, true)
	if _resident.has(path):
		var pair: Array = _resident[path]
		_stats.hits += 1
		if pair[1]:
			_stats.async_hits += 1
			pair[1] = false
		_resident.erase(path)
		_resident[path] = pair
		return _copy(pair[0])
	var result := _decode(path, row)
	if result == null:
		return null
	_stats.decoded += 1
	_retain(path, result, false)
	return _copy(result) if _resident.has(path) else result


class DecodeTask extends RefCounted:
	var id := -1
	var cost := 0
	var image: Image
	var prepared: Image
	var path: String
	var row: Array


static func _work(task: DecodeTask) -> void:
	task.image = _decode(task.path, task.row, task.prepared)
	task.prepared = null


static func _join(path: String, use: bool) -> void:
	var task: DecodeTask = _running[path]
	var result := WorkerThreadPool.wait_for_task_completion(task.id)
	_running.erase(path)
	_budget -= task.cost
	if use and result == OK and task.image != null:
		_retain(task.path, task.image, true)


static func poll() -> void:
	if not Thread.is_main_thread() or _running.is_empty():
		return
	for path: String in _running.keys():
		if WorkerThreadPool.is_task_completed(_running[path].id):
			_join(path, true)


static func warm(path: String, batch := false) -> bool:
	if not Thread.is_main_thread() or OS.has_feature("nothreads") or OS.get_processor_count() < 3:
		return false
	if _running.has(path) or _resident.has(path):
		return false
	var row := info(path)
	if row.is_empty() or (int(row[4]) < 24576 and row[6] == ""):
		return false
	var cost := int(row[1]) * int(row[2]) * 4
	var workers:=1 if _capture else 2
	var ceiling:=20 if _capture else 36
	if batch:
		workers=mini(2 if _capture else 5,maxi(1,OS.get_processor_count()-2))
		ceiling=32 if _capture else 84
	if _running.size() >= workers or _budget + cost > ceiling * MIB:
		return false
	var task := DecodeTask.new()
	task.path = path
	task.row = row
	task.cost = cost
	if row[6]!="":
		# Give the worker a private Image with shared, copy-on-write pixels.
		# No worker reads or mutates the main-thread resident dictionaries.
		task.prepared = cached_image(_parent(path,row[6]))
		if task.prepared!=null:
			_stats.reused_bases += 1
	task.id = WorkerThreadPool.add_task(_work.bind(task), false, "Wingless image lookahead")
	if task.id < 0:
		return false
	_running[path] = task
	_budget += cost
	_stats.started += 1
	if batch:_stats["batch_started"]=_stats.get("batch_started",0)+1
	return true


static func release() -> void:
	if not Thread.is_main_thread():
		return
	for path: String in _running.keys():
		_join(path, false)
	_resident.clear()
	_upload_lock.lock()
	_published.clear()
	_upload_lock.unlock()
	_scaled.clear()
	_scaled_size = 0
	_wire.clear()
	_bytes = 0
	_ram = 0
