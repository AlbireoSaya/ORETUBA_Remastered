extends Node
const FastIntegrity := preload("res://fast/integrity.gd")
## Prelude original MAIN and source cursor as owned by a real common Player visit.

signal source_state_changed(state: Dictionary)
signal opening_completed
signal flow_line_read(reference: Dictionary, view: Dictionary, live_mark: Dictionary)
signal flow_named_handoff(receipt: Dictionary)

const DialoguePages := preload("res://dialogue/h12_pages.gd")
const ChapterPicker := preload("res://formal/ui/h12_chapter_picker.gd")
const Catalog := preload("res://formal/presentation_catalog.gd")
const Pictures := preload("res://formal/prelude_original_pictures.gd")
const PreludeH75 := preload("res://formal/prelude_h75_background.gd")
const Shell := preload("res://prelude_full_flow_shell.gd")
const Manuscript := preload("res://formal/manuscript.gd")
const ScriptTextFormat := preload("res://formal/script_text_format.gd")
const InterludeHost := preload("res://formal/prelude_interlude_host.gd")
const Audio := preload("res://formal/prelude_audio_runtime.gd")
const Finish := preload("res://formal/prelude_finish_lifecycle.gd")
const LogoTrack := preload("res://formal/prelude_logo_track.gd")
const FinishViews := preload("res://formal/prelude_title_logo_views.gd")
const TitleOwner := preload("res://formal/prelude_title_owner.gd")
const ChapterRoutes := preload("res://formal/prelude_chapter_routes.gd")
const ChapterNamedTail := preload("res://formal/prelude_chapter_named_tail.gd")
const ChapterChoiceBridge := preload("res://formal/prelude_chapter_choice_bridge.gd")
const ReachedChoice := preload("res://formal/prelude_reached_choice.gd")
const ChapterBookmark := preload("res://formal/prelude_chapter_bookmark.gd")
const BookmarkStage := preload("res://formal/prelude_bookmark_stage_recovery.gd")
const EntryHistory := preload("res://formal/prelude_chapter_entry_history.gd")
const EffectGate := preload("res://formal/prelude_h110420_effect_gate.gd")
const PanProjection := preload("res://formal/prelude_pan_visual_projection.gd")
const FillProjection := preload("res://formal/prelude_fill_visual_approximation.gd")
const VisualExtension := preload("res://formal/prelude_h110420_visual_extension.gd")
const Mode0Zoom := preload("res://formal/prelude_chapter_zoom_mode0.gd")
const SixGate := preload("res://formal/prelude_six_chapter_gate.gd")
const InternalRead := preload("res://formal/prelude_internal_read.gd")
const FlowPicture := preload("res://formal/prelude_flow_picture.gd")
const ChapterTextOperands := preload("res://formal/prelude_chapter_text_operands.gd")
const ChapterUnwaited := preload("res://formal/prelude_chapter_unwaited.gd")
const ChapterMotionFamilies := preload("res://formal/prelude_chapter_motion_families.gd")
const ChapterMode1Pulse := preload("res://formal/prelude_chapter_mode1_pulse.gd")
const ChapterTrans69 := preload("res://formal/prelude_chapter_trans69.gd")
const ChapterStateOperands := preload("res://formal/prelude_chapter_state_operands.gd")
const LiteralBranch := preload("res://formal/prelude_literal_branch.gd")
const ChapterG177 := preload("res://formal/prelude_chapter_g177.gd")
const ChapterStageHandoff := preload("res://formal/prelude_chapter_stage_handoff.gd")
const ChapterEyeBridge := preload("res://formal/prelude_chapter_eye_bridge.gd")
const Domain := preload("res://formal/progress_domain.gd")
const Storage := preload("res://formal/player_storage.gd")
const PreludeCompletion := preload("res://formal/prelude_completion_profile.gd")
const PRODUCT := "prelude-intake"
const OPENING_CONTRACT_SHA := "c862882d5154f55c04ae62eb6ea6cf08c3c06a0cd1c3e5df5830a16849c32116"
const AUDIO_BINDINGS_SHA := "8bb446fc117c428edc0deb04c467fcae6d2f66003ef8160ed685490bc3866480"
const SCENE := "buru01.sob"
const SOBS := "small/解包/SCRIPT"
const REGISTRY := "resource-review/full-flow-shell-next/registry.json"
const MAIN_WRAPPER_TAIL_SHA := "55d96ad4500256d843472a2caf3088701e44bb89a646373dee7f6085e8619e9c"
const MAIN_WRAPPER_OWNER_SHA := "29699858702468a64bf1f09bcbacbf376a4c4a444aa7c48733ae0b517b78222a"
const FINISH_LAYOUT_SHA := "b72061c9c9b6e6169797a7446e839ead52f60e3c1617994122cbfb18c80e8317"
const FINISH_AUDIO_SHA := "62f7298a3daff3f787e40c3dafc5761256aacef72b5961603e4cdf545ba03a07"
const FIRST_CHAPTER := "p01_01a.sob"
const CHAPTER_FULL_AUDIO_SHA := "f5beb394643cb0ddcd2b5ad7f93e9c5055110818ff1b7f9784e4df963573801a"
const CHAPTER_TEST_AUDIO_SHA := "f6cb40d42d1398014e2679e200ea44e845415c6a11b12c9c1f96f66ae8bf2e63"
const ENTRY_TEST_AUDIO_SHA := "4ddab5cc1f1a49a4429b4a54f45c7c972fa3a4c3897f24f2cd740b1346de5215"
const CONTINUATION_TEST_AUDIO_SHA := "df04fd7b6999af85bdbbd437fe9e4ff19c5df0508308fe051674f87fa1b3db2a"
const SIX_ENTRY_TEST_AUDIO_SHA := "5690e1714a3da951f2c16e0a17c938b99fe8500ed06bf7bd7be4f2a61fdb95df"
const BOOKMARK_STAGE_ADAPTERS := ["p01", "p020304", "02", "03", "p04zoom", "p04trans69", "03fill"]
const SOURCE_WINDOW_HIDE_SHA := "d2a727f09423156f66535bdd0a5f46adcab7a89df80c02d80ce267d6a9c933c7"

var _catalog: RefCounted
var _pictures := Pictures.new()
var _shell := Shell.new()
var _interlude_host := InterludeHost.new()
var _defaults := {}
var _contract := {}
var _frames: Array[Dictionary] = []
var _flags := {}
var _persistable_source_progress := {}
var _held_context := {}
var _completed := {}
var _external := {}
var _page := {}
var _wait_result := {}
var _stage: Control
var _voice: AudioStreamPlayer
var _audio: Audio
var _dialogue: Control
var _source_root := ""
var _data_root := ""
var _opening_root := ""
var _epoch := ""
var _visit := ""
var _seq := 0
var _generation := 0
var _active := false
var _paused := false
var _section := ""
var _voice_enabled := true
var _audio_roles := {}
var _trace: Array[Dictionary] = []
var _cursor: Dictionary = {}
var _finish_root := ""
var _canvas: CanvasLayer
var _message: RichTextLabel
var _finish: Finish
var _finish_views := FinishViews.new()
var _finish_layouts: Array = []
var _service_context := {}
var _service_panel: Control
var _title_owner: TitleOwner
var _chapter_routes := ChapterRoutes.new()
var _chapter_choices := ChapterChoiceBridge.new()
var _reached_choices := ReachedChoice.new()
var _chapter_root := ""
var _prepared_handoff := {}
var _inherited_loop_fade := {}
var _original_named_progress := {}
var _original_terminal_gate := {}
var _chapter_bookmarks := {}
var _six_gate := SixGate.new()
var _product_chapters_enabled := false
var _product_chapters := false
var _product_row := -1
var _progress_mode: String
var _product_read := {}
var _input_return := {}
var _previous_chapter_call := {}
var _literal_branch := {}
var _replay_gate := {}
var _chapter_eye := ChapterEyeBridge.new()
var _flow_live_mark_needed := Callable()
var _flow_record_checkpoints := false
var _flow_frame_needed := Callable()
var _actual_effects_enabled := true
var _visual_reading_fast := Callable()
var _checkpoint_locked := Callable()
var _visit_number := 0


static func roots(data_root: String) -> Dictionary:
	var source_root := data_root.get_base_dir().path_join("prelude-source")
	var opening_root := data_root
	for argument: String in OS.get_cmdline_user_args():
		if argument.begins_with("--prelude-candidate-root="):
			var explicit := argument.trim_prefix("--prelude-candidate-root=")
			if explicit.is_absolute_path():
				source_root = explicit.simplify_path()
		elif argument.begins_with("--prelude-opening-root="):
			var explicit := argument.trim_prefix("--prelude-opening-root=")
			if explicit.is_absolute_path():
				opening_root = explicit.simplify_path()
	if not FileAccess.file_exists(source_root.path_join(REGISTRY)) \
			or not FileAccess.file_exists(opening_root.path_join("prelude-opening.json")):
		return {}
	return {"source": source_root, "opening": opening_root}


func active() -> bool:
	return _active


func evidence() -> Dictionary:
	return {"epoch": _epoch, "trace": _trace.duplicate(true), "frames": _frames.duplicate(true),
		"flags": _flags.duplicate(true), "cursor": _cursor.duplicate(true), "page": _page.duplicate(true),
		"section": _section, "voice_playing": is_instance_valid(_voice) and _voice.playing}


func persistable_source_progress() -> Dictionary:
	return _persistable_source_progress.duplicate()


func completed_source_progress() -> Dictionary:
	var progress := {}
	for flag: String in ["2", "3", "4", "5", "6", "7", "8", "63", "64", "65", "66"]:
		if _flags.has(flag):
			progress[flag] = _flags[flag]
	return progress


static func chapter_entry_available(chapter_root: String, row: int, scene: String) -> bool:
	var gate := SixGate.new()
	return not scene.is_empty() and gate.bind(chapter_root) and gate.entry(row).get("scene") == scene


func begin(source_root: String, data_root: String, opening_root: String, canvas: CanvasLayer,
		dialogue: RichTextLabel, profile: Dictionary, allowed: Dictionary) -> void:
	if _active or allowed.get("origin") != "common_title_product_button" or allowed.get("existing_story") != false:
		return
	var requested_chapter := allowed.has("chapter_row") or allowed.has("chapter_scene")
	if requested_chapter and (allowed.get("chapter_picker") != true or not allowed.get("chapter_row") is int
			or not allowed.get("chapter_scene") is String):
		return
	_active = true
	_paused = false
	_generation += 1
	var generation := _generation
	_source_root = source_root
	_data_root = data_root
	_opening_root = opening_root
	_canvas = canvas
	_message = dialogue
	_finish_root = data_root.path_join("prelude-chapter-finish")
	for arg: String in OS.get_cmdline_user_args():
		if arg.begins_with("--prelude-finish-root=") and arg.trim_prefix("--prelude-finish-root=").is_absolute_path():
			_finish_root = arg.trim_prefix("--prelude-finish-root=").simplify_path()
	_epoch = Crypto.new().generate_random_bytes(16).hex_encode()
	_visit_number = 0
	_next_visit()
	_trace.clear()
	_frames.clear()
	_seq = 0
	_flags.clear()
	_persistable_source_progress.clear()
	_prepared_handoff.clear()
	_chapter_bookmarks.clear()
	_reached_choices.clear()
	_voice_enabled = allowed.get("voice_enabled", true) == true
	_chapter_root = data_root.path_join("prelude-chapters")
	for arg: String in OS.get_cmdline_user_args():
		if arg.begins_with("--prelude-chapter-root=") and arg.trim_prefix("--prelude-chapter-root=").is_absolute_path():
			_chapter_root = arg.trim_prefix("--prelude-chapter-root=").simplify_path()
	_chapter_routes.bind(_chapter_root)
	var choice_root := _chapter_root.path_join("prelude-long-choice")
	if FileAccess.file_exists(choice_root.path_join("prelude-long-choices-r01.json")) and not _chapter_choices.configure(choice_root, _chapter_routes):
		_hold("main.sob", 2360, "前奏诗的原选择菜单校验不一致。")
		return
	_product_chapters_enabled = allowed.get("chapter_picker") == true
	_product_chapters = _product_chapters_enabled
	_product_row = -1
	var flow_marks: Variant = allowed.get("flow_live_mark_needed")
	_flow_live_mark_needed = flow_marks if flow_marks is Callable else Callable()
	_flow_record_checkpoints = allowed.get("flow_record_checkpoints") == true
	var requested_frames: Variant = allowed.get("flow_frame_needed")
	_flow_frame_needed = requested_frames if requested_frames is Callable else Callable()
	_progress_mode = Domain.active_mode()
	_product_read.clear()
	_input_return.clear()
	_actual_effects_enabled = allowed.get("effects_enabled", true) == true
	_interlude_host.configure(allowed.get("prelude_movie_run"))
	var visual_provider: Variant = allowed.get("visual_reading_fast")
	_visual_reading_fast = visual_provider if visual_provider is Callable else Callable()
	_checkpoint_locked = allowed.get("checkpoint_locked", Callable())
	if _product_chapters and not _six_gate.bind(_chapter_root):
		_hold("main.sob", 2360, "前奏诗六章入口的原名字表校验失败。")
		return
	var directed := _six_gate.entry(allowed.chapter_row) if requested_chapter else {}
	if requested_chapter and (directed.is_empty() or directed.scene != allowed.chapter_scene):
		_hold("main.sob", 2360, "目录项的章节行与原场不匹配。")
		return

	if not _read_source_contract():
		_hold("main.sob", 0, "正式前奏诗源字节或入口合同未通过。")
		return
	_frames.append(_frame("source_root", "main.sob", -1, -1))
	_record("root", "main.sob", 0, {"entry_registered_as": _contract.entry.registered_name})

	# The named table is provided by the live application owner. A newly
	# allocated title transfer has no suspended or pending reset continuation.
	# This is the Godot-owned equivalent, not an original-process memory read.
	var suspended: Dictionary = allowed.get("reset_transition", {})
	var slot_one: int = 0 if suspended.is_empty() else int(suspended.get("original_result", -1))
	_record("read_table2", "main.sob", 544, {"index": 1, "value": slot_one,
		"state_owner": "new_Godot_title_transfer", "has_reset_continuation": not suspended.is_empty(),
		"target": 968 if slot_one == 0 else 568})
	if slot_one != 0:
		_hold("main.sob", 568, "原继续／重置入口需要正式续读设备。")
		return

	_frames.append(_frame("H0", "gameinit.sob", 988, 1004))
	_record("call", "main.sob", 988, {"child": "gameinit.sob", "resume_pc": 1004})
	if not _game_init(canvas, dialogue, profile):
		return
	_frames.pop_back()
	_record("return", "gameinit.sob", 5944, {"parent": "main.sob", "resume_pc": 1004,
		"completion": "Godot_runtime_capabilities_initialized"})
	if _product_chapters:
		var recorded := Storage.read("prelude-chapter-reads", _progress_mode)
		if recorded.get("schema") == "prelude-chapter-lines/1" and recorded.get("reads") is Dictionary:
			_product_read = recorded.reads
		if requested_chapter:
			_product_row = int(directed.row)
			_record("product_directory_input", "main.sob", 2360, {"row": _product_row, "target_scene": directed.scene,
				"source_G181": _flags.get("181"), "read_count_before_dispatch": _product_read.get(str(_product_row), {}).size()})
			var checkpoint: Dictionary = allowed.get("read_checkpoint", {})
			await _enter_selected_chapter({"chapter": directed.scene, "chapter_row": _product_row}, generation,
				checkpoint, allowed.get("read_replay_voice", false) == true)
		else:
			_show_chapter_picker(generation)
		return
	await _run_original_opening(generation)


func _run_original_opening(generation: int) -> void:
	_record("branch_G63", "main.sob", 1040, {"value": _flags["63"], "target": 1052 if _flags["63"] == 0 else 1084})
	if _flags["63"] != 0:
		await _run_logo_and_title(generation)
		return

	_frames.append(_frame("local", "main.sob", 1060, 1068, 4))
	_record("call", "main.sob", 1060, {"child": "main.sob", "local_target": 8, "argument": "BURU01",
		"resume_pc": 1068, "after_caller_cleanup_pc": 1084})
	_frames.append(_frame("H0", "advinit.sob", 44, 60))
	_record("call", "main.sob", 44, {"child": "advinit.sob", "resume_pc": 60})
	if not await _adv_init(_canvas, _message, generation):
		return
	_frames.pop_back()
	_record("return", "advinit.sob", 5148, {"parent": "main.sob", "resume_pc": 60,
		"completion": "Godot_stage_text_and_voice_channels_bound"})
	_frames.append(_frame("H0", SCENE, 436, 452, 4))
	_record("call", "main.sob", 436, {"child": SCENE, "entry_pc": 0, "resume_pc": 452})
	_record("jump", SCENE, 0, {"target_pc": 8})
	_cursor = {"source": "Prelude", "scene": SCENE, "step": _shell.document.entry}
	await _pump(generation)


func confirm(operation_id: String, dialogue: RichTextLabel, pages: DialoguePages = null) -> bool:
	if not _active or _paused or _page.is_empty() or operation_id != _page.operation_id \
			or dialogue != _message or dialogue == null or not dialogue.is_visible_in_tree() or dialogue.visible_characters >= 0 \
			or _page.epoch != _epoch or _page.visit_id != _visit:
		return false
	var text := ScriptTextFormat.visible_text("Prelude", _page.text, _page.get("speaker",""),
		"Prelude:"+str(_cursor.get("scene","")),str(_page.get("step","")))
	if not _owns_final_page(dialogue,pages,text):
		return false
	return await _finish_page(0)


