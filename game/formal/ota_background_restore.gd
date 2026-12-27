extends RefCounted
## Early OTA snapshots saved the original picture, before the approved
## rendition request was part of the descriptor. Recover only the lookup
## key. The saved page still owns its geometry, camera and effects.

const Ledger := preload("res://fast/ledger.gd")
const Paths := preload("res://formal/data_paths.gd")


static func restore(catalog, asset: Dictionary, reference: Dictionary) -> Dictionary:
	if not asset.has("asset_key"):
		return _legacy(catalog, asset, reference)
	var key: Variant = asset.get("asset_key")
	var scene: Variant = reference.get("scene")
	if (reference.get("source") != "OTA" or not scene is String or scene.is_empty()
			or not key is String or not key.begins_with("ota:pic.lpk:")
			or asset.has("image_selection_request") or asset.get("operation") != "file"
			or not asset.get("files") is Dictionary or not asset.get("geometry") is Dictionary
			or catalog.picture_library_status() != "active" or catalog.texture(asset) != null):
		return asset

	var rows := _matching_rows(catalog, scene, asset)
	if rows.is_empty():
		# A choice can carry both physical pages across the jump without
		# loading either background again. Only follow a proven single origin.
		var previous := _predecessor(catalog.root, scene)
		if previous.is_empty():
			return asset
		rows = _matching_rows(catalog, previous, asset)

	var approved := {}
	var request := {}
	for row: Dictionary in rows:
		var ref: Dictionary = row.reference
		var role: Variant = row.get("native_dependency", {}).get("when", {}).get("resource_role")
		if role not in ["background_image", "named_scene_image"]:
			return asset
		var candidate := {"source": "OTA", "scene": ref.scene, "asset_key": key,
			"site": ref.site, "use_id": ref.use_id, "role": role}
		var selection: Dictionary = catalog.picture_selection(candidate, {"original_site_admitted": true})
		# Multiple uses of one file are safe only when all resolve to the
		# same picture. A matching name alone cannot identify a saved page.
		if selection.is_empty() or (not approved.is_empty() and approved.rendition != selection.rendition):
			return asset
		approved = selection
		request = candidate
	if request.is_empty() or catalog.picture_selection_texture(approved) == null:
		return asset
	return asset.merged({"image_selection_request": request})


static func _matching_rows(catalog, scene: String, asset: Dictionary) -> Array[Dictionary]:
	var matches: Array[Dictionary] = []
	for group: Array in catalog._scene("OTA", scene).values():
		for row: Dictionary in group:
			var ref: Dictionary = row.get("reference", {})
			if (ref.get("asset_key") != asset.asset_key or not ref.has_all(["site", "use_id"])
					or row.get("kind") != "image" or row.get("status") != "staged"
					or row.get("operation") != "file" or row.get("files") != asset.files
					or row.get("runtime_binding") != asset.get("runtime_binding")
					or row.get("geometry") != asset.geometry):
				continue
			matches.append(row)
	return matches


static func _predecessor(root: String, scene: String) -> String:
	var path := root.path_join(Paths.FLOW_DIRECTORY).path_join("连接证据.jsonl")
	var edges: Variant = Ledger.by_field(path, "edge_id")
	if not edges is Dictionary:
		return ""
	var previous := ""
	for edge: Dictionary in edges.values():
		if edge.get("to") != "OTA:" + scene or edge.get("kind") != "named_jump":
			continue
		var source: String = edge.get("from", "")
		if not source.begins_with("OTA:") or (not previous.is_empty() and previous != source):
			return ""
		previous = source
	return previous.trim_prefix("OTA:")


# These two retired JPEGs also occur on the common stage. Their descriptors
# predate asset_key. The 50_1 media rows establish which original picture
# each JPEG represented. Do not infer the picture from a chapter alone.
const OLD_BACKDROPS := {
	"4c/4c6d6b58690ee5ff3c9f04fa7be3e934b26bb52bb728884124a07316da812b94.jpg": {
		"scenes": ["50_1"], "size": [2400.0, 1200.0], "name": "bg04",
		"legacy_step": "g08:ota_50_1:bg[0]", "pc": 546, "use_id": 81738},
	"f1/f114515bb2e06286be8769563f930674e9e388a81ba0de4e57f4510fc063c779.jpg": {
		"scenes": ["11_1a", "11_1b"], "size": [1600.0, 1200.0], "name": "bg88e",
		"legacy_step": "g08:ota_50_1:stage[167]", "pc": 28862, "use_id": 82015},
}


static func common_stage(catalog, stage: Dictionary, reference: Dictionary) -> Dictionary:
	var layer: Dictionary = stage.get("background", {})
	var asset: Dictionary = layer.get("asset", {})
	if asset.is_empty() or asset.has("asset_key"):
		return stage
	var restored := _legacy(catalog, asset, reference)
	if is_same(restored, asset):
		return stage
	return stage.merged({"background": layer.merged({"asset": restored}, true)}, true)


static func _legacy(catalog, asset: Dictionary, reference: Dictionary) -> Dictionary:
	if reference.get("source") != "OTA" or reference.get("step") != "line-2":
		return asset
	var uri: Variant = asset.get("files", {}).get("main")
	if not uri is String or not uri.begins_with("res://media/build16-fallback/"):
		return asset
	var suffix: String = uri.trim_prefix("res://media/build16-fallback/")
	var pin: Dictionary = OLD_BACKDROPS.get(suffix, {})
	if (pin.is_empty() or reference.get("scene") not in pin.scenes
			or asset != {"files": {"main": uri}, "operation": "file",
				"geometry": {"raster_size": pin.size}, "runtime_binding": null}
			or catalog.texture(asset) != null):
		return asset
	var source := {"source": "OTA", "scene": "50_1", "step": pin.legacy_step}
	var old: Dictionary = catalog.find(source, {"product_asset": "legacy_game:story_assets/bg__%s.jpg" % pin.name}, "image")
	if (old.get("status") != "staged" or old.get("reason") != "explicit_product_fallback"
			or old.get("files") != {"main": "res://media/" + suffix} or old.get("geometry") != asset.geometry):
		return asset
	source.step = "ota:50_1:%d" % pin.pc
	var request := {"asset_key": "ota:pic.lpk:%s.elg" % pin.name, "role": "background_image",
		"site": "tob:%d" % pin.pc, "use_id": pin.use_id}
	var native: Dictionary = catalog.find(source, request, "image", true)
	if native.get("status") != "staged" or not native.has("image_selection_request"):
		return asset
	var restored := asset.merged({"image_selection_request": native.image_selection_request})
	return restored if catalog.texture(restored) != null else asset
