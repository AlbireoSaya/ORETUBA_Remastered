extends RefCounted
const FastTables := preload("res://fast/extra.gd")
## Bound mode-2 EYECATCH parent call and retirement at the original lexical successor.

const Compiled := preload("res://formal/ota_compiled_program.gd")
const COMMAND := "ota.chapter_eyecatch"
const FILE := "presentation-ota-eyecatch-r06.json"
const SHA := "2ce357d064af3844bed87f97d4814b991b54894e200297152b693424a831ab66"
const CHILD_RET := 10336
const PARENT_PHASES := {"prepare": 5332, "cross_in": 5512, "motion": 9140, "hold": 9440,
	"cross_out": 9696, "clear": 9860, "release": 10116, "ret": CHILD_RET}
const FAST_PHASES := ["prepare", "clear", "release", "ret"]
const NORMAL_PHASES := ["prepare", "cross_in", "motion", "hold", "cross_out", "clear", "release", "ret"]

var _scenes: Dictionary = {}
var last_error := ""


func configure(directory: String) -> bool:
	_scenes.clear()
	last_error = ""
	var leaf := directory.path_join(FILE)
	if not FileAccess.file_exists(leaf) or FastTables.Data.Integrity.file(leaf) != SHA:
		last_error = "OTA 眼幕父调用表缺失或不符固定 SHA。"
		return false
	var original: Variant = FastTables.document(leaf)
	if not original is Dictionary or original.get("schema") != "wingless-ota-eyecatch-r06/2" \
			or original.get("source") != "OTA" or not original.get("scenes") is Dictionary \
			or original["scenes"].size() != 52:
		last_error = "OTA 眼幕父调用表未含52个原场。"
		return false
	_scenes = original["scenes"]
	return true


static func recognizes(ref: Dictionary, step: Dictionary) -> bool:
	if ref.get("source") != "OTA" or step.get("kind") != "action":
		return false
	var parameters: Variant = step.get("args", {}).get("parameters")
	return parameters is Dictionary and parameters.get("family") == "眼幕"


func make_plan(store, ref: Dictionary, step: Dictionary, epoch: String, visit: String, ctrl: bool) -> Dictionary:
	if not recognizes(ref, step):
		return {"kind": "unhandled"}
	if epoch.is_empty() or visit.is_empty() or _scenes.is_empty():
		return _blocked(last_error if not last_error.is_empty() else "OTA 眼幕无有效会话或原用点表。")
	var recipe: Dictionary = _scenes.get(ref.get("scene"), {})
	if not _matches_source(ref, step, recipe) or not Compiled.admits(ref, step) or not _declared_return(store, ref, recipe):
		return _blocked("OTA 眼幕原父、资源或回父首记录不符。")
	var marker := _call(ref, step, recipe)
	var action := step.duplicate(true)
	action["command"] = COMMAND
	action["wait"] = "complete"
	action["args"]["confirm_modifier_ctrl"] = ctrl
	action["args"]["eye_recipe"] = recipe.duplicate(true)
	action["args"]["eye_call"] = marker
	return {"kind": "action", "action": action, "operation_id": _operation(marker, epoch, visit)}


static func matches_action(ref: Dictionary, action: Dictionary) -> bool:
	var args: Dictionary = action.get("args", {})
	var marker: Dictionary = args.get("eye_call", {})
	var recipe: Dictionary = args.get("eye_recipe", {})
	var epoch: String = action.get("epoch", "")
	var visit: String = action.get("visit_id", "")
	if action.get("command") != COMMAND or action.get("wait") != "complete" or marker.is_empty() \
			or epoch.is_empty() or visit.is_empty():
		return false
	var original := action.merged({"command": marker.get("original_command")}, true)
	return (_matches_source(ref, original, recipe) and marker == _call(ref, original, recipe)
		and Compiled.admits(ref, original)
		and action.get("operation_id") == _operation(marker, epoch, visit))


func attest(store, ref: Dictionary, step: Dictionary, receipt: Dictionary, action: Dictionary,
		epoch: String, visit: String) -> String:
	var proof := make_plan(store, ref, step, epoch, visit, false)
	if proof.get("kind") != "action" or not matches_action(ref, action):
		return "OTA 眼幕回父缺少本次原父调用。"
	var args: Dictionary = action.get("args", {})
	var marker: Dictionary = proof["action"]["args"]["eye_call"]
	var recipe: Dictionary = proof["action"]["args"]["eye_recipe"]
	if args.get("eye_call") != marker or args.get("eye_recipe") != recipe \
			or action.get("operation_id") != proof.operation_id or receipt.get("operation_id") != proof.operation_id \
			or receipt.get("eye_call") != marker or receipt.get("epoch") != epoch or receipt.get("visit_id") != visit:
		return "OTA 眼幕回执来自不同父调用或访次。"
	if receipt.get("ok") != true or receipt.get("status") != "complete" or receipt.get("site") != marker.site \
			or receipt.get("child_ret") != CHILD_RET or receipt.get("return_site") != marker.return_site \
			or receipt.get("released") != true or receipt.get("layers") != recipe.layers.size() \
			or not _retired(recipe, receipt):
		return "OTA 眼幕未完成原清退及精确回父。"
	return ""


