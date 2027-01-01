extends RefCounted

signal session_started(session: RefCounted, state: Dictionary)

const Gesture := preload("res://formal/cinema_gesture.gd")
const Settings := preload("res://formal/main_opening_player_settings.gd")
const AudioContext := preload("res://formal/ot_audio_reference_context.gd")
const EffectContext := preload("res://formal/ot_effect_reference_context.gd")
const ANIMATION_STEP := "OT:s00_00.sob@SOB_CODE:756:opening_movie"
const PARENT_STEPS := ["g08:ot_s00_00:bgm[0]", "ot-approx:s00_00.sob:536",
	"ot-approx:s00_00.sob:576", ANIMATION_STEP]
const SESSION_PATH := "res://formal/session.gd"
const CATALOG_PATH := "res://formal/presentation_catalog.gd"
const PREPARE_PATH := "res://formal/main_opening_preparation.gd"
const PRESENTATION_PATH := "res://formal/presentation.gd"

# Godot 4.7.2 leaks a loader reference when a threaded script is the
# first to preload a non-script resource. Cache the small shaders here.
# Navigation preloads the same scene while Player starts. Hold a main-thread
# reference first so the two loader requests cannot wait on each other.
const SPEECH_LOG_SCENE := "res://formal/ui/speech_log.tscn"
const STARTUP_SPEECH_LOG := preload(SPEECH_LOG_SCENE)
const STARTUP_SHADERS := [
	preload("res://ot_transition_basics.gdshader"),
	preload("res://ot_transition_approx.gdshader"),
	preload("res://ot_transition_rule.gdshader"),
	preload("res://ot_transition_rows.gdshader"),
	preload("res://ot_transition_cross_candidate.gdshader"),
	preload("res://formal/otr_effect_approx.gdshader"),
	preload("res://formal/otr_06a_haze_preview.gdshader"),
	preload("res://formal/ot_mirror_steam.gdshader"),
	preload("res://fast/clip.gdshader"),
	preload("res://formal/np_r10_wave.gdshader"),
	preload("res://fast/chart.gdshader"),
	preload("res://gallery/album.gdshader"),
	preload("res://formal/ui/ending/photo.gdshader"),
	preload("res://r40/reading/reader.gdshader"),
	preload("res://r40/reading/choice.gdshader"),
]

const Witness := preload("res://formal/main_opening_stage_witness.gd")
var _visual_worker: Thread
var _catalog_worker: Thread
var _early_catalog: RefCounted
var _catalog_started := false
var _session_worker: Thread
var _preparing := false
var _discard := false
var _restart := false
var _session_failed := false
var _early_session: RefCounted
var _witness: RefCounted
var _speech_log_scene: PackedScene
var _pending: Dictionary
var _scripts: Dictionary
var _session: RefCounted
var _stage: CanvasLayer
var _presentation: Control
var _current: Dictionary
var _trusted_progress: Dictionary
var _entry: Dictionary
var _receipt: Dictionary
var _handoff_ready := false
var _cinema_token: Variant = null
var _action_token: Variant = null
var _cinema_skip_sent := false
var _held: Dictionary
var _cinema_gestures: Dictionary
var _playback: Dictionary
var _reference_audio: Dictionary
var _audio := AudioContext.new()
var _effects := EffectContext.new()


static func save_root_absent(save_root: String) -> bool:
	var user_root := DirAccess.open("user://")
	var save_name := save_root.get_file()
	if user_root == null or user_root.dir_exists(save_name) or user_root.file_exists(save_name):
		return false
	user_root.include_hidden = true
	if user_root.list_dir_begin() != OK:
		return false
	var name := user_root.get_next()
	while not name.is_empty() and name.nocasecmp_to(save_name) != 0:
		name = user_root.get_next()
	user_root.list_dir_end()
	return name.is_empty()


# An existing, empty directory is a separate proof. Reject links and hidden
# content, and re-check after the opening animation before adopting progress.
static func blank_save_directory(save_root: String) -> bool:
	if preload("res://formal/progress_domain.gd").directory_status(save_root) != "directory":
		return false
	var directory := DirAccess.open(save_root)
	if directory == null:
		return false
	directory.include_hidden = true
	directory.include_navigational = false
	if directory.list_dir_begin() != OK:
		return false
	var blank := directory.get_next().is_empty()
	directory.list_dir_end()
	return blank