# The wait belongs to the whole original line. A matching suffix on a different
# label, a stale page, or the final glyphs of a different line cannot retire it.
static func _owns_final_page(dialogue: RichTextLabel, pages: DialoguePages, expected: String) -> bool:
	if pages == null:
		return dialogue.text == expected
	return _owns_page(dialogue,pages,expected) and not pages.more() and pages.page == pages._readable.back()


static func _owns_page(dialogue: RichTextLabel, pages: DialoguePages, expected: String) -> bool:
	if pages == null or dialogue == null or pages.message != dialogue or pages.body != expected \
			or pages.page < 0 or pages.page >= pages.ranges.size() or not pages._readable.has(pages.page):
		return false
	var span := pages.ranges[pages.page]
	return span.x >= 0 and span.y >= span.x and span.y <= expected.length() \
		and dialogue.text == expected.substr(span.x,span.y-span.x)


func chapter_picker_active() -> bool:
	return _active and _product_chapters


func request_chapter_return() -> bool:
	var in_chapter := _product_row >= 0 and _frames.size() == 2
	if not chapter_picker_active() or _paused or _page.is_empty() or _page.visit_id != _visit \
			or (not in_chapter and not _interlude_host.current_scene(self)):
		return false
	return await _finish_page(1)


func _finish_page(result: int) -> bool:
	var generation := _generation
	var page := _page.duplicate(true)
	var line: Dictionary = _shell.steps[page.step]
	var source_body := SixGate.body(line)
	if source_body.is_empty():
		return false
	var internal := not InternalRead.label("Prelude:" + str(_cursor.get("scene", ""))).is_empty()
	var publish_read := (not get_signal_connection_list(&"flow_line_read").is_empty() and result == 0
		and (_flow_record_checkpoints if internal else _product_chapters))
	var publish_art := publish_read and not internal
	var source_proof := {}
	if publish_read and internal:
		source_proof = {"source_sha256": _held_context.source_sha256, "display_pc": page.pc,
			"display_sha256": source_body.text.display.sha256, "wait_pc": page.wait_pc}
	var flow_reference := _cursor.duplicate(true) if publish_read else {}
	var needs_mark: bool = publish_art and _flow_live_mark_needed.is_valid() and _flow_live_mark_needed.call(flow_reference) == true
	var live_mark := capture_chapter_bookmark() if needs_mark else {}
	var checkpoint := {}
	if publish_art and _flow_record_checkpoints:
		checkpoint = capture_read_checkpoint() if live_mark.is_empty() else export_chapter_bookmark(live_mark)
	var picture := {}
	if (publish_art and page.has("flow_printed_frame") and _flow_frame_needed.is_valid()
			and _flow_frame_needed.call(flow_reference) == true and chapter_bookmark_status() == "stable_source_page"):
		picture = FlowPicture.capture(_stage, _held_context, flow_reference, page.flow_printed_frame)
	var audio_end: Dictionary = _audio.finish_body(source_body, _audio_context(_held_context))
	if not audio_end.get("ok"):
		_hold(_cursor.scene, page.pc, "前奏诗此页的原声等待已失去当前宿主。")
		return false
	_page.clear()
	var wait_pc: int = page.wait_pc
	var guard: Dictionary = source_body.text.guard
	_wait_result = {"epoch": _epoch, "visit_id": _visit, "result": result, "owner": page.operation_id,
		"wait_pc": wait_pc, "wait_sha256": source_body.text.wait.get("sha256"), "display_pc": page.pc,
		"scene": _cursor.scene, "return_pc": guard.nonzero_return.pc}
	if _flags.get("134") is String:
		_flags["134"] = 0
	_record("wait_complete", _cursor.scene, wait_pc, {"library_pc": 12268, "value": result,
		"input": "actual_shared_text_confirm" if result == 0 else "confirmed_product_chapter_return",
		"branch_pc": guard.branch.pc, "next_pc": guard.normal_next_pc if result == 0 else guard.nonzero_return.pc,
		"operation_id": page.operation_id})
	if not _advance(_held_context, {"source_result": result}):
		return false
	if _product_chapters and _product_row >= 0 and not internal and result == 0:
		var key := str(_product_row)
		var reads: Dictionary = _product_read.get(key, {})
		reads[page.step] = true
		_product_read[key] = reads
		Storage.write("prelude-chapter-reads", {"schema": "prelude-chapter-lines/1", "reads": _product_read}, {}, _progress_mode)
	if publish_read:
		var view := {"speaker": page.speaker, "text": page.text, "epoch": page.epoch, "visit_id": page.visit_id}
		if not picture.is_empty():
			view["picture"] = picture
		if not checkpoint.is_empty():
			view["checkpoint"] = checkpoint
		if not source_proof.is_empty():
			view["internal_source"] = source_proof
		flow_line_read.emit(flow_reference, view, live_mark)
	await _pump(generation)
	return true


func chapter_bookmark_status() -> String:
	if not _active:
		return "inactive"
	var registered: Dictionary = _shell.scene_index.get(_cursor.get("scene", ""), {})
	var adapter: String = registered.get("stage_adapter", "")
	if _page.is_empty() or _frames.size() != 2 or not is_instance_valid(_stage) \
			or adapter not in BOOKMARK_STAGE_ADAPTERS \
			or _stage.get_script().resource_path != "res://candidate_stage_%s.gd" % adapter \
			or not ChapterRoutes.owns_chapter(_frames.back(), _held_context):
		return "service_or_unsupported_page"
	var state := _finish.retirement_state()
	if state.transition or state.quake or not state.audio_fades.is_empty() or state.audio_pending \
			or not state.audio_body_owned or _audio.body_owner.get("pc") != _page.pc:
		return "active_source_task"
	return "stable_source_page"


func _capture_checkpoint_state() -> Dictionary:
	if chapter_bookmark_status() != "stable_source_page":
		return {}
	var entry := EntryHistory.capture_from_frame(_frames.back(), _held_context, _flags, _chapter_routes)
	if not entry.get("ok", false):
		return {}
	var stage_state := ChapterBookmark.capture_stage(_stage)
	var audio_state := ChapterBookmark.capture_audio(_audio)
	if stage_state.is_empty() or audio_state.is_empty():
		return {}
	var reference := _cursor.duplicate(true)
	var saved := {"frame_id": _frames.back().id, "reference": reference, "flags": _flags.duplicate(true),
		"interlude_native_title_cycle": _frames.front().get("interlude_native_title_cycle", false),
		"section": _section, "page": _page.duplicate(true), "stage": stage_state, "audio": audio_state,
		"identity": {"source_sha256": _held_context.source_sha256, "display_pc": _held_context.pc,
			"display_sha256": _held_context.raw_sha256, "chapter_row": _frames.back().chapter_row,
			"stage_program_sha256": _shell.scene_index[reference.scene].stage_program.sha256}}
	if entry.has(EntryHistory.EDGE):
		saved[EntryHistory.EDGE] = entry[EntryHistory.EDGE].duplicate(true)
	return saved


func capture_chapter_bookmark() -> Dictionary:
	var saved := _capture_checkpoint_state()
	if saved.is_empty():
		return {}
	var ticket: String = _held_context.operation_id
	_chapter_bookmarks[ticket] = saved
	return {"schema": "prelude-live-chapter-bookmark/1", "epoch": _epoch, "ticket": ticket, "reference": saved.reference.duplicate(true)}


func capture_read_checkpoint() -> Dictionary:
	return _checkpoint_wire(_capture_checkpoint_state())


# Keep page state out of the native source cursor. Reflow at the destination
# resolves the same character against its current font and line spacing.
func capture_quick_checkpoint(pages: DialoguePages, operation_id: String) -> Dictionary:
	if _page.is_empty() or _page.operation_id != operation_id or _page.epoch != _epoch or _page.visit_id != _visit:
		return {}
	var expected := ScriptTextFormat.visible_text("Prelude", _page.text, _page.get("speaker",""),
		"Prelude:"+str(_cursor.get("scene","")),str(_page.get("step","")))
	if not _owns_page(_message,pages,expected):
		return {}
	var wire := capture_read_checkpoint()
	if not wire.is_empty():
		wire["h12_cursor"] = pages.cursor()
		wire["h12_body_sha256"] = expected.sha256_text()
	return wire


static func restored_page_offset(wire: Dictionary, expected: String) -> int:
	var offset: Variant = wire.get("h12_cursor")
	if offset is int and offset > 0 and offset < expected.length() and wire.get("h12_body_sha256") == expected.sha256_text():
		return offset
	return 0


func _checkpoint_wire(saved: Dictionary) -> Dictionary:
	if saved.is_empty():
		return {}
	var revision: String = SixGate.CHECKPOINT_MOTION if ChapterBookmark.extended(saved.stage) else SixGate.CHECKPOINT
	var wire := {"schema": revision, "reference": saved.reference, "identity": saved.identity, "flags": saved.flags,
		"section": saved.section, "stage": saved.stage, "audio": saved.audio,
		"interlude_native_title_cycle": saved.interlude_native_title_cycle}
	if saved.has(EntryHistory.EDGE):
		wire[EntryHistory.EDGE] = saved[EntryHistory.EDGE].duplicate(true)
	return wire


func export_chapter_bookmark(mark: Dictionary) -> Dictionary:
	var saved: Dictionary = _chapter_bookmarks.get(mark.get("ticket", ""), {})
	if (_frames.size() != 2 or mark.get("schema") != "prelude-live-chapter-bookmark/1"
			or mark.get("epoch") != _epoch or saved.is_empty() or mark.get("reference") != saved.reference
			or saved.frame_id != _frames.back().id):
		return {}
	# The wire data deliberately has no frame IDs or stored dialogue string.
	# The disk importer must acquire and verify a new original MAIN frame
	# and re-read the compiled original line before it can use this state.
	return _checkpoint_wire(saved).duplicate(true)


func restore_chapter_bookmark(mark: Dictionary, replay_voice: bool) -> bool:
	if chapter_bookmark_status() != "stable_source_page":
		return false
	var wire := export_chapter_bookmark(mark)
	if wire.is_empty():
		return false
	var prior: Dictionary = _chapter_bookmarks.get(mark.get("ticket", ""), {})
	return _import_product_checkpoint(wire, _generation, replay_voice, prior.page.visit_id)


func close() -> void:
	_active = false
	_flow_frame_needed = Callable()
	_flow_live_mark_needed = Callable()
	_flow_record_checkpoints = false
	_generation += 1
	_page.clear()
	_held_context.clear()
	_completed.clear()
	_chapter_bookmarks.clear()
	_reached_choices.clear()
	_external.clear()
	_wait_result.clear()
	_frames.clear()
	_cursor.clear()
	_service_context.clear()
	_title_owner = null
	if is_instance_valid(_service_panel):
		_service_panel.queue_free()
	_service_panel = null
	if is_instance_valid(_finish):
		_finish.queue_free()
	_finish = null
	if is_instance_valid(_audio):
		_audio.clear()
		remove_child(_audio)
		_audio.queue_free()
	_audio = null
	_voice = null
	_chapter_eye.release()
	_literal_branch.clear()
	_replay_gate.clear()
	if is_instance_valid(_dialogue):
		_dialogue.modulate.a = 1.0
	_dialogue = null
	if is_instance_valid(_stage):
		_stage.hide()
		_stage.queue_free()
	_stage = null
	if get_viewport().size_changed.is_connected(_fit_stage):
		get_viewport().size_changed.disconnect(_fit_stage)


func set_paused(paused: bool) -> void:
	_paused = paused
	_chapter_eye.set_paused(paused)
	if is_instance_valid(_audio):
		_audio.set_paused(paused)
		_audio.process_mode = Node.PROCESS_MODE_DISABLED if paused else Node.PROCESS_MODE_INHERIT
	if is_instance_valid(_stage):
		_stage.process_mode = Node.PROCESS_MODE_DISABLED if paused else Node.PROCESS_MODE_INHERIT
	if is_instance_valid(_service_panel):
		_service_panel.process_mode = Node.PROCESS_MODE_DISABLED if paused else Node.PROCESS_MODE_INHERIT


func observe_finish_input(event: InputEvent) -> void:
	if _active and not _paused and event is InputEventKey and not event.echo and event.is_pressed():
		if event.is_action_pressed(&"ui_cancel") or event.physical_keycode == KEY_X or event.keycode == KEY_X:
			_chapter_eye.input_edge(_epoch, _visit)
	if is_instance_valid(_finish):
		_finish.observe(event)


func _read_source_contract() -> bool:
	var path := _opening_root.path_join("prelude-opening.json")
	if FastIntegrity.file(path) != OPENING_CONTRACT_SHA:
		return false
	var document: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not document is Dictionary or document.get("schema") != "wingless-prelude-opening/1":
		return false
	_contract = document
	var sob := _source_root.path_join(SOBS)
	var registration: Dictionary = _contract.entry
	var raw := FileAccess.get_file_as_bytes(sob.path_join(registration.file))
	if _digest(raw) != registration.raw_sha256 \
			or raw.slice(int(registration.first_offset), int(registration.first_offset) + 10).hex_encode() != registration.first_record_hex:
		return false
	for module: String in _contract.sites:
		var file := sob.path_join(module + ".sob")
		var contents := FileAccess.get_file_as_bytes(file)
		var fingerprint := _digest(contents)
		for point: Dictionary in _contract.sites[module].values():
			if fingerprint != point.source_sha256 or _digest(contents.slice(int(point.file_offset),
					int(point.file_offset + point.end - point.pc))) != point.sha256:
				return false
	var declarations: Dictionary = _contract.globals
	raw = FileAccess.get_file_as_bytes(sob.path_join(declarations.file))
	if _digest(raw) != declarations.sha256:
		return false
	_defaults.clear()
	for name: String in declarations.entries:
		var field: Dictionary = declarations.entries[name]
		var at: int = int(field.declaration_offset)
		if _digest(raw.slice(at, at + 10)) != field.declaration_bytes_sha256 \
				or raw.decode_u32(int(field.storage_file_offset)) != field.value:
			return false
		_defaults[name] = raw.decode_u32(int(field.storage_file_offset))
	for key: String in ["0", "93", "95", "98", "99", "104", "176"]:
		var decl_table: int = 12 + raw.decode_u32(4)
		var declaration_at: int = decl_table + int(key) * 10
		if raw.decode_u32(declaration_at + 6) != 4:
			return false
		_defaults[key] = raw.decode_u32(8 + raw.decode_u32(declaration_at + 2))
	return true


func _opening_script_ready() -> bool:
	var registered := _shell.register(SCENE)
	return registered.get("ok") == true and registered.get("source_sha256") == _contract.sites.buru01["0"].source_sha256


func _game_init(canvas: CanvasLayer, dialogue: RichTextLabel, profile: Dictionary) -> bool:
	var prime:=preload("res://fast/prime.gd").new()
	prime.begin(_opening_root,_finish_root,_product_chapters_enabled)
	var passed:=_initialize_game(canvas,dialogue,profile)
	prime.finish()
	return passed


func _initialize_game(canvas: CanvasLayer, dialogue: RichTextLabel, profile: Dictionary) -> bool:
	# The original tests required rendering and native service availability.
	# Probe the actual target devices the opening will use.
	var pixel := Image.create(1, 1, false, Image.FORMAT_RGBA8)
	var pixel_texture := ImageTexture.create_from_image(pixel)
	var ready: bool = is_instance_valid(canvas) and canvas.is_inside_tree() and is_instance_valid(dialogue) \
		and dialogue.is_inside_tree() and pixel_texture != null and pixel_texture.get_size() == Vector2(1, 1) \
		and AudioServer.get_bus_count() > 0 and dialogue.get_theme_font("normal_font") != null
	_record("device_probe", "gameinit.sob", 36, {"original_native": 6, "original_argument": 21,
		"Godot_visual_text_and_audio_ready": ready, "source_next_branch": 176 if ready else 84})
	if not ready:
		_hold("gameinit.sob", 120, "前奏诗所需画面、正文或声音设备不可用。")
		return false

	_catalog = Catalog.open(_data_root)
	_chapter_eye.configure(_chapter_root.path_join("prelude-long-eye"), _catalog)
	var compiled: bool = _catalog.get("error") == "" and _pictures.configure(_data_root, _catalog) \
		and _shell.configure(_source_root, _source_root.path_join(REGISTRY), _verify)
	if compiled and not OS.has_feature("template") and "--prelude-single-dollar-review" in OS.get_cmdline_user_args():
		compiled = _pictures.bind_review_motion(_chapter_root.path_join("prelude-single-dollar-r01.json"))
	var binary_ready := compiled and _opening_script_ready()
	_record("binary_validation", "gameinit.sob", 288, {"original_native": 55,
		"validated_script_catalog_and_runtime": binary_ready, "source_result": 0 if binary_ready else 1,
		"source_next_branch": 416 if binary_ready else 324})
	if not binary_ready:
		_hold("gameinit.sob", 360, "前奏诗原始脚本、图像库或舞台文件校验失败。")
		return false
	_flags = _defaults.duplicate(true)
	if _product_chapters:
		_flags.merge(_chapter_choices.new_game_flags(_flags))
	var raw: Variant = profile.get(PreludeCompletion.BANK)
	var stored: Dictionary = raw if raw is Dictionary else {}
	_persistable_source_progress = PreludeCompletion.completed_words(stored)
	for key: String in PreludeCompletion.TERMINAL:
		var value: Variant = stored.get(key)
		if PreludeCompletion.valid_word(key, value):
			_flags[key] = int(value)
	_record("initialized_runtime", "gameinit.sob", 5944, {"source_declaration_flags": _flags.duplicate(true)})
	return true


