extends RefCounted

var _nodes: Dictionary = {}
var _edges: Dictionary = {}
var _views: Dictionary = {}
var _ot_close: Dictionary = {}
var _slot_tokens: Dictionary = {}
var _reached: Dictionary = {}
var _bookmarks: Dictionary = {}
var _traversed: Dictionary = {}
var _epochs: Dictionary = {}
var _epoch := ""
var _pending_jump: Dictionary = {}
var _crypto := Crypto.new()


func load_catalog(directory: String, display_views: Array = [], pending_nodes: Dictionary = {},
		source_views: Array = []) -> bool:
	var view_path := directory.path_join("视图.json")
	if not FileAccess.file_exists(view_path):
		return false
	var nodes := _read_jsonl(directory.path_join("节点.jsonl"), "node_id")
	var edges := _read_jsonl(directory.path_join("连接证据.jsonl"), "edge_id")
	var closure := _read_jsonl(directory.path_join("OT原收口控制.jsonl"), "scene")
	var view_data: Variant = preload("res://fast/ledger.gd").document(view_path)
	if nodes.is_empty() or edges.is_empty() or closure.is_empty() or not view_data is Dictionary:
		return false
	if view_data.get("schema") != "g01-flow-views/1" or not view_data.get("views") is Array:
		return false
	if not _load_supplemental_links(directory.path_join("亚衣流程补充.jsonl"), nodes, edges, view_data["views"]):
		return false
	for edge: Dictionary in edges.values():
		if not nodes.has(edge.get("from")) or (edge.get("to") != null and not nodes.has(edge["to"])):
			return false
	var views: Dictionary = {}
	var tokens: Dictionary = {}
	var placements: Array = view_data["views"] if display_views.is_empty() else display_views
	for view: Variant in placements:
		if not view is Dictionary or not view.get("id") is String or not view.get("nodes") is Array:
			return false
		var id: String = view["id"]
		if views.has(id):
			return false
		var view_tokens: Dictionary = {}
		var occupied: Dictionary = {}
		for placement: Variant in view["nodes"]:
			if not placement is Dictionary:
				return false
			var node_id: Variant = placement.get("node_id")
			var named_story: bool = nodes.has(node_id) and _is_story(nodes[node_id])
			if (not named_story and not pending_nodes.has(node_id)) or view_tokens.has(node_id):
				return false
			var column: Variant = placement.get("column")
			var row: Variant = placement.get("row")
			if not _is_grid_index(column) or not _is_grid_index(row):
				return false
			var coord := Vector2i(int(column), int(row))
			if occupied.has(coord):
				return false
			occupied[coord] = true
			view_tokens[node_id] = _token()
		views[id] = view
		tokens[id] = view_tokens
	# History also needs the source memberships with the supplemental
	# placements, even if a separate chapter directory supplies the UI.
	source_views.assign(view_data.views)
	return _install_directory(nodes,edges,views,closure,tokens)


func _install_directory(nodes:Dictionary,edges:Dictionary,views:Dictionary,closure:Dictionary,tokens:Dictionary)->bool:
	_nodes = nodes
	_edges = edges
	_views = views
	_ot_close = closure
	_slot_tokens = tokens
	_reached.clear()
	_traversed.clear()
	_epoch = ""
	_epochs.clear()
	_bookmarks.clear()
	_pending_jump.clear()
	return true


func _load_supplemental_links(path: String, nodes: Dictionary, edges: Dictionary, views: Array) -> bool:
	if not FileAccess.file_exists(path):
		return true
	var additional := _read_jsonl(path, "edge_id")
	if additional.is_empty():
		return false
	for edge: Dictionary in additional.values():
		if edges.has(edge["edge_id"]) or not nodes.has(edge.get("from")) or not nodes.has(edge.get("to")):
			return false
		var placement: Variant = edge.get("placement")
		if not placement is Dictionary or not _is_grid_index(placement.get("column")) or not _is_grid_index(placement.get("row")):
			return false
		var found := false
		for view: Variant in views:
			if view is Dictionary and view.get("id") == placement.get("view") and view.get("nodes") is Array:
				view["nodes"].append({"node_id": edge["from"], "column": placement["column"], "row": placement["row"]})
				found = true
				break
		if not found:
			return false
		edges[edge["edge_id"]] = edge
	return true


func begin_epoch(epoch: String) -> bool:
	if epoch.is_empty() or _epochs.has(epoch):
		return false
	_epoch = epoch
	_epochs[epoch] = true
	_bookmarks.clear()
	_pending_jump.clear()
	return true


