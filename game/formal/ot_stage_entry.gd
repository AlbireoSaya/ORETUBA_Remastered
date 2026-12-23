extends RefCounted
const FastArchive := preload("res://fast/archive.gd")
const Pictures := preload("res://formal/ot_picture_calls.gd")
## Verified original stage handoff. Strict rows transfer ownership only if the
## live predecessor pages already agree. Explicit settled_state_repair rows
## correct a proved boundary atomically; never synthesize a cross or claim that
## the predecessor's full earlier visual path was rendered.
const FILE := "presentation-ot-stage-entry-v1.json"
const SCHEMA := "wingless-ot-stage-entry/1"
const COMMAND := "ot.stage_entry"
const Capabilities = preload("res://formal/ot_stage_capabilities.gd")
var last_error := ""
var _root := ""
var _scenes: Dictionary = {}
var _docs: Dictionary = {}
var _pins: Dictionary = {}
var _verified_files: Dictionary = {}
var _validator = Capabilities.new()


func configure(data_root: String, manifest_override: Dictionary = {}) -> bool:
	last_error = ""
	_root = data_root.simplify_path()
	_scenes.clear()
	_docs.clear()
	_pins.clear()
	_verified_files.clear()
	var path := _root.path_join(FILE)
	if not FastArchive.file_exists(path):
		return true
	var table: Variant = _read(path)
	var manifest: Variant = manifest_override if not manifest_override.is_empty() else _read(_root.path_join("执行稿/r07/manifest.json"))
	if not table is Dictionary or not manifest is Dictionary:
		return _fail("ot_stage_entry_unreadable")
	if table.get("schema") != SCHEMA or not table.get("scenes") is Array or not manifest.get("scenes") is Array \
			or not _sha(table.get("scene_tree_sha256")) or table.get("scene_tree_sha256") != manifest.get("scene_tree_sha256"):
		return _fail("ot_stage_entry_tree_mismatch")
	for item: Variant in manifest.scenes:
		if item is Dictionary and item.get("source") == "OT":
			if _pins.has(item.get("scene")):
				return _fail("ot_stage_entry_duplicate_pin")
			_pins[item.scene] = item
	var approved := {}
	for row: Variant in table.scenes:
		if not row is Dictionary or row.get("source") != "OT" or not row.get("scene") is String \
				or approved.has(row.scene) or not _pinned_scene(row.scene, row.get("scene_sha256")) \
				or row.get("ordinary_entry") not in ["independent", "inherit"] or not row.get("edges") is Array:
			return _fail("ot_stage_entry_scene_invalid")
		var action: Variant = row.get("entry_action")
		if not action is Dictionary or not action.get("id") is String or action.id.is_empty() \
				or not action.get("origin_site") is Dictionary or action.origin_site.get("coordinate") != "SOB_CODE" \
				or not _number(action.origin_site.get("offset"), 0, 2147483647, true) \
				or not _number(action.origin_site.get("order", 0), 0, 2147483647, true) \
				or action.get("args") != {"op":"entry_bridge"} or action.get("wait") != "none":
			return _fail("ot_stage_entry_action_invalid")
		var seen := {}
		for edge: Variant in row.edges:
			if not _edge_valid(edge, row.scene):
				return _fail("ot_stage_entry_edge_invalid")
			var edge_key := _edge_key(edge.previous, edge.target, edge.edge_id, edge.entry_g864)
			if seen.has(edge_key):
				return _fail("ot_stage_entry_duplicate_edge")
			seen[edge_key] = true
		approved[row.scene] = row.duplicate(true)
	_scenes = approved
	return true


func has_scene(scene: String) -> bool:
	return _scenes.has(scene)


