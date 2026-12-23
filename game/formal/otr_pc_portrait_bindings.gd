extends RefCounted
## Only the signed OTR production fallback bindings and the witnessed OT
## pre-receipt bookmark can enter these drawing recipes.

const PREVIOUS_FALLBACK := {
  "request": {
    "asset_key": "OTR:chr.lpk:ban01a.elg",
    "role": "character_image",
    "scene": "s03c_10b.tob",
    "site": "s03c_10b.tob@4552",
    "source": "OTR",
    "use_id": 700924
  },
  "original_uri": "res://media/d5/d51959c139a796f342a61692f16f61a555b4372e2e296f1c987443fdeb8b3588.png",
  "product_asset": "legacy_game:story_assets/chr__ban01a.png",
  "pc": 4552,
  "op": "op73",
  "record_sha": "c37efb7780a976d6ff2fe7fd8c277c199f325d6ddc883671d0055cabfaa8b46e",
  "file_sha": "6487f1f1f9d677bc9df510ead0672b450bef056f02990b75d884913b373b1731",
  "source_id": "otr-source:s03c_10b.tob:4552"
}
const PREVIOUS_FALLBACK_STEP := "g08:otr_s03c_10b:stage[12]"
static var LEGACY_ROWS:Dictionary = preload("res://fast/literals.gd").read(214104,2936,32348,"48b5cc0eade8931100b123048411533e336a3185f0125822288f1b130022613f",true)
const BAN_URI := "res://media/d5/d51959c139a796f342a61692f16f61a555b4372e2e296f1c987443fdeb8b3588.png"
const BAN_VIEW := {"source":"OT", "scene":"s03_02b.sob", "site":10836, "use_id":29255,
	"asset_key":"OT:CHR.LPK/ban01a.elg", "role":"portrait_set"}
const BAN_BOOKMARK_VIEW := "pc_restored_ban_bookmark_view"


static func legacy_request(row: Dictionary, location: Dictionary) -> Dictionary:
	var bound: Dictionary = PREVIOUS_FALLBACK if location.get("step") == PREVIOUS_FALLBACK_STEP else LEGACY_ROWS.get(location.get("step"), {})
	if bound.is_empty() or location.get("source") != "OTR" or location.get("scene") != bound.request.scene:
		return {}
	if row.get("status") != "staged" or row.get("scope_status") != "selected" \
			or row.get("reason") != "exact_original_media_legacy_timing_projection" \
			or row.get("kind") != "image" or row.get("operation") != "file":
		return {}
	var ref: Variant = row.get("reference")
	var proof: Variant = row.get("legacy_projection_scope")
	var files: Variant = row.get("files")
	if not ref is Dictionary or not proof is Dictionary or not files is Dictionary \
			or files.size() != 1 or files.get("main") != bound.original_uri:
		return {}
	var request: Dictionary = bound.request
	if ref.get("source") != request.source or ref.get("scene") != request.scene \
			or ref.get("asset_key") != request.asset_key or ref.get("use_id") != request.use_id \
			or ref.get("step_id") != location.step or ref.get("product_asset") != bound.product_asset:
		return {}
	var origin: Variant = proof.get("source_site")
	if not origin is Dictionary or origin.get("coordinate") != "TOB_FILE" \
			or origin.get("start") != bound.pc or origin.get("native") != bound.op \
			or origin.get("sha256") != bound.record_sha or proof.get("source_raw_sha256") != bound.file_sha \
			or proof.get("source_id") != bound.source_id or proof.get("legacy_id") != location.step \
			or proof.get("source_timing_or_geometry_parity") != false:
		return {}
	var signed := request.duplicate()
	signed["use_id"] = float(request.use_id)
	return signed


static func old_ban_layer(page: Dictionary, scope: Dictionary, reference: Dictionary) -> Dictionary:
	if reference.get("source") != "OT" or reference.get("scene") != "s03_02a.sob" \
			or scope.get("source") != "OT" or scope.get("scene") != "s03_02a.sob" \
			or scope.get("program_id") != "ot-approx:s03_02a.sob:23816" or scope.get("pc") != 23816 \
			or str(scope.get("visit_id", "")) != str(reference.get("visit_id", "")) or str(scope.get("visit_id", "")).is_empty():
		return {}
	var layers: Variant = page.get("layers")
	if not layers is Dictionary or not layers.get("2") is Dictionary:
		return {}
	var layer: Dictionary = layers["2"]
	var asset: Variant = layer.get("asset")
	var rect: Variant = layer.get("rect")
	if not asset is Dictionary or asset.has("image_selection_request") or asset.has("ot_portrait_effect_word") \
			or asset.get("operation") != "file" or not asset.get("files") is Dictionary \
			or asset.files.size() != 1 or asset.files.get("main") != BAN_URI \
			or not rect is Array or rect.size() != 4 or not _point(layer.get("canvas"), Vector2(800, 600)) \
			or not _point(rect.slice(2), Vector2(441, 595)) \
			or (not _point(rect.slice(0, 2), Vector2(800, 5)) and not _point(rect.slice(0, 2), Vector2(165, 5))) \
			or layer.get("clip_to_canvas") != true or layer.get("z") != 18:
		return {}
	var geometry: Variant = asset.get("geometry")
	if not geometry is Dictionary or not _point(geometry.get("native_origin"), Vector2(165, 5)) \
			or not _point(geometry.get("native_size"), Vector2(441, 595)) \
			or not _point(geometry.get("raster_size"), Vector2(441, 595)):
		return {}
	var elg: Variant = geometry.get("native_bindings")
	if not elg is Dictionary or elg.get("elg_bpp") != 32 or elg.get("elg_type") != 1 \
			or elg.get("elg_offset_x") != 165 or elg.get("elg_offset_y") != 5:
		return {}
	return layer