func _adv_init(canvas: CanvasLayer, dialogue: RichTextLabel, generation: int, defer_stage := false) -> bool:
	if not defer_stage:
		_stage = _shell.new_candidate_stage()
		if not is_instance_valid(_stage):
			_hold("advinit.sob", 2460, "找不到可用的前奏诗原场画布。")
			return false
		canvas.add_child(_stage)
		_stage.position = Vector2.ZERO
	# CanvasLayer is not a Control. Keep the stage attached to the actual
	# application viewport and preserve the source stage's 800x600 contain.
	if not get_viewport().size_changed.is_connected(_fit_stage):
		get_viewport().size_changed.connect(_fit_stage)
	_fit_stage()
	_dialogue = dialogue.get_parent() as Control
	if _dialogue == null:
		_hold("advinit.sob", 2460, "前奏诗缺少实际正文窗口。")
		return false
	if not _prepare_audio():
		_hold("advinit.sob", 2460, "前奏诗原声索引或实际音频库未验证。")
		return false
	if not is_instance_valid(_finish):
		_finish = Finish.new()
		add_child(_finish)
	if not defer_stage and not _finish.adopt(_stage, _dialogue, _audio):
		_hold("advinit.sob", 2460, "前奏诗实际图面无法归属到这一章。")
		return false
	_audio_roles.clear()
	for role: int in _audio.roles.values():
		_audio_roles[role] = true
	_record("message_windows_bound", "advinit.sob", 2460,
		{"textbox": str(dialogue.get_path()), "source_skin": "common_player_widget", "hidden_until_source_H455": true})
	await get_tree().process_frame
	return generation == _generation and _active and (defer_stage or _stage.displays.size() == 2)


func _fit_stage() -> void:
	# H12Canvas has already centered all CanvasLayers. Fit both the stage and
	# picker inside the logical frame, never inside its outer letterbox.
	var window := get_window()
	var actual := get_viewport().get_visible_rect().size
	if window.has_node("H12Canvas") or window.has_meta("h12_installing"):
		actual = preload("res://formal/ui/h12_canvas.gd").DESIGN
	if is_instance_valid(_stage):
		_stage.size = actual
		if "viewports" in _stage:
			# The original 800 × 600 page sections still own positions and masks.
			# Sample their already-selected art at the displayed size.
			var canvas := Vector2(800, 600)
			var output := _stage.size
			if window.content_scale_size.x > 0 and window.content_scale_size.y > 0:
				var proportions := Vector2(window.size) / Vector2(window.content_scale_size)
				output *= minf(proportions.x, proportions.y)
			var size_factor := clampf(minf(output.x / canvas.x, output.y / canvas.y), 1.0, 2.4)
			var raster := Vector2i((canvas * size_factor).round())
			for page: SubViewport in _stage.viewports:
				page.size = raster
				page.canvas_transform = Transform2D.IDENTITY.scaled(Vector2(raster) / canvas)
	if is_instance_valid(_service_panel):
		var scale_value := minf(actual.x / 800.0, actual.y / 600.0)
		_service_panel.scale = Vector2.ONE * scale_value
		_service_panel.position = (actual - Vector2(800, 600) * scale_value) * 0.5


func _prepare_audio() -> bool:
	if is_instance_valid(_audio):
		return true
	_audio = Audio.new()
	add_child(_audio)
	var scoped := _finish_root.path_join("prelude-finish-audio-bindings.json")
	var use_finish := FastIntegrity.file(scoped) == FINISH_AUDIO_SHA
	var binding := scoped if use_finish else _opening_root.path_join("prelude-buru01-audio-bindings.json")
	var audio_sha := FINISH_AUDIO_SHA if use_finish else AUDIO_BINDINGS_SHA
	var chapter_audio := _chapter_root.path_join("p01-candidate-audio-bindings.json")
	if FastIntegrity.file(chapter_audio) == CHAPTER_TEST_AUDIO_SHA:
		binding = chapter_audio
		audio_sha = CHAPTER_TEST_AUDIO_SHA
	var entry_audio := _chapter_root.path_join("entry-candidate-audio-bindings.json")
	if FastIntegrity.file(entry_audio) == ENTRY_TEST_AUDIO_SHA:
		binding = entry_audio
		audio_sha = ENTRY_TEST_AUDIO_SHA
	var continuation_audio := _chapter_root.path_join("continuation-candidate-audio-bindings.json")
	if FastIntegrity.file(continuation_audio) == CONTINUATION_TEST_AUDIO_SHA:
		binding = continuation_audio
		audio_sha = CONTINUATION_TEST_AUDIO_SHA
	var six_audio := _chapter_root.path_join("six-candidate-audio-bindings.json")
	if _product_chapters and FastIntegrity.file(six_audio) == SIX_ENTRY_TEST_AUDIO_SHA:
		binding = six_audio
		audio_sha = SIX_ENTRY_TEST_AUDIO_SHA
	var batch := _finish_root.path_join("prelude-chapter-audio-bindings-r01.json")
	var source_batch := _product_chapters_enabled and FileAccess.file_exists(batch)
	if source_batch:
		if FastIntegrity.file(batch) != CHAPTER_FULL_AUDIO_SHA:
			return false
		binding = batch
		audio_sha = CHAPTER_FULL_AUDIO_SHA
	return _audio.configure_and_bind_formal(_opening_root.path_join("audio-program.jsonl"),
		_opening_root.path_join("voice-roles.json"), binding, audio_sha,
		_data_root.path_join("media"), _resolve_audio, source_batch)


func _resolve_audio(uri: String) -> String:
	var resolved: String = _catalog.physical_path(uri)
	if not resolved.is_empty():
		return resolved
	var leaf := uri.get_file()
	var sha := leaf.get_basename()
	if uri != "res://media/%s/%s.ogg" % [sha.left(2), sha] or sha.length() != 64 or not sha.is_valid_hex_number(false):
		return ""
	var chapter_audio := _chapter_root.path_join("media").path_join(sha.left(2)).path_join(leaf)
	if FileAccess.file_exists(chapter_audio):
		return chapter_audio
	return _finish_root.path_join("media").path_join(sha.left(2)).path_join(leaf)


func _same_main_frame(frame: Dictionary, generation: int) -> bool:
	return (_active and generation == _generation and not _frames.is_empty()
		and _frames.back() == frame and frame.visit_id == _visit)


func _next_visit() -> void:
	_original_named_progress.clear()
	_original_terminal_gate.clear()
	_inherited_loop_fade.clear()
	_visit_number += 1
	_chapter_choices.clear()
	_visit = "%s/%d" % [_epoch, _visit_number]
	_previous_chapter_call.clear()
	_literal_branch.clear()
	_replay_gate.clear()
	for frame: Dictionary in _frames:
		frame["visit_id"] = _visit


func _resume_wrapped_main(wrapper: Dictionary, generation: int, main: PackedByteArray,
		marker: Dictionary, returned: Dictionary) -> void:
	var base := int(main.decode_u32(4)) + 16
	var library := FileAccess.get_file_as_bytes(_source_root.path_join(SOBS).path_join("func_lib.sob"))
	if (_digest(library) != _contract.sites.func_lib.values()[0].source_sha256
			or _digest(main.slice(base + 1068, base + 1120)) != "b4f414c03a9a634a110096dcacd10ca0e977b6afccd0953eba0e1febaee0d676"):
		_hold("main.sob", 464, "前奏诗原收尾服务源字节未通过。")
		return
	_emit_service("main.sob", 464, "chapter_cleanup")
	var released := await _finish.retire_from_wrapper(_same_main_frame.bind(wrapper, generation))
	if not _same_main_frame(wrapper, generation):
		return
	if released.get("ok") != true:
		_hold("main.sob", 464, "前奏诗还有未释放的图面、文字、输入或任务。")
		return
	_stage = null
	for flag: String in ["95", "165", "175", "181", "185", "186"]:
		_flags[flag] = 0
	_record("source_service_complete", "main.sob", 464,
		{"library_pc": 132360, "library_return_pc": 132524, "godot_owners": released})
	_frames.pop_back()
	_record("return", "main.sob", 532, {"parent": "main.sob", "resume_pc": wrapper.resume_pc,
		"retired_frame_id": wrapper.id, "after_argument_cleanup": 1084})
	_record("source_stack_cleanup", "main.sob", 1068, {"argument_bytes": wrapper.argument_bytes, "next_pc": 1084})
	_commit_prelude_terminal(marker, returned)
	await _run_logo_and_title(generation)


func _emit_service(scene: String, pc: int, phase: String) -> void:
	_cursor = {"source": "Prelude", "scene": scene, "pc": pc, "step": "prelude:%s:%d" % [scene, pc]}
	source_state_changed.emit({"kind": "prelude_service", "source": "Prelude", "scene": scene,
		"epoch": _epoch, "visit_id": _visit, "step": _cursor.step, "prelude_phase": phase})


func _setup_finish_views() -> bool:
	var layout := _finish_root.path_join("source-readback-r01.json")
	if FastIntegrity.file(layout) != FINISH_LAYOUT_SHA:
		return false
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(layout))
	if not data is Dictionary or data.get("titles", []).size() != 2:
		return false
	_finish_layouts = data.titles
	return _finish_views.configure(_catalog, _finish_root.path_join("source-admission.json"),
		_catalog.prelude_title_view_sha256(), _attest_service)


func _attest_service(context: Dictionary) -> bool:
	return (_active and not _paused and context == _service_context and not _frames.is_empty()
		and _frames.back().id == context.get("frame_id") and _frames.back().scene == context.get("scene"))


func _service_at(frame: Dictionary, pc: int, source_sha: String) -> Dictionary:
	_seq += 1
	return {"source": "Prelude", "scene": frame.scene, "caller_pc": frame.call_pc, "pc": pc,
		"epoch": _epoch, "visit_id": _visit, "operation_id": "%s/%d" % [_epoch, _seq],
		"frame_id": frame.id, "source_sha256": source_sha}


func _make_service_panel() -> Control:
	var panel := Control.new()
	panel.size = Vector2(800, 600)
	panel.clip_contents = true
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_canvas.add_child(panel)
	_service_panel = panel
	if not get_viewport().size_changed.is_connected(_fit_stage):
		get_viewport().size_changed.connect(_fit_stage)
	_fit_stage()
	return panel


func _run_logo_and_title(generation: int) -> void:
	if not _active or generation != _generation or _frames.size() != 1:
		return
	var logo_source := _finish_root.path_join("source").path_join("logo.sob")
	if (FastIntegrity.file(logo_source) != FinishViews.LOGO or not _setup_finish_views()
			or not _prepare_audio()):
		_hold("main.sob", 1104, "前奏诗 Logo 的原调用、素材或声音未获验证。")
		return
	_next_visit()
	var frame := _frame("H0", "logo.sob", 1104, 1120, 4)
	_frames.append(frame)
	_record("call", "main.sob", 1104, {"child": frame.scene, "resume_pc": frame.resume_pc, "frame_id": frame.id})
	_emit_service(frame.scene, 544, "logo")
	_service_context = _service_at(frame, 544, FinishViews.LOGO)
	var plan := _finish_views.logo_track(_service_context)
	var panel := _make_service_panel()
	var white := ColorRect.new()
	white.color = Color.WHITE
	white.size = Vector2(800, 600)
	white.mouse_filter = Control.MOUSE_FILTER_IGNORE
	panel.add_child(white)
	var logo := LogoTrack.new()
	panel.add_child(logo)
	logo.sprite_frame_presented.connect(func(index: int, asset: int, rect: Rect2) -> void:
		_record("logo_frame", frame.scene, 544, {"frame": index, "asset": asset,
			"rect": [rect.position.x, rect.position.y, rect.size.x, rect.size.y]}))
	var bound := logo.bind_track(plan, func(item: Dictionary) -> Texture2D:
		return _finish_views.logo_view(_service_context, item).get("texture"))
	if not bound or not logo.start_sprite_track():
		_hold(frame.scene, 544, "前奏诗 Logo 实际逐帧播放器没有启动。")
		return
	await logo.sprite_track_finished
	if not _same_main_frame(frame, generation):
		return
	panel.queue_free()
	await panel.tree_exited
	_service_panel = null
	if not _same_main_frame(frame, generation):
		return
	_frames.pop_back()
	_record("return", frame.scene, 1824, {"parent": "main.sob", "resume_pc": 1120,
		"playback_finished": true, "released_at": 1684, "basis": "godot_lifecycle_approximation"})
	await _open_original_title(generation)


func _open_original_title(generation: int) -> void:
	var first: bool = _flags.get("64") == 0
	var title_scene := "title.sob" if first else "title2.sob"
	var call_pc := 1272 if first else 1216
	var site := 12952 if first else 13048
	var hash := FinishViews.TITLE if first else FinishViews.TITLE2
	var title_path := _finish_root.path_join("source").path_join(title_scene)
	if FastIntegrity.file(title_path) != hash:
		_hold("main.sob", call_pc, "前奏诗原标题源文件未验证。")
		return
	_next_visit()
	var frame := _frame("H0", title_scene, call_pc, call_pc + 16, 4)
	_frames.append(frame)
	_record("call", "main.sob", call_pc, {"child": title_scene, "G64": _flags["64"], "resume_pc": frame.resume_pc})
	if not await _title_audio(frame, 12848, title_path, generation):
		return
	var layout: Dictionary = _finish_layouts[0 if first else 1]
	_service_context = _service_at(frame, site, hash)
	_service_context["gmp_sha256"] = layout.source_sha256
	_service_context["flags"] = _flags.duplicate(true)
	var panel := _make_service_panel()
	var background := _finish_views.title_view(_service_context, layout.background.asset_key, null)
	if background.is_empty():
		_hold(title_scene, site, "原标题的背景未能从共同库加载。")
		return
	_title_texture(panel, background)
	var controls := {}
	var chapter_count := 3 if first else 6
	for index: int in range(chapter_count):
		var row: Dictionary = layout.rows[index]
		var opened := _finish_views.title_view(_service_context, row.texture.asset_key, row.row)
		if opened.is_empty():
			_hold(title_scene, site, "原标题章节按钮未能从共同库加载。")
			return
		var button := Button.new()
		button.name = "PreludeChapter%d" % index
		button.flat = true
		button.set_meta("prelude_source_row", index)
		button.position = Vector2(row.rect[0], row.rect[1])
		button.size = Vector2(row.rect[2], row.rect[3])
		panel.add_child(button)
		var rendered := _title_texture(button, opened)
		rendered.position = Vector2.ZERO
		controls[index] = button
	_title_owner = TitleOwner.new()
	if not _title_owner.bind(
		func(value: Dictionary) -> bool: return _same_main_frame(value, generation) and not _paused,
		frame, _flags, controls):
		_hold(title_scene, site, "原标题未能绑定到活动菜单输入。")
		return
	_title_owner.chapter_selected.connect(_chapter_selected.bind(frame, title_path, generation))
	_emit_service(title_scene, site, "chapter_select")
	controls[0].grab_focus()
	_record("title_offered", title_scene, site, {"source_slots": _title_owner._offered_rows(),
		"body_owned": is_instance_valid(_audio.player("bgm")) and _audio.player("bgm").playing})


func _title_texture(parent: Control, item: Dictionary) -> TextureRect:
	var node := TextureRect.new()
	var rect: Array = item.logical_rect
	var source: Texture2D = item.texture
	node.position = Vector2(rect[0], rect[1])
	node.size = Vector2(rect[2], rect[3])
	node.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	node.mouse_filter = Control.MOUSE_FILTER_IGNORE
	if item.stripes > 1:
		var atlas := AtlasTexture.new()
		atlas.atlas = source
		atlas.region = Rect2(0, 0, source.get_width() / float(item.stripes), source.get_height())
		atlas.filter_clip = true
		node.texture = atlas
	else:
		node.texture = source
	parent.add_child(node)
	return node


func _title_audio(frame: Dictionary, pc: int, filename: String, generation: int) -> bool:
	var row: Dictionary = _audio.lookup(frame.scene, pc)
	if row.is_empty():
		return false
	var raw := FileAccess.get_file_as_bytes(filename)
	var begin := int(raw.decode_u32(4)) + 16
	var origin: Dictionary = row.origin_site
	if _digest(raw.slice(begin + pc, begin + int(origin.end))) != origin.sha256:
		_hold(frame.scene, pc, "原标题的声音指令原字节不符。")
		return false
	var context := _service_at(frame, pc, row.source_sha256)
	var event := {"kind": "source_call", "pc": pc, "source_site": {"sha256": origin.sha256},
		"callee": {"family": "library", "value": origin.callee}}
	var result: Dictionary = await _audio.dispatch(event, func() -> Dictionary:
		return _audio_context(context) if _same_main_frame(frame, generation) else {})
	if not _same_main_frame(frame, generation):
		return false
	if result.get("ok") != true:
		_hold(frame.scene, pc, "原标题声音未接通：" + str(result.get("status")))
		return false
	if result.has("track"):
		_flags["176"] = result.track
	_record("audio_complete", frame.scene, pc, result)
	return true


