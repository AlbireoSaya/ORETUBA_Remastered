extends RefCounted
## Owns the original section wrapper until its child and stage return to MAIN.
const Main := preload("res://formal/prelude_interlude_main.gd")
const StaffChoice := preload("res://formal/prelude_staff_visual_choice.gd")
const RESET_SHA := "65d5bad5b252f71778f8d0adb3aa5d118dcb2556c7d4ee1642344b34cdffd1db"
const MOVIE_HELPER := "res://formal/prelude_main_movieplay.gd"

var _active_section: Dictionary = {}
var _generation := -1
var _movie_run := Callable()
var _body := preload("res://formal/prelude_interlude_body.gd").new()


func configure(movie_run: Variant) -> void:
	_movie_run = movie_run if movie_run is Callable else Callable()
	_active_section.clear()
	_generation = -1
	_body.reset()


func current_scene(host) -> bool:
	return not _active_section.is_empty() and host._frames.size() == 3 \
		and host._active and host._generation == _generation and host._frames.back().id == _active_section.child \
		and host._frames.back().visit_id == host._visit and host._frames[1].id == _active_section.wrapper


func owns(host, context: Dictionary) -> bool:
	return current_scene(host) and context.get("source") == Main.SOURCE \
		and context.get("scene") == _active_section.plan.scene and context.get("epoch") == host._epoch \
		and context.get("visit_id") == host._visit and context.get("source_sha256") == _active_section.source.marker.source_sha256


func _parent(host, root: Dictionary, generation: int, resume: int) -> Dictionary:
	if not host._active or host._generation != generation or host._frames.is_empty() \
			or host._frames[0] != root or root.kind != "source_root" or root.scene != Main.MAIN \
			or root.epoch != host._epoch or root.visit_id != host._visit:
		return {}
	return {"source": Main.SOURCE, "scene": Main.MAIN, "epoch": host._epoch, "visit_id": host._visit,
		"frame_id": root.id, "generation": generation, "actual_main_resume_pc": resume,
		"main_source_sha256": Main.Gate.MAIN_SHA}


func _plan(host, root: Dictionary, generation: int, main: PackedByteArray, resume: int, movie := {}) -> Dictionary:
	var selected := Main.select(host._flags, _parent(host, root, generation, resume), main, movie)
	if selected.is_empty():
		host._hold(Main.MAIN, resume, "前奏诗章尾没有通过原 MAIN 坐标和当前父帧校验。")
	else:
		host._record("original_main_continuation", Main.MAIN, resume, {"source_path": selected.path,
			"next": selected.status, "next_scene": selected.get("scene", selected.get("title_scene", "")),
			"frame_id": root.id})
	return selected


func after_chapter(host, root: Dictionary, generation: int, main: PackedByteArray, completion: Dictionary) -> void:
	if not host._same_main_frame(root, generation):
		return
	var returned: Dictionary = completion.get("returned", {})
	if returned.get("caller_frame_id") != root.id or returned.get("main_resume_pc") != 2500 \
			or returned.get("epoch") != host._epoch or returned.get("visit_id") != host._visit:
		host._hold(Main.MAIN, 2500, "前奏诗章尾缺同一 MAIN 父栈的已消费返回。")
		return
	var selected := _plan(host, root, generation, main, 2500)
	if selected.is_empty():
		return
	var cleanup: bool = 2568 in selected.path
	var release_pc := 2568 if cleanup else 580
	host._emit_service(Main.MAIN, release_pc, "chapter_cleanup" if cleanup else "original_reset_release")
	var released: Dictionary = await host._finish.retire_from_wrapper(host._same_main_frame.bind(root, generation))
	if not host._same_main_frame(root, generation):
		return
	if released.get("ok") != true:
		host._hold(Main.MAIN, release_pc, "前奏诗章尾所有权未释放。")
		return
	host._stage = null
	host._audio.clear()
	host._chapter_bookmarks.clear()
	if cleanup:
		_reset_wrapper_locals(host)
	host._record("source_service_complete", Main.MAIN, release_pc, {"godot_owners": released,
		"library_pc": 132360 if cleanup else -1, "original_chapter_cleanup": cleanup})
	if not host._commit_prelude_terminal(completion.marker, completion.returned):
		host._hold(Main.MAIN, 2500, "前奏诗章尾没有通过完成标志与原返回的配对。")
		return
	await _execute(host, root, generation, main, selected, false)


