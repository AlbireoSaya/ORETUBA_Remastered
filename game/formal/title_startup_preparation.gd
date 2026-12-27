extends RefCounted

const Domain := preload("res://formal/progress_domain.gd")
const ProgressRequest := preload("res://formal/profile_progress_snapshot.gd")
const FlowProgress := preload("res://formal/flow_product_progress.gd")
const ChoiceProof := preload("res://formal/flow_choice_proof.gd")
const History := preload("res://formal/navigation_history.gd")
const RouteAtlas := preload("res://formal/flow_route_atlas.gd")
const Storage := preload("res://formal/player_storage.gd")
const PreludeFlowStorage := preload("res://formal/prelude_flow_storage.gd")

var _mode: String
var _mutex := Mutex.new()
var _cancelled := false
var _progress_request: ProgressRequest


func _init(mode := "") -> void:
	_mode = Domain.active_mode() if mode.is_empty() else mode


# Call before starting this preparation. A new live intent gets its own instance.
func begin_progress_snapshot(profile_key: String, context_id: int, flow_root := "",
		flow_path := "", profile_schema := "") -> void:
	var request: ProgressRequest = ProgressRequest.begin(profile_key, context_id, flow_root, flow_path,
		profile_schema, Domain.save_root(_mode))
	if request._intent != 0:
		Storage.begin_progress_intent(request._intent, _mode)
	_mutex.lock()
	if _progress_request != null:
		Storage.cancel_progress_intent(_progress_request._intent, _mode)
		_progress_request.cancel()
		Storage.cancel_progress_intent(request._intent, _mode)
		request.cancel()
	if _cancelled:
		Storage.cancel_progress_intent(request._intent, _mode)
		request.cancel()
	_progress_request = request
	_mutex.unlock()


func take_progress_snapshot(profile_key: String, context_id: int) -> Dictionary:
	_mutex.lock()
	var request := _progress_request
	_mutex.unlock()
	if request == null or _mode != Domain.active_mode():
		return {"status": "stale"}
	return request.take(profile_key, context_id, Storage.matches_progress_generation.bind(_mode),
		Storage.remember_progress_source.bind(_mode), Storage.remember_progress_migration.bind(_mode))


func cancel() -> void:
	_mutex.lock()
	_cancelled = true
	if _progress_request != null:
		Storage.cancel_progress_intent(_progress_request._intent, _mode)
		_progress_request.cancel()
	_mutex.unlock()


func _is_cancelled() -> bool:
	_mutex.lock()
	var cancelled := _cancelled
	_mutex.unlock()
	return cancelled


func prepare_navigation(flow_root: String, flow_path: String, read_profile: bool,
		profile_key: String, profile_schema: String) -> Dictionary:
	_mutex.lock()
	var request := _progress_request
	_mutex.unlock()
	var active_intent := request._intent if request != null and request._intent != 0 else Storage.current_progress_intent(_mode)
	var view := request.start_validation(profile_key, flow_root, flow_path, profile_schema) if request != null else {}
	var expected: Dictionary = view.get("files", {}) if view.has("rules") else {}
	var prepared := _prepare_navigation(view.get("root", flow_root), view.get("chapter", flow_path),
		read_profile, profile_key, profile_schema, expected, _mode, flow_root)
	if view.has("rules") and prepared.get("admission_family") != expected:
		view.erase("rules")
	prepared.erase("admission_family")
	var original: Dictionary = prepared.get("admitted_payload", {})
	prepared.erase("admitted_payload")
	if prepared.has("progress") and not prepared.profile_invalid:
		Storage.finish_progress_intent(active_intent, _mode)
	if request != null:
		var valid: bool = view.ok and prepared.has("progress") and not prepared.get("profile_invalid", true)
		var raw: Dictionary = prepared.get("progress", {})
		var effective := raw
		if valid and prepared.history.has_chapter_directory():
			effective = FlowProgress.restore_legacy(raw, {"custody": prepared.custody, "history": prepared.history})
		var migration_digest := ""
		if valid and view.has("rules") and effective != raw and not original.is_empty():
			var normalized := original.duplicate()
			normalized.progress = effective
			var context := HashingContext.new()
			if context.start(HashingContext.HASH_SHA256) == OK and context.update(var_to_bytes(normalized)) == OK:
				migration_digest = context.finish().hex_encode()
		request.finish_validation(view, prepared.get("generation", {}), effective, valid, effective != raw, migration_digest)
	# Keep early progress proofs and mode switching independent of display data.
	if request == null and not Thread.is_main_thread() and not _is_cancelled() and prepared.has("history"):
		var atlas := RouteAtlas.new()
		if atlas.prepare_title(flow_root.path_join(RouteAtlas.FILE), prepared.history):
			prepared["route_atlas"] = atlas
	return prepared


