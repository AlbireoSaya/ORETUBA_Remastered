extends RefCounted
const FastArt := preload("res://fast/art.gd")

const MAX_WORKERS := 4
const MAX_JOBS := 6
const MIN_PNG_BYTES := 1024 * 1024
const MAX_PNG_BYTES := 8 * 1024 * 1024
const MAX_RASTER_BYTES := 64 * 1024 * 1024


class Job extends RefCounted:
	var path: String
	var sha: String
	var bytes: int
	var raster: Vector2i
	var image: Image
	var _wide_channels := PackedByteArray()

	func _init(file_path: String, part: Dictionary) -> void:
		path = file_path
		sha = part["sha256"]
		bytes = int(part["bytes"])
		raster = Vector2i(int(part["raster_size"][0]), int(part["raster_size"][1]))

	func decode() -> void:
		var compressed:=FastArt.info(path)
		if not compressed.is_empty():
			if path.get_file().get_basename()!=sha or int(compressed[0])!=bytes or Vector2i(compressed[1],compressed[2])!=raster:
				return
			var decoded:=FastArt.decode(path)
			if decoded!=null and decoded.get_size()==raster:
				image=decoded
			return
		var file := FileAccess.open(path, FileAccess.READ)
		if file == null or file.get_length() != bytes:
			return
		var raw := file.get_buffer(bytes)
		file.close()
		if raw.size() != bytes or _png_raster(raw) != raster:
			return
		var hash := HashingContext.new()
		if hash.start(HashingContext.HASH_SHA256) != OK or hash.update(raw) != OK \
				or hash.finish().hex_encode() != sha:
			return
		if raw[24] > 8:
			# Keep the verified bytes and decode wider channels one at a time.
			_wide_channels = raw
			return
		image = _decode_png(raw)

	func decoded_image() -> Image:
		if not _wide_channels.is_empty():
			image = _decode_png(_wide_channels)
			_wide_channels = PackedByteArray()
		return image

	func _decode_png(raw: PackedByteArray) -> Image:
		var decoded := Image.new()
		return decoded if decoded.load_png_from_buffer(raw) == OK and decoded.get_size() == raster else null

	static func _png_raster(raw: PackedByteArray) -> Vector2i:
		# IHDR dimensions are big endian. Check the allocation bound before decoding.
		return Vector2i(_u32_be(raw, 16), _u32_be(raw, 20))

	static func _u32_be(raw: PackedByteArray, offset: int) -> int:
		return (raw[offset] << 24) | (raw[offset + 1] << 16) | (raw[offset + 2] << 8) | raw[offset + 3]


static func part_for(selection: Dictionary) -> Dictionary:
	var request: Dictionary = selection.get("request", {})
	var rendition: Dictionary = selection.get("rendition", {})
	var parts: Array = rendition.get("parts", [])
	if (request.get("source") != "OT" or request.get("scene") != "op.sob" or request.get("role") != "background"
			or rendition.get("operation") != "file" or parts.size() != 1):
		return {}
	var part: Dictionary = parts[0]
	return part if part.get("role") == "main" else {}


