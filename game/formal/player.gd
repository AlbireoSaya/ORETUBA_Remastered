extends Control

const MotionBridgeScript := preload("res://motion/bridge.gd")
# A detached title candidate can be freed before _ready. Create the Node
# helpers here and below only when their owner is about to attach them.
@onready var _motion_bridge := MotionBridgeScript.new()

const FX := preload("res://formal/ui/interface_audio.gd")
const PreludeMoviePlay := preload("res://formal/prelude_main_movieplay.gd")

const OTAVoicedChoice := preload("res://formal/ota_voiced_choice.gd")

signal screenshot_saved(path: String)
signal progress_mode_changed(state: Dictionary)
signal ready_to_play
signal state_changed(state: Dictionary)
signal presentation_completed(receipt: Dictionary)
signal ota_choice_cancelled(reference: Dictionary)
signal quick_storage_finished(request_id: int, mode: String, status: String, message: String)

const TitleStartupPreparation := preload("res://formal/title_startup_preparation.gd")
const DataPaths := preload("res://formal/data_paths.gd")
const Eye14A := preload("res://formal/ot_eyecatch_14a.gd")
const PreludeOpening := preload("res://fast/prelude_gate.gd")
const PreludeCompletion := preload("res://formal/prelude_completion_profile.gd")
const ChapterAVRestore := preload("res://formal/chapter_av_restore.gd")
const Storage := preload("res://formal/player_storage.gd")
const SlotProgress := preload("res://formal/slot_progress.gd")
const SlotCarry := preload("res://formal/ot_saved_kobato_carry.gd")
const Session := preload("res://formal/session.gd")
const Presentation := preload("res://formal/presentation.gd")
const RefEffectContext := preload("res://formal/ot_effect_reference_context.gd")
const OtrAudioReferenceProjection=preload("res://formal/otr_audio_reference_projection.gd")
const RefAudioContext := preload("res://formal/ot_audio_reference_context.gd")
const OpeningSettings := preload("res://formal/main_opening_player_settings.gd")
const OpeningPlayer := preload("res://formal/main_opening_player.gd")
const CinemaGesture := preload("res://formal/cinema_gesture.gd")
const Navigation := preload("res://formal/navigation.gd")
const ChoiceWalk := preload("res://formal/navigation_choice_walk.gd")
const NP_STORY_CHOICES := ["start_oretuba/CODE/2060", "start_oretuba/CODE/4000",
	"start_oretuba/CODE/5516", "start_oretuba/CODE/6300"]
const GalleryRecall := preload("res://formal/gallery_recall.gd")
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
const StoryCompletion := preload("res://formal/ui/story_completion.gd")
const NPLegacyOrdinaryVisual := preload("res://formal/np_legacy_ordinary_visual.gd")
const OTG850 := preload("res://formal/ot_g850.gd")
const OTIndependentSE := preload("res://formal/ot_g850_independent_se.gd")
const OTAChapterAudio := preload("res://formal/side_ota_chapter_audio.gd")
const OTABodyFormat := preload("res://formal/ota_body_format.gd")
const ScriptTextFormat := preload("res://formal/script_text_format.gd")
const SpeakerDisplay := preload("res://formal/speaker_display.gd")
const Domain := preload("res://formal/progress_domain.gd")
const SETTINGS_PATH := Domain.PERSONAL_SETTINGS
const NP_SETTINGS_SECTION := "np_r10"
# NP system.arc/ipl._bp initializes the NP settings independently of the OT profile.
const NP_ORIGINAL_DEFAULTS := {
	"effects_enabled": true,      # 16-bit global +0x64, FILE +0x047f..0x0487
	"ask_read_skip": true,        # 16-bit global +0x68, FILE +0x0491..0x0499
	"voice_enabled": true,       # master/individual enables initialized on, master mute off
	"voice_wait_enabled": false,  # 16-bit global +0x24, FILE +0x02d7..0x02de
}
const SAVE_SCHEMA := "wingless-formal-slot/1"
const PROFILE_SCHEMA := "wingless-formal-profile/1"
const PROFILE_KEY := "profile"
const ClearedProgress := preload("res://formal/cleared_progress.gd")
const ProgressModes := preload("res://formal/player_progress_mode.gd")
const PROFILE_READ_ERROR := "已读记录无法载入。你仍可以开始游戏或读取存档。"
const PRESENTATION_LOAD_ERROR := "正式演出资料无法载入。请检查游戏文件。"
const MAIN_OPENING_SERVICE_STEP := "OT:s00_00.sob@SOB_CODE:756:opening_movie"
const MAIN_OPENING_STEPS := ["g08:ot_s00_00:bgm[0]", "g08:ot_s00_00:stage[0]", "ot-approx:s00_00.sob:536",
	"ot-approx:s00_00.sob:576", MAIN_OPENING_SERVICE_STEP]
const CREDITS_ORIGINAL := "original"
const CREDITS_SUBTITLED := "subtitled_mp4"
const CHARS_PER_SECOND := 50.0
const SLOT_COUNT := preload("res://formal/ui/storage.gd").SLOT_COUNT
const PROFILE_WRITE_INTERVAL := 90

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
@onready var _choice_rows: Container = $Story/Choice/Scroll/Rows
@onready var _choice_scroll: ScrollContainer = $Story/Choice/Scroll
@onready var _choice_scroll_rect := _choice_scroll.get_rect()
@onready var _choice_panel_style: StyleBox = _choice.get_theme_stylebox("panel")
@onready var _status: Control = $Story/Status
@onready var _status_heading: Label = $Story/Status/Heading
@onready var _status_note: Label = $Story/Status/Note
@onready var _return: Button = $Story/Status/Return
@onready var _settings: Control = $Settings
@onready var _slots: Control = $Slots
var _slot_note: Label
@onready var _confirm: H12Confirm = $Confirm

@onready var _ui := preload("res://formal/ui/player_ui.gd").new()
var _session: Session
var _toolbar_input := PlayerToolbar.new()
var _story_hud_primed := false
@onready var _completion := StoryCompletion.new()
var _chapter_av_restore := ChapterAVRestore.new()
var _presentation: Presentation
var _stage_canvas: CanvasLayer
var _opening_handoff: Dictionary
var _opening_history_context: Dictionary
var _opening_history_trusted := false
var _opening_snapshot_worker: Thread
var _np_legacy_visual := NPLegacyOrdinaryVisual.new()
var _prelude_opening: Node
var _prelude_restore_pending := false
var _reference_audio_context:=RefAudioContext.new()
var _reference_effect_context:=RefEffectContext.new()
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
	OpeningSettings.append_audio(ctx, fx, _reference_audio_settings)

	var source_action:Dictionary=_state.get("action",{})
	if source_action.get("command")=="otr.live_visual_delta":
		ctx["otr_mixed_product_audio"]=_reference_audio_settings.duplicate(true)
	if source_action.get("command") in ["otr.aya06_program", "otr.aya06_donor_tail", "otr.route_audio"] \
			or source_action.has("otr_stock_audio_scope"):
		ctx["otr_mixed_product_audio"] = _reference_audio_settings.merged({"mode": "reference_approximate"}, true)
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
	_ui.system_hub.write_settings({RefAudioContext.SECTION:{"mode":_reference_audio_settings.mode}})


@onready var _navigation := Navigation.new()
var _pending_prelude_choice_cursor := {}
var _gallery_recall := GalleryRecall.new()
var _flow_route_page := ""
var _prelude_entry_gate := PreludeGate.new()
var _prelude_entry_ready := false
var _prelude_flow_dirty := false
var _smoke_driver: RefCounted
var _state: Dictionary = {}
var _title_entries: Array[Dictionary]
var _title_has_prelude := false
var _product_labels: Dictionary = {}
var _current_product := ""
var _action_token: Variant = null
var _confirmation_task: Callable
var _overlay: Control
var _prior_focus: Control
var _covered_title_layer := 0
var _slot_mode := ""
var _storage_busy := false
var _restored_slot_row := {}
var _progress_modes := ProgressModes.new()
var _progress_epoch := 0
var _quick_request_id := 0
var _quick_load_owner := 0
var _quick_cancel_requested := false
var _save_candidate: Dictionary = {}
var _revealed := 0.0
var _last_profile_write := 0
var _loaded_profile_custody: Dictionary = {}
var _loaded_profile_progress := PackedByteArray()
var _profile_revision:=0
var _profile_dirty := false:
	set(value):
		_profile_revision+=1
		_profile_dirty = value
		if value:
			_loaded_profile_custody.clear()
			_loaded_profile_progress = PackedByteArray()
var _playing := false
var _extra_voice
var _continue_voice := true
var _np_settings: Dictionary = {}
var _np_driver_transfer: Dictionary = {}
var _np_fast_input := {}
var _credits_mode := CREDITS_SUBTITLED
var _title_preparation: TitleStartupPreparation
var _title_history_worker: Thread
var _title_data_initialized := false
var _pending_title_action := -1
var _pending_title_product := ""
var _pending_title_slot := ""
var _startup_intent := 0
var _presentation_root := ""
var _presentation_is_full := false
var _opening_only := false
var _accepted_opening_intent := -1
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
var _fast_stop_buttons := {}
var _story_ui_hidden := false
var _raw_speaker := ""
var _page_restore_offset := 0
var _restore_choice_page := false
var _restore_prompt_wait := false
@onready var _h12_chapter := preload("res://formal/ui/h12_chapter.gd").new()
var _prelude_confirm_inflight := false
var _choice_clear_style := StyleBoxEmpty.new()
var _chapter_modifier_keys: Dictionary = {}
var _chapter_read_noted := false
var _chapter_edge_frame := -1
var _ot_playback: Dictionary = OpeningSettings.PLAYBACK_DEFAULTS.duplicate()
var _ota_effects_enabled := true
var _ota_stop_voice_on_choice := 1


func accept_main_opening(handoff: Dictionary) -> void:
	_opening_handoff = handoff
	_session = handoff.session
	_stage_canvas = handoff.stage
	_presentation = handoff.presentation
	_held_gestures = handoff.held
	_cinema_gestures = handoff.cinema_gestures
	_current_product = "main"
	_opening_only = true
	_playing = true
	_state = handoff.state


func accept_early_history(work: Dictionary) -> void:
	_title_preparation = work.preparation
	_title_history_worker = work.worker
	_opening_snapshot_worker = work.snapshot_worker
	_opening_history_context = work.context
	_opening_history_trusted = work.trusted


const H12Confirm := preload("res://formal/ui/h12_confirm.gd")
const H12 := preload("res://formal/ui/h12.gd")
const StorySheet := preload("res://formal/ui/h12_story_sheet.gd")
const H12Canvas := preload("res://formal/ui/h12_canvas.gd")

var _prepared_title: RefCounted
var _parallel_history := false
var _shared_opening := false

# Begin the ordinary history scan only at actual handoff. A button held down
# for a long time must not leave the Player holding an earlier save snapshot.
func _stage_title_history() -> void:
	if is_inside_tree() or _title_history_worker != null or _opening_snapshot_worker != null:
		return
	var context := preload("res://formal/title_opening_progress.gd").data_context(_flow_diagnostics())
	if not context.directory_ready or not context.text_ready:
		return
	var preparation := TitleStartupPreparation.new()
	var worker := Thread.new()
	var task := preparation.prepare_navigation.bind(context.flow_root,context.flow_path,true,PROFILE_KEY,PROFILE_SCHEMA)
	if worker.start(task) == OK:
		_title_preparation = preparation
		_title_history_worker = worker
		_opening_history_context = context
		_parallel_history = true


func accept_title_data(work: RefCounted) -> void:
	if not is_inside_tree() and _session == null and _opening_handoff.is_empty() and not work.busy():
		_prepared_title = work
		_session = work.title_session
		_shared_opening = _session != null and not _session._ready
		_stage_title_history()


func _enter_tree() -> void:
	H12.install_theme()
	Input.joy_connection_changed.connect(_joy_connection_changed)


func _joy_connection_changed(device: int, connected: bool) -> void:
	if connected:
		return
	CinemaGesture.clear_joypad(_held_gestures, device)
	CinemaGesture.clear_joypad(_cinema_gestures, device)
	CinemaGesture.clear_joypad(_np_device_gestures, device)
	CinemaGesture.clear_joypad(_age_gestures, device)
	if is_instance_valid(_ui):
		CinemaGesture.clear_joypad(_ui.quick_held, device)
		_ui.reader.cancel_prompt_press(device)
		if is_instance_valid(_ui.system_hub):
			_ui.system_hub.release_joypad(device)


func _ready() -> void:
	H12Canvas.install(self)
	if _session == null:
		_session = Session.new()
	if _stage_canvas == null:
		_stage_canvas = $Stage
		_presentation = Presentation.new()
		_stage_canvas.add_child(_presentation)
		_presentation.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	H12.rect(_presentation,0,0,1280,960)
	_presentation.set_process_input(false)
	add_child(_navigation)
	_navigation.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_navigation.hide()
	_completion.name = "StoryCompletion"
	_story.add_child(_completion)
	_completion.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_completion.bind_player(self)
	_bind_session_signals()
	_presentation.completed.connect(_action_completed)
	_presentation.dialogue_window_fade_requested.connect(_fade_dialogue_window)
	_bind_source_textbox()
	_dialogue.visibility_changed.connect(_sync_np_message_visibility)
	_navigation.closed.connect(_navigation_closed)
	_navigation.bind_flow_guide_context(_flow_guide_flags)
	_navigation.bind_flow_guide_gallery(_flow_gallery_progress, Storage.active_mode, _gallery_visited)
	_navigation.restore_requested.connect(_restore_navigation)
	_navigation.entry_requested.connect(_launch_flow_entry)
	_navigation.prelude_rewind_requested.connect(_restore_prelude_flow)
	_navigation.bind_log_voice_settings(func() -> Object: return _prelude_opening,
		func(speaker: String) -> float:
			var speaker_name: String = _ui.SPEAKERS.get(speaker, speaker)
			if not _ui.values.has("character_volume/" + speaker_name):
				speaker_name = "其他角色"
			if _ui.values.get("character_muted/" + speaker_name, false):
				return 0.0
			return float(_ui.values.get("voice_volume", 1.0)) * float(_ui.values.get("character_volume/" + speaker_name, 1.0)),
		func() -> RefCounted:
			var side: Object = _session.get("_side_host")
			var np: Object = side.get("np") if is_instance_valid(side) else null
			return np.get("_r10_graph") as RefCounted if is_instance_valid(np) else null)
	# WindowSettings owns the static window and volume controls only.
	_settings.get_node("Card").hide()
	_settings.get_node("Shade").hide()
	_wire_controls()
	_load_all_ages_policy()
	_load_settings()
	if not _opening_handoff.is_empty():
		_reference_audio_context = _opening_handoff.audio_context
		_reference_effect_context = _opening_handoff.effects_context
	_title_entries = _session.products()
	_title_has_prelude = not PreludeOpening.roots(DataPaths.root()).is_empty()
	if _title_has_prelude:
		_title_entries.append({"id": PreludeOpening.PRODUCT, "label": "我们没有翅膀 前奏诗"})
	for entry: Dictionary in _title_entries:
		var id := String(entry.get("id", ""))
		if not id.is_empty():
			_product_labels[id] = String(entry.get("label", id))
	add_child(_ui)
	_ui.configure(self)
	_h12_chapter.attach(self)
	_extra_voice=preload("res://fast/extra_voice.gd").open()
	_ui.preferences.bind_age_mode(self)
	_navigation.bind_age_mode(age_chapter_locked,age_reference_locked)
	_ui.actions.mount_choice_jumps(_story)
	_motion_bridge.name = "MotionBridge"
	add_child(_motion_bridge)
	_motion_bridge.bind_player(self)
	_last_profile_write = int(Time.get_unix_time_from_system())
	_initialize.call_deferred()


const AgeRating = preload("res://formal/age_rating.gd")
const AgeIntermission = preload("res://formal/age_intermission.gd")
var _age_rating := AgeRating.new()
var _all_ages := false
var _age_screen: AgeIntermission
var _age_image: Texture2D
var _age_carry: Dictionary = {}
var _restore_note := ""
var _age_chapter_input := false
var _age_skip_allowed := true
var _age_auto_delay := -1.0
var _age_gestures: Dictionary = {}


func all_ages_enabled() -> bool:
	return _all_ages


func _load_all_ages_policy() -> void:
	_all_ages = AgeRating.saved_preference()
	_age_rating.configure(DataPaths.root())
	_session.set_age_rating(_age_rating,_all_ages)
	_presentation._stage.set_all_ages(_all_ages)
	_age_screen = AgeIntermission.new()
	add_child(_age_screen)
	_age_screen.confirmed.connect(_confirm_age_intermission)


func request_age_mode(enabled: bool) -> bool:
	if enabled == _all_ages:
		return true
	if enabled and not _age_rating.ready:
		return false
	if not AgeRating.store_preference(enabled):
		return false
	_all_ages = enabled
	_session.set_age_rating(_age_rating,enabled)
	_presentation._stage.set_all_ages(enabled)
	if not enabled and _age_screen.visible:
		_cancel_age_advance()
	_navigation.age_mode_changed()
	_ui.pictures.clear(_ui.feedback)
	if _ui._album!=null:_ui.gallery.age_mode_changed()
	_ui.refresh_storage()
	if enabled and _replay_projection_active():
		_close_overlay()
		if _gallery_recall.active():
			_finish_gallery_recall()
		else:
			_show_title(true, false)
		return true
	if enabled and _overlay == _ui.capture:
		_close_overlay()
	if _playing and enabled and not _age_rating.protected_interval(_reference(_state)).is_empty():
		_close_overlay()
		_present(_session.protect_restored_age_content(_reference(_state)))
	elif _playing and enabled and AgeRating.Bath.mirror_dialogue(_reference(_state)):
		_presentation.mirror_card(_reference(_state))
	elif _playing and enabled and _age_rating.presentation_locked(_presentation.snapshot()):
		_close_overlay()
		_present(_session._offer_age_intermission({"resume":{}}))
	elif _playing and _state.get("kind") == "choice" and _state.get("source") == "OTA":
		_present(_session.current())
	return true


func age_chapter_locked(id: String) -> bool:
	return _all_ages and (not _age_rating.ready or _age_rating.chapter_locked(id))


func age_reference_locked(ref: Dictionary) -> bool:
	return _all_ages and (not _age_rating.ready or not _age_rating.protected_interval(ref).is_empty())


func age_recall_locked(id: String) -> bool:
	return _all_ages and not _age_rating.allows_gallery_entry(id,"recall")


func _safe_age_stage(snapshot: Dictionary, previous := {}, gate := {}) -> Dictionary:
	var stage: Dictionary = snapshot.get("stage",{})
	if _age_rating.presentation_locked(snapshot):
		return {}
	var native := _age_rating.live_ota_pages(snapshot, previous, gate)
	if stage.is_empty() and native.is_empty():
		return {}
	var carry := _age_music(snapshot, stage.duplicate(true))
	if not native.is_empty():
		carry["ota_visual"] = native
	return carry


func _age_music(snapshot: Dictionary, stage := {}) -> Dictionary:
	var sounds: Dictionary = {}
	var bgm: Dictionary = snapshot.get("sounds",{}).get("bgm",{})
	if not bgm.is_empty():
		sounds["bgm"] = bgm.duplicate(true)
	return {"stage":stage,"sounds":sounds,"voice":"",
		"bgm_successor":snapshot.get("bgm_successor","")}


func _enter_mirror(state: Dictionary) -> void:
	# Fresh entry just started 71. A chapter card, old save or live mode
	# switch must discard the old pages, SE and voice but keep that music.
	var carry := _age_carry
	_age_carry = {}
	if carry.is_empty() and state.get("step") != AgeRating.Bath.MIRROR_START:
		carry = _age_music(_presentation.snapshot())
	_action_token = null
	_cinema_token = null
	if not carry.is_empty() and not _presentation.restore(carry, false, {}, _reference(state)):
		_presentation.clear_presentation()
	var next: Dictionary = _session.confirm_age_intermission(state.token)
	if next.get("token") == state.token:
		_present({"kind":"blocked", "reason":AgeRating.NOTE})
		return
	_present(next)


func _show_age_intermission(previous: Dictionary) -> void:
	_motion_bridge.retire("age")
	if _state.get("carry_safe_stage",false) and _age_carry.is_empty():
		_age_carry = _safe_age_stage(_presentation.snapshot(), previous, _state)
	_action_token = null
	_cinema_token = null
	_story_ui_hidden = false
	_reading_click = ""
	_right_click_context = -1
	_presentation.clear_presentation()
	_reset_dialogue_window()
	_dialogue.hide()
	_choice.hide()
	_status.hide()
	_toolbar.hide()
	_replay.disabled = true
	_message.text = ""
	_set_speaker_text("")
	if _age_image == null:
		_age_image = AgeRating.card_texture()
	_age_screen.show_image(_age_image, str(_state.get("token","")))
	state_changed.emit(current_state())


func _confirm_age_intermission() -> void:
	if _h12_chapter.visible:return
	if _playing and _state.get("kind") == "age_intermission" and _overlay == null and not _confirm.visible:
		_age_screen.request_manual()


func _capture_age_reading() -> void:
	_age_chapter_input = not _chapter_line.is_empty()
	_age_skip_allowed = not _age_chapter_input or _chapter_line.get("skip_allowed",false) == true
	_age_auto_delay = -1.0
	if _chapter_line.get("auto_active",false) and _chapter_line.get("auto_allowed",false):
		_age_auto_delay = float(_chapter_line.get("auto_wait_ms", _ot_playback["h9_1_7"])) / 1000.0
		_ui.local_read_mode = "自动"
	_chapter_line = {}
	_chapter_fade = {}
	_chapter_skip_menu = {}
	_ota_message_fade = {}
	_ota_voiced_prompt = {}
	_line_pending = false


