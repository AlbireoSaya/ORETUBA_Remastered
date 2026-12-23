extends Node
## Prelude original MAIN and source cursor as owned by a real common Player visit.

signal source_state_changed(state: Dictionary)
signal opening_completed

const Catalog := preload("res://formal/presentation_catalog.gd")
const Pictures := preload("res://formal/prelude_original_pictures.gd")
const Shell := preload("res://prelude_full_flow_shell.gd")
const Audio := preload("res://formal/prelude_audio_runtime.gd")
const Finish := preload("res://formal/prelude_finish_lifecycle.gd")
const LogoTrack := preload("res://formal/prelude_logo_track.gd")
const FinishViews := preload("res://formal/prelude_title_logo_views.gd")
const TitleOwner := preload("res://formal/prelude_title_owner.gd")
const PRODUCT := "prelude-intake"
const OPENING_CONTRACT_SHA := "c862882d5154f55c04ae62eb6ea6cf08c3c06a0cd1c3e5df5830a16849c32116"
const AUDIO_BINDINGS_SHA := "8bb446fc117c428edc0deb04c467fcae6d2f66003ef8160ed685490bc3866480"
const SCENE := "buru01.sob"
const SOBS := "small/解包/SCRIPT"
const REGISTRY := "resource-review/full-flow-shell-next/registry.json"
const MAIN_WRAPPER_TAIL_SHA := "55d96ad4500256d843472a2caf3088701e44bb89a646373dee7f6085e8619e9c"
const MAIN_WRAPPER_OWNER_SHA := "29699858702468a64bf1f09bcbacbf376a4c4a444aa7c48733ae0b517b78222a"
const FINISH_VIEWS_SHA := "5e8d9c56e533492c6613d2066463e6b3017016b247e5b526f82709e3b90f768a"
const FINISH_LAYOUT_SHA := "b72061c9c9b6e6169797a7446e839ead52f60e3c1617994122cbfb18c80e8317"
const FINISH_AUDIO_SHA := "62f7298a3daff3f787e40c3dafc5761256aacef72b5961603e4cdf545ba03a07"
const FIRST_CHAPTER := "p01_01a.sob"

var _catalog: RefCounted
var _pictures := Pictures.new()
var _shell := Shell.new()
var _defaults := {}
var _contract := {}
var _frames: Array[Dictionary] = []
var _flags := {}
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
var _chapter_prefix := false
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


func begin(source_root: String, data_root: String, opening_root: String, canvas: CanvasLayer,
		dialogue: RichTextLabel, profile: Dictionary, allowed: Dictionary) -> void:
	if _active or allowed.get("origin") != "common_title_product_button" or allowed.get("existing_story") != false:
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
	_voice_enabled = allowed.get("voice_enabled", true) == true
	_chapter_prefix = false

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
	_record("branch_G63", "main.sob", 1040, {"value": _flags["63"], "target": 1052 if _flags["63"] == 0 else 1084})
	if _flags["63"] != 0:
		await _run_logo_and_title(generation)
		return

	_frames.append(_frame("local", "main.sob", 1060, 1068, 4))
	_record("call", "main.sob", 1060, {"child": "main.sob", "local_target": 8, "argument": "BURU01",
		"resume_pc": 1068, "after_caller_cleanup_pc": 1084})
	_frames.append(_frame("H0", "advinit.sob", 44, 60))
	_record("call", "main.sob", 44, {"child": "advinit.sob", "resume_pc": 60})
	if not await _adv_init(canvas, dialogue, generation):
		return
	_frames.pop_back()
	_record("return", "advinit.sob", 5148, {"parent": "main.sob", "resume_pc": 60,
		"completion": "Godot_stage_text_and_voice_channels_bound"})
	_frames.append(_frame("H0", SCENE, 436, 452, 4))
	_record("call", "main.sob", 436, {"child": SCENE, "entry_pc": 0, "resume_pc": 452})
	_record("jump", SCENE, 0, {"target_pc": 8})
	_cursor = {"source": "Prelude", "scene": SCENE, "step": _shell.document.entry}
	await _pump(generation)


