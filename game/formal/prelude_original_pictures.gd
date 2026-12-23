extends RefCounted
const FastIntegrity := preload("res://fast/integrity.gd")
var _restore:=preload("res://fast/checkpoint.gd").new()

const H110420Visual=preload("res://formal/prelude_h110420_visual_extension.gd")
## Resolves only a picture consumed by the currently owned Prelude stage call.

const Common := preload("res://formal/presentation_catalog.gd")
const BookmarkVersions := preload("res://formal/prelude_picture_bookmark_versions.gd")
const PreludeH75 := preload("res://formal/prelude_h75_background.gd")
const BoundedMotion := preload("res://formal/prelude_bounded_motion.gd")
const BackgroundDecode := preload("res://formal/ot_opening_background_decode.gd")
const ISOLATED_INDEX_SHA := "42af92909b1f8868b74946cb0e58f4d8a92a4fac6131e8cebfeecd34c3d69ebc"
const SHARED_INDEX_SHA := "932a0ae43c67574c1376d6607ad2c24c86e05aa5408654ce20f08e888aeca637"
const SHARED_LIBRARY_SHA := "5f974124ea177c9690582392160975dca5763f6581fda47b915906a6e65bad84"
const R06_LIBRARY_SHA := "43f2101a7d38a79158fd31195ca1858af4c7ce6689c2b7dad541acb53f4b5740"
const OTA_ATLAS_LIBRARY_SHA := "855ffea38e24324605d4fdd832c50b7ef16e8affa6ef23cfcf84d30757275e88"
const R08_LIBRARY_SHA := "9e5d9a3eb998dfd53bf4b22e26aedeaad80e0820bfd231818cf178e652190cb4"
const R09_LIBRARY_SHA := "183e2f7b72e6fa73540633e57d72e2f4dd220214e7947a4b8dfa9b1bd1d65eda"
const R10_LIBRARY_SHA := "bbfbecf071f76ccf7849448e95d4d264045d2dadb6f1423139b3ba7c55f144bc"
const RECOVERED_2X_LIBRARY_SHA := "ff97e47dc5a46c2acb17368dd46c80411f19b877d9008e678e7cbe043e1c9c03"
const RECOVERED_2X_INDEX_SHA := "5c7feb469bff9397710d718a0930f470ae14e96bee945f36b555787b615578f8"
const R12_LIBRARY_SHA := "89de38cffa99964ebb30b9577a626d94c5f2c1857d3702fc5734d24975a9f665"
const R12_INDEX_SHA := "31d27d169598e32ac16903510d5f14a17665cf4e7ac0c7060d953d806f8e7406"
const R13_LIBRARY_SHA := "bcef5f1e95450f4c5d54c3c261d7e833f67e975f4ef2266b1e7b241cd760a063"
const R13_INDEX_SHA := "96a6a0eab0570e655c840eea2b76c46e0140870a714d6582631a2f8148e8b38d"
const R14_LIBRARY_SHA := "abac19002b3b7654739bde15ac345c5cb13c047d4d90b3356e84f53a1b1e2a61"
const R14_INDEX_SHA := "1250e1c2bddbfd6b1e30d6fd0f7d06116dd457d154d172ae1edc541a27083f5b"
const R15_LIBRARY_SHA := "44482ea1fea406e758a5aaff27f1c78b98c9029f013e498d19b632b9f2d85838"
const R15_INDEX_SHA := "23a2dfca0d16ef829bab8f8e20351c509790ef023cd0b0a42cf5cb37d0e1cf6d"
const REGISTRY_SHA := "e0339d45ce0aae9aa65b6dc336e5fdea5047b47a2d27df631a14db3cef94bdc6"

var _catalog: RefCounted
var _table_root := ""
var _pins := {}
var _scene := {}
var _index_sha := ""
var _chapter_sobs := ""
var _opening_sobs := ""
var _bounded_motion := BoundedMotion.new()
var _checkpoint_background: BackgroundDecode.Job
var _checkpoint_task := -1