func _chapter_selected(selection: Dictionary, frame: Dictionary, title_path: String, generation: int) -> void:
	if not _same_main_frame(frame, generation):
		return
	var next: Dictionary = selection.next_main_action
	_flags["181"] = selection.source_flags["181"]
	_record("title_selected", frame.scene, int(selection.selection.selected_G181_store_pc), selection)
	for button: Node in _service_panel.get_children():
		if button is Button:
			button.disabled = true
	var first: bool = frame.scene == "title.sob"
	if not await _title_audio(frame, 19728 if first else 23412, title_path, generation):
		return
	if not await _title_audio(frame, 20144 if first else 23872, title_path, generation):
		return
	var panel := _service_panel
	panel.queue_free()
	await panel.tree_exited
	if not _same_main_frame(frame, generation):
		return
	_service_panel = null
	_service_context.clear()
	_title_owner = null
	_frames.pop_back()
	_record("return", frame.scene, 20216 if first else 26576, {"parent": "main.sob",
		"resume_pc": frame.resume_pc, "basis": "godot_lifecycle_approximation"})
	if _product_chapters_enabled:
		var row: int = int(next.chapter_row)
		if row != _flags["181"] or _six_gate.entry(row).get("scene") != next.chapter:
			_hold("main.sob", 2360, "原标题选行与正式章节绑定不一致。")
			return
		_product_chapters = true
		_product_row = row
		_record("product_original_title_handoff", "main.sob", 2360,
			{"row": row, "target_scene": next.chapter, "source_G181": _flags["181"]})
	_frames.back()["interlude_native_title_cycle"] = true
	await _enter_selected_chapter(next, generation)


func _show_chapter_picker(generation: int) -> void:
	if not _product_chapters or generation != _generation or _frames.size() != 1:
		return
	_product_row = -1
	_frames.front().erase("interlude_native_title_cycle")
	_emit_service("main.sob", 2360, "product_chapter_picker")
	var panel := _make_service_panel()
	ChapterPicker.mount(panel)
	var first: Button
	for item: Dictionary in _six_gate.items():
		var number := int(item.row)
		var button := Button.new()
		button.name = "PreludeProductChapter%d" % number
		var count: int = _product_read.get(str(number), {}).size()
		var title:String = ScriptTextFormat.chapter("Prelude:"+str(item.scene)).get("title",item.title)
		button.text = title if count == 0 else "%s · 已读 %d" % [title, count]
		ChapterPicker.row(button,number)
		button.pressed.connect(_pick_product_chapter.bind(number, false, panel, generation))
		panel.add_child(button)
		if number == 0:
			first = button
		var resume := Button.new()
		resume.name = "PreludeProductResume%d" % number
		resume.text = "继续"
		ChapterPicker.row(resume,number,true)
		resume.disabled = Storage.metadata("prelude-chapter-%d" % number, _progress_mode).is_empty()
		resume.pressed.connect(_pick_product_chapter.bind(number, true, panel, generation))
		panel.add_child(resume)
	var prologue := Button.new()
	prologue.name = "PreludeProductPrologue"
	prologue.text = "序幕"
	ChapterPicker.row(prologue,6)
	if _flags.get("63") != 0:
		prologue.tooltip_text = "已看过序幕，按原流程进入原标题。"
	prologue.pressed.connect(_pick_product_prologue.bind(panel, generation))
	panel.add_child(prologue)
	first.grab_focus()
	_record("product_picker_offered", "main.sob", 2360, {"read_counts": _read_counts(), "source_flags": completed_source_progress()})


func _can_choose_chapter(picker: Control, generation: int) -> bool:
	return (_active and not _paused and generation == _generation and _product_chapters
			and _product_row < 0 and is_instance_valid(picker) and _service_panel == picker
			and picker.is_inside_tree() and not picker.is_queued_for_deletion()
			and _frames.size() == 1 and _frames[0].get("visit_id") == _visit)


func _dismiss_chapter_picker(picker: Control, generation: int) -> bool:
	var frame := _frames[0]
	var visit := _visit
	picker.queue_free()
	await picker.tree_exited
	if _service_panel != picker:
		return false
	_service_panel = null
	# Another input may pause the game while the panel is being removed.
	# Only the same visit can finish the pending selection after resume.
	while (is_inside_tree() and _service_panel == null and _product_chapters and _product_row < 0
			and _frames.size() == 1 and is_same(_frames[0], frame)
			and _visit == visit and _same_main_frame(frame, generation)):
		if not _paused:
			return true
		await get_tree().process_frame
	return false


func _pick_product_prologue(picker: Control, generation: int) -> void:
	if not _can_choose_chapter(picker, generation) or not await _dismiss_chapter_picker(picker, generation):
		return
	_product_chapters = false
	_record("product_prologue_input", "main.sob", 2360, {"source_G63": _flags["63"]})
	await _run_original_opening(generation)


func _read_counts() -> Dictionary:
	var counts := {}
	for item: Dictionary in _six_gate.items():
		counts[str(int(item.row))] = _product_read.get(str(int(item.row)), {}).size()
	return counts


func _pick_product_chapter(row: int, resume: bool, picker: Control, generation: int) -> void:
	if not _can_choose_chapter(picker, generation):
		return
	var item := _six_gate.entry(row)
	if item.is_empty():
		return
	var checkpoint := Storage.read("prelude-chapter-%d" % row, _progress_mode) if resume else {}
	if resume and (_checkpoint_item(checkpoint, row).is_empty()):
		_record("product_checkpoint_rejected", "main.sob", 2360, {"row": row, "reason": "identity"})
		return
	if not await _dismiss_chapter_picker(picker, generation):
		return
	_product_row = row
	_record("product_input", "main.sob", 2360, {"row": row, "target_scene": item.scene,
		"cold_restore": resume, "read_count_before_dispatch": _product_read.get(str(row), {}).size(),
		"selection_uses_original_title_words": false, "source_G181": _flags.get("181")})
	await _enter_selected_chapter({"chapter": item.scene, "chapter_row": row}, generation, checkpoint)


func save_product_chapter() -> bool:
	if not chapter_picker_active() or _product_row < 0:
		return false
	var wire := capture_read_checkpoint()
	if wire.is_empty():
		return false
	return Storage.write("prelude-chapter-%d" % _product_row, wire,
		{"product": PRODUCT, "chapter_row": _product_row, "source_scene": wire.reference.scene}, _progress_mode)


func current_chapter_row() -> int:
	return _product_row


static func preflight_read_checkpoint(data_root: String, checkpoint: Dictionary, row: int) -> bool:
	var paths := roots(data_root)
	if paths.is_empty() or not SixGate.is_checkpoint(checkpoint) or not checkpoint.get("reference") is Dictionary \
			or not checkpoint.get("identity") is Dictionary or not checkpoint.get("stage") is Dictionary \
			or not checkpoint.get("audio") is Dictionary:
		return false
	var chapter_root := data_root.path_join("prelude-chapters")
	var routes := ChapterRoutes.new()
	if not routes.bind(chapter_root):
		return false
	var ref: Dictionary = checkpoint.get("reference", {})
	var pin: Dictionary = checkpoint.get("identity", {})
	if not ref.get("scene") is String or not ref.get("step") is String:
		return false
	var scene: String = ref.scene
	var sha: String = routes.checkpoint_scene(row, scene)
	if ref.get("source") != "Prelude" or pin.get("chapter_row") != row or sha.is_empty() \
			or sha != pin.get("source_sha256") or routes.source_bytes(scene, sha).is_empty():
		return false
	var shell := Shell.new()
	if not shell.configure(paths.source, paths.source.path_join(REGISTRY)) or shell.register(scene).get("ok") != true:
		return false
	var origin: Dictionary = shell.scene_index[scene]
	var gate := SixGate.new()
	var identity := {"row": row, "scene": scene, "source_sha256": sha, "stage_program_sha256": origin.stage_program.sha256}
	if origin.stage_adapter not in BOOKMARK_STAGE_ADAPTERS or not gate.validate_checkpoint(checkpoint, identity,
			shell.steps.get(ref.get("step", ""), {})):
		return false
	var stage := shell.new_candidate_stage()
	if not is_instance_valid(stage):
		return false
	var valid := ChapterBookmark.valid_wire(checkpoint.stage, checkpoint.audio, stage)
	stage.free()
	return valid


func _checkpoint_item(checkpoint: Dictionary, row: int) -> Dictionary:
	if not SixGate.is_checkpoint(checkpoint) or not checkpoint.get("reference") is Dictionary or not checkpoint.get("identity") is Dictionary:
		return {}
	# Picker resumes and live rewinds also reach this point. Consult the
	# player's current setting before rebuilding any scene or audio.
	if not _checkpoint_locked.is_null() and (not _checkpoint_locked.is_valid() or _checkpoint_locked.call(checkpoint)):
		return {}
	if not checkpoint.reference.get("scene") is String or not checkpoint.reference.get("step") is String:
		return {}
	var scene: String = checkpoint.reference.scene
	var origin: Dictionary = _shell.scene_index.get(scene, {})
	var sha: String = _chapter_routes.checkpoint_scene(row, scene)
	if sha.is_empty() or origin.get("source_sha256") != sha or checkpoint.identity.get("chapter_row") != row \
			or origin.get("stage_adapter") not in BOOKMARK_STAGE_ADAPTERS or not _shell._pin(origin.execution) \
			or not _shell._pin(origin.stage_program):
		return {}
	return {"scene": scene, "row": row, "source_sha256": sha, "stage_program_sha256": origin.stage_program.sha256}


func chapter_paused_between_pages() -> bool:
	return (_active and _paused and _page.is_empty() and _frames.size() == 2
			and ChapterRoutes.owns_chapter(_frames.back(), _held_context))


func restore_read_checkpoint(checkpoint: Dictionary, replay_voice: bool) -> bool:
	if not _active or _page.is_empty() or _frames.size() != 2 or not ChapterRoutes.owns_chapter(_frames.back(), _held_context):
		return false
	return _import_product_checkpoint(checkpoint, _generation, replay_voice)


func _import_product_checkpoint(checkpoint: Dictionary, generation: int, replay_voice := false,
		replay_visit := "", initial_stage := false) -> bool:
	if generation != _generation or _frames.size() != 2 or _checkpoint_item(checkpoint, _product_row).is_empty():
		return false
	var item := _six_gate.entry(_product_row)
	var reference: Dictionary = checkpoint.reference
	var main := FileAccess.get_file_as_bytes(_source_root.path_join(SOBS).path_join("main.sob"))
	var incoming := EntryHistory.attest_restore(reference, checkpoint, _product_row, _chapter_routes, main)
	if incoming.is_empty():
		return false
	var target: Dictionary = _shell.scene_index.get(incoming.target_scene, {})
	if target.is_empty() or target.get("stage_adapter") not in BOOKMARK_STAGE_ADAPTERS:
		return false
	var selection := item.merged({"scene": incoming.target_scene, "source_sha256": target.source_sha256,
		"stage_program_sha256": target.stage_program.sha256}, true)
	var next_frame: Dictionary = _frames.back().duplicate(true)
	if not EntryHistory.commit_to_frame(next_frame, incoming, _epoch, _visit):
		return false
	var purpose := "cold" if replay_visit.is_empty() else "bookmark"
	var access := {"epoch": _epoch, "visit_id": _visit, "operation_id": "%s/%s" % [_epoch, purpose]}
	var replacement := BookmarkStage.prepare(_shell, _stage, _canvas, checkpoint,
		selection, _six_gate, _pictures, _audio, access, initial_stage)
	var display := _translated_page(reference.scene, replacement.get("line", {}))
	if display.is_empty():
		return false
	var initial_canvas := _canvas if initial_stage else null
	if replacement.is_empty() or not BookmarkStage.publish(replacement, _stage, _finish, _dialogue,
			_audio, _paused, initial_canvas):
		return false
	_stage = replacement.stage
	_fit_stage()
	_shell = replacement.shell
	_frames[-1] = next_frame
	# Unknown old wires follow the original product-picker compatibility path.
	# Only after both picture and sound are accepted does MAIN get this route.
	_frames.front()["interlude_native_title_cycle"] = checkpoint.get("interlude_native_title_cycle", false)
	_next_visit()
	_prepared_handoff.clear()
	_wait_result.clear()
	_input_return.clear()
	_chapter_eye.clear_state()
	var line: Dictionary = replacement.line
	var sound: Dictionary = replacement.sound
	_flags = PreludeCompletion.restore_context(checkpoint.flags, _persistable_source_progress)
	_flags.merge(_chapter_choices.new_game_flags(_flags))
	_section = checkpoint.section
	_cursor = reference.duplicate(true)
	_held_context = _make_context(line)
	var original := SixGate.body(line)
	var voice_spec: Dictionary = sound.tracks.get("5", {})
	var voice := {"voice": str(original.text.get("source_voice_exact", "")), "status": "no_original_voice", "physical_slot": 5}
	var bound_voice: Dictionary = _audio.lookup(reference.scene, original.pc)
	var saved_identity: bool = not voice_spec.is_empty() and bound_voice.get("operation") == "voice_body" \
		and not bound_voice.get("media", []).is_empty() and bound_voice.media[0].sha256 == voice_spec.get("sha256")
	if saved_identity:
		voice["status"] = "playing"
		voice["source_original_sha256"] = voice_spec.sha256
	ChapterBookmark.apply_audio(sound, _audio, _held_context, replay_voice and saved_identity, _voice_enabled)
	_voice = _audio.player("5")
	_dialogue.modulate.a = 1.0
	_dialogue.show()
	var caption: String = display.text
	_page = {"step": line.id, "text": caption, "speaker": display.speaker, "wait_pc": int(original.text.wait.pc),
		"operation_id": _held_context.operation_id, "epoch": _epoch, "visit_id": _visit, "pc": original.pc, "voice": voice}
	var receipt_kind := "product_cold_restore" if replay_visit.is_empty() else "chapter_bookmark_restored"
	_record(receipt_kind, reference.scene, int(original.pc), {"parent_frame": _frames.back().id,
		"bookmark_visit_id": replay_visit, "replay_voice": replay_voice,
		"interlude_native_title_cycle": _frames.front().interlude_native_title_cycle,
		"restored_flags": completed_source_progress(), "read_counts": _read_counts(), "sound_lanes": sound.tracks.keys()})
	source_state_changed.emit({"kind": "line", "source": "Prelude", "scene": reference.scene, "step": line.id,
		"epoch": _epoch, "visit_id": _visit, "reference": _cursor.duplicate(true), "prelude_operation": _page.operation_id,
		"prelude_wait_pc": _page.wait_pc, "prelude_restored": true,
		"h12_cursor": restored_page_offset(checkpoint, ScriptTextFormat.visible_text("Prelude", caption, display.speaker,
			"Prelude:"+str(reference.scene),str(line.id))),
		"line": {"speaker": display.speaker, "text": caption}})
	return true


func _defer_chapter_stage(_checkpoint: Dictionary) -> bool:
	return false


func _unentered_checkpoint_chapter(_chapter: String, _checkpoint: Dictionary) -> Dictionary:
	return {}


func _enter_selected_chapter(plan: Dictionary, generation: int, checkpoint := {}, replay_voice := false) -> void:
	var chapter: String = plan.chapter
	var probe := _unentered_checkpoint_chapter(chapter, checkpoint)
	var selected: Dictionary = _shell.register(chapter) if probe.is_empty() else probe
	var named := _chapter_routes.entry(int(plan.chapter_row), selected,
		FileAccess.get_file_as_bytes(_source_root.path_join(SOBS).path_join("main.sob")))
	if selected.get("ok") != true or named.is_empty():
		_hold("main.sob", 2360, "前奏诗原章节名没有可加载的正式场。")
		return
	_record("chapter_prepared", "main.sob", 2360, {"source_row": plan.chapter_row, "child": chapter})
	_flags["82"] = 0
	_flags["89"] = named.source_name
	_next_visit()
	_frames.append(_frame("H0", "advinit.sob", 2416, 2432, 4))
	_record("call", "main.sob", 2416, {"child": "advinit.sob", "resume_pc": 2432})
	var defer_stage := not probe.is_empty() or _defer_chapter_stage(checkpoint)
	if not await _adv_init(_canvas, _message, generation, defer_stage):
		return
	_frames.pop_back()
	_record("return", "advinit.sob", 5148, {"parent": "main.sob", "resume_pc": 2432})
	var child := _frame("H0", chapter, 2476, 2492, 4)
	child["chapter_row"] = int(plan.chapter_row)
	_frames.append(child)
	_record("call", "main.sob", 2476, {"child": chapter, "resume_pc": 2492, "after_cleanup_pc": 2500})
	_cursor = {"source": "Prelude", "scene": chapter, "step": selected.entry}
	if not checkpoint.is_empty():
		if not _import_product_checkpoint(checkpoint, generation, replay_voice, "", defer_stage):
			_hold(chapter, 0, "前奏诗存档的原位置、画面或声音无法恢复。")
		return
	await _pump(generation)


func _chapter_message_control(step: Dictionary, context: Dictionary) -> bool:
	var event: Dictionary = step.args.source_event
	var callee: Variant = event.get("callee", {}).get("value")
	var row: Dictionary = _shell.stage_bindings.get(step.id, {})
	if not _shell._live(step, context, "reached") or row.get("disposition") != "external" \
			or row.get("callee") != callee or not _owned_chapter_or_interlude(context):
		return false
	match int(callee):
		131136:
			if context.pc != 8 or not event.push_order.is_empty():
				return false
			_audio.clear_body_reservation()
			_flags["134"] = 0
			_flags["135"] = 0
			_flags["136"] = [0, 0]
			_flags["141"] = []
			_flags["141"].resize(12)
			_flags["141"].fill(0)
			if _flags["177"] == 0:
				_flags["90"] = 0
				_flags["92"] = 0
		110196:
			if context.pc != 32 or event.push_order.size() != 1 or not event.push_order[0].get("value") is String:
				return false
			_section = str(event.push_order[0].value)
		29544:
			if not _window_hidden(event, context):
				return false
		32680:
			var library := FileAccess.get_file_as_bytes(_source_root.path_join(SOBS).path_join("func_lib.sob"))
			if _flags.get("177") != 0 or _flags.get("98") != 0 \
					or ChapterRoutes.code_sha(library, 32680, 32928) != SOURCE_WINDOW_HIDE_SHA:
				_hold(context.scene, context.pc, "前奏诗原正文窗口还有其他活动接收器。")
				return false
			if not _window_hidden(event, context):
				return false
		109788:
			if not await _chapter_timed_wait(event, context, row):
				return false
		30216:
			var arguments: Array = event.push_order
			if (arguments.size() == 3 and arguments[0].get("value") == 1
					and arguments[1].get("value") == 0 and arguments[2].get("value") == 1):
				_dialogue.modulate.a = 1.0
				_dialogue.show()
				_flags["99"] = 1
				_record("message_window_visibility", context.scene, context.pc, {"visible": true, "source_args": arguments})
			elif not await _window_fade(event, context):
				return false
		_:
			_hold(context.scene, context.pc, "前奏诗章内此系统调用尚未接通。")
			return false
	_record("chapter_message_control", context.scene, context.pc, {"library_pc": callee, "section": _section})
	_note_chapter_call_return(event, context)
	return true


