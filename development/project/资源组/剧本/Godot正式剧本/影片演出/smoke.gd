extends SceneTree

const Execution = preload("res://film_execution.gd")
const Port = preload("res://film_video_port.gd")
const TREE := "33e1cf6fdb00ec4828614aa635315916ecc76a43721e04d3a7936a723786f355"

var results := {}
var failed := false


func _initialize() -> void:
	call_deferred("run")


func run() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() not in [2, 3]:
		quit(2)
		return
	var host := Execution.new()
	expect(not host.open_contract(args[0], "wrong-tree"), "reject_wrong_tree")
	expect(host.open_contract(args[0], TREE), "load_pinned_tree")
	var frame := {"epoch": "run", "visit_id": "v1", "frame_id": "caller"}
	var wrong := {"epoch": "run", "visit_id": "previous", "frame_id": "caller"}
	var ot1 := point("OT", "s00_00.sob", "SOB_CODE", 756)
	var ot2 := point("OT", "s04_06j2.sob", "SOB_CODE", 2724)
	var ot2_media := {"source": "OT", "asset_key": "OT:DATA.LPK/op2.mpg", "resource_path": "res://test.ogv", "runtime_verified": true}
	var state := {"G905": 0, "H5(4)": 1, "H9(6,4)": 1, "G0[0]": 0, "G0[1]": 0, "parent_prefix_completed": true}
	expect(host.begin("ot.op1", ot1, frame, state, {}).is_empty(), "missing_animated_parent_holds")
	state["animated_op_child_returned"] = true
	state["H5(4)"] = 2
	var gated := host.begin("ot.op1", ot1, frame, state, {})
	expect(gated.get("reason") == "setting_off" and gated.get("resume", {}).get("site") == 784
		and gated.get("writes", []).size() == 1, "ot1_bitwise_gate_and_source_resume")
	state["H5(4)"] = 1
	var bypass_frame := {"epoch": "run", "visit_id": "ot-already-advanced", "frame_id": "caller"}
	var bypass_state := {"G905": 1}
	var history := host.begin("ot.op1", ot1, bypass_frame, bypass_state, {})
	expect(history.get("resume", {}).get("site") == 784 and history.get("writes") == [], "ot1_nonfresh_bypasses_animation_and_film")
	expect(host.begin("ot.op2", ot2, frame, state, {}).is_empty(), "missing_media_does_not_finish")
	expect(host.begin("ot.op2", ot1, frame, state, ot2_media).is_empty(), "reject_mismatched_source_cursor")
	var plan := host.begin("ot.op2", ot2, frame, state, ot2_media)
	var token: String = plan.get("token", "")
	expect(not token.is_empty() and host.finish(token, frame, {"reason": "ended", "released": true}).is_empty(), "reject_end_before_start")
	expect(host.started(token, wrong, true).is_empty(), "reject_other_visit_start")
	expect(not host.started(token, frame, true).is_empty(), "same_owner_start")
	expect(not host.request_skip(token, frame, "left_edge", true), "first_view_blocks_click")
	expect(host.request_skip(token, frame, "esc_edge", true), "first_view_allows_fresh_esc")
	var end := host.finish(token, frame, {"reason": "skipped", "released": true})
	expect(end.get("resume", {}).get("site") == 2752 and end.get("after_resume", {}).get("scene") == "s04_07a.sob", "ot2_skip_restores_same_scene_then_original_next")
	expect(host.begin("ot.op2", ot2, frame, state, ot2_media).is_empty(), "no_duplicate_in_visit")
	var ota := point("OTA", "50_1", "TOB_FILE", 31482)
	var bypass := host.begin("ota.op", ota, frame, {"parent_prefix_completed": true, "G267": 1}, {})
	expect(bypass.get("resume", {}).get("site") == 31468 and bypass.get("writes", []) == [], "ota_mode_skips_child_and_has_no_v25_write")
	var otv := point("OTV", "M09_01", "PSV_BYTE", 147019)
	var fence := point("OTV", "M09_01", "PSV_BYTE", 147530)
	var ed := {"source": "OTV", "asset_key": "loose::media/data/ED_misaki.usm", "resource_path": "res://test.ogv", "runtime_verified": true}
	var ed_state := {"native_movie_start_task_reached": true, "scene_jump_bypassed": false, "MovieViewed[7]": 2}
	var ed_plan := host.begin("otv.misaki.ed", otv, frame, ed_state, ed)
	var ed_token: String = ed_plan.get("token", "")
	var initial := host.started(ed_token, frame, true)
	expect(initial.get("writes", []).size() == 1, "psv_sets_viewed_at_start")
	expect(not host.request_skip(ed_token, frame, "start_edge", true), "psv_old_value_two_is_not_seen")
	expect(host.finish(ed_token, frame, {"reason": "ended", "released": true}).is_empty(), "psv_cannot_finish_before_original_wait_fence")
	end = host.finish(ed_token, frame, {"reason": "ended", "released": true, "fence": fence})
	expect(end.get("resume", {}).get("site") == "Task6400" and end.get("after_resume", {}).get("scene") == "M09_02", "psv_same_scene_restore_before_next_scene")
	expect(host.find_at(point("OTV", "P01_01D", "PSV_TASK", "Task2190")).is_empty(), "op3_short_story_out_of_scope")
	var credit := point("OT", "s01_15b.sob", "SOB_CODE", 8484)
	var credit_state := {"G905": 0, "G7[0]": 0, "parent_prefix_completed": true}
	expect(host.begin("ot.credits.sr_00", credit, frame, credit_state, ed, "same_character_subtitled_ed").is_empty(), "reject_unapproved_replacement")
	var reel := host.begin("ot.credits.sr_00", credit, frame, credit_state, {})
	var reel_token: String = reel.get("token", "")
	expect(reel.get("mode") == "native_credits", "pc_defaults_to_native_credit_reel")
	expect(host.finish(reel_token, frame, {"reason": "ended", "released": true}).is_empty(), "pc_reel_not_media_end")
	expect(host.finish(reel_token, frame, {"reason": "native_returned", "native_boundary": ot1}).is_empty(), "reject_wrong_native_credits_boundary")
	end = host.finish(reel_token, frame, {"reason": "native_returned", "native_boundary": point("OT", "sr_00.sob", "SOB_CODE", 7720)})
	expect(end.get("resume", {}).get("site") == 8512 and end.get("writes") == [], "native_child_keeps_seen_mark_separate_from_parent")
	var adapter_frame := {"epoch": "run", "visit_id": "credit-adapter", "frame_id": "caller"}
	credit_state["explicit_product_selection"] = true
	expect(host.begin("ot.credits.sr_00", credit, adapter_frame, credit_state, ed, "same_character_subtitled_ed").is_empty(), "reject_cross_character_ending")
	var asuka_ed := {"source": "OTV", "asset_key": "loose::media/data/ED_asuka.usm", "resource_path": "res://asuka-test.ogv", "runtime_verified": true}
	var adapted := host.begin("ot.credits.sr_00", credit, adapter_frame, credit_state, asuka_ed, "same_character_subtitled_ed")
	var adapted_token: String = adapted.get("token", "")
	expect(adapted.get("mode") == "adapted_credits" and adapted.get("stop_native_credits_audio") == true, "approved_adapter_avoids_double_audio")
	host.started(adapted_token, adapter_frame, true)
	expect(host.finish(adapted_token, adapter_frame, {"reason": "ended", "released": true}).is_empty(), "adapted_credits_require_parent_boundary")
	end = host.finish(adapted_token, adapter_frame, {"reason": "ended", "released": true, "original_parent_boundary_ack": true})
	expect(end.get("resume", {}).get("site") == 8512 and end.get("writes") == [], "adapted_credits_resume_same_parent_with_native_bookkeeping")
	var np := point("NP", "np-v101-bgi1539:data01100.arc:makerlogo", "BCS_CODE", 1252)
	var np_branch := host.begin("np.op", np, frame, {"original_np_startup_owner": true, "flag1910": 1}, {})
	expect(np_branch.get("disposition") == "original_branch" and not np_branch.has("resume"), "np_repeat_uses_existing_source_branch")
	var mp4 := {"source": "OT", "asset_key": "OT:DATA.LPK/op2.mpg", "resource_path": "res://test-final.mp4",
		"backend": "mp4_plugin", "sha256": "a".repeat(64), "source_movie_sha256": "a".repeat(64), "runtime_verified": false}
	var catalog := {"schema": "vn-final-oped-resources/1", "movies": [mp4]}
	var resolved := host.media_receipt(catalog, host.contract_for("ot.op2")["media"])
	expect(resolved.get("backend") == "mp4_plugin", "final_mp4_can_attempt_real_plugin_load")
	var plugin_frame := {"epoch": "run", "visit_id": "unavailable-plugin", "frame_id": "caller"}
	var attempted := host.begin("ot.op2", ot2, plugin_frame, state, resolved)
	var port := Port.new()
	root.add_child(port)
	expect(not port.attach_film(host, attempted, plugin_frame), "mp4_without_plugin_does_not_report_start")
	expect(host.finish(attempted.get("token", ""), plugin_frame, {"reason": "ended", "released": true}).is_empty(), "unstarted_mp4_cannot_finish")
	port.abandon()
	var retry := host.begin("ot.op2", ot2, plugin_frame, state, resolved)
	expect(not retry.is_empty() and retry.get("token") != attempted.get("token"), "unstarted_mp4_can_retry_same_visit")
	host.abandon(retry.get("token", ""), plugin_frame)
	port.queue_free()
	if args.size() == 3:
		await observe_real_video(host, ot2, state, args[2])
	var report := FileAccess.open(args[1], FileAccess.WRITE)
	report.store_string(JSON.stringify({"engine": Engine.get_version_info(), "checks": results, "passed": not failed}, "\t") + "\n")
	report.close()
	quit(1 if failed else 0)