static func _point(a: Variant, b: Vector2) -> bool:
	if not a is Array or a.size() != 2:
		return false
	for value: Variant in a:
		if not (value is int or value is float) or not is_finite(float(value)):
			return false
	return absf(float(a[0]) - b.x) < 0.001 and absf(float(a[1]) - b.y) < 0.001


static func bookmark_view(asset: Dictionary) -> Dictionary:
	var view: Variant = asset.get(BAN_BOOKMARK_VIEW)
	if view is Dictionary and view == JSON.parse_string(JSON.stringify(BAN_VIEW)) \
			and asset.get("files", {}).get("main") == BAN_URI and asset.get("asset_key") == BAN_VIEW.asset_key:
		return view
	return {}


const OTR_BOOKMARK_VIEW := "pc_restored_otr_legacy_actor_view"


static func _known_legacy_otr_view(scene: String, uri: String) -> Dictionary:
	if PREVIOUS_FALLBACK.request.scene == scene and PREVIOUS_FALLBACK.original_uri == uri:
		return PREVIOUS_FALLBACK.request
	for row: Dictionary in LEGACY_ROWS.values():
		if row.request.scene == scene and row.original_uri == uri:
			return row.request
	return {}


static func old_otr_lookup(asset: Dictionary, layer: Dictionary, reference: Dictionary) -> Dictionary:
	if reference.get("source") != "OTR" or not reference.get("scene") is String:
		return {}
	if not asset.has_all(["files", "operation", "geometry", "runtime_binding"]) or asset.size() != 4:
		return {}
	var files: Variant = asset.get("files")
	var geo: Variant = asset.get("geometry")
	var canvas: Variant = layer.get("canvas")
	var rect: Variant = layer.get("rect")
	if asset.operation != "file" or asset.runtime_binding != null or not files is Dictionary or files.size() != 1:
		return {}
	if not geo is Dictionary or geo.get("native_size") != geo.get("raster_size") or not files.get("main") is String:
		return {}
	var origin: Variant = geo.get("native_origin")
	var bindings: Variant = geo.get("native_bindings")
	if not origin is Array or origin.size() != 2 or not bindings is Dictionary:
		return {}
	var anchor: Variant = bindings.get("anchor")
	var decode: Variant = bindings.get("decode_provenance")
	if not anchor is Dictionary or anchor.get("source") != "original ELG signed header offset":
		return {}
	var raster_hash: String = files.main.get_file().get_basename()
	if not decode is Dictionary or decode.get("decoded_file_sha256") != raster_hash:
		return {}
	var ax: Variant = anchor.get("x")
	var ay: Variant = anchor.get("y")
	if not (ax is int or ax is float) or not (ay is int or ay is float):
		return {}
	if not is_finite(float(ax)) or not is_finite(float(ay)) or not _point(origin, Vector2(ax,ay)):
		return {}
	if not _point(canvas, Vector2(800,600)) and not _point(canvas, Vector2(1920,1080)):
		return {}
	if not rect is Array or rect.size() != 4:
		return {}
	for component: Variant in rect:
		if not (component is int or component is float) or not is_finite(float(component)):
			return {}
	if rect[2] <= 0 or rect[3] <= 0:
		return {}
	var recorded := _known_legacy_otr_view(reference.scene, files.main)
	if recorded.is_empty():
		return {}
	var lookup := recorded.duplicate()
	lookup["use_id"] = float(lookup.use_id)
	return lookup


static func otr_bookmark_view(asset: Dictionary) -> Dictionary:
	var view: Variant = asset.get(OTR_BOOKMARK_VIEW)
	if not view is Dictionary or not view.get("scene") is String or asset.get("asset_key") != view.get("asset_key"):
		return {}
	var uri: Variant = asset.get("files", {}).get("main")
	if not uri is String:
		return {}
	var recorded := _known_legacy_otr_view(view.scene, uri)
	if not recorded.is_empty() and view == JSON.parse_string(JSON.stringify(recorded)):
		return view
	return {}
