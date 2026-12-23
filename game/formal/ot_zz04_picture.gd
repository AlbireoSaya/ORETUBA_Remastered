extends RefCounted
## The two current ZZ_04 consumers have distinct original owners.

const LEGACY := "res://media/3e/3e906dc4658c3e48e46848eb6bd913e59d3df1d21587e438e50083b16e3d89cb.png"
const HD_SHA := "f01b58e00257fe44b0ceafd177efc23caa1f88e65928e7706baf799f9937797d"
const HD := "res://media/f0/" + HD_SHA + ".png"
const HD_BYTES := 948633
const GRID := [1600, 1200]
const CANVAS := [800, 600]
const RECT := [0, 0, 800, 600]
const ORIGIN := [0, 0]
const NATIVE_RGBA := "rgba8:800x600:1:e9de6913b7846dcd74af3b2b21b2d0e03360dac1985a9f8a6198ce6a5ad3fb87"
const SCENE := "s03_23a.sob"
const SERVICE := "otr-23a-open"
const OT_REQUEST := {"source": "OT", "scene": SCENE, "site": 864, "use_id": 44207,
	"asset_key": "OT:PIC.LPK/zz_04.elg", "role": "named_cg_or_overlay"}
const OTR_REQUEST := {"source": "OTR", "scene": "s03_23a.tob", "site": "s03_23a.tob@1568", "use_id": 696925,
	"asset_key": "OTR:pic.lpk:zz_04.elg", "role": "background_image"}
const NATIVE_BINDINGS := {"elg_bpp": 24, "elg_offset_x": 0, "elg_offset_y": 0, "elg_type": 0}


static func ot_admitted(catalog, asset: Dictionary) -> Dictionary:
	if not _old_ot_asset(asset):
		return {}
	var selection: Dictionary = catalog.picture_selection(OT_REQUEST, {"original_site_admitted": true})
	var rendition: Dictionary = selection.get("rendition", {})
	var parts: Array = rendition.get("parts", [])
	if (not _request_is(selection.get("request"), OT_REQUEST)
			or selection.get("evidence", {}).get("native_identity") != NATIVE_RGBA
			or rendition.get("operation") != "file" or parts.size() != 1 or parts[0].get("role") != "main"
			or parts[0].get("sha256") != HD_SHA or parts[0].get("bytes") != HD_BYTES
			or not _numbers(parts[0].get("raster_size"), GRID)):
		return {}
	var texture: Texture2D = catalog.picture_selection_texture(selection)
	if texture == null or texture.get_size() != Vector2(1600, 1200):
		return {}
	var upgraded := asset.duplicate(true)
	upgraded["files"] = {"main": HD}
	upgraded["geometry"]["raster_size"] = GRID.duplicate()
	upgraded["image_selection_request"] = OT_REQUEST.duplicate()
	upgraded["ot_unified_picture"] = true
	return upgraded


static func service_is_bound(location: Dictionary, args: Dictionary) -> bool:
	var epoch: Variant = location.get("epoch")
	var visit: Variant = location.get("visit_id")
	return (location.get("source") == "OT" and location.get("scene") == SCENE and location.get("step") == "line-14"
		and epoch is String and not epoch.is_empty() and visit is String and not visit.is_empty()
		and args.get("epoch") == epoch and args.get("visit_id") == visit
		and args.get("operation_id") == "%s/%s/line-14/%s" % [epoch, visit, SERVICE]
		and args.get("source") == "OTR" and args.get("scene") == OTR_REQUEST.scene
		and args.get("fresh") == true and args.get("native_entry_at") == 158)


static func otr_admitted(catalog, background: Dictionary) -> Dictionary:
	if (background.get("site") != 1568 or background.get("use_id") != OTR_REQUEST.use_id
			or background.get("asset_key") != OTR_REQUEST.asset_key or background.get("file") != HD
			or not _numbers(background.get("size"), CANVAS)):
		return {}
	return _otr_texture_asset(catalog)