func bind_review_motion(path: String) -> bool:
	return _bounded_motion.bind(path)


func configure(data_root: String, catalog: RefCounted) -> bool:
	discard_checkpoint_background()
	_pins.clear()
	_scene.clear()
	_bounded_motion = BoundedMotion.new()
	_catalog = catalog
	_chapter_sobs = data_root.path_join("prelude-chapters/source")
	var source_root := data_root.get_base_dir().path_join("prelude-source")
	for argument: String in OS.get_cmdline_user_args():
		if argument.begins_with("--prelude-candidate-root="):
			var explicit := argument.trim_prefix("--prelude-candidate-root=")
			if explicit.is_absolute_path():
				source_root = explicit.simplify_path()
	_opening_sobs = source_root.path_join("small/解包/SCRIPT")
	_table_root = data_root.path_join("prelude-image-admission")
	for argument: String in OS.get_cmdline_user_args():
		if argument.begins_with("--prelude-image-admission-root="):
			var explicit := argument.trim_prefix("--prelude-image-admission-root=")
			if not explicit.is_absolute_path():
				return false
			_table_root = explicit.simplify_path()
	if _catalog.picture_library_status() != "active":
		return false
	_index_sha = FastIntegrity.file(_table_root.path_join("index.json"))
	var library_sha: String = _catalog.picture_library_sha256()
	if (library_sha == R13_LIBRARY_SHA) != (_index_sha == R13_INDEX_SHA):
		return false
	if (library_sha == R14_LIBRARY_SHA) != (_index_sha == R14_INDEX_SHA):
		return false
	if (library_sha == R15_LIBRARY_SHA) != (_index_sha == R15_INDEX_SHA):
		return false
	var bundle: Dictionary = Common.PAIRED_PORTRAIT_BUNDLES.get(library_sha, {})
	if not Common.portrait_sidecar_matches(library_sha, "prelude", _index_sha):
		return false
	var shared: bool = library_sha in [SHARED_LIBRARY_SHA, R06_LIBRARY_SHA, OTA_ATLAS_LIBRARY_SHA, R08_LIBRARY_SHA, R09_LIBRARY_SHA, R10_LIBRARY_SHA]
	var recovered_2x := (library_sha == RECOVERED_2X_LIBRARY_SHA and _index_sha == RECOVERED_2X_INDEX_SHA) \
		or (library_sha == R12_LIBRARY_SHA and _index_sha == R12_INDEX_SHA) \
		or (library_sha == R13_LIBRARY_SHA and _index_sha == R13_INDEX_SHA) \
		or (library_sha == R14_LIBRARY_SHA and _index_sha == R14_INDEX_SHA) \
		or (library_sha == R15_LIBRARY_SHA and _index_sha == R15_INDEX_SHA) or not bundle.is_empty()
	if not recovered_2x and (_index_sha not in [ISOLATED_INDEX_SHA, SHARED_INDEX_SHA] \
			or shared != (_index_sha == SHARED_INDEX_SHA)):
		return false
	var index := _pinned("index.json", _index_sha)
	if index.get("schema") != "wingless-prelude-original-admission/1" or index.get("registry_sha256") != REGISTRY_SHA:
		return false
	if _index_sha == SHARED_INDEX_SHA and index.get("r05_shared_sources", {}).get("index_sha256") != SHARED_LIBRARY_SHA:
		return false
	if recovered_2x and index.get("recovered_historical_2x", {}).get("picture_library_sha256") != library_sha:
		return false
	if library_sha == R13_LIBRARY_SHA and index.get("r13_exact_image_pair", {}).get("picture_library_sha256") != library_sha:
		return false
	if library_sha == R14_LIBRARY_SHA and index.get("r14_platform_view_pair", {}).get("picture_library_sha256") != library_sha:
		return false
	if library_sha == R15_LIBRARY_SHA and index.get("r15_cross_name_view_pair", {}).get("picture_library_sha256") != library_sha:
		return false
	if not bundle.is_empty():
		var pair: Dictionary = index.get("r17_master_rebase_pair", {})
		if pair.get("picture_library_sha256") != library_sha or pair.get("pc_sidecar_sha256") != bundle.pc \
				or pair.get("np_index_sha256") != bundle.np:
			return false
	for entry: Dictionary in index["scenes"]:
		_pins[entry.scene] = entry
	return _pins.size() == 62