func request_resources() -> void:
	for path in [Witness.PROGRAM, SESSION_PATH, PREPARE_PATH, CATALOG_PATH, PRESENTATION_PATH]:
		if ResourceLoader.load_threaded_request(path, "Script", false) == OK:
			_pending[path] = true
	if ResourceLoader.load_threaded_request(SPEECH_LOG_SCENE, "PackedScene", false) == OK:
		_pending[SPEECH_LOG_SCENE] = true


func _take_resource(path: String) -> Resource:
	var resource := ResourceLoader.load_threaded_get(path)
	# Player can still be loading while the opening is being cancelled.
	if path == SPEECH_LOG_SCENE:
		_speech_log_scene = resource
	return resource


func poll_resources() -> bool:
	for path: String in _pending.keys():
		if ResourceLoader.load_threaded_get_status(path) == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
			continue
		_pending.erase(path)
		var script := _take_resource(path) as Script
		if script != null and script.can_instantiate():
			_scripts[path] = script
	_poll_early()
	return _pending.is_empty() and not _discard and not _restart and (not _preparing or (_session_worker == null and _visual_worker == null and _catalog_worker == null))


func prepare_full_title(tree: SceneTree, root: String) -> RefCounted:
	if OS.has_feature("nothreads") or _preparing or _discard or active() or ready_to_handoff() \
			or not _scripts.has(PREPARE_PATH) or not _scripts.has(SESSION_PATH):
		return null
	var work: RefCounted = _scripts[PREPARE_PATH].new()
	work.prepare_title(tree, root, _scripts[SESSION_PATH])
	return work


func prepare_early() -> void:
	if _discard:
		_restart = true
		return
	_preparing = true
	if not OS.has_feature("nothreads"):
		_witness = Witness.new()
		_visual_worker = Thread.new()
		var root := preload("res://formal/data_paths.gd").root().simplify_path()
		if _visual_worker.start(_witness.prepare_opening.bind(root)) != OK:
			_visual_worker = null
			_witness = null


func cancel_early() -> void:
	_discard = true
	_restart = false
	_preparing = false
	_poll_early()


func _prepare_session(script: Script) -> RefCounted:
	var prepared: RefCounted = script.new()
	return prepared if prepared.prepare_shared_data() else null


func _poll_early() -> void:
	if _catalog_worker != null and not _catalog_worker.is_alive():
		_early_catalog = _catalog_worker.wait_to_finish()
		_catalog_worker = null
	if _visual_worker != null and not _visual_worker.is_alive():
		_visual_worker.wait_to_finish()
		_visual_worker = null
	if _session_worker != null and not _session_worker.is_alive():
		_early_session = _session_worker.wait_to_finish()
		_session_worker = null
		if _early_session == null:
			_session_failed = true
	if _discard:
		if _visual_worker == null and _session_worker == null and _catalog_worker == null:
			var restart := _restart
			_clear_early()
			if restart:
				prepare_early()
		return
	if not _preparing or OS.has_feature("nothreads"):
		return
	if not _catalog_started and _scripts.has(CATALOG_PATH):
		_catalog_started = true
		_catalog_worker = Thread.new()
		var root := preload("res://formal/data_paths.gd").root().simplify_path()
		if _catalog_worker.start(Callable(_scripts[CATALOG_PATH], "prepare_private").bind(root)) != OK:
			_catalog_worker = null
	if _session_worker == null and _early_session == null and not _session_failed and _scripts.has(SESSION_PATH):
		_session_worker = Thread.new()
		if _session_worker.start(_prepare_session.bind(_scripts[SESSION_PATH])) != OK:
			_session_worker = null
			_early_session = null
			_session_failed = true


func _clear_early() -> void:
	_witness = null
	_catalog_started = false
	_early_catalog = null
	_early_session = null
	_session_failed = false
	_discard = false
	_restart = false
	_preparing = false


func _join_early() -> void:
	if _catalog_worker != null:
		_catalog_worker.wait_to_finish()
		_catalog_worker = null
	if _visual_worker != null:
		_visual_worker.wait_to_finish()
		_visual_worker = null
	if _session_worker != null:
		_session_worker.wait_to_finish()
		_session_worker = null
	_clear_early()


