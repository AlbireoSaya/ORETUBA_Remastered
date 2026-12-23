extends Control

const PreludeMoviePlay := preload("res://formal/prelude_main_movieplay.gd")

const OTAVoicedChoice := preload("res://formal/ota_voiced_choice.gd")

signal ready_to_play
signal state_changed(state: Dictionary)
signal presentation_completed(receipt: Dictionary)
signal ota_choice_cancelled(reference: Dictionary)

const DataPaths := preload("res://formal/data_paths.gd")
const Eye14A := preload("res://formal/ot_eyecatch_14a.gd")
const PreludeOpening := preload("res://formal/prelude_opening.gd")
const PreludeCompletion := preload("res://formal/prelude_completion_profile.gd")
const PreludeDirectoryCheckpoint := preload("res://formal/prelude_directory_checkpoint.gd")
const ChapterAVRestore := preload("res://formal/chapter_av_restore.gd")
const Storage := preload("res://formal/player_storage.gd")
const SlotProgress := preload("res://formal/slot_progress.gd")
const SlotCarry := preload("res://formal/ot_saved_kobato_carry.gd")
const Session := preload("res://formal/session.gd")
const Presentation := preload("res://formal/presentation.gd")
const RefEffectContext := preload("res://formal/ot_effect_reference_context.gd")
const OtrAudioReferenceProjection=preload("res://formal/otr_audio_reference_projection.gd")
const RefAudioContext := preload("res://formal/ot_audio_reference_context.gd")
const Navigation := preload("res://formal/navigation.gd")
const FlowProgress := preload("res://formal/flow_product_progress.gd")
const FlowSourceEntry := preload("res://formal/flow_source_entry.gd")
const PreludeGate := preload("res://formal/prelude_six_chapter_gate.gd")
const PreludeFlowStorage := preload("res://formal/prelude_flow_storage.gd")
const FLOW_DIRECTORY := "chapter-directory-r01.json"
const FLOW_DIRECTORY_SHA := "e242a19207434d7c1301edac433d6e765d7dffb6824b372c6a4763aece8942f3"
const FLOW_DIAGNOSTICS := "--flow-product-diagnostics"
const ChapterDialogue := preload("res://formal/player_chapter_dialogue.gd")
const ChapterAudio := preload("res://formal/presentation_audio_ot.gd")
const PlayerToolbar := preload("res://formal/player_toolbar.gd")
const NPReaderLayout := preload("res://formal/np_reader_layout.gd")
const NPLegacyOrdinaryVisual := preload("res://formal/np_legacy_ordinary_visual.gd")
const OTG850 := preload("res://formal/ot_g850.gd")
const OTIndependentSE := preload("res://formal/ot_g850_independent_se.gd")
const OTAChapterAudio := preload("res://formal/side_ota_chapter_audio.gd")
const OTABodyFormat := preload("res://formal/ota_body_format.gd")
const SETTINGS_PATH := "user://settings.cfg"
const NP_SETTINGS_SECTION := "np_r10"
# NP system.arc/ipl._bp initializes the NP settings independently of the OT profile.
const NP_ORIGINAL_DEFAULTS := {
	"effects_enabled": true,      # 16-bit global +0x64, FILE +0x047f..0x0487
	"ask_read_skip": true,        # 16-bit global +0x68, FILE +0x0491..0x0499
	"voice_enabled": true,       # master/individual enables initialized on, master mute off
	"voice_wait_enabled": false,  # 16-bit global +0x24, FILE +0x02d7..0x02de
}
const NP_SETTINGS_LABELS := {
	"voice_enabled": "角色语音",
	"voice_wait_enabled": "已读页等待语音",
	"effects_enabled": "演出效果",
	"ask_read_skip": "已读章节跳过确认",
}
const SAVE_SCHEMA := "wingless-formal-slot/1"
const PROFILE_SCHEMA := "wingless-formal-profile/1"
const PROFILE_KEY := "profile"
const CREDITS_ORIGINAL := "original"
const CREDITS_SUBTITLED := "subtitled_mp4"
const CHARS_PER_SECOND := 50.0
const SLOT_COUNT := 6
const PROFILE_WRITE_INTERVAL := 90
const OT_PLAYBACK_DEFAULTS := {
	"h9_0_0": 0, "h9_0_6": 1, "h9_0_13": 1,
	"h9_1_0": 0, "h9_1_1": 30, "h9_1_2": 1, "h9_1_3": 30, "h9_1_7": 1000,
	"h9_3_2": 1, "h9_3_4": 1, "h9_4_0": 1, "h9_4_1": 0,
	"voice_group12_enabled": true, "voice_group12_volume": 256,
}

@onready var _title: Control = $Title
@onready var _products: VBoxContainer = $Title/Card/Products
@onready var _title_status: Label = $Title/Card/Status
@onready var _story: Control = $Story
@onready var _toolbar: Control = $Story/Toolbar
@onready var _save_button: Button = $Story/Toolbar/Save
@onready var _dialogue: Control = $Story/Dialogue
@onready var _speaker: Label = $Story/Dialogue/Speaker
@onready var _message: RichTextLabel = $Story/Dialogue/Message
@onready var _next: Button = $Story/Dialogue/Next
@onready var _replay: Button = $Story/Dialogue/Replay
@onready var _choice: Control = $Story/Choice
@onready var _choice_rows: VBoxContainer = $Story/Choice/Scroll/Rows
@onready var _status: Control = $Story/Status
@onready var _status_heading: Label = $Story/Status/Heading
@onready var _status_note: Label = $Story/Status/Note
@onready var _return: Button = $Story/Status/Return
@onready var _settings: Control = $Settings
@onready var _continue_voice_setting: CheckButton = $Settings/Card/VoiceContinue
@onready var _slots: Control = $Slots
@onready var _slot_rows: VBoxContainer = $Slots/Card/Rows
@onready var _slot_note: Label = $Slots/Card/Note
@onready var _confirm: ConfirmationDialog = $Confirm

var _session := Session.new()
var _toolbar_input := PlayerToolbar.new()
var _chapter_av_restore := ChapterAVRestore.new()
var _presentation := Presentation.new()
var _np_legacy_visual := NPLegacyOrdinaryVisual.new()
var _prelude_opening: PreludeOpening
var _prelude_restore_pending := false
var _reference_audio_context:=RefAudioContext.new()
var _reference_effect_context:=RefEffectContext.new()
var _reference_effect_toggle:CheckButton
var _reference_effect_skip_toggle:CheckButton
var _reference_effect_modifier:OptionButton
var _reference_audio_settings:Dictionary={}
var _otr_06a_entry_preview_opt_in:=false
func set_otr_06a_entry_preview_enabled(enabled:bool)->void:
	# Explicit target preview configuration; never default original state.
	_otr_06a_entry_preview_opt_in=enabled
var _otr_target_actor_preview_optin:=false
func set_otr_target_actor_preview_enabled(enabled:bool)->void:
	_otr_target_actor_preview_optin=enabled
var _otr_target_background_preview_optin:=false
func set_otr_target_background_preview_enabled(enabled:bool)->void:
	_otr_target_background_preview_optin=enabled
var _reference_audio_toggle:CheckButton

func _whole_upgrade_preflight(marker:Dictionary,pin:Dictionary,flags:Dictionary)->Dictionary:
	return _presentation.whole_upgrade_preflight(marker,pin,flags,_reference_effect_context.sample(false,true))

func _reference_audio_context_now()->Dictionary:
	return _reference_audio_context.sample(_session.reference_audio_words())

func _reference_audio_context_for(token:Variant)->Dictionary:
	if not _playing or _action_token!=token:return {}
	var ctx:=_reference_audio_context_now()
	var suppress_input:bool=_overlay!=null or (_confirm!=null and _confirm.visible)
	if suppress_input and not ctx.is_empty():ctx["skip_held"]=false
	var fx:=_reference_effect_context.sample(true,suppress_input)
	if not fx.is_empty():ctx["effects_reference"]=fx
	# Original opening H9(3,2) is a source setting, independent of whether
	# the optional reference-SE augmentation is enabled for this visit.
	var opening_sound:Variant=_reference_audio_settings.get("H9_3_2")
	if (opening_sound is int or opening_sound is float) and opening_sound in [0,1]:
		var opening_reference:Dictionary={"reference_mode":"reference_normal","H9_3_2":int(opening_sound),"sound_enabled":int(opening_sound)!=0,"opening_voice_enabled":int(opening_sound)!=0,"settings_basis":"Player source configuration independent of SE toggle"}
		if fx.get("H564_held") is bool:opening_reference["H564_held"]=fx.H564_held
		ctx["opening_reference"]=opening_reference
		# Required source-service sound is independent of optional additional
		# source SE augmentation; use the configured source volume word.
		var service_volume:Variant=_reference_audio_settings.get("H9_3_6")
		if (service_volume is int or service_volume is float) and is_finite(float(service_volume)) and service_volume==int(service_volume) and int(service_volume)>=0 and int(service_volume)<=256:
			ctx["source_service_audio"]={"sound_enabled":int(opening_sound)!=0,"base_volume_db":-100.0 if int(service_volume)==0 else linear_to_db(float(service_volume)/256.0),"reference_label":"source-service noncalibrated audio"}

	var source_action:Dictionary=_state.get("action",{})
	if source_action.get("command")=="otr.live_visual_delta":
		ctx["otr_mixed_product_audio"]=_reference_audio_settings.duplicate(true)
	if source_action.get("command") in ["otr.source_audio","otr.r24_source"]:
		var original_audio := _reference_audio_settings
		if source_action.get("command") == "otr.r24_source":
			# The mandatory native story device uses the configured sound gate and
			# gain even when optional reference SE augmentation is turned off.
			original_audio = original_audio.merged({"mode":"reference_approximate"}, true)
		var otr_context:=OtrAudioReferenceProjection.from_product(original_audio,fx,source_action,_playing and _action_token==token)
		ctx.merge(otr_context,true)
	if _otr_06a_entry_preview_opt_in:
		ctx["otr_06a_haze_target_preview_enabled"]=true
		if source_action.has("otr_06a_entry_audio_context"):
			var pending_source_action:Dictionary={"otr_source_audio_context":source_action.otr_06a_entry_audio_context}
			var pending_projection:=OtrAudioReferenceProjection.from_product(_reference_audio_settings,fx,pending_source_action,_playing and _action_token==token)
			ctx.merge(pending_projection,true)
	if _otr_target_actor_preview_optin:ctx["otr_target_actor_preview_enabled"]=true
	if _otr_target_background_preview_optin:ctx["otr_target_background_preview_enabled"]=true
	return ctx

func _configure_reference_audio()->void:
	var enabled:=_reference_audio_context.configure(_reference_audio_settings)
	_session.set_reference_audio_preflight(Callable(_presentation,"reference_audio_preflight").bind(bool(_reference_audio_context.configuration().get("sound_enabled",true))))
	_session.set_reference_audio_configured(enabled)
	_presentation.set_reference_audio_mode(enabled)

func _toggle_reference_audio(enabled:bool)->void:
	_reference_audio_settings["mode"]="reference_approximate" if enabled else "off"
	# Source mode changes apply to next fresh visit, not retroactive current play.
	if not _playing:_configure_reference_audio()
	var settings:=ConfigFile.new()
	var result:=settings.load(SETTINGS_PATH)
	if result==OK or result==ERR_FILE_NOT_FOUND:
		settings.set_value(RefAudioContext.SECTION,"mode",_reference_audio_settings.mode)
		settings.save(SETTINGS_PATH)

func _install_reference_audio_toggle()->void:
	var card:Panel=_settings.get_node("Card")
	# Dedicated reference opt-out; retain existing credits/preferences.
	card.offset_top-=30
	card.offset_bottom+=30
	var help:Label=card.get_node("Help")
	help.position.y+=58
	var close_button:Button=card.get_node("Close")
	if close_button.position.y>=488:close_button.position.y+=58
	_reference_audio_toggle=CheckButton.new()
	_reference_audio_toggle.name="ReferenceAudio"
	_reference_audio_toggle.text=RefAudioContext.LABEL+"（下次新开生效）"
	_reference_audio_toggle.position=Vector2(32,488)
	_reference_audio_toggle.size=Vector2(746,54)
	card.add_child(_reference_audio_toggle)
	_reference_audio_toggle.toggled.connect(_toggle_reference_audio)

var _navigation := Navigation.new()
var _flow_route_page := ""
var _prelude_entry_gate := PreludeGate.new()
var _prelude_entry_ready := false
var _prelude_flow_dirty := false
var _smoke_driver: RefCounted
var _state: Dictionary = {}
var _product_labels: Dictionary = {}
var _current_product := ""
var _action_token: Variant = null
var _confirmation_task: Callable
var _overlay: Control
var _prior_focus: Control
var _slot_mode := ""
var _save_candidate: Dictionary = {}
var _revealed := 0.0
var _last_profile_write := 0
var _loaded_profile_custody: Dictionary = {}
var _loaded_profile_progress := PackedByteArray()
var _profile_dirty := false:
	set(value):
		_profile_dirty = value
		if value:
			_loaded_profile_custody.clear()
			_loaded_profile_progress = PackedByteArray()
var _playing := false
var _continue_voice := true
var _np_settings: Dictionary = {}
var _np_settings_menus: Dictionary = {}
var _np_driver_transfer: Dictionary = {}
var _np_fast_input := {}
var _np_reader_layout := NPReaderLayout.new()
var _credits_mode := CREDITS_ORIGINAL
var _credits_picker: OptionButton
var _available := false
var _cinema_token: Variant = null
var _cinema_skip_sent := false
var _held_gestures: Dictionary = {}
var _cinema_gestures: Dictionary = {}
var _np_device_gestures: Dictionary = {}
var _reading_click := ""
var _right_click_context := -1
var _ota_choice_cancel_press: Array = []
var _ota_audio_wait_owner := ""
var _ota_audio_wait_confirmed := false
var _ota_wait_releases := {}
var _restoring := false
var _line_pending := false
var _dialogue_fade: Tween
var _chapter_text := ChapterDialogue.new()
var _chapter_line: Dictionary = {}
var _chapter_fade: Dictionary = {}
var _ota_message_fade: Dictionary = {}
var _ota_voiced_prompt: Dictionary = {}
var _chapter_skip_menu: Dictionary = {}
const FORCE_SKIP_INTERVAL := 0.08
var _force_skip_keys := {}
var _force_skip_delay := 0.0
var _force_skip_advanced := false
var _chapter_modifier_keys: Dictionary = {}
var _chapter_read_noted := false
var _chapter_edge_frame := -1
var _ot_playback: Dictionary = OT_PLAYBACK_DEFAULTS.duplicate()
var _ota_effects_enabled := true
var _ota_stop_voice_on_choice := 1


func _ready() -> void:
	$Stage.add_child(_presentation)
	_presentation.set_process_input(false)
	_presentation.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(_navigation)
	_navigation.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_navigation.hide()
	_session.entered.connect(_scene_entered)
	_session.transitioned.connect(_scene_transitioned)
	_session.persistent_gallery_changed.connect(_gallery_profile_changed)
	_presentation.completed.connect(_action_completed)
	_presentation.dialogue_window_fade_requested.connect(_fade_dialogue_window)
	_bind_source_textbox()
	_np_reader_layout.configure(_story, _dialogue, _speaker, _message, _replay, _next)
	_dialogue.visibility_changed.connect(_sync_np_message_visibility)
	_navigation.closed.connect(_navigation_closed)
	_navigation.restore_requested.connect(_restore_navigation)
	_navigation.entry_requested.connect(_launch_flow_entry)
	_navigation.prelude_rewind_requested.connect(_restore_prelude_flow)
	_navigation.bind_entry_availability(_flow_entry_available)
	_install_credits_setting()
	_install_reference_audio_toggle()
	_install_reference_effect_settings()
	_wire_controls()
	_load_settings()
	_last_profile_write = int(Time.get_unix_time_from_system())
	_initialize.call_deferred()