func dispatch_stage(shell: RefCounted, stage: Control, step_id: String, context: Dictionary) -> Dictionary:
	if not is_instance_valid(stage) or not stage.has_method("execute_candidate_plan"):
		return _hold("actual_stage_not_attached")
	var scene: String = shell.scene_name
	var scene_index: Dictionary = shell.scene_index.get(scene, {})
	var profile: Dictionary = scene_index.get("stage_program", {})
	if profile.is_empty() or stage.program_path != shell.base.path_join(profile.file) or stage.get_script().resource_path \
			!= "res://candidate_stage_%s.gd" % scene_index.stage_adapter:
		return _hold("stage_adapter_or_program_mismatch")
	var plan := plan_stage(shell, step_id, context)
	if not plan.get("ok", false):
		return plan
	var allowed_motion := _bounded_motion.actual_slot(context, plan.row, scene_index, stage)
	var stage_context := context
	if not allowed_motion.is_empty():
		stage_context = context.merged({"allow_approximate_motion": true}, true)
		plan["source_reach"] = stage_context.duplicate(true)
	var receipt: Dictionary = await stage.execute_candidate_plan(plan, stage_context)
	if receipt.get("ok") != true:
		return _hold(str(receipt.get("reason", "stage_device_hold")))
	return {"ok": true, "status": "prelude_original_stage_completed", "receipt": receipt, "advances": false,
		"operation_id": context.operation_id, "epoch": context.epoch, "visit_id": context.visit_id,
		"pictures": plan.get("pictures", []), "active_only": plan.get("active_only", {}),
		"bounded_motion": allowed_motion}


func plan_stage(shell: RefCounted, step_id: String, context: Dictionary) -> Dictionary:
	var step: Dictionary = shell.steps.get(step_id, {})
	if step.is_empty() or not shell._live(step, context, "reached") or not _owner_matches(context):
		return _hold("actual_same_visit_source_reach_required")
	var row: Dictionary = shell.stage_bindings.get(step_id, {})
	if row.is_empty():
		return _hold("stage_operation_unbound")
	var external: Dictionary = shell.external_rows.get(step_id, {})
	if not external.is_empty() or row.get("disposition") == "external":
		return _hold("actual_external_owner_required")
	if row.get("disposition") == "hold" and not H110420Visual.horizontal_allowed(row, context):
		return _hold(str(row["hold_reason"]))
	var flags: Dictionary = context.get("flags", {})
	if flags.get("177") != 0 or flags.get("185") != 0 or flags.get("186") != 0 or context.get("normal_effects") != true:
		return _hold("original_stage_flags_not_admitted")
	var registered: Dictionary = shell.scene_index[context.scene]
	if registered.stage_adapter == "02" and not stage02_source_entry(registered.boundary, context):
		return _hold("original_chapter02_entry_not_admitted")
	if not _branch_matches(row, flags):
		return _hold("original_stage_branch_not_admitted")
	var scene := _stage_scene(context.scene, context.source_sha256)
	if scene.is_empty() or scene.stage_sha256 != shell.scene_index[context.scene].stage_program.sha256:
		return _hold("original_stage_index_not_admitted")
	var call: Dictionary = scene.calls.get(str(int(row.pc)), {})
	var plan := {"ok": true, "status": "candidate_stage_dispatch_plan", "row": row.duplicate(true),
		"source_reach": context.duplicate(true), "resources": {}, "pictures": [], "requires_actual_stage_receipt": true,
		"formal_activation": false, "unified_image_admission": _index_sha}
	if row.get("disposition") == "guard_skip":
		return plan
	if not call.is_empty():
		if call.stage_id != row.id or call.step != step_id or call.raw_sha256 != row.raw_sha256 \
				or call.raw_span_sha256 != row.raw_span_sha256 or call.callee != row.callee \
				or call.source_condition != row.get("source_condition", {}) or not call.held.is_empty():
			return _hold("original_picture_call_not_admitted")
		if call.has("active_only"):
			plan["active_only"] = call.active_only
		var selected: Array[Dictionary] = []
		for admission: Dictionary in call.rows:
			var allowed := _selected_random(admission, context)
			if allowed < 0:
				return _hold("actual_H75_selection_required")
			if allowed > 0:
				selected.append(admission)
		for admission: Dictionary in selected:
			var picture := _open_picture(admission, context)
			if picture.is_empty():
				return _hold("original_picture_object_unavailable:" + str(admission.request.asset_key))
			plan.resources[admission.request.asset_key] = picture
			plan.pictures.append({"request": admission.request, "proof": admission.proof, "geometry": admission.geometry,
				"physical_raster": _size_pair(picture.texture.get_size()), "operation": admission.operation,
				"sha256": picture.sha256, "sampling": admission.get("sampling", "stage_original_logical_space"),
				"shared_image_proof": admission.get("shared_image_proof", {})})
	return plan


