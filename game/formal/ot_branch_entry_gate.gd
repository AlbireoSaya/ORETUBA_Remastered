extends RefCounted
## A disabled OT entry redraw includes its final wait. Complete the skip
## only for an exact chain of prior skips and the verified preceding live page.
const Pictures := preload("res://formal/ot_picture_calls.gd")
const Transition := preload("res://formal/ot_approx_transition_adapter.gd")
const Store := preload("res://formal/unified_picture_store.gd")
const Mapped := preload("res://formal/pc_native_portrait_texture.gd")
# Allowed previous scenes, then source offsets including the terminal wait.
const BRANCHES := {
	"s01_04f1.sob": [["s01_04e.sob"], [688, 736, 820, 868, 908]],
	"s01_04f2.sob": [["s01_04e.sob"], [688, 736, 820, 868, 908]],
	"s01_08c1.sob": [["s01_08c0.sob"], [700, 748, 832, 880, 920]],
	"s01_08c2.sob": [["s01_08c0.sob"], [700, 748, 832, 880, 920]],
	"s01_08c3.sob": [["s01_08c0.sob"], [700, 748, 832, 880, 920]],
	"s01_08c4.sob": [["s01_08c1.sob", "s01_08c2.sob", "s01_08c3.sob"], [740, 788, 872, 920, 960]],
	"s01_09c1.sob": [["s01_09c0.sob"], [728, 776, 860, 908, 992, 1040, 1080]],
	"s01_09c2.sob": [["s01_09c0.sob"], [728, 776, 860, 908, 992, 1040, 1080]],
	"s01_09c3.sob": [["s01_09c0.sob"], [728, 776, 860, 908, 992, 1040, 1080]],
	"s02_09g1.sob": [["s02_09f.sob"], [728, 776, 860, 908, 948]],
	"s02_09g2.sob": [["s02_09f.sob"], [688, 736, 820, 868, 908]],
	"s03_05d1.sob": [["s03_05c.sob"], [820, 868, 952, 1000, 1084, 1132, 1172]],
	"s03_05d2.sob": [["s03_05c.sob"], [820, 868, 952, 1000, 1084, 1132, 1172]],
	"s01_12c1.sob": [["s01_12b.sob"], [1108, 1156, 1240, 1288, 1328]],
	"s01_12c2.sob": [["s01_12b.sob"], [780, 828, 912, 960, 1000]],
	"s01_12d.sob": [["s01_12b.sob"], [700, 748, 832, 880, 920]],
	"s01_13c1.sob": [["s01_13b.sob"], [1204, 1252, 1336, 1384, 1424]],
	"s01_13c2.sob": [["s01_13b.sob"], [740, 788, 872, 920, 960]],
	"s01_13e.sob": [["s01_13b.sob"], [740, 788, 872, 920, 960]],
}
const GUARDS := [{"flag":905,"equals":0}, {"flag":864,"not_equals":0}]
const SKIP := "ot_stage_approx_guard_skipped"
# Asset, source site, use, role, native origin and extent.
# Portraits also pin the front rectangle, depth and effect word.
# The optional background scene identifies a page inherited across visits.
const PAGES := {
	"s01_04e.sob": {
		"bg": ["OT:PIC.LPK/bg40d.elg", 6864, 6835, "background", [0, 0], [800, 600]],
		"0": ["OT:CHR.LPK/asu02h.elg", 13728, 6879, "portrait_pose", [172, 59], [473, 541], [172, 59, 473, 541], 20, 0],
	},
	"s01_08c0.sob": {
		"bg": ["OT:PIC.LPK/bg41a.elg", 14532, 9845, "background", [0, 0], [800, 600]],
		"0": ["OT:CHR.LPK/asu02.elg", 17096, 9863, "portrait_pose", [172, 59], [473, 541], [172, 59, 473, 541], 20, 5],
	},
	"s01_08c2.sob": {
		"bg": ["OT:PIC.LPK/bg41a.elg", 14532, 9845, "background", [0, 0], [800, 600], "s01_08c0.sob"],
		"0": ["OT:CHR.LPK/asu02l.elg", 1912, 9939, "portrait_pose", [172, 59], [473, 541], [172, 59, 473, 541], 20, 5],
	},
	"s01_08c3.sob": {
		"bg": ["OT:PIC.LPK/bg41a.elg", 14532, 9845, "background", [0, 0], [800, 600], "s01_08c0.sob"],
		"0": ["OT:CHR.LPK/asu02l.elg", 1748, 9968, "portrait_pose", [172, 59], [473, 541], [172, 59, 473, 541], 20, 5],
	},
	"s01_08c1.sob": {
		"bg": ["OT:PIC.LPK/bg41a.elg", 14532, 9845, "background", [0, 0], [800, 600], "s01_08c0.sob"],
		"0": ["OT:CHR.LPK/asu02l.elg", 2232, 9910, "portrait_pose", [172, 59], [473, 541], [172, 59, 473, 541], 20, 5],
	},
	"s01_09c0.sob": {
		"bg": ["OT:PIC.LPK/bg54b.elg", 26712, 11551, "background", [0, 0], [800, 600]],
		"0": ["OT:CHR.LPK/asu02a.elg", 31160, 11581, "portrait_pose", [172, 59], [473, 541], [372, 59, 473, 541], 20, 0],
		"1": ["OT:CHR.LPK/miy02.elg", 30456, 11578, "portrait_set", [216, 43], [381, 557], [16, 43, 381, 557], 19, 0],
	},
	"s02_09f.sob": {
		"bg": ["OT:PIC.LPK/bg51b.elg", 4896, 23242, "background", [0, 0], [800, 600]],
		"0": ["OT:CHR.LPK/hiy03j.elg", 6376, 23249, "portrait_pose", [176, 53], [394, 547], [176, 53, 394, 547], 20, 0],
	},
	"s03_05c.sob": {
		"bg": ["OT:PIC.LPK/bg11b.elg", 14140, 32690, "background", [0, 0], [800, 600]],
		"0": ["OT:CHR.LPK/nar01j.elg", 16100, 32701, "portrait_pose", [199, 66], [333, 534], [-1, 66, 333, 534], 19, 0],
		"1": ["OT:CHR.LPK/har02f.elg", 16628, 32704, "portrait_set", [169, 24], [410, 577], [369, 24, 410, 577], 20, 0],
	},
	"s01_12b.sob": {
		"bg": ["OT:PIC.LPK/bg41a.elg", 22208, 13492, "background", [0, 0], [800, 600]],
		"0": ["OT:CHR.LPK/miy02i.elg", 23020, 13498, "portrait_pose", [216, 43], [381, 557], [216, 43, 381, 557], 20, 5],
	},
	"s01_13b.sob": {
		"bg": ["OT:PIC.LPK/bg41a.elg", 30300, 14356, "background", [0, 0], [800, 600]],
		"0": ["OT:CHR.LPK/miy02i.elg", 31204, 14361, "portrait_pose", [216, 43], [381, 557], [216, 43, 381, 557], 20, 5],
	},
}

