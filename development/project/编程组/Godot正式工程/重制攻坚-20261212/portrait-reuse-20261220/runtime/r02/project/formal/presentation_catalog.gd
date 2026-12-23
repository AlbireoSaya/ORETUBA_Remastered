extends RefCounted
const Reuse := preload("res://formal/portrait_reuse.gd")
const Pictures := preload("res://formal/ot_picture_calls.gd")
const SavedAsu02h := preload("res://formal/ot_saved_asu02h_restore.gd")
const OtPortraitEffects=preload("res://formal/ot_portrait_effects.gd")

const MediaAddress := preload("res://formal/media_address.gd")
const AudioPayload := preload("res://formal/audio_payload_store.gd")
const UnifiedPictures := preload("res://formal/unified_picture_store.gd")
const PcNative := preload("res://formal/pc_native_portrait_store.gd")
const OtaBan := preload("res://formal/ota_ban_native_policy.gd")
const OtrPcPortraits := preload("res://formal/otr_pc_portrait_bindings.gd")
const AyaPictureProjection := preload("res://formal/otr_aya_picture_projection.gd")
const FivePcEffects := preload("res://formal/five_pc_effects.gd")
const MiyNative := preload("res://formal/miy_native_policy.gd")
const ProductActor := preload("res://formal/aki02_product_actor.gd")
const PC_NATIVE_SHA := "f333003db096382705bbd9b6cfc6c9a60f6a981a2c6a04a16f89723893c0e070"
const R17_LIBRARY_SHA := "df40b204d18c25cb4438e132124a27b5110c85d10e30add03e2bd01ac3a22ae3"
const R17_PC_NATIVE_SHA := "16e428115625292d95865ffec37dc995aab963fd10af87a179b06ddd74907c18"
const R17_PC_HISTORY_SHA := "b4fee14b85c985302346c513312cf78b75773c2c93243434e280f78c551b0370"
const R17_NP_SHA := "4a1d87f0cbae14c4a03e9b4b27b78603ca064db2439ee7335e1c0288284498e5"
const R17_PRELUDE_SHA := "4059ce8f7e286302a736d7ee7d5f9ca11ecb32ab7360f75041d7c4804b1a9850"
const R18_LIBRARY_SHA := "d110977ad3fef85d581a5c834aafb1a224ece267611b553958255da63da1403b"
const R18_PC_NATIVE_SHA := "9aaeb9124e93c47f0be94f672815e3baf5e144146f770413b34a069d8fc288b4"
const R18_PC_HISTORY_SHA := "a858cf43669c1145d3a29575a98a0865fc18af5e9e415feaf0f6d4990a86629b"
const R18_NP_SHA := "72f7e56ec0384a2de70df035b249c258356fcc4971b7f333fb3f669352cda92b"
const R18_PRELUDE_SHA := "956f92b0dbe49ecc57d7bdd51855babf204f5230c9654f7420f44e838ddde96c"
const R19_LIBRARY_SHA := "05b239b594283ed7ff49d814bd99c7512d56bb51c48d5d7e82e083576a977b9c"
const R19_PRELUDE_SHA := "b29da6e485cf89e31a92d6c14f339c61e81290d2c3c12fa3c1fa323d0bde2a53"
const R20_LIBRARY_SHA := "a28fc43360534ebf4cb47eb0026c328ef5910827b2ff7c0dd9fbf6a0a7d6dcaa"
const R20_PRELUDE_SHA := "8333a3d470a073625d5170e17b9401c86e943e6ddb35ca920d95ae9294ceff7c"
const AKI02_LIBRARY_SHA := "8cbceeea04b7ceba6ff9d908e8992bc0322ec1e7dada14435d2a23af418f8f07"
const AKI02_PRELUDE_SHA := "ce40c0580de39717d2bd66356cb85d1132e4c706db0312c61f8ab9af75af4e9b"
const R22_LIBRARY_SHA := "dab2b49edbca307a6523c34f65fceebdb319fcd15e4a4d0040b2e13b7bb9b42c"
const R22_PRELUDE_SHA := "1c5be3b2a99a3d720186f193c380fbed429d8c662359b814a73043b3ee6ce036"
const R23_LIBRARY_SHA := "39bd0575e2e2684a0f02e5be911cb9e289483a1002322d2e5e8809ed3bff8c68"
const R23_PRELUDE_SHA := "14e0a35f8a0f4ea06c063808608bc4a7f60beee3f4159a8f0bfa48c782341f98"
const R24_LIBRARY_SHA := "dc99eea8aca27ba262d9d02f8963ac84f932dae8f5d03fe4eed9d6b63f2a1f74"
const SIX_ASU_LIBRARY_SHA := "7407c3b57bca45139cd7c80c7fcded213bf0c04c2500c06949002aef4488a356"
const R27_LIBRARY_SHA := "6b185726f69955e960c2b8ae0858038ddb50c2a5022a19a9d8912c5bddffba74"
const R28_LIBRARY_SHA := "05b823b777097387e22777ed252383600ee0ea77f0b0edfb3feb544e59faa98e"
const NP_THREE_FACE_LIBRARY_SHA := "0f17c30a466145d3c605b738487e63d7b6fdb126287b94b7cda88bf4103d861d"
const AKI02_COMPATIBLE_LIBRARIES := [NP_THREE_FACE_LIBRARY_SHA, R28_LIBRARY_SHA, R27_LIBRARY_SHA, SIX_ASU_LIBRARY_SHA, AKI02_LIBRARY_SHA, R22_LIBRARY_SHA, R23_LIBRARY_SHA, R24_LIBRARY_SHA]
const PAIRED_PORTRAIT_BUNDLES := {
	NP_THREE_FACE_LIBRARY_SHA: {"pc": "07962911179862b1f39583550d58e3b304501bffe147a3a213dd843f34f05659", "history": "80a02b47d385d57609c3a87e791ec7cdcb27e64445b866f141994b19829b3e74", "np": "72f7e56ec0384a2de70df035b249c258356fcc4971b7f333fb3f669352cda92b", "prelude": "7e8c3130dead2d9176a8e36b6ce3706a73557f80081c5361f83950c1967aa6a9", "prelude_title": "f7fae608342088afbe4b5ac7b497e9ad623bc760065a097ef02986177e1c2964"},
	R28_LIBRARY_SHA: {"pc": "07962911179862b1f39583550d58e3b304501bffe147a3a213dd843f34f05659", "history": "80a02b47d385d57609c3a87e791ec7cdcb27e64445b866f141994b19829b3e74", "np": "72f7e56ec0384a2de70df035b249c258356fcc4971b7f333fb3f669352cda92b", "prelude": "012b1e9d77318b7d3004a7f0b081ed7cfb4eb6e4495ce313e719d87a7320f0e8", "prelude_title": "a5eb2f0d10dd1c2867193862718296ccdbf457730a544f41b691354c3d38a904"},
	R27_LIBRARY_SHA: {"pc": "07962911179862b1f39583550d58e3b304501bffe147a3a213dd843f34f05659", "history": "80a02b47d385d57609c3a87e791ec7cdcb27e64445b866f141994b19829b3e74", "np": "72f7e56ec0384a2de70df035b249c258356fcc4971b7f333fb3f669352cda92b", "prelude": "56322a364e6ae011ce5560d2f43ebdb009288ddd45610f6f68eadf454ca2a2d9", "prelude_title": "087a7211216a29dc4ea6f570c02500fb4c3540775d7a07a6bf97d5997f00218b"},
	SIX_ASU_LIBRARY_SHA: {"pc": "07962911179862b1f39583550d58e3b304501bffe147a3a213dd843f34f05659", "history": "80a02b47d385d57609c3a87e791ec7cdcb27e64445b866f141994b19829b3e74", "np": "72f7e56ec0384a2de70df035b249c258356fcc4971b7f333fb3f669352cda92b", "prelude": "9b385e8b18b61456cce8f1279ad39eb3d9d69735f65f78fbdccee185a6be85a1", "prelude_title": "eb78f464b593b69d483999d428343081e4171a683cf6b67bf4b206ac99dc3768"},
	R24_LIBRARY_SHA: {"pc": "2d601ab64250e0b7ac44a80fa266edef448dc7fe3a5aa109d046d842c8c1177d", "history": "97ace2876b6aa65f40e8e3b87bff10d7e6dfdd69b35c62eeff652758f09a7c54", "np": R18_NP_SHA, "prelude": "6317ebe5b7db5f3a00ba53f02f31bad26b6a67a5fcad05525b2b8acd4f9d36ca", "prelude_title": "cd9be7536e7b93c3b354c06fcd99063ea67b035c0f8c03a2f87581fc644d2103"},
	R23_LIBRARY_SHA: {"pc": R18_PC_NATIVE_SHA, "history": R18_PC_HISTORY_SHA, "np": R18_NP_SHA, "prelude": R23_PRELUDE_SHA, "prelude_title": "3e6572f4a499b14575ec2f7a6f97d4c8e1f5c177dbd78a4f9056be4b12af843d"},
	R22_LIBRARY_SHA: {"pc": R18_PC_NATIVE_SHA, "history": R18_PC_HISTORY_SHA, "np": R18_NP_SHA, "prelude": R22_PRELUDE_SHA, "prelude_title": "78641ed53af4e86ce78975c454dba3acc7c09ed8f7c40f7cd76df9133570d571"},
	R20_LIBRARY_SHA: {"pc": R18_PC_NATIVE_SHA, "history": R18_PC_HISTORY_SHA, "np": R18_NP_SHA, "prelude": R20_PRELUDE_SHA},
	AKI02_LIBRARY_SHA: {"pc": R18_PC_NATIVE_SHA, "history": R18_PC_HISTORY_SHA, "np": R18_NP_SHA, "prelude": AKI02_PRELUDE_SHA, "prelude_title": "5e8d9c56e533492c6613d2066463e6b3017016b247e5b526f82709e3b90f768a"},
	R17_LIBRARY_SHA: {"pc": R17_PC_NATIVE_SHA, "history": R17_PC_HISTORY_SHA, "np": R17_NP_SHA, "prelude": R17_PRELUDE_SHA},
	R18_LIBRARY_SHA: {"pc": R18_PC_NATIVE_SHA, "history": R18_PC_HISTORY_SHA, "np": R18_NP_SHA, "prelude": R18_PRELUDE_SHA},
	R19_LIBRARY_SHA: {"pc": R18_PC_NATIVE_SHA, "history": R18_PC_HISTORY_SHA, "np": R18_NP_SHA, "prelude": R19_PRELUDE_SHA},
}
const INDEX_FILE := "presentation-media-index-visual-v2.json"
const MEDIA_FILE := "media-resources.json"
const SAVE_COMPAT_FILE := "build16-save-compat.json"
const AUDIO_ALIAS_FILE := "audio-exact-byte-aliases.json"
const AUDIO_ALIAS_SHA := "62dc85753f9973299796bfe4d1138876c972bc10eeb1bfcb6c82dcdf8ccb5c78"
const AUDIO_ALIAS_LEGACY_SHA := "dec8bf64fda310a7a467ed960c465284a9d11d38adf3c4dfa3e93d9bd130d7b2"
const MAX_SCENES := 6
const MAX_TEXTURES := 20

static var _active_root := ""
static var _active_catalog: WeakRef

var _pictures := UnifiedPictures.new()
var np_original_expression := preload("res://formal/np_original_expression.gd").new()
var _pc_portraits := PcNative.new()
var _otr_aya_picture_projection := AyaPictureProjection.new()
var root := ""
var error := ""
var _scene_files: Dictionary
var _all_scenes: Dictionary
var _loaded_scenes: Dictionary
var _scene_order: Array[String] = []
var _textures: Dictionary
var _texture_order: Array[String] = []
var _services: Dictionary
var _movie_bindings: Array
var _allowed_original_movies: Array
var _has_movie_bindings := false
var _save_compat_loaded := false
var _save_compat: Dictionary
var _audio_aliases: Dictionary
var _audio_payload := AudioPayload.new()


static func open(data_root: String, reuse_active := true) -> RefCounted:
	var path := data_root.simplify_path()
	if reuse_active and _active_catalog != null and _active_root == path:
		var current: RefCounted = _active_catalog.get_ref()
		if current != null and current.get("error") == "":
			return current
	return prepare_private(path).publish_prepared()


# Build an unpublished catalog. Loading these indexes uses only private
# dictionaries and audited file reads. Textures stay on the owner thread.
static func prepare_private(path: String) -> RefCounted:
	var catalog := new()
	catalog.root = path
	catalog._load_index()
	if catalog.error.is_empty():
		catalog._load_audio_aliases()
	if catalog.error.is_empty() and not catalog._audio_payload.configure(path):
		catalog.error = "invalid_audio_payload_admission"
	catalog._pictures.configure(path)
	var bundle: Dictionary = PAIRED_PORTRAIT_BUNDLES.get(catalog._pictures.index_sha256(), {})
	if not bundle.is_empty():
		if not catalog._pc_portraits.configure(path, bundle.pc, bundle.history) and catalog.error.is_empty():
			catalog.error = "invalid_pc_portrait_admission_pair"
	else:
		catalog._pc_portraits.configure(path, PC_NATIVE_SHA)
	if catalog.error.is_empty() and catalog._pictures.status() == "invalid":
		catalog.error = catalog._pictures.error
	return catalog


func publish_prepared() -> RefCounted:
	_active_root = root
	_active_catalog = weakref(self)
	return self


static func portrait_sidecar_matches(library_sha: String, field: String, companion_sha: String) -> bool:
	var bundle: Dictionary = PAIRED_PORTRAIT_BUNDLES.get(library_sha, {})
	if not bundle.is_empty():
		return bundle.get(field) == companion_sha
	for pair: Dictionary in PAIRED_PORTRAIT_BUNDLES.values():
		if pair.get(field) == companion_sha:
			return false
	return true


func prelude_title_view_sha256() -> String:
	return PAIRED_PORTRAIT_BUNDLES.get(picture_library_sha256(), {}).get("prelude_title", "")

func _load_index() -> void:
	var index_path := root.path_join(INDEX_FILE)
	if FileAccess.file_exists(index_path):
		var index: Variant = _read_json(index_path)
		if not index is Dictionary or index.get("schema") != "presentation-media-scenes/1":
			error = "invalid_scene_media_index"
			return
		for item: Dictionary in index.get("scenes", []):
			var file: String = item.get("file", "")
			if not _safe_relative(file, "presentation-media/"):
				error = "invalid_scene_media_path"
				return
			_scene_files[_key(item.source, item.scene)] = file
		return

	var manifest: Variant = _read_json(root.path_join(MEDIA_FILE))
	if not manifest is Dictionary and ResourceLoader.exists("res://" + MEDIA_FILE):
		manifest = _read_json("res://" + MEDIA_FILE)
	if not manifest is Dictionary or manifest.get("schema") != "vn-media-plan/1" or not manifest.get("assets") is Array:
		error = "media_manifest_unavailable"
		return
	for row: Dictionary in manifest.assets:
		var ref: Dictionary = row.get("reference", {})
		var key := _key(ref.get("source", ""), ref.get("scene", ""))
		if not _all_scenes.has(key):
			_all_scenes[key] = {}
		_add_row(_all_scenes[key], row)


