extends RefCounted
## Exact original OT H0 requests between the reviewed paired source-program intervals.

const Integrity := preload("res://fast/integrity.gd")
const Pictures := preload("res://formal/ot_picture_calls.gd")
const Eye14A := preload("res://formal/ot_eyecatch_14a.gd")
const COMMAND := "ot.native_eyecatch"
const FILE := "presentation-ot-native-eyecatch-r01.json"
const FILE_BYTES := 416890
const SHA := "90801b65687b71b6b0ab9d098d00954359026bc09ea5238ac3bc8996f9da7314"
# UTF-8 byte ranges for the pinned JSON. test_ot_eyecatch.gd checks
# every range against the decoded document, including numeric types.
const PARENTS := {
	"s01_03a.sob": Vector2i(4323, 9036),
	"s01_05.sob": Vector2i(14328, 18192),
	"s01_05a.sob": Vector2i(18207, 23702),
	"s01_07a.sob": Vector2i(28419, 33915),
	"s01_08a.sob": Vector2i(33930, 39426),
	"s01_09a.sob": Vector2i(39441, 44946),
	"s01_10a.sob": Vector2i(44961, 49682),
	"s01_11a.sob": Vector2i(49697, 54434),
	"s01_12a.sob": Vector2i(54449, 59185),
	"s01_13a.sob": Vector2i(59200, 63937),
	"s01_14a.sob": Vector2i(63952, 68689),
	"s01_15a.sob": Vector2i(68704, 73427),
	"s02_02a.sob": Vector2i(73442, 78179),
	"s02_04a.sob": Vector2i(82928, 87650),
	"s02_05a.sob": Vector2i(87665, 92388),
	"s02_06a.sob": Vector2i(92403, 97140),
	"s02_08a.sob": Vector2i(106605, 111327),
	"s02_09a.sob": Vector2i(111342, 116078),
	"s02_10.sob": Vector2i(116092, 119963),
	"s02_10b.sob": Vector2i(119978, 125498),
	"s02_11a.sob": Vector2i(125513, 130249),
	"s02_12a.sob": Vector2i(130264, 135784),
	"s02_13a.sob": Vector2i(135799, 141317),
	"s02_14a.sob": Vector2i(141332, 146853),
	"s02_15a.sob": Vector2i(146868, 151590),
	"s03_02a.sob": Vector2i(151605, 155923),
	"s03_03a.sob": Vector2i(155938, 160675),
	"s03_04a1.sob": Vector2i(160691, 165424),
	"s03_04a2.sob": Vector2i(165440, 170173),
	"s03_05a.sob": Vector2i(170188, 174926),
	"s03_07a1.sob": Vector2i(174942, 179690),
	"s03_07a2.sob": Vector2i(179706, 184454),
	"s03_08a.sob": Vector2i(184469, 189190),
	"s03_09a1.sob": Vector2i(189206, 193941),
	"s03_09a2.sob": Vector2i(193957, 198692),
	"s03_10a.sob": Vector2i(198707, 203427),
	"s03_11a.sob": Vector2i(203442, 208164),
	"s03_12a.sob": Vector2i(208179, 212901),
	"s03_14a.sob": Vector2i(217626, 222347),
	"s03_15a.sob": Vector2i(222362, 227085),
	"s03_16a.sob": Vector2i(227100, 231836),
	"s03_17a.sob": Vector2i(231851, 237356),
	"s03_18a.sob": Vector2i(237371, 242892),
	"s03_19a.sob": Vector2i(242907, 248429),
	"s03_20a.sob": Vector2i(248444, 253164),
	"s03_21a.sob": Vector2i(253179, 257901),
	"s03_21c.sob": Vector2i(257916, 262638),
	"s03c_02a.sob": Vector2i(262654, 267387),
	"s03c_03a.sob": Vector2i(267403, 272138),
	"s03c_04a.sob": Vector2i(272154, 276904),
	"s03c_05a.sob": Vector2i(276920, 281654),
	"s04_01a.sob": Vector2i(281669, 285974),
	"s04_02a.sob": Vector2i(285989, 290288),
	"s04_03a.sob": Vector2i(290303, 294611),
	"s04_05a.sob": Vector2i(298919, 303220),
	"s04_05b.sob": Vector2i(303235, 307956),
	"s04_06l.sob": Vector2i(311845, 316150),
	"s04_07a.sob": Vector2i(316165, 320468),
	"s04_08a.sob": Vector2i(320483, 325203),
	"s04_09a.sob": Vector2i(325218, 330737),
	"s04_10a.sob": Vector2i(330752, 336271),
	"s04_11a.sob": Vector2i(336286, 341805),
	"s04_12a.sob": Vector2i(341820, 346542),
	"s04_13a.sob": Vector2i(346557, 351276),
	"s04_15a.sob": Vector2i(351291, 356013),
	"s04_16a.sob": Vector2i(356028, 360750),
	"s04_17a.sob": Vector2i(360765, 365486),
	"s04_18a.sob": Vector2i(365501, 370223),
	"s04_19a.sob": Vector2i(370238, 374976),
	"s04_20a.sob": Vector2i(374991, 379732),
	"s04_21a.sob": Vector2i(379747, 384485),
	"s04_22a.sob": Vector2i(384500, 389239),
	"s04_23a.sob": Vector2i(389254, 393995),
	"s04_24a.sob": Vector2i(394010, 398749),
	"s04_25a.sob": Vector2i(398764, 403498),
	"s04_26a.sob": Vector2i(403513, 408235),
	"s04_28a.sob": Vector2i(412961, 416845),
	"s01_02c.sob": Vector2i(25, 4308),
	"s01_04a.sob": Vector2i(9051, 14314),
	"s01_06a.sob": Vector2i(23717, 28404),
	"s02_03a.sob": Vector2i(78194, 82913),
	"s02_07a1.sob": Vector2i(97156, 101865),
	"s02_07a2.sob": Vector2i(101881, 106590),
	"s03_13a.sob": Vector2i(212916, 217611),
	"s04_04a.sob": Vector2i(294626, 298904),
	"s04_06k.sob": Vector2i(307971, 311830),
	"s04_27a.sob": Vector2i(408250, 412946),
}
static var _verified_packet := PackedByteArray()


