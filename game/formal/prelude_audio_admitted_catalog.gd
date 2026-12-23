extends RefCounted
static var _score:Dictionary={}
const FastLedger=preload("res://fast/ledger.gd")
static var _accepted:Dictionary={}
## Optional frozen result of the complete 836d Prelude source and authority admission.
const FILE := "prelude-audio-admitted-r01.txt"
const FORMAT := "prelude-audio-admitted-tables/1"
const BASELINE := "836d2bba62624994c214d4335fd1c598abd278a8"
const ENGINE_HASH := "ed1daf0bf001b61586d9930840f2f1394092c079"
const PROGRAM_SHA := "f86df93cf46d49f80eb9cf06f74d2fc8aeea78faf924e973f9679d7d17eb69b2"
const ROLES_SHA := "137b7bdec87bcc707236b8187f78ec650f126f3412015cd89f08c610e35c11af"
const BINDING_SHA := "f5beb394643cb0ddcd2b5ad7f93e9c5055110818ff1b7f9784e4df963573801a"
const PROGRAM_BYTES := 7488371
const ROLES_BYTES := 4161
const BINDING_BYTES := 5634358
const VALIDATORS := {
	"prelude_audio_runtime.gd": "9a14c8d7525039d9c23e81dc8bd234b3d4b50fc9a9f1feda936019b4c9efcd58",
	"prelude_formal_audio_bindings.gd": "46440210d4b8281f9c7c8a84a1d69f71bcfcbc5b5729ddd11812cd3708ae8803",
	"prelude_audio_catalog.gd": "ecdb6f72b75c2756261ac1362287915d227e9e648009ddf0cdc88d6b46d4d596",
	"prelude_g134_body.gd": "ffd7ad9c06f41dde6680c0c494e4683726c6258da773ee60254723f337589f04",
}
const CATALOG_SHA := "4d2710b8e30478cff23a8d4afc759a5a189df8694818399f658a1f4f6bf0b2f9"
const CATALOG_BYTES := 1675772
const DECODED_BYTES := 16491708
const MAX_DECODED_BYTES := 24 * 1024 * 1024
const BAKER_GD_SHA := "9b9ad8a96118e70f5f20bd5a3ec1aba184ba7a8ca2d47a82d569b77da1a97696"
const BAKER_PY_SHA := "13b46ca9bc5e8c4e9dcc7c749a7d9e1017348d64f0735d8a93db73f4772ea86c"
const ALLOWLIST_SHA := "6677772c2969241dacb52540db052eb6e070eb598b4d851a6643f4ec09330a3c"
const ALLOWLIST_COUNT := 4608


static func load_current(program: String, roles: String, binding: String, seek:=false) -> Dictionary:
	var path := program.get_base_dir().path_join(FILE)
	if (not FileAccess.file_exists(path) or Engine.get_version_info().get("hash", "") != ENGINE_HASH
			or DECODED_BYTES < 1 or DECODED_BYTES > MAX_DECODED_BYTES):
		return {}
	if roles.is_empty():
		roles = program.get_base_dir().path_join("voice-roles.json")
	if (not _has_pin(program, PROGRAM_BYTES, PROGRAM_SHA) or not _has_pin(roles, ROLES_BYTES, ROLES_SHA)
			or not _has_pin(binding, BINDING_BYTES, BINDING_SHA)):
		return {}
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null or file.get_length() != CATALOG_BYTES:
		return {}
	var text := file.get_buffer(CATALOG_BYTES)
	file.close()
	if text.size() != CATALOG_BYTES or FastLedger.Data.sha(text) != CATALOG_SHA:
		return {}
	# Recheck all four immutable input pins first, including the catalog
	# itself. Runtime playback cursors and approvals are instance local.
	if seek and Thread.is_main_thread() and not _score.is_empty():
		return _score
	if Thread.is_main_thread() and not _accepted.is_empty():
		return _accepted
	var packed := Marshalls.base64_to_raw(text.get_string_from_ascii())
	var raw := packed.decompress(DECODED_BYTES, FileAccess.COMPRESSION_ZSTD)
	if raw.size() != DECODED_BYTES:
		return {}
	if seek:
		var reader:=preload("res://fast/score.gd").open(raw,proof(BAKER_GD_SHA, BAKER_PY_SHA, ALLOWLIST_SHA, ALLOWLIST_COUNT))
		if not reader.is_empty():
			if Thread.is_main_thread():_score=reader
			return reader
	var decoded: Variant = bytes_to_var(raw)
	if not decoded is Dictionary or decoded.get("proof") != proof(BAKER_GD_SHA, BAKER_PY_SHA, ALLOWLIST_SHA, ALLOWLIST_COUNT):
		return {}
	var tables: Variant = decoded.get("tables")
	if (not tables is Dictionary or not tables.get("rows") is Dictionary or tables.rows.size() != 6024
			or not tables.get("scene_shas") is Dictionary or tables.scene_shas.size() != 63
			or not tables.get("roles") is Dictionary or tables.roles.size() != 58
			or not tables.get("bindings") is Dictionary or tables.bindings.size() != 4607):
		return {}
	if Thread.is_main_thread():
		FastLedger.seal(tables)
		_accepted=tables
	return tables


static func proof(baker_gd: String, baker_py: String, allowlist_sha: String, allowlist_count: int) -> Dictionary:
	return {"format": FORMAT, "engine": ENGINE_HASH, "baseline": BASELINE,
		"validators": VALIDATORS, "baker": [baker_gd, baker_py],
		"program": [PROGRAM_BYTES, PROGRAM_SHA], "roles": [ROLES_BYTES, ROLES_SHA],
		"binding": [BINDING_BYTES, BINDING_SHA], "source_media": [allowlist_count, allowlist_sha]}


static func _has_pin(path: String, length: int, digest: String) -> bool:
	return FileAccess.get_size(path) == length and FastLedger.Data.Integrity.file(path) == digest


static func _sha(data: PackedByteArray) -> String:
	var hash := HashingContext.new()
	if hash.start(HashingContext.HASH_SHA256) != OK or hash.update(data) != OK:
		return ""
	return hash.finish().hex_encode()