func observe_real_video(host: RefCounted, cursor: Dictionary, state: Dictionary, path: String) -> void:
	var frame := {"epoch": "real-load", "visit_id": "test", "frame_id": "test"}
	var file := path if path.begins_with("res://") else "res://" + path
	var receipt := {"source": "OT", "asset_key": "OT:DATA.LPK/op2.mpg", "resource_path": file, "runtime_verified": true}
	var plan: Dictionary = host.begin("ot.op2", cursor, frame, state, receipt)
	var port := Port.new()
	root.add_child(port)
	var observed: Array = []
	port.start_acknowledged.connect(func(_token, _writes): observed.append("started"))
	port.resume_ready.connect(func(_token, next): observed.append(next))
	var started: bool = port.attach_film(host, plan, frame)
	await create_timer(0.65).timeout
	var texture := port.get_video_texture()
	expect(started and observed.has("started") and texture != null and texture.get_width() > 0, "godot_real_film_has_texture_and_clock")
	expect(port.try_skip("esc_edge", true), "godot_real_port_releases_on_fresh_esc")
	expect(observed.size() == 2 and observed[1].get("resume", {}).get("site") == 2752, "godot_real_port_returns_to_original_cursor")
	port.abandon()
	port.queue_free()


func point(source: String, scene: String, coordinate: String, site: Variant) -> Dictionary:
	return {"source": source, "scene": scene, "coordinate": coordinate, "site": site}


func expect(passed: bool, label: String) -> void:
	results[label] = passed
	if not passed:
		push_error(label)
		failed = true