func _owner_matches(context: Dictionary) -> bool:
	var reach: Dictionary = context.get("source_reach", {})
	return context.get("source") == "Prelude" and context.get("operation_id") is String \
		and not context.operation_id.is_empty() and context.get("reference_mode", false) != true \
		and context.get("reference_fixture", false) != true and reach.get("authority") == "actual_source_control" \
		and reach.get("source_sha256") == context.get("source_sha256") and reach.get("pc") == context.get("pc") \
		and reach.get("raw_sha256") == context.get("raw_sha256") and reach.get("epoch") == context.get("epoch") \
		and reach.get("visit_id") == context.get("visit_id") and reach.get("operation_id") == context.operation_id


static func stage02_source_entry(boundary: Dictionary, context: Dictionary) -> bool:
	var source_entry: Dictionary = context.get("source_entry", {})
	if source_entry.get("authority") != "actual_source_control" or source_entry.get("target_scene") != context.get("scene") \
			or source_entry.get("epoch") != context.get("epoch") or source_entry.get("visit_id") != context.get("visit_id") \
			or not source_entry.get("frame_id") is String or source_entry.frame_id.is_empty():
		return false
	if boundary.has("call_pc"):
		return source_entry.get("scene") == boundary.scene and source_entry.get("call_pc") == boundary.call_pc \
			and source_entry.get("chapter_selection") == boundary.requires_actual_chapter_selection_index
	for prior: Dictionary in boundary.get("source_predecessors", []):
		if source_entry.get("scene") == prior.scene and source_entry.get("H50_pc") == prior.H50_pc \
				and source_entry.get("H1_pc") == prior.H1_pc \
				and (prior.choice_rows.is_empty() or prior.choice_rows.any(func(row: Variant) -> bool:
					return source_entry.get("choice_row") is int and row == source_entry.choice_row)):
			return true
	return false


func _branch_matches(row: Dictionary, flags: Dictionary) -> bool:
	for requirement: Dictionary in row.get("guard_requirements", []):
		var proof: Dictionary = requirement.get("proof", {})
		var expects_nonzero: bool = requirement.get("required_result") == "nonzero"
		if proof.get("kind") == "static_signed_ge":
			if proof.get("comparison_result") != expects_nonzero:
				return false
		elif proof.get("kind") == "actual_global_nonzero":
			var actual: Variant = flags.get(str(int(proof.flag)))
			if not (actual is int or actual is float) or not is_finite(float(actual)) \
					or floorf(float(actual)) != float(actual) or (actual != 0) != expects_nonzero:
				return false
		else:
			return false
	return true