func _pump(generation: int) -> void:
	while _active and generation == _generation and not _cursor.is_empty():
		var step: Dictionary = _shell.steps.get(_cursor.step, {})
		if step.is_empty():
			_hold(_cursor.scene, -1, "前奏诗无法确认此原脚本位置。")
			return
		var context := _make_context(step)
		_held_context = context
		var pc: int = int(context.pc)
		if _product_chapters and _chapter_eye.handles(context):
			if not await _chapter_eye.dispatch(self, context, step, generation):
				return
			continue
		if _product_chapters:
			match _chapter_choices.intercept(self, step, context):
				"continue":
					continue
				"waiting", "blocked":
					return
		var original_tail_base := ChapterNamedTail.base_at(context.scene, pc) if _product_chapters else -1
		if original_tail_base >= 0 and pc != original_tail_base + 96:
			if not _consume_original_named_prefix(step, context):
				return
			continue
		if _product_chapters and ChapterNamedTail.end_pc(context.scene) == pc + 8:
			if not _consume_original_terminal_prefix(step, context):
				return
			continue
		if _product_chapters and ChapterUnwaited.handles(step):
			if not await ChapterUnwaited.play(self, step, context, generation):
				if _active and generation == _generation:
					_hold(_cursor.scene, int(_held_context.get("pc", pc)), "前奏诗连续正文未取得同场原显示和后继。")
				return
			continue
		if _interlude_host.owns(self, context) and context.scene == "staff.sob" \
				and (step.kind == "dispatch" or step.get("resolver") == "prelude.source_branch"):
			if not await _interlude_host.dispatch_staff(self, step, context, generation):
				return
			continue
		match step.kind:
			"line":
				if step.get("prelude_wait_policy") == "display_without_wait_then_source_events":
					if not await _show_unwaited_source_page(step, context, generation):
						return
					continue
				_show_source_page(step, context)
				return
			"branch":
				if not _replay_gate.is_empty():
					var reply := ChapterG177.resolve(step, context, _frames.back(), _replay_gate)
					if reply.is_empty():
						_hold(context.scene, pc, "前奏诗原重放条件失去同访的返回和操作数。")
						return
					var expected: Dictionary = _shell.store.next_reference(_shell.document, step.id, reply.case_id)
					if not _advance(context, reply) or _cursor != expected:
						return
					_replay_gate.clear()
					_record("original_replay_gate", context.scene, pc, reply)
					continue
				if not _literal_branch.is_empty():
					if not _consume_projected_literal_branch(step, context):
						return
					continue
				var projected := _six_gate.prologue(step, context, _chapter_routes, _frames.back()) if _product_chapters else {}
				if projected.get("mode") == "global_gate":
					var flag := str(int(projected.slot))
					if not _source_word(_flags.get(flag)):
						_hold(context.scene, pc, "前奏诗章序条件缺少当前原变量。")
						return
					var result := 1 if _flags[flag] == 0 else 0
					var id := "zero" if result == 0 else "nonzero"
					if step.get("resolver") == "prelude.source_global_compare":
						id = "equal" if result == 1 else "not_equal"
					_record("chapter_branch", context.scene, pc, {"flag": flag, "value": _flags[flag], "result": result})
					if not _advance(context, {"case_id": id, "source_result": result}):
						return
					continue
				var original_wait: Variant = SixGate.wait_origin(step).get("pc")
				var wait_value: int = int(_wait_result.get("result", -1))
				if step.get("resolver") != "prelude.native_wait_result" or wait_value not in [0, 1] \
						or _wait_result.get("wait_pc") != original_wait or _wait_result.get("epoch") != _epoch or _wait_result.get("visit_id") != _visit:
					_hold(context.scene, pc, "前奏诗原条件未收到这一页的帮助函数返回。")
					return
				_input_return = _wait_result.duplicate(true) if wait_value == 1 else {}
				_wait_result.clear()
				if not _advance(context, {"case_id": "zero" if wait_value == 0 else "nonzero", "source_result": wait_value}):
					return
			"action":
				var projected := _six_gate.prologue(step, context, _chapter_routes, _frames.back()) if _product_chapters else {}
				if projected.get("mode") == "typed_operands":
					_record("original_operand_block", context.scene, pc, {"opcodes": projected.operand_ops})
					if not _advance(context):
						return
				elif _product_chapters and step.get("command") == "prelude.source_raw_state_block":
					if not _consume_chapter_text_operands(step, context):
						_hold(context.scene, pc, "原正文之外的操作数状态仍需正式处理。")
						return
				elif _shell.external_rows.has(step.id):
					if not await _handle_external(step, context):
						return
				elif _audio.has_source_event(context.scene, pc):
					if not await _dispatch_audio(step.args.source_event, context):
						return
					if not _advance(context):
						return
				elif step.get("command") == "prelude.source_global_write":
					var applied := _interlude_host.write(self, step, context) if _interlude_host.owns(self, context) \
						else _set_source_global(step.args.source_event, context)
					if not applied or not _advance(context):
						return
				elif step.get("args", {}).get("source_event", {}).get("semantic_admission") in [
					"control_named_target_prepare", "requires_actual_source_parent_frame_pointer_no_synthetic_global"]:
					if not _chapter_handoff_control(step, context) or not _advance(context):
						return
				elif _shell.stage_bindings.get(step.id, {}).get("disposition") == "external" \
						and _owned_chapter_or_interlude(context):
					if not await _chapter_message_control(step, context) or not _advance(context):
						return
				else:
					var stage_event := await _run_chapter_stage(step, context)
					if generation != _generation or not _active:
						return
					if not stage_event.get("ok"):
						_hold(context.scene, pc, "原舞台或动作等待仍未接通：" + str(stage_event.get("reason", "")))
						return
					_record("stage_complete", context.scene, pc, {"result": stage_event})
					_note_chapter_call_return(step.get("args", {}).get("source_event"), context)
					if not _advance(context):
						return
			"jump":
				if not _advance(context):
					return
			"dispatch":
				if _product_chapters and step.get("resolver") not in ["prelude.source_named_handoff", "prelude.native_named_handoff"]:
					if not await _run_prologue_dispatch(step, context):
						return
				elif not _named_chapter_handoff(step, context):
					return
			"return":
				if _interlude_host.owns(self, context):
					await _interlude_host.returned(self, step, context, generation)
				elif _product_chapters and not _input_return.is_empty():
					await _leave_product_chapter(step, context, generation)
				elif (step.get("args", {}).get("return_kind") == "normal_source_parent_return"
						or (_product_chapters and ChapterNamedTail.end_pc(context.scene) == pc - 12)) \
						and ChapterRoutes.owns_chapter(_frames.back(), context):
					await _return_from_chapter(step, context, generation)
				else:
					await _return_to_source_caller(step, context)
				return
			_:
				_hold(context.scene, pc, "该原控制入口仍需要相应的宿主。")
				return


func capture_reached_choice() -> Dictionary:
	return _reached_choices.capture(self)


func restore_reached_choice(mark: Dictionary) -> bool:
	var prepared := _reached_choices.prepare(self, mark)
	if prepared.is_empty():
		return false
	if not BookmarkStage.publish(prepared, _stage, _finish, _dialogue, _audio, _paused):
		if is_instance_valid(prepared.stage):
			prepared.stage.free()
		return false
	var saved: Dictionary = prepared.saved
	_stage = prepared.stage
	_shell = prepared.shell
	_frames = prepared.frames
	_product_row = _frames.back().chapter_row
	_next_visit()
	_seq += 1
	_chapter_choices = prepared.bridge
	_flags = prepared.flags
	_section = saved.section
	_cursor = mark.reference.duplicate(true)
	_held_context = prepared.context
	_page.clear()
	_prepared_handoff.clear()
	_wait_result.clear()
	_input_return.clear()
	_completed.clear()
	_external.clear()
	_chapter_eye.clear_state()
	ChapterBookmark.apply_audio(prepared.sound, _audio, _held_context, false, _voice_enabled)
	_audio.body_owner.clear()
	if not saved.fade.is_empty():
		_audio.resume_reached_loop_fade(saved.fade, _held_context)
	_voice = _audio.player("5")
	_message.text = saved.message
	_message.visible_characters = saved.visible_characters
	_dialogue.visible = saved.dialogue_visible
	_dialogue.modulate.a = saved.dialogue_alpha
	_fit_stage()
	_reached_choices.reopen(mark.lease, _held_context.operation_id)
	_chapter_choices.publish_reached_menu(self, _held_context, prepared.menu)
	return true


func choose_chapter_option(operation_id: String, option_id: String, accepted := Callable()) -> bool:
	if not _product_chapters or not _chapter_choices.choose(self, operation_id, option_id):
		return false
	_reached_choices.note_answer(operation_id, option_id)
	if accepted.is_valid():
		accepted.call(option_id)
	await _pump(_generation)
	return true


func _owned_chapter_or_interlude(context: Dictionary) -> bool:
	return not _frames.is_empty() and (ChapterRoutes.owns_chapter(_frames.back(), context)
		or _interlude_host.owns(self, context))


func _run_prologue_dispatch(step: Dictionary, context: Dictionary) -> bool:
	var site := _six_gate.prologue(step, context, _chapter_routes, _frames.back())
	if site.is_empty() and _consume_chapter_text_operands(step, context):
		return true
	if not _shell._live(step, context, "reached") or step.get("candidates", []).size() != 1:
		_hold(context.scene, context.pc, "此原始前置调度仍缺同版运行接线。")
		return false
	if site.is_empty():
		return await _execute_other_chapter_dispatch(step, context)
	match str(site.mode):
		"typed_operands":
			_record("original_operand_block", context.scene, context.pc, {"opcodes": site.operand_ops})
		"input_wait":
			if _wait_result.get("wait_pc") != context.pc or _wait_result.get("scene") != context.scene \
					or _wait_result.get("visit_id") != _visit or _wait_result.get("epoch") != _epoch:
				_hold(context.scene, context.pc, "原等待没有当前实际输入。")
				return false
			_record("raw_wait_dispatched", context.scene, context.pc, {"same_input_operation": _wait_result.owner})
		"write":
			if not _set_source_global(step.args.source_event, context):
				return false
		"call":
			if _audio.has_source_event(context.scene, context.pc):
				if not await _dispatch_audio(step.args.source_event, context):
					return false
			elif _shell.stage_bindings.get(step.id, {}).get("disposition") == "external":
				if not await _chapter_message_control(step, context):
					return false
			else:
				var result := await _pictures.dispatch_stage(_shell, _stage, step.id, context)
				if not result.get("ok"):
					_hold(context.scene, context.pc, "原图演出未通过：" + str(result.get("reason", "")))
					return false
				_record("stage_complete", context.scene, context.pc, {"result": result})
				_note_chapter_call_return(step.get("args", {}).get("source_event"), context)
		_:
			return false
	return _advance(context, {"target": step.candidates[0]})


func _execute_other_chapter_dispatch(step: Dictionary, context: Dictionary) -> bool:
	var args: Dictionary = step.get("args", {})
	var event: Variant = args.get("source_event")
	var accepted := false
	if step.get("resolver") == "prelude.source_wait" and _bound_raw_text_input(step, context):
		accepted = true
		_record("raw_wait_dispatched", context.scene, int(context.pc), {"same_input_operation": _wait_result.owner})
	elif (event is Dictionary and _audio.has_source_event(context.scene, context.pc)
			and step.get("resolver") in ["prelude.source_call", "prelude.source_global_write"]):
		accepted = await _dispatch_audio(event, context)
	elif event is Dictionary and step.get("resolver") == "prelude.source_global_write":
		accepted = _set_source_global(event, context)
	elif event is Dictionary and event.get("semantic_admission") in [
			"control_named_target_prepare", "requires_actual_source_parent_frame_pointer_no_synthetic_global"]:
		accepted = _chapter_handoff_control(step, context)
	elif event is Dictionary and step.get("resolver") == "prelude.source_call" and _shell.stage_bindings.has(step.id):
		if _shell.stage_bindings[step.id].get("disposition") == "external":
			accepted = await _chapter_message_control(step, context)
		else:
			var result := await _run_chapter_stage(step, context)
			accepted = result.get("ok") == true
			if not accepted:
				_hold(context.scene, int(context.pc), "原舞台操作仍未接通：" + str(result.get("reason", "")))
				return false
			_record("stage_complete", context.scene, int(context.pc), {"result": result})
			_note_chapter_call_return(event, context)
	else:
		_hold(context.scene, int(context.pc), "此原始前置调度仍缺同版运行接线。")
		return false
	return accepted and _advance(context, {"target": step.candidates[0]})


func _note_chapter_call_return(event: Variant, context: Dictionary) -> void:
	if (not _product_chapters or not event is Dictionary or event.get("kind") != "source_call"
			or _frames.is_empty() or not ChapterRoutes.owns_chapter(_frames.back(), context)):
		return
	var callee: Dictionary = event.get("callee", {})
	if callee.get("family") not in ["library", "H"] or not _source_word(callee.get("value")):
		return
	_previous_chapter_call = {"scene": context.scene, "epoch": context.epoch, "visit_id": context.visit_id,
		"pc": context.pc, "callee": callee.value, "family": callee.family, "status": "completed",
		"source_arity": ChapterStateOperands.source_call_arity(event)}


func _bound_raw_text_input(step: Dictionary, context: Dictionary) -> bool:
	var instruction: Dictionary = step.get("args", {}).get("raw_instruction", {})
	var parent: Dictionary = instruction.get("control", {})
	var requirements: Dictionary = step.get("args", {}).get("wait_contract", {})
	if (instruction.get("opcode") != 4 or parent.get("callee_type") != "library" or parent.get("callee_value") != 12268
			or requirements.get("display_source_pc") != _wait_result.get("display_pc")
			or _wait_result.get("scene") != context.scene or _wait_result.get("epoch") != context.epoch
			or _wait_result.get("visit_id") != context.visit_id or _wait_result.get("wait_pc") != context.pc
			or _wait_result.get("wait_sha256") != context.raw_sha256
			or not ChapterRoutes.owns_chapter(_frames.back(), context)):
		return false
	var source := _chapter_routes.source_bytes(context.scene, context.source_sha256)
	return ChapterRoutes.code_sha(source, int(context.pc), int(instruction.end_pc)) == context.raw_sha256


func _run_chapter_stage(step: Dictionary, context: Dictionary) -> Dictionary:
	_interlude_host.prepare_stage(self, step, context)
	if _product_chapters and _shell._live(step, context, "reached"):
		var row: Dictionary = _shell.stage_bindings.get(step.id, {})
		var frame: Dictionary = _frames.back()
		context.merge(PreludeH75.supply(row, context))
		_supply_original_bg_move_gate(row, context)
		var empty_slot := ChapterMotionFamilies.known_absent_actor(context, row, _stage, frame, _original_library_bytes)
		if not empty_slot.is_empty():
			_record("source_actor_task_return", context.scene, int(context.pc), empty_slot)
			return {"ok": true, "receipt": empty_slot, "preserved_actual_stage": true}
		var projection := ChapterMotionFamilies.approve(context, row, _stage, frame,
			_chapter_eye._sample_edge, _original_library_bytes)
		if projection.is_empty() and row.get("method") == "actor_zoom":
			var edge := _chapter_eye._sample_edge(context)
			if context.scene == "03_02a.sob" and context.pc in [42768, 42888]:
				var zoom := Mode0Zoom.project(context, row, _stage, frame, _chapter_routes, edge, _original_library_bytes())
				if not zoom.is_empty():
					_record("bounded_motion", context.scene, int(context.pc), zoom)
					return {"ok": true, "receipt": zoom}
			projection = ChapterMode1Pulse.approve(context, row, _stage, frame, _chapter_routes, edge)
			if projection.is_empty():
				var without_motion := ChapterMode1Pulse.checked_no_new_pulse(
					context, row, _stage, frame, _chapter_routes, edge)
				if not without_motion.is_empty():
					_record("chapter_original_no_new_pulse", context.scene, int(context.pc), without_motion)
					return {"ok": true, "receipt": without_motion, "preserved_actual_stage": true}
		if projection.is_empty() and row.get("method") == "shot_named":
			projection = ChapterTrans69.approve(context, row, _stage, frame, _chapter_routes)
		if not projection.is_empty():
			context["allow_approximate_motion"] = true
			_record("bounded_motion", context.scene, int(context.pc), projection)
	return await _pictures.dispatch_stage(_shell, _stage, step.id, context)


func _original_library_bytes() -> PackedByteArray:
	return FileAccess.get_file_as_bytes(_source_root.path_join(SOBS).path_join("func_lib.sob"))


