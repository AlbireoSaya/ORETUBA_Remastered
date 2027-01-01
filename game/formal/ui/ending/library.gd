extends RefCounted
## Only the native good-end return gate and the verified OTR coda can qualify an ending.
const Paths = preload("res://formal/data_paths.gd")
const Progress = preload("res://formal/flow_product_progress.gd")
const Integrity := preload("res://fast/integrity.gd")
const Ledger := preload("res://fast/ledger.gd")
const INDEX_BYTES := 85804
const INDEX_SHA = "36e8c2e55bc37ac0686b848d28fc28f40a0024becc4b332ebaf89973cf1977e5"
const BRANCH = "h12_confirmed_endings"
const SEEN = "h12_seen_films"
const HEARD = "h12_heard_music"
const PEOPLE = ["asuka", "kyo", "hiyoko", "naru", "ai", "kobato", "misaki"]
const NAMES = {"asuka":"渡来明日香", "kyo":"山科京", "hiyoko":"玉泉日和子", "naru":"凤鸣",
	"ai":"香田亚衣", "kobato":"羽田小鸠", "misaki":"林田美咲"}
const PHOTOS = {"asuka":"asu21b","kyo":"miy14","hiyoko":"hiy26","naru":"nar26a","ai":"ai_39",
	"kobato":"kob28a","misaki":"mis79","normal":"bg75","bad":"bg22c","after":"bg19b"}
const FEATURES = ["op00","op1","op2","op03","ota","np"]
const ENDING_PREFIX := "loose::media/data/ED_"
static var _library: Dictionary = {}
static var _index_bytes := PackedByteArray()
static var _cache := {}
static var _visible := {}
static var _ages: Array[String] = []


static func _read(path: String, limit: int) -> PackedByteArray:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return PackedByteArray()
	var size := file.get_length()
	if size <= 0 or size > limit:
		return PackedByteArray()
	var packet := file.get_buffer(size)
	return packet if packet.size() == size and file.get_length() == size else PackedByteArray()


static func data() -> Dictionary:
	var packet := _read(Paths.root().path_join("ending-r12/library.json"), INDEX_BYTES)
	if packet.size() != INDEX_BYTES:
		return {}
	if Thread.is_main_thread() and packet == _index_bytes:
		return _library
	if Integrity.digest(packet) != INDEX_SHA:
		return {}
	var value: Variant = JSON.parse_string(packet.get_string_from_utf8())
	if not value is Dictionary:
		return {}
	Ledger.seal(value)
	if Thread.is_main_thread():
		_library = value
		_index_bytes = packet
	return value

static func film(key: String) -> Dictionary:
	return data().get("films", {}).get(key, {})

static func film_for_receipt(location: Dictionary, media: Dictionary) -> String:
	var asset: Variant = media.get("asset_key")
	if not asset is String or asset.is_empty():
		return ""
	if asset.begins_with(ENDING_PREFIX):
		return match_cue(location, media)
	var films: Dictionary = data().get("films", {})
	for key: String in FEATURES:
		if is_same(films.get(key, {}).get("key"), asset):
			return key
	return ""

static func match_cue(location: Dictionary, media: Dictionary) -> String:
	var asset: Variant = media.get("asset_key")
	var use: Variant = media.get("use_id")
	if not asset is String or not asset.begins_with(ENDING_PREFIX) or not (use is int or use is float):
		return ""
	var films: Dictionary = data().get("films", {})
	for key: String in PEOPLE:
		var row: Dictionary = films.get(key, {})
		var source := "OTR" if key == "ai" else "OTV" if key == "misaki" else "OT"
		if not row.is_empty() and is_same(location.get("source"), source) and is_same(location.get("scene"), row.trigger) \
				and row.key == asset and use == row.use:
			return key
	return ""

class CoverTexture:
	extends ImageTexture
	# The two retained thumbnails and any live cards also keep the small
	# verified JPEG. Never reuse it without comparing the current file.
	var _source_jpeg := PackedByteArray()