func _initialize() -> void:
	_title_status.text = "正在载入正式剧情……"
	await get_tree().process_frame
	var data_root := DataPaths.root()
	var media_ready: bool = _presentation.configure(data_root)
	$Title/Backdrop.texture = _presentation.title_backdrop_texture()
	_session.set_otv_source_loader(Callable(_presentation, "open_otv_source_route").bind(_dialogue, data_root))
	_session.set_whole_upgrade_preflight(Callable(self,"_whole_upgrade_preflight"))
	_session.set_ot_14a_front_check(Callable(_presentation,"ot_14a_front_is_current"))
	_session.set_source_live_owner_dialogue_return(Callable(_presentation,"source_live_owner_dialogue_return"))
	var flow_root := DataPaths.flow_dir()
	var flow_path := flow_root.path_join(FLOW_DIRECTORY)
	var diagnostics := _flow_diagnostics()
	if diagnostics:
		flow_path = ""
	var directory_ready := diagnostics or (FileAccess.file_exists(flow_path) and FileAccess.get_sha256(flow_path) == FLOW_DIRECTORY_SHA)
	var navigation_ready: bool = directory_ready and _navigation.configure(
		flow_root, data_root, _presentation.prepare_source_picture_bookmark, _presentation, flow_path)
	if _navigation.uses_chapter_directory() and not PreludeOpening.roots(data_root).is_empty():
		_prelude_entry_ready = _prelude_entry_gate.bind(data_root.path_join("prelude-chapters"))
	_chapter_av_restore.configure(data_root)
	var entries: Array[Dictionary] = _session.products()
	if not PreludeOpening.roots(data_root).is_empty():
		entries.append({"id": PreludeOpening.PRODUCT, "label": "我们没有翅膀 前奏诗"})
	var text_ready := FileAccess.file_exists(DataPaths.manifest_path())
	text_ready = text_ready and DirAccess.dir_exists_absolute(DataPaths.text_root())
	_available = media_ready and navigation_ready and text_ready and not entries.is_empty()
	for entry: Dictionary in entries:
		var id := String(entry.get("id", ""))
		if id.is_empty():
			continue
		var label := String(entry.get("label", id))
		_product_labels[id] = label
		if not diagnostics and (not _flow_title_product(id) or (id == PreludeOpening.PRODUCT and not _prelude_entry_ready)):
			continue
		var button := _make_button(label, 56)
		button.set_meta("product_id", id)
		button.disabled = not _available
		button.pressed.connect(_start_product.bind(id))
		_products.add_child(button)
	var replay_menu:=_make_button("回想（参考菜单）",56)
	replay_menu.disabled=not _available
	replay_menu.pressed.connect(_start_replay_gallery)
	_products.add_child(replay_menu)
	if not diagnostics:
		var flow_button := Button.new()
		flow_button.name = "Flow"
		flow_button.text = "剧情流程图"
		flow_button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		flow_button.disabled = not _available
		flow_button.pressed.connect(_open_title_flow)
		$Title/Card/Actions.add_child(flow_button)
	if _product_labels.has(PreludeOpening.PRODUCT):
		var actions: Control = $Title/Card/Actions
		var bottom: float = _products.position.y + _products.get_combined_minimum_size().y
		var extra := maxf(0.0, bottom + 16.0 - actions.position.y)
		actions.position.y += extra
		_title_status.position.y += extra
	$Title/Card/Actions/Load.disabled = not _available
	if _available:
		_title_status.text = ""
		_load_profile()
		_apply_credits_preference()
		if not _loaded_profile_custody.is_empty():
			# Compare later changes with the effective settings at the clean title.
			_loaded_profile_progress = var_to_bytes(_session.profile())
	else:
		_title_status.text = "正式数据缺失或无法读取。请确认 formal_data 文件夹和游戏程序在同一目录。"
	_focus_base()
	ready_to_play.emit()
	if OS.get_cmdline_user_args().size() == 1 and OS.get_cmdline_user_args()[0] in ["--check-trial=trial-ot-s01", "--check-trial=trial-ota-11"]:
		add_child(preload("res://formal/trial_click_smoke.gd").new())
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with("--formal-smoke="):
			_start_smoke()
			break


func _wire_controls() -> void:
	_next.pressed.connect(_advance_regular)
	_next.button_down.connect(_advance_chapter_button)
	_replay.pressed.connect(_presentation.replay_voice)
	$Story/Toolbar/Log.pressed.connect(_open_navigation.bind(false))
	$Story/Toolbar/Flow.pressed.connect(_open_navigation.bind(true))
	_save_button.pressed.connect(_open_slots.bind("save"))
	$Story/Toolbar/Load.pressed.connect(_open_slots.bind("load"))
	$Title/Card/Actions/Load.pressed.connect(_open_slots.bind("load"))
	$Story/Toolbar/Settings.pressed.connect(_open_overlay.bind(_settings))
	$Title/Card/Actions/Settings.pressed.connect(_open_overlay.bind(_settings))
	$Story/Toolbar/Title.pressed.connect(_request_title)
	_return.pressed.connect(_show_title)
	$Settings/Card/Close.pressed.connect(_close_overlay)
	$Slots/Card/Close.pressed.connect(_close_overlay)
	_continue_voice_setting.toggled.connect(_save_voice_setting)
	_confirm.confirmed.connect(_confirm_selected)
	_confirm.canceled.connect(_discard_confirmation)
	_confirm.get_ok_button().text = "确定"
	_confirm.get_cancel_button().text = "取消"
	get_window().close_requested.connect(_flush_profile)


func current_state() -> Dictionary:
	return _state.duplicate(true)


func smoke_state_snapshot() -> Dictionary:
	if _smoke_driver == null:
		return {}
	var checkpoint := _bookmark()
	var runtime: Dictionary = checkpoint.runtime
	var presentation: Dictionary = checkpoint.presentation
	return {
		"position": current_state(),
		"bookmark": checkpoint,
		"flags": runtime.get("state", {}).get("ot", {}).get("flags", {}),
		"stage": presentation.get("stage", {}),
		"logged_lines": _navigation.history_size(),
		"movie_active": _presentation.movie_active(),
	}


func _start_product(id: String) -> void:
	if not _available or _playing or _overlay != null:
		return
	if not _flow_diagnostics() and not _flow_title_product(id):
		return
	_begin_product(id)


func _begin_product(id: String, flow_entry: Dictionary = {}) -> void:
	_current_product = id
	_configure_reference_audio()
	_title_status.text = ""
	_presentation.clear_presentation()
	_set_story_paused(false)
	_cinema_token = null
	_action_token = null
	_playing = true
	_title.hide()
	_story.show()
	if id == PreludeOpening.PRODUCT:
		_begin_prelude_opening(flow_entry)
	elif not flow_entry.is_empty():
		_present(_session.boot_flow_route(flow_entry["id"]))
	else:
		_present(_session.boot(id))


func _flow_diagnostics() -> bool:
	var args := OS.get_cmdline_user_args()
	return (FLOW_DIAGNOSTICS in args
		or (args.size() == 1 and args[0] in ["--check-trial=trial-ot-s01", "--check-trial=trial-ota-11"]))


func _flow_title_product(id: String) -> bool:
	return id in ["main", PreludeOpening.PRODUCT]


func _open_title_flow(page := "") -> void:
	if not _available or _playing or not _title.visible or _overlay != null or _confirm.visible \
			or not _navigation.uses_chapter_directory():
		return
	if not _navigation.begin_epoch("flow-title:" + Crypto.new().generate_random_bytes(16).hex_encode()):
		return
	_remember_focus()
	_overlay = _navigation
	_navigation.open_flow(page)


func _flow_entry_available(entry: Dictionary) -> bool:
	if entry["kind"] == "prelude":
		return _prelude_entry_ready and _prelude_entry_gate.entry(entry["row"]).get("scene") == entry["scene"]
	if entry["kind"] == "ota_original":
		return FlowSourceEntry.allowed(entry["id"], _session.profile())
	return entry["kind"] in ["after_story", "np_asuka"] and FlowProgress.allows(entry["page"], _session.profile())


func _launch_flow_entry(entry_id: String) -> void:
	var route := _navigation.entry_by_id(entry_id)
	if _overlay != _navigation or route.is_empty() or not _flow_entry_available(route):
		_navigation.finish_restore(false)
		return
	if route["kind"] == "prelude" and not PreludeOpening.chapter_entry_available(
			DataPaths.root().path_join("prelude-chapters"), route["row"], route["scene"]):
		_navigation.finish_restore(false)
		return
	_navigation.finish_restore(true)
	if _playing:
		_flow_route_page = ""
		_show_title()
	_flow_route_page = route["page"]
	var product: String = PreludeOpening.PRODUCT if route["kind"] == "prelude" else \
		"np-asuka" if route["kind"] == "np_asuka" else "after-story"
	_begin_product(product, route)


func _restore_prelude_flow(mark: Dictionary, replay_voice: bool) -> void:
	if _overlay != _navigation:
		_navigation.finish_restore(false)
		return
	if not PreludeGate.is_checkpoint(mark):
		_navigation.finish_restore(_prelude_active() and _prelude_opening.restore_chapter_bookmark(mark, replay_voice))
		return
	var identity: Variant = mark.get("identity")
	if not identity is Dictionary or not identity.get("chapter_row") is int:
		_navigation.finish_restore(false)
		return
	var row: int = identity.chapter_row
	if _prelude_active() and _prelude_opening.current_chapter_row() == row:
		_navigation.finish_restore(_prelude_opening.restore_read_checkpoint(mark, replay_voice))
		return
	var route := _navigation._history.prelude_entry_for_row(row)
	if route.is_empty() or not _flow_entry_available(route):
		_navigation.finish_restore(false)
		return
	if _prelude_restore_pending:
		return

	_prelude_restore_pending = true
	var old_opening := _prelude_opening
	var old_state := _state
	var was_playing := _playing
	var target := PreludeDirectoryCheckpoint.new()
	add_child(target)
	route["checkpoint"] = mark
	route["replay_voice"] = replay_voice
	var prepared := await target.prepare_directory_checkpoint(DataPaths.root(),
		_session.profile(), _prelude_begin_options(route), _message)
	_prelude_restore_pending = false
	var same_navigation := _overlay == _navigation and _navigation.visible
	if (not prepared or not same_navigation or old_opening != _prelude_opening or was_playing != _playing
			or old_state != _state or not target.mount_directory_checkpoint($Stage, _message)):
		target.close()
		target.queue_free()
		if same_navigation:
			_navigation.finish_restore(false)
		return

	# The target now owns verified source pages and paused audio. Retire the
	# old story without publishing a title page between the two source pages.
	if was_playing:
		_show_title(false)
	if is_instance_valid(old_opening):
		old_opening.queue_free()
	_attach_prelude_opening(target)
	_flow_route_page = "prelude"
	_current_product = PreludeOpening.PRODUCT
	_title_status.text = ""
	_configure_reference_audio()
	_playing = true
	_title.hide()
	_story.show()
	target.publish_directory_checkpoint()
	_navigation.finish_restore(true)


func _note_prelude_flow_line(reference: Dictionary, view: Dictionary, mark: Dictionary) -> void:
	if not _prelude_active():
		return
	var previous_edges := _navigation.prelude_traversal_count()
	if _navigation.note_prelude_read(reference, view, mark):
		_prelude_flow_dirty = true
	if _navigation.prelude_traversal_count() > previous_edges:
		_flush_prelude_flow()


func _start_replay_gallery()->void:
	if not _available or _playing or _overlay!=null:return
	_current_product="main"
	_configure_reference_audio()
	_presentation.clear_presentation()
	_set_story_paused(false)
	_playing=true
	_title.hide();_story.show()
	_present(_session.open_ot_replay_gallery(0,7,true))

func _show_replay_gallery(state:Dictionary)->void:
	_dialogue.hide();_replay.hide();_clear_rows(_choice_rows)
	for slot:Dictionary in state.get("slots",[]):
		var label:="第%d项  %s"%[int(slot.index)+1,slot.label]
		if not slot.get("held_reason","").is_empty():label+="（待接入）"
		var b:=_make_button(label,48)
		b.disabled=not slot.enabled
		b.pressed.connect(func():_present(_session.select_ot_replay(int(slot.index),7,int(slot.H699_action),str(state.token))))
		_choice_rows.add_child(b)
	var pg:=_make_button("下一页" if state.page==0 else "上一页",48)
	pg.pressed.connect(func():_present(_session.set_ot_replay_page(1-int(state.page),str(state.token))))
	_choice_rows.add_child(pg)
	var back:=_make_button("返回标题",48)
	back.pressed.connect(_show_title)
	_choice_rows.add_child(back)
	_focus_base()

func _bind_source_textbox()->void:
	# Toolbar is the target's shortcut analogue, not the original ten G817
	# controls. Keep target navigation accessible; project hidden state only
	# on actual dialogue/name/choice widgets in this reference implementation.
	_presentation.bind_source_textbox(_dialogue,_speaker,_message,_choice)

func _present(state: Dictionary, restored := false) -> void:
	if not _playing:
		return
	if state.get("source") == "Prelude" and state.get("prelude_restored") == true:
		_navigation.reset_prelude_traversal()
	# Real accepted source row only: remove target menu widgets before the
	# common +71288 source post-menu wait. No automatic row selection.
	if _state.get("kind")=="choice" and state.get("kind")=="action" and state.get("action",{}).get("args",{}).get("service")=="ot-post-choice-background-wait":
		_choice.hide()
		_clear_rows(_choice_rows)
	_state = state
	if _navigation.uses_chapter_directory() and _private_ota_menu(state):
		_show_title.call_deferred()
		return
	_toolbar_input.synchronize(state, _held_gestures, _playing)
	_np_legacy_visual.update(_presentation, state, _session.snapshot)
	if state.get("kind") == "prelude_service" and state.get("source") == "Prelude" and _prelude_active():
		if state.get("prelude_phase") == "product_chapter_picker":
			_navigation.clear_prelude_tickets()
			_flush_profile.call_deferred()
			if _flow_route_page == "prelude":
				_show_title.call_deferred()
		_dialogue.hide()
		_status.hide()
		_choice.hide()
		_next.hide()
		_toolbar.hide()
		state_changed.emit(current_state())
		return
	if state.get("kind") == "line":
		_restore_source_dialogue_font()
	_np_reader_layout.set_active(state.get("kind") == "line" and state.get("source") == "NP" \
		and state.has("np_r10_sha256"))
	_chapter_line = {}
	_chapter_fade = {}
	_ota_message_fade = {}
	_ota_voiced_prompt = {}
	_chapter_skip_menu = {}
	_chapter_read_noted = false
	_line_pending = false
	_reading_click = ""
	_right_click_context = -1
	var epoch := str(state.get("epoch", ""))
	if not epoch.is_empty() and not _session.replay_projection_active():
		_navigation.begin_epoch(epoch)
		_navigation.set_current_reference(_reference(state), _navigation_context(state))
	var kind := String(state.get("kind", ""))
	if kind not in ["line", "action"]:
		_force_skip_keys.clear()
	var closing_chapter := kind == "action" and _is_chapter_action(state, "ot.chapter01_dialogue_fade", 5700)
	var closing_dialogue := kind == "action" and (_is_r23a_closing(state) or closing_chapter) and _dialogue.visible
	var ota_holds_window: bool = kind == "action" and state.get("source") == "OTA" \
		and state.get("action", {}).get("args", {}).get("message_visible") == true and _dialogue.visible
	if kind == "action" and state.get("action", {}).get("command") == "ota.gallery_message_fade":
		ota_holds_window = not _message.text.is_empty()
	var preserve_ui:bool=kind=="action" and _presentation.source_textbox_preserve(state.get("action",{}),str(state.get("source",state.get("reference",{}).get("source",""))))
	if not preserve_ui:_reset_dialogue_window()
	_presentation.source_textbox_choice(kind=="choice")
	_choice.visible = kind in ["choice","gallery"]
	_status.visible = kind in ["blocked", "end", "title"] or kind.is_empty()
	if not preserve_ui:
		_dialogue.visible = closing_dialogue or ota_holds_window or kind == "line" or (kind == "choice" and not _message.text.is_empty())
	_next.visible = kind == "line"
	if closing_dialogue:
		_replay.hide()
	_save_button.disabled = kind not in ["line", "choice"] or _session.replay_projection_active() or not _session.np_r10_storage_allowed("save")
	$Story/Toolbar/Load.disabled = _prelude_active() or not _session.np_r10_storage_allowed("load")
	$Story/Toolbar/Log.disabled = _prelude_active() and not (_navigation.uses_chapter_directory() and kind == "line")
	$Story/Toolbar/Flow.disabled = _prelude_active() and not (_navigation.uses_chapter_directory() and kind == "line")
	if _prelude_active():
		_save_button.disabled = not (_prelude_opening.chapter_picker_active() and kind == "line")
	match kind:
		"line":
			_show_line(state, restored)
		"choice":
			_show_choices(state)
		"gallery":
			_show_replay_gallery(state)
		"action":
			_play_action(state)
		"end", "title":
			if state.get("flow_ota_parent_return") == "H793 -> MAIN@3492" and state.get("flow_ota_return") is String:
				_profile_dirty = true
				state_changed.emit(current_state())
				_show_title()
				return
			if state.has("np_r10_sha256") and _finish_np_driver_transfer(state):
				return
			if state.get("source") == "NP" and state.has("np_r10_sha256") \
					and state.get("np_return") in ["title_usable", "selector_cancel_title"]:
				_profile_dirty = true
				state_changed.emit(current_state())
				_show_title()
				return
			if _returns_to_otr_title(state):
				_profile_dirty = true
				_show_title()
				return
			_show_status("试玩结束" if _current_product.begins_with("trial-") else ("本篇已结束" if _current_product == "main" else "篇章已结束"),
				"可返回标题、查看已经到达的流程，或读取存档。")
			_profile_dirty = true
			_flush_profile()
		"blocked":
			_stop_at_boundary(state)
		_:
			_stop_at_boundary(state)
	_sync_np_message_visibility()
	_toolbar.visible = _story_toolbar_available()
	state_changed.emit(current_state())