# Switching reads the requested domain without issuing or consuming a title receipt.
func prepare_mode_profile(flow_root: String, flow_path: String, mode: String) -> Dictionary:
	if mode not in [Domain.PERSONAL, Domain.CLEARED]:
		return {}
	var prepared := _prepare_navigation(flow_root, flow_path, true, "profile", "wingless-formal-profile/1", {}, mode, flow_root)
	prepared.erase("admission_family")
	prepared.erase("admitted_payload")
	if _is_cancelled():
		return {}
	if not prepared.is_empty() and not PreludeFlowStorage.chapter_saves_valid(mode):
		prepared.prelude_log_ok = false
	return prepared


func _prepare_navigation(flow_root: String, flow_path: String, read_profile: bool,
		profile_key: String, profile_schema: String, expected: Dictionary, mode: String,
		source_flow_root: String) -> Dictionary:
	var history := History.new(mode)
	if _is_cancelled() or not history.configure(flow_root, Callable(), flow_path):
		return {}
	var proof := ChoiceProof.new()
	# The profile admission snapshot only contains the rule files. The
	# display choices still use the installed formal script and atlas.
	proof.configure(history, source_flow_root.get_base_dir(), source_flow_root)
	var result := {"history": history, "choice_proof": proof, "prelude_log_ok": true, "profile_invalid": false}
	if not read_profile or _is_cancelled():
		return result
	if history.has_chapter_directory():
		var validity := {}
		var frames := PreludeFlowStorage.load_frames(mode, validity)
		var frames_ok := history.put_prelude_read_archive(frames)
		result.prelude_log_ok = history.load_prelude_log() and validity.ok and frames_ok and history.prelude_traversals_ok
	if _is_cancelled():
		return result
	var prepare_packed_profile := func(profile: Dictionary) -> Dictionary:
		if _is_cancelled() or not _valid_profile(profile, profile_schema):
			return {}
		var integrity := {}
		var plan := history.prepare_history(profile.history, "", true, integrity)
		return {Storage.CORRUPT_HISTORY: true} if integrity.get("corrupt") == true else plan
	var read := Storage.read_profile(profile_key, prepare_packed_profile, expected, mode)
	if _is_cancelled():
		return result
	var profile: Dictionary = read.get("payload", {})
	if profile.is_empty():
		result.profile_invalid = Storage.has_revision(profile_key, mode)
		return result
	if not _valid_profile(profile, profile_schema):
		result.profile_invalid = true
		return result
	var plan: Dictionary = read.history_plan if read.has("history_plan") else history.prepare_history(profile.history)
	if plan.is_empty():
		result.profile_invalid = true
	elif not _is_cancelled():
		history.commit_prepared_history(plan)
		proof.commit_marks(proof.prepare_marks(profile.history.get(ChoiceProof.SAVE_KEY)))
		result.progress = profile.progress
		result.generation = read.generation
		result.admission_family = read.get("admission_family", {})
		if not result.admission_family.is_empty():
			result.admitted_payload = profile
		result.custody = read.get("custody", {})
	return result


func _valid_profile(profile: Dictionary, schema: String) -> bool:
	return (profile.get("schema") == schema and profile.get("history") is Dictionary
		and profile.get("progress") is Dictionary)