func _cancel_age_advance() -> void:
	if _age_auto_delay >= 0.0:
		_session.stop_age_chapter_auto(str(_state.get("token","")))
		_age_auto_delay = -1.0
	_ui.local_read_mode = ""
	_ui.elapsed = 0.0
	_clear_reading_modifiers()
	_age_screen.cancel_advance()


func _clear_reading_modifiers() -> void:
	_force_skip_keys.clear()
	_np_fast_input.clear()
	_chapter_modifier_keys.clear()
	_force_skip_advanced = false


func _tick_age_intermission() -> void:
	var drive := ""
	var delay := FORCE_SKIP_INTERVAL
	if _state.get("can_continue") == true:
		var modifier_held := not _force_skip_keys.is_empty()
		if _state.has("np_r10_sha256"):
			modifier_held = _state.get("np_fast_allowed") == true and not _np_fast_input.is_empty()
		elif _age_chapter_input:
			modifier_held = not _chapter_modifier_keys.is_empty()
		if _age_skip_allowed and _ui.mode == "快进":
			drive = "fast"
		elif _age_skip_allowed and modifier_held:
			drive = "held"
		elif _ui.mode == "自动":
			drive = "auto"
			delay = _age_auto_delay if _age_auto_delay >= 0.0 else float(_ui.values.auto_delay)
	var completed := _age_screen.tick(drive, delay)
	if completed.is_empty() or completed != _state.get("token"):
		return
	var next: Dictionary = _session.confirm_age_intermission(completed)
	if next.get("token") == completed:
		return
	_force_skip_delay = FORCE_SKIP_INTERVAL
	var carry := _age_carry
	_age_carry = {}
	if not carry.is_empty():
		if next.get("kind") == "age_intermission" and next.get("carry_safe_stage",false):
			_age_carry = carry
		elif next.get("kind") in ["line","action","choice"]:
			_presentation.restore(carry,false,{},_reference(next))
	_present(next)


func age_slot_metadata(record: Dictionary) -> Dictionary:
	if not _all_ages or record.is_empty():
		return record
	var reference: Variant = record.get("source_reference")
	if record.get("age_preview_safe") == true and reference is Dictionary and reference.get("source") in AgeRating.SOURCES \
			and not age_reference_locked(reference) \
			and (reference.get("source") not in ["OTA","NP"] or record.get("age_native_checked") == true) \
			and not AgeRating.Bath.preview_restricted(reference):
		return record
	var safe := record.duplicate()
	safe.erase("texture")
	safe["preview_hidden"] = true
	safe.erase("thumbnail")
	safe.erase("speaker")
	safe.erase("chapter_title")
	safe.erase("title")
	safe.erase("memo")
	safe["line"] = "全年龄模式下隐藏旧档预览。"
	return safe


func _bind_session_signals() -> void:
	_session.entered.connect(_scene_entered)
	_session.transitioned.connect(_scene_transitioned)
	_session.persistent_gallery_changed.connect(_gallery_profile_changed)
	_session.first_ot_gallery_write.connect(_ui.queue_gallery_notice)
	_session.ota_line_read_added.connect(func() -> void:
		if not _gallery_recall.active():
			_profile_dirty = true)


func _configure_session(data_root: String) -> void:
	if _age_rating != null:
		_session.set_age_rating(_age_rating,_all_ages)
	_session.set_otv_source_loader(Callable(_presentation, "open_otv_source_route").bind(_dialogue, data_root))
	_session.set_whole_upgrade_preflight(Callable(self,"_whole_upgrade_preflight"))
	_session.set_ot_14a_front_check(Callable(_presentation,"ot_14a_front_is_current"))
	_session.set_source_live_owner_dialogue_return(Callable(_presentation,"source_live_owner_dialogue_return"))


func _exit_tree() -> void:
	Input.joy_connection_changed.disconnect(_joy_connection_changed)
	Storage.Domain.finish_autosave(true,false)
	_progress_modes.shutdown()
	if _title_preparation != null:
		_title_preparation.cancel()
		_title_preparation = null
	if _title_history_worker != null:
		_title_history_worker.wait_to_finish()
		_title_history_worker = null
	if _opening_snapshot_worker != null:
		_opening_snapshot_worker.wait_to_finish()
		_opening_snapshot_worker = null
	if is_instance_valid(_stage_canvas) and _stage_canvas.get_parent() != self:
		_stage_canvas.queue_free()


func _initialize() -> void:
	_ui.set_title_issue("")
	var data_root := DataPaths.root()
	_presentation_root = data_root
	var flow_root := DataPaths.flow_dir()
	var diagnostics := _flow_diagnostics()
	var flow_path := "" if diagnostics else flow_root.path_join(FLOW_DIRECTORY)
	var directory_ready := diagnostics or (FileAccess.file_exists(flow_path) and FileAccess.get_sha256(flow_path) == FLOW_DIRECTORY_SHA)
	var text_ready := FileAccess.file_exists(DataPaths.manifest_path()) and DirAccess.dir_exists_absolute(DataPaths.text_root())

	# The history worker owns the archive and navigation indexes until joined.
	# Keep media validation and live rendering on the same allocator thread.
	var startup_context := {"root": data_root, "flow_root": flow_root, "flow_path": flow_path,
		"text_ready": text_ready, "directory_ready": directory_ready}
	var reuse_opening_history := (_title_history_worker != null and _opening_history_trusted
		and _opening_history_context == startup_context and not _opening_handoff.is_empty())
	if _parallel_history and _prepared_title != null and _opening_history_context == startup_context:
		reuse_opening_history = true
	if _opening_snapshot_worker != null:
		while _opening_snapshot_worker.is_alive():
			await get_tree().process_frame
			if _title_preparation == null:
				return
		_opening_snapshot_worker.wait_to_finish()
		_opening_snapshot_worker = null
	if _title_history_worker != null and not reuse_opening_history:
		_title_preparation.cancel()
		while _title_history_worker.is_alive():
			await get_tree().process_frame
			if _title_preparation == null:
				return
		_title_history_worker.wait_to_finish()
		_title_history_worker = null
	var preparation := _title_preparation if reuse_opening_history else TitleStartupPreparation.new()
	_title_preparation = preparation
	var opening_intent := _startup_intent if _prepared_title == null and directory_ready and text_ready and _has_pending_main_start() else -1
	var use_snapshot := opening_intent >= 0 and not reuse_opening_history
	if use_snapshot:
		preparation.begin_progress_snapshot(PROFILE_KEY, opening_intent, flow_root, flow_path, PROFILE_SCHEMA)
	var navigation_task := preparation.prepare_navigation.bind(flow_root, flow_path, text_ready, PROFILE_KEY, PROFILE_SCHEMA)
	if directory_ready and not reuse_opening_history:
		_title_history_worker = Thread.new()
		if _title_history_worker.start(navigation_task) != OK:
			_title_history_worker = null
	await get_tree().process_frame
	if RenderingServer.render_loop_enabled and DisplayServer.window_can_draw(get_window().get_window_id()):
		await RenderingServer.frame_post_draw
	if _title_preparation != preparation:
		return
	if opening_intent >= 0 and _startup_intent == opening_intent and _has_pending_main_start():
		_presentation.clear_presentation()
		_opening_only = _presentation.prepare_main_opening(_presentation_root)
	var media_ready := false
	if _prepared_title != null:
		_presentation_is_full = _presentation.install_title_data(_prepared_title, data_root.simplify_path())
		_prepared_title = null
		media_ready = _presentation_is_full
	else:
		media_ready = _opening_only or _ensure_full_presentation()
	_chapter_av_restore.configure(data_root, true, true)
	var title_profile: Dictionary = {}
	if _title_history_worker != null:
		while _title_history_worker.is_alive():
			await get_tree().process_frame
			if _title_preparation != preparation:
				return
		title_profile = _title_history_worker.wait_to_finish()
		_title_history_worker = null
	elif directory_ready:
		title_profile = navigation_task.call()
	var startup_progress := {}
	if _opening_only and _opening_handoff.is_empty():
		var progress_ready := false
		if _startup_intent == opening_intent and _has_pending_main_start():
			if use_snapshot:
				startup_progress = preparation.take_progress_snapshot(PROFILE_KEY, opening_intent)
				progress_ready = _can_use_startup_progress(startup_progress, title_profile)
			else:
				progress_ready = _can_use_ordinary_main_progress(title_profile)
		if not progress_ready:
			_cancel_opening_preparation()
			media_ready = _ensure_full_presentation()
		else:
			_accepted_opening_intent = opening_intent
	if not title_profile.is_empty():
		title_profile["chapter_restore"] = _chapter_av_restore
	var navigation_ready: bool = not title_profile.is_empty() and _navigation.configure(flow_root, data_root,
		_presentation.prepare_source_picture_bookmark, _presentation, flow_path, title_profile)
	_navigation.bind_entry_availability(_flow_entry_available)
	_bind_cleared_navigation()
	if _navigation.uses_chapter_directory() and _title_has_prelude:
		_prelude_entry_ready = _prelude_entry_gate.bind(data_root.path_join("prelude-chapters"))

	_title_preparation = null
	_configure_session(data_root)
	_available = media_ready and navigation_ready and text_ready and not _title_entries.is_empty()
	var visible_products: Array[Dictionary] = []
	for entry: Dictionary in _title_entries:
		var id := String(entry.get("id", ""))
		if id.is_empty():
			continue
		var label := String(entry.get("label", id))
		if not diagnostics and (not _flow_title_product(id) or (id == PreludeOpening.PRODUCT and not _prelude_entry_ready)):
			continue
		visible_products.append({"id": id, "label": label})
	_title.set_products(visible_products, not _available)
	if not diagnostics:
		var flow_button := Button.new()
		flow_button.name = "Flow"
		flow_button.text = "剧情流程图"
		flow_button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		flow_button.disabled = not _available
		flow_button.pressed.connect(_open_title_flow)
		$Title/Card/Actions.add_child(flow_button)
		flow_button.hide()
	$Title/Card/Actions/Load.disabled = not _available
	var opening_invalidated := not _opening_handoff.is_empty() and (not _available or not _can_adopt_opening_profile(title_profile))
	if opening_invalidated:
		_cancel_adopted_opening()
	if _available:
		_ui.refresh_storage()
		_ui.set_title_issue("")
		if _opening_handoff.is_empty():
			# The scoped controller requires the same admitted profile as normal
			# boot. A broken generation is never proof of a new player.
			if _shared_opening:
				_shared_opening = not title_profile.get("profile_invalid",true) and (
					_can_use_ordinary_main_progress(title_profile) if title_profile.has("progress")
					else not Storage.has_revision(PROFILE_KEY))
			_install_title_profile(title_profile, startup_progress)
			if opening_invalidated and _title_status.text.is_empty():
				_ui.set_title_issue("已读资料在载入时发生变化，请重新选择本篇。")
		else:
			_loaded_profile_custody = title_profile.get("custody", {})
			_motion_bridge.profile_status(not title_profile.get("profile_invalid", true))
			if _opening_handoff.progress_proof.get("needs_persist", false):
				_profile_dirty = true
		_apply_mode_entitlements()
		_apply_credits_preference()
		if not _loaded_profile_custody.is_empty():
			# Compare later changes with the effective settings at the clean title.
			_loaded_profile_progress = var_to_bytes(_session.profile())
	else:
		_title_status.text = "正式数据缺失或无法读取。请确认 formal_data 文件夹和游戏程序在同一目录。"
	if not _available:
		_cancel_opening_preparation()
		if _overlay == _slots:
			_close_overlay()
		_ui.artwork.hide()
		$Title/Card.show()
	_set_title_data_ready(_available)
	_title_data_initialized = true
	var focused := get_viewport().gui_get_focus_owner()
	if _overlay == null and not _confirm.visible and (not is_instance_valid(focused) or not focused.is_visible_in_tree() or not _title.is_ancestor_of(focused)):
		_focus_base()
	var pending := _pending_title_action
	_pending_title_action = -1
	if _available and pending >= 0:
		_ui._title_action(pending)
	if _available:
		preload("res://fast/shelf.gd").start(self)
	ready_to_play.emit()
	if _shared_opening and _presentation_is_full and _available and not _session._ready:
		var scripts := preload("res://formal/main_opening_script_cache.gd").new()
		_session.set_meta(&"_opening_script_cache", scripts)
		scripts.start(get_tree())
	if _opening_handoff.is_empty():
		_finish_pending_title_entry.call_deferred()
	else:
		_continue_adopted_opening.call_deferred()
	if OS.get_cmdline_user_args().size() == 1 and OS.get_cmdline_user_args()[0] in ["--check-trial=trial-ot-s01", "--check-trial=trial-ota-11"]:
		add_child(preload("res://formal/trial_click_smoke.gd").new())
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with("--formal-smoke="):
			_start_smoke()
			break


func _set_title_data_ready(available: bool) -> void:
	_ui.artwork.set_loading(0,false)
	if not available:
		_ui.artwork.set_loading(1,false)
	for index in [1,3,4,5]:
		var button: Button = _ui.artwork.get_node("Menu/Button%d" % index)
		button.disabled = not available
	if available and _title_data_initialized:
		# Initial readiness emits ready_to_play, which already performs this lookup.
		_ui.sync_continue()
	_ui.artwork._refresh()


func _wire_controls() -> void:
	_title.product_selected.connect(_title_product_requested)
	$Story/Dialogue/Actions.choice_jump_requested.connect(_jump_reached_choice)
	$Story/Dialogue/Actions.hide_dialogue_requested.connect(_hide_story_dialogue)
	_next.pressed.connect(_advance_regular)
	_next.button_down.connect(_advance_chapter_button)
	_replay.pressed.connect(_ui.reader.replay_voice)
	$Story/Toolbar/Log.pressed.connect(_open_navigation.bind(false))
	$Story/Toolbar/Flow.pressed.connect(_open_navigation.bind(true))
	_save_button.pressed.connect(_open_slots.bind("save"))
	$Story/Toolbar/Load.pressed.connect(_open_slots.bind("load"))
	$Title/Card/Actions/Load.pressed.connect(_open_slots.bind("load"))
	$Story/Toolbar/Settings.pressed.connect(_open_overlay.bind(_settings))
	$Title/Card/Actions/Settings.pressed.connect(_open_overlay.bind(_settings))
	$Story/Toolbar/Title.pressed.connect(_request_title)
	_return.pressed.connect(_show_title)
	_completion.completed.connect(_return_after_story_completion)
	_confirm.confirmed.connect(_confirm_selected)
	_confirm.canceled.connect(_discard_confirmation)
	_confirm.get_ok_button().text = "确定"
	_confirm.get_cancel_button().text = "取消"
	get_window().close_requested.connect(_flush_profile)


func settings_path() -> String:
	return Domain.settings_path()


func progress_mode_state() -> Dictionary:
	var result := _progress_modes.state(self)
	if _gallery_recall.active():
		result.available = false
	return result


func request_progress_mode(mode: String) -> Dictionary:
	if _gallery_recall.active():
		return progress_mode_state()
	# Finish the edit while the original settings file is still selected.
	if _ui != null and is_instance_valid(_ui.preferences):
		_ui.preferences.finish_drag()
	return _progress_modes.request(self, mode)


func resume_progress_mode() -> Dictionary:
	return _progress_modes.resume(self)


func _bind_cleared_navigation() -> void:
	# Navigation can also be shipped independently of the settings controls.
	if _navigation.has_method("bind_cleared_chapters"):
		_navigation.call("bind_cleared_chapters", _cleared_chapters_active, chapter_offer)
	if _navigation.has_signal("chapter_requested") and not _navigation.is_connected("chapter_requested", _open_navigation_chapter):
		_navigation.connect("chapter_requested", _open_navigation_chapter)


func _cleared_chapters_active() -> bool:
	return _available and _title_data_initialized and not _progress_modes.busy and Storage.active_mode() == "cleared"


func _open_navigation_chapter(node_id: String) -> void:
	var outcome := await chapter_requested(node_id)
	if _overlay == _navigation and _navigation.visible:
		_navigation.finish_restore(outcome.ok)


func progress_chapters() -> Array[Dictionary]:
	if not _available or _progress_modes.busy or Storage.active_mode() != "cleared":
		return []
	return _session.cleared_chapter_rows("cleared")


func chapter_offer(node_id: String) -> Dictionary:
	if age_chapter_locked(node_id):
		return {"id":node_id,"available":false,"reason":AgeRating.NOTE}
	if not _title_data_initialized or not _available or _progress_modes.busy or Storage.active_mode() != "cleared":
		return {"id":node_id, "available":false, "reason":"自由选章仅在全通进度可用。"}
	var row := _session.cleared_chapter_offer(node_id, "cleared")
	return row if not row.is_empty() else {"id":node_id, "available":false, "reason":"没有这个章节入口。"}


func chapter_requested(node_id: String) -> Dictionary:
	if age_chapter_locked(node_id):
		return {"ok":false,"message":AgeRating.NOTE}
	if (_gallery_recall.active() or _storage_busy or _prelude_restore_pending or _quick_load_owner != 0 or _ui.pending_quick_load != null
			or _restoring or _confirm.visible or (_overlay != null and _overlay not in [_settings, _navigation])):
		return {"ok":false, "message":"当前操作尚未完成。"}
	if not _cleared_chapters_active():
		return {"ok":false, "message":"自由选章仅在全通进度可用。"}
	var row := _session.cleared_chapter_selection(node_id, Domain.CLEARED)
	if not row.get("available", false):
		return {"ok":false, "message":row.get("reason", "没有这个章节入口。")}
	if not _ensure_full_presentation():
		return {"ok":false, "message":PRESENTATION_LOAD_ERROR}
	if _playing and not _flush_profile():
		return {"ok":false, "message":"当前全通进度无法保存。"}
	var from_flow := _overlay == _navigation
	if row.kind == "bookmark":
		return _restore_cleared_chapter(row, from_flow)
	if row.kind == "prelude_checkpoint":
		var restored := from_flow and await _restore_prelude_checkpoint(row.prelude_checkpoint, true, true)
		return {"ok":restored, "node_id":node_id, "message":"" if restored else "前奏诗章节入口载入失败。"}
	if row.kind == "prelude" and not PreludeOpening.chapter_entry_available(
			DataPaths.root().path_join("prelude-chapters"), row.flow_entry.row, row.flow_entry.scene):
		return {"ok":false, "message":"前奏诗章节入口不可用。"}
	if _overlay != null and not from_flow:
		_close_overlay()
	if _playing:
		_flow_route_page = ""
		_show_title(false, false)
	_motion_bridge.retire("chapter")
	_current_product = row.product
	_flow_route_page = row.page
	_configure_reference_audio()
	_presentation.clear_presentation()
	_set_story_paused(false)
	_cinema_token = null
	_action_token = null
	_playing = true
	_title.hide()
	_story.show()
	if row.kind == "prelude":
		if from_flow:
			_close_overlay()
		_begin_prelude_opening(row.flow_entry)
	else:
		var event := _session.boot_cleared_chapter(node_id, Storage.active_mode())
		if event.is_empty() or event.get("kind") == "blocked":
			_flow_route_page = ""
			_show_title()
			return {"ok":false, "message":event.get("reason", "章节入口载入失败。")}
		if from_flow:
			_close_overlay()
		_present(event)
	return {"ok":true, "message":"", "node_id":node_id}


func _restore_cleared_chapter(row: Dictionary, from_flow: bool) -> Dictionary:
	# An admitted chapter may transfer its executable position and stage,
	# but never the donor's saves, persistent flags, traversal or read log.
	if age_chapter_locked(str(row.get("id",""))):
		return {"ok":false,"message":AgeRating.NOTE}
	var bookmark: Variant = row.get("bookmark")
	# This chapter ticket stores the first line cursor with the original black opening page.
	var chapter_restart: String = row.id if row.id in ["OTR:s03c_06a.tob", "OTR:s03c_06c.tob"] else ""
	var pictures=_presentation._catalog._pictures if _presentation!=null and _presentation._catalog!=null else null
	var planned=null
	if pictures!=null and bookmark is Dictionary and bookmark.get("runtime") is Dictionary:
		var origin:Variant=bookmark.runtime.get("reference")
		if origin is Dictionary and origin.get("source") in ["OTV","OTR","NP"]:
			planned=pictures.start_scene_index(origin)
	_restore_note = ""
	var accepted:=_valid_bookmark(bookmark) and _restore_bookmark(bookmark, true, Callable(), {}, {}, true, false, chapter_restart, true)
	if planned!=null:pictures.finish_scene_index(planned)
	if not accepted:
		return {"ok":false, "message":_restore_note if not _restore_note.is_empty() else "章节入口载入失败。"}
	_flow_route_page = row.page
	if _overlay != null and not from_flow:
		_close_overlay()
	_profile_dirty = true
	return {"ok":true, "message":"", "node_id":row.id}


func _apply_mode_entitlements() -> void:
	if Storage.active_mode() == "cleared":
		_session.load_profile(ClearedProgress.apply_to(_session.profile()))


