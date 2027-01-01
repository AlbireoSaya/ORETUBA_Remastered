extends RefCounted
const FastArchive := preload("res://fast/archive.gd")
const NativeSHA = preload("res://formal/presentation_native_sha256.gd")
## Identity of the successful full audio and stage configure on A1 Windows (see perf/qualify.gd).
## Every accessed data file was present. The original validators read only
## those absolute formal-data paths on these inputs. A missing optional table
## can change the branch, so it also sends the caller through full configure.
## The witness grants no stage, scene, or media owner. Full configure still
## runs before admitting anything outside the opening.
##
## The script inventory includes the validators and their preload closure.
## A changed validator or new input must re-run the original successful
## configure on the release data, inventory the opened files, then refresh
## both source and exported identities. Do not extend the deferred validator
## group without updating this inventory.

const ENGINE_HASH := "ed1daf0bf001b61586d9930840f2f1394092c079"
const DATA_ROOT_ARGUMENT := "--formal-data-root="
const DATA_DIRECTORY := "formal_data"
# Each identity is SHA-256 of newline-joined entries, without a final newline.
# Data entries use the sha256sum format with a root-relative path.
# Requalified after the OTR 20a resume and profile merge changes. The seven
# configure paths read the same 199 inputs and produce the original data.
const SOURCE_VALIDATORS_SHA256 := "228ef68f96a067e7e986ea41d6a5b8ea2c846fd9ca96d20c86f8a006e589935e"
const EDITOR_VALIDATORS_SHA256 := "d088314814520932608a11c2b67c7f03970588419b34ff27e71b821f4ac15612"
const EXPORTED_VALIDATORS_SHA256 := "0ad7a84d7eeaffc787255462b44ea9056cd905165391cff67138f2c25669739f"
const TABLES_SHA256 := "373974d6595a4aa78ec78ed07f10c8d264813f2853152bdd47890eb1c01f995d"
const SCENES_AND_DONORS_SHA256 := "b08f8947c91c44022daefeb6fb1481d56d8f4f4ed6e090f90fc64349cf494895"
const VALIDATORS := [
	"res://fast/archive.gd",
	"res://fast/art.gd",
	"res://fast/data.gd",
	"res://fast/extra.gd",
	"res://fast/integrity.gd",
	"res://fast/ledger.gd",
	"res://fast/literals.gd",
	"res://fast/pins.gd",
	"res://fast/pressure.gd",
	"res://fast/rule_checks.gd",
	"res://fast/scale.gd",
	"res://fast/seal.gd",
	"res://fast/sound.gd",
	"res://fast/sound_identity.gd",
	"res://fast/treatments.gd",
	"res://system/visual_options.gd",
	"res://formal/presentation_native_sha256.gd",
	"res://formal/ot_cg_write_capabilities.gd",
	"res://formal/ot_opening_background_decode.gd",
	"res://formal/ot_picture_calls.gd",
	"res://formal/ot_stage_capabilities.gd",
	"res://formal/ot_stage_carry.gd",
	"res://formal/ot_stage_cg_span.gd",
	"res://formal/ot_stage_entry.gd",
	"res://formal/ot_stage_span.gd",
	"res://formal/otr_audio_bridge.gd",
	"res://formal/otr_audio_reference_context.gd",
	"res://formal/otr_audio_runtime.gd",
	"res://formal/otr_audio_source_program.gd",
	"res://formal/otr_effect_clock.gd",
	"res://formal/otr_effect_preview.gd",
	"res://formal/otr_effect_recipe.gd",
	"res://formal/otr_native_motion.gd",
	"res://formal/otr_portrait_model.gd",
	"res://formal/otr_stage_pages.gd",
	"res://formal/otr_stage_renderer.gd",
	"res://formal/otr_stage_span.gd",
	"res://formal/otr_visual_dispatcher.gd",
	"res://formal/otr_window_model.gd",
	"res://formal/otr_window_projection.gd",
	"res://formal/otr_aya_camera_jobs.gd",
	"res://formal/otr_aya_camera_family.gd",
	"res://formal/otr_aya_snow_retail.gd",
	"res://formal/otr_aya_snow_retail_data.gd",
	"res://formal/otr_aya_motion_family.gd",
	"res://formal/pc_native_portrait_texture.gd",
	"res://formal/ota_ban_native_policy.gd",
	"res://formal/otr_route_stock_audio.gd",
	"res://formal/otr_audio_reference_projection.gd",
]
const VALIDATOR_RESOURCES := [
	"res://fast/art.idx",
	"res://fast/voices.idx",
	"res://fast/waves.idx",
	"res://fast/documents.idx",
	"res://fast/archive.idx",
	"res://formal/otr_effect_approx.gdshader",
]
const TABLES := [
	"presentation-ot-cg-writes-v1.json",
	"presentation-ot-stage-capabilities-v1.json",
	"presentation-ot-stage-carry-v1.json",
	"presentation-ot-stage-cg-spans-v1.json",
	"presentation-ot-stage-entry-v1.json",
	"presentation-ot-stage-spans-v1.json",
	"presentation-otr-audio-source-program-v1.json",
	"presentation-otr-stage-spans-v1.json",
	"执行稿/r07/manifest.json",
]
const SCENES := [
	"04201851adbb9fd2163a", "067e4b99c1a705f0fe67", "0822acf878ef0b5c19b6", "0ad5d6f926fcc4faa3bf",
	"0e2ba7fa991d2c31ce12", "0e2cae3c12a4b5021c2a", "0f0b0c5fed70fce666be", "11bc7442e661dfec688d",
	"12b59040cb2fcf1d10ea", "1469138f0d1f0a819cbb", "1a6b4f54b1adb4f1400a", "1a7aa684d59c83e6decd",
	"1cc50a4d74430ccc7544", "1e117867bc7382e45cc1", "1ec6f0c251e6942737fe", "1ed78c2dee95750a3cce",
	"1ef2352b1ffba85d2688", "279d89b7a78103817714", "2be4dfbeaa24397aae18", "2cf85f0e2c8c4158f278",
	"2f14cf945482ed376d13", "30cf2ce40cc4844b4ffb", "319448cb8169a7890245", "32ca58da39d17485f038",
	"33016ce7716a6537977d", "33a9cae3040ebe028e9f", "3552a3689289824731fd", "35d16cb402225242fa68",
	"37f658a565fbca176cb9", "38bb7a0d90313dcd490c", "3b010615c05d174a313d", "3c7c7033147acf086b04",
	"3d5b7fa8a12317fcb3fb", "3d8e86c96c663e800537", "3fa1be94eecaa285647d", "419a938a1f10d21f3637",
	"42c836e740cbb825f064", "440ce32b0eceea2be2b1", "44efe236826920f6edaf", "4522d0a6bd8067d9055a",
	"459f0989bc33e6cd3ddd", "47f6091c00d94aecada6", "487a4ba1bd19de317acd", "48829ce4139d2144758b",
	"4893e04b4b31090de9a6", "48cbc2756a5efb0ab0b6", "4a28f80aad9a0efa28ed", "4a499e2df92a11417ff1",
	"4ad98a3e713c8b1e46d8", "4bb2a99995b27c6cf286", "4e03d21895b381d8cd28", "507b4ab62ee8ab34a11e",
	"52f94cd336bc61caf968", "5373b4d8a0fd331ad7bd", "54ad20617ff0a9f01d5e", "55117108b2cfbabd322c",
	"551f5ee303ca245967fe", "55ccc9ae6f80656af255", "56161d5b9260fd299208", "573253fbd9794306f4e6",
	"57830aaa4d0dc8737ff4", "594640ef8c05c90aff97", "59b5b8c259e4f9e812da", "5a3982448fd605682457",
	"5bd9b3d0b29de889916e", "5ce336b7963a46b1b3e9", "63a254e76d3373129cae", "668fc1798d4417c8b522",
	"67b3349de06a4a029fb5", "681ddc28453bf1e637e2", "6a6105a94e4ee689f5df", "6e804961f43104a01b16",
	"6ed803065c71137a88d8", "72fba2bbfccd0a867fde", "752625c6591f3e75f20f", "76c7d8436a346a5ae301",
	"770e4ad83563bcd29a8b", "79cc43118521b0b15b74", "7b399d4817174fd4ff57", "7b4aeec7c9e8807531aa",
	"7fabc5a70b1b25fcee27", "8091d2368184ddc69347", "80a9e7c974fdb8f8cf2c", "80e66e03f3b1757e36b6",
	"8250a0431d00e45f5bf9", "82f42885c437ca2eefe1", "86a6b99b0fd81faf35a3", "86e3efb12254c6160616",
	"88318abe75622a82c210", "885affad77e09cefc134", "8b9cde2b2c04a1facd4d", "8c00c92174209502d2ec",
	"8e91137521b44e2ca398", "92eba84d2937f3243522", "9562e93df9f8e91cfe0d", "9840a217d1c0569b6457",
	"9935f58cce88b26a6d02", "9a01e6c4544165231a2b", "9a9ccee38afdc487d3b8", "9b492670bb7227bcc29f",
	"9bbd984e338ec2bff552", "9c0e2ce9d3b303049667", "9c248f46a06b7cb724d6", "9cd66b4754cb54aeda18",
	"9fee728c9822dd3862f6", "a1fd9bf8364bccb5b497", "a4104cd4fa6e1b8c1a3b", "a4f4e1b59bf3a9845789",
	"a90efcda9d99a0e770a5", "a9176cfcc14ad6e00688", "aaf41ed567f4831d34b5", "ac60c0fa6a4807bdab89",
	"ac93f9f9b24f8a058443", "acfe1229bf5c755d0106", "ad6eb35a59da7ccddcca", "af900bd75c670c823f4c",
	"afa2d17922b72c00e68b", "b2e558216e2a22fc4ccc", "b4ed960c8fafc1d1859b", "b7d0f42de2ad8c99c953",
	"b915607bed7ef0ba15e7", "b9af53972f0ace2ae891", "bb5a69f476ced83a65c7", "bcf27e29c66e4aac229f",
	"bffcf89ef3ecec38686e", "c0e176f8db2722c61b92", "c137213564798184c05c", "c29b704ff7899224a606",
	"c3f00982337f49cc4c31", "c638ca95816dbeb0df6c", "cb64ca0567db3b91bb04", "d2b13dede4cce79f518a",
	"d40072ee423788f1e470", "d45318ff712ec7096e20", "d6e3ae76c8e889534656", "d98f8d4a77edb9c2df84",
	"db3de0a416ca9bbfb8bb", "db3fe1cec99f3d80f625", "dca5bf00531bb998e38a", "de14376782c8a3d9cf23",
	"de160518a97e4667d5d9", "df88507645a0a26e5456", "e01f7d0907ba93852ed2", "e0217b2666db720d2acd",
	"e1206a6d560913e0122d", "e2f7361cb8fe1299d07f", "e2fa5d3e13a9c999c3b0", "e390d730c972ffe53722",
	"e84d0778137dfe651708", "e8e5d49e789311719b9b", "e918b917bfd59ba38cef", "e9ec50e3a36254100ba7",
	"ebdd29e3f02e6cc623bb", "ebfa43b8992797b2cab3", "ed682612417b3f6d2a6a", "ed9388d7e5542639c530",
	"f1fd6d4a165a33e83a6a", "f2cc48310309135dc6b9", "f5433ab23ad464f9e00c", "f78d63fd02968c196f66",
	"f8feff3fe331ed165dba", "fa60671070eb42a51b3d", "fce21a2e2e6bba6ce3e8", "fe0d1fce8361c305a1b4",
]
const DONORS := [
	"s03c_06a", "s03c_06c", "s03c_07a", "s03c_08a", "s03c_08b", "s03c_08c",
	"s03c_09b", "s03c_10a", "s03c_10b", "s03c_11a", "s03c_11b", "s03c_11c",
	"s03c_11d", "s03c_12a", "s03c_12c", "s03c_13a", "s03c_14a", "s03c_14b",
	"s03c_15a", "s03c_16a", "s03c_16b", "s03c_16c", "s03c_17a", "s03c_17c",
	"s03c_18a", "s03c_19a",
]