func _private_ota_menu(state: Dictionary) -> bool:
	var reference := _reference(state)
	return state.get("kind") == "choice" and reference.get("source") == "OTA" \
		and reference.get("scene") in ["title", "extra"] \
		and reference.get("step") in ["ota-entry-title", "ota-entry-extra"]


func _sync_np_message_visibility() -> void:
	if not _playing or not _state.has("np_r10_sha256") or not _presentation.has_method("np_r10_set_message_visible"):
		return
	var message_visible: bool = _state.get("kind") == "line" and _dialogue.is_visible_in_tree()
	_presentation.call("np_r10_set_message_visible", message_visible)


func _returns_to_otr_title(state: Dictionary) -> bool:
	if state.get("kind") != "end" or _current_product != "main":
		return false
	var reference := _reference(state)
	var r23: bool = reference.get("source") == "OT" and reference.get("scene") == "s03_23a.sob" \
		and reference.get("step") == "ot-3201:s03_23a.sob:close"
	var r24: bool = reference.get("source") == "OTR" and reference.get("scene") == "s03_24.tob" \
		and reference.get("step") == "r24:6971"
	if not r23 and not r24:
		return false
	var title: Variant = state.get("title_plan")
	return title is Dictionary and title.get("source") == "OTR" \
		and title.get("scene") in (["title.sob","title2.sob"] if r24 else ["title.sob"]) \
		and state.get("title") == title.get("scene") \
		and title.get("gate_site") == 1096 and title.get("main_return") == 640 \
		and title.get("resume_after_reset") == 128


var _source_dialogue_font_saved:Dictionary={}
func _restore_source_dialogue_font()->void:
	if _source_dialogue_font_saved.is_empty() or not is_instance_valid(_message):return
	if _source_dialogue_font_saved.had:_message.add_theme_font_size_override("normal_font_size",int(_source_dialogue_font_saved.size))
	else:_message.remove_theme_font_size_override("normal_font_size")
	_source_dialogue_font_saved={}

func _show_line(state: Dictionary, restored: bool) -> void:
	_restore_source_dialogue_font()
	var body: Dictionary = state.get("line", state)
	var source_line:Dictionary=body.get("source_dialogue",{})
	var d:int=int(source_line.get("source_font_delta",0))
	var otr_style: Dictionary = body.get("otr_20a_source_font",{})
	if d!=0 or not otr_style.is_empty():
		var sz:int=_message.get_theme_font_size("normal_font_size")
		_source_dialogue_font_saved={"had":_message.has_theme_font_size_override("normal_font_size"),"size":sz}
		# The native ordinary text size is 22. Scale the actual target
		# widget consistently with the two authenticated source size-30 lines.
		var display_size := absi(sz)+d if otr_style.is_empty() else roundi(absi(sz)*float(otr_style.size)/22.0)
		_message.add_theme_font_size_override("normal_font_size",maxi(1,display_size))
	_speaker.text = String(body.get("speaker", state.get("speaker", "")))
	if str(state.get("source",state.get("reference",{}).get("source","")))=="OT":
		_presentation.source_textbox_normal_line(not _speaker.text.is_empty())
	if state.get("source") == "OTA":
		var ota_source_line: Dictionary = state.get("ota_source_line", body.get("ota_source_line", {}))
		OTABodyFormat.set_text(_message, String(body.get("text", state.get("text", ""))), ota_source_line.get("body_format", {}))
	else:
		_message.text = String(body.get("text", state.get("text", "")))
	_chapter_line = _chapter_line_contract(state)
	_speaker.visible = _chapter_line.is_empty() or not _speaker.text.is_empty()
	if state.has("np_r10_sha256"):
		_speaker.visible = not _speaker.text.is_empty()
		if _presentation.has_method("np_r10_present_page"):
			_presentation.call("np_r10_present_page", _reference(state), body.get("np_line", {}))
	_revealed = float(_message.get_total_character_count()) if restored else 0.0
	_message.visible_characters = -1 if restored else 0
	if _prelude_active():
		_replay.hide()
		_line_pending = false
		_next.grab_focus()
		return
	if not _chapter_line.is_empty():
		var skip: bool = not restored and _chapter_line.get("skip_allowed", false) == true \
			and not _chapter_modifier_keys.is_empty()
		var seen: bool = _chapter_line.get("was_read", false) == true
		var burst := int(_ot_playback["h9_1_2" if seen else "h9_1_0"]) != 0
		var delay_ms := int(_ot_playback["h9_1_3" if seen else "h9_1_1"])
		_chapter_text.begin(_message.get_total_character_count(), restored, skip, burst, delay_ms)
		_chapter_read_noted = restored or skip
		if not restored:
			var source_body := body.duplicate(false)
			if skip:
				source_body["voice_allowed"] = false
				if body.get("chapter_audio") is Dictionary:
					source_body["chapter_audio"] = body["chapter_audio"].duplicate(false)
					source_body["chapter_audio"]["skip_voice"] = true
			_presentation.show_line(_reference(state), source_body, true)
			_line_pending = not skip
		_sync_chapter_text()
		_replay.visible = not skip and _presentation.has_current_voice()
		if _overlay == null:
			_next.grab_focus()
		return
	if not restored and not state.has("np_r10_sha256"):
		_presentation.show_line(_reference(state), body, _continue_voice)
		if _session.uses_legacy_ot_view():
			var line_sound: Dictionary = _session.registered_ot_line_sound()
			if not line_sound.is_empty():
				var result := OTG850.play_at_wait(_presentation, _reference(state), line_sound, _ot_playback[OTG850.SETTING])
				_session.note_ot_line_sound_result(result)
		else:
			_presentation.reference_g850_body_start(_reference(state),_reference_audio_context_now())
		_line_pending = true
	elif not restored:
		_line_pending = true
	_replay.visible = _presentation.has_current_voice()
	if restored:
		_presentation.reference_g850_rebind(_reference(state),_session.reference_audio_visit_mode())
	if _overlay == null:
		_next.grab_focus()


func _show_choices(state: Dictionary) -> void:
	_restore_source_dialogue_font()
	_replay.hide()
	OTABodyFormat.clear(_message)
	$Story/Choice/Prompt.text = "请选择"
	var prompt := String(state.get("prompt", "")).strip_edges()
	if not prompt.is_empty():
		_speaker.text = ""
		_message.text = prompt
		_message.visible_characters = -1
		_dialogue.show()
	_clear_rows(_choice_rows)
	var options: Array = state.get("options", [])
	for option: Dictionary in options:
		var option_id := String(option.get("id", ""))
		var button := _make_button(String(option.get("text", "")), 54)
		button.name = "Option%d" % (_choice_rows.get_child_count() + 1)
		button.set_meta("option_id", option_id)
		button.disabled = option_id.is_empty() or not bool(option.get("enabled", true))
		button.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
		button.tooltip_text = button.text
		button.pressed.connect(_choose.bind(option_id))
		_choice_rows.add_child(button)
	if _overlay == null:
		_focus_base()


func _advance(input_kind := "manual") -> void:
	if _overlay != null or _confirm.visible or not _playing or _state.get("kind") != "line":
		return
	if not _chapter_line.is_empty():
		_chapter_confirm_edge(false)
		return
	if _message.visible_characters >= 0:
		_reveal_line()
		return
	if _prelude_active():
		_prelude_opening.confirm(str(_state.get("prelude_operation", "")), _message)
		return
	var location := _reference(_state)
	if _state.has("np_r10_sha256"):
		_retire_np_page(location, input_kind)
		return
	_presentation.reference_g850_body_finish(location)
	_restore_source_dialogue_font()
	OTG850.finish_wait(_presentation, _session.ot_line_sound.binding_at(location))
	OTIndependentSE.finish_wait(_presentation, location, _session.ot_restore_mode())
	var ota_line: Dictionary = _state.get("ota_source_line", {})
	var receipt := {} if ota_line.is_empty() else {"ota_wait_pc": ota_line.wait_pc, "confirmed": true}
	_present(_session.advance(receipt, true))


func _retire_np_page(location: Dictionary, input_kind: String) -> void:
	var body: Dictionary = _state.get("line", _state)
	var original: Dictionary = body.get("np_line", {})
	if original.is_empty() or not _dialogue.visible or _message.visible_characters >= 0:
		return
	var page: Dictionary = _session.np_r10_page_context(location)
	if page.is_empty():
		return
	# scrmsg uses the NP interval word, independently of the Chinese typewriter rate.
	page["effective_interval"] = 128 - 15
	if page.get("seen") is bool:
		page["effective_instant"] = page["seen"]
	# NP ipl initializes WORD 0x104 to 1. This host has no equivalent player override.
	page["source_word104"] = 1
	page["fast_input"] = not _np_fast_input.is_empty() and _overlay == null and not _confirm.visible
	page["retirement_input"] = input_kind
	if not _presentation.np_r10_can_retire_page(location, original, page):
		return
	var receipt := {"np_page_retired": true, "node": location["step"], "epoch": location["epoch"],
		"visit_id": location["visit_id"], "text_completed": true, "input": input_kind,
		"voice_active": _presentation.np_r10_voice_active(), "cleared": true}
	var text := _message.text
	var speaker := _speaker.text
	_message.clear()
	_speaker.text = ""
	var next: Dictionary = _session.advance(receipt, true)
	if next.get("kind") == "line" and next.get("reference") == _state.get("reference") and next.get("epoch") == _state.get("epoch"):
		_message.text = text
		_message.visible_characters = -1
		_speaker.text = speaker
		return
	_present(next)


func _advance_regular() -> void:
	if _chapter_line.is_empty():
		_advance()


func _advance_chapter_button() -> void:
	if not _chapter_line.is_empty():
		_advance()


func _choose(id: String) -> void:
	if _overlay == null and not _confirm.visible and _playing and _state.get("kind") == "choice":
		if _state.get("source") == "Prelude":
			var operation: Variant = _state.get("prelude_operation")
			if _prelude_active() and operation is String and not operation.is_empty():
				await _prelude_opening.choose_chapter_option(operation, id)
			return
		var admission:Dictionary={}
		if _state.get("source")=="OT" and _state.get("scene")=="s01_02c.sob" and _state.get("step")=="native-choice-15612":
			admission=_presentation.ot_post_choice_admission(_reference(_state),func()->Dictionary:return {"effects_reference":_reference_effect_context.sample(true,false)})
		var selected: Dictionary = _session.choose(id, admission)
		if _state.get("source") == "OTA" and _reference(selected) != _reference(_state):
			OTAVoicedChoice.finish_choice(_presentation, _reference(_state), _ota_stop_voice_on_choice)
		if not _state.has("np_r10_sha256") or selected != _state:
			_present(selected)


func _play_action(state: Dictionary) -> void:
	var token: Variant = state.get("token")
	if token == null or token == "":
		_stop_at_boundary(state)
		return
	_action_token = token
	var action: Dictionary = state.get("action", state).duplicate(false)
	var source_phase := _np_legacy_visual.source_action_phase(state)
	if source_phase >= 0:
		var source_draw: Dictionary = await _np_legacy_visual.run_source_action(_presentation, state, source_phase)
		if not _playing or _action_token != token:
			return
		if source_draw.get("ok") == true:
			_action_completed.call_deferred(token, source_draw)
			return
	var args: Dictionary = action.get("args", {})
	_ota_audio_wait_owner = ""
	_ota_audio_wait_confirmed = false
	if state.get("source") == "OTA" and action.get("command") == "audio.ota_chapter":
		var opcode: Variant = action.get("origin", {}).get("site", {}).get("opcode")
		if opcode != null:
			_ota_audio_wait_owner = {20: "timer0", 116: "bgm_transition", 124: "se_slot"}.get(int(opcode), "")
		if not _ota_audio_wait_owner.is_empty():
			action["args"] = args.merged({"wait_input": _poll_ota_audio_wait.bind(token)}, true)
	if action.get("command") == "ota.chapter_eyecatch":
		var use_ctrl: bool = args.get("confirm_modifier_ctrl", false)
		var reading_fast := _force_skip_advanced and not _force_skip_keys.is_empty()
		var initial_fast: bool = reading_fast if use_ctrl else Input.is_physical_key_pressed(KEY_SHIFT)
		action["args"] = args.merged({"initial_fast": initial_fast}, true)
	elif action.get("command") == "ota.service.notice":
		action["args"] = args.merged({"se_enabled": _ot_playback["h9_0_6"] != 0}, true)
	elif state.get("source") == "OTA" and action.get("command") == "ota.chapter_visual":
		var site: Variant = action.get("origin", {}).get("site", {})
		if site is Dictionary:
			var opcode: Variant = site.get("opcode")
			var eye: bool = state.get("scene") == "11_2a" and action.get("id") == "ota:11_2a:465"
			if eye or (opcode != null and int(opcode) in [45, 47, 49, 50, 56, 81, 96, 105, 106, 109, 111]):
				action["args"] = action.args.merged({"initial_fast": _force_skip_advanced and not _force_skip_keys.is_empty()}, true)
	if action.get("command") == "control.service" and args.get("service") == "ot-animated-opening":
		action["args"] = args.merged({"opening_settings": {
			"h9_3_2": _ot_playback["h9_3_2"],
			"h9_4_0": _ot_playback["h9_4_0"],
		}}, true)
	for field: String in ["operation_id", "epoch", "visit_id"]:
		if state.has(field) and not action.has(field):
			action[field] = state[field]
	if _presentation.cinematic_action(action):
		_take_cinema_input(token)
	match action.get("command"):
		"system.persist_profile":
			_persist_from_story.call_deferred(token, action)
		"flow.retire_source":
			_retire_source.call_deferred(token, action)
		"ot.chapter01_dialogue_fade":
			_begin_chapter_dialogue_fade(token, action)
		"ota.gallery_message_fade":
			_begin_ota_message_fade(token, action)
		"ota.choice_prompt_voice":
			_begin_ota_voiced_prompt(token, action)
		"ot.chapter01_scskip", Eye14A.SKIP:
			_show_chapter_skip(token, action)
		"ota.chapter_message":
			var site: Dictionary = action.get("origin", {}).get("site", {})
			_action_completed.call_deferred(token, {"ok": site.get("opcode") == 114,
				"status": "complete", "site": site.get("offset", -1)})
		_:
			var context := Callable(self, "_reference_audio_context_for").bind(token)
			if state.has("np_r10_sha256"):
				context = Callable(_session, "np_r10_live_context").bind(action.get("np_request", {}))
			_presentation.run_action(_reference(state), action, token, context)
	_toolbar.visible = _story_toolbar_available()