func resolve(location: Dictionary, action: Dictionary, stage, catalog) -> Dictionary:
	if not last_error.is_empty():
		return _rejected(last_error)
	if location.get("source") != "OT" or not location.get("scene") is String or not location.get("step") is String \
			or not location.get("epoch") is String or not location.get("visit_id") is String:
		return _rejected("ot_stage_entry_location_invalid")
	var row: Dictionary = _scenes.get(location.scene, {})
	if row.is_empty():
		return _rejected("ot_stage_entry_scene_unapproved")
	var approved: Dictionary = row.entry_action
	if action.get("command") != COMMAND or action.get("kind") != "action" or action.get("verified_source_cue") != true \
			or action.get("status", "selected") != "selected" \
			or action.get("id") != approved.id or location.step != approved.id or action.get("args") != approved.args \
			or action.get("origin", {}).get("site") != approved.origin_site or action.get("wait") != approved.wait:
		return _rejected("ot_stage_entry_action_unapproved")
	var context: Variant = action.get("stage_entry_context")
	if not _valid_context(context, location.scene, location.visit_id, location.epoch):
		return _rejected("ot_stage_entry_context_unverified")
	var target := _scope(location.scene, location.visit_id)
	var observed: Dictionary = stage.snapshot()
	# Restoration guard takes precedence. A prior scene's exact state is not
	# silently copied into a new restored visit, and no media correction runs.
	if int(context.flags["905"]) != 0:
		if not _current_saved_scope(observed, target):
			return _rejected("ot_stage_entry_restore_scope_missing")
		return _accepted("ot_stage_entry_restore_preserved")
	var g864 := "zero" if int(context.flags["864"]) == 0 else "nonzero"
	if g864 == "nonzero" and row.ordinary_entry == "independent":
		return _accepted("ot_stage_entry_independent")
	var edge := _matching_edge(row, context, g864)
	if edge.is_empty():
		return _rejected("ot_stage_entry_edge_unproved")
	var previous := _scope(context.previous.scene, context.previous_visit_id)
	var matching := _proved_settled(observed, edge)
	if observed.get("ot_stage_scope", {}) == previous and matching:
		# Transfer the proved pages and retire any previous renderer without
		# committing its approximation into the new owner.
		stage._ot_visual_scope = target
		if stage._ot_approx_host != null:
			stage._ot_approx_host.release_for_legacy()
		return _accepted("ot_stage_entry_inherited")
	if edge.get("mode", "strict") != "settled_state_repair" or g864 != "zero":
		return _rejected("ot_stage_entry_predecessor_state_mismatch")
	var owner: Dictionary = observed.get("ot_stage_scope", {})
	if not owner.is_empty() and owner != previous:
		return _rejected("ot_stage_entry_foreign_predecessor_scope")
	# Exact source-proof boundary repair only. Validate all descriptors and
	# actual byte digests AND decode them before touching the live stage.
	var bound := Pictures.settled_entry_edge(catalog, edge)
	if not bound.ok:
		return Pictures.load_failure(bound.status,bound)
	var selected: Dictionary = bound.edge
	for frame: Dictionary in [selected.front, selected.spare]:
		var asset: Dictionary = frame.background.asset
		if asset.get(Pictures.MARKER)==true and catalog.texture(asset)==null:
			return Pictures.load_failure("ot_picture_rendition_unavailable",asset.image_selection_request)
	if not _preflight(selected.front, catalog) or not _preflight(selected.spare, catalog):
		return _rejected("ot_stage_entry_boundary_media_unavailable")
	var desired := _snapshot_for(selected, target)
	stage.clear()
	stage.restore(desired, catalog)
	var after: Dictionary = stage.snapshot()
	if after.get("ot_stage_scope", {}) != target or not _proved_settled(after, edge):
		stage.clear()
		stage.restore(observed, catalog)
		return _rejected("ot_stage_entry_boundary_install_mismatch")
	return {"ok": true, "status": "ot_stage_entry_settled_repaired", "repaired": true}