static func matches(root: String) -> bool:
	return _data_matches(root) and _validators_match(OS.get_name() == "Windows")


static func supports_install(root: String) -> bool:
	var platform := OS.get_name()
	var windows := platform == "Windows"
	if not _is_native_absolute(root, windows) or root != root.simplify_path():
		return false
	if not _runtime_matches(platform, Engine.get_architecture_name(), Engine.get_version_info(),
			OS.has_feature("template_release")):
		return false
	var override_seen := false
	for argument: String in OS.get_cmdline_user_args():
		if argument.begins_with(DATA_ROOT_ARGUMENT):
			var override := argument.trim_prefix(DATA_ROOT_ARGUMENT)
			if override_seen or not _is_native_absolute(override, windows) or override.simplify_path() != root:
				return false
			override_seen = true
	if windows and not override_seen:
		var installed := OS.get_executable_path().get_base_dir().path_join(DATA_DIRECTORY).simplify_path()
		if installed != root:
			return false
	return true


static func _data_matches(root: String) -> bool:
	if not supports_install(root) or _input_digest(root, TABLES) != TABLES_SHA256:
		return false
	var inputs := PackedStringArray()
	for scene: String in SCENES:
		inputs.append("执行稿/r07/scenes/OT-" + scene + ".json")
	for donor: String in DONORS:
		inputs.append("otr-donors/" + donor + ".tob")
	return _input_digest(root, inputs) == SCENES_AND_DONORS_SHA256