func _actual_visual_controls(context: Dictionary, edge: Dictionary) -> Dictionary:
	if not _visual_reading_fast.is_valid() or _paused or not str(context.scene).begins_with("03_"):
		return {}
	var fast: Variant = _visual_reading_fast.call()
	if not fast is bool:
		return {}
	return {"authority": "actual_player_prelude_visual_controls", "mode": "active_reading",
		"source": "Prelude", "scene": context.scene, "pc": context.pc, "epoch": context.epoch,
		"visit_id": context.visit_id, "operation_id": context.operation_id, "device_frame": edge.get("device_frame"),
		"display_effects_enabled": _actual_effects_enabled, "reading_fast": fast}


func _supply_original_bg_move_gate(row: Dictionary, context: Dictionary) -> void:
	var method: String = row.get("method", "")
	if method not in ["background_pan_motion", "background_rotation_native", "quake", "background_wait"]:
		return
	var edge := _chapter_eye._sample_edge(context)
	var controls := _actual_visual_controls(context, edge)
	if method == "background_wait":
		if not controls.is_empty():
			context[VisualExtension.WAIT_CONTROLS] = controls
		return
	var frame: Dictionary = _frames.back()
	var library := _original_library_bytes()
	var proof := EffectGate.project(row, context, frame, edge, library)
	if proof.get("source_skip_mask2") is bool:
		context["source_skip_mask2"] = proof.source_skip_mask2
		_record("source_bg_move_gate", context.scene, context.pc, proof)
	if not str(context.scene).begins_with("03_"):
		return
	var original := _chapter_routes.source_bytes(context.scene, context.source_sha256)
	var extension := VisualExtension.project(row, context, frame, edge, library, original, controls)
	if not extension.is_empty():
		context[VisualExtension.KEY] = extension
		_record(str(extension.get("kind", "product_visual_approximation")), context.scene, int(context.pc), extension)
	if proof.get("source_skip_mask2") is bool or controls.is_empty() or context.scene != "03_02a.sob":
		return
	var visual := PanProjection.project(row, context, frame, edge, library, original, controls)
	if visual.is_empty():
		visual = FillProjection.project(row, context, frame, edge, library, original, controls)
	if not visual.is_empty():
		context["product_visual_approximation"] = visual
		_record("product_visual_approximation", context.scene, int(context.pc), visual)


func _consume_chapter_text_operands(step: Dictionary, context: Dictionary) -> bool:
	if not _shell._live(step, context, "reached"):
		return false
	var target: Dictionary = {}
	if step.kind == "dispatch" and step.get("candidates", []).size() == 1:
		target = step.candidates[0]
	elif step.kind == "action":
		target = _shell.store.next_reference(_shell.document, step.id)
	if target.get("source") != "Prelude" or target.get("scene") != context.scene:
		return false
	var next: Dictionary = _shell.steps.get(target.get("step"), {})
	if next.is_empty():
		return false
	var projection := ChapterTextOperands.plan(step, context, next, _wait_result, _frames.back(),
		_chapter_routes, _shell._origin(next))
	if projection.is_empty() and ChapterUnwaited.handles(next):
		projection = ChapterUnwaited.prepare(step, context, next, _shell._origin(next),
			_frames.back(), _chapter_routes)
	if projection.is_empty() and next.kind == "branch":
		var replay_gate := ChapterG177.prepare(step, context, next, _shell._origin(next),
			_frames.back(), _chapter_routes, _previous_chapter_call)
		if not replay_gate.is_empty():
			if not _advance(context, {"target": target} if step.kind == "dispatch" else {}) or _cursor != target:
				return false
			_replay_gate = replay_gate
			_previous_chapter_call.clear()
			_record("original_replay_gate_operands", context.scene, int(context.pc), replay_gate)
			return true
		var branch := _plan_literal_chapter_branch(step, context, next)
		if not branch.is_empty():
			if not _advance(context, {"target": target} if step.kind == "dispatch" else {}) or _cursor != target:
				return false
			_literal_branch = branch
			_record("original_literal_branch_operands", context.scene, int(context.pc), branch.duplicate(true))
			return true
	if projection.is_empty():
		projection = ChapterStateOperands.plan(step, context, next, _frames.back(), _chapter_routes,
			_shell._origin(next), _previous_chapter_call)
	if projection.is_empty():
		return false
	_record("original_chapter_operands", context.scene, int(context.pc), projection)
	if not _advance(context, {"target": target} if step.kind == "dispatch" else {}):
		return false
	if projection.has("cleanup"):
		_previous_chapter_call.clear()
	return true


func _plan_literal_chapter_branch(step: Dictionary, context: Dictionary, branch: Dictionary) -> Dictionary:
	var following := {"branch": {"step": branch, "origin": _shell._origin(branch)}}
	for case_id: String in ["zero", "nonzero"]:
		var ref: Dictionary = _shell.store.next_reference(_shell.document, branch.id, case_id)
		if ref.get("source") != "Prelude" or ref.get("scene") != context.scene:
			return {}
		var selected: Dictionary = _shell.steps.get(ref.get("step"), {})
		if selected.is_empty():
			return {}
		following[case_id] = {"step": selected, "origin": _shell._origin(selected)}
	var frame: Dictionary = _frames.back()
	var result := LiteralBranch.plan(step, context, frame, _chapter_routes, _previous_chapter_call, following)
	if result.is_empty():
		return {}
	return result.merged({"src_scene": context.scene, "src_epoch": _epoch, "src_visit": _visit, "src_frame": frame.id})


func _consume_projected_literal_branch(step: Dictionary, context: Dictionary) -> bool:
	var proof := _literal_branch
	if (not _shell._live(step, context, "reached") or proof.get("src_epoch") != _epoch
			or proof.get("src_visit") != _visit or proof.get("src_scene") != context.scene
			or proof.get("src_frame") != _frames.back().id or proof.get("branch_step") != step.id
			or proof.get("branch_pc") != context.pc or proof.get("branch_raw_sha256") != context.raw_sha256):
		_hold(context.scene, context.pc, "此前奏诗常量比较失去同场正在执行的原分支。")
		return false
	if not _advance(context, {"case_id": proof.case_id, "source_result": proof.source_result}):
		return false
	if _cursor != proof.expected_next:
		_hold(context.scene, context.pc, "此前奏诗常量比较的实读后继与原条件不一致。")
		return false
	_record("original_literal_branch", context.scene, context.pc, proof.duplicate(true))
	if proof.get("clear_previous") == true:
		_previous_chapter_call.clear()
	_literal_branch = {}
	return true


func _leave_product_chapter(step: Dictionary, context: Dictionary, generation: int) -> void:
	var owner := _return_owner(_frames, context.scene, _epoch, _visit)
	var main := FileAccess.get_file_as_bytes(_source_root.path_join(SOBS).path_join("main.sob"))
	if owner.get("kind") != "caller" or _frames.size() != 2 or not _verify("reached", context, step) \
			or not _six_gate.return_from_wait(step, context, owner.frame, _input_return, _chapter_routes, main):
		_hold(context.scene, context.pc, "前奏诗返回操作未绑定实际父帧。")
		return
	var child: Dictionary = _frames.pop_back()
	var root: Dictionary = owner.caller
	_record("product_chapter_return", context.scene, context.pc, {"source_wait_pc": _input_return.wait_pc,
		"parent_frame": root.id, "retired_chapter_frame": child.id, "resume_pc": child.resume_pc,
		"after_cleanup_pc": 2500, "completion_marker_written": false})
	_record("source_stack_cleanup", root.scene, child.resume_pc, {"argument_bytes": 4, "next_pc": 2500})
	_input_return.clear()
	_emit_service(root.scene, 2500, "product_chapter_return")
	var released := await _finish.retire_from_wrapper(_same_main_frame.bind(root, generation))
	if released.get("ok") != true or not _same_main_frame(root, generation):
		_hold(root.scene, 2500, "前奏诗返回时未能释放双图面和输入。")
		return
	_stage = null
	_audio.clear()
	_held_context.clear()
	_chapter_bookmarks.clear()
	_record("product_chapter_owner_released", root.scene, 2500, {"two_actual_surfaces": released.released_surfaces.size()})
	_show_chapter_picker(generation)


static func _return_owner(frames: Array[Dictionary], scene: String, epoch: String, visit: String) -> Dictionary:
	if frames.is_empty():
		return {}
	var frame: Dictionary = frames.back()
	if frame.get("epoch") != epoch or frame.get("visit_id") != visit or frame.get("scene") != scene:
		return {}
	if frames.size() == 1:
		return {"kind": "root", "frame": frame} if frame.get("kind") == "source_root" \
			and frame.get("caller_frame_id") == "" else {}
	var caller: Dictionary = frames[-2]
	if caller.get("epoch") != epoch or caller.get("visit_id") != visit \
			or caller.get("id", "").is_empty() or frame.get("caller_frame_id") != caller.get("id"):
		return {}
	return {"kind": "caller", "frame": frame, "caller": caller}


func _original_tail_next(step: Dictionary, context: Dictionary) -> Dictionary:
	if not _shell._live(step, context, "reached"):
		return {}
	var target: Dictionary = {}
	if step.kind == "dispatch" and step.get("candidates", []).size() == 1:
		target = step.candidates[0]
	elif step.kind == "action":
		target = _shell.store.next_reference(_shell.document, step.id)
	if target.get("source") != "Prelude" or target.get("scene") != context.scene:
		return {}
	var next: Dictionary = _shell.steps.get(target.get("step"), {})
	if next.is_empty():
		return {}
	return {"target": target, "origin": _shell._origin(next)}


func _consume_original_named_prefix(step: Dictionary, context: Dictionary) -> bool:
	var next := _original_tail_next(step, context)
	var plan := ChapterNamedTail.plan_prefix(_chapter_routes, step, context, _frames.back(),
		_previous_chapter_call, _original_named_progress, next.get("origin", {}))
	if plan.is_empty():
		_hold(context.scene, context.pc, "前奏诗具名场尾缺少本次原操作数或真实前导返回。")
		return false
	if plan.has("event") and not _chapter_handoff_control(step, context, plan.event):
		return false
	if not _advance(context, {"target": next.target} if step.kind == "dispatch" else {}) or _cursor != next.target:
		return false
	_original_named_progress = plan.next
	if plan.get("consumed_result", false):
		_previous_chapter_call.clear()
	if plan.kind == "operands":
		_record("named_tail_operands", context.scene, context.pc, {"source_next_pc": plan.next.expected_pc})
	return true


func _consume_original_terminal_prefix(step: Dictionary, context: Dictionary) -> bool:
	var next := _original_tail_next(step, context)
	var gate := ChapterNamedTail.terminal_prepare(_chapter_routes, step, context, _frames.back(),
		_previous_chapter_call, next.get("origin", {}))
	if gate.is_empty():
		_hold(context.scene, context.pc, "前奏诗章尾完成写入缺少本次原前导调用。")
		return false
	if not _advance(context, {"target": next.target} if step.kind == "dispatch" else {}) or _cursor != next.target:
		return false
	_original_terminal_gate = gate
	_previous_chapter_call.clear()
	_record("terminal_tail_operands", context.scene, context.pc, {"source_next_pc": gate.expected_pc})
	return true


const NamedLoopFadeCalls := {
	"02_03b.sob": {33832: 492, 34004: 492},
	"02_03e.sob": {37944: 624},
	"02_03i.sob": {34136: 33648},
	"03_02b.sob": {71160: 60576},
	"03_03a.sob": {32340: 24152},
	"03_03b.sob": {25348: 956, 25512: 956},
	"03_03f.sob": {13604: 9688},
	"03_03i.sob": {38976: 37644, 39140: 37644},
	"p01_01a.sob": {12748: 11984},
	"p01_01b.sob": {31284: 29052},
	"p01_01c.sob": {40836: 25964},
	"p02_01b.sob": {25824: 14696},
	"p02_01d.sob": {22984: 20096},
	"p03_01a.sob": {13528: 5904},
}


func _named_loop_fade(context: Dictionary, prepare_pc: int, state: Dictionary) -> Dictionary:
	if state.get("audio_fades") != ["8"]:
		return {}
	var fade: Dictionary = _audio.fades.get("8", {})
	var source: Dictionary = fade.get("source", {})
	var channel: AudioStreamPlayer = _audio.player("8")
	if (source.get("epoch") != _epoch
			or fade.get("stop_at_end") != true or not _audio.loop_request.is_empty()
			or not is_instance_valid(channel) or channel.stream == null or not channel.playing
			or channel.stream != _audio.buffers.get("8") or source.get("stream_sha256") != _audio.current_paths.get("8", "")):
		return {}
	var source_pc: int = source.get("pc", -1)
	var source_scene: String = source.get("scene", "")
	var source_sha: String = source.get("source_sha256", "")
	var same_visit: bool = (source_scene == context.scene and source_sha == context.source_sha256
		and source.get("visit_id") == _visit)
	var owner := _inherited_loop_fade
	var continued: bool = (owner.get("epoch") == _epoch and owner.get("visit_id") == _visit
		and owner.get("scene") == context.scene and owner.get("frame_id") == _frames.back().id
		and owner.get("serial") == fade.get("serial") and owner.get("channel_id") == channel.get_instance_id()
		and owner.get("stream_sha256") == source.get("stream_sha256")
		and fade.get("elapsed_ms", -1.0) >= owner.get("elapsed_ms", INF))
	if not continued and (not same_visit or NamedLoopFadeCalls.get(context.scene, {}).get(prepare_pc, -1) != source_pc):
		return {}
	var audio_row: Dictionary = _audio.lookup(source_scene, source_pc)
	var sob: PackedByteArray = _chapter_routes.source_bytes(source_scene, source_sha)
	if (audio_row.is_empty() or audio_row.operation != "se_loop_fade_out"
			or audio_row.origin_site.callee != 125572 or audio_row.origin_site.sha256 != source.raw_sha256
			or ChapterRoutes.code_sha(sob, source_pc, source_pc + 8) != source.raw_sha256):
		return {}
	var duration := int(audio_row.raw_stack[0])
	if fade.get("ms") != (1000 if duration == 0 else duration):
		return {}
	return {"serial": fade.serial, "scene_started": source_scene, "visit_started": source.visit_id,
		"pc": source_pc, "raw_sha256": source.raw_sha256,
		"channel_id": channel.get_instance_id(), "stream_sha256": source.stream_sha256,
		"duration_ms": fade.ms, "elapsed_ms": fade.elapsed_ms}


func _named_stage_can_continue(state: Dictionary, source_scene: String, target_scene: String,
		preserves_cue: bool, preserves_loop_fade: bool) -> bool:
	if state.is_empty():
		return false
	# H50/H1 keep the same chapter input owner. The press which just
	# confirmed a page may still be held when this handoff executes.
	state = state.merged({"held_input": []}, true)
	if preserves_loop_fade:
		state = state.merged({"audio_fades": []}, true)
	if not state.transition:
		return not _finish._is_busy(state)
	if not preserves_cue or not is_instance_valid(_stage) or _stage.snapshot().get("transition", {}).is_empty():
		return false
	var old: Dictionary = _shell.scene_index.get(source_scene, {})
	var following: Dictionary = _shell.scene_index.get(target_scene, {})
	if old.is_empty() or following.is_empty() or old.stage_adapter != following.stage_adapter:
		return false
	# Registration of a new scene on the same Stage leaves its live transition
	# object and clock in place. Other unfinished owners retain their own guards.
	return not _finish._is_busy(state.merged({"transition": false}, true))


func _chapter_handoff_control(step: Dictionary, context: Dictionary, normalized := {}) -> bool:
	var owner := _return_owner(_frames, context.scene, _epoch, _visit)
	var frame: Dictionary = owner.get("frame", {})
	var event: Dictionary = step.args.source_event if normalized.is_empty() else normalized
	if owner.get("kind") != "caller" or not ChapterRoutes.owns_chapter(frame, context) \
			or not _shell._live(step, context, "reached"):
		_hold(context.scene, context.pc, "前奏诗具名准备需要正在运行的章父帧。")
		return false
	if event.semantic_admission == "control_named_target_prepare":
		var state := _finish.retirement_state()
		var plan := _chapter_routes.named_prepare(event, context)
		var carries_bgm: bool = not normalized.is_empty() and normalized.get("source_named_preserves_live_bgm") == true
		var loop_fade := _named_loop_fade(context, int(context.pc), state)
		if (not _prepared_handoff.is_empty() or plan.is_empty()
				or not _named_stage_can_continue(state, context.scene, plan.get("target", ""), carries_bgm, not loop_fade.is_empty())
				or (_audio.bgm_track != 0 and not carries_bgm)):
			_record("named_prepare_rejected", context.scene, context.pc, {"has_original_target": not plan.is_empty(),
				"state": state, "bgm": _audio.bgm_track, "source_carries_bgm": carries_bgm})
			_hold(context.scene, context.pc, "前奏诗原 H50 没有可验证的目标或设备仍在运行。")
			return false
		_flags["89"] = plan.name
		_prepared_handoff = plan.merged({"frame_id": frame.id, "visit_id": _visit,
			"scene": context.scene, "source_carries_bgm": carries_bgm, "source_loop_fade": loop_fade}, true)
		_record("named_prepare", context.scene, context.pc, _prepared_handoff.duplicate(true))
		return true
	if (_prepared_handoff.get("frame_id") != frame.id or _prepared_handoff.get("visit_id") != _visit
			or _prepared_handoff.get("scene") != context.scene or _prepared_handoff.has("write_pc")
			or not _chapter_routes.parent_route_write(event, context, _prepared_handoff)):
		_hold(context.scene, context.pc, "前奏诗原 G183 写入没有配对的 H50 与父帧。")
		return false
	frame["route_state"] = 0
	_prepared_handoff["write_pc"] = context.pc
	_record("named_parent_state", context.scene, context.pc,
		{"source_global": 183, "value": frame.route_state, "frame_id": frame.id})
	return true


