extends SceneTree

const Player := preload("res://formal/player.tscn")
const Storage := preload("res://formal/player_storage.gd")
const Proof := preload("res://formal/flow_choice_proof.gd")
const PARENT := "OT:s01_02c.sob"
const CHOSEN := "OT:s01_02d1.sob"
const EXCLUDED := "OT:s01_02d2.sob"
const MENU := "native-choice-15612"


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var player = Player.instantiate()
	root.add_child(player)
	await player.ready_to_play
	var nav = player._navigation
	var checks := {}
	checks["player_available"] = player._available
	checks["nine_pages"] = nav.page_catalog().size() == 9
	checks["isolated_user_data"] = OS.get_user_data_dir().replace("\\", "/").contains("/profiles/qa-formal-choices-")
	var args := OS.get_cmdline_user_args()
	if "--legacy-slot" in args:
		await _check_legacy_slot(player, nav, checks)
		return
	if "--readback" in args:
		var states: Dictionary = nav._choice_proof._node_states()
		checks["cold_chosen"] = states.get(CHOSEN) == "chosen"
		checks["cold_excluded"] = states.get(EXCLUDED) == "not_chosen"
		var cold_view: Dictionary = nav.project_view("common")
		var cold_chosen := _slot(nav, cold_view, "common", CHOSEN)
		var cold_excluded := _slot(nav, cold_view, "common", EXCLUDED)
		checks["cold_projected_marks"] = cold_chosen.get("choice_state") == "chosen" \
			and cold_excluded.get("choice_state") == "not_chosen" and _private_lock(cold_excluded)
		_finish(checks, {"states": states})
		return

	var prelude: Dictionary = nav.project_view("prelude")
	var open_entries: Array = prelude["placements"].filter(func(slot: Dictionary) -> bool: return slot.has("entry_id"))
	checks["parallel_prelude_entries_unmarked"] = open_entries.size() == 6 and open_entries.all(
		func(slot: Dictionary) -> bool: return not slot.has("choice_state"))
	var session = player._session
	var boot: Dictionary = session.boot("main")
	checks["original_main_boot"] = boot.get("kind") != "blocked"
	# The probe starts at a near-menu source point. Discard the queued
	# opening action before seeding the test, so the source step can pump.
	session._event.clear()
	session._resume.clear()
	player._playing = true
	player._current_product = "main"
	player._title.hide()
	player._story.show()
	var anchor := {"source":"OT", "scene":"s01_02c.sob", "step":"line-341"}
	checks["accepted_source_seed"] = session._seek(anchor, {}, "", false, true)
	player._present(session._pump())
	for n: int in range(240):
		if player._state.get("kind") != "line":
			break
		player._reveal_line()
		player._advance()
		await process_frame
	var state: Dictionary = player.current_state()
	checks["actual_source_choice"] = state.get("kind") == "choice" and state.get("step") == MENU
	if not checks["actual_source_choice"]:
		_finish(checks, {"state": state})
		return

	var before: Dictionary = nav.project_view("common")
	var chosen_slot := _slot(nav, before, "common", CHOSEN)
	var excluded_slot := _slot(nav, before, "common", EXCLUDED)
	var parent_slot := _slot(nav, before, "common", PARENT)
	checks["frontier_both_rows"] = (
		before["frontier_slot_ids"].has(chosen_slot.get("slot_id"))
		and before["frontier_slot_ids"].has(excluded_slot.get("slot_id"))
		and before["frontier_links"].has({"from_slot": parent_slot.get("slot_id"), "to_slot": chosen_slot.get("slot_id")})
		and before["frontier_links"].has({"from_slot": parent_slot.get("slot_id"), "to_slot": excluded_slot.get("slot_id")}))
	checks["locks_redacted"] = _private_lock(chosen_slot) and _private_lock(excluded_slot)
	nav.open_flow("common")
	var canvas: Control = nav._flow_screen.get_node("Graph")
	checks["frontier_draws_both_rows"] = canvas.slot_rect(chosen_slot.get("slot_id", "")).has_area() \
		and canvas.slot_rect(excluded_slot.get("slot_id", "")).has_area()
	checks["locked_descendants_not_drawn"] = before["placements"].any(func(slot: Dictionary) -> bool:
		return (slot["locked"] and not before["frontier_slot_ids"].has(slot["slot_id"])
			and not canvas.slot_rect(slot["slot_id"]).has_area()))
	nav.close()
	checks["no_early_marks"] = nav._choice_proof.export_marks().is_empty()
	player._choose("invalid-preview-choice")
	checks["invalid_selection_no_marks"] = nav._choice_proof.export_marks().is_empty() and player._state.get("kind") == "choice"
	await process_frame
	var option := player.get_node("Story/Choice/Scroll/Rows/Option1") as Button
	checks["source_button_enabled"] = option != null and option.is_visible_in_tree() and not option.disabled and option.get_meta("option_id") == "row-0"
	if not checks["source_button_enabled"]:
		_finish(checks, {"state": player.current_state()})
		return
	await _click(option)
	var until := Time.get_ticks_msec() + 25000
	while Time.get_ticks_msec() < until:
		if player._state.get("kind") == "blocked" or (
			player._state.get("kind") == "line" and player._state.get("scene") == "s01_02d1.sob"):
			break
		await process_frame
	var states: Dictionary = nav._choice_proof._node_states()
	checks["actual_landing_record"] = session._reference.get("scene") == "s01_02d1.sob"
	checks["chosen_distinct"] = states.get(CHOSEN) == "chosen" and states.get(EXCLUDED) == "not_chosen"
	if player._state.get("kind") == "line":
		player._reveal_line()
	var after: Dictionary = nav.project_view("common")
	chosen_slot = _slot(nav, after, "common", CHOSEN)
	excluded_slot = _slot(nav, after, "common", EXCLUDED)
	checks["chosen_title_reads_and_excluded_stays_redacted"] = not chosen_slot.get("locked", true) \
		and not str(chosen_slot.get("title", "")).is_empty() and _private_lock(excluded_slot)
	nav.open_flow("common")
	var chosen_card: Dictionary = canvas._slots.get(chosen_slot.get("slot_id", ""), {})
	var excluded_card: Dictionary = canvas._slots.get(excluded_slot.get("slot_id", ""), {})
	checks["actual_choice_card_marks"] = chosen_card.get("choice_state") == "chosen" and chosen_card.has("mark_pos") \
		and excluded_card.get("choice_state") == "not_chosen" and excluded_card.has("mark_pos")
	nav.close()
	checks["native_profile_saved"] = player._flush_profile()
	var profile := Storage.read_profile(player.PROFILE_KEY)
	var history: Dictionary = profile.get("payload", {}).get("history", {})
	checks["archive_retains_marks"] = history.get(Proof.SAVE_KEY, {}) == nav._choice_proof.export_marks()
	history.erase(Proof.SAVE_KEY)
	var old_plan: Dictionary = nav.prepare_history(history)
	checks["legacy_skips_marks_without_rejecting_history"] = not old_plan.is_empty() and old_plan.get(Proof.SAVE_KEY, {}) == {}
	_finish(checks, {"state_reference": session._reference, "states": states,
		"player_kind": player._state.get("kind"), "blocked_reason": player._state.get("reason", ""),
		"seed": anchor, "menu": MENU, "mouse_option": "row-0"})