func _load_audio_aliases() -> void:
	var path := root.path_join(AUDIO_ALIAS_FILE)
	if not FileAccess.file_exists(path):
		return
	# Hash and decode the same read. A file can be replaced between separate
	# get_sha256 and JSON reads, which would invalidate the pinned fast path.
	var bytes := FileAccess.get_file_as_bytes(path)
	var hash := HashingContext.new()
	hash.start(HashingContext.HASH_SHA256)
	hash.update(bytes)
	var digest := hash.finish().hex_encode()
	var data: Variant = JSON.parse_string(bytes.get_string_from_utf8()) if digest in [AUDIO_ALIAS_SHA, AUDIO_ALIAS_LEGACY_SHA] else null
	if not data is Dictionary or data.get("schema") != "wingless-audio-exact-byte-aliases/1" or not data.get("aliases") is Array:
		error = "invalid_audio_byte_aliases"
		return
	# The pinned current artifact has passed the row checks below. Its exact
	# content hash makes repeating the URI checks on every cold open redundant.
	# Keep the full validation for the older admitted artifact.
	if digest == AUDIO_ALIAS_SHA:
		for row: Dictionary in data["aliases"]:
			_audio_aliases[row["old_uri"]] = row
		return
	for row: Variant in data["aliases"]:
		if not row is Dictionary or not row.get("old_uri") is String or not row.get("chosen_uri") is String:
			error = "invalid_audio_byte_alias"
			return
		var file := MediaAddress.suffix(row["old_uri"])
		if (file.get_extension() != "ogg" or file != MediaAddress.suffix(row["chosen_uri"])
				or file.get_file().get_basename() != row.get("sha256") or row["old_uri"] == row["chosen_uri"]
				or _audio_aliases.has(row["old_uri"])):
			error = "invalid_audio_byte_alias"
			return
		_audio_aliases[row["old_uri"]] = row


func find(location: Dictionary, wanted: Dictionary, kind: String, native := false) -> Dictionary:
	var source: String = wanted.get("source", location.get("source", ""))
	var scene: String = wanted.get("scene", location.get("scene", ""))
	var step: String = location.get("step", "")
	var rows: Array = _scene(source, scene).get(step, [])
	var result: Dictionary
	var score := -1
	var ambiguous := false
	for row: Dictionary in rows:
		var ref: Dictionary = row.reference
		if not _accepts(row, ref, wanted, kind, native):
			continue
		var priority := 0
		if row.get("status") == "staged":
			priority += 10
		if row.get("reason") != "explicit_product_fallback":
			priority += 1
		if priority > score:
			score = priority
			result = row
			ambiguous = false
		elif priority == score and (result.get("files") != row.get("files") or result.get("operation") != row.get("operation")):
			ambiguous = true
	if ambiguous:
		return {"status": "ambiguous", "reason": "ambiguous_exact_media_reference"}
	if result.is_empty():
		return {"status": "missing", "reason": "media_reference_unbound"}
	var selected := _otv_donor_black_missing_file_compat(result, location, wanted, kind, native)
	if selected.has(ProductActor.MARKER) and (picture_library_sha256() not in AKI02_COMPATIBLE_LIBRARIES
			or not ProductActor.matches_dispatch(selected, location, wanted, kind, native)):
		return {"status":"unavailable", "reason":"unverified_product_actor_recipe"}
	if source == "OTR" and kind == "image":
		if not native:
			var actor_request := OtrPcPortraits.legacy_request(selected, location)
			if not actor_request.is_empty():
				var drawing := admit_pc_portrait(descriptor(selected).merged({"asset_key": actor_request.asset_key}), actor_request)
				if drawing.has(PcNative.MARKER):
					return selected.merged({PcNative.MARKER: drawing[PcNative.MARKER], "image_selection_request": actor_request}, true)
		var cross := _cross_name_otr_selection(selected, location, wanted, native)
		if not cross.is_empty():
			return cross
		if not native:
			var aya := _otr_aya_picture_projection.rebind(selected, location, wanted, self)
			if not aya.is_empty():
				return aya
	var role: Variant = wanted.get("role", selected.get("reference", {}).get("role"))
	var original: Dictionary = selected.get("reference", {})
	var original_site: Variant = original.get("site", wanted.get("site"))
	if (source == "OT" and kind == "image" and selected.get("status") == "staged"
			and original.has_all(["asset_key", "use_id"]) and Pictures.original_pc(original_site) >= 0
			and Pictures.enabled(self)):
		var candidate: Dictionary = descriptor(selected).merged({"asset_key": original.asset_key}, true)
		var binding := Pictures.bind_at(self, scene, original_site, candidate, [role] if role is String else [], original.use_id)
		if not binding.ok:
			return {"status": "unavailable", "reason": binding.status, "picture": binding}
		return selected.merged({"image_selection_request": binding.asset.image_selection_request, Pictures.MARKER: true}, true)
	if (kind != "image" or selected.get("status") != "staged" or not role is String
			or not wanted.has_all(["asset_key", "use_id", "site"])):
		return selected
	var ref: Dictionary = selected["reference"]
	var request := {"source": source, "scene": scene, "site": ref.get("site"),
		"use_id": ref.get("use_id"), "asset_key": ref.get("asset_key"), "role": role}
	if _pictures.selection(request, {"original_site_admitted": true}).is_empty():
		return selected
	return selected.merged({"image_selection_request": request}, true)


const CROSS_NAME_OTR_ORIGINAL := {
	"s03c_06c.tob|g08:otr_s03c_06c:stage[19]": {
		"files": {
			"main": "res://media/0b/0b09f3c1d8002d6c7925a96bbfcf50da4354b33fd6c35e612ab2bd78da46595a.png"
		},
		"legacy": {
			"legacy_id": "g08:otr_s03c_06c:stage[19]",
			"source_id": "otr-source:s03c_06c.tob:8565",
			"source_raw_sha256": "0c4ab72ea792451d0cf2a8bcaa09eeba7f8875ac91d3577653a7f48f580f4f51",
			"source_site": {
				"coordinate": "TOB_FILE",
				"end": 8600,
				"native": "op35",
				"sha256": "76d2b08a78da6881309fca7ac1bddb0359e6154d866b9f669012a4975908ef94",
				"start": 8565
			},
			"source_timing_or_geometry_parity": false
		},
		"native": null,
		"reason": "exact_original_media_legacy_timing_projection",
		"request": {
			"asset_key": "OTR:pic.lpk:bg19c.elg",
			"role": "background_image",
			"scene": "s03c_06c.tob",
			"site": "s03c_06c.tob@8565",
			"source": "OTR",
			"use_id": 700083
		}
	},
	"s03c_06c.tob|native-11322": {
		"files": {
			"main": "res://media/38/38ae72828b844440f75d264704b49dacd8b3baf5c2d68f16b8e149aea1136c47.png"
		},
		"legacy": null,
		"native": {
			"command": "background.prepare",
			"host_handler": "requires_dispatch_registration",
			"registration": null,
			"requires_original_dispatch": true,
			"when": {
				"at_original_cursor": 11322,
				"native_guard": {
					"expression": null,
					"kind": "always",
					"raw_hex": "",
					"tag": 1,
					"value": 1
				}
			}
		},
		"reason": "exact_original",
		"request": {
			"asset_key": "OTR:pic.lpk:bg19c.elg",
			"role": "background_image",
			"scene": "s03c_06c.tob",
			"site": "s03c_06c.tob@11322",
			"source": "OTR",
			"use_id": 699957
		}
	},
	"s03c_06c.tob|native-8565": {
		"files": {
			"main": "res://media/38/38ae72828b844440f75d264704b49dacd8b3baf5c2d68f16b8e149aea1136c47.png"
		},
		"legacy": null,
		"native": {
			"command": "background.prepare",
			"host_handler": "requires_dispatch_registration",
			"registration": null,
			"requires_original_dispatch": true,
			"when": {
				"at_original_cursor": 8565,
				"native_guard": {
					"expression": null,
					"kind": "always",
					"raw_hex": "",
					"tag": 1,
					"value": 1
				}
			}
		},
		"reason": "exact_original",
		"request": {
			"asset_key": "OTR:pic.lpk:bg19c.elg",
			"role": "background_image",
			"scene": "s03c_06c.tob",
			"site": "s03c_06c.tob@8565",
			"source": "OTR",
			"use_id": 700083
		}
	},
	"s03c_08c.tob|native-7383": {
		"files": {
			"main": "res://media/a1/a154c5bb1b4baa56446019366a2557d60322ab72a42f71795b5080752936ea0a.png"
		},
		"legacy": null,
		"native": {
			"command": "background.prepare",
			"host_handler": "requires_dispatch_registration",
			"registration": null,
			"requires_original_dispatch": true,
			"when": {
				"at_original_cursor": 7383,
				"native_guard": {
					"expression": null,
					"kind": "always",
					"raw_hex": "",
					"tag": 1,
					"value": 1
				}
			}
		},
		"reason": "exact_original",
		"request": {
			"asset_key": "OTR:pic.lpk:bg39a.elg",
			"role": "background_image",
			"scene": "s03c_08c.tob",
			"site": "s03c_08c.tob@7383",
			"source": "OTR",
			"use_id": 700476
		}
	}
}


func _cross_name_otr_selection(row: Dictionary, location: Dictionary, wanted: Dictionary, native: bool) -> Dictionary:
	var ref: Dictionary = row.get("reference", {})
	var site_key := str(location.get("scene")) + "|" + str(location.get("step"))
	var scope: Dictionary = CROSS_NAME_OTR_ORIGINAL.get(site_key, {})
	if (scope.is_empty() or location.get("source") != "OTR" or ref.get("source") != "OTR"
			or row.get("status") != "staged" or row.get("operation") != "file" or row.get("reason") != scope.reason
			or row.get("files") != scope.files or (scope.native != null and not native)
			or wanted.get("role", "background_image") != "background_image"):
		return {}
	var request: Dictionary = scope.request
	if (ref.get("scene") != request.scene or ref.get("asset_key") != request.asset_key or ref.get("use_id") != request.use_id
			or ref.get("step_id") != location.get("step")):
		return {}
	var proof: Variant = row.get("native_dependency") if native else row.get("legacy_projection_scope")
	var expected: Variant = scope.native if native else scope.legacy
	if not proof is Dictionary or not expected is Dictionary \
			or proof != JSON.parse_string(JSON.stringify(expected)):
		return {}
	var chosen := _pictures.selection(request, {"original_site_admitted":true})
	if chosen.get("rendition", {}).get("binding_provider") != "r15_cross_name_original_view":
		return {}
	return row.merged({"image_selection_request":JSON.parse_string(JSON.stringify(request))},true)


# One exact source-selected original correction. This is not a second
# media index and never manufactures a missing/ambiguous source reference.
const OTV_DONOR_BLACK_OLD := "res://media/db/db01db2d2d6ff4d2d493c2c35cf24b8ec27a41dec11c79c418221597e7277be7.png"
const OTV_DONOR_BLACK_SHA := "20f08885b32fd899b85bcdfc5d390a99015ecd71de0242214234ec1efba549e7"
const OTV_DONOR_BLACK_NEW := "res://media/20/"+OTV_DONOR_BLACK_SHA+".png"

func _otv_donor_black_missing_file_compat(row:Dictionary,location:Dictionary,wanted:Dictionary,kind:String,native:bool)->Dictionary:
	if not native or kind!="image" or location.get("source")!="OTV" or location.get("scene")!="S01_14J2" or location.get("step")!="native-18441":
		return row
	if wanted.get("source",location.source)!="OTV" or wanted.get("scene",location.scene)!="S01_14J2" or wanted.get("asset_key")!="CG.cpk::BG_BLACK.png" or not (wanted.get("use_id") is int or wanted.get("use_id") is float) or wanted.get("use_id")!=89012:
		return row
	var ref:Variant=row.get("reference",{})
	var files:Variant=row.get("files",{})
	var geometry:Variant=row.get("geometry",{})
	var dependency:Variant=row.get("native_dependency")
	if not ref is Dictionary or not files is Dictionary or not geometry is Dictionary:
		return row
	if ref.get("source")!="OTV" or ref.get("scene")!="S01_14J2" or ref.get("step_id")!="native-18441" or ref.get("asset_key")!="CG.cpk::BG_BLACK.png" or ref.get("use_id")!=89012:
		return row
	if row.get("status")!="staged" or row.get("reason")!="exact_original" or row.get("scope_status")!="selected" or row.get("kind")!="image" or row.get("operation")!="file" or files.size()!=1 or files.get("main")!=OTV_DONOR_BLACK_OLD:
		return row
	if not dependency is Dictionary or dependency.get("command")!="sprite.show" or dependency.get("requires_original_dispatch")!=true or not dependency.get("when") is Dictionary or dependency.when.get("at_original_cursor")!=18441:
		return row
	for key in ["native_size","raster_size"]:
		var size:Variant=geometry.get(key)
		if not size is Array or size.size()!=2 or size[0]!=1280 or size[1]!=720:
			return row
	# Existing primary (including any installed user copy) always wins. Only
	# the precise missing historical path may use this canonical source file.
	if not physical_path(OTV_DONOR_BLACK_OLD).is_empty():
		return row
	var candidate_path:=physical_path(OTV_DONOR_BLACK_NEW)
	if candidate_path.is_empty() or not FileAccess.file_exists(candidate_path) or FileAccess.get_sha256(candidate_path)!=OTV_DONOR_BLACK_SHA:
		return row
	var repaired:=row.duplicate(true)
	repaired["files"]["main"]=OTV_DONOR_BLACK_NEW
	repaired["source_media_compat"]={"kind":"same_source_selected_original_missing_file","use_id":89012,"sha256":OTV_DONOR_BLACK_SHA,"missing_primary":OTV_DONOR_BLACK_OLD}
	return repaired


func _accepts(row: Dictionary, ref: Dictionary, wanted: Dictionary, kind: String, native: bool) -> bool:
	if not kind.is_empty() and row.get("kind") not in [null, kind]:
		return false
	if row.has("native_dependency") and not native:
		return false
	for key: String in ["asset_key", "product_asset", "use_id", "site", "intent", "job_id"]:
		if wanted.has(key) and wanted[key] != null and not _matches_identity(wanted[key], ref.get(key)):
			return false
	return true


func _matches_identity(left: Variant, right: Variant) -> bool:
	if (left is int or left is float) and (right is int or right is float):
		return left == right
	return str(left) == str(right)


func movie(location: Dictionary, wanted: Dictionary, _native: bool) -> Dictionary:
	if not _has_movie_bindings:
		_has_movie_bindings = true
		var file: Variant = _read_json(root.path_join("presentation-movies.json"))
		if file == null:
			file = _read_json(root.path_join("oped-resources.json"))
		if file is Dictionary and file.get("schema") in ["presentation-movies/1", "vn-final-oped-resources/1"]:
			_movie_bindings = file.get("movies", [])
			_allowed_original_movies = file.get("permitted_original", [])
	var source: String = wanted.get("source", location.get("source", ""))
	var scene: String = wanted.get("scene", location.get("scene", ""))
	var asset_key: String = wanted.get("asset_key", "")
	var choice: Dictionary
	for item: Dictionary in _movie_bindings:
		if item.get("source") != source or item.get("asset_key") != asset_key:
			continue
		if item.get("scene", scene) != scene or item.get("step_id", location.get("step")) != location.get("step"):
			continue
		if item.has("use_id") and not _matches_identity(item.use_id, wanted.get("use_id")):
			continue
		if not choice.is_empty() and _movie_path(choice) != _movie_path(item):
			return {"reason": "ambiguous_final_movie_binding"}
		choice = item
	if not choice.is_empty():
		return _bound_mp4(choice)
	var permit := _find_original_permission(location, wanted)
	if permit.is_empty():
		return {"reason": "final_movie_binding_missing"}
	return _bound_mp4(permit)


func _bound_mp4(entry: Dictionary) -> Dictionary:
	var path := _movie_path(entry)
	if path.get_extension().to_lower() != "mp4" or not path.begins_with("res://"):
		return {"reason": "movie_binding_is_not_mp4"}
	var relative := path.trim_prefix("res://")
	if not _safe_relative(relative, "media/"):
		return {"reason": "movie_binding_path_invalid"}
	if _local_media_file(path, relative).is_empty():
		return {"reason": "bound_mp4_unavailable"}
	var raster: Variant = entry.get("raster_size", entry.get("native_size"))
	return {"files": {"main": path}, "geometry": {"raster_size": raster}}


func _movie_path(entry: Dictionary) -> String:
	return entry.get("path", entry.get("resource_path", ""))