# Local to this presenter. Never serialize an incomplete sequence.
var _visit := {}
var _prefix := []


func resolve(location: Dictionary, action: Dictionary, approved: Dictionary, stage, catalog) -> Dictionary:
	var scene: String = location.get("scene", "")
	if scene not in BRANCHES:
		_reset()
		return approved
	var candidates: Array = BRANCHES[scene][0]
	var sites: Array = BRANCHES[scene][1]
	var visit := {"scene":scene, "epoch":location.get("epoch"), "visit_id":location.get("visit_id")}
	var first := "ot-approx:%s:" % scene
	if visit != _visit or location.get("step") == first + str(sites[0]):
		_reset()
	var id := first + str(sites[_prefix.size()])
	var flags: Dictionary = action.get("source_flags", {})
	if location.get("source") != "OT" or location.get("step") != id or action.get("id") != id \
			or not visit.epoch is String or visit.epoch.is_empty() or not visit.visit_id is String \
			or not visit.visit_id.is_valid_int() or visit.visit_id.to_int() < 2 \
			or action.get("epoch") != visit.epoch or action.get("visit_id") != visit.visit_id \
			or action.has("ot_recall_visit") or action.get("command") != "ot.stage_approx" \
			or action.get("verified_source_cue") != true or action.get("approx_chain") != _prefix \
			or action.get("args", {}).get("program_id") != id \
			or not Transition._same(action.get("args", {}).get("source_gates"), GUARDS) \
			or not flags.get("864") is int or flags["864"] != 0 or not flags.get("905") is int or flags["905"] != 0 \
			or approved.get("ok") != true:
		_reset()
		return approved
	if _prefix.size() < sites.size() - 1:
		if approved.get("status") == SKIP and approved.get("program_id") == id and action.get("approx_guard_skip") == true:
			_visit = visit
			_prefix.append(id)
		else:
			_reset()
		return approved
	_reset()
	# resolve() in ot_approx_program has already checked the complete action
	# against its pinned program, including source site, wait and chain.
	if approved.get("status") != "ot_stage_approx_fallback" or approved.get("reason") != "ot_approx_source_gate_unverified" \
			or action.get("approx_guard_skip") != false or action.get("wait") != "complete" \
			or not _matches_front(stage, catalog, candidates, str(visit.visit_id.to_int() - 1)):
		return approved
	# Use normal host adoption for the save/restore scope, without publishing
	# a new page or starting the disabled transition.
	if not stage._ot_approx_host._adopt(location):
		return approved
	return {"ok":true, "status":SKIP, "program_id":id}


