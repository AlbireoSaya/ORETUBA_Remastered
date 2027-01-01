extends Control
const FastArchive := preload("res://fast/archive.gd")
const FastArt := preload("res://fast/art.gd")
const Rating := preload("res://formal/age_rating.gd")
var _mirror_card: TextureRect

const SavedAyaCG := preload("res://formal/ot_saved_aya_cg.gd")
const PreludeMoviePlay := preload("res://formal/prelude_main_movieplay.gd")
const NpLegacyA06 := preload("res://formal/np_legacy_a06_visual.gd")
const OtExistingPortrait := preload("res://formal/ot_existing_portrait.gd")
const OtLegacyBackground := preload("res://formal/ot_legacy_background.gd")
const Pictures := preload("res://formal/ot_picture_calls.gd")
const SavedAsu02h := preload("res://formal/ot_saved_asu02h_restore.gd")
const Zz04 := preload("res://formal/ot_zz04_picture.gd")
const Kob02 := preload("res://formal/ot_kob02_picture.gd")
const SavedEf05b := preload("res://formal/ot_saved_ef05b_restore.gd")
const SavedBlack := preload("res://formal/ot_saved_black_restore.gd")
const SavedAyaStreet := preload("res://formal/ot_saved_aya_street.gd")
const SavedKobatoCarry := preload("res://formal/ot_saved_kobato_carry.gd")

const NPPairTrial := preload("res://formal/np_r01_pair_trial.gd")
var _np_media:=preload("res://formal/np_r10_media_access.gd").new()
var _np_bound:=false
var _np_mute:=false
var _np_stage:Control
var _np_r10:Control:
	get:
		if _np_stage==null and _movie!=null and is_node_ready():_install_np_stage()
		return _np_stage
const LegacyG850Restore=preload("res://formal/ot_legacy_g850_restore.gd")
var _legacy_g850_owner:Dictionary={}

const OTAServicePresentation := preload("res://formal/ota_service_presentation.gd")
const OTANativeStaff := preload("res://formal/ota_native_staff_roll.gd")
const OTAFullAudio := preload("res://formal/ota_full_audio.gd")
const OTACompiled := preload("res://formal/ota_compiled_program.gd")
const OTASharedVoice := preload("res://formal/ota_shared_voice_exit.gd")

signal completed(token: Variant, receipt: Dictionary)
signal media_issue(issue: Dictionary)
signal movie_visibility_changed(active: bool)
signal dialogue_window_fade_requested(duration_ms: int)

const EffectContext = preload("res://formal/ot_effect_reference_context.gd")
const Source04B = preload("res://formal/ot_04b_reconciliation.gd")
const Catalog = preload("res://formal/presentation_catalog.gd")
const AudioPayload := preload("res://formal/audio_payload_store.gd")
const Stage = preload("res://formal/presentation_stage.gd")
const Movie = preload("res://formal/ot_opening_movie.gd")
const OpeningObserver = preload("res://formal/ot_opening_reference_observer.gd")
const CreditsLayers = preload("res://formal/credits_layers.gd")
const StaffRoll = preload("res://formal/presentation_staff_roll.gd")
const OpeningPageCustody=preload("res://formal/ot_opening_page_custody.gd")
const AudioOT = preload("res://formal/presentation_audio_ot.gd")
const AudioOTV=preload("res://formal/presentation_audio_otv.gd")
const SeOTV=preload("res://formal/presentation_se_otv.gd")
var _otv_candidate_view
var _upcoming:=preload("res://fast/upcoming.gd").new()
var _next_song:=preload("res://fast/cue.gd").new()

func _schedule_otv_song(plan,scene:String,done:Dictionary)->void:
	if not _muted and is_inside_tree():_next_song.schedule(_catalog,plan,scene,done)

func _take_otv_song(path:String,row:Array)->AudioStreamWAV:
	return _next_song.take(path,row)

const OTV_ROUTE_SCRIPT := "res://formal/otv_route_owner.gd"
const OTVSavedStage = preload("res://formal/otv_route_saved_stage.gd")
var otv_source_restore_ok := true
var _otv_production_binding: Dictionary = {}

func open_otv_source_route(dialogue: Control, data: String) -> Dictionary:
	if _otv_production_binding.is_empty():
		_otv_production_binding = load(OTV_ROUTE_SCRIPT).open(self, dialogue, data)
	if not _otv_production_binding.is_empty():
		_otv_candidate_view = _otv_production_binding.view
	return _otv_production_binding

const OTA11Audio = preload("res://formal/side_ota_11_1a_audio.gd")
const OTAChapterAudio = preload("res://formal/side_ota_chapter_audio.gd")
const OTNativeEye := preload("res://formal/ot_native_eyecatch_scope.gd")
const ChapterEyeCatch = preload("res://formal/ot_eyecatch_s01_02a.gd")
const OTA_STAGE_SCRIPT := "res://formal/ota_original_stage.gd"
const OTABackgroundRestore := preload("res://formal/ota_background_restore.gd")
const OTASavedStage := preload("res://formal/ota_saved_stage.gd")
const AudioSE = preload("res://formal/presentation_audio_se_ot.gd")
const ReferenceG850 = preload("res://formal/ot_g850_reference.gd")
const OtStageCapabilities = preload("res://formal/ot_stage_capabilities.gd")
const OtStageEntry = preload("res://formal/ot_stage_entry.gd")
const OtStageCarry = preload("res://formal/ot_stage_carry.gd")
const OtStageSpan = preload("res://formal/ot_stage_span.gd")
const Otr06AHazePreview=preload("res://formal/otr_06a_haze_preview.gd")
var _otr_06a_haze_preview=Otr06AHazePreview.new()
const OtrTargetBackgroundPreview=preload("res://formal/otr_target_background_preview.gd")
var _otr_target_background_preview=OtrTargetBackgroundPreview.new()
const OtrActorTargetPreview=preload("res://formal/otr_actor_target_preview.gd")
var _otr_actor_target_preview=OtrActorTargetPreview.new()
const OtrAudioBridge=preload("res://formal/otr_audio_bridge.gd")
const OtrAudioAdmission=preload("res://formal/otr_audio_admission.gd")
const OtrRouteAudio=preload("res://formal/otr_route_audio_residual.gd")
const OtrBookmarkAudio=preload("res://formal/otr_audio_bookmark_resume.gd")
const OtrAyaChapterBankAudio=preload("res://formal/otr_aya_chapter_bank_audio.gd")
var _otr_audio_bridge=OtrAudioBridge.new()
const OtrStageSpan=preload("res://formal/otr_stage_span.gd")
const OtStageCgSpan = preload("res://formal/ot_stage_cg_span.gd")
const WholePlan=preload("res://formal/ot_whole_owner_plan.gd")
const SavedLineStage := preload("res://formal/ot_saved_line_stage.gd")
const OtApproxProgram = preload("res://formal/ot_approx_program.gd")
const OtTextbox = preload("res://formal/ot_textbox_adapter.gd")
const R_OPENING_SITES := {
	"otr-23a-open": {"scene": "s03_23a.tob", "entry": 158, "bgm": 1473, "background": 1568},
	"otr-04c-open": {"scene": "s03c_04c.tob", "entry": 730, "bgm": 1963, "background": 1988},
}

var _catalog:
	set(value):
		_catalog = value
		if value is Catalog:
			value.age_pictures.bind(_stage)
var _voice_payload_owner := {}
var _ot_stage_capabilities = OtStageCapabilities.new()
var _ot_branch_gate := preload("res://formal/ot_branch_entry_gate.gd").new()
var _ot_stage_entry = OtStageEntry.new()
var _ot_stage_carry = OtStageCarry.new()
var _ot_stage_span = OtStageSpan.new()
var _otr_stage_span=OtrStageSpan.new()
var _otr_front:RefCounted
var _otr_live_visual:
	get:
		if _otr_front==null:
			var driver:=preload("res://fast/shelf.gd").obtain("res://formal/otr_visual_live_presentation.gd")
			if driver!=null:_otr_front=driver.new()
		return _otr_front
var _otr_aya06: RefCounted

const R24Paths := preload("res://formal/data_paths.gd")
var _r24_present := preload("res://formal/r24_present.gd").new()

func _process(delta: float) -> void:
	_next_song.poll()
	_upcoming.poll()
	FastArt.poll()
	if _otr_front!=null:_otr_front.tick(delta,self)
	_r24_present.tick(delta,self)
	if _otr_aya06 != null:
		_otr_aya06.tick(delta, self)
var _ot_stage_cg_span = OtStageCgSpan.new()
var _ot_replay_span
var _ot_loaded_span
var _ot_approx_program = OtApproxProgram.new()
const InheritedTail=preload("res://formal/ot_inherited_tail.gd")
var _inherited_tail=InheritedTail.new()
var _opening_program=OtApproxProgram.new()
var _opening_plan_sha:String=""
var _opening_program_sha:String=""
var _opening_handoff:Dictionary={}
var _opening_started:=false
var _chapter01_owner_tail:Dictionary={}
const OPENING_PLAN="presentation-ot-opening-owner-upgrades-v1.json"
const OPENING_PROGRAM="presentation-ot-opening-owner-program-v1.json"
const CHAPTER01_TAIL=["chapter01.visual:s01_01a.sob:5828","chapter01.visual:s01_01a.sob:5868","chapter01.visual:s01_01a.sob:5940","chapter01.visual:s01_01a.sob:5972"]
var _inherited_program=OtApproxProgram.new()
var _inherited_handoff:Dictionary={}
var _inherited_started:=false
var _inherited_plan_sha:String=""
var _inherited_program_sha:String=""
var _whole_upgrade_program=OtApproxProgram.new()
var _whole_upgrade_plan_sha:String=""
var _whole_upgrade_program_sha:String=""
var _whole_upgrade_admitted:Dictionary={}
var _last_owned_log_stage: Dictionary = {}
var _released_log_rows: Dictionary = {}
var _source_ui = OtTextbox.new()
var _stage
var _movie
var _opening_native_observer: Callable
var _opening_explicit_reference_settings: Dictionary

func configure_original_opening_observer(observer:Callable)->void:
	_opening_native_observer=observer

# Explicit product reference-normal profile only; not silently inferred.
func configure_original_opening_reference_settings(settings:Dictionary)->void:
	_opening_explicit_reference_settings=settings.duplicate(true)
var _credits
var _staff
var _post_movie := false
var _native_credits := false
var ending_movie := Callable()
var _player_skip_allowed := false
var _prelude_movie_playing := false
var _muted := false
var _paused := false
var _generation := 0
var _audio: Dictionary
var _audio_paths: Dictionary
var _sound_fades: Dictionary
var _audio_suspended := false
var _parked_sounds: Dictionary
var _portrait_voice := {}
var _bgm_successor := ""
var _reference_audio_mode:=false
var _reference_g850:=ReferenceG850.new()

func set_reference_audio_mode(enabled:bool)->void:
	_reference_audio_mode=enabled

func reference_audio_preflight(assets:Array,sound_enabled:=true)->bool:
	if not _reference_audio_mode or _catalog==null:return false
	if not sound_enabled:return true # explicit H9 disable requires no future decode
	for asset:Variant in assets:
		if not asset is Dictionary or not asset.get("path") is String or not asset.get("sha256") is String:return false
		var physical:String=_catalog.physical_path(asset.path)
		if physical.is_empty() or not FastArchive.file_exists(physical) or FastArchive.get_sha256(physical)!=asset.sha256:return false
		var stream:AudioStream=_catalog.audio(asset.path)
		if stream==null or stream.get_length()<=0.0:return false
	return true

func reference_g850_body_start(location:Dictionary,ctx:Dictionary)->void:
	if not _legacy_g850_owner.is_empty() and not LegacyG850Restore.matches(_legacy_g850_owner,location):_stop_legacy_g850()
	var receipt:Dictionary=_reference_g850.start_body(self,location,ctx)
	if not receipt.ok:push_warning(str(receipt.status))

func reference_g850_body_finish(location:Dictionary)->void:
	if LegacyG850Restore.matches(_legacy_g850_owner,location):
		_stop_legacy_g850()
	var receipt:Dictionary=_reference_g850.finish_body(self,location)
	if not receipt.ok:push_warning(str(receipt.status))

func reference_g850_rebind(location:Dictionary,enabled:bool)->void:
	if not _legacy_g850_owner.is_empty() and not LegacyG850Restore.matches(_legacy_g850_owner,location):_stop_legacy_g850()
	_reference_g850.rebind_restored_body(self,location,enabled)

func _stop_legacy_g850()->void:
	if _audio.has("se:7") and _audio_paths.get("se:7")==_legacy_g850_owner.get("path") and _audio["se:7"].get_meta("ot_legacy_g850_restore",false)==true:_stop_sound("se:7")
	_legacy_g850_owner={}

var _voice_path := ""
var _armed_voice: Dictionary
var _has_issues: Dictionary
var _chapter_eyecatch: ChapterEyeCatch
var _ota_original_stage: RefCounted
var _ota_notice: Control
var _ota_staff: OTANativeStaff
var _ota_effects_enabled := true


func _ready() -> void:
	mouse_filter = MOUSE_FILTER_IGNORE
	clip_contents = true
	_stage = Stage.new()
	add_child(_stage)
	_stage.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_movie = Movie.new()
	add_child(_movie)
	_movie.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_movie.visibility_changed.connect(_movie_visibility)
	_movie._video.bus="FormalMovie"
	_movie._bgm.bus="FormalMusic"
	_credits = CreditsLayers.new()
	add_child(_credits)
	_credits.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_credits.visibility_changed.connect(_movie_visibility)
	_staff = StaffRoll.new()
	add_child(_staff)
	_staff.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_staff.visibility_changed.connect(_movie_visibility)
	_ota_staff = OTANativeStaff.new()
	add_child(_ota_staff)
	_ota_staff.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_ota_staff.visibility_changed.connect(_movie_visibility)


const ReplayPrefix = preload("res://formal/ot_replay_prefix_plan.gd")
const ReplayPictures := preload("res://formal/gallery_recall.gd")
var _gallery_prefix := ReplayPrefix.new()

var _validated_program_root := ""
const MainOpeningStageWitness := preload("res://formal/main_opening_stage_witness.gd")
const OpeningPreparation := preload("res://formal/main_opening_preparation.gd")
const PreparedData := preload("res://formal/presentation_prepared_data.gd")
var _opening_preparation: OpeningPreparation
const MAIN_OPENING_SERVICE_STEP := "OT:s00_00.sob@SOB_CODE:756:opening_movie"
enum MainOpeningState { INACTIVE, READY, BLOCKED }
var _main_opening_state := MainOpeningState.INACTIVE
var _main_opening_root := ""
var _main_opening_epoch := ""
var _retired_main_opening_epoch := ""
var _main_opening_generation := -1


func configure_bookmark_preview(formal_data_root: String, program_owner: Object) -> bool:
	var root := formal_data_root.simplify_path()
	if (root.is_empty() or not is_instance_valid(program_owner) or program_owner == self
			or program_owner.get_script() != get_script() or program_owner._muted
			or program_owner._validated_program_root != root):
		return configure(formal_data_root, true, program_owner)
	_discard_opening_work()
	# A miniature restores saved visual state. The live owner's cue, scene and
	# audio programs have already been admitted and never execute in this view.
	_validated_program_root = ""
	_main_opening_state = MainOpeningState.INACTIVE
	_catalog = program_owner._catalog
	_muted = true
	_stage.set_paused(true)
	_bind_np_media(true)
	_otr_actor_target_preview.use_bookmark_rows(program_owner._otr_actor_target_preview)
	return true


## Synchronous on the owning thread, after the Player clears its previous visit.
## Only the live first-visit OT parent is dispatchable until full admission.
func prepare_main_opening(formal_data_root: String, warm: RefCounted = null) -> bool:
	if not is_node_ready() or _movie.active():
		return false
	if (_main_opening_state == MainOpeningState.READY and _main_opening_generation == _generation
			and not _main_opening_epoch.is_empty()):
		clear_presentation()
	_discard_opening_work()
	_validated_program_root = ""
	if not _main_opening_epoch.is_empty():
		_retired_main_opening_epoch = _main_opening_epoch
	_main_opening_state = MainOpeningState.BLOCKED
	_main_opening_epoch = ""
	_main_opening_root = ""
	if formal_data_root.is_empty():
		return false
	var root := formal_data_root.simplify_path()
	# Re-entering is a new admission, including when the pathname is unchanged.
	var early := {}
	if warm != null and warm.get_script() == MainOpeningStageWitness and warm.has_method("take_opening"):
		early = warm.take_opening(root)
	var catalog: RefCounted = early.get("catalog")
	if catalog == null:
		catalog = Catalog.open(root, false)
	else:
		catalog.publish_prepared()
	if not catalog.error.is_empty():
		return false
	var program: RefCounted = early.get("program")
	if program == null:
		program = OtApproxProgram.new()
		if not program.configure(root):
			return false
	# Only a completed, one-use proof from this opening and data root may
	# replace the synchronous check. All other paths retain full validation.
	var stages_ok: bool = early.stage_match if not early.is_empty() else MainOpeningStageWitness.matches(root)
	if not stages_ok and not _configure_stage_validators(root):
		return false
	_catalog = catalog
	_ot_approx_program = program
	_muted = false
	_main_opening_root = root
	_main_opening_generation = _generation
	_main_opening_state = MainOpeningState.READY
	_opening_preparation = OpeningPreparation.new()
	return true


## Consume one joined title job on a fresh, live presentation only.
func install_title_data(work: OpeningPreparation, root: String) -> bool:
	if work == null or work.busy() or work.claimed or work.title_root != root or root.is_empty():
		return false
	work.claimed = true
	if not is_node_ready() or _muted or _opening_preparation != null or not _validated_program_root.is_empty() \
			or _main_opening_state != MainOpeningState.INACTIVE or not _main_opening_epoch.is_empty() \
			or not work.data.ready() or work.title_catalog == null or work.title_catalog.root != root \
			or not work.title_catalog.error.is_empty():
		return false
	_catalog = work.title_catalog.publish_prepared()
	_bind_np_media(false, work.np_index)
	_install_opening_data(work.data)
	_ot_approx_program = work.visual
	_reset_owner_handoffs()
	_validated_program_root = root
	return true


## Call before a restore, bookmark preview, source owner handoff, or dispatch
## outside the four first-visit actions. Full owners keep their ordinary checks.
func ensure_full_presentation(formal_data_root: String) -> bool:
	if formal_data_root.is_empty() or not is_node_ready():
		return false
	var root := formal_data_root.simplify_path()
	if _validated_program_root == root and not _muted:
		return true
	if _main_opening_state == MainOpeningState.READY and _main_opening_root != root:
		return false
	return configure(root)


## Only a successful, released first-visit H352 can publish this generation.
## Player must still check its action token before consuming the source receipt.
func finish_main_opening(formal_data_root: String) -> bool:
	var work := _opening_preparation
	var root := formal_data_root.simplify_path()
	if (work == null or work.claimed or not work.released or root != _main_opening_root
			or _main_opening_generation != _generation or not is_inside_tree()):
		return false
	work.claimed = true
	if work.parent_admitted:
		_main_opening_root = ""
		_opening_preparation = null
		return _validated_program_root == root and not _muted
	var tree := get_tree()
	work.finish(tree, root)
	while work.busy():
		await tree.process_frame
		if _opening_preparation != work:
			return false
	if not work.data.ready() or not _catalog.error.is_empty():
		return false
	_bind_np_media(false, work.np_index)
	_install_opening_data(work.data)
	_ot_approx_program = work.visual
	_reset_owner_handoffs()
	_retired_main_opening_epoch = _main_opening_epoch
	_main_opening_epoch = ""
	_main_opening_root = ""
	_validated_program_root = root
	_main_opening_state = MainOpeningState.INACTIVE
	_opening_preparation = null
	return true


func _install_opening_data(data: RefCounted) -> void:
	_gallery_prefix = data._gallery_prefix
	_otr_actor_target_preview = data._otr_actor_target_preview
	_otr_06a_haze_preview = data._otr_06a_haze_preview
	_otr_target_background_preview = data._otr_target_background_preview
	_opening_program = data._opening_program
	_inherited_tail = data._inherited_tail
	_inherited_program = data._inherited_program
	_whole_upgrade_program = data._whole_upgrade_program
	_opening_plan_sha = data._opening_plan_sha
	_opening_program_sha = data._opening_program_sha
	_inherited_plan_sha = data._inherited_plan_sha
	_inherited_program_sha = data._inherited_program_sha
	_whole_upgrade_plan_sha = data._whole_upgrade_plan_sha
	_whole_upgrade_program_sha = data._whole_upgrade_program_sha
	_otr_audio_bridge = data._otr_audio_bridge
	_ot_stage_capabilities = data._ot_stage_capabilities
	_ot_stage_entry = data._ot_stage_entry
	_ot_stage_carry = data._ot_stage_carry
	_ot_stage_span = data._ot_stage_span
	_otr_stage_span = data._otr_stage_span
	_ot_stage_cg_span = data._ot_stage_cg_span


func _discard_opening_work() -> void:
	if _opening_preparation != null:
		_opening_preparation.cancel()
		_opening_preparation = null


func _exit_tree() -> void:
	_upcoming.close()
	_next_song.close()
	FastArt.release()
	_forget_portrait_voice()
	_discard_opening_work()


func cancel_main_opening_preparation() -> void:
	if (_main_opening_generation == _generation
			and (_main_opening_state == MainOpeningState.READY or _opening_preparation != null)):
		clear_presentation()
	_discard_opening_work()
	if not _main_opening_epoch.is_empty():
		_retired_main_opening_epoch = _main_opening_epoch
	if _main_opening_state != MainOpeningState.INACTIVE:
		_main_opening_state = MainOpeningState.BLOCKED
		_main_opening_root = ""
		_main_opening_epoch = ""


## A saved cue view can retain the original parent fade. Its synchronous
## admission already installed the full owners. Keep only the receipt gate so
## a fresh Player can use the same finish call if H352 subsequently releases.
func _admit_original_parent() -> bool:
	var work := _opening_preparation
	var root := _main_opening_root
	if not ensure_full_presentation(root):
		return false
	if work != null:
		work.parent_admitted = true
		_opening_preparation = work
		_main_opening_root = root
	return true


func _main_opening_action_allowed(location: Dictionary, action: Dictionary) -> bool:
	var epoch: Variant = location.get("epoch")
	if (_main_opening_state != MainOpeningState.READY or _main_opening_generation != _generation
			or location.get("source") != "OT" or location.get("scene") != "s00_00.sob"
			or location.get("visit_id") != "1" or not epoch is String or epoch.is_empty() or epoch != action.get("epoch")
			or action.get("visit_id") != "1"
			or action.has("actions") or action.get("whole_upgrade_source") == true):
		return false
	if _main_opening_epoch.is_empty():
		if epoch == _retired_main_opening_epoch or action.get("id") != "g08:ot_s00_00:bgm[0]":
			return false
	elif _main_opening_epoch != epoch:
		return false
	var step: Variant = location.get("step")
	if step != MAIN_OPENING_SERVICE_STEP and step != action.get("id"):
		return false
	match step:
		"g08:ot_s00_00:bgm[0]":
			if action.get("command") != "audio.bgm_play":
				return false
		"ot-approx:s00_00.sob:536", "ot-approx:s00_00.sob:576":
			if action.get("command") != "ot.stage_approx":
				return false
		"g08:ot_s00_00:stage[0]":
			# An unconsumed optional OT cue leaves the deployed parent fade in the queue.
			return action.get("command") == "stage.fade" and _admit_original_parent()
		MAIN_OPENING_SERVICE_STEP:
			# controls_ot._waiting identifies this service by its pending operation.
			var operation := "%s/1/%s/ot-animated-opening" % [epoch, step]
			var args: Dictionary = action.get("args", {})
			if (action.get("command") != "control.service" or action.get("operation_id") != operation
					or args.get("operation_id") != operation or args.get("service") != "ot-animated-opening"
					or args.get("source") != "OT" or args.get("scene") != "op.sob" or args.get("call") != 668
					or args.get("resume") != 696 or args.get("visit_id") != "1" or args.get("epoch") != epoch):
				return false
			if not args.has("source_opening_fresh_epoch"):
				return _admit_original_parent()
			if args.source_opening_fresh_epoch != epoch:
				return false
		_:
			return false
	_main_opening_epoch = epoch
	if _opening_preparation != null:
		_opening_preparation.epoch = epoch
	return true


