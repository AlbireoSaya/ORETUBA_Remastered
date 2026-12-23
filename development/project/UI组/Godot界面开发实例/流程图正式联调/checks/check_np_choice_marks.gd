extends "check_formal_choices.gd"

const NP := "NP:np-v101-bgi1539:data01100.arc:"
const NP_CONTROLLER := NP + "start_oretuba@start_oretuba/CODE/"
const B0 := NP + "a05_b0"
const C0 := NP + "a05_c0"


func _run() -> void:
	if not OS.get_user_data_dir().replace("\\", "/").contains("/profiles/qa-formal-choices-np-"):
		_finish({"isolated_np_profile": false}, {})
		return
	var player = Player.instantiate()
	root.add_child(player)
	await player.ready_to_play
	var nav = player._navigation
	var proof = nav._choice_proof
	var checks := {"player_uses_nine_pages": player._available and nav.page_catalog().size() == 9}
	if OS.get_cmdline_user_args().has("--readback"):
		var cold: Dictionary = nav.project_view("asuka")
		checks["both_choices_survive_cold_readback"] = _slot(nav, cold, "asuka", B0).get("choice_state") == "chosen" \
			and _slot(nav, cold, "asuka", C0).get("choice_state") == "chosen"
		checks["cold_readback_only_recorded_groups"] = _recorded_two_groups(proof.export_marks())
		_finish(checks, {"marks": proof.export_marks()})
		return

	var first := await _load_native_menu(player, 1, "4000")
	checks["first_real_menu_restored"] = first.get("kind") == "choice"
	checks["no_inferred_marks_before_selection"] = proof.export_marks().is_empty()
	if not checks["first_real_menu_restored"]:
		_finish(checks, {"state": player.current_state(), "load_note": player._slot_note.text})
		return
	var before: Dictionary = nav.project_view("asuka")
	var parent := _slot(nav, before, "asuka", NP + "a05_a0")
	var first_b0 := _slot(nav, before, "asuka", B0)
	var first_c0 := _slot(nav, before, "asuka", C0)
	checks["parallel_unmarked_frontier"] = _shown(before, first_b0) and _shown(before, first_c0) \
		and not first_b0.has("choice_state") and not first_c0.has("choice_state")
	checks["picked_first_button"] = await _pick_and_land(player, "row-0", "a05_b0")
	var after: Dictionary = nav.project_view("asuka")
	var picked := _slot(nav, after, "asuka", B0)
	var rejected := _slot(nav, after, "asuka", C0)
	checks["shared_target_gets_unselected_mark"] = _shown(after, rejected) and rejected.get("choice_state") == "not_chosen"
	checks["exclusion_preserves_legacy_read_state"] = rejected.get("locked") == first_c0.get("locked") \
		and rejected.get("title") == first_c0.get("title")
	nav.open_flow("asuka")
	var graph: Control = nav._flow_screen.get_node("Graph")
	var rejected_card: Dictionary = graph._slots.get(rejected.get("slot_id", ""), {})
	checks["shared_red_cross_reaches_canvas"] = rejected_card.get("choice_state") == "not_chosen" \
		and rejected_card.has("mark_pos") and graph._muted_artwork.material is ShaderMaterial
	nav.close()
	checks["selected_target_gets_chapter_title"] = picked.get("choice_state") == "chosen" \
		and picked.get("locked") == false and not str(picked.get("title", "")).is_empty()
	var first_marks: Dictionary = proof.export_marks()
	checks["records_only_the_offered_group"] = first_marks.size() == 1 \
		and first_marks.get(NP_CONTROLLER + "4000", {}).get("excluded") == ["row-1", "row-2", "row-3"]
	var second := await _load_native_menu(player, 2, "5516")
	checks["second_real_menu_restored"] = second.get("kind") == "choice"
	if not checks["second_real_menu_restored"]:
		_finish(checks, {"first_marks": first_marks, "state": player.current_state(), "load_note": player._slot_note.text})
		return
	checks["picked_second_button"] = await _pick_and_land(player, "row-1", "a05_c0")
	after = nav.project_view("asuka")
	picked = _slot(nav, after, "asuka", B0)
	var newly_picked := _slot(nav, after, "asuka", C0)
	checks["shared_target_selected_supersedes_exclusion"] = newly_picked.get("choice_state") == "chosen" \
		and newly_picked.get("locked") == false and not str(newly_picked.get("title", "")).is_empty()
	checks["earlier_selection_outweighs_later_exclusion"] = picked.get("choice_state") == "chosen"
	var final_marks: Dictionary = proof.export_marks()
	checks["no_record_from_unvisited_menu"] = _recorded_two_groups(final_marks)
	checks["profile_saved"] = player._flush_profile()
	_finish(checks, {"first_menu": first.get("step"), "second_menu": second.get("step"),
		"initial_fork": [parent, first_b0, first_c0], "first_frontier": before.get("frontier_slot_ids", []),
		"first_projection": [rejected], "first_picked": first_marks.get(NP_CONTROLLER + "4000", {}).get("chosen"),
		"first_marks": first_marks, "final_marks": final_marks, "states": proof._node_states(),
		"after_c0_title": newly_picked.get("title", "")})


func _load_native_menu(player, slot: int, offset: String) -> Dictionary:
	player._load_slot(Storage.slot_key(slot))
	var deadline := Time.get_ticks_msec() + 20000
	while Time.get_ticks_msec() < deadline:
		var state: Dictionary = player.current_state()
		if state.get("kind") == "choice" and state.get("source") == "NP" \
				and state.get("step") == "start_oretuba/CODE/" + offset and state.has("np_r10_sha256"):
			return state
		await process_frame
	return {}


func _pick_and_land(player, row: String, scene: String) -> bool:
	await process_frame
	await process_frame
	for child: Node in player.get_node("Story/Choice/Scroll/Rows").get_children():
		if not child is Button or not child.is_visible_in_tree() or child.disabled or child.get_meta("option_id", "") != row:
			continue
		var motion := InputEventMouseMotion.new()
		motion.position = child.get_global_transform_with_canvas() * (child.size * 0.5)
		motion.global_position = motion.position
		root.push_input(motion, true)
		await process_frame
		await _click(child)
		var deadline := Time.get_ticks_msec() + 30000
		while Time.get_ticks_msec() < deadline:
			var state: Dictionary = player.current_state()
			if state.get("kind") == "line" and NP + scene == "NP:" + str(state.get("scene", "")):
				player._reveal_line()
				return true
			if state.get("kind") in ["blocked", "end"]:
				return false
			await process_frame
		return false
	return false


func _recorded_two_groups(marks: Dictionary) -> bool:
	return marks.size() == 2 and marks.get(NP_CONTROLLER + "4000", {}).get("chosen") == ["row-0"] \
		and marks.get(NP_CONTROLLER + "5516", {}) == {"chosen": ["row-1"], "excluded": ["row-0"]}


func _shown(projected: Dictionary, slot: Dictionary) -> bool:
	return not slot.is_empty() and (not slot.get("locked") or projected.frontier_slot_ids.has(slot.get("slot_id")))