func note_visit(epoch: String, node_id: String, display: Dictionary) -> bool:
	if not _current_epoch(epoch) or not _nodes.has(node_id) or not _is_story(_nodes[node_id]):
		return false
	var title: Variant = display.get("title", "")
	var preview: Variant = display.get("preview_key", "")
	if not title is String or not preview is String:
		return false
	_reached[node_id] = {"title": title, "preview_key": preview}
	return true


func bind_bookmark(epoch: String, node_id: String, bookmark_id: String) -> bool:
	if not _current_epoch(epoch) or not _reached.has(node_id) or bookmark_id.is_empty():
		return false
	_bookmarks[node_id] = bookmark_id
	return true


func note_transition(epoch: String, edge_id: String, from_id: String, to_id: String) -> bool:
	if not _current_epoch(epoch) or not _edges.has(edge_id):
		return false
	var edge: Dictionary = _edges[edge_id]
	if edge["from"] != from_id or edge["to"] != to_id:
		return false
	_traversed[edge_id] = true
	return true


# Recompute a historical menu with the same edge, flag and destination
# checks, without admitting its epoch to the live navigation instance.
# Only the displayed rows escape this scope. The actual jump and flag writes
# must still be planned by the live instance after restore.
func recorded_ot_rows(store: Object, scene: Dictionary, step_id: String, flags: Dictionary, epoch: String) -> Array:
	var step: Dictionary = store.control_request(scene, step_id)
	if step.get("resolver") != "ot.plan_choice" or _edges.is_empty() or epoch.is_empty():
		return []
	var replay: RefCounted = get_script().new()
	replay._edges = _edges
	if not replay.begin_epoch(epoch):
		return []
	var rows := []
	var available := false
	for source: Dictionary in step.args.options:
		var row := source.duplicate(true)
		row.text = row.label
		row.enabled = not store.plan_ot_choice(scene,step_id,replay,epoch,int(row.row),flags,true).is_empty()
		available = available or row.enabled
		rows.append(row)
	return rows if available else []


func plan_ot_choice(epoch: String, node_id: String, menu_offset: int, row: int,
		flags: Dictionary, live_row_enabled: bool) -> Dictionary:
	if not _current_epoch(epoch) or not node_id.begins_with("OT:") or not live_row_enabled or row < 0:
		return {}
	var edge_kind := "choice_%d" % row
	var matches: Array[Dictionary] = []
	for candidate: Dictionary in _edges.values():
		if (candidate["from"] != node_id or candidate["kind"] != edge_kind
				or candidate["source_anchor"]["offset"] != menu_offset or not candidate["evidence"].has("OTChoice")):
			continue
		var evidence: Dictionary = candidate["condition"]
		var gate: Variant = evidence["script_row_gate"]
		var relevant_gate: bool = gate is Dictionary and gate["row"] == row
		if evidence["record_mask_byte"] != 0 or (evidence["disabled_by_scene"] and not relevant_gate):
			return {}
		if relevant_gate:
			var prohibited: Variant = _test_gate(gate["when"], flags)
			if prohibited == null or prohibited:
				return {}
		for path: Dictionary in evidence["path_conditions"]:
			var passed := _path_passes(path["guards"], flags)
			if passed == -1:
				return {}
			if passed != 1:
				continue
			var writes := _plan_writes(path["writes"], flags)
			if writes.is_empty():
				return {}
			matches.append({"edge_id": candidate["edge_id"], "target": candidate["to"],
				"global_writes": writes, "H1": path["h1"], "RET": path["ret"],
				"G913_after_accept": evidence["G913_after_accept"],
				"G807_history_value": evidence["G807_history_value"]})
	return matches[0] if matches.size() == 1 else {}


func capture_ot_route_latch(epoch: String, scene: String, pc: int, flags: Dictionary) -> Dictionary:
	if not _current_epoch(epoch) or not _ot_close.has(scene):
		return {}
	var exit: Dictionary = _ot_close[scene]["exit"]
	if exit["resolver"] != "ot.three_route_close":
		return {}
	var gate: Dictionary = exit["args"]["latch_at_entry"]
	if pc != gate["from_offset"]:
		return {}
	var both := 0xffffffff
	for index: Variant in gate["read_and"]:
		var value: Variant = _read_flag(flags, int(index))
		if value == null:
			return {}
		both &= int(value)
	var completed: Variant = _read_flag(flags, int(gate["extra_completion"]["index"]))
	if completed == null:
		return {}
	var granted: bool = both != 0 and completed == gate["extra_completion"]["value"]
	return {"epoch": epoch, "scene": scene, "value": gate["on_match" if granted else "otherwise"]["value"]}