func _find_original_permission(location: Dictionary, wanted: Dictionary) -> Dictionary:
	var source: String = wanted.get("source", location.get("source", ""))
	var scene: String = wanted.get("scene", location.get("scene", ""))
	var asset_key: String = wanted.get("asset_key", "")
	# A substituted key cannot fall back to its pre-subtitle file.
	for item: Dictionary in _movie_bindings:
		if item.get("source") == source and item.get("asset_key") == asset_key:
			return {}
	for permit: Dictionary in _allowed_original_movies:
		if (permit.get("source") == source and permit.get("asset_key") == asset_key and permit.get("scene") == scene
				and permit.has("use_id") and _matches_identity(permit.use_id, wanted.get("use_id"))):
			if permit.get("dispatch_step", location.get("step")) == location.get("step"):
				return permit
	return {}


func _scene(source: String, scene: String) -> Dictionary:
	var key := _key(source, scene)
	if _scene_files.is_empty():
		return _all_scenes.get(key, {})
	if not _scene_files.has(key):
		return {}
	if _loaded_scenes.has(key):
		_scene_order.erase(key)
		_scene_order.append(key)
		return _loaded_scenes[key]
	var entries: Variant = _read_json(root.path_join(_scene_files[key]))
	if entries is Dictionary:
		entries = entries.get("assets", [])
	if not entries is Array:
		return {}
	var result := {}
	for row: Dictionary in entries:
		var ref: Dictionary = row.get("reference", {})
		if ref.get("source") == source and ref.get("scene") == scene:
			_add_row(result, row)
	_loaded_scenes[key] = result
	_scene_order.append(key)
	if _scene_order.size() > MAX_SCENES:
		_loaded_scenes.erase(_scene_order.pop_front())
	return result


func _add_row(index: Dictionary, row: Dictionary) -> void:
	var step: Variant = row.get("reference", {}).get("step_id")
	if not step is String:
		return
	if not index.has(step):
		index[step] = []
	index[step].append(row)


func configure_np_original_expression(media_root: String, index_sha: String) -> void:
	np_original_expression.reuse_store = _pictures
	np_original_expression.configure(media_root.path_join("np-original-expression.json"), index_sha, _np_expression_part.bind(media_root))


func _np_expression_part(part: Dictionary, media_root: String) -> Texture2D:
	var relative: String = part["path"]
	var sha: String = part["sha256"]
	if relative != "objects/%s/%s.png" % [sha.left(2),sha]:
		return null
	var size: Array = part["image"]["size"]
	var verified := verified_source_picture_part(relative, sha, part["bytes"], size)
	if verified.is_empty():
		verified = verified_picture_part(media_root.path_join(relative),sha,part["bytes"],size)
	return null if verified.is_empty() else picture_parts_texture({"main":verified},"file")


func descriptor(row: Dictionary) -> Dictionary:
	var result := {"files": row.get("files", {}), "operation": row.get("operation", "file"),
		"geometry": row.get("geometry", {}), "runtime_binding": row.get("runtime_binding")}
	if np_original_expression.owns_legacy_row(row):
		result[np_original_expression.LEGACY_MARKER] = np_original_expression.legacy_marker(row)
	if row.has("image_selection_request"):
		result["image_selection_request"] = row["image_selection_request"]
	if row.has(ProductActor.MARKER):
		result[ProductActor.MARKER] = row[ProductActor.MARKER]
	if row.has(PcNative.MARKER):
		result[PcNative.MARKER] = row[PcNative.MARKER]
		result["asset_key"] = row.get("reference", {}).get("asset_key")
	if row.get(Pictures.MARKER) == true:
		result[Pictures.MARKER] = true
		result["asset_key"] = row.get("reference", {}).get("asset_key")
	var aya: Variant = row.get("aya_picture_projection")
	if aya is Dictionary and aya.get("asset_key") is String and aya.asset_key.begins_with("OTR:"):
		result["asset_key"] = aya.asset_key
	return result


func picture_selection(request: Dictionary, context: Dictionary = {}) -> Dictionary:
	return _pictures.selection(request, context)


func picture_selection_record(request: Dictionary) -> Dictionary:
	return _pictures.selection_record(request)


func picture_requests_at(source: String, scene: String, site: Variant, asset_key: String) -> Array[Dictionary]:
	return _pictures.exact_requests_at(source, scene, site, asset_key)

func picture_library_status() -> String:
	return _pictures.status()

func picture_library_sha256() -> String:
	return _pictures.index_sha256()


func picture_selection_texture(selection: Dictionary) -> Texture2D:
	return _pictures.texture_for(selection)

func preflight_ot_picture(asset: Dictionary, verified_paths: Dictionary) -> bool:
	# Special portrait, filter and legacy paths still need their full adapters.
	if (asset.size() != 6 or not asset.has_all(["asset_key", "files", "geometry", "operation",
			"image_selection_request", Pictures.MARKER]) or asset[Pictures.MARKER] != true
			or np_original_expression.owns_old_file(asset)):
		return texture(asset) != null
	var request := _pc_picture_request(asset)
	if request.get("source") != "OT" or request.get("asset_key") != asset.get("asset_key"):
		return false
	var selected := _pictures.selection(request, {"original_site_admitted": true})
	if selected.is_empty():
		return false
	var scope: PictureBatch = _active_batch.get_ref() if _active_batch != null else null
	if scope == null or scope.scene != request.get("scene") or scope.window.workers == 0:
		return _pictures.preflight_ot_selection(selected, verified_paths)
	var hint := _pictures.preflight_job(selected)
	if hint == null:
		return _pictures.preflight_ot_selection(selected, verified_paths)
	if scope.window.queue.is_empty():
		scope.window.queue = _batch_order(scope)
	if not scope.window.prepare(hint.sha):
		return _pictures.preflight_ot_selection(selected, verified_paths)
	var result := _pictures.preflight_ot_selection(selected, verified_paths, scope.window)
	scope.window.advance(result)
	return result


# Hints never replace an admission. The program issues every original binding,
# file check, upload and failure in the original order, including on a miss.
class PictureBatch:
	var scene: String
	var program: RefCounted
	var allowed: Array
	var window: UnifiedPictures.RasterWindow


var _active_batch: WeakRef


func preflight_inherited(program: RefCounted, scene: String, pin: Dictionary, flags: Dictionary) -> Dictionary:
	if _pictures.preflight_workers() == 0 or (_active_batch != null and _active_batch.get_ref() != null):
		var saved := _active_batch
		_active_batch = null
		var direct: Dictionary = program.preflight_inherited(scene, pin, flags, self)
		_active_batch = saved
		return direct
	var result: Variant = UnifiedPictures.RasterOwner.new().invoke(_preflight_owned.bind(program, scene, pin, flags))
	return result if result is Dictionary else {"ok":false}


func _preflight_owned(owner: UnifiedPictures.RasterOwner, program: RefCounted, scene: String,
		pin: Dictionary, flags: Dictionary) -> Dictionary:
	var previous := _active_batch
	var scope := PictureBatch.new()
	scope.window = owner.issue()
	scope.window.workers = _pictures.preflight_workers()
	scope.scene = scene
	scope.program = program
	if pin.get("alternate_program_action_ids") is Array:
		scope.allowed = pin.alternate_program_action_ids
	_active_batch = weakref(scope)
	var result: Dictionary = program.preflight_inherited(scene, pin, flags, self)
	owner.cancel()
	_active_batch = previous
	return result


# Reached only after the original verifier checked flags, entry proof and
# the first real call. Read the already-admitted action rows for this scene.
func _batch_order(scope: PictureBatch) -> Array:
	var program = scope.program
	var rows: Dictionary = program._decoded_scenes.get(scope.scene, {})
	if rows.is_empty() and program._scene_catalog == null and not program._scenes_packed:
		rows = program._scenes.get(scope.scene, {})
	var ordered := []
	for action: Dictionary in rows.values():
		if action.operations.size() == 1 and action.operations[0].method == "ui_textbox":
			continue
		ordered.append(action)
	ordered.sort_custom(func(a, b): return int(a.origin_site.offset) < int(b.origin_site.offset))
	var jobs := {}
	for row: Dictionary in ordered:
		if row.id not in scope.allowed:
			break
		for operation: Dictionary in row.operations:
			var bound := Pictures.bind_operation(self, scope.scene, row.origin_site, operation)
			if not bound.ok:
				return jobs.values()
			for desc: Dictionary in bound.bindings.values():
				if desc.get(Pictures.MARKER) != true or desc.size() != 6 or not desc.has_all([
						"asset_key", "files", "geometry", "operation", "image_selection_request"]) \
						or np_original_expression.owns_old_file(desc):
					return jobs.values()
				var request := _pc_picture_request(desc)
				if request.get("source") != "OT" or request.get("asset_key") != desc.get("asset_key"):
					return jobs.values()
				var selected := _pictures.selection(request, {"original_site_admitted": true})
				if selected.is_empty():
					return jobs.values()
				var job := _pictures.preflight_job(selected)
				if job != null:
					jobs.get_or_add(job.sha, job)
					if jobs.size() == 64:
						return jobs.values()
	return jobs.values()




func picture_selection_available(selection: Dictionary) -> bool:
	return _pictures.selection_files_available(selection)


func scoped_restored_picture(uri: String, sha: String, role: String, geometry: Dictionary,
		source: String, context: Dictionary) -> Texture2D:
	var part := _pictures.restored_picture(uri, sha, role, geometry, "pixel_equal", source, context)
	return _pictures.part_texture({"main": part}, "file") if not part.is_empty() else null


func restore_retired_portrait_recipe(asset: Dictionary, source: String) -> Dictionary:
	return _pictures.restore_retired_portrait_recipe(asset, source)


func restore_product_actor(asset: Dictionary, layer: Dictionary, source_reference: Dictionary, slot: String) -> Dictionary:
	return ProductActor.restore(self, asset, layer, source_reference, slot) if picture_library_sha256() in AKI02_COMPATIBLE_LIBRARIES else asset


func restore_scoped_actor_layer(asset: Dictionary, layer: Dictionary, source_reference: Dictionary) -> Dictionary:
	if asset.has(OtrPcPortraits.OTR_BOOKMARK_VIEW):
		var carried := OtrPcPortraits.otr_bookmark_view(asset)
		if (not carried.is_empty() and source_reference.get("source") == "OTR"
				and source_reference.get("scene") == carried.get("scene") and texture(asset) != null):
			return asset
		asset = asset.duplicate()
		asset.erase(PcNative.MARKER)
		asset.erase(OtrPcPortraits.OTR_BOOKMARK_VIEW)
	if not asset.has(PcNative.MARKER):
		var old_lookup := OtrPcPortraits.old_otr_lookup(asset, layer, source_reference)
		if not old_lookup.is_empty():
			var updated := admit_pc_portrait(asset.merged({"asset_key":old_lookup.asset_key}), old_lookup)
			if updated.has(PcNative.MARKER):
				updated.erase("image_selection_request")
				updated[OtrPcPortraits.OTR_BOOKMARK_VIEW] = old_lookup
				return updated
	var uri: Variant = asset.get("files", {}).get("main")
	if not uri is String:
		return asset
	var sha := MediaAddress.suffix(uri).get_file().get_basename()
	if not _pictures.has_scoped_hd_alias(uri, sha):
		return asset
	var request: Variant = asset.get("image_selection_request")
	var saved_geometry: Variant = asset.get("geometry")
	var rect: Variant = layer.get("rect")
	if (source_reference.get("source") != "OTR" or not request is Dictionary or not saved_geometry is Dictionary
			or request.get("source") != source_reference.get("source") or request.get("scene") != source_reference.get("scene")
			or request.get("role") != "character_image" or not rect is Array or rect.size() != 4
			or asset.get("operation", "file") != "file"
			or asset.get("asset_key", asset.get("key")) != request.get("asset_key")
			or not _same_saved_picture_coordinates(rect.slice(0, 2), saved_geometry.get("native_origin"))
			or not _same_saved_picture_coordinates(rect.slice(2), saved_geometry.get("native_size"))):
		return {}
	var approved := _pictures.restore_scoped_hd(uri, sha, saved_geometry, request, true)
	if approved.is_empty():
		return {}
	var updated := asset.duplicate(false)
	var selected_sha: String = approved["sha256"]
	updated["files"] = {"main": "res://media/%s/%s.png" % [selected_sha.left(2), selected_sha]}
	return updated


func verified_picture_texture(uri: String, sha: String, byte_count: Variant, raster: Variant) -> Texture2D:
	return _pictures.verified_texture(physical_path(uri), sha, byte_count, raster)


func verified_picture_part(path: String, sha: String, byte_count: Variant, raster: Variant) -> Dictionary:
	return _pictures.verified_part(path, sha, byte_count, raster)


func verified_source_picture_part(relative: String, sha: String, bytes: Variant, raster: Variant) -> Dictionary:
	return _pictures.verified_source_part(relative, sha, bytes, raster)


func checkpoint_background_job(sha: String) -> RefCounted:
	return _pictures.checkpoint_background_job(sha)


func materialize_checkpoint_background(part: Dictionary, job: RefCounted) -> Dictionary:
	return _pictures.materialize_checkpoint_background(part, job)


func picture_parts_texture(parts: Dictionary, operation: String, rect: Variant = null) -> Texture2D:
	return _pictures.part_texture(parts, operation, rect)


func restore_platform_snapshot(asset: Dictionary, source: String, channel: String) -> Dictionary:
	if asset.has("image_selection_request"):
		return asset
	if _pictures.platform_snapshot_texture(asset, source, channel) == null:
		return asset
	return asset.merged({"platform_saved_source": source, "platform_saved_channel": channel}, true)


func prepare_platform_stage_restore(stage: Dictionary, source: String) -> Dictionary:
	if source not in ["OT", "OTR"]:
		return stage
	var restored := stage.duplicate(true)
	var channel := "ot_saved_stage_background" if source == "OT" else "otr_saved_stage_background"
	for k: String in ["background", "pending_background", "previous_background"]:
		_restore_platform_background_slot(restored.get(k), source, channel)
	var chapter: Dictionary = restored.get("chapter01", {})
	for k: String in ["pending", "prior"]:
		_restore_platform_background_slot(chapter.get(k, {}).get("background"), source, channel)
	var transition: Dictionary = restored.get("ot_approx_stage", {}).get("transition", {}).get("active", {})
	for k: String in ["old_frame", "new_frame"]:
		_restore_platform_background_slot(transition.get(k, {}).get("background"), source, channel)
	return restored


func _restore_platform_background_slot(slot: Variant, source: String, channel: String) -> void:
	if slot is Dictionary and slot.get("asset") is Dictionary:
		slot["asset"] = restore_platform_snapshot(slot["asset"], source, channel)


func restore_picture_asset(asset: Dictionary, role: String, source: String) -> Dictionary:
	var uri: Variant = asset.get("files", {}).get("main")
	if asset.get("operation", "file") != "file" or not uri is String or not asset.get("geometry") is Dictionary:
		return asset
	var sha := MediaAddress.suffix(uri).get_file().get_basename()
	var geometry: Dictionary = asset["geometry"].merged({"asset_key": asset.get("asset_key")}, true)
	for relation: String in ["old_source_to_approved_hd", "pixel_equal"]:
		if not _pictures.restored_picture(uri, sha, role, geometry, relation, source).is_empty():
			return asset.merged({"image_restore_role": role, "image_restore_source": source}, true)
	return asset