static func inline_dispatch(recipe: Dictionary) -> bool:
	var dispatch: Dictionary = recipe.get("dispatch", {})
	return dispatch.get("kind") == "after_verified_wait" and dispatch.get("site") == recipe.get("before_pc")


static func retained_pair(recipe: Dictionary) -> Array:
	var pairs: Array = recipe.get("dispatch", {}).get("retained_pair", [])
	return pairs if inline_dispatch(recipe) and pairs.size() == 2 and pairs[1] == recipe.get("before_pc") else []


static func retained_site(recipe: Dictionary, action: Dictionary) -> int:
	var pair := retained_pair(recipe)
	var site: Dictionary = action.get("origin", {}).get("site", {})
	var offset: Variant = site.get("offset")
	if (pair.is_empty() or (offset != pair[0] and offset != pair[1]) or action.get("command") != "ot.stage_approx"
			or action.get("verified_source_cue") != true or action.get("approx_guard_skip") != true
			or action.get("id") != "ot-approx:%s:%d" % [recipe.scene, int(offset)]
			or site.get("coordinate") != "SOB_CODE"
			or action.get("origin", {}).get("system") != "original_source"
			or site.get("callee") != (106396 if offset == pair[0] else 105816)):
		return -1
	var flags: Dictionary = action.get("source_flags", {})
	var gates: Array = action.get("args", {}).get("source_gates", [])
	if (not flags.get("864") is int or flags["864"] != 0 or not flags.get("905") is int or flags["905"] != 0
			or gates.size() != 2 or not gates[0] is Dictionary or not gates[1] is Dictionary
			or gates[0].size() != 2 or gates[1].size() != 2 or gates[0].get("flag") != 905 or gates[0].get("equals") != 0
			or gates[1].get("flag") != 864 or gates[1].get("not_equals") != 0):
		return -1
	return int(offset)


static func recipe_for(root: String, scene: String) -> Dictionary:
	if scene == Eye14A.SCENE:
		return Eye14A.recipe_for(root)
	if not PARENTS.has(scene):
		return {}
	var file := FileAccess.open(root.path_join(FILE), FileAccess.READ)
	if not file or file.get_length() != FILE_BYTES:
		return {}
	var packet := file.get_buffer(FILE_BYTES)
	if packet.size() != FILE_BYTES or file.get_length() != FILE_BYTES:
		return {}
	file.close()
	# Compare the whole live file, then parse only the requested object
	# from those exact bytes. Workers do not access the shared packet.
	if not Thread.is_main_thread() or packet != _verified_packet:
		if Integrity.digest(packet) != SHA:
			return {}
		if Thread.is_main_thread():
			_verified_packet = packet
	var span: Vector2i = PARENTS[scene]
	var recipe: Variant = JSON.parse_string(packet.slice(span.x, span.y).get_string_from_utf8())
	return recipe if recipe is Dictionary and recipe.get("scene") == scene else {}


