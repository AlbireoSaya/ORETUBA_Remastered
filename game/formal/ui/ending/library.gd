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

class PhotoBatch:
	extends RefCounted
	var packets: Array[PackedByteArray] = []
	var images: Array[Image] = []

	func decode(index: int) -> void:
		var bitmap := Image.new()
		if bitmap.load_jpg_from_buffer(packets[index]) == OK and bitmap.generate_mipmaps() == OK:
			images[index] = bitmap

	func run() -> void:
		images.resize(packets.size())
		var workers := mini(packets.size(), mini(4, OS.get_processor_count()))
		var group := -1
		if workers > 1 and Thread.is_main_thread() and not OS.has_environment("WINGLESS_CAPTURE_MANAGED"):
			group = WorkerThreadPool.add_group_task(decode, packets.size(), workers, true, "Film covers")
		if group >= 0:
			WorkerThreadPool.wait_for_group_task_completion(group)
		else:
			for i in packets.size():
				decode(i)


static func photo(key: String) -> Texture2D:
	return photos([key]).get(key)


static func photos(keys: Array[String]) -> Dictionary:
	var result := {}
	if keys.is_empty():
		return result
	var hashes: Dictionary = data().get("photos", {})
	var batch := PhotoBatch.new()
	var pending: Array[String] = []
	for key in keys:
		var stem: String = PHOTOS.get(key, "")
		if not hashes.has(stem) or result.has(key) or key in pending:
			continue
		# Every JPEG in the pinned index is under 1 MiB. Authenticate the
		# exact packet we decode, including when reusing an existing texture.
		var packet := _read(Paths.root().path_join("ending-r12/" + stem + ".jpg"), 1024 * 1024)
		if packet.is_empty() or Integrity.digest(packet) != hashes[stem]:
			continue
		var texture: Texture2D = _visible[key].get_ref() if _visible.has(key) else null
		if texture != null:
			result[key] = texture
		else:
			pending.append(key)
			batch.packets.append(packet)
	batch.run()
	for i in pending.size():
		if batch.images[i] != null:
			var texture := ImageTexture.create_from_image(batch.images[i])
			batch.images[i] = null
			_visible[pending[i]] = weakref(texture)
			result[pending[i]] = texture
	# Resolve the whole page before evicting either of the two retained
	# entries. Any other textures are owned only by the visible controls.
	for key in keys:
		if result.has(key):
			_ages.erase(key)
			_ages.append(key)
			_cache[key] = result[key]
			while _ages.size() > 2:
				_cache.erase(_ages.pop_front())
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