func restore_ota_foreground(asset: Dictionary, saved_row: Dictionary, source_reference: Dictionary, peer_row: Dictionary = {}, peer_slot: int = -1) -> Dictionary:
	var original_owner := OtaBan.source_owner(saved_row, source_reference, asset)
	if original_owner.is_empty():
		original_owner = OtaBan.paired_owner(saved_row, peer_row, source_reference, asset, peer_slot)
	if not original_owner.is_empty():
		var exact: Dictionary = {}
		for candidate: Dictionary in picture_requests_at("OTA", original_owner.scene, original_owner.site, OtaBan.KEY):
			if not OtaBan.matches(candidate,OtaBan.SOURCE_SHA) or not exact.is_empty():
				return asset
			exact = candidate
		var prior_request: Variant = asset.get("image_selection_request")
		if (not exact.is_empty() and (prior_request == null or prior_request == exact)):
			return admit_pc_portrait(asset.merged({"asset_key":OtaBan.KEY}), exact)
	asset = restore_retired_portrait_recipe(asset, source_reference.get("source", ""))
	if source_reference.get("source") == "OTA" and MiyNative.ota_actor_row(saved_row):
		var owner := MiyNative.ota_bitmap_origin(saved_row)
		var owner_reference := source_reference
		if not owner.is_empty():
			owner_reference = source_reference.merged({"scene": owner.scene, "miy_bitmap_site": owner.site}, true)
		var restored := restore_miy_source_actor(asset, owner_reference)
		if not is_same(restored, asset):
			return restored
	if (source_reference.get("source") != "OTA" or picture_library_status() != "active"
			or asset.has("image_selection_request") or asset.get("files", {}).is_empty()):
		return asset
	var scene: Variant = source_reference.get("scene")
	var asset_key: Variant = saved_row.get("asset_key")
	if not scene is String or not asset_key is String or not asset_key.begins_with("ota:chr.lpk:"):
		return asset
	var geometry: Dictionary = asset.get("geometry", {})
	if not _same_saved_picture_coordinates(geometry.get("native_origin"), saved_row.get("origin")) \
			or not _same_saved_picture_coordinates(geometry.get("native_size"), saved_row.get("dimensions")):
		return asset
	var approved: Dictionary = {}
	var request: Dictionary = {}
	for step_rows: Array in _scene("OTA", scene).values():
		for old: Dictionary in step_rows:
			var ref: Dictionary = old.get("reference", {})
			if (ref.get("asset_key") != asset_key or old.get("status") != "staged" or old.get("kind") != "image"
					or old.get("files") != asset.get("files") or old.get("operation", "file") != asset.get("operation", "file")
					or JSON.stringify(old.get("geometry", {})) != JSON.stringify(geometry)):
				continue
			var calls := picture_requests_at("OTA", scene, ref.get("site"), asset_key)
			var matched := false
			for call: Dictionary in calls:
				if call.get("use_id") != ref.get("use_id") or call.get("role") not in ["foreground_image", "portrait_image"]:
					continue
				var current := _pictures.selection(call, {"original_site_admitted": true})
				if current.is_empty() or (not approved.is_empty() and current["rendition"] != approved["rendition"]):
					return asset
				approved = current
				matched = true
				if request.is_empty() or call.get("role") == "foreground_image":
					request = call
			if not matched:
				return asset
	if approved.is_empty() or _pictures.texture_for(approved) == null:
		return asset
	# A historical row names its original image and geometry but lacks a load serial.
	# Reuse a lookup key only when every matching load produces the same approved raster.
	return asset.merged({"image_selection_request": request}, true)


static func _same_saved_picture_coordinates(left: Variant, right: Variant) -> bool:
	return left is Array and right is Array and left.size() == 2 and right.size() == 2 \
		and (left[0] is int or left[0] is float) and (left[1] is int or left[1] is float) \
		and (right[0] is int or right[0] is float) and (right[1] is int or right[1] is float) \
		and left[0] == right[0] and left[1] == right[1]



func admit_pc_portrait(asset: Dictionary, request: Dictionary) -> Dictionary:
	if (asset.get("operation") != "file" or asset.get("asset_key") != request.get("asset_key")
			or request.is_empty()):
		return asset
	var selection := picture_selection(request, {"original_site_admitted": true})
	var rendition: Dictionary = selection.get("rendition", {})
	var parts: Array = rendition.get("parts", [])
	var current_sha: String = MediaAddress.suffix(asset.get("files", {}).get("main", "")).get_file().get_basename()
	if rendition.get("operation") != "file" or parts.size() != 1 or parts[0].get("sha256") != current_sha:
		return asset
	var geometry: Dictionary = asset.get("geometry", {})
	var receipt := _pc_portraits.admitted(request, current_sha, geometry.get("native_origin"), geometry.get("native_size"))
	if receipt.is_empty():
		return asset
	return asset.merged({PcNative.MARKER: receipt, "image_selection_request": request}, true)


