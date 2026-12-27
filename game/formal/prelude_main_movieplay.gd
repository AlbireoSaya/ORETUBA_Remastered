extends RefCounted
## The MAIN MoviePlay route owns one admitted H.264 stream and child return.
## Source flags are written by the parent only after accepting this receipt.

const Routes := preload("res://formal/prelude_chapter_routes.gd")
const MAIN_SHA := "5b3f8df335028666dc5293659182e64c70ceb42c64979b507d846faf69e672c2"
const CHILD_SHA := "107d40db66fe0d1ea426c4993d8dd6d1218325d4c36004183b856f77a0a31e2d"
const MAIN_EDGE_SHA := "b2d2a94c3ecc4491b3fbddfce00d2c3988633d090ffad5cb0fe7d61c646a70c6"
const VIDEO_SHA := "3a2a07cc71b45979870813d1d747f92f298f6e393523318586dde785aa5a7444"
const VIDEO_KEY := "loose::media/data/OP03.usm"
const VIDEO_PATH := "res://media/3a/" + VIDEO_SHA + ".mp4"
const VIDEO_BYTES := 103595899
const STEP := "prelude-main@2880/movieplay@1208"
const OWNER_FIELDS := ["epoch", "visit_id", "frame_id", "generation", "actual_main_resume_pc", "old_G0"]

var _pending: Dictionary = {}
var _consumed_owner: Dictionary = {}
var _serial := 0
var _active := false


func ready(plan: Dictionary, parent: Dictionary, main: PackedByteArray, child: PackedByteArray, catalog) -> Dictionary:
	if _active or not _pending.is_empty():
		return _hold("prelude_movie_already_pending")
	if (not _valid_parent(parent) or plan.get("status") != "original_movie_service_required"
			or plan.get("source") != "Prelude" or plan.get("main_source_sha256") != MAIN_SHA
			or plan.get("scene") != "movieplay.sob" or plan.get("call_pc") != 2880 or plan.get("resume_pc") != 2896):
		return _hold("prelude_movie_parent_step_unowned")
	if _same_owner(_consumed_owner, parent):
		return _hold("prelude_movie_child_already_returned")
	if (Routes.digest(main) != MAIN_SHA or Routes.digest(child) != CHILD_SHA
			or Routes.code_sha(main, 2872, 2916) != MAIN_EDGE_SHA):
		return _hold("prelude_movie_source_does_not_match")
	if catalog == null or not catalog.has_method("movie") or not catalog.has_method("physical_path"):
		return _hold("prelude_movie_catalog_unavailable")
	var location := {"source": "Prelude", "scene": "movieplay.sob", "step": STEP,
		"epoch": parent.epoch, "visit_id": parent.visit_id}
	var donor := {"source": "OTV", "asset_key": VIDEO_KEY}
	var entry: Dictionary = catalog.movie(location, donor, true)
	if entry.get("files", {}).get("main") != VIDEO_PATH or not _raster(entry.get("geometry", {}).get("raster_size")):
		return _hold("prelude_movie_exact_final_binding_unavailable")
	var physical: String = catalog.physical_path(VIDEO_PATH)
	if not verified_file(physical):
		return _hold("prelude_movie_exact_final_file_unavailable")
	_serial += 1
	var operation := "prelude-movieplay/%s/%s/%s/%d" % [parent.epoch, parent.visit_id, parent.generation, _serial]
	var action := {"id": STEP, "command": "movie.start", "media": donor,
		"epoch": parent.epoch, "visit_id": parent.visit_id, "operation_id": operation,
		"generation": parent.generation, "native_dispatched": true,
		"args": {"allow_player_skip": true, "allow_skip": false, "allow_first_escape": false,
			"seen": parent.old_G0 != 0, "skip_inputs": [], "preserve_video_aspect": true}}
	_pending = {"bridge_kind": "prelude_main_movieplay_once", "operation_id": operation,
		"owner": parent.duplicate(true), "location": location, "action": action,
		"expected_path": VIDEO_PATH, "video_sha256": VIDEO_SHA}
	return {"ok": true, "status": "prelude_movie_ready", "operation_id": operation}


func dispatch(ticket: Dictionary, run_movie: Callable, live_parent: Callable) -> Dictionary:
	if _active or _pending.is_empty() or ticket.get("status") != "prelude_movie_ready" \
			or ticket.get("operation_id") != _pending.operation_id:
		return _hold("prelude_movie_ticket_unowned")
	var request := _pending
	_pending = {}
	if not run_movie.is_valid() or not _parent_is_live(live_parent, request.owner):
		return _hold("prelude_movie_dispatch_owner_changed")
	_active = true
	var reply: Variant = await run_movie.call(request.duplicate(true))
	_active = false
	if not _parent_is_live(live_parent, request.owner):
		return _hold("prelude_movie_parent_changed_while_waiting")
	var source_disposition := _accepted_decoder_status(reply, request)
	if source_disposition.is_empty():
		var denied := _hold("prelude_movie_no_verified_playback_return")
		if reply is Dictionary:
			denied["decoder_status"] = reply.get("state", reply.get("status", "unknown"))
		return denied
	_consumed_owner = request.owner.duplicate(true)
	return {"ok": true, "status": "prelude_movie_child_returned", "source": "Prelude", "scene": "movieplay.sob",
		"source_sha256": CHILD_SHA, "main_source_sha256": MAIN_SHA, "main_call_pc": 2880, "main_resume_pc": 2896,
		"prepare_pc": 1208, "play_pc": 1800, "natural_wait_source_pc": 2100,
		"source_input_gate": {"old_G0": request.owner.old_G0, "read_pc": 1884, "repeat_guard_pc": 1896,
			"repeat_input_eligible": request.owner.old_G0 != 0, "native_input_sample_claimed": false},
		"retirement_pc": 2168, "terminal_source_write_pc": 2748, "source_ret_pc": 2768,
		"source_flags": {"0": 1}, "decoder_released": true, "source_disposition": source_disposition,
		"decoder_observation": reply.duplicate(true), "operation_id": request.operation_id,
		"epoch": request.owner.epoch, "visit_id": request.owner.visit_id, "frame_id": request.owner.frame_id,
		"generation": request.owner.generation, "video_sha256": VIDEO_SHA}


