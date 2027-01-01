extends RefCounted
const StepIndex := preload("res://fast/menus.gd")
## Read-only menu rows from the same localized sources used by the story.
## The consumer owns chapter locks, historical evidence and graph-only selections.

const Text := preload("res://formal/script_text_format.gd")
const Store := preload("res://formal/vendor/execution_store.gd")
const Paths := preload("res://formal/data_paths.gd")
const OTControls := preload("res://formal/controls_ot.gd")
const OTAMenus := preload("res://formal/ota_choice_ops.gd")
const OTACompiled := preload("res://formal/ota_compiled_program.gd")
const OTARoute13 := preload("res://formal/side_ota_route13_choice.gd")
const NPGraph := preload("res://formal/np_r10_graph.gd")
const PreludeMenus := preload("res://formal/prelude_long_choices.gd")
const R_ORIGIN := "OTR:s03c_01d.tob"
const R_DISPLAY := "OT:s03c_01d.sob"
const R_STEP := "host-otr.ai_choice_01d"

var _root := ""
var _by_group := {}
var _by_node := {}
var _rows := {}
var _store: Store
var _ota_store: Store
var _np: NPGraph


func configure(history: RefCounted, formal_data_root: String) -> void:
	_root = formal_data_root
	_by_group.clear()
	_by_node.clear()
	_rows.clear()
	_store = null
	_ota_store = null
	_np = null
	for edge: Dictionary in history._edges.values():
		var number := _choice_row(edge)
		if number < 0:
			continue
		var anchor: Dictionary = edge["source_anchor"]
		var origin: String = edge["from"]
		var pc := int(anchor.get("offset", -1))
		if pc < 0:
			continue
		if origin.begins_with("OT:") and anchor.get("coordinate") == "SOB_CODE" \
				and edge.get("evidence", []).has("OTChoice"):
			_register(origin, origin, "native-choice-%d" % pc).edges.append(edge)
		elif origin.begins_with("NP:") and anchor.get("coordinate") == "CONTROLLER_BCS_CODE":
			var owner: String = edge.get("owning_node", "")
			if owner.begins_with("NP:") and owner.ends_with(":start_oretuba"):
				_register(origin, owner, "start_oretuba/CODE/%d" % pc).edges.append(edge)
	for menu: Dictionary in history._read_jsonl(_root.path_join(Paths.FLOW_DIRECTORY).path_join("原位菜单-r02.jsonl")):
		if menu.get("source") == "OTA" and menu.get("resolver") == "ota.choice_at":
			var scene: String = menu["scene"]
			var node := "OTA:" + scene
			_register(node, node, "ota:%s:%d" % [scene, int(menu["wait_offset"])])["record"] = menu
	_register(R_DISPLAY, R_ORIGIN, R_STEP)
	if history.has_chapter_directory():
		_register_prelude(history._chapter_directory.layout_edges)


func menus_for_node(node_id: String) -> Dictionary:
	var result := {}
	for group: String in _by_node.get(node_id, []):
		var rows := menu_for_group(group)
		if not rows.is_empty():
			result[group] = rows
	return result


func menu_for_group(group: String) -> Array[Dictionary]:
	return _menu_rows(group).duplicate(true)


# Only the choice proof borrows these localized source rows. Callers outside
# the model still receive detached copies, including nested outcome cases.
func _menu_rows(group: String) -> Array[Dictionary]:
	var site: Dictionary = _by_group.get(group, {})
	if site.is_empty():
		return []
	if not _rows.has(group):
		var native := _read_rows(site)
		var translated: Dictionary = Text.menu(group).get("options", {})
		for row: Dictionary in native:
			var label: Variant = translated.get(row.native_id, translated.get(row.id))
			if label is String and not label.is_empty():
				row.text = label
		_rows[group] = native
	return _rows[group]


func all_menus() -> Dictionary:
	var result := {}
	for group: String in _by_group:
		var rows := menu_for_group(group)
		if not rows.is_empty():
			result[group] = rows
	return result


func _register(display: String, origin: String, step: String) -> Dictionary:
	var group := origin + "@" + step
	if not _by_group.has(group):
		_by_group[group] = {"display": display, "origin": origin, "step": step, "edges": [], "record": {}}
		_by_node.get_or_add(display, []).append(group)
	return _by_group[group]


func _register_prelude(edges: Array) -> void:
	var path := _root.path_join("prelude-chapters/prelude-long-choice").path_join(PreludeMenus.CONTRACT)
	if not FileAccess.file_exists(path) or FileAccess.get_sha256(path) != PreludeMenus.CONTRACT_SHA:
		return
	var contract: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(path))
	for scene: String in contract["menus"]:
		var menu: Dictionary = contract["menus"][scene]
		var node := "Prelude:" + scene
		var site := _register(node, node, menu["select_id"])
		site["record"] = menu
		for edge: Dictionary in edges:
			if edge.get("from") == node and not edge.get("choice_rows", []).is_empty():
				site.edges.append(edge)