static func _runtime_matches(platform: String, architecture: String, version: Dictionary, release: bool) -> bool:
	# iOS uses ARM64 on device and x86_64 in the stock 4.7.2 simulator.
	if platform == "Windows" and architecture != "x86_64":
		return false
	var supported := platform == "Linux" or (release and platform in ["Windows", "macOS", "Android", "iOS"])
	return supported and architecture in ["x86_64", "arm64"] \
		and version.get("string") == "4.7.2-stable (official)" and version.get("hash") == ENGINE_HASH


static func _is_native_absolute(path: String, windows: bool) -> bool:
	if not windows:
		return path.begins_with("/")
	var normalized := path.replace("\\", "/")
	if normalized.substr(1, 2) != ":/":
		return false
	var drive := normalized.to_upper().unicode_at(0)
	return drive >= 65 and drive <= 90


static func _validators_match(windows: bool) -> bool:
	return scripts_match(windows, VALIDATORS, VALIDATOR_RESOURCES,
		SOURCE_VALIDATORS_SHA256, EXPORTED_VALIDATORS_SHA256, EDITOR_VALIDATORS_SHA256)


# Portable PCKs ship the raw scripts. Detect their representation from the
# package itself. Do not accept mixed scripts, remaps or partial bytecode.
static func scripts_match(windows: bool, scripts: Array, resources: Array,
		source_hash: String, compiled_hash: String, editor_hash: String) -> bool:
	var exported := FileAccess.file_exists("res://project.binary")
	if windows and not exported:
		return false
	if not exported and (OS.has_feature("template") or not FileAccess.file_exists("res://project.godot")):
		return false
	var compiled := exported and not windows and not FileAccess.file_exists(scripts[0])
	var digests := PackedStringArray()
	for path: String in scripts:
		if compiled:
			# Godot's normal release remap selects the matching compressed GDScript.
			if FileAccess.file_exists(path):
				return false
			var remap := FileAccess.get_sha256(path + ".remap")
			var tokens := FileAccess.get_sha256(path + "c")
			if remap.is_empty() or tokens.is_empty():
				return false
			digests.append(remap)
			digests.append(tokens)
		else:
			if FileAccess.file_exists(path + ".remap") or FileAccess.file_exists(path + "c"):
				return false
			var script := ResourceLoader.load(path, "GDScript") as GDScript
			var digest := FileAccess.get_sha256(path)
			if script == null or digest.is_empty() or script.source_code.sha256_text() != digest:
				return false
			digests.append(digest)
	for path: String in resources:
		if not compiled and FileAccess.file_exists(path + ".remap"):
			return false
		var digest := FileAccess.get_sha256(path)
		if digest.is_empty():
			return false
		digests.append(digest)
	if compiled:
		return "\n".join(digests).sha256_text() == compiled_hash
	if "\n".join(digests).sha256_text() == source_hash:
		return true
	if exported:
		return false
	# tools/pack.py embeds this file into the snow script. In a checkout,
	# authenticate the exact split source and the separate input together.
	var snow := "res://private_native/snow.json"
	if not FileAccess.file_exists(snow) or FileAccess.file_exists(snow + ".remap"):
		return false
	digests.append(FileAccess.get_sha256(snow))
	return "\n".join(digests).sha256_text() == editor_hash