func _execute(host, root: Dictionary, generation: int, main: PackedByteArray,
		selected: Dictionary, seen_section: bool) -> void:
	if not host._same_main_frame(root, generation) or selected.is_empty():
		return
	var chosen := selected
	if chosen.status == "original_movie_service_required":
		var movie := await _movie(host, root, generation, main, chosen)
		if movie.is_empty():
			return
		chosen = _plan(host, root, generation, main, Main.MOVIE_RESUME, movie)
		if chosen.is_empty():
			return
	match str(chosen.status):
		"call_original_interlude", "call_original_staff":
			await _enter(host, root, generation, main, chosen)
		"original_title_reentry":
			if host._product_chapters and not seen_section and not root.get("interlude_native_title_cycle", false):
				host._show_chapter_picker(generation)
			else:
				await _reset_to_title(host, root, generation, chosen)


func _reset_to_title(host, root: Dictionary, generation: int, plan: Dictionary) -> void:
	var source: String = host._source_root.path_join(host.SOBS).path_join("gamereset.sob")
	if FileAccess.get_sha256(source) != RESET_SHA or not host._setup_finish_views():
		host._hold(Main.MAIN, 628, "前奏诗原标题回口的 GameReset 和标题资源未通过。")
		return
	host._product_row = -1
	host._audio.clear()
	host._flags["177"] = 0
	host._record("original_main_title_loop", Main.MAIN, int(plan.loop_entry_pc),
		{"source_path": plan.path, "reset_reason": plan.reset_reason_word, "title_scene": plan.title_scene,
			"title_call_pc": plan.title_call_pc, "service_projection": "normal_game_reset_and_original_title",
			"native_suspended_resume": false, "logo_replayed": false})
	var reset: Dictionary = host._frame("H0", "gamereset.sob", 628, 644, 4)
	host._frames.append(reset)
	host._record("call", Main.MAIN, 628, {"child": reset.scene, "caller_frame_id": root.id,
		"frame_id": reset.id, "resume_pc": reset.resume_pc})
	host._emit_service(reset.scene, 36, "original_game_reset")
	await host.get_tree().process_frame
	if not host._same_main_frame(reset, generation):
		return
	host._frames.pop_back()
	host._record("return", reset.scene, 1536, {"resume_pc": reset.resume_pc, "retired_frame_id": reset.id,
		"caller_frame_id": root.id, "basis": "godot_release_owned_stage_audio_and_input"})
	host._record("source_stack_cleanup", Main.MAIN, 644, {"argument_bytes": 4, "caller_frame_id": root.id})
	host._record("jump", Main.MAIN, 952, {"target_pc": 1132})
	if not host._prepare_audio():
		host._hold(Main.MAIN, 1132, "前奏诗原标题回口的声音未通过。")
		return
	await host._open_original_title(generation)


func _movie(host, root: Dictionary, generation: int, main: PackedByteArray, plan: Dictionary) -> Dictionary:
	if not _movie_run.is_valid() or not ResourceLoader.exists(MOVIE_HELPER):
		host._hold(Main.MAIN, Main.MOVIE_CALL, "前奏诗原影片等待缺正式播放器。")
		return {}
	var movie_script := load(MOVIE_HELPER) as Script
	var service = movie_script.new()
	var child_bytes := FileAccess.get_file_as_bytes(host._finish_root.path_join("source").path_join(Main.MOVIE_NAME))
	var child: Dictionary = host._frame("H0", Main.MOVIE_NAME, Main.MOVIE_CALL, Main.MOVIE_RESUME, 4)
	var parent := _movie_parent(host, root, generation, {})
	var ticket: Dictionary = service.ready(plan, parent, main, child_bytes, host._catalog)
	if ticket.get("ok") != true:
		host._hold(Main.MAIN, Main.MOVIE_CALL, "前奏诗影片源合同未通过 " + str(ticket.get("reason", "")))
		return {}
	host._frames.append(child)
	host._record("call", Main.MAIN, Main.MOVIE_CALL, {"child": Main.MOVIE_NAME, "frame_id": child.id,
		"caller_frame_id": root.id, "resume_pc": Main.MOVIE_RESUME})
	host._emit_service(Main.MOVIE_NAME, 1208, "original_movie_child")
	var result: Dictionary = await service.dispatch(ticket, _movie_run,
		_movie_parent.bind(host, root, generation, child))
	parent = _movie_parent(host, root, generation, child)
	if parent.is_empty():
		return {}
	if not Main.movie_return_matches(result, parent) or result.get("operation_id") != ticket.operation_id:
		host._hold(Main.MOVIE_NAME, 1208, "前奏诗影片缺同帧解码释放及原返回 " + str(result.get("reason", "")))
		return {}
	host._flags["0"] = 1
	host._record("source_global_write", Main.MOVIE_NAME, 2748, {"flag": 0, "value": 1})
	host._frames.pop_back()
	host._record("return", Main.MOVIE_NAME, 2768, {"resume_pc": Main.MOVIE_RESUME,
		"disposed": result.source_disposition, "decoder_released": true,
		"video_sha256": result.video_sha256, "decoder_observation": result.decoder_observation,
		"caller_frame_id": root.id, "retired_frame_id": child.id})
	host._record("source_stack_cleanup", Main.MAIN, Main.MOVIE_RESUME,
		{"argument_bytes": 4, "next_pc": 2904, "caller_frame_id": root.id})
	return result


