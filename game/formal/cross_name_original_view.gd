extends RefCounted
## A registered source view of a verified existing library texture.

const PROVIDER := "r15_cross_name_original_view"
static var CONTRACTS:Dictionary = preload("res://fast/literals.gd").read(4227,5400,21268,"d686c2f5773bdb2d686c985e904742efe7195f6d48a83808f72611a4b9c7c991",true)


static func can_select(row: Dictionary, context: Dictionary) -> bool:
	if not valid_row(row):
		return false
	var view: Dictionary = row.cross_name_native_view
	if view.channel != "otv_stage":
		return true
	return (context.get("otv_stage_part_sha256") == view.original_stage_part_sha256
		and context.get("otv_stage_site_sha256") == view.original_stage_site_sha256
		and same_numbers(context.get("otv_stage_canvas"), view.native_size))


static func valid_row(row: Dictionary) -> bool:
	var request: Dictionary = row.get("request", {})
	var binding: Dictionary = row.get("rendition", {})
	var view: Variant = row.get("cross_name_native_view")
	var parts: Variant = binding.get("parts")
	if (row.get("gate_policy") != {"kind":"exact_original_dispatch", "requires_original_gate":true}
			or row.get("source_crop") != null or binding.get("binding_provider") != PROVIDER
			or binding.get("operation") != "file" or not parts is Array or parts.size() != 1
			or not parts[0] is Dictionary or not view is Dictionary):
		return false
	var exact: Dictionary = CONTRACTS.get(str(request.get("source")) + "|" + str(request.get("asset_key")), {})
	if (exact.is_empty() or request.get("role") not in exact.roles or view.get("channel") != exact.channel
			or view.get("old_sha256") != exact.old or view.get("master_sha256") != exact.master
			or not same_numbers(view.get("native_size"), exact.native)
			or not same_numbers(view.get("master_raster_size"), exact.raster)
			or not same_numbers(view.get("region_xywh"), exact.region)
			or view.get("filter_clip") != true or not _same_origin(view.get("native_origin"), exact.origin)
			or parts[0].get("role") != "main" or parts[0].get("sha256") != exact.master
			or not same_numbers(parts[0].get("raster_size"), exact.raster)):
		return false
	if exact.channel != "otv_stage":
		return true
	if exact.has("sites"):
		var use_id: Variant = request.get("use_id")
		if not (use_id is int or use_id is float) or use_id != int(use_id):
			return false
		var scoped := "%s|%s|%d|%s" % [request.get("scene", ""), request.get("site", ""), int(use_id), request.get("role", "")]
		if exact.sites.get(scoped) != view.get("original_stage_site_sha256"):
			return false
	return (view.get("original_stage_part_sha256") == exact.stage
		and str(view.get("original_stage_site_sha256", "")).length() == 64)


static func region(row: Dictionary) -> Rect2:
	var a: Array = row.cross_name_native_view.region_xywh
	return Rect2(a[0], a[1], a[2], a[3])


static func same_numbers(found: Variant, expected: Array) -> bool:
	if not found is Array or found.size() != expected.size():
		return false
	for i: int in range(expected.size()):
		if not (found[i] is int or found[i] is float) or found[i] != expected[i]:
			return false
	return true


static func _same_origin(found: Variant, expected: Variant) -> bool:
	return found == null if expected == null else same_numbers(found, expected)