static func _matches_source(ref: Dictionary, step: Dictionary, recipe: Dictionary) -> bool:
	var origin: Dictionary = step.get("origin", {})
	var site: Variant = origin.get("site")
	var args: Dictionary = step.get("args", {})
	var p: Variant = args.get("parameters")
	var opcode: Variant = site.get("opcode") if site is Dictionary else null
	if (recipe.is_empty() or not site is Dictionary or not p is Dictionary or not recognizes(ref, step)
			or ref.get("scene") != recipe.scene or ref.get("step") != recipe.step or step.get("id") != recipe.step
			or origin.get("system") != "OTA" or origin.get("source_sha256") != recipe.parent_tob_sha256
			or site.get("coordinate") != "TOB_FILE" or site.get("offset") != recipe.site
			or site.get("record_sha256") != recipe.record_sha256 or (opcode != null and opcode != -1)
			or p.get("mode") != 2 or not _same_parameters(p.get("args"), recipe.args) or p.get("start") != recipe.site
			or p.get("end") != recipe.resume or args.get("next", {}).get("lexical", {}).get("offset") != recipe.resume):
		return false
	return _resources(args.get("resources", []), recipe)


static func _same_parameters(actual: Variant, expected: Array) -> bool:
	if not actual is Array or actual.size() != expected.size():
		return false
	for index: int in expected.size():
		if actual[index] != expected[index]:
			return false
	return true


static func _resources(resources: Array, recipe: Dictionary) -> bool:
	var images := {}
	var programs := 0
	for request: Dictionary in resources:
		match request.get("role"):
			"system.eye_draw_recipe_image":
				var use_id := int(request.get("use_id", -1))
				if use_id < 0 or images.has(use_id):
					return false
				images[use_id] = request
			"system.eye_sob_call":
				if request.get("use_id") != recipe.child_use_id or request.get("asset_key") != "ota:script.lpk:eyecatch.sob" \
						or request.get("site") != "tob:%d:expr:%d" % [int(recipe.site), int(recipe.original_native_call)]:
					return false
				programs += 1
	if images.size() != recipe.layers.size() or programs != 1:
		return false
	for layer: Dictionary in recipe.layers:
		var source: Dictionary = images.get(int(layer.use_id), {})
		if source.get("asset_key") != layer.asset_key or source.get("site") != layer.resource_site \
				or Compiled.resource_canonical(source) != layer.canonical_id:
			return false
	return true


static func _declared_return(store, ref: Dictionary, recipe: Dictionary) -> bool:
	var doc: Dictionary = store.load_scene("OTA", ref["scene"])
	var target: Dictionary = store.next_reference(doc, ref["step"])
	if target.get("source") != "OTA" or target.get("scene") != ref["scene"] or target.get("step") != recipe.successor.step:
		return false
	var next: Dictionary = store.step_at(doc, target["step"])
	var origin: Dictionary = next.get("origin", {})
	var site: Variant = origin.get("site")
	return site is Dictionary and origin.get("source_sha256") == recipe.parent_tob_sha256 \
		and site.get("coordinate") == "TOB_FILE" and site.get("offset") == recipe.resume \
		and site.get("opcode") == recipe.successor.opcode and site.get("record_sha256") == recipe.successor.record_sha256


static func _retired(recipe: Dictionary, receipt: Dictionary) -> bool:
	var trace: Variant = receipt.get("trace")
	var fast: Variant = receipt.get("initial_fast")
	if not trace is Array or not fast is bool:
		return false
	var phases: Array = FAST_PHASES if fast else NORMAL_PHASES
	if trace.size() != phases.size():
		return false
	for index: int in phases.size():
		var name: String = phases[index]
		var phase: Variant = trace[index]
		if not phase is Dictionary or phase.get("phase") != name or phase.get("child_pc") != PARENT_PHASES[name]:
			return false
		if name == "motion":
			var registered: Variant = phase.get("registered_sites")
			if not registered is Array or registered.size() != recipe.motion.size() or phase.get("retire_site") != 9364:
				return false
			if phase.get("illustration_site") != recipe.illustration_motion.site:
				return false
			for slot: int in registered.size():
				if registered[slot] != recipe.motion[slot].site:
					return false
		if name == "release" and phase.get("asset_release_pc") != 10296:
			return false
	return true


static func _call(ref: Dictionary, step: Dictionary, recipe: Dictionary) -> Dictionary:
	return {"source": "OTA", "scene": ref["scene"], "step": ref["step"], "site": recipe.site,
		"return_site": recipe.resume, "child_ret": CHILD_RET, "child_sha256": recipe.child_sha256,
		"body_sha256": recipe.parent_tob_sha256, "record_sha256": recipe.record_sha256,
		"original_command": step["command"]}


static func _operation(marker: Dictionary, epoch: String, visit: String) -> String:
	return "OTA/%s/%s/%s@%d/eyecatch" % [epoch, visit, marker["scene"], int(marker["site"])]


static func _blocked(reason: String) -> Dictionary:
	return {"kind": "blocked", "reason": reason}
