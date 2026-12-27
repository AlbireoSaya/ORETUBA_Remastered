extends RefCounted
const FastArchive := preload("res://fast/archive.gd")
const FastIntegrity := preload("res://fast/integrity.gd")
const NativeSHA = preload("res://formal/presentation_native_sha256.gd")
## The first DIRECTORY_BYTES contain the authenticated Variant directory.
## The rest of the file contains independently hashed, ZSTD-packed scenes.
const FILE := "ot-visual-scene-catalog-r01.bin"
const FORMAT := "wingless-ot-visual-scene-catalog/1"
const SHA256 := "193ec4077edf082d77a9b3170a68ba61354e3aa0a9c294d30866aa0889b1a62c"
const BYTE_COUNT := 3567380
const DIRECTORY_SHA256 := "8c9124821555fa671963d03f1dead089bd6185886be864a475a051c63446b72a"
const DIRECTORY_BYTES := 125588
# SHA-256 of newline-joined remap and compressed script digests, in VALIDATORS order.
const EXPORTED_VALIDATORS_SHA256 := "6c874e2eb0242f8ac509503b3f593c87fd4072f96e0342a1f056abf83a00e36c"
const NATIVE_SOURCE_SHA256 := "68e0d1b97b3446bf6c533e5dbedfde0c4e68466ee3dbb88b94acaaddc2631b64"
const NATIVE_EXPORTED_SHA256 := "0eedd6aa31c51bbde00eac2946e8e6e38ce09e7be007ed4b401b1fd482c50ab1"
const NATIVE_EXPORTED_REMAP_SHA256 := "2422c0bce079056679c9afa0adc737e250386225688cf05b1d19099370454325"

const VALIDATORS := [
	"ot_approx_fixed_scene_index.gd", "ot_approx_program.gd",
	"ot_dynamic_background_selector.gd", "ot_named_camera_preview.gd",
	"ot_picture_calls.gd", "ot_portrait_effects.gd", "ot_stage_capabilities.gd",
	"ot_stage_entry.gd", "ot_ui_entry_pin.gd", "ot_zz04_picture.gd",
]

# The same R01 directory and all 383 independently verified scene payloads
# were reproduced by a full configure(use_catalog=false) on this raw script
# closure. Keep checking its dependencies on every supported platform.
const A1_RAW_SHA256 := "c5f5eaa277cf118ea4d5699c552d217e6e2a4a3820c630b1f77b71388806383d"
const A1_EXTRA := ["ot_opening_background_decode.gd", "presentation_native_sha256.gd",
	"res://fast/actions.gd",
	"res://fast/archive.gd",
	"res://fast/art.gd",
	"res://fast/data.gd",
	"res://fast/filters.gd",
	"res://fast/integrity.gd",
	"res://fast/pins.gd",
	"res://fast/pressure.gd",
	"res://fast/scale.gd",
	"res://fast/sound.gd",
	"res://fast/sound_identity.gd",
]

var _path: String
var _scenes: Dictionary
var inputs: Dictionary


static func validator_hashes() -> Dictionary:
	var hashes := {}
	for leaf: String in VALIDATORS:
		var digest := FastArchive.get_sha256("res://formal/".path_join(leaf))
		if digest.is_empty():
			return {}
		hashes[leaf] = digest
	return hashes


static func engine_hash() -> String:
	return Engine.get_version_info().get("hash", "")


static func sha256(bytes: PackedByteArray) -> String:
	if bytes.size()>=512:return FastIntegrity.digest(bytes)
	var hash := HashingContext.new()
	if hash.start(HashingContext.HASH_SHA256) != OK or hash.update(bytes) != OK:
		return ""
	return hash.finish().hex_encode()