# Only the current library's exact original dispatches can opt into these
# views. The submitted descriptor, save and motion identity stay source-native.
const _SHARED_SCENES := {
	"[\"OT\",\"s01_02a.sob\",44136,5284,\"OT:CHR.LPK/kaz01h.elg\",\"portrait_pose\"]":"48112fb7b15e2afb5299a3090c99dc1ac7f628f0a5eff1c9cad01229e4c59679",
	"[\"OT\",\"s01_02a.sob\",45136,5290,\"OT:CHR.LPK/kaz01h.elg\",\"portrait_set\"]":"48112fb7b15e2afb5299a3090c99dc1ac7f628f0a5eff1c9cad01229e4c59679",
	"[\"OT\",\"s01_02a.sob\",46348,5295,\"OT:CHR.LPK/kaz01h.elg\",\"portrait_set\"]":"48112fb7b15e2afb5299a3090c99dc1ac7f628f0a5eff1c9cad01229e4c59679",
	"[\"OT\",\"s01_02a.sob\",48208,5300,\"OT:CHR.LPK/kaz01h.elg\",\"portrait_set\"]":"48112fb7b15e2afb5299a3090c99dc1ac7f628f0a5eff1c9cad01229e4c59679",
	"[\"OT\",\"s01_02a.sob\",48340,5301,\"OT:CHR.LPK/asu08a.elg\",\"portrait_set\"]":"386ffe4b115771a02b58d79f419994743484c51f4c4ee8048a15bf53d88bacf1",
	"[\"OT\",\"s01_02a.sob\",49796,5313,\"OT:CHR.LPK/asu08a.elg\",\"portrait_pose\"]":"386ffe4b115771a02b58d79f419994743484c51f4c4ee8048a15bf53d88bacf1",
	"[\"OT\",\"s01_02b.sob\",6428,5373,\"OT:CHR.LPK/asu08a.elg\",\"portrait_set\"]":"386ffe4b115771a02b58d79f419994743484c51f4c4ee8048a15bf53d88bacf1",
	"[\"OT\",\"s01_02b.sob\",8260,5381,\"OT:CHR.LPK/asu08a.elg\",\"portrait_set\"]":"386ffe4b115771a02b58d79f419994743484c51f4c4ee8048a15bf53d88bacf1",
	"[\"OT\",\"s01_04g.sob\",2628,7017,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s01_04g.sob\",3692,7022,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s01_04i.sob\",5240,7296,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s01_04i.sob\",6796,7307,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s01_04o.sob\",2532,7786,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s01_04o.sob\",8456,7814,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s01_06c.sob\",9696,8412,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s01_06d.sob\",14168,8518,\"OT:CHR.LPK/mas01c.elg\",\"portrait_set\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s01_06d.sob\",15148,8525,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s01_06d.sob\",7808,8481,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s01_08c0.sob\",2308,9777,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s01_08c0.sob\",788,9769,\"OT:CHR.LPK/mas01c.elg\",\"portrait_set\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s01_09b.sob\",31452,11264,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s01_09b.sob\",32128,11270,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s01_09b.sob\",41536,11325,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s01_09b.sob\",4928,11107,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s01_09b.sob\",5440,11111,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s01_10b.sob\",10040,12100,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_10b.sob\",10736,12104,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_10b.sob\",12916,12116,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_10b.sob\",13428,12120,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_10b.sob\",14308,12125,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_10b.sob\",15716,12134,\"OT:CHR.LPK/asu04.elg\",\"portrait_set\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_10b.sob\",19484,12156,\"OT:CHR.LPK/asu04.elg\",\"portrait_set\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_10b.sob\",21028,12162,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_10b.sob\",25740,12179,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_10b.sob\",26252,12183,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_10b.sob\",6464,12082,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_10b.sob\",8784,12094,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_10d.sob\",10048,12381,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_10d.sob\",10560,12385,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_10d.sob\",11164,12389,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_10d.sob\",19312,12427,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_10d.sob\",20268,12435,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_10d.sob\",21128,12441,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_10d.sob\",23768,12456,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_10d.sob\",2580,12342,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_10d.sob\",31152,12497,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_10d.sob\",32660,12504,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_10d.sob\",33188,12508,\"OT:CHR.LPK/asu04.elg\",\"portrait_set\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_10d.sob\",33980,12512,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_10d.sob\",4112,12346,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_10d.sob\",6312,12356,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_10d.sob\",8328,12368,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_10d.sob\",8656,12372,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_11a.sob\",9212,13046,\"OT:CHR.LPK/kaz01h.elg\",\"portrait_pose\"]":"48112fb7b15e2afb5299a3090c99dc1ac7f628f0a5eff1c9cad01229e4c59679",
	"[\"OT\",\"s01_12a.sob\",11064,13262,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s01_12a.sob\",11924,13268,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s01_12a.sob\",13356,13276,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s01_12c2.sob\",4596,13857,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s01_13b.sob\",22348,14309,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s01_13b.sob\",25216,14326,\"OT:CHR.LPK/mas01c.elg\",\"portrait_set\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s01_13b.sob\",26192,14332,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s01_14a.sob\",23736,14963,\"OT:CHR.LPK/mas01c.elg\",\"portrait_set\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s01_14a.sob\",24604,14968,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s01_14a.sob\",25392,14973,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s01_14b.sob\",13696,15064,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s01_14b.sob\",15348,15069,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s01_14b.sob\",16200,15074,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s01_14c.sob\",13344,15279,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_14c.sob\",15044,15293,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_14c.sob\",16108,15299,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_14c.sob\",16712,15303,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_14c.sob\",1824,15193,\"OT:CHR.LPK/asu04.elg\",\"portrait_set\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_14c.sob\",21980,15330,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_14c.sob\",2764,15200,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_14c.sob\",3736,15204,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_14c.sob\",5384,15214,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_14c.sob\",6412,15222,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_14c.sob\",6924,15226,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_14c.sob\",9304,15250,\"OT:CHR.LPK/asu04.elg\",\"portrait_set\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_14f2.sob\",10300,15688,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_14f2.sob\",6584,15663,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_14f2.sob\",7188,15668,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_14f2.sob\",7956,15674,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s01_14f2.sob\",8284,15678,\"OT:CHR.LPK/asu04.elg\",\"portrait_pose\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OT\",\"s02_03a.sob\",10740,17897,\"OT:CHR.LPK/yuu02.elg\",\"portrait_pose\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"OT\",\"s02_03a.sob\",12888,17908,\"OT:CHR.LPK/yuu02.elg\",\"portrait_set\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"OT\",\"s02_03a.sob\",14612,17914,\"OT:CHR.LPK/yuu02.elg\",\"portrait_pose\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"OT\",\"s02_03a.sob\",15288,17918,\"OT:CHR.LPK/yuu02.elg\",\"portrait_pose\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"OT\",\"s02_03a.sob\",15800,17922,\"OT:CHR.LPK/yuu02m.elg\",\"portrait_pose\"]":"1abab3f0048672fecbbefd537e23f0f71b51e897d49a83212cb477d5276f09a0",
	"[\"OT\",\"s02_03a.sob\",16824,17930,\"OT:CHR.LPK/yuu02.elg\",\"portrait_pose\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"OT\",\"s02_03a.sob\",18216,17940,\"OT:CHR.LPK/yuu02.elg\",\"portrait_pose\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"OT\",\"s02_03a.sob\",18984,17946,\"OT:CHR.LPK/yuu02.elg\",\"portrait_pose\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"OT\",\"s02_03a.sob\",19496,17950,\"OT:CHR.LPK/yuu02.elg\",\"portrait_pose\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"OT\",\"s02_03a.sob\",20520,17958,\"OT:CHR.LPK/yuu02.elg\",\"portrait_pose\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"OT\",\"s02_03a.sob\",21452,17966,\"OT:CHR.LPK/yuu02m.elg\",\"portrait_pose\"]":"1abab3f0048672fecbbefd537e23f0f71b51e897d49a83212cb477d5276f09a0",
	"[\"OT\",\"s02_03a.sob\",21932,17969,\"OT:CHR.LPK/yuu02m.elg\",\"portrait_pose\"]":"1abab3f0048672fecbbefd537e23f0f71b51e897d49a83212cb477d5276f09a0",
	"[\"OT\",\"s02_03a.sob\",22444,17973,\"OT:CHR.LPK/yuu02.elg\",\"portrait_pose\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"OT\",\"s02_03a.sob\",22864,17976,\"OT:CHR.LPK/yuu02.elg\",\"portrait_pose\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"OT\",\"s02_03a.sob\",26784,17997,\"OT:CHR.LPK/yuu02.elg\",\"portrait_pose\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"OT\",\"s02_03a.sob\",27296,18001,\"OT:CHR.LPK/yuu02.elg\",\"portrait_pose\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"OT\",\"s02_03a.sob\",28012,18007,\"OT:CHR.LPK/yuu02.elg\",\"portrait_pose\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"OT\",\"s02_03a.sob\",31508,18027,\"OT:CHR.LPK/yuu02.elg\",\"portrait_set\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"OT\",\"s02_03a.sob\",3404,17855,\"OT:CHR.LPK/yuu02m.elg\",\"portrait_pose\"]":"1abab3f0048672fecbbefd537e23f0f71b51e897d49a83212cb477d5276f09a0",
	"[\"OT\",\"s02_03a.sob\",5648,17867,\"OT:CHR.LPK/yuu02m.elg\",\"portrait_pose\"]":"1abab3f0048672fecbbefd537e23f0f71b51e897d49a83212cb477d5276f09a0",
	"[\"OT\",\"s02_03a.sob\",6160,17871,\"OT:CHR.LPK/yuu02.elg\",\"portrait_pose\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"OT\",\"s02_03a.sob\",6508,17873,\"OT:CHR.LPK/yuu02m.elg\",\"portrait_pose\"]":"1abab3f0048672fecbbefd537e23f0f71b51e897d49a83212cb477d5276f09a0",
	"[\"OT\",\"s02_03a.sob\",8844,17886,\"OT:CHR.LPK/yuu02.elg\",\"portrait_pose\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"OT\",\"s02_03a.sob\",9672,17893,\"OT:CHR.LPK/yuu02m.elg\",\"portrait_pose\"]":"1abab3f0048672fecbbefd537e23f0f71b51e897d49a83212cb477d5276f09a0",
	"[\"OT\",\"s02_07a1.sob\",11076,22191,\"OT:CHR.LPK/yuu02.elg\",\"portrait_pose\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"OT\",\"s02_07a1.sob\",11332,22193,\"OT:CHR.LPK/yuu02m.elg\",\"portrait_pose\"]":"1abab3f0048672fecbbefd537e23f0f71b51e897d49a83212cb477d5276f09a0",
	"[\"OT\",\"s02_07a1.sob\",12980,22203,\"OT:CHR.LPK/yuu02.elg\",\"portrait_pose\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"OT\",\"s02_07a1.sob\",6612,22160,\"OT:CHR.LPK/yuu02m.elg\",\"portrait_pose\"]":"1abab3f0048672fecbbefd537e23f0f71b51e897d49a83212cb477d5276f09a0",
	"[\"OT\",\"s02_07a1.sob\",7636,22168,\"OT:CHR.LPK/yuu02m.elg\",\"portrait_pose\"]":"1abab3f0048672fecbbefd537e23f0f71b51e897d49a83212cb477d5276f09a0",
	"[\"OT\",\"s02_07a1.sob\",8240,22172,\"OT:CHR.LPK/yuu02.elg\",\"portrait_pose\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"OT\",\"s02_07a1.sob\",8844,22176,\"OT:CHR.LPK/yuu02.elg\",\"portrait_pose\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"OT\",\"s02_07a2.sob\",10164,22289,\"OT:CHR.LPK/yuu02m.elg\",\"portrait_pose\"]":"1abab3f0048672fecbbefd537e23f0f71b51e897d49a83212cb477d5276f09a0",
	"[\"OT\",\"s02_07a2.sob\",5188,22254,\"OT:CHR.LPK/yuu02m.elg\",\"portrait_pose\"]":"1abab3f0048672fecbbefd537e23f0f71b51e897d49a83212cb477d5276f09a0",
	"[\"OT\",\"s02_07a2.sob\",6212,22262,\"OT:CHR.LPK/yuu02m.elg\",\"portrait_pose\"]":"1abab3f0048672fecbbefd537e23f0f71b51e897d49a83212cb477d5276f09a0",
	"[\"OT\",\"s02_07a2.sob\",6816,22266,\"OT:CHR.LPK/yuu02.elg\",\"portrait_pose\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"OT\",\"s02_07a2.sob\",7420,22270,\"OT:CHR.LPK/yuu02.elg\",\"portrait_pose\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"OT\",\"s02_07a2.sob\",8372,22277,\"OT:CHR.LPK/yuu02.elg\",\"portrait_pose\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"OT\",\"s02_07a2.sob\",8420,22278,\"OT:CHR.LPK/yuu02.elg\",\"portrait_set\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"OT\",\"s02_07b.sob\",10424,22385,\"OT:CHR.LPK/yuu02m.elg\",\"portrait_pose\"]":"1abab3f0048672fecbbefd537e23f0f71b51e897d49a83212cb477d5276f09a0",
	"[\"OT\",\"s02_07b.sob\",11488,22389,\"OT:CHR.LPK/yuu02m.elg\",\"portrait_pose\"]":"1abab3f0048672fecbbefd537e23f0f71b51e897d49a83212cb477d5276f09a0",
	"[\"OT\",\"s02_07b.sob\",14624,22409,\"OT:CHR.LPK/yuu02m.elg\",\"portrait_pose\"]":"1abab3f0048672fecbbefd537e23f0f71b51e897d49a83212cb477d5276f09a0",
	"[\"OT\",\"s02_07b.sob\",15412,22414,\"OT:CHR.LPK/yuu02m.elg\",\"portrait_pose\"]":"1abab3f0048672fecbbefd537e23f0f71b51e897d49a83212cb477d5276f09a0",
	"[\"OT\",\"s02_07b.sob\",16620,22422,\"OT:CHR.LPK/yuu02m.elg\",\"portrait_pose\"]":"1abab3f0048672fecbbefd537e23f0f71b51e897d49a83212cb477d5276f09a0",
	"[\"OT\",\"s02_07b.sob\",1872,22327,\"OT:CHR.LPK/yuu02.elg\",\"portrait_pose\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"OT\",\"s02_07b.sob\",4288,22343,\"OT:CHR.LPK/yuu02m.elg\",\"portrait_pose\"]":"1abab3f0048672fecbbefd537e23f0f71b51e897d49a83212cb477d5276f09a0",
	"[\"OT\",\"s02_07b.sob\",6636,22359,\"OT:CHR.LPK/yuu02m.elg\",\"portrait_pose\"]":"1abab3f0048672fecbbefd537e23f0f71b51e897d49a83212cb477d5276f09a0",
	"[\"OT\",\"s02_07b.sob\",7240,22363,\"OT:CHR.LPK/yuu02.elg\",\"portrait_pose\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"OT\",\"s02_07b.sob\",8172,22371,\"OT:CHR.LPK/yuu02m.elg\",\"portrait_pose\"]":"1abab3f0048672fecbbefd537e23f0f71b51e897d49a83212cb477d5276f09a0",
	"[\"OT\",\"s02_07b.sob\",9472,22379,\"OT:CHR.LPK/yuu02m.elg\",\"portrait_pose\"]":"1abab3f0048672fecbbefd537e23f0f71b51e897d49a83212cb477d5276f09a0",
	"[\"OT\",\"s02_11c.sob\",11604,25093,\"OT:CHR.LPK/yuu02.elg\",\"portrait_pose\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"OT\",\"s02_11c.sob\",13236,25104,\"OT:CHR.LPK/yuu02.elg\",\"portrait_set\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"OT\",\"s02_11c.sob\",14356,25112,\"OT:CHR.LPK/yuu02.elg\",\"portrait_pose\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"OT\",\"s02_11c.sob\",17920,25138,\"OT:CHR.LPK/yuu02.elg\",\"portrait_pose\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"OT\",\"s02_12a.sob\",12664,25265,\"OT:CHR.LPK/yuu02m.elg\",\"portrait_set\"]":"1abab3f0048672fecbbefd537e23f0f71b51e897d49a83212cb477d5276f09a0",
	"[\"OT\",\"s02_16a.sob\",1256,28648,\"OT:CHR.LPK/yuu02.elg\",\"portrait_pose\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"OT\",\"s02_16a.sob\",1768,28652,\"OT:CHR.LPK/yuu02m.elg\",\"portrait_pose\"]":"1abab3f0048672fecbbefd537e23f0f71b51e897d49a83212cb477d5276f09a0",
	"[\"OT\",\"s02_16a.sob\",2884,28660,\"OT:CHR.LPK/yuu02.elg\",\"portrait_pose\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"OT\",\"s02_16a.sob\",3396,28664,\"OT:CHR.LPK/yuu02.elg\",\"portrait_pose\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"OT\",\"s02_16a.sob\",4532,28670,\"OT:CHR.LPK/yuu02.elg\",\"portrait_pose\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"OT\",\"s02_16a.sob\",5044,28674,\"OT:CHR.LPK/yuu02.elg\",\"portrait_pose\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"OT\",\"s02_16a.sob\",5668,28678,\"OT:CHR.LPK/yuu02m.elg\",\"portrait_pose\"]":"1abab3f0048672fecbbefd537e23f0f71b51e897d49a83212cb477d5276f09a0",
	"[\"OT\",\"s04_01c2.sob\",2120,47346,\"OT:CHR.LPK/asu03g.elg\",\"portrait_set\"]":"a18533af81becacd23f00aae5d4808b247bab9bd1d4d5c4d47dd721f49c0b262",
	"[\"OT\",\"s04_01c2.sob\",3068,47350,\"OT:CHR.LPK/asu03g.elg\",\"portrait_set\"]":"a18533af81becacd23f00aae5d4808b247bab9bd1d4d5c4d47dd721f49c0b262",
	"[\"OT\",\"s04_01c2.sob\",5284,47360,\"OT:CHR.LPK/asu03g.elg\",\"portrait_set\"]":"a18533af81becacd23f00aae5d4808b247bab9bd1d4d5c4d47dd721f49c0b262",
	"[\"OT\",\"s04_01c2.sob\",6140,47365,\"OT:CHR.LPK/asu03g.elg\",\"portrait_set\"]":"a18533af81becacd23f00aae5d4808b247bab9bd1d4d5c4d47dd721f49c0b262",
	"[\"OT\",\"s04_01c2.sob\",7608,47373,\"OT:CHR.LPK/asu03g.elg\",\"portrait_set\"]":"a18533af81becacd23f00aae5d4808b247bab9bd1d4d5c4d47dd721f49c0b262",
	"[\"OT\",\"s04_01c2.sob\",8892,47381,\"OT:CHR.LPK/asu03g.elg\",\"portrait_set\"]":"a18533af81becacd23f00aae5d4808b247bab9bd1d4d5c4d47dd721f49c0b262",
	"[\"OT\",\"s04_01c2.sob\",9840,47386,\"OT:CHR.LPK/asu03g.elg\",\"portrait_set\"]":"a18533af81becacd23f00aae5d4808b247bab9bd1d4d5c4d47dd721f49c0b262",
	"[\"OT\",\"s04_08b.sob\",10860,51665,\"OT:CHR.LPK/mas01c.elg\",\"portrait_set\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s04_08b.sob\",26656,51734,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s04_09a.sob\",38840,52067,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s04_09a.sob\",39352,52071,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s04_09a.sob\",40788,52078,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s04_10a.sob\",21400,52424,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s04_10a.sob\",22424,52432,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s04_16b.sob\",7276,54330,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s04_17b.sob\",1560,54615,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s04_21a.sob\",16332,56216,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s04_21a.sob\",17744,56223,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OT\",\"s04_21a.sob\",18532,56228,\"OT:CHR.LPK/mas01c.elg\",\"portrait_pose\"]":"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6",
	"[\"OTA\",\"11_5b\",\"tob:10052\",62985,\"ota:chr.lpk:asu04.elg\",\"portrait_image\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OTA\",\"11_5b\",\"tob:10797\",62995,\"ota:chr.lpk:asu04.elg\",\"portrait_image\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OTA\",\"11_5b\",\"tob:13593\",63016,\"ota:chr.lpk:asu04.elg\",\"foreground_image\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OTA\",\"11_5b\",\"tob:14687\",63026,\"ota:chr.lpk:asu04.elg\",\"portrait_image\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OTA\",\"11_5b\",\"tob:15942\",63038,\"ota:chr.lpk:asu04.elg\",\"portrait_image\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OTA\",\"11_5b\",\"tob:18164\",63054,\"ota:chr.lpk:asu04.elg\",\"portrait_image\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OTA\",\"11_5b\",\"tob:18897\",63062,\"ota:chr.lpk:asu04.elg\",\"portrait_image\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OTA\",\"11_5b\",\"tob:2085\",62905,\"ota:chr.lpk:asu03g.elg\",\"foreground_image\"]":"a18533af81becacd23f00aae5d4808b247bab9bd1d4d5c4d47dd721f49c0b262",
	"[\"OTA\",\"11_5b\",\"tob:4244\",62926,\"ota:chr.lpk:asu04.elg\",\"foreground_image\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OTA\",\"11_5b\",\"tob:7974\",62961,\"ota:chr.lpk:asu04.elg\",\"portrait_image\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OTA\",\"11_5b\",\"tob:9006\",62974,\"ota:chr.lpk:asu04.elg\",\"portrait_image\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OTA\",\"11_5c\",\"tob:11256\",63259,\"ota:chr.lpk:asu04.elg\",\"portrait_image\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OTA\",\"11_5c\",\"tob:12217\",63267,\"ota:chr.lpk:asu04.elg\",\"portrait_image\"]":"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064",
	"[\"OTA\",\"22_2e\",\"tob:13309\",75392,\"ota:chr.lpk:asu03g.elg\",\"portrait_image\"]":"a18533af81becacd23f00aae5d4808b247bab9bd1d4d5c4d47dd721f49c0b262",
	"[\"OTA\",\"24_5c\",\"tob:7117\",79805,\"ota:chr.lpk:kaz01h.elg\",\"portrait_image\"]":"48112fb7b15e2afb5299a3090c99dc1ac7f628f0a5eff1c9cad01229e4c59679",
	"[\"OTA\",\"41_2\",\"tob:13497\",80681,\"ota:chr.lpk:asu03g.elg\",\"portrait_image\"]":"a18533af81becacd23f00aae5d4808b247bab9bd1d4d5c4d47dd721f49c0b262",
	"[\"OTA\",\"41_3\",\"tob:2556\",80713,\"ota:chr.lpk:asu03g.elg\",\"portrait_image\"]":"a18533af81becacd23f00aae5d4808b247bab9bd1d4d5c4d47dd721f49c0b262",
	"[\"OTA\",\"41_4\",\"tob:26149\",80989,\"ota:chr.lpk:kaz01h.elg\",\"foreground_image\"]":"48112fb7b15e2afb5299a3090c99dc1ac7f628f0a5eff1c9cad01229e4c59679",
	"[\"Prelude\",\"02_02a.sob\",[\"CODE\",36524],null,\"Prelude:CHR.LPK/eri01b.elg\",\"character_image\"]":"21f34f96d5f6de67a1372e1d2c1b7ae9c6b2331f3e02a40972bd9efbfa242460",
	"[\"Prelude\",\"02_02a.sob\",[\"CODE\",38232],null,\"Prelude:CHR.LPK/eri01b.elg\",\"character_image\"]":"21f34f96d5f6de67a1372e1d2c1b7ae9c6b2331f3e02a40972bd9efbfa242460",
	"[\"Prelude\",\"02_02a.sob\",[\"CODE\",38996],null,\"Prelude:CHR.LPK/eri01b.elg\",\"character_image\"]":"21f34f96d5f6de67a1372e1d2c1b7ae9c6b2331f3e02a40972bd9efbfa242460",
	"[\"Prelude\",\"02_02a.sob\",[\"CODE\",40436],null,\"Prelude:CHR.LPK/eri01b.elg\",\"character_image\"]":"21f34f96d5f6de67a1372e1d2c1b7ae9c6b2331f3e02a40972bd9efbfa242460",
	"[\"Prelude\",\"02_02a.sob\",[\"CODE\",40984],null,\"Prelude:CHR.LPK/eri01b.elg\",\"character_image\"]":"21f34f96d5f6de67a1372e1d2c1b7ae9c6b2331f3e02a40972bd9efbfa242460",
	"[\"Prelude\",\"02_02a.sob\",[\"CODE\",43620],null,\"Prelude:CHR.LPK/eri01b.elg\",\"character_image\"]":"21f34f96d5f6de67a1372e1d2c1b7ae9c6b2331f3e02a40972bd9efbfa242460",
	"[\"Prelude\",\"02_03a.sob\",[\"CODE\",11796],null,\"Prelude:CHR.LPK/yuu02.elg\",\"character_image\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"Prelude\",\"02_03a.sob\",[\"CODE\",13520],null,\"Prelude:CHR.LPK/yuu02.elg\",\"character_image\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"Prelude\",\"02_03a.sob\",[\"CODE\",14164],null,\"Prelude:CHR.LPK/yuu02.elg\",\"character_image\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"Prelude\",\"02_03a.sob\",[\"CODE\",14644],null,\"Prelude:CHR.LPK/yuu02m.elg\",\"character_image\"]":"1abab3f0048672fecbbefd537e23f0f71b51e897d49a83212cb477d5276f09a0",
	"[\"Prelude\",\"02_03a.sob\",[\"CODE\",15604],null,\"Prelude:CHR.LPK/yuu02.elg\",\"character_image\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"Prelude\",\"02_03a.sob\",[\"CODE\",16932],null,\"Prelude:CHR.LPK/yuu02.elg\",\"character_image\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"Prelude\",\"02_03a.sob\",[\"CODE\",17652],null,\"Prelude:CHR.LPK/yuu02.elg\",\"character_image\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"Prelude\",\"02_03a.sob\",[\"CODE\",18132],null,\"Prelude:CHR.LPK/yuu02.elg\",\"character_image\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"Prelude\",\"02_03a.sob\",[\"CODE\",19092],null,\"Prelude:CHR.LPK/yuu02.elg\",\"character_image\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"Prelude\",\"02_03a.sob\",[\"CODE\",19960],null,\"Prelude:CHR.LPK/yuu02m.elg\",\"character_image\"]":"1abab3f0048672fecbbefd537e23f0f71b51e897d49a83212cb477d5276f09a0",
	"[\"Prelude\",\"02_03a.sob\",[\"CODE\",20416],null,\"Prelude:CHR.LPK/yuu02.elg\",\"character_image\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"Prelude\",\"02_03a.sob\",[\"CODE\",21084],null,\"Prelude:CHR.LPK/yuu02.elg\",\"character_image\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"Prelude\",\"02_03a.sob\",[\"CODE\",21472],null,\"Prelude:CHR.LPK/yuu02.elg\",\"character_image\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"Prelude\",\"02_03a.sob\",[\"CODE\",22264],null,\"Prelude:CHR.LPK/yuu02.elg\",\"character_image\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"Prelude\",\"02_03a.sob\",[\"CODE\",22652],null,\"Prelude:CHR.LPK/yuu02.elg\",\"character_image\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"Prelude\",\"02_03a.sob\",[\"CODE\",24684],null,\"Prelude:CHR.LPK/yuu02.elg\",\"character_image\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"Prelude\",\"02_03a.sob\",[\"CODE\",25164],null,\"Prelude:CHR.LPK/yuu02.elg\",\"character_image\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"Prelude\",\"02_03a.sob\",[\"CODE\",26012],null,\"Prelude:CHR.LPK/yuu02.elg\",\"character_image\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"Prelude\",\"02_03a.sob\",[\"CODE\",2640],null,\"Prelude:CHR.LPK/yuu02m.elg\",\"character_image\"]":"1abab3f0048672fecbbefd537e23f0f71b51e897d49a83212cb477d5276f09a0",
	"[\"Prelude\",\"02_03a.sob\",[\"CODE\",29572],null,\"Prelude:CHR.LPK/yuu02.elg\",\"character_image\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"Prelude\",\"02_03a.sob\",[\"CODE\",4788],null,\"Prelude:CHR.LPK/yuu02m.elg\",\"character_image\"]":"1abab3f0048672fecbbefd537e23f0f71b51e897d49a83212cb477d5276f09a0",
	"[\"Prelude\",\"02_03a.sob\",[\"CODE\",5268],null,\"Prelude:CHR.LPK/yuu02.elg\",\"character_image\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"Prelude\",\"02_03a.sob\",[\"CODE\",5600],null,\"Prelude:CHR.LPK/yuu02m.elg\",\"character_image\"]":"1abab3f0048672fecbbefd537e23f0f71b51e897d49a83212cb477d5276f09a0",
	"[\"Prelude\",\"02_03a.sob\",[\"CODE\",7840],null,\"Prelude:CHR.LPK/yuu02.elg\",\"character_image\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"Prelude\",\"02_03a.sob\",[\"CODE\",8628],null,\"Prelude:CHR.LPK/yuu02m.elg\",\"character_image\"]":"1abab3f0048672fecbbefd537e23f0f71b51e897d49a83212cb477d5276f09a0",
	"[\"Prelude\",\"02_03a.sob\",[\"CODE\",9664],null,\"Prelude:CHR.LPK/yuu02.elg\",\"character_image\"]":"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0",
	"[\"Prelude\",\"02_03e.sob\",[\"CODE\",21124],null,\"Prelude:CHR.LPK/eri01b.elg\",\"character_image\"]":"21f34f96d5f6de67a1372e1d2c1b7ae9c6b2331f3e02a40972bd9efbfa242460",
	"[\"Prelude\",\"02_03j.sob\",[\"CODE\",7948],null,\"Prelude:CHR.LPK/hiy03f.elg\",\"character_image\"]":"c19ff0f1e2db7372d62c39c8bee14d5274bc982263cb975d495015d866af9b7e",
	"[\"Prelude\",\"p04_01b.sob\",[\"CODE\",28636],null,\"Prelude:CHR.LPK/eri01b.elg\",\"character_image\"]":"21f34f96d5f6de67a1372e1d2c1b7ae9c6b2331f3e02a40972bd9efbfa242460",
	"[\"Prelude\",\"p04_01b.sob\",[\"CODE\",30496],null,\"Prelude:CHR.LPK/eri01b.elg\",\"character_image\"]":"21f34f96d5f6de67a1372e1d2c1b7ae9c6b2331f3e02a40972bd9efbfa242460",
	"[\"Prelude\",\"p04_01c.sob\",[\"CODE\",8308],null,\"Prelude:CHR.LPK/eri01b.elg\",\"character_image\"]":"21f34f96d5f6de67a1372e1d2c1b7ae9c6b2331f3e02a40972bd9efbfa242460",
}
const _SHARED_VIEWS := {
	"1abab3f0048672fecbbefd537e23f0f71b51e897d49a83212cb477d5276f09a0":{"main":"f1ca97529846c9886eb257d95f0ead40d2bf9ebf083d6458170ffb7108c4554f","box":[878,795,1539,1300],"size":[371,607],"origin":[202,-7],"hd":[2226,3642],"patch":"48b51fc511e61bbff17558c8c548d841a7a23017a8aa6d340bbe241d743467ab"},
	"21f34f96d5f6de67a1372e1d2c1b7ae9c6b2331f3e02a40972bd9efbfa242460":{"main":"2f50ee279ff19b13aa67163c97e9701ffc2f0d200df627e451b26c0d3668a245","box":[198,107,327,216],"size":[440,575],"origin":[137,25],"hd":[1936,2530]},
	"386ffe4b115771a02b58d79f419994743484c51f4c4ee8048a15bf53d88bacf1":{"main":"b08e8f75bfcbab10a81b8a0cf801019850c00b26811eb50997affaa2bb8ee17f","box":[170,81,292,184],"size":[473,541],"origin":[172,59],"hd":[2365,2705]},
	"48112fb7b15e2afb5299a3090c99dc1ac7f628f0a5eff1c9cad01229e4c59679":{"main":"0b107c6bd172fcd033b8aadcf286a45ecdba2ee7029c8b51ef5159820de529af","box":[123,81,231,201],"size":[321,585],"origin":[224,15],"hd":[1926,3510]},
	"772d1ee7bea86cc587ba1728b79a5f265c40fcac89ea152d2f3e773a9b8a89c0":{"main":"4e2621ecadc05b28490636d191731ae5116bfb28d6c10a9daa71d66c56d09ebb","box":[999,755,1642,1267],"size":[373,607],"origin":[183,-7],"hd":[2238,3642],"patch":"4e3471bda65e532bc3840bbaed3a61ffe35c3d492a6b65eb5465f013bb032a22"},
	"a18533af81becacd23f00aae5d4808b247bab9bd1d4d5c4d47dd721f49c0b262":{"main":"863b7b6b947a36312882d2f41e04e5ed6760cca0b082aabe3a8cf263c0f39d77","box":[145,79,282,188],"size":[444,542],"origin":[185,58],"hd":[1998,2439]},
	"c19ff0f1e2db7372d62c39c8bee14d5274bc982263cb975d495015d866af9b7e":{"main":"4217e23de8d4907811cf0d452f2c0e9aa22e859fdadebe21fe046f4499a8560b","box":[303,209,340,285],"size":[394,547],"origin":[176,53],"hd":[1970,2735]},
	"c3ff9aba7d65efab05951dd82d2ac08d118731f3e7f1d5d4a25045ab114cc4b6":{"main":"0a68ab4dc3e6b6fc4446024063be23e3446682077cdd0ff6bb2460ac74e9221e","box":[141,112,286,213],"size":[443,581],"origin":[179,19],"hd":[2215,2905]},
	"f17b6067985bab6bd8adf08dccaf808cd33673507d0165eaf76cb3cb8f648064":{"main":"c56417458317e395de85ac2b7412cee03a934abbaecb43d96ab82379384e0f41","box":[144,79,282,184],"size":[444,542],"origin":[185,58],"hd":[1998,2439]},
}
const _SHARED_LIBRARY := "0f17c30a466145d3c605b738487e63d7b6fdb126287b94b7cda88bf4103d861d"
var _shared_view_cache: Dictionary = {}