func validate_snapshot(runtime: Dictionary, presentation: Dictionary) -> bool:
	# Legacy unaffected scenes still use existing save validation.
	var ref: Variant = runtime.get("reference")
	if not ref is Dictionary or ref.get("source") != "OT" or not _scenes.has(ref.get("scene")):
		return true
	if not runtime.get("visit_id") is String or not runtime.get("epoch") is String or not presentation.get("stage") is Dictionary:
		return false
	var scene: String = ref.scene
	var row: Dictionary = _scenes[scene]
	var stage: Dictionary = presentation.stage
	var target := _scope(scene, runtime.visit_id)
	var context: Variant = runtime.get("stage_entry_context")
	# Existing old bookmarks must not retroactively claim an original stage
	# owner. Entry bookmarks can be replayed only with actual saved context.
	if not _valid_context(context, scene, runtime.visit_id, runtime.epoch):
		return false
	var g864 := "zero" if int(context.flags["864"]) == 0 else "nonzero"
	if not runtime.get("entry_pending", false):
		if int(context.flags["905"]) == 0 and (g864 == "zero" or row.ordinary_entry == "inherit") \
				and _matching_edge(row, context, g864).is_empty():
			return false
		return _current_saved_scope(stage, target)
	if int(context.flags["905"]) != 0:
		return _current_saved_scope(stage, target)
	if g864 == "nonzero" and row.ordinary_entry == "independent":
		return true
	var edge := _matching_edge(row, context, g864)
	if edge.is_empty():
		return false
	var previous := _scope(context.previous.scene, context.previous_visit_id)
	var owner: Dictionary = stage.get("ot_stage_scope", {})
	if owner == previous and _proved_settled(stage, edge):
		return true
	return edge.get("mode", "strict") == "settled_state_repair" and g864 == "zero" \
		and (owner.is_empty() or owner == previous)


func _valid_context(context: Variant, scene: String, visit_id: String, epoch: String) -> bool:
	if not context is Dictionary or context.get("source") != "OT" or context.get("epoch") != epoch \
			or context.get("visit_id") != visit_id or not context.get("previous_visit_id") is String \
			or not context.get("edge_id") is String or not context.get("flags") is Dictionary:
		return false
	var previous: Variant = context.get("previous")
	var target: Variant = context.get("target")
	# A new root entry can legitimately have no predecessor. It can only use
	# the separately proved nonzero independent path, never an inherited edge.
	if not previous is Dictionary or (not previous.is_empty() and not _reference(previous)):
		return false
	if not _reference(target) or target.scene != scene or _step(target.scene,target.step).is_empty():
		return false
	if not previous.is_empty() and (context.previous_visit_id.is_empty() or context.previous_visit_id == visit_id):
		return false
	var flags: Dictionary = context.flags
	return flags.get("864") is int and flags.get("905") is int


func _matching_edge(row: Dictionary, context: Dictionary, g864: String) -> Dictionary:
	for edge: Dictionary in row.edges:
		if edge.entry_g864 == g864 and edge.edge_id == context.edge_id and _same_ref(edge.previous, context.previous) \
				and _same_ref(edge.target, context.target):
			return edge
	return {}


func _edge_valid(edge: Variant, scene: String) -> bool:
	if not edge is Dictionary or not _reference(edge.get("previous")) or not _reference(edge.get("target")) \
			or edge.target.scene != scene or not edge.get("edge_id") is String \
			or edge.get("entry_g864") not in ["zero","nonzero"] or edge.get("mode","strict") not in ["strict","settled_state_repair"]:
		return false
	if edge.get("mode","strict") == "settled_state_repair" and edge.entry_g864 != "zero":
		return false
	if not _pinned_scene(edge.previous.scene, edge.get("previous_scene_sha256")):
		return false
	var prior_step := _step(edge.previous.scene, edge.previous.step)
	var destination := _step(edge.target.scene, edge.target.step)
	if prior_step.is_empty() or destination.is_empty() or not _edge_declared(prior_step, edge.previous, edge.target, edge.edge_id):
		return false
	return _frame_valid(edge.get("front")) and _frame_valid(edge.get("spare"))