func configure(formal_data_root: String, muted := false, program_owner: Object = null) -> bool:
	var fresh := not muted and program_owner == null and _validated_program_root.is_empty() \
		and _opening_preparation == null and _main_opening_epoch.is_empty() \
		and _main_opening_state == MainOpeningState.INACTIVE
	_discard_opening_work()
	if not _main_opening_epoch.is_empty():
		_retired_main_opening_epoch = _main_opening_epoch
	_main_opening_state = MainOpeningState.BLOCKED
	_main_opening_root = ""
	_main_opening_epoch = ""
	_validated_program_root = ""
	_muted = muted
	_catalog = Catalog.open(formal_data_root)
	_bind_np_media(muted)
	var initial_data: RefCounted = PreparedData.new()
	var restored: bool = fresh and initial_data.has_method("restore_initial") and initial_data.call("restore_initial", formal_data_root)
	if restored:
		_install_opening_data(initial_data)
	else:
		initial_data.configure_optional(formal_data_root, self)
	if _muted and _stage != null:
		_stage.set_paused(true)
	_reset_owner_handoffs()
	if not _catalog.error.is_empty() or (not restored and not _configure_stage_validators(formal_data_root)):
		return false
	var root := formal_data_root.simplify_path()
	var borrowed: bool = (muted and is_instance_valid(program_owner) and program_owner != self
		and program_owner.get_script() == get_script() and not program_owner._muted
		and program_owner._validated_program_root == root and program_owner._catalog == _catalog
		and _ot_approx_program.share_validated_program(program_owner._ot_approx_program, root))
	if not borrowed and not _ot_approx_program.configure(root):
		return false
	_validated_program_root = root
	_main_opening_state = MainOpeningState.INACTIVE
	return true


func _configure_stage_validators(formal_data_root: String) -> bool:
	return PreparedData.new().configure_stages(formal_data_root, self)


func _reset_owner_handoffs() -> void:
	_whole_upgrade_admitted = {}
	_opening_handoff = {}
	_opening_started = false
	_chapter01_owner_tail = {}
	_inherited_handoff = {}
	_inherited_started = false


func title_backdrop_texture() -> Texture2D:
	if _catalog == null:
		return null
	# BG15A keeps the title's native 4:3 composition. Use the same cache as the stage.
	var part: Dictionary = _catalog.verified_source_picture_part(
		"objects/63/637052e335dfc2817fcb41135b583374dd6369412c8ec7f2226c662902f29b32.png",
		"637052e335dfc2817fcb41135b583374dd6369412c8ec7f2226c662902f29b32", 3358600, [1920, 1440])
	if part.is_empty():
		return null
	return _catalog.picture_parts_texture({"main": part}, "file")


func _whole_marker_matches(marker:Variant,location:Dictionary)->bool:
	return marker is Dictionary and marker.get("schema")==WholePlan.MARKER and marker.get("source")=="OT" and location.get("source")=="OT" and marker.get("scene")==location.get("scene") and marker.get("epoch")==location.get("epoch") and marker.get("visit_id")==location.get("visit_id") and ((not _whole_upgrade_plan_sha.is_empty() and marker.get("plan_sha256")==_whole_upgrade_plan_sha and marker.get("program_sha256")==_whole_upgrade_program_sha) or (not _inherited_plan_sha.is_empty() and marker.get("plan_sha256")==_inherited_plan_sha and marker.get("program_sha256")==_inherited_program_sha) or (not _opening_plan_sha.is_empty() and marker.get("plan_sha256")==_opening_plan_sha and marker.get("program_sha256")==_opening_program_sha))

## Fresh source scope admission, no visible Stage changes and no old cue retirement.
func whole_upgrade_preflight(marker:Dictionary,pin:Dictionary,flags:Dictionary,effects_context:Dictionary)->Dictionary:
	if _main_opening_state != MainOpeningState.INACTIVE or not _whole_marker_matches(marker,marker) or pin.get("scene")!=marker.scene or _stage==null or not _stage.is_inside_tree() or _stage._paused or _muted:return {}
	if not EffectContext.valid_context(effects_context) or not EffectContext.source_flags_valid(flags) or flags.get("905")!=0 or not flags.get("864") is int or flags.get("892")!=0 or not flags.get("787") is int or not flags.get("788") is int:return {}
	var proposed_live:Dictionary=pin.get("actual_inherited_receipt",{}).get("edge",{}).get("live_main_owner_contract",{})
	if marker.scene!="s01_14j1.sob" or proposed_live.get("mode")!="source_H251_cross_carry_14i_14j1":proposed_live={}
	if not proposed_live.is_empty() and flags.get("864")!=0:return {}
	# Do not retire unsettled actual prior visual ownership at scene boundary.
	# An independent seed may replace a settled visible page, not guessed tasks.
	if _stage._chapter01!=null and not _stage._chapter01._transition.is_empty():return {}
	if not _stage._previous_data.is_empty() or not _stage._pending_background.is_empty():return {}
	for slot: Variant in _stage._tweens:
		var tween: Variant = _stage._tweens[slot]
		if is_instance_valid(tween) and tween.is_running():
			if slot != Stage.FADE_SLOT or marker.get("plan_sha256") != _whole_upgrade_plan_sha \
					or not _independent_under_pulse(pin):
				return {}
	if _stage._ot_approx_host!=null and _stage._ot_approx_host.active():
		var h=_stage._ot_approx_host
		if h._busy or (h.transition.is_active() and proposed_live.is_empty()) or not h.portrait_zoom_tasks.is_empty():return {}
		for page:Dictionary in h.model.physical:
			if not page.tasks.is_empty():return {}
	var inherited:bool=marker.get("plan_sha256")==_inherited_plan_sha
	var admitted:Dictionary={}
	if marker.get("plan_sha256")==_opening_plan_sha:
		var receipt:Dictionary=pin.get("actual_opening_receipt",{})
		var prior:Dictionary=receipt.get("previous",{})
		var historical: Dictionary = pin.get("saved_opening_entry", {})
		if not historical.is_empty():
			if historical.get("epoch") != marker.epoch or historical.get("scope") != {"source":"OT","scene":marker.scene,"visit_id":marker.visit_id} or not _opening_white_settled():
				return {}
			if not is_zero_approx(_stage._fade.color.a) or not is_zero_approx(_stage._eye_amount) or not _stage._eye_asset.is_empty():
				return {}
		else:
			if receipt.get("epoch")!=marker.epoch or not _actual_opening_white(prior,marker.epoch):return {}
			var tail:Array=receipt.get("tail",[])
			if tail.size()!=4:return {}
			for i:int in 4:
				if tail[i].get("id")!=CHAPTER01_TAIL[i] or tail[i].get("status")!="original_visual_applied":return {}
		admitted=(_catalog.preflight_inherited(_opening_program, marker.scene,pin,flags) if _catalog is Catalog else _opening_program.preflight_inherited(marker.scene,pin,flags,_catalog))
		if admitted.get("ok",false):
			_opening_handoff={"previous":prior.duplicate(true),"epoch":marker.epoch,"saved":not historical.is_empty()}
			_opening_started=false
	elif inherited:
		var receipt:Dictionary=pin.get("actual_inherited_receipt",{})
		var historical := pin.has("saved_inherited_entry")
		if historical:
			receipt = pin.saved_inherited_entry
		var seal:Dictionary=receipt.get("edge",{})
		var prev:Dictionary=receipt.get("previous",{})
		var host=_stage._ot_approx_host
		if historical and not seal.get("live_main_owner_contract", {}).is_empty():return {}
		if historical and receipt.get("visit_id") != marker.visit_id:return {}
		if receipt.get("epoch")!=marker.epoch or host==null or not host.active() or host.scope!=prev or _stage._ot_visual_scope!=prev or seal not in _inherited_tail.rows.get(marker.scene,[]):return {}
		if (host.model.visible_index!=host.model.logical_to_physical[0] and proposed_live.is_empty()) or not host._paired_pending.is_empty() or not host.effects.camera.is_empty() or not host.effects._pause_task.is_empty():return {}
		for page:Dictionary in host.model.physical:
			if not page.tasks.is_empty() or not page.retiring_tasks.is_empty():return {}
		for g:int in [0,1]:
			var fx:Dictionary=host.effects._state(host.effects._entry(g))
			if not fx.get("task",{}).is_empty() or not fx.get("noise",{}).is_empty() or not fx.get("haze",{}).is_empty():return {}
		var frames:Dictionary=seal.expected_source_end_state
		var source_serial:int=host.transition.port.clock.serial
		if not proposed_live.is_empty():
			if not _inherited_tail.live_main_owner_matches(host,frames,proposed_live,prev,source_serial):return {}
		elif not _inherited_tail.frame_matches(host._chapter()._capture(),frames.front,host.model,0) or not _inherited_tail.frame_matches(host._chapter()._pending,frames.spare,host.model,1):return {}
		admitted=(_catalog.preflight_inherited(_inherited_program, marker.scene,pin,flags) if _catalog is Catalog else _inherited_program.preflight_inherited(marker.scene,pin,flags,_catalog))
		if admitted.get("ok",false):
			_inherited_handoff={"previous":prev.duplicate(true),"frames":frames.duplicate(true),"live_contract":proposed_live.duplicate(true),"serial":source_serial}
			_inherited_started=false
	else:
		if flags["864"]==0 and pin.get("initial_source_route",{}).has("disabled_prelude_actual_tail") and not _disabled_prelude_actual_stage(marker,pin):return {}
		admitted=(_catalog.preflight_whole(_whole_upgrade_program,marker.scene,pin,flags) if _catalog is Catalog else _whole_upgrade_program.preflight_whole(marker.scene,pin,flags,_catalog))
	if not admitted.get("ok",false):
		if Pictures.is_picture_failure(admitted):
			return Pictures.load_failure(admitted.reason,admitted.picture).merged({"marker":marker.duplicate(true)})
		return {}
	_whole_upgrade_admitted=marker.duplicate(true)
	return marker.duplicate(true)

# Exact source normal +11324(0) body return in 14j1. Native H462
# submits dialogue while inherited H251 is live; only actual accepted
# normal return executes +26772/+105384. Never finish at H1 or display.
func source_live_owner_dialogue_return(location:Dictionary,marker:Dictionary,flags:Dictionary)->Dictionary:
	if not _whole_marker_matches(marker,location) or _whole_upgrade_admitted!=marker or marker.get("plan_sha256")!=_inherited_plan_sha or location.get("scene")!="s01_14j1.sob" or flags.get("864")!=0 or flags.get("905")!=0 or flags.get("892")!=0:return {}
	var contract:Dictionary=_inherited_handoff.get("live_contract",{})
	if contract.get("mode")!="source_H251_cross_carry_14i_14j1" or location.get("step")!=contract.get("first_normal_dialogue_line") or location.get("source_address")!=contract.get("first_normal_dialogue_source_address") or location.get("normal_manual_return")!=true:return {}
	var h=_stage._ot_approx_host
	var prior:Dictionary=_inherited_handoff.get("previous",{})
	var frames:Dictionary=_inherited_handoff.get("frames",{})
	if h==null or _stage._ot_visual_scope!=prior or _inherited_handoff.get("normal_dialogue_return_seen")==true or not _inherited_tail.live_main_owner_matches(h,frames,contract,prior,int(_inherited_handoff.get("serial",-1))):return {}
	var logical_before:int=h.transition.port.clock.logical_swaps
	if h.transition.is_active():
		var r:Dictionary=h.transition.dialogue_return(true,_catalog)
		if not r.get("ok",false) or not h._events(r.get("events",[])):return {}
	if h.transition.is_active() or h.transition.port.clock.logical_swaps!=logical_before or not _inherited_tail.live_main_owner_matches(h,frames,contract,prior,int(_inherited_handoff.get("serial",-1))):return {}
	_inherited_handoff["normal_dialogue_return_seen"]=true
	return {"ok":true,"status":"source_14j1_normal_dialogue_main_owner_return","source":"OT","scene":location.scene,"step":location.step,"epoch":location.epoch,"visit_id":location.visit_id}

# Actual same-visit previous black/EC28 source pages only; no reconstruction.
func _disabled_prelude_actual_stage(marker:Dictionary,pin:Dictionary)->bool:
	var c:Dictionary=pin.get("initial_source_route",{}).get("disabled_prelude_actual_tail",{})
	var receipt:Dictionary=pin.get("actual_disabled_prelude_receipt",{})
	if marker.get("scene") not in ["s01_04a.sob","s04_26b.sob","s04_26c.sob"] or receipt.get("epoch")!=marker.get("epoch") or receipt.get("contract")!=c:return false
	var previous:Dictionary=receipt.get("previous",{})
	var h=_stage._ot_approx_host
	if previous.get("source")!="OT" or previous.get("scene")!=c.get("previous_scene") or h==null or not h.active() or h.scope!=previous or _stage._ot_visual_scope!=previous:return false
	if h._busy or not h.error.is_empty() or not h._chapter()._quake_state.is_empty() or h.transition.is_active() or h.model.publication_pending or h.model.visible_index!=h.model.logical_to_physical[0] or not h._paired_pending.is_empty() or not h.effects.camera.is_empty() or not h.effects._pause_task.is_empty() or not h.portrait_zoom_tasks.is_empty():return false
	for page:Dictionary in h.model.physical:
		if not page.tasks.is_empty() or not page.retiring_tasks.is_empty():return false
	for group:int in [0,1]:
		var fx:Dictionary=h.effects._state(h.effects._entry(group))
		if not fx.get("task",{}).is_empty() or not fx.get("noise",{}).is_empty() or not fx.get("haze",{}).is_empty():return false
	var frames:Dictionary=c.get("expected_source_end_state",{})
	if not frames.has("front") or not frames.has("spare"):return false
	return _inherited_tail.frame_matches(h._chapter()._capture(),frames.front,h.model,0) and _inherited_tail.frame_matches(h._chapter()._pending,frames.spare,h.model,1)


func _actual_opening_white(prior:Dictionary,epoch:String)->bool:
	if _stage==null or _stage._chapter01==null or prior.get("source")!="OT" or prior.get("scene")!="s01_01a.sob" or prior.get("visit_id","")=="" or _chapter01_owner_tail.get("scope")!=prior or _chapter01_owner_tail.get("epoch")!=epoch or _chapter01_owner_tail.get("stage_instance")!=_stage.get_instance_id() or _chapter01_owner_tail.get("ids")!=CHAPTER01_TAIL:return false
	return _opening_white_settled()


func _opening_white_settled() -> bool:
	if _stage == null or _stage._chapter01 == null:return false
	var c=_stage._chapter01
	if not c._transition.is_empty() or not c._prior.is_empty() or not c._quake_state.is_empty() or not is_zero_approx(c._flash.color.a) or not _stage._previous_data.is_empty() or not _stage._pending_background.is_empty() or not _stage._sprite_data.is_empty():return false
	if _stage._ot_approx_host!=null and _stage._ot_approx_host.active():return false
	var frame:Dictionary=c._capture()
	var bg:Dictionary=frame.get("background",{})
	if bg.get("asset",{}).get("solid_color")!=16777215 or not frame.get("layers",{}).is_empty() or not frame.get("layouts",{}).is_empty():return false
	for a:Dictionary in [bg.get("args",{}),c._pending.get("background",{}).get("args",{})]:
		if a.has("source_haze") or a.has("source_noise") or a.has("ot_approx_bg_effects"):return false
	return true

func _chapter01_observe(location:Dictionary,action:Dictionary,receipt:Dictionary)->void:
	if location.get("source")!="OT" or location.get("scene")!="s01_01a.sob" or action.get("verified_source_cue")!=true or receipt.get("status")!="original_visual_applied" or action.get("id") not in CHAPTER01_TAIL:
		_chapter01_owner_tail={};return
	var scope:Dictionary={"source":"OT","scene":location.scene,"visit_id":location.get("visit_id","")}
	if action.id==CHAPTER01_TAIL[0]:
		_chapter01_owner_tail={"scope":scope,"epoch":location.get("epoch",""),"stage_instance":_stage.get_instance_id(),"ids":[action.id]};return
	var ids:Array=_chapter01_owner_tail.get("ids",[])
	if scope!=_chapter01_owner_tail.get("scope") or location.get("epoch")!=_chapter01_owner_tail.get("epoch") or ids.is_empty() or ids.size()>=4 or CHAPTER01_TAIL[ids.size()]!=action.id:
		_chapter01_owner_tail={};return
	ids.append(action.id)

# A scripted legacy fade can release an already admitted stage while the
# scene continues. Remember only rows this Player actually appended afterward.
func remember_released_log_stage(bookmark: Dictionary, recorded_row: Callable) -> void:
	var runtime: Dictionary = bookmark.runtime
	if runtime.get("whole_upgrade_live") != true or _last_owned_log_stage.is_empty():
		return
	var marker: Dictionary = runtime.get("whole_upgrade_visit_v1", {})
	var stage: Dictionary = bookmark.presentation.stage
	if (marker == _last_owned_log_stage and marker == _whole_upgrade_admitted
			and not stage.has("ot_stage_scope") and not stage.has("ot_approx_stage")
			and _whole_marker_matches(marker, runtime.event)):
		# Interning may reuse an equivalent dictionary with a different wire
		# representation. Fingerprint the row the log will actually return.
		var archived: Dictionary = recorded_row.call()
		if not archived.is_empty() and archived.runtime == runtime and archived.presentation.stage == stage:
			_released_log_rows[_log_stage_digest(archived.runtime, archived.presentation.stage)] = true


func _log_stage_digest(runtime: Dictionary, stage: Dictionary) -> PackedByteArray:
	var digest := HashingContext.new()
	digest.start(HashingContext.HASH_SHA256)
	digest.update(var_to_bytes([runtime, stage]))
	return digest.finish()


func _owns_line_stage(line: Dictionary) -> bool:
	var host = _stage._ot_approx_host
	var scope := {"source": "OT", "scene": line.scene, "visit_id": line.visit_id}
	return (host != null and host.active() and host.scope == scope and _stage._ot_visual_scope == scope
		and host.error.is_empty() and "unresolved_approx_transition_snapshot_retains_visible_stage" not in host.approximation_notes
		and "approx_effect_snapshot_unavailable" not in host.approximation_notes)


func _matches_released_log_stage(marker: Dictionary, line: Dictionary, bookmark: Dictionary) -> bool:
	if (_released_log_rows.is_empty() or bookmark.is_empty() or not _stage._ot_visual_scope.is_empty()
			or (_stage._ot_approx_host != null and _stage._ot_approx_host.active())):
		return false
	var runtime: Dictionary = bookmark.runtime
	var saved: Dictionary = bookmark.presentation.stage
	if (runtime.get("whole_upgrade_visit_v1") != marker.merged({"epoch": runtime.epoch}, true)
			or runtime.reference != line.reference or runtime.visit_id != line.visit_id
			or runtime.event.get("kind") != "line" or runtime.event.get("step") != line.get("step")
			or not _released_log_rows.has(_log_stage_digest(runtime, saved))):
		return false
	var actual: Dictionary = _stage.snapshot()
	# The fade clock advances on the live stage. Compare the imagery that was
	# actually restored; a missing background or actor must reject the receipt.
	for field: String in ["background", "pending_background", "previous_background", "layers", "eye_asset", "chapter01"]:
		if actual.get(field) != saved.get(field):
			return false
	return true


func resume_bookmarked_line_stage(marker: Dictionary, line: Dictionary, released_log_bookmark := {}) -> bool:
	if (not _whole_marker_matches(marker, line)
			or not (_owns_line_stage(line) or _matches_released_log_stage(marker, line, released_log_bookmark))):
		return false
	_admit_bookmarked_stage(marker)
	return true


func _admit_bookmarked_stage(marker: Dictionary) -> void:
	_last_owned_log_stage = marker
	_whole_upgrade_admitted = marker.duplicate(true)
	if marker.plan_sha256 == _opening_plan_sha:
		_opening_started = true
	elif marker.plan_sha256 == _inherited_plan_sha:
		_inherited_started = true


func _whole_program_for(location:Dictionary,action:Dictionary):
	if action.has("ot_bridge_interval"):
		# A separately pinned visual interval on the default timeline. Session
		# already checked each same-visit line predecessor and all source gates.
		if action.get("whole_upgrade_source") == true or action.has("whole_upgrade_visit") \
				or location.get("scene") != "s01_14j1.sob" or location.get("source") != "OT" \
				or action.get("ot_bridge_interval") != _inherited_program_sha \
				or _inherited_program_sha != "60876a2c9d9a08f790eff8272cd671180372e25ac7bc164204ed8317d33c49d6" \
				or _inherited_plan_sha != "da1f4a012b8cdc8b29b517531faac0c3ebe78d10778df43c868f40a023815c01":
			return null
		var pc := int(action.get("origin",{}).get("site",{}).get("offset",-1))
		if (pc < 1268 or pc > 10340) and pc not in [21940,21992,22884,22936,24564,24616,27072,27124]:
			return null
		return _inherited_program
	if action.get("whole_upgrade_source")!=true:return _ot_approx_program
	var marker:Variant=action.get("whole_upgrade_visit")
	if not _whole_marker_matches(marker,location):return null
	if _whole_upgrade_admitted==marker:
		if marker.get("plan_sha256")==_opening_plan_sha:
			if not _opening_started:
				var h=_stage._ot_approx_host
				var wanted:Dictionary={"source":"OT","scene":location.scene,"visit_id":location.visit_id}
				if h!=null and h.active() and h.scope==wanted and _stage._ot_visual_scope==wanted:_opening_started=true
				elif _opening_handoff.get("saved") == true:
					if not _opening_white_settled():return null
				elif not _actual_opening_white(_opening_handoff.get("previous",{}),_opening_handoff.get("epoch","")):return null
			return _opening_program
		if marker.get("plan_sha256")!=_inherited_plan_sha:return _whole_upgrade_program
		if not _inherited_started and action.get("id") == "ot-approx:s01_03a.sob:960" and action.get("source_flags", {}).get("864") == 0:
			# The retained eye consumes the admitted predecessor on its return.
			# Only the validated child return may hand that black page to +960.
			var expected := {"epoch":marker.epoch,"visit_id":marker.visit_id,"scene":marker.scene,"request_pc":924,"resume_pc":952,"child_ret_pc":10624}
			if action.get("native_eye_return") == expected and _inherited_handoff.get("previous", {}).get("scene") in ["s01_02f1.sob", "s01_02f2.sob"]:
				_inherited_started = true
		if not _inherited_started:
			var host=_stage._ot_approx_host
			if host==null or not host.active():return null
			var wanted:Dictionary={"source":"OT","scene":location.scene,"visit_id":location.visit_id}
			if host.scope==wanted and _stage._ot_visual_scope==wanted:_inherited_started=true
			elif host.scope!=_inherited_handoff.get("previous") or _stage._ot_visual_scope!=host.scope:return null
			else:
				var frames:Dictionary=_inherited_handoff.get("frames",{})
				var live_contract:Dictionary=_inherited_handoff.get("live_contract",{})
				if not live_contract.is_empty():
					if not _inherited_tail.live_main_owner_matches(host,frames,live_contract,_inherited_handoff.get("previous",{}),int(_inherited_handoff.get("serial",-1))):return null
					if action.get("id") in live_contract.get("zero_branch_skipped_ids",[]):
						if action.get("source_flags",{}).get("864")!=0:return null
					elif action.get("id")!=live_contract.get("first_enabled_stage_id") or _inherited_handoff.get("normal_dialogue_return_seen")!=true or host.transition.is_active():return null
				elif not _inherited_tail.frame_matches(host._chapter()._capture(),frames.get("front",{}),host.model,0) or not _inherited_tail.frame_matches(host._chapter()._pending,frames.get("spare",{}),host.model,1):return null
		return _inherited_program
	if marker.get("plan_sha256") in [_inherited_plan_sha,_opening_plan_sha]:return null
	# A new upgraded bookmark may resume only with actual restored Stage owner.
	# Missing/old history never creates a new admission or replays old native cues.
	if action.get("whole_upgrade_history")==true and _stage!=null and _stage._ot_approx_host!=null and _stage._ot_approx_host.active() and _stage._ot_visual_scope=={"source":"OT","scene":location.scene,"visit_id":location.visit_id}:
		# Actual restored owner attests this exact saved visit once. Later
		# legitimate generic fallback may release Stage ownership, just as
		# on a fresh admitted route; never switch the selected cue view.
		_whole_upgrade_admitted=marker.duplicate(true)
		return _whole_upgrade_program
	return null

