extends RefCounted

const DataPaths := preload("res://formal/data_paths.gd")
const Integrity := preload("res://fast/integrity.gd")
const FILM_CONTRACT_HASHES := [
	"6c15656815210fe216c10b2002f3eab38c3192b3d21f8d2c939eda1f6f65a63c",
	"59fed3658ab95adde761e19d091cf2e412b97919430380c14d94af3749c3c857",
]
const AfterStory := preload("res://formal/side_ota.gd")
const NavelPlus := preload("res://formal/side_np.gd")
const Misaki := preload("res://formal/side_misaki.gd")

var store: Object
var product: Dictionary
var films: Dictionary
var ota: RefCounted
var np: RefCounted
var misaki: RefCounted


func configure(execution_store: Object, _flow: Object, flow_root: String) -> bool:
	store = execution_store
	var catalog: Variant = JSON.parse_string(FileAccess.get_file_as_string(flow_root.path_join("产品入口.json")))
	if not catalog is Dictionary or catalog.get("schema") != "g01-product-entries/1":
		return false
	product = catalog
	films = _film_entries(DataPaths.root().path_join("影片合同-r01.json"))
	ota = AfterStory.new(self, flow_root)
	np = NavelPlus.new(self)
	misaki = Misaki.new(self)
	return ota.ready()


func _film_entries(path: String) -> Dictionary:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null or file.get_length() > Integrity.LIMIT:
		return {}
	var bytes := file.get_buffer(file.get_length())
	if Integrity.digest(bytes) not in FILM_CONTRACT_HASHES:
		return {}
	var catalog: Variant = JSON.parse_string(bytes.get_string_from_utf8().trim_prefix("\ufeff"))
	if catalog is Dictionary and catalog.get("schema") == "vn-film-contract/1" and catalog.get("entries") is Dictionary:
		return catalog.entries
	return {}


func work_entries() -> Array[Dictionary]:
	var entries: Array[Dictionary] = []
	for row: Dictionary in product.get("entries", []):
		if row.get("listing") == "always":
			entries.append(row.duplicate(true))
	return entries


func begin_work(id: String, state: Dictionary, epoch: String, visit_id: String) -> Dictionary:
	if id == "trial-ot-s01":
		return go(story_ref("OT", "s01_01a.sob"), state)
	if id == "trial-ota-11":
		return ota.begin_work({"node_id": "OTA:11_1a", "trial": true}, state, epoch)
	for row: Dictionary in work_entries():
		if row["id"] != id:
			continue
		var args: Dictionary = row["arguments"]
		match row["handler"]:
			"ot.new_game":
				return {"kind": "jump", "target": store.entry(), "state": state}
			"ota.enter_work":
				return ota.begin_work(row, state, epoch)
			"np.enter_asuka_work":
				return np.begin_work(args, state, epoch, visit_id)
	return blocked("正式作品入口不存在")


func begin_flow_route(entry_id: String, state: Dictionary, epoch: String) -> Dictionary:
	return ota.begin_flow_route(entry_id, state, epoch)


func prepare_np_r10() -> bool:
	return np != null and np.prepare_r10()


func np_r10_ref(node_id: String) -> Dictionary:
	return np.r10_ref(node_id)


func np_r10_node(node_id: String) -> Dictionary:
	return np.r10_node(node_id)


func plan_np_r10(method: StringName, ref: Dictionary, step: Dictionary, state: Dictionary, context: Dictionary,
		payload: Variant = null) -> Dictionary:
	return np.plan_r10(method, ref, step, state, context, payload)


func enter(ref: Dictionary, state: Dictionary, epoch: String, visit_id: String) -> Dictionary:
	match ref.get("source"):
		"OTA":
			return ota.enter(ref, state, epoch, visit_id)
		"NP":
			return np.enter(ref, state, epoch, visit_id)
	return unhandled()


func before_step(ref: Dictionary, step: Dictionary, state: Dictionary, epoch: String, visit_id: String) -> Dictionary:
	if ref.get("source") == "OTA":
		return ota.before_step(ref, step, state, epoch, visit_id)
	return unhandled()


func after_line(ref: Dictionary, step: Dictionary, state: Dictionary, _epoch: String, _visit_id: String) -> Dictionary:
	if ref.get("source") == "OTA":
		return ota.after_line(ref, step, state)
	return unhandled()


func resolve(ref: Dictionary, step: Dictionary, state: Dictionary, epoch: String, visit_id: String) -> Dictionary:
	var resolver := String(step.get("resolver", ""))
	if resolver.begins_with("ota.") or ota.owns_common_menu(ref, step) \
			or ota.owns_native_service(ref, step) or ota.owns_notice_service(ref, step) \
			or ota.owns_gallery_message(ref, step) or ota.owns_shared_voice_exit(ref, step):
		var plan: Dictionary = ota.resolve(ref, step, state, epoch, visit_id)
		return _ota_dispatch_attestation(plan, step, epoch, visit_id)
	if resolver.begins_with("np."):
		return np.resolve(ref, step, state, epoch, visit_id)
	if resolver.begins_with("otv."):
		return misaki.resolve(ref, step, state, epoch, visit_id)
	return unhandled()