func _action_completed(token: Variant, receipt: Dictionary) -> void:
	if not _playing or token != _action_token:
		return
	var np_action: bool = _state.has("np_r10_sha256")
	var next_state: Dictionary = {}
	if np_action:
		next_state = _session.complete(str(token), receipt)
		if next_state.get("token") == token:
			return
	_action_token = null
	_ota_audio_wait_owner = ""
	_ota_audio_wait_confirmed = false
	if token == _cinema_token:
		_cinema_token = null
	presentation_completed.emit(receipt.duplicate(true))
	if not np_action:
		next_state = _session.complete(str(token), receipt)
	if next_state.get("token") == token:
		var stopped := _state.duplicate(false)
		stopped.kind = "blocked"
		stopped.reason = "演出回执与当前剧情位置不一致。"
		_present(stopped)
		return
	_present(next_state)


func _persist_from_story(token: Variant, action: Dictionary) -> void:
	if not _playing or token != _action_token:
		return
	_profile_dirty = true
	var saved := _flush_profile()
	var receipt := {"ok": saved, "status": "natural" if saved else "write_error",
		"reason": "" if saved else "无法写入篇章进度。"}
	_complete_host_action(token, action, receipt)


func _retire_source(token: Variant, action: Dictionary) -> void:
	if not _playing or token != _action_token:
		return
	_presentation.clear_presentation()
	OTABodyFormat.set_text(_message, "")
	_speaker.text = ""
	_replay.hide()
	_complete_host_action(token, action, {"ok": true, "status": "natural", "owners_retired": true})


func _complete_host_action(token: Variant, action: Dictionary, receipt: Dictionary) -> void:
	for field: String in ["operation_id", "epoch", "visit_id"]:
		if action.has(field):
			receipt[field] = action[field]
	_action_completed(token, receipt)


func _is_chapter_action(state: Dictionary, command: String, pc: int) -> bool:
	var ref := _reference(state)
	var action: Dictionary = state.get("action", {})
	var args: Dictionary = action.get("args", {})
	return ref.get("source") == "OT" and ref.get("scene") == "s01_01a.sob" \
		and action.get("command") == command and args.get("chapter_pc", args.get("pc")) == pc


func _chapter_line_contract(state: Dictionary) -> Dictionary:
	var ref := _reference(state)
	var line: Variant = state.get("ot_chapter_line")
	if not line is Dictionary or ref.get("source") != "OT" or ref.get("scene") != "s01_01a.sob":
		return {}
	var submit: Variant = line.get("submit_pc")
	if not submit is int or submit < 912 or submit > 5604 or (int(submit) - 912) % 92 != 0:
		return {}
	if line.get("wait_pc") != submit + 32 or line.get("operand_pc") != submit - 4:
		return {}
	return line


func _show_chapter_skip(token: Variant, action: Dictionary) -> void:
	var location := _reference(_state)
	location["operation_id"] = _state.get("operation_id", "")
	if (not _is_chapter_action(_state, "ot.chapter01_scskip", 368)
			and not Eye14A.matches_prompt(location, action)):
		_complete_host_action.call_deferred(token, action, {"ok": false, "status": "invalid_chapter_skip_site"})
		return
	_chapter_skip_menu = {"token": token, "action": action}
	_clear_rows(_choice_rows)
	$Story/Choice/Prompt.text = "跳过已经读过的本场剧情？"
	var confirm := _make_button("跳过本场", 54)
	confirm.name = "ChapterSkip"
	confirm.pressed.connect(_submit_chapter_skip.bind(0))
	_choice_rows.add_child(confirm)
	var cancel := _make_button("继续阅读", 54)
	cancel.name = "ChapterKeepReading"
	cancel.pressed.connect(_submit_chapter_skip.bind(1))
	_choice_rows.add_child(cancel)
	_choice.show()
	cancel.grab_focus()


func _submit_chapter_skip(ui_action: int) -> void:
	var request := _chapter_skip_menu
	if request.is_empty() or request.token != _action_token:
		return
	_chapter_skip_menu = {}
	_choice.hide()
	_complete_host_action(request.token, request.action, {
		"ok": true, "status": "complete", "ui_action": ui_action, "input_origin": "control",
		"chapter_pc": 488 if request.action.get("command") == Eye14A.SKIP else 368,
	})


func _begin_chapter_dialogue_fade(token: Variant, action: Dictionary) -> void:
	var args: Dictionary = action.get("args", {})
	if not _is_chapter_action(_state, "ot.chapter01_dialogue_fade", 5700) or args.get("duration_ms") != 350:
		_complete_host_action.call_deferred(token, action, {"ok": false, "status": "invalid_chapter_fade_site"})
		return
	var immediate: bool = args.get("immediate", false) == true
	_chapter_fade = {"token": token, "action": action, "elapsed": 0.0, "terminal": false}
	if immediate:
		_commit_chapter_dialogue_fade.call_deferred()


func _tick_chapter_dialogue_fade(delta: float) -> void:
	if _chapter_fade.get("terminal", false):
		_commit_chapter_dialogue_fade()
		return
	var elapsed := minf(0.35, float(_chapter_fade.elapsed) + delta)
	_chapter_fade.elapsed = elapsed
	_dialogue.modulate.a = roundf(255.0 * (1.0 - elapsed / 0.35)) / 255.0
	_chapter_fade.terminal = elapsed >= 0.35


func _commit_chapter_dialogue_fade() -> void:
	var request := _chapter_fade
	if request.is_empty() or request.token != _action_token:
		return
	_chapter_fade = {}
	_dialogue.hide()
	_reset_dialogue_window()
	_complete_host_action(request.token, request.action, {
		"ok": true, "status": "complete", "chapter_pc": 5700, "hidden": true,
	})


func _begin_ota_message_fade(token: Variant, action: Dictionary) -> void:
	var args: Dictionary = action.get("args", {})
	if args.get("duration_ms") != 750 or args.get("owner") != "ota-gallery-message-window" \
			or action.get("origin", {}).get("site", {}).get("opcode") != 113:
		_complete_host_action.call_deferred(token, action, {"ok": false, "status": "invalid_ota_message_fade"})
		return
	_ota_message_fade = {"token": token, "action": action, "elapsed": 0.0}
	if _force_skip_advanced and not _force_skip_keys.is_empty():
		_retire_ota_message_fade.call_deferred("fast_entry", "")


func _begin_ota_voiced_prompt(token: Variant, action: Dictionary) -> void:
	var location := _reference(_state)
	var args: Dictionary = action.get("args", {})
	var original: Dictionary = args.get("source_menu_record", {})
	var prompt: String = args.get("prompt", "")
	if prompt.is_empty() or not OTAVoicedChoice.menu_bound(location, original):
		_complete_host_action.call_deferred(token, action, {"ok": false, "status": "ota_choice_voice_bad_prompt"})
		return
	var voice: Dictionary = OTAVoicedChoice.start(_presentation, location, original, _ot_playback["h9_3_4"] != 0)
	if voice.get("ok") != true:
		_complete_host_action.call_deferred(token, action, voice)
		return
	OTABodyFormat.clear(_message)
	_speaker.text = ""
	_message.text = prompt
	_message.visible_characters = 0
	_revealed = 0.0
	_dialogue.show()
	_ota_voiced_prompt = {"token": token, "action": action, "voice": voice}


func _finish_ota_voiced_prompt() -> void:
	var request := _ota_voiced_prompt
	if request.is_empty() or request.token != _action_token:
		return
	_ota_voiced_prompt = {}
	_message.visible_characters = -1
	_complete_host_action(request.token, request.action, request.voice.merged({"prompt_completed": true}))


func _retire_ota_message_fade(status: String, input_kind: String) -> void:
	var request := _ota_message_fade
	if request.is_empty() or request.token != _action_token:
		return
	_ota_message_fade = {}
	_dialogue.hide()
	_reset_dialogue_window()
	_complete_host_action(request.token, request.action, {"ok": true, "status": status, "released": true,
		"window_hidden": not _dialogue.visible, "site": request.action.origin.site.offset,
		"elapsed_ms": int(roundf(float(request.elapsed) * 1000.0)), "input_owned": not input_kind.is_empty(),
		"initial_fast": status == "fast_entry", "input": input_kind})


func _navigation_context(state: Dictionary) -> Dictionary:
	if _navigation.uses_chapter_directory() and state.get("source") == "OTA":
		return _session.ota_navigation_context()
	return {}


func _reference(state: Dictionary) -> Dictionary:
	var reference: Dictionary = state.get("reference", {}).duplicate(false)
	for field: String in ["source", "scene", "step", "epoch", "visit_id"]:
		if state.has(field) and not reference.has(field):
			reference[field] = state[field]
	return reference


func _gallery_profile_changed(_flag: int) -> void:
	# Uses the existing profile writer/cadence; no bookmark or visual state saved mid-transition.
	_profile_dirty = true
	if int(Time.get_unix_time_from_system()) - _last_profile_write >= PROFILE_WRITE_INTERVAL:
		_flush_profile.call_deferred()


func _scene_entered(reference: Dictionary, runtime: Dictionary) -> void:
	if _restoring or _session.replay_projection_active():
		return
	var epoch := str(reference.get("epoch", runtime.get("epoch", "")))
	if epoch.is_empty() or not _navigation.begin_epoch(epoch):
		return
	# R24 adopts its first displayed, fully owned frame via note_line.
	if reference.get("source") == "OTR" and reference.get("scene") == "s03_24.tob":
		return
	if _navigation.note_visit(epoch, reference, _bookmark(runtime)):
		_profile_dirty = true
	var now := int(Time.get_unix_time_from_system())
	if now - _last_profile_write >= PROFILE_WRITE_INTERVAL:
		_flush_profile.call_deferred()


func _scene_transitioned(previous: Dictionary, following: Dictionary) -> void:
	if _restoring or _session.replay_projection_active():
		return
	var from := _node_id(previous)
	var to := _node_id(following)
	var epoch := str(following.get("epoch", ""))
	var edge := str(following.get("edge_id", ""))
	if not from.is_empty() and not to.is_empty() and _navigation.note_transition(epoch, edge, from, to):
		_profile_dirty = true
	if following.has("flow_aya_01e") and _navigation.note_aya_01e_body(epoch, previous, following):
		_profile_dirty = true
	if previous.get("source") == "OTA" and following.get("source") == "OTA" \
			and previous.get("scene") not in ["main", "title", "extra", "gallery"] \
			and following.get("step") in ["ota-entry-title", "ota-entry-extra"]:
		# Commit completion before the original parent menu is shown.
		_profile_dirty = true
		_flush_profile()


func _node_id(reference: Dictionary) -> String:
	var source := String(reference.get("source", ""))
	var scene := String(reference.get("scene", ""))
	return source + ":" + scene if not source.is_empty() and not scene.is_empty() else ""


func _bookmark(runtime: Dictionary = {}) -> Dictionary:
	var result := {"runtime": _session.snapshot() if runtime.is_empty() else runtime,
		"presentation": _presentation.snapshot(), "product": _current_product}
	_presentation.capture_otr_06c_bg20c(result.runtime,result.presentation)
	_presentation.capture_otr_20a_bookmark(result.runtime,result.presentation)
	if result.runtime.get("reference", {}).get("scene") == "s03_24.tob":
		_presentation.capture_r24_bookmark(result.runtime, result.presentation, _session.r24_bookmark_scope(result.runtime))
	_np_legacy_visual.capture_retimed_audio(_presentation, result["runtime"], result["presentation"])
	if runtime.is_empty() and _state.get("kind") == "line" and _line_pending:
		result["line_unrevealed"] = true
	if runtime.is_empty() and not _chapter_line.is_empty():
		result["chapter_dialogue"] = {"wait_pc": _chapter_line.wait_pc, "reading": _chapter_text.snapshot()}
	if runtime.is_empty() and _state.get("kind") == "choice" and _dialogue.visible:
		result["preceding_line"] = {"speaker": _speaker.text, "text": _message.text}
	return result


func _valid_bookmark(bookmark: Variant) -> bool:
	if not bookmark is Dictionary or not bookmark.get("runtime") is Dictionary:
		return false
	if not bookmark.get("presentation") is Dictionary or not _session.validate_snapshot(bookmark.runtime):
		return false
	var product := String(bookmark.get("product", ""))
	var product_valid: bool = _product_labels.has(product) and product == bookmark.runtime.get("product_id")
	return product_valid and _presentation.is_valid_snapshot(bookmark.presentation) \
		and _presentation.stage_entry_validate_snapshot(bookmark.runtime, bookmark.presentation)