func confirm(operation_id: String, dialogue: RichTextLabel) -> bool:
	if not _active or _paused or _page.is_empty() or operation_id != _page.operation_id \
			or dialogue == null or not dialogue.is_visible_in_tree() or dialogue.visible_characters >= 0 \
			or dialogue.text != _page.text or _page.epoch != _epoch or _page.visit_id != _visit:
		return false
	var generation := _generation
	var page := _page.duplicate(true)
	var line: Dictionary = _shell.steps[page.step]
	var audio_end: Dictionary = _audio.finish_body(line.prelude_source, _audio_context(_held_context))
	if not audio_end.get("ok"):
		_hold(_cursor.scene, page.pc, "前奏诗此页的原声等待已失去当前宿主。")
		return false
	_page.clear()
	var wait_pc: int = page.wait_pc
	_wait_result = {"epoch": _epoch, "visit_id": _visit, "result": 0, "owner": page.operation_id, "wait_pc": wait_pc}
	if _flags.get("134") is String:
		_flags["134"] = 0
	var guard: Dictionary = line.prelude_source.text.guard
	_record("wait_complete", _cursor.scene, wait_pc, {"library_pc": 12268, "value": 0,
		"input": "actual_shared_text_confirm", "branch_pc": guard.branch.pc,
		"next_pc": guard.normal_next_pc, "operation_id": page.operation_id})
	if not _advance(_held_context, {"source_result": 0}):
		return false
	await _pump(generation)
	return true


func close() -> void:
	_active = false
	_generation += 1
	_page.clear()
	_held_context.clear()
	_completed.clear()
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
	if is_instance_valid(_audio):
		_audio.set_paused(paused)
		_audio.process_mode = Node.PROCESS_MODE_DISABLED if paused else Node.PROCESS_MODE_INHERIT
	if is_instance_valid(_stage):
		_stage.process_mode = Node.PROCESS_MODE_DISABLED if paused else Node.PROCESS_MODE_INHERIT
	if is_instance_valid(_service_panel):
		_service_panel.process_mode = Node.PROCESS_MODE_DISABLED if paused else Node.PROCESS_MODE_INHERIT


func observe_finish_input(event: InputEvent) -> void:
	if is_instance_valid(_finish):
		_finish.observe(event)


func _read_source_contract() -> bool:
	var path := _opening_root.path_join("prelude-opening.json")
	if FileAccess.get_sha256(path) != OPENING_CONTRACT_SHA:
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
	for key: String in ["93", "99", "104", "176"]:
		var decl_table: int = 12 + raw.decode_u32(4)
		var declaration_at: int = decl_table + int(key) * 10
		if raw.decode_u32(declaration_at + 6) != 4:
			return false
		_defaults[key] = raw.decode_u32(8 + raw.decode_u32(declaration_at + 2))
	return true


func _game_init(canvas: CanvasLayer, dialogue: RichTextLabel, profile: Dictionary) -> bool:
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
	var compiled: bool = _catalog.get("error") == "" and _pictures.configure(_data_root, _catalog) \
		and _shell.configure(_source_root, _source_root.path_join(REGISTRY), _verify)
	var registered := _shell.register(SCENE) if compiled else {}
	var binary_ready: bool = compiled and registered.get("ok") == true \
		and registered.get("source_sha256") == _contract.sites.buru01["0"].source_sha256
	_record("binary_validation", "gameinit.sob", 288, {"original_native": 55,
		"validated_script_catalog_and_runtime": binary_ready, "source_result": 0 if binary_ready else 1,
		"source_next_branch": 416 if binary_ready else 324})
	if not binary_ready:
		_hold("gameinit.sob", 360, "前奏诗原始脚本、图像库或舞台文件校验失败。")
		return false
	_flags = _defaults.duplicate(true)
	var stored: Dictionary = profile.get("prelude_source", {})
	for key: String in ["2", "3", "4", "5", "6", "7", "8", "63", "64", "65", "66"]:
		var value: Variant = stored.get(key)
		if _source_word(value):
			_flags[key] = int(value)
	_record("initialized_runtime", "gameinit.sob", 5944, {"source_declaration_flags": _flags.duplicate(true)})
	return true


func _adv_init(canvas: CanvasLayer, dialogue: RichTextLabel, generation: int) -> bool:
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
	if not _finish.adopt(_stage, _dialogue, _audio):
		_hold("advinit.sob", 2460, "前奏诗实际图面无法归属到这一章。")
		return false
	_audio_roles.clear()
	for role: int in _audio.roles.values():
		_audio_roles[role] = true
	_record("message_windows_bound", "advinit.sob", 2460,
		{"textbox": str(dialogue.get_path()), "source_skin": "common_player_widget", "hidden_until_source_H455": true})
	await get_tree().process_frame
	return generation == _generation and _active and _stage.displays.size() == 2