func _reset() -> void:
	_visit = {}
	_prefix = []


static func _matches_front(stage, catalog, candidates: Array, previous_visit: String) -> bool:
	if stage == null or catalog == null or stage._paused:
		return false
	var host = stage._ot_approx_host
	if host == null or host.scope.get("scene") not in candidates:
		return false
	var previous: String = host.scope.scene
	var page: Dictionary = PAGES[previous]
	var scope := {"source":"OT", "scene":previous, "visit_id":previous_visit}
	if not host.active() or host.scope != scope or stage._ot_visual_scope != scope \
			or host.transition.is_active() or host.model.publication_pending \
			or host.model.visible_index != host.model.logical_to_physical[0] \
			or stage._sprite_nodes.size() != page.size() - 1 or stage._sprite_data.size() != page.size() - 1:
		return false
	for slot: String in page:
		var pin: Array = page[slot]
		var layer: Dictionary = stage._background_data if slot == "bg" else stage._sprite_data.get(slot,{})
		var node: TextureRect = stage._background if slot == "bg" else stage._sprite_nodes.get(slot)
		var asset: Dictionary = layer.get("asset", {})
		var geometry: Dictionary = asset.get("geometry", {})
		var producer: String = pin[6] if slot == "bg" and pin.size() == 7 else previous
		var request := {"source":"OT", "scene":producer, "asset_key":pin[0], "site":pin[1], "use_id":pin[2], "role":pin[3]}
		if asset.get("asset_key") != pin[0] or not _bound(previous, slot, asset, request, catalog) \
				or not Transition._same(geometry.get("native_origin"), pin[4]) or not Transition._same(geometry.get("native_size"), pin[5]) \
				or not is_instance_valid(node) or not node.is_visible_in_tree() or not node.modulate.a > 0.0 \
				or node.texture == null or not node.get_global_rect().intersects(stage.get_global_rect()):
			return false
		if slot != "bg" and (not Transition._same(layer.get("canvas"), [800,600]) \
				or not Transition._same(asset.get("ot_portrait_effect_word", 0), pin[8]) \
				or not Transition._same(layer.get("z"), pin[7]) or not _placed(layer.get("rect"), pin[6])):
			return false
		var texture: Texture2D = catalog.texture(asset, {"pc_five_canvas_filter":true}) \
				if Mapped.view_word(asset) > 0 else catalog.texture(asset)
		if texture == null:
			return false
		if node.texture != texture:
			var meta: StringName = Store.VERIFIED_RASTER_ID
			if not texture.has_meta(meta) or node.texture.get_meta(meta, "") != texture.get_meta(meta):
				return false
	return true


static func _bound(previous: String, slot: String, asset: Dictionary, request: Dictionary, catalog) -> bool:
	if asset.has(Pictures.MARKER) or asset.has("image_selection_request"):
		return asset.get(Pictures.MARKER) == true and Transition._same(asset.get("image_selection_request"), request)
	# Two chapter bookmarks preserve BG41A as its exact native file. Only
	# these backgrounds may lack a request. The actor still needs its own
	# live dispatch, and both node textures are checked against the catalog.
	if slot != "bg" or previous not in ["s01_08c1.sob", "s01_08c2.sob"] or asset.get("operation") != "file" \
			or asset.get("files") != {"main":"res://media/be/be99777567a7764ad984409301b5a85b91ab67c3701af10b1c9c4568ae2bf79b.png"}:
		return false
	var verified := Pictures.bind_at(catalog, request.scene, request.site, asset, ["background"], request.use_id)
	return verified.ok and Transition._same(verified.asset.get("image_selection_request"), request)


static func _placed(actual: Variant, expected: Array) -> bool:
	if not actual is Array or actual.size() != 4:
		return false
	for i: int in 4:
		if not (actual[i] is int or actual[i] is float) or not is_finite(actual[i]) or absf(actual[i] - expected[i]) > 0.001:
			return false
	return true