func _install_progress_domain(prepared: Dictionary, flow_path: String) -> void:
	# The target history was configured and validated before committing the selector.
	# Retiring the source must never flush its session under the new root.
	_progress_epoch += 1
	_pending_title_action = -1
	_pending_title_product = ""
	_pending_title_slot = ""
	_flow_route_page = ""
	_save_candidate = {}
	_action_token = null
	_cinema_token = null
	_discard_confirmation()
	if _overlay != null:
		_close_overlay()
	_show_title(false, false)
	if is_instance_valid(_prelude_opening):
		_prelude_opening.queue_free()
		_prelude_opening = null
	_session = Session.new()
	_shared_opening = false
	_bind_session_signals()
	_configure_session(DataPaths.root())
	_current_product = ""
	_restored_slot_row = {}
	_held_gestures.clear()
	_ui.system_hub.prepare_domain_audio()
	_settings.reload_progress_domain()
	_load_settings()
	_prelude_flow_dirty = false
	_profile_dirty = false
	_loaded_profile_custody = {}
	_loaded_profile_progress = PackedByteArray()
	prepared.chapter_restore = _chapter_av_restore
	_navigation.configure(DataPaths.flow_dir(), DataPaths.root(), _presentation.prepare_source_picture_bookmark,
		_presentation, flow_path, prepared)
	_navigation.bind_entry_availability(_flow_entry_available)
	_bind_cleared_navigation()
	_install_title_profile(prepared)
	_apply_mode_entitlements()
	_apply_credits_preference()
	if not _loaded_profile_custody.is_empty():
		_loaded_profile_progress = var_to_bytes(_session.profile())
	_last_profile_write = int(Time.get_unix_time_from_system())
	_ui.refresh_storage()
	_ui.set_title_issue("")
	_title.show()
	_ui.title_menu()
	_focus_base()
	state_changed.emit({"kind":"title"})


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


func _title_product_requested(id: String) -> void:
	if id == "replay":
		return
	_pending_title_action = -1
	if not _title_data_initialized:
		_startup_intent += 1
		_pending_title_product = id
		return
	_pending_title_product = ""
	if not _title.has_product(id):
		return
	_start_product(id)


func _cancel_pending_title_product() -> void:
	_pending_title_product = ""
	_startup_intent += 1
	if _title_data_initialized and not _playing:
		_cancel_opening_preparation()


func _finish_pending_title_entry() -> void:
	if not _pending_title_slot.is_empty() and _title_status.text == PROFILE_READ_ERROR:
		# Keep the warning on the visible slot screen for a frame before restoring.
		await get_tree().process_frame
		if RenderingServer.render_loop_enabled and DisplayServer.window_can_draw(get_window().get_window_id()):
			await RenderingServer.frame_post_draw
	var product := _pending_title_product
	var slot := _pending_title_slot
	_pending_title_product = ""
	_pending_title_slot = ""
	if not _available or not _title.is_visible_in_tree():
		return
	if not slot.is_empty() and _overlay == _slots and _slot_mode == "load":
		_load_slot(slot)
	elif not product.is_empty() and _overlay == null and not _confirm.visible and not _progress_modes.busy and not _playing:
		_title_product_requested(product)


func _has_pending_main_start() -> bool:
	return _pending_title_product == "main" and _overlay == null and not _confirm.visible \
		and _title.is_visible_in_tree()


func _can_use_startup_progress(snapshot: Dictionary, profile: Dictionary) -> bool:
	if profile.get("profile_invalid", true):
		return false
	match snapshot.get("status"):
		"empty":
			return not profile.has("progress")
		"ready":
			return profile.has("progress") and profile.has("generation") \
				and snapshot.get("generation") == profile.generation
	return false


func _can_use_ordinary_main_progress(profile: Dictionary) -> bool:
	if profile.get("profile_invalid", true):
		return false
	if profile.has("progress"):
		var generation: Dictionary = profile.get("generation", {})
		if generation.is_empty() or not Storage.matches_progress_generation(generation):
			return false
		return not generation.archived or FileAccess.file_exists(String(generation.path).get_base_dir().path_join("complete"))
	# Absence of a profile payload alone also occurs for damaged or unreadable data.
	# Only an entirely absent save directory permits the scoped default on this path.
	return OpeningPlayer.save_root_absent(Storage.save_root())


func _can_adopt_opening_profile(profile: Dictionary) -> bool:
	if profile.get("profile_invalid", true):
		return false
	var proof: Dictionary = _opening_handoff.progress_proof
	if proof.get("status") == "empty":
		if proof.get("source") == "blank_root":
			return not profile.has("progress") and OpeningPlayer.blank_save_directory(Storage.save_root())
		return not profile.has("progress") and OpeningPlayer.save_root_absent(Storage.save_root())
	if proof.get("status") != "ready" or proof.get("generation") != profile.get("generation") \
			or not _can_use_ordinary_main_progress(profile):
		return false
	var effective: Dictionary = profile.progress
	if _navigation.uses_chapter_directory():
		effective = FlowProgress.restore_legacy(effective, {"custody": profile.custody, "history": _navigation._history})
	return effective == proof.get("progress")


func _cancel_adopted_opening() -> void:
	_session.cancel_main_opening(str(_state.get("epoch", "")))
	_opening_handoff = {}
	_cancel_opening_preparation()
	_playing = false
	_current_product = ""
	_state = {}
	_title.show()
	_ui.title_menu()


func _continue_adopted_opening() -> void:
	var handoff := _opening_handoff
	_opening_handoff = {}
	var entry: Dictionary = handoff.entry
	var epoch := str(_state.get("epoch", ""))
	if not entry.is_empty() and entry.reference.get("epoch", entry.bookmark.runtime.get("epoch", "")) == epoch:
		if _navigation.begin_epoch(epoch) and _navigation.note_visit(epoch, entry.reference, entry.bookmark):
			_profile_dirty = true
	var completed: Dictionary = handoff.receipt
	_story.show()
	if completed.is_empty():
		_present(_state)
	else:
		_action_token = completed.token
		_action_completed(completed.token, completed.result)


func _cancel_opening_preparation() -> void:
	if _opening_only:
		_presentation.cancel_main_opening_preparation()
		_opening_only = false
	_accepted_opening_intent = -1


func _ensure_full_presentation() -> bool:
	if not _presentation_is_full:
		_presentation_is_full = _presentation.ensure_full_presentation(_presentation_root)
		if _presentation_is_full:
			_opening_only = false
			_accepted_opening_intent = -1
	return _presentation_is_full


func _begin_product(id: String, flow_entry: Dictionary = {}) -> void:
	if _quick_load_owner != 0:
		return
	var new_main_opening := id == "main" and flow_entry.is_empty() and _opening_only \
		and _accepted_opening_intent >= 0 and _startup_intent == _accepted_opening_intent
	if not new_main_opening:
		_cancel_opening_preparation()
		if not _ensure_full_presentation():
			_ui.set_title_issue(PRESENTATION_LOAD_ERROR)
			return
	_motion_bridge.retire("entry")
	_ui.reader.clear_reading_note()
	_current_product = id
	_configure_reference_audio()
	_ui.set_title_issue("")
	if not new_main_opening:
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
		var opening: Dictionary = {}
		if id == "main" and _shared_opening and not _session._ready and _presentation_is_full:
			_shared_opening = false
			opening = _session.try_boot_main_opening(_session.profile())
		_present(_session.boot(id) if opening.is_empty() else opening)


func _flow_diagnostics() -> bool:
	var args := OS.get_cmdline_user_args()
	return (FLOW_DIAGNOSTICS in args
		or (args.size() == 1 and args[0] in ["--check-trial=trial-ot-s01", "--check-trial=trial-ota-11"]))


func _flow_title_product(id: String) -> bool:
	return id in ["main", PreludeOpening.PRODUCT]


func _open_title_flow(page := "") -> void:
	if _quick_load_owner != 0:
		return
	if not _available or _playing or not _title.visible or _overlay != null or _confirm.visible \
			or not _navigation.uses_chapter_directory():
		return
	if not _ensure_full_presentation():
		_ui.set_title_issue(PRESENTATION_LOAD_ERROR)
		return
	if not _navigation.begin_epoch("flow-title:" + Crypto.new().generate_random_bytes(16).hex_encode()):
		return
	_remember_focus()
	_overlay = _navigation
	FX.cue("paper")
	_ui.feedback.hide()
	# FlowBackground covers the viewport. Keep title visibility, focus and
	# brightness state intact while omitting its artwork from the draw list.
	_covered_title_layer = _title.visibility_layer
	_title.visibility_layer = 0
	_navigation.open_flow(page)


func _flow_entry_available(entry: Dictionary) -> bool:
	if age_chapter_locked(str(entry.get("id",""))):
		return false
	if entry["kind"] == "prelude":
		return _prelude_entry_ready and _prelude_entry_gate.entry(entry["row"]).get("scene") == entry["scene"]
	return _session.flow_entry_available(entry)


func _launch_flow_entry(entry_id: String) -> void:
	if _quick_load_owner != 0:
		_navigation.finish_restore(false)
		return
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
	if _quick_load_owner != 0 or _prelude_restore_pending or _overlay != _navigation:
		_navigation.finish_restore(false)
		return
	if not PreludeGate.is_checkpoint(mark):
		_motion_bridge.retire("restore")
		var motion_chapter_ok: bool = _prelude_active() and _prelude_opening.restore_chapter_bookmark(mark, replay_voice)
		if not motion_chapter_ok:
			_motion_bridge.recover_previous()
		_navigation.finish_restore(motion_chapter_ok)
		return
	var restored := await _restore_prelude_checkpoint(mark, replay_voice, true)
	if _overlay == _navigation and _navigation.visible:
		_navigation.finish_restore(restored)


func _prelude_checkpoint_locked(mark: Dictionary) -> bool:
	return _all_ages and _age_rating.prelude_bookmark_locked(mark)


func _restore_prelude_checkpoint(mark: Dictionary, replay_voice: bool, navigation: bool) -> bool:
	if _prelude_checkpoint_locked(mark):
		return false
	var identity: Variant = mark.get("identity")
	if not identity is Dictionary or not identity.get("chapter_row") is int:
		return false
	var row: int = identity.chapter_row
	# A logged line may have advanced to a paused source call. Prepare its
	# rewind on a separate owner so the suspended call cannot resume on the restored stage.
	if (_prelude_active() and _prelude_opening.current_chapter_row() == row
			and not _prelude_opening.chapter_paused_between_pages()):
		_motion_bridge.retire("restore")
		var motion_read_ok: bool = _prelude_opening.restore_read_checkpoint(mark, replay_voice)
		if not motion_read_ok:
			_motion_bridge.recover_previous()
		return motion_read_ok
	var route := _navigation._history.prelude_entry_for_row(row)
	if route.is_empty() or not _flow_entry_available(route):
		return false
	if _prelude_restore_pending:
		return false

	var target:=PreludeOpening.create(true)
	if target==null:return false
	_prelude_restore_pending = true
	_motion_bridge.retire("restore")
	var old_opening := _prelude_opening
	var old_state := _state
	var was_playing := _playing
	add_child(target)
	route["checkpoint"] = mark
	route["replay_voice"] = replay_voice
	var prepared:bool = await target.prepare_directory_checkpoint(DataPaths.root(),
		_session.profile(), _prelude_begin_options(route), _message)
	_prelude_restore_pending = false
	var same_context := (_overlay == _navigation and _navigation.visible) if navigation else (
		_quick_load_owner != 0 and not _quick_cancel_requested and not _quick_load_has_modal())
	if (not prepared or not same_context or old_opening != _prelude_opening or was_playing != _playing
			or old_state != _state or not target.mount_directory_checkpoint(_stage_canvas, _message)):
		target.close()
		target.queue_free()
		_motion_bridge.recover_previous()
		return false

	# The target now owns verified source pages and paused audio. Retire the
	# old story without publishing a title page between the two source pages.
	if was_playing:
		_show_title(false)
	if is_instance_valid(old_opening):
		old_opening.queue_free()
	_attach_prelude_opening(target)
	_flow_route_page = "prelude"
	_current_product = PreludeOpening.PRODUCT
	_ui.set_title_issue("")
	_configure_reference_audio()
	_playing = true
	_title.hide()
	_story.show()
	_motion_bridge.recovery_installed()
	target.publish_directory_checkpoint()
	if not navigation and not _quick_load_has_modal():
		_set_story_paused(false)
	return true


func _note_prelude_flow_line(reference: Dictionary, view: Dictionary, mark: Dictionary) -> void:
	if not _prelude_active():
		return
	var previous_edges := _navigation.prelude_traversal_count()
	if _navigation.note_prelude_read(reference, view, mark):
		_prelude_flow_dirty = true
	if _navigation.prelude_traversal_count() > previous_edges:
		_flush_prelude_flow()


func _gallery_visited(chapter: String) -> bool:
	return _navigation.uses_chapter_directory() and _navigation._history.route_slot(chapter).get("preview_read", false)


func _replay_projection_active() -> bool:
	return _gallery_recall.active() or _session.replay_projection_active()


func _start_gallery_recall(id: String) -> void:
	if age_recall_locked(id):
		return
	if not _available or _playing or not _ui.is_gallery(_overlay) or _quick_load_owner != 0 \
			or _progress_modes.busy or _storage_busy or _confirm.visible:
		return
	var row: Dictionary = _ui.gallery.recall_entry(id)
	if row.is_empty() or not _ensure_full_presentation() or not _flush_profile():
		return
	var event := _gallery_recall.begin(_session, row)
	if event.is_empty():
		return
	_close_overlay()
	_flow_route_page = ""
	if event.kind == "recall_restore":
		if not _valid_bookmark(event.bookmark) or not _restore_bookmark(event.bookmark, true, Callable(), {}, {}, true):
			_finish_gallery_recall()
		return
	_motion_bridge.retire("recall")
	match row.source:
		"OTA": _current_product = "after-story"
		"NP": _current_product = "np-asuka"
		_: _current_product = "main"
	_configure_reference_audio()
	_presentation.clear_presentation()
	_set_story_paused(false)
	_playing = true
	_title.hide()
	_story.show()
	_present(event)


func _finish_gallery_recall(return_to_gallery := true) -> void:
	_gallery_recall.end(_session)
	_show_title(true, false)
	if return_to_gallery:
		_ui.gallery.return_to_recall()
		_open_overlay(_ui.gallery)


func _bind_source_textbox()->void:
	# Toolbar is the target's shortcut analogue, not the original ten G817
	# controls. Keep target navigation accessible; project hidden state only
	# on actual dialogue/name/choice widgets in this reference implementation.
	_presentation.bind_source_textbox(_dialogue,_speaker,_message,_choice)

func _present(state: Dictionary, restored := false) -> void:
	# The OT source still emits a menu on return. Only a live receipt may
	# end a recall. Reject stale deliveries before touching any scene or age gate.
	if state.get("kind") == "gallery":
		var token: Variant = state.get("token")
		if not _playing or not token is String or token.is_empty() \
				or state.get("source") != "OT" or state.get("scene") != "gallery.sob":
			return
		var current := _session.current()
		if current.get("kind") != "gallery" or current.get("source") != "OT" \
				or current.get("scene") != "gallery.sob" or current.get("token") != token:
			return
		if _gallery_recall.active() and not _gallery_recall.returned(state):
			return
		_flow_route_page = ""
		_finish_gallery_recall()
		return
	if _age_screen != null and state.get("kind") != "age_intermission":
		_age_screen.retire()
		_age_carry = {}
	if _all_ages and state.get("kind") == "age_intermission":
		if state.get("can_continue") == true and _age_rating.mirror_opening(_reference(state)):
			_enter_mirror(state)
			return
		if _age_screen.visible and state.get("token") == _state.get("token"):
			return
		if not _age_screen.visible:
			_capture_age_reading()
		var previous := _state
		_state = state
		_show_age_intermission(previous)
		return
	if age_reference_locked(_reference(state)) and state.get("kind") in ["line","action","choice"]:
		# Dedicated producers cannot paint a protected reference via Player.
		var age_event := _session.protect_restored_age_content(_reference(state))
		if age_event.get("kind") == "age_intermission":
			_present(age_event)
		else:
			_present({"kind":"blocked","reason":AgeRating.NOTE})
		return
	if _gallery_recall.returned(state):
		_finish_gallery_recall()
		return
	if not _playing:
		return
	if _h12_chapter.hold(state,restored):
		_motion_bridge.retire("chapter-hold")
		_ui.reader.clear_reading_note()
		_story_hud_primed = false
		return
	if _opening_only and state.get("kind") != "blocked":
		var location := _reference(state)
		var scoped: bool = state.get("kind") == "action" and location.get("source") == "OT" \
			and location.get("scene") == "s00_00.sob" and location.get("visit_id") == "1" \
			and location.get("step") in MAIN_OPENING_STEPS
		if not scoped and not _ensure_full_presentation():
			state = state.merged({"kind": "blocked", "reason": PRESENTATION_LOAD_ERROR}, true)
	if state.get("source") == "Prelude" and state.get("prelude_restored") == true:
		_ui.reader.clear_reading_note()
		restored = true
		_navigation.reset_prelude_traversal()
	if state.get("kind")=="line" and not _opening_only and _presentation_is_full and not _presentation._muted:
		_presentation._upcoming.line(self,_presentation._catalog,_reference(state))
	_ui.system_hub.track_transition(state,restored)
	# Real accepted source row only: remove target menu widgets before the
	# common +71288 source post-menu wait. No automatic row selection.
	if _state.get("kind")=="choice" and state.get("kind")=="action" and state.get("action",{}).get("args",{}).get("service")=="ot-post-choice-background-wait":
		_choice.hide()
		_clear_rows(_choice_rows)
	_story_ui_hidden = false
	if _extra_voice!=null:_extra_voice.clear()
	_state = state
	if _presentation_is_full:
		_presentation.mirror_card(state)
	_completion.stop()
	_replay.disabled = true
	if not _gallery_recall.active() and _navigation.uses_chapter_directory() and _private_ota_menu(state):
		var finished_story := _session.completed_ota_story()
		if finished_story.is_empty():
			_motion_bridge.retire("return")
			_return_to_queued_title.call_deferred(_progress_epoch)
			return
		state = state.merged({"kind": "end", "ota_completion_root": finished_story}, true)
		_state = state
	_motion_bridge.visit(state, restored)
	_toolbar_input.synchronize(state, _held_gestures, _playing)
	_np_legacy_visual.update(_presentation, state, _session.snapshot)
	if state.get("kind") == "prelude_service" and state.get("source") == "Prelude" and _prelude_active():
		_force_skip_keys.clear()
		if state.get("prelude_phase") == "product_chapter_picker":
			_navigation.clear_prelude_tickets()
			_flush_queued_profile.call_deferred(_progress_epoch)
			if _flow_route_page == "prelude":
				_return_to_queued_title.call_deferred(_progress_epoch)
		_dialogue.hide()
		_status.hide()
		_choice.hide()
		_toolbar.hide()
		state_changed.emit(current_state())
		return
	if state.get("kind") == "line":
		_restore_source_dialogue_font()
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
	if not epoch.is_empty() and not _replay_projection_active():
		_navigation.begin_epoch(epoch)
		_navigation.set_current_reference(_reference(state), _navigation_context(state))
		if _navigation._current_source == _navigation.guide_state.JOINT and _current_product == "main" and state.get("kind") in ["line","choice"]:
			_navigation.guide_state.advance(1)
	var kind := String(state.get("kind", ""))
	if kind in ["line", "choice"] and not epoch.is_empty() and not _replay_projection_active():
		if _prelude_active() and kind == "choice" and not _pending_prelude_choice_cursor.is_empty():
			_navigation.reached_choices.resume(_pending_prelude_choice_cursor, epoch, state)
			_pending_prelude_choice_cursor = {}
		_navigation.reached_choices.begin(epoch)
	if kind not in ["line", "action"]:
		_force_skip_keys.clear()
		_np_fast_input.clear()
	var closing_chapter := kind == "action" and _is_chapter_action(state, "ot.chapter01_dialogue_fade", 5700)
	var closing_dialogue := kind == "action" and (_is_r23a_closing(state) or closing_chapter) and _dialogue.visible
	var ota_holds_window: bool = kind == "action" and state.get("source") == "OTA" \
		and state.get("action", {}).get("args", {}).get("message_visible") == true and _dialogue.visible
	if kind == "action" and state.get("action", {}).get("command") == "ota.gallery_message_fade":
		ota_holds_window = not _message.text.is_empty()
	var preserve_ui: bool = kind == "action" and _presentation.source_textbox_preserve(state.get("action", {}),
			str(state.get("source", state.get("reference", {}).get("source", ""))), _reference(state))
	if not preserve_ui:_reset_dialogue_window()
	_presentation.source_textbox_choice(kind=="choice")
	_choice.visible = kind == "choice"
	_status.visible = kind in ["blocked", "end", "title"] or kind.is_empty()
	if not preserve_ui:
		_dialogue.visible = closing_dialogue or ota_holds_window or kind == "line" or (kind == "choice" and not _message.text.is_empty())
	_save_button.disabled = kind not in ["line", "choice"] or _replay_projection_active() or not _session.np_r10_storage_allowed("save")
	$Story/Toolbar/Load.disabled = _prelude_active() or not _session.np_r10_storage_allowed("load")
	$Story/Toolbar/Log.disabled = _prelude_active() and not (_navigation.uses_chapter_directory() and kind == "line")
	$Story/Toolbar/Flow.disabled = _prelude_active() and not (_navigation.uses_chapter_directory() and kind == "line")
	if _prelude_active():
		_save_button.disabled = not (_prelude_opening.chapter_picker_active() and kind == "line")
	match kind:
		"line":
			_show_line(state, restored)
			if _extra_voice!=null and _presentation_is_full:_extra_voice.attach(self,state,restored)
		"choice":
			_show_choices(state)
			if not _replay_projection_active() and _navigation.note_player_menu_offer(state):
				_profile_dirty = true
			_note_reached_menu(state)
		"action":
			_play_action(state)
		"end", "title":
			if state.has("np_r10_sha256") and _finish_np_driver_transfer(state):
				return
			if state.get("source") == "NP" and state.has("np_r10_sha256") \
					and state.get("np_return") in ["title_usable", "selector_cancel_title"]:
				_profile_dirty = true
				state_changed.emit(current_state())
				_show_title()
				return
			var heading := _story_completion_heading(state)
			if heading.is_empty():
				_show_status("试玩结束" if _current_product.begins_with("trial-") else "篇章已结束",
					"可返回标题、查看已经到达的流程，或读取存档。")
			else:
				_play_story_completion(heading)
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
	if state.get("kind") != "choice" or reference.get("source") != "OTA":
		return false
	if reference.get("scene") in ["title", "extra"] and reference.get("step") in ["ota-entry-title", "ota-entry-extra"]:
		return true
	var route := _session.ota_sc05_chapter_return()
	if route.is_empty():
		return false
	_flow_route_page = route.page
	return true