func _movie_parent(host, root: Dictionary, generation: int, child: Dictionary) -> Dictionary:
	var parent := _parent(host, root, generation, 2500)
	if parent.is_empty() or (not child.is_empty() and not host._same_main_frame(child, generation)):
		return {}
	parent["pc"] = Main.MOVIE_CALL
	parent["old_G0"] = host._flags["0"]
	return parent


func _enter(host, root: Dictionary, generation: int, main: PackedByteArray, plan: Dictionary) -> void:
	var source := Main.interlude_source(plan, host._chapter_routes, main)
	var registered: Dictionary = host._shell.register(plan.scene) if not source.is_empty() else {}
	if (source.is_empty() or registered.get("ok") != true
			or registered.get("source_sha256") != source.marker.source_sha256):
		host._hold(Main.MAIN, int(plan.call_pc), "前奏诗幕间的原场、场尾和父包装未通过同版校验。")
		return
	var source_bytes: PackedByteArray = host._chapter_routes.source_bytes(plan.scene, source.marker.source_sha256)
	if not _body.bind(plan.scene, source_bytes, host._shell.document):
		host._hold(plan.scene, 0, "前奏诗幕间程序的原场字节无效。")
		return
	host._next_visit()
	host._input_return.clear()
	host._wait_result.clear()
	host._held_context.clear()
	host._product_row = -1
	_generation = generation
	var wrapper: Dictionary = host._frame("local", Main.MAIN, int(plan.call_pc), int(plan.outer_cleanup_pc), 4)
	host._frames.append(wrapper)
	host._record("call", Main.MAIN, int(plan.call_pc), {"local_target": Main.WRAPPER_ENTRY, "argument": str(plan.scene).get_basename().to_upper(),
		"resume_pc": wrapper.resume_pc, "after_caller_cleanup_pc": plan.resume_pc, "frame_id": wrapper.id})
	var adv: Dictionary = host._frame("H0", "advinit.sob", 44, 60, 4)
	host._frames.append(adv)
	host._record("call", Main.MAIN, 44, {"child": adv.scene, "resume_pc": adv.resume_pc, "frame_id": adv.id})
	if not await host._adv_init(host._canvas, host._message, generation) or not host._same_main_frame(adv, generation):
		return
	host._frames.pop_back()
	host._record("return", "advinit.sob", 5148, {"parent": Main.MAIN, "resume_pc": adv.resume_pc,
		"retired_frame_id": adv.id, "completion": "Godot_stage_text_and_voice_channels_bound"})
	host._record("source_stack_cleanup", Main.MAIN, 60, {"argument_bytes": 4, "caller_frame_id": wrapper.id})
	var child: Dictionary = host._frame("H0", plan.scene, Main.WRAPPER_CHILD, Main.CHILD_RESUME, 4)
	host._frames.append(child)
	_active_section = {"plan": plan, "source": source, "child": child.id, "wrapper": wrapper.id,
		"main": main, "terminal": {}}
	host._record("call", Main.MAIN, Main.WRAPPER_CHILD, {"child": child.scene, "entry_pc": 0,
		"resume_pc": child.resume_pc, "frame_id": child.id, "caller_frame_id": wrapper.id})
	if plan.scene != "staff.sob":
		host._record("jump", child.scene, 0, {"target_pc": 8})
	host._cursor = {"source": Main.SOURCE, "scene": plan.scene, "step": registered.entry}
	await host._pump(generation)

func prepare_stage(host, step: Dictionary, context: Dictionary) -> void:
	if not owns(host, context) or not host._shell._live(step, context, "reached"):
		return
	var row: Dictionary = host._shell.stage_bindings.get(step.id, {})
	if row.get("scene") != context.scene or row.get("pc") != context.pc or row.get("raw_sha256") != context.raw_sha256:
		return
	if row.get("method") in ["actor_motion", "actor_motion_direct"] and row.get("args", {}).get("motion") is String:
		context["allow_approximate_motion"] = true
	if context.scene != StaffChoice.STAFF or context.pc != StaffChoice.PC:
		return
	var library := FileAccess.get_file_as_bytes(host._source_root.path_join(host.SOBS).path_join("func_lib.sob"))
	var chosen := StaffChoice.project(context, row, library, _active_section.child)
	if not chosen.is_empty():
		context["prelude_staff_visual_choice"] = chosen
		host._record("staff_visual_selector", StaffChoice.STAFF, StaffChoice.PC, chosen)


