extends RefCounted
## Exact legacy ASU02H ownership in an already prepared OT save stage.

const Pictures := preload("res://formal/ot_picture_calls.gd")
const MediaAddress := preload("res://formal/media_address.gd")
const ASU02H_ORIGINAL_SHA := "ed64bff97a4ded47b11b96e0938ce99953fe9669d79706f1eb66499ff2749362"
const ASU02H_ORIGINAL_BYTES := 300635
const ASU02H_ORIGINAL_RASTER := [473, 541]
const ASU02H_ORIGINAL_ORIGIN := [172, 59]
const ASU02H_ORIGINAL_KEY := "OT:CHR.LPK/asu02h.elg"
const ASU02H_ELG_BINDINGS := {"elg_bpp": 32, "elg_offset_x": 172, "elg_offset_y": 59, "elg_type": 1}


static func restore_failure(stage: Dictionary) -> Dictionary:
	var scope: Dictionary = stage.get("ot_stage_scope", {})
	if scope.get("source") != Pictures.SOURCE:
		return {}
	var approx: Dictionary = stage.get("ot_approx_stage", {})
	var assets: Dictionary = approx.get("assets", {})
	var model: Dictionary = approx.get("model", {})
	var physical: Array = model.get("physical", [])
	var active_transition: Variant = approx.get("transition", {}).get("active", {})
	var settled_04e: bool = scope.get("scene") == "s01_04e.sob" and model.get("publication_pending") == false \
		and active_transition is Dictionary and active_transition.is_empty()
	for page_index: int in range(physical.size()):
		var slots: Array = physical[page_index].get("slots", [])
		for slot_index: int in range(slots.size()):
			var slot: Dictionary = slots[slot_index]
			if slot.get("occupied") != true:
				continue
			var asset: Dictionary = assets.get(slot.get("asset_key"), {})
			var original := _references_original(asset)
			if original:
				var owner := String(slot.get("asset_key", "")).get_slice("@", 0)
				if (owner not in ["ASU02H", ASU02H_ORIGINAL_KEY] or not _valid_descriptor(asset)
						or not Pictures._same_raster(slot.get("native_origin"), ASU02H_ORIGINAL_ORIGIN)
						or not Pictures._same_raster(slot.get("native_size"), ASU02H_ORIGINAL_RASTER)):
					return _failure(scope, asset)
			if settled_04e:
				var drawn := _settled_04e_layer(stage, model, page_index, slot_index)
				var drawn_original := _references_original(drawn)
				if (original != drawn_original or (original and (not _valid_descriptor(drawn)
						or drawn.get(Pictures.MARKER) != asset.get(Pictures.MARKER)
						or drawn.get("image_selection_request") != asset.get("image_selection_request")))):
					return _failure(scope, asset)
	for key: String in ["background", "pending_background", "previous_background", "layers", "eye_asset", "chapter01"]:
		var invalid := _invalid_descriptor(stage.get(key))
		if not invalid.is_empty():
			return _failure(scope, invalid)
	for key: String in ["extra_layers", "transition", "effects"]:
		var invalid := _invalid_descriptor(approx.get(key))
		if not invalid.is_empty():
			return _failure(scope, invalid)
	return {}


static func _invalid_descriptor(value: Variant) -> Dictionary:
	if value is Dictionary:
		if _references_original(value):
			return {} if _valid_descriptor(value) else value
		if value.has("solid_color") or (value.get("files") is Dictionary and not value.files.is_empty()):
			return {}
		value = value.values()
	if value is Array:
		for item: Variant in value:
			var invalid := _invalid_descriptor(item)
			if not invalid.is_empty():
				return invalid
	return {}


static func _original_uri(value: Variant) -> bool:
	return value is String and MediaAddress.suffix(value) == "ed/" + ASU02H_ORIGINAL_SHA + ".png"


static func _references_original(asset: Dictionary) -> bool:
	var files: Variant = asset.get("files")
	return files is Dictionary and files.values().any(_original_uri)


static func _matching_dispatch(asset: Dictionary) -> bool:
	var request: Variant = asset.get("image_selection_request")
	return asset.get(Pictures.MARKER) == true and asset.get("asset_key") == ASU02H_ORIGINAL_KEY \
		and request is Dictionary and request.get("source") == Pictures.SOURCE \
		and request.get("asset_key") == ASU02H_ORIGINAL_KEY and request.get("role") in Pictures.DISPLAY_ACTOR


static func _valid_descriptor(asset: Dictionary) -> bool:
	var geometry: Variant = asset.get("geometry")
	if asset.get("operation") != "file" or asset.get("runtime_binding") != null or asset.has("solid_color") \
			or asset.files.size() != 1 or not _original_uri(asset.files.get("main")) \
			or not geometry is Dictionary \
			or not Pictures._same_raster(geometry.get("native_origin"), ASU02H_ORIGINAL_ORIGIN) \
			or not Pictures._same_raster(geometry.get("native_size"), ASU02H_ORIGINAL_RASTER) \
			or not Pictures._same_raster(geometry.get("raster_size"), ASU02H_ORIGINAL_RASTER):
		return false
	var bindings: Variant = geometry.get("native_bindings")
	if not bindings is Dictionary:
		return false
	for key: String in ASU02H_ELG_BINDINGS:
		var word: Variant = bindings.get(key)
		if not Pictures._integer(word) or word != ASU02H_ELG_BINDINGS[key]:
			return false
	# These opt into other source or restore channels in PresentationCatalog.texture.
	for key: String in ["np_original_expression_request", "exact_product_actor_recipe", "scoped_pc_portrait",
			"pc_restored_ban_bookmark_view", "pc_restored_otr_legacy_actor_view", "pc_restored_miy_view",
			"image_restore_role", "platform_saved_source", "platform_saved_channel"]:
		if asset.has(key):
			return false
	if asset.has(Pictures.MARKER) or asset.has("image_selection_request"):
		return _matching_dispatch(asset)
	return asset.get("asset_key", ASU02H_ORIGINAL_KEY) == ASU02H_ORIGINAL_KEY


static func _settled_04e_layer(stage: Dictionary, model: Dictionary, page: int, slot: int) -> Dictionary:
	var layers: Dictionary
	if page == model.get("visible_index"):
		layers = stage.get("layers", {})
	else:
		var routes: Variant = model.get("logical_to_physical")
		if not routes is Array or routes.size() != 2 or page != routes[1]:
			return {}
		layers = stage.get("chapter01", {}).get("pending", {}).get("layers", {})
	var drawn: Variant = layers.get(str(slot), {}).get("asset")
	return drawn if drawn is Dictionary else {}


static func _failure(scope: Dictionary, asset: Dictionary) -> Dictionary:
	return Pictures.load_failure("ot_picture_restore_saved_asu02h_binding_invalid",
		scope.merged({"asset_key": ASU02H_ORIGINAL_KEY, "files": asset.get("files", {})}))