func _read_rows(site: Dictionary) -> Array[Dictionary]:
	match site.origin.get_slice(":", 0):
		"OT": return _read_ot(site)
		"OTA": return _read_ota(site)
		"OTR": return _read_otr(site)
		"NP": return _read_np(site)
		"Prelude": return _read_prelude(site)
	return []


func _execution_store() -> Store:
	if _store == null:
		_store = Store.new()
		_store.open_manifest(_root.path_join(Paths.EXECUTION_MANIFEST), _root.path_join(Paths.TEXT_DIRECTORY))
	return _store


func _read_ot(site: Dictionary) -> Array[Dictionary]:
	var store := _execution_store()
	var name: String = site.origin.get_slice(":", 1)
	var step:=StepIndex.find(store,"OT",name,site.step)
	if step.is_empty():
		var scene := store.load_scene("OT", name)
		step=store.step_at(scene, site.step)
	var args: Dictionary = step.get("args", {})
	var actual_edges: Array = args.get("cases", [])
	if step.get("resolver") != "ot.plan_choice" or args.get("node_id") != site.origin \
			or actual_edges.size() != site.edges.size() or not site.edges.all(actual_edges.has):
		return []
	var menu_can_be_skipped := OTControls.PRE_MENU_GATES.has(name)
	var rows: Array[Dictionary] = []
	for option: Dictionary in args.get("options", []):
		var index := rows.size()
		var id := "row-%d" % index
		if option.get("row") != index or option.get("id") != id or not _text(option.get("label")):
			return []
		var cases: Array[Dictionary] = []
		var available := true
		var contextual := menu_can_be_skipped
		for edge: Dictionary in site.edges:
			if _choice_row(edge) != index:
				continue
			var destination := _candidate(step, edge["to"])
			var condition: Dictionary = edge["condition"]
			if destination.is_empty() or condition.get("accepted_row") != index:
				return []
			var gate: Variant = condition.get("script_row_gate")
			var relevant_gate: bool = gate is Dictionary and gate.get("row") == index
			available = available and condition.get("record_mask_byte", -1) == 0 \
				and (condition.get("disabled_by_scene") == false or relevant_gate)
			contextual = contextual or relevant_gate or condition.get("path_conditions", []).any(
				func(path: Dictionary) -> bool: return not path.get("guards", []).is_empty())
			cases.append(_target(edge["to"], destination["step"], -1, edge["edge_id"], condition))
		if cases.is_empty():
			return []
		rows.append(_row(site, id, id, option["label"], available, contextual, cases))
	return rows


func _compiled_ota_store() -> Store:
	if _ota_store == null:
		var path := _root.path_join(OTACompiled.ROOT).path_join("manifest.json")
		if not FileAccess.file_exists(path) or FileAccess.get_sha256(path) != OTACompiled.INDEX_SHA:
			return null
		_ota_store = Store.new()
		if not _ota_store.open_manifest(path, _root.path_join(Paths.TEXT_DIRECTORY)):
			_ota_store = null
	return _ota_store


func _read_ota(site: Dictionary) -> Array[Dictionary]:
	var store := _compiled_ota_store()
	if store == null:
		return []
	var scene: String = site.record["scene"]
	var step:=StepIndex.find(store,"OTA",scene,site.step)
	if step.is_empty():
		var doc := store.load_scene("OTA", scene)
		step=store.step_at(doc, site.step)
	var reference := {"source": "OTA", "scene": scene, "step": site.step}
	var menu: Dictionary = step.get("args", {}).get("choice", {})
	if menu != site.record:
		return []
	if scene == OTARoute13.SCENE:
		if step.get("resolver") != "ota.route13.choice_wait_pending" or OTARoute13.source_position(reference, step) != menu["wait_offset"]:
			return []
	elif OTAMenus.cursor(reference, step).get("site") != menu["wait_offset"]:
		return []
	var labels: Dictionary = Text.menu(site.origin + "@" + site.step).get("options", {})
	if labels.size() != menu["options"].size():
		return []
	var rows: Array[Dictionary] = []
	for option: Dictionary in menu["options"]:
		var index := rows.size()
		var id: String = option.get("id", "")
		if not OTAMenus._option_bound(option, index) or not _text(labels.get(id)):
			return []
		var target: Dictionary = option["target"]
		var node := _node(target)
		var offset := int(target["original_offset"])
		var target_step := "ota:%s:%d" % [target["scene"], offset]
		var case := _target(node, target_step, offset, "", {"branch_attempts": option["branch_attempts"]})
		rows.append(_row(site, id, id, labels[id], true, false, [case]))
	return rows