func run_action(location: Dictionary, action: Dictionary, token: Variant, context_provider:Variant={}) -> void:
	if _main_opening_state != MainOpeningState.INACTIVE and not _main_opening_action_allowed(location, action):
		_complete_generation.call_deferred(_generation, token, {"ok": false, "status": "presentation_not_admitted"})
		return
	var generation := _generation
	if cinematic_action(action):
		_player_skip_allowed = action.get("args", {}).get("allow_player_skip", false)
	var receipt: Dictionary = await _execute(location, action, context_provider)
	if generation == _generation:
		if (_opening_preparation != null and location.get("epoch") == _opening_preparation.epoch
				and location.get("step") == MAIN_OPENING_SERVICE_STEP
				and action.get("args", {}).get("service") == "ot-animated-opening"
				and receipt.get("ok") == true and receipt.get("released") == true
				and receipt.get("source_opening_entered") == true):
			_opening_preparation.released = true
			# Release allows the same private preparation to overlap UI handoff.
			# Only finish_main_opening may install the result after token checks.
			if not _opening_preparation.parent_admitted and _opening_preparation.has_method("start_on_release"):
				_opening_preparation.start_on_release(get_tree(), _main_opening_root)
		if cinematic_action(action):
			_player_skip_allowed = false
		_complete_generation.call_deferred(generation, token, receipt)


func _complete_generation(generation: int, token: Variant, receipt: Dictionary) -> void:
	if generation == _generation:
		completed.emit(token, receipt)


func cinematic_action(action: Dictionary) -> bool:
	var command: String = action.get("command", "")
	if command in ["video.play", "movie.play", "movie.start"]:
		return true
	return command == "control.service" and action.get("args", {}).get("service") in [
		"ot-animated-opening", "ot-credits", "otr-credits", "ota-story-credits", "ota-native-staff-roll", "np-asuka-ending",
	]


func bind_source_textbox(d:Control,n:Control,m:RichTextLabel,c:Control,shortcuts:Control=null)->void:
	_source_ui.attach(d,n,m,c,shortcuts)

func source_textbox_action(action:Dictionary)->bool:
	return action.get("command")=="ot.stage_approx" and int(action.get("origin",{}).get("site",{}).get("callee",-1)) in [29824,30496,32968,33216]

func source_textbox_normal_line(has_name:bool)->void:
	_source_ui.normal_line(has_name)

func source_textbox_choice(active:bool)->void:
	_source_ui.set_choice_active(active)

func _otv_message_view(location: Dictionary) -> RefCounted:
	if location.get("source") != "OTV" or _otv_production_binding.is_empty():
		return null
	var view: RefCounted = _otv_production_binding.view
	if view.active.get("scene") != location.get("scene") or view.active.get("epoch") != location.get("epoch") \
			or view.active.get("visit_id") != location.get("visit_id") or view.active.is_empty():
		return null
	return view

func otv_source_message(location: Dictionary) -> void:
	var view := _otv_message_view(location)
	if view != null and is_instance_valid(view.stage_pilot._window) and view.stage_pilot._window.visible:
		view.stage_pilot.show_message()

func source_textbox_preserve(action:Dictionary,source:String,location:Dictionary={}) -> bool:
	if source == "OTV":
		var view := _otv_message_view(location)
		return view != null and view.active.expected.has(action.get("id")) \
				and view.active.expected[action.get("id")] == action.get("command") \
				and action.get("epoch") == location.get("epoch") and action.get("visit_id") == location.get("visit_id") \
				and is_instance_valid(view.stage_pilot._window) and view.stage_pilot._window.visible \
				and view.stage_pilot._window_state.get("visible") == true
	if source == "OTR" and action.get("command") == "otr.r24_source" and action.get("args",{}).get("cursor",{}).get("scene") == "s03_24.tob":
		return true
	if source == "OTR" and action.get("command") == "otr.live_visual_delta" and action.has("otr_live_visual_context"):
		return true
	if source == "OTR" and action.get("command") == "otr.aya06_program" and action.has("aya06_scope"):
		return true
	return (source=="OT" and (_source_ui.enabled or (action.get("command")=="ot.stage_approx" and action.get("verified_source_cue")==true))) or (source=="OTR" and action.get("command")=="otr.stage_span" and action.get("verified_source_cue")==true )

func _execute(location: Dictionary, action: Dictionary, context_provider:Variant={}) -> Dictionary:
	if _otr_aya06 != null:
		_otr_aya06.foreign(location, self)
	if action.get("command") in ["otr.aya06_program", "otr.aya06_donor_tail"]:
		var aya := _otr_aya06_owner()
		if aya == null:
			return {"ok": false, "reason": "亚衣第 160、161 章的演出脚本无法载入。"}
		if _otr_front!=null:_otr_front.foreign(location, action)
		if action.get("command") == "otr.aya06_donor_tail":
			return await aya.run_donor_tail(location, action, self, context_provider)
		return await aya.run(location, action, self, context_provider)
	if action.get("command") == "otr.r24_source":
		return await _r24_present.execute(self,location,action,context_provider,R24Paths.root())
	if not NpLegacyA06.in_scene(location) or str(action.get("command", "")).begins_with("np.r10."):
		_stage.retire_np_legacy_wave()
	if NpLegacyA06.owns(location, action):
		return await NpLegacyA06.run(self, _catalog, _stage, _muted, _generation)
	if action.get("command") == "otr.live_visual_delta":
		return await _otr_live_visual.run(location, action, self, context_provider)
	if _otr_front!=null:_otr_front.foreign(location, action)
	var receipt := await _execute_with_standard_owners(location, action, context_provider)
	if _otr_front!=null or action.get("command")=="otr.stage_span":
		_otr_live_visual.foreign_result(location, action, receipt)
	if action.has("otr_legacy_audio_lane"):
		preload("res://formal/otr_visual_mixed_audio.gd").note_stock_sound(self,location,action,receipt)
	return receipt

func _otr_aya06_owner() -> RefCounted:
	if _otr_aya06 == null:
		var script := load("res://formal/otr_aya06_runtime.gd") as Script
		if script != null and script.can_instantiate():
			_otr_aya06 = script.new()
	return _otr_aya06

func otr_aya06_bookmark(ref: Dictionary) -> bool:
	if ref.get("source") != "OTR":
		return false
	if ref.get("scene") in ["s03c_06a.tob", "s03c_06b.tob"]:
		return true
	if ref.get("scene") == "s03c_06c.tob":
		var aya := _otr_aya06_owner()
		return aya != null and aya.has_body_checkpoint(ref, self)
	return false

func otr_aya06_chapter_front(bookmark: Dictionary) -> bool:
	var stage: Dictionary = bookmark.get("stage", {})
	return stage.get("background", {}).get("asset", {}).get("solid_color") == 0 \
			and stage.get("layers", {}).is_empty() and stage.get("previous_background", {}).is_empty() \
			and stage.get("pending_background", {}).is_empty() and bookmark.get("sounds", {}).is_empty() \
			and bookmark.get("voice", "").is_empty() and bookmark.get("armed_voice", {}).is_empty()

func restore_otr_aya06(ref: Dictionary, saved: Dictionary, source_owner: Variant, effects_enabled := true) -> bool:
	if not otr_aya06_bookmark(ref):
		return true
	var aya := _otr_aya06_owner()
	return aya != null and aya.restore_line(ref, self, saved, source_owner, effects_enabled)

func _execute_with_standard_owners(location: Dictionary, action: Dictionary, context_provider:Variant={}) -> Dictionary:
	if str(action.get("command", "")).begins_with("np.r10."):
		return await _np_r10.run(self, location, action, context_provider)
	await _otr_06a_haze_preview.flush_if_foreign(location,action)
	var haze_previous_active:bool=not _otr_06a_haze_preview.owner.is_empty()
	_otr_06a_haze_preview.before_action(location,action)
	var haze_previous_overlap:bool=haze_previous_active and _otr_06a_haze_preview.owner.is_empty()
	var otr_background_previous_overlap:bool=_otr_target_background_preview.before_action(location,action)
	var otr_target_previous_overlap:bool=_otr_actor_target_preview.before_action(location,action)
	if action.get("command")=="audio.otv_source_bgm":
		if _otv_candidate_view==null or location.get("epoch")!=action.get("epoch") or location.get("visit_id")!=action.get("visit_id"):return {"ok":false,"status":"otv_preview_owner_absent"}
		return AudioOTV.run(self,_otv_candidate_view.bgm_plan,location,action)
	if action.get("command")=="audio.otv_source_se":
		if _otv_candidate_view==null or location.get("epoch")!=action.get("epoch") or location.get("visit_id")!=action.get("visit_id"):return {"ok":false,"status":"otv_preview_owner_absent"}
		return await SeOTV.run(self,_otv_candidate_view.se_plan,location,action)
	if action.get("command")=="otv.stage_pilot":
		if _otv_candidate_view==null or action.get("verified_otv_stage_pilot")!=true or location.get("epoch")!=action.get("epoch") or location.get("visit_id")!=action.get("visit_id"):return {"ok":false,"status":"otv_preview_owner_absent"}
		var row:Dictionary=action.get("args",{}).get("row",{})
		if row.get("kind")=="FadeOut" and _otv_candidate_view.stage_pilot.has_method("source_row_ready") and _otv_candidate_view.stage_pilot.source_row_ready(location,row):stop_voice()
		elif row.get("task")=="Task950" and row.get("site",{}).get("offset")==13498 and not _otv_candidate_view.stage_pilot.has_method("source_row_ready"):stop_voice()
		return await _otv_candidate_view.stage_pilot.run(location,action.get("args",{}).get("row",{}))
	var replay_pending: bool = _ot_replay_span != null and _ot_replay_span.has_pending()
	var loaded_pending: bool = _ot_loaded_span != null and _ot_loaded_span.has_pending()
	if (_ot_stage_cg_span.has_pending() or replay_pending or loaded_pending) and (action.has("actions") or action.get("command") != "ot.stage_cg_wait"):
		return {"ok":false,"status":"cg_span_foreign_dispatch_while_pending"}
	if action.has("actions"):
		_chapter01_owner_tail={}
		var batch: Array = action.get("actions", [])
		var jobs: Array[Dictionary] = []
		for member: Dictionary in batch:
			var reference := location.duplicate()
			reference["step"] = member.get("id", location.get("step", ""))
			# Start every child before awaiting any completion.
			var job := {"done": false, "receipt": {}}
			_execute_member.call_deferred(reference, member, job, _generation,context_provider)
			jobs.append(job)
		if action.get("join") == "all":
			return await _await_batch(jobs)
		return {"ok": true, "status": "submitted"}

	var command: String = action.get("command", "")
	if command!="ot.chapter01_visual" and not (command=="ot.stage_approx" and not _opening_plan_sha.is_empty() and action.get("whole_upgrade_visit",{}).get("plan_sha256")==_opening_plan_sha) and not source_textbox_action(action) and (action.has("actions") or command.begins_with("stage.") or command.begins_with("background.") or command.begins_with("transition.") or command in ["ot.stage_approx","ot.stage_visual","ot.stage_span","ot.stage_cg_shot","ot.stage_cg_wait","ot.stage_entry","control.service"]):_chapter01_owner_tail={}
	var args: Dictionary = action.get("args", {})
	if command=="ot.gallery_replay_prefix":
		if not args.get("state") is Dictionary or not context_provider is Callable or args.get("operation_id")!=action.get("operation_id") or location.get("source")!="OT" or location.get("scene")!=args.state.get("ot",{}).get("replay_context",{}).get("scene") or location.get("epoch")!=action.get("epoch") or location.get("visit_id")!=action.get("visit_id"):
			return {"ok":false,"status":"source_replay_prefix_dispatch_invalid"}
		var receipt:Dictionary=await _gallery_prefix.execute(self,args.state,location.epoch,location.visit_id,context_provider)
		receipt["operation_id"]=action.operation_id
		return receipt
	var media: Variant = action.get("media", {})
	var wanted: Dictionary = media if media is Dictionary else {}
	var native := bool(action.get("native_dispatched", args.get("native_dispatched", false)))
	if (command == "text.arm_speaker_voice" and location.get("source") == "OTR"
			and location.get("scene") == "s03c_01d2.tob" and location.get("step") == "native-2077"
			and args.get("execution_line_id") == "site-line-2140" and args.get("pending_voice_only", false)):
		native = true
	var when: Variant = action.get("when")
	if when is Dictionary and not when.is_empty() and not native and not args.get("condition_satisfied", false):
		return {"ok": false, "status": "condition_unverified", "reason": command}
	if not native and command in ["stage.fade", "audio.se_play"] \
			and preload("res://formal/ot_legacy_fade_guard.gd").retain(location, action):
		return {"ok":true, "status":"ot_retained_original_pulse_timing" if command == "stage.fade" else "ot_retained_original_se_timing"}
	if not native and command in ["stage.sprite_show", "stage.sprite_z", "stage.sprite_remove", "stage.sprite_move"] \
			and preload("res://formal/ot_legacy_actor_guard.gd").retain(location, action, _stage, _catalog):
		return {"ok":true, "status":"ot_retained_original_actor_page"}
	match command:
		OTASharedVoice.COMMAND:
			return OTASharedVoice.present(self, location, action)
		"ota.service.voice_stop":
			return OTAServicePresentation.voice_stop(self, location, action)
		"ota.service.staff_bgm":
			return OTAServicePresentation.staff_bgm(self, location, action)
		"ota.service.notice":
			if not _open_notice_device():
				return {"ok":false,"status":"original_renderer_unavailable"}
			return await _ota_notice.run(self, location, action)
		"ota.chapter_eyecatch":
			return await _ota_stage().run_common_eyecatch(location, action, _catalog)
		"ota.chapter_visual":
			return await _ota_stage().apply(location, action, _catalog)
		OTNativeEye.COMMAND:
			if _chapter_eyecatch == null:
				_chapter_eyecatch = ChapterEyeCatch.new(_stage)
			return await _chapter_eyecatch.play_bound_parent(location, action, _catalog)
		"ot.chapter01_eyecatch":
			if _chapter_eyecatch == null:
				_chapter_eyecatch = ChapterEyeCatch.new(_stage)
			return await _chapter_eyecatch.play(location, action, _catalog)
		"ot.stage_approx":
			var program=_whole_program_for(location,action)
			if program==null:return {"ok":true,"status":"ot_stage_approx_fallback","reason":"whole_upgrade_actual_admission_unbound","program_id":action.get("id","")}
			var approved: Dictionary
			if action.has("ot_recall_visit"):
				approved = ReplayPictures.resolve_body(location, action, _catalog, program, _gallery_prefix)
			else:
				approved = program.resolve(location,action,_catalog)
			if approved.status != "ot_approx_program_admitted":
				return _ot_branch_gate.resolve(location,action,approved,_stage,_catalog)
			if approved.row.id=="ot-approx:s03c_04b.sob:51536" and approved.row.get("source_suffix_scope",{}).get("role")=="seed":
				if not Source04B.tail_owner_matches(self,action.get("source_04b_tail_owner",{}),location):
					return {"ok":true,"status":"ot_stage_approx_fallback","program_id":approved.row.id,"reason":"ot_04b_actual_reconciliation_owner_missing"}
			var ui_ops:Array=approved.row.operations.filter(func(op:Dictionary)->bool:return op.method=="ui_textbox")
			if not ui_ops.is_empty():
				if ui_ops.size()!=1 or approved.row.operations.size()!=1:
					return {"ok":true,"status":"ot_stage_approx_fallback","reason":"mixed_ui_stage_program_unproved"}
				var ui:Dictionary=ui_ops[0].args
				if ui.get("helper")!=approved.row.origin_site.get("callee") or ui.get("raw_stack")!=approved.row.get("raw_stack"):
					return {"ok":true,"status":"ot_stage_approx_fallback","reason":"ui_source_stack_pin_mismatch"}
				var receipt:Dictionary=await _source_ui.run(self,int(ui.helper),ui.raw_stack,action.get("source_flags",{}),context_provider)
				if not receipt.ok:return {"ok":true,"status":"ot_stage_approx_fallback","reason":receipt.status}
				receipt["status"]="ot_stage_approx_complete"
				return receipt
			var loc:Dictionary=_source_effect_location(location,context_provider)
			if action.has("age_visual_pair"):loc["age_visual_pair"]=action.age_visual_pair
			if program==_opening_program and not _opening_started:loc["chapter01_visible_only_admission"]=true
			if program==_inherited_program and not _inherited_started and not _inherited_handoff.get("live_contract",{}).is_empty():
				loc["source_live_inherited_admission"]={"previous":_inherited_handoff.previous.duplicate(true),"serial":_inherited_handoff.serial,"normal_dialogue_return":_inherited_handoff.get("normal_dialogue_return_seen")==true}
			var result: Dictionary = await _stage.apply_ot_approx(approved.row,_catalog,loc,action.get("source_flags",{}))
			if (result.get("status") == "ot_stage_approx_complete" and action.has("whole_upgrade_visit")
					and action.whole_upgrade_visit == _whole_upgrade_admitted and _owns_line_stage(location)):
				_last_owned_log_stage = _whole_upgrade_admitted
			return result
		"ot.stage_cg_shot", "ot.stage_cg_wait":
			var replay: bool = ReplayPictures.is_replay_span(location, action)
			# The normal story and Gallery use the same physical image
			# binding. Keep their admissions, pending jobs and flags separate.
			var bound_story: bool = location.get("source") == "OT" and location.get("scene") == "s01_14k.sob" \
				and action.get("verified_source_cue") == true and not action.has("ot_recall_visit") \
				and action.get("source_flags",{}).get("892") == 0 and action.get("source_flags",{}).get("905") == 0
			if loaded_pending:
				if not bound_story or replay or replay_pending or _ot_stage_cg_span.has_pending():
					return {"ok":false,"status":"cg_span_visit_changed"}
				return await _ot_loaded_span.run(location,action,_stage,_catalog,_ot_stage_capabilities)
			if bound_story and command == "ot.stage_cg_shot" and not replay and not replay_pending \
					and not _ot_stage_cg_span.has_pending() and _jump_prior_bound():
				_ot_loaded_span = ReplayPictures.ReplaySpan.new(_ot_stage_cg_span,ReplayPictures.REPLAY_BACKGROUNDS)
				return await _ot_loaded_span.run(location,action,_stage,_catalog,_ot_stage_capabilities)
			if (replay_pending and not replay) or (replay and _ot_stage_cg_span.has_pending()):
				return {"ok": false, "status": "cg_span_visit_changed"}
			if replay:
				if command == "ot.stage_cg_shot":
					_ot_replay_span = ReplayPictures.ReplaySpan.new(_ot_stage_cg_span, ReplayPictures.REPLAY_BACKGROUNDS)
				elif not replay_pending:
					return {"ok": false, "status": "cg_span_wait_without_shot"}
				return await _ot_replay_span.run(location, action, _stage, _catalog, _ot_stage_capabilities)
			return await _ot_stage_cg_span.run(location,action,_stage,_catalog,_ot_stage_capabilities)
		"ot.chapter01_visual":
			if location.get("source") != "OT" or location.get("scene") not in ["s01_01a.sob", "s01_02a.sob", "s01_02b.sob"]:
				return {"ok": false, "status": "chapter01_visual_outside_source"}
			if args.has("chapter_pc") and location.get("scene") != "s01_01a.sob":
				return {"ok": false, "status": "chapter01_opening_outside_source"}
			if args.has("chapter_pc"):
				return await _stage.apply_chapter01(args, _catalog)
			if args.get("op")=="noise":
				# Exact legacy chapter01 source sites only: +72460 owns H9
				# option [0,6] after stopping prior selected noise task.
				var site:Dictionary=action.get("origin",{}).get("site",{})
				var offset:Variant=site.get("offset")
				var expected:Dictionary={3352:128,3900:96,4352:64,4804:32,5256:16}
				var gate:Variant=args.get("source_gate")
				if location.get("scene")!="s01_02a.sob" or action.get("verified_source_cue")!=true or action.get("origin",{}).get("system")!="original_source" or site.get("coordinate")!="SOB_CODE" or site.get("callee")!=72460 or not (offset is int or (offset is float and is_finite(offset) and floor(offset)==offset)) or not expected.has(int(offset)) or action.get("id")!="chapter01.visual:s01_02a.sob:"+str(int(offset)) or location.get("step")!=action.id or args.get("amount")!=expected[int(offset)] or not gate is Dictionary or gate.get("flag")!=905 or gate.get("equals")!=0:
					return {"ok":false,"status":"original_noise_source_option_pin_invalid"}
				var ctx:Dictionary=AudioSE._context(context_provider)
				var fx:Variant=ctx.get("effects_reference",{})
				if not fx is Dictionary or not EffectContext.valid_context(fx):
					return {"ok":false,"status":"original_noise_source_option_unbound"}
				args=args.duplicate(true)
				args["effects_enabled"]=fx.effects_enabled
			var picture_scope:Dictionary={}
			if action.get("verified_source_cue")==true and action.get("origin",{}).get("system")=="original_source":
				picture_scope={"scene":location.scene,"site":action.origin.site}
			var receipt:Dictionary=await _stage.apply_chapter01(args, _catalog, picture_scope)
			_chapter01_observe(location,action,receipt)
			return receipt
		"otr.route_audio":
			return await OtrRouteAudio.execute(_otr_audio_bridge.runtime, self, location, action, context_provider)
		"otr.source_audio":
			return await OtrAudioAdmission.run(_otr_audio_bridge,self,location,action,context_provider)
		"otr.stage_span":
			return await _otr_stage_span.run(location,action,self,context_provider)
		"ot.stage_span":
			return await _ot_stage_span.run(location, action, _stage, _catalog, _ot_stage_capabilities)
		"ot.stage_entry":
			var entry_result: Dictionary = _ot_stage_entry.resolve(location, action, _stage, _catalog)
			if not entry_result.ok and action.get("optional_stage_route") == true and not Pictures.is_picture_failure(entry_result):
				return {"ok":true,"status":"ot_stage_entry_fallback","reason":entry_result.status}
			return entry_result
		"ot.stage_visual":
			var scope: Dictionary = _ot_stage_capabilities.resolve(location, action, _catalog)
			if not scope.ok:
				return scope
			return await _stage.apply_ot_visual(args, _catalog, scope.bindings, location)
		"video.play", "movie.play", "movie.start":
			return await _play_movie(location, action, wanted, native)
		"control.service":
			return await _play_service(location, action, context_provider)
		"flow.donor_tail":
			return await _play_donor_tail(location, action)
		"text.arm_speaker_voice":
			var resource: Dictionary = args.get("resources", [{}])[0]
			var row: Dictionary = _catalog.find(location, resource, "audio", true)
			_armed_voice = {
				"step": args.get("execution_line_id", ""), "source": location.get("source"),
				"scene": location.get("scene"), "path": _main_file(row),
			}
			if _armed_voice.path.is_empty():
				_issue(location, resource, "voice", row.get("reason", "voice_not_ready"))
			return {"ok": true, "status": "armed"}
		"audio.ot_source_bgm":
			return await AudioOT.run(self, location, action)
		"audio.ota_11_1a_bgm":
			return await OTA11Audio.run(self, location, action)
		"audio.ota_chapter":
			return await OTAFullAudio.run(self, location, action)
		"audio.ot_source_se":
			var ctx:Dictionary=AudioSE._context(context_provider)
			if ctx.get("reference_mode")!="reference_approximate":return {"ok":false,"status":"reference_se_context_missing"}
			if args.has("reference_media_sha256") and not args.get("original_missing",false) and ctx.get("sound_enabled")==true and int(ctx.get("G905",0))==0:
				var physical:String=_catalog.physical_path(str(args.get("path","")))
				if physical.is_empty() or FastArchive.get_sha256(physical)!=args.reference_media_sha256:return {"ok":false,"status":"reference_se_media_changed"}
			return await AudioSE.run(self,location,action,context_provider)
		"audio.ot_reference_g850_reserve":
			return _reference_g850.reserve(self,location,action,AudioSE._context(context_provider))
		"audio.bgm_play", "audio.se_play", "audio.voice_play":
			# Keep this parent step for opening admission and handoff. Its legacy
			# default is unrelated to the poem and would resume between movies.
			if (command == "audio.bgm_play" and location.get("source") == "OT"
					and location.get("scene") == "s00_00.sob" and location.get("step") == "g08:ot_s00_00:bgm[0]"
					and action.get("id") == location.step and args.get("basis") == "deployed_scene_default"
					and action.get("priority") == "production_fallback"):
				return {"ok": true, "status": "opening_default_omitted"}
			if not OS.get_environment("NP_R01_PAIR_INPUT").is_empty() and NPPairTrial.owns(location, command):
				return NPPairTrial.start(self)
			if command=="audio.bgm_play"and location.get("source")=="OTR"and location.get("scene")=="s03c_06a.tob"and action.get("id")=="g08:otr_s03c_06a:bgm[0]":
				var deferred:Dictionary=_otr_06a_haze_preview.defer_exact_legacy_bgm(self,location,action,wanted,native,context_provider)
				if not deferred.is_empty():return deferred
			if command in ["audio.se_play", "audio.bgm_play"] and action.has("otr_stock_audio_scope") \
					and action.get("id") != "g08:otr_s03c_06a:stage[1]":
				var source_sound := await OtrAudioAdmission.run_stock(_otr_audio_bridge, self, location, action, context_provider)
				if not source_sound.is_empty():
					return source_sound
			if location.get("source")=="OTR" and command in ["audio.bgm_play","audio.se_play"]:OtrAudioAdmission.legacy_handoff(_otr_audio_bridge,self,"bgm" if command=="audio.bgm_play"else "se")
			var actual_audio:Dictionary=await _play_audio(location, action, wanted, native)
			if action.get("id")=="g08:otr_s03c_06a:stage[1]" and location.get("source")=="OTR"and location.get("scene")=="s03c_06a.tob":
				var hz:Dictionary=await _otr_06a_haze_preview.run_exit_after_actual_se(self,location,action,actual_audio,context_provider)
				if not hz.is_empty():actual_audio["otr_06a_haze_target_exit"]=hz
			return actual_audio
		"audio.bgm_stop", "audio.se_stop", "audio.voice_stop":
			if location.get("source")=="OTR"and command in ["audio.bgm_stop","audio.se_stop"]:OtrAudioAdmission.legacy_handoff(_otr_audio_bridge,self,"bgm" if command=="audio.bgm_stop"else "se")
			_stop_group(command.get_slice(".", 1).get_slice("_", 0), args)
			return {"ok": true, "status": "stopped"}
		"transition.wait":
			await _stage.wait_transition()
			return {"ok": true, "status": "complete"}
		"wait", "stage.wait":
			await _wait(float(args.get("duration_ms", 0)) / 1000.0)
			return {"ok": true, "status": "complete"}
		"stage.background", "background.draw", "background.prepare", "stage.sprite_show", "stage.layer_show", "stage.cutin":
			if command == "stage.sprite_show":
				var retained := OtExistingPortrait.retained(location, action, _stage, _catalog)
				if not retained.is_empty():
					return retained
			var haze_entry_audio_fallback:Dictionary={}
			if command=="stage.background" and action.get("id")=="g08:otr_s03c_06a:stage[0]"and location.get("source")=="OTR"and location.get("scene")=="s03c_06a.tob":
				var hz:Dictionary=await _otr_06a_haze_preview.run_entry(self,location,action,context_provider)
				var source_audio:Dictionary=await _otr_06a_haze_preview.finish_entry_audio(self,location,action,hz,context_provider)
				if hz.get("applied")==true:
					hz["otr_06a_entry_audio"]=source_audio
					return hz
				if not source_audio.is_empty():haze_entry_audio_fallback=source_audio
			if command == "stage.background" and _ot_stage_carry.can_retain(location, action, _stage):
				return {"ok":true,"status":"ot_stage_carry_retained"}
			var row: Dictionary = _catalog.find(location, wanted, "image", native)
			if command == "stage.background" and not native and OtLegacyBackground.keep_source_page(location, action, row, _stage):
				return {"ok": true, "status": "ot_stage_carry_retained"}
			var asset: Dictionary = _catalog.descriptor(row)
			if action.has("ot_recall_visit"):
				asset = ReplayPictures.recover_background(location, action, row, _catalog, asset)
			var target_preview:Dictionary={}
			var target_background:Dictionary={}
			if command=="stage.background"and location.get("source")=="OTR":
				target_background=await _otr_target_background_preview.run(self,location,action,context_provider,otr_target_previous_overlap or otr_background_previous_overlap or haze_previous_overlap)
				if target_background.get("applied")==true:return target_background
			if command=="stage.sprite_show" and location.get("source")=="OTR":
				target_preview=await _otr_actor_target_preview.run(self,location,action,asset,context_provider,otr_target_previous_overlap or otr_background_previous_overlap or haze_previous_overlap)
				if target_preview.get("applied")==true:return target_preview
			var result: Dictionary = await _stage.apply(command, args, asset, _catalog, action.get("wait") == "complete", ("OT" if location.get("source") is String and location.source == "OT" else ""))
			if target_preview.has("reason"):result["otr_target_preview_fallback"]=target_preview.reason
			if not haze_entry_audio_fallback.is_empty():result["otr_06a_entry_audio_fallback"]=haze_entry_audio_fallback
			if target_background.has("reason"):result["otr_target_background_preview_fallback"]=target_background.reason
			if not result.ok:
				_issue(location, wanted, "image", row.get("reason", result.status))
				var unavailable:Dictionary={"ok":true,"status":"visual_unavailable","reason":row.get("reason",result.status)}
				if not haze_entry_audio_fallback.is_empty():unavailable["otr_06a_entry_audio_fallback"]=haze_entry_audio_fallback
				if target_preview.has("reason"):unavailable["otr_target_preview_fallback"]=target_preview.reason
				if target_background.has("reason"):unavailable["otr_target_background_preview_fallback"]=target_background.reason
				return unavailable
			if command in ["stage.background", "background.draw"] and result.get("status") != "retained":
				_finish_ota_handoff(location)
			return result
		"stage.sprite_place", "stage.sprite_move", "stage.sprite_z", "stage.sprite_remove", "stage.layer_remove", "stage.fade", "transition.cross":
			if command == "stage.fade" and OtLegacyBackground.keep_source_page(location, action, {}, _stage):
				return {"ok": true, "status": "ot_stage_carry_retained"}
			var result: Dictionary = await _stage.apply(command, args, {}, _catalog, action.get("wait") == "complete", ("OT" if location.get("source") is String and location.source == "OT" else ""))
			if command == "transition.cross" and result.ok:
				_finish_ota_handoff(location)
			return result
	return {"ok": false, "status": "unsupported_action", "reason": command}