func choose(ref: Dictionary, step: Dictionary, choice_id: String, state: Dictionary, epoch: String, visit_id: String) -> Dictionary:
	match ref.get("source"):
		"OTA":
			var plan: Dictionary = ota.choose(ref, step, choice_id, state, epoch, visit_id)
			return _ota_dispatch_attestation(plan, step, epoch, visit_id)
		"NP":
			return np.choose(ref, step, choice_id, state, epoch, visit_id)
	return unhandled()


func finish(ref: Dictionary, step: Dictionary, state: Dictionary, epoch: String, visit_id: String, receipt: Dictionary) -> Dictionary:
	var resolver := String(step.get("resolver", ""))
	if resolver.begins_with("ota.") or ota.owns_native_service(ref, step) \
			or ota.owns_notice_service(ref, step) or ota.owns_gallery_message(ref, step) \
			or ota.owns_common_menu(ref, step) or ota.owns_shared_voice_exit(ref, step):
		return ota.finish(ref, step, state, epoch, visit_id, receipt)
	if resolver.begins_with("np."):
		return np.finish(ref, step, state, epoch, visit_id, receipt)
	if resolver.begins_with("otv."):
		return misaki.finish(ref, step, state, epoch, visit_id, receipt)
	return unhandled()


func story_ref(source: String, scene: String, step: String = "") -> Dictionary:
	var doc: Dictionary = store.load_scene(source, scene)
	if doc.is_empty():
		return {}
	var step_id := String(doc.get("entry", "")) if step.is_empty() else step
	if store.step_at(doc, step_id).is_empty():
		return {}
	return {"source": source, "scene": scene, "step": step_id}


func node_ref(node_id: String, step: String = "") -> Dictionary:
	var divider := node_id.find(":")
	if divider < 1:
		return {}
	return story_ref(node_id.left(divider), node_id.substr(divider + 1), step)


func candidate(ref: Dictionary, step: Dictionary, source: String, scene: String) -> Dictionary:
	var doc: Dictionary = store.load_scene(ref["source"], ref["scene"])
	for target: Dictionary in step.get("candidates", []):
		if target.get("source") == source and target.get("scene") == scene:
			return store.accept_host_target(doc, step["id"], target)
	return {}


func side_state(state: Dictionary, source: String) -> Dictionary:
	return state.get("side", {}).get(source, {})


func with_side_state(state: Dictionary, source: String, value: Dictionary) -> Dictionary:
	var result := state.duplicate(true)
	if not result.has("side"):
		result["side"] = {}
	result["side"][source] = value.duplicate(true)
	return result


func blocked(reason: String) -> Dictionary:
	return {"kind": "blocked", "reason": reason}


func unhandled() -> Dictionary:
	return {"kind": "unhandled"}


func go(target: Dictionary, state: Dictionary, resolved: Dictionary = {}) -> Dictionary:
	if target.is_empty():
		return blocked("正式后继无法核对")
	var plan := {"kind": "jump", "target": target, "state": state}
	if not resolved.is_empty():
		plan["resolved"] = resolved
	return plan


func action(kind: String, command: String, args: Dictionary, state: Dictionary, media: Dictionary = {}) -> Dictionary:
	var cue := {"command": command, "args": args, "wait": "complete"}
	if not media.is_empty():
		cue["media"] = media
	return {"kind": kind, "action": cue, "state": state}


func receipt_matches(receipt: Dictionary, epoch: String, visit_id: String) -> bool:
	return not epoch.is_empty() and not visit_id.is_empty() and receipt.get("epoch") == epoch and receipt.get("visit_id") == visit_id


func player_skip_released(receipt: Dictionary) -> bool:
	var active_or_opening: bool = receipt.get("did_start") == true or (
		receipt.get("did_attempt_open") == true and receipt.get("abandoned_before_start") == true)
	return (receipt.get("cancel_input") == "player_skip" and receipt.get("state") == "cancelled"
		and receipt.get("status") in ["cancelled", "allowed_cancel"] and receipt.get("ok") == true
		and active_or_opening and receipt.get("released") == true
		and receipt.get("input_released") == true and receipt.get("original_cleanup_completed") == true)


func _ota_dispatch_attestation(plan: Dictionary, step: Dictionary, epoch: String, visit: String) -> Dictionary:
	if plan.get("kind") == "jump" and not plan.has("observed_frame") and step.get("resolver") in ["ota.control_at", "ota.open_entry"]:
		var site: Dictionary = step.get("origin", {}).get("site", {})
		plan["verified_source_return"] = true
		plan["observed_frame"] = {"epoch": epoch, "visit_id": visit, "site": int(site.get("offset", -1))}
	return plan

func film_media(id: String, ref: Dictionary, asset_key: String, use_id: int) -> Dictionary:
	var entry: Dictionary = films.get(id, {})
	var media: Dictionary = entry.get("media", {})
	var trigger: Dictionary = entry.get("trigger", {})
	if trigger.get("source") == ref["source"] and trigger.get("scene") == ref["scene"] and media.get("asset_key") == asset_key and int(media.get("use_id", -1)) == use_id:
		return {"source": media["source"], "asset_key": asset_key, "use_id": use_id, "original_site": trigger}
	return {"source": ref["source"], "asset_key": asset_key, "use_id": use_id}
