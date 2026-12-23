extends RefCounted
const FastSound := preload("res://fast/sound.gd")
## Original voice lines already shipped in the formal media directory.

const RECORDS := {
	"asuka": {
		"source": "OT", "scene": "s01_14l.sob", "seq": 56, "step": "line-140", "use_id": 16612,
		"speaker": "明日香", "voice_id": "ASU2270", "text": "ありがとう",
		"sha256": "e90387e22acb7fafdf125624bd8a81e0d8af895fd4e06bfcf4f421a9a8e9c25d", "bytes": 27087,
	},
	"kyo": {
		"source": "OT", "scene": "s01_17a.sob", "seq": 9, "step": "line-34", "use_id": 17134,
		"speaker": "京", "voice_id": "MIY2347", "text": "ありがとう",
		"sha256": "ac73405d027f212c0a39d6ead96ebb7aad6eb4311640583a6f05f30bafa68e91", "bytes": 11045,
	},
	"hiyoko": {
		"source": "OTA", "scene": "12_1d", "seq": 112, "step": "line-112", "use_id": 64095,
		"speaker": "日和子", "voice_id": "HIY1088", "text": "ありがとう……",
		"sha256": "bbae0b906817d4f7e92ee111828baba29181ebcf42be9e3fd902d0dd16a27ce6", "bytes": 20122,
	},
	"naru": {
		"source": "OTA", "scene": "23_1a", "seq": 160, "step": "line-160", "use_id": 76076,
		"speaker": "鳴", "voice_id": "NAR1532", "text": "ありがとー",
		"sha256": "77eef56e182835fbcdaa5ae1c4203333ba6e2332462ef2cb119131b10400190d", "bytes": 17735,
	},
	"ai": {
		"source": "OT", "scene": "s04_13b.sob", "seq": 31, "step": "line-106", "use_id": 53471,
		"speaker": "亜衣", "voice_id": "AI_1715", "text": "みんな応援ありがとー！",
		"sha256": "bf2c4eabc409af380a59886648fad257d73c0e6e0f889d29d416cab611b6dbc1", "bytes": 25156,
	},
	"kobato": {
		"source": "OT", "scene": "s01_10a.sob", "seq": 52, "step": "line-172", "use_id": 12031,
		"speaker": "小鳩", "voice_id": "KOB1182", "text": "うん、ありがとう",
		"sha256": "095ef1eb67db761cf0a7a96e249afa338a1ecb60851830a21f727d632c89fcb1", "bytes": 21136,
	},
	"misaki": {
		"source": "OTA", "scene": "21_3a", "seq": 133, "step": "line-133", "use_id": 74225,
		"speaker": "美咲", "voice_id": "MIS1280", "text": "ありがとうございます……",
		"sha256": "a0a2d669d1a59b599264db7db1f2a7e2ea52329c8d51dee77dac719691a3bec2", "bytes": 28478,
	},
}


static func metadata(hero_id: String) -> Dictionary:
	var record: Dictionary = RECORDS.get(hero_id, {})
	if record.is_empty():
		return {}
	var sha: String = record["sha256"]
	var relative_path := "media/%s/%s.ogg" % [sha.left(2), sha]
	return record.merged({"resource": "res://" + relative_path}, true)


static func stream(hero_id: String, formal_data_root: String = "") -> AudioStream:
	var record := metadata(hero_id)
	if record.is_empty():
		return null
	var root := formal_data_root
	if root.is_empty():
		root = OS.get_executable_path().get_base_dir().path_join("formal_data")
	var resource: String = record["resource"]
	var path:=root.path_join(resource.trim_prefix("res://"))
	var packet:=FastSound.packet(path)
	if not packet.is_empty():
		if packet.size()!=int(record["bytes"]) or path.get_file().get_basename()!=record["sha256"]:return null
		return AudioStreamOggVorbis.load_from_buffer(packet)
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null or file.get_length() != record["bytes"]:
		return null
	var bytes := file.get_buffer(record["bytes"])
	var hash := HashingContext.new()
	hash.start(HashingContext.HASH_SHA256)
	hash.update(bytes)
	if hash.finish().hex_encode() != record["sha256"]:
		return null
	return AudioStreamOggVorbis.load_from_buffer(bytes)