func _execute_member(location: Dictionary, action: Dictionary, job: Dictionary, generation: int,context_provider:Variant={}) -> void:
	if generation != _generation:
		return
	job.receipt = await _execute(location, action,context_provider)
	job.done = true


func _await_batch(jobs: Array[Dictionary]) -> Dictionary:
	var generation := _generation
	var receipts: Array[Dictionary] = []
	for job in jobs:
		while not job.done and generation == _generation:
			await get_tree().process_frame
		if generation != _generation:
			return {"ok": false, "status": "superseded"}
		receipts.append(job.receipt)
		if not job.receipt.get("ok", false):
			return {"ok": false, "status": "parallel_member_failed", "reason": job.receipt}
	return {"ok": true, "status": "complete", "members": receipts}


func mirror_card(reference: Dictionary) -> void:
	# A dialogue backdrop only. Leave the normal reader, pause, replay,
	# auto and skip controls in charge of the real line and its voice.
	if not Rating.Bath.mirror_dialogue(reference):
		if _mirror_card != null:
			_mirror_card.hide()
		return
	if _stage.get("all_ages") != true:
		return
	if _mirror_card == null:
		_mirror_card = TextureRect.new()
		_mirror_card.mouse_filter = MOUSE_FILTER_IGNORE
		_mirror_card.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		_mirror_card.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		_mirror_card.texture = Rating.card_texture()
		add_child(_mirror_card)
		_mirror_card.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
		_mirror_card.hide()
	if not _mirror_card.visible:
		_stage.clear()
		_mirror_card.show()


func show_line(location: Dictionary, line: Dictionary, continue_voice := true) -> void:
	if not NpLegacyA06.in_scene(location) or line.has("np_line"):
		_stage.retire_np_legacy_wave()
	_voice_payload_owner = {}
	if _otr_front!=null:_otr_front.foreign(location,{})
	if _otr_aya06 != null:
		_otr_aya06.foreign(location, self)
	if location.get("source") == "NP" and line.has("np_line"):
		return
	_otr_06a_haze_preview.on_line(location)
	_otr_target_background_preview.on_line(location)
	_otr_actor_target_preview.on_line(location)
	if AudioOT.is_chapter_voice(location, line):
		AudioOT.show_chapter_voice(self, location, line, continue_voice)
		return
	AudioOT.restore_chapter_voice(self, {})
	_voice_path = ""
	var voice: Variant = line.get("voice")
	var wanted: Dictionary = voice if voice is Dictionary else {}
	var request: Variant = line.get("voice_request")
	var gate: Variant = line.get("voice_gate")
	var arm: Dictionary = _armed_voice
	_armed_voice = {}
	if line.get("voice_allowed", true) == false:
		if not continue_voice:
			stop_voice()
		return
	if not arm.is_empty() and arm.step == location.get("step") and arm.source == location.get("source") and arm.scene == location.get("scene"):
		_voice_path = arm.path
		_voice_payload_owner = arm.get("audio_payload_owner", {})
	elif gate is Dictionary and gate.has("arm"):
		_issue(location, wanted, "voice", "voice_arm_not_dispatched", request)
	elif not wanted.is_empty() or (request != null and not str(request).is_empty()):
		# The already-admitted line key may carry an original row alongside a product path.
		var row: Dictionary = _catalog.find(location, wanted, "audio")
		_voice_path = _main_file(row)
		if _voice_path.is_empty():
			_issue(location, wanted, "voice", row.get("reason", "voice_not_ready"), request)
	if not _voice_path.is_empty():
		replay_voice()
		OTAFullAudio.mark_page_voice(self, location)
	elif not continue_voice:
		stop_voice()


func has_current_voice() -> bool:
	return not _voice_path.is_empty() and not _muted


func np_r10_can_retire_page(location: Dictionary, original: Dictionary, page: Dictionary) -> bool:
	if location.get("source") != "NP":
		return true
	# The original page process consumes a fresh manual edge after glyph completion.
	if page.get("retirement_input", "") == "manual":
		return true
	var allow_fast: bool = page.get("c210", true) == true
	if allow_fast and page.get("fast_input", false) == true:
		return true
	# Original IPL sets both speeds to 15, only the read page display is instant.
	var interval := float(page.get("effective_interval", 128 - 15))
	var instant: bool = page.get("effective_instant", page.get("seen", false)) == true
	var smooth: bool = int(page.get("source_word104", 1)) != 0 and interval < 128.0 and not instant
	var waits: bool = smooth or not allow_fast or page.get("script_forced", false) == true \
			or page.get("pref_wait", false) == true
	if not waits:
		return true
	# The source gives the carried deadline priority over a recent request.
	if page.get("carry", false) == true:
		return float(_np_r10.voice_status(-1).get("remaining_ms", 0.0)) <= 0.0
	var use: Variant = original.get("voice_setup_use_id")
	if use == null or original.get("voice_policy") != "use_preceding_source_request_result":
		return true
	return float(_np_r10.voice_status(int(use)).get("deadline_remaining_ms", 0.0)) <= 0.0


func np_r10_voice_active() -> bool:
	return _np_stage!=null and _np_stage.voice_status(-1).get("active", false) == true


func np_r10_present_page(location: Dictionary, original: Dictionary) -> Dictionary:
	return _np_r10.present_page(location, original)


func np_r10_set_message_visible(visible_value: bool) -> void:
	_np_r10.set_message_visible(visible_value)


func np_r10_owns_input() -> bool:
	return _np_stage != null and _np_stage.owns_input()


func np_r10_input(event: InputEvent) -> bool:
	return _np_stage != null and _np_stage.source_input(event)


func np_r10_request_driver_cancel(ticket: Dictionary, signal_record: Dictionary) -> bool:
	return _np_stage != null and _np_stage.request_driver_cancel(ticket, signal_record)


func chapter_eyecatch_state() -> Dictionary:
	return _chapter_eyecatch.current_state() if _chapter_eyecatch != null else {}


func _ota_stage() -> RefCounted:
	if _ota_original_stage == null:
		_ota_original_stage = load(OTA_STAGE_SCRIPT).new(_stage)
		_ota_original_stage.set_paused(_paused or _muted)
		_ota_original_stage.set_effects_enabled(_ota_effects_enabled)
	return _ota_original_stage


func set_ota_effects_enabled(enabled: bool) -> void:
	_ota_effects_enabled = enabled
	if _ota_original_stage != null:
		_ota_original_stage.set_effects_enabled(enabled)


func _finish_ota_handoff(location: Dictionary) -> void:
	if _ota_original_stage != null and (location.get("source") != "OTA" or (not OTACompiled.owns(location)
			and location.get("scene") not in ["11_1a", "11_1b", "11_2a"])):
		_ota_original_stage.leave()


func _input(event: InputEvent) -> void:
	if request_story_action_input(event):
		get_viewport().set_input_as_handled()


func clear_ota_input() -> void:
	if _ota_original_stage != null:
		_ota_original_stage.clear_input()
	if _ota_notice != null:
		_ota_notice.clear_input()


func request_story_action_input(event: InputEvent) -> bool:
	if _otr_aya06 != null and _otr_aya06.request_input(event):
		return true
	if _ota_original_stage != null and _ota_original_stage.request_input(event):
		return true
	return _chapter_eyecatch != null and _chapter_eyecatch.request_input(event)


func ota_notice_active() -> bool:
	return _ota_notice != null and _ota_notice.active()


func request_ota_notice_input(event: InputEvent) -> void:
	if ota_notice_active():
		_ota_notice.request_input(event)


func request_ota_staff_input(event: InputEvent) -> bool:
	return _ota_staff != null and OTAServicePresentation.staff_input(_ota_staff, event)


func request_ota_movie_input(event: InputEvent) -> bool:
	return _movie != null and OTAServicePresentation.movie_input(_movie, event)


func chapter_voice_playing() -> bool:
	var player: AudioStreamPlayer = _audio.get("voice")
	return not _muted and not _audio_suspended and is_instance_valid(player) and player.stream != null \
		and (player.playing or int(player.get_meta("start_frame", -1)) == Engine.get_process_frames())


func replay_voice() -> void:
	if AudioOT.replay_chapter_voice(self):
		return
	if has_current_voice():
		_start_sound("voice", _voice_path, false, 0.0, 0.0, false, _voice_payload_owner)


func stop_voice() -> void:
	_stop_sound("voice")


func _play_audio(location: Dictionary, action: Dictionary, wanted: Dictionary, native: bool) -> Dictionary:
	var args: Dictionary = action.get("args", {})
	var group: String = action.command.get_slice(".", 1).get_slice("_", 0)
	var row: Dictionary = _catalog.find(location, wanted, "audio", native)
	var path := _main_file(row)
	if path.is_empty():
		_issue(location, wanted, group, row.get("reason", "audio_not_ready"))
		return {"ok": true, "status": "audio_unavailable"}
	if _muted:
		return {"ok": true, "status": "muted"}
	var channel := _channel(group, args)
	var existing: AudioStreamPlayer = _audio.get(channel)
	if not args.get("restart_same", group != "bgm") and existing != null and existing.playing and _audio_paths.get(channel) == path:
		return {"ok": true, "status": "retained"}
	var player := _start_sound(channel, path, args.get("loop", group == "bgm"), 0.0, _volume(args))
	if player == null:
		_issue(location, wanted, group, "audio_decode_failed")
		return {"ok": true, "status": "audio_unavailable"}
	if action.get("wait") == "complete":
		var generation := _generation
		while is_instance_valid(player) and player.playing and generation == _generation and _audio.get(channel) == player:
			await get_tree().process_frame
		return {"ok": generation == _generation, "status": "complete" if generation == _generation else "superseded"}
	return {"ok": true, "status": "submitted"}


func _channel(group: String, args: Dictionary) -> String:
	if group == "se":
		return "se:" + str(args.get("channel", args.get("slot", 0)))
	return group


func _start_sound(channel: String, path: String, loop: bool, offset: float, volume_db: float,
		deferred_resume := false, payload_owner: Dictionary = {}, portrait_check := Callable()) -> AudioStreamPlayer:
	if _muted:
		return null
	var payload: Dictionary = _catalog.payload_part(path, payload_owner) if not payload_owner.is_empty() else {}
	var stream: AudioStream = _catalog.payload_stream(payload) if not payload.is_empty() else _catalog.audio(path)
	if stream == null:
		return null
	if stream is AudioStreamOggVorbis:
		stream.loop = loop
	elif stream is AudioStreamWAV:
		stream.loop_mode = AudioStreamWAV.LOOP_FORWARD if loop else AudioStreamWAV.LOOP_DISABLED
	_stop_sound(channel)
	var player := AudioStreamPlayer.new()
	if channel == "voice":
		player.bus = "FormalVoice"
	elif channel == "bgm" or channel.begins_with("bgm:"):
		player.bus = "FormalMusic"
		if Engine.has_meta(&"wingless_movie_recording"):
			player.set_meta("j1_story_music", channel)
	elif channel in ["otr:bgm", "otr:bgm:out"]:
		if Engine.has_meta(&"wingless_movie_recording"):
			player.set_meta("j1_story_music", channel)
		else:
			player.bus = "FormalMusic"
	elif channel.begins_with("otr:se:") and not Engine.has_meta(&"wingless_movie_recording"):
		player.bus = "FormalEffect"
	elif channel.begins_with("se:"):
		player.bus = "FormalEffect"
	player.stream = stream
	player.volume_db = volume_db
	player.set_meta("loop", loop)
	if not payload.is_empty():
		player.set_meta("audio_payload_part", payload)
	player.set_meta("start_frame", Engine.get_process_frames())
	player.set_meta("start_offset", offset)
	add_child(player)
	_audio[channel] = player
	_audio_paths[channel] = path
	if _audio_suspended:
		player.set_meta("play_on_resume", offset)
		_parked_sounds[channel] = _sound_receipt(channel, player, offset)
	elif portrait_check.is_valid() and channel == "voice" and not deferred_resume:
		_portrait_voice = {"player":player.get_instance_id(), "stream":stream.get_instance_id(), "path":path,
			"offset":offset, "generation":_generation, "check":portrait_check}
		_queue_portrait_voice()
	elif deferred_resume:
		_resume_after_bookmark.call_deferred(channel,player,offset)
	else:
		player.play(offset)
	if not loop:
		player.finished.connect(_retire_sound.bind(channel, player), CONNECT_ONE_SHOT)
	return player


# A restore can install sound before the accepted line rebinds its actors.
# Keep the existing player and exact bookmark offset until that one frame.
func _disconnect_portrait_voice() -> void:
	var callback: Callable = _portrait_voice.get("callback", Callable())
	if callback.is_valid() and RenderingServer.frame_post_draw.is_connected(callback):
		RenderingServer.frame_post_draw.disconnect(callback)
	_portrait_voice.erase("callback")


func _forget_portrait_voice() -> void:
	_disconnect_portrait_voice()
	_portrait_voice.clear()


func _portrait_player_matches() -> bool:
	if _portrait_voice.is_empty() or _muted or _portrait_voice.generation != _generation or not is_inside_tree():
		return false
	var player: AudioStreamPlayer = _audio.get("voice")
	return is_instance_valid(player) and not player.is_queued_for_deletion() and not player.playing \
		and player.get_instance_id() == _portrait_voice.player and player.stream != null \
		and player.stream.get_instance_id() == _portrait_voice.stream and _audio_paths.get("voice") == _portrait_voice.path


func _portrait_receipt_valid() -> bool:
	if not _portrait_player_matches():
		return false
	var gate: Callable = _portrait_voice.check
	if not gate.is_valid():
		return false
	var status: int = gate.call()
	return status == -2 or status >= 0


func _pause_portrait_voice(value: bool) -> void:
	# An H12 confirmation may cover a restored page without suspending audio.
	# Always wait out the final cover. Dismissal can synchronously install a new
	# page, so no resume may run inline with a hide or confirmed signal.
	if _portrait_voice.is_empty():
		return
	if value:
		_disconnect_portrait_voice()
	else:
		_queue_portrait_voice()