func _selected_random(admission: Dictionary, context: Dictionary) -> int:
	if admission.get("random_index") == null:
		return 1
	if context.get("source_H75_authority") == PreludeH75.AUTHORITY:
		var index := PreludeH75.picture_index(admission, context)
		if index < 0:
			return -1
		return 1 if index == int(admission.random_index) else 0
	var proof: Dictionary = admission["random_source"]
	var projected: Dictionary = context.get("prelude_staff_visual_choice", {})
	if preload("res://formal/prelude_staff_visual_choice.gd").matches(projected, context, proof):
		return 1 if projected.index == int(admission.random_index) else 0
	var selection: Dictionary = context.get("native_visual_choice_receipt", {})
	var chosen: Variant = selection.get("index")
	if selection.get("source") != "Prelude" or selection.get("scene") != context.scene or selection.get("pc") != context.pc \
			or selection.get("epoch") != context.epoch or selection.get("visit_id") != context.visit_id \
			or selection.get("operation_id") != context.operation_id or selection.get("native") != proof.native \
			or selection.get("library_pc") != proof.library_pc or selection.get("switch_pc") != proof.switch_pc \
			or not chosen is int or chosen not in range(int(proof.limit)) \
			or context.get("source_H75_authority") != "actual_native_H75" or context.get("source_H75_result") != chosen:
		return -1
	return 1 if chosen == int(admission.random_index) else 0


func _stage_scene(scene: String, expected_sha: String) -> Dictionary:
	if _scene.get("scene") == scene:
		return _scene if _scene["source_sha256"] == expected_sha else {}
	var pin: Dictionary = _pins.get(scene, {})
	if pin.get("scope") != "registered_stage_scene" or pin.get("source_sha256") != expected_sha:
		return {}
	var entry := _pinned(pin.file, pin.sha256)
	if entry.get("scope") != pin.scope or entry.get("scene") != scene or entry.get("source_sha256") != expected_sha:
		return {}
	_scene = entry
	return entry


func _open_picture(admission: Dictionary, context: Dictionary, background: BackgroundDecode.Job = null) -> Dictionary:
	var request: Dictionary = admission["request"]
	var record: Dictionary = _catalog.picture_selection(request, {
		"original_site_admitted": true, "original_gate_accepted": true,
		"epoch": context.epoch, "visit_id": context.visit_id, "operation_id": context.operation_id})
	if admission.has("retired_pc_source"):
		return _open_retired_pc_picture(admission, record)
	if not record.is_empty() and not _same_selection(record, admission):
		return {}
	var primary: String = "main" if admission.operation == "file" else "base"
	var geometry: Dictionary = admission["geometry"]
	var owner: WeakRef = weakref(_catalog)
	var original := func() -> Texture2D:
		var holder: RefCounted = owner.get_ref()
		return _source_texture(holder, admission, record, background) if holder != null else null
	var texture: Texture2D
	if admission.operation == "file" and admission.stage_method in ["actor_prepare", "actor_pose_cross"]:
		texture = _catalog.prelude_pc_portrait(request, admission.parts[primary].sha256, geometry, original)
	if texture == null:
		texture = original.call()
	if texture == null:
		return {}
	return {"asset_key": request.asset_key, "texture": texture, "origin": _vec(geometry.native_origin),
		"size": _vec(geometry.native_size), "operation": admission.operation, "sha256": admission.parts[primary].sha256,
		"media_fidelity": "prelude_unified_%s" % admission.physical_family, "unified_original_picture": true,
		"source_bookmark_picture": {"request": request.duplicate(true), "source_sha256": context.source_sha256,
			"raw_sha256": context.raw_sha256, "admission_index_sha256": _index_sha,
			"parts": admission.parts.duplicate(true)}}


func restore_owned_picture(value: Dictionary, context: Dictionary, front_background := false) -> Dictionary:
	if context.get("epoch", "").is_empty() or context.get("visit_id", "").is_empty():
		return {}
	var restored := _restored_admission(value)
	if restored.is_empty():
		return {}
	var background: BackgroundDecode.Job
	if (front_background and _checkpoint_background != null
			and restored.admission.get("operation") == "file" and restored.admission.parts.size() == 1
			and restored.admission.parts.get("main", {}).get("sha256") == _checkpoint_background.sha):
		background = _join_checkpoint_background()
	var at_call := context.merged({"source_sha256": restored.source_sha256, "raw_sha256": restored.raw_sha256}, true)
	var ready:=_open_picture(restored.admission,at_call,background)
	_restore.pump()
	return ready