func _check_legacy_slot(player, nav, checks: Dictionary) -> void:
	var key := Storage.slot_key(1)
	var payload := Storage.read(key)
	var history: Dictionary = payload.get("history", {})
	checks["old_archive_present"] = payload.get("schema") == player.SAVE_SCHEMA and not history.has(Proof.SAVE_KEY)
	var old_reference: Dictionary = payload.get("bookmark", {}).get("runtime", {}).get("reference", {})
	checks["old_bookmark_is_ota_line11"] = old_reference.get("source") == "OTA" \
		and old_reference.get("scene") == "11_1a" and old_reference.get("step") == "line-11"
	if checks["old_archive_present"] and checks["old_bookmark_is_ota_line11"]:
		player._load_slot(key)
	var until := Time.get_ticks_msec() + 22000
	while player._playing and player._state.get("kind") not in ["blocked", "line"] and Time.get_ticks_msec() < until:
		await process_frame
	var state: Dictionary = player.current_state()
	checks["legacy_slot_restored_in_player"] = state.get("kind") == "line" and state.get("source") == "OTA" \
		and state.get("scene") == "11_1a" and state.get("step") == "line-11"
	checks["legacy_history_without_inferred_marks"] = nav.history_size() > 0 \
		and nav._choice_proof.export_marks().is_empty() and nav._choice_proof._node_states().is_empty()
	_finish(checks, {"history_size": nav.history_size(), "stored_history_schema": history.get("schema", ""),
		"actual": state.get("reference", {}), "status": player._slot_note.text})


func _click(button: Button) -> void:
	var center := button.get_global_rect().get_center()
	for down: bool in [true, false]:
		var event := InputEventMouseButton.new()
		event.position = center
		event.global_position = center
		event.button_index = MOUSE_BUTTON_LEFT
		event.button_mask = MOUSE_BUTTON_MASK_LEFT if down else 0
		event.pressed = down
		root.push_input(event, true)
		await process_frame


func _slot(nav, view: Dictionary, page: String, node: String) -> Dictionary:
	var cells: Dictionary = nav._choice_proof._cells[page]
	for slot: Dictionary in view.get("placements", []):
		var cell := Vector2i(slot["column"], slot["row"])
		if cells.get(cell) == node:
			return slot
	return {}


func _private_lock(slot: Dictionary) -> bool:
	return slot.get("locked") == true and not slot.has("node_id") and not slot.has("title") and not slot.has("entry_id")


func _finish(checks: Dictionary, evidence: Dictionary) -> void:
	print(JSON.stringify({"checks": checks, "evidence": evidence}))
	quit(2 if checks.values().has(false) else 0)