func _queue_portrait_voice() -> void:
	if _portrait_voice.is_empty() or _audio_suspended or _portrait_voice.has("callback") or _portrait_voice.has("queued"):
		return
	_portrait_voice.queued = true
	_resume_portrait_voice.call_deferred(_portrait_voice.player)


func _resume_portrait_voice(id: int, drawn := false) -> void:
	if _portrait_voice.get("player", 0) != id or (drawn and not _portrait_voice.has("callback")):
		return
	if not drawn:
		_portrait_voice.erase("queued")
	var player: AudioStreamPlayer = _audio.get("voice")
	if not is_instance_valid(player) or player.get_instance_id() != id or player.is_queued_for_deletion() \
			or player.stream == null or player.stream.get_instance_id() != _portrait_voice.stream \
			or _audio_paths.get("voice") != _portrait_voice.path or player.playing:
		_forget_portrait_voice()
		return
	if _audio_suspended:
		_disconnect_portrait_voice()
		return
	var gate: Callable = _portrait_voice.check
	var status: int = gate.call() if gate.is_valid() else -1
	if (status < 0 and status != -2) or _portrait_voice.generation != _generation or _muted or not is_inside_tree():
		_stop_sound("voice")
		return
	if status == -2:
		_disconnect_portrait_voice()
		return
	if status > 0 and not drawn:
		if not _portrait_voice.has("callback"):
			var callback := _resume_portrait_voice.bind(id, true)
			_portrait_voice.callback = callback
			RenderingServer.frame_post_draw.connect(callback, CONNECT_ONE_SHOT)
		return
	var offset: float = _portrait_voice.offset
	_forget_portrait_voice()
	player.set_meta("start_frame", Engine.get_process_frames())
	player.play(offset)


func _resume_after_bookmark(channel: String, player: AudioStreamPlayer, offset: float) -> void:
	if not is_instance_valid(player) or _audio.get(channel) != player:
		return
	if _audio_suspended:
		player.set_meta("play_on_resume", offset)
		_parked_sounds[channel] = _sound_receipt(channel, player, offset)
	else:
		player.play(offset)


func _retire_sound(channel: String, player: AudioStreamPlayer) -> void:
	if AudioSE.retire(self,channel,player):return
	if _audio.get(channel) == player:
		var successor := _bgm_successor if channel == "bgm" else str(player.get_meta("ot_successor", ""))
		var source_fields := AudioOT.snapshot_fields(player, _sound_fades.get(channel))
		source_fields.erase("ot_successor")
		var volume := player.volume_db if not source_fields.is_empty() or player.get_meta("np_r01_pair", false) else 0.0
		_stop_sound(channel)
		if not successor.is_empty():
			var loop := _start_sound(channel, successor, true, 0.0, volume)
			if loop == null:
				push_warning("BGM 后继音轨加载失败 " + successor)
			AudioOT.restore_fields(self, channel, loop, source_fields)


func _stop_sound(channel: String) -> void:
	if channel == "voice" and not _portrait_voice.is_empty():
		_forget_portrait_voice()
	var fade: Tween = _sound_fades.get(channel)
	if fade != null:
		fade.kill()
	_sound_fades.erase(channel)
	var player: AudioStreamPlayer = _audio.get(channel)
	if player != null:
		player.stop()
		player.stream = null
		player.queue_free()
	_audio.erase(channel)
	_audio_paths.erase(channel)
	_parked_sounds.erase(channel)
	if channel == "bgm":
		_bgm_successor = ""


func _stop_group(group: String, args: Dictionary) -> void:
	if group == "se" and args.get("all", false):
		for channel: String in _audio.keys():
			if channel.begins_with("se:"):
				_stop_sound(channel)
	else:
		_stop_sound(_channel(group, args))


func _volume(args: Dictionary) -> float:
	return float(args.get("volume_db", float(args.get("volume_centibels", 0)) / 100.0))


func _main_file(row: Dictionary) -> String:
	return row.get("files", {}).get("main", "")


func _issue(location: Dictionary, wanted: Dictionary, kind: String, reason: String, requested: Variant = null) -> void:
	var issue := {"location": location, "media": wanted, "kind": kind, "reason": reason, "request": requested}
	var key := JSON.stringify(issue)
	if not _has_issues.has(key):
		_has_issues[key] = true
		media_issue.emit(issue)
		if not _muted:
			push_warning("正式演出取件 " + key)


func _identity(action: Dictionary, wanted: Dictionary) -> Dictionary:
	var args: Dictionary = action.get("args", {})
	var result := {
		"asset_key": wanted.get("asset_key", ""),
		"use_id": wanted.get("use_id"),
	}
	for key in ["operation_id", "epoch", "visit_id", "generation"]:
		if action.has(key):
			result[key] = action[key]
		elif args.has(key):
			result[key] = args[key]
	return result


func play_prelude_movie_request(request: Dictionary) -> Dictionary:
	if not PreludeMoviePlay.matches_bridge_request(request) or _catalog == null or _movie == null:
		return {"ok": false, "status": "prelude_movie_bridge_unavailable"}
	if _muted or _prelude_movie_playing or movie_active():
		return {"ok": false, "status": "prelude_movie_bridge_busy"}
	var action: Dictionary = request.action
	var binding: Dictionary = _catalog.movie(request.location, action.media, true)
	var path := _main_file(binding)
	if path != request.expected_path or not PreludeMoviePlay.verified_file(_catalog.physical_path(path)):
		return {"ok": false, "status": "prelude_movie_bridge_exact_file_unavailable"}
	var generation := _generation
	_prelude_movie_playing = true
	_player_skip_allowed = true
	var receipt := await _play_movie(request.location, action, action.media, true)
	if generation != _generation:
		return {"ok": false, "status": "prelude_movie_bridge_superseded"}
	_prelude_movie_playing = false
	_player_skip_allowed = false
	receipt["verified_video_sha256"] = request.video_sha256
	receipt["shared_decoder_inactive"] = not _movie.active()
	return receipt


func _play_movie(location: Dictionary, action: Dictionary, wanted: Dictionary, native: bool) -> Dictionary:
	var row: Dictionary = _catalog.movie(location, wanted, native)
	var path := _main_file(row)
	var identity := _identity(action, wanted)
	var ending_key: String = ""
	if ending_movie.is_valid():
		ending_key=load("res://formal/ui/ending/library.gd").match_cue(location,wanted)
	if path.is_empty() and ending_key.is_empty():
		_issue(location, wanted, "video", row.get("reason", "movie_not_ready"))
		identity.merge({"ok": false, "status": "media_unavailable", "did_start": false, "did_attempt_open": false, "released": true})
		return identity
	if _muted:
		return {"ok": true, "status": "muted"}
	var args: Dictionary = action.get("args", {})
	if args.get("allow_cancel", false) and not args.has("allow_skip"):
		args = args.merged({"allow_skip": true})
	var generation := _generation
	var fence: Dictionary
	var ending: Dictionary
	if (location.get("source") == "OTV" and location.get("scene") == "M09_01"
			and int(args.get("completion_site", -1)) == 147530 and int(wanted.get("use_id", -1)) == 556880):
		var prior := _exact_picture(location, "native-147178", "Task6380:L6980", "CG.cpk::BG_WHITE.png", 85370)
		ending = _exact_picture(location, "native-147592", "Task6400:L6999", "CG.cpk::BG_BLACK.png", 85371)
		if _catalog.texture(prior) == null or _catalog.texture(ending) == null:
			return identity.merged({"ok": false, "status": "misaki_movie_stage_unavailable"})
		fence = {"done": false, "ok": false, "aborted": false}
		if _otv_candidate_view!=null and _otv_candidate_view.active.get("scene")=="M09_01" and _otv_candidate_view.active.get("visit_id")==location.get("visit_id"):
			if not _otv_candidate_view.movie_tail_admit(location,action):
				return identity.merged({"ok":false,"status":"otv_movie_tail_pin_missing"})
			fence["otv_source_location"]=location.duplicate(true)
		_show_movie_underlay.call_deferred(prior, fence, generation)
		_post_movie = true
	var cover_ota_stage: bool = args.get("ota_movieplay") == true and _ota_original_stage != null
	if cover_ota_stage:
		_ota_original_stage.set_covered_by_movie(true)
	_set_sound_movie_pause(true)
	var receipt: Dictionary
	if not ending_key.is_empty():
		receipt=await ending_movie.call(ending_key,args,_movie)
	else:
		receipt=await _movie.play_file(_catalog.physical_path(path), args, row.get("geometry", {}))
	if cover_ota_stage and generation == _generation:
		_ota_original_stage.set_covered_by_movie(false)
	if not fence.is_empty() and generation == _generation:
		if (receipt.get("did_start", false) or receipt.get("abandoned_before_start", false)) and receipt.get("state") in ["ended", "cancelled"]:
			receipt = await _after_misaki_movie(receipt, fence, ending, generation)
		else:
			fence.aborted = true
		if generation == _generation:
			_post_movie = false
			_movie_visibility()
	if generation == _generation:
		_set_sound_movie_pause(false)
	if action.get("command") == "movie.start":
		if receipt.get("state") == "ended":
			receipt["status"] = "natural"
		elif receipt.get("state") == "cancelled":
			receipt["status"] = "allowed_cancel"
	identity.merge(receipt, true)
	return identity


func _exact_picture(location: Dictionary, step: String, site: String, key: String, use: int) -> Dictionary:
	var row: Dictionary = _catalog.find(location.merged({"step": step}, true), {"asset_key": key, "use_id": use}, "image", true)
	if row.get("status") != "staged":
		return {}
	var request := {"source": location.source, "scene": location.scene, "site": site,
		"role": "stage-background", "asset_key": key, "use_id": use}
	var selection: Dictionary = _catalog.picture_selection(request, {"original_site_admitted": true})
	if selection.is_empty() or not _catalog.picture_selection_available(selection):
		return {}
	var asset: Dictionary = _catalog.descriptor(row)
	asset["image_selection_request"] = request
	return asset


func _show_movie_underlay(asset: Dictionary, fence: Dictionary, generation: int) -> void:
	if fence.has("otv_source_location"):
		if generation != _generation or fence.aborted:return
		var white:Dictionary=await _otv_candidate_view.stage_pilot.movie_white(fence.otv_source_location,func():return generation==_generation and not fence.aborted)
		if generation != _generation or fence.aborted:return
		fence.ok=white.ok;fence.done=true
		return
	await _wait(0.5)
	if generation != _generation or fence.aborted:
		return
	var drawn: Dictionary = await _stage.apply("stage.background", {}, asset, _catalog, false)
	fence.ok = drawn.ok
	fence.done = true


func _after_misaki_movie(receipt: Dictionary, fence: Dictionary, ending: Dictionary, generation: int) -> Dictionary:
	while not fence.done and generation == _generation:
		await get_tree().process_frame
	if generation != _generation:
		return {"ok": false, "status": "superseded"}
	if not fence.ok:
		return {"ok": false, "status": "misaki_movie_underlay_failed"}
	if fence.has("otv_source_location"):
		var black_source:Dictionary=await _otv_candidate_view.stage_pilot.movie_black(fence.otv_source_location,receipt)
		if not black_source.ok:return black_source
		return receipt.merged({"completion_site":147530,"post_movie_site":147592,"otv_source_movie_tail_completed":true})
	var prepared: Dictionary = await _stage.apply("background.prepare", {}, ending, _catalog, false)
	if not prepared.ok:
		return {"ok": false, "status": "misaki_movie_return_failed"}
	var black: Dictionary = await _stage.apply("transition.cross", {"duration_ms": 2000}, {}, _catalog, true)
	if not black.ok:
		return {"ok": false, "status": "misaki_movie_return_failed"}
	return receipt.merged({"completion_site": 147530, "post_movie_site": 147592})


func ot_post_choice_admission(location:Dictionary,context_provider:Variant)->Dictionary:
	return _stage.ot_post_choice_admission(_source_effect_location(location,context_provider))

func _play_service(location: Dictionary, action: Dictionary, context_provider:Variant={}) -> Dictionary:
	var args: Dictionary = action.get("args", {})
	var service: String = args.get("service", "")
	var identity := _identity(action, {})
	if service=="ot-opening-page-custody":
		if _muted or (_movie!=null and _movie.active()):
			return identity.merged(OpeningPageCustody._fallback("opening_custody_presenter_not_released"),true)
		return identity.merged(OpeningPageCustody.install(_stage,_catalog,location,args),true)
	if service == "ota-native-staff-roll":
		return await OTAServicePresentation.staff(self, _ota_staff, location, action)
	if (service in ["ot-credits", "otr-credits"] and args.get("credits_presentation") == "subtitled_mp4"
			and args.get("adapter_id") in ["same_character_subtitled_ed", "same_character_japanese_ed"]):
		return await _play_adapted_credits(location, action, service)
	if service == "otr-01d-handoff":
		stop_voice()
		_voice_path = ""
		_armed_voice = {}
		_stage.settle_transition()
		identity.merge({"ok": true, "status": "ended", "state": "ended", "did_start": true, "released": true})
		return identity
	if service == "ot-post-choice-background-wait":
		if location.get("source")!="OT" or location.get("scene")!="s01_02c.sob" or location.get("step")!="native-choice-15612" or args.get("source_pc")!=15928 or args.get("callee")!=71288 or args.get("row") not in [0,1] or args.get("raw_stack")!=[0,1]:
			return identity.merged({"ok":false,"status":"ot_post_choice_source_pin_invalid"})
		var generation:=_generation
		var live_location:=_source_effect_location(location,context_provider)
		var admitted:Dictionary=args.get("post_choice_admission",{})
		if admitted.is_empty() or admitted!=_stage.ot_post_choice_admission(live_location):
			# No wait started; the former baseline selection remains valid.
			return identity.merged({"ok":true,"status":"ot_post_choice_wait_baseline_unadmitted","state":"not_started","did_start":false,"released":true,"source_wait_completed":false,"source_pc":15928,"row":args.row})
		var receipt:Dictionary=await _stage.await_ot_post_choice_background(_catalog,live_location,args.get("source_flags",{}),admitted)
		if generation!=_generation:return identity.merged({"ok":false,"status":"superseded"})
		if not receipt.get("ok",false):return identity.merged(receipt,true)
		return identity.merged({"ok":true,"status":"ot_post_choice_wait_complete","state":"ended","did_start":true,"released":true,"source_pc":15928,"row":args.row,"effect_receipt":receipt.status})
	if service == "ot-gallery-replay-return":
		# Actual separate Gallery cleanup projection. Never enter normal GameReset/title.
		if args.get("source")!="OT" or args.get("parent_resume")!=1364 or args.get("main_G910_test")!=1376 or args.get("main_cleanup")!=1428 or args.get("gallery_entry")!=932:
			return identity.merged({"ok":false,"status":"ot_gallery_return_unbound"})
		if args.get("stop_voice_slot5")==true:stop_voice()
		clear_presentation(true)
		return identity.merged({"ok":true,"status":"ended","state":"ended","did_start":true,"released":true,"reference_gallery_cleanup":true})
	if service == "ot-main-reset":
		var generation := _generation
		var fade: Dictionary = args.get("fade", {})
		if not fade.is_empty():
			var fade_receipt:Dictionary=await _stage.apply("stage.fade", {"direction": "out", "duration_ms": int(fade.get("duration_ms", 0))}, {}, _catalog, true)
			if not fade_receipt.get("ok",false):
				return identity.merged({"ok":false,"status":"ot_source_return_fade_unsettled"})
		if generation != _generation:
			return identity.merged({"ok": false, "status": "superseded"})
		_stage.clear()
		for channel: String in _audio.keys():
			_stop_sound(channel)
		_voice_path = ""
		_armed_voice = {}
		identity.merge({"ok": true, "status": "ended", "state": "ended", "did_start": true, "released": true})
		return identity
	var program: Dictionary = _catalog.service(service, args.get("scene", location.get("scene", "")))
	# The installed direct opening service remains available. A fresh normal
	# S00_00 H352 can use the separately pinned r17 source program.
	if service == "ot-animated-opening" and location.get("source") == "OT" \
			and location.get("scene") == "s00_00.sob" and args.get("source") == "OT" \
			and args.get("scene") == "op.sob" and args.get("call") == 668 \
			and args.get("visit_id") == "1" and args.get("epoch") is String \
			and args.get("source_opening_fresh_epoch") == args.get("epoch"):
		var source_opening: Dictionary = _catalog.fresh_ot_opening_service()
		if not source_opening.is_empty():
			program = source_opening
	if service=="otr-credits" and program.get("schema")=="wingless-otr-sr05-native-credits/1":
		if _muted:return identity.merged({"ok":false,"status":"muted","released":true})
		var sr05_generation:=_generation
		_set_sound_movie_pause(true)
		_native_credits=true
		var sr05_receipt:Dictionary=await _movie.play_otr_sr05(program,args,_catalog,location)
		if sr05_generation==_generation:
			_native_credits=false
			_reconcile_service_audio(service,sr05_receipt)
		return identity.merged(sr05_receipt,true)
	if service == "otr-04b-reconcile":
		if location.get("source")=="OTR":return await _play_r04b1_public_reconciliation(program,identity,args,location)
		if program.get("schema")=="wingless-ot-04b-source-reconciliation/1" and program.get("source_sha256")==Source04B.SOURCE_SHA and program.get("source_04b_additive_pin")==Catalog.OT_04B_RECONCILIATION_SHA:
			return await Source04B.run(self,program,identity,args,location,context_provider)
		return await _play_reconciliation(program, identity)
	if R_OPENING_SITES.has(service):
		var sites: Dictionary = R_OPENING_SITES[service]
		if (args.get("fresh") != true or args.get("source") != "OTR" or args.get("scene") != sites.scene
				or int(args.get("native_entry_at", -1)) != sites.entry):
			return identity.merged({"ok": false, "status": "otr_original_opening_gate_unavailable"})
		if service == Zz04.SERVICE and not Zz04.service_is_bound(location, args):
			return identity.merged({"ok": false, "status": "otr_zz04_original_opening_unproved"})
		return await _play_r_opening(program, identity, sites, service == Zz04.SERVICE)
	if service == "otr-23a-close":
		return await _close_r23a(args, identity)
	if service == "ota-story-credits" and program.has("original_program"):
		if _muted:
			return {"ok": true, "status": "muted"}
		return await _play_staff_credits(program.original_program, identity)
	if service == "ot-credits" and program.has("original_program") and not program.has("steps"):
		if _credits == null:
			return identity.merged({"ok": false, "status": "credits_renderer_unavailable"})
		if _muted:
			return {"ok": true, "status": "muted"}
		return await _play_layered_credits(program, args, identity)
	if service=="ot-animated-opening" and program.get("schema")=="wingless-ot-opening-source-candidate/1" and program.get("source_sha256")=="55deed6d868e0dc4064da2956e089b95fc76c0bfd9c1b3abe3ef0de6f07fd444":
		if _muted:
			return {"ok":true,"status":"muted"}
		var opening_generation:=_generation
		var provider:Variant=null
		if context_provider is Callable and context_provider.is_valid():
			var current:Variant=context_provider.call()
			if current is Dictionary and not current.is_empty():provider=context_provider
		var source_observer=OpeningObserver.new(provider,_opening_explicit_reference_settings)
		var observe:Callable=_opening_native_observer if _opening_native_observer.is_valid() else source_observer.observe
		_set_sound_movie_pause(true)
		var opening_receipt:Dictionary=await _movie.play_original_opening(program,args,_catalog,observe)
		if opening_generation==_generation:
			_reconcile_service_audio(service,opening_receipt)
		return identity.merged(opening_receipt,true)
	if program.is_empty() or not program.get("steps") is Array or program.steps.is_empty():
		identity.merge({"ok": false, "status": "service_not_bound", "reason": service, "did_start": false, "released": true})
		return identity
	if _muted:
		return {"ok": true, "status": "muted"}
	if service == "ot-animated-opening" and Pictures.enabled(_catalog):
		if location.get("source") != "OT" or location.get("scene") != "s00_00.sob" \
				or args.get("call") != 668 or args.get("resume") != 696:
			return identity.merged({"ok": false, "status": "ot_legacy_opening_parent_unbound", "released": true})
		var pictures := Pictures.legacy_opening_plan(_catalog, program, _catalog.fresh_ot_opening_service())
		if not pictures.ok:
			return identity.merged(pictures.merged({"released": true}), true)
		program = pictures.plan
	if service == "ot-credits":
		var pictures := Pictures.simple_credits_plan(_catalog, program)
		if not pictures.ok:
			return identity.merged(pictures, true)
		program = pictures.plan
	var generation := _generation
	_set_sound_movie_pause(true)
	_native_credits = service in ["ot-credits", "otr-credits", "np-asuka-ending"]
	var receipt: Dictionary = await _movie.play_sequence(program, args, _catalog)
	if generation == _generation:
		_native_credits = false
		_reconcile_service_audio(service, receipt, location, args)
	identity.merge(receipt, true)
	return identity


func _play_adapted_credits(location: Dictionary, action: Dictionary, service: String) -> Dictionary:
	var args: Dictionary = action.get("args", {})
	var media: Variant = args.get("adapter_media")
	if (not media is Dictionary or not media.has("source") or not media.has("asset_key")
			or not media.has("scene") or not media.has("use_id")):
		return _identity(action, {}).merged({"ok": false, "status": "credits_adapter_unbound"})
	var request := action.merged({"command": "video.play", "args": args.merged({
		"allow_first_escape": true, "skip_inputs": args.get("skip_inputs", ["escape", "confirm", "cancel", "start_edge"]),
	})}, true)
	var generation := _generation
	var receipt: Dictionary = await _play_movie(location, request, media, true)
	if generation == _generation:
		_reconcile_service_audio(service, receipt, location, args)
	receipt["adapter_id"] = args.adapter_id
	return receipt


func _play_staff_credits(program: Dictionary, identity: Dictionary) -> Dictionary:
	var generation := _generation
	_set_sound_movie_pause(true)
	_native_credits = true
	var receipt: Dictionary = await _staff.play(program, _catalog)
	if generation == _generation:
		_native_credits = false
		_reconcile_service_audio("ota-story-credits", receipt)
	return identity.merged(receipt, true)


func _play_layered_credits(program: Dictionary, args: Dictionary, identity: Dictionary) -> Dictionary:
	var generation := _generation
	_set_sound_movie_pause(true)
	_native_credits = true
	var receipt: Dictionary = await _credits.play(program, args, _catalog)
	if generation == _generation:
		_native_credits = false
		_reconcile_service_audio("ot-credits", receipt)
	return identity.merged(receipt, true)


func _reconcile_service_audio(service: String, receipt: Dictionary, location: Dictionary = {},
		args: Dictionary = {}) -> void:
	if receipt.get("ok", false) and (receipt.get("did_start", false) or receipt.get("failure_before_skip","")!="") and service in ["ot-credits", "ota-story-credits", "np-asuka-ending", "otr-credits"]:
		for channel: String in _audio.keys():
			_stop_sound(channel)
		_voice_path = ""
		if service in ["ot-credits", "otr-credits"]:
			_stage.clear()
			_restore_sr04_closing_page(service, receipt, location, args)
	_set_sound_movie_pause(false)


func ot_14a_front_is_current(entry: Dictionary) -> bool:
	if _chapter_eyecatch == null:
		_chapter_eyecatch = ChapterEyeCatch.new(_stage)
	return _chapter_eyecatch.retained_14a_front(entry.get("previous_visit_id", ""))