func _sync_np_message_visibility() -> void:
	if not _playing or not _state.has("np_r10_sha256") or not _presentation.has_method("np_r10_set_message_visible"):
		return
	var message_visible: bool = _state.get("kind") == "line" and _dialogue.is_visible_in_tree()
	_presentation.call("np_r10_set_message_visible", message_visible)


func _story_completion_heading(state: Dictionary) -> String:
	if state.get("kind") != "end" or _replay_projection_active():
		return ""
	var work := "本篇"
	var page := ""
	var chapter_id := ""
	match _current_product:
		"main":
			page = "ai" if _returns_to_otr_title(state) else _session.completed_main_route()
		"after-story":
			work = "后日谈"
			var root: String = state.get("ota_completion_root", "")
			if state.get("flow_ota_parent_return") == "H793 -> MAIN@3492":
				var entry := FlowSourceEntry.ota_route(str(state.get("flow_ota_return", "")))
				root = str(entry.get("scene", ""))
				page = str(entry.get("heroine", ""))
			elif not root.is_empty():
				for entry: Dictionary in FlowSourceEntry.OTA_ENTRIES.values():
					if entry.get("scene") == root:
						page = str(entry.get("heroine", ""))
						break
			if not root.is_empty():
				chapter_id = "OTA:" + root
		_:
			return ""
	return _navigation.story_completion_name(page, chapter_id) + work


func _play_story_completion(heading: String) -> void:
	_status.hide()
	_dialogue.hide()
	_toolbar.hide()
	if _overlay != null:
		_close_overlay()
	if _confirm.visible:
		_confirm.hide()
		_discard_confirmation()
	_ui.close_sidebar()
	var focus := get_viewport().gui_get_focus_owner()
	if focus != null:
		focus.release_focus()
	for gesture: String in _held_gestures:
		_cinema_gestures[gesture] = {}
	_completion.play(heading,_state)


func _return_after_story_completion() -> void:
	if _playing and _completion.visible:
		_flow_route_page = ""
		_show_title()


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

func _set_speaker_text(speaker: String) -> void:
	_raw_speaker = speaker
	_speaker.text = SpeakerDisplay.label(speaker)
	_speaker.visible = not speaker.strip_edges().is_empty() and _ui.values.get("show_name",true)
	_ui._sync_nameplate()


func _show_line(state: Dictionary, restored: bool) -> void:
	_restore_source_dialogue_font()
	var body: Dictionary = state.get("line", state)
	var reference := _reference(state)
	var source := String(reference.get("source", ""))
	var raw_text := String(body.get("text", state.get("text", "")))
	var speaker := String(body.get("speaker", state.get("speaker", "")))
	var projected := ScriptTextFormat.project(source, raw_text, speaker, _node_id(reference), str(reference.get("step", "")))
	var text: String = projected.get("text", raw_text)
	var source_line:Dictionary=body.get("source_dialogue",{})
	var d:int=int(source_line.get("source_font_delta", projected.get("font_delta", 0)))
	var otr_style: Dictionary = body.get("otr_20a_source_font",{})
	if d!=0 or not otr_style.is_empty():
		var sz:int=_message.get_theme_font_size("normal_font_size")
		_source_dialogue_font_saved={"had":_message.has_theme_font_size_override("normal_font_size"),"size":sz}
		# The native ordinary text size is 22. Scale the actual target
		# widget consistently with the two authenticated source size-30 lines.
		var display_size := absi(sz)+d if otr_style.is_empty() else roundi(absi(sz)*float(otr_style.size)/22.0)
		_message.add_theme_font_size_override("normal_font_size",maxi(1,display_size))
	_set_speaker_text(speaker)
	if source == "OT":
		_presentation.source_textbox_normal_line(_speaker.visible)
	if source == "OTA":
		var ota_source_line: Dictionary = state.get("ota_source_line", body.get("ota_source_line", {}))
		OTABodyFormat.set_text(_message, text, ota_source_line.get("body_format", {}))
	else:
		_message.text = text
	if source == "OTV":
		_presentation.otv_source_message(_reference(state))
	_chapter_line = _chapter_line_contract(state)
	_ui.reader.prepare_line(state,_chapter_line)
	if source == "Prelude" and state.get("prelude_restored") == true:
		_page_restore_offset = state.get("h12_cursor",0)
	if _page_restore_offset>0:
		_ui.reader.pages.begin(_ui.reader.pages.body,_page_restore_offset)
	_page_restore_offset = 0
	if state.has("np_r10_sha256"):
		if _presentation.has_method("np_r10_present_page"):
			_presentation.call("np_r10_present_page", _reference(state), body.get("np_line", {}))
	_revealed = float(_message.get_total_character_count()) if restored else 0.0
	_message.visible_characters = -1 if restored else 0
	if _prelude_active():
		_line_pending = false
		_replay.disabled = not _ui.reader.prelude_has_voice()
		_focus_dialogue()
		return
	if not _chapter_line.is_empty():
		var skip: bool = not restored and _chapter_line.get("skip_allowed", false) == true \
			and not _chapter_modifier_keys.is_empty()
		var seen: bool = _chapter_line.get("was_read", false) == true
		var burst := int(_ot_playback["h9_1_2" if seen else "h9_1_0"]) != 0
		var delay_ms := int(_ot_playback["h9_1_3" if seen else "h9_1_1"])
		var speed := float(_ui.values.get("text_speed",.65))
		if speed>=.999:
			burst = true
		elif not is_equal_approx(speed,.65):
			delay_ms = clampi(roundi(1000./_ui.reader.rate()),0,255)
			burst = false
		_chapter_text.begin(_message.get_total_character_count(),restored,skip and not _ui.reader.pages.more(),burst,delay_ms)
		_chapter_read_noted = restored or (skip and not _ui.reader.pages.more())
		if not restored:
			var source_body := body.duplicate(false)
			if skip:
				source_body["voice_allowed"] = false
				if body.get("chapter_audio") is Dictionary:
					source_body["chapter_audio"] = body["chapter_audio"].duplicate(false)
					source_body["chapter_audio"]["skip_voice"] = true
			_presentation.show_line(_reference(state), source_body, true)
			_line_pending = not skip or _ui.reader.pages.more()
		_sync_chapter_text()
		_replay.disabled = skip or not _presentation.has_current_voice()
		if _overlay == null:
			_focus_dialogue()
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
	_replay.disabled = not _presentation.has_current_voice()
	if restored:
		_presentation.reference_g850_rebind(_reference(state),_session.reference_audio_visit_mode())
	if _overlay == null:
		_focus_dialogue()


const StoryChoiceStyle := preload("res://formal/ui/story_choice_style.gd")


func _refresh_story_choice_guide(before_layout:=false) -> void:
	if _state.get("kind")!="choice" or not _chapter_skip_menu.is_empty():
		return
	var replay := _replay_projection_active()
	var guided:=not replay and not _navigation.flow_guide_hero().is_empty()
	var fallback:Dictionary = _navigation.story_choice_recommendations(_reference(_state)) if guided else {}
	for button:Button in _choice_rows.get_children():
		var flags:Dictionary = {}
		if not replay and _navigation._flow_screen != null and _navigation._flow_screen.has_method("h12_option_flags"):
			flags = _navigation._flow_screen.h12_option_flags(_state,button.get_index(),fallback)
		var kind:String = flags.get("guide_kind",fallback.get(button.get_meta("option_id",""),""))
		var recommended:bool = flags.get("recommended",kind in ["required","story_score","story_required"])
		StoryChoiceStyle.update_guide(button,guided and recommended,flags.get("visited",false),kind if guided else "",
			_ui.values.get("reduce_flash",false),flags.get("selected",flags.get("visited",false)),flags)
	if not before_layout and _choice_rows.standalone:_choice_rows.refresh()

func _show_choices(state:Dictionary) -> void:
	_restore_source_dialogue_font()
	OTABodyFormat.clear(_message)
	var prompt := str(state.get("prompt",""))
	if not prompt.strip_edges().is_empty():
		_set_speaker_text(str(state.get("prompt_speaker","")))
		var cursor := _page_restore_offset
		if not _restore_choice_page and _dialogue.visible and _ui.reader.pages.body==prompt and not _ui.reader.pages.more():
			cursor = maxi(cursor,_ui.reader.pages.cursor())
		_ui.reader.pages.begin(prompt,cursor)
		_dialogue.show()
	elif _dialogue.visible:
		var manuscript := _ui.reader.pages.full()
		var offset := _page_restore_offset if _restore_choice_page else _ui.reader.pages.cursor()
		_ui.reader.pages.begin(manuscript,offset)
	else:
		_ui.reader.pages.begin("")
	_ui.reader.start_prompt(_restore_prompt_wait)
	_page_restore_offset = 0
	_message.visible_characters = -1
	_clear_rows(_choice_rows)
	for option:Dictionary in state.get("options",[]):
		var id := str(option.get("id",""))
		var button := _make_button(ScriptTextFormat.choice_label(_reference(state),option),54)
		button.name = "Option%d"%(_choice_rows.get_child_count()+1)
		button.set_meta("option_id",id)
		button.disabled = id.is_empty() or not bool(option.get("enabled",true))
		button.tooltip_text = button.text
		button.pressed.connect(_choose.bind(id))
		button.set_meta("ui_tone","choice")
		_choice_rows.add_child(button)
	for button:Button in _choice_rows.get_children():
		StoryChoiceStyle.configure(button,1280,false)
	_refresh_story_choice_guide(true)
	_set_choice_layout(true)
	_choice.visible = not _ui.reader.pending_choice()
	if _overlay == null:
		if _choice.visible:
			if _ui.values.get("auto_focus",true): _focus_base()
			else: get_viewport().gui_release_focus()
		else:
			_focus_dialogue()

func _set_choice_layout(standalone:bool) -> void:
	var prompt:Label = $Story/Choice/Prompt
	prompt.visible = not standalone
	_choice.add_theme_stylebox_override("panel",_choice_clear_style)
	var old_paper := _choice.get_node_or_null("StoryPaper")
	if old_paper != null:
		_choice.remove_child(old_paper)
		old_paper.queue_free()
	_choice_rows.set_mode(standalone)
	if standalone:
		H12.rect(_choice,0,0,1280,960)
		H12.rect(_choice_scroll,0,0,1280,960)
		_choice.mouse_filter = Control.MOUSE_FILTER_IGNORE
	else:
		_choice.mouse_filter = Control.MOUSE_FILTER_STOP
		StorySheet.layout(_choice,_choice_scroll,prompt,_choice_rows)
	_choice_scroll.mouse_filter = Control.MOUSE_FILTER_IGNORE if standalone else Control.MOUSE_FILTER_PASS
	_choice_scroll.scroll_vertical = 0
	H12.fade_in(_choice,.21)

func _advance(input_kind := "manual") -> void:
	if input_kind == "fast":
		_motion_bridge.enter_fast()
	if _h12_chapter.visible:return
	if _state.get("kind") == "age_intermission":
		if input_kind == "manual":
			_confirm_age_intermission()
		return
	if _quick_load_owner != 0 or _ui.pending_quick_load != null:
		return
	if _state.get("kind")=="choice" and _overlay==null and not _confirm.visible and _ui.reader.pending_choice():
		_ui.reader.advance_page()
		return
	if _overlay != null or _confirm.visible or not _playing or _story_ui_hidden or _state.get("kind") != "line":
		return
	if not _chapter_line.is_empty():
		_chapter_confirm_edge(false)
		return
	if _message.visible_characters >= 0:
		_reveal_line()
		return
	if _ui.reader.advance_page():
		return
	# Reflow can turn an already revealed first page into the final page. The
	# first input can arrive before the next frame has recorded the whole line.
	if _line_pending:
		_reveal_line()
	if _prelude_active():
		if _prelude_confirm_inflight:
			return
		_prelude_confirm_inflight = true
		await _prelude_opening.confirm(str(_state.get("prelude_operation", "")), _message, _ui.reader.pages)
		_prelude_confirm_inflight = false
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
	var text := _ui.reader.pages.full()
	var cursor := _ui.reader.pages.cursor()
	var speaker := _raw_speaker
	_message.text = ""
	_set_speaker_text("")
	var next: Dictionary = _session.advance(receipt, true)
	if next.get("kind") == "line" and next.get("reference") == _state.get("reference") and next.get("epoch") == _state.get("epoch"):
		_ui.reader.pages.begin(text,cursor)
		_message.visible_characters = -1
		_set_speaker_text(speaker)
		return
	_present(next)


func _advance_regular() -> void:
	if _chapter_line.is_empty():
		_advance()


func _advance_chapter_button() -> void:
	if not _chapter_line.is_empty():
		_advance()


func _choose(id: String) -> void:
	if _h12_chapter.visible:return
	if _ui.reader.pending_choice():
		return
	if _quick_load_owner != 0 or _ui.pending_quick_load != null:
		return
	if _overlay == null and not _confirm.visible and _playing and _state.get("kind") == "choice":
		if _state.get("source") == "Prelude":
			var operation: Variant = _state.get("prelude_operation")
			if _prelude_active() and operation is String and not operation.is_empty():
				var actual_choice := _state
				var accepted: bool
				if _prelude_opening.has_method("capture_reached_choice"):
					accepted = await _prelude_opening.call("choose_chapter_option", operation, id, _navigation.reached_choices.leave_menu)
				else:
					accepted = await _prelude_opening.choose_chapter_option(operation, id)
				if accepted:
					if _navigation.note_prelude_accepted_choice(actual_choice, id):
						_profile_dirty = true
			return
		var admission:Dictionary={}
		if _state.get("source")=="OT" and _state.get("scene")=="s01_02c.sob" and _state.get("step")=="native-choice-15612":
			admission=_presentation.ot_post_choice_admission(_reference(_state),func()->Dictionary:return {"effects_reference":_reference_effect_context.sample(true,false)})
		var record_choice := not _replay_projection_active()
		if record_choice:
			_navigation.stage_player_choice(_state, id)
		var selected: Dictionary = _session.choose(id, admission)
		if record_choice and not selected.is_empty() and selected.get("kind") != "blocked" \
				and (selected.get("kind") != "choice" or _reference(selected) != _reference(_state)):
			_navigation.reached_choices.leave_menu(id)
			_profile_dirty = true
		if record_choice and _navigation.finish_player_choice(selected):
			_profile_dirty = true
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
	_completion.observe_action(state,action)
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
		action["args"] = OpeningSettings.animation_arguments(args, _ot_playback)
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
	if not _playing or not token is String or not is_same(token, _action_token):
		return
	# A return may close a replay before the next state is published.
	var in_replay := _replay_projection_active()
	var finished := _state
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
	# A signal handler can leave the story or load a different session.
	if not _playing or not is_same(_state, finished) or _state.get("token") != token:
		return
	if _opening_only and _reference(_state).get("step") == MAIN_OPENING_SERVICE_STEP and receipt.get("ok", true):
		var prepared: bool = await _presentation.finish_main_opening(_presentation_root)
		if not _playing or _state.get("token") != token:
			return
		if prepared:
			_presentation_is_full = true
			_opening_only = false
			_accepted_opening_intent = -1
		elif not _ensure_full_presentation():
			_present(_state.merged({"kind": "blocked", "reason": PRESENTATION_LOAD_ERROR}, true))
			return
	if not np_action:
		next_state = _session.complete(str(token), receipt)
	if next_state.get("token") == token:
		var stopped := _state.duplicate(false)
		stopped.kind = "blocked"
		stopped.reason = "演出回执与当前剧情位置不一致。"
		_present(stopped)
		return
	if not in_replay and next_state.get("kind") != "blocked":
		_completion.observe_receipt(finished, receipt)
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
	_set_speaker_text("")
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
	var confirm := _make_button("跳过本场", 54)
	confirm.name = "ChapterSkip"
	confirm.pressed.connect(_submit_chapter_skip.bind(0))
	_choice_rows.add_child(confirm)
	var cancel := _make_button("继续阅读", 54)
	cancel.name = "ChapterKeepReading"
	cancel.pressed.connect(_submit_chapter_skip.bind(1))
	_choice_rows.add_child(cancel)
	H12.button(confirm,"red",23)
	_set_choice_layout(false)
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
		_finish_immediate_dialogue_fade.call_deferred(_chapter_fade)


func _finish_immediate_dialogue_fade(request: Dictionary) -> void:
	# Another visit may already be fading the same window by the time the
	# deferred callback runs. Only the request that scheduled it can finish.
	if is_same(request, _chapter_fade):
		_commit_chapter_dialogue_fade()
	elif is_same(request, _ota_message_fade):
		_retire_ota_message_fade("fast_entry", "")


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
		_finish_immediate_dialogue_fade.call_deferred(_ota_message_fade)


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
	_set_speaker_text(str(args.get("prompt_speaker","")))
	_ui.reader.pages.begin(prompt)
	_message.visible_characters = 0
	_revealed = 0.0
	_dialogue.show()
	_ota_voiced_prompt = {"token": token, "action": action, "voice": voice}


func _finish_ota_voiced_prompt() -> void:
	var request := _ota_voiced_prompt
	if request.is_empty() or request.token != _action_token:
		return
	if _ui.reader.pages.more():
		_ui.reader.advance_page()
		_message.visible_characters = 0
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


func _flow_guide_flags() -> Dictionary:
	return _session.flow_guide_flags(_playing)


func _flow_gallery_progress() -> Dictionary:
	return _session.guide_gallery_flags(_navigation._guide_cg.gate_banks)


func _reference(state: Dictionary) -> Dictionary:
	var reference: Dictionary = state.get("reference", {}).duplicate(false)
	for field: String in ["source", "scene", "step", "epoch", "visit_id"]:
		if state.has(field) and not reference.has(field):
			reference[field] = state[field]
	return reference


func _gallery_profile_changed(_flag: int) -> void:
	if _gallery_recall.active():
		return
	# Uses the existing profile writer/cadence; no bookmark or visual state saved mid-transition.
	_profile_dirty = true
	if int(Time.get_unix_time_from_system()) - _last_profile_write >= PROFILE_WRITE_INTERVAL:
		_flush_queued_profile.call_deferred(_progress_epoch)


func _scene_entered(reference: Dictionary, runtime: Dictionary) -> void:
	if _restoring or _replay_projection_active():
		return
	var epoch := str(reference.get("epoch", runtime.get("epoch", "")))
	if epoch.is_empty() or not _navigation.begin_epoch(epoch):
		return
	if _current_product == "main" and _node_id(reference) == _navigation.guide_state.JOINT:
		_navigation.guide_state.advance(1)
	# R24 adopts its first displayed, fully owned frame via note_line.
	if reference.get("source") == "OTR" and reference.get("scene") == "s03_24.tob":
		return
	if _navigation.note_visit(epoch, reference, _bookmark(runtime)):
		_profile_dirty = true
	var now := int(Time.get_unix_time_from_system())
	if now - _last_profile_write >= PROFILE_WRITE_INTERVAL:
		_flush_queued_profile.call_deferred(_progress_epoch)


func _scene_transitioned(previous: Dictionary, following: Dictionary) -> void:
	if _restoring or _replay_projection_active():
		return
	var from := _node_id(previous)
	_completion.observe_transition(previous,following)
	var to := _node_id(following)
	_h12_chapter.cue(from,to)
	if _current_product == "main" and from == _navigation.guide_state.JOINT and to in ["OT:s04_06j1.sob","OT:s04_06j2.sob"]:
		_navigation.guide_state.advance(2)
	var epoch := str(following.get("epoch", ""))
	var edge := str(following.get("edge_id", ""))
	if _navigation.note_player_choice(previous, following):
		_profile_dirty = true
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
		result["preceding_line"] = {"speaker": _raw_speaker, "text": _ui.reader.pages.full()}
	if runtime.is_empty() and _state.get("kind") in ["line","choice"] and _ui.reader.pages.ranges.size()>1:
		result["h12_cursor"] = _ui.reader.pages.cursor()
		if _state.get("kind")=="choice" and _ui.reader.wait_last:
			result["h12_prompt_wait"] = true
	if runtime.is_empty():
		var cursor := _navigation.reached_choices.cursor()
		if not cursor.is_empty():
			result[ChoiceWalk.CURSOR] = cursor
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