func _restore_bookmark(bookmark: Dictionary, replay_voice: bool, commit_history := Callable(), slot_progress: Dictionary = {},
		prepared_line: Dictionary = {}) -> bool:
	var guarded_picture := _presentation.prepare_source_picture_bookmark(bookmark.runtime, bookmark.presentation)
	if guarded_picture.has("failure"):
		push_warning(str(guarded_picture.failure))
		return false
	bookmark = bookmark.merged({"presentation": guarded_picture.presentation}, true)
	var unavailable := _presentation.preflight_ot_picture_restore(bookmark.runtime, bookmark.presentation)
	if not unavailable.is_empty():
		push_warning(str(unavailable))
		return false
	if not _presentation.scoped_actor_bookmark_available(bookmark.presentation, bookmark.runtime.reference):
		return false
	var r24_scope := _session.r24_bookmark_scope(bookmark.runtime)
	var r24_plan := _presentation.prepare_r24_bookmark(bookmark.runtime, bookmark.presentation, r24_scope)
	if not r24_plan.get("ok", false):
		push_warning(str(r24_plan.get("reason", "")))
		return false
	var previous: Dictionary = _session.snapshot() if _playing else {}
	var visual_can_reject: bool = bookmark.runtime.has("otv_source_prefix") or bookmark.presentation.has("np_r10_visual") \
		or bookmark.runtime.has("otr_06c_bg20c_v1") or bookmark.runtime.has("otr_20a_checkpoint_v1") \
		or r24_plan.has("state") or previous.get("reference", {}).get("scene") == "s03_24.tob"
	var previous_r24 := {}
	var previous_visual: Dictionary = _presentation.snapshot() if visual_can_reject and not previous.is_empty() else {}
	if not previous_visual.is_empty():
		_presentation.capture_otr_06c_bg20c(previous,previous_visual)
		_presentation.capture_otr_20a_bookmark(previous,previous_visual)
		if previous.get("reference", {}).get("scene") == "s03_24.tob":
			var previous_owner := _session.r24_bookmark_scope(previous)
			_presentation.capture_r24_bookmark(previous, previous_visual, previous_owner)
			previous_r24 = _presentation.prepare_r24_bookmark(previous, previous_visual, previous_owner)
			if not previous_r24.get("ok", false):
				return false
	var visible_characters := _message.visible_characters
	var revealed := _revealed
	var line_pending := _line_pending
	var chapter_reading := _chapter_text.snapshot() if not _chapter_line.is_empty() else {}
	var paused := _overlay != null or _confirm.visible
	if not _playing:_configure_reference_audio()
	var runtime: Dictionary = bookmark.runtime
	var prior_progress: Dictionary
	if not slot_progress.is_empty():
		prior_progress = _session.profile()
		_session.load_profile(SlotProgress.merge(prior_progress, slot_progress))
	_restoring = true
	var restored: Dictionary = _session.restore(runtime)
	if restored.is_empty() or restored.get("kind") == "blocked":
		if not slot_progress.is_empty():
			_session.load_profile(prior_progress)
		if not previous.is_empty():
			_state = _session.restore(previous)
			_navigation.begin_epoch(str(_state.get("epoch", "")))
			_navigation.set_current_reference(_reference(_state), _navigation_context(_state))
		_restoring = false
		return false
	_restoring = false
	# Launch restored audio on an unpaused host so the first mix is audible.
	# A device rejection below restores the original modal pause.
	_set_story_paused(false)
	var flags: Dictionary = runtime.state.get("ot", {}).get("flags", {})
	var presentation: Dictionary = _np_legacy_visual.retime_bookmark(runtime, bookmark.presentation, _navigation._history, prepared_line)
	var source_chapter: Dictionary = runtime.state.get("ot", {}).get("chapter01", {})
	if not source_chapter.has("contract") or source_chapter.get("legacy_restore", false):
		presentation = _chapter_av_restore.repair(presentation, runtime.reference, flags)
	if not _chapter_line_contract(restored).is_empty():
		presentation = _chapter_bookmark_voice(presentation)
		if presentation.get("voice", "").is_empty():
			replay_voice = false
	presentation = _session.ot_line_sound.repair_snapshot(presentation, runtime, _ot_playback[OTG850.SETTING])
	presentation = OTIndependentSE.repair_snapshot(presentation, runtime, _ot_playback[OTG850.SETTING])
	if restored.has("ota_source_line"):
		var ota_context: Dictionary = _session.ota_restore_audio_context()
		if not runtime.event.has("ota_source_line"):
			presentation = OTAChapterAudio.repair_legacy_snapshot(_presentation, presentation, ota_context)
		presentation = OTAChapterAudio.apply_restore_settings(presentation, ota_context)
	presentation = OTAVoicedChoice.rebase_snapshot(presentation, runtime, _reference(restored))
	_presentation.set_reference_audio_mode(_session.reference_audio_visit_mode())
	var legacy_audio:=_session.legacy_g850_restore_context(runtime)
	if not legacy_audio.is_empty():
		if _session.ot_line_sound.is_build16_legacy_active_track(bookmark.presentation, runtime):
			# build16 omits these transient words. The saved original-shape track
			# is already present; apply the compatibility defaults only to the
			# r19 resume check. Session flags and new source owner stay unchanged.
			legacy_audio["flags"].merge({"914": 0, "915": 0})
		legacy_audio["settings"]=_reference_audio_settings.duplicate(true)
		if _ot_playback[OTG850.SETTING] == 0:
			legacy_audio["settings"]["H9_3_2"] = 0
		# Read the actual current configured modifier. Never manufacture H9
		# values or promote an old bookmark into the new source visit mode.
		var eb:Variant=_reference_audio_settings.get("app_EB8")
		if eb in [0,1]:
			legacy_audio["skip_held"]=_reference_audio_context.held() if _reference_audio_context.configured() else Input.is_physical_key_pressed(KEY_CTRL if eb==1 else KEY_SHIFT)
	var np_before_audio := commit_history if presentation.has("np_r10_visual") else Callable()
	var restored_reference := _reference(restored)
	if r24_plan.has("state"):
		restored_reference["otr_r24_restore"] = r24_plan.merged({"epoch":restored.get("epoch")})
	if runtime.has("otr_20a_checkpoint_v1"):
		restored_reference["otr_20a_resume"] = _session._otr_visual_visit()
	if (not _presentation.restore(presentation, replay_voice, legacy_audio, restored_reference, np_before_audio)
			or not _presentation.restore_otr_06c_bg20c(runtime,presentation,_session._otr_visual_visit())):
		if not slot_progress.is_empty():
			_session.load_profile(prior_progress)
		if not previous.is_empty():
			var prior: Dictionary = _session.restore(previous)
			if not prior.is_empty() and prior.get("kind") != "blocked":
				_presentation.set_reference_audio_mode(_session.reference_audio_visit_mode())
				var previous_reference := _reference(prior)
				if previous_r24.has("state"):
					previous_reference["otr_r24_restore"] = previous_r24.merged({"epoch":prior.get("epoch")})
				if previous.has("otr_20a_checkpoint_v1"):
					previous_reference["otr_20a_resume"] = _session._otr_visual_visit()
				_presentation.restore(previous_visual, false, {}, previous_reference)
				_presentation.restore_otr_06c_bg20c(previous,previous_visual,_session._otr_visual_visit())
				_present(prior, true)
				if prior.get("kind") == "line":
					_line_pending = line_pending
					_revealed = revealed
					_message.visible_characters = visible_characters
					if not chapter_reading.is_empty() and not _chapter_line.is_empty():
						_chapter_text.restore(chapter_reading)
						_chapter_read_noted = not line_pending
						_sync_chapter_text()
		_set_story_paused(paused)
		return false
	_np_legacy_visual.retime_after_bookmark(_presentation, runtime, presentation)
	_presentation.recover_06c_completed_front(_session.historical_06c_completed_front(), bookmark.presentation.get("stage", {}))
	if not np_before_audio.is_valid() and commit_history.is_valid():
		commit_history.call()
	if _navigation.uses_chapter_directory():
		_session.note_flow_restored_bookmark(runtime, _navigation._history)
		var existing: Dictionary = _session.profile()
		var migrated := FlowProgress.restore_legacy(existing, {"history": _navigation._history})
		if existing != migrated:
			_session.load_profile(migrated)
			_profile_dirty = true
	_action_token = null
	_cinema_token = null
	_current_product = String(bookmark["product"])
	var restored_g850 := OTG850.tag_restored_sound(_presentation, _session.ot_line_sound.binding_at(_reference(restored)))
	_session.note_restored_ot_line_sound(_ot_playback[OTG850.SETTING], restored_g850)
	_playing = true
	_title.hide()
	_story.show()
	OTABodyFormat.set_text(_message, "")
	if restored.get("kind") == "choice":
		var preceding: Variant = bookmark.get("preceding_line", {})
		if preceding is Dictionary and preceding.get("text") is String and preceding.get("speaker") is String:
			_message.text = preceding["text"]
			_message.visible_characters = -1
			_speaker.text = preceding["speaker"]
	var was_line: bool = runtime.event.get("kind") == "line"
	_present(restored, was_line)
	if was_line and not _chapter_line.is_empty():
		var saved_chapter: Variant = bookmark.get("chapter_dialogue", {})
		if saved_chapter is Dictionary and saved_chapter.get("wait_pc") == _chapter_line.wait_pc \
				and saved_chapter.get("reading") is Dictionary:
			_chapter_text.restore(saved_chapter.reading)
			_line_pending = bookmark.get("line_unrevealed") == true
			_chapter_read_noted = not _line_pending
			_sync_chapter_text()
	elif was_line and bookmark.get("line_unrevealed") == true:
		_line_pending = true
		_reveal_line()
	return true


func _chapter_bookmark_voice(value: Dictionary) -> Dictionary:
	var presentation := value.duplicate(true)
	var sounds: Dictionary = presentation.get("sounds", {})
	if int(_ot_playback["h9_3_4"]) != 1 or _ot_playback["voice_group12_enabled"] != true:
		presentation["voice"] = ""
		presentation["ot_chapter_voice"] = {"source_chapter": true}
		sounds.erase("voice")
		return presentation
	var volume := ChapterAudio.chapter_voice_db(int(_ot_playback["voice_group12_volume"]))
	var path: String = presentation.get("voice", "")
	presentation["ot_chapter_voice"] = {"source_chapter": true}
	if not path.is_empty():
		presentation["ot_chapter_voice"].merge({"path": path, "volume_db": volume})
	if sounds.get("voice") is Dictionary:
		sounds["voice"]["volume_db"] = volume
	return presentation


func _restore_navigation(bookmark: Dictionary, replay_voice: bool) -> void:
	if _np_credits_active():
		var runtime: Dictionary = bookmark.get("runtime", {})
		var index: int = _navigation.np_current_log_index(runtime, str(_state.get("epoch", "")))
		if (not replay_voice or index < 0 or not _valid_bookmark(bookmark)
				or not _request_np_driver_transfer("history", index, {"bookmark": bookmark, "replay_voice": replay_voice})):
			_navigation.finish_restore(false)
		return
	var succeeded := _valid_bookmark(bookmark) and _restore_bookmark(bookmark, replay_voice)
	_navigation.finish_restore(succeeded)
	if succeeded:
		_profile_dirty = true


func _open_navigation(flow: bool) -> void:
	if _session.flow_ota_cold_opening_active():
		return
	if _prelude_active() and (not _navigation.uses_chapter_directory() or _state.get("kind") != "line"):
		return
	if _session.replay_projection_active():return
	if not _available or not _playing or _overlay != null:
		return
	if _state.get("kind") == "action" and (flow or _session.np_r10_active_driver_ticket().is_empty()):
		return
	_remember_focus()
	_overlay = _navigation
	_set_story_paused(true)
	if flow:
		_navigation.open_flow()
	else:
		_navigation.open_log(_prelude_active())


func _navigation_closed() -> void:
	if _overlay == _navigation:
		_finish_overlay()


func _open_overlay(overlay: Control) -> void:
	if _overlay != null or _confirm.visible or _cinema_owns_input() or not _chapter_skip_menu.is_empty():
		return
	_remember_focus()
	_overlay = overlay
	_set_story_paused(true)
	overlay.show()
	if overlay == _settings:
		_connect_credits_focus()
	overlay.get_node("Card/Close").grab_focus()


func _remember_focus() -> void:
	_reading_click = ""
	_right_click_context = -1
	_force_skip_keys.clear()
	_chapter_modifier_keys.clear()
	_prior_focus = get_viewport().gui_get_focus_owner()


func _close_overlay() -> void:
	if _overlay == _navigation:
		_navigation.close()
	elif _overlay != null:
		_overlay.hide()
		_finish_overlay()


func _finish_overlay() -> void:
	if _overlay == _slots:
		_save_candidate = {}
	_overlay = null
	_set_story_paused(false)
	var kind := String(_state.get("kind", ""))
	var prior_usable := is_instance_valid(_prior_focus) and _prior_focus.is_visible_in_tree()
	if kind == "line":
		_next.grab_focus()
	elif prior_usable and (kind != "choice" or _choice_rows.is_ancestor_of(_prior_focus)):
		_prior_focus.grab_focus()
	else:
		_focus_base()
	_prior_focus = null


func _open_slots(mode: String) -> void:
	if _session.flow_ota_cold_opening_active():
		return
	if _prelude_active():
		if mode == "save" and _prelude_opening.chapter_picker_active() and _state.get("kind") == "line":
			_prelude_opening.save_product_chapter()
			_next.grab_focus()
		return
	if mode=="save" and _session.replay_projection_active():return
	if _playing and not _session.np_r10_storage_allowed(mode):
		return
	if not _available or _overlay != null or _confirm.visible:
		return
	if _state.get("kind") == "action" and (mode != "load" or _session.np_r10_active_driver_ticket().is_empty()):
		return
	if mode == "save" and _state.get("kind") not in ["line", "choice"]:
		return
	_slot_mode = mode
	_save_candidate = _bookmark() if mode == "save" else {}
	$Slots/Card/Heading.text = "存档" if mode == "save" else "读档"
	_slot_note.text = ""
	_rebuild_slots()
	_open_overlay(_slots)


func _rebuild_slots() -> void:
	_clear_rows(_slot_rows)
	for index in range(1, SLOT_COUNT + 1):
		var key := Storage.slot_key(index)
		var slot := Storage.metadata(key)
		var slot_text := "%02d    空" % index
		if not slot.is_empty():
			var product := String(slot.get("product", ""))
			slot_text = "%02d    %s    %s" % [index, _product_labels.get(product, product),
				slot.get("time", "")]
		var button := _make_button(slot_text, 59)
		button.name = "Slot%d" % index
		button.disabled = _slot_mode == "load" and slot.is_empty()
		button.pressed.connect(_select_slot.bind(key, not slot.is_empty()))
		_slot_rows.add_child(button)


func _select_slot(key: String, occupied: bool) -> void:
	if _slot_mode == "load":
		if _np_credits_active():
			if occupied and not _session.np_r10_active_driver_ticket().is_empty():
				_ask("读取此存档？当前剧情会结束。", _load_slot.bind(key))
		else:
			_load_slot(key)
	elif occupied:
		_ask("覆盖这个存档？", _save_slot.bind(key))
	else:
		_save_slot(key)


func _save_slot(key: String) -> void:
	var checkpoint := _save_candidate
	if not _valid_bookmark(checkpoint):
		_slot_note.text = "暂时无法保存当前位置。请推进到下一句或选择处再试。"
		return
	var payload := {"schema": SAVE_SCHEMA, "bookmark": checkpoint,
		"history": _navigation.export_history(true), "progress": _session.profile()}
	var summary := {"time": Time.get_datetime_string_from_system(false, true), "product": _current_product}
	if not Storage.write(key, payload, summary):
		_slot_note.text = "无法写入存档。请检查磁盘空间和写入权限。"
		return
	_slot_note.text = "存档已保存。"
	_rebuild_slots()
	_profile_dirty = true
	_flush_profile()


func _load_slot(key: String) -> void:
	var custody := {}
	if (not _playing and not _profile_dirty and not _loaded_profile_custody.is_empty()
			and var_to_bytes(_session.profile()) == _loaded_profile_progress):
		custody = _loaded_profile_custody
	var read := Storage.read_slot(key, custody)
	var payload: Dictionary = read.get("payload", {})
	var reused: bool = read.get("reuses_loaded_history") == true
	# This original restore adapter needs its saved predecessor rows.
	if reused:
		var runtime: Variant = payload.bookmark.get("runtime")
		if runtime is Dictionary and runtime.get("reference") == SlotCarry.TARGET:
			payload = Storage.read(key)
			reused = false
	if payload.get("schema") != SAVE_SCHEMA or not _valid_bookmark(payload.get("bookmark")):
		_slot_note.text = "这个存档已损坏，或与当前剧本版本不匹配。"
		return
	if not reused and (not payload.get("history") is Dictionary or not payload.get("progress") is Dictionary):
		_slot_note.text = "无法读取这个存档的进度。"
		return
	if _np_credits_active():
		var slot := key.trim_prefix("slot-").to_int()
		if (slot < 1 or slot > SLOT_COUNT or key != Storage.slot_key(slot)
				or not _request_np_driver_transfer("load", slot, {"slot_key": key})):
			_slot_note.text = "当前演出不能切换到这个存档。"
		return
	if reused:
		if not _restore_bookmark(payload.bookmark, false):
			_slot_note.text = "无法恢复这个存档的剧情位置。"
			return
		_close_overlay()
		_flush_profile()
		return
	_apply_loaded_slot(payload)


func _apply_loaded_slot(payload: Dictionary) -> bool:
	var bookmark: Dictionary = payload.bookmark
	var audio_donor := _np_legacy_visual.prepared_audio_donor_id(bookmark.runtime, bookmark.presentation)
	var history := _navigation.prepare_history(payload.history, audio_donor)
	# The prepared transaction owns the imported rows until restoration
	# succeeds. The detached input must not survive into the profile write.
	payload.erase("history")
	if not history.is_empty():
		var carry := _presentation.prepare_ot_carry_bookmark(bookmark,history)
		if carry.has("failure"):
			push_warning(str(carry.failure))
			_slot_note.text = "无法恢复这个存档的剧情位置。"
			return false
		bookmark = carry.bookmark
		history = carry.history
	var runtime: Dictionary = bookmark.runtime
	var np_slot: bool = runtime.has("np_r10_sha256") and runtime.reference.get("source") == "NP"
	if history.is_empty() or not _restore_bookmark(bookmark, false,
			_commit_loaded_history.bind(history, np_slot), payload.progress, history.get("prepared_line_bookmark", {})):
		_slot_note.text = "无法恢复这个存档的剧情位置。"
		return false
	_close_overlay()
	if not np_slot:
		_flush_profile()
	return true


func _commit_loaded_history(history: Dictionary, np_slot: bool) -> void:
	_navigation.commit_prepared_history(history)
	history.clear()
	_profile_dirty = true
	# NP short voices resume after the synchronous profile write. A newly
	# revealed line can still mark the profile dirty separately.
	if np_slot:
		_flush_profile()


func _load_profile() -> void:
	if _navigation.uses_chapter_directory():
		_navigation.put_prelude_read_archive(PreludeFlowStorage.load_frames())
		if not _navigation._history.load_prelude_log():
			push_warning("无法载入前奏诗的台词日志")
	var read := Storage.read_profile(PROFILE_KEY)
	var profile: Dictionary = read.get("payload", {})
	if profile.is_empty():
		if not Storage.metadata(PROFILE_KEY).is_empty():
			_title_status.text = "已读记录无法载入。你仍可以开始游戏或读取存档。"
		return
	var has_schema: bool = profile.get("schema") == PROFILE_SCHEMA
	var has_payload: bool = profile.get("history") is Dictionary and profile.get("progress") is Dictionary
	if not has_schema or not has_payload or not _navigation.import_history(profile.history):
		_title_status.text = "已读记录无法载入。你仍可以开始游戏或读取存档。"
		return
	_loaded_profile_custody = read.get("custody", {})
	var progress: Dictionary = profile.progress
	if _navigation.uses_chapter_directory():
		progress = FlowProgress.restore_legacy(progress, {"custody": _loaded_profile_custody, "history": _navigation._history})
		if progress != profile.progress:
			_profile_dirty = true
	_session.load_profile(progress)