func _restore_sr04_closing_page(service: String, receipt: Dictionary, location: Dictionary,
		args: Dictionary) -> void:
	if service != "ot-credits" or location.get("source") != "OT" or location.get("scene") != "s04_27a.sob" \
			or location.get("step") != "ot-3195:s04_27a.sob:credits" or args.get("film_id") != "ot.credits.sr_04" \
			or args.get("source") != "OT" or args.get("scene") != "sr_04.sob" \
			or args.get("call") != 20544 or args.get("resume") != 20572 or receipt.get("released") != true \
			or receipt.get("state") not in ["ended", "cancelled"]:
		return
	# Both original SR_04 endings settle on black. The next chapter's G864=0
	# path retains that front page until its own EyeCatch takes ownership.
	var canvas := {"canvas": [800, 600], "rect": [0, 0, 800, 600]}
	if _stage._set_background({"solid_color": 0}, canvas, _catalog):
		receipt["ot_sr04_closing_page"] = {"source": "OT", "child": "sr_04.sob", "parent_resume": 20572}


func _play_reconciliation(program: Dictionary, identity: Dictionary) -> Dictionary:
	var cues: Array = program.get("steps", [])
	if cues.size() != 3:
		return identity.merged({"ok": false, "status": "reconciliation_not_bound"})
	var expected_sites := [50796, 50980, 51052]
	for index in cues.size():
		if int(cues[index].get("site", -1)) != expected_sites[index]:
			return identity.merged({"ok": false, "status": "reconciliation_site_mismatch"})
	var generation := _generation
	for cue: Dictionary in cues:
		if cue.has("background"):
			var media := {"files": {"main": cue.background}, "geometry": {"native_size": cue.get("size", [800, 600])}}
			var prepared: Dictionary = await _stage.apply("background.prepare", {}, media, _catalog, false)
			if not prepared.ok:
				return identity.merged({"ok": false, "status": prepared.status})
			var transitioned: Dictionary = await _stage.apply("transition.cross", {"duration_ms": cue.transition_ms}, {}, _catalog, true)
			if not transitioned.ok:
				return identity.merged({"ok": false, "status": transitioned.status})
		elif cue.has("se"):
			if not _muted and _start_sound("se:0", cue.se, false, 0.0, 0.0) == null:
				return identity.merged({"ok": false, "status": "reconciliation_sound_unavailable"})
		else:
			return identity.merged({"ok": false, "status": "reconciliation_action_unsupported"})
		if generation != _generation:
			return identity.merged({"ok": false, "status": "superseded"})
	return identity.merged({"ok": true, "state": "ended", "status": "ended", "did_start": true, "released": true})


func _play_r_opening(program: Dictionary, identity: Dictionary, sites: Dictionary, is_23a := false) -> Dictionary:
	var bgm: Dictionary = program.get("bgm", {})
	var background: Dictionary = program.get("background", {})
	if (program.get("source") != "OTR" or program.get("scene") != sites.scene
			or program.get("requires_fresh") != true or int(bgm.get("site", -1)) != sites.bgm
			or int(background.get("site", -1)) != sites.background):
		return identity.merged({"ok": false, "status": "otr_opening_not_bound"})
	var intro: String = bgm.get("intro", "")
	var loop: String = bgm.get("loop", "")
	var asset := {"files": {"main": background.get("file", "")}, "geometry": {"native_size": background.get("size", [800, 600])}}
	var layout := {}
	if is_23a and background.get("file") != Zz04.LEGACY:
		asset = Zz04.otr_admitted(_catalog, background)
		if asset.is_empty():
			return identity.merged({"ok": false, "status": "otr_zz04_rendition_not_admitted"})
		layout = {"canvas": Zz04.CANVAS, "rect": Zz04.RECT}
	if _catalog.texture(asset) == null or _catalog.physical_path(intro).is_empty() or _catalog.physical_path(loop).is_empty():
		return identity.merged({"ok": false, "status": "otr_opening_media_unavailable"})
	if not _muted:
		if _start_sound("bgm", intro, false, 0.0, 0.0) == null:
			return identity.merged({"ok": false, "status": "otr_opening_bgm_decode_failed"})
		_bgm_successor = loop
	var drawn: Dictionary = await _stage.apply("stage.background", layout, asset, _catalog, false)
	if not drawn.ok:
		return identity.merged({"ok": false, "status": drawn.status})
	await get_tree().process_frame
	return identity.merged({"ok": true, "state": "ended", "status": "ended", "did_start": true, "released": true})


func _close_r23a(args: Dictionary, identity: Dictionary) -> Dictionary:
	if args.get("source") != "OTR" or args.get("scene") != "s03_23a.tob":
		return identity.merged({"ok": false, "status": "otr23a_closing_gate_unavailable"})
	var dialogue_ms := int(args.get("window_fade_ms", -1))
	var black_ms := int(args.get("fade_to_black_ms", -1))
	var music_ms := int(args.get("bgm_fade_ms", -1))
	if (dialogue_ms != 800 or black_ms != 1600 or music_ms != 1600
			or int(args.get("window_site", -1)) != 4919 or int(args.get("audio_site", -1)) != 4948
			or int(args.get("fade_site", -1)) != 4978 or int(args.get("stage_wait_site", -1)) != 4996
			or int(args.get("audio_wait_site", -1)) != 5013 or int(args.get("character_clear_site", -1)) != 5030):
		return identity.merged({"ok": false, "status": "otr23a_closing_timing_unbound"})
	var generation := _generation
	_bgm_successor = ""
	dialogue_window_fade_requested.emit(dialogue_ms)
	var fade := _fade_sound("bgm", music_ms / 1000.0)
	await _stage.apply("stage.fade", {"direction": "out", "duration_ms": black_ms}, {}, _catalog, true)
	while fade != null and fade.is_valid() and generation == _generation:
		await get_tree().process_frame
	if generation != _generation:
		return identity.merged({"ok": false, "status": "superseded"})
	_stop_sound("bgm")
	stop_voice()
	_voice_path = ""
	_armed_voice = {}
	await _stage.apply("stage.sprite_remove", {"all": true}, {}, _catalog, false)
	return identity.merged({"ok": true, "state": "ended", "status": "ended", "did_start": true, "released": true})


func _play_donor_tail(location: Dictionary, action: Dictionary) -> Dictionary:
	var args: Dictionary = action.get("args", {})
	var identity := _identity(action, {})
	if location.get("source") != "OTV" or location.get("scene") != "S01_14J2":
		return identity.merged({"ok": false, "status": "unbound_donor_tail"})
	var cues: Array = args.get("actions", [])
	var order := ["native-17142", "native-17323", "native-17384", "native-18093", "native-18169",
		"native-18297", "native-18359", "native-18441", "native-18771"]
	if cues.size() != order.size():
		return identity.merged({"ok": false, "status": "donor_tail_incomplete"})
	var media := {}
	for index in cues.size():
		var cue: Dictionary = cues[index]
		if cue.get("id") != order[index]:
			return identity.merged({"ok": false, "status": "donor_tail_site_mismatch"})
		var resources: Array = cue.get("args", {}).get("resources", [])
		for resource: Dictionary in resources:
			if resource.get("asset_key") == null or cue.command == "window.set_visibility":
				continue
			var exact := location.merged({"step": cue.id}, true)
			var kind := "audio" if cue.command == "audio.se.start" else "image"
			var row: Dictionary = _catalog.find(exact, resource, kind, true)
			if _main_file(row).is_empty():
				_issue(exact, resource, kind, row.get("reason", "donor_tail_media_unavailable"))
				return identity.merged({"ok": false, "status": "donor_tail_media_unavailable", "reason": cue.id})
			media[cue.command] = row
	var generation := _generation
	await get_tree().process_frame
	if generation != _generation:
		return identity.merged({"ok": false, "status": "superseded"})
	var eye: Dictionary = _catalog.descriptor(media["eyecatch.show"])
	if not _stage.show_eyecatch(_catalog.texture(eye), eye):
		return identity.merged({"ok": false, "status": "eyecatch_decode_failed"})
	await _stage.wait_eyecatch()
	if generation != _generation:
		return identity.merged({"ok": false, "status": "superseded"})
	if not _muted and _start_sound("se:6", _main_file(media["audio.se.start"]), false, 0.0, 0.0) == null:
		return identity.merged({"ok": false, "status": "donor_se_decode_failed"})
	_fade_sound("bgm", 0.8)
	await _stage.apply("stage.fade", {"direction": "out", "duration_ms": 800}, {}, _catalog, true)
	if generation != _generation:
		return identity.merged({"ok": false, "status": "superseded"})
	_stage.close_eyecatch()
	await _stage.apply("stage.sprite_remove", {"all": true}, {}, _catalog, false)
	var black: Dictionary = _catalog.descriptor(media["sprite.show"])
	var drawn: Dictionary = await _stage.apply("stage.background", {}, black, _catalog, false)
	if not drawn.ok:
		return identity.merged({"ok": false, "status": drawn.status})
	await _stage.apply("stage.fade", {"direction": "in", "duration_ms": 0}, {}, _catalog, true)
	return identity.merged({"ok": true, "status": "natural", "state": "ended", "did_start": true, "released": true})


func _fade_sound(channel: String, duration: float) -> Tween:
	var player: AudioStreamPlayer = _audio.get(channel)
	if player == null:
		return null
	var old: Tween = _sound_fades.get(channel)
	if old != null:
		old.kill()
	var tween := player.create_tween()
	_sound_fades[channel] = tween
	tween.tween_property(player, "volume_db", -80.0, duration)
	tween.tween_callback(_finish_sound_fade.bind(channel, player))
	if _paused:
		tween.pause()
	return tween


func _finish_sound_fade(channel: String, player: AudioStreamPlayer) -> void:
	_sound_fades.erase(channel)
	_retire_sound(channel, player)


func _movie_visibility() -> void:
	movie_visibility_changed.emit(movie_active())


func movie_active() -> bool:
	return (_post_movie or (_movie != null and _movie.active())
		or (_credits != null and _credits.active()) or (_staff != null and _staff.active())
		or (_ota_staff != null and _ota_staff.active()))


func native_credits_active() -> bool:
	return _native_credits and movie_active()


func cinematic_confirmation_ready() -> bool:
	return (_credits!=null and _credits.active() and _credits.source_input_ready("confirm")) or (_movie != null and _movie.confirmation_ready())

func layered_credit_source_input_ready(input_name:String)->bool:
	return (_credits!=null and _credits.active() and _credits.source_input_ready(input_name)) or (_movie!=null and _movie.otr_sr05_input_ready(input_name))


func skip_movie(input_name := "escape") -> bool:
	if input_name == "player_skip" and not _player_skip_allowed:
		return false
	if _prelude_movie_playing and (input_name != "player_skip" or _movie == null or not _movie._started):
		return false
	if _credits != null and _credits.active():
		return _credits.skip(input_name)
	if _staff != null and _staff.active():
		return _staff.skip(input_name)
	if _movie != null and _movie.active():
		return _movie.skip(input_name)
	return input_name == "player_skip" and _post_movie


func _set_sound_movie_pause(movie_playing: bool) -> void:
	var suspend := _paused or movie_playing
	if suspend == _audio_suspended:
		return
	if suspend:
		_parked_sounds = _active_sound_snapshot()
	_audio_suspended = suspend
	for tween: Tween in _sound_fades.values():
		if tween.is_valid():
			if suspend:
				tween.pause()
			else:
				tween.play()
	for channel: String in _audio.keys():
		var player: AudioStreamPlayer = _audio[channel]
		if channel == "voice" and _portrait_voice.get("player", 0) == player.get_instance_id():
			if suspend:
				_disconnect_portrait_voice()
			else:
				_queue_portrait_voice()
			continue
		if not suspend and player.has_meta("play_on_resume"):
			var offset: float = player.get_meta("play_on_resume")
			player.remove_meta("play_on_resume")
			player.set_meta("start_frame", Engine.get_process_frames())
			player.play(offset)
		else:
			player.stream_paused = suspend
	if not suspend:
		_parked_sounds.clear()


func set_paused(paused: bool) -> void:
	_paused = paused
	if _np_stage!=null:_np_stage.set_paused(paused)
	if not _otv_production_binding.is_empty():
		_otv_production_binding.view.stage_pilot.set_paused(paused)
	if _ota_original_stage != null:
		_ota_original_stage.set_paused(paused or _muted)
	_source_ui.set_paused(paused)
	if _stage != null:
		_stage.set_paused(paused)
	if _movie != null:
		_movie.set_paused(paused)
	if _credits != null:
		_credits.set_paused(paused)
	if _staff != null:
		_staff.set_paused(paused)
	if _ota_notice != null:
		_ota_notice.set_paused(paused)
	if _ota_staff != null:
		_ota_staff.set_paused(paused)
	_set_sound_movie_pause(movie_active() and (_ota_staff == null or not _ota_staff.active()))


func _wait(duration: float) -> void:
	var remaining := duration
	var generation := _generation
	while remaining > 0.0 and generation == _generation:
		await get_tree().process_frame
		if not _paused:
			remaining -= get_process_delta_time()


func _sound_receipt(channel: String, player: AudioStreamPlayer, position: float) -> Dictionary:
	return {
		"path": _audio_paths[channel], "position": position,
		"loop": player.get_meta("loop", false), "volume_db": player.volume_db,
	}.merged(AudioOT.snapshot_fields(player, _sound_fades.get(channel))).merged(AudioSE.snapshot_fields(player,_sound_fades.get(channel))).merged(
		OTAChapterAudio.snapshot_fields(player, _sound_fades.get(channel))).merged(OTAFullAudio.voice_snapshot(player)).merged(
		AudioOTV.snapshot_fields(player, _sound_fades.get(channel))).merged(
		SeOTV.snapshot_fields(player, _sound_fades.get(channel)))


func _active_sound_snapshot() -> Dictionary:
	var sounds := {}
	for channel: String in _audio:
		var player: AudioStreamPlayer = _audio[channel]
		if player.playing:
			var position := player.get_playback_position()
			var starting: bool = int(player.get_meta("start_frame", -1)) == Engine.get_process_frames()
			if starting:
				position = maxf(position, float(player.get_meta("start_offset", 0.0)))
			sounds[channel] = _sound_receipt(channel, player, position)
		elif channel == "voice" and _portrait_voice.get("player", 0) == player.get_instance_id():
			if _portrait_receipt_valid():
				sounds[channel] = _sound_receipt(channel, player, _portrait_voice.offset)
		elif player.get_meta("start_frame", -1) == Engine.get_process_frames():
			sounds[channel] = _sound_receipt(channel, player, player.get_meta("start_offset", 0.0))
	return sounds


func snapshot() -> Dictionary:
	var sounds := _parked_sounds.duplicate(true) if _audio_suspended else _active_sound_snapshot()
	if _audio_suspended:
		if not _portrait_voice.is_empty() and not _portrait_receipt_valid():
			sounds.erase("voice")
		for channel: String in sounds:
			if _audio.has(channel):
				sounds[channel] = _sound_receipt(channel, _audio[channel], sounds[channel].position)
	var value:Dictionary={
		"stage": _stage.snapshot(), "sounds": sounds, "voice": _voice_path,
		"armed_voice": _armed_voice.duplicate(true), "bgm_successor": _bgm_successor,
		"ot_chapter_voice": AudioOT.chapter_voice_snapshot(self),
		"ota_visual": _ota_original_stage.snapshot() if _ota_original_stage != null else {},
		"ot_se_state":AudioSE.snapshot_state(self),"ot_reference_g850":_reference_g850.snapshot(),"ot_source_textbox":_source_ui.snapshot(),
		"ota_full_audio": OTAFullAudio.snapshot(self),
	}
	if not _otr_audio_bridge.runtime.epoch.is_empty():
		value["otr_source_audio_cache"] = _otr_audio_bridge.runtime.snapshot(self)
	if not _otv_production_binding.is_empty():
		var view = _otv_production_binding.view
		if not view.active.is_empty() and not view.stage_pilot._entry.is_empty():
			value["otv_source_stage"] = OTVSavedStage.capture(view.stage_pilot)
			value["otv_source_audio"] = {"bgm": AudioOTV.logical_current(self),
				"se": SeOTV._identities(self)}
	var np_state: Dictionary = _np_stage.snapshot() if _np_stage!=null else {}
	if not np_state.is_empty():
		value["np_r10_visual"] = np_state
	return value

func restore_otr_source_audio_cache(value:Dictionary,context:Dictionary)->Dictionary:
	var cache:Variant=value.get("otr_source_audio_cache")
	if not cache is Dictionary:return {"ok":false,"status":"otr_audio_saved_cache_unbound"}
	return _otr_audio_bridge.runtime.restore_source_cache(self,cache,context)


# A slot may carry an admitted visit even when its chapter wrapper predates
# the dialogue contract. The legacy static frame is only a fallback for it.
func has_saved_line_pages(runtime: Dictionary, stage: Dictionary) -> bool:
	if runtime.get("product_id") != "main" or runtime.get("event", {}).get("kind") != "line" or runtime.get("whole_upgrade_live") != true:
		return false
	var owner: Dictionary = stage.get("ot_approx_stage", {})
	var scope := {"source":"OT", "scene":runtime.reference.scene, "visit_id":runtime.visit_id}
	var chapter: Dictionary = stage.get("chapter01", {})
	return (_whole_marker_matches(runtime.get("whole_upgrade_visit_v1"), runtime.event)
		and owner.get("schema") == "wingless-ot-approx-stage-state/1" and owner.get("scope") == scope
		and stage.get("ot_stage_scope") == scope and owner.get("model", {}).get("physical", []).size() == 2
		and owner.get("transition", {}).get("active") is Dictionary and owner.transition.get("port_clock") is Dictionary
		and not stage.get("background", {}).is_empty() and not chapter.get("pending", {}).get("background", {}).is_empty())


# A retained legacy command retires the approximate renderer. Verify the
# two static pages against their actual source calls and the recorded line,
# then admit the next action exactly as on the uninterrupted visit.
func resume_residual_line_stage(marker: Dictionary, line: Dictionary, flags: Dictionary, route: Dictionary, saved: Dictionary, recorded: Dictionary) -> bool:
	if (not _whole_marker_matches(marker, line) or _stage == null or _stage._chapter01 == null
			or not _stage._ot_visual_scope.is_empty() or (_stage._ot_approx_host != null and _stage._ot_approx_host.active())
			or marker.plan_sha256 not in [_opening_plan_sha, _inherited_plan_sha, _whole_upgrade_plan_sha]):
		return false
	var program = _opening_program if marker.plan_sha256 == _opening_plan_sha else _inherited_program
	if marker.plan_sha256 == _whole_upgrade_plan_sha:
		program = _whole_upgrade_program
		if not (_catalog.preflight_whole(program,line.scene,route.pin,flags) if _catalog is Catalog else program.preflight_whole(line.scene, route.pin, flags, _catalog)).get("ok",false):
			return false
	elif not (_catalog.preflight_inherited(program, line.scene,route.pin,flags) if _catalog is Catalog else program.preflight_inherited(line.scene, route.pin, flags, _catalog)).get("ok",false):
		return false
	if not SavedLineStage.residual_matches(saved, recorded, _stage.snapshot(), route.get("pulse",[])):
		return false
	var residual: Dictionary = route.residual
	if residual.command == "stage.sprite_show":
		var location := {"source":"OT", "scene":line.scene, "step":residual.id, "epoch":line.epoch, "visit_id":line.visit_id}
		var asset: Dictionary = _catalog.descriptor(_catalog.find(location, residual.media, "image", false))
		if asset.is_empty() or _catalog.texture(asset) == null:
			return false
		route["asset"] = asset
	if not SavedLineStage.restored_settled_pages(null, line.scene, route.source_pc, program._scene(line.scene), flags, route, _stage, _catalog):
		return false
	_admit_bookmarked_stage(marker)
	return true


func resume_slot_line_stage(marker: Dictionary, line: Dictionary, flags: Dictionary, route: Dictionary) -> bool:
	if not _whole_marker_matches(marker, line) or not _owns_line_stage(line):
		return false
	var host = _stage._ot_approx_host
	var clock = host.transition.port.clock
	var program = _opening_program if marker.plan_sha256 == _opening_plan_sha else _inherited_program
	var source_pc: int = route.source_pc
	var rows: Dictionary = program._scene(line.scene)
	var pending: bool = host.model.publication_pending
	if clock.logical_swaps != clock.physical_swaps + int(pending) or pending != (host.model.visible_index != host.model.logical_to_physical[0]):
		return false
	if host.transition.is_active():
		var active: Dictionary = host.transition.active
		var spec: Dictionary = active.spec
		# Match the source operation in the pinned program preceding this line.
		var latest := -1
		var expected := {}
		for row: Dictionary in rows.values():
			var pc: int = int(row.origin_site.offset)
			if pc >= source_pc or pc < latest:
				continue
			for op: Dictionary in row.operations:
				if op.method == "transition":
					expected = op.args.spec
					latest = pc
		if expected != spec or active.owner != clock.serial or pending == clock.active.physical_committed:
			return false
	elif pending or not clock.active.is_empty():
		return false
	if not SavedLineStage.restored_pages_match(host, line.scene, source_pc, rows) \
			and not SavedLineStage.restored_grain_pages(host, line.scene, source_pc, rows, flags) \
			and not SavedLineStage.first_inherited_publication(host, route, flags, program, _inherited_tail) \
			and not (line.scene == "s01_08e2.sob" and SavedLineStage.restored_08e2_first_actor(host, source_pc, rows, flags)) \
			and not SavedLineStage.restored_numbered_pose_window(host, line.scene, source_pc, rows, flags) \
			and not SavedLineStage.restored_settled_pages(host, line.scene, source_pc, rows, flags, route):
		return false
	if not (_catalog.preflight_inherited(program, line.scene,route.pin,flags) if _catalog is Catalog else program.preflight_inherited(line.scene, route.pin, flags, _catalog)).get("ok", false):
		return false
	return resume_bookmarked_line_stage(marker, line)


func prepare_ot_carry_bookmark(bookmark: Dictionary, history: Dictionary) -> Dictionary:
	return SavedKobatoCarry.prepare(_catalog, bookmark, history)


func prepare_source_picture_bookmark(runtime: Dictionary, presentation: Dictionary) -> Dictionary:
	var guarded := Zz04.prepare_bookmark(_catalog, runtime, SavedAyaCG.prepare(_catalog, runtime, presentation))
	if guarded.has("failure") or guarded.get("status") == "zz04_legacy_retained_unproved_owner":
		return guarded
	var selected := Kob02.prepare_bookmark(_catalog, runtime, SavedAyaStreet.prepare(_catalog, runtime, guarded.presentation))
	if not selected.has("failure") and selected.has("presentation"):
		var restored := _bridge_saved_view(runtime,selected.presentation)
		selected = selected.merged({"presentation":_jump_saved_view(runtime,restored)},true)
	return selected