static func inline_parent_at(root: String, scene: String, before: Dictionary) -> Dictionary:
	if before.get("command") != "ot.stage_approx" or before.get("verified_source_cue") != true:
		return {}
	var recipe := recipe_for(root, scene)
	if not inline_dispatch(recipe) or before.get("id") != recipe.get("before"):
		return {}
	var site: Dictionary = before.get("origin", {}).get("site", {})
	if (before.get("origin", {}).get("system") != "original_source" or site.get("coordinate") != "SOB_CODE"
			or site.get("offset") != recipe.before_pc or site.get("callee") != 105816):
		return {}
	return recipe


static func parent_at(root: String, scene: String, next: Dictionary) -> Dictionary:
	var recipe := recipe_for(root, scene)
	if recipe.is_empty() or inline_dispatch(recipe) or next.get("id") != recipe.after or next.get("command") != "ot.stage_approx" \
			or next.get("verified_source_cue") != true:
		return {}
	var origin: Dictionary = next.get("origin", {})
	var site: Dictionary = origin.get("site", {})
	if (origin.get("system") != "original_source" or site.get("coordinate") != "SOB_CODE"
			or site.get("offset") != recipe.after_pc or site.get("callee") != recipe.next_helper
			or recipe.before not in next.get("approx_chain", [])):
		return {}
	return recipe


static func for_action(root: String, location: Dictionary, action: Dictionary) -> Dictionary:
	var recipe := recipe_for(root, location.get("scene",""))
	if recipe.is_empty() or action.get("command") != COMMAND or action.get("wait") != "complete":
		return {}
	var entry := "ot-native-eye:%s:%d" % [recipe.scene, int(recipe.call_pc)]
	var args: Dictionary = action.get("args",{})
	var child: Dictionary = args.get("child",{})
	var site: Dictionary = action.get("origin",{}).get("site",{})
	var caller: Dictionary = child.get("caller",{})
	var inline := inline_dispatch(recipe)
	if (location.get("source") != "OT" or action.get("id") != entry or location.get("step") != entry
			or args.get("source") != "OT" or args.get("scene") != recipe.scene
			or args.get("request_pc") != recipe.call_pc or args.get("yield_pc") != recipe.yield_pc or args.get("resume_pc") != recipe.resume_pc
			or site.get("coordinate") != "SOB_CODE" or site.get("offset") != recipe.call_pc
			or action.get("origin",{}).get("source_sha256") != recipe.source_sha256
			or child.get("callee") != {"source":"OT","scene":"eyecatch.sob"}
			or caller.get("source") != "OT" or caller.get("scene") != recipe.scene
			or (args.get("after_wait",false) != inline)
			or caller.get("step") != (recipe.before if inline else recipe.after)
			or child.get("request_pc") != recipe.call_pc or child.get("yield_pc") != recipe.yield_pc or child.get("resume_pc") != recipe.resume_pc
			or child.get("epoch") != location.get("epoch") or child.get("visit_id") != location.get("visit_id")
			or child.get("stack_frame_id") != action.get("operation_id")):
		return {}
	return recipe


static func materialize(catalog, rows: Array) -> Dictionary:
	var layers := {}
	for layer: Dictionary in rows:
		var request: Dictionary = layer.request
		var choice: Dictionary = catalog.picture_selection(request, {"original_site_admitted": true})
		if (choice.get("evidence",{}).get("native_identity") != layer.native_identity
				or choice.get("gate_policy",{}).get("kind") != "exact_original_dispatch"
				or not choice.get("rendition") is Dictionary):
			return {}
		var texture: Texture2D = catalog.picture_selection_texture(choice)
		var full: Array = layer.size
		if texture == null or full[0] <= 0 or full[1] <= 0:
			return {}
		var physical := Vector2i(texture.get_size())
		if physical.x * int(full[1]) != physical.y * int(full[0]):
			return {}
		var key: String = request.asset_key
		var asset := {"operation":"file","asset_key":key,"files":{},"geometry":{"native_size":full},
			Pictures.MARKER:true,"image_selection_request":request}
		var p: Array = layer.start
		layers[layer.name] = {"asset":asset,"rect":[p[0],p[1],full[0],full[1]],"canvas":[800,600],
			"z":-int(layer.sort),"opacity":float(p[2])/255.0,"clip_to_canvas":true}
	return layers