# Prefer the first illustrated line. A player can also reopen a chapter
# before reaching it. Verify the actual preceding white page and the prior
# title page for that same visit, then let the normal route preflight run.
func _saved_opening_owner(runtime: Dictionary) -> Dictionary:
	if runtime.reference.get("scene") != "s01_02a.sob" or not runtime.get("entry_pending") or runtime.get("whole_upgrade_live") != true:
		return {}
	var id := JSON.stringify([runtime.epoch, runtime.visit_id, "OT:s01_02a.sob", "line-79"])
	var row: Dictionary = _navigation._history.read_confirmed_line_bookmark(id)
	if row.is_empty():
		for step: String in ["line-10", "line-14"]:
			var key := JSON.stringify([runtime.epoch, runtime.visit_id, "OT:s01_02a.sob", step])
			var early: Dictionary = _navigation._history.read_confirmed_line_bookmark(key)
			if early.is_empty() or not _valid_bookmark(early) or early.runtime.get("whole_upgrade_live") != true:
				continue
			var page: Dictionary = early.presentation.stage
			var spare: Dictionary = page.get("chapter01", {}).get("pending", {})
			if (early.runtime.get("whole_upgrade_visit_v1") == runtime.get("whole_upgrade_visit_v1")
					and early.runtime.get("stage_entry_context") == runtime.get("stage_entry_context")
					and page.get("background", {}).get("asset", {}).get("solid_color") == 0xffffff
					and page.get("layers", {}).is_empty() and spare.get("layers", {}).is_empty()
					and spare.get("background", {}).get("asset", {}).get("asset_key") == "OT:PIC.LPK/ef05a.elg"):
				return {"source":"OT", "scene":runtime.reference.scene, "visit_id":runtime.visit_id}
	if row.is_empty() or not _valid_bookmark(row) or row.runtime.get("whole_upgrade_live") != true \
			or row.runtime.get("whole_upgrade_visit_v1") != runtime.get("whole_upgrade_visit_v1"):
		return {}
	var stage: Dictionary = row.presentation.stage
	var scope := {"source":"OT", "scene":"s01_02a.sob", "visit_id":runtime.visit_id}
	var owner: Variant = stage.get("ot_approx_stage")
	var bg: Variant = stage.get("background")
	if owner is Dictionary and owner.get("schema") == "wingless-ot-approx-stage-state/1" and owner.get("scope") == scope \
			and stage.get("ot_stage_scope") == scope and bg is Dictionary and bg.get("asset") is Dictionary \
			and bg.asset.get("asset_key") == "OT:PIC.LPK/bg41e.elg":
		return scope
	return {}


func _set_otr_audio_bookmark_reference(reference: Dictionary, runtime: Dictionary) -> void:
	var saved: Dictionary = runtime.get("reference", {})
	var scene: String = saved.get("scene", "")
	if saved.get("source") != "OTR" or reference.get("source") != "OTR" or not scene.begins_with("s03c_") \
			or scene in ["s03c_06a.tob", "s03c_06b.tob"] or runtime.has("otr_20a_checkpoint_v1"):
		return
	var visit := _session._otr_visual_visit()
	var source_owner: Variant = runtime.get("state", {}).get("otr", {}).get("owner")
	if not source_owner is String or source_owner.is_empty() or visit.get("source_owner") != source_owner \
			or visit.get("epoch") != reference.get("epoch") or visit.get("visit_id") != reference.get("visit_id") \
			or visit.get("scene") != scene or reference.get("scene") != scene or reference.get("step") != saved.get("step"):
		return
	reference["otr_route_audio_restore"] = {"visit": visit, "previous": {"scene": scene,
		"step": saved.step, "epoch": runtime.epoch, "source_owner": source_owner}}


func _mirror_saved_voice(value: Dictionary, saved: Dictionary, restored: Dictionary) -> void:
	# Resolve only the verified current line. The two silent pages can
	# retain the still-playing tail of the preceding approved utterance.
	var ref := _reference(restored)
	var silent: bool = ref.step in ["line-86","line-88"]
	var cue := restored
	if silent:
		ref.step = "line-84"
		cue = _session._store.step_at(_session._scene, ref.step)
	if not cue.get("voice") is Dictionary or cue.get("voice_allowed",true) == false:
		return
	var row: Dictionary = _presentation._catalog.find(ref, cue.voice, "audio")
	var path: String = row.get("files",{}).get("main","")
	if path.is_empty():
		return
	if not silent:
		value.voice = path
	var sound: Dictionary = saved.get("sounds",{}).get("voice",{})
	if sound.get("path") == path and sound.get("loop") == false:
		value.sounds.voice = sound.duplicate(true)


func _restore_bookmark(bookmark: Dictionary, replay_voice: bool, commit_history := Callable(), slot_progress: Dictionary = {},
		prepared_line: Dictionary = {}, flow_card := false, from_slot := false, chapter_restart := "", chapter_bank := false) -> bool:
	_restore_note = ""
	var saved_ref: Dictionary = bookmark.get("runtime",{}).get("reference",{})
	var protected_save := age_reference_locked(saved_ref)
	var age_restore_stage: Dictionary = {}
	var mirror_page := _all_ages and not protected_save and AgeRating.Bath.mirror_dialogue(saved_ref)
	var mirror_saved: Dictionary = {}
	if mirror_page:
		mirror_saved = bookmark.presentation
		bookmark = bookmark.merged({"presentation":_age_music(mirror_saved)},true)
		prepared_line = {}
	if protected_save:
		var interval: Dictionary = _age_rating.protected_interval(saved_ref)
		var native: Dictionary = bookmark.runtime.get("native_cursor",{})
		var native_without_return: bool = not native.is_empty() and saved_ref.get("source") not in ["NP","OTA"] 			and interval.get("native_resume",{}).is_empty()
		var mirror := _age_rating.mirror_opening(saved_ref)
		if (not from_slot and not (mirror and chapter_bank)) or interval.get("resume",{}).is_empty() or native_without_return:
			_restore_note = AgeRating.SAVE_NOTE
			return false
		if mirror:
			var music := _age_music(bookmark.presentation)
			age_restore_stage = _age_music(_chapter_av_restore.repair(music, saved_ref, bookmark.runtime.state.ot.flags))
		elif interval.get("carry_safe_stage",false):
			age_restore_stage = _safe_age_stage(bookmark.presentation)
		bookmark = bookmark.merged({"presentation":{"stage":{},"sounds":{},"voice":""}},true)
		prepared_line = {}
	if _all_ages and _age_rating.presentation_locked(bookmark.get("presentation",{})):
		_restore_note = AgeRating.SAVE_NOTE
		return false
	if not _ensure_full_presentation():
		return false
	if chapter_restart == "OTR:s03c_06a.tob" and not _presentation.otr_aya06_chapter_front(bookmark.presentation):
		return false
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
	var r24_scope := {}
	if bookmark.runtime.reference.get("scene") == "s03_24.tob":
		r24_scope = _session.r24_bookmark_scope(bookmark.runtime)
	var r24_plan := _presentation.prepare_r24_bookmark(bookmark.runtime, bookmark.presentation, r24_scope)
	if not r24_plan.get("ok", false):
		push_warning(str(r24_plan.get("reason", "")))
		return false
	var entry_replay := _session.flow_entry_replay(bookmark.runtime, _saved_opening_owner(bookmark.runtime)) if flow_card else {}
	# Do not replace a live scene with an opening entry lacking its proof.
	if (flow_card and bookmark.runtime.entry_pending and saved_ref.get("scene") == "s01_02a.sob"
			and bookmark.runtime.has("whole_upgrade_visit_v1") and entry_replay.is_empty()):
		return false
	var leaving_prelude := _prelude_active()
	var previous: Dictionary = _session.snapshot() if _playing and not leaving_prelude else {}
	if _applying_route and _playing and previous.is_empty():
		return false
	var guide_prefix := _navigation.guide_rollback_prefix(previous) if _applying_route else {}
	var prior_choice_cursor := _navigation.reached_choices.cursor()
	var aya_bookmark: bool = _presentation.otr_aya06_bookmark(bookmark.runtime.reference)
	var aya_effects_enabled: bool = _reference_effect_context.configuration().get("H9_0_6", 1) != 0
	var visual_can_reject: bool = _applying_route or not entry_replay.is_empty() or bookmark.runtime.has("otv_source_prefix") or bookmark.presentation.has("np_r10_visual") \
		or bookmark.runtime.has("otr_06c_bg20c_v1") or bookmark.runtime.has("otr_20a_checkpoint_v1") \
		or aya_bookmark or r24_plan.has("state") or previous.get("reference", {}).get("scene") == "s03_24.tob"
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
	var old_cursor := _ui.reader.pages.cursor()
	var visible_characters := _message.visible_characters
	var revealed := _revealed
	var line_pending := _line_pending
	var chapter_reading := _chapter_text.snapshot() if not _chapter_line.is_empty() else {}
	var paused := _overlay != null or _confirm.visible
	_motion_bridge.retire("restore")
	if not _playing:_configure_reference_audio()
	var runtime: Dictionary = bookmark.runtime
	var prior_progress: Dictionary
	if not slot_progress.is_empty():
		prior_progress = _session.profile()
		_session.load_profile(SlotProgress.merge(prior_progress, slot_progress))
	_restoring = true
	var restored: Dictionary = _session.restore(runtime, flow_card, not entry_replay.is_empty(), chapter_restart)
	if protected_save and restored.get("kind") != "blocked" and not restored.is_empty():
		restored = _session.protect_restored_age_content(saved_ref)
	if restored.is_empty() or restored.get("kind") == "blocked":
		if not slot_progress.is_empty():
			_session.load_profile(prior_progress)
		if restored.get("restore_unchanged", false):
			# The displayed stage and its actors still hold the original
			# visit. Reopening the old line would invalidate their next cue.
			_restore_note = restored.reason
		elif not previous.is_empty():
			_state = _session.restore(previous)
			_navigation.resume_guide_prefix(guide_prefix, previous, _state)
			_navigation.reached_choices.resume(prior_choice_cursor, str(_state.get("epoch", "")), _state)
			_navigation.begin_epoch(str(_state.get("epoch", "")))
			_navigation.set_current_reference(_reference(_state), _navigation_context(_state))
		_restoring = false
		_motion_bridge.recover_previous(not _playing or (not previous.is_empty() and _state.get("kind") in ["line", "action", "choice"]))
		_motion_bridge.recover_slot_voice(previous)
		return false
	_restoring = false
	# Launch restored audio on an unpaused host so the first mix is audible.
	# A device rejection below restores the original modal pause.
	_set_story_paused(false)
	var flags: Dictionary = runtime.state.get("ot", {}).get("flags", {})
	var presentation: Dictionary = _np_legacy_visual.retime_bookmark(runtime, bookmark.presentation, _navigation._history, prepared_line)
	var slot_stage := {}
	var resume_slot := Callable()
	if from_slot and not prepared_line.is_empty() and _presentation.has_saved_line_pages(runtime, presentation.stage) \
			and _valid_bookmark(prepared_line) and _presentation.has_saved_line_pages(prepared_line.runtime, prepared_line.presentation.stage) \
			and _presentation.SavedLineStage.row_matches(bookmark, prepared_line):
		var route := _session.saved_line_route(runtime, presentation.stage.ot_stage_scope)
		if not route.is_empty():
			slot_stage = presentation.stage
			resume_slot = _resume_slot_row.bind(route, prepared_line.runtime.epoch)
	var source_chapter: Dictionary = runtime.state.get("ot", {}).get("chapter01", {})
	if not source_chapter.has("contract") or source_chapter.get("legacy_restore", false):
		presentation = _chapter_av_restore.repair(presentation, runtime.reference, flags)
	if mirror_page and restored.get("kind") == "line":
		_mirror_saved_voice(presentation, mirror_saved, restored)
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
	# A chapter card can carry a live old product SE from the original entry.
	# Recover it when the saved sound can be tied to the verified source lane.
	var otr_chapter_sound: bool = chapter_bank and restored_reference.get("step") == "line-2" \
			and restored_reference.get("scene") != "s03c_20a.tob"
	if (from_slot or otr_chapter_sound) and restored.get("kind") == "line":
		_set_otr_audio_bookmark_reference(restored_reference, runtime)
		if otr_chapter_sound and restored_reference.has("otr_route_audio_restore"):
			restored_reference.otr_route_audio_restore["chapter_bank_audio"] = {
				"audio":_reference_audio_settings.merged({"mode":"reference_approximate"},true),
				"effects":_reference_effect_context.sample(true,true)}
	if r24_plan.has("state"):
		restored_reference["otr_r24_restore"] = r24_plan.merged({"epoch":restored.get("epoch")})
	if runtime.has("otr_20a_checkpoint_v1"):
		restored_reference["otr_20a_resume"] = _session._otr_visual_visit()
	elif restored_reference.get("scene")=="s03c_20a.tob" and restored.get("kind")=="line":
		restored_reference["otr_20a_body"] = _session._otr_visual_live.body_20a_restore(
			restored_reference, _session._otr_visual_visit(), runtime.epoch)
	var installed: bool = (protected_save and restored.get("kind")=="age_intermission") or (_presentation.restore(presentation, replay_voice and chapter_restart.is_empty(), legacy_audio,
			restored_reference, np_before_audio, slot_stage, resume_slot,
			_motion_bridge.restored_voice_check(restored) if from_slot and not protected_save and not replay_voice else Callable()) \
			and _presentation.restore_otr_06c_bg20c(runtime,presentation,_session._otr_visual_visit()) \
			and (restored.get("kind") != "line" or _presentation.restore_otr_aya06(restored_reference, presentation,
				runtime.state.get("otr", {}).get("owner", ""), aya_effects_enabled)))
	if installed and restored.get("kind") == "flow_entry":
		_restoring = true
		restored = _session.resume_flow_entry(entry_replay, runtime.epoch)
		_restoring = false
		installed = not restored.is_empty() and restored.get("kind") != "blocked"
	if not installed:
		if not slot_progress.is_empty():
			_session.load_profile(prior_progress)
		if not previous.is_empty():
			if _applying_route:
				_restoring = true
			var prior: Dictionary = _session.restore(previous)
			_restoring = false
			if not prior.is_empty() and prior.get("kind") != "blocked":
				_navigation.resume_guide_prefix(guide_prefix, previous, prior)
				_navigation.reached_choices.resume(prior_choice_cursor, str(prior.get("epoch", "")), prior)
				_presentation.set_reference_audio_mode(_session.reference_audio_visit_mode())
				var previous_reference := _reference(prior)
				if prior.get("kind") == "line":
					_set_otr_audio_bookmark_reference(previous_reference, previous)
				if previous_r24.has("state"):
					previous_reference["otr_r24_restore"] = previous_r24.merged({"epoch":prior.get("epoch")})
				if previous.has("otr_20a_checkpoint_v1"):
					previous_reference["otr_20a_resume"] = _session._otr_visual_visit()
				elif previous_reference.get("scene")=="s03c_20a.tob" and prior.get("kind")=="line":
					previous_reference["otr_20a_body"] = _session._otr_visual_live.body_20a_restore(
						previous_reference, _session._otr_visual_visit(), previous.epoch)
				var prior_check := _motion_bridge.rebuilt_voice_check(previous, prior, previous_visual)
				var motion_stage_ok: bool = _presentation.restore(previous_visual, false, {}, previous_reference, Callable(), {}, Callable(), prior_check)
				var motion_06c_ok: bool = _presentation.restore_otr_06c_bg20c(previous,previous_visual,_session._otr_visual_visit())
				var motion_aya_ok := true
				if prior.get("kind") == "line":
					motion_aya_ok = _presentation.restore_otr_aya06(previous_reference, previous_visual, previous.state.get("otr", {}).get("owner", ""), aya_effects_enabled)
				if not motion_stage_ok or not motion_06c_ok or not motion_aya_ok:
					_motion_bridge.reject_recovery()
				_page_restore_offset = old_cursor
				_present(prior, true)
				if prior.get("kind") == "line":
					_line_pending = line_pending
					_revealed = revealed
					_message.visible_characters = visible_characters
					if not chapter_reading.is_empty() and not _chapter_line.is_empty():
						_chapter_text.restore(chapter_reading)
						_chapter_read_noted = not line_pending
						_sync_chapter_text()
		elif aya_bookmark or not entry_replay.is_empty():
			_presentation.clear_presentation()
		_set_story_paused(paused)
		_motion_bridge.recover_previous(not _playing)
		return false
	_motion_bridge.recovery_installed()
	if leaving_prelude:
		_prelude_opening.close()
		_flow_route_page = ""
	_np_legacy_visual.retime_after_bookmark(_presentation, runtime, presentation)
	_presentation.recover_06c_completed_front(_session.historical_06c_completed_front(), bookmark.presentation.get("stage", {}))
	if from_slot and restored.get("kind") == "line" and restored_reference.get("source")=="OTR":
		var cg: Dictionary = _session.restored_aya_saved_cg(restored_reference)
		if not cg.is_empty():
			_presentation.recover_aya_saved_cg(cg,restored_reference)
	if flow_card and restored.get("kind") == "line":
		_presentation.recover_aya_native_front(_session.restored_aya_native_front())
	if not np_before_audio.is_valid() and commit_history.is_valid():
		commit_history.call()
	if _navigation.uses_chapter_directory() and not _gallery_recall.active():
		_session.note_flow_restored_bookmark(runtime, _navigation._history)
		var existing: Dictionary = _session.profile()
		var migrated := FlowProgress.restore_legacy(existing, {"history": _navigation._history})
		if existing != migrated:
			_session.load_profile(migrated)
			_profile_dirty = true
	_action_token = null
	_cinema_token = null
	_story_hud_primed = false
	_ui.reader.clear_reading_note()
	_current_product = String(bookmark["product"])
	var restored_g850 := OTG850.tag_restored_sound(_presentation, _session.ot_line_sound.binding_at(_reference(restored)))
	_session.note_restored_ot_line_sound(_ot_playback[OTG850.SETTING], restored_g850)
	_playing = true
	_title.hide()
	_story.show()
	OTABodyFormat.set_text(_message, "")
	_set_speaker_text("")
	if restored.get("kind") == "choice":
		var preceding: Variant = bookmark.get("preceding_line", {})
		if preceding is Dictionary:
			preceding = ScriptTextFormat.previous_choice_line(_reference(restored),preceding)
		if preceding is Dictionary and preceding.get("text") is String and preceding.get("speaker") is String:
			_message.text = ScriptTextFormat.visible_text(String(_reference(restored).get("source", "")),
				preceding["text"], preceding["speaker"])
			_message.visible_characters = -1
			_set_speaker_text(preceding["speaker"])
	var was_line: bool = runtime.event.get("kind") == "line"
	# A saved line can precede the first picture command. Its settled
	# predecessor pages need the same source preflight for every entry path,
	# before the first new log row is published. A slot with current pages
	# still requires its separate row and transition checks above.
	if was_line and not runtime.entry_pending and runtime.resume.get("origin") == "step":
		if flow_card and bookmark.presentation.stage.has("ot_approx_stage"):
			_session.resume_bookmarked_line(runtime, _presentation.resume_bookmarked_line_stage, true)
		else:
			_session.resume_bookmarked_prelude(runtime)
		if _presentation.SavedLineStage.residual_candidate(runtime, bookmark.presentation.stage):
			var witness: Dictionary = prepared_line if from_slot else bookmark
			if not witness.is_empty() and _valid_bookmark(witness) and witness.runtime.reference == runtime.reference \
					and witness.runtime.visit_id == runtime.visit_id and witness.runtime.get("whole_upgrade_live") == true \
					and runtime.whole_upgrade_visit_v1.merged({"epoch":witness.runtime.epoch}, true) == witness.runtime.get("whole_upgrade_visit_v1"):
				var route := _session.saved_residual_route(runtime)
				if not route.is_empty() and _session.resume_saved_stage_line(_presentation.resume_residual_line_stage.bind(
						bookmark.presentation.stage, witness.presentation.stage), route):
					_remember_slot_row(witness.runtime.epoch)
	if not _gallery_recall.active():
		_navigation.reached_choices.resume(bookmark.get(ChoiceWalk.CURSOR), str(restored.get("epoch", "")), restored)
	if _age_screen.visible or restored.get("kind") == "age_intermission":
		_clear_reading_modifiers()
		_age_screen.retire()
		_chapter_line = {}
	if protected_save:
		_age_carry = age_restore_stage
	_page_restore_offset = maxi(0,bookmark.get("h12_cursor",0)) if bookmark.get("h12_cursor") is int else 0
	_page_restore_offset = preload("res://formal/manuscript.gd").restore_cursor(bookmark,restored,_page_restore_offset)
	_restore_choice_page = restored.get("kind")=="choice"
	_restore_prompt_wait = _restore_choice_page and bookmark.get("h12_prompt_wait",false)==true
	_present(restored, was_line)
	_page_restore_offset = 0
	_restore_choice_page = false
	_restore_prompt_wait = false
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


func _resume_slot_row(route: Dictionary, recorded_epoch: String) -> bool:
	if not _session.resume_saved_stage_line(_presentation.resume_slot_line_stage, route):
		return false
	_remember_slot_row(recorded_epoch)
	return true