func _edge_declared(step: Dictionary, previous: Dictionary, target: Dictionary, edge_id: String) -> bool:
	var addressed := _same_ref(step.get("target", {}), target)
	for key: String in ["candidates", "options", "cases"]:
		for option: Variant in step.get(key, []):
			if option is Dictionary and (_same_ref(option, target) or _same_ref(option.get("target", {}), target)):
				addressed = true
	if not addressed:
		return false
	# Direct jumps and guard-tail transitions have an empty runtime edge ID.
	# If a named choice exists, however, require its exact declared nested
	# choice edge ID and source+destination keys; candidate alone isn't enough.
	var cases: Array = step.get("args", {}).get("cases", [])
	if not cases.is_empty():
		if edge_id.is_empty():
			return false
		for option: Variant in cases:
			if option is Dictionary and option.get("edge_id") == edge_id \
					and option.get("from") == previous.source + ":" + previous.scene \
					and option.get("to") == target.source + ":" + target.scene:
				return true
		return false
	return edge_id.is_empty()


func _frame_valid(frame: Variant) -> bool:
	if not frame is Dictionary or not frame.get("background") is Dictionary or not frame.get("layers") is Dictionary \
			or not frame.get("layouts") is Dictionary:
		return false
	var bg: Dictionary = frame.background
	if not bg.get("asset") is Dictionary or not bg.get("args") is Dictionary or not _asset_valid(bg.asset, true):
		return false
	if not _geometry(bg.args) or bg.args.size() != 2:
		return false
	if bg.asset.has("solid_color"):
		if not _same_array(bg.args.rect,[0,0,800,600]):
			return false
	else:
		var origin: Array = bg.asset.geometry.native_origin
		var size: Array = bg.asset.geometry.native_size
		if not _same_array(bg.args.rect,[origin[0],origin[1],size[0],size[1]]):
			return false
	if frame.layers.size() != frame.layouts.size():
		return false
	for slot: Variant in frame.layers:
		if not slot is String or not slot.is_valid_int() or int(slot) < 0 or int(slot) > 31 or not frame.layouts.has(slot):
			return false
		var layer: Variant = frame.layers[slot]
		var layout: Variant = frame.layouts[slot]
		if not layer is Dictionary or not _asset_valid(layer.get("asset"), false) or not _geometry(layer) \
				or not _number(layer.get("z"), -1000, 1000, true) or not _number(layer.get("opacity", 1), 0, 1, false) \
				or not layer.get("clip_to_canvas", false) is bool or not _array_numbers(layout, 2, -100000, 100000):
			return false
		# Exact 800x600 native anchored actor geometry, not HD raster size.
		var geo: Dictionary = layer.asset.geometry
		if not _same_array(layer.rect.slice(2,4), geo.native_size) \
				or not _same_array(layer.rect.slice(0,2), [float(layout[0]) + float(geo.native_origin[0]) - 400.0, float(layout[1]) + float(geo.native_origin[1])]):
			return false
	return true


func _geometry(value: Dictionary) -> bool:
	return _same_array(value.get("canvas"), [800,600]) \
		and _array_numbers(value.get("rect"), 4, -100000, 100000) and value.rect[2] > 0 and value.rect[3] > 0


func _asset_valid(asset: Variant, solid_allowed: bool) -> bool:
	if not asset is Dictionary:
		return false
	if asset.has("solid_color"):
		return solid_allowed and asset.size() == 1 and _number(asset.solid_color, 0, 16777215, true)
	return _validator._descriptor(asset)


func _proved_settled(stage: Dictionary, edge: Dictionary) -> bool:
	if not _settled_stage(stage):
		return false
	var chapter: Dictionary = stage.chapter01
	var front := {"background":stage.get("background", {}),"layers":stage.get("layers",{}),"layouts":chapter.get("layouts",{})}
	return _same_frame(front,edge.front) and _same_frame(chapter.get("pending", {}),edge.spare)


func _settled_stage(stage: Dictionary) -> bool:
	if not stage.get("chapter01") is Dictionary:
		return false
	for key: String in ["pending_background","previous_background","previous_motion","fade_motion","eye_asset","eye_motion"]:
		if not stage.get(key, {}).is_empty():
			return false
	# Alpha of absent previous/eye nodes can retain an inert cached value.
	for key: String in ["black_alpha"]:
		if not is_zero_approx(float(stage.get(key, 0.0))):
			return false
	var chapter: Dictionary = stage.chapter01
	for key: String in ["prior","transition","quake"]:
		if not chapter.get(key, {}).is_empty():
			return false
	return is_zero_approx(float(chapter.get("phase",0.0)))