func begin(tree: SceneTree, data_root: String, proof: Dictionary, config: ConfigFile,
		config_loaded: bool, tint: Color) -> bool:
	if not _scripts.has(SESSION_PATH) or not _scripts.has(PRESENTATION_PATH):
		return false
	var preparation: Script = _scripts[PRESENTATION_PATH]
	var session_script: Script = _scripts[SESSION_PATH]
	var warm = _witness
	if warm != null:
		warm.supply_catalog(_early_catalog)
	_session = _early_session if _early_session != null else session_script.new()
	_clear_early()
	_presentation = preparation.new()
	_stage = CanvasLayer.new()
	_stage.name = "FormalOpeningStage"
	_stage.layer = -1
	tree.root.add_child(_stage)
	_stage.add_child(_presentation)
	_presentation.set_anchors_and_offsets_preset(Control.PRESET_TOP_LEFT)
	_presentation.size = Vector2(1280, 960)
	_presentation.modulate = tint
	_presentation.clear_presentation()
	var ready: bool = _presentation.prepare_main_opening(data_root, warm) if _presentation.get_method_argument_count("prepare_main_opening") == 2 else _presentation.prepare_main_opening(data_root)
	if not ready:
		_discard_stage()
		return false

	_playback = Settings.PLAYBACK_DEFAULTS.duplicate()
	if config_loaded:
		Settings.load_playback(config, _playback)
	_reference_audio = Settings.reference_audio(config, config_loaded)
	var modifier: Variant = null
	if config.has_section_key(AudioContext.SECTION, "app_EB8") or config.has_section_key("ot_source_se", "app_EB8"):
		modifier = _reference_audio.app_EB8
	if Settings.configure_reference_effects(_effects, config, modifier):
		_reference_audio["app_EB8"] = _effects.configuration().app_EB8
	var reference_audio_enabled := _audio.configure(_reference_audio)
	_session.set_ot_chapter_settings(_playback.duplicate())
	_session.set_reference_audio_configured(reference_audio_enabled)
	_presentation.set_reference_audio_mode(reference_audio_enabled)
	_session.entered.connect(_capture_entry)
	_presentation.completed.connect(_completed)
	var first: Dictionary = _session.try_boot_main_opening(proof.get("progress", {}))
	if first.is_empty():
		_discard_stage()
		return false
	_trusted_progress = proof.duplicate(true)
	session_started.emit(_session, first.duplicate(true))
	_publish(first)
	return true


func active() -> bool:
	return _session != null


func ready_to_handoff() -> bool:
	return _handoff_ready


func first_opening_media_ready() -> bool:
	if _presentation == null:
		return false
	var movie = _presentation._movie
	if (movie == null or not movie._op_mode or 5308 not in movie._op_stages or movie._op_pcs.size() > 1
			or movie._background.texture == null or movie._bgm.stream == null
			or not movie._bgm.playing or not movie._background.is_visible_in_tree()):
		return false
	var service: Dictionary = _presentation._catalog.fresh_ot_opening_service()
	var steps: Array = service.get("steps", [])
	return not steps.is_empty() and steps[0].get("bgm") \
		== "res://media/b6/b6fd5c81463f6537d2b82b26a7249914be4df7806fe010f2f6c4bacbed5406a3.ogg"


func take_handoff() -> Dictionary:
	if not _handoff_ready:
		return {}
	_disconnect()
	var scripts := preload("res://formal/main_opening_script_cache.gd").new()
	_session.set_meta(&"_opening_script_cache", scripts)
	scripts.start(_stage.get_tree())
	var data := {"session": _session, "stage": _stage, "presentation": _presentation,
		"state": _session.current(), "receipt": _receipt, "entry": _entry,
		"progress_proof": _trusted_progress,
		"held": _held, "cinema_gestures": _cinema_gestures,
		"audio_context": _audio, "effects_context": _effects}
	_session = null
	_stage = null
	_presentation = null
	_handoff_ready = false
	return data


func cancel() -> void:
	_join_early()
	for path: String in _pending:
		_take_resource(path)
	_pending.clear()
	if _session == null:
		return
	_session.cancel_main_opening(str(_current.get("epoch", "")))
	_discard_stage()


func focus_changed(focused: bool) -> void:
	if focused:
		_audio.focus_gained()
		_effects.focus_gained()
	else:
		_audio.focus_lost()
		_effects.focus_lost()
		_clear_gestures()


func clear_input() -> void:
	_audio.clear_input()
	_effects.clear_input()
	_clear_gestures()


func _clear_gestures() -> void:
	_held.clear()
	for gesture: String in _cinema_gestures:
		_cinema_gestures[gesture] = {}