func _restored_admission(value: Dictionary) -> Dictionary:
	var request: Variant = value.get("request")
	if not request is Dictionary or request.get("source") != "Prelude" or not request.get("site") is Dictionary:
		return {}
	var name: Variant = request.get("scene")
	var source_sha: Variant = value.get("source_sha256")
	var saved_index: Variant = value.get("admission_index_sha256")
	if not name is String or not source_sha is String or not saved_index is String:
		return {}
	if saved_index != _index_sha and not _same_legacy_picture_scene(saved_index, name, source_sha):
		return {}
	var scene := _stage_scene(name, source_sha)
	var call: Dictionary = scene.get("calls", {}).get(str(int(request.get("site", {}).get("pc", -1))), {})
	if call.get("raw_sha256") != value.get("raw_sha256"):
		return {}
	for admission: Dictionary in call.get("rows", []):
		if admission.request == request and admission.parts == value.get("parts"):
			return {"admission": admission, "source_sha256": scene.source_sha256, "raw_sha256": call.raw_sha256}
	return {}


func start_checkpoint_background(checkpoint: Dictionary) -> void:
	if _checkpoint_task<0 and _catalog!=null:
		_restore.begin(_catalog._pictures,_index_sha,checkpoint)
	if _checkpoint_task >= 0 or not checkpoint.get("stage") is Dictionary:
		return
	var stage: Dictionary = checkpoint.stage
	var pages: Variant = stage.get("pages")
	var front: Variant = stage.get("front")
	if not pages is Array or pages.size() != 2 or front not in [0, 1] or not pages[int(front)] is Dictionary:
		return
	var layer: Variant = pages[int(front)].get("background")
	var value: Variant = layer.get("source") if layer is Dictionary and not layer.has("solid") else null
	var request: Variant = value.get("request") if value is Dictionary else null
	if not request is Dictionary or request.get("source") != "Prelude" or request.get("role") != "numbered_background":
		return
	if not Thread.is_main_thread() or OS.has_feature("nothreads") or OS.get_processor_count() < 2:
		return
	var configured := int(ProjectSettings.get_setting("threading/worker_pool/max_threads", -1))
	var available := preload("res://fast/pressure.gd").headroom()
	if configured in [0, 1] or (available >= 0 and available < 64 * 1024 * 1024):
		return
	# A saved digest can request a bounded decode of an indexed object. It
	# cannot authorize a texture. The live admission and file are checked at use.
	var parts: Variant = value.get("parts")
	var part: Variant = parts.get("main") if parts is Dictionary and parts.size() == 1 else null
	if not part is Dictionary or not part.get("sha256") is String:
		return
	var job: BackgroundDecode.Job = _catalog.checkpoint_background_job(part.sha256)
	if job == null:
		return
	var task := WorkerThreadPool.add_task(job.decode, true, "Prelude checkpoint background")
	if task >= 0:
		_checkpoint_background = job
		_checkpoint_task = task


func discard_checkpoint_background() -> void:
	_restore.close()
	_join_checkpoint_background()


func _join_checkpoint_background() -> BackgroundDecode.Job:
	if _checkpoint_task < 0:
		return null
	WorkerThreadPool.wait_for_task_completion(_checkpoint_task)
	_checkpoint_task = -1
	var job := _checkpoint_background
	_checkpoint_background = null
	return job


func _same_legacy_picture_scene(index_sha: String, name: String, source_sha: String) -> bool:
	var pin: Dictionary = _pins.get(name, {})
	if not BookmarkVersions.permits(index_sha, name, pin.get("sha256", "")) \
			or pin.get("scope") != "registered_stage_scene" or source_sha != pin.get("source_sha256"):
		return false
	var source := _chapter_sobs.path_join(name)
	if not FileAccess.file_exists(source):
		source = _opening_sobs.path_join(name)
	return FileAccess.file_exists(source) and FastIntegrity.file(source) == source_sha


