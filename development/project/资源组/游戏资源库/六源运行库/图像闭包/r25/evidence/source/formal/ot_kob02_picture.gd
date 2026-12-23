extends RefCounted
## Reconstruct the precise request of an archived OT or OTA KOB02 page.

const Pictures := preload("res://formal/ot_picture_calls.gd")
const ASSET := "OT:PIC.LPK/kob02.elg"
const ORIGINAL := "res://media/90/9016d55a48886db7c7eafe571c49ea68659ff82b90ed486e48f975f29440b90f.png"
const OTA_ASSET := "ota:pic.lpk:e_kob02.elg"
const OTA_ORIGINAL := "res://media/r05/objects/90/9016d55a48886db7c7eafe571c49ea68659ff82b90ed486e48f975f29440b90f.png"
const OTA_REQUEST := {"source": "OTA", "scene": "14_3a", "site": "tob:3347", "use_id": 70161,
	"asset_key": OTA_ASSET, "role": "background_image"}
const DONOR_SHA := "a99b16eeb1a447e4d47851431a76e48a9f95442b02f997f5582e51b35abe5376"
const DONOR_SIZE := [1934, 1450]
const CANVAS := [800, 600]
const RECT := [0, 0, 800, 600]
# True historical stages establish these page owners. G262 can already be set
# at a later scene's predecessor and does not identify its current picture.
const SAVED_FRONT := {
	"s01_04a.sob": {"site": 6660, "use_id": 6322, "lines": ["line-144", "line-146", "line-148", "line-150"]},
	"s04_08a.sob": {"site": 7632, "use_id": 51522, "lines": ["line-161"]},
	"s04_09a.sob": {"site": 8636, "use_id": 51932, "lines": ["line-183", "line-185"]},
}


static func prepare_bookmark(catalog, runtime: Dictionary, presentation: Dictionary) -> Dictionary:
	var unchanged := {"presentation": presentation}
	if catalog == null:
		return unchanged
	var source: Variant = runtime.get("reference")
	if not source is Dictionary:
		return unchanged
	var ota: bool = source.get("source") == "OTA"
	var request := archived_ota_request(runtime, presentation) if ota else archived_front_request(runtime, presentation)
	if request.is_empty():
		return unchanged
	var selection: Dictionary = catalog.picture_selection(request, {"original_site_admitted": true})
	var rendition: Dictionary = selection.get("rendition", {})
	var parts: Array = rendition.get("parts", [])
	if selection.get("status") != "admitted_rendition" or rendition.get("operation") != "file" \
			or selection.get("gate_policy") != {"kind": "exact_original_dispatch", "requires_original_gate": true} \
			or selection.get("source_crop") != null or parts.size() != 1 or parts[0].get("role") != "main" \
			or parts[0].get("sha256") != DONOR_SHA or not _numbers(parts[0].get("raster_size"), DONOR_SIZE):
		return unchanged
	if catalog.picture_selection_texture(selection) == null:
		return {"failure": Pictures.load_failure("saved_kob02_donor_unavailable", request)}
	if ota:
		var ota_visual: Dictionary = presentation["ota_visual"]
		var pages: Array = ota_visual["pages"].duplicate()
		var page: Dictionary = pages[0]
		var page_asset: Dictionary = page["background"].merged({"image_selection_request": request}, true)
		pages[0] = page.merged({"background": page_asset}, true)
		return {"presentation": presentation.merged({"ota_visual": ota_visual.merged({"pages": pages}, true)}, true)}
	var stage: Dictionary = presentation["stage"]
	var frame: Dictionary = stage["background"]
	var asset: Dictionary = frame["asset"].merged({"image_selection_request": request, Pictures.MARKER: true}, true)
	return {"presentation": presentation.merged({
		"stage": stage.merged({"background": frame.merged({"asset": asset}, true)}, true)}, true)}