func joy_connection_changed(device: int, connected: bool) -> void:
	if not connected:
		Gesture.clear_joypad(_held, device)
		Gesture.clear_joypad(_cinema_gestures, device)


func consume_input(event: InputEvent) -> bool:
	_audio.observe(event)
	_effects.observe(event)
	var gesture := Gesture.physical_key(event)
	if gesture.is_empty():
		return active()
	if event.is_pressed():
		if not event.is_echo() and not _held.has(gesture):
			_held[gesture] = true
			if _cinema_token != null:
				var right: bool = event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_RIGHT
				var intent := "player_skip" if right else ""
				if not right and Gesture.is_confirm(event) and _presentation.cinematic_confirmation_ready():
					intent = "confirm"
				_cinema_gestures[gesture] = {"token": _cinema_token, "intent": intent}
			else:
				_cinema_gestures.erase(gesture)
	else:
		_held.erase(gesture)
		var pressed: Dictionary = _cinema_gestures.get(gesture, {})
		_cinema_gestures.erase(gesture)
		if not event.is_canceled() and _cinema_token != null and pressed.get("token") == _cinema_token:
			if pressed.get("intent") == "player_skip" and not _cinema_skip_sent:
				_cinema_skip_sent = _presentation.skip_movie("player_skip")
			elif pressed.get("intent") == "confirm" and _presentation.cinematic_confirmation_ready():
				_presentation.skip_movie("confirm")
	return active()


func _capture_entry(reference: Dictionary, runtime: Dictionary) -> void:
	_entry = {"reference": reference.duplicate(true),
		"bookmark": {"runtime": runtime.duplicate(true), "presentation": _presentation.snapshot(), "product": "main"}}


func _publish(state: Dictionary) -> void:
	_current = state
	var reference: Dictionary = state.get("reference", {}).duplicate(false)
	for field: String in ["source", "scene", "step", "epoch", "visit_id"]:
		if state.has(field) and not reference.has(field):
			reference[field] = state[field]
	if state.get("kind") != "action" or reference.get("source") != "OT" or reference.get("scene") != "s00_00.sob" \
			or reference.get("visit_id") != "1" or reference.get("step") not in PARENT_STEPS:
		_handoff_ready = true
		return
	var action: Dictionary = state.get("action", state).duplicate(false)
	for field: String in ["operation_id", "epoch", "visit_id"]:
		if state.has(field) and not action.has(field):
			action[field] = state[field]
	_action_token = state.get("token")
	if reference.get("step") == ANIMATION_STEP:
		# A legacy parent has to run under the original full media admission.
		if not action.get("args", {}).has("source_opening_fresh_epoch"):
			_handoff_ready = true
			return
		action["args"] = Settings.animation_arguments(action.get("args", {}), _playback)
		_cinema_token = _action_token
		_cinema_skip_sent = false
		for gesture: String in _held:
			if not _cinema_gestures.has(gesture):
				_cinema_gestures[gesture] = {}
	_presentation.run_action(reference, action, _action_token, _reference_context)


func _completed(token: Variant, receipt: Dictionary) -> void:
	if token != _action_token or _handoff_ready:
		return
	_action_token = null
	if token == _cinema_token:
		_cinema_token = null
		_receipt = {"token": token, "result": receipt.duplicate(true)}
		_handoff_ready = true
		return
	var following: Dictionary = _session.complete(str(token), receipt)
	if following.get("token") == token:
		_receipt = {"token": token, "result": receipt.duplicate(true)}
		_handoff_ready = true
		return
	_publish(following)


func _reference_context() -> Dictionary:
	var result := _audio.sample(_session.reference_audio_words())
	var effects := _effects.sample(true, false)
	if not effects.is_empty():
		result["effects_reference"] = effects
	Settings.append_audio(result, effects, _reference_audio)
	return result


func _disconnect() -> void:
	if _session.entered.is_connected(_capture_entry):
		_session.entered.disconnect(_capture_entry)
	if _presentation.completed.is_connected(_completed):
		_presentation.completed.disconnect(_completed)


func _discard_stage() -> void:
	_disconnect()
	_presentation.cancel_main_opening_preparation()
	_stage.queue_free()
	_session = null
	_stage = null
	_presentation = null
	_action_token = null
	_cinema_token = null
	_current = {}
	_entry = {}
	_receipt = {}
	_handoff_ready = false