func _shared_portrait(request: Dictionary, sha: String, geometry: Dictionary, original: Texture2D) -> Texture2D:
	if original == null or picture_library_sha256() != _SHARED_LIBRARY:
		return original
	var key := PcNative._key(request)
	if _SHARED_SCENES.get(key, "") != sha or not _SHARED_VIEWS.has(sha):
		return original
	var spec: Dictionary = _SHARED_VIEWS[sha]
	if not PcNative._matches_pair(geometry.get("native_origin"),spec.origin) \
			or not PcNative._matches_pair(geometry.get("native_size"),spec.size) \
			or original.get_size() != PcNative._point(spec.size):
		return original
	var prior: WeakRef = _shared_view_cache.get(sha)
	if prior != null:
		var live: Texture2D = prior.get_ref()
		if live != null and live._original() == original:
			return live
	var main: Dictionary = _pictures.canonical_part(spec.main)
	if main.is_empty():
		return original
	var full: Texture2D
	var patches: Array[Dictionary] = []
	if spec.has("patch"):
		var patch: Dictionary = _pictures.canonical_part(spec.patch)
		if patch.is_empty():
			return original
		full = picture_parts_texture({"base":main,"patch":patch},"replace_rgba",spec.box)
	else:
		full = picture_parts_texture({"main":main},"file")
		# The patch is a window of the exact source image. Neither resample
		# nor store a cropped copy. It replaces, never overlays, the body.
		var box := PcNative._rect(spec.box)
		patches.append({"texture":original,"rect":box,"source":box})
	if full == null or full.get_size() != PcNative._point(spec.hd):
		return original
	var loader := func() -> Texture2D: return original
	var mapped := PcNative.MappedTexture.new(Vector2i(original.get_size()),full,
		Rect2(Vector2.ZERO,full.get_size()),patches,loader)
	mapped.shared_extent = full.get_size()
	_shared_view_cache[sha] = weakref(mapped)
	return mapped


func prelude_pc_portrait(request: Dictionary, original_sha: String, geometry: Dictionary, original_loader: Callable) -> Texture2D:
	var origin: Variant = geometry.get("native_origin")
	var size: Variant = geometry.get("native_size")
	var receipt := _pc_portraits.admitted(request, original_sha, origin, size)
	if receipt.is_empty() and _SHARED_VIEWS.has(original_sha) and _SHARED_SCENES.has(PcNative._key(request)):
		return Reuse.display(_pictures,request,_shared_portrait(request,original_sha,geometry,original_loader.call()))
	var standard := _pc_portraits.ordinary_texture(self, receipt, request, original_sha, origin, size, original_loader)
	if standard == null and receipt.is_empty() and not Reuse.ticket(request).is_empty():
		var current: Texture2D = original_loader.call()
		var shown := Reuse.display(_pictures,request,current)
		return shown if shown != current else null
	return Reuse.display(_pictures,request,standard)


func ota_ban_source_pixels(asset: Dictionary) -> Texture2D:
	var request: Variant = asset.get("image_selection_request")
	var file: String = asset.get("files", {}).get("main", "")
	if not request is Dictionary or not asset.get(PcNative.MARKER) is Dictionary \
			or not OtaBan.matches(request,file.get_file().get_basename()):
		return null
	return texture(asset, {"pc_original_pixels": true})


func restore_miy_source_actor(asset: Dictionary, source_reference: Dictionary) -> Dictionary:
	if not MiyNative.legacy_matches(asset, source_reference):
		return asset
	var actual_source: String = source_reference.source
	var exact: Variant = asset.get("image_selection_request")
	if exact == null and asset.has(PcNative.MARKER) and asset.get("pc_restored_miy_view") is Dictionary:
		return asset
	if exact != null and (not exact is Dictionary or exact.get("source") != actual_source \
			or not MiyNative.may_use(exact,MiyNative.SHA)):
		return asset
	# Save-era receipts remain the stored witnesses. The normal texture path
	# validates their exact historical tuple before exposing the view.
	if asset.has(PcNative.MARKER) and exact is Dictionary:
		return asset
	var pool: Array[Dictionary] = []
	# An actual persisted original request always wins. The representative
	# acts only as an art lookup for older typed actor snapshots.
	if exact is Dictionary:
		if source_reference.has("miy_bitmap_site") and (exact.get("site") != source_reference.miy_bitmap_site \
				or exact.get("scene") != source_reference.scene):
			return asset
		pool.append(exact)
	else:
		if actual_source == "OTA" and not source_reference.has("miy_bitmap_site"):
			return asset
		pool = _pc_portraits.miy_legacy_requests(actual_source, source_reference.scene, source_reference.get("miy_bitmap_site"))
	for probe: Dictionary in pool:
		var descriptor := admit_pc_portrait(asset.merged({"asset_key":probe.asset_key}), probe)
		if not descriptor.get(PcNative.MARKER) is Dictionary:
			continue
		if exact == null:
			descriptor.erase("image_selection_request")
		descriptor["pc_restored_miy_view"] = probe
		return descriptor
	return asset


func restore_miy_stage(value: Dictionary, source_reference: Dictionary) -> Dictionary:
	if source_reference.get("source") not in ["OT","OTR"] or not source_reference.get("scene") is String:
		return value
	var scope: Dictionary = value.get("ot_stage_scope", {})
	var same_09b_owner := _asu02g_09b_bookmark_owner(scope, source_reference)
	var stage := _restore_ban_bookmark_page(_restore_miy_actor_page(value, source_reference, same_09b_owner), scope, source_reference)
	var chapter: Variant = stage.get("chapter01")
	if chapter is Dictionary:
		var pages: Dictionary = chapter.duplicate(false)
		for name: String in ["pending", "prior"]:
			if pages.get(name) is Dictionary:
				pages[name] = _restore_ban_bookmark_page(_restore_miy_actor_page(pages[name], source_reference, same_09b_owner), scope, source_reference)
		stage = stage.merged({"chapter01": pages}, true)
	var native: Variant = stage.get("ot_approx_stage")
	if source_reference.source == "OT" and native is Dictionary and native.get("scope") == stage.get("ot_stage_scope") \
			and native.get("scope", {}).get("source") == "OT" and native.get("schema") == "wingless-ot-approx-stage-state/1":
		stage = stage.merged({"ot_approx_stage": _restore_miy_actor_host(native, source_reference, same_09b_owner)}, true)
	return stage


func _restore_ban_bookmark_page(page: Dictionary, scope: Dictionary, reference: Dictionary) -> Dictionary:
	var layer := OtrPcPortraits.old_ban_layer(page, scope, reference)
	if layer.is_empty():
		return page
	var lookup := JSON.parse_string(JSON.stringify(OtrPcPortraits.BAN_VIEW)) as Dictionary
	var asset := admit_pc_portrait(layer.asset.merged({"asset_key": lookup.asset_key}), lookup)
	if not asset.has(PcNative.MARKER):
		return page
	# This witness identifies the drawing only. The old bookmark had no original actor call.
	asset.erase("image_selection_request")
	asset[OtrPcPortraits.BAN_BOOKMARK_VIEW] = lookup
	return page.merged({"layers":page.layers.merged({"2":layer.merged({"asset":asset}, true)}, true)}, true)


# The pre-PC-sidecar OT bookmark already attests this source bitmap. Only
# its own saved scene/pair can acquire the current drawable receipt.
const ASU02G_09B_SHA := "76259d0038e01d026ee1dfb12454881ee9392464886ae99887acc73b7991fb7d"
const ASU02G_09B_ORIGINAL := {
	"source":"OT", "scene":"s01_09b.sob", "asset_key":"OT:CHR.LPK/asu02g.elg",
	"role":"portrait_pose", "site":25924.0, "use_id":11226.0,
}


static func _asu02g_09b_bookmark_owner(scope: Variant, reference: Dictionary) -> bool:
	if not scope is Dictionary:
		return false
	var visit: Variant = scope.get("visit_id")
	return (reference.get("source") == "OT" and reference.get("scene") == ASU02G_09B_ORIGINAL.scene
		and scope.get("source") == "OT" and scope.get("scene") == reference.get("scene")
		and visit is String and not visit.is_empty() and visit == reference.get("visit_id"))


static func _asu02g_09b_finite_number(value: Variant) -> bool:
	return (value is int or value is float) and is_finite(float(value))


static func _asu02g_09b_finite_position(value: Variant) -> bool:
	return (value is Array and value.size() == 2
		and _asu02g_09b_finite_number(value[0]) and _asu02g_09b_finite_number(value[1]))


static func _asu02g_09b_saved_layer_extent(layer: Dictionary) -> bool:
	var rect: Variant = layer.get("rect")
	return (MiyNative.pair(layer.get("canvas"), Vector2i(800, 600))
		and rect is Array and rect.size() == 4
		and _asu02g_09b_finite_number(rect[0]) and _asu02g_09b_finite_number(rect[1])
		and _asu02g_09b_finite_number(rect[2]) and _asu02g_09b_finite_number(rect[3])
		and rect[2] == 473 and rect[3] == 541)