static func archived_front_request(runtime: Dictionary, presentation: Dictionary) -> Dictionary:
	var reference: Variant = runtime.get("reference")
	var stage: Variant = presentation.get("stage")
	if not reference is Dictionary or reference.get("source") != "OT" or not stage is Dictionary:
		return {}
	var scene: Variant = reference.get("scene")
	var owner: Dictionary = SAVED_FRONT.get(scene, {})
	var visit: Variant = runtime.get("visit_id")
	var epoch: Variant = runtime.get("epoch")
	if owner.is_empty() or reference.get("step") not in owner["lines"] \
			or not visit is String or visit.is_empty() or not epoch is String or epoch.is_empty():
		return {}
	var scope: Variant = stage.get("ot_stage_scope")
	if not scope is Dictionary or scope.get("source") != "OT" or scope.get("scene") != scene \
			or scope.get("visit_id") != visit:
		return {}
	var state: Variant = runtime.get("state")
	var ot: Variant = state.get("ot") if state is Dictionary else null
	var flags: Variant = ot.get("flags") if ot is Dictionary else null
	var unlocked: Variant = flags.get("262") if flags is Dictionary else null
	if not (unlocked is float or unlocked is int) or unlocked != 1:
		return {}
	var frame: Variant = stage.get("background")
	if not frame is Dictionary or not frame.get("asset") is Dictionary or not frame.get("args") is Dictionary:
		return {}
	var asset: Dictionary = frame["asset"]
	var args: Dictionary = frame["args"]
	var geometry: Variant = asset.get("geometry")
	if asset.get("asset_key") != ASSET or asset.get("operation") != "file" \
			or asset.has("image_selection_request") or asset.has(Pictures.MARKER) \
			or asset.get("files") != {"main": ORIGINAL} or not geometry is Dictionary:
		return {}
	if not _numbers(geometry.get("native_origin"), [0, 0]) or not _numbers(geometry.get("native_size"), CANVAS) \
			or not _numbers(geometry.get("raster_size"), CANVAS) or not _numbers(args.get("canvas"), CANVAS) \
			or not _numbers(args.get("rect"), RECT):
		return {}
	if scene == "s04_08a.sob":
		var effects: Variant = args.get("ot_approx_bg_effects")
		if not effects is Dictionary or effects.get("processing_word") != 2:
			return {}
	return {"source": "OT", "scene": scene, "site": owner["site"], "use_id": owner["use_id"],
		"asset_key": ASSET, "role": "named_cg_or_overlay"}


static func archived_ota_request(runtime: Dictionary, presentation: Dictionary) -> Dictionary:
	var reference: Variant = runtime.get("reference")
	var visual: Variant = presentation.get("ota_visual")
	var visit: Variant = runtime.get("visit_id")
	var epoch: Variant = runtime.get("epoch")
	if not reference is Dictionary or reference.get("source") != "OTA" or reference.get("scene") != "14_3a" \
			or not visit is String or visit.is_empty() or not epoch is String or epoch.is_empty() \
			or not visual is Dictionary or visual.get("schema") != 2:
		return {}
	var pages: Variant = visual.get("pages")
	var display: Variant = visual.get("display")
	if not pages is Array or pages.size() != 2 or not pages[0] is Dictionary or not pages[1] is Dictionary \
			or not display is Dictionary or pages[0].get("camera") != Vector2.ZERO:
		return {}
	var asset: Variant = pages[0].get("background")
	var peer: Variant = pages[1].get("background")
	if not asset is Dictionary or not peer is Dictionary or asset.get("asset_key") != OTA_ASSET \
			or asset.get("operation") != "file" or asset.has("image_selection_request") \
			or asset.get("files") != {"main": OTA_ORIGINAL} or asset.get("runtime_binding") != null:
		return {}
	var geometry: Variant = asset.get("geometry")
	if not geometry is Dictionary or geometry.get("native_origin") != null \
			or not _numbers(geometry.get("native_size"), CANVAS) or not _numbers(geometry.get("raster_size"), CANVAS):
		return {}
	# The old engine bookmark can hold the picture on the outgoing page
	# while the selected page already contains the independent eye variant.
	match reference.get("step"):
		"line-20", "line-21":
			if visual.get("front") != 0 or peer.get("asset_key") != "ota:pic.lpk:ec002.elg" or not display.is_empty():
				return {}
		"line-22":
			var elapsed: Variant = display.get("elapsed")
			if visual.get("front") != 1 or peer.get("asset_key") != "ota:pic.lpk:e_kob02a.elg" \
					or display.get("kind") != 0 or display.get("outgoing") != 0 or display.get("duration") != 0.5 \
					or not (elapsed is int or elapsed is float) or not is_finite(elapsed) or elapsed < 0 or elapsed > 0.5:
				return {}
		"line-23":
			if visual.get("front") != 1 or peer.get("asset_key") != "ota:pic.lpk:e_kob02a.elg" or not display.is_empty():
				return {}
		_:
			return {}
	return OTA_REQUEST


static func _numbers(actual: Variant, expected: Array) -> bool:
	if not actual is Array or actual.size() != expected.size():
		return false
	for i: int in expected.size():
		if not (actual[i] is int or actual[i] is float) or actual[i] != expected[i]:
			return false
	return true