func _read_otr(site: Dictionary) -> Array[Dictionary]:
	var store := _execution_store()
	var scene := store.load_scene("OTR", site.origin.get_slice(":", 1))
	var step := store.step_at(scene, site.step)
	if step.get("resolver") != "otr.ai_choice_01d":
		return []
	var native: Array = []
	for control: Dictionary in scene.get("native_controls", []):
		var body: Dictionary = control.get("step", {})
		if body.get("id") == "native-15209":
			native = body.get("args", {}).get("options", [])
	var outcomes: Array = step.get("args", {}).get("r_accepted_rows", [])
	if native.size() != 2 or outcomes.size() != native.size():
		return []
	var rows: Array[Dictionary] = []
	for option: Dictionary in native:
		var index := rows.size()
		var outcome: Dictionary = outcomes[index]
		var node := "OTR:" + str(option.get("target", ""))
		var target := _candidate(step, node)
		if option.get("row") != index or outcome.get("row") != index or outcome.get("target") != option.get("target") \
				or target.is_empty() or not _text(option.get("label")):
			return []
		var id := "row-%d" % index
		var case := _target(node, target["step"], -1, "", {"origin_record": outcome.get("origin_record")})
		var row := _row(site, id, id, option["label"], true, true, [case])
		if node == "OTR:s03c_01d1.tob":
			var child := store.load_scene("OTR", target["scene"])
			var dispatch := store.step_at(child, target["step"])
			var rejoin := _candidate(dispatch, "OT:s03c_01e.sob")
			if dispatch.get("resolver") == "otr.ai_rejoin_ot_shared_after_native" and not rejoin.is_empty():
				row["display_target"] = _node(rejoin)
		rows.append(row)
	return rows


func _read_np(site: Dictionary) -> Array[Dictionary]:
	if _np == null:
		_np = NPGraph.new()
		if not _np.configure(NPGraph.DEFAULT_ROOT, true):
			_np = null
			return []
	var step := _np.step_record(site.step)
	var control: Dictionary = step.get("np_node", {}).get("control", {})
	var options: Array = step.get("np_choice_rows", [])
	if control.get("kind") != "choice" or options.size() != control.get("options", []).size():
		return []
	var rows: Array[Dictionary] = []
	for option: Dictionary in options:
		var id := "row-%d" % rows.size()
		if option.get("id") != id or not _text(option.get("text")):
			return []
		var cases: Array[Dictionary] = []
		for edge: Dictionary in site.edges:
			if _choice_row(edge) != rows.size():
				continue
			var scene := str(edge["to"]).trim_prefix("NP:")
			var entry := _np.menu_entry(scene)
			if entry.is_empty():
				return []
			cases.append(_target(edge["to"], entry, -1, "", edge["condition"]))
		if cases.size() != 1:
			return []
		rows.append(_row(site, id, id, option["text"], option.get("enabled") == true, false, cases))
	return rows


func _read_prelude(site: Dictionary) -> Array[Dictionary]:
	var rows: Array[Dictionary] = []
	for option: Dictionary in site.record["rows"]:
		var index := rows.size()
		var id := "row-%d" % index
		if option.get("row") != index or option.get("id") != "row:%d" % index or not _text(option.get("text")):
			return []
		var cases: Array[Dictionary] = []
		for edge: Dictionary in site.edges:
			if edge["choice_rows"].any(func(raw: Variant) -> bool: return raw == index) \
					and edge["to"] == "Prelude:" + str(option["named_scene"]) \
					and edge["dispatch_pc"] == option["stage_handoff_pc"]:
				cases.append(_target(edge["to"], "", int(edge["destination_pc"]), "", {"dispatch_pc": edge["dispatch_pc"]}))
		if cases.size() != 1:
			return []
		var row := _row(site, id, option["id"], option["text"], true, false, cases)
		row["immediate_target"] = option["menu_successor"].duplicate(true)
		rows.append(row)
	return rows


static func _row(site: Dictionary, id: String, native_id: String, label: String, available: bool,
		contextual: bool, cases: Array[Dictionary]) -> Dictionary:
	var targets: Array[String] = []
	for outcome: Dictionary in cases:
		if not targets.has(outcome["target"]):
			targets.append(outcome["target"])
	var target := targets[0] if targets.size() == 1 else ""
	var exact := cases[0] if cases.size() == 1 else {}
	return {"id": id, "native_id": native_id, "text": label, "enabled": available, "requires_context": contextual,
		"target": target, "display_target": target, "target_step": exact.get("target_step", ""),
		"target_offset": exact.get("target_offset", -1), "edge_id": exact.get("edge_id", ""),
		"targets": targets, "cases": cases, "source_node": site.origin, "display_node": site.display}


static func _target(node: String, step: String, offset: int, edge: String, condition: Dictionary) -> Dictionary:
	return {"target": node, "target_step": step, "target_offset": offset, "edge_id": edge, "condition": condition}


static func _candidate(step: Dictionary, node: String) -> Dictionary:
	for target: Dictionary in step.get("candidates", []):
		if _node(target) == node and _text(target.get("step")):
			return target
	return {}


static func _node(target: Dictionary) -> String:
	return "%s:%s" % [target.get("source", ""), target.get("scene", "")]


static func _choice_row(edge: Dictionary) -> int:
	var kind: String = edge.get("kind", "")
	var suffix := kind.trim_prefix("choice_")
	return suffix.to_int() if suffix != kind and suffix.is_valid_int() else -1


static func _text(value: Variant) -> bool:
	return value is String and not value.is_empty()