class PhotoFile:
	extends RefCounted
	var key: String
	var thumbnail: bool
	var path: String
	var expected: String
	var reusable: bool
	var compare_card: bool
	var packet := PackedByteArray()
	var bitmap: Image
	var ready := Semaphore.new()
	var retired := Semaphore.new()

	func cache_key() -> String:
		return key + "/cover" if thumbnail else key


class PhotoBatch:
	extends RefCounted
	var files: Array[PhotoFile] = []
	var cached := {}
	var cursor := 0
	var group := -1
	var revalidate := false

	func waiting() -> bool:
		return group >= 0 and not WorkerThreadPool.is_group_task_completed(group)

	func cancel() -> void:
		# One nonblocking stop signal per file. Even cancelled tasks publish
		# completion and the owner still joins their worker group.
		if group >= 0:
			for item in files:
				item.retired.post()

	func join() -> void:
		if group >= 0:
			WorkerThreadPool.wait_for_group_task_completion(group)
			group = -1

	func finished() -> bool:
		return cursor >= files.size()


static func photo(key: String) -> Texture2D:
	return photos([key]).get(key)


static func photos(keys: Array[String]) -> Dictionary:
	return finish_photos(prepare_photos(keys, false, false))


# Workers get only an immutable list of paths and independent decode slots.
# Every JPEG in the authenticated metadata is smaller than 1 MiB.
static func _decode_photo(index: int, files: Array[PhotoFile]) -> void:
	var item := files[index]
	_load_photo(item)
	item.ready.post()


static func _load_photo(item: PhotoFile) -> void:
	if item.retired.try_wait() or item.compare_card:
		return
	var packet := _read(item.path, 1024 * 1024)
	if packet.is_empty() or item.retired.try_wait() or Integrity.digest(packet) != item.expected:
		return
	item.packet = packet
	if item.reusable:
		return
	var bitmap := Image.new()
	if bitmap.load_jpg_from_buffer(packet) == OK and not item.retired.try_wait() and bitmap.generate_mipmaps() == OK:
		# Drop only the top level. Every retained mip is byte-identical to
		# the original chain sampled by the film cards at this scale.
		if item.thumbnail:
			bitmap.shrink_x2()
		item.bitmap = bitmap


static func prepare_photos(keys: Array[String], thumbnail := false, background := true) -> PhotoBatch:
	var batch := PhotoBatch.new()
	if keys.is_empty():
		return batch
	var hashes: Dictionary = data().get("photos", {})
	var seen := {}
	for key in keys:
		var stem: String = PHOTOS.get(key, "")
		if not hashes.has(stem) or seen.has(key):
			continue
		seen[key] = true
		var item := PhotoFile.new()
		item.key = key
		item.thumbnail = thumbnail
		item.path = Paths.root().path_join("ending-r12/" + stem + ".jpg")
		item.expected = hashes[stem]
		var id := item.cache_key()
		var texture: Texture2D = _visible[id].get_ref() if _visible.has(id) else null
		if texture != null:
			batch.cached[key] = texture
			item.reusable = true
			# Only the background API re-reads files at publication time.
			item.compare_card = background and texture is CoverTexture
		batch.files.append(item)
	var count := batch.files.size()
	var workers := mini(count, mini(4, OS.get_processor_count()))
	if batch.cached.size() < count and (workers > 1 or (workers == 1 and background)) and Thread.is_main_thread() \
			and not OS.has_environment("WINGLESS_CAPTURE_MANAGED"):
		batch.group = WorkerThreadPool.add_group_task(_decode_photo.bind(batch.files), count, workers, true, "Film covers")
	batch.revalidate = background
	if batch.group < 0:
		for i in count:
			_decode_photo(i, batch.files)
	return batch