static func _input_digest(root: String, inputs: PackedStringArray) -> String:
	var entries := PackedStringArray()
	var paths := PackedStringArray()
	for leaf: String in inputs:
		paths.append(root.path_join(leaf))
	var native := NativeSHA.files(paths)
	for leaf: String in inputs:
		var path := root.path_join(leaf)
		if not FastArchive.file_exists(path):
			return ""
		var digest: String = native.get(path, "")
		if digest.is_empty():
			digest = FastArchive.get_sha256(path)
		if digest.is_empty():
			return ""
		entries.append(digest + "  " + leaf)
	return "\n".join(entries).sha256_text()


# One worker owns this object until the caller joins it. No live scene node,
# global catalog or save object can be touched during these two checks.
var _root := ""
var _result := {}
var _catalog: RefCounted


func supply_catalog(catalog: RefCounted) -> void:
	_catalog = catalog


const PROGRAM:="res://formal/ot_approx_program.gd"


func prepare_opening(root: String) -> void:
	if not _root.is_empty() or root.is_empty():
		return
	_root = root
	var library:=ResourceLoader.load(PROGRAM,"Script") as Script
	if library==null or library.resource_path!=PROGRAM or not library.can_instantiate():return
	var program=library.new()
	if program.configure(root):
		_result = {"program": program, "stage_match": _data_matches(root)}
		if _result.stage_match:
			_result["first_images"]=program.Pictures.OpeningBackgrounds.initial_pictures(root)


func take_opening(root: String) -> Dictionary:
	var owned := _result
	_result = {}
	if _root != root or owned.is_empty():
		return {}
	# Resolve live scripts only on the owner thread, after Presentation loads.
	owned.stage_match = owned.stage_match and _validators_match(OS.get_name() == "Windows")
	if _catalog != null and _catalog.root == root:
		if owned.stage_match and owned.has("first_images"):
			_catalog._pictures._first_images=owned.first_images
		owned.catalog = _catalog
		_catalog = null
	owned.erase("first_images")
	return owned
