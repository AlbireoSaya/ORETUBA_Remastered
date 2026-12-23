extends RefCounted
## Uses actual host responses for a single source scene instance.
## Rendering, playback, and dispatch are owned by the host.

func plan(control: Dictionary, session: Dictionary) -> Dictionary:
	if control.get("resolver") != "ot.opening_movie":
		return {}
	var args: Dictionary = control["args"]
	var epoch: Variant = session.get("epoch")
	var frame: Variant = session.get("parent")
	if not epoch is String or epoch.is_empty() or not frame is Dictionary:
		return {}
	if frame.get("source") != "OT" or frame.get("scene") != "main.sob" or frame.get("epoch") != epoch:
		return {}
	if frame.get("resume") != args["normal_new_game"]["keep_main_parent_pc"]:
		return {}
	var phase: String = session.get("phase", "")
	match phase:
		"entry":
			if session.get("pc") != args["normal_new_game"]["source_gate"] or not _is_word(session.get("G905")):
				return {}
			if session["G905"] != 0:
				return _after_opening(args, frame, "non_fresh_original", false)
			return {"kind": "call_animated_op", "operation": args["animated_op"].duplicate(true)}
		"animation_return":
			return _after_animation(args, session, frame)
		"movie_wait":
			return _during_movie(args, session, frame)
	return {}


func _after_animation(args: Dictionary, session: Dictionary, frame: Dictionary) -> Dictionary:
	if (session.get("pc") != args["animated_op"]["parent_resume_offset"]
			or session.get("animation_completed") != true or session.get("animation_epoch") != session["epoch"]):
		return {}
	var settings: Variant = session.get("settings")
	if not settings is Dictionary or not _is_word(settings.get("H5_4")) or not _is_word(settings.get("H9_6_4")):
		return {"kind": "hold", "reason": "settings_missing"}
	if (int(settings["H5_4"]) & int(settings["H9_6_4"])) == 0:
		return _after_opening(args, frame, "setting_off", true)
	var media: Dictionary = args["movie"]["media"]
	var resolved: Variant = session.get("media")
	if not resolved is Dictionary or resolved.get("asset_key") != media["key"] or resolved.get("ready") != true:
		return {"kind": "hold", "reason": "op1_media_not_ready"}
	if not _is_word(settings.get("H9_6_8")) or not _is_word(settings.get("H9_6_5")):
		return {"kind": "hold", "reason": "render_or_volume_setting_missing"}
	var volume := clampi(int(settings["H9_6_5"]), 0, int(args["movie"]["settings"]["volume"]["max"]))
	var centibels := -10000 if volume == 0 else int(-pow(17.2 - 0.0671875 * volume, 3))
	return {"kind": "play_movie", "asset_key": media["key"], "parent_use_id": media["parent_use_id"],
		"child_use_id": media["child_use_id"], "selection_write": args["movie"]["selection_write"].duplicate(true),
		"volume_centibels": centibels, "render_route": settings["H9_6_8"],
		"width": media["width"], "height": media["height"],
		"wait": args["movie"]["wait"].duplicate(true)}


func _during_movie(args: Dictionary, session: Dictionary, frame: Dictionary) -> Dictionary:
	var media_event: Variant = session.get("media_event")
	var generation: Variant = session.get("media_generation")
	if (not media_event is Dictionary or media_event.get("epoch") != session["epoch"]
			or not generation is String or generation.is_empty() or media_event.get("generation") != generation
			or media_event.get("asset_key") != args["movie"]["media"]["key"]):
		return {}
	var status: String = media_event.get("state", "")
	var reason := ""
	if status == "native_open_error" and media_event.get("did_attempt_open") == true:
		reason = "confirmed_native_open_error"
	elif media_event.get("did_start") == true:
		if status == "ended":
			reason = "ended"
		elif media_event.get("new_escape") == true:
			reason = "allowed_input_cancel"
		elif media_event.get("old_G0_movie_seen") == true and media_event.get("new_repeat_input") == true:
			reason = "allowed_input_cancel"
	if reason.is_empty():
		return {"kind": "wait_movie"}
	if media_event.get("original_cleanup_completed") != true:
		return {"kind": "finish_device_and_restore", "reason": reason,
			"release_h626": args["movie"]["wait"]["release_h626"]}
	return _after_opening(args, frame, reason, true)


func _after_opening(args: Dictionary, frame: Dictionary, reason: String, set_seen: bool) -> Dictionary:
	var result := {"kind": "replace_scene", "reason": reason,
		"parent": frame.duplicate(true), "resume": args["resumed_source"].duplicate(true),
		"target": args["resumed_source"]["target"].duplicate(true)}
	if set_seen:
		result["movie_seen_write"] = args["movie"]["cleanup"]["finish_flag"].duplicate(true)
	return result


func _is_word(value: Variant) -> bool:
	return value is int or (value is float and is_finite(value) and value == int(value))