func _remember_slot_row(recorded_epoch: String) -> void:
	var line: Dictionary = _session.current()
	_restored_slot_row = {"epoch":line.epoch, "visit_id":line.visit_id, "reference":line.reference,
		"recorded_epoch":recorded_epoch}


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
	if _quick_load_owner != 0:
		_navigation.finish_restore(false)
		return
	if _np_credits_active():
		var runtime: Dictionary = bookmark.get("runtime", {})
		var index: int = _navigation.np_current_log_index(runtime, str(_state.get("epoch", "")))
		if (not replay_voice or index < 0 or not _valid_bookmark(bookmark)
				or not _request_np_driver_transfer("history", index, {"bookmark": bookmark, "replay_voice": replay_voice})):
			_navigation.finish_restore(false)
		return
	var succeeded := _valid_bookmark(bookmark) and _restore_bookmark(bookmark, replay_voice, Callable(), {}, {}, _navigation._mode == "flow")
	if succeeded and bookmark.has("line") and replay_voice:
		_session.resume_dialogue_log_line(bookmark.runtime, _presentation.resume_bookmarked_line_stage.bind(bookmark))
		_remember_slot_row(bookmark.runtime.epoch)
	_navigation.finish_restore(succeeded)
	if succeeded:
		_profile_dirty = true


func _choice_jumps_allowed() -> bool:
	return _available and _playing and not _story_ui_hidden and _overlay == null and not _confirm.visible and not _restoring \
		and not _progress_modes.busy and not _storage_busy and _quick_load_owner == 0 \
		and _ui.pending_quick_load == null and not _prelude_restore_pending \
		and not _replay_projection_active() and not _cinema_owns_input() and not _np_credits_active() \
		and _state.get("kind") in ["line", "choice"]


func _note_reached_menu(state: Dictionary) -> void:
	if _replay_projection_active():
		return
	if _prelude_active():
		if not _prelude_opening.has_method("capture_reached_choice"):
			return
		var mark: Dictionary = _prelude_opening.call("capture_reached_choice")
		if not mark.is_empty():
			_navigation.reached_choices.note_prelude_menu(mark, state)
		return
	if state.has("np_r10_sha256") and state.get("step") not in NP_STORY_CHOICES:
		return
	var reached := _bookmark()
	if _valid_bookmark(reached) and _navigation.reached_choices.note_menu(reached):
		_profile_dirty = true


func _jump_reached_choice(direction: int) -> void:
	if not _choice_jumps_allowed():
		return
	var target := _navigation.reached_choices.target(direction)
	if target.has(ChoiceWalk.PRELUDE):
		if _prelude_active() and _prelude_opening.has_method("restore_reached_choice"):
			_pending_prelude_choice_cursor = target[ChoiceWalk.CURSOR]
			var motion_ticket := _motion_bridge.begin_reached_choice(target[ChoiceWalk.PRELUDE])
			var motion_choice_ok: bool = _prelude_opening.call("restore_reached_choice", target[ChoiceWalk.PRELUDE])
			_motion_bridge.finish_reached_choice(motion_ticket, motion_choice_ok)
			_pending_prelude_choice_cursor = {}
			_sync_choice_jump_controls()
		return
	if not _valid_bookmark(target) or target.runtime.get("product_id") != _current_product:
		return
	if _restore_bookmark(target, false):
		_profile_dirty = true
		_reading_click = ""
		_sync_choice_jump_controls()


func _story_hud_context() -> bool:
	if not _playing or _completion.visible or _h12_chapter.visible or _cinema_owns_input() \
			or not _chapter_skip_menu.is_empty() or _ota_opening_blocks_story_ui() or _np_credits_active():
		return false
	if _state.get("kind") in ["line","choice"]:
		return _toolbar.visible
	if _state.get("kind") != "action" or not _story_hud_primed:
		return false
	var action: Dictionary = _state.get("action",{})
	# Only OTV's full chapter card takes over the screen. Mode 0 is the
	# split-panel effect. The wait and exit inherit the opening row's state.
	if action.get("command") == "otv.stage_pilot":
		var row: Dictionary = action.get("args",{}).get("row",{})
		if row.get("kind") == "EyeCatch":
			var image: Variant = row.get("fields_first_occurrence",{}).get("Image")
			if image is Array and not image.is_empty() and image[0] == 1:
				return false
	if _state.has("np_r10_sha256"):
		var args: Dictionary = action.get("args",{})
		if args.get("semantics",{}).get("rule") in ["eyecatch","credits"] or args.get("receipt_kind") in [
				"credits.rolling_tail","framework.original_date_worker_result","framework.original_date_path","framework.original_date_post_worker"]:
			return false
	return action.get("command") not in ["ot.chapter01_eyecatch","ot.native_eyecatch","ota.chapter_eyecatch",
		"eyecatch.show","ota.service.notice","flow.retire_source","credits.rolling_tail"]


func _sync_choice_jump_controls() -> void:
	# Source animation, sound and wait actions own input. Keep the last readable
	# chapter and tool artwork in place without opening a new input route.
	_story_hud_primed = _story_hud_context()
	var shown := _story_hud_primed and not _story_ui_hidden and _overlay == null and not _confirm.visible
	var layer: Control = _ui.actions._choice_jump_layer
	var holding: bool = _story_hud_primed and _state.get("kind") == "action"
	layer.mouse_behavior_recursive = MOUSE_BEHAVIOR_DISABLED if holding else MOUSE_BEHAVIOR_INHERITED
	layer.focus_behavior_recursive = FOCUS_BEHAVIOR_DISABLED if holding else FOCUS_BEHAVIOR_INHERITED
	_ui.reader.reading_note.expose(shown)
	if holding:
		layer.visible = shown
		return
	var allowed := _choice_jumps_allowed()
	var previous := allowed and _navigation.reached_choices.can_jump(-1)
	var next := allowed and _navigation.reached_choices.can_jump(1)
	_ui.actions.set_choice_jump_enabled(previous, next, shown, _can_hide_story_dialogue())


func _can_hide_story_dialogue() -> bool:
	return _playing and not _story_ui_hidden and _state.get("kind") == "line" and _dialogue.is_visible_in_tree() \
		and _overlay == null and not _confirm.visible and not _progress_modes.busy and not _restoring \
		and _quick_load_owner == 0 and _ui.pending_quick_load == null and _story_toolbar_available()


func _hide_story_dialogue() -> void:
	if not _can_hide_story_dialogue():
		return
	_story_ui_hidden = true
	_ui.feedback.hide()
	_reading_click = ""
	_stop_story_fast_reading()
	_ui.elapsed = 0.0
	_dialogue.hide()
	_sync_choice_jump_controls()


func _restore_story_dialogue() -> void:
	_story_ui_hidden = false
	_reading_click = ""
	_ui.elapsed = 0.0
	_dialogue.show()
	_focus_dialogue()
	_sync_choice_jump_controls()


func _open_navigation(flow: bool) -> void:
	if _quick_load_owner != 0 or _ui.pending_quick_load != null:
		return
	if _ota_opening_blocks_story_ui():
		return
	if _prelude_active() and (not _navigation.uses_chapter_directory() or _state.get("kind") != "line"):
		return
	if _replay_projection_active():return
	if not _available or not _playing or _overlay != null:
		return
	if _state.get("kind") == "action" and (flow or _session.np_r10_active_driver_ticket().is_empty()):
		return
	if not _ensure_full_presentation():
		return
	_remember_focus()
	_overlay = _navigation
	FX.cue("paper")
	_set_story_paused(true)
	if flow:
		_navigation.open_flow()
	else:
		_navigation.open_log(_prelude_active())


func _navigation_closed() -> void:
	if _covered_title_layer != 0:
		_title.visibility_layer = _covered_title_layer
		_covered_title_layer = 0
	if _overlay == _navigation:
		_finish_overlay()


func _open_overlay(overlay: Control) -> void:
	if _quick_load_owner != 0 or _ui.pending_quick_load != null:
		return
	if _overlay != null or _confirm.visible or _cinema_owns_input() or not _chapter_skip_menu.is_empty():
		return
	if not _playing and overlay in [_slots, _settings]:
		_startup_intent += 1
		if _title_data_initialized:
			_cancel_opening_preparation()
	_remember_focus()
	_overlay = overlay
	FX.cue("paper")
	_set_story_paused(true)
	overlay.show()
	_ui.open_panel(overlay)


func _remember_focus() -> void:
	_ui.reader.cancel_prompt_press()
	_ui.feedback.hide()
	_ui.feedback_timer.stop()
	_reading_click = ""
	_right_click_context = -1
	_force_skip_keys.clear()
	_chapter_modifier_keys.clear()
	_prior_focus = get_viewport().gui_get_focus_owner()
	_title.focus_behavior_recursive = FOCUS_BEHAVIOR_DISABLED
	_story.focus_behavior_recursive = FOCUS_BEHAVIOR_DISABLED


func _close_overlay() -> void:
	if _overlay == _navigation:
		_navigation.close()
	elif _overlay != null:
		_ui.close_panel(_overlay)
		_overlay.hide()
		_finish_overlay()


func _finish_overlay() -> void:
	FX.cue("back")
	_title.focus_behavior_recursive = FOCUS_BEHAVIOR_INHERITED
	_story.focus_behavior_recursive = FOCUS_BEHAVIOR_INHERITED
	if _overlay == _ui.capture or (_overlay == _slots and _ui.feedback._heading.visible):
		_ui.feedback.hide()
		_ui.feedback_timer.stop()
	if _overlay == _slots:
		_save_candidate = {}
		_pending_title_slot = ""
	_overlay = null
	_set_story_paused(false)
	var kind := String(_state.get("kind", ""))
	var prior_usable := is_instance_valid(_prior_focus) and _prior_focus.is_visible_in_tree()
	if kind == "choice":
		_refresh_story_choice_guide()
	if kind == "line":
		_focus_dialogue()
	elif prior_usable and (kind != "choice" or _choice_rows.is_ancestor_of(_prior_focus)):
		_prior_focus.grab_focus()
	else:
		_focus_base()
	_prior_focus = null


func _open_slots(mode: String) -> void:
	Storage.Domain.finish_autosave()
	if _ui.pending_quick_load != null or _storage_busy or _prelude_restore_pending or _ota_opening_blocks_story_ui():
		return
	if _prelude_active():
		if mode == "save" and _prelude_opening.chapter_picker_active() and _state.get("kind") == "line":
			var saved: bool = _prelude_opening.save_product_chapter()
			FX.cue("save" if saved else "issue")
			_ui.storage_feedback("章节存档已保存。" if saved else "当前章节存档写入失败。")
			_focus_dialogue()
		return
	if not _slot_access_allowed(mode):
		return
	_slot_mode = mode
	_save_candidate = _bookmark() if mode == "save" else {}
	_slot_note.text = ""
	_ui.system_hub.capture_slot()
	_open_overlay(_slots)


func _slot_access_allowed(mode: String) -> bool:
	if _gallery_recall.active():
		return false
	var early_continue := mode == "load" and not _title_data_initialized and not _playing and _title.is_visible_in_tree()
	if _storage_busy or (not _available and not early_continue) or _overlay != null or _confirm.visible or _cinema_owns_input() or not _chapter_skip_menu.is_empty():
		return false
	if _playing and not _session.np_r10_storage_allowed(mode):
		return false
	if mode == "save":
		return _playing and _state.get("kind") in ["line", "choice"] and not _replay_projection_active()
	return _state.get("kind") != "action" or not _session.np_r10_active_driver_ticket().is_empty()


func request_quick_storage(mode: String) -> Dictionary:
	if _storage_busy or _prelude_restore_pending:
		return {"status": "busy", "message": "正在存读档，请稍候。"}
	if mode not in ["save", "load"] or _ota_opening_blocks_story_ui() or not _slot_access_allowed(mode):
		return {"status": "denied", "message": "当前位置无法快速存读档。"}
	if _prelude_active() and _prelude_opening.chapter_bookmark_status() != "stable_source_page":
		return {"status": "denied", "message": "请在前奏诗章节的稳定正文页快速存读档。"}
	# NP's credits driver transfers only to a numbered original slot.
	if _np_credits_active():
		return {"status": "denied", "message": "当前演出请从手动槽读档。"}
	var load_key: String = _ui.system_hub.latest_quick() if mode == "load" else ""
	if mode == "load" and not Storage.has_revision(load_key):
		return _ui.system_hub.unavailable_quick()
	_storage_busy = true
	var result := _quick_save() if mode == "save" else _quick_load(load_key)
	if mode == "load":
		result["key"] = load_key
	if result.status != "accepted":
		_storage_busy = false
	return result


func _quick_save() -> Dictionary:
	var quick_key:String = _ui.system_hub.next_quick()
	if quick_key.is_empty(): return {"status":"denied","message":"快速档均受保护或无法写入。"}
	_ui.system_hub.capture_slot()
	if _prelude_active():
		var checkpoint: Dictionary = _prelude_opening.capture_quick_checkpoint(_ui.reader.pages, str(_state.get("prelude_operation","")))
		if checkpoint.is_empty():
			return {"status": "denied", "message": "当前原文页无法保存。"}
		var summary: Dictionary = {"product":PreludeOpening.PRODUCT,"chapter_row":_prelude_opening.current_chapter_row(),
			"time":Time.get_datetime_string_from_system(false,true)}
		_ui.system_hub.enrich(quick_key,summary)
		if not Storage.write(quick_key,checkpoint,summary,_navigation._history.progress_mode):
			return {"status": "failed", "message": "无法写入快速存档。"}
		return _finish_slot_write(quick_key)
	return _write_slot(quick_key, _bookmark())


func _quick_load(quick_key: String) -> Dictionary:
	var read := _read_slot(quick_key)
	var notice: String = _ui.system_hub.recovery_text(read,true)
	var payload: Dictionary = read.get("payload", {})
	if PreludeGate.is_checkpoint(payload):
		var identity: Variant = payload.get("identity")
		if not identity is Dictionary or not identity.get("chapter_row") is int:
			return {"status": "failed", "message": "无法恢复前奏诗快速存档。"}
		if _prelude_checkpoint_locked(payload):
			return {"status": "denied", "message": AgeRating.SAVE_NOTE}
		if _prelude_active() and _prelude_opening.current_chapter_row() == identity.chapter_row:
			_motion_bridge.retire("restore")
			if not _prelude_opening.restore_read_checkpoint(payload, false):
				_motion_bridge.recover_previous()
				return {"status": "failed", "message": "无法恢复前奏诗快速存档。"}
		else:
			_quick_request_id += 1
			_quick_load_owner = _quick_request_id
			_motion_bridge.quick_started()
			_quick_cancel_requested = false
			_handoff_quick_input()
			if _playing:
				_set_story_paused(true)
			_finish_quick_prelude_load.call_deferred(_quick_request_id, payload, _state, read.get("backup_recovered")==true, notice)
			return {"status": "accepted", "request_id": _quick_request_id, "message": "正在读取快速存档…"}
	elif not _restore_slot(quick_key, read):
		return {"status": "failed", "message": _slot_note.text}
	return {"status": "loaded", "message": notice if not notice.is_empty() else "已读取快速存档。"}


func _handoff_quick_input() -> void:
	# Pending loads consume key-up before the old story can see it. Retire
	# synthetic skip keys first, then carry physical presses through the
	# modal so neither echoes nor releases reach the restored scene.
	_ui.system_hub.cancel_held_input()
	for held: Dictionary in [_held_gestures, _np_device_gestures, _cinema_gestures, _age_gestures]:
		for gesture: String in held:
			_ui.quick_held[gesture] = true
		held.clear()
	_clear_reading_modifiers()
	_reference_audio_context.clear_input()
	_reference_effect_context.clear_input()
	_toolbar_input.clear_pointers()
	_ui.reader.cancel_prompt_press()
	_reading_click = ""
	_right_click_context = -1


func cancel_quick_storage(request_id: int) -> bool:
	if request_id == 0 or request_id != _quick_load_owner:
		return false
	_quick_cancel_requested = true
	return true


func _quick_load_has_modal() -> bool:
	var window := get_window()
	var exclusive := window.get_last_exclusive_window()
	return _overlay != null or _confirm.visible or (exclusive != null and exclusive != window)


func _finish_quick_prelude_load(id: int, checkpoint: Dictionary, initial: Dictionary, backup_recovered := false, notice := "") -> void:
	# Let the accepted status reach a draw and dispatch the next window inputs
	# before any synchronous source or media preparation occupies the main thread.
	await get_tree().process_frame
	await get_tree().process_frame
	var restored := false
	if id != _quick_load_owner:
		return
	if not _quick_cancel_requested and is_same(_state, initial) and not _quick_load_has_modal():
		restored = await _restore_prelude_checkpoint(checkpoint, false, false)
	if id != _quick_load_owner:
		return
	_finish_quick_input(restored,backup_recovered,notice)


func _finish_quick_input(restored: bool, backup_recovered := false, notice := "") -> void:
	var id := _quick_load_owner
	var message := "已读取快速存档。" if restored else "已取消快速读档。" if _quick_cancel_requested else "无法恢复前奏诗快速存档。"
	if restored and not notice.is_empty():
		message = notice
	elif restored and backup_recovered:
		message = "快速档最新记录已损坏，已从备份读取。"
	if not restored and _playing and not _quick_load_has_modal():
		_set_story_paused(false)
	_quick_load_owner = 0
	_quick_cancel_requested = false
	_storage_busy = false
	quick_storage_finished.emit(id, "load", "loaded" if restored else "failed", message)


func _select_slot(key: String, occupied: bool) -> void:
	if _slot_mode == "load":
		if not _title_data_initialized:
			if occupied:
				_pending_title_slot = key
				_slot_note.text = "正在载入正式剧情……"
			return
		_pending_title_slot = ""
		if _np_credits_active():
			if occupied and not _session.np_r10_active_driver_ticket().is_empty():
				_ask("读取此存档？当前剧情会结束。", _load_slot.bind(key))
		else:
			_load_slot(key)
	elif occupied:
		_ask("覆盖这个存档？", _save_slot.bind(key))
	else:
		_save_slot(key)


func _save_slot(key: String, expected: Dictionary = {}) -> void:
	if _storage_busy:
		return
	_storage_busy = true
	var result := _write_slot(key, _save_candidate, expected)
	FX.cue("save" if result.status=="saved" else "issue")
	_slot_note.text = result.message
	if result.status=="saved" and result.message=="存档已保存。":
		_ui._show_feedback(result.message,false,["保存完成","阅读位置已更新","check"])
	if result.get("slot_written", false) or result.get("stale_slot", false):
		_ui.refresh_storage()
	_storage_busy = false


func _can_post_checkpoint()->bool:
	# Auxiliary saves have distinct publication rules. If any are dirty,
	# preserve the original synchronous order, including error messages.
	if not _available or _gallery_recall.active() or _prelude_flow_dirty or _navigation.guide_state._dirty:return false
	if Engine.has_meta(&"wingless_movie_recording") or OS.has_environment("WINGLESS_CAPTURE_MANAGED") or DisplayServer.get_name()=="headless":return false
	var history=_navigation._history
	return history._prelude_log!=null and not history._prelude_log._dirty and history._prelude_traversals!=null and not history._prelude_traversals._dirty


func _checkpoint_receipt(receipt:Dictionary,notify:bool,revision:int,completion:Callable)->void:
	if receipt.slot:
		_last_profile_write=int(Time.get_unix_time_from_system())
		# A later mark is not part of the snapshot: never clear it on receipt.
		if revision==_profile_revision:
			_profile_dirty=true
			if receipt.profile:_profile_dirty=false
	if not notify or not completion.is_valid():return
	if not receipt.slot:
		completion.call({"status":"failed","message":"无法写入存档。请检查磁盘空间和写入权限。"})
	elif not receipt.profile:
		push_warning("无法保存正式版的已读进度")
		completion.call({"status":"failed","slot_written":true,"message":"存档已写入，但已读进度保存失败。请检查磁盘空间和写入权限后重试。"})
	else:
		completion.call({"status":"saved","slot_written":true,"message":"存档已保存。"})


func _write_slot(key:String,checkpoint:Dictionary,expected:Dictionary={},completion:Callable=Callable())->Dictionary:
	if not _valid_bookmark(checkpoint):
		return {"status": "denied", "message": "暂时无法保存当前位置。请推进到下一句或选择处再试。"}
	var runtime: Dictionary = checkpoint.runtime
	if _restored_slot_row.get("epoch") == runtime.epoch and _restored_slot_row.get("visit_id") == runtime.visit_id \
			and _restored_slot_row.get("reference") == runtime.reference:
		checkpoint = checkpoint.merged({"slot_line_origin":_restored_slot_row.duplicate(true)}, true)
	var payload := {"schema": SAVE_SCHEMA, "bookmark": checkpoint,
		"history": _navigation._history_for_write(), "progress": _session.profile()}
	var summary := {"time": Time.get_datetime_string_from_system(false, true), "product": _current_product,
		"line": _ui.reader.pages.full().left(180) if _state.get("kind") == "line" else str(_state.get("prompt", "请选择")).left(180)}
	summary["source_reference"] = runtime.reference
	summary["age_preview_safe"] = not AgeRating.Bath.preview_restricted(runtime.reference) \
		and not _age_rating.presentation_locked(checkpoint.presentation)
	if runtime.reference.get("source") in ["OTA","NP"]:
		summary["age_native_checked"] = true
	_ui.system_hub.enrich(key,summary)
	if completion.is_valid() and expected.is_empty() and _can_post_checkpoint():
		var done:=_checkpoint_receipt.bind(_profile_revision,completion)
		if Storage.post_auto(key,payload,summary,_navigation._history.progress_mode,PROFILE_SCHEMA,done):
			return {"status":"posting"}
	if not Storage.write(key, payload, summary, _navigation._history.progress_mode, expected):
		if not expected.is_empty() and not Storage.matches_slot(key, expected, _navigation._history.progress_mode):
			return {"status":"failed","stale_slot":true,"message":"档位已变动，请重新选择。"}
		return {"status": "failed", "message": "无法写入存档。请检查磁盘空间和写入权限。"}
	if not key.begins_with("quick-") and key != Storage.QUICK_KEY and key != ProgressModes.RESUME_KEY:
		_profile_dirty = true
	return _finish_slot_write(key)