func _open_retired_pc_picture(admission: Dictionary, record: Dictionary) -> Dictionary:
	var witness: Variant = admission.get("retired_pc_source")
	var geometry: Dictionary = admission["geometry"]
	var request: Dictionary = admission["request"]
	if (not witness is Dictionary or not witness.get("old_part") is Dictionary
			or admission.operation != "file" or admission.stage_method not in ["actor_prepare", "actor_pose_cross"]):
		return {}
	var old: Dictionary = witness.old_part
	var old_sha: String = old.get("sha256", "")
	if (old_sha.length() != 64 or old.get("path") != "objects/%s/%s.png" % [old_sha.left(2), old_sha]
			or old.get("raster_size") != geometry.get("native_size")):
		return {}
	if not record.is_empty() and not _same_selection(record, admission.merged({"parts": {"main": old}}, true)):
		return {}
	# The old PNG identifies this original actor. Its scoped sidecar supplies the drawing.
	var without_old_pixels := func() -> Texture2D: return null
	var texture: Texture2D = _catalog.prelude_pc_portrait(request, old_sha, geometry, without_old_pixels)
	if texture == null:
		return {}
	return {"asset_key": request.asset_key, "texture": texture, "origin": _vec(geometry.native_origin),
		"size": _vec(geometry.native_size), "operation": admission.operation, "sha256": old_sha,
		"media_fidelity": "prelude_unified_%s" % admission.physical_family, "unified_original_picture": true}


static func _source_texture(catalog, admission: Dictionary, record: Dictionary,
		background: BackgroundDecode.Job = null) -> Texture2D:
	var backing: Texture2D
	if background != null:
		var prepared: Dictionary = catalog.materialize_checkpoint_background(admission.parts["main"], background)
		if prepared.is_empty():
			return null
		# Keep the normal backing alive while the original selection is resolved.
		backing = prepared.get("texture")
	if not record.is_empty():
		return catalog.picture_selection_texture(record)
	var verified := {}
	for part_role: String in admission.parts:
		var part: Dictionary = admission.parts[part_role]
		var sha: String = part["sha256"]
		if part["path"] != "objects/%s/%s.png" % [sha.left(2), sha]:
			return null
		var actual: Dictionary = catalog.verified_source_picture_part(part.path, sha, part.bytes, part.raster_size)
		if actual.is_empty():
			return null
		verified[part_role] = actual
	return backing if backing != null else catalog.picture_parts_texture(verified, admission.operation, admission.patch_rect)


func _same_selection(record: Dictionary, admission: Dictionary) -> bool:
	var rendition: Dictionary = record.get("rendition", {})
	var parts: Array = rendition.get("parts", [])
	if rendition.get("operation") != admission.operation or parts.size() != admission.parts.size():
		return false
	for part: Dictionary in parts:
		var expected: Dictionary = admission.parts.get(part.get("role"), {})
		if expected.is_empty() or expected.sha256 != part.get("sha256") or expected.raster_size != part.get("raster_size"):
			return false
	return rendition.get("composition", record.get("composition", {})).get("patch_rect") == admission.patch_rect


func _pinned(file: String, expected: String) -> Dictionary:
	var path := _table_root.path_join(file)
	if FastIntegrity.file(path) != expected:
		return {}
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	return parsed if parsed is Dictionary else {}


func _vec(pair: Array) -> Vector2:
	return Vector2(pair[0], pair[1])


func _size_pair(size: Vector2) -> Array:
	return [size.x, size.y]


static func native_rect(texture: Texture2D, at: Vector2, native_size: Vector2) -> TextureRect:
	var node := TextureRect.new()
	node.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	node.stretch_mode = TextureRect.STRETCH_SCALE
	node.mouse_filter = Control.MOUSE_FILTER_IGNORE
	node.texture = texture
	node.position = at
	node.size = native_size
	return node


func _hold(reason: String) -> Dictionary:
	return {"ok": false, "status": "prelude_original_picture_hold", "reason": reason, "advances": false}