func write(host, step: Dictionary, context: Dictionary) -> bool:
	var event: Dictionary = step.get("args", {}).get("source_event", {})
	var site: Dictionary = event.get("source_site", {})
	if not owns(host, context) or not host._shell._live(step, context, "reached") \
			or not _body.source_write(event, context, _active_section.plan, _active_section.terminal.is_empty()):
		host._hold(context.scene, context.pc, "前奏诗幕间原变量写入未取得当前原场与操作数。")
		return false
	var flag := int(event.flag)
	var value := int(event.raw_value_u32)
	host._flags[str(flag)] = value
	host._record("source_global_write", context.scene, int(site.pc), {"flag": flag, "value": value})
	if flag == _active_section.plan.flag:
		_active_section.terminal = host._trace.back()
	return true


func dispatch_staff(host, step: Dictionary, context: Dictionary, generation: int) -> bool:
	if not owns(host, context) or context.scene != "staff.sob":
		return false
	return await _body.dispatch(host, step, context, generation)


func returned(host, step: Dictionary, context: Dictionary, generation: int) -> void:
	if not owns(host, context) or not host._shell._live(step, context, "reached"):
		host._hold(context.scene, context.pc, "前奏诗幕间退场缺当前原场调用。")
		return
	var plan: Dictionary = _active_section.plan
	var source: Dictionary = _active_section.source
	var marker: Dictionary = _active_section.terminal
	var interrupted: bool = not host._input_return.is_empty()
	if not _body.return_matches(step, context, source, marker, host._input_return) \
			or (not interrupted and host._flags.get(str(plan.flag)) != 1):
		host._hold(context.scene, context.pc, "前奏诗幕间的原返回和写标志未配对。")
		return
	var root: Dictionary = host._frames[0]
	var wrapper: Dictionary = host._frames[1]
	var child: Dictionary = host._frames[2]
	if child.caller_frame_id != wrapper.id or wrapper.caller_frame_id != root.id \
			or child.resume_pc != Main.CHILD_RESUME or wrapper.resume_pc != plan.outer_cleanup_pc:
		host._hold(context.scene, context.pc, "前奏诗幕间缺同一访次的原 MAIN 两层帧。")
		return
	var completion: Dictionary = {} if interrupted else \
		host._completion_pair(marker, context, child, wrapper, int(plan.resume_pc), Main.WRAPPER_RETURN)
	var main: PackedByteArray = _active_section.main
	host._frames.pop_back()
	host._record("return", child.scene, context.pc, {"parent": Main.MAIN, "resume_pc": child.resume_pc,
		"caller_frame_id": wrapper.id, "retired_frame_id": child.id, "interrupted": interrupted})
	host._held_context.clear()
	host._input_return.clear()
	host._record("source_stack_cleanup", Main.MAIN, Main.CHILD_RESUME,
		{"argument_bytes": child.argument_bytes, "next_pc": Main.WRAPPER_CLEANUP, "caller_frame_id": wrapper.id})
	host._emit_service(Main.MAIN, Main.WRAPPER_CLEANUP, "interlude_cleanup")
	var released: Dictionary = await host._finish.retire_from_wrapper(host._same_main_frame.bind(wrapper, generation))
	if not host._same_main_frame(wrapper, generation):
		return
	if released.get("ok") != true:
		host._hold(Main.MAIN, Main.WRAPPER_CLEANUP, "前奏诗幕间图面、声音或输入未释放。")
		return
	host._stage = null
	_reset_wrapper_locals(host)
	host._record("source_service_complete", Main.MAIN, Main.WRAPPER_CLEANUP,
		{"library_pc": 132360, "library_return_pc": 132524, "godot_owners": released})
	host._frames.pop_back()
	host._record("return", Main.MAIN, Main.WRAPPER_RETURN, {"parent": Main.MAIN, "resume_pc": wrapper.resume_pc,
		"retired_frame_id": wrapper.id, "caller_frame_id": root.id})
	host._record("source_stack_cleanup", Main.MAIN, int(wrapper.resume_pc),
		{"argument_bytes": wrapper.argument_bytes, "next_pc": plan.resume_pc, "caller_frame_id": root.id})
	if not interrupted and not host._commit_prelude_terminal(completion.marker, completion.returned):
		host._hold(Main.MAIN, int(plan.resume_pc), "前奏诗幕间写标志和父回执未通过持久校验。")
		return
	_active_section.clear()
	_body.reset()
	var next := _plan(host, root, generation, main, int(plan.resume_pc))
	await _execute(host, root, generation, main, next, true)


func _reset_wrapper_locals(host) -> void:
	for flag: String in ["95", "165", "175", "181", "185", "186"]:
		host._flags[flag] = 0