func _fit_stage() -> void:
	if is_instance_valid(_stage):
		_stage.size = get_viewport().get_visible_rect().size
	if is_instance_valid(_service_panel):
		var actual := get_viewport().get_visible_rect().size
		var scale_value := minf(actual.x / 800.0, actual.y / 600.0)
		_service_panel.scale = Vector2.ONE * scale_value
		_service_panel.position = (actual - Vector2(800, 600) * scale_value) * 0.5


func _prepare_audio() -> bool:
	if is_instance_valid(_audio):
		return true
	_audio = Audio.new()
	add_child(_audio)
	var scoped := _finish_root.path_join("prelude-finish-audio-bindings.json")
	var use_finish := FileAccess.get_sha256(scoped) == FINISH_AUDIO_SHA
	var binding := scoped if use_finish else _opening_root.path_join("prelude-buru01-audio-bindings.json")
	return (_audio.configure(_opening_root.path_join("audio-program.jsonl"), "", _opening_root.path_join("voice-roles.json"))
		and _audio.bind_formal_approved(binding, FINISH_AUDIO_SHA if use_finish else AUDIO_BINDINGS_SHA,
			_data_root.path_join("media"), _resolve_audio))


func _resolve_audio(uri: String) -> String:
	var resolved: String = _catalog.physical_path(uri)
	if not resolved.is_empty():
		return resolved
	var leaf := uri.get_file()
	var sha := leaf.get_basename()
	if uri != "res://media/%s/%s.ogg" % [sha.left(2), sha] or sha.length() != 64 or not sha.is_valid_hex_number(false):
		return ""
	return _finish_root.path_join("media").path_join(sha.left(2)).path_join(leaf)


func _same_main_frame(frame: Dictionary, generation: int) -> bool:
	return (_active and generation == _generation and not _frames.is_empty()
		and _frames.back() == frame and frame.visit_id == _visit)


func _next_visit() -> void:
	_visit_number += 1
	_visit = "%s/%d" % [_epoch, _visit_number]


func _resume_wrapped_main(wrapper: Dictionary, generation: int, main: PackedByteArray) -> void:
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
	opening_completed.emit()
	await _run_logo_and_title(generation)


func _emit_service(scene: String, pc: int, phase: String) -> void:
	_cursor = {"source": "Prelude", "scene": scene, "pc": pc, "step": "prelude:%s:%d" % [scene, pc]}
	source_state_changed.emit({"kind": "prelude_service", "source": "Prelude", "scene": scene,
		"epoch": _epoch, "visit_id": _visit, "step": _cursor.step, "prelude_phase": phase})