func _flush_profile() -> bool:
	if not _available:
		return false
	if not _navigation._history.flush_prelude_log():
		push_warning("无法保存前奏诗的台词日志")
	_flush_prelude_flow()
	if not _profile_dirty:
		return true
	_last_profile_write = int(Time.get_unix_time_from_system())
	var profile := {"schema": PROFILE_SCHEMA, "history": _navigation.export_history(true),
		"progress": _session.profile()}
	if Storage.write(PROFILE_KEY, profile):
		_profile_dirty = false
		return true
	push_warning("无法保存正式版的已读进度")
	return false


func _flush_prelude_flow() -> void:
	var reads_saved := true
	if _prelude_flow_dirty:
		var status := PreludeFlowStorage.save_frames_outcome(_navigation.prelude_read_archive())
		reads_saved = status.reads
		_prelude_flow_dirty = not status.pictures
		if not status.pictures:
			push_warning("无法保存前奏诗的流程图预览")
	if reads_saved and not _navigation.flush_prelude_traversals():
		push_warning("无法保存前奏诗的原跨场路线")


func _load_settings() -> void:
	var settings := ConfigFile.new()
	# Explicit shipped reference profile for fresh starts; never override a
	# present actual source setting. EB8=0 is declared product reference choice.
	_reference_audio_settings={"mode":"reference_approximate","H9_3_2":1,"H9_3_6":256,"H9_0_13":0,"app_EB8":1}
	var explicit_modifier:Variant=null
	if settings.load(SETTINGS_PATH) == OK:
		for field in RefAudioContext.SETTINGS_FIELDS:
			if settings.has_section_key(RefAudioContext.SECTION,field):_reference_audio_settings[field]=settings.get_value(RefAudioContext.SECTION,field)
		for field in ["H9_3_2","H9_3_6","H9_0_13","app_EB8"]:
			if settings.has_section_key("ot_source_se",field):
				_reference_audio_settings[field]=settings.get_value("ot_source_se",field)
		_continue_voice = bool(settings.get_value("reading", "continue_voice", true))
		if settings.get_value("reading", "credits_presentation", CREDITS_ORIGINAL) == CREDITS_SUBTITLED:
			_credits_mode = CREDITS_SUBTITLED
		_load_ot_playback_settings(settings)
		var attached: Variant = settings.get_value("ota_playback", "show_attached_effects", true)
		if attached is bool:
			_ota_effects_enabled = attached
		var stop_voice: Variant = settings.get_value("ota_playback", "stop_voice_on_choice", 1)
		if stop_voice is int and stop_voice >= 0 and stop_voice <= 255:
			_ota_stop_voice_on_choice = stop_voice
		for key: String in NP_SETTINGS_LABELS:
			if not settings.has_section_key(NP_SETTINGS_SECTION, key):
				continue
			var np_setting: Variant = settings.get_value(NP_SETTINGS_SECTION, key)
			if np_setting is bool:
				_np_settings[key] = np_setting
	if _np_settings_menus.is_empty():
		_install_np_settings()
	_apply_np_settings()
	_presentation.set_ota_effects_enabled(_ota_effects_enabled)
	if _session.has_method("set_ot_chapter_settings"):
		_session.call("set_ot_chapter_settings", _ot_playback.duplicate())
	if settings.has_section_key(RefAudioContext.SECTION,"app_EB8") or settings.has_section_key("ot_source_se","app_EB8"):
		explicit_modifier=_reference_audio_settings.app_EB8
	_load_reference_effects(settings,explicit_modifier)
	_configure_reference_audio()
	_reference_audio_toggle.set_pressed_no_signal(_reference_audio_settings.mode=="reference_approximate")
	_continue_voice_setting.set_pressed_no_signal(_continue_voice)
	_credits_picker.select(1 if _credits_mode == CREDITS_SUBTITLED else 0)


func _install_np_settings() -> void:
	var card: Panel = _settings.get_node("Card")
	var button := MenuButton.new()
	button.name = "NPSettings"
	button.text = "明日香篇设置"
	button.position = Vector2(378, 25)
	button.size = Vector2(210, 48)
	card.add_child(button)
	button.focus_mode = Control.FOCUS_ALL
	_connect_credits_focus()
	for key: String in NP_SETTINGS_LABELS:
		var values := PopupMenu.new()
		values.name = key
		values.add_radio_check_item("原配置", 0)
		values.add_radio_check_item("开启", 1)
		values.add_radio_check_item("关闭", 2)
		values.id_pressed.connect(_set_np_setting.bind(key))
		button.get_popup().add_child(values)
		button.get_popup().add_submenu_item(NP_SETTINGS_LABELS[key], key)
		_np_settings_menus[key] = values


func _apply_np_settings() -> void:
	_session.set_np_r10_settings(NP_ORIGINAL_DEFAULTS.merged(_np_settings, true))
	for key: String in _np_settings_menus:
		var value: Variant = _np_settings.get(key)
		var selected := 0 if value == null else (1 if value else 2)
		var menu: PopupMenu = _np_settings_menus[key]
		for index in menu.item_count:
			menu.set_item_checked(index, index == selected)


func _set_np_setting(id: int, key: String) -> void:
	if id == 0:
		_np_settings.erase(key)
	else:
		_np_settings[key] = id == 1
	_apply_np_settings()
	var cfg := ConfigFile.new()
	var status := cfg.load(SETTINGS_PATH)
	if status != OK and status != ERR_FILE_NOT_FOUND:
		return
	if _np_settings.has(key):
		cfg.set_value(NP_SETTINGS_SECTION, key, _np_settings[key])
	elif cfg.has_section_key(NP_SETTINGS_SECTION, key):
		cfg.erase_section_key(NP_SETTINGS_SECTION, key)
	if cfg.save(SETTINGS_PATH) != OK:
		push_warning("无法保存明日香篇设置")


func _load_ot_playback_settings(settings: ConfigFile) -> void:
	for key: String in OT_PLAYBACK_DEFAULTS:
		var fallback: Variant = OT_PLAYBACK_DEFAULTS[key]
		var saved: Variant = settings.get_value("ot_playback", key, fallback)
		if typeof(saved) != typeof(fallback):
			continue
		if saved is int:
			var limit := 255
			if key == "voice_group12_volume":
				limit = 256
			elif key == "h9_1_7":
				limit = 0xFFFFFFFF
			if saved < 0 or saved > limit:
				continue
		_ot_playback[key] = saved


func _save_voice_setting(enabled: bool) -> void:
	_continue_voice = enabled
	if not enabled and not _presentation.has_current_voice():
		_presentation.stop_voice()
	_save_reading_setting("continue_voice", enabled)


func _install_credits_setting() -> void:
	var card: Panel = _settings.get_node("Card")
	card.offset_top -= 49.0
	card.offset_bottom += 49.0
	var caption := Label.new()
	caption.name = "CreditsPresentationLabel"
	caption.position = Vector2(36, 388)
	caption.text = "角色片尾"
	caption.add_theme_color_override("font_color", Color(0.80, 0.81, 0.83))
	card.add_child(caption)
	var help: Label = card.get_node("Help")
	help.position.y = 512.0
	_credits_picker = OptionButton.new()
	_credits_picker.name = "CreditsPresentation"
	_credits_picker.position = Vector2(32, 420)
	_credits_picker.size = Vector2(746, 63)
	_credits_picker.add_theme_font_size_override("font_size", 23)
	_credits_picker.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	_credits_picker.add_item("原版职员表")
	_credits_picker.add_item("字幕版 MP4（仅适用已匹配的角色片尾）")
	card.add_child(_credits_picker)
	_credits_picker.item_selected.connect(_select_credits_mode)
	var window_mode: OptionButton = card.get_node("WindowMode")
	window_mode.item_selected.connect(func(_index: int) -> void: _connect_credits_focus())
	get_window().size_changed.connect(_connect_credits_focus)


func _connect_credits_focus() -> void:
	var card: Panel = _settings.get_node("Card")
	var window_mode: OptionButton = card.get_node("WindowMode")
	var window_size: OptionButton = card.get_node("WindowSize")
	var close_button: Button = card.get_node("Close")
	_credits_picker.focus_next = ^"../Close"
	_credits_picker.focus_previous = ^"../WindowMode" if window_size.disabled else ^"../WindowSize"
	window_mode.focus_next = ^"../CreditsPresentation" if window_size.disabled else ^"../WindowSize"
	window_size.focus_next = ^"../CreditsPresentation"
	close_button.focus_previous = ^"../CreditsPresentation"
	if _reference_effect_toggle!=null and _reference_effect_skip_toggle!=null and _reference_effect_modifier!=null and _reference_audio_toggle!=null:
		_credits_picker.focus_next=^"../ReferenceAudio"
		_reference_audio_toggle.focus_previous=^"../CreditsPresentation"
		_reference_audio_toggle.focus_next=^"../ReferenceEffects"
		_reference_effect_toggle.focus_previous=^"../ReferenceAudio"
		_reference_effect_toggle.focus_next=^"../ReferenceEffectHeld"
		_reference_effect_skip_toggle.focus_previous=^"../ReferenceEffects"
		_reference_effect_skip_toggle.focus_next=^"../ReferenceEffectModifier"
		_reference_effect_modifier.focus_previous=^"../ReferenceEffectHeld"
		_reference_effect_modifier.focus_next=^"../Close"
		close_button.focus_previous=^"../ReferenceEffectModifier"
	var np_menu := card.get_node_or_null("NPSettings") as MenuButton
	if np_menu != null:
		var previous := close_button.focus_previous
		var predecessor := close_button.get_node_or_null(previous) as Control
		if predecessor != null:
			predecessor.focus_next = ^"../NPSettings"
			np_menu.focus_previous = previous
		np_menu.focus_next = ^"../Close"
		close_button.focus_previous = ^"../NPSettings"


func _select_credits_mode(index: int) -> void:
	_credits_mode = CREDITS_SUBTITLED if index == 1 else CREDITS_ORIGINAL
	_apply_credits_preference()
	_save_reading_setting("credits_presentation", _credits_mode)


func _apply_credits_preference() -> void:
	var profile: Dictionary = _session.profile()
	profile["credits_presentation"] = _credits_mode
	_session.load_profile(profile)


func _save_reading_setting(key: String, value: Variant) -> void:
	var settings := ConfigFile.new()
	var error := settings.load(SETTINGS_PATH)
	if error == OK or error == ERR_FILE_NOT_FOUND:
		settings.set_value("reading", key, value)
		if settings.save(SETTINGS_PATH) != OK:
			push_warning("无法保存阅读设置")


func _ask(prompt: String, task: Callable) -> void:
	_confirmation_task = task
	_confirm.dialog_text = prompt
	_confirm.popup_centered()


func _confirm_selected() -> void:
	var task := _confirmation_task
	_discard_confirmation()
	if task.is_valid():
		task.call()


func _discard_confirmation() -> void:
	_confirmation_task = Callable()


func _request_title() -> void:
	if _session.flow_ota_cold_opening_active():
		return
	if _overlay != null or _cinema_owns_input():
		return
	if _np_credits_active():
		if not _session.np_r10_active_driver_ticket().is_empty():
			_ask("返回标题？当前未保存的位置会丢失。", _request_np_driver_transfer.bind("title", 0, {}))
		return
	if _prelude_active() and _prelude_opening.chapter_picker_active() and _state.get("kind") == "line":
		_ask("返回章节选择？", Callable(_prelude_opening, "request_chapter_return"))
		return
	_ask("返回标题？当前未保存的位置会丢失。", _show_title)


func _np_credits_active() -> bool:
	return (_playing and _state.has("np_r10_sha256") and _state.get("kind") == "action"
		and _state.get("step") == "end_oretuba/CODE/1624")


func _request_np_driver_transfer(mode: String, value: int, data: Dictionary) -> bool:
	var ticket: Dictionary = _session.np_r10_active_driver_ticket()
	if ticket.is_empty() or not _np_credits_active() or not _np_driver_transfer.is_empty():
		return false
	var words := {"494": 1, "4D8": -1, "430": 0, "434": 0, "424": 0}
	var emitter: String
	match mode:
		"history":
			emitter = "logwnd/FILE/8583"
			words["4D8"] = value
		"load":
			emitter = "loadusdt/FILE/199"
			words["430"] = 1
			words["434"] = value
		"title":
			emitter = "gotitle/FILE/167"
			words["424"] = 1
		_:
			return false
	_np_driver_transfer = {"mode": mode, "ticket": ticket, "data": data.duplicate(true)}
	if not _presentation.np_r10_request_driver_cancel(ticket, {"source": emitter, "words": words}):
		_np_driver_transfer.clear()
		return false
	return true


func _finish_np_driver_transfer(state: Dictionary) -> bool:
	if (state.get("step") != "scrmain/FILE/658" or _np_driver_transfer.is_empty()
			or state.get("epoch") != _np_driver_transfer["ticket"].get("epoch")):
		return false
	var pending := _np_driver_transfer
	_np_driver_transfer = {}
	var data: Dictionary = pending["data"]
	var result: String = state.get("np_return", "")
	var restored := false
	match pending["mode"]:
		"history":
			restored = (result == "restore_original_history_frame" and _valid_bookmark(data.get("bookmark"))
				and _restore_bookmark(data["bookmark"], data["replay_voice"]))
			_navigation.finish_restore(restored)
		"load":
			if result == "open_original_save_before_new_driver":
				# The old driver has ended. Its parent reads the requested slot now.
				var payload := Storage.read(data["slot_key"])
				if (payload.get("schema") == SAVE_SCHEMA and _valid_bookmark(payload.get("bookmark"))
						and payload.get("history") is Dictionary and payload.get("progress") is Dictionary):
					restored = _apply_loaded_slot(payload)
		"title":
			if result == "title_usable":
				_show_title()
				return true
	if not restored:
		_close_overlay()
		_show_title()
		_title_status.text = "未能恢复所选剧情位置。"
	else:
		_profile_dirty = true
	return true


func _show_title(publish_title := true) -> void:
	var back_to_flow := _flow_route_page
	_flow_route_page = ""
	_navigation.clear_current_reference()
	_navigation.clear_prelude_tickets()
	_np_legacy_visual.clear()
	if _prelude_active():
		_prelude_opening.close()
	_np_reader_layout.set_active(false)
	_np_driver_transfer.clear()
	_np_fast_input.clear()
	_force_skip_keys.clear()
	_restore_source_dialogue_font()
	_session.abandon_ot_replay_projection()
	_flush_profile()
	_playing = false
	_state = {}
	_toolbar_input.synchronize(_state, _held_gestures, false)
	_action_token = null
	_cinema_token = null
	_chapter_line = {}
	_chapter_fade = {}
	_chapter_skip_menu = {}
	_force_skip_keys.clear()
	_chapter_modifier_keys.clear()
	_reading_click = ""
	_right_click_context = -1
	_presentation.clear_presentation()
	_reset_dialogue_window()
	_story.hide()
	OTABodyFormat.set_text(_message, "")
	if not publish_title:
		return
	_title.show()
	_focus_base()
	state_changed.emit({"kind": "title"})
	if not back_to_flow.is_empty():
		_open_title_flow.call_deferred(back_to_flow)


func _stop_at_boundary(state: Dictionary) -> void:
	if _prelude_active():
		_show_status("前奏诗", str(state.get("reason", "")))
		return
	var reference := _reference(state)
	var source := String(reference.get("source", ""))
	var scene := String(reference.get("scene", ""))
	var step := String(reference.get("step", ""))
	var location := "%s %s %s" % [source, scene, step]
	var reason := String(state.get("reason", state.get("message", "")))
	_show_status("这里暂时无法继续", "当前剧情遇到未能完成的演出或流程。\n%s" % location.strip_edges())
	push_warning("正式剧情停止在 %s [%s]" % [location.strip_edges(), reason])


func _show_status(heading: String, note: String) -> void:
	_status.show()
	_status_heading.text = heading
	_status_note.text = note
	if _overlay == null:
		_return.grab_focus()


func _focus_base() -> void:
	if _title.visible:
		_focus_first(_products)
	elif _choice.visible:
		_focus_first(_choice_rows)
	elif _next.is_visible_in_tree():
		_next.grab_focus()
	elif _return.is_visible_in_tree():
		_return.grab_focus()


