extends RefCounted
## Validation for an opaque original atlas view. Only these certified assets use it.

const PROVIDER := "r12_opaque_constant_native_view"
const BLACK := {
	"color": [0, 0, 0, 255],
	"old": "de68ac3eb59b693b69176d5fb5126748814b1897e6af68873472a92736bf424c",
	"old_rgba": "7662533b0130b3fed4bf73640a127f2e4909a45792000f75bcdb474e3e1d0bf4",
	"target": "20f08885b32fd899b85bcdfc5d390a99015ecd71de0242214234ec1efba549e7",
	"target_rgba": "771fa16b358e3195e00973cb8baa582a84f3c38d9ab2218742169515211b9889",
}
const WHITE := {
	"color": [255, 255, 255, 255],
	"old": "6d242f8f026d81e6816fc00a147a914f3f49e74a9156dcc9f6f2aaf014e1e5dd",
	"old_rgba": "a94feb2524d5a89221b5944abd6563d099a56d16682c7792df2f9c90671fc047",
	"target": "f71e85d808d022e82969c98c0d5f70636535572d28e8c382c7964ab7f0fe120e",
	"target_rgba": "c1a278749cec50862b38ddd306291242df759ab458eaf3ba194604ac2756128a",
}
const EYE_ROLES := {
	"OT": "eyecatch_layer",
	"OTA": "system.eye_draw_recipe_image",
	"OTR": "eyecatch-image",
}
const ASSET_IS_BLACK := {
	"OT:SYS.LPK/ec5_back.elg": true,
	"ota:sys.lpk:ec5_back.elg": true,
	"OT:SYS.LPK/ec_back.elg": false,
	"ota:sys.lpk:ec_back.elg": false,
	"OTR:sys.lpk:ec_back.elg": false,
}
const ASSET_SOURCE := {
	"OT:SYS.LPK/ec5_back.elg": "OT",
	"ota:sys.lpk:ec5_back.elg": "OTA",
	"OT:SYS.LPK/ec_back.elg": "OT",
	"ota:sys.lpk:ec_back.elg": "OTA",
	"OTR:sys.lpk:ec_back.elg": "OTR",
}


static func area(row: Dictionary) -> Rect2:
	var request: Variant = row.get("request")
	var view: Variant = row.get("solid_source_view")
	if not request is Dictionary or not view is Dictionary:
		return Rect2()
	var asset: Variant = request.get("asset_key")
	var source: Variant = request.get("source")
	if (not ASSET_SOURCE.has(asset) or ASSET_SOURCE[asset] != source
			or request.get("role") != EYE_ROLES[source]
			or row.get("gate_policy") != {"kind": "exact_original_dispatch", "requires_original_gate": true}
			or row.get("source_crop") != null or row.get("composition") != null):
		return Rect2()
	var expected: Dictionary = BLACK if ASSET_IS_BLACK[asset] else WHITE
	if (view.get("kind") != "opaque_constant_native_atlas" or not _same_grid(view.get("rgba8"), expected.color)
			or view.get("source_png_sha256") != expected.old or view.get("source_rgba8_sha256") != expected.old_rgba
			or view.get("replacement_png_sha256") != expected.target
			or view.get("replacement_rgba8_sha256") != expected.target_rgba
			or not _same_grid(view.get("native_size"), [259, 570]) or not _same_grid(view.get("native_origin"), [15, 17])
			or not _same_grid(view.get("region_xywh"), [0, 0, 259, 570]) or view.get("filter_clip") != true):
		return Rect2()
	var evidence: Variant = row.get("evidence")
	var rendition: Variant = row.get("rendition")
	if (not evidence is Dictionary or evidence.get("native_identity") != "rgba8:259x570:1:" + expected.old_rgba
			or not rendition is Dictionary or rendition.get("operation") != "file"
			or rendition.get("binding_provider") != PROVIDER or rendition.get("composition") != {}):
		return Rect2()
	var parts: Variant = rendition.get("parts")
	if not parts is Array or parts.size() != 1 or not parts[0] is Dictionary:
		return Rect2()
	var part: Dictionary = parts[0]
	if (part.get("role") != "main" or part.get("sha256") != expected.target
			or part.get("rgba8_sha256") != expected.target_rgba or not _same_grid(part.get("raster_size"), [1280, 720])):
		return Rect2()
	return Rect2(0, 0, 259, 570)


static func _same_grid(value: Variant, expected: Array) -> bool:
	if not value is Array or value.size() != expected.size():
		return false
	for i in expected.size():
		var coordinate: Variant = value[i]
		if not (coordinate is int or coordinate is float) or coordinate != expected[i]:
			return false
	return true