func plan_ot_route_close(epoch: String, scene: String, latch: Dictionary, parent_frame: Dictionary,
		body_completed: bool) -> Dictionary:
	if not _current_epoch(epoch) or not body_completed or not _ot_close.has(scene):
		return {}
	var exit: Dictionary = _ot_close[scene]["exit"]
	if exit["resolver"] != "ot.three_route_close" or latch.get("epoch") != epoch or latch.get("scene") != scene:
		return {}
	var args: Dictionary = exit["args"]
	var parent: Dictionary = args["otherwise_return"]
	if not _parent_matches(parent_frame, parent):
		return {}
	var route: Variant = latch.get("value")
	if route == args["dispatch_if_latch"]["equals"]:
		return {"kind": "jump", "writes": args["write_in_order"].duplicate(true),
			"target": args["dispatch_if_latch"]["target"].duplicate(true), "keep_parent": parent_frame.duplicate(true)}
	if route == args["latch_at_entry"]["otherwise"]["value"]:
		return {"kind": "return", "writes": args["write_in_order"].duplicate(true), "parent": parent_frame.duplicate(true)}
	return {}


func plan_ot_scene_return(epoch: String, scene: String, flags: Dictionary,
		parent_frame: Dictionary, body_completed: bool) -> Dictionary:
	if not _current_epoch(epoch) or not body_completed or not _ot_close.has(scene):
		return {}
	var exit: Dictionary = _ot_close[scene]["exit"]
	if exit["resolver"] != "ot.scene_return":
		return {}
	var args: Dictionary = exit["args"]
	for route: Dictionary in args["variants"]:
		var condition: Dictionary = route["when"]
		var flag: Variant = _read_flag(flags, int(condition["global"]))
		if flag == null:
			return {}
		var check_eq: bool = condition.get("op", "eq") == "eq"
		if (flag == condition["value"]) != check_eq or not _parent_matches(parent_frame, route["parent"]):
			continue
		return {"kind": "return", "writes": route["writes"].duplicate(true), "ret": route["ret"],
			"parent": parent_frame.duplicate(true), "original_sound_stop": args["original_sound_stop"].duplicate(true),
			"original_fade": route.get("optional_normal_fade", {}).duplicate(true)}
	return {}


func plan_ot_title_after_reset(epoch: String, flags: Dictionary, parent_resume_pc: int,
		reset_completed: bool) -> Dictionary:
	if not _current_epoch(epoch) or not reset_completed or parent_resume_pc != 128:
		return {}
	var g4: Variant = _read_flag(flags, 4)
	var g5: Variant = _read_flag(flags, 5)
	if g4 == null or g5 == null:
		return {}
	var parent: Dictionary = _ot_close["s04_29a.sob"]["exit"]["args"]["variants"][0]["parent"]
	var route: Dictionary = parent["title_select"]["nonzero" if (int(g4) & int(g5)) != 0 else "zero"]
	return route.duplicate(true)


func _parent_matches(actual: Dictionary, expected: Dictionary) -> bool:
	return actual.get("source") == expected["source"] and actual.get("scene") == expected["scene"] and actual.get("offset") == expected["offset"] and actual.get("epoch") == _epoch


func _test_gate(expression: Dictionary, flags: Dictionary) -> Variant:
	if expression.has("G_nonzero"):
		var n: Variant = _read_flag(flags, int(expression["G_nonzero"]))
		return null if n == null else n != 0
	if expression.has("G_is_zero"):
		var n: Variant = _read_flag(flags, int(expression["G_is_zero"]))
		return null if n == null else n == 0
	if expression.has("bitwise_and_is_zero"):
		var bits := 0xffffffff
		for index: Variant in expression["bitwise_and_is_zero"]:
			var n: Variant = _read_flag(flags, int(index))
			if n == null:
				return null
			bits &= int(n)
		return bits == 0
	if expression.has("any"):
		var unknown := false
		for part: Dictionary in expression["any"]:
			var result: Variant = _test_gate(part, flags)
			if result == true:
				return true
			if result == null:
				unknown = true
		return null if unknown else false
	return null