func _same_frame(actual: Variant, expected: Dictionary) -> bool:
	if not actual is Dictionary or not actual.get("background") is Dictionary or not actual.get("layers") is Dictionary \
			or not actual.get("layouts") is Dictionary:
		return false
	var ab: Dictionary = actual.background
	var eb: Dictionary = expected.background
	if not _same_asset(ab.get("asset"),eb.asset) or not ab.get("args") is Dictionary or ab.args.size() != 2:
		return false
	if not _same_array(ab.args.get("canvas"), eb.args.canvas) or not _same_array(ab.args.get("rect"), eb.args.rect):
		return false
	if actual.layers.size() != expected.layers.size() or actual.layouts.size() != expected.layouts.size():
		return false
	for slot: String in expected.layers:
		var al: Dictionary = actual.layers.get(slot,{})
		var el: Dictionary = expected.layers[slot]
		if al.is_empty() or al.has("motion") or not _same_asset(al.get("asset"), el.asset) \
				or not _same_array(al.get("rect"),el.rect) or not _same_array(al.get("canvas"),el.canvas) \
				or int(al.get("z",-10000)) != int(el.z) or not is_equal_approx(float(al.get("opacity",1)),float(el.get("opacity",1))) \
				or al.get("clip_to_canvas",false) != el.get("clip_to_canvas",false) \
				or not _same_array(actual.layouts.get(slot),expected.layouts[slot]):
			return false
	return true


func _same_asset(actual: Variant, expected: Dictionary) -> bool:
	if not actual is Dictionary:
		return false
	if expected.has("solid_color"):
		return actual.size() == 1 and actual.get("solid_color") == expected.solid_color
	if actual.get("operation","file") != expected.operation or actual.get("files") != expected.files:
		return false
	if expected.has("asset_key") and actual.get("asset_key") != expected.asset_key:
		return false
	var a: Dictionary = actual.get("geometry", {})
	var e: Dictionary = expected.geometry
	for key: String in ["native_size","native_origin","raster_size"]:
		if not _same_array(a.get(key),e[key]):
			return false
	if expected.operation != "file" and not _same_array(_asset_patch_rect(actual),_asset_patch_rect(expected)):
		return false
	return true


func _asset_patch_rect(asset: Dictionary) -> Variant:
	var rect: Variant = asset.get("geometry",{}).get("patch_rect")
	var binding: Variant = asset.get("runtime_binding")
	return binding.get("patch_rect") if rect == null and binding is Dictionary else rect


func _current_saved_scope(stage: Dictionary, target: Dictionary) -> bool:
	return stage.get("ot_stage_scope",{}) == target and stage.get("background") is Dictionary \
		and stage.get("layers") is Dictionary and stage.get("chapter01") is Dictionary \
		and stage.chapter01.get("layouts") is Dictionary and stage.chapter01.get("prior") is Dictionary \
		and stage.chapter01.get("transition") is Dictionary \
		and stage.chapter01.get("pending") is Dictionary and stage.chapter01.pending.get("background") is Dictionary \
		and stage.chapter01.pending.get("layers") is Dictionary and stage.chapter01.pending.get("layouts") is Dictionary


func _preflight(frame: Dictionary, catalog) -> bool:
	if not _preflight_asset(frame.background.asset,catalog):
		return false
	for layer: Dictionary in frame.layers.values():
		if not _preflight_asset(layer.asset,catalog):
			return false
	return true


func _preflight_asset(asset: Dictionary, catalog) -> bool:
	if asset.has("solid_color"):
		return true
	if asset.get(Pictures.MARKER) == true:
		return catalog.texture(asset) != null
	for path: String in asset.files.values():
		if not _verified_files.has(path):
			var local := _root.path_join(path.trim_prefix("res://"))
			if not FastArchive.file_exists(local):
				local = path
			if not FastArchive.file_exists(local) or FastArchive.get_sha256(local) != path.get_file().get_basename():
				return false
			_verified_files[path] = true
	var texture: Texture2D = catalog.texture(asset)
	if texture == null:
		return false
	var size: Array = asset.geometry.raster_size
	return texture.get_size() == Vector2(size[0],size[1])