func _named_chapter_handoff(step: Dictionary, context: Dictionary, choice_row := -1) -> bool:
	var owner := _return_owner(_frames, context.scene, _epoch, _visit)
	if owner.get("kind") != "caller" or _frames.size() != 2 or not _shell._live(step, context, "reached"):
		_hold(context.scene, context.pc, "前奏诗原具名分派缺少活动的章父帧。")
		return false
	var handoff: Dictionary
	if ChapterNamedTail.base_at(context.scene, int(context.pc)) >= 0:
		handoff = ChapterNamedTail.handoff(_chapter_routes, step, context, owner.frame, _original_named_progress)
	else:
		handoff = _chapter_routes.named_handoff(step, context, owner.frame)
		if handoff.is_empty():
			handoff = _chapter_eye.named_handoff(self, step, context, owner.frame)
	var state := _finish.retirement_state()
	if handoff.is_empty():
		_hold(context.scene, context.pc, "原 H1 与这一调用的源目标或原字节不一致。")
		return false
	var carries_bgm: bool = _prepared_handoff.get("source_carries_bgm") == true
	var prepared_fade: Dictionary = _prepared_handoff.get("source_loop_fade", {})
	var loop_fade := _named_loop_fade(context, int(_prepared_handoff.get("at_pc", -1)), state)
	var carries_loop_fade: bool = (not loop_fade.is_empty() and loop_fade.serial == prepared_fade.get("serial")
		and loop_fade.channel_id == prepared_fade.get("channel_id") and loop_fade.elapsed_ms >= prepared_fade.get("elapsed_ms"))
	if (not _named_stage_can_continue(state, context.scene, handoff.target.scene, carries_bgm, carries_loop_fade)
			or (_audio.bgm_track != 0 and not carries_bgm)
			or _prepared_handoff.get("frame_id") != owner.frame.id or _prepared_handoff.get("visit_id") != _visit
			or _prepared_handoff.get("dispatch_pc") != context.pc or _prepared_handoff.get("target") != handoff.target.scene
			or _prepared_handoff.get("write_pc") != handoff.tail.get("source_G183_derived_write_pc")
			or _flags.get("89") != handoff.name or owner.frame.get("route_state") != 0):
		_hold(context.scene, context.pc, "原具名分派没有经核验的目标或章尾设备仍在运行。")
		return false
	var target: Dictionary = handoff.target
	var source_adapter: Dictionary = _shell.scene_index[context.scene]
	var target_adapter: Dictionary = _shell.scene_index[target.scene]
	var changes_adapter: bool = source_adapter.stage_adapter != target_adapter.stage_adapter
	if changes_adapter and not ChapterStageHandoff.supports(context, target, _stage, target_adapter.stage_adapter):
		_hold(context.scene, context.pc, "原具名分派需要交接当前图面到另一种舞台。")
		return false
	var tail: Dictionary = handoff.tail
	_completed = {"ok": true, "scene": context.scene, "step": context.step, "raw_sha256": context.raw_sha256,
		"epoch": _epoch, "visit_id": _visit, "operation_id": context.operation_id, "target": target}
	var actual := _shell.route(step.id, context, _completed)
	_completed.clear()
	if actual.get("ok") != true or actual.get("cross_scene") != true or actual.get("target") != target:
		_hold(context.scene, context.pc, "前奏诗原分派没有认可这一后继。")
		return false
	var original_stage: Control = _stage
	var stage_before: Dictionary = original_stage.snapshot()
	var next_scene := _shell.register(target.scene)
	if next_scene.get("ok") != true or next_scene.get("entry") != target.step \
			or next_scene.get("source_sha256") != tail.target_source_sha256:
		_hold(context.scene, context.pc, "前奏诗目标场加载失败。")
		return false
	if changes_adapter:
		var replacement := _shell.new_candidate_stage()
		if not ChapterStageHandoff.prepare(original_stage, replacement, _canvas) \
				or not _finish.replace_stage(replacement):
			if is_instance_valid(replacement):
				replacement.queue_free()
			_hold(context.scene, context.pc, "前奏诗目标舞台无法接收当前两面和原画布。")
			return false
		_stage = replacement
		_fit_stage()
		original_stage.hide()
		_stage.show()
		original_stage.queue_free()
	elif not _stage.configure(_source_root.path_join(target_adapter.stage_program.file),
			_source_root.path_join(_shell.registry.mapping.file), ""):
		_hold(context.scene, context.pc, "前奏诗目标舞台加载失败。")
		return false
	var stage_after: Dictionary = _stage.snapshot()
	if (stage_after.front != stage_before.front or stage_after.spare != stage_before.spare
			or stage_after.get("transition", {}) != stage_before.get("transition", {})):
		_hold(context.scene, context.pc, "前奏诗原具名转场失去了活动图面。")
		return false
	_record("named_handoff", context.scene, context.pc, {"target": target.duplicate(true),
		"frame_id": owner.frame.id, "caller_frame_id": owner.caller.id, "stage_id": _stage.get_instance_id(),
		"previous_stage_id": original_stage.get_instance_id(), "stage_adapter_changed": changes_adapter,
		"source_stage_adapter": source_adapter.stage_adapter, "target_stage_adapter": target_adapter.stage_adapter,
		"audio_id": _audio.get_instance_id(), "source_retired_lexical_return": tail.RET_on_return_pc,
		"unchanged_pages": true, "physical_audio": state.audio_playing, "choice_row": choice_row,
		"carried_transition": stage_after.get("transition", {}).duplicate(true), "carried_loop_fade": loop_fade})
	var flow_receipt := {}
	if _product_chapters and not get_signal_connection_list(&"flow_named_handoff").is_empty():
		var prepare_pc: int = int(_prepared_handoff.at_pc)
		var ret_pc: int = int(tail.RET_on_return_pc)
		var source: PackedByteArray = _chapter_routes.source_bytes(context.scene, context.source_sha256)
		flow_receipt = {"source": "Prelude", "authority": "actual_named_handoff",
			"from": "Prelude:" + str(context.scene), "to": "Prelude:" + str(target.scene),
			"epoch": _epoch, "from_visit": _visit, "frame_id": owner.frame.id,
			"prepare_pc": prepare_pc, "dispatch_pc": int(context.pc), "return_pc": ret_pc, "destination_pc": 0,
			"source_sha256": context.source_sha256, "target_source_sha256": next_scene.source_sha256,
			"window_sha256": ChapterRoutes.code_sha(source, prepare_pc - 40, ret_pc + 4)}
	_next_visit()
	owner.frame["scene"] = target.scene
	if carries_loop_fade:
		_inherited_loop_fade = loop_fade.merged({"epoch": _epoch, "visit_id": _visit,
			"scene": target.scene, "frame_id": owner.frame.id}, true)
	owner.frame["source_entry_edge"] = {"scene": context.scene, "target_scene": target.scene,
		"H50_pc": int(_prepared_handoff.at_pc), "H1_pc": int(context.pc), "completion_pc": int(tail.RET_on_return_pc)}
	if choice_row >= 0:
		owner.frame.source_entry_edge["choice_row"] = choice_row
	_held_context.clear()
	_prepared_handoff.clear()
	_chapter_eye.clear_state()
	_cursor = target
	if not flow_receipt.is_empty():
		flow_receipt["to_visit"] = _visit
		flow_named_handoff.emit(flow_receipt)
	return true


func _return_from_chapter(step: Dictionary, context: Dictionary, generation: int) -> void:
	var owner := _return_owner(_frames, context.scene, _epoch, _visit)
	var marker: Dictionary = _trace.back()
	var frame: Dictionary = owner.get("frame", {})
	var verified := _chapter_routes.normal_return(step, context, frame, marker)
	if _product_chapters and ChapterNamedTail.end_pc(context.scene) == int(context.pc) - 12:
		verified = ChapterNamedTail.terminal_return(_chapter_routes, step, context, frame, marker)
	var main := FileAccess.get_file_as_bytes(_source_root.path_join(SOBS).path_join("main.sob"))
	if owner.get("kind") != "caller" or _frames.size() != 2 or verified.is_empty() \
			or _flags.get(str(int(verified.flag))) != verified.value or not _verify("reached", context, step) \
			or ChapterRoutes.code_sha(main, 2492, 2500) != "a68772f92f49c77f125f035a7984b54950e202d414b05068930d0d6d37c5112a" \
			or ChapterRoutes.code_sha(main, 2568, 2576) != MAIN_WRAPPER_OWNER_SHA:
		_hold(context.scene, context.pc, "前奏诗章尾没有与实际父帧配对的完成标记。")
		return
	var child: Dictionary = _frames.pop_back()
	var root: Dictionary = owner.caller
	_record("return", context.scene, context.pc, {"parent": root.scene, "resume_pc": child.resume_pc,
		"retired_frame_id": child.id, "caller_frame_id": root.id, "source_tail_pc": verified.marker.pc})
	_record("source_stack_cleanup", root.scene, child.resume_pc,
		{"argument_bytes": child.argument_bytes, "next_pc": 2500, "caller_frame_id": root.id})
	var completion := _completion_pair(marker, context, child, root, 2500)
	await _interlude_host.after_chapter(self, root, generation, main, completion)


func _return_to_source_caller(step: Dictionary, context: Dictionary) -> void:
	if not _shell._live(step, context, "reached"):
		_hold(context.scene, context.pc, "前奏诗原返回没有同一访问的原位凭证。")
		return
	var owner := _return_owner(_frames, context.scene, _epoch, _visit)
	if owner.get("kind") == "root":
		_hold(context.scene, context.pc, "前奏诗根入口需要独立的原终止处理。")
		return
	var event: Dictionary = step.get("prelude_source", {})
	var args: Dictionary = step.get("args", {})
	var marker: Dictionary = _trace.back()
	if owner.is_empty() or _frames.size() != 3 or context.scene != SCENE or context.pc != 32768 \
			or step.get("resolver") != "prelude.source_parent_return" or args.get("return_kind") != "normal_scene_return" \
			or event.get("kind") != "source_return" or event.get("requires_completed_source_tail") != 32756 \
			or context.raw_sha256 != _contract.sites.buru01["32768"].sha256 or _flags.get("63") != 1 \
			or marker.kind != "source_global_write" or marker.scene != SCENE or marker.pc != 32756 \
			or marker.epoch != _epoch or marker.visit_id != _visit or marker.details != {"flag": 63, "value": 1}:
		_hold(context.scene, context.pc, "前奏诗原返回没有已完成场尾及配对父帧。")
		return
	var child: Dictionary = owner.frame
	var wrapper: Dictionary = owner.caller
	var root: Dictionary = _frames[0]
	if child.kind != "H0" or child.call_pc != 436 or child.resume_pc != 452 or child.argument_bytes != 4 \
			or wrapper.kind != "local" or wrapper.scene != "main.sob" or wrapper.call_pc != event.parent_call_pc \
			or wrapper.call_pc != 1060 or wrapper.resume_pc != 1068 or event.parent_resume_pc != 1084 \
			or _return_owner([root], "main.sob", _epoch, _visit).get("kind") != "root" \
			or wrapper.caller_frame_id != root.id:
		_hold(context.scene, context.pc, "前奏诗父帧与原 MAIN 调用链不一致。")
		return
	# @452 pops the name argument from the returned H0; @460 is a no-op.
	# The wrapper remains live at its next source service, without releasing the original parent.
	var main_path := _source_root.path_join(SOBS).path_join("main.sob")
	var main := FileAccess.get_file_as_bytes(main_path)
	var cleanup: Dictionary = _contract.sites.main["452"]
	var at: int = int(cleanup.file_offset)
	if _digest(main) != cleanup.source_sha256 or _digest(main.slice(at, at + 12)) != MAIN_WRAPPER_TAIL_SHA \
			or _digest(main.slice(at + 12, at + 20)) != MAIN_WRAPPER_OWNER_SHA:
		_hold(context.scene, context.pc, "前奏诗原父回口字节校验失败。")
		return
	# _held_context aliases the reached child context until the wrapper takes over.
	var completion := _completion_pair(marker, context, child, wrapper, 1084, 532)
	_frames.pop_back()
	_record("return", SCENE, context.pc, {"parent": wrapper.scene, "resume_pc": child.resume_pc,
		"source_tail_pc": marker.pc, "G63": _flags["63"], "operation_id": context.operation_id,
		"retired_frame_id": child.id, "caller_frame_id": wrapper.id})
	_cursor = {"source": "Prelude", "scene": wrapper.scene, "step": "prelude:main.sob:wrapper:464", "pc": 464}
	_held_context.clear()
	_record("source_stack_cleanup", wrapper.scene, child.resume_pc, {"argument_bytes": child.argument_bytes,
		"nop_pc": 460, "next_pc": 464, "caller_frame_id": wrapper.id})
	_record("source_service_pending", wrapper.scene, 464, {"library_pc": 132360,
		"raw_sha256": MAIN_WRAPPER_OWNER_SHA, "caller_frame_id": wrapper.id})
	await _resume_wrapped_main(wrapper, _generation, main, completion.marker, completion.returned)


func _completion_pair(marker: Dictionary, context: Dictionary, frame: Dictionary, caller: Dictionary,
		main_resume_pc: int, wrapper_return_pc := -1) -> Dictionary:
	var write: Dictionary = marker.details.duplicate()
	write.merge({"source": "Prelude", "scene": marker.scene, "pc": marker.pc,
		"epoch": marker.epoch, "visit_id": marker.visit_id, "frame_id": frame.id})
	return {"marker": write, "returned": {"source": "Prelude", "scene": context.scene,
		"return_pc": context.pc, "main_resume_pc": main_resume_pc, "wrapper_return_pc": wrapper_return_pc,
		"frame_id": frame.id, "caller_frame_id": caller.id, "epoch": context.epoch, "visit_id": context.visit_id}}


func _commit_prelude_terminal(marker: Dictionary, returned: Dictionary) -> bool:
	if (not _active or marker.get("epoch") != _epoch or marker.get("visit_id") != _visit
			or _frames.is_empty() or _frames.back().scene != "main.sob"):
		return false
	var original := _chapter_routes.terminal_progress(marker, returned)
	var key := str(original.get("flag", -1))
	if original.is_empty() or not PreludeCompletion.is_terminal(key, _flags.get(key)):
		return false
	if not _persistable_source_progress.has(key):
		_persistable_source_progress[key] = int(original.value)
		opening_completed.emit()
	return true


func _handle_external(step: Dictionary, context: Dictionary) -> bool:
	var dispatch := _shell.plan_external(step.id, context)
	if not dispatch.get("ok"):
		_hold(context.scene, context.pc, "前奏诗系统调用无法验证。")
		return false
	match int(context.pc):
		8:
			_audio.clear_body_reservation()
			_flags["134"] = 0
			_flags["135"] = 0
			_flags["136"] = [0, 0]
			_flags["141"] = []
			_flags["141"].resize(12)
			_flags["141"].fill(0)
			if _flags["177"] == 0:
				_flags["90"] = 0
				_flags["92"] = 0
		32:
			var raw: Dictionary = dispatch["source_event"]
			_section = str(raw.push_order[0].get("value", ""))
		956, 32348:
			if not _window_hidden(dispatch.source_event, context):
				return false
		32532:
			if not await _window_fade(dispatch.source_event, context):
				return false
		32684:
			if not await _dispatch_audio(dispatch.source_event, context):
				return false
		_:
			_hold(context.scene, context.pc, "前奏诗系统调用尚无实际执行宿主。")
			return false
	var receipt := dispatch.duplicate(true)
	receipt["completed"] = true
	_external = receipt
	_record("external_owner_complete", context.scene, context.pc, {"owner": dispatch.owner, "method": dispatch.method})
	return _advance(context, {"external_owner_receipt": receipt})


func _show_unwaited_source_page(step: Dictionary, context: Dictionary, generation: int) -> bool:
	var body := SixGate.body(step)
	var line: Dictionary = body.get("text", {})
	var source := _chapter_routes.source_bytes(context.scene, context.source_sha256)
	if (not ChapterRoutes.owns_chapter(_frames.back(), context) or not _shell._live(step, context, "reached")
			or step.id != "prelude:p01_01c.sob:text:3964:0" or context.pc != 3968
			or context.raw_sha256 != "4d69829c33ca1ad507d561ae522c74c88838e6ca4b5c63014836f9a23c1e4172"
			or ChapterRoutes.code_sha(source, 3960, 3992) != "223b1b91e85f2b5ea9f31d27834848fe59b8135c0b9b3831a2e8b21ee2a70c40"
			or step.get("wait") != "none" or not _page.is_empty() or line.has("wait")
			or line.get("must_not_insert_manual_wait") != true or line.get("source_voice_exact", null) != ""):
		_hold(context.scene, context.pc, "此前奏诗无等待原正文没有同一处确证的打印条件。")
		return false
	var flow_ref := _cursor.duplicate(true)
	var caption := _translated_page(context.scene, step)
	if caption.is_empty():
		_hold(context.scene, context.pc, "前奏诗无等待正文无法核对。")
		return false
	_flags["99"] = 1
	_dialogue.modulate.a = 1.0
	_dialogue.show()
	var visible_text := ScriptTextFormat.visible_text("Prelude", caption.text, caption.speaker, "Prelude:" + context.scene, step.id)
	_message.text = visible_text
	source_state_changed.emit({"kind": "line", "source": "Prelude", "scene": context.scene, "step": step.id,
		"epoch": _epoch, "visit_id": _visit, "reference": flow_ref.duplicate(true),
		"prelude_operation": context.operation_id, "prelude_no_wait": true, "line": caption.duplicate(true)})
	if not ChapterUnwaited._owned(self, context, step, generation):
		return false
	_message.visible_characters = -1
	_record("print_without_wait", context.scene, context.pc, {"native": 455, "next_raw_pc": 3992,
		"next_display_pc": 4268, "next_wait_pc": 4300, "operation_id": context.operation_id})
	# The two frames allow one draw without introducing a source input wait.
	var tree := get_tree()
	await tree.process_frame
	await tree.process_frame
	while ChapterUnwaited._owned(self, context, step, generation) and _paused:
		await tree.process_frame
	if (not ChapterUnwaited._owned(self, context, step, generation) or _message.text != visible_text
			or not _dialogue.is_visible_in_tree() or _message.visible_characters != -1):
		return false
	if not _advance(context):
		return false
	if _product_chapters:
		flow_line_read.emit(flow_ref, caption.merged({"epoch": context.epoch, "visit_id": context.visit_id}), {})
	return true