func _focus_first(rows: Container) -> void:
	for child: Node in rows.get_children():
		if child is Button and not child.disabled:
			child.grab_focus()
			return


func _make_button(text: String, height: float) -> Button:
	var button := Button.new()
	button.custom_minimum_size.y = height
	button.text = text
	button.alignment = HORIZONTAL_ALIGNMENT_LEFT
	button.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	return button


func _clear_rows(rows: Container) -> void:
	for child: Node in rows.get_children():
		rows.remove_child(child)
		child.queue_free()


func _reveal_line() -> void:
	_message.visible_characters = -1
	if not _line_pending:
		return
	_line_pending = false
	if _session.replay_projection_active():return
	var item := _state.duplicate(false)
	item["text"] = _message.text
	item["speaker"] = _speaker.text
	var marked_np: bool = _state.has("np_r10_sha256") and _session.np_r10_note_page_read(_reference(_state))
	if _navigation.note_line(str(_state.get("epoch", "")), item, _bookmark()) or marked_np:
		_profile_dirty = true


func _sync_chapter_text() -> void:
	if _chapter_text.phase == "wait" and not _chapter_read_noted:
		_chapter_read_noted = true
		if _session.has_method("note_ot_chapter_revealed"):
			_session.call("note_ot_chapter_revealed", _chapter_line_receipt("revealed"))
	if _chapter_text.phase in ["wait", "accepted", "skip"]:
		_reveal_line()
	else:
		_message.visible_characters = _chapter_text.visible_count


func _tick_chapter_text(delta: float) -> void:
	var accepted := _chapter_text.tick(delta)
	_sync_chapter_text()
	if not accepted.is_empty():
		var ref := _reference(_state)
		var receipt := _chapter_line_receipt(accepted)
		if accepted == "auto":
			receipt["timing_ready"] = true
			receipt["voice_idle"] = true
		var next: Dictionary = _session.call("advance", receipt)
		if next.get("kind") == "line" and _reference(next) == ref:
			_chapter_text.reject()
			return
		_present(next)
		return
	if _chapter_text.phase != "wait" or _chapter_line.get("auto_allowed", false) != true:
		return
	var delay := float(_chapter_line.get("auto_wait_ms", _ot_playback["h9_1_7"])) / 1000.0
	if _chapter_line.get("auto_active", false) == true and _chapter_text.waited > delay and not _chapter_voice_busy():
		_chapter_text.accept("auto")


func _chapter_line_receipt(method: String) -> Dictionary:
	var ref := _reference(_state)
	return {"chapter_wait_pc": _chapter_line.wait_pc, "epoch": ref.get("epoch"),
		"visit_id": ref.get("visit_id"), "step": ref.get("step"), "kind": method,
		"native_ready": true, "glyph_ready": true}


func _chapter_confirm_edge(reveal_only: bool) -> void:
	var frame := Engine.get_process_frames()
	if frame == _chapter_edge_frame or _chapter_text.phase not in ["glyphs", "wait"]:
		return
	_chapter_edge_frame = frame
	_chapter_text.press(reveal_only)
	_sync_chapter_text()


func _chapter_voice_busy() -> bool:
	if _presentation.has_method("chapter_voice_playing"):
		return _presentation.call("chapter_voice_playing") == true
	return _presentation.snapshot().get("sounds", {}).has("voice")


func _story_toolbar_available() -> bool:
	if _session.flow_ota_cold_opening_active():
		return false
	if _presentation.has_method("np_r10_owns_input") and _presentation.call("np_r10_owns_input") == true:
		return false
	return _toolbar_input.toolbar_available(_cinema_owns_input(), not _chapter_skip_menu.is_empty())


func _is_r23a_closing(state: Dictionary) -> bool:
	var action: Dictionary = state.get("action", {})
	var args: Dictionary = action.get("args", {})
	return action.get("command") == "control.service" and args.get("service") == "otr-23a-close"


func _fade_dialogue_window(duration_ms: int) -> void:
	if not _is_r23a_closing(_state) or not _dialogue.visible or duration_ms <= 0:
		return
	_reset_dialogue_window()
	_dialogue_fade = create_tween()
	_dialogue_fade.tween_property(_dialogue, "modulate:a", 0.0, duration_ms / 1000.0)
	if _overlay != null:
		_dialogue_fade.pause()


func _reset_dialogue_window() -> void:
	if _dialogue_fade != null and _dialogue_fade.is_valid():
		_dialogue_fade.kill()
	_dialogue_fade = null
	_dialogue.modulate.a = 1.0


func _set_story_paused(paused: bool) -> void:
	if _prelude_active():
		_prelude_opening.set_paused(paused)
	if paused:
		_np_fast_input.clear()
	_presentation.set_paused(paused)
	_np_legacy_visual.set_paused(paused)
	if _dialogue_fade != null and _dialogue_fade.is_valid():
		if paused:
			_dialogue_fade.pause()
		else:
			_dialogue_fade.play()


func _process(delta: float) -> void:
	if _prelude_active():
		if _state.get("kind") == "line" and _overlay == null and not _confirm.visible and _message.visible_characters >= 0:
			_revealed += delta * 45.0
			_message.visible_characters = int(_revealed)
			if _message.visible_characters >= _message.get_total_character_count():
				_reveal_line()
		return
	if not _playing:
		return
	_toolbar.visible = _story_toolbar_available()
	if _overlay != null or _confirm.visible:
		if not _chapter_line.is_empty() and _chapter_text.phase == "wait" \
				and _chapter_line.get("auto_active", false) == true:
			_chapter_text.waited = 0.0 if _overlay == _settings else _chapter_text.waited + delta
		return
	if not _chapter_fade.is_empty():
		_tick_chapter_dialogue_fade(delta)
		return
	if not _ota_message_fade.is_empty():
		var elapsed := minf(0.75, float(_ota_message_fade.elapsed) + delta)
		_ota_message_fade.elapsed = elapsed
		_dialogue.modulate.a = roundf(255.0 * (1.0 - elapsed / 0.75)) / 255.0
		if elapsed >= 0.75:
			_retire_ota_message_fade("natural", "")
		return
	if not _ota_voiced_prompt.is_empty():
		_revealed += delta * CHARS_PER_SECOND
		var amount := int(_revealed)
		if amount >= _message.get_total_character_count():
			_finish_ota_voiced_prompt()
		else:
			_message.visible_characters = amount
		return
	if not _dialogue.visible or _state.get("kind") != "line":
		return
	if _state.has("np_r10_sha256") and not _np_fast_input.is_empty():
		var page: Dictionary = _session.np_r10_page_context(_reference(_state))
		if page.get("c210") == true:
			_advance("fast")
			return
	if not _force_skip_keys.is_empty() and _chapter_skip_menu.is_empty() and not _cinema_owns_input():
		_force_skip_delay -= delta
		if _force_skip_delay <= 0.0:
			_force_skip_delay = FORCE_SKIP_INTERVAL
			if _chapter_line.is_empty():
				_force_skip_advanced = true
				_reveal_line()
				_advance("fast")
				return
			_chapter_confirm_edge(false)
	if not _chapter_line.is_empty():
		_tick_chapter_text(delta)
		return
	if _message.visible_characters < 0:
		return
	_revealed += delta * CHARS_PER_SECOND
	var revealed := int(_revealed)
	if revealed >= _message.get_total_character_count():
		_reveal_line()
	else:
		_message.visible_characters = revealed


func _input(event: InputEvent) -> void:
	if _prelude_active() and not _cinema_owns_input():
		_prelude_opening.observe_finish_input(event)
	_reference_effect_context.observe(event)
	_reference_audio_context.observe(event)
	if event is InputEventKey and (event.keycode == KEY_CTRL or event.physical_keycode == KEY_CTRL):
		if not event.pressed or event.is_canceled():
			_np_fast_input.erase(Vector2i(event.device, event.location))
	if _consume_np_shortcut(event) or _consume_np_device_input(event):
		get_viewport().set_input_as_handled()
		return
	if _state.get("action", {}).get("command") == "ota.chapter_eyecatch" and event is InputEventKey \
			and (event.keycode in [KEY_CTRL, KEY_SHIFT] or event.physical_keycode in [KEY_CTRL, KEY_SHIFT]) \
			and _presentation.request_story_action_input(event):
		if (event.keycode == KEY_CTRL or event.physical_keycode == KEY_CTRL) \
				and (not event.pressed or event.is_canceled()):
			_force_skip_keys.erase(Vector2i(event.device, event.location))
		get_viewport().set_input_as_handled()
		return
	if event is InputEventKey and (event.keycode == KEY_CTRL or event.physical_keycode == KEY_CTRL):
		var side := Vector2i(event.device, event.location)
		if not event.pressed or event.is_canceled():
			_force_skip_keys.erase(side)
		elif (not event.echo and _playing and _overlay == null and not _confirm.visible
				and _state.has("np_r10_sha256") and _state.get("kind") == "line"):
			_np_fast_input[side] = true
		elif not event.echo and _playing and _overlay == null and not _confirm.visible and not _state.has("np_r10_sha256") \
				and (_state.get("kind") == "line" or _ota_audio_wait_owner == "timer0") and _chapter_skip_menu.is_empty() and not _cinema_owns_input():
			if _force_skip_keys.is_empty():
				_force_skip_advanced = false
			_force_skip_keys[side] = true
			_force_skip_delay = 0.0
		get_viewport().set_input_as_handled()
		return
	var gesture := _physical_gesture(event)
	var fresh := event.is_pressed() and not event.is_echo() and not _held_gestures.has(gesture)
	if _presentation.ota_notice_active() and _overlay == null:
		_presentation.request_ota_notice_input(event)
		get_viewport().set_input_as_handled()
		return
	var consumed_by_cinema := _consume_cinema_input(event)
	var consumed_pointer := _toolbar_input.capture_pointer(event, gesture)
	if consumed_by_cinema or consumed_pointer:
		get_viewport().set_input_as_handled()
		return
	if _confirm.visible:
		return
	if _playing and _overlay == null and _state.get("kind") == "choice" and _state.has("np_r10_sha256") \
			and event is InputEventKey and event.keycode == KEY_ESCAPE:
		if fresh and not event.is_canceled():
			_choose("original_cancel")
		get_viewport().set_input_as_handled()
		return
	if (not _ota_message_fade.is_empty() or not _ota_voiced_prompt.is_empty()) \
			and _overlay == null and fresh and not event.is_canceled():
		var primary: bool = event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT
		var confirm: bool = event is InputEventKey and event.keycode in [KEY_ENTER, KEY_KP_ENTER]
		if primary or confirm:
			_ota_wait_releases[gesture] = true
			if not _ota_message_fade.is_empty():
				_retire_ota_message_fade("early_input", "primary" if primary else "enter")
			else:
				_finish_ota_voiced_prompt()
			get_viewport().set_input_as_handled()
			return
	if _consume_ota_wait_input(event, fresh, gesture):
		get_viewport().set_input_as_handled()
		return
	if _consume_ota_choice_cancel(event, fresh, gesture):
		get_viewport().set_input_as_handled()
		return
	if _consume_chapter_key(event, fresh):
		get_viewport().set_input_as_handled()
		return
	if _toolbar_input.automatic:
		if not _toolbar_input.hits_toolbar_button(_toolbar, event):
			_presentation._input(event)
		get_viewport().set_input_as_handled()
		return
	if _playing and _overlay == null and _state.get("kind") == "line" and _chapter_line.is_empty():
		if _toolbar_input.is_reading_key(event, get_viewport().gui_get_focus_owner(), _next):
			if fresh and not event.is_canceled():
				_advance()
			get_viewport().set_input_as_handled()
			return
	if _consume_chapter_click(event, fresh):
		get_viewport().set_input_as_handled()
		return
	if _consume_reading_wheel(event):
		get_viewport().set_input_as_handled()
		return
	var is_right: bool = event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_RIGHT
	var is_escape: bool = event is InputEventKey and event.keycode == KEY_ESCAPE and not event.echo
	if is_right and (_playing or _overlay != null):
		_handle_right_click(event as InputEventMouseButton)
		get_viewport().set_input_as_handled()
	elif _overlay != null and is_escape:
		if not event.is_pressed():
			_return_from_overlay()
		get_viewport().set_input_as_handled()


func _poll_ota_audio_wait(owner: String, token: Variant) -> Dictionary:
	if token != _action_token or owner != _ota_audio_wait_owner:
		return {"abort": true}
	var confirmed := _ota_audio_wait_confirmed
	_ota_audio_wait_confirmed = false
	return {"held": owner == "timer0" and not _force_skip_keys.is_empty(),
		"confirm": confirmed and owner == "timer0", "cancel": confirmed and owner != "timer0"}


func _consume_ota_wait_input(event: InputEvent, fresh: bool, gesture: String) -> bool:
	if not event.is_pressed() and _ota_wait_releases.erase(gesture):
		return true
	if not fresh or event.is_canceled() or gesture.is_empty() or _overlay != null \
			or _state.get("source") != "OTA" or _state.get("kind") != "action":
		return false
	var key := event as InputEventKey
	var mouse := event as InputEventMouseButton
	var confirm := (key != null and key.keycode in [KEY_ENTER, KEY_KP_ENTER]) \
		or (mouse != null and mouse.button_index == MOUSE_BUTTON_LEFT)
	if confirm and not _ota_audio_wait_owner.is_empty():
		_ota_audio_wait_confirmed = true
	elif not _presentation.request_story_action_input(event):
		return false
	_ota_wait_releases[gesture] = true
	return true


func _consume_ota_choice_cancel(event: InputEvent, fresh: bool, gesture: String) -> bool:
	var key := event as InputEventKey
	if key == null or key.keycode != KEY_ESCAPE or _overlay != null or not _playing \
			or _state.get("kind") != "choice" or _state.get("ota_choice_cancel") != true:
		return false
	var choice := [gesture, _state.get("epoch"), _state.get("visit_id"), _state.get("step")]
	if key.pressed:
		if fresh and not key.is_canceled():
			_ota_choice_cancel_press = choice
	else:
		if _ota_choice_cancel_press == choice and not key.is_canceled():
			ota_choice_cancelled.emit(_reference(_state))
		_ota_choice_cancel_press.clear()
	return true


func _consume_chapter_key(event: InputEvent, fresh: bool) -> bool:
	var key := event as InputEventKey
	if key == null:
		return false
	var source_modifier := KEY_CTRL if int(_ot_playback["h9_4_0"]) != 0 else KEY_SHIFT
	if key.keycode == source_modifier and _playing:
		var modifier := "%d:%d" % [key.device, key.location]
		if not key.pressed or key.is_canceled():
			_chapter_modifier_keys.erase(modifier)
		elif not key.is_echo() and _overlay == null:
			_chapter_modifier_keys[modifier] = true
		return false
	if _chapter_line.is_empty() or _overlay != null:
		return false
	match key.keycode:
		KEY_ENTER, KEY_KP_ENTER, KEY_Z, KEY_PAGEDOWN:
			if fresh and not key.is_canceled():
				_chapter_confirm_edge(key.keycode == KEY_PAGEDOWN)
			return true
		KEY_A:
			if fresh and _chapter_line.get("auto_allowed", false) == true and _chapter_text.phase != "before_glyph" \
					and _session.has_method("toggle_ot_chapter_auto"):
				var enabled: Variant = _session.call("toggle_ot_chapter_auto")
				if enabled is bool:
					_chapter_line["auto_active"] = enabled
					_chapter_text.waited = 0.0
			return true
		KEY_SPACE:
			return true
	return false


func _consume_chapter_click(event: InputEvent, fresh: bool) -> bool:
	var click := event as InputEventMouseButton
	if _chapter_line.is_empty() or _overlay != null or click == null or click.button_index != MOUSE_BUTTON_LEFT:
		return false
	var controls := _toolbar.get_children()
	controls.append_array([_next, _replay])
	for control: Node in controls:
		if control is BaseButton and control.is_visible_in_tree():
			var local: Vector2 = control.get_global_transform_with_canvas().affine_inverse() * click.position
			if Rect2(Vector2.ZERO, control.size).has_point(local):
				return false
	if fresh and not click.is_canceled():
		_chapter_confirm_edge(false)
	return true