func _path_passes(guards: Array, flags: Dictionary) -> int:
	for guard: Dictionary in guards:
		var test: Dictionary = guard["test"]
		if not test.has("signed_u32_lt") or test["signed_u32_lt"].size() != 2:
			return -1
		var lhs: Variant = _value(test["signed_u32_lt"][0], flags)
		if lhs == null:
			return -1
		var signed_lhs := int(lhs) if int(lhs) <= 0x7fffffff else int(lhs) - 0x100000000
		if (signed_lhs < int(test["signed_u32_lt"][1])) != guard["truth"]:
			return 0
	return 1


func _plan_writes(writes: Array, flags: Dictionary) -> Array[Dictionary]:
	var result: Array[Dictionary] = []
	for write: Dictionary in writes:
		var target: Dictionary = write["target"]
		var value: Variant = _value(write["value"], flags)
		if target["kind"] != "G" or value == null:
			return []
		result.append({"index": target["index"], "offset": target["offset"], "value": value, "source_pc": write["pc"]})
	return result


func _value(expression: Variant, flags: Dictionary) -> Variant:
	if expression is Dictionary and expression.has("old_global") and expression.has("add_mod_u32"):
		var n: Variant = _read_flag(flags, int(expression["old_global"]))
		return null if n == null else (int(n) + int(expression["add_mod_u32"])) & 0xffffffff
	if expression is int or expression is float:
		return int(expression) & 0xffffffff
	return null


func _read_flag(flags: Dictionary, index: int) -> Variant:
	var value: Variant = flags.get(str(index))
	if value is int or (value is float and is_finite(value) and value == int(value)):
		return int(value) & 0xffffffff
	return null


func project_view(id: String) -> Dictionary:
	if not _views.has(id):
		return {}
	var projected: Array[Dictionary] = []
	var tokens: Dictionary = _slot_tokens[id]
	for placement: Dictionary in _views[id]["nodes"]:
		var node_id: String = placement["node_id"]
		var slot := {"slot_id": tokens[node_id], "column": placement["column"], "row": placement["row"],
			"locked": not _reached.has(node_id)}
		if not slot["locked"]:
			slot.merge({"node_id": node_id, "can_jump": _bookmarks.has(node_id)})
			slot.merge(_reached[node_id])
		projected.append(slot)
	var links: Array[Dictionary] = []
	for edge_id: String in _traversed:
		var edge: Dictionary = _edges[edge_id]
		if tokens.has(edge["from"]) and tokens.has(edge["to"]) and _reached.has(edge["from"]) and _reached.has(edge["to"]):
			links.append({"from_slot": tokens[edge["from"]], "to_slot": tokens[edge["to"]]})
	return {"placements": projected, "links": links}


func request_jump(node_id: String) -> String:
	if not _pending_jump.is_empty() or not _reached.has(node_id) or not _bookmarks.has(node_id):
		return ""
	var ticket := _token()
	_pending_jump = {"ticket": ticket, "node_id": node_id, "epoch": _epoch, "bookmark_id": _bookmarks[node_id]}
	return ticket


func confirm_jump(ticket: String) -> Dictionary:
	if ticket.is_empty() or _pending_jump.get("ticket") != ticket:
		return {}
	var pending := _pending_jump
	_pending_jump = {}
	var node_id: String = pending["node_id"]
	if pending["epoch"] != _epoch or not _reached.has(node_id) or _bookmarks.get(node_id) != pending["bookmark_id"]:
		return {}
	return {"node_id": node_id, "bookmark_id": pending["bookmark_id"], "epoch": _epoch}


func cancel_jump() -> void:
	_pending_jump.clear()


func _token() -> String:
	return _crypto.generate_random_bytes(16).hex_encode()


func _current_epoch(epoch: String) -> bool:
	return not _epoch.is_empty() and epoch == _epoch


func _is_story(row: Dictionary) -> bool:
	return row.get("scope") == "selected" and row.get("kind") == "story"


func _is_grid_index(value: Variant) -> bool:
	return (value is int or value is float) and is_finite(value) and value >= 0 and value <= 100000 and value == int(value)


func _read_jsonl(path: String, id_field: String) -> Dictionary:
	var index:Variant=preload("res://fast/ledger.gd").by_field(path,id_field)
	if index is Dictionary:return index
	var stream := FileAccess.open(path, FileAccess.READ)
	if stream == null:
		return {}
	var rows: Dictionary = {}
	while not stream.eof_reached():
		var line := stream.get_line().strip_edges()
		if line.is_empty():
			continue
		var value: Variant = JSON.parse_string(line)
		if not value is Dictionary or not value.get(id_field) is String or value[id_field].is_empty() or rows.has(value[id_field]):
			return {}
		rows[value[id_field]] = value
	return rows
