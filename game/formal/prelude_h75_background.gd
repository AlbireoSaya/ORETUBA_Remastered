extends RefCounted
## Visual-only H75(8) approximation for four exact Prelude stage calls.

const AUTHORITY := "prelude_h75_visual_only_approximation"
const _CALL_SHA := "2aeb9476c694ccf90fdabd13beb46d2fedc3effc1099ff1a5626a16b1f148880"
const _SCENE_SHA := {
	"03_02a.sob": "7d4f4eefccff13cc1132ec14f51339525c962fbc559470275a92efa55bc9307c",
	"03_03a.sob": "8f95c53bdfc9ab7aecee24109a15a4cc0c0b63489c6f726d827abf29b01d3a8c",
}
const _SITES := {
	"03_02a.sob": {
		9164: {"library_pc": 43944, "switch_pc": 44544, "family": "bg06b",
			"span": "b7591ea4334ba553d1da427f5938b054f1a1260734c2dd3dafdec9a88e4a3f94"},
		9476: {"library_pc": 44788, "switch_pc": 45388, "family": "bg07b",
			"span": "40164f5e5c4d14ab10815b9ea000ae44d648880721301bc925dd75541d2449c7"},
		22952: {"library_pc": 43944, "switch_pc": 44544, "family": "bg06b",
			"span": "1d25e0649b067177fe9e2d9a08746c92f20c4861a8dddfce4342d08b002aee46"},
	},
	"03_03a.sob": {
		132: {"library_pc": 43944, "switch_pc": 44288, "family": "bg06a",
			"span": "d895a20b78d1ae2debf11879b15fce82d07f9b17678e6ed014130ccee0f9e2ca"},
	},
}


static func supply(row: Dictionary, context: Dictionary) -> Dictionary:
	if context.has("source_H75_authority") or context.has("source_H75_result") \
			or context.has("native_visual_choice_receipt"):
		return {}
	var expected := _approved_choice(row, context)
	if expected.is_empty():
		return {}
	return {"source_H75_authority": AUTHORITY, "source_H75_result": expected.index,
		"prelude_h75_visual_choice": expected}


static func stage_accepts(row: Dictionary, context: Dictionary) -> bool:
	var expected := _approved_choice(row, context)
	return not expected.is_empty() and _matches_receipt(expected, context)


static func picture_index(admission: Dictionary, context: Dictionary) -> int:
	var site := _site(context)
	if site.is_empty():
		return -1
	var expected := _choice(site, context)
	if not _matches_receipt(expected, context):
		return -1
	var original: Dictionary = admission.get("random_source", {})
	var request: Dictionary = admission.get("request", {})
	var original_site: Dictionary = request.get("site", {})
	var index: Variant = admission.get("random_index")
	if not _number_in_range(index) or original.get("native") != 75 or original.get("limit") != 8 \
			or original.get("library_pc") != site.library_pc or original.get("switch_pc") != site.switch_pc \
			or request.get("source") != "Prelude" or request.get("scene") != context.scene \
			or original_site.get("pc") != context.pc or request.get("role") != "random_background" \
			or request.get("asset_key") != _key(site, int(index)):
		return -1
	return expected.index


static func _approved_choice(row: Dictionary, context: Dictionary) -> Dictionary:
	var site := _site(context)
	if site.is_empty() or row.get("source") != "Prelude" or row.get("scene") != context.scene \
			or row.get("pc") != context.pc or row.get("source_sha256") != context.source_sha256 \
			or row.get("raw_sha256") != _CALL_SHA or row.get("raw_span_sha256") != site.span \
			or row.get("callee") != 96720 or row.get("method") != "shot_numbered" \
			or row.get("disposition") != "candidate":
		return {}
	var args: Dictionary = row.get("args", {})
	var random: Dictionary = args.get("source_random", {})
	var options: Array = random.get("options", [])
	if random.get("parameter") != 8 or random.get("H75_pc") != site.library_pc \
			or random.get("switch_pc") != site.switch_pc or options.size() != 8:
		return {}
	for index: int in range(8):
		var opt: Variant = options[index]
		if not opt is Dictionary or opt.get("result") != index or opt.get("asset_key") != _key(site, index):
			return {}
	return _choice(site, context)


static func _site(context: Dictionary) -> Dictionary:
	if context.get("source") != "Prelude" or context.get("candidate_mode") != true \
			or context.get("reference_mode", false) == true or context.get("reference_fixture", false) == true \
			or context.get("raw_sha256") != _CALL_SHA or context.get("normal_effects") != true:
		return {}
	var scene: Variant = context.get("scene")
	var pc: Variant = context.get("pc")
	if not scene is String or not pc is int or not _SCENE_SHA.has(scene) \
			or context.get("source_sha256") != _SCENE_SHA[scene]:
		return {}
	var flags: Dictionary = context.get("flags", {})
	if flags.get("177") != 0 or flags.get("185") != 0 or flags.get("186") != 0:
		return {}
	var reach: Dictionary = context.get("source_reach", {})
	if reach.get("authority") != "actual_source_control":
		return {}
	for field: String in ["epoch", "visit_id", "operation_id"]:
		var value: Variant = context.get(field)
		if not value is String or value.is_empty():
			return {}
	for field: String in ["pc", "raw_sha256", "source_sha256", "epoch", "visit_id", "operation_id"]:
		if reach.get(field) != context.get(field):
			return {}
	return _SITES[scene].get(pc, {})


static func _choice(site: Dictionary, context: Dictionary) -> Dictionary:
	# STAFF already derives a visual selection from the live epoch and visit.
	# Include the operation to distinguish actual repeat executions in one visit.
	var identity := "%s/%s/%s/%d/%s" % [
		context.source_sha256, context.epoch, context.visit_id, context.pc, context.operation_id]
	var index := identity.sha256_text().left(2).hex_to_int() % 8
	return {"source": "Prelude", "scene": context.scene, "pc": context.pc, "epoch": context.epoch,
		"visit_id": context.visit_id, "operation_id": context.operation_id, "parameter": 8,
		"library_pc": site.library_pc, "switch_pc": site.switch_pc, "index": index,
		"asset_key": _key(site, index), "authority": AUTHORITY}


static func _matches_receipt(expected: Dictionary, context: Dictionary) -> bool:
	return context.get("source_H75_authority") == AUTHORITY and context.get("source_H75_result") is int \
		and context.source_H75_result == expected.index and context.get("prelude_h75_visual_choice") == expected


static func _key(site: Dictionary, index: int) -> String:
	return "Prelude:PIC.LPK/%s_%d.elg" % [site.family, index]


static func _number_in_range(value: Variant) -> bool:
	return (value is int or value is float) and is_finite(float(value)) \
		and floorf(float(value)) == float(value) and value >= 0 and value < 8