func _restore_asu02g_09b_bookmark_bitmap(asset: Dictionary) -> Dictionary:
	if (asset.has(PcNative.MARKER) or asset.get(Pictures.MARKER) != true
			or asset.get("asset_key") != ASU02G_09B_ORIGINAL.asset_key or asset.get("operation") != "file"):
		return asset
	var request: Variant = asset.get("image_selection_request")
	if (not request is Dictionary or request.size() != ASU02G_09B_ORIGINAL.size()
			or request.get("source") != "OT" or request.get("scene") != ASU02G_09B_ORIGINAL.scene
			or request.get("role") != "portrait_pose" or request.get("asset_key") != ASU02G_09B_ORIGINAL.asset_key
			or request.get("site") != ASU02G_09B_ORIGINAL.site or request.get("use_id") != ASU02G_09B_ORIGINAL.use_id):
		return asset
	var files: Variant = asset.get("files")
	var geo: Variant = asset.get("geometry")
	if (not files is Dictionary or files.size() != 1 or files.get("main") != "res://media/76/" + ASU02G_09B_SHA + ".png"
			or not geo is Dictionary or not MiyNative.pair(geo.get("native_origin"), Vector2i(172, 59))
			or not MiyNative.pair(geo.get("native_size"), Vector2i(473, 541)) or not MiyNative.pair(geo.get("raster_size"), Vector2i(473, 541))):
		return asset
	var elg: Variant = geo.get("native_bindings")
	if (not elg is Dictionary or elg.get("elg_bpp") != 32 or elg.get("elg_type") != 1
			or elg.get("elg_offset_x") != 172 or elg.get("elg_offset_y") != 59):
		return asset
	return admit_pc_portrait(asset, request)


func _restore_miy_actor_page(page: Dictionary, reference: Dictionary, same_09b_owner: bool) -> Dictionary:
	var layers: Variant = page.get("layers")
	if not layers is Dictionary:
		return page
	var updated: Dictionary = {}
	for slot: Variant in layers:
		var layer: Variant = layers[slot]
		if not layer is Dictionary or not layer.get("asset") is Dictionary \
				or not layer.get("rect") is Array or layer.rect.size() != 4 \
				or not MiyNative.pair(layer.get("canvas"), Vector2i(800,600)):
			continue
		var replacement := restore_miy_source_actor(layer.asset, reference)
		if same_09b_owner and _asu02g_09b_saved_layer_extent(layer):
			replacement = _restore_asu02g_09b_bookmark_bitmap(replacement)
		if not is_same(layer.asset, replacement):
			updated[slot] = layer.merged({"asset": replacement}, true)
	return page.merged({"layers": layers.merged(updated, true)}, true) if not updated.is_empty() else page


func _restore_miy_actor_host(host: Dictionary, reference: Dictionary, same_09b_owner: bool) -> Dictionary:
	var restored := host.duplicate(false)
	var assets: Dictionary = host.get("assets", {}).duplicate(false)
	var exact_09b_slots := {}
	for page: Dictionary in host.get("model", {}).get("physical", []):
		for slot: Dictionary in page.get("slots", []):
			var key: String = slot.get("asset_key", "")
			if slot.get("occupied") == true and key.get_slice("@", 0) in ["MIY02A", MiyNative.KEYS.OT] \
					and assets.get(key) is Dictionary \
					and MiyNative.pair(slot.get("native_size"), Vector2i(381,557)) \
					and MiyNative.pair(slot.get("native_origin"), Vector2i(216,43)):
				assets[key] = restore_miy_source_actor(assets[key], reference)
			if same_09b_owner and slot.get("occupied") == true and key.get_slice("@", 0) == "ASU02G" and assets.get(key) is Dictionary:
				exact_09b_slots[key] = (exact_09b_slots.get(key, true)
					and MiyNative.pair(slot.get("native_size"), Vector2i(473, 541))
					and MiyNative.pair(slot.get("native_origin"), Vector2i(172, 59))
					and _asu02g_09b_finite_position(slot.get("position")))
	for key: String in exact_09b_slots:
		if exact_09b_slots[key]:
			assets[key] = _restore_asu02g_09b_bookmark_bitmap(assets[key])
	restored["assets"] = assets
	var extras: Array = host.get("extra_layers", []).duplicate(false)
	for i in extras.size():
		if extras[i] is Dictionary:
			extras[i] = _restore_miy_actor_page({"layers": extras[i]}, reference, same_09b_owner).layers
	restored["extra_layers"] = extras
	var transition: Dictionary = host.get("transition", {}).duplicate(false)
	var active: Dictionary = transition.get("active", {}).duplicate(false)
	for key: String in ["old_frame", "new_frame"]:
		if active.get(key) is Dictionary:
			active[key] = _restore_miy_actor_page(active[key], reference, same_09b_owner and _asu02g_09b_bookmark_owner(active.get("scope"), reference))
	if transition.has("active"):
		transition["active"] = active
	restored["transition"] = transition
	return restored


func pc_miy_source_pixels(asset: Dictionary) -> Texture2D:
	var request := _pc_picture_request(asset)
	var file: String = asset.get("files", {}).get("main", "")
	if not asset.get(PcNative.MARKER) is Dictionary or not MiyNative.may_use(request, file.get_file().get_basename()):
		return null
	return texture(asset, {"pc_original_pixels": true})


func pc_five_source_pixels(asset: Dictionary) -> Texture2D:
	var receipt: Variant = asset.get(PcNative.MARKER)
	var uri: Variant = asset.get("files", {}).get("main")
	if not receipt is Dictionary or not uri is String or not FivePcEffects.matches(receipt, uri.get_file().get_basename()):
		return null
	return texture(asset, {"pc_original_pixels": true})


func _pc_source_loader(selection: Dictionary) -> Callable:
	var owner: WeakRef = weakref(self)
	return func() -> Texture2D:
		var holder: RefCounted = owner.get_ref()
		return holder.picture_selection_texture(selection) if holder != null else null


static func _pc_picture_request(asset: Dictionary) -> Dictionary:
	var recorded: Variant = asset.get("image_selection_request")
	if recorded is Dictionary:
		return recorded
	var ban := OtrPcPortraits.bookmark_view(asset)
	if not ban.is_empty():
		return ban
	var otr := OtrPcPortraits.otr_bookmark_view(asset)
	if not otr.is_empty():
		return otr
	var representative: Variant = asset.get("pc_restored_miy_view")
	return representative if representative is Dictionary and MiyNative.may_use(representative,
		str(asset.get("files",{}).get("main","")).get_file().get_basename()) else {}


# The original canvas and CPU readers still receive the filtered image.
# Only a registered portrait can ask for its exact input before the tone.
# Keep a weak reference; do not add a second cache of full-size textures.
func _tone_source(asset: Dictionary, original: Texture2D, stamp: String) -> Callable:
	var owner: WeakRef = weakref(self)
	var held: WeakRef = weakref(original)
	var record := asset.duplicate(true)
	return func() -> Texture2D:
		var resident: Texture2D = held.get_ref()
		if resident != null:
			return resident
		var holder: RefCounted = owner.get_ref()
		return holder._picture_input(record,{},stamp) if holder != null else null


func texture(asset: Dictionary, picture_context: Dictionary = {}) -> Texture2D:
	return _picture_input(asset,picture_context,"")


func _picture_input(asset: Dictionary, picture_context: Dictionary, expected: String) -> Texture2D:
	if asset.has(np_original_expression.LEGACY_MARKER):
		return np_original_expression.legacy_texture(asset)
	if np_original_expression.owns_old_file(asset):
		return null
	if asset.has(ProductActor.MARKER):
		return ProductActor.texture(self, asset) if picture_library_sha256() in AKI02_COMPATIBLE_LIBRARIES else null
	var result: Texture2D
	var geometry: Dictionary = asset.get("geometry", {})
	var request := _pc_picture_request(asset)
	if not request.is_empty():
		var selected := _pictures.selection(request, {"original_site_admitted": true}.merged(picture_context, true))
		if not selected.is_empty():
			var receipt: Variant = asset.get(PcNative.MARKER)
			var parts: Array = selected.get("rendition", {}).get("parts", [])
			if (receipt is Dictionary and request.get("asset_key") == asset.get("asset_key")
					and selected.get("rendition", {}).get("operation") == "file" and parts.size() == 1):
				var has_tone := asset.has("ot_portrait_effect_word")
				var original_pixels: bool = has_tone or picture_context.get("pc_original_pixels", false) == true
				var five := FivePcEffects.matches(receipt, parts[0].sha256)
				var canvas_tone: bool = picture_context.get("pc_five_canvas_filter") == true and (
					(five and FivePcEffects.canvas_word(asset) > 0) or
					(MiyNative.may_use(request, parts[0].sha256) and PcNative.MappedTexture.view_word(asset) > 0))
				var scoped_source := five or MiyNative.may_use(request, parts[0].sha256) \
					or (not has_tone and OtaBan.matches(request, parts[0].sha256))
				if not original_pixels or scoped_source:
					var standard := _pc_portraits.ordinary_texture(self, receipt, request, parts[0].sha256,
						geometry.get("native_origin"), geometry.get("native_size"), _pc_source_loader(selected))
					if standard != null:
						if not original_pixels or canvas_tone:
							return Reuse.display(_pictures,request,standard)
						result = standard._original()
						if not has_tone:
							return result
				if five and result == null:
					return null
			if result == null:
				result = _pictures.texture_for(selected)
			if result == null:
				return null
	if asset.get(Pictures.MARKER) == true and (result == null or request.get("source") != "OT"
			or request.get("asset_key") != asset.get("asset_key")):
		return null
	var files: Dictionary = asset.get("files", {})
	var operation: String = asset.get("operation", "file")
	var uri: String = files.get("main", files.get("base", files.get("master", "")))
	if result != null and operation == "file" and files.size() == 1 and files.has("main") \
			and request.get("asset_key") in PcNative.MappedTexture._DISPLAY_KEYS \
			and not asset.has(PcNative.MARKER) and picture_context.get("pc_original_pixels") != true \
			and (not asset.has("ot_portrait_effect_word") or (picture_context.get("pc_five_canvas_filter") == true \
				and PcNative.MappedTexture.view_word(asset)>0)):
		var wanted := uri.get_file().get_basename()
		var selected_view: Dictionary = _pictures.selection_record(request).get("rendition",{})
		var primary: Array = selected_view.get("parts",[])
		if selected_view.get("operation") == "file" and primary.size() == 1 and primary[0].get("sha256") == wanted:
			var mapped := _shared_portrait(request,wanted,geometry,result)
			mapped = Reuse.display(_pictures,request,mapped)
			if mapped is PcNative.MappedTexture:
				return mapped
	var restore_role: String = asset.get("image_restore_role", "")
	if result == null and operation == "file" and not restore_role.is_empty():
		var digest := MediaAddress.suffix(uri).get_file().get_basename()
		var origin := geometry.merged({"asset_key": asset.get("asset_key")}, true)
		for relation: String in ["old_source_to_approved_hd", "pixel_equal"]:
			var restored := _pictures.restored_picture(uri, digest, restore_role, origin, relation, asset.get("image_restore_source", ""))
			if not restored.is_empty():
				result = _pictures.part_texture({"main": restored}, "file")
				break
	if result == null and asset.get("platform_saved_source") is String and asset.get("platform_saved_channel") is String:
		result = _pictures.platform_snapshot_texture(asset, asset.platform_saved_source, asset.platform_saved_channel)
	if result == null:
		var local := physical_path(uri)
		if local.is_empty():
			result = preload("res://formal/chapter_missing_pictures.gd").texture(self, asset)
		if result == null and operation == "file":
			var canonical_sha := MediaAddress.suffix(uri).get_file().get_basename()
			if canonical_sha == SavedAsu02h.ASU02H_ORIGINAL_SHA and uri.ends_with(".png"):
				# The inherited stage still owns the original 473×541 portrait.
				result = _pictures.verified_texture(local, canonical_sha, SavedAsu02h.ASU02H_ORIGINAL_BYTES,
					SavedAsu02h.ASU02H_ORIGINAL_RASTER)
			else:
				var exact := _pictures.canonical_part(canonical_sha)
				if exact.is_empty() and not FileAccess.file_exists(local):
					exact = preload("res://formal/legacy_ot_portrait.gd").part(self, asset, canonical_sha)
				result = (_pictures.part_texture({"main": exact}, "file") if not exact.is_empty()
					else _pictures.legacy_texture(local))
		elif result == null:
			var patch := physical_path(files.get("patch", files.get("component", files.get("overlay", ""))))
			var binding: Variant = asset.get("runtime_binding")
			var rect: Variant = geometry.get("patch_rect", binding.get("patch_rect") if binding is Dictionary else null)
			result = _pictures.legacy_texture(local, patch, rect, operation)
	if result == null or not asset.has("ot_portrait_effect_word"):
		return result
	var size: Variant = geometry.get("native_size")
	if not size is Array or size.size() != 2:
		return null
	# The picture store can evict and recreate a backing texture between the
	# two pages of one transition. A verified raster has the same pixels.
	var raster_id: Variant = result.get_meta(UnifiedPictures.VERIFIED_RASTER_ID, result.get_instance_id())
	var key := JSON.stringify([raster_id, int(asset["ot_portrait_effect_word"]), size])
	if not expected.is_empty():
		return result if key == expected else null
	if _textures.has(key):
		_texture_order.erase(key)
		_texture_order.append(key)
		return _textures[key]
	var target: Image = OtPortraitEffects.raster(result.get_image(), int(asset["ot_portrait_effect_word"]), Vector2i(int(size[0]), int(size[1])))
	if target == null:
		return null
	var filtered := ImageTexture.create_from_image(target)
	var word := int(asset["ot_portrait_effect_word"])
	if word > 0:
		filtered.set_meta(&"_baked_portrait_word",word)
		if word <= 6:
			filtered.set_meta(&"_baked_portrait_input",_tone_source(asset,result,key))
	_textures[key] = filtered
	_texture_order.append(key)
	if _texture_order.size() > MAX_TEXTURES:
		_textures.erase(_texture_order.pop_front())
	return filtered


func payload_part(path: String, owner: Dictionary, sha := "", bytes := -1) -> Dictionary:
	return _audio_payload.admission(self, path, owner, sha, bytes)


func restored_page_voice_payload(path: String, reference: Dictionary, persisted_carry := false) -> Dictionary:
	return _audio_payload.legacy_page_voice(path, reference, persisted_carry)


func payload_stream(part: Dictionary) -> AudioStream:
	return _audio_at(part.get("path", ""))


func audio(path: String) -> AudioStream:
	return _audio_at(physical_path(path))


func _audio_at(local: String) -> AudioStream:
	if local.is_empty():
		return null
	if local.begins_with("res://"):
		return ResourceLoader.load(local) as AudioStream
	match local.get_extension().to_lower():
		"ogg": return AudioStreamOggVorbis.load_from_file(local)
		"wav": return AudioStreamWAV.load_from_file(local)
	return null


func physical_path(path: String) -> String:
	if not path.begins_with("res://"):
		return ""
	var relative := path.trim_prefix("res://")
	if not _safe_relative(relative, "media/"):
		return ""
	if _audio_aliases.has(path):
		var alias: Dictionary = _audio_aliases[path]
		var target := root.path_join(str(alias["chosen_uri"]).trim_prefix("res://"))
		var verified := _pictures.verified_part(target, alias["sha256"], alias["bytes"], null)
		return verified.get("path", "")
	var digest := MediaAddress.suffix(path).get_file().get_basename()
	var exact := _pictures.restored_picture(path, digest, "", {}, "byte_equal")
	if not exact.is_empty():
		return exact["path"]
	if relative.get_extension() == "png":
		var canonical := _pictures.canonical_part(digest)
		if not canonical.is_empty():
			return canonical["path"]
	var local := _local_media_file(path, relative)
	if not local.is_empty():
		return local
	if FileAccess.file_exists(path) or ResourceLoader.exists(path):
		return path
	return ""


func _local_media_file(path: String, relative: String) -> String:
	var requested := root.path_join(relative)
	if FileAccess.file_exists(requested):
		return requested
	for uri: String in MediaAddress.legacy_local_alternates(path):
		var alternate := root.path_join(uri.trim_prefix("res://"))
		if FileAccess.file_exists(alternate):
			return alternate
	return ""