func _handle_right_click(event: InputEventMouseButton) -> void:
	var context := _overlay.get_instance_id() if _overlay != null else 0
	if event.pressed:
		_right_click_context = context
		return
	var paired := _right_click_context == context
	_right_click_context = -1
	if not paired or event.is_canceled():
		return
	if _overlay != null:
		_return_from_overlay()
	else:
		_open_navigation(false)


func _return_from_overlay() -> void:
	if _overlay == _navigation and _navigation.has_confirmation():
		_navigation.cancel_confirmation()
	else:
		_close_overlay()


func _consume_reading_wheel(event: InputEvent) -> bool:
	if not _playing or _overlay != null or _state.get("kind") != "line":
		return false
	var click := event as InputEventMouseButton
	if click == null or click.button_index not in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]:
		return false
	if click.pressed:
		if click.button_index == MOUSE_BUTTON_WHEEL_UP:
			_open_navigation(false)
		else:
			_advance()
	return true


func _unhandled_input(event: InputEvent) -> void:
	if not _playing or _overlay != null or _confirm.visible:
		return
	if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
		if not _chapter_line.is_empty():
			return
		var gesture := _physical_gesture(event)
		if event.pressed:
			_reading_click = gesture if _state.get("kind") == "line" else ""
		else:
			var started_here := _reading_click == gesture
			_reading_click = ""
			if started_here and not event.is_canceled():
				_advance()
		get_viewport().set_input_as_handled()
	elif event is InputEventKey and event.pressed and not event.echo:
		match event.keycode:
			KEY_L:
				_open_navigation(false)
			KEY_F:
				_open_navigation(true)
			KEY_R:
				if _replay.visible:
					_presentation.replay_voice()


func _cinema_owns_input() -> bool:
	return _cinema_token != null or _presentation.movie_active()


func _take_cinema_input(token: Variant) -> void:
	_cinema_token = token
	_cinema_skip_sent = false
	_reading_click = ""
	_right_click_context = -1
	_force_skip_keys.clear()
	_chapter_modifier_keys.clear()
	# Even a gesture that began on the preceding screen must release here.
	for gesture: String in _held_gestures:
		if not _cinema_gestures.has(gesture):
			_cinema_gestures[gesture] = {}
	if _overlay != null:
		_close_overlay()
	if _confirm.visible:
		_confirm.hide()
		_discard_confirmation()
	var focus := get_viewport().gui_get_focus_owner()
	if focus != null:
		focus.release_focus()


func _consume_cinema_input(event: InputEvent) -> bool:
	var owns_input := _cinema_owns_input()
	var gesture := _physical_gesture(event)
	if gesture.is_empty():
		return owns_input
	var right: bool = event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_RIGHT
	var ota_movie: bool = owns_input and _state.get("action", {}).get("args", {}).get("ota_movieplay") == true
	var ota_staff: bool = owns_input and _state.get("action", {}).get("args", {}).get("service") == "ota-native-staff-roll"
	if event.is_pressed():
		if not event.is_echo() and not _held_gestures.has(gesture):
			_held_gestures[gesture] = true
			if owns_input:
				if ota_movie or ota_staff:
					_cinema_gestures[gesture] = {"token": _cinema_token, "intent": ""}
					if ota_movie:
						_presentation.request_ota_movie_input(event)
					else:
						_presentation.request_ota_staff_input(event)
					return true
				if event is InputEventJoypadButton and event.button_index == JOY_BUTTON_START \
						and _state.get("source") == "OTV" and _state.get("scene") == "M09_01" \
						and _state.get("step") == "host-otv.misaki_next" \
						and _state.get("action", {}).get("args", {}).get("seen", false) \
						and _presentation.skip_movie("start_edge"):
					_cinema_gestures[gesture] = {}
					return true
				# Native layered credits consume a NEW input at the source active
				# hold/transition boundary. Existing product right-click skip is
				# unchanged and remains release-owned.
				if not right:
					var source_intent := ""
					if event is InputEventKey:
						var code:int=event.physical_keycode if event.physical_keycode!=0 else event.keycode
						if code==KEY_ESCAPE:source_intent="escape"
						elif code==KEY_X:source_intent="cancel" # reference logical-cancel mapping
						elif code==KEY_LEFT:source_intent="left"
						elif code==KEY_RIGHT:source_intent="right"
					if source_intent.is_empty() and _is_cinematic_confirm(event):source_intent="confirm"
					if not source_intent.is_empty() and _presentation.layered_credit_source_input_ready(source_intent):
						_cinema_gestures[gesture] = {}
						_presentation.skip_movie(source_intent)
						return true
				var intent := "player_skip" if right else ""
				if not right and _is_cinematic_confirm(event) and _presentation.cinematic_confirmation_ready():
					intent = "confirm"
				_cinema_gestures[gesture] = {"token": _cinema_token, "intent": intent}
			else:
				_cinema_gestures.erase(gesture)
		return owns_input or _cinema_gestures.has(gesture)

	var press: Dictionary = _cinema_gestures.get(gesture, {})
	var intercepted := _cinema_gestures.erase(gesture)
	_held_gestures.erase(gesture)
	if not event.is_canceled() and _cinema_token != null and press.get("token") == _cinema_token:
		if press.get("intent") == "player_skip" and not _cinema_skip_sent:
			var submitted: bool = _presentation.skip_movie("player_skip")
			if _cinema_token == press.token:
				_cinema_skip_sent = submitted
		elif press.get("intent") == "confirm" and _presentation.cinematic_confirmation_ready():
			_presentation.skip_movie("confirm")
	return owns_input or intercepted


func _consume_np_shortcut(event: InputEvent) -> bool:
	if not _playing or _overlay != null or _confirm.visible or not _state.has("np_r10_sha256"):
		return false
	if not event is InputEventKey or event.keycode not in [KEY_F7, KEY_F8, KEY_L]:
		return false
	if event.keycode == KEY_L and not _np_credits_active():
		return false
	if event.pressed and not event.echo and not event.is_canceled():
		if event.keycode == KEY_F7:
			_open_slots("save")
		elif event.keycode == KEY_F8:
			_open_slots("load")
		elif not _session.np_r10_active_driver_ticket().is_empty():
			_open_navigation(false)
	return true


func _consume_np_device_input(event: InputEvent) -> bool:
	var gesture := _physical_gesture(event)
	var held := not gesture.is_empty() and _np_device_gestures.has(gesture)
	var owned: bool = _playing and _overlay == null and not _confirm.visible and _presentation.has_method("np_r10_input") \
		and _presentation.call("np_r10_input", event) == true
	if not gesture.is_empty():
		if owned and event.is_pressed():
			_np_device_gestures[gesture] = true
		elif not event.is_pressed():
			_np_device_gestures.erase(gesture)
			if owned or held:
				_held_gestures.erase(gesture)
	return owned or held


func _is_cinematic_confirm(event: InputEvent) -> bool:
	if event is InputEventKey:
		return event.keycode in [KEY_ENTER, KEY_KP_ENTER, KEY_SPACE]
	if event is InputEventMouseButton:
		return event.button_index == MOUSE_BUTTON_LEFT
	if event is InputEventJoypadButton:
		return event.button_index in [JOY_BUTTON_A, JOY_BUTTON_START]
	return false


func _physical_gesture(event: InputEvent) -> String:
	if event is InputEventKey:
		var code: int = event.physical_keycode if event.physical_keycode != 0 else event.keycode
		return "key-%s-%s" % [event.device, code]
	if event is InputEventMouseButton:
		if event.button_index not in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN,
				MOUSE_BUTTON_WHEEL_LEFT, MOUSE_BUTTON_WHEEL_RIGHT]:
			return "mouse-%s-%s" % [event.device, event.button_index]
	if event is InputEventJoypadButton:
		return "joy-%s-%s" % [event.device, event.button_index]
	if event is InputEventScreenTouch:
		return "touch-%s-%s" % [event.device, event.index]
	return ""


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_WINDOW_FOCUS_IN:
		_reference_audio_context.focus_gained()
		_reference_effect_context.focus_gained()
	if what == NOTIFICATION_WM_WINDOW_FOCUS_OUT:
		_toolbar_input.clear_pointers()
		_reference_audio_context.focus_lost()
		_reference_effect_context.focus_lost()
		_np_fast_input.clear()
		_held_gestures.clear()
		_reading_click = ""
		_right_click_context = -1
		_force_skip_keys.clear()
		_chapter_modifier_keys.clear()
		# A release after returning to the game must still be swallowed.
		for gesture: String in _cinema_gestures:
			_cinema_gestures[gesture] = {}


func _start_smoke() -> void:
	var path := "res://formal/smoke_driver.gd"
	if ResourceLoader.exists(path):
		var script := load(path) as Script
		if script != null:
			_smoke_driver = script.new()
			_smoke_driver.run(self)

## Reference effect settings use the original reset defaults except native whole-scene skip.
func _load_reference_effects(settings:ConfigFile,explicit_shared_modifier:Variant=null)->bool:
	# A supplied real native scene-skip configuration is not silently replaced
	# by this reference manual mode. Explicit reference section may select manual.
	if not settings.has_section_key(RefEffectContext.SECTION,"H9_0_13") and settings.has_section_key("ot_source_se","H9_0_13") and settings.get_value("ot_source_se","H9_0_13")!=0:
		_reference_effect_context.configure({})
		return false
	var ok:=_reference_effect_context.configure_from_config(settings,explicit_shared_modifier)
	if not ok:return false
	var cfg:=_reference_effect_context.configuration()
	_reference_audio_settings["app_EB8"]=cfg.app_EB8
	if _reference_effect_toggle!=null:
		_reference_effect_toggle.set_pressed_no_signal(cfg.H9_0_6!=0)
		_reference_effect_skip_toggle.set_pressed_no_signal(cfg.H9_0_0!=0)
		_reference_effect_modifier.select(0 if cfg.app_EB8!=0 else 1)
	return true

func _install_reference_effect_settings()->void:
	var card:Panel=_settings.get_node("Card")
	card.offset_top-=95;card.offset_bottom+=95
	var help:Label=card.get_node("Help");help.position.y+=180
	var close:Button=card.get_node("Close");close.position.y+=180
	_reference_effect_toggle=CheckButton.new();_reference_effect_toggle.name="ReferenceEffects";_reference_effect_toggle.text="画面演出效果（原配置 H9_0_6）";_reference_effect_toggle.position=Vector2(32,546);_reference_effect_toggle.size=Vector2(746,42);card.add_child(_reference_effect_toggle)
	_reference_effect_skip_toggle=CheckButton.new();_reference_effect_skip_toggle.name="ReferenceEffectHeld";_reference_effect_skip_toggle.text="允许按住修饰键快速交接演出（原配置 H9_0_0）";_reference_effect_skip_toggle.position=Vector2(32,590);_reference_effect_skip_toggle.size=Vector2(746,42);card.add_child(_reference_effect_skip_toggle)
	_reference_effect_modifier=OptionButton.new();_reference_effect_modifier.name="ReferenceEffectModifier";_reference_effect_modifier.position=Vector2(32,634);_reference_effect_modifier.size=Vector2(746,42);_reference_effect_modifier.add_item("Ctrl（左或右）");_reference_effect_modifier.add_item("Shift（左或右）");card.add_child(_reference_effect_modifier)
	var label:=Label.new();label.name="ReferenceEffectLabel";label.text=RefEffectContext.LABEL;label.position=Vector2(36,678);card.add_child(label)
	_reference_effect_toggle.toggled.connect(func(v:bool):_update_reference_effect_setting("H9_0_6",int(v)))
	_reference_effect_skip_toggle.toggled.connect(func(v:bool):_update_reference_effect_setting("H9_0_0",int(v)))
	_reference_effect_modifier.item_selected.connect(func(i:int):_update_reference_effect_setting("app_EB8",1 if i==0 else 0))
	_connect_credits_focus()

func _update_reference_effect_setting(field:String,value:int)->void:
	if field not in ["H9_0_6","H9_0_0","app_EB8"] or value not in [0,1]:return
	var cfg:=_reference_effect_context.configuration()
	if cfg.is_empty():return
	cfg[field]=value
	if not _reference_effect_context.configure(cfg):return
	_reference_audio_settings["app_EB8"]=cfg.app_EB8
	_configure_reference_audio()
	var cfg_file:=ConfigFile.new();var status:=cfg_file.load(SETTINGS_PATH)
	if status==OK or status==ERR_FILE_NOT_FOUND:
		for k:String in RefEffectContext.FIELDS:cfg_file.set_value(RefEffectContext.SECTION,k,cfg[k])
		cfg_file.set_value(RefAudioContext.SECTION,"app_EB8",cfg.app_EB8)
		cfg_file.set_value("ot_source_se","app_EB8",cfg.app_EB8)
		cfg_file.save(SETTINGS_PATH)



func _run_prelude_movie_request(request: Dictionary) -> Dictionary:
	if not _prelude_active() or _cinema_owns_input() or not PreludeMoviePlay.matches_bridge_request(request):
		return {"ok": false, "status": "prelude_movie_player_unavailable"}
	var owner: String = request.operation_id
	_take_cinema_input(owner)
	_toolbar.hide()
	var receipt: Dictionary = await _presentation.play_prelude_movie_request(request)
	if _cinema_token != owner:
		return {"ok": false, "status": "prelude_movie_player_superseded"}
	_cinema_token = null
	_cinema_skip_sent = false
	_toolbar.visible = _story_toolbar_available()
	receipt["cinema_released_by_same_operation"] = true
	return receipt


func _begin_prelude_opening(entry: Dictionary = {}) -> void:
	var paths := PreludeOpening.roots(DataPaths.root())
	if paths.is_empty():
		_show_status("前奏诗", "前奏诗开场资料缺失。")
		return
	if not is_instance_valid(_prelude_opening):
		var opening := PreludeOpening.new()
		add_child(opening)
		_attach_prelude_opening(opening)
	_prelude_opening.begin(paths.source, DataPaths.root(), paths.opening, $Stage, _message,
		_session.profile(), _prelude_begin_options(entry))


func _attach_prelude_opening(opening: PreludeOpening) -> void:
	_prelude_opening = opening
	opening.source_state_changed.connect(_present)
	opening.opening_completed.connect(_save_prelude_opening_completion)
	opening.flow_line_read.connect(_note_prelude_flow_line)
	opening.flow_named_handoff.connect(_navigation.note_prelude_named_handoff)


func _prelude_begin_options(entry: Dictionary) -> Dictionary:
	var allowed := {"origin": "common_title_product_button", "existing_story": false,
		"chapter_picker": _navigation.uses_chapter_directory() or "--prelude-six-chapter-candidate" in OS.get_cmdline_user_args()}
	allowed["effects_enabled"] = _ota_effects_enabled
	allowed["visual_reading_fast"] = Callable(self, "_prelude_visual_reading_fast")
	allowed["prelude_movie_run"] = Callable(self, "_run_prelude_movie_request")
	if not entry.is_empty():
		allowed["chapter_picker"] = true
		allowed["chapter_row"] = entry["row"]
		allowed["chapter_scene"] = entry["scene"]
		allowed["read_checkpoint"] = entry.get("checkpoint", {})
		allowed["read_replay_voice"] = entry.get("replay_voice", false)
	if _navigation.uses_chapter_directory():
		allowed["flow_record_checkpoints"] = true
		allowed["flow_frame_needed"] = Callable(_navigation, "prelude_frame_needed")
		allowed["flow_live_mark_needed"] = Callable(_navigation, "prelude_live_mark_needed")
	return allowed


func _prelude_visual_reading_fast() -> bool:
	return _prelude_active() and _playing and _overlay == null and not _confirm.visible 		and _force_skip_advanced and not _force_skip_keys.is_empty()


func _prelude_active() -> bool:
	return is_instance_valid(_prelude_opening) and _prelude_opening.active()


func _save_prelude_opening_completion() -> void:
	if not _prelude_active():
		return
	var progress := _session.profile()
	var old: Variant = progress.get(PreludeCompletion.BANK)
	var stored: Dictionary = old if old is Dictionary else {}
	var completed := _prelude_opening.persistable_source_progress()
	var merged := PreludeCompletion.merge_bank(stored, completed)
	if stored == merged:
		return
	progress[PreludeCompletion.BANK] = merged
	_session.load_profile(progress)
	_profile_dirty = true
	_flush_profile()
