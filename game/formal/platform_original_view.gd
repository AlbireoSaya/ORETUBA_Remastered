extends RefCounted
## Exact source canvas over an already approved cross-platform mother.

const PROVIDER := "r14_cross_platform_original_view"
const BG63_OLD := "1c2c7acafc6366bfd9449f4ae155feba8f0abd9b13245c4d0d880f0c2de992a2"
const BG63_MASTER := "6c299f710a5f0d03832ea45661dc1ea992b7124d839c7c1d866b0809cea2ddb2"
const BG63_REGION := Rect2(8, 0, 1920, 960)
const RESTORE_SCHEMA := "wingless-r14-platform-view-restore/1"


static func row_is_valid(row: Dictionary) -> bool:
	var request: Dictionary = row.get("request", {})
	var rendition: Dictionary = row.get("rendition", {})
	var parts: Variant = rendition.get("parts")
	if (row.get("gate_policy") != {"kind": "exact_original_dispatch", "requires_original_gate": true}
			or rendition.get("binding_provider") != PROVIDER or rendition.get("operation") != "file"
			or not parts is Array or parts.size() != 1 or not parts[0] is Dictionary or parts[0].get("role") != "main"):
		return false
	var view: Variant = row.get("platform_native_view")
	if view == null:
		match parts[0].get("sha256"):
			"8f6fbe78c59f1c1a725911e3bd1c0d97c9ed26111701e0fdcc21cf3863a72228":
				return request.get("asset_key") in ["OT:PIC.LPK/bg44a.elg", "ota:pic.lpk:bg44a.elg", "OTR:pic.lpk:bg44a.elg"] \
					and request.get("role") in ["background", "background_image", "named_scene_image"]
			"f9db8e3b2e5be87086e6325e7a5754a83c646286ead5fe84e4738b9a7d974f5f":
				return request.get("asset_key") == "OT:PIC.LPK/asu06.elg" and request.get("role") == "named_cg_or_overlay"
			_:
				return false
	return (parts[0].get("sha256") == BG63_MASTER and _numbers(parts[0].get("raster_size"), [1936, 960])
		and request.get("asset_key") in ["OT:PIC.LPK/bg63.elg", "ota:pic.lpk:bg63.elg"]
		and request.get("role") in ["background", "background_image"]
		and view_region(view).has_area())


static func view_region(view: Variant) -> Rect2:
	if (not view is Dictionary or not _numbers(view.get("native_size"), [1200, 600]) or not _numbers(view.get("native_origin"), [0, 0])
			or not _numbers(view.get("raster_size"), [1936, 960]) or not _numbers(view.get("region_xywh"), [8, 0, 1920, 960])
			or view.get("filter_clip") != true or view.get("original_png_sha256") != BG63_OLD
			or view.get("master_png_sha256") != BG63_MASTER):
		return Rect2()
	return BG63_REGION


static func restore_match(alias: Dictionary, asset: Dictionary, source: String, channel: String) -> bool:
	var files: Variant = asset.get("files")
	var geometry: Variant = asset.get("geometry")
	var expected: Dictionary = alias.get("geometry", {})
	var uris: Array = alias.get("old_uris", [])
	var uri: String = files.get("main", "") if files is Dictionary else ""
	var origin: Variant = geometry.get("native_origin") if geometry is Dictionary else null
	if alias.get("declared_otr_anchor_if_origin_absent") == true:
		if source != "OTR" or not geometry is Dictionary or geometry.has("native_origin"):
			return false
		var bindings: Variant = geometry.get("native_bindings")
		var anchor: Variant = bindings.get("anchor") if bindings is Dictionary else null
		if (not anchor is Dictionary or anchor.get("source") != "original ELG signed header offset"
				or anchor.get("x") != 0 or anchor.get("y") != 0):
			return false
		origin = [0, 0]
	if alias.get("declared_ota_origin_explicitly_null") == true:
		if source != "OTA" or not geometry is Dictionary or not geometry.has("native_origin") or origin != null:
			return false
		origin = [0, 0]
	# Historical exact OTR catalog descriptors omitted the asset key. Their stored URI and geometry still identify the original picture.
	var legacy_keyless: bool = (source == "OTR" and channel == "otr_saved_stage_background" and not asset.has("asset_key")
		and alias.get("asset_key") in ["OTR:pic.lpk:bg19c.elg", "OTR:pic.lpk:bg39a.elg"]
		and (alias.get("declared_otr_anchor_if_origin_absent") == true
			or alias.get("old_sha256") == "0b09f3c1d8002d6c7925a96bbfcf50da4354b33fd6c35e612ab2bd78da46595a"))
	return ((alias.get("asset_key") == asset.get("asset_key") or legacy_keyless) and alias.get("source") == source
		and channel in alias.get("channels", []) and files is Dictionary and files.size() == 1 and uri in uris
		and uri.get_file().get_basename() == alias.get("old_sha256") and asset.get("operation", "file") == "file"
		and geometry is Dictionary and _numbers(geometry.get("native_size"), expected.get("native_size", []))
		and _numbers(origin, expected.get("native_origin", []))
		and _numbers(geometry.get("raster_size"), expected.get("raster_size", [])))



static func _numbers(values: Variant, expected: Array) -> bool:
	if not values is Array or expected.is_empty() or values.size() != expected.size():
		return false
	for i: int in range(expected.size()):
		var value: Variant = values[i]
		if not (value is int or value is float) or not is_finite(float(value)) or float(value) != float(expected[i]):
			return false
	return true