static func _otr_texture_asset(catalog) -> Dictionary:
	var texture: Texture2D = catalog.verified_picture_texture(HD, HD_SHA, HD_BYTES, GRID)
	if texture == null:
		return {}
	# OTR's use belongs to its original tail service. The ordinary OTR picture
	# registry does not admit it, so keep its producer apart from OT lookup.
	return {"asset_key": OTR_REQUEST.asset_key, "operation": "file", "files": {"main": HD},
		"geometry": {"native_size": CANVAS.duplicate(), "native_origin": ORIGIN.duplicate(), "raster_size": GRID.duplicate()},
		"otr_23a_producer": OTR_REQUEST.duplicate()}


static func prepare_bookmark(catalog, runtime: Dictionary, value: Dictionary) -> Dictionary:
	var stage: Dictionary = value.get("stage", {})
	var old: Array[Dictionary] = []
	for slot: Variant in _background_slots(stage):
		if slot is Dictionary and _is_legacy(slot.get("asset")):
			old.append(slot)
	var total := _legacy_count(stage)
	if total == 0:
		return {"presentation": value}
	if catalog == null:
		return _failure("zz04_saved_catalog_unavailable")
	if total != old.size():
		return _unproved(catalog, value)
	var scope := _saved_scope(runtime, stage)
	var replacements: Array[Dictionary] = []
	if scope == "OT":
		for slot: Dictionary in old:
			var layout: Dictionary = slot.get("args", {})
			if not _numbers(layout.get("canvas"), CANVAS) or not _numbers(layout.get("rect"), RECT):
				return _unproved(catalog, value)
			var asset := ot_admitted(catalog, slot.asset)
			if asset.is_empty():
				return _unproved(catalog, value)
			replacements.append(asset)
	elif scope == "OTR" and old.size() == 1 and old[0] == stage.get("background"):
		var thin: Dictionary = old[0].asset
		var geometry: Variant = thin.get("geometry")
		if (not old[0].get("args", {}).is_empty() or thin.size() != 2 or thin.get("files") != {"main": LEGACY}
				or not geometry is Dictionary or geometry.size() != 1 or not _numbers(geometry.get("native_size"), CANVAS)):
			return _unproved(catalog, value)
		var asset := _otr_texture_asset(catalog)
		if asset.is_empty():
			return _unproved(catalog, value)
		replacements.append(asset)
	else:
		return _unproved(catalog, value)
	var restored := stage.duplicate(true)
	var next := 0
	for slot: Variant in _background_slots(restored):
		if slot is Dictionary and _is_legacy(slot.get("asset")):
			slot["asset"] = replacements[next]
			next += 1
	return {"presentation": value.merged({"stage": restored}, true), "source": scope, "replaced": next}


static func _background_slots(stage: Dictionary) -> Array:
	var chapter: Dictionary = stage.get("chapter01", {})
	var active: Dictionary = stage.get("ot_approx_stage", {}).get("transition", {}).get("active", {})
	return [stage.get("background"), stage.get("pending_background"), stage.get("previous_background"),
		chapter.get("pending", {}).get("background"), chapter.get("prior", {}).get("background"),
		active.get("old_frame", {}).get("background"), active.get("new_frame", {}).get("background")]


static func _is_legacy(value: Variant) -> bool:
	return value is Dictionary and value.get("files") is Dictionary and value.files.get("main") == LEGACY


static func _legacy_count(value: Variant) -> int:
	if _is_legacy(value):
		return 1
	var count := 0
	if value is Dictionary or value is Array:
		for child: Variant in (value.values() if value is Dictionary else value):
			count += _legacy_count(child)
	return count


static func _saved_scope(runtime: Dictionary, stage: Dictionary) -> String:
	var reference: Dictionary = runtime.get("reference", {})
	var event: Dictionary = runtime.get("event", {})
	var epoch: Variant = runtime.get("epoch")
	var visit: Variant = runtime.get("visit_id")
	if (runtime.get("entry_pending") != false or runtime.get("product_id") != "main"
			or not epoch is String or epoch.is_empty() or not visit is String or not visit.is_valid_int()
			or reference.get("source") != "OT" or reference.get("scene") != SCENE
			or event.get("kind") != "line" or event.get("reference") != reference
			or event.get("epoch") != epoch or event.get("visit_id") != visit):
		return ""
	var state: Dictionary = runtime.get("state", {})
	var ot: Dictionary = state.get("ot", {})
	var otr: Dictionary = state.get("otr", {})
	var coda: Dictionary = otr.get("coda", {})
	if not coda.is_empty():
		return "OTR" if _otr_owner(ot.get("parent", {}), otr, coda, stage, epoch, visit) else ""
	var flags: Dictionary = ot.get("flags", {})
	var owner := {"source": "OT", "scene": SCENE, "visit_id": visit}
	var proof := {"scene": SCENE, "epoch": epoch, "visit_id": visit, "normal_G892_zero": true}
	if (flags.get("905") != 0 or flags.get("892") != 0 or runtime.get("approx_visit_v1") != proof
			or stage.get("ot_stage_scope") != owner or stage.get("ot_approx_stage", {}).get("scope") != owner):
		return ""
	return "OT"


