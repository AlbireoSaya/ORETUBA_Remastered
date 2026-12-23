extends RefCounted

const Pictures := preload("res://formal/ot_picture_calls.gd")
const SCENE := "s03c_01b.sob"
const PICTURE := {"source": "OT", "scene": SCENE, "site": 960, "use_id": 44403,
	"asset_key": "OT:PIC.LPK/ai_05.elg", "role": "named_cg_or_overlay"}
const LEGACY := "res://media/11/11ca9b5bc249c59d1a79a78678386aff38d697bbdc5dc5046b07cec002b4bc82.png"
const ORIGINAL := "rgba8:800x600:1:6086b096b88ae6238f43be61d5cc68577ed2e1434f301d823aad0e413bfb6e2e"


static func prepare(catalog, runtime: Dictionary, presentation: Dictionary) -> Dictionary:
	var ref := _object(runtime.get("reference"))
	if ref.get("scene") != SCENE or ref.get("source") != "OT":
		return presentation
	var stage := _object(presentation.get("stage"))
	var front := _object(stage.get("background"))
	var asset := _object(front.get("asset"))
	if asset.get("files") != {"main": LEGACY} or asset.get("asset_key") != PICTURE.asset_key:
		return presentation
	if not _owns_front(runtime, stage, ref) or not _legacy_frame(asset, _object(front.get("args"))):
		return presentation
	if catalog == null or catalog.picture_library_status() != "active":
		return presentation
	var ordinary: Dictionary = catalog.migrate_saved_media(asset)
	if catalog.texture(Pictures.restore_legacy(catalog, ordinary, ["background_image"])) != null:
		return presentation
	var row: Dictionary = catalog.picture_selection_record(PICTURE)
	if _object(row.get("evidence")).get("native_identity") != ORIGINAL:
		return presentation
	var bound := Pictures.bind_at(catalog, SCENE, PICTURE.site, asset, [PICTURE.role], PICTURE.use_id)
	if not bound.ok:
		return presentation
	var restored := front.merged({"asset": bound.asset}, true)
	return presentation.merged({"stage": stage.merged({"background": restored}, true)}, true)


static func _owns_front(runtime: Dictionary, stage: Dictionary, ref: Dictionary) -> bool:
	var visit: Variant = runtime.get("visit_id")
	var epoch: Variant = runtime.get("epoch")
	var event := _object(runtime.get("event"))
	if (runtime.get("product_id") != "main" or runtime.get("entry_pending") != false
			or not visit is String or visit.is_empty() or not epoch is String or epoch.is_empty()
			or event.get("kind") != "line" or event.get("reference") != ref
			or event.get("epoch") != epoch or event.get("visit_id") != visit):
		return false
	var owner := {"source": "OT", "scene": SCENE, "visit_id": visit}
	var approx := _object(stage.get("ot_approx_stage"))
	var ot := _object(_object(runtime.get("state")).get("ot"))
	var gate: Variant = _object(ot.get("flags")).get("905")
	if (stage.get("ot_stage_scope") != owner or approx.get("scope") != owner
			or approx.get("schema") != "wingless-ot-approx-stage-state/1" or not gate is int or gate != 0):
		return false
	var line := _object(_object(runtime.get("resume")).get("step"))
	var origin := _object(line.get("origin"))
	var pc := Pictures.original_pc(_object(origin.get("site")).get("source_address"))
	# H108632 at 960 owns these contiguous dialogue records until H108336 changes the front at 5960.
	return (pc >= 1052 and pc <= 5836 and (pc - 1052) % 92 == 0 and origin.get("system") == "manuscript_supplement"
		and line.get("kind") == "line" and ref.get("step") == "line-code-%d-index-0" % pc and line.get("id") == ref.step)


static func _legacy_frame(asset: Dictionary, args: Dictionary) -> bool:
	var geometry := _object(asset.get("geometry"))
	var binding := _object(geometry.get("native_bindings"))
	return (asset.get("operation") == "file" and not asset.has(Pictures.MARKER) and not asset.has("image_selection_request")
		and not asset.has("image_restore_role") and not asset.has("solid_color")
		and binding.get("elg_bpp") == 24 and binding.get("elg_type") == 0
		and binding.get("elg_offset_x") == 0 and binding.get("elg_offset_y") == 0
		and _coordinates(geometry.get("native_origin"), [0, 0]) and _coordinates(geometry.get("native_size"), [800, 600])
		and _coordinates(geometry.get("raster_size"), [800, 600]) and _coordinates(args.get("canvas"), [800, 600])
		and _coordinates(args.get("rect"), [0, 0, 800, 600]))


static func _coordinates(value: Variant, expected: Array) -> bool:
	if not value is Array or value.size() != expected.size():
		return false
	for i in expected.size():
		if not (value[i] is int or value[i] is float) or value[i] != expected[i]:
			return false
	return true


static func _object(value: Variant) -> Dictionary:
	return value if value is Dictionary else {}