func _finish_slot_write(key: String) -> Dictionary:
	var label := "快速存档" if key.begins_with("quick-") or key == Storage.QUICK_KEY else "存档"
	if not _flush_profile():
		return {"status": "failed", "slot_written": true, "message": label + "已写入，但已读进度保存失败。请检查磁盘空间和写入权限后重试。"}
	return {"status": "saved", "slot_written": true, "key": key, "message": label + "已保存。"}


func _load_slot(key: String) -> void:
	if _storage_busy:
		return
	_storage_busy = true
	var read := _read_slot(key)
	# During NP credits a successful request only queues the numbered slot.
	# The original parent driver owns both the final read and its receipt.
	var queued := _np_credits_active()
	if _restore_slot(key,read) and not queued:
		if _ui.system_hub.recovery_text(read).is_empty():
			_ui._show_feedback("读取完成",false,["读取完成",_ui.reader.chapter_caption(),"load"])
		else:
			_show_slot_recovery(read)
	_storage_busy = false


func _show_slot_recovery(read: Dictionary) -> void:
	var notice: String = _ui.system_hub.recovery_text(read)
	if not notice.is_empty():
		_ui.storage_feedback(notice)


func _read_slot(key: String) -> Dictionary:
	Storage.Domain.finish_autosave()
	var custody := {}
	if (not _playing and not _profile_dirty and not _loaded_profile_custody.is_empty()
			and var_to_bytes(_session.profile()) == _loaded_profile_progress):
		custody = _loaded_profile_custody
	return Storage.read_slot(key, custody, _navigation._history.progress_mode)


func _restore_slot(key: String, read: Dictionary) -> bool:
	if not _ensure_full_presentation():
		_slot_note.text = PRESENTATION_LOAD_ERROR
		return false
	var payload: Dictionary = read.get("payload", {})
	var reused: bool = read.get("reuses_loaded_history") == true
	if payload.get("schema") != SAVE_SCHEMA or not _valid_bookmark(payload.get("bookmark")):
		_slot_note.text = "这个存档已损坏，或与当前剧本版本不匹配。"
		return false
	if reused and (payload.bookmark.runtime.get("reference") == SlotCarry.TARGET \
			or (payload.bookmark.has(ChoiceWalk.CURSOR) and not _navigation.reached_choices.contains(payload.bookmark[ChoiceWalk.CURSOR]))):
		# This original restore adapter needs its saved predecessor rows.
		return _restore_slot(key, {"payload": Storage.read(key, _navigation._history.progress_mode)})
	if not reused and (not payload.get("history") is Dictionary or not payload.get("progress") is Dictionary):
		_slot_note.text = "无法读取这个存档的进度。"
		return false
	if _np_credits_active():
		var slot := key.trim_prefix("slot-").to_int()
		if (slot < 1 or slot > SLOT_COUNT or key != Storage.slot_key(slot)
				or not _request_np_driver_transfer("load", slot, {"slot_key": key})):
			_slot_note.text = "当前演出不能切换到这个存档。"
			return false
		return true
	if reused:
		var row_id: String = _slot_line_id(payload.bookmark)
		var row := _navigation._history.read_confirmed_line_bookmark(row_id) if not row_id.is_empty() else {}
		if not _restore_bookmark(payload.bookmark, false, Callable(), {}, row, false, true):
			_slot_note.text = _restore_note if not _restore_note.is_empty() else "无法恢复这个存档的剧情位置。"
			return false
		_close_overlay()
		_flush_profile()
		return true
	return _apply_loaded_slot(payload)


func _slot_line_id(bookmark: Dictionary) -> String:
	var runtime: Dictionary = bookmark.runtime
	if not _presentation.has_saved_line_pages(runtime, bookmark.presentation.stage) and not _presentation.SavedLineStage.residual_candidate(runtime, bookmark.presentation.stage):
		return ""
	var epoch: String = runtime.epoch
	if bookmark.has("slot_line_origin"):
		var origin: Variant = bookmark.slot_line_origin
		if not origin is Dictionary or origin.get("epoch") != epoch or origin.get("reference") != runtime.reference \
				or origin.get("visit_id") != runtime.visit_id or not origin.get("recorded_epoch") is String:
			return ""
		epoch = origin.recorded_epoch
	return JSON.stringify([epoch, runtime.visit_id, _node_id(runtime.reference), runtime.reference.step])


func _apply_loaded_slot(payload: Dictionary) -> bool:
	var bookmark: Dictionary = payload.bookmark
	var audio_donor := _np_legacy_visual.prepared_audio_donor_id(bookmark.runtime, bookmark.presentation)
	var wanted_line := audio_donor if not audio_donor.is_empty() else _slot_line_id(bookmark)
	var history := _navigation.prepare_history(payload.history, wanted_line)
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
	_restore_note = ""
	if history.is_empty() or not _restore_bookmark(bookmark, false,
			_commit_loaded_history.bind(history, np_slot), payload.progress, history.get("prepared_line_bookmark", {}), false, true):
		_slot_note.text = _restore_note if not _restore_note.is_empty() else "无法恢复这个存档的剧情位置。"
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


func _install_title_profile(prepared: Dictionary, startup_progress: Dictionary = {}) -> void:
	_motion_bridge.profile_status(not prepared.profile_invalid)
	if not prepared.prelude_log_ok:
		push_warning("无法载入前奏诗的台词日志")
	if prepared.profile_invalid:
		_ui.set_title_issue(PROFILE_READ_ERROR)
		if _overlay == _slots:
			_slot_note.text = PROFILE_READ_ERROR
		return
	if not prepared.has("progress"):
		return
	_loaded_profile_custody = prepared.custody
	var progress: Dictionary = prepared.progress
	if startup_progress.get("status") == "ready" and _can_use_startup_progress(startup_progress, prepared):
		progress = startup_progress.progress
		if startup_progress.get("needs_persist", false):
			_profile_dirty = true
	elif _navigation.uses_chapter_directory():
		progress = FlowProgress.restore_legacy(progress, {"custody": _loaded_profile_custody, "history": _navigation._history})
		if progress != prepared.progress:
			_profile_dirty = true
	_session.load_profile(progress)


func _flush_queued_profile(epoch: int) -> void:
	if epoch == _progress_epoch:
		_flush_profile()


func _return_to_queued_title(epoch: int) -> void:
	if epoch == _progress_epoch:
		_show_title()


func _flush_profile() -> bool:
	Storage.Domain.finish_autosave()
	if _gallery_recall.active():
		return true
	if not _available:
		return false
	_navigation.guide_state.save()
	var log_saved := _navigation._history.flush_prelude_log()
	if not log_saved:
		push_warning("无法保存前奏诗的台词日志")
	var flow_saved := _flush_prelude_flow()
	if not _profile_dirty:
		return log_saved and flow_saved
	_last_profile_write = int(Time.get_unix_time_from_system())
	var profile := {"schema": PROFILE_SCHEMA, "history": _navigation._history_for_write(),
		"progress": _session.profile()}
	if Storage.write(PROFILE_KEY, profile, {}, _navigation._history.progress_mode):
		_profile_dirty = false
		return log_saved and flow_saved
	push_warning("无法保存正式版的已读进度")
	return false


func _flush_prelude_flow() -> bool:
	var reads_saved := true
	if _prelude_flow_dirty:
		var status := PreludeFlowStorage.save_frames_outcome(_navigation.prelude_read_archive(), _navigation._history.progress_mode)
		reads_saved = status.reads
		_prelude_flow_dirty = not status.pictures
		if not status.pictures:
			push_warning("无法保存前奏诗的流程图预览")
	if reads_saved and not _navigation.flush_prelude_traversals():
		push_warning("无法保存前奏诗的原跨场路线")
		return false
	return reads_saved and not _prelude_flow_dirty


func _load_settings() -> void:
	_continue_voice = true
	_credits_mode = CREDITS_SUBTITLED
	_ot_playback = OpeningSettings.PLAYBACK_DEFAULTS.duplicate()
	_ota_effects_enabled = true
	_ota_stop_voice_on_choice = 1
	_np_settings.clear()
	var settings := ConfigFile.new()
	var loaded := settings.load(settings_path()) == OK
	_reference_audio_settings = OpeningSettings.reference_audio(settings, loaded)
	var explicit_modifier:Variant=null
	if loaded:
		var voice: Variant = settings.get_value("reading", "continue_voice", true)
		if voice is bool:
			_continue_voice = voice
		elif voice is int and voice in [0, 1]:
			_continue_voice = voice == 1
		if is_same(settings.get_value("reading", "credits_presentation", CREDITS_SUBTITLED), CREDITS_ORIGINAL):
			_credits_mode = CREDITS_ORIGINAL
		OpeningSettings.load_playback(settings, _ot_playback)
		var attached: Variant = settings.get_value("ota_playback", "show_attached_effects", true)
		if attached is bool:
			_ota_effects_enabled = attached
		var stop_voice: Variant = settings.get_value("ota_playback", "stop_voice_on_choice", 1)
		if stop_voice is int and stop_voice >= 0 and stop_voice <= 255:
			_ota_stop_voice_on_choice = stop_voice
		for key: String in NP_ORIGINAL_DEFAULTS:
			if not settings.has_section_key(NP_SETTINGS_SECTION, key):
				continue
			var np_setting: Variant = settings.get_value(NP_SETTINGS_SECTION, key)
			if np_setting is bool:
				_np_settings[key] = np_setting
	_apply_np_settings()
	_presentation.set_ota_effects_enabled(_ota_effects_enabled)
	if _session.has_method("set_ot_chapter_settings"):
		_session.call("set_ot_chapter_settings", _ot_playback.duplicate())
	if settings.has_section_key(RefAudioContext.SECTION,"app_EB8") or settings.has_section_key("ot_source_se","app_EB8"):
		explicit_modifier=_reference_audio_settings.app_EB8
	_load_reference_effects(settings,explicit_modifier)
	_configure_reference_audio()


func _apply_np_settings() -> void:
	_session.set_np_r10_settings(NP_ORIGINAL_DEFAULTS.merged(_np_settings, true))

func _set_np_setting(id: int, key: String) -> void:
	if id == 0:
		_np_settings.erase(key)
	else:
		_np_settings[key] = id == 1
	_apply_np_settings()
	var change := {}
	change[key] = _np_settings.get(key)
	_ui.system_hub.write_settings({NP_SETTINGS_SECTION:change})


func _save_voice_setting(enabled: bool) -> void:
	_continue_voice = enabled
	if not enabled and not _presentation.has_current_voice():
		_presentation.stop_voice()
	_save_reading_setting("continue_voice", enabled)


func _select_credits_mode(index: int) -> void:
	_credits_mode = CREDITS_SUBTITLED if index == 1 else CREDITS_ORIGINAL
	_apply_credits_preference()
	_save_reading_setting("credits_presentation", _credits_mode)


func _apply_credits_preference() -> void:
	var profile: Dictionary = _session.profile()
	profile["credits_presentation"] = _credits_mode
	_session.load_profile(profile)


func _save_reading_setting(key: String, value: Variant) -> void:
	var change := {}
	change[key] = value
	_ui.system_hub.write_settings({"reading":change})


func _ask(prompt: String, task: Callable) -> void:
	if (prompt.begins_with("返回") and not _ui.values.get("ask_title",true)) or (prompt=="退出游戏？" and not _ui.values.get("ask_quit",true)):
		task.call()
		return
	_confirmation_task = task
	_ui.reader.cancel_prompt_press()
	_ui.feedback.hide()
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
	if _quick_load_owner != 0 or _ui.pending_quick_load != null:
		return
	if _ota_opening_blocks_story_ui():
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
				var read := Storage.read_slot(data["slot_key"], {}, _navigation._history.progress_mode)
				var payload: Dictionary = read.get("payload", {})
				if (payload.get("schema") == SAVE_SCHEMA and _valid_bookmark(payload.get("bookmark"))
						and payload.get("history") is Dictionary and payload.get("progress") is Dictionary):
					restored = _apply_loaded_slot(payload)
					if restored:
						_show_slot_recovery(read)
		"title":
			if result == "title_usable":
				_show_title()
				return true
	if not restored:
		_close_overlay()
		_show_title()
		_ui.set_title_issue("未能恢复所选剧情位置。")
	else:
		_profile_dirty = true
	return true


func _show_title(publish_title := true, save_progress := true) -> void:
	if _extra_voice!=null:
		_extra_voice.clear()
		_extra_voice.pause(false)
	_motion_bridge.retire("title")
	_ui.reader.clear_reading_note()
	_story_hud_primed = false
	_h12_chapter.retire()
	if _age_screen != null:
		_age_screen.retire()
		_age_carry = {}
	if _gallery_recall.active():
		_finish_gallery_recall(false)
		return
	var back_to_flow := _flow_route_page
	_flow_route_page = ""
	_navigation.clear_current_reference()
	_navigation.clear_prelude_tickets()
	_np_legacy_visual.clear()
	if _prelude_active():
		_prelude_opening.close()
	_np_driver_transfer.clear()
	_np_fast_input.clear()
	_force_skip_keys.clear()
	_restore_source_dialogue_font()
	_session.abandon_ot_replay_projection()
	if save_progress:
		_flush_profile()
	_playing = false
	_story_ui_hidden = false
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
	if _opening_only:
		_cancel_opening_preparation()
	else:
		_presentation.clear_presentation()
	_reset_dialogue_window()
	_completion.stop()
	_story.hide()
	OTABodyFormat.set_text(_message, "")
	if not publish_title:
		return
	_ui.set_title_issue("")
	_title.show()
	_ui.title_menu()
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
		if _ui.artwork.visible:
			_ui.artwork.get_node("Menu/Button1").grab_focus()
		else:
			_focus_first(_products)
	elif _choice.visible:
		_focus_first(_choice_rows)
	elif _state.get("kind") in ["line", "choice"] and _dialogue.is_visible_in_tree():
		_focus_dialogue()
	elif _return.is_visible_in_tree():
		_return.grab_focus()


func _focus_dialogue() -> void:
	if _dialogue.is_visible_in_tree() and _dialogue.get_focus_mode_with_override()!=FOCUS_NONE:
		_dialogue.grab_focus()


func _focus_first(rows: Container) -> void:
	for child: Node in rows.get_children():
		if child is Button and not child.disabled and child.is_visible_in_tree() and child.get_focus_mode_with_override()!=FOCUS_NONE:
			child.grab_focus()
			return


func _make_button(text: String, height: float) -> Button:
	var button := Button.new()
	button.custom_minimum_size.y = height
	button.text = text
	button.alignment = HORIZONTAL_ALIGNMENT_LEFT
	button.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	H12.button(button,"normal",23)
	return button


func _clear_rows(rows: Container) -> void:
	for child: Node in rows.get_children():
		rows.remove_child(child)
		child.queue_free()


func _reveal_line() -> void:
	_message.visible_characters = -1
	if _ui.reader.pages.more():
		return
	if not _line_pending:
		return
	_line_pending = false
	if _replay_projection_active():return
	var item := _state.duplicate(false)
	# History verifies the unchanged manuscript text against the stored event.
	var raw := String(item.get("text", _ui.reader.pages.full()))
	var reference := _reference(_state)
	var source := String(reference.get("source", ""))
	var visible := ScriptTextFormat.visible_text(source, raw, _raw_speaker, _node_id(reference), str(reference.get("step", "")))
	item["text"] = raw if visible == _ui.reader.pages.full() else _ui.reader.pages.full()
	item["speaker"] = _raw_speaker
	var marked_np: bool = _state.has("np_r10_sha256") and _session.np_r10_note_page_read(_reference(_state))
	var bookmark := _bookmark()
	var count_before := _navigation.history_size()
	var recorded: bool = _navigation.note_line(str(_state.get("epoch", "")), item, bookmark)
	if recorded and _navigation.history_size() == count_before + 1:
		_presentation.remember_released_log_stage(bookmark, _recorded_log_bookmark.bind(count_before))
	if recorded or marked_np:
		_profile_dirty = true


func _recorded_log_bookmark(index: int) -> Dictionary:
	var history = _navigation._history
	return history.read_confirmed_line_bookmark(history.log_row_id(index))


func _sync_chapter_text() -> void:
	if _chapter_text.phase == "wait" and not _chapter_read_noted and not _ui.reader.pages.more():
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
	if not accepted.is_empty() and _ui.reader.advance_page():
		return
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
	delay = _ui.reader.delay()
	if _chapter_line.get("auto_active", false) == true and _chapter_text.waited > delay and not _ui.reader.wait_for_voice():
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
	if _chapter_text.phase=="wait" and not reveal_only and _ui.reader.advance_page():
		return
	_chapter_text.press(reveal_only)
	_sync_chapter_text()


func _chapter_voice_busy() -> bool:
	if _extra_voice!=null and _extra_voice.busy():return true
	if _presentation.has_method("chapter_voice_playing"):
		return _presentation.call("chapter_voice_playing") == true
	return _presentation.snapshot().get("sounds", {}).has("voice")


func _ota_opening_blocks_story_ui() -> bool:
	# The native opening owner spans transition actions and ordinary text pages.
	# Keep the story UI blocked while an action owns the opening, then resume it on readable text.
	return _playing and _session.flow_ota_cold_opening_active() and (
		_state.get("kind") != "line" or (not _story_ui_hidden and not _message.is_visible_in_tree()) or _cinema_owns_input())

func _story_toolbar_available() -> bool:
	if _completion.visible or _ota_opening_blocks_story_ui():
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
	_motion_bridge.pause_story(paused)
	if _extra_voice!=null:_extra_voice.pause(paused)
	if _prelude_active():
		_prelude_opening.set_paused(paused)
	if paused:
		_np_fast_input.clear()
		_clear_ota_input()
	_presentation.set_paused(paused)
	_np_legacy_visual.set_paused(paused)
	if _dialogue_fade != null and _dialogue_fade.is_valid():
		if paused:
			_dialogue_fade.pause()
		else:
			_dialogue_fade.play()


func _process(delta: float) -> void:
	if _h12_chapter.visible:
		return
	_sync_choice_jump_controls()
	if _playing and _completion._film==null and _presentation.movie_active() and _ui.values.get("skip_seen_movies",false) and not _cinema_skip_sent:
		var film = _presentation._movie
		if film!=null and film.active() and film._started and film._args.get("seen",false):
			_cinema_skip_sent = _presentation.skip_movie("player_skip")
	if _ui.sidebar._target_open and _overlay==null:
		return
	if _state.get("kind")=="line" and not _ui.reader.can_skip():
		_chapter_modifier_keys.clear()
	if _state.get("kind") == "age_intermission" and _age_screen.visible:
		var paused: bool = (not _playing or _overlay != null or _confirm.visible or _progress_modes.busy
			or _quick_load_owner != 0 or _ui.pending_quick_load != null)
		_age_screen.set_clock_paused(paused)
		if not paused:
			_ui.tick(delta)
			_tick_age_intermission()
		return
	if _progress_modes.busy:
		return
	if _quick_load_owner != 0 or _ui.pending_quick_load != null:
		return
	_ui.tick(delta)
	if _story_ui_hidden:
		return
	if _prelude_active():
		if _state.get("kind") == "line" and _overlay == null and not _confirm.visible and not _cinema_owns_input():
			if not _force_skip_keys.is_empty() and not _prelude_confirm_inflight:
				_force_skip_delay -= delta
				if _force_skip_delay <= 0.0:
					_force_skip_delay = _ui.reader.skip_interval()
					_force_skip_advanced = true
					_reveal_line()
					_advance("fast")
					return
			if _message.visible_characters >= 0:
				_revealed += delta * _ui.reader.rate()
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
		_revealed += delta * _ui.reader.rate()
		var amount := int(_revealed)
		if amount >= _message.get_total_character_count():
			_message.visible_characters = -1
			if _ui.reader.pages.more():
				_ui.elapsed += delta
				if _ui.mode!="快进" and (_ui.mode!="自动" or _ui.elapsed<_ui.reader.delay()):
					return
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
			_force_skip_delay = _ui.reader.skip_interval()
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
		if _line_pending and not _ui.reader.pages.more():
			_reveal_line()
		return
	_revealed += delta * _ui.reader.rate()
	var revealed := int(_revealed)
	if revealed >= _message.get_total_character_count():
		_reveal_line()
	else:
		_message.visible_characters = revealed