static func _otr_owner(parent: Dictionary, otr: Dictionary, coda: Dictionary, stage: Dictionary,
		epoch: String, visit: String) -> bool:
	var frame: Variant = parent.get("stack_frame_id")
	var r_visit: Variant = coda.get("r_visit")
	var credits: Dictionary = otr.get("sr05_return", {})
	var credits_visit: Variant = credits.get("visit_id")
	var entry: Dictionary = otr.get("r_01d", {})
	var flags: Dictionary = otr.get("flags", {})
	return (parent.get("source") == "OT" and parent.get("scene") == "main.sob" and parent.get("epoch") == epoch
		and frame is String and not frame.is_empty() and coda.get("parent_frame_id") == frame and coda.get("epoch") == epoch
		and r_visit is String and r_visit.is_valid_int() and int(r_visit) + 1 == int(visit)
		and coda.get("stage_started") == true and coda.get("stage_visit") == visit and not coda.has("return")
		and credits.get("epoch") == epoch and credits.get("pc") == 24928 and credits_visit is String
		and credits_visit.is_valid_int() and int(credits_visit) < int(r_visit)
		and entry.get("epoch") == epoch and entry.get("accepted") == true and otr.get("owner") is String
		and not otr.owner.is_empty() and entry.get("r_owner") == otr.owner
		and flags.get("734") == 0 and flags.get("294") == 1 and flags.get("712") == 1 and flags.get("713") == 1
		and stage.get("ot_stage_scope", {}).is_empty() and stage.get("ot_approx_stage", {}).is_empty())


static func _old_ot_asset(asset: Dictionary) -> bool:
	var geometry: Dictionary = asset.get("geometry", {})
	var native: Dictionary = geometry.get("native_bindings", {})
	var request: Variant = asset.get("image_selection_request")
	return (asset.get("asset_key") == OT_REQUEST.asset_key and asset.get("operation") == "file"
		and asset.get("files") == {"main": LEGACY}
		and ((request == null and not asset.has("ot_unified_picture"))
			or (asset.get("ot_unified_picture") == true and _request_is(request, OT_REQUEST)))
		and geometry.size() == 4 and _numbers(geometry.get("native_size"), CANVAS)
		and _numbers(geometry.get("raster_size"), CANVAS) and _numbers(geometry.get("native_origin"), ORIGIN)
		and native.size() == NATIVE_BINDINGS.size() and _numbers([native.get("elg_bpp"), native.get("elg_offset_x"),
			native.get("elg_offset_y"), native.get("elg_type")], [24, 0, 0, 0]))


static func _request_is(request: Variant, expected: Dictionary) -> bool:
	if not request is Dictionary or request.size() != expected.size():
		return false
	for field: String in expected:
		if request.get(field) != expected[field]:
			return false
	return true


static func _numbers(actual: Variant, expected: Array) -> bool:
	if not actual is Array or actual.size() != expected.size():
		return false
	for i: int in expected.size():
		if not (actual[i] is int or actual[i] is float) or actual[i] != expected[i]:
			return false
	return true


static func _unproved(catalog, value: Dictionary) -> Dictionary:
	var path: String = catalog.physical_path(LEGACY)
	if not path.is_empty() and FileAccess.get_sha256(path) == LEGACY.get_file().get_basename():
		return {"presentation": value, "status": "zz04_legacy_retained_unproved_owner"}
	return _failure("zz04_legacy_owner_or_geometry_unproved")


static func _failure(status: String) -> Dictionary:
	return {"failure": {"ok": false, "status": status, "scene": SCENE}}