static func verified_file(path: String) -> bool:
	return (not path.is_empty() and path.get_extension().to_lower() == "mp4" and FileAccess.file_exists(path)
		and FileAccess.get_size(path) == VIDEO_BYTES and FileAccess.get_sha256(path) == VIDEO_SHA)


static func matches_bridge_request(request: Dictionary) -> bool:
	var owner: Variant = request.get("owner")
	var location: Variant = request.get("location")
	var action: Variant = request.get("action")
	if (request.get("bridge_kind") != "prelude_main_movieplay_once" or request.get("expected_path") != VIDEO_PATH
			or request.get("video_sha256") != VIDEO_SHA or not _nonempty(request.get("operation_id"))
			or not owner is Dictionary or not _valid_parent(owner) or not location is Dictionary or not action is Dictionary):
		return false
	if (location.get("source") != "Prelude" or location.get("scene") != "movieplay.sob" or location.get("step") != STEP
			or action.get("id") != STEP or action.get("command") != "movie.start" or action.get("operation_id") != request.operation_id
			or action.get("generation") != owner.generation or action.get("native_dispatched") != true):
		return false
	for field: String in ["epoch", "visit_id"]:
		if owner[field] != location.get(field) or owner[field] != action.get(field):
			return false
	return (action.get("media") == {"source": "OTV", "asset_key": VIDEO_KEY}
		and action.get("args") == {"allow_player_skip": true, "allow_skip": false, "allow_first_escape": false,
			"seen": owner.old_G0 != 0, "skip_inputs": [], "preserve_video_aspect": true})


static func _accepted_decoder_status(reply: Variant, request: Dictionary) -> String:
	if (not reply is Dictionary or reply.get("ok") != true or reply.get("released") != true
			or reply.get("input_released") != true or reply.get("did_start") != true or reply.get("did_attempt_open") != true
			or reply.get("verified_video_sha256") != VIDEO_SHA or reply.get("shared_decoder_inactive") != true
			or reply.get("cinema_released_by_same_operation") != true
			or reply.get("asset_key") != VIDEO_KEY or not preload("res://ports/movie_stream.gd").accepts(reply.get("decoder"))
			or reply.get("raster_width") != 1920 or reply.get("raster_height") != 1080
			or reply.get("old_G0_movie_seen") != (request.owner.old_G0 != 0)
			or not reply.get("texture_submissions") is int or reply.texture_submissions < 1
			or reply.get("operation_id") != request.operation_id or reply.get("epoch") != request.owner.epoch
			or reply.get("visit_id") != request.owner.visit_id or reply.get("generation") != request.owner.generation):
		return ""
	if reply.get("state") == "ended" and reply.get("cancel_input", "") == "":
		return "natural"
	if reply.get("state") == "cancelled" and reply.get("cancel_input") == "player_skip" \
			and reply.get("abandoned_before_start", false) == false:
		return "player_skip"
	return ""


static func _valid_parent(value: Dictionary) -> bool:
	return (value.get("source") == "Prelude" and value.get("scene") == "main.sob"
		and value.get("main_source_sha256") == MAIN_SHA and value.get("pc") == 2880
		and _nonempty(value.get("epoch")) and _nonempty(value.get("visit_id")) and _nonempty(value.get("frame_id"))
		and value.get("generation") is int and value.generation >= 0
		and (value.get("old_G0") is int or value.get("old_G0") is float) and value.old_G0 in [0, 1]
		and value.get("actual_main_resume_pc") in [2500, 2732, 2940, 3056, 3148])


static func _same_owner(expected: Dictionary, live: Dictionary) -> bool:
	if not _valid_parent(expected) or not _valid_parent(live):
		return false
	for field: String in OWNER_FIELDS:
		if expected[field] != live[field]:
			return false
	return true


static func _parent_is_live(provider: Callable, expected: Dictionary) -> bool:
	if not provider.is_valid():
		return false
	var live: Variant = provider.call()
	return live is Dictionary and _same_owner(expected, live)


static func _raster(value: Variant) -> bool:
	return value is Array and value.size() == 2 and value[0] == 1920 and value[1] == 1080


static func _nonempty(value: Variant) -> bool:
	return value is String and not value.is_empty()


static func _hold(reason: String) -> Dictionary:
	return {"ok": false, "status": reason}
