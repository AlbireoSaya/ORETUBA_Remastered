extends RefCounted
## Only the native good-end return gate and the verified OTR coda can qualify an ending.
const Paths = preload("res://formal/data_paths.gd")
const Progress = preload("res://formal/flow_product_progress.gd")
const INDEX_SHA = "36e8c2e55bc37ac0686b848d28fc28f40a0024becc4b332ebaf89973cf1977e5"
const BRANCH = "h12_confirmed_endings"
const SEEN = "h12_seen_films"
const HEARD = "h12_heard_music"
const PEOPLE = ["asuka", "kyo", "hiyoko", "naru", "ai", "kobato", "misaki"]
const NAMES = {"asuka":"渡来明日香", "kyo":"山科京", "hiyoko":"玉泉日和子", "naru":"凤鸣",
	"ai":"香田亚衣", "kobato":"羽田小鸠", "misaki":"林田美咲"}
const PHOTOS = {"asuka":"asu21b","kyo":"miy14","hiyoko":"hiy26","naru":"nar26a","ai":"ai_39",
	"kobato":"kob28a","misaki":"mis79","normal":"bg75","bad":"bg22c","after":"bg19b","all":"bg72b"}
const FEATURES = ["op00","op1","op2","op03","ota","np"]
static var _library: Dictionary = {}
static var _cache := {}
static var _ages: Array[String] = []

static func data() -> Dictionary:
	if not _library.is_empty():
		return _library
	var path := Paths.root().path_join("ending-r12/library.json")
	if not FileAccess.file_exists(path) or FileAccess.get_sha256(path) != INDEX_SHA:
		return {}
	var value: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if value is Dictionary:
		_library = value
	return _library

static func film(key: String) -> Dictionary:
	return data().get("films", {}).get(key, {})

static func match_cue(location: Dictionary, media: Dictionary) -> String:
	var asset := str(media.get("asset_key",""))
	if not asset.begins_with("loose::media/data/ED_"):
		return ""
	for key: String in PEOPLE:
		var row := film(key)
		var source := "OTR" if key == "ai" else "OTV" if key == "misaki" else "OT"
		if not row.is_empty() and location.get("source")==source and location.get("scene")==row.trigger \
				and row.key==asset and media.get("use_id")==row.use:
			return key
	return ""

static func photo(key: String) -> Texture2D:
	if _cache.has(key):
		_ages.erase(key)
		_ages.append(key)
		return _cache[key]
	var stem: String = PHOTOS.get(key,"")
	var path := Paths.root().path_join("ending-r12/"+stem+".jpg")
	if stem.is_empty() or not FileAccess.file_exists(path) or FileAccess.get_sha256(path)!=data().get("photos",{}).get(stem):
		return null
	var bitmap := Image.load_from_file(path)
	if bitmap==null or bitmap.is_empty():
		return null
	while _ages.size()>=2:
		_cache.erase(_ages.pop_front())
	bitmap.generate_mipmaps()
	_cache[key] = ImageTexture.create_from_image(bitmap)
	_ages.append(key)
	return _cache[key]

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
	if mode == "cleared" or marked(profile,SEEN,key):
		return true
	var bank: Variant = profile.get("ot_flags",{})
	match key:
		"op1": return bank is Dictionary and bank.get("0")==1
		"op2": return bank is Dictionary and bank.get("0:1")==1
		"ota": return profile.get("side_ota",{}) is Dictionary and profile.get("side_ota",{}).get("movie_v25")==1
		"np": return profile.get("np_asuka_clear")==true
	return false

static func mark_once(profile: Dictionary, mode: String, key: String, verified_ai: bool, before: Array) -> Dictionary:
	if mode!="personal" or key not in PEOPLE:
		return {"write":false,"grand":false}
	if key=="ai":
		if not verified_ai: return {"write":false,"grand":false}
	elif not Progress.has_return(key,profile):
		return {"write":false,"grand":false}
	var write := mark(profile,BRANCH,key)
	var grand := not before.has(key) and before.size()==6 and unlocked(profile,mode).size()==7 \
			and not marked(profile,BRANCH,"all")
	if grand:
		mark(profile,BRANCH,"all")
	return {"write":write or grand,"grand":grand}
