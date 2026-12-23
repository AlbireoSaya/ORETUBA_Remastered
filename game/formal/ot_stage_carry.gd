extends RefCounted
const FastArchive := preload("res://fast/archive.gd")
## Exact outgoing predecessor carry: suppress only pinned redundant legacy
## background writes on the proved natural route, never activate the whole
## successor scene or guess an unknown prior stage.
const FILE := "presentation-ot-stage-carry-v1.json"
const SCHEMA := "wingless-ot-stage-carry/1"
const Entry = preload("res://formal/ot_stage_entry.gd")
var last_error := ""
var _reader = Entry.new()
var _edges: Array = []


func configure(data_root: String, manifest_override: Dictionary = {}) -> bool:
	last_error = ""
	_edges.clear()
	_reader = Entry.new()
	_reader._root = data_root.simplify_path()
	var path: String = _reader._root.path_join(FILE)
	if not FastArchive.file_exists(path):
		return true
	var table: Variant = _reader._read(path)
	var manifest: Variant = manifest_override if not manifest_override.is_empty() else _reader._read(_reader._root.path_join("执行稿/r07/manifest.json"))
	if not table is Dictionary or not manifest is Dictionary or table.get("schema") != SCHEMA \
			or not table.get("edges") is Array or not manifest.get("scenes") is Array \
			or not _reader._sha(table.get("scene_tree_sha256")) or table.get("scene_tree_sha256") != manifest.get("scene_tree_sha256"):
		return _fail("ot_stage_carry_tree_mismatch")
	for item: Variant in manifest.scenes:
		if item is Dictionary and item.get("source") == "OT":
			if _reader._pins.has(item.get("scene")):
				return _fail("ot_stage_carry_duplicate_pin")
			_reader._pins[item.scene] = item
	var seen := {}
	var approved: Array = []
	for edge: Variant in table.edges:
		if not edge is Dictionary or not _reader._reference(edge.get("previous")) or not _reader._reference(edge.get("target")) \
				or not edge.get("edge_id") is String or not _zero_flags(edge.get("entry_flags")) \
				or not _reader._pinned_scene(edge.previous.scene,edge.get("previous_scene_sha256")) \
				or not _reader._pinned_scene(edge.target.scene,edge.get("target_scene_sha256")):
			return _fail("ot_stage_carry_edge_invalid")
		var key: String = _reader._edge_key(edge.previous,edge.target,edge.edge_id,"zero")
		if seen.has(key) or _reader._step(edge.target.scene,edge.target.step).is_empty() \
				or not _reader._edge_declared(_reader._step(edge.previous.scene,edge.previous.step),edge.previous,edge.target,edge.edge_id):
			return _fail("ot_stage_carry_edge_unpinned")
		seen[key] = true
		if not edge.get("retain_ids") is Array or edge.retain_ids.is_empty() or not edge.get("frames") is Array or edge.frames.is_empty():
			return _fail("ot_stage_carry_proof_missing")
		var actions := {}
		for id: Variant in edge.retain_ids:
			if not id is String or actions.has(id):
				return _fail("ot_stage_carry_duplicate_action")
			var original: Dictionary = _reader._step(edge.target.scene,id)
			if not _legacy_bg(original):
				return _fail("ot_stage_carry_not_legacy_background")
			actions[id] = original
		for frame: Variant in edge.frames:
			if not frame is Dictionary or not _reader._frame_valid(frame.get("front")) or not _reader._frame_valid(frame.get("spare")):
				return _fail("ot_stage_carry_frame_unproved")
		var approved_edge: Dictionary = edge.duplicate(true)
		approved_edge["actions"] = actions
		approved.append(approved_edge)
	_edges = approved
	return true


func can_retain(location: Dictionary, action: Dictionary, stage) -> bool:
	if not last_error.is_empty() or location.get("source") != "OT" or location.get("step") != action.get("id") \
			or not _legacy_bg(action):
		return false
	var ctx: Variant = action.get("stage_entry_context")
	if not ctx is Dictionary or ctx.get("source") != "OT" or not _zero_flags(ctx.get("flags")) \
			or ctx.get("epoch") != location.get("epoch") or ctx.get("visit_id") != location.get("visit_id") \
			or not ctx.get("previous_visit_id") is String or ctx.previous_visit_id.is_empty() \
			or ctx.previous_visit_id == ctx.get("visit_id") or not _reader._reference(ctx.get("previous")) \
			or not _reader._reference(ctx.get("target")) or ctx.target.scene != location.get("scene"):
		return false
	var mode := {"source":"OT","scene":ctx.previous.scene,"epoch":ctx.epoch,"visit_id":ctx.previous_visit_id}
	if ctx.get("previous_stage_mode") != mode:
		return false
	var scope: Dictionary = _reader._scope(ctx.previous.scene,ctx.previous_visit_id)
	var observed: Dictionary = stage.snapshot()
	if observed.get("ot_stage_scope",{}) != scope:
		return false
	for edge: Dictionary in _edges:
		if edge.edge_id != ctx.get("edge_id") or not _reader._same_ref(edge.previous,ctx.previous) \
				or not _reader._same_ref(edge.target,ctx.target):
			continue
		var original: Dictionary = edge.actions.get(action.id,{})
		if original.is_empty():
			return false
		for field: String in ["kind","id","command","args","media","origin","priority","fallback_domain","wait"]:
			if action.get(field) != original.get(field):
				return false
		for frame: Dictionary in edge.frames:
			if _reader._proved_settled(observed,frame):
				return true
		return false
	return false


func _legacy_bg(action: Dictionary) -> bool:
	return action.get("kind") == "action" and action.get("command") == "stage.background" \
		and action.get("priority") == "production_fallback" and action.get("fallback_domain") == "background" \
		and action.get("origin",{}).get("system") == "legacy_production" and action.get("wait") == "none" \
		and action.get("args",{}).get("keep_across_scenes") == true \
		and action.get("args",{}).get("if_background_blank") is bool \
		and action.get("media",{}).get("product_asset") is String


func _zero_flags(flags: Variant) -> bool:
	return flags is Dictionary and flags.size() == 2 and flags.get("864") == 0 and flags.get("905") == 0


func _fail(reason: String) -> bool:
	last_error = reason
	_edges.clear()
	return false