func migrate_saved_media(snapshot: Dictionary) -> Dictionary:
	if not _save_compat_loaded:
		_save_compat_loaded = true
		var manifest: Variant = _read_json(root.path_join(SAVE_COMPAT_FILE))
		if (manifest is Dictionary and manifest.get("schema") == "wingless-build16-save-compat/1"
				and manifest.get("entries") is Dictionary):
			_save_compat = manifest["entries"]
	return _saved_value(snapshot)


func _saved_value(value: Variant) -> Variant:
	if value is Dictionary:
		var result: Dictionary = {}
		for key: Variant in value:
			if key not in ["platform_saved_source", "platform_saved_channel"]:
				result[key] = _saved_value(value[key])
		return result
	if value is Array:
		return value.map(_saved_value)
	if value is String:
		return _saved_path(value)
	return value


func _saved_path(path: String) -> String:
	var key := MediaAddress.old_save_key(path)
	var entry: Variant = _save_compat.get(key)
	if not entry is Dictionary or not _local_media_file(path, path.trim_prefix("res://")).is_empty():
		return path
	var object := MediaAddress.suffix(key)
	var next := MediaAddress.BUILD16_SAVED + object
	var digest := object.get_file().get_basename()
	if entry.get("path") != next or entry.get("sha256") != digest:
		return path
	var physical := root.path_join(next.trim_prefix("res://"))
	return next if FileAccess.file_exists(physical) and FileAccess.get_sha256(physical) == digest else path


# Additive reference-only child services. Primary exact entries always win.
const LAYERED_CREDIT_FILE := "presentation-services.ot-layered-credits-v1.json"
const LAYERED_CREDIT_SHA := "1e26fac0eaccfb4c7bea1a093102079ec431fa7af15218a50d409320bf8bbc2f"
const SIMPLE_CREDIT_FILE := "presentation-services.ot-simple-credits-v1.json"
const OPENING_REFERENCE_FILE := "presentation-services.ot-animated-opening-v1.json"
const OPENING_REFERENCE_SHA := "55deed6d868e0dc4064da2956e089b95fc76c0bfd9c1b3abe3ef0de6f07fd444"
const SIMPLE_CREDIT_SHA := {"sr_00.sob":"f77f803c09f3d69c1a0a69d38eabac6ba03576fae0a7332c1f524d232fca32fa","sr_01.sob":"062f0374911cda1fa1a6a0ae1b80b590e07ccac0f143163be2f153e21947f2e5","sr_03.sob":"ba23227b976ed70ecf648a3da2c84047431b355d4ed1dfcd3179a97c48bb865d","sr_04.sob":"51571f9d4fd15c5656b6cbee384b90ba341ecad4c2990fee0ebb76da4c8d3937"}
const SIMPLE_CREDIT_COUNT := {"sr_00.sob":16,"sr_01.sob":16,"sr_03.sob":17,"sr_04.sob":20}

const OTR_SR05_FILE:="presentation-services.otr-sr05-v1.json"
const OTR_SR05_SHA:="66c59d02338888f8e64d3a749c10a2c80e50bef6bddc9975040b3c714983bfe3"

const OT_04B_RECONCILIATION_FILE := "presentation-services.ot-04b-reconciliation-v1.json"
const OT_04B_RECONCILIATION_SHA := "3801af6e2e8bd748d603fc49c8ce14247622ead9e3098eaffde3d389ea9344b3"

func service(name: String, scene: String) -> Dictionary:
	if _services.is_empty():
		var config: Variant = _read_json(root.path_join("presentation-services.json"))
		if config is Dictionary:
			_services = config.get("services", {})
	# The original OT program owns this exact source. The primary table also
	# holds an older direct three-cue approximation with retired image URIs.
	if name == "otr-04b-reconcile" and scene == "s03c_04b.sob" and Pictures.enabled(self):
		return _ot_04b_reconciliation_service(name, scene)
	if name == "otr-04b-reconcile" and scene == "s03c_04b1.tob":
		return _r_04b1_public_reconciliation(name, scene)
	if _services.has(name):
		var primary:Variant=_services[name]
		if not primary is Dictionary:return {}
		if primary.has(scene):
			var exact:Variant=primary[scene]
			return exact if exact is Dictionary else {}
		# Preserve a primary direct program (or explicit empty/malformed service),
		# and preserve the existing lookup behavior for every other service ID.
		if name not in ["ot-credits","ot-animated-opening","otr-04b-reconcile","otr-credits"] or primary.is_empty() or primary.has("steps") or primary.has("original_program") or primary.has("source") or primary.has("scene"):
			return primary
		for k:Variant in primary:
			if not k is String or not k.ends_with(".sob"):return primary
		# Recognized scene map, exact requested child is absent; fall through.
	if name=="otr-credits" and scene=="sr_05.sob":return _otr_sr05_service(name,scene)
	if name=="otr-04b-reconcile" and scene=="s03c_04b.sob":return _ot_04b_reconciliation_service(name,scene)
	if name=="ot-animated-opening" and scene=="op.sob":return _opening_reference_service(name,scene)
	if name=="ot-credits" and scene=="sr_02.sob":return _layered_credit_service(name,scene)
	return _simple_credit_service(name,scene)


func _otr_sr05_service(name:String,scene:String)->Dictionary:
	var path:=root.path_join(OTR_SR05_FILE)
	if not FileAccess.file_exists(path) or FileAccess.get_sha256(path)!=OTR_SR05_SHA:return {}
	var cfg:Variant=_read_json(path)
	if not cfg is Dictionary or cfg.get("schema")!="otr-reference-sr05-credits/1" or not cfg.get("services") is Dictionary or not cfg.services.get(name) is Dictionary:return {}
	var row:Variant=cfg.services[name].get(scene)
	if not row is Dictionary or row.get("schema")!="wingless-otr-sr05-native-credits/1" or row.get("source")!="OTR" or row.get("scene")!="sr_05.sob" or row.get("source_sha256")!="5a509d0e1cc1bd79e397d48f939a12f9540e754a5a87c74dac909b25d05c9f82" or not row.get("cards") is Array or row.cards.size()!=17:return {}
	return row.duplicate(true).merged({"source_additive_pin":OTR_SR05_SHA},true)


func _ot_04b_reconciliation_service(name:String,scene:String)->Dictionary:
	var path:=root.path_join(OT_04B_RECONCILIATION_FILE)
	if not FileAccess.file_exists(path) or FileAccess.get_sha256(path)!=OT_04B_RECONCILIATION_SHA:return {}
	var cfg:Variant=_read_json(path)
	if not cfg is Dictionary or cfg.get("schema")!="ot-reference-04b-reconciliation/1" or not cfg.get("services") is Dictionary or not cfg.services.get(name) is Dictionary:return {}
	var row:Variant=cfg.services[name].get(scene)
	if not row is Dictionary or row.get("schema")!="wingless-ot-04b-source-reconciliation/1" or row.get("source")!="OT" or row.get("scene")!="s03c_04b.sob" or row.get("source_sha256")!="15458c8ded46857b43c50f4c4987fecd0a3c655ba585faf5930d84e6eb43b6b5" or not row.get("assets") is Dictionary or row.assets.size()!=3:return {}
	if not row.get("commands") is Array or row.commands.size()!=7:return {}
	# Program bytes are pinned. Physical media are required only on the
	# original G905==0 execution branch, not on source restoration skips.
	for asset:Variant in row.assets.values():
		if not asset is Dictionary or not asset.get("path") is String or not asset.get("sha256") is String or asset.sha256.length()!=64:return {}
	return row.duplicate(true).merged({"source_04b_additive_pin":OT_04B_RECONCILIATION_SHA})


func fresh_ot_opening_service() -> Dictionary:
	return _opening_reference_service("ot-animated-opening", "op.sob")


func _opening_reference_service(name:String,scene:String)->Dictionary:
	if name!="ot-animated-opening" or scene!="op.sob":return {}
	var cfg:Variant=_read_json(root.path_join(OPENING_REFERENCE_FILE))
	if not cfg is Dictionary or cfg.get("schema")!="ot-reference-animated-opening/1" or not cfg.get("services") is Dictionary or not cfg.services.get(name) is Dictionary:return {}
	var row:Variant=cfg.services[name].get(scene)
	if not row is Dictionary or row.get("schema")!="wingless-ot-opening-source-candidate/1" or row.get("scene")!="op.sob" or row.get("source_sha256")!=OPENING_REFERENCE_SHA or not row.get("steps") is Array or row.steps.size()!=40:return {}
	# The opening subclass owns detailed source PC, plan and media preflight.
	return row.duplicate(true)


func _layered_credit_service(name:String,scene:String)->Dictionary:
	if name!="ot-credits" or scene!="sr_02.sob":return {}
	var cfg:Variant=_read_json(root.path_join(LAYERED_CREDIT_FILE))
	if not cfg is Dictionary or cfg.get("schema")!="ot-reference-layered-credits/1" or not cfg.get("services") is Dictionary or not cfg.services.get(name) is Dictionary:return {}
	var row:Variant=cfg.services[name].get(scene)
	if not row is Dictionary or row.get("schema")!="wingless-ot-sr02-source-layered/1" or row.get("source")!="OT" or row.get("scene")!=scene or row.get("source_sha256")!=LAYERED_CREDIT_SHA or row.get("mode")!="reference_approximate_source_layered_credits":return {}
	var program:Variant=row.get("original_program")
	var pins:Variant=row.get("source_pins")
	if not program is Dictionary or not pins is Dictionary or pins.size()!=34:return {}
	var selected:Array=[]
	for field:String in ["scene_base","overlays","credits_card"]:
		if not program.get(field) is Array:return {}
		selected.append_array(program[field])
	selected.append(program.get("mask",{}))
	selected.append(program.get("start_bgm",{}))
	if selected.size()!=34:return {}
	var visited:Dictionary={}
	for asset:Variant in selected:
		if not asset is Dictionary or not asset.get("file") is String:return {}
		var path:String=asset.file
		if not path.begins_with("res://media/"):return {}
		var relative:String=path.trim_prefix("res://media/")
		if visited.has(relative) or not pins.get(relative) is Dictionary:return {}
		var pin:Dictionary=pins[relative]
		if asset.get("sha256")!=pin.get("sha256") or asset.get("bytes")!=pin.get("bytes"):return {}
		if (not (Pictures.enabled(self) and path.ends_with(".png"))
				and not _simple_credit_pin({"path":path,"sha256":pin.sha256},path.get_extension())):return {}
		if path.ends_with(".png"):
			if not asset.get("size") is Array or not asset.get("raster_size") is Array or not asset.get("origin") is Array:return {}
			if asset.size.size()!=2 or asset.raster_size.size()!=2 or asset.origin.size()!=2:return {}
			var unified := Pictures.enabled(self)
			var tex:Texture2D=Pictures.service_texture(self,scene,asset.get("pc"),asset.get("key",""),path,
				Pictures.RULE if asset.get("pc")==4280 else [],asset.get("use_id"),
				{"native_size":asset.size,"raster_size":asset.raster_size}) if unified else texture({"files":{"main":path}})
			if tex==null or (not unified and tex.get_size()!=Vector2(asset.raster_size[0],asset.raster_size[1])):return {}
		elif path.ends_with(".ogg"):
			var sound:AudioStream=audio(path)
			if sound==null or sound.get_length()<=0:return {}
		else:return {}
		visited[relative]=true
	return row.duplicate(true)


func _simple_credit_service(name:String,scene:String)->Dictionary:
	if name!="ot-credits" or not SIMPLE_CREDIT_SHA.has(scene):return {}
	var config:Variant=_read_json(root.path_join(SIMPLE_CREDIT_FILE))
	if not config is Dictionary or config.get("schema")!="ot-reference-simple-credits/1":return {}
	var services:Variant=config.get("services")
	if not services is Dictionary or not services.get(name) is Dictionary:return {}
	var row:Variant=services[name].get(scene)
	if not row is Dictionary or row.get("source")!="OT" or row.get("scene")!=scene or row.get("source_sha256")!=SIMPLE_CREDIT_SHA[scene] or row.get("mode")!="reference_approximate_source_cards":return {}
	if not row.get("source_pins") is Dictionary or not row.get("steps") is Array:return {}
	var pins:Dictionary=row.source_pins
	if not pins.get("bgm") is Dictionary or not pins.get("cards") is Array or pins.cards.size()!=SIMPLE_CREDIT_COUNT[scene]:return {}
	if row.steps.size()!=1+2*pins.cards.size():return {}
	var bgm:Dictionary=pins.bgm
	if not _simple_credit_pin(bgm,"ogg") or row.steps[0].get("bgm")!=bgm.path:return {}
	var sound:AudioStream=audio(bgm.path)
	if sound==null or sound.get_length()<=0.0:return {}
	for i in pins.cards.size():
		var card:Variant=pins.cards[i]
		var cue:Variant=row.steps[1+2*i]
		var seam:Variant=row.steps[2+2*i]
		if not card is Dictionary or not cue is Dictionary or not seam is Dictionary or (not Pictures.enabled(self) and not _simple_credit_pin(card,"png")) or cue.get("background")!=card.path or cue.get("source_load_pc")!=card.pc:return {}
		if not seam.get("background_color") is Array or seam.background_color.size()!=3:return {}
		if not Pictures.enabled(self):
			var tex:Texture2D=texture({"files":{"main":card.path}})
			if tex==null or tex.get_size()!=Vector2(800,600):return {}
	return row.duplicate(true)


func _simple_credit_pin(pin:Dictionary,ext:String)->bool:
	var path:Variant=pin.get("path")
	var digest:Variant=pin.get("sha256")
	if not path is String or not digest is String or digest.length()!=64 or not path.ends_with(digest+"."+ext):return false
	var physical:=physical_path(path)
	return not physical.is_empty() and FileAccess.file_exists(physical) and FileAccess.get_sha256(physical)==digest


func _safe_relative(path: String, prefix: String) -> bool:
	return path.begins_with(prefix) and not path.contains("..") and not path.contains("\\") and not path.contains(":")


func _key(source: String, scene: String) -> String:
	return source + "|" + scene


func _read_json(path: String) -> Variant:
	if not FileAccess.file_exists(path):
		return null
	return JSON.parse_string(FileAccess.get_file_as_string(path))

# The selected OTR 04B1 source entry rejoins a reviewed OT canonical public
# text slice. This is a separate existing-product service projection, not
# the native OT seven-call source-owner service or a global alias.
func _r_04b1_public_reconciliation(name:String,scene:String)->Dictionary:
	var path:=root.path_join("presentation-services.otr-04b1-public-reconciliation-v1.json")
	if not FileAccess.file_exists(path)or FileAccess.get_sha256(path)!="3f8b28b7684d1971538342f8c8dd562e31ac5aea4c4017286d5f2984607ab8c8":return {}
	var v:Variant=_read_json(path)
	if not v is Dictionary or v.get("schema")!="otr-04b1-reviewed-public-reconciliation-additive/1"or not v.get("services")is Dictionary or not v.services.get(name)is Dictionary:return {}
	var q:Variant=v.services[name].get(scene)
	if not q is Dictionary or q.get("schema")!="otr-04b1-reviewed-public-reconciliation/1"or q.get("source")!="OTR"or q.get("scene")!="s03c_04b1.tob"or q.get("native_entry_at")!=302 or not q.get("source_interval")is Array or q.source_interval.size()!=2 or q.source_interval[0]!=50716 or q.source_interval[1]!=51128 or q.get("source_scene_sha256")!="807fd0efa1602a76a063dc0bb88d803a80fc46538e4c32dc249b7e072e8bdd6e"or q.get("public_source_sha256")!="15458c8ded46857b43c50f4c4987fecd0a3c655ba585faf5930d84e6eb43b6b5" or not q.get("steps")is Array or q.steps.size()!=3:return {}
	return q.duplicate(true)
