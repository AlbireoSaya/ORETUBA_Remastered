extends RefCounted

const Pictures := preload("res://formal/ot_picture_calls.gd")
const Selector := preload("res://formal/ot_dynamic_background_selector.gd")
const SCENE := "s03c_01a.sob"
const CUE := "ot-approx:s03c_01a.sob:724"
const STREET := "OT:PIC.LPK/bg06b_2.elg"
const LEGACY := "res://media/5d/5d591b53ac7c3cf07dd186525db850ba1d837d7a941074fc57dd3ff5f7321713.png"
const ORIGINAL := "rgba8:800x600:1:845c7e2815ed5f1e5e4e7be15709589997392de0ab4a77226a7c2b35ed93e5a1"
const PICTURE := {"source": "OT", "scene": SCENE, "site": 724, "use_id": 44311,
	"asset_key": STREET, "role": "background"}
const FRONT_LINES := ["line-code-804-index-0", "line-code-896-index-0", "line-code-988-index-0"]
const NEXT_LINE := "line-code-1256-index-0"
const CANVAS := [800, 600]


static func prepare(catalog, runtime: Dictionary, presentation: Dictionary) -> Dictionary:
	var reference := _object(runtime.get("reference"))
	if reference.get("source") != "OT" or reference.get("scene") != SCENE:
		return presentation
	var step: Variant = reference.get("step")
	if not step is String:
		return presentation
	var front: bool = step in FRONT_LINES
	if not front and step != NEXT_LINE:
		return presentation
	# The next line has already switched backgrounds and retains the street on the spare page.
	var stage := _object(presentation.get("stage"))
	var chapter: Variant = stage.get("chapter01", {})
	if not chapter is Dictionary:
		return presentation
	var spare: Variant = chapter.get("pending", {})
	if not spare is Dictionary:
		return presentation
	var background := _object((stage if front else spare).get("background"))
	var asset := _object(background.get("asset"))
	if not _legacy_background(asset, _object(background.get("args"))) or not _owns_street(runtime, stage):
		return presentation
	if catalog == null or catalog.picture_library_status() != "active":
		return presentation
	var ordinary: Dictionary = catalog.migrate_saved_media(asset)
	if catalog.texture(Pictures.restore_legacy(catalog, ordinary, ["background_image"])) != null:
		return presentation
	var row: Dictionary = catalog.picture_selection_record(PICTURE)
	if row.get("evidence", {}).get("native_identity") != ORIGINAL:
		return presentation
	var bound := Pictures.bind_at(catalog, SCENE, PICTURE.site, asset, [PICTURE.role], PICTURE.use_id)
	if not bound.get("ok", false):
		return presentation
	var restored := background.merged({"asset": bound.asset}, true)
	if front:
		return presentation.merged({"stage": stage.merged({"background": restored}, true)}, true)
	var pending: Dictionary = spare.merged({"background": restored}, true)
	var chapter_restored: Dictionary = chapter.merged({"pending": pending}, true)
	return presentation.merged({"stage": stage.merged({"chapter01": chapter_restored}, true)}, true)


static func _owns_street(runtime: Dictionary, stage: Dictionary) -> bool:
	var event := _object(runtime.get("event"))
	var visit: Variant = runtime.get("visit_id")
	var epoch: Variant = runtime.get("epoch")
	if (runtime.get("product_id") != "main" or runtime.get("entry_pending") != false
			or not visit is String or visit.is_empty() or not epoch is String or epoch.is_empty()
			or event.get("kind") != "line" or event.get("reference") != runtime.get("reference")
			or event.get("visit_id") != visit or event.get("epoch") != epoch):
		return false
	var owner := {"source": "OT", "scene": SCENE, "visit_id": visit}
	var approx := _object(stage.get("ot_approx_stage"))
	if (stage.get("ot_stage_scope") != owner or approx.get("scope") != owner
			or approx.get("schema") != "wingless-ot-approx-stage-state/1"):
		return false
	var selector := _object(approx.get("dynamic_selector"))
	var key := "%s|%s|%s" % [SCENE, visit, CUE]
	var choices: Variant = selector.get("choices")
	if not choices is Dictionary:
		return false
	var choice: Variant = choices.get(key)
	if (not choice is Dictionary or choice.get("asset_key") != STREET or choice.get("index") != 2
			or choice.get("group") != 1 or choice.get("number") != 6 or choice.get("variant") != 2):
		return false
	var scope: Variant = choice.get("scope")
	if not scope is Dictionary or scope.get("pc") != PICTURE.site:
		return false
	return Selector.new().restore({"schema": selector.get("schema"), "choices": {key: choice}})


static func _legacy_background(asset: Dictionary, args: Dictionary) -> bool:
	var geometry := _object(asset.get("geometry"))
	var binding := _object(geometry.get("native_bindings"))
	return (asset.get("asset_key") == STREET and asset.get("operation") == "file"
		and asset.get("files") == {"main": LEGACY}
		and not asset.has("image_selection_request") and not asset.has(Pictures.MARKER)
		and binding.get("elg_bpp") == 24 and binding.get("elg_type") == 0
		and binding.get("elg_offset_x") == 0 and binding.get("elg_offset_y") == 0
		and _coordinates(geometry.get("native_origin"), [0, 0])
		and _coordinates(geometry.get("native_size"), CANVAS) and _coordinates(geometry.get("raster_size"), CANVAS)
		and _coordinates(args.get("canvas"), CANVAS) and _coordinates(args.get("rect"), [0, 0, 800, 600]))


static func _coordinates(value: Variant, expected: Array) -> bool:
	if not value is Array or value.size() != expected.size():
		return false
	for index in expected.size():
		if not (value[index] is int or value[index] is float) or value[index] != expected[index]:
			return false
	return true


static func _object(value: Variant) -> Dictionary:
	return value if value is Dictionary else {}
