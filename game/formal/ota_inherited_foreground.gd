extends RefCounted
## A named jump can preserve either page without loading its actors again.
## An old page still records the exact TOB load in each live bitmap serial.
const Bitmap := preload("res://formal/miy_native_policy.gd")
const Ledger := preload("res://fast/ledger.gd")
const Paths := preload("res://formal/data_paths.gd")


static func restore(catalog, row: Dictionary, reference: Dictionary) -> Dictionary:
	var asset: Dictionary = row.asset
	var scene: Variant = reference.get("scene")
	var name: Variant = row.get("name")
	if (reference.get("source") != "OTA" or not scene is String or scene.is_empty()
			or asset.has("image_selection_request") or asset.get("operation") != "file"
			or not name is String or name.is_empty() or row.get("asset_key") != "ota:chr.lpk:" + name.to_lower() + ".elg"
			or catalog.picture_library_status() != "active"):
		return asset
	var origin := Bitmap.ota_bitmap_origin(row)
	if origin.is_empty() or origin.scene == scene or not _connected(catalog.root, origin.scene, scene):
		return asset

	var calls: Array = catalog.picture_requests_at("OTA", origin.scene, origin.site, row.asset_key)
	if calls.size() != 1 or calls[0].get("role") not in ["foreground_image", "portrait_image"]:
		return asset
	var location := {"source": "OTA", "scene": origin.scene, "step": "ota:%s:%s" % [origin.scene, origin.site.trim_prefix("tob:")]}
	var media: Dictionary = catalog.find(location, calls[0], "image", true)
	if media.get("status") != "staged" or media.get("image_selection_request") != calls[0]:
		return asset
	# Compare the complete old descriptor, including source file, operation,
	# native geometry and runtime binding. Keep the page's pose and ordering.
	var candidate: Dictionary = catalog.descriptor(media)
	if (candidate != asset.merged({"image_selection_request": calls[0]})
			or candidate.geometry.get("native_origin") != row.get("origin")
			or candidate.geometry.get("native_size") != row.get("dimensions")
			or catalog.texture(candidate) == null):
		return asset
	return candidate


static func _connected(root: String, previous: String, scene: String) -> bool:
	# A join may have several predecessors. Never pick one from the graph.
	var path := root.path_join(Paths.FLOW_DIRECTORY).path_join("连接证据.jsonl")
	var edges: Variant = Ledger.by_field(path, "edge_id")
	if edges is Dictionary:
		for edge: Dictionary in edges.values():
			if edge.get("kind") == "named_jump" and edge.get("from") == "OTA:" + previous and edge.get("to") == "OTA:" + scene:
				return true
	return false