func _snapshot_for(edge: Dictionary, target: Dictionary) -> Dictionary:
	var front: Dictionary = edge.front
	return {"background":front.background.duplicate(true),"pending_background":{},"previous_background":{},
		"previous_alpha":0.0,"previous_motion":{},"fade_motion":{},"layers":front.layers.duplicate(true),
		"black_alpha":0.0,"eye_asset":{},"eye_amount":0.0,"eye_motion":{},
		"chapter01":{"pending":edge.spare.duplicate(true),"prior":{},"layouts":front.layouts.duplicate(true),
			"transition":{},"phase":0.0,"quake":{}},"ot_stage_scope":target.duplicate(true)}


func _scope(scene: String, visit_id: String) -> Dictionary:
	return {"source":"OT","scene":scene,"visit_id":visit_id}


func _pinned_scene(scene: String, digest: Variant) -> bool:
	if not _sha(digest) or not _pins.has(scene) or _pins[scene].get("sha256") != digest:
		return false
	if _docs.has(scene):
		return true
	var relative: Variant = _pins[scene].get("file")
	if not relative is String or not relative.begins_with("scenes/") or relative.contains("..") \
			or relative.contains("\\") or relative.contains(":"):
		return false
	var path := _root.path_join("执行稿/r07").path_join(relative)
	if not FastArchive.file_exists(path) or FastArchive.get_sha256(path) != digest:
		return false
	var doc: Variant = _read(path)
	if not doc is Dictionary or doc.get("source") != "OT" or doc.get("scene") != scene or not doc.get("steps") is Array:
		return false
	var steps := {}
	for step: Variant in doc.steps:
		if not step is Dictionary or not step.get("id") is String or steps.has(step.id):
			return false
		steps[step.id] = step
	_docs[scene] = steps
	return true


func _step(scene: String, step_id: String) -> Dictionary:
	return _docs.get(scene,{}).get(step_id,{})


func _reference(value: Variant) -> bool:
	return value is Dictionary and value.get("source") == "OT" and value.get("scene") is String \
		and value.get("step") is String and not value.scene.is_empty() and not value.step.is_empty()


func _same_ref(a: Variant, b: Variant) -> bool:
	return _reference(a) and _reference(b) and a.scene == b.scene and a.step == b.step


func _edge_key(previous: Dictionary, target: Dictionary, edge_id: String, g864: String) -> String:
	return JSON.stringify([previous.scene,previous.step,target.scene,target.step,edge_id,g864])


func _array_numbers(value: Variant, size: int, minimum: float, maximum: float) -> bool:
	if not value is Array or value.size() != size:
		return false
	for number: Variant in value:
		if not _number(number,minimum,maximum,false):
			return false
	return true


func _same_array(a: Variant, b: Variant) -> bool:
	if not a is Array or not b is Array or a.size() != b.size():
		return false
	for i in a.size():
		if not (a[i] is int or a[i] is float) or not (b[i] is int or b[i] is float) or not is_equal_approx(float(a[i]),float(b[i])):
			return false
	return true


func _number(value: Variant, minimum: float, maximum: float, integer: bool) -> bool:
	return (value is int or value is float) and value >= minimum and value <= maximum \
		and (not integer or float(value) == floorf(float(value)))


func _sha(value: Variant) -> bool:
	return _validator._hex_sha(value)


func _read(path: String) -> Variant:
	return JSON.parse_string(FastArchive.get_file_as_string(path)) if FastArchive.file_exists(path) else null


func _fail(reason: String) -> bool:
	last_error = reason
	_scenes.clear()
	return false


func _accepted(status: String) -> Dictionary:
	return {"ok":true,"status":status,"repaired":false}


func _rejected(status: String) -> Dictionary:
	return {"ok":false,"status":status}
