extends RefCounted
const FastTables := preload("res://fast/extra.gd")
## Exact original OT H0 requests between the reviewed paired source-program intervals.

const Pictures := preload("res://formal/ot_picture_calls.gd")
const Eye14A := preload("res://formal/ot_eyecatch_14a.gd")
const COMMAND := "ot.native_eyecatch"
const FILE := "presentation-ot-native-eyecatch-r01.json"
const SHA := "90801b65687b71b6b0ab9d098d00954359026bc09ea5238ac3bc8996f9da7314"
const PARENTS := {"s01_03a.sob": true, "s01_05.sob": true, "s01_05a.sob": true, "s01_07a.sob": true, "s01_08a.sob": true, "s01_09a.sob": true, "s01_10a.sob": true, "s01_11a.sob": true, "s01_12a.sob": true, "s01_13a.sob": true, "s01_14a.sob": true, "s01_15a.sob": true, "s02_02a.sob": true, "s02_04a.sob": true, "s02_05a.sob": true, "s02_06a.sob": true, "s02_08a.sob": true, "s02_09a.sob": true, "s02_10.sob": true, "s02_10b.sob": true, "s02_11a.sob": true, "s02_12a.sob": true, "s02_13a.sob": true, "s02_14a.sob": true, "s02_15a.sob": true, "s03_02a.sob": true, "s03_03a.sob": true, "s03_04a1.sob": true, "s03_04a2.sob": true, "s03_05a.sob": true, "s03_07a1.sob": true, "s03_07a2.sob": true, "s03_08a.sob": true, "s03_09a1.sob": true, "s03_09a2.sob": true, "s03_10a.sob": true, "s03_11a.sob": true, "s03_12a.sob": true, "s03_14a.sob": true, "s03_15a.sob": true, "s03_16a.sob": true, "s03_17a.sob": true, "s03_18a.sob": true, "s03_19a.sob": true, "s03_20a.sob": true, "s03_21a.sob": true, "s03_21c.sob": true, "s03c_02a.sob": true, "s03c_03a.sob": true, "s03c_04a.sob": true, "s03c_05a.sob": true, "s04_01a.sob": true, "s04_02a.sob": true, "s04_03a.sob": true, "s04_05a.sob": true, "s04_05b.sob": true, "s04_06l.sob": true, "s04_07a.sob": true, "s04_08a.sob": true, "s04_09a.sob": true, "s04_10a.sob": true, "s04_11a.sob": true, "s04_12a.sob": true, "s04_13a.sob": true, "s04_15a.sob": true, "s04_16a.sob": true, "s04_17a.sob": true, "s04_18a.sob": true, "s04_19a.sob": true, "s04_20a.sob": true, "s04_21a.sob": true, "s04_22a.sob": true, "s04_23a.sob": true, "s04_24a.sob": true, "s04_25a.sob": true, "s04_26a.sob": true, "s04_28a.sob": true, "s01_02c.sob": true, "s01_04a.sob": true, "s01_06a.sob": true, "s02_03a.sob": true, "s02_07a1.sob": true, "s02_07a2.sob": true, "s03_13a.sob": true, "s04_04a.sob": true, "s04_06k.sob": true, "s04_27a.sob": true}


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
	var path := root.path_join(FILE)
	if not FileAccess.file_exists(path) or FastTables.Data.Integrity.file(path) != SHA:
		return {}
	var doc: Variant = FastTables.document(path)
	if not doc is Dictionary or doc.get("schema") != "wingless-ot-native-eyecatch/1":
		return {}
	return doc.get("scenes", {}).get(scene, {})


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