func preflight_ot_picture_restore(runtime: Dictionary, presentation: Dictionary) -> Dictionary:
	var stage: Dictionary = presentation.get("stage",{})
	var original_legacy: bool = stage.get("background",{}).get("asset",{}).get("files",{}).get("main") == SavedEf05b.LEGACY
	if runtime.get("reference",{}).get("source") != "OT" or (stage.get("ot_stage_scope",{}).get("source") != "OT" and not original_legacy and not SavedBlack.targets(stage,runtime.reference)):
		return {}
	if _catalog == null:
		return Pictures.load_failure("ot_picture_restore_catalog_invalid",runtime.reference)
	var sample: Dictionary = _catalog.migrate_saved_media(presentation)
	var reference: Dictionary = runtime.reference.merged({"visit_id":runtime.get("visit_id")},true)
	var choice := SavedEf05b.prepare(_catalog,sample.stage,reference)
	if choice.has("failure"):
		return choice.failure
	if choice.get("remapped") == true and not SavedEf05b.runtime_pins_match(runtime):
		return Pictures.load_failure("ot_saved_ef05b_runtime_owner_unproved",SavedEf05b.PICTURE)
	var legacy_black := SavedBlack.prepare(_catalog,choice.stage,reference)
	if legacy_black.has("failure"):
		return legacy_black.failure
	var original_actors: Dictionary = _catalog.restore_miy_stage(legacy_black.stage, reference)
	var staged: Dictionary = _catalog.prepare_platform_stage_restore(original_actors, reference.get("source", ""))
	if _catalog.picture_library_status() != "invalid":
		var asu02h_failure := SavedAsu02h.restore_failure(staged)
		if not asu02h_failure.is_empty():
			return asu02h_failure
	return Pictures.scoped_restore_failure(_catalog, staged)


const Late06C = preload("res://formal/otr_06c_late_save.gd")

func capture_otr_06c_bg20c(runtime: Dictionary,value: Dictionary) -> void:
	if not runtime.has(Late06C.RUNTIME_KEY):
		return
	var live = _otr_live_visual
	var proof: Dictionary = runtime[Late06C.RUNTIME_KEY]
	var saved := {}
	if live.dispatcher!=null and not live.running and Late06C.same_owner(live.owner,proof):
		var model = live.dispatcher.model
		if (model.active_transition.is_empty() and live.dispatcher.render.active.is_empty()
				and model.visible_front==model.logical_front and live.dispatcher.portrait.active_count(0)==0
				and live.dispatcher.portrait.active_count(1)==0 and live.dispatcher.render._visible_matches(model.visible_frame())
				and model.logical_frame(1)=={"background":Late06C.WHITE,"layers":{},"layouts":{}}):
			saved={"schema":Late06C.PAGES_SCHEMA,"proof":proof.duplicate(true),
				"front":model.logical_front,"sequence":model.sequence}
	if not saved.is_empty():
		value[Late06C.PRESENTATION_KEY]=saved
	if not Late06C.pair_matches(runtime,value):
		runtime.erase(Late06C.RUNTIME_KEY)
		value.erase(Late06C.PRESENTATION_KEY)


func restore_otr_06c_bg20c(runtime: Dictionary,value: Dictionary,visit: Dictionary) -> bool:
	if not runtime.has(Late06C.RUNTIME_KEY):
		return true
	if not Late06C.pair_matches(runtime,value):
		return false
	var pin: Dictionary=runtime[Late06C.RUNTIME_KEY]
	var expected: Dictionary=pin.merged({"epoch":visit.get("epoch","")},true)
	if visit.get("epoch")==pin.epoch or not Late06C.same_owner(expected,visit):
		return false
	var restored: Dictionary=_stage.snapshot()
	if not Late06C.stable_frame(restored):
		return false
	var context: Dictionary=visit.merged({"source":"OTR","actual_source_owner":true,"actual_source_cursor":true},true)
	var current: int=value[Late06C.PRESENTATION_KEY].front
	var spare := 1-current
	var was = _otr_live_visual
	var next = was.Dispatcher.new(_stage,was.Actor.new(),_catalog)
	if not next.model.bind_completed_front_owner(context).get("ok",false):
		return false
	# Recreate original custody in memory. No stage drawing, animation, voice
	# or BGM instruction is reissued on restore.
	var front: Dictionary=restored.background
	next.model.pages[current]={"background":front.duplicate(true),"background_verified":true,
		"actor_bank_verified":true,"actual_old_product_frame":{}}
	next.model.pages[spare]={"background":Late06C.WHITE.duplicate(true),"background_verified":true,
		"actor_bank_verified":true,"actual_old_product_frame":{}}
	next.model.logical_front=current
	next.model.logical_spare=spare
	next.model.visible_front=current
	next.model.sequence=value[Late06C.PRESENTATION_KEY].sequence
	var actor: Dictionary=restored.layers["0:0"].asset
	var loaded: Dictionary=next.portrait.load_actor(current,0,0,actor,"CHR\\KOB03D.ELG",1,0,true)
	var placed: Dictionary=next.portrait.instant_place(current,0,0,"r>6",true) if loaded.get("ok") else {}
	if not placed.get("ok",false) or not next.render._visible_matches(next.model.visible_frame()):
		next.retire()
		return false
	was.retire()
	was.owner=context
	was.dispatcher=next
	return true


func capture_otr_20a_bookmark(runtime: Dictionary, value: Dictionary) -> void:
	if not runtime.has("otr_20a_checkpoint_v1"):
		if runtime.get("otr_visual_visit_v1",{}).get("scene")=="s03c_20a.tob":
			_otr_live_visual.capture_20a_clock(runtime,value)
		return
	var pin:Dictionary = _otr_live_visual.capture_20a(self, runtime.otr_20a_checkpoint_v1, value)
	if pin.is_empty():
		# A valid ordinary bookmark is still available when no verified
		# original page and source audio cursor were available to capture.
		runtime.erase("otr_20a_checkpoint_v1")
		runtime.erase("otr_visual_visit_v1")
	else:
		value["otr_20a_live_v1"] = pin


func capture_r24_bookmark(runtime: Dictionary, value: Dictionary, owner: Dictionary) -> void:
	_r24_present.capture_reading(runtime, value, owner)


func prepare_r24_bookmark(runtime: Dictionary, value: Dictionary, owner: Dictionary) -> Dictionary:
	return _r24_present.preflight_reading(self, runtime, value, owner, R24Paths.root())


func stage_entry_validate_snapshot(runtime: Dictionary, presentation: Dictionary) -> bool:
	if not _r24_present.Bookmark.pair_matches(runtime, presentation):
		return false
	if not Late06C.pair_matches(runtime,presentation):
		return false
	if (runtime.has("otr_20a_checkpoint_v1") or presentation.has("otr_20a_live_v1")) and not _otr_live_visual.saved_20a_pair_matches(runtime, presentation):
		return false
	if runtime.has("otv_source_prefix") and not OTVSavedStage.matches(presentation.get("otv_source_stage"), runtime):
		return false
	if not runtime.has("otv_source_prefix") and presentation.has("otv_source_stage"):
		return false
	return not runtime.has("stage_mode") or _ot_stage_entry.validate_snapshot(runtime, presentation)


func scoped_actor_bookmark_available(value: Dictionary, source_reference: Dictionary) -> bool:
	var preview: Dictionary = _otr_actor_target_preview.prepare_bookmark_stage(_catalog, value.get("stage", {}), source_reference)
	if not preview.get("ok"):
		return false
	var layers: Variant = preview.stage.get("layers", {})
	if not layers is Dictionary:
		return false
	for layer: Variant in layers.values():
		if not layer is Dictionary or not layer.get("asset") is Dictionary:
			return false
		if not layer["asset"].is_empty() and _catalog.restore_scoped_actor_layer(layer["asset"], layer, source_reference).is_empty():
			return false
	return true


func is_valid_snapshot(value: Dictionary) -> bool:
	return value.get("stage") is Dictionary and value.get("sounds") is Dictionary and value.get("voice") is String \
		and _valid_native_stages(value)


func _valid_native_stages(value: Dictionary, require_playback := false) -> bool:
	if not OTASavedStage.valid(value.get("ota_visual", {})):
		return false
	if not value.has("np_r10_visual"):
		return true
	return value.np_r10_visual is Dictionary and _np_r10 != null \
		and _np_r10.validate_snapshot(value.np_r10_visual, require_playback)


func _prepare_restore_value(value: Dictionary, source_reference: Dictionary) -> Dictionary:
	if not _valid_native_stages(value, true):
		return {}
	var preview: Dictionary = _otr_actor_target_preview.prepare_bookmark_stage(_catalog, value.get("stage", {}), source_reference)
	if not preview.get("ok"):
		return {}
	value = value.merged({"stage": preview.stage}, true)
	value = _catalog.migrate_saved_media(value)
	if source_reference.get("source") == "OTA":
		value = value.merged({"stage": OTABackgroundRestore.common_stage(_catalog, value.stage, source_reference)}, true)
	var prepared := SavedEf05b.prepare(_catalog,value.get("stage",{}),source_reference)
	if prepared.has("failure"):
		return {}
	var legacy_black := SavedBlack.prepare(_catalog,prepared.stage,source_reference)
	if legacy_black.has("failure"):
		return {}
	var legacy_reference: Dictionary = {} if value.get("np_r10_visual") is Dictionary else source_reference
	return {"value":value, "stage":NpLegacyA06.prepare(legacy_black.stage, legacy_reference, _catalog),
		"deferred_resume":prepared.get("remapped", false) or legacy_black.get("remapped", false)}


func restore(value: Dictionary, replay_current_voice := false, legacy_context:Dictionary={}, source_reference:Dictionary={},
		before_np_audio := Callable(), slot_stage := {}, resume_slot := Callable(), portrait_check := Callable()) -> bool:
	if _catalog == null:
		return false
	# Muted navigation previews can originate from an unrestricted visit.
	# Never send its old native pages to the texture resolver.
	var mirror: bool = Rating.Bath.mirror_dialogue(source_reference) and _stage.get("all_ages") == true
	if mirror:
		value = {"stage":{}, "sounds":value.get("sounds",{}), "voice":value.get("voice",""),
			"bgm_successor":value.get("bgm_successor","")}
		slot_stage = {}
	var prepared := _prepare_restore_value(value, source_reference)
	if prepared.is_empty():
		return false
	value = prepared.value
	var restore_otv := value.has("otv_source_stage") and not _otv_production_binding.is_empty()
	var otv_view = _otv_production_binding.get("view")
	var saved_active: Dictionary = otv_view.active.duplicate(true) if restore_otv else {}
	var saved_actual: Dictionary = otv_view.actual.duplicate(true) if restore_otv else {}
	clear_presentation(false,restore_otv and not saved_active.is_empty())
	otv_source_restore_ok = not value.has("otv_source_stage") or restore_otv
	if restore_otv:
		otv_view.active = saved_active
		otv_view.actual = saved_actual
		if saved_active.is_empty() or not OTVSavedStage.restore(otv_view.stage_pilot, value.otv_source_stage, saved_active.admit, saved_actual):
			clear_presentation()
			otv_source_restore_ok = false
			return false
	# Try the saved physical pages before the static compatibility projection.
	# Decide on the live restored host before starting any of the saved audio.
	var slot_resumed := false
	if resume_slot.is_valid():
		var captured := _prepare_restore_value({"stage":slot_stage}, source_reference)
		if not captured.is_empty():
			_stage.restore(captured.stage, _catalog, source_reference)
			slot_resumed = resume_slot.call()
			if not slot_resumed:
				_stage.clear()
	if not slot_resumed:
		_stage.restore(prepared.stage, _catalog, source_reference)
	if value.has("otr_r24_bookmark_v1") and not _r24_present.apply_reading(self, source_reference.get("otr_r24_restore", {})):
		return false
	if value.has("otr_20a_live_v1") and not _otr_live_visual.resume_20a(self, value, source_reference.get("otr_20a_resume",{})):
		return false
	if not source_reference.get("otr_20a_body",{}).is_empty():
		_otr_live_visual.resume_20a_body(self, value, source_reference.otr_20a_body)
	if value.get("np_r10_visual") is Dictionary and not _np_r10.restore(value.np_r10_visual, before_np_audio):
		push_warning("NP 原位呈现书签资源或活动状态无法恢复")
		return false
	var ota_visual: Variant = value.get("ota_visual", {})
	if ota_visual is Dictionary and not ota_visual.is_empty():
		_ota_stage().restore(ota_visual, _catalog, source_reference)
	if _source_ui.attached():_source_ui.restore(value.get("ot_source_textbox",{}))
	_armed_voice = value.get("armed_voice", {}).duplicate(true)
	_voice_path = value.get("voice", "")
	_voice_payload_owner = _catalog.restored_page_voice_payload(_voice_path, source_reference)
	OTAFullAudio.restore(self, value.get("ota_full_audio", {}))
	var chapter_voice: Variant = value.get("ot_chapter_voice", {})
	AudioOT.restore_chapter_voice(self, chapter_voice)
	if mirror:
		mirror_card(source_reference)
	if _reference_audio_mode:
		var se_state:Variant=value.get("ot_se_state",{})
		if se_state is Dictionary:AudioSE.restore_state(self,se_state)
		var g850:Variant=value.get("ot_reference_g850",{})
		if g850 is Dictionary:_reference_g850.restore_descriptor(g850)
	if _muted:
		return true
	var resume_audio: Dictionary = source_reference.get("otr_route_audio_restore", {})
	var source_audio_cache: Variant = value.get("otr_source_audio_cache", {})
	if not resume_audio.is_empty() and (not source_audio_cache is Dictionary \
			or (not source_audio_cache.is_empty() and not OtrBookmarkAudio._owns_saved(source_audio_cache, resume_audio.visit, resume_audio.previous))):
		resume_audio = {}
	var chapter_bank_audio := OtrAyaChapterBankAudio.prepare(_otr_audio_bridge.runtime,self,value,resume_audio)
	var sounds: Dictionary = value.get("sounds", {})
	var aya_restore := otr_aya06_bookmark(source_reference)
	var retained_chapter_voice: bool = chapter_voice is Dictionary \
		and chapter_voice.get("source_chapter", false) and _voice_path.is_empty()
	var legacy_target:bool=LegacyG850Restore.target(legacy_context) and not _reference_audio_mode
	var legacy:Dictionary=LegacyG850Restore.admit(self,value,legacy_context) if legacy_target else {}
	for channel: String in sounds:
		if (channel=="bgm" and not chapter_bank_audio.is_empty()) \
				or (channel=="se:0" and chapter_bank_audio.get("retire_old_se",false)):
			continue
		if channel.begins_with("otr:") and (resume_audio.is_empty() or source_audio_cache.is_empty()):
			continue
		if aya_restore and channel.begins_with("se:") and resume_audio.is_empty():
			continue
		if restore_otv and channel in [AudioOTV.L4, AudioOTV.L5, SeOTV.L6, SeOTV.L7]:
			var native_sound: Dictionary = sounds[channel]
			var native_ok := false
			if channel in [AudioOTV.L4, AudioOTV.L5]:
				native_ok = AudioOTV.restore_lane(self, otv_view.bgm_plan, channel, native_sound)
			else:
				native_ok = SeOTV.restore_lane(self, otv_view.se_plan, channel, native_sound,
					value.get("otv_source_audio", {}).get("se", {}).get(channel))
			if not native_ok:
				clear_presentation()
				otv_source_restore_ok = false
				return false
			continue
		var sound: Dictionary = sounds[channel]
		var retained_manual_voice: bool = sound.get("ota_manual_voice") == true and _voice_path.is_empty()
		if channel == "voice" and replay_current_voice and not retained_chapter_voice and not retained_manual_voice:
			continue
		# Old physical slot 0 is not source slot 7, even if its path happens
		# to match. Only an actual saved active slot-7 can resume.
		if channel=="se:0" and legacy_target:continue
		if channel=="se:7" and not legacy.is_empty():
			var resumed:=_start_sound(channel,legacy.path,false,legacy.position,legacy.volume_db)
			if resumed!=null:
				resumed.set_meta("ot_legacy_g850_restore",true)
				_legacy_g850_owner=legacy
			continue
		if channel=="se:7" and not sound.has("ota_se") and (not _reference_audio_mode or _reference_g850.owner.is_empty()):continue
		if channel in ["se:6","se:8"] and sound.has("ot_se_descriptor") and not _reference_audio_mode:continue
		var owner := AudioPayload.restored_ot_music(source_reference, channel, sound)
		if channel == "voice" and (sound.get("ota_page_voice_active") == true or sound.path == _voice_path):
			owner = _catalog.restored_page_voice_payload(sound.path, source_reference, sound.get("ota_page_voice_active") == true)
		# The exact Aya checkpoint takes ownership of BGM before the legacy player can start.
		var deferred_resume: bool = prepared.deferred_resume or (aya_restore and channel == "bgm")
		var check := Callable()
		if channel == "voice" and portrait_check.is_valid() and not replay_current_voice and not deferred_resume \
				and not sound.loop and not retained_chapter_voice and not retained_manual_voice \
				and source_reference.get("source") == "OT" and chapter_voice is Dictionary and not chapter_voice.get("source_chapter", false) \
				and is_inside_tree() and get_tree().has_group(&"_formal_portrait_candidates"):
			check = portrait_check
		var player := _start_sound(channel, sound.path, sound.loop, sound.position, sound.volume_db, deferred_resume, owner, check)
		AudioOT.restore_fields(self, channel, player, sound)
		OTAChapterAudio.restore_fields(self, channel, player, sound)
		OTAFullAudio.restore_voice(player, sound)
		if _reference_audio_mode:
			AudioSE.restore_fields(self,channel,player,sound)
			if player!=null and not _reference_g850.restore_player(self,channel,player,sound):_stop_sound(channel)
	if restore_otv:
		set_meta(AudioOTV.LOGICAL_META, value.get("otv_source_audio", {}).get("bgm", -1))
		_schedule_otv_song(otv_view.bgm_plan,saved_active.scene,saved_actual)
	_bgm_successor = value.get("bgm_successor", "")
	if not resume_audio.is_empty():
		OtrBookmarkAudio.restore(_otr_audio_bridge.runtime, self, value, resume_audio.visit, resume_audio.previous)
	if not OtrAyaChapterBankAudio.install(_otr_audio_bridge.runtime,self,chapter_bank_audio):
		return false
	if replay_current_voice:
		replay_voice()
	return true


func clear_presentation(preserve_generation:=false,keep_song:=false) -> void:
	if _mirror_card != null:
		_mirror_card.hide()
	_upcoming.close()
	if not keep_song:_next_song.discard()
	if not preserve_generation:
		_discard_opening_work()
	_r24_present.retire(self)
	if _otr_front!=null:_otr_front.retire()
	if _otr_aya06 != null:
		_otr_aya06.clear(self)
	if not _otv_production_binding.is_empty():
		var view = _otv_production_binding.view
		view.stage_pilot.clear()
		view.stage_pilot.hide()
		view.active = {}
		view.actual = {}
		view.carry = {}
		AudioOTV.clear(self)
		SeOTV.clear(self)
	if _np_stage != null:
		_np_stage.reset()
	_otr_06a_haze_preview.clear_all()
	_otr_target_background_preview.retire()
	_otr_actor_target_preview.retire()
	_otr_audio_bridge.clear(self)
	_legacy_g850_owner={}
	_chapter01_owner_tail={};_opening_handoff={};_opening_started=false
	_source_ui.reset()
	_reference_g850.clear(self)
	AudioSE.clear_state(self)
	_ot_stage_cg_span.clear()
	_ot_replay_span = null
	_ot_loaded_span = null
	if not preserve_generation:_generation += 1
	OTAFullAudio.restore(self, {})
	if _chapter_eyecatch != null:
		_chapter_eyecatch.cancel()
	if _ota_original_stage != null:
		_ota_original_stage.clear()
	_prelude_movie_playing = false
	_player_skip_allowed = false
	_post_movie = false
	_native_credits = false
	if _movie != null:
		_movie.cancel()
	if _credits != null:
		_credits.cancel()
	if _staff != null:
		_staff.cancel()
	if _ota_notice != null:
		_ota_notice.cancel()
	if _ota_staff != null:
		_ota_staff.cancel()
	for channel: String in _audio.keys():
		_stop_sound(channel)
	_voice_path = ""
	_voice_payload_owner = {}
	AudioOT.restore_chapter_voice(self, {})
	_armed_voice = {}
	if _stage != null:
		_stage.clear()


## Ephemeral live input provider; never serialized in a Stage bookmark.
func _source_effect_location(location:Dictionary,provider:Variant)->Dictionary:
	var loc:=location.duplicate(true)
	loc["source_effect_provider"]=func()->Dictionary:
		var ctx:Dictionary=AudioSE._context(provider)
		var fx:Variant=ctx.get("effects_reference",{})
		return fx if fx is Dictionary and EffectContext.valid_context(fx) else {}
	return loc

func _play_r04b1_public_reconciliation(program:Dictionary,identity:Dictionary,args:Dictionary,location:Dictionary)->Dictionary:
	if program.get("schema")!="otr-04b1-reviewed-public-reconciliation/1"or program.get("source")!="OTR"or location.get("source")!="OTR"or location.get("scene")!="s03c_04b1.tob"or location.get("step")!="OTR:s03c_04b1.tob@TOB:302:otr.ai_04b1_canonical_slice"or args.get("source")!="OTR"or args.get("scene")!=location.scene or args.get("native_body_at")!=302 or not args.get("source_interval")is Array or args.source_interval.size()!=2 or args.source_interval[0]!=50716 or args.source_interval[1]!=51128 or args.get("epoch")!=location.get("epoch")or args.get("visit_id")!=location.get("visit_id")or not args.get("operation_id")is String or args.operation_id.is_empty():return identity.merged({"ok":false,"status":"otr_04b1_public_source_scope_unverified"},true)
	var cues:Variant=program.get("steps");var expected:Array=[50796,50980,51052];var uses:Array=[46628,46629,46630]
	if not cues is Array or cues.size()!=3:return identity.merged({"ok":false,"status":"otr_04b1_public_program_unbound"},true)
	for i:int in range(3):
		var c:Dictionary=cues[i];var path:String=c.get("background",c.get("se",""));var local:String=_catalog.physical_path(path)
		if c.get("site")!=expected[i]or c.get("use_id")!=uses[i]or local.is_empty()or FastArt.source_sha(local)!=c.get("sha256"):return identity.merged({"ok":false,"status":"otr_04b1_public_media_pin_failed"},true)
		if i==1:
			if _catalog.audio(path)==null:return identity.merged({"ok":false,"status":"otr_04b1_public_audio_decode_failed"},true)
		else:
			if not c.get("size")is Array or c["size"].size()!=2 or c["size"][0]!=800 or c["size"][1]!=600 or c.get("transition_ms")!=(300 if i==0 else 500)or _catalog.texture({"files":{"main":path},"geometry":{"native_size":[800,600]}})==null:return identity.merged({"ok":false,"status":"otr_04b1_public_background_decode_failed"},true)
	var generation:=_generation;var receipts:Array=[]
	for c:Dictionary in cues:
		if c.has("background"):
			var asset:Dictionary={"files":{"main":c.background},"geometry":{"native_size":[800,600]}}
			var prep:Dictionary=await _stage.apply("background.prepare",{"canvas":[800,600],"rect":[0,0,800,600]},asset,_catalog,false)
			if not prep.ok:return identity.merged({"ok":false,"status":prep.status},true)
			var cross:Dictionary=await _stage.apply("transition.cross",{"duration_ms":c.transition_ms}, {},_catalog,true)
			if not cross.ok:return identity.merged({"ok":false,"status":cross.status},true)
			receipts.append({"site":c.site,"use_id":c.use_id,"status":"actual_target_cross_complete"})
		else:
			if not _muted and _start_sound("se:0",c.se,false,0.0,0.0)==null:return identity.merged({"ok":false,"status":"otr_04b1_public_audio_play_failed"},true)
			receipts.append({"site":c.site,"use_id":c.use_id,"status":"actual_target_se_submitted" if not _muted else "actual_target_muted"})
		if generation!=_generation:return identity.merged({"ok":false,"status":"superseded"},true)
	# OT shared BG72B native wrapper clear word1; target endpoint clear is
	# exact. Generic two-background cross is only reviewed product projection,
	# not the original R native stage or OT branch source custody.
	var cleared:Dictionary=await _stage.apply("stage.sprite_remove",{"all":true},{},_catalog,false)
	var snap:Dictionary=_stage.snapshot()
	if not cleared.ok or not snap.get("layers",{}).is_empty()or snap.get("background",{}).get("asset",{}).get("files",{}).get("main")!=cues[2].background:return identity.merged({"ok":false,"status":"otr_04b1_public_visible_endpoint_unverified"},true)
	return identity.merged({"ok":true,"state":"ended","status":"ended","did_start":true,"released":true,"source_04b1_public_receipt_schema":"otr-04b1-public-reconciliation-receipt/1","source_04b1_native_entry":302,"source_04b1_public_pcs":expected,"source_04b1_public_use_ids":uses,"actual_public_receipts":receipts,"native_otr_state_inferred":false,"native_ot_source_owner":false},true)