func _translated_page(scene: String, step: Dictionary) -> Dictionary:
	if not step.get("id") is String or not step.get("text") is String:
		return {}
	var row := Manuscript.line("Prelude", scene, step.id)
	if row.is_empty() or row.text.is_empty() or not Manuscript.legacy_matches(row, step.text, step.get("speaker", "")):
		return {}
	return {"text": row.text, "speaker": row.speaker}


func _show_source_page(step: Dictionary, context: Dictionary) -> void:
	var line := SixGate.body(step)
	if line.is_empty():
		_hold(context.scene, context.pc, "前奏诗原正文或输入等待无法验证。")
		return
	var where: Dictionary = line.text
	if not where.get("wait") is Dictionary or not _source_word(where.wait.get("pc")):
		_hold(context.scene, context.pc, "前奏诗原正文缺少可核对的等待位置。")
		return
	var display := _translated_page(context.scene, step)
	if display.is_empty():
		_hold(context.scene, context.pc, "前奏诗正文无法核对。" + Manuscript.last_error)
		return
	var caption: String = display.text
	var expected_voice: String = where.get("source_voice_exact", where.translation.get("voice", ""))
	var wait_pc: int = int(where.wait.pc)
	var sound: Dictionary = _audio.start_body(line, _audio_context(context))
	if not sound.get("ok"):
		_hold(context.scene, context.pc, "前奏诗原声调用未完成：" + str(sound.get("status")))
		return
	if sound.get("G134_clear_at_sound_gate") == true:
		_flags["134"] = 0
	_voice = _audio.player("5")
	var voice := {"voice": expected_voice, "status": "no_original_voice", "physical_slot": 5}
	for receipt: Dictionary in sound.get("source_receipts", []):
		if receipt.physical_slot != 5:
			continue
		voice.status = receipt.status
		if receipt.status == "playing" and is_instance_valid(_voice):
			voice["source_original_sha256"] = receipt.source_media_sha256
			voice["duration_s"] = _voice.stream.get_length()
	_flags["99"] = 1
	_dialogue.modulate.a = 1.0
	_dialogue.show()
	_page = {"step": step.id, "text": caption, "speaker": display.speaker, "wait_pc": wait_pc, "operation_id": context.operation_id,
		"epoch": _epoch, "visit_id": _visit, "pc": context.pc, "voice": voice,
		"flow_printed_frame": Engine.get_frames_drawn()}
	_record("print", context.scene, context.pc, {"native": 455, "at_wait": wait_pc, "voice": voice,
		"body_audio": sound, "operation_id": context.operation_id})
	source_state_changed.emit({"kind": "line", "source": "Prelude", "scene": context.scene, "step": step.id,
		"epoch": _epoch, "visit_id": _visit, "reference": _cursor.duplicate(true), "prelude_operation": context.operation_id,
		"prelude_wait_pc": wait_pc, "line": {"speaker": display.speaker, "text": caption}})


func _audio_context(context: Dictionary) -> Dictionary:
	return context.merged({"G134": _flags["134"], "G176": _flags["176"], "G177": _flags["177"], "G185": _flags["185"],
		"G186": _flags["186"], "voice_enabled": _voice_enabled, "sound_enabled": true,
		"bgm_enabled": true, "skip_held": false, "se_gain_db": 0.0, "voice_gain_db": 0.0,
		"bgm_gain_db": 0.0, "voice_role_enabled": _audio_roles})


func _dispatch_audio(event: Dictionary, context: Dictionary) -> bool:
	var result: Dictionary = await _audio.dispatch(event, func() -> Dictionary:
		if not _active or context.operation_id != _held_context.get("operation_id"):
			return {}
		var state := _audio_context(context)
		if event.get("callee", {}).get("value") == 126232:
			state["source_se_h552_edge"] = _chapter_eye._sample_edge(context)
		return state)
	if not _active or context.operation_id != _held_context.get("operation_id"):
		return false
	if not result.get("ok"):
		_hold(context.scene, context.pc, "前奏诗此处原声仍未接通：" + str(result.get("status")))
		return false
	if result.get("status") == "source_G134_reserved":
		_flags["134"] = result.G134_value
	if result.has("track"):
		_flags["176"] = int(result.track)
	_record("audio_complete", context.scene, context.pc, result)
	_note_chapter_call_return(event, context)
	return true


func _set_source_global(event: Dictionary, context: Dictionary) -> bool:
	var raw: Dictionary = event.get("source_site", {})
	var flag: Variant = event.get("flag")
	var per_scene := {
		"p01_01a.sob": [9, 10], "p01_01b.sob": [11, 25],
		"p01_01c.sob": [12, 22], "p01_01d.sob": [13, 14],
		"p02_01a.sob": [15, 16, 17, 23], "p03_01a.sob": [24],
	}
	var allowed: Array = per_scene.get(context.scene, []).duplicate()
	var admission: String = event.get("semantic_admission", "")
	if _product_chapters and context.pc == 96:
		var first_entry_flag: int = {"02_01a.sob": 6, "03_01a.sob": 7, "p04_01a.sob": 5}.get(context.scene, -1)
		if first_entry_flag == flag and event.get("raw_value_u32") == 1 and _flags.get(str(first_entry_flag)) == 0:
			allowed.append(first_entry_flag)
	if admission == "raw_write_reachable_only_on_actual_source_path" and _verified_chapter_entry_write(event, context):
		admission = "direct_source_write"
	if _product_chapters:
		var literal := ChapterStateOperands.chapter_write(event, context, _frames.back(), _chapter_routes)
		if not literal.is_empty():
			allowed.append(literal.flag)
			admission = "direct_source_write"
	allowed.append_array([63, 93] if context.scene == SCENE else [93])
	var terminal := _chapter_routes.terminal_write_allowed(event, context, _frames.back())
	var original_long_terminal: bool = _product_chapters and ChapterNamedTail.end_pc(context.scene) == context.pc
	if original_long_terminal:
		terminal = ChapterNamedTail.terminal_write(_chapter_routes, event, context, _frames.back(), _original_terminal_gate)
		if not terminal:
			_hold(context.scene, context.pc, "前奏诗原完成值缺少本次章尾调用。")
			return false
		admission = "direct_source_write"
	if (raw.get("sha256") != context.raw_sha256 or event.get("pc") != context.pc
			or admission != "direct_source_write" or event.get("value_relocation") != null
			or not _source_word(event.get("raw_value_u32")) or not _source_word(flag)
			or (int(flag) not in allowed and not terminal)):
		_hold(context.scene, context.pc, "此原全局变量写入没有当前场的原位支持。")
		return false
	var name := str(int(flag))
	_flags[name] = int(event.raw_value_u32)
	if original_long_terminal:
		_original_terminal_gate.clear()
	_record("source_global_write", context.scene, context.pc, {"flag": int(event.flag), "value": _flags[name]})
	return true


func _verified_chapter_entry_write(event: Dictionary, context: Dictionary) -> bool:
	if not _product_chapters or context.scene != "03_01a.sob" or not ChapterRoutes.owns_chapter(_frames.back(), context):
		return false
	var writes := {
		96: [7, 1, "99a3b1520ad8792be4f1118d6ac5bcaf082e667fb5e268cb9018e10bd779a1ea"],
		308: [93, 53, "c169b892e8a23b2e6837fdabeb6a7420d6b917978cb55ed3893655c3e3f4052c"],
		4372: [93, 0, "9b109ceb02fe352b5b324474448a8af15f30b48e7f62972eaf722264c1fc528b"],
	}
	var expected: Array = writes.get(context.pc, [])
	if expected.is_empty() or event.get("flag") != expected[0] or event.get("raw_value_u32") != expected[1] \
			or context.raw_sha256 != expected[2]:
		return false
	var source := _chapter_routes.source_bytes(context.scene, context.source_sha256)
	return ChapterRoutes.code_sha(source, int(context.pc), int(context.pc) + 12) == expected[2]


func _window_hidden(event: Dictionary, context: Dictionary) -> bool:
	var args: Array = event.get("push_order", [])
	if args.size() != 2 or args[0].get("value") != 0 or args[1].get("value") != 0:
		_hold(context.scene, context.pc, "正文窗口原设定不在本候选的确证范围。")
		return false
	_dialogue.hide()
	_flags["99"] = 0
	_record("message_window_visibility", context.scene, context.pc, {"visible": _dialogue.visible, "source_args": args})
	return not _dialogue.visible


func _chapter_timed_wait(event: Dictionary, context: Dictionary, row: Dictionary) -> bool:
	var library := FileAccess.get_file_as_bytes(_source_root.path_join(SOBS).path_join("func_lib.sob"))
	var source := _chapter_routes.source_bytes(context.scene, context.source_sha256)
	var arguments: Array = event.get("push_order", [])
	var parameters: Dictionary = row.get("args", {})
	var ms: Variant = parameters.get("duration_ms")
	var additional_inputs: Variant = parameters.get("check_input")
	if (row.get("method") != "source_timed_input_wait" or row.get("raw_sha256") != context.raw_sha256
			or row.get("scene") != context.scene or row.get("pc") != context.pc or arguments.size() != 2
			or not _source_word(ms) or int(ms) not in [500, 1000, 3000] or not _source_word(additional_inputs)
			or int(additional_inputs) not in [0, 1] or arguments[0].get("value") != ms
			or arguments[1].get("value") != additional_inputs
			or ChapterRoutes.code_sha(source, int(context.pc), int(context.pc) + 8) != context.raw_sha256
			or ChapterRoutes.code_sha(library, 109788, 110196)
				!= "b701f33ef41c9f5b2ee7c431c2c6cf8cd7c3d3418cf83eb1ce8e2690cd3e54b9"):
		_hold(context.scene, context.pc, "前奏诗原计时等待不在这次的源指令内。")
		return false
	var fast: bool = _flags["177"] != 0 or _flags["185"] != 0 or _flags["186"] != 0
	var elapsed := 0.0
	var frames := 0
	var cause := "source_fast_flag" if fast else "timer0_elapsed"
	var generation := _generation
	if not fast:
		while elapsed <= float(ms):
			await get_tree().process_frame
			if generation != _generation or not _active or _held_context != context:
				return false
			if _paused:
				continue
			elapsed += get_process_delta_time() * 1000.0
			frames += 1
			if _chapter_eye._sample_edge(context).just_pressed:
				cause = "product_H552_cancel_edge"
				break
	_record("source_timed_wait", context.scene, context.pc, {"library_pc": 109788,
		"required_ms": int(ms), "active_ms": elapsed, "yielded_frames": frames, "cause": cause,
		"extra_native_H539_H566_input_mapping": "unverified" if additional_inputs != 0 else "not_requested"})
	return true


func _window_fade(event: Dictionary, context: Dictionary) -> bool:
	var args: Array = event.get("push_order", [])
	if (args.size() != 3 or args[0].get("value") != 0 or args[2].get("value") != 1
			or not _source_word(args[1].get("value")) or args[1].value <= 0
			or args[1].value > 1500
			or ChapterRoutes.code_sha(_original_library_bytes(), 30216, 32680) != "c65a70bc0d4871ea180812c69812cd97c3fead3b7d8a75a7627b96a37d63bebd"):
		_hold(context.scene, context.pc, "正文窗口原过渡时间或模式未获证实。")
		return false
	var duration_ms := int(args[1].value)
	var duration := float(duration_ms) / 1000.0
	var generation := _generation
	var elapsed := 0.0
	while elapsed < duration and generation == _generation:
		await get_tree().process_frame
		if not _paused:
			elapsed += get_process_delta_time()
			_dialogue.modulate.a = maxf(0.0, 1.0 - elapsed / duration)
	if generation != _generation:
		return false
	_dialogue.hide()
	_flags["99"] = 0
	_record("message_window_fade", context.scene, context.pc, {"visible": _dialogue.visible,
		"original_duration_ms": duration_ms, "active_duration_s": elapsed})
	return true


func _make_context(step: Dictionary) -> Dictionary:
	_seq += 1
	var args: Dictionary = step.get("args", {})
	var origin: Dictionary
	if step.kind == "return" and (args.has("source_return_site") or args.has("raw_return")):
		var envelope: Dictionary = args.get("source_return_site", args.get("raw_return", {}))
		var site: Dictionary = envelope.get("site", envelope)
		origin = {"pc": site.get("pc", -1), "raw_sha256": site.get("sha256", site.get("raw_sha256", ""))}
	else:
		origin = _shell._origin(step)
	var context := {"source": "Prelude", "scene": _cursor.scene, "step": step.id, "pc": int(origin.pc),
		"raw_sha256": origin.raw_sha256, "source_sha256": _shell.scene_index[_cursor.scene].source_sha256,
		"epoch": _epoch, "visit_id": _visit, "operation_id": "%s/%d" % [_epoch, _seq],
		"candidate_mode": true, "flags": _flags.duplicate(true), "normal_effects": true}
	context["source_reach"] = {"authority": "actual_source_control", "pc": context.pc, "raw_sha256": context.raw_sha256,
		"source_sha256": context.source_sha256, "epoch": _epoch, "visit_id": _visit, "operation_id": context.operation_id}
	if not _frames.is_empty() and ChapterRoutes.owns_chapter(_frames.back(), context):
		var frame: Dictionary = _frames.back()
		var custody: Dictionary = frame.get("source_entry_edge", {})
		if custody.is_empty() and EntryHistory.main_entry_target(frame, _chapter_routes):
			custody = {"target_scene": context.scene, "scene": "main.sob",
				"call_pc": 2476, "chapter_selection": frame.chapter_row}
		if custody.get("target_scene") == context.scene:
			context["source_entry"] = custody.merged({"authority": "actual_source_control",
				"epoch": _epoch, "visit_id": _visit, "frame_id": frame.id})
	context["H8_6_0_enabled"] = _actual_effects_enabled
	return context


func _advance(context: Dictionary, fields := {}) -> bool:
	var completion := {"ok": true, "scene": context.scene, "step": context.step, "raw_sha256": context.raw_sha256,
		"epoch": _epoch, "visit_id": _visit, "operation_id": context.operation_id}
	completion.merge(fields, true)
	_completed = completion
	var result := _shell.route(context.step, context, completion)
	_completed = {}
	_external = {}
	if not result.get("ok") or result.get("cross_scene"):
		_hold(context.scene, context.pc, "此原步没有可验证的同场后继。")
		return false
	_cursor = result.target
	return true


func _verify(kind: String, value: Dictionary, step: Dictionary) -> bool:
	if not _active or _frames.is_empty() or _frames.back().scene != _cursor.get("scene") \
			or step.get("id") != _cursor.get("step") or value.get("epoch") != _epoch or value.get("visit_id") != _visit:
		return false
	match kind:
		"reached":
			return value == _held_context
		"completion":
			return not _completed.is_empty() and value == _completed
		"external_completion":
			return not _external.is_empty() and value == _external
	return false


func _frame(kind: String, scene: String, call_pc: int, resume_pc: int, argument_bytes := 0) -> Dictionary:
	var caller: Dictionary = _frames.back() if not _frames.is_empty() else {}
	return {"kind": kind, "scene": scene, "call_pc": call_pc, "resume_pc": resume_pc,
		"source": "Prelude",
		"id": "%s/frame/%d" % [_epoch, _trace.size()], "epoch": _epoch, "visit_id": _visit,
		"caller_frame_id": caller.get("id", ""), "argument_bytes": argument_bytes}


func _record(kind: String, scene: String, pc: int, extra := {}) -> void:
	var label := scene.trim_suffix(".sob")
	var origin: Dictionary = _contract.get("sites", {}).get(label, {}).get(str(pc), {})
	_trace.append({"kind": kind, "source": "Prelude", "scene": scene, "pc": int(pc), "origin": origin,
		"frames": _frames.size(), "epoch": _epoch, "visit_id": _visit, "details": extra,
		"observed_ms": Time.get_ticks_msec()})


func _hold(scene: String, pc: int, reason: String) -> void:
	_record("held", scene, pc, {"reason": reason})
	source_state_changed.emit({"kind": "blocked", "source": "Prelude", "scene": scene,
		"step": "prelude/hold/%d" % pc, "epoch": _epoch, "visit_id": _visit, "reason": reason,
		"prelude_preflight": {"reason": reason, "status": "original_service_unbound", "pc": pc}})


func _source_word(value: Variant) -> bool:
	return (value is int or value is float) and is_finite(float(value)) and floorf(float(value)) == float(value) and value >= 0


func _digest(raw: PackedByteArray) -> String:
	var hash := HashingContext.new()
	hash.start(HashingContext.HASH_SHA256)
	hash.update(raw)
	return hash.finish().hex_encode()