static func validators_match(expected: Dictionary) -> bool:
	var source := validator_hashes()
	if not source.is_empty():
		if source == expected:
			return true
		# The directory pins the engine build. Authenticate the complete raw
		# script set below, including in a source checkout or a portable PCK.
		# Exact validator set from the pinned R01 input catalog.
		var original := {"ot_approx_fixed_scene_index.gd":"7bcfc614e3a31045a14a9a31860a7abf02e47f79f360d824d00bae2ef7f6d3f0","ot_approx_program.gd":"56b5cb36ef1219a50c497d5d8200fe43ed311697a06eb27b597d4c9cf86da3a8","ot_dynamic_background_selector.gd":"d5d16fe770846dc8bd5f8f06381b7cacbea7065f4ba2509c8facb7726ddacf81","ot_named_camera_preview.gd":"23cb1213a02dc9cb52bbf85fa7a6669b68f7550d9e2d80662309a4bbab552305","ot_picture_calls.gd":"fa55ce50f3cc92354667dabc76207b4e3b5d815129867acf54d31dd8c494c499","ot_portrait_effects.gd":"0b4ecdb4b74e433fa638ce51d6a1633928fb5bd09a893ca611cc8287aa08584f","ot_stage_capabilities.gd":"0865e1e3e131e8d4b17652b9e26b998b77fb4aeff7ab4d2033be241da2dc88b8","ot_stage_entry.gd":"077a867283e6d09bd9e9e21448029750fd564972310994ec22896f291b0650dd","ot_ui_entry_pin.gd":"04a43d11afd31184ae7e91e8386e619aad40dda946b15d9fb932e974ccec7c7f","ot_zz04_picture.gd":"bbaac7226a363b46bc3c6a1879dc863b6590cf9b626847763bf2d06e34ca465c"}
		if expected != original:
			return false
		var chain := PackedStringArray()
		for leaf: String in VALIDATORS + A1_EXTRA:
			var path := leaf if leaf.begins_with("res://") else "res://formal/".path_join(leaf)
			if FastArchive.file_exists(path + ".remap") or FastArchive.file_exists(path + "c"):
				return false
			var script := ResourceLoader.load(path, "GDScript") as GDScript
			var digest: String = source.get(leaf, "") if source.has(leaf) else FastArchive.get_sha256(path)
			if script == null or digest.is_empty() or script.source_code.sha256_text() != digest:
				return false
			chain.append(digest)
		return "\n".join(chain).sha256_text() == A1_RAW_SHA256
	var compiled := PackedStringArray()
	for leaf: String in VALIDATORS:
		var path := "res://formal/".path_join(leaf)
		if FastArchive.file_exists(path):
			return false
		var remap := FastArchive.get_sha256(path + ".remap")
		var tokens := FastArchive.get_sha256(path + "c")
		if remap.is_empty() or tokens.is_empty():
			return false
		compiled.append(remap)
		compiled.append(tokens)
	return sha256("\n".join(compiled).to_utf8_buffer()) == EXPORTED_VALIDATORS_SHA256


static func inputs_match(paths: Dictionary) -> bool:
	var native := {}
	if _native_code_matches():
		native = NativeSHA.files(PackedStringArray(paths.keys()))
	for path: String in paths:
		var digest: String = native.get(path, "")
		if digest.is_empty():
			digest = FastArchive.get_sha256(path)
		if digest != paths[path]:
			return false
	return true


static func _native_code_matches() -> bool:
	var path := "res://formal/presentation_native_sha256.gd"
	if FastArchive.file_exists("res://project.binary"):
		return not FastArchive.file_exists(path) and FastArchive.get_sha256(path + ".remap") == NATIVE_EXPORTED_REMAP_SHA256 and FastArchive.get_sha256(path + "c") == NATIVE_EXPORTED_SHA256
	var script := ResourceLoader.load(path, "GDScript") as GDScript
	var digest := FastArchive.get_sha256(path)
	return script != null and digest == NATIVE_SOURCE_SHA256 and script.source_code.sha256_text() == digest


static func open_catalog(root: String) -> RefCounted:
	var path := root.path_join(FILE)
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null or file.get_length() != BYTE_COUNT:
		return null
	var wire := file.get_buffer(DIRECTORY_BYTES)
	if wire.size() != DIRECTORY_BYTES or sha256(wire) != DIRECTORY_SHA256:
		return null
	var directory: Variant = bytes_to_var(wire)
	if not directory is Dictionary or directory.get("schema") != FORMAT \
			or directory.get("engine") != engine_hash() or not validators_match(directory.get("validators")):
		return null
	var paths := {}
	for relative: String in directory.inputs:
		paths[root.path_join(relative)] = directory.inputs[relative]
	if not inputs_match(paths):
		return null
	paths.make_read_only()
	directory.scenes.make_read_only()
	var catalog := new()
	catalog._path = path
	catalog._scenes = directory.scenes
	catalog.inputs = paths
	return catalog


func has_scene(scene: String) -> bool:
	return _scenes.has(scene)


# Each read owns its file handle, including when another preview borrows this catalog.
func read_scene(scene: String) -> Variant:
	var part: Dictionary = _scenes[scene]
	var file := FileAccess.open(_path, FileAccess.READ)
	if file == null or file.get_length() != BYTE_COUNT:
		return null
	file.seek(DIRECTORY_BYTES + part.offset)
	var wire := file.get_buffer(part.length)
	if wire.size() != part.length or sha256(wire) != part.sha256:
		return null
	var decoded := wire.decompress(part.decoded_size, FileAccess.COMPRESSION_ZSTD)
	if decoded.size() != part.decoded_size:
		return null
	var actions: Variant = bytes_to_var(decoded)
	return actions if actions is Dictionary else null