func recover_06c_completed_front(candidate: Dictionary, legacy_stage: Dictionary) -> void:
	if not candidate.is_empty():
		_otr_live_visual.recover_06c_completed_front(candidate.context,candidate.proof,legacy_stage,self)


func recover_aya_saved_cg(candidate: Dictionary, ref: Dictionary) -> void:
	if not candidate.is_empty():_otr_live_visual.recover_aya_saved_cg(candidate,ref,self)


func recover_aya_native_front(candidate: Dictionary) -> void:
	if not candidate.is_empty():
		_otr_live_visual.recover_aya_native_front(candidate, self)


# An old chapter-card bookmark has no physical OT pages. Upgrade only its
# exact, settled BG05A projection, preserving the bookmark and all non-visual
# state. Read the real authored site bindings; never dispatch the source script.
func _bridge_saved_view(runtime: Dictionary, value: Dictionary) -> Dictionary:
	var ref: Dictionary = runtime.get("reference",{})
	if ref.get("source") != "OT" or ref.get("scene") != "s01_14j1.sob" \
			or runtime.has("whole_upgrade_visit_v1") or _catalog == null \
			or _inherited_program_sha != "60876a2c9d9a08f790eff8272cd671180372e25ac7bc164204ed8317d33c49d6" \
			or _inherited_plan_sha != "da1f4a012b8cdc8b29b517531faac0c3ebe78d10778df43c868f40a023815c01":
		return value
	var frames: Dictionary = {"line-21":1268,"line-23":1268,"line-27":1524,"line-29":1524,"line-33":1780,"line-35":1780,"line-37":1780,"line-41":2128,"line-45":2292,"line-47":2292,"line-49":2292,"line-51":2292,"line-55":2732,"line-57":2732,"line-59":2732,"line-61":2732,"line-63":2732,"line-65":2732,"line-67":2732,"line-69":2732,"line-73":3540,"line-75":3540,"line-79":3796,"line-81":3796,"line-85":4052,"line-89":4216,"line-91":4216,"line-96":4568,"line-98":4568,"line-117":5516,"line-121":5680,"line-123":5680,"line-125":5680,"line-127":5680,"line-129":5680,"line-133":6212,"line-135":6212,"line-137":6212,"line-139":6212,"line-143":6652,"line-145":6652,"line-154":6984,"line-162":7404,"line-164":7404,"line-169":7832,"line-171":7832,"line-175":8088,"line-177":8088,"line-181":8344,"line-183":8344,"line-187":8600,"line-189":8600,"line-191":8600,"line-193":8600,"line-195":8600,"line-199":9132,"line-201":9132,"line-205":9388,"line-207":9388,"line-211":9644,"line-215":9808,"line-217":9808,"line-219":9808,"line-221":9808,"line-223":9808,"line-227":10340,"line-229":10340,"line-231":10340}
	var pc: int = frames.get(ref.get("step"),0)
	if pc == 0:
		return value
	var stage: Dictionary = value.get("stage",{})
	if stage.has("ot_stage_scope") or stage.has("ot_approx_stage") or stage.get("black_alpha",0.0) != 0.0:
		return value
	for key: String in ["pending_background","previous_background","previous_motion","fade_motion","eye_asset","eye_motion"]:
		if not stage.get(key,{}).is_empty():
			return value
	var bg: Dictionary = stage.get("background",{})
	var old: Dictionary = bg.get("asset",{})
	var view: Dictionary = bg.get("args",{})
	if old.get("asset_key") != "OT:PIC.LPK/bg05a.elg" or old.get("operation") != "file" \
			or old.get("files",{}).get("main") != "res://media/38/38770d08148dddee1ebe2a6023e8ea651962028d2d83ab5b23859d677ce4d5de.png" \
			or old.has("image_selection_request") or not _bridge_coords(view.get("canvas"),[800,600]) \
			or not _bridge_coords(view.get("rect"),[0,0,1200,600]) \
			or not _bridge_coords(view.get("ot_approx_bg_effects",{}).get("pan_origin"),[0,0]):
		return value
	var layers: Dictionary = stage.get("layers",{})
	if pc < 6984:
		if not layers.is_empty():
			return value
	else:
		var layer: Dictionary = layers.get("1",{})
		var a: Dictionary = layer.get("asset",{})
		if layers.size() != 1 or a.get("operation") != "file" or a.has("asset_key") \
				or a.get("files",{}).get("main") != "res://media/56/56cff9aa75407f08cc1934f0f2b27e1cdb6f77ff0bc16d22f9af67c1bfa545d1.png" \
				or not _bridge_coords(a.get("geometry",{}).get("raster_size"),[888,1084]) \
				or not _bridge_coords(layer.get("canvas"),[1920,1080]) \
				or not _bridge_coords(layer.get("rect"),[560,104,799,976]) \
				or layer.get("z") != 19 or layer.has("motion"):
			return value
	var visit: Dictionary = runtime.get("approx_visit_v1",{})
	var flags: Dictionary = runtime.get("state",{}).get("ot",{}).get("flags",{})
	var gray: bool = pc == 6984
	if visit.get("normal_G892_zero") != true or visit.get("scene") != ref.scene \
			or visit.get("epoch") != runtime.get("epoch") or visit.get("visit_id") != runtime.get("visit_id") \
			or flags.get("905") != 0 or flags.get("892") != 0 or flags.get("787") != (0 if gray else 1) \
			or flags.get("788") != 0 or not Pictures.enabled(_catalog):
		return value
	var rows: Dictionary = _inherited_program._scene(ref.scene)
	var actor := _bridge_binding(rows,pc,"actor",flags)
	if actor.is_empty():
		return value
	actor["ot_portrait_effect_word"] = 1 if gray else 5
	var geometry: Dictionary = actor.geometry
	var rect: Array = geometry.native_origin + geometry.native_size
	var layer0 := {"asset":actor,"rect":rect,"canvas":[800,600],"clip_to_canvas":true,"z":20,"opacity":1.0}
	var restored: Dictionary = stage.merged({"layers":{"0":layer0},
		"ot_stage_scope":{"source":"OT","scene":ref.scene,"visit_id":runtime.visit_id}},true)
	if pc >= 6984:
		var background := _bridge_binding(rows,6896 if gray else 7356,"stage_visual",flags)
		if background.is_empty():
			return value
		var args := {"canvas":[800,600],"rect":[0,0] + background.geometry.native_size}
		if gray:
			args["ot_approx_bg_effects"] = {"processing_word":1}
		restored["background"] = {"asset":background,"args":args}
	# The old chapter preview may still hold its unshown KUR01H back page
	# with retired compound files. A settled native page retires this exact
	# pending projection. Never replace live shake, crossfade or opening state.
	var chapter: Dictionary = stage.get("chapter01",{})
	var pending: Dictionary = chapter.get("pending",{})
	if not pending.is_empty():
		var held: Dictionary = pending.get("layers",{})
		var phantom: Dictionary = held.get("0",{})
		var files: Dictionary = phantom.get("asset",{}).get("files",{})
		if chapter.has("opening") or chapter.get("phase") != 0 \
				or not chapter.get("transition",{}).is_empty() or not chapter.get("prior",{}).is_empty() \
				or not chapter.get("quake",{}).is_empty() or pending.get("background") != bg \
				or held.size() != 1 or not _bridge_coords(phantom.get("rect"),[171,19,459,581]) \
				or not _bridge_coords(phantom.get("canvas"),[800,600]) \
				or files.get("base") != "res://media/2f/2f15d8461973367215d5c2dea86785d21d3d204ae2a4320e3803d70fefefacd3.png" \
				or files.get("patch") != "res://media/08/080fe4037c6333ae2f086ddc637d3ae6fd25303d434dbe937dedd6b7cd289e3b.png":
			return value
		restored["chapter01"] = chapter.merged({"pending":{}},true)
	# Missing bindings keep the original, already playable view. The regular
	# scoped preflight runs again on the selected view before any live changes.
	if not Pictures.scoped_restore_failure(_catalog,restored).is_empty():
		return value
	return value.merged({"stage":restored},true)


func _bridge_binding(rows: Dictionary, pc: int, method: String, flags: Dictionary) -> Dictionary:
	var row: Dictionary = rows.get("ot-approx:s01_14j1.sob:%d" % pc,{})
	if row.get("origin_site",{}).get("offset") != pc or not _inherited_program.enabled(row.args,flags):
		return {}
	for op: Dictionary in row.operations:
		if op.method != method:
			continue
		var result := Pictures.bind_operation(_catalog,"s01_14j1.sob",row.origin_site,op)
		if not result.ok or result.bindings.size() != 1:
			return {}
		var asset: Dictionary = result.bindings.values()[0].duplicate(true)
		if not asset.get(Pictures.MARKER,false) or asset.get("image_selection_request",{}).get("site") != pc:
			return {}
		if method == "actor":
			asset = _catalog.admit_pc_portrait(asset,asset.image_selection_request)
		return asset
	return {}


static func _bridge_coords(values: Variant, expected: Array) -> bool:
	if not values is Array or values.size() != expected.size():
		return false
	for index: int in range(expected.size()):
		var n: Variant = values[index]
		if (not n is float and not n is int) or not is_finite(n) or absf(float(n)-float(expected[index])) > 0.01:
			return false
	return true


# The legacy overlay draws above the source compositor. Its own clock
# runs through the independent seed and releases to zero without changing
# either logical page. A restored pulse may have only the second leg left.
func _independent_under_pulse(pin: Dictionary) -> bool:
	var times: Array = pin.get("outgoing_pulse_ms",[])
	if times.size() != 2 or pin.get("initial_source_route",{}).get("independent_target_clear_group1") != true:
		return false
	var phases: Array = _stage._motion_specs.get(Stage.FADE_SLOT,{}).get("phases",[])
	if phases.size() not in [1,2] or phases[-1].get("alpha") != 0.0:
		return false
	var tail := float(phases[-1].get("duration",0.0))
	if tail <= 0.0 or tail > float(times[1])/1000.0 + 0.000001:
		return false
	if phases.size() == 1:
		return true
	var head := float(phases[0].get("duration",0.0))
	return phases[0].get("alpha") == 1.0 and head > 0.0 and head <= float(times[0])/1000.0 + 0.000001 \
		and is_equal_approx(tail, float(times[1])/1000.0)

# Only a bound main-story image can use the strict rendition comparison.
# The span independently verifies the exact asset, slot, use, raster and
# displayed texture, then performs its ordinary flag and wait checks.
func _jump_prior_bound() -> bool:
	var asset: Dictionary = _stage._background_data.get("asset",{})
	var req: Dictionary = asset.get("image_selection_request",{})
	var site: Variant = req.get("site")
	return asset.get(Pictures.MARKER) == true and req.get("source") == "OT" \
		and req.get("scene") == "s01_14k.sob" and (site == 788 or site == 5044 or site == 7644)

# Keep the serialized overlay and clock intact. At the first dialogue a
# quick save can catch the last legacy pulse before its clock runs out.
# Both legs of stage[41] are linear 1.2 s. Match the remaining durations
# to the actual saved opacity, not just a black tint or a fade direction.
func _jump_overlay_matches(stage: Dictionary) -> bool:
	var alpha: Variant = stage.get("black_alpha")
	var motion: Dictionary = stage.get("fade_motion",{})
	if not (alpha is float or alpha is int) or not is_finite(alpha) or alpha < 0 or alpha > 1:
		return false
	if motion.is_empty():
		return is_zero_approx(alpha)
	var parts: Variant = motion.get("phases")
	if motion.size() != 1 or not parts is Array or parts.size() not in [1,2]:
		return false
	for phase: Variant in parts:
		if not phase is Dictionary or phase.size() != 2 or not phase.has("alpha"):
			return false
		var duration: Variant = phase.get("duration")
		if not (duration is float or duration is int) or not is_finite(duration) or duration <= 0 or duration > 1.200001:
			return false
	if parts[-1].alpha != 0.0:
		return false
	if parts.size() == 1:
		return absf(float(alpha) - float(parts[0].duration)/1.2) <= 0.0001
	return parts[0].alpha == 1.0 and is_equal_approx(parts[1].duration,1.2) \
		and absf(float(alpha) - (1.0-float(parts[0].duration)/1.2)) <= 0.0001

# Old saves from a fast advance can still display 14j1's final, fully
# settled black front and its EC28 spare during the first four 14k shots.
# Project the actual source frame without re-entering either scene, changing
# the visit or writing a cue/CG receipt. A protected slot has no stage here.
func _jump_saved_view(runtime: Dictionary, value: Dictionary) -> Dictionary:
	var ref: Dictionary = runtime.get("reference",{})
	if ref.get("source") != "OT" or ref.get("scene") != "s01_14k.sob" or runtime.get("product_id") != "main" \
			or runtime.has("whole_upgrade_visit_v1") or runtime.get("entry_pending") != false \
			or not runtime.get("native_cursor",{}).is_empty() or _catalog == null or not Pictures.enabled(_catalog) \
			or _whole_upgrade_plan_sha != "bce295d23d6daa9a2347d8f9d30a9caf9408d63457a40fe9f56536e17a2bce13" \
			or _whole_upgrade_program_sha != "46446dcb3add4eac0a5a00cdb7ad846af6a513ba6b79bb58e494cb373cd341d3":
		return value
	var stage: Dictionary = value.get("stage",{})
	var prior: Dictionary = stage.get("ot_stage_scope",{})
	var visit: String = runtime.get("visit_id","")
	if not visit.is_valid_int() or visit.to_int() < 2 \
			or prior != {"source":"OT","scene":"s01_14j1.sob","visit_id":str(visit.to_int()-1)} \
			or stage.get("background",{}).get("asset",{}).get("solid_color") != 0 \
			or not _jump_overlay_matches(stage) or not is_zero_approx(stage.get("eye_amount",1.0)):
		return value
	var event: Dictionary = runtime.get("event",{})
	var approx: Dictionary = runtime.get("approx_visit_v1",{})
	var ot: Dictionary = runtime.get("state",{}).get("ot",{})
	var flags: Dictionary = ot.get("flags",{})
	if event.get("kind") != "line" or event.get("reference") != ref or event.get("step") != ref.get("step") \
			or event.get("visit_id") != visit or event.get("epoch") != runtime.get("epoch") \
			or runtime.get("normal_source_history_v1",{}) != {"schema":"ot-normal-source-history/1","epoch":runtime.epoch,"visit_id":visit} \
			or runtime.get("lighting_state_v1",{}).get("known") != true or not ot.get("replay_context",{}).is_empty() \
			or approx.get("normal_G892_zero") != true or approx.get("scene") != ref.scene \
			or approx.get("epoch") != runtime.epoch or approx.get("visit_id") != visit \
			or flags.get("905") != 0 or flags.get("892") != 0 or flags.get("787") != 0 or flags.get("788") != 0:
		return value
	for field: String in ["layers","pending_background","previous_background","previous_motion","eye_asset","eye_motion"]:
		if not stage.get(field,{}).is_empty():
			return value
	var chapter: Dictionary = stage.get("chapter01",{})
	var spare: Dictionary = chapter.get("pending",{})
	var owner: Dictionary = stage.get("ot_approx_stage",{})
	if chapter.has("opening") or chapter.get("phase") != 0 or not chapter.get("transition",{}).is_empty() \
			or not chapter.get("prior",{}).is_empty() or not chapter.get("quake",{}).is_empty() \
			or not spare.get("layers",{}).is_empty() or spare.get("background",{}).get("asset",{}).get("files",{}).get("main") != SavedBlack.SPARE \
			or owner.get("schema") != "wingless-ot-approx-stage-state/1" or owner.get("scope") != prior \
			or not owner.get("assets",{}).is_empty() or not owner.get("portrait_zoom_tasks",{}).is_empty() \
			or owner.get("extra_layers") != [{},{}] or owner.get("model",{}).get("publication_pending") != false \
			or not owner.get("transition",{}).get("active",{}).is_empty() or not owner.get("transition",{}).get("wait_context",{}).is_empty() \
			or not owner.get("effects",{}).get("camera",{}).is_empty() or not owner.get("effects",{}).get("pause",{}).is_empty():
		return value
	var frames: Dictionary = {"line-11":788,"line-13":788,"line-15":788,"line-17":788,"line-19":788,"line-21":788,"line-23":788,"line-25":788,"line-27":788,"line-29":788,"line-31":788,"line-33":788,"line-35":788,"line-37":788,"line-39":788,"line-41":788,"line-43":788,"line-45":788,"line-47":788,"line-49":788,"line-51":788,"line-53":788,"line-55":788,"line-57":788,"line-59":788,"line-61":788,"line-63":788,"line-65":788,"line-67":788,"line-69":788,"line-71":788,"line-73":788,"line-75":788,"line-77":788,"line-79":788,"line-81":788,"line-83":788,"line-85":788,"line-87":788,"line-89":788,"line-91":788,"line-93":788,"line-95":788,"line-97":788,"line-99":788,"line-104":5044,"line-106":5044,"line-108":5044,"line-110":5044,"line-112":5044,"line-114":5044,"line-116":5044,"line-118":5044,"line-120":5044,"line-122":5044,"line-124":5044,"line-126":5044,"line-128":5044,"line-130":5044,"line-132":5044,"line-134":5044,"line-136":5044,"line-138":5044,"line-140":5044,"line-142":5044,"line-144":5044,"line-146":5044,"line-148":5044,"line-150":5044,"line-152":5044,"line-154":5044,"line-156":5044,"line-161":7644,"line-163":7644,"line-165":7644,"line-167":7644,"line-169":7644,"line-171":7644,"line-173":7644,"line-175":7644,"line-177":7644,"line-179":7644,"line-181":7644,"line-183":7644,"line-185":7644,"line-187":7644,"line-189":7644,"line-191":7644,"line-193":7644,"line-195":7644,"line-197":7644,"line-199":7644,"line-201":7644,"line-203":7644,"line-205":7644,"line-207":7644,"line-209":7644,"line-211":7644,"line-213":7644,"line-215":7644,"line-217":7644,"line-219":7644,"line-221":7644,"line-223":7644,"line-225":7644,"line-227":7644,"line-229":7644,"line-231":7644,"line-233":7644,"line-235":7644,"line-237":7644,"line-239":7644,"line-241":7644,"line-243":7644,"line-245":7644,"line-247":7644,"line-249":7644,"line-251":7644,"line-253":7644,"line-255":7644,"line-257":7644,"line-259":7644,"line-261":7644,"line-263":7644,"line-265":7644,"line-267":7644,"line-269":7644,"line-271":7644,"line-273":7644,"line-275":7644,"line-277":7644,"line-279":7644,"line-281":7644,"line-283":7644,"line-285":7644,"line-287":7644,"line-289":7644,"line-291":7644,"line-296":13844,"line-298":13844,"line-300":13844,"line-302":13844,"line-304":13844,"line-306":13844,"line-308":13844,"line-310":13844,"line-312":13844,"line-314":13844,"line-316":13844,"line-318":13844,"line-320":13844,"line-322":13844,"line-324":13844,"line-326":13844,"line-328":13844,"line-330":13844,"line-332":13844,"line-334":13844,"line-336":13844,"line-338":13844,"line-340":13844,"line-342":13844,"line-344":13844,"line-346":13844,"line-348":13844,"line-350":13844,"line-352":13844,"line-354":13844,"line-356":13844,"line-358":13844,"line-360":13844,"line-362":13844,"line-364":13844,"line-366":13844,"line-368":13844}
	var pc: int = frames.get(ref.step,-1)
	if pc < 0:
		return value
	var row: Dictionary = _whole_upgrade_program._scene(ref.scene).get("ot-approx:s01_14k.sob:%d" % pc,{})
	if row.get("origin_site",{}).get("offset") != pc or row.origin_site.get("callee") != 108632 \
			or not _whole_upgrade_program.enabled(row.args,flags) or row.operations.size() != 1:
		return value
	var bound := Pictures.bind_operation(_catalog,ref.scene,row.origin_site,row.operations[0])
	if not bound.ok or bound.bindings.size() != 1:
		return value
	var asset: Dictionary = bound.bindings.values()[0]
	if asset.get(Pictures.MARKER) != true or asset.get("image_selection_request",{}).get("site") != pc \
			or not _bridge_coords(asset.geometry.native_size,[800,600]) or _catalog.texture(asset) == null:
		return value
	var restored := stage.duplicate(false)
	# Retire only the obsolete renderer. Keep the historical selector.
	restored.erase("ot_stage_scope")
	restored.erase("ot_approx_stage")
	restored.erase("chapter01")
	if not owner.get("dynamic_selector",{}).get("choices",{}).is_empty():
		restored["ot_dynamic_selector"] = owner.dynamic_selector.duplicate(true)
	restored["background"] = {"asset":asset,"args":{"canvas":[800,600],"rect":[0,0,800,600]}}
	return value.merged({"stage":restored},true)


func _open_notice_device()->bool:
	if _ota_notice!=null:return true
	if _ota_staff==null or _ota_staff.get_parent()!=self or not is_node_ready():return false
	var klass:=preload("res://fast/shelf.gd").obtain("res://formal/ota_notice_view.gd")
	if klass==null:return false
	_ota_notice=klass.new()
	add_child(_ota_notice)
	move_child(_ota_notice,_ota_staff.get_index())
	_ota_notice.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_ota_notice.set_paused(_paused)
	return true


func _bind_np_media(muted:bool, index:Dictionary={})->void:
	_np_media.configure(_catalog,index)
	_np_mute=muted
	_np_bound=true
	if _np_stage!=null:
		_np_stage.use_media(self,_np_media,muted)
		_np_stage.set_paused(_paused)


func _install_np_stage()->void:
	var display:=preload("res://fast/shelf.gd").obtain("res://formal/np_r10_presentation.gd")
	if display==null:return
	_np_stage=display.new()
	add_child(_np_stage)
	move_child(_np_stage,_movie.get_index())
	_np_stage.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	if _np_bound:_np_stage.use_media(self,_np_media,_np_mute)
	_np_stage.set_paused(_paused)