static func finish_photos(batch: PhotoBatch, budget_usec := 0) -> Dictionary:
	if budget_usec <= 0:
		batch.join()
	var result := {}
	var start := Time.get_ticks_usec()
	var first := batch.cursor
	var valid := true
	while not batch.finished():
		var item := batch.files[batch.cursor]
		# Each worker releases only its own slot. Keep presentation and
		# cache eviction in page order without waiting for the whole page.
		if batch.group >= 0 and not item.ready.try_wait():
			break
		if batch.revalidate and first == batch.cursor:
			valid = not data().is_empty()
		batch.cursor += 1
		if not valid:
			continue
		var texture: Texture2D = batch.cached.get(item.key)
		var verified: PackedByteArray = texture._source_jpeg if item.compare_card and texture is CoverTexture else item.packet
		if verified.is_empty():
			continue
		# A different directory or replacement may now own the path.
		if batch.revalidate and (item.path != Paths.root().path_join("ending-r12/" + PHOTOS[item.key] + ".jpg") \
				or _read(item.path, 1024 * 1024) != verified):
			continue
		var id := item.cache_key()
		if texture == null and item.bitmap != null:
			if item.thumbnail:
				var cover := CoverTexture.new()
				cover.set_image(item.bitmap)
				cover._source_jpeg = verified
				item.packet = PackedByteArray()
				texture = cover
			else:
				texture = ImageTexture.create_from_image(item.bitmap)
			item.bitmap = null
			_visible[id] = weakref(texture)
		if texture != null:
			result[item.key] = texture
			# The page keeps its own references. Retain only the last two.
			_ages.erase(id)
			_ages.append(id)
			_cache[id] = texture
			while _ages.size() > 2:
				_cache.erase(_ages.pop_front())
		if budget_usec > 0 and Time.get_ticks_usec() - start >= budget_usec:
			break
	if batch.finished():
		batch.join()
	return result


static func marked(profile: Dictionary, bank: String, key: String) -> bool:
	var flags: Variant = profile.get(bank)
	return flags is Dictionary and flags.get(key) is bool and flags.get(key)

static func mark(profile: Dictionary, bank: String, key: String) -> bool:
	if key.is_empty() or marked(profile,bank,key):
		return false
	if not profile.get(bank) is Dictionary:
		profile[bank]={}
	profile[bank][key]=true
	return true

static func cleared(key: String, profile: Dictionary, mode: String) -> bool:
	if key not in PEOPLE:
		return false
	if mode == "cleared":
		return true
	if key=="ai":
		return marked(profile, BRANCH, key)
	return Progress.has_return(key,profile)

static func unlocked(profile: Dictionary, mode: String) -> Array[String]:
	var result: Array[String] = []
	for key: String in PEOPLE:
		if cleared(key,profile,mode):
			result.append(key)
	return result

static func feature_allowed(key: String, profile: Dictionary, mode: String) -> bool:
	if key in PEOPLE:
		return cleared(key,profile,mode)
	if key not in FEATURES:
		return false
	if mode == "cleared" or marked(profile,SEEN,key):
		return true
	match key:
		"op1": return _word_set(profile.get("ot_flags"), "0")
		"op2": return _word_set(profile.get("ot_flags"), "0:1")
		"ota": return _word_set(profile.get("side_ota"), "movie_v25")
		"np": return is_same(profile.get("np_asuka_clear"), true)
	return false

static func _word_set(bank: Variant, key: String) -> bool:
	var value: Variant = bank.get(key) if bank is Dictionary else null
	# Slot progress accepts both integer words and their JSON equivalents.
	return (value is int or value is float) and value == 1

static func mark_once(profile: Dictionary, mode: String, key: String, verified_ai: bool) -> bool:
	if mode!="personal" or key not in PEOPLE:
		return false
	if key=="ai":
		if not verified_ai:return false
	elif not Progress.has_return(key,profile):
		return false
	return mark(profile,BRANCH,key)