func _setup_finish_views() -> bool:
	var layout := _finish_root.path_join("source-readback-r01.json")
	if FileAccess.get_sha256(layout) != FINISH_LAYOUT_SHA:
		return false
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(layout))
	if not data is Dictionary or data.get("titles", []).size() != 2:
		return false
	_finish_layouts = data.titles
	return _finish_views.configure(_catalog, _finish_root.path_join("source-admission.json"),
		FINISH_VIEWS_SHA, _attest_service)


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
	if (FileAccess.get_sha256(logo_source) != FinishViews.LOGO or not _setup_finish_views()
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
	if FileAccess.get_sha256(title_path) != hash:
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
	await _enter_selected_chapter(next, generation)


func _enter_selected_chapter(plan: Dictionary, generation: int) -> void:
	var chapter: String = plan.chapter
	var selected: Dictionary = _shell.register(chapter)
	if selected.get("ok") != true:
		_hold("main.sob", 2360, "前奏诗原章节名没有可加载的正式场。")
		return
	_record("chapter_prepared", "main.sob", 2360, {"source_row": plan.chapter_row, "child": chapter})
	_flags["82"] = 0
	_flags["89"] = chapter
	_next_visit()
	_frames.append(_frame("H0", "advinit.sob", 2416, 2432, 4))
	_record("call", "main.sob", 2416, {"child": "advinit.sob", "resume_pc": 2432})
	if not await _adv_init(_canvas, _message, generation):
		return
	_frames.pop_back()
	_record("return", "advinit.sob", 5148, {"parent": "main.sob", "resume_pc": 2432})
	_frames.append(_frame("H0", chapter, 2476, 2492, 4))
	_record("call", "main.sob", 2476, {"child": chapter, "resume_pc": 2492, "after_cleanup_pc": 2500})
	_cursor = {"source": "Prelude", "scene": chapter, "step": selected.entry}
	_chapter_prefix = chapter == FIRST_CHAPTER
	await _pump(generation)


func _p01_first_controls(step: Dictionary, context: Dictionary) -> bool:
	var event: Dictionary = step.args.source_event
	var callee: Variant = event.get("callee", {}).get("value")
	if not _shell._live(step, context, "reached"):
		return false
	match int(context.pc):
		8:
			if callee != 131136:
				return false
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
			if callee != 110196:
				return false
			_section = str(event.push_order[0].value)
		104:
			if callee != 29544 or not _window_hidden(event, context):
				return false
	_record("chapter_prefix_control", context.scene, context.pc, {"library_pc": callee, "section": _section})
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
		match step.kind:
			"line":
				_show_source_page(step, context)
				return
			"branch":
				var original_wait: Variant = step.get("args", {}).get("origin", {}).get("pc")
				if step.get("resolver") != "prelude.native_wait_result" or _wait_result.get("result") != 0 \
						or _wait_result.get("wait_pc") != original_wait or _wait_result.get("epoch") != _epoch or _wait_result.get("visit_id") != _visit:
					_hold(context.scene, pc, "前奏诗原条件未收到这一页的帮助函数返回。")
					return
				_wait_result.clear()
				if not _advance(context, {"case_id": "zero", "source_result": 0}):
					return
			"action":
				if _chapter_prefix and context.scene == FIRST_CHAPTER and pc in [8, 32, 104]:
					if not _p01_first_controls(step, context) or not _advance(context):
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
					if not _set_source_global(step.args.source_event, context) or not _advance(context):
						return
				else:
					var stage_event := await _pictures.dispatch_stage(_shell, _stage, step.id, context)
					if generation != _generation or not _active:
						return
					if not stage_event.get("ok"):
						_hold(context.scene, pc, "原舞台或动作等待仍未接通：" + str(stage_event.get("reason", "")))
						return
					_record("stage_complete", context.scene, pc, {"result": stage_event})
					if not _advance(context):
						return
			"jump":
				if not _advance(context):
					return
			"return":
				await _return_to_source_caller(step, context)
				return
			_:
				_hold(context.scene, pc, "该原控制入口仍需要相应的宿主。")
				return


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
	await _resume_wrapped_main(wrapper, _generation, main)


func _handle_external(step: Dictionary, context: Dictionary) -> bool:
	var dispatch := _shell.plan_external(step.id, context)
	if not dispatch.get("ok"):
		_hold(context.scene, context.pc, "前奏诗系统调用无法验证。")
		return false
	match int(context.pc):
		8:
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


func _show_source_page(step: Dictionary, context: Dictionary) -> void:
	var line: Dictionary = step.prelude_source
	var where: Dictionary = line.text
	var caption: String = step.get("text", "")
	var expected_voice: String = where.get("source_voice_exact", where.translation.get("voice", ""))
	var wait_pc: int = int(where.wait.pc)
	var sound: Dictionary = _audio.start_body(line, _audio_context(context))
	if not sound.get("ok"):
		_hold(context.scene, context.pc, "前奏诗原声调用未完成：" + str(sound.get("status")))
		return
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
	_page = {"step": step.id, "text": caption, "wait_pc": wait_pc, "operation_id": context.operation_id,
		"epoch": _epoch, "visit_id": _visit, "pc": context.pc, "voice": voice}
	_record("print", context.scene, context.pc, {"native": 455, "at_wait": wait_pc, "voice": voice,
		"body_audio": sound, "operation_id": context.operation_id})
	source_state_changed.emit({"kind": "line", "source": "Prelude", "scene": context.scene, "step": step.id,
		"epoch": _epoch, "visit_id": _visit, "reference": _cursor.duplicate(true), "prelude_operation": context.operation_id,
		"prelude_wait_pc": wait_pc, "line": {"speaker": step.get("speaker", ""), "text": caption}})


func _audio_context(context: Dictionary) -> Dictionary:
	return context.merged({"G176": _flags["176"], "G177": _flags["177"], "G185": _flags["185"],
		"G186": _flags["186"], "voice_enabled": _voice_enabled, "sound_enabled": true,
		"bgm_enabled": true, "skip_held": false, "se_gain_db": 0.0, "voice_gain_db": 0.0,
		"bgm_gain_db": 0.0, "voice_role_enabled": _audio_roles})


func _dispatch_audio(event: Dictionary, context: Dictionary) -> bool:
	var result: Dictionary = await _audio.dispatch(event, func() -> Dictionary:
		if not _active or context.operation_id != _held_context.get("operation_id"):
			return {}
		return _audio_context(context))
	if not _active or context.operation_id != _held_context.get("operation_id"):
		return false
	if not result.get("ok"):
		_hold(context.scene, context.pc, "前奏诗此处原声仍未接通：" + str(result.get("status")))
		return false
	if result.get("status") == "source_G134_reserved":
		_flags["134"] = event.resolved_string
	if result.has("track"):
		_flags["176"] = int(result.track)
	_record("audio_complete", context.scene, context.pc, result)
	return true


func _set_source_global(event: Dictionary, context: Dictionary) -> bool:
	var raw: Dictionary = event.get("source_site", {})
	var flag: Variant = event.get("flag")
	if (raw.get("sha256") != context.raw_sha256 or event.get("pc") != context.pc
			or event.get("semantic_admission") != "direct_source_write" or event.get("value_relocation") != null
			or not _source_word(event.get("raw_value_u32")) or not _source_word(flag) or int(flag) not in [63, 93]):
		_hold(context.scene, context.pc, "此原全局变量写入没有当前场的原位支持。")
		return false
	var name := str(int(flag))
	_flags[name] = int(event.raw_value_u32)
	_record("source_global_write", context.scene, context.pc, {"flag": int(event.flag), "value": _flags[name]})
	return true


func _window_hidden(event: Dictionary, context: Dictionary) -> bool:
	var args: Array = event.get("push_order", [])
	if args.size() != 2 or args[0].get("value") != 0 or args[1].get("value") != 0:
		_hold(context.scene, context.pc, "正文窗口原设定不在本候选的确证范围。")
		return false
	_dialogue.hide()
	_flags["99"] = 0
	_record("message_window_visibility", context.scene, context.pc, {"visible": _dialogue.visible, "source_args": args})
	return not _dialogue.visible


func _window_fade(event: Dictionary, context: Dictionary) -> bool:
	var args: Array = event.get("push_order", [])
	if args.size() != 3 or args[0].get("value") != 0 or args[1].get("value") != 350 or args[2].get("value") != 1:
		_hold(context.scene, context.pc, "正文窗口原过渡时间或模式未获证实。")
		return false
	var generation := _generation
	var elapsed := 0.0
	while elapsed < 0.350 and generation == _generation:
		await get_tree().process_frame
		if not _paused:
			elapsed += get_process_delta_time()
			_dialogue.modulate.a = maxf(0.0, 1.0 - elapsed / 0.350)
	if generation != _generation:
		return false
	_dialogue.hide()
	_flags["99"] = 0
	_record("message_window_fade", context.scene, context.pc, {"visible": _dialogue.visible, "active_duration_s": elapsed})
	return true


func _make_context(step: Dictionary) -> Dictionary:
	_seq += 1
	var origin: Dictionary = _shell._origin(step)
	var context := {"source": "Prelude", "scene": _cursor.scene, "step": step.id, "pc": int(origin.pc),
		"raw_sha256": origin.raw_sha256, "source_sha256": _shell.scene_index[_cursor.scene].source_sha256,
		"epoch": _epoch, "visit_id": _visit, "operation_id": "%s/%d" % [_epoch, _seq],
		"candidate_mode": true, "flags": _flags.duplicate(true), "normal_effects": true}
	context["source_reach"] = {"authority": "actual_source_control", "pc": context.pc, "raw_sha256": context.raw_sha256,
		"source_sha256": context.source_sha256, "epoch": _epoch, "visit_id": _visit, "operation_id": context.operation_id}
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
		"frames": _frames.size(), "epoch": _epoch, "visit_id": _visit, "details": extra})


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