static func start(root: String, selections: Dictionary, initial:Dictionary={}) -> Dictionary:
	if not root.is_absolute_path() or root.begins_with("res://") or root.begins_with("user://") \
			or OS.has_feature("nothreads") or not Thread.is_main_thread():
		return {}
	var workers := mini(MAX_WORKERS, OS.get_processor_count())
	var configured := int(ProjectSettings.get_setting("threading/worker_pool/max_threads", -1))
	if configured >= 0:
		workers = mini(workers, configured)
	if workers < 2:
		return {}
	var jobs: Array[Job] = []
	var by_hash := {}
	var by_group := {}
	var raster_bytes := 0
	for group: int in selections:
		var part := part_for(selections[group])
		var size := int(part.get("bytes", 0))
		if size < MIN_PNG_BYTES or size > MAX_PNG_BYTES:
			continue
		var sha: String = part["sha256"]
		var relative := "objects/%s/%s.png" % [sha.left(2), sha]
		if part["path"] != relative:
			continue
		if not by_hash.has(sha):
			var width := int(part["raster_size"][0])
			var height := int(part["raster_size"][1])
			if width > 4096 or height > 4096:
				continue
			var memory := width * height * 4
			if jobs.size() >= MAX_JOBS or raster_bytes + memory > MAX_RASTER_BYTES:
				continue
			var request := Job.new(root.path_join(relative), part)
			jobs.append(request)
			by_hash[sha] = request
			raster_bytes += memory
		by_group[group] = by_hash[sha]
	if jobs.size() < 2:
		return {}
	if _adopt(jobs,initial):
		return {"backgrounds":by_group,"joined":true}
	# Leave a smaller input for the caller, which also validates the text layers.
	# The caller already owns an allocator arena used for serial PNG decoding.
	var main_job: Job = jobs[0]
	for job in jobs:
		if job.bytes < main_job.bytes:
			main_job = job
	jobs.erase(main_job)
	var task := WorkerThreadPool.add_group_task(_decode_job.bind(jobs), jobs.size(),
		mini(workers - 1, jobs.size()), true, "OT opening backgrounds")
	return {"task": task, "main_job": main_job, "backgrounds": by_group} if task >= 0 else {}


static func finish(batch: Dictionary, text_ok: bool) -> Dictionary:
	if batch.is_empty():
		return {}
	if batch.get("joined",false):
		return batch["backgrounds"] if text_ok else {}
	if text_ok:
		batch["main_job"].decode()
	# Jobs own their results. Join before releasing them or publishing textures.
	WorkerThreadPool.wait_for_group_task_completion(batch["task"])
	return batch["backgrounds"] if text_ok else {}


static func _decode_job(index: int, jobs: Array[Job]) -> void:
	jobs[index].decode()


# Only the initial story opening prepares this group, on the already active
# visual worker. The sheets have no authority over the actual source calls.
const OPENING_KEYS:=["4bf338c4d30f064cca91dffd1cf0d4b9091338ffc4cb32febef1107feb0e49d7", "6c299f710a5f0d03832ea45661dc1ea992b7124d839c7c1d866b0809cea2ddb2", "7efc8b430941d1b76f6a20f7dd73b281cddf7360c214b697e2ac3a5d01a26715", "8d9cbd9ed479c0968bdf9389ca9f02fa5f98e554dfa989e5265a1df19ce76135", "cac09dff34858d3afa3601e3106e7013661d331fcd899f2473bd7c61bd46be2d"]

static func initial_pictures(root:String)->Dictionary:
	if Thread.is_main_thread() or OS.get_processor_count()<4 or OS.has_environment("WINGLESS_CAPTURE_MANAGED"):
		return {}
	var free:=preload("res://fast/pressure.gd").headroom()
	if free>=0 and free<1536*1048576:return {}
	var files:Dictionary={}
	var library:=root.path_join("image-library/objects")
	for key:String in OPENING_KEYS:
		var path:=library.path_join(key.left(2)).path_join(key+".png")
		var row:=FastArt.info(path)
		if row.size()!=10 or row[6]!="":return {}
		var image:=FastArt.decode(path)
		if image==null or image.get_size()!=Vector2i(int(row[1]),int(row[2])) or image.get_format()!=Image.FORMAT_RGB8:
			return {}
		files[path]=image
	return files

static func _adopt(jobs:Array[Job],seen:Dictionary)->bool:
	if seen.size()!=jobs.size() or seen.is_empty() or not Thread.is_main_thread():return false
	for job:Job in jobs:
		var im:Image=seen.get(job.path)
		if im==null or im.get_size()!=job.raster or job.path.get_file().get_basename()!=job.sha:return false
		var row:=FastArt.info(job.path)
		if row.size()!=10 or row[6]!="" or int(row[0])!=job.bytes or job.raster!=Vector2i(int(row[1]),int(row[2])):return false
		# A cancel, remount, failed read or later content change must not be
		# masked by the worker's result, nor by another presentation cache.
		if not FastArt.verified(job.path,row,true):return false
	for job:Job in jobs:job.image=seen[job.path]
	return true