func _consume_age_input(event: InputEvent) -> bool:
	var gesture := CinemaGesture.physical_key(event)
	var down := event.is_pressed() and not event.is_canceled()
	var fresh: bool = down and not event.is_echo() and not _age_gestures.get(gesture,false) and not _held_gestures.has(gesture)
	if (_age_screen == null or not _age_screen.visible or _overlay != null
			or _quick_load_owner != 0 or _ui.pending_quick_load != null):
		if not _age_gestures.has(gesture):
			return false
		if event.is_echo():
			return true
		_age_gestures.erase(gesture)
		_held_gestures.erase(gesture)
		return not down
	if not down:
		_age_gestures.erase(gesture)
		_held_gestures.erase(gesture)
	var key := event as InputEventKey
	if key != null:
		_observe_reference_input(event)
		var code: int = key.physical_keycode if key.physical_keycode != 0 else key.keycode
		if code in [KEY_CTRL, KEY_SHIFT]:
			_note_age_modifier(key, code, down, fresh)
			return true
	if down and not gesture.is_empty():
		if fresh:
			_age_gestures[gesture] = true
		elif not _age_gestures.has(gesture):
			_age_gestures[gesture] = not event.is_echo()
	if event is InputEventMouseButton:
		if event.button_index == MOUSE_BUTTON_LEFT and (not down or fresh):
			_age_screen.observe_click(event)
		elif event.button_index == MOUSE_BUTTON_RIGHT and fresh:
			_cancel_age_advance()
	elif fresh and key != null and key.keycode == KEY_ESCAPE:
		_cancel_age_advance()
	elif fresh and key != null and key.keycode == KEY_A and not key.is_command_or_control_pressed() and not key.alt_pressed:
		var was_auto: bool = _ui.mode == "自动"
		_cancel_age_advance()
		if not was_auto:
			_ui.local_read_mode = "自动"
	elif fresh and (CinemaGesture.is_confirm(event) or (key != null and key.keycode == KEY_Z)):
		_confirm_age_intermission()
	return true


func _note_age_modifier(key: InputEventKey, code: int, down: bool, fresh: bool) -> void:
	var side := Vector2i(key.device, key.location)
	var modifier := "%d:%d" % [key.device, key.location]
	var source_modifier := KEY_CTRL if int(_ot_playback["h9_4_0"]) != 0 else KEY_SHIFT
	if not down:
		if code == KEY_CTRL:
			_force_skip_keys.erase(side)
			_np_fast_input.erase(side)
		if code == source_modifier:
			_chapter_modifier_keys.erase(modifier)
	elif fresh and _age_skip_allowed:
		if _state.has("np_r10_sha256"):
			if code == KEY_CTRL and _state.get("np_fast_allowed") == true:
				_np_fast_input[side] = true
		elif _age_chapter_input:
			if code == source_modifier:
				_chapter_modifier_keys[modifier] = true
		elif code == KEY_CTRL:
			_force_skip_keys[side] = true


func _physical_gesture(event: InputEvent) -> String:
	return CinemaGesture.physical_key(event)


func _input(event: InputEvent) -> void:
	var released_prompt := _ui.reader.take_prompt_release(event)
	if get_window().has_meta(&"wingless_maker"):
		if get_window().get_meta(&"wingless_maker").take(event):return
	# A new modal can own key-up. Retire only the matching held input.
	if event is InputEventKey and (not event.pressed or event.is_canceled()) and (event.keycode == KEY_CTRL or event.physical_keycode == KEY_CTRL):
		var released_side := Vector2i(event.device, event.location)
		_force_skip_keys.erase(released_side)
		_np_fast_input.erase(released_side)
	# These edges belong to the fast-reading session, including clicks
	# over toolbar controls, dialogue, notes and the pillarbox margins.
	if _consume_fast_stop_click(event):
		get_viewport().set_input_as_handled()
		return
	if _h12_chapter.consume(event):
		get_viewport().set_input_as_handled()
		return
	if _confirm.visible:
		return
	if _ui.is_gallery(_overlay) and _ui.gallery.handle_input(event):
		get_viewport().set_input_as_handled()
		return
	if _ui.reader.route_note_button(event):
		# Leave the event for the GUI Button, before any source click or page
		# handler can accept it as a story advance.
		return
	if _ui.system_hub.consume(event) or _ui.reader.toggle_page(event, released_prompt):
		get_viewport().set_input_as_handled()
		return
	if _consume_age_input(event):
		get_viewport().set_input_as_handled()
		return
	var key_released := event is InputEventKey and (not event.is_pressed() or event.is_canceled())
	# A modal screen can consume new input while a release still clears a source modifier.
	if key_released:
		_observe_reference_input(event)
	if _completion.visible and _overlay==null and not _confirm.visible:
		var ending_gesture := CinemaGesture.physical_key(event)
		if not ending_gesture.is_empty():
			if event.is_pressed() and not event.is_canceled():
				_held_gestures[ending_gesture] = true
				_cinema_gestures[ending_gesture] = {}
			else:
				_held_gestures.erase(ending_gesture)
				_cinema_gestures.erase(ending_gesture)
		if _completion.handle_input(event):
			get_viewport().set_input_as_handled()
		return
	if _progress_modes.busy:
		get_viewport().set_input_as_handled()
		return
	if not _opening_handoff.is_empty():
		if not key_released:
			_observe_reference_input(event)
		_consume_cinema_input(event)
		get_viewport().set_input_as_handled()
		return
	if (_pending_title_action >= 0 or not _pending_title_product.is_empty()) and event.is_action_pressed("ui_cancel") and not event.is_echo():
		_cancel_pending_title_product()
		_pending_title_action = -1
		get_viewport().set_input_as_handled()
		return
	if _quick_load_owner != 0:
		if event.is_action_pressed("ui_cancel"):
			cancel_quick_storage(_quick_load_owner)
		get_viewport().set_input_as_handled()
		return
	if _prelude_active() and not _cinema_owns_input():
		_prelude_opening.observe_finish_input(event)
	if not key_released:
		_observe_reference_input(event)
	if _overlay == null and not _confirm.visible and _ui.sidebar_owns_focus() and event.is_action_pressed("ui_cancel"):
		_ui.close_sidebar()
		get_viewport().set_input_as_handled()
		return
	if _ui.artwork != null and not _confirm.visible and _overlay == null and _title.visible and $Title/Card.visible and event.is_action_pressed("ui_cancel"):
		_ui.title_menu()
		get_viewport().set_input_as_handled()
		return
	if _overlay != null and not _confirm.visible:
		_consume_cinema_input(event)
		if event is InputEventKey and not event.pressed:
			_force_skip_keys.erase(Vector2i(event.device, event.location))
			_chapter_modifier_keys.erase("%d:%d" % [event.device, event.location])
		if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_RIGHT:
			_handle_right_click(event)
			get_viewport().set_input_as_handled()
		elif event.is_action_pressed("ui_cancel") and not event.is_echo():
			_return_from_overlay()
			get_viewport().set_input_as_handled()
		return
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
		if not event.pressed or event.is_canceled():
			get_viewport().set_input_as_handled()
			return
		var side := Vector2i(event.device, event.location)
		if (not event.echo and _fast_stop_buttons.is_empty() and _playing and not _story_ui_hidden and _overlay == null and not _confirm.visible
				and _state.has("np_r10_sha256") and _state.get("kind") == "line"):
			_np_fast_input[side] = true
		elif not event.echo and _fast_stop_buttons.is_empty() and _playing and not _story_ui_hidden and _overlay == null and not _confirm.visible and not _state.has("np_r10_sha256") \
				and (_state.get("kind") == "line" or _ota_audio_wait_owner == "timer0") and _chapter_skip_menu.is_empty() and not _cinema_owns_input():
			if _force_skip_keys.is_empty():
				_force_skip_advanced = false
			_force_skip_keys[side] = true
			_force_skip_delay = 0.0
		get_viewport().set_input_as_handled()
		return
	var gesture := CinemaGesture.physical_key(event)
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
	if _story_ui_hidden:
		if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_RIGHT:
			_handle_right_click(event)
			get_viewport().set_input_as_handled()
		return
	var focus := get_viewport().gui_get_focus_owner()
	if focus != null and _overlay == null and event.is_action("ui_accept") \
			and (_ui.actions.is_ancestor_of(focus) or _ui.actions.owns_choice_jump_focus(focus) or _ui.sidebar.is_ancestor_of(focus)):
		return
	if _consume_chapter_key(event, fresh):
		get_viewport().set_input_as_handled()
		return
	if _toolbar_input.automatic:
		_presentation._input(event)
		get_viewport().set_input_as_handled()
		return
	if _playing and _overlay == null and _state.get("kind") == "line" and _chapter_line.is_empty():
		if event is InputEventKey and event.keycode == KEY_A and _ui.actions.visible and _toolbar.visible and not event.is_command_or_control_pressed() and not event.alt_pressed:
			if fresh and not event.is_canceled():
				_ui.toggle_reading_mode("自动")
			get_viewport().set_input_as_handled()
			return
		if _toolbar_input.is_reading_key(event, focus):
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


func _observe_reference_input(event: InputEvent) -> void:
	_reference_effect_context.observe(event)
	_reference_audio_context.observe(event)


func _clear_ota_input() -> void:
	_ota_choice_cancel_press.clear()
	_ota_audio_wait_confirmed = false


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
			if fresh and not key.is_canceled():
				_ui.toggle_reading_mode("自动")
			return true
		KEY_SPACE:
			return true
	return false


func _consume_chapter_click(event: InputEvent, fresh: bool) -> bool:
	var click := event as InputEventMouseButton
	if _chapter_line.is_empty() or _overlay != null or click == null or click.button_index != MOUSE_BUTTON_LEFT:
		return false
	var hovered := get_viewport().gui_get_hovered_control()
	if hovered != null and (_ui.sidebar.is_ancestor_of(hovered) or _ui.actions.is_ancestor_of(hovered) \
			or _ui.feedback.is_ancestor_of(hovered) or _ui.actions.owns_choice_jump_focus(hovered)):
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
	elif _story_ui_hidden:
		_restore_story_dialogue()
	else:
		_hide_story_dialogue()


func _stop_story_fast_reading() -> bool:
	var stopped: bool = _ui.stop_fast_reading()
	stopped = stopped or not _force_skip_keys.is_empty() or not _np_fast_input.is_empty()
	stopped = stopped or (not _chapter_modifier_keys.is_empty() and (not _chapter_line.is_empty() or _age_chapter_input))
	if stopped:
		_force_skip_keys.clear()
		_np_fast_input.clear()
		_chapter_modifier_keys.clear()
		_force_skip_advanced = false
	return stopped


func _consume_fast_stop_click(event: InputEvent) -> bool:
	var click := event as InputEventMouseButton
	if click==null or click.button_index not in [MOUSE_BUTTON_LEFT,MOUSE_BUTTON_RIGHT]:return false
	var edge:=Vector2i(click.device,click.button_index)
	if not click.pressed or click.is_canceled():
		return _fast_stop_buttons.erase(edge)
	if _fast_stop_buttons.has(edge):return true
	if not _playing or _overlay!=null or _confirm.visible or _completion.visible or _cinema_owns_input() or _quick_load_owner!=0 or _progress_modes.busy:return false
	if not _stop_story_fast_reading():return false
	_fast_stop_buttons[edge]=true
	_reading_click=""
	_right_click_context=-1
	_force_skip_delay=0.
	return true


func _return_from_overlay() -> void:
	if _overlay == _navigation:
		if _navigation.has_confirmation():
			_navigation.cancel_confirmation()
		elif _navigation._mode=="flow" and _navigation._flow_screen.has_method("cancel_modal") and _navigation._flow_screen.cancel_modal():
			return
		else:
			_close_overlay()
	else:
		_ui.cancel_panel()


func _consume_reading_wheel(event: InputEvent) -> bool:
	if not _playing or _overlay != null or _state.get("kind") != "line":
		return false
	var click := event as InputEventMouseButton
	if click == null or click.button_index not in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]:
		return false
	if (click.button_index == MOUSE_BUTTON_WHEEL_UP and not _ui.values.wheel_up_log) or (click.button_index == MOUSE_BUTTON_WHEEL_DOWN and not _ui.values.wheel_down_advance):
		return false
	if click.pressed:
		if click.button_index == MOUSE_BUTTON_WHEEL_UP:
			_open_navigation(false)
		else:
			_advance()
	return true


func _unhandled_input(event: InputEvent) -> void:
	if _h12_chapter.visible:return
	if _progress_modes.busy:
		return
	if not _playing or _overlay != null or _confirm.visible:
		return
	if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
		if not _chapter_line.is_empty() and not _story_ui_hidden:
			return
		var gesture := CinemaGesture.physical_key(event)
		if event.pressed:
			_reading_click = gesture if _state.get("kind") == "line" else ""
		else:
			var started_here := _reading_click == gesture
			_reading_click = ""
			if started_here and not event.is_canceled():
				if _story_ui_hidden:
					_restore_story_dialogue()
				else:
					_advance()
		get_viewport().set_input_as_handled()
	elif event is InputEventKey and event.pressed and not event.echo:
		match event.keycode:
			KEY_L:
				_open_navigation(false)
			KEY_F:
				_open_navigation(true)
			KEY_R:
				if not _replay.disabled:
					_ui.reader.replay_voice()
			KEY_F10:
				if not event.is_command_or_control_pressed() and not event.alt_pressed:
					_ui.open_sidebar()
					get_viewport().set_input_as_handled()


func _cinema_owns_input() -> bool:
	return _cinema_token != null or _presentation.movie_active()


func _take_cinema_input(token: Variant) -> void:
	_motion_bridge.retire("cinema")
	_ui.reader.clear_reading_note()
	_story_hud_primed = false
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
	var gesture := CinemaGesture.physical_key(event)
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
					if source_intent.is_empty() and CinemaGesture.is_confirm(event):source_intent="confirm"
					if not source_intent.is_empty() and _presentation.layered_credit_source_input_ready(source_intent):
						_cinema_gestures[gesture] = {}
						_presentation.skip_movie(source_intent)
						return true
				var intent := "player_skip" if right else ""
				if not right and CinemaGesture.is_confirm(event) and _presentation.cinematic_confirmation_ready():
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
	var gesture := CinemaGesture.physical_key(event)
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


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST and is_instance_valid(_navigation) and _navigation._map_worker != null:
		_navigation.cancel_confirmation()
	if what == NOTIFICATION_WM_CLOSE_REQUEST and _quick_load_owner != 0:
		_quick_cancel_requested = true
		_finish_quick_input(false)
	if what == NOTIFICATION_WM_WINDOW_FOCUS_IN:
		_reference_audio_context.focus_gained()
		_reference_effect_context.focus_gained()
	var pausing := what == NOTIFICATION_APPLICATION_PAUSED or (what == NOTIFICATION_PAUSED and is_inside_tree() and get_tree().paused)
	if pausing or what == NOTIFICATION_WM_WINDOW_FOCUS_OUT:
		_clear_ota_input()
		if is_instance_valid(_presentation):
			_presentation.clear_ota_input()
		if is_instance_valid(_ui):
			_ui.reader.cancel_prompt_press()
		for gesture: String in _age_gestures:
			# A press after refocus is fresh even if its earlier release was lost.
			_age_gestures[gesture] = false
		if _age_screen != null and _age_screen.visible:
			_age_screen.focus_lost()
		_toolbar_input.clear_pointers()
		# A scene pause can swallow every release without changing window
		# focus. Do not require a focus-in notification to enable input again.
		if pausing:
			_reference_audio_context.clear_input()
			_reference_effect_context.clear_input()
		else:
			_reference_audio_context.focus_lost()
			_reference_effect_context.focus_lost()
		_np_fast_input.clear()
		_held_gestures.clear()
		_reading_click = ""
		_right_click_context = -1
		_fast_stop_buttons.clear()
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
	if not OpeningSettings.configure_reference_effects(_reference_effect_context,settings,explicit_shared_modifier):
		return false
	var cfg:=_reference_effect_context.configuration()
	_reference_audio_settings["app_EB8"]=cfg.app_EB8
	return true

func _update_reference_effect_setting(field:String,value:int)->void:
	if field not in ["H9_0_6","H9_0_0","app_EB8"] or value not in [0,1]:return
	var cfg:=_reference_effect_context.configuration()
	if cfg.is_empty():return
	cfg[field]=value
	if not _reference_effect_context.configure(cfg):return
	_reference_audio_settings["app_EB8"]=cfg.app_EB8
	_configure_reference_audio()
	_ui.system_hub.write_settings({
		RefEffectContext.SECTION:cfg,
		RefAudioContext.SECTION:{"app_EB8":cfg.app_EB8},
		"ot_source_se":{"app_EB8":cfg.app_EB8},
	})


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
	if PreludeMoviePlay._accepted_decoder_status(receipt,request)=="natural":
		_completion.observe_receipt(request,receipt)
	return receipt


func _begin_prelude_opening(entry: Dictionary = {}) -> void:
	var paths := PreludeOpening.roots(DataPaths.root())
	if paths.is_empty():
		_show_status("前奏诗", "前奏诗开场资料缺失。")
		return
	if not is_instance_valid(_prelude_opening):
		var opening:=PreludeOpening.create()
		if opening==null:
			_show_status("前奏诗", "前奏诗开场资料缺失。")
			return
		add_child(opening)
		_attach_prelude_opening(opening)
	_prelude_opening.begin(paths.source, DataPaths.root(), paths.opening, _stage_canvas, _message,
		_session.profile(), _prelude_begin_options(entry))


func _attach_prelude_opening(opening: Node) -> void:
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
	allowed["checkpoint_locked"] = _prelude_checkpoint_locked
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
	var completed: Dictionary = _prelude_opening.persistable_source_progress()
	var merged := PreludeCompletion.merge_bank(stored, completed)
	if stored == merged:
		return
	progress[PreludeCompletion.BANK] = merged
	_session.load_profile(progress)
	_profile_dirty = true
	_flush_profile()

var _applying_route := false


# Preparing the route is a read-only transaction on original branch data.
# The projection persists row identifiers only. No simulation ticket is trusted
# for play until the user selects this exact start and confirms in Navigation.
func _map_denial(hero: String) -> String:
	if _applying_route or _storage_busy or _restoring or _progress_modes.busy or _quick_load_owner != 0 or _ui.pending_quick_load != null \
			or _overlay != _navigation or _replay_projection_active() or _gallery_recall.active() or not _available or not _title_data_initialized \
			or not _navigation.can_apply_guide(hero) or not _navigation._flow_screen.is_open():
		return _navigation.guide_unavailable()
	if age_chapter_locked(_navigation._route_atlas._entry_nodes[hero]):
		return AgeRating.NOTE
	return ""


func apply_guide_route(hero: String) -> Dictionary:
	var reason := _map_denial(hero)
	if not reason.is_empty():
		return {"ok": false, "message": reason}
	if not _navigation._flow_can_locate():
		return {"ok": false, "message": "请先关闭当前窗口。"}
	var plan := preload("res://formal/flow_guide_path.gd").project_choices(_navigation._route_atlas,
		_navigation._guide, hero, _flow_guide_flags(), _navigation.actual_route_rows())
	return _navigation.map_plan(plan) if plan.ok else plan


func _mapped_start_denial(hero: String, node: String) -> String:
	if not _navigation.mapped_entry(node) or _navigation._flow_screen.active_page_id() != hero or _navigation._pending_map != node:
		return "当前章节与攻略起点不符。"
	if _playing and (_current_product != "main" or _state.get("kind") not in ["line", "choice"] or _ui.reader.pending_choice()):
		return "请先读完当前页，或回到标题后再进入。"
	if not _navigation._restoring or not _navigation.has_confirmation() or _navigation._map_worker != null:
		return "请从流程图确认个人线起点。"
	return _map_denial(hero)


func start_mapped_route(hero: String, node: String) -> Dictionary:
	var reason := _mapped_start_denial(hero, node)
	if not reason.is_empty():
		return {"ok": false, "message": reason}
	var previous: Dictionary = _navigation.guide_state.mapped.duplicate()
	var epoch := _progress_epoch
	var session := _session
	var playing := _playing
	var position := _state
	var job := session.guide_route_request(_navigation._route_atlas, _navigation._guide, hero, previous)
	if not job.ok:
		return job
	var finish := func(plan: Dictionary) -> Dictionary:
		if not plan.get("ok", false):
			return plan
		if epoch != _progress_epoch or session != _session or playing != _playing or not is_same(position, _state) \
				or previous != _navigation.guide_state.mapped or session.profile() != job.profile:
			return {"ok": false, "message": "当前进度已更改，请重新确认攻略起点。"}
		return _enter_mapped_route(hero, node, previous, plan)
	return _navigation.check_mapped_route(job.run, finish)


func _enter_mapped_route(hero: String, node: String, previous: Dictionary, plan: Dictionary) -> Dictionary:
	# An outstanding calculation owns no rights. Re-read every permission
	# before touching the presentation, storage or the live session.
	var reason := _mapped_start_denial(hero, node)
	if not reason.is_empty():
		return {"ok": false, "message": reason}
	if plan.get("id") != node or plan.get("hero") != hero or not _navigation.validate_route_choices(plan.proofs) \
			or not _valid_bookmark(plan.row.bookmark) or plan.choices != previous:
		return {"ok": false, "message": "选项与正式章首不一致，请重新设置攻略。"}
	if not _ensure_full_presentation():
		return {"ok":false,"message":PRESENTATION_LOAD_ERROR}
	if _playing and not _flush_profile():
		return {"ok":false,"message":"当前进度无法保存，请稍后重试。"}
	_applying_route=true
	_motion_bridge.enter_fast()
	var result:=_restore_cleared_chapter(plan.row,true)
	_applying_route=false
	if not result.ok:return result
	# Gameplay receives the source-checked flags. Only genuine play events can
	# populate seen/visited marks; projected choices stay on the flowchart.
	_profile_dirty=true
	_flush_queued_profile.call_deferred(_progress_epoch)
	return {"ok":true,"node_id":node,"message":""}


func _bind_gallery(panel:Control)->void:
	panel.bind_profile(func() -> Dictionary: return _session.profile(), Storage.active_mode, _gallery_visited)
	panel.bind_age_mode(all_ages_enabled)
	panel.bind_player(self)
	panel.replay_requested.connect(_start_gallery_recall)
