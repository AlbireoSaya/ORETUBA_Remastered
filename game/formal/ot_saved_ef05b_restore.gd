extends RefCounted

const Pictures := preload("res://formal/ot_picture_calls.gd")
const SCENE := "s02_01a.sob"
const LEGACY := "res://media/5d/5dd36a65c0e5551864f11f1b4736298cb49dd3e0842bb3f9cf992f4e70a17b81.png"
const PICTURE := {"source":"OT", "scene":SCENE, "site":628, "use_id":17399,
	"asset_key":"OT:PIC.LPK/ef05b.elg", "role":"overlay_effect"}
const ORIGINAL := "rgba8:800x600:1:35d6ec362e253bd0f4452fce73cf4a7492ba03cb0bdad8eda6f42adb253210ca"
const CANVAS := [800,600]
const RECT := [0,0,800,600]
const HAZE := {"op":"haze_begin","auto_release":true,"fill_edge":0,"group":1,"priority":0,
	"period_ms":3000,"rise_ms":1000,"hold_ms":0,"fall_ms":1000,"span":400,"wave":[1,0,10],
	"source_gate":{"flag":905,"equals":0},"source_effect_option":[0,6]}


static func prepare(catalog, stage: Dictionary, reference: Dictionary) -> Dictionary:
	var scope: Dictionary = stage.get("ot_stage_scope",{})
	if catalog == null or catalog.picture_library_status() != "active" or reference.get("source") != "OT":
		return {"stage":stage}
	var front: Dictionary = stage.get("background",{})
	var asset: Dictionary = front.get("asset",{})
	if asset.has("image_selection_request"):
		return {"stage":stage}
	var uri: Variant = asset.get("files",{}).get("main")
	var chapter: Dictionary = stage.get("chapter01",{})
	var transition: Dictionary = chapter.get("transition",{})
	var native_owner: Dictionary = transition.get("ot_route_source_pin",{})
	# Only this old producer and its actual held position have been verified.
	# An unrelated image or normal new-format bookmark is not a migration input.
	if uri != LEGACY and (native_owner.get("scene") != SCENE or reference.get("scene") != SCENE):
		return {"stage":stage}
	var visit: String = str(reference.get("visit_id",""))
	if native_owner != {"source":"OT","scene":SCENE,"visit_id":visit,"pc":772} \
			or scope != {"source":"OT","scene":SCENE,"visit_id":visit} or visit.is_empty() \
			or reference.get("scene") != SCENE or reference.get("step") != "line-13":
		return _reject("ot_saved_ef05b_source_position_unproved")
	if not _asset_matches(asset):
		return _reject("ot_saved_ef05b_legacy_image_unproved")
	if not _frame_matches(stage,front,chapter,transition):
		return _reject("ot_saved_ef05b_retained_paint_unproved")
	var row: Dictionary = catalog.picture_selection_record(PICTURE)
	if row.get("evidence",{}).get("native_identity") != ORIGINAL:
		return _reject("ot_saved_ef05b_original_identity_unavailable")
	var bound := Pictures.bind_at(catalog,SCENE,628,asset.merged({"asset_key":PICTURE.asset_key},true),
		[PICTURE.role],PICTURE.use_id)
	if bound.get("ok") != true or catalog.texture(bound.asset) == null:
		return _reject("ot_saved_ef05b_selected_texture_unavailable")
	var result := stage.duplicate(true)
	result.background.asset = bound.asset
	return {"stage":result,"remapped":true}


static func runtime_pins_match(runtime: Dictionary) -> bool:
	var mode: Dictionary = runtime.get("stage_mode",{})
	var flags: Dictionary = runtime.get("state",{}).get("ot",{}).get("flags",{})
	return mode == {"source":"OT","scene":SCENE,"epoch":runtime.get("epoch"),"visit_id":runtime.get("visit_id")} \
		and flags.get("905") is int and flags["905"] == 0 and flags.get("892") is int and flags["892"] == 0


static func _asset_matches(asset: Dictionary) -> bool:
	var g: Dictionary = asset.get("geometry",{})
	return asset.get("operation") == "file" and asset.get("asset_key",PICTURE.asset_key) == PICTURE.asset_key \
		and asset.get("files") == {"main":LEGACY} and _numbers(g.get("native_origin"),[0,0]) \
		and _numbers(g.get("native_size"),CANVAS) and _numbers(g.get("raster_size"),CANVAS) \
		and _same_saved_value(g.get("native_bindings"), {"elg_bpp":24,"elg_offset_x":0,"elg_offset_y":0,"elg_type":0})


static func _frame_matches(stage: Dictionary, front: Dictionary, chapter: Dictionary, transition: Dictionary) -> bool:
	var args: Dictionary = front.get("args",{})
	var haze: Dictionary = args.get("source_haze",{}).duplicate(true)
	var elapsed: Variant = haze.get("elapsed_ms")
	haze.erase("elapsed_ms")
	# Saved source transition retains two black pages and no extra overlay.
	return _numbers(args.get("canvas"),CANVAS) and _numbers(args.get("rect"),RECT) \
		and _same_saved_value(haze,HAZE) and (elapsed is int or elapsed is float) and is_finite(float(elapsed)) and elapsed >= 0 \
		and transition.size() == 3 and transition.get("duration") == 2.0 and transition.get("rule") == "" \
		and (chapter.get("phase") is int or chapter.get("phase") is float) and chapter.phase >= 0 and chapter.phase < 1 \
		and stage.get("pending_background",{}).is_empty() and stage.get("previous_background",{}).is_empty() \
		and stage.get("layers",{}).is_empty() and stage.get("eye_asset",{}).is_empty() \
		and chapter.get("layouts",{}).is_empty() and chapter.get("quake",{}).is_empty() \
		and _black_page(chapter.get("pending",{})) and _black_page(chapter.get("prior",{}))


static func _black_page(frame: Dictionary) -> bool:
	var bg: Dictionary = frame.get("background",{})
	var layout: Dictionary = bg.get("args",{})
	return bg.get("asset") == {"solid_color":0} and _numbers(layout.get("canvas"),CANVAS) \
		and _numbers(layout.get("rect"),RECT) and frame.get("layers",{}).is_empty() and frame.get("layouts",{}).is_empty()


static func _numbers(value: Variant, expected: Array) -> bool:
	if not value is Array or value.size() != expected.size():
		return false
	for index: int in value.size():
		if not (value[index] is int or value[index] is float) or value[index] != expected[index]:
			return false
	return true


static func _same_saved_value(actual: Variant, expected: Variant) -> bool:
	if expected is Dictionary:
		if not actual is Dictionary or actual.size() != expected.size():
			return false
		for field: String in expected:
			if not _same_saved_value(actual.get(field),expected[field]):
				return false
		return true
	if expected is Array:
		return _numbers(actual,expected)
	if expected is int:
		return (actual is int or actual is float) and actual == expected
	return actual == expected


static func _reject(reason: String) -> Dictionary:
	return {"failure":Pictures.load_failure(reason,PICTURE)}
