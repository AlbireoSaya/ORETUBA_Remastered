extends RefCounted
const FastRoute:=preload("res://fast/route.gd")
const ReceiptFields := preload("res://formal/receipt_fields.gd")
const FastArchive := preload("res://fast/archive.gd")
const Refusal := preload("res://formal/otr_refusal.gd")

signal entered(reference: Dictionary, bookmark: Dictionary)
signal transitioned(previous: Dictionary, reference: Dictionary)
signal ota_source_committed(reference: Dictionary, detail: Dictionary)
signal persistent_gallery_changed(flag: int)
signal first_ot_gallery_write(flag: int)
signal ota_line_read_added

const FlowProductProgress = preload("res://formal/flow_product_progress.gd")
const FlowSourceEntry := preload("res://formal/flow_source_entry.gd")
const ClearedChapters := preload("res://formal/cleared_chapter_select.gd")
const OTAGalleryEntry := preload("res://formal/ota_gallery_entry.gd")
const DataPaths = preload("res://formal/data_paths.gd")
const ExecutionStore = preload("res://formal/trial_ota_store.gd")
const Manuscript := preload("res://formal/manuscript.gd")
const ScriptTextFormat := preload("res://formal/script_text_format.gd")
const FlowNavigation = preload("res://formal/vendor/flow_navigation.gd")
const UIEntry=preload("res://formal/ot_ui_entry_pin.gd")
const SessionCues = preload("res://formal/session_cues.gd")
const SavedLineStage := preload("res://formal/ot_saved_line_stage.gd")
const LightingWriteCaps = preload("res://formal/ot_lighting_write_capabilities.gd")
const CGWriteCaps = preload("res://formal/ot_cg_write_capabilities.gd")
const OTAProgram = preload("res://formal/side_ota_chapter_program.gd")
const OTARoute13Choice = preload("res://formal/side_ota_route13_choice.gd")
const OTACompiled = preload("res://formal/ota_compiled_program.gd")
const SNAPSHOT_SCHEMA := "wingless-session/1"
const NP_R10_SHA := ExecutionStore.NP_R10_SHA
const NP_TITLE_ENTRY := "title._bp/FILE/2670"
const MAX_INTERNAL_STEPS := 1024
const OT_HOST_PATH := "res://formal/controls.gd"
const OT_OPENING_HOST_PATH := "res://formal/controls_ot.gd"
const OT_OPENING_SCENE := "s00_00.sob"
const OT_LINE_SOUND_PATH := "res://formal/ot_g850.gd"
const OT_EFFECTS_SETTING := "h9_3_2"
const OT_OPENING_ENTRY := "g08:ot_s00_00:bgm[0]"
const OT_OPENING_SCENE_SHA := "a0092f59bbb07f46c53ebf2f3f581a34131face40cdf3879f38fe1d10ce7ace6"
const OT_OPENING_CUE_SHA := "918e9901f856c9762a7ecebb8a9933e36818e47ee813bac7b6cd51c2c9a3c9e7"
const SIDE_HOST_PATH := "res://formal/side_host.gd"
const OT_PROLOGUE_BGM_FALLBACK := "g08:ot_s00_00:bgm[0]"
const OT_FIRST_BG_FALLBACK := "g08:ot_s01_01a:bg[0]"
const OT_SECOND_BG_FALLBACK := "g08:ot_s01_02a:bg[0]"
const OT_SECOND_ENTRY_FALLBACK := "g08:ot_s01_02a:stage[0]"
const OT_SECOND_SCENE := "s01_02a.sob"
const OT_SECOND_SOURCE_SHA := "1179d8b9f9e62fc15fb07480813c861cd742fbb9793b67ea75f9b0c3c2463ee9"

var _store := ExecutionStore.new()
var _flow := FlowNavigation.new()
var _cleared_chapters: RefCounted
var _cues := SessionCues.new()
var _otr_chapter_donor: RefCounted
var _otr_visual_live: RefCounted
var _otr_route_audio := preload("res://formal/otr_route_audio_residual.gd").new()
var _otr_aya06: RefCounted
var _np_r10 := false
var _np_settings: Dictionary = {}


func set_np_r10_settings(settings: Dictionary) -> void:
	_np_settings.clear()
	for key: String in ["voice_enabled", "voice_wait_enabled", "effects_enabled", "ask_read_skip"]:
		if settings.get(key) is bool:
			_np_settings[key] = settings[key]


func np_r10_live_context(request: Dictionary) -> Dictionary:
	if not _np_r10 or request.is_empty() or _event.get("action", {}).get("np_request") != request:
		return {}
	var current: Dictionary = _state.get("side", {}).get("NP", {})
	return {"np_r10": current.merged(_np_settings, true)}


func np_r10_page_context(ref: Dictionary) -> Dictionary:
	if (not _np_r10 or _event.get("kind") != "line" or ref.get("epoch") != _epoch
			or ref.get("visit_id") != _visit_id or ref.get("step") != _reference.get("step")):
		return {}
	var fields: Dictionary = _state.get("side", {}).get("NP", {})
	var result: Dictionary = {}
	if _event.get("np_prior_read") is bool:
		result["seen"] = _event["np_prior_read"]
	if _np_settings.get("voice_wait_enabled") is bool:
		result["pref_wait"] = _np_settings["voice_wait_enabled"]
	if fields.get("ending_skip_input_gate") is bool:
		result["c210"] = fields["ending_skip_input_gate"]
	if fields.get("script_voice_wait_forced") is bool:
		result["script_forced"] = fields["script_voice_wait_forced"]
	return result


func np_r10_note_page_read(ref: Dictionary) -> bool:
	if np_r10_page_context(ref).is_empty():
		return false
	var node: String = _reference["step"]
	var bank: Dictionary = _profile.get("np_r10_page_read", {})
	if bank.get(node) == true:
		return false
	bank[node] = true
	_profile["np_r10_page_read"] = bank
	var runtime_profile: Dictionary = _state.get("profile", {})
	runtime_profile["np_r10_page_read"] = bank.duplicate()
	_state["profile"] = runtime_profile
	return true


func np_r10_active_driver_ticket() -> Dictionary:
	if not _np_r10 or _event.get("kind") != "action" or _reference.get("step") != "end_oretuba/CODE/1624":
		return {}
	if _state.get("side", {}).get("NP", {}).get("ending_skip_input_gate") != true:
		return {}
	return _event.get("action", {}).get("np_request", {}).duplicate()


func np_r10_storage_allowed(mode: String) -> bool:
	if not _np_r10:
		return true
	if mode not in ["load", "save"]:
		return false
	return _state.get("side", {}).get("NP", {}).get(mode + "_permission") == true
# Isolated OTV preview admission; absent unless explicit QA/product opt-in.
var _otv_candidate_view
var _otv_cg_caps
var _otv_candidate_media_check:Callable
var _otv_candidate_first_read:=false
var _otv_candidate_visual_preview_only:=false
var _otv_candidate_visit:Dictionary={}
var _otv_source_loader: Callable
var _otv_source_route := false
const OTV_SOURCE_SAVE := "wingless-otv-source-prefix/1"

func _otv_saved_prefix_valid(bookmark: Dictionary) -> bool:
	var prefix: Variant = bookmark.get("otv_source_prefix")
	var ref: Dictionary = bookmark.reference
	var side: Variant = bookmark.state.get("side")
	if not side is Dictionary or not side.get("OTV") is Dictionary:
		return false
	var ack: Variant = side.OTV.get("ack")
	if not ack is Dictionary or not is_same(ack.get("epoch"), bookmark.epoch) \
			or not is_same(ack.get("target"), "S01_14J2") or not is_same(ack.get("consumed"), true):
		return false
	if not prefix is Dictionary or not is_same(prefix.get("schema"), OTV_SOURCE_SAVE) \
			or bookmark.product_id != "main" or not is_same(ref.get("source"), "OTV") \
			or not is_same(prefix.get("scene"), ref.get("scene")) or not is_same(prefix.get("line"), ref.get("step")) \
			or not is_same(prefix.get("epoch"), bookmark.epoch) or not is_same(prefix.get("visit_id"), bookmark.visit_id) \
			or not is_same(prefix.get("entry", false), bookmark.entry_pending) \
			or not prefix.get("completed") is Array or prefix.completed.size() > 768:
		return false
	for id: Variant in prefix.completed:
		if not id is String or id.is_empty():
			return false
	if bookmark.entry_pending:
		return bookmark.event.is_empty() and bookmark.resume.is_empty() and prefix.completed.is_empty()
	return bookmark.event.get("kind") == "line" and bookmark.resume.get("origin") == "step"


# Keep the current Session, stage and actor visit together until the target
# has supplied every cue leading to its saved line and all required media.
func _prepare_otv_restore(bookmark: Dictionary) -> Dictionary:
	if not _otv_source_loader.is_valid():
		return {}
	var binding: Dictionary = _otv_source_loader.call()
	if binding.is_empty():
		return {}
	var doc := _load_target_scene(bookmark.reference, false, false, null, false, true)
	if doc.is_empty():
		return {}
	var admit := {"source": "OTV", "scene": bookmark.reference.scene, "entry": doc.entry,
		"normal_source_entry": true, "visual_preview_only": true, "allow_actor_count_projection": true,
		"movie_boundary_preview": true, "fresh_normal_no_jump": true, "chapter_prompt_absent": true,
		"exact_donor_ack": false, "epoch": bookmark.epoch, "visit_id": bookmark.visit_id}
	var plan: Dictionary = binding.view.prepare_scene(doc, admit, bookmark.otv_source_prefix)
	if plan.is_empty():
		var error: Dictionary = binding.view.last_error
		if error.get("missing_audio", false):
			return {"reason": "美咲篇的背景音乐或音效无法读取，请检查游戏资源。"}
		if not error.get("missing", []).is_empty():
			return {"reason": "美咲篇的画面素材无法读取，请检查游戏资源。"}
		return {}
	return {"binding": binding, "admit": admit, "plan": plan}


func _resume_otv_source_prefix(staged: Dictionary, saved: Dictionary) -> void:
	_bind_otv_source_route(staged.binding)
	staged.admit.epoch = _epoch
	_otv_candidate_view.activate(staged.plan, staged.admit, true)
	if saved.get("entry") == true:
		_reference["step"] = _scene.get("cue_leading", {}).get(_reference.step, _reference.step)
	_otv_candidate_visit = staged.admit
	_otv_candidate_first_read = false


func set_otv_source_loader(loader: Callable) -> void:
	_otv_source_loader = loader

func _open_otv_source_route() -> void:
	if not _otv_source_loader.is_valid():
		return
	var binding: Dictionary = _otv_source_loader.call()
	if binding.is_empty():
		return
	_bind_otv_source_route(binding)

func _bind_otv_source_route(binding: Dictionary) -> void:
	_otv_candidate_view = binding.view
	_otv_cg_caps = binding.cg_caps
	_otv_candidate_media_check = binding.bgm_preflight
	_otv_candidate_visual_preview_only = true
	_otv_candidate_first_read = true
	_otv_source_route = true

func _otv_candidate_live()->bool:
	return _otv_candidate_visit.get("epoch")==_epoch and _otv_candidate_visit.get("visit_id")==_visit_id and _reference.get("source")=="OTV" and _reference.get("scene")==_otv_candidate_visit.get("scene")

var _pre_r17_cues: RefCounted
var _legacy_ot_view := false

func uses_legacy_ot_view() -> bool:
	return _legacy_ot_view and _reference.get("source") == "OT"

func _compiled_chapter_owns(ref: Dictionary) -> bool:
	return _legacy_ot_view and _chapter01.owns(ref)

var _chapter01: RefCounted
var _deferred_chapter_settings: Array[Dictionary] = []
var _ota_eye: RefCounted
var _ota_eye_configured := false
var _ot_line_sound: RefCounted
var ot_line_sound: RefCounted:
	get:
		if _ot_line_sound == null:
			var script := load(OT_LINE_SOUND_PATH) as Script
			if script != null and script.can_instantiate():
				_ot_line_sound = script.new()
		return _ot_line_sound
	set(value):
		_ot_line_sound = value
var _ot_effects_setting := 1
var _ota_voice_enabled := true
var _ota_confirm_modifier_ctrl := false
var _lighting_writes := LightingWriteCaps.new()
var _lighting_state_known := false
var _replay_completed_line:Dictionary={}
var _replay_prefix_pending:Dictionary={}
var _replay_prefix_done:Dictionary={}

func _clear_replay_prefix()->void:
	_replay_prefix_pending={}
	_replay_prefix_done={}

func _offer_replay_prefix(row:Dictionary)->Dictionary:
	var expected:Dictionary=_ot_host.replay_prefix_expected(row.scene)
	if expected.is_empty() or expected.source_sha256!=row.child_source_sha256 or int(expected.continuation_pc)!=row.entry.entry_pc or expected.first_line!=row.entry.first_line or expected.normal_only_old_owner_ids!=row.normal_only_old_owner_ids:
		return _block("回想源前段合同不匹配")
	var op:="%s/%s/replay-prefix/%s"%[_epoch,_visit_id,row.scene]
	_replay_prefix_pending={"operation_id":op,"epoch":_epoch,"visit_id":_visit_id,"scene":row.scene,"anchor":_reference.duplicate(true),"expected":expected}
	_offer_action({"command":"ot.gallery_replay_prefix","wait":"complete","args":{"operation_id":op,"state":_state.duplicate(true)}},{"id":op},"replay_prefix",null,{"operation_id":op})
	return current()

func _complete_replay_prefix(receipt:Dictionary)->Dictionary:
	var p:Dictionary=_replay_prefix_pending
	if p.is_empty() or not _replay_prefix_done.is_empty() or p.epoch!=_epoch or p.visit_id!=_visit_id or p.scene!=_reference.get("scene") or p.anchor!=_reference:
		return _block("回想前段与当前访次不匹配")
	var row:Dictionary=_ot_host.gallery_replay_row(_state,_epoch,_visit_id)
	var expected:Dictionary=p.expected
	if row.is_empty() or receipt.get("operation_id")!=p.operation_id or receipt.get("epoch")!=_epoch or receipt.get("visit_id")!=_visit_id or receipt.get("scene")!=row.scene or receipt.get("source_sha256")!=expected.source_sha256 or receipt.get("status")!="source_replay_prefix_complete" or receipt.get("continuation_pc")!=int(expected.continuation_pc) or receipt.get("first_line")!=expected.first_line or receipt.get("source_writes")!=expected.writes or receipt.get("normal_only_old_owner_ids")!=expected.normal_only_old_owner_ids or receipt.get("retained_first_line_g850")!=expected.retained_first_line_g850:
		return _block("回想原前段完成回执不符")
	var rs:Variant=receipt.get("source_receipts")
	if not rs is Array or rs.size()!=expected.commands.size():return _block("回想前段演出回执不全")
	for i in rs.size():
		var r:Dictionary=rs[i]
		var c:Dictionary=expected.commands[i]
		if r.get("pc")!=c.pc or r.get("kind")!=c.kind or r.get("receipt",{}).get("ok")!=true:return _block("回想前段演出回执次序不符")
		var status:String=r.receipt.get("status","")
		if c.kind=="audio_bgm":
			if status not in ["playing","retained"] or r.receipt.get("site")!=int(c.pc) or r.receipt.get("track")!=int(c.action.args.track) or r.receipt.get("intro")!=c.action.args.intro or r.receipt.get("loop")!=c.action.args.loop or r.receipt.get("fade_ms")!=int(c.action.args.fade_ms):return _block("回想前段原音乐任务不符")
		elif status!="ot_stage_approx_complete" or r.receipt.get("program_id")!=c.row.id:return _block("回想前段演出任务未完成")
	var flags:Dictionary=_state.ot.flags.duplicate(true)
	for w:Dictionary in expected.writes:
		var key:=str(int(w.guard.flag))
		if (w.guard.has("equals") and flags.get(key)!=w.guard.equals) or (w.guard.has("not_equals") and flags.get(key)==w.guard.not_equals):return _block("回想前段源写入条件变化")
		flags[str(int(w.flag))]=int(w.value)
	_state.ot.flags=flags
	_replay_prefix_done={"epoch":_epoch,"visit_id":_visit_id,"scene":row.scene,"operation_id":p.operation_id}
	_replay_prefix_pending={}
	if row.scene=="s01_02f2.sob" and int(expected.continuation_pc)==1108 and expected.first_line=="line-21":
		_reference_audio_entry={"scene":row.scene,"epoch":_epoch,"visit_id":_visit_id,"mode":"replay_prefix"}
	_event={};_resume={}
	return _pump()


func _replay_active()->bool:
	return not _state.get("ot",{}).get("replay_context",{}).is_empty()

func replay_projection_active()->bool:
	return _replay_active() or _event.get("kind")=="gallery"


var _gallery_np_return := Callable()


func bind_gallery_np_return(check := Callable()) -> void:
	_gallery_np_return = check


func boot_np_gallery_recall(root: String, close_at: Callable) -> Dictionary:
	if _age_enabled:
		var canonical := "NP:np-v101-bgi1539:data01100.arc:"+root.get_slice("/",0)
		if _age_rating == null or not _age_rating.ready or _age_rating.chapter_locked(canonical):
			return _block("此回想在全年龄模式下不可直接打开。")
	if root.is_empty() or not close_at.is_valid():
		return {}
	return _boot_product("np-asuka", "", false, {"root": root, "close_at": close_at})


func abandon_ot_replay_projection()->void:
	_clear_source_dialogue()
	_reference_audio_entry={}
	_clear_replay_prefix()
	_normal_source_origin_known=false
	if not replay_projection_active():return
	# Explicit product exit, not source MAIN+1364 normal return.
	_reference={};_scene={};_event={};_resume={};_stack.clear();_native_cursor={};_replay_completed_line={}
	_state=_ot_host.initial_state(_profile.duplicate(true))

func open_ot_replay_gallery(page:int=0,mode:int=7,confirmed_title_projection:=false)->Dictionary:
	if _age_enabled:
		return _block("请从鉴赏进入全年龄模式可用的回想。")
	_clear_source_dialogue()
	_reference_audio_entry={}
	if not _prepare() or not is_instance_valid(_ot_host) or not _ot_host.has_method("gallery_replay_slots") or mode!=7 or page not in [0,1]:return _block("回想菜单原模式不可用")
	if _replay_active() or (not confirmed_title_projection and not _reference.is_empty() and _event.get("kind") not in ["end","title","gallery"]):return current()
	_sync_profile()
	_cold_opening_epoch = ""
	_normal_source_origin_known=false
	_product="main"
	_np_r10 = false
	_legacy_ot_view = false
	_epoch=_new_epoch()
	_reference={};_scene={};_event={};_resume={};_stack.clear();_native_cursor={}
	_visit_id="";_visit_counter=0
	_state=_ot_host.initial_state(_profile.duplicate(true))
	return _offer_replay_gallery(page,mode,-1)

func _offer_replay_gallery(page:int,mode:int,selected:int)->Dictionary:
	_nonce+=1
	_event={"kind":"gallery","source":"OT","scene":"gallery.sob","step":"","epoch":_epoch,"token":"gallery/%s/%d"%[_epoch,_nonce],"page":page,"mode":mode,"selected_index":selected,"slots":_ot_host.gallery_replay_slots(_profile,page,mode),"reference_projection":true}
	_resume={}
	return current()

func set_ot_replay_page(page:int,token:String)->Dictionary:
	if _event.get("kind")!="gallery" or _event.get("token")!=token or page not in [0,1]:return current()
	return _offer_replay_gallery(page,7,-1)

func select_ot_replay(index:int,mode:int,action:int,token:String)->Dictionary:
	if _age_enabled:
		return current()
	if _event.get("kind")!="gallery" or _event.get("token")!=token or _event.get("mode")!=7:return current()
	var row:Dictionary={}
	for item:Dictionary in _event.slots:
		if item.index==index:row=item
	if row.is_empty() or not row.enabled or mode!=7 or action!=row.H699_action:return current()
	# Controller derives source parent only after the actual current menu receipt.
	var future:=_crypto.generate_random_bytes(16).hex_encode()
	var plan:Dictionary=_ot_host.begin_gallery_replay(_profile,int(_event.page),index,mode,action,future,"1")
	if plan.get("kind")!="jump" or not _flow.begin_epoch(future):return current()
	_clear_suffix()
	_normal_source_origin_known=false
	_source_ui_entry={}
	_epoch=future;_visit_id="";_visit_counter=0;_reference={};_scene={};_event={};_resume={};_stack.clear();_native_cursor={}
	_state=plan.state;_replay_completed_line={}
	_whole_upgrade_visit={};_whole_upgrade_live=false;_whole_upgrade_history=false
	_tail_ledger=[];_tail_visit_live=false;_clear_replay_prefix()
	_cg_source_predecessor={};_cg_span_pending={};_cg_span_receipt={};_stage_entry_context={};_stage_mode={};_stage_span_completed={};_stage_span_visit={};_approx_visit={};_approx_completed={}
	_lighting_state_known=_lighting_writes.initial_defaults_valid(_state);_lighting_visit={}
	_reference_audio_visit_mode=_reference_audio_configured;_reference_audio_predecessor={};_reference_audio_entry={}
	if not _seek(plan.target):return current()
	var replay_row:Dictionary=_ot_host.gallery_replay_row(_state,_epoch,_visit_id)
	if replay_row.is_empty():return _block("回想原入口不符")
	if replay_row.entry.mode=="source_replay_prefix_candidate":return _offer_replay_prefix(replay_row)
	return _pump()

var _lighting_visit:Dictionary={}
var _cg_writes := CGWriteCaps.new()
var _otr_state_writes: RefCounted
var _otr_state_write_receipts:Array=[]
var _cg_source_predecessor:Dictionary={}
var _cg_source_entry:Dictionary={}
var _hosts: Array[Object] = []
var _ot_host: Object
var _side_host: Object
var _ready := false
var _native_eye_script: Script
var _eye14a_script: Script
var _chapter01_script: Script
var _independent_se_script: Script
var _ota_targeted_page_script: Script
var _ota_control_ops_script: Script
var _ota_menu_script: Script
var _ota_service_script: Script
var _ota_notice_script: Script
var _ota_gallery_script: Script
var _ota_eye_script: Script
var _ota_shared_voice_script: Script
var _execution_index: Dictionary = {}
var _cold_opening_epoch := ""
var _error := ""
var _digest := ""
var _epoch := ""
var _visit_id := ""
var _visit_counter := 0
var _nonce := 0
var _product := ""
var _profile: Dictionary = {}
var _state: Dictionary = {}
var _stack: Array = []
var _reference: Dictionary = {}
var _native_cursor: Dictionary = {}
var _stage_entry_context: Dictionary = {}
var _stage_mode: Dictionary = {}
var _stage_span_completed: Dictionary = {}
var _otr_span_visit:Dictionary={}
var _otr_restored_visual_visit: Dictionary = {}
var _otr_audio_completed:Dictionary={}
var _stage_span_visit: Dictionary = {}
var _approx_visit: Dictionary = {}
const OPTIONAL_INITIAL_TAIL_TARGETS := ["s01_04a.sob", "s04_26b.sob", "s04_26c.sob"]
var _inherited_tail: RefCounted
var _tail_ledger:Array=[]
var _tail_visit_live:=false
var _restored_tail: Dictionary = {}
var _whole_upgrade_visit:Dictionary={}
var _whole_upgrade_live:=false
var _whole_upgrade_history:=false
var _whole_upgrade_preflight:Callable
var _source_live_owner_dialogue_return:Callable
var _normal_source_origin_known := false
var _approx_completed: Dictionary = {}
# Volatile source suffix ownership; never saved or reconstructed from history.
var _suffix_pending:Dictionary={}
var _suffix_attested:Dictionary={}
var _cg_span_pending: Dictionary = {}
var _cg_span_receipt: Dictionary = {}
var _scene: Dictionary = {}
var _entry_pending := false
var _event: Dictionary = {}
var _resume: Dictionary = {}
var _crypto := Crypto.new()
var _reference_audio_configured:=false
var _reference_audio_visit_mode:=false
var _reference_audio_predecessor:Dictionary={}
var _reference_audio_entry:Dictionary={}
var _source_ui_entry:Dictionary={}
var _source_dialogue_previous:Dictionary={}
var _ot_recall_read := preload("res://formal/ot_recall_completion.gd").new()
var _source_dialogue_bridge:Dictionary={}

func _clear_source_dialogue()->void:
	_cg_source_entry={}
	_source_dialogue_previous={}
	_source_dialogue_bridge={}

func _source_dialogue_path(pin:Dictionary)->bool:
	if _product!="main" or _reference.get("source")!="OT" or _reference.get("scene")!=pin.get("source_scene") or pin.get("entry_step")!=_scene.get("entry") or not _normal_source_origin_known or _approx_visit.get("normal_G892_zero")!=true or _state.get("ot",{}).get("flags",{}).get("892")!=0 or _state.get("ot",{}).get("flags",{}).get("905")!=0:return false
	var step:Dictionary=_store.step_at(_scene,str(pin.get("line_id","")))
	if step.get("kind")!="line" or step.get("command")!="ot.source_dialogue":return false
	for key:String in ["line_id","source_scene","previous_line","base_previous_line","following_anchor","entry_step","source_h462_pc","source_text_sha256"]:
		if not pin.has(key) or pin[key]!=step.get("source_dialogue",{}).get(key):return false
	if _source_dialogue_bridge.get("line_id")==pin.line_id and _source_dialogue_bridge.get("epoch")==_epoch and _source_dialogue_bridge.get("visit_id")==_visit_id:return true
	var prior:Dictionary=_source_dialogue_previous
	if pin.previous_line=="":
		if _reference_audio_entry.get("mode")!="normal" or _reference_audio_entry.get("scene")!=pin.source_scene or _reference_audio_entry.get("epoch")!=_epoch or _reference_audio_entry.get("visit_id")!=_visit_id:return false
	elif prior.get("source")!="OT" or prior.get("scene")!=pin.source_scene or prior.get("step")!=pin.previous_line or prior.get("epoch")!=_epoch or prior.get("visit_id")!=_visit_id:return false
	_source_dialogue_bridge={"line_id":pin.line_id,"epoch":_epoch,"visit_id":_visit_id,"phase":"before"}
	return true

func _cg_source_bridge_receipt(pin:Dictionary)->Dictionary:
	if not pin.has("required_source_dialogue"):return {}
	var req:Dictionary=pin.required_source_dialogue
	if _source_dialogue_bridge.get("line_id")!=req.line_id or _source_dialogue_bridge.get("epoch")!=_epoch or _source_dialogue_bridge.get("visit_id")!=_visit_id or _source_dialogue_bridge.get("phase")!="completed":return {}
	if _source_dialogue_previous.get("source")!="OT" or _source_dialogue_previous.get("scene")!=pin.scene or _source_dialogue_previous.get("step")!=req.line_id or _source_dialogue_previous.get("epoch")!=_epoch or _source_dialogue_previous.get("visit_id")!=_visit_id:return {}
	return _source_dialogue_bridge.merged({"source":"OT","scene":pin.scene}) if _source_dialogue_path(req) else {}

func _source_dialogue_audio_ready(previous:String,preflight:Dictionary)->bool:
	var pin:Dictionary=preflight.get("bridge",{})
	if pin.is_empty() or not _source_dialogue_path(pin):return false
	match preflight.get("phase"):
		"before":return previous==pin.previous_line and _source_dialogue_bridge.phase=="before"
		"after":return previous==pin.line_id and _source_dialogue_bridge.phase=="completed"
		"owner":return previous==pin.base_previous_line and _source_dialogue_bridge.phase in ["before","completed"]
	return false

func _offer_omitted_source_line(step:Dictionary)->void:
	var pin:Dictionary=step.get("source_dialogue",{})
	if pin.get("exclude_otr_coda") == true and is_instance_valid(_ot_host) and _ot_host._r_coda_owns(_reference, _state, _epoch):
		_step_forward()
		return
	if not _source_dialogue_path(pin) or _source_dialogue_bridge.phase!="before":
		_step_forward();return
	var line:=_store.read_line(_scene,step)
	if line.is_empty():_block("补正文源字无法读取");return
	_reference_audio_entry={}
	_source_ui_entry={}
	line["source_dialogue"]=pin.duplicate(true)
	_source_dialogue_bridge.phase="presented"
	_event=_event_for("line",line)
	_resume={"step":step.duplicate(true),"origin":"step","owner":""}

var _reference_audio_preflight:Callable
var _reference_audio_preflight_cache:Dictionary={}

func set_whole_upgrade_preflight(provider:Callable)->void:
	_whole_upgrade_preflight=provider

func set_source_live_owner_dialogue_return(provider:Callable)->void:
	_source_live_owner_dialogue_return=provider


func set_reference_audio_preflight(provider:Callable)->void:
	_reference_audio_preflight=provider
	_reference_audio_preflight_cache.clear()

func set_reference_audio_configured(enabled:bool)->void:
	_reference_audio_configured=enabled
	if not enabled:
		_reference_audio_visit_mode=false
		_reference_audio_predecessor={}
		_reference_audio_entry={}

func reference_audio_visit_mode()->bool:
	return _reference_audio_visit_mode and _reference_audio_configured

func reference_audio_words()->Dictionary:
	if not reference_audio_visit_mode() or _reference.get("source")!="OT":return {}
	var flags:Dictionary=_state.get("ot",{}).get("flags",{})
	for k in ["905","914","915"]:
		if not flags.get(k) is int:return {}
	return {"G905":flags["905"],"G914":flags["914"],"G915":flags["915"]}

func _reference_audio_ready(previous:String, preflight:Dictionary)->bool:
	if not reference_audio_visit_mode():return false
	if preflight.get("scope")=="source_dialogue_bridge":
		if not _source_dialogue_audio_ready(previous,preflight):return false
	elif previous.is_empty():
		var e:Dictionary=_reference_audio_entry
		if preflight.get("scope")!="normal_source_entry" or preflight.get("entry_step")!=_scene.get("entry") or e.get("scene")!=_reference.get("scene") or e.get("epoch")!=_epoch or e.get("visit_id")!=_visit_id or _reference.get("source")!="OT":return false
		if e.get("mode")=="normal":
			if not _normal_source_origin_known or _approx_visit.get("normal_G892_zero")!=true or _state.get("ot",{}).get("flags",{}).get("892")!=0:return false
		elif e.get("mode")=="replay_prefix":
			if e.scene!="s01_02f2.sob" or preflight.get("replay_prefix_pc")!=1108 or preflight.get("first_line")!="line-21" or not _replay_active() or _state.ot.flags.get("892")!=1 or _replay_prefix_done.get("epoch")!=_epoch or _replay_prefix_done.get("visit_id")!=_visit_id or _replay_prefix_done.get("scene")!=e.scene:return false
		else:return false
	else:
		if _reference_audio_predecessor.get("step")!=previous or _reference_audio_predecessor.get("scene")!=_reference.get("scene") or _reference_audio_predecessor.get("source")!="OT" or _reference_audio_predecessor.get("epoch")!=_epoch or _reference_audio_predecessor.get("visit_id")!=_visit_id:return false
	var words:=reference_audio_words()
	if words.is_empty() or words.G905!=0 or words.G914!=0 or words.G915!=0:return false
	if not preflight.get("group_id") is String or preflight.group_id.is_empty() or not preflight.get("assets") is Array or not _reference_audio_preflight.is_valid():return false
	var key:String=_epoch+"/"+_visit_id+"/"+str(preflight.group_id)
	if not _reference_audio_preflight_cache.has(key):
		_reference_audio_preflight_cache[key]=_reference_audio_preflight.call(preflight.assets)==true
	return _reference_audio_preflight_cache[key]==true



func products() -> Array[Dictionary]:
	var entries: Array[Dictionary] = []
	entries.append({"id": "trial-ot-s01", "label": "OT 试玩 · 本篇第一章"})
	entries.append({"id": "trial-ota-11", "label": "OTA 试玩 · 鹰志后日谈"})
	var path := DataPaths.flow_dir().path_join("产品入口.json")
	var index: Variant = JSON.parse_string(FastArchive.get_file_as_string(path))
	if not index is Dictionary or index.get("schema") != "g01-product-entries/1":
		return entries
	for row: Variant in index.get("entries", []):
		if row is Dictionary and row.get("listing") == "always":
			entries.append(row.duplicate(true))
	return entries


# Ephemeral normal fresh opening source entry; never bookmark-rebased.
var _opening_custody_fresh_epoch:String=""
var _opening_custody_receipt:Dictionary={}
func opening_page_custody_receipt()->Dictionary:
	if _reference.get("source")=="OT" and _reference.get("scene")=="s01_01a.sob" and _visit_id=="2" and _opening_custody_receipt.get("epoch")==_epoch:return _opening_custody_receipt.duplicate(true)
	return {}

func boot_flow_route(entry_id: String) -> Dictionary:
	if _age_enabled and (_age_rating == null or not _age_rating.ready or _age_rating.chapter_locked(entry_id)):
		return _block("此章节在全年龄模式下不可直接打开。")
	if not FlowSourceEntry.known(entry_id):
		return {"kind": "blocked", "reason": "没有这个原篇章入口。"}
	_sync_profile()
	if not FlowSourceEntry.allowed(entry_id, _profile):
		return {"kind": "blocked", "reason": "尚未达到该原篇章的开放条件。"}
	if entry_id == FlowSourceEntry.NP_ENTRY:
		return boot("np-asuka")
	return _boot_product("after-story", entry_id)


func cleared_chapter_rows(profile_domain: String) -> Array[Dictionary]:
	if profile_domain != ClearedChapters.DOMAIN or not _prepare_cleared_chapters():
		return []
	_sync_profile()
	return _cleared_chapters.listing(_store, _profile)


func cleared_chapter_offer(id: String, profile_domain: String) -> Dictionary:
	if profile_domain != ClearedChapters.DOMAIN or not _prepare_cleared_chapters():
		return {}
	# Availability is view-only, and it may be queried for every visible card.
	return _cleared_chapters.offer(id, _store, _profile)


func cleared_chapter_selection(id: String, profile_domain: String) -> Dictionary:
	if profile_domain != ClearedChapters.DOMAIN or not _prepare_cleared_chapters():
		return {}
	_sync_profile()
	var row: Dictionary = _cleared_chapters.selection(id, _store, _profile)
	if id != "OTR:" + Refusal.SCENE or not row.get("available", false):
		return row
	# Only the cleared-menu ticket predates the refusal prelude. A save at
	# the same line must still restore that exact line, voice and page.
	var mark: Dictionary = row.get("bookmark", {})
	var saved: Dictionary = mark.get("runtime", {})
	if row.get("kind") == "bookmark" and validate_snapshot(saved):
		var entry := Refusal.chapter_entry(row, _load_target_scene(saved.reference))
		if not entry.is_empty():
			return entry
	return {"id": id, "available": false, "reason": "亚衣拒绝支的选章入口无法核对。"}


func boot_cleared_chapter(id: String, profile_domain: String) -> Dictionary:
	if _age_enabled and (_age_rating == null or not _age_rating.ready or _age_rating.chapter_locked(id)):
		return _block("此章节在全年龄模式下不可直接打开。")
	var row := cleared_chapter_selection(id, profile_domain)
	if row.is_empty() or row.get("available") != true:
		return {"kind": "blocked", "reason": row.get("reason", "当前进度不能进入这个选章入口。")}
	match row.kind:
		"flow_entry":
			return boot_flow_route(row.flow_entry.id)
		"ota_gallery":
			return _boot_cleared_ota_gallery(row.gallery_scene, row.page)
		"chapter":
			if row.target == _store.entry():
				return boot("main")
		"prelude":
			# Prelude is driven by a separate Player-owned original runtime.
			return row
	return {"kind": "blocked", "reason": "这章的原入口尚未接入。"}


func _boot_cleared_ota_gallery(scene: String, page: String) -> Dictionary:
	if _age_enabled and (_age_rating == null or not _age_rating.ready or _age_rating.chapter_locked("OTA:"+scene)):
		return _block("此内容在全年龄模式下不可直接打开。")
	var title := boot("after-story")
	if title.get("kind") != "choice" or title.get("scene") != "title":
		return _block("后日谈尚未到达原鉴赏父菜单。")
	var gallery := choose(OTAGalleryEntry.TITLE_OPTION)
	if gallery.get("kind") != "choice" or gallery.get("scene") != "gallery":
		return _block("后日谈未能打开原鉴赏菜单。")
	var opened := choose(OTAGalleryEntry.ITEM_PREFIX + scene)
	if opened.get("scene") != scene and opened.get("kind") != "blocked":
		return _block("后日谈鉴赏菜单没有这章的原选项。")
	var frame := _ota_sc05_active_gallery_frame()
	if scene == "sc_05" and not frame.is_empty() and opened.get("kind") != "blocked":
		frame[OTAGalleryEntry.SC05_CHAPTER_PAGE] = page
	return opened


func _ota_sc05_active_gallery_frame() -> Dictionary:
	if _product != "after-story" or _reference.get("scene") != "sc_05" or not _stack.is_empty():
		return {}
	var local: Dictionary = _state.get("side", {}).get("OTA", {})
	if not local.get("subcalls", []).is_empty() or not OTAGalleryEntry.active_replay(_reference, local, _epoch, _visit_id):
		return {}
	return local[OTAGalleryEntry.STATE_KEY]


func ota_sc05_gallery_completed() -> bool:
	if _product != "after-story" or _event.get("kind") != "choice" \
			or not OTAGalleryEntry.matches_menu(_reference, _store.step_at(_scene, _reference.get("step", ""))):
		return false
	var local: Dictionary = _state.get("side", {}).get("OTA", {})
	var frame: Dictionary = local.get(OTAGalleryEntry.STATE_KEY, {})
	return (local.get("epoch") == _epoch and local.get("mode") == "gallery" and local.get("root") == ""
		and local.get("subcalls", []).is_empty() and frame.get("epoch") == _epoch and frame.get("phase") == "menu"
		and frame.get("completed_scene") == "sc_05" and frame.get("parent_site") == OTAGalleryEntry.GALLERY_PARENT
		and frame.get("returned_from") == OTAGalleryEntry.REPLAY_PARENT)


func ota_sc05_chapter_return() -> Dictionary:
	if not ota_sc05_gallery_completed():
		return {}
	var local: Dictionary = _state.get("side", {}).get("OTA", {})
	var frame: Dictionary = local[OTAGalleryEntry.STATE_KEY]
	var page: Variant = frame.get(OTAGalleryEntry.SC05_CHAPTER_PAGE)
	return {"page": page} if page is String else {}


func _prepare_cleared_chapters() -> bool:
	if not prepare_shared_data():
		return false
	if _cleared_chapters == null:
		_cleared_chapters = ClearedChapters.new()
	return _cleared_chapters.configure(DataPaths.flow_dir(), DataPaths.root().path_join("prelude-chapters"))


func flow_ota_cold_opening_active() -> bool:
	if _product != "after-story" or _reference.get("source") != "OTA" or _reference.get("scene") != "50_1":
		return false
	var local: Dictionary = _state.get("side", {}).get("OTA", {})
	var entry: Dictionary = local.get("flow_entry", {})
	return (local.get("epoch") == _epoch and entry.get("epoch") == _epoch and local.get("root") == "50_1"
		and entry.get("id") == FlowSourceEntry.Additional.OPENING and entry.get("phase") == "playing"
		and local.get("flags", {}).get("255") == -1)


func boot(product_id: String) -> Dictionary:
	return _boot_product(product_id)


# The caller owns generation checks and must pass the same admitted profile
# that ordinary boot would use, including proof of absence for an empty profile.
# Empty result leaves normal boot available. A nonempty result owns this start.
func try_boot_main_opening(trusted_progress: Dictionary) -> Dictionary:
	if _ready or not _epoch.is_empty() or not _event.is_empty() \
			or (not _profile.is_empty() and _profile != trusted_progress):
		return {}
	if not _main_product_entry_enabled() or not prepare_shared_data():
		return {}
	var entry: Dictionary = _store.entry()
	if not _is_main_opening(entry) or entry.get("step") != OT_OPENING_ENTRY \
			or _store._scene_files.get("OT", {}).get(OT_OPENING_SCENE, {}).get("sha256") != OT_OPENING_SCENE_SHA:
		return {}
	# An unknown or missing opening cue table remains on ordinary boot.
	var opening := _load_target_scene(entry)
	if opening.get("entry") != OT_OPENING_ENTRY or opening.get("cue_revision") != OT_OPENING_CUE_SHA.sha256_text():
		return {}
	if not is_instance_valid(_ot_host):
		_ot_host = _load_host(OT_OPENING_HOST_PATH)
	if not is_instance_valid(_ot_host):
		return {}
	_hosts.assign([_ot_host])
	load_profile(trusted_progress)
	return _boot_product("main", "", true)


func cancel_main_opening(epoch: String) -> bool:
	if epoch.is_empty() or epoch != _cold_opening_epoch or epoch != _epoch:
		return false
	_cold_opening_epoch = ""
	_opening_custody_fresh_epoch = ""
	_opening_custody_receipt = {}
	_epoch = ""
	_product = ""
	_visit_id = ""
	_reference = {}
	_native_cursor = {}
	_scene = {}
	_state = {}
	_event = {}
	_resume = {}
	_stack.clear()
	_entry_pending = false
	return true


func _is_main_opening(ref: Dictionary) -> bool:
	return ref.get("source") == "OT" and ref.get("scene") == OT_OPENING_SCENE


func _main_product_entry_enabled() -> bool:
	var path := DataPaths.flow_dir().path_join("产品入口.json")
	if not FastArchive.file_exists(path):
		return false
	var catalog: Variant = JSON.parse_string(FastArchive.get_file_as_string(path))
	if not catalog is Dictionary or catalog.get("schema") != "g01-product-entries/1" \
			or not catalog.get("entries") is Array:
		return false
	for row: Variant in catalog.entries:
		if row is Dictionary and row.get("id") == "main" and row.get("listing") == "always":
			return row.get("handler") == "ot.new_game" and row.get("arguments") is Dictionary
	return false


func _boot_product(product_id: String, flow_entry := "", cold_main := false, np_gallery := {}) -> Dictionary:
	if _otr_chapter_donor != null:
		_otr_chapter_donor.clear()
	if _otr_visual_live != null:
		_otr_visual_live.clear()
	if _otr_aya06 != null:
		_otr_aya06.clear()
	_np_r10 = false
	_gallery_np_return = Callable()
	_otr_span_visit={}
	_otr_restored_visual_visit = {}
	_otr_audio_completed={}
	_otr_state_write_receipts=[]
	_opening_custody_fresh_epoch="";_opening_custody_receipt={}
	_whole_upgrade_visit={};_whole_upgrade_live=false;_whole_upgrade_history=false
	_tail_ledger=[];_tail_visit_live=false
	_clear_source_dialogue()
	_source_ui_entry={}
	_reference_audio_entry={}
	_clear_replay_prefix()
	_clear_suffix()
	_normal_source_origin_known=false
	_lighting_state_known=false
	_lighting_visit={}
	_cg_source_predecessor = {}
	if not cold_main and not _prepare():
		return _block(_error)
	_cold_opening_epoch = ""
	_sync_profile()
	_product = product_id
	_legacy_ot_view = product_id == "trial-ot-s01"
	_reference_audio_visit_mode=_reference_audio_configured and product_id=="main"
	_reference_audio_predecessor={}
	_epoch = _new_epoch()
	if cold_main:
		_cold_opening_epoch = _epoch
	if product_id=="main":_opening_custody_fresh_epoch=_epoch
	_visit_counter = 0
	_visit_id = ""
	_reference = {}
	_native_cursor = {}
	_stage_entry_context = {}
	_stage_mode = {}
	_stage_span_completed = {}
	_stage_span_visit = {}
	_approx_visit = {}
	_approx_completed = {}
	_cg_span_pending = {}
	_cg_span_receipt = {}
	_scene = {}
	_event = {}
	_resume = {}
	_stack.clear()
	_state = {"profile": _profile.duplicate(true)}
	if is_instance_valid(_ot_host) and _ot_host.has_method("initial_state"):
		var initial: Variant = _ot_host.call("initial_state", _profile.duplicate(true))
		if not initial is Dictionary:
			return _block("本篇控制器未返回有效初始状态。")
		_state = initial.duplicate(true)
	_state["profile"] = _profile.duplicate(true)
	if _state.get("ot") is Dictionary and _state.ot.get("flags") is Dictionary:
		for key: String in _cg_writes._flags:
			if not _state.ot.flags.has(key):
				_state.ot.flags[key] = 1 if _profile.get("ot_flags",{}).get(key)==1 else 0
	_normal_source_origin_known=product_id=="main" and _state.get("ot",{}).get("flags",{}).get("892") is int and _state.ot.flags["892"]==0
	_lighting_state_known = product_id=="main" and _lighting_writes.initial_defaults_valid(_state)
	if product_id == "np-asuka":
		if not _prepare_np_r10():
			return _block("明日香篇 r10 正式原位图或控制器无法载入。")
		_np_r10 = true
		var initial_np := _np_plan(&"boot", {})
		if np_gallery.is_empty():
			_apply_plan(initial_np, {}, "boot", _side_host)
		else:
			var target := _np_ref(np_gallery.root)
			var node := _np_node(np_gallery.root)
			if initial_np.get("kind") != "jump" or target.get("source") != "NP" \
					or node.get("site", {}).get("CODE") != 0 or _stack.size() != 0:
				return _block("明日香篇回想原入口无法核对。")
			_state = initial_np.state
			_gallery_np_return = np_gallery.close_at
			if not _seek(target, {}, "", true, true):
				return _block("明日香篇回想原入口无法进入。")
	elif not flow_entry.is_empty():
		if not is_instance_valid(_side_host):
			return _block("后日谈原篇章控制器无法载入。")
		var plan: Dictionary = _side_host.call("begin_flow_route", flow_entry, _state, _epoch)
		_apply_plan(plan, {}, "boot", _side_host)
	elif cold_main:
		_apply_plan({"kind": "jump", "target": _store.entry(), "state": _state}, {}, "boot", null)
	elif is_instance_valid(_side_host) and _side_host.has_method("begin_work"):
		var plan: Dictionary = _side_host.call("begin_work", product_id, _state.duplicate(true), _epoch, "1")
		_apply_plan(plan, {}, "boot", _side_host)
	elif product_id == "main":
		_seek(_store.entry())
	else:
		return _block("该作品的原入口控制器尚未接入。")
	return _pump()


func advance(confirm: Variant = {}, confirmed_manual := false) -> Dictionary:
	var receipt: Dictionary = confirm if confirm is Dictionary else {}
	if confirm is bool:
		confirmed_manual = confirm
	if _event.get("kind") != "line":
		return current()
	if _np_r10 and (_event.get("np_r10_sha256") != NP_R10_SHA or not is_same(receipt.get("np_page_retired"), true)
			or not ReceiptFields.matches(receipt.get("node"), _reference.get("step"))
			or not ReceiptFields.matches(receipt.get("epoch"), _epoch)
			or not ReceiptFields.matches(receipt.get("visit_id"), _visit_id)):
		return current()
	if _compiled_chapter_owns(_reference):
		if not _chapter01.advance_line(_state, _event, receipt):
			return current()
		_event = {}
		_resume = {}
		return _pump()
	var ota_page: Dictionary = _event.get("ota_source_line", {})
	if not ota_page.is_empty():
		if not ReceiptFields.matches(receipt.get("ota_wait_pc"), ota_page.wait_pc) or not is_same(receipt.get("confirmed"), true):
			return current()
		ota_source_committed.emit(_native_cursor.duplicate(true), {"phase": "line_confirmed",
			"step": _reference["step"], "message": ota_page.message})
	var omitted:bool=_event.has("source_dialogue")
	if omitted and (not confirmed_manual or _source_dialogue_bridge.get("line_id")!=_event.get("step") or _source_dialogue_bridge.get("epoch")!=_epoch or _source_dialogue_bridge.get("visit_id")!=_visit_id or _source_dialogue_bridge.get("phase")!="presented"):return current()
	if omitted:_source_dialogue_bridge.phase="completed"
	# Actual manual completion of the exact first original 14j1 H462 body.
	# Old history or a skipped/abnormal return cannot create authority.
	if _whole_upgrade_live and not _whole_upgrade_history and _reference.get("source")=="OT" and _reference.get("scene")=="s01_14j1.sob" and _reference.get("step")=="line-15" and _cues.plan_for_marker(_whole_upgrade_visit)==_cues.inherited_plan:
		var flags:Dictionary=_state.get("ot",{}).get("flags",{})
		var site:Dictionary=_resume.get("step",{}).get("origin",{}).get("site",{})
		var loc:Dictionary={"source":"OT","scene":_reference.scene,"step":_reference.step,"epoch":_epoch,"visit_id":_visit_id,"source_address":site.get("source_address"),"normal_manual_return":confirmed_manual}
		var source_return:Variant=_source_live_owner_dialogue_return.call(loc,_whole_upgrade_visit.duplicate(true),flags.duplicate(true)) if _source_live_owner_dialogue_return.is_valid() and confirmed_manual and not omitted and site.get("source_address")==1052 else {}
		if not source_return is Dictionary or source_return.get("ok")!=true or source_return.get("status")!="source_14j1_normal_dialogue_main_owner_return" or source_return.get("epoch")!=_epoch or source_return.get("visit_id")!=_visit_id or source_return.get("step")!=_reference.step:
			_whole_upgrade_live=false
	_source_dialogue_previous={"source":_event.get("source"),"scene":_event.get("scene"),"step":_event.get("step"),"epoch":_epoch,"visit_id":_visit_id} if confirmed_manual else {}
	if confirmed_manual and not omitted and not _age_enabled and _normal_source_origin_known and not _replay_active():
		_ot_recall_read.note_line(_source_dialogue_previous)
	if _replay_active():
		_replay_completed_line={"source":_event.get("source"),"scene":_event.get("scene"),"step":_event.get("step"),"epoch":_epoch,"visit_id":_visit_id} if confirmed_manual else {}
	_reference_audio_predecessor={}
	if not omitted:
		_reference_audio_preflight_cache.clear()
		_approx_completed = {}
		_age_visual_resume = {}
	if confirmed_manual and reference_audio_visit_mode():
		_reference_audio_predecessor={"source":_event.get("source"),"scene":_event.get("scene"),"step":_event.get("step"),"epoch":_epoch,"visit_id":_visit_id}
	# A restored visit still needs a new page confirmation before each queue.
	var visual_visit := _otr_span_visit if not _otr_span_visit.is_empty() or not confirmed_manual else _otr_restored_visual_visit
	_otr_visual_live.note_line(_event, visual_visit)
	var completed_ref:Dictionary=_event.get("reference",{}).duplicate(true)
	if not omitted:_cg_source_predecessor={"source":completed_ref.get("source"),"scene":completed_ref.get("scene"),"step":completed_ref.get("step"),"epoch":_epoch,"visit_id":_visit_id}
	# This continuation was copied when offered or restored. Consume it
	# once. Snapshots and host callbacks still get their own copies.
	var continuation := _resume
	_event = {}
	_resume = {}
	if continuation.get("origin") == "before_line":
		return _pump()
	if uses_legacy_ot_view():
		ot_line_sound.note_line_accepted(_state, _reference, receipt)
	var step: Dictionary = continuation["step"]
	var selected := _host_plan("after_line", step, receipt)
	if selected.is_empty():
		_step_forward()
	else:
		if selected.has("ota_read_state"):
			_state = selected.ota_read_state
		_apply_plan(selected["plan"], step, "after", selected["owner"])
		if selected["plan"].get("ota_read_added", false) and not _replay_active():
			ota_line_read_added.emit()
	return _pump()


func choose(option_id: String,post_choice_admission:Dictionary={}) -> Dictionary:
	if _age_option_locked(option_id):
		return current()
	if _event.get("kind") != "choice":
		return current()
	var offered := false
	for option: Dictionary in _event.get("options", []):
		if option.get("id") == option_id and option.get("enabled") == true:
			offered = true
			break
	if not offered:
		if not _np_r10 or option_id != "original_cancel":
			return current()
		var current_node := _np_node(str(_reference.get("step", "")))
		if current_node.get("control", {}).get("kind") == "work_selection":
			return choose("np-work-cancel")
		return current()

	var pending := _resume.duplicate(true)
	var step: Dictionary = pending["step"]
	if _np_r10:
		var np_plan := _np_plan(&"choose", step, option_id)
		if np_plan.get("kind") == "awaiting":
			return current()
		_event = {}
		_resume = {}
		_apply_plan(np_plan, step, pending["origin"], _side_host)
		return _pump()
	_event = {}
	_resume = {}
	var owner := _owner_for(pending.get("owner", ""))
	if is_instance_valid(owner):
		var reference:=_control_reference()
		# Only this immediate real Player selection can supply an ephemeral
		# Stage receipt. Never serialize it or infer it from a bookmark.
		if reference.get("source")=="OT" and reference.get("scene")=="s01_02c.sob" and step.get("id")=="native-choice-15612" and post_choice_admission.get("source")=="OT" and post_choice_admission.get("scene")==reference.scene and post_choice_admission.get("step")==step.id and post_choice_admission.get("epoch")==_epoch and post_choice_admission.get("visit_id")==_visit_id:
			reference["post_choice_admission"]=post_choice_admission.duplicate(true)
		var plan: Dictionary = owner.call("choose", reference, step.duplicate(true),
			option_id, _state.duplicate(true), _epoch, _visit_id)
		_apply_plan(plan, step, pending["origin"], owner)
	else:
		_seek(_store.next_reference(_scene, _reference["step"], option_id),{},"",true,true)
	return _pump()


func complete(token: String, receipt: Dictionary) -> Dictionary:
	if _event.get("kind") != "action" or token.is_empty() or token != _event.get("token"):
		return current()
	if receipt.has("epoch") and not ReceiptFields.matches(receipt["epoch"], _epoch):
		return current()
	if receipt.has("visit_id") and not ReceiptFields.matches(receipt["visit_id"], _visit_id):
		return current()
	if receipt.has("operation_id") and not ReceiptFields.matches(receipt["operation_id"], _event.get("operation_id")):
		return current()
	if receipt.has("ok") and not receipt.ok is bool:
		return current()
	if receipt.has("status") and not (receipt.status is String or receipt.status is StringName):
		return current()
	if _np_r10:
		return _complete_np_device(receipt)
	if receipt.get("ok") != true:
		if _event.get("action",{}).has("source_suffix_scope"):_clear_suffix()
		return _block(str(receipt.get("reason", receipt.get("status", "实际演出未完成。"))))
	var action: Dictionary = _event.get("action", {})
	if Refusal.owns(_reference) and receipt.get("status") in ["visual_unavailable", "audio_unavailable"]:
		return _block("亚衣拒绝支的演出素材无法读取。")
	if _otv_candidate_view!=null and _otv_candidate_view.has_method("note") and (action.get("verified_otv_stage_pilot")==true or action.get("verified_otv_bgm_cue")==true or action.get("verified_otv_se_cue")==true):
		var loc:Dictionary=_reference.duplicate(true);loc["epoch"]=_epoch;loc["visit_id"]=_visit_id
		if not _otv_candidate_live() or not _otv_candidate_view.note(loc,action,receipt):return _block("OTV source task receipt does not own current visit")
	if _otv_cg_caps!=null and _otv_cg_caps.has_pin(str(action.get("id",""))):
		if not _otv_candidate_live():return _block("OTV CGFlag producer lacks same-visit admission")
		var loc:Dictionary=_reference.duplicate(true);loc["epoch"]=_epoch;loc["visit_id"]=_visit_id
		_sync_profile()
		var cr:Dictionary=_otv_cg_caps.apply(loc,action,receipt,_otv_candidate_visit,_profile)
		if not cr.ok:return _block(str(cr.get("reason","OTV CGFlag receipt unproved")))
		_profile=cr.profile;_state["profile"]=_profile.duplicate(true)
		if _otv_candidate_view!=null and _otv_candidate_view.stage_pilot.has_method("ack_cg"):_otv_candidate_view.stage_pilot.ack_cg(int(cr.flag))
	if _resume.get("origin") == "otr_chapter_donor":
		if not _otr_chapter_donor.accept(action, receipt):
			return _block("亚衣章卡前场的原演出回执无法核对。")
		_event = {}
		_resume = {}
		return _pump()
	if _resume.get("origin") == "otr_route_audio":
		_event = {}
		_resume = {}
		return _pump()
	if _resume.get("origin") == "otr_visual_live":
		if not _otr_visual_live.accept(action, receipt):
			return _block("OTR 原位演出回执无法核对。")
		_apply_aya_gallery_words(action, receipt)
		_event = {}
		_resume = {}
		return _pump()
	if _resume.get("origin") == "otr_aya06":
		if not _otr_aya06.accept(action, receipt):
			return _block("亚衣第 160、161 章的原演出回执无法核对。")
		_event = {}
		_resume = {}
		return _pump()
	if _resume.get("origin") == "otr_aya06_donor":
		var jump: Dictionary = _resume.get("aya06_donor_jump", {})
		if jump.is_empty() or not _otr_aya06.accept_donor_tail(action, receipt):
			return _block("亚衣章首的前一场收束回执无法核对。")
		var donor_step: Dictionary = _resume.step
		_event = {}
		_resume = {}
		_plan_jump(jump.plan, donor_step, jump.origin)
		return _pump()
	if action.get("command")=="ot.gallery_replay_prefix":return _complete_replay_prefix(receipt)
	if (action.get("wait") == "complete" or action.get("join") == "all") and receipt.get("status") == "submitted":
		return current()
	if _resume.get("origin") == "chapter01":
		var issue: String = _chapter01.complete(_state, action, receipt)
		if not issue.is_empty():
			return _block(issue)
		_event = {}
		_resume = {}
		return _pump()
	if _resume.get("origin") == "ot_14a_scskip":
		return _complete_14a_scskip(action, receipt)
	if _resume.get("origin") == "ot_native_eyecatch":
		return _complete_native_ot_eyecatch(action, receipt)
	if _resume.get("origin") == "ot_second_entry":
		return _complete_ot_second_entry(action, receipt)
	if _resume.get("origin") == "ota_eyecatch":
		var issue: String = _ota_eye.attest(_store, _reference, _resume.step, receipt, action, _epoch, _visit_id)
		if not issue.is_empty():
			return _block(issue)
		ota_source_committed.emit(_native_cursor.duplicate(true), receipt.duplicate(true))
	if (_cues.ota.owns(_reference) or (_reference.get("source") == "OTA" and OTAProgram.branch_audio_bound(_reference.get("scene", ""), action))) and action.get("command") in ["ota.chapter_visual", "audio.ota_chapter", "ota.chapter_message"]:
		var ota_site: Dictionary = action["origin"]["site"]
		var eye_return := -1
		if ota_site.offset == 1147 and _reference["scene"] == "11_1b":
			eye_return = 1595
		elif ota_site.offset == 465 and _reference["scene"] == "11_2a":
			eye_return = 913
		elif ota_site.offset == 999 and _reference["scene"] == "13_1b":
			eye_return = 1447
		if receipt.get("site") != ota_site.offset or (eye_return >= 0 and (receipt.get("return_site") != eye_return or receipt.get("released") != true)):
			return _block("后日谈演出未从所属原位置返回。")
		ota_source_committed.emit(_native_cursor.duplicate(true), receipt.duplicate(true))

	if action.get(SessionCues.VERIFIED_CUE) == true and action.get("command") == "ot.stage_cg_shot":
		if receipt.get("status") == "ot_stage_cg_shot_complete" and receipt.get("span_id") == action.get("args", {}).get("span_id"):
			_cg_span_pending = {"span_id":receipt.span_id,"write_id":receipt.write_id,"flag":int(receipt.flag),"before_value":int(receipt.before_value),"epoch":_epoch,"visit_id":_visit_id}
		else:
			_cg_span_pending = {}
		_cg_span_receipt = {}
	if action.get(SessionCues.VERIFIED_CUE) == true and action.get("command") == "ot.stage_cg_wait":
		if receipt.get("status") != "ot_stage_cg_span_complete" or receipt.get("span_id") != _cg_span_pending.get("span_id") or _cg_span_receipt.get("after_value") != 1:
			return _block("CG 区间原位等待回执不匹配")
		_stage_span_completed[receipt.span_id] = _visit_id
		_cg_span_pending = {}
		_cg_span_receipt = {}
	if (_tail_visit_live or _restored_tail_current()) and action.get("command")=="ot.chapter01_visual" and _reference.get("scene")=="s01_01a.sob":
		if action.get(SessionCues.VERIFIED_CUE)==true and receipt.get("status")=="original_visual_applied" and _state.get("ot",{}).get("flags",{}).get("905")==0:
			var site:Dictionary=action.get("origin",{}).get("site",{})
			_tail_ledger.append({"id":action.id,"pc":site.get("offset"),"callee":site.get("callee"),"status":receipt.status,"args":action.get("args",{}).duplicate(true),"origin":action.get("origin",{}).duplicate(true),"wait":action.get("wait")})
			if _tail_ledger.size()>128:_tail_ledger.pop_front()
		else:_tail_ledger=[]
	if (_tail_visit_live or _restored_tail_current()) and action.get("command")=="ot.stage_approx" and not _suffix_nonstage_ui(action,action):
		var site:Dictionary=action.get("origin",{}).get("site",{})
		if action.get(SessionCues.VERIFIED_CUE)==true and receipt.get("status")=="ot_stage_approx_complete" and receipt.get("program_id")==action.get("id"):
			_tail_ledger.append({"id":action.id,"pc":site.get("offset"),"callee":site.get("callee"),"flags":{"864":action.get("source_flags",{}).get("864"),"905":action.get("source_flags",{}).get("905")},"status":receipt.status})
			if _tail_ledger.size()>128:_tail_ledger.pop_front()
		else:_tail_ledger=[]
	if action.get(SessionCues.VERIFIED_CUE)==true and action.get("command")=="ot.stage_approx" and action.has("source_suffix_scope"):
		_suffix_complete(action,receipt)
	if action.get(SessionCues.VERIFIED_CUE) == true and action.get("command") == "ot.stage_approx" and receipt.get("status") in ["ot_stage_approx_complete", "ot_stage_approx_guard_skipped"]:
		var program_id: Variant = action.get("args", {}).get("program_id")
		if program_id is String and receipt.get("program_id") == program_id:
			_approx_completed[program_id] = _visit_id
			_note_native_ot_eyecatch_predecessor(action, receipt)
	if action.get(SessionCues.VERIFIED_CUE)==true and action.get("command")=="otr.source_audio" and receipt.get("program_id")==action.get("id") and receipt.get("source")=="OTR" and receipt.get("source_owner")==_otr_span_visit.get("source_owner") and receipt.get("epoch")==_epoch and receipt.get("visit_id")==_visit_id and _otr_audio_ready(action):
		_otr_audio_completed[action.id]=_visit_id
		if action.get("otr_audio_scope",{}).get("terminal")==true:_stage_span_completed[action.id]=_visit_id
	if action.get(SessionCues.VERIFIED_CUE)==true and action.get("command")=="otr.stage_span" and receipt.get("status")=="otr_stage_span_complete" and receipt.get("span_id")==action.get("id") and receipt.get("epoch")==_epoch and receipt.get("visit_id")==_visit_id and _otr_span_ready(action):
		_stage_span_completed[action.id]=_visit_id
	if action.get(SessionCues.VERIFIED_CUE) == true and action.get("command") == "ot.stage_span" and receipt.get("status") == "ot_stage_span_complete":
		var span_id: Variant = action.get("id")
		if span_id is String and not span_id.is_empty() and receipt.get("span_id") == span_id:
			_stage_span_completed[span_id] = _visit_id
	if action.get(SessionCues.OPTIONAL_STAGE) == true and action.get("command") == "ot.stage_entry":
		if receipt.get("status") in ["ot_stage_entry_inherited", "ot_stage_entry_settled_repaired", "ot_stage_entry_independent", "ot_stage_entry_restore_preserved"]:
			_stage_mode = {"source":"OT", "scene":_reference.scene, "epoch":_epoch, "visit_id":_visit_id}
		else:
			_stage_mode = {}
	# The receipt was accepted. Transfer the pending step to this call.
	var pending := _resume
	var step: Dictionary = pending["step"]
	var owner := _owner_for(pending.get("owner", ""))
	_event = {}
	_resume = {}
	if is_instance_valid(owner):
		var plan: Dictionary = owner.call("finish", _control_reference(), step.duplicate(true),
			_state.duplicate(true), _epoch, _visit_id, receipt.duplicate(true))
		if plan.get("kind")=="jump" and plan.get("opening_page_custody") is Dictionary and _opening_custody_fresh_epoch==_epoch and _visit_id=="1":
			_opening_custody_receipt=plan.opening_page_custody.duplicate(true)
		var return_runtime := {}
		if plan.get("kind") == "end" and owner in [_ot_host, _side_host]:
			return_runtime = {"product_id":_product, "reference":_reference, "epoch":_epoch,
				"visit_id":_visit_id, "replay":_replay_active(), "state":_state, "otv_source_route":_otv_source_route}
		_apply_plan(plan, step, pending["origin"], owner)
		if not return_runtime.is_empty() and _event.get("kind") == "end":
			var qualified := FlowProductProgress.accept_return(_profile, return_runtime,
				{"action":action, "receipt":receipt, "plan":plan})
			if not qualified.is_empty():
				load_profile(qualified)
		# Set only after actual control finish accepted the exact source service
		# and committed the native continuation; _seek has retired old scope.
		if action.get("command")=="control.service" and action.get("args",{}).get("service")=="otr-04b-reconcile" and receipt.get("source_04b_receipt_schema")=="ot-04b-source-receipt/1" and receipt.get("source_04b_guard_skipped")==false and plan.get("kind")=="jump" and plan.get("target",{}).get("scene")=="s03c_04b.sob" and plan.get("target",{}).get("step")=="line-code-51132-index-0" and _event.get("kind")!="blocked":
			var live:Variant=receipt.get("source_04b_tail_owner")
			if live is Dictionary and live.get("schema")=="ot-04b-tail-live-owner/1" and live.get("scene")==_reference.get("scene") and live.get("epoch")==_epoch and live.get("visit_id")==_visit_id and live.get("service_final_wait_pc")==51092:_04b_tail_owner=live.duplicate(true)
	else:
		if action.get("command") == "ot.stage_approx" and _offer_native_ot_eyecatch(action, true):
			return current()
		_step_forward()
	return _pump()


func _complete_np_device(receipt: Dictionary) -> Dictionary:
	var request: Dictionary = _event.get("action", {}).get("np_request", {})
	if request.is_empty() or not ReceiptFields.matches(receipt.get("np_request"), request) \
			or not is_same(receipt.get("reference_fixture", false), false):
		return current()
	if receipt.get("ok") != true:
		return _block(str(receipt.get("reason", receipt.get("status", "明日香篇实际演出未完成。"))))
	var pending := _resume.duplicate(true)
	var step: Dictionary = pending["step"]
	var plan := _np_plan(&"finish", step, receipt, request)
	if plan.get("kind") == "awaiting":
		return current()
	_event = {}
	_resume = {}
	_apply_plan(plan, step, pending["origin"], _side_host, request)
	return _pump()


## Old audio compatibility does not promote a visit to reference audio mode.
## The actual restored Session line and pinned execution record are authoritative.
func legacy_g850_restore_context(runtime:Dictionary)->Dictionary:
	if runtime.get("reference_audio_mode","")!="" or _product!="main" or runtime.get("product_id")!="main" or _replay_active() or _event.get("kind")!="line" or _reference.get("source")!="OT" or _reference.get("scene")!="s01_02a.sob":return {}
	var saved:Dictionary=runtime.get("reference",{})
	if saved.get("source")!=_reference.get("source") or saved.get("scene")!=_reference.get("scene") or saved.get("step")!=_reference.get("step"):return {}
	var step:Dictionary=_store.step_at(_scene,str(_reference.get("step","")))
	if step.get("kind")!="line":return {}
	var ref:Dictionary=_reference.duplicate(true);ref["epoch"]=_epoch;ref["visit_id"]=_visit_id
	var address:Variant=step.get("origin",{}).get("site",{}).get("source_address")
	return {"schema":"ot-legacy-active-g850-restore/1","reference":ref,"source_address":address,"flags":_state.get("ot",{}).get("flags",{}).duplicate(true)}


func current() -> Dictionary:
	return _event.duplicate(true)


func completed_main_route() -> String:
	if _product != "main" or _event.get("kind") != "end" or _replay_active():
		return ""
	if _reference.get("source") == "OTV" and _reference.get("scene") == FlowProductProgress.MISAKI_END_SCENE:
		return "misaki"
	return FlowProductProgress.terminal_heroine(_reference, _state.get("ot", {}), _epoch, _visit_id)


func completed_ota_story() -> String:
	if _product != "after-story" or _event.get("kind") != "choice" or _reference.get("scene") not in ["title", "extra"]:
		return ""
	var local: Dictionary = _state.get("side", {}).get("OTA", {})
	return str(local.get("story_completion_root", "")) if local.get("epoch") == _epoch else ""


func ota_restore_audio_context() -> Dictionary:
	var page: Dictionary = _event.get("ota_source_line", {})
	if page.is_empty() or not _cues.ota.owns(_reference):
		return {}
	var scene: String = _reference["scene"]
	var result := {"reference": _reference.duplicate(true), "voice_enabled": _ota_voice_enabled,
		"se_enabled": _ot_effects_setting != 0, "ops": {}}
	for item: String in ["music", "voice"]:
		var pc: int = page.get(item + "_site", -1)
		if pc >= 0:
			result["ops"][item] = _store.step_at(_scene, "ota:%s:%d" % [scene, pc])
	if scene == "11_1a" and _reference["step"] == "line-20":
		result["ops"]["retire_old_se"] = _store.step_at(_scene, "ota:11_1a:3249")
	return result


func registered_ot_line_sound() -> Dictionary:
	return ot_line_sound.registered(_state, _reference)


func note_ot_line_sound_result(result: String) -> void:
	ot_line_sound.note_wait_result(_state, _reference, result)


func note_restored_ot_line_sound(setting: int, active: bool) -> void:
	ot_line_sound.note_restored_wait(_state, _reference, setting, active)


func profile() -> Dictionary:
	_sync_profile()
	return _profile.duplicate(true)


func load_profile(value: Dictionary) -> void:
	_profile = value.duplicate(true)
	if not _state.is_empty():
		_state["profile"] = _profile.duplicate(true)


func _gallery_media_bank(bank: String) -> Variant:
	# As in profile(), the live bank replaces the saved one. Neither media
	# bank participates in the special merges for OT and OTV flags.
	var live: Variant = _state.get("profile")
	return live[bank] if live is Dictionary and live.has(bank) else _profile.get(bank)


func heard_music(key: String) -> bool:
	var flags: Variant = _gallery_media_bank("h12_heard_music")
	return flags is Dictionary and is_same(flags.get(key), true)


func record_gallery_media(bank: String, key: String) -> bool:
	if key.is_empty() or bank not in ["h12_heard_music", "h12_seen_films"] or replay_projection_active():
		return false
	var prior: Variant = _gallery_media_bank(bank)
	if prior is Dictionary and is_same(prior.get(key), true):
		return false
	# Copy only the changed bank. Keep prior views intact and never share
	# a mutable bank between the runtime and saved profile.
	var marked: Dictionary = prior.duplicate(true) if prior is Dictionary else {}
	marked[key] = true
	_profile = _profile.duplicate()
	_profile[bank] = marked
	var live: Variant = _state.get("profile")
	if live is Dictionary:
		var updated: Dictionary = live.duplicate()
		updated[bank] = marked.duplicate(true)
		_state["profile"] = updated
	elif not _state.is_empty():
		_state["profile"] = _profile.duplicate(true)
	return true


func note_flow_restored_bookmark(bookmark: Dictionary, history: Object) -> void:
	if _product != "main" or _replay_active() or _event.get("kind") != "line" 			or _reference.get("source") != "OT" or _reference != bookmark.get("reference") 			or _visit_id != bookmark.get("visit_id"):
		return
	var ot: Dictionary = _state.get("ot", {})
	if _normal_source_origin_known and not _legacy_ot_view:
		_ot_recall_read.restore_visit(bookmark, history, _epoch)
	var evidence := FlowProductProgress.trail_from_bookmark(bookmark, history, _epoch)
	if not evidence.is_empty():
		ot[FlowProductProgress.TRAIL] = evidence


func set_ot_chapter_settings(values: Dictionary) -> void:
	if _chapter01 == null:
		_deferred_chapter_settings.append(values.duplicate(true))
	else:
		_chapter01.update_settings(values)
	_ot_effects_setting = int(values.get(OT_EFFECTS_SETTING, 1))
	_ota_voice_enabled = int(values.get("h9_3_4", 1)) != 0
	_ota_confirm_modifier_ctrl = int(values.get("h9_4_0", 0)) != 0


func ot_restore_mode() -> Variant:
	return _state.get("ot", {}).get("flags", {}).get("905")


func note_ot_chapter_revealed(receipt: Dictionary) -> bool:
	return _compiled_chapter_owns(_reference) and _event.get("kind") == "line" \
		and _chapter01.note_reveal(_state, _event, receipt)


func toggle_ot_chapter_auto() -> bool:
	if not _compiled_chapter_owns(_reference) or _event.get("kind") != "line" \
			or int(_state["ot"]["flags"]["905"]) != 0:
		return false
	var flags: Dictionary = _state["ot"]["flags"]
	flags["844"] = int(int(flags.get("844", 0)) == 0)
	return flags["844"] == 1


func _can_snapshot() -> bool:
	return not replay_projection_active() and not _reference.is_empty() \
		and _event.get("kind") != "action" and _cg_span_pending.is_empty()


# An availability query is read-only. Only the return bank and side_ota
# are consulted. Both use the ordinary top-level replacement rule, never
# the special gallery flag unions. The actual entry still checks progress.
func flow_entry_available(entry: Dictionary) -> bool:
	var progress := _profile
	if not replay_projection_active() and _state.get("profile") is Dictionary:
		progress = _profile.merged(_state.profile, true)
	if entry.get("kind") == "ota_original":
		return FlowSourceEntry.allowed(entry.id, progress)
	return entry.get("kind") in ["after_story", "np_asuka"] and FlowProductProgress.allows(entry.page, progress)


func guide_gallery_flags(banks: Array[String]) -> Dictionary:
	# Only flag banks named by the verified CG rows participate. Apply the
	# same monotonic OT and OTV unions without committing progress on hover.
	var saved := {}
	var incoming := {}
	var live: Variant = _state.get("profile") if not replay_projection_active() else null
	for bank in banks:
		if _profile.has(bank):
			saved[bank] = _profile[bank]
		if live is Dictionary and live.has(bank):
			incoming[bank] = live[bank]
	return _combined_profile(saved, incoming) if live is Dictionary else saved.duplicate(true)


func flow_guide_flags(playing: bool) -> Dictionary:
	var flags: Variant
	if playing:
		if not _can_snapshot():
			return {}
		flags = _state.get("ot", {}).get("flags", {})
	else:
		_sync_profile()
		flags = _profile.get("ot_flags", {})
	if not flags is Dictionary:
		return {}
	var result := {}
	for key: String in ["1", "2", "3", "681"]:
		if not playing or flags.has(key):
			result[key] = flags.get(key, 0)
	if playing:
		for i in range(791, 803):
			var key := str(i)
			if flags.get(key) is int:
				result[key] = flags[key]
	return result.duplicate(true)


func snapshot() -> Dictionary:
	if not _can_snapshot():
		return {}
	var displayed: Dictionary = _event.get("reference", _reference)
	var bookmark := {
		"schema": SNAPSHOT_SCHEMA,
		"reference_audio_mode":"reference_approximate" if reference_audio_visit_mode() else "",
		"scene_tree": _digest,
		"epoch": _epoch,
		"product_id": _product,
		"visit_id": _visit_id,
		"visit_counter": _visit_counter,
		"reference": displayed.duplicate(true),
		"native_cursor": _native_cursor.duplicate(true),
		"entry_pending": _entry_pending,
		"state": _state.duplicate(true),
		"stack": _stack.duplicate(true),
		"event": current(),
		"resume": _resume.duplicate(true),
	}
	if _np_r10:
		bookmark["np_r10_sha256"] = NP_R10_SHA
	if _normal_source_origin_known:
		bookmark["normal_source_history_v1"]={"schema":"ot-normal-source-history/1","epoch":_epoch,"visit_id":_visit_id}
		_ot_recall_read.attach_origin(bookmark)
	if _lighting_state_known:
		bookmark["lighting_state_v1"]={"schema":LightingWriteCaps.BOOKMARK,"known":true,"visit":_lighting_visit.duplicate(true)}
	if not _stage_entry_context.is_empty():
		bookmark["stage_entry_context"] = _stage_entry_context.duplicate(true)
	if not _stage_mode.is_empty():
		bookmark["stage_mode"] = _stage_mode.duplicate(true)
	if not _stage_span_visit.is_empty():
		bookmark["stage_span_visit"] = _stage_span_visit.duplicate(true)
	if not _approx_visit.is_empty():
		bookmark["approx_visit_v1"] = _approx_visit.duplicate(true)
	if not _whole_upgrade_visit.is_empty():
		bookmark["whole_upgrade_visit_v1"]=_whole_upgrade_visit.duplicate(true)
		bookmark["whole_upgrade_live"]=_whole_upgrade_live
	if _scene.has("cue_revision"):
		bookmark["cue_revision"] = _scene["cue_revision"]
	var visual_visit := _otr_visual_visit()
	if not visual_visit.is_empty():
		var stable_06c: Dictionary = _otr_visual_live.capture_06c_bg20c(bookmark.reference,visual_visit)
		if not stable_06c.is_empty():
			bookmark["otr_06c_bg20c_v1"] = stable_06c
		var checkpoint: Dictionary = _otr_visual_live.make_20a_checkpoint(bookmark, visual_visit)
		if not checkpoint.is_empty():
			bookmark["otr_20a_checkpoint_v1"] = checkpoint
		var marker := visual_visit.merged({"schema": "otr-live-visual-bookmark/1"}, true)
		var checked: Dictionary = _otr_visual_live.bookmark_visit(bookmark, _epoch, marker)
		if not checked.is_empty():
			bookmark["otr_visual_visit_v1"] = checked
		else:
			bookmark.erase("otr_06c_bg20c_v1")
	if _otv_source_route and _otv_candidate_live() and (_event.get("kind") == "line" or (_entry_pending and _event.is_empty())):
		if _entry_pending:
			bookmark.reference["step"] = _scene.entry
			bookmark["resume"] = {}
		bookmark["otv_source_prefix"] = {"schema": OTV_SOURCE_SAVE, "scene": displayed.scene,
			"line": bookmark.reference.step, "entry": _entry_pending, "epoch": _epoch, "visit_id": _visit_id,
			"completed": _otv_candidate_view.actual.keys()}
	return bookmark


# View-only state. Borrow the same active source frame that controls op9.
func ota_navigation_context() -> Dictionary:
	if _reference.get("source") != "OTA":
		return {}
	var local: Dictionary = _state.get("side", {}).get("OTA", {})
	return {"reference": _reference, "epoch": _epoch, "visit_id": _visit_id,
		"state": {"side": {"OTA": local}}}


func _valid_main_menu(bookmark: Dictionary, step: Dictionary) -> bool:
	var ref: Dictionary = bookmark.reference
	var saved: Dictionary = bookmark.event
	if not is_instance_valid(_ot_host) or not bookmark.state.get("ot") is Dictionary \
			or not bookmark.state.ot.get("flags") is Dictionary or not bookmark.native_cursor.is_empty() \
			or not Manuscript.same_source_value(bookmark.resume, {"step":step, "origin":"step", "owner":"ot"}):
		return false
	var plan: Dictionary
	if ref.source == "OTR":
		if bookmark.product_id!="main" or bookmark.visit_id!=str(bookmark.visit_counter) or not bookmark.stack.is_empty():
			return false
		plan = _ot_host._original_01d_menu(ref, step, bookmark.state, bookmark.epoch, bookmark.visit_id)
	elif step.get("resolver") == "ot.plan_choice":
		var declared := _store.load_scene("OT",ref.scene)
		var rows := _flow.recorded_ot_rows(_store, declared, step.id, bookmark.state.ot.flags, bookmark.epoch)
		if not rows.is_empty():
			plan = {"kind":"choice","options":rows}
	if plan.get("kind")!="choice":
		return false
	var original := {"kind":"choice","source":ref.source,"scene":ref.scene,"step":ref.step,
		"epoch":bookmark.epoch,"visit_id":bookmark.visit_id,"reference":ref,"options":plan.options}
	if bookmark.has("cue_revision"):
		original.cue_revision=bookmark.cue_revision
	var legacy := Manuscript.same_source_value(saved, original)
	if not Manuscript.localize_menu(original):
		return false
	return legacy or Manuscript.same_source_value(saved, original)


func _valid_line_audio(step: Dictionary, line: Dictionary, event: Dictionary, state: Dictionary) -> bool:
	if step.has("voice_gate"):
		if not is_instance_valid(_ot_host):
			return false
		var allowed: bool = _ot_host.voice_enabled(step, state)
		if event.get("voice_allowed") != allowed:
			return false
		if not allowed:
			line.erase("voice")
	elif event.has("voice_allowed") and not (event.has("ot_chapter_line") and _chapter01.owns(event.reference)):
		return false
	for key: String in ["voice", "voice_request", "voice_gate", "otr_refusal_font"]:
		if event.has(key) != line.has(key) or not Manuscript.same_source_value(event.get(key),line.get(key)):
			return false
	return true


func validate_snapshot(bookmark: Dictionary) -> bool:
	if not _prepare():
		return false
	if bookmark.get("schema") != SNAPSHOT_SCHEMA or bookmark.get("scene_tree") != _digest:
		return false
	for key in ["epoch", "product_id", "visit_id"]:
		if not bookmark.get(key) is String or bookmark[key].is_empty():
			return false
	if not bookmark.get("visit_counter") is int or int(bookmark["visit_counter"]) < 1:
		return false
	if not bookmark.get("entry_pending") is bool or not bookmark.get("stack") is Array:
		return false
	for key in ["reference", "native_cursor", "state", "event", "resume"]:
		if not bookmark.get(key) is Dictionary:
			return false

	if Refusal.owns(bookmark.reference) and (bookmark.product_id != "main" or not is_instance_valid(_ot_host) \
			or not _ot_host.valid_01d_handoff(bookmark.state,bookmark.epoch,bookmark.visit_id,true)):
		return false
	if bookmark.has("otv_source_prefix") and not _otv_saved_prefix_valid(bookmark):
		return false
	# Old normal bookmarks (including missing G892) remain valid. Unverified
	# replay bookmarks cannot manufacture a native Gallery parent.
	if bookmark.state.get("ot",{}).get("flags",{}).get("892",0)!=0 or not bookmark.state.get("ot",{}).get("replay_context",{}).is_empty():return false
	if bookmark["event"].get("kind") not in [null, "line", "choice", "blocked", "end"]:
		return false
	if bookmark.has("normal_source_history_v1"):
		var normal:Variant=bookmark.normal_source_history_v1
		if not normal is Dictionary or normal.get("schema")!="ot-normal-source-history/1" or normal.get("epoch")!=bookmark.epoch or normal.get("visit_id")!=bookmark.visit_id or bookmark.product_id!="main" or not bookmark.state.get("ot",{}).get("flags",{}).get("892") is int:
			return false
	if bookmark.has("lighting_state_v1") and not _lighting_writes.history_marker_valid(bookmark.lighting_state_v1,bookmark.state,bookmark.reference,bookmark.epoch,bookmark.visit_id):
		return false
	if bookmark.has("stage_entry_context"):
		var ctx: Variant = bookmark["stage_entry_context"]
		if not ctx is Dictionary or ctx.get("epoch") != bookmark["epoch"] or ctx.get("visit_id") != bookmark["visit_id"]:
			return false
	if bookmark.has("stage_mode"):
		var mode: Variant = bookmark["stage_mode"]
		if not mode is Dictionary or mode.get("epoch") != bookmark["epoch"] or mode.get("visit_id") != bookmark["visit_id"] or mode.get("scene") != bookmark.reference.get("scene") or not bookmark.has("stage_entry_context"):
			return false
	if bookmark.has("stage_span_visit"):
		var span_visit: Variant = bookmark["stage_span_visit"]
		if not span_visit is Dictionary or span_visit.get("epoch") != bookmark["epoch"] or span_visit.get("visit_id") != bookmark["visit_id"] or span_visit.get("scene") != bookmark.reference.get("scene"):
			return false
	var ref: Dictionary = bookmark["reference"]
	var event: Dictionary = bookmark["event"]
	var continuation: Dictionary = bookmark["resume"]
	var np_revision := ""
	if bookmark.has("np_r10_sha256"):
		if bookmark["np_r10_sha256"] != NP_R10_SHA or bookmark["product_id"] != "np-asuka" \
				or ref.get("source") != "NP" or not _prepare_np_r10() or _np_ref(ref.get("step")) != ref \
				or bookmark["native_cursor"] != _np_cursor(ref) or not _np_snapshot_frames_valid(bookmark):
			return false
		if not event.is_empty() and event.get("np_r10_sha256") != NP_R10_SHA:
			return false
		np_revision = NP_R10_SHA
	if not event.is_empty() and (event.get("reference") != ref \
			or event.get("visit_id") != bookmark["visit_id"] or event.get("epoch") != bookmark["epoch"]):
		return false
	if event.get("kind") in ["line","choice"]:
		# A prior migration rebuilt the root cursor but left the event cursor
		# empty. Only repair a line whose page AND root match the source wait
		# below. Never reconcile two different non-empty cursors.
		var migrated: bool = is_same(ref.get("source"), "OTA") and event.kind == "line" \
				and event.has("ota_source_line") and is_same(continuation.get("origin"), "step") \
				and Manuscript.same_source_value(event.get("native_cursor", {}), {})
		if bookmark.entry_pending or event.get("source") != ref.get("source") or event.get("scene") != ref.get("scene") \
				or event.get("step") != ref.get("step") or not ref.get("step") is String \
				or (not migrated and not Manuscript.same_source_value(event.get("native_cursor",{}),bookmark.native_cursor)):
			return false
	var source_line: bool = continuation.get("origin") == "before_line"
	var cursor: Variant = continuation.get("anchor") if source_line else ref
	if not cursor is Dictionary:
		return false
	var whole:=bookmark.has("whole_upgrade_visit_v1")
	var whole_view:Variant=_whole_view(bookmark.get("whole_upgrade_visit_v1",{})) if whole else false
	if whole and (not bookmark.get("whole_upgrade_live") is bool or not _cues.plan_for_marker(bookmark.whole_upgrade_visit_v1).valid_marker(bookmark.whole_upgrade_visit_v1,cursor,bookmark.epoch,bookmark.visit_id)):return false
	var legacy_ot := not whole and _snapshot_uses_pre_r17(bookmark, cursor)
	var doc := _load_target_scene(cursor, whole_view, legacy_ot, np_revision,true)
	if whole and bookmark.get("cue_revision")!=doc.get("cue_revision"):return false
	if doc.is_empty():
		return false
	if cursor.has("step"):
		if not cursor["step"] is String:
			return false
		var step := _store.step_at(doc, cursor["step"])
		if step.is_empty():
			var entry := _ota_old_entry_alias(bookmark, cursor, doc)
			if entry.is_empty():
				return false
			step = _store.step_at(doc, entry)
			if step.is_empty():
				return false
		if not _reviewed.is_empty() and is_same(_reviewed.doc,doc):
			step=step.duplicate(true)
		if step.get("resolver") in ["ot.plan_choice", "otr.ai_choice_01d"] and event.get("kind") != "choice" \
				and not (event.is_empty() and continuation.is_empty() and bookmark.entry_pending):
			return false
		if event.get("kind") in ["line","choice"] and not Manuscript.same_source_value(continuation.get("step"),step):
			return false
		if event.get("kind") == "choice" and ref.source in ["OT","OTR"] and not _valid_main_menu(bookmark,step):
			return false
		if not np_revision.is_empty() and event.get("kind") == "choice" \
				and not _np_snapshot_choice_valid(bookmark, ref, step):
			return false
		if event.get("kind") == "choice" and not _ota_menu_script.valid_bookmark(cursor, step, bookmark):
			return false
		if source_line:
			if not _validate_source_line(cursor, step, bookmark["state"], event, continuation):
				return false
		elif event.get("kind") == "line":
			var line := _store.read_line(doc, step)
			if line.is_empty() or not Manuscript.saved_matches(ref, event, Manuscript.lookup(ref)):
				return false
			if continuation.size() != 3 or continuation.get("origin")!="step" or continuation.get("owner")!="" \
					or not _valid_line_audio(step, line, event, bookmark.state):
				return false
			if not np_revision.is_empty() and event.get("np_line") != line.get("np_line"):
				return false
			if step.has("ota_page"):
				if not _valid_ota_line(bookmark, step.ota_page):
					return false
			elif event.has("ota_source_line"):
				return false
			if legacy_ot and _chapter01.owns(ref) and not _chapter01.valid_line_snapshot(bookmark["state"], ref, event,
					bookmark["epoch"], bookmark["visit_id"]):
				return false
			if step.get("command")=="ot.source_dialogue":
				if step.source_dialogue.get("exclude_otr_coda") == true and is_instance_valid(_ot_host) and _ot_host._r_coda_owns(ref, bookmark.state, bookmark.epoch):
					return false
				if event.get("source_dialogue")!=step.get("source_dialogue") or not bookmark.has("normal_source_history_v1") or bookmark.get("approx_visit_v1",{}).get("normal_G892_zero")!=true or bookmark.state.get("ot",{}).get("flags",{}).get("905")!=0:return false
			elif event.has("source_dialogue"):return false
			if event.has("otr_20a_source_font") and not _otr_visual_live.valid_20a_font(ref,event.otr_20a_source_font):
				return false
	elif source_line or not _has_cursor(cursor):
		return false
	if event.get("kind") in ["line", "choice"]:
		var raw: Variant = continuation.get("step")
		if not raw is Dictionary or (cursor.has("step") and raw.get("id") != cursor["step"]):
			return false
		if not _valid_continuation(continuation):
			return false
	return (not bookmark.has("otr_20a_checkpoint_v1") or bookmark.has("otr_visual_visit_v1")) \
		and (not bookmark.has("otr_06c_bg20c_v1") or bookmark.has("otr_visual_visit_v1")) \
		and (not bookmark.has("otr_visual_visit_v1") \
			or not _otr_visual_live.bookmark_visit(bookmark, bookmark["epoch"]).is_empty())


func r24_bookmark_scope(bookmark: Dictionary) -> Dictionary:
	if not _ot_host._r24.enabled:
		return {}
	var contract := load("res://formal/r24_bookmark.gd") as Script
	return contract.scope(bookmark, _ot_host._r24.story)


# A chapter card can contain a settled predecessor's pages and a target that
# had already passed inherited-program admission. Match that original edge;
# the presenter must still verify BOTH restored pages before any cue runs.
func flow_entry_replay(bookmark: Dictionary, opening_owner: Dictionary) -> Dictionary:
	if not bookmark.get("entry_pending", false) or not bookmark.get("event", {}).is_empty() \
			or not bookmark.get("resume", {}).is_empty() or not bookmark.get("native_cursor", {}).is_empty():
		return {}
	return _saved_source_route(bookmark, opening_owner, true)


func _saved_source_route(bookmark: Dictionary, opening_owner: Dictionary, at_entry: bool, card_choice := false) -> Dictionary:
	if bookmark.get("product_id") != "main" or bookmark.get("whole_upgrade_live") != true:
		return {}
	var ref: Dictionary = bookmark.reference
	var marker: Dictionary = bookmark.get("whole_upgrade_visit_v1", {})
	var opening: bool = _cues.opening_plan.valid_marker(marker, ref, bookmark.epoch, bookmark.visit_id)
	if not opening and not _cues.inherited_plan.valid_marker(marker, ref, bookmark.epoch, bookmark.visit_id):
		return {}
	var ctx: Dictionary = bookmark.get("stage_entry_context", {})
	if not ctx.get("target") is Dictionary or not ctx.get("previous") is Dictionary or not ctx.get("previous_visit_id") is String:
		return {}
	var target: Dictionary = ctx.target
	var prior: Dictionary = ctx.get("previous", {})
	var visit: String = ctx.get("previous_visit_id", "")
	var flags: Dictionary = bookmark.state.get("ot", {}).get("flags", {})
	if not bookmark.has("normal_source_history_v1") or not bookmark.has("lighting_state_v1") or not flags.get("864") is int \
			or ctx.get("source") != "OT" or ctx.get("epoch") != bookmark.epoch or ctx.get("visit_id") != bookmark.visit_id \
			or target.get("source") != "OT" or target.get("scene") != ref.scene or prior.get("source") != "OT" \
			or visit.is_empty() or visit == bookmark.visit_id or ctx.get("flags") != {"864":flags.get("864"), "905":0} \
			or flags.get("905") != 0 or flags.get("892") != 0:
		return {}
	var doc := _load_target_scene(ref, "opening" if opening else "inherited",false,null,true)
	if doc.is_empty() or target.get("step") != doc.get("entry") \
			or (at_entry and ref.get("step") != doc.get("cue_leading", {}).get(target.step, target.step)):
		return {}
	var predecessor := _store.load_scene("OT", str(prior.get("scene", "")))
	var step := _store.step_at(predecessor, str(prior.get("step", ""))) if not predecessor.is_empty() else {}
	if opening:
		var pin: Dictionary = _cues.opening_plan.scene_pin(ref.scene).duplicate(false)
		var tail: Dictionary = pin.get("initial_source_route", {}).get("typed_predecessor_bridge_evidence", {}).get("predecessor_exact_source_tail", {})
		var scope := {"source":"OT", "scene":ref.scene, "visit_id":bookmark.visit_id}
		if opening_owner != scope or prior.get("scene") != "s01_01a.sob" or ctx.get("edge_id") != "" \
				or step.get("kind") != "jump" or step.get("id") != tail.get("anchor") or _store.next_reference(predecessor, step.id) != target:
			return {}
		pin["saved_opening_entry"] = {"epoch":bookmark.epoch, "scope":scope}
		return pin
	var seal: Dictionary = {}
	for row: Dictionary in _inherited_tail.rows.get(ref.scene, []):
		if row.previous_scene != prior.scene or row.entry_step != target.step or not row.get("live_main_owner_contract", {}).is_empty():
			continue
		for edge: Dictionary in row.actual_outgoing_candidates:
			if edge.step != step.get("id") or edge.kind != step.get("kind") or edge.runtime_edge_id != ctx.get("edge_id"):
				continue
			if edge.kind == "dispatch" and edge.get("actual_choice_row") != null:
				if not card_choice or not _saved_card_choice_matches(bookmark, step, row, edge):
					continue
			elif edge.kind == "dispatch":
				if step.get("resolver") != "ot.original_guard_slice" or edge.get("native_guard_exact_case_pc") == null:
					continue
				var plan: Dictionary = _ot_host.resolve(prior, step, bookmark.state, bookmark.epoch, visit)
				var guard: Dictionary = plan.get("source_guard_edge_receipt", {})
				if guard.get("target") != {"source":"OT", "scene":ref.scene} \
						or guard.get("h1") != edge.native_guard_exact_case_pc or guard.get("ret") != edge.native_guard_exact_ret_pc:
					continue
			elif edge.kind != "jump" or _store.next_reference(predecessor, step.id) != target:
				continue
			if not seal.is_empty():
				return {}
			seal = row
	if seal.is_empty():
		return {}
	var pin: Dictionary = _cues.inherited_plan.scene_pin(ref.scene).duplicate(false)
	pin["saved_inherited_entry"] = {"epoch":bookmark.epoch, "visit_id":bookmark.visit_id, "edge":seal, "previous":{"source":"OT", "scene":prior.scene, "visit_id":visit}}
	return pin


func resume_flow_entry(pin: Dictionary, saved_epoch: String) -> Dictionary:
	if not (_entry_pending and _event.is_empty() and _whole_upgrade_history and _whole_upgrade_preflight.is_valid()):
		return _block("无法核对章节入口。")
	var rebased := pin.duplicate(false)
	var key := "saved_opening_entry" if pin.has("saved_opening_entry") else "saved_inherited_entry"
	rebased[key] = pin[key].merged({"epoch":_epoch}, true) if pin[key].get("epoch") == saved_epoch else {}
	var receipt: Variant = _whole_upgrade_preflight.call(_whole_upgrade_visit, rebased, _state.ot.flags)
	if not receipt is Dictionary or receipt != _whole_upgrade_visit:
		return _block("无法恢复章节入口画面。")
	_whole_upgrade_live = true
	return _pump()


func restore(bookmark: Dictionary, flow_card := false, defer_flow_entry := false, chapter_restart := "") -> Dictionary:
	if not validate_snapshot(bookmark):
		return _event_for("blocked", {"reason": "书签版本或正式位置无法核对。", "restore_unchanged": true})
	var staged_otv := {}
	if bookmark.has("otv_source_prefix"):
		staged_otv = _prepare_otv_restore(bookmark)
		if not staged_otv.has("plan"):
			return _event_for("blocked", {"restore_unchanged": true,
				"reason": staged_otv.get("reason", "美咲篇存档的演出顺序与当前剧本不匹配。")})
	_eye14a_entry = {}
	if _otr_chapter_donor != null:
		_otr_chapter_donor.clear()
	if _otr_visual_live != null:
		_otr_visual_live.clear()
	if _otr_aya06 != null:
		_otr_aya06.clear()
	_otr_span_visit={}
	_otr_restored_visual_visit = {}
	_otr_audio_completed={}
	_otv_candidate_visit={};_otv_candidate_first_read=false;_otv_source_route=false
	_opening_custody_fresh_epoch="";_opening_custody_receipt={}
	_clear_source_dialogue()
	_source_ui_entry={}
	_reference_audio_entry={}
	_clear_suffix()
	_cg_source_predecessor = {}
	_cold_opening_epoch = ""
	_np_r10 = bookmark.get("np_r10_sha256") == NP_R10_SHA
	_sync_profile()
	_clear_replay_prefix()
	var old_epoch: String = bookmark["epoch"]
	_epoch = _new_epoch()
	_product = bookmark["product_id"]
	_visit_id = bookmark["visit_id"]
	_visit_counter = bookmark["visit_counter"]
	var continuation: Dictionary = bookmark["resume"]
	var cursor: Dictionary = continuation["anchor"] if continuation.get("origin") == "before_line" else bookmark["reference"]
	_reference = cursor.duplicate(true)
	_native_cursor = bookmark["native_cursor"].duplicate(true)
	_stage_entry_context = _rebase(bookmark.get("stage_entry_context", {}), old_epoch)
	_stage_mode = _rebase(bookmark.get("stage_mode", {}), old_epoch)
	_stage_span_completed = {}
	_stage_span_visit = _rebase(bookmark.get("stage_span_visit", {}), old_epoch)
	_approx_visit = _rebase(bookmark.get("approx_visit_v1", {}), old_epoch)
	_approx_completed = {}
	_cg_span_pending = {}
	_cg_span_receipt = {}
	_whole_upgrade_visit=_rebase(bookmark.get("whole_upgrade_visit_v1",{}),old_epoch)
	_whole_upgrade_live=not _whole_upgrade_visit.is_empty() and bookmark.get("whole_upgrade_live")==true
	_whole_upgrade_history=not _whole_upgrade_visit.is_empty()
	_tail_ledger=[];_tail_visit_live=false
	_restored_tail = {}
	var inherited_history:bool=not _whole_upgrade_visit.is_empty() and _cues.plan_for_marker(_whole_upgrade_visit)!=_cues.whole_plan
	if inherited_history:_whole_upgrade_live=false
	var restore_cursor: Dictionary = bookmark["resume"].get("anchor", _reference)
	_legacy_ot_view = _whole_upgrade_visit.is_empty() and _snapshot_uses_pre_r17(bookmark, restore_cursor)
	_scene = staged_otv.plan.document if not staged_otv.is_empty() else \
		_load_target_scene(_reference, _whole_view(_whole_upgrade_visit), _legacy_ot_view,null,false,true)
	_reviewed={}
	_entry_pending = bookmark["entry_pending"]
	_state = _rebase(bookmark["state"], old_epoch)
	_normal_source_origin_known=bookmark.has("normal_source_history_v1")
	if not _normal_source_origin_known:
		_approx_visit.erase("normal_G892_zero")
		_tail_ledger=[];_tail_visit_live=false
	_lighting_state_known=bookmark.has("lighting_state_v1")
	_lighting_visit=_rebase(bookmark.get("lighting_state_v1",{}).get("visit",{}),old_epoch) if _lighting_state_known else {}
	_reference_audio_visit_mode=_reference_audio_configured and bookmark.get("reference_audio_mode")=="reference_approximate" and _product=="main"
	_reference_audio_predecessor={}
	_state["profile"] = _profile.duplicate(true)
	_stack = _rebase(bookmark["stack"], old_epoch)
	_resume = _rebase(bookmark["resume"], old_epoch)
	_event = _rebase(bookmark["event"], old_epoch)
	if _event.get("kind") == "line":
		var row := Manuscript.lookup(_event.reference)
		if row.is_empty():
			return _block(Manuscript.last_error)
		Manuscript.apply_line(_event, row)
	elif _event.get("kind") == "choice" and not _translate_choice():
		return _block("存档对应选单无法核对。" + Manuscript.last_error)
	_apply_current_age_choices()
	if _event.get("kind") == "line":
		var sc05_frame := _ota_sc05_active_gallery_frame()
		if not sc05_frame.is_empty() and not sc05_frame.has(OTAGalleryEntry.SC05_CHAPTER_PAGE):
			# Original gallery recalls cannot create player saves. A legacy chapter
			# with this proved parent may return to title without guessing its page.
			sc05_frame[OTAGalleryEntry.SC05_CHAPTER_PAGE] = ""
	# validate_snapshot has re-admitted this exact original wait and its options.
	# The original menu can still cancel when an older event omitted that bit.
	if _event.get("kind") == "choice" and not _event.has("ota_choice_cancel") \
			and _ota_menu_script.cancellable_wait(_reference, _resume.get("step", {})):
		_event["ota_choice_cancel"] = true
	_otr_restored_visual_visit = _otr_visual_live.bookmark_visit(bookmark, _epoch)
	if bookmark.has("otr_20a_checkpoint_v1"):
		_otr_visual_live.resume_20a_checkpoint(_rebase(bookmark.otr_20a_checkpoint_v1, old_epoch), _otr_restored_visual_visit)
	_otr_visual_live.note_06c_bg20c_restore(bookmark,_otr_restored_visual_visit)
	if not staged_otv.is_empty():
		_resume_otv_source_prefix(staged_otv, bookmark.otv_source_prefix)
	if not chapter_restart.is_empty():
		if _otr_aya06 == null or not _otr_aya06.note_chapter_restart(chapter_restart, bookmark, _state, _epoch, _visit_id):
			return _block("亚衣第 160 章的章首入口无法核对。")
		_reference["step"] = _scene["entry"]
		_entry_pending = true
		_event = {}
		_resume = {}
	if _cues.ota.owns(_reference):
		_restore_ota_position()
	if not _event.is_empty():
		_event["epoch"] = _epoch
		_observe_restored_line_tail()
		if _event.get("kind") == "line" and _compiled_chapter_owns(_reference):
			_chapter01.restore_line(_state, _reference, _event, _epoch, _visit_id)
		if _event.has("source_dialogue"):
			_source_dialogue_bridge={"line_id":_event.step,"epoch":_epoch,"visit_id":_visit_id,"phase":"presented"}
	# A chapter card is recorded before its leading cues. The original
	# first line uses the same normal-entry receipt as a natural visit.
	if flow_card and _entry_pending and _event.is_empty() and _resume.is_empty() and _native_cursor.is_empty() \
			and _product == "main" and _reference.get("source") == "OT" and _normal_source_origin_known \
			and _approx_visit.get("scene") == _reference.scene and _approx_visit.get("epoch") == _epoch and _approx_visit.get("visit_id") == _visit_id \
			and _approx_visit.get("normal_G892_zero") == true and _state.ot.flags.get("892") == 0 \
			and _reference.step == _scene.get("cue_leading", {}).get(_scene.entry, _scene.entry):
		_reference_audio_entry = {"scene":_reference.scene, "epoch":_epoch, "visit_id":_visit_id, "mode":"normal"}
	if defer_flow_entry and inherited_history and _entry_pending and _event.is_empty():
		return _event_for("flow_entry", {})
	if flow_card and _otr_aya06 != null:
		_otr_aya06.note_restored_entry(bookmark, _reference, _state, _epoch, _visit_id, flow_card)
	return _pump()


func _np_snapshot_choice_valid(bookmark: Dictionary, ref: Dictionary, canonical: Dictionary) -> bool:
	var resume: Dictionary = bookmark["resume"]
	if (resume.get("origin") != "step" or resume.get("owner") != _host_name(_side_host)
			or canonical.get("kind") != "dispatch" or not resume.get("step") is Dictionary):
		return false
	# Production graph JSON and native Variant saves may encode equal integers differently.
	if JSON.parse_string(JSON.stringify(resume["step"])) != JSON.parse_string(JSON.stringify(canonical)):
		return false
	var stack: Array = bookmark["stack"]
	var settings := _np_settings.duplicate()
	# The offered read prompt belongs to its saved visit independently of today's setting.
	if _np_node(ref["step"]).get("control", {}).get("kind") == "chapter_call":
		# resolve() can recreate an identical menu, but choose() consumes the
		# original offer in the saved state. Check it before rebasing the visit.
		var offer := {"node": ref.step, "epoch": bookmark.epoch, "visit_id": bookmark.visit_id}
		var profile: Variant = bookmark.state.get("profile")
		if not ReceiptFields.matches(bookmark.state.side.NP.get("active_read_choice"), offer) \
				or not profile is Dictionary or not profile.get("np_r10_completed_chapters") is Array:
			return false
		settings["ask_read_skip"] = true
	var ctx := {"graph_sha256": NP_R10_SHA, "epoch": bookmark["epoch"], "visit_id": bookmark["visit_id"],
		"stack": stack, "frame": stack.back() if not stack.is_empty() else {}, "settings": settings}
	var expected: Dictionary = _side_host.call("plan_np_r10", &"resolve", ref, canonical, bookmark["state"], ctx)
	if expected.get("kind") != "choice":
		return false
	var offered: Array = []
	for original: Dictionary in expected.get("options", []):
		var option := original.duplicate(true)
		option["text"] = original.get("text", original.get("label"))
		option["enabled"] = original.get("enabled", true) == true
		offered.append(option)
	var supplied: Variant = JSON.parse_string(JSON.stringify(bookmark["event"].get("options")))
	if expected.get("prompt") == bookmark["event"].get("prompt") and JSON.parse_string(JSON.stringify(offered)) == supplied:
		return true
	var localized := {"options": offered, "prompt": expected.get("prompt")}
	return Manuscript.localize_menu(localized, ref) and localized.get("prompt") == bookmark["event"].get("prompt") \
		and JSON.parse_string(JSON.stringify(localized.options)) == supplied


func _np_snapshot_frames_valid(bookmark: Dictionary) -> bool:
	var side: Variant = bookmark.state.get("side")
	if not side is Dictionary or not side.get("NP") is Dictionary:
		return false
	var local: Dictionary = side.NP
	if not ReceiptFields.matches(local.get("epoch"), bookmark.epoch) \
			or not ReceiptFields.matches(local.get("np_r10_sha256"), NP_R10_SHA):
		return false
	var displayed: bool = bookmark.event.get("kind") in ["line", "choice"]
	# A gallery child returns to its live gallery callback, never to a
	# chapter. Normal play must instead connect the title to the current page.
	if displayed and bookmark.stack.is_empty():
		return _gallery_np_return.is_valid() and not local.has("work_selection") \
			and _same_scene(_reference, bookmark.reference)
	var parent := _np_ref(NP_TITLE_ENTRY)
	var frame_ids := {}
	for frame: Variant in bookmark["stack"]:
		if not frame is Dictionary or not ReceiptFields.matches(frame.get("epoch"), bookmark.epoch) \
				or not frame.get("visit_id") is String or frame["visit_id"].is_empty() \
				or not frame.get("stack_frame_id") is String or frame["stack_frame_id"].is_empty() \
				or frame_ids.has(frame["stack_frame_id"]):
			return false
		var caller := _np_ref(frame.get("call_node"))
		if caller.is_empty() or not ReceiptFields.matches(frame.get("caller"), caller):
			return false
		if displayed and (not _same_scene(parent, caller) or not is_same(frame.get("body_retired"), false) \
				or not is_same(frame.get("skipped", false), false) or frame.get("read_decision", "") not in ["", "no"]):
			return false
		var control: Dictionary = _np_node(caller["step"]).get("control", {})
		var entry := _np_ref(control.get("edges", {}).get("callee"))
		var resume := _np_ref(control.get("edges", {}).get("resume"))
		var detour := _np_ref(control.get("edges", {}).get("date_path"))
		if entry.is_empty() or resume.is_empty() or not ReceiptFields.matches(frame.get("entry"), entry) \
				or not ReceiptFields.matches(frame.get("resume"), resume) or not ReceiptFields.matches(frame.get("callee"), entry) \
				or not ReceiptFields.matches(frame.get("entry_detour"), detour):
			return false
		if control.get("kind") == "chapter_call":
			var framework := _np_ref(control.get("framework_call", {}).get("return_anchor"))
			if not ReceiptFields.matches(frame.get("role"), "chapter") or not ReceiptFields.matches(frame.get("framework_return"), framework) \
					or frame.get("np_phase") not in ["body", "framework"]:
				return false
			if not is_same(frame.get("body_retired"), frame["np_phase"] == "framework") or not frame.get("skipped", false) is bool:
				return false
			if frame.get("body_retired") == true and frame.get("skipped", false) != true:
				var retired := _np_ref(frame.get("retired_at"))
				if retired.get("scene") != entry["scene"] or _np_node(str(frame.get("retired_at", ""))).get("control", {}).get("kind") != "return":
					return false
		elif control.get("kind") != "call" or not ReceiptFields.matches(frame.get("role"), "call") \
				or not ReceiptFields.matches(frame.get("np_phase"), "body"):
			return false
		frame_ids[frame["stack_frame_id"]] = true
		parent = entry
	return not displayed or _same_scene(parent, bookmark.reference)


func _prepare() -> bool:
	if _ready:
		return true
	# Script reads can overlap admission. Keep configuration of each live host
	# on the calling thread, after the ordinary data gates.
	var pending: Dictionary = {}
	var pool_limit := int(ProjectSettings.get_setting("threading/worker_pool/max_threads", -1))
	if (Thread.is_main_thread() and not OS.has_feature("nothreads")
			and OS.get_processor_count() > 1 and pool_limit not in [0, 1]):
		for path: String in [OT_HOST_PATH, SIDE_HOST_PATH]:
			if ResourceLoader.exists(path) and ResourceLoader.load_threaded_request(path, "Script") == OK:
				pending[path] = true
	var ready := _prepare_data(pending)
	for path: String in pending:
		ResourceLoader.load_threaded_get(path)
	return ready


# Can run before product selection on the same Session. This does not create
# a visit or offer an action. The caller owns the Session until it returns.
func prepare_shared_data() -> bool:
	return _prepare_shared_data()


# OT and the complete Session share the same store, cue projection and exact
# write capabilities. Keeping these stable also preserves source flags carried
# by the first two original stage actions.
func _prepare_shared_data() -> bool:
	if _ready or not _execution_index.is_empty():
		return true
	var manifest := DataPaths.manifest_path()
	if not _store.open_manifest(manifest, DataPaths.text_root()):
		_error = _store.last_error
		return false
	var index: Variant = FastArchive.Data.document(manifest)
	if not index is Dictionary or String(index.get("scene_tree_sha256", "")).is_empty():
		_error = "无法读取正式剧本指纹。"
		return false
	var root := DataPaths.root()
	if not _cues.configure(root, index):
		_error = _cues.last_error
		return false
	var scene_checks := CGWriteCaps.SceneChecks.new()
	if not _cg_writes.configure(root, index, true, scene_checks):
		_error = _cg_writes.last_error
		return false
	if not _lighting_writes.configure(root, index, true, scene_checks):
		_error = _lighting_writes.last_error
		return false
	if not _otr_route_audio.configure(root, index) and FastArchive.file_exists(root.path_join(_otr_route_audio.FILE)):
		_error = "OTR 原位声音侧表无效。"
		return false
	_execution_index = index
	_digest = String(index["scene_tree_sha256"])
	return true


# In the scoped opening, these controllers have no owner. Make them available
# before the first chapter, another product or a bookmark resumes on this Session.
func _prepare_full_scripts() -> bool:
	if _otr_chapter_donor != null:
		return true
	_native_eye_script = load("res://formal/ot_native_eyecatch_scope.gd") as Script
	_eye14a_script = load("res://formal/ot_eyecatch_14a.gd") as Script
	_chapter01_script = load("res://formal/ot_chapter01_session.gd") as Script
	_independent_se_script = load("res://formal/ot_g850_independent_se.gd") as Script
	_ota_targeted_page_script = load("res://formal/ota_targeted_page_entry.gd") as Script
	_ota_control_ops_script = load("res://formal/ota_control_ops.gd") as Script
	_ota_menu_script = load("res://formal/ota_menu_boundary.gd") as Script
	_ota_service_script = load("res://formal/ota_service_control.gd") as Script
	_ota_notice_script = load("res://formal/ota_notice_service.gd") as Script
	_ota_gallery_script = load("res://formal/ota_gallery_message.gd") as Script
	_ota_eye_script = load("res://formal/ota_eyecatch_control.gd") as Script
	_ota_shared_voice_script = load("res://formal/ota_shared_voice_exit.gd") as Script
	var otr_chapter_donor_script := load("res://formal/otr_chapter_donor_tails.gd") as Script
	var otr_visual_live_script := load("res://formal/otr_visual_live_session.gd") as Script
	var otr_aya06_script := load("res://formal/otr_aya06_program.gd") as Script
	var pre_r17_cues_script := load("res://formal/session_cues_pre_r17.gd") as Script
	var otr_state_writes_script := load("res://formal/otr_state_write_caps.gd") as Script
	var inherited_tail_script := load("res://formal/ot_inherited_tail.gd") as Script
	var scripts: Array[Script] = [
		_native_eye_script, _eye14a_script, _chapter01_script,
		_independent_se_script, _ota_targeted_page_script, _ota_control_ops_script,
		_ota_menu_script, _ota_service_script, _ota_notice_script,
		_ota_gallery_script, _ota_eye_script, _ota_shared_voice_script,
		otr_chapter_donor_script, otr_visual_live_script, pre_r17_cues_script,
		otr_state_writes_script, inherited_tail_script, otr_aya06_script,
	]
	for script: Script in scripts:
		if script == null or not script.can_instantiate():
			_error = "正式剧情控制脚本无法载入。"
			return false
	if ot_line_sound == null:
		_error = "正式正文音效控制脚本无法载入。"
		return false
	_chapter01 = _chapter01_script.new()
	for settings: Dictionary in _deferred_chapter_settings:
		_chapter01.update_settings(settings)
	_deferred_chapter_settings.clear()
	_ota_eye = _ota_eye_script.new()
	_inherited_tail = inherited_tail_script.new()
	_otr_state_writes = otr_state_writes_script.new()
	_pre_r17_cues = pre_r17_cues_script.new()
	_otr_visual_live = otr_visual_live_script.new()
	_otr_chapter_donor = otr_chapter_donor_script.new()
	_otr_aya06 = otr_aya06_script.new()
	return true

func _prepare_data(pending: Dictionary) -> bool:
	_error = ""
	var first:=preload("res://fast/entrance.gd").new()
	var shared:=_prepare_shared_data()
	if shared:first.start(DataPaths.root(),_execution_index,_digest)
	var parallel:=shared and first.start_flow(_flow,DataPaths.flow_dir())
	var warmed:Object
	if parallel:
		# The full controller only binds the live flow object here. All
		# load_scene calls and mutable reader cursors stay on this thread.
		warmed=_load_host(OT_HOST_PATH,pending)
	var catalog_ok:=shared and ((parallel and first.publish_flow(_flow)) or _flow.load_catalog(DataPaths.flow_dir()))
	first.collect()
	if not catalog_ok:
		if _error.is_empty():
			_error = "无法读取正式流程目录。"
		return false
	# load_catalog clears visit bookkeeping. The scoped prefix has no flow
	# node receipts, but the complete host must recognize its existing epoch.
	if not _cold_opening_epoch.is_empty():
		_flow.begin_epoch(_cold_opening_epoch)
	if not _prepare_full_scripts():
		return false
	var root := DataPaths.root()
	var controller_3:=first.take(3,_otr_chapter_donor)
	if controller_3!=null:
		_otr_chapter_donor=controller_3
	elif not _otr_chapter_donor.configure(root, _digest):
		_error = "OTR 章卡前场演出侧车无效。"
		return false
	var controller_5:=first.take(5,_otr_visual_live)
	if controller_5!=null:
		_otr_visual_live=controller_5
	elif not _otr_visual_live.configure(root, _digest):
		_error = "OTR 原位演出侧车无效。"
		return false
	var controller_1:=first.take(1,_otr_aya06)
	if controller_1!=null:
		_otr_aya06=controller_1
	elif not _otr_aya06.configure(root, _digest):
		_error = "亚衣第 160、161 章的演出数据无效。"
		return false
	var controller_2:=first.take(2,_pre_r17_cues)
	if controller_2!=null:
		_pre_r17_cues=controller_2
	elif not _pre_r17_cues.configure(root.path_join("pre-ot-r17"), _execution_index):
		_error = _pre_r17_cues.last_error
		return false
	if not ot_line_sound.configure(root, _execution_index):
		_error = ot_line_sound.last_error
		return false
	if FastArchive.file_exists(root.path_join(_ota_eye_script.FILE)):
		var controller_4:=first.take(4,_ota_eye)
		if controller_4!=null:_ota_eye=controller_4
		_ota_eye_configured = controller_4!=null or _ota_eye.configure(root)
		if not _ota_eye_configured:
			_error = _ota_eye.last_error
			return false
	if FastArchive.file_exists(root.path_join(_chapter01_script.FILE)):
		var chapter := _load_target_scene({"source": "OT", "scene": _chapter01_script.SCENE}, false, true)
		if not _chapter01.configure(root, _digest, chapter):
			_error = _chapter01.last_error
			return false
	_inherited_tail.configure(root, _cues._catalog)
	var controller_0:=first.take(0,_otr_state_writes)
	if controller_0!=null:
		_otr_state_writes=controller_0
	elif not _otr_state_writes.configure(root, _execution_index):
		_error = "OTR原位状态合同无效：" + _otr_state_writes.last_error
		return false
	var full_ot_host:=warmed if is_instance_valid(warmed) else _load_host(OT_HOST_PATH,pending)
	if is_instance_valid(warmed):preload("res://fast/entrance.gd").stats.warm_hosts+=1
	if not _cold_opening_epoch.is_empty() and not is_instance_valid(full_ot_host):
		_error = "正式本篇控制器无法载入。"
		return false
	_ot_host = full_ot_host
	_side_host = _load_host(SIDE_HOST_PATH, pending)
	_hosts.clear()
	for host: Object in [_ot_host, _side_host]:
		if is_instance_valid(host):
			_hosts.append(host)
	_execution_index = {}
	_error = ""
	_ready = true
	return true


func _load_host(path: String, pending: Dictionary = {}) -> Object:
	var script: Script
	if pending.erase(path):
		script = ResourceLoader.load_threaded_get(path) as Script
	if script == null:
		if not ResourceLoader.exists(path):
			return null
		script = load(path) as Script
	if script == null or not script.can_instantiate():
		return null
	var host: Object = script.new()
	var configured: Variant = host.call("configure", _store, _flow, DataPaths.flow_dir())
	var okay: bool = (configured is bool and bool(configured)) or (
		configured is Dictionary and configured.get("ok") == true
	)
	if not okay:
		return null
	return host


func _new_epoch() -> String:
	var value := _crypto.generate_random_bytes(16).hex_encode()
	_flow.begin_epoch(value)
	return value


func _sync_profile() -> void:
	if _replay_active() or _event.get("kind")=="gallery":return
	var runtime_profile: Variant = _state.get("profile")
	if runtime_profile is Dictionary:
		_merge_profile(runtime_profile)


func _merge_profile(incoming: Dictionary) -> void:
	_profile = _combined_profile(_profile, incoming)


func _combined_profile(previous: Dictionary, incoming: Dictionary) -> Dictionary:
	# Both mergers return detached progress. Retain the previous profile
	# for the optional OTV flag check without copying it on every line.
	var merged := _cg_writes.merge_profile(previous, incoming)
	if _otv_cg_caps != null:
		merged = _otv_cg_caps.merge_profile(previous, merged)
	return merged


func _rebase(value: Variant, old_epoch: String) -> Variant:
	if value is Dictionary:
		var result := {}
		for key: Variant in value:
			result[key] = _epoch if key == "epoch" and value[key] == old_epoch else _rebase(value[key], old_epoch)
		return result
	if value is Array:
		var result: Array = []
		for child: Variant in value:
			result.append(_rebase(child, old_epoch))
		return result
	return value


var _age_rating: RefCounted
var _age_enabled := false
var _age_pending: Dictionary = {}
var _age_visual_resume: Dictionary = {}


func set_age_rating(policy: RefCounted, enabled: bool) -> void:
	_age_visual_resume = {}
	_age_rating = policy
	_age_enabled = enabled
	_apply_current_age_choices()


func _apply_current_age_choices() -> void:
	if _event.get("kind") == "choice":
		for option: Dictionary in _event.get("options",[]):
			_apply_age_choice(option)


func _age_option_locked(id: String) -> bool:
	if not _age_enabled or _reference.get("source") != "OTA":
		return false
	var gallery := str(_reference.get("scene","")) == "gallery" and id.begins_with(OTAGalleryEntry.ITEM_PREFIX)
	var extra := str(_reference.get("scene","")) == "extra" and id.begins_with("ota:")
	if not gallery and not extra:
		return false
	if _age_rating == null or not _age_rating.ready:
		return true
	if gallery:
		return _age_rating.recall_locked("recall:OTA:"+id.trim_prefix(OTAGalleryEntry.ITEM_PREFIX))
	return _age_rating.chapter_locked("OTA:"+id.trim_prefix("ota:"))


func _apply_age_choice(option: Dictionary) -> void:
	if _age_option_locked(str(option.id)):
		option["age_original_enabled"] = option.get("age_original_enabled",option.enabled)
		option["age_original_text"] = option.get("age_original_text",option.text)
		option.enabled = false
		option.text = "全年龄模式下不可用"
	elif option.has("age_original_enabled"):
		option.enabled = option.age_original_enabled
		option.text = option.get("age_original_text",option.text)
		option.erase("age_original_enabled")
		option.erase("age_original_text")


func protected_age_reference(ref: Dictionary) -> Dictionary:
	if not _age_enabled or _age_rating == null or not _age_rating.ready:
		return {}
	return _age_rating.protected_interval(ref)


func protect_restored_age_content(ref: Dictionary) -> Dictionary:
	var interval := protected_age_reference(ref)
	if interval.is_empty():
		return current()
	return _offer_age_intermission(interval)


func _offer_age_intermission(interval: Dictionary) -> Dictionary:
	_age_pending = {"token":"", "reference":_reference.duplicate(true), "resume":interval.resume,
		"epoch":_epoch, "visit":_visit_id, "native_resume":interval.get("native_resume",{}),
		"carry_source_predecessor":interval.get("carry_source_predecessor","")}
	if not interval.resume.is_empty() and _reference.get("source") == "OTA":
		var cursor := _ota_age_resume_cursor(interval.resume)
		if not cursor.is_empty():
			_age_pending.native_resume = cursor
	if _np_r10 and not interval.resume.is_empty():
		var return_step: String = interval.resume.get("step","")
		var original_return := _np_node(return_step)
		if original_return.get("control",{}).get("kind") == "return" and _np_ref(return_step) == interval.resume:
			_age_pending.native_resume = _np_cursor(interval.resume)
	var resumable: bool = not interval.resume.is_empty() and (_native_cursor.is_empty() or not _age_pending.native_resume.is_empty())
	_nonce += 1
	_age_pending.token = "age/%s/%d" % [_epoch,_nonce]
	_event = _event_for("age_intermission",{"token":_age_pending.token,"can_continue":resumable,
		"carry_safe_stage":interval.get("carry_safe_stage",false),
		"np_fast_allowed":_np_r10 and _state.get("side",{}).get("NP",{}).get("ending_skip_input_gate") == true})
	_resume = {}
	return current()


func _ota_age_resume_cursor(target: Dictionary) -> Dictionary:
	if not _same_scene(_reference,target):
		return {}
	var step := _store.step_at(_scene,str(target.get("step","")))
	var site: Dictionary = step.get("origin",{}).get("site",{})
	var pc: Variant = site.get("offset")
	var digest: Variant = site.get("record_sha256")
	if step.get("kind") == "line":
		var page: Dictionary = step.get("ota_page",{})
		pc = page.get("wait_pc")
		digest = page.get("wait_sha256")
	elif site.get("coordinate") != "TOB_FILE":
		return {}
	if not _integral_native_pc(pc) or not digest is String or digest.length()!=64 or not digest.is_valid_hex_number(false):
		return {}
	return {"source":"OTA","scene":target.scene,"coordinate":"TOB_FILE","site":int(pc),"record_sha256":digest}


func stop_age_chapter_auto(token: String) -> void:
	if _event.get("kind") != "age_intermission" or token != _age_pending.get("token"):
		return
	var flags: Dictionary = _state.get("ot",{}).get("flags",{})
	if flags.get("844") == 1:
		flags["844"] = 0


func confirm_age_intermission(token: String) -> Dictionary:
	if (_event.get("kind")!="age_intermission" or token!=_age_pending.get("token")
		or _epoch!=_age_pending.get("epoch") or _visit_id!=_age_pending.get("visit")
		or _reference!=_age_pending.get("reference")):
		return current()
	var target: Dictionary = _age_pending.resume
	var native: Dictionary = _age_pending.native_resume
	var predecessor: String = _age_pending.carry_source_predecessor
	var skipped := protected_age_reference(_reference)
	_age_visual_resume = {}
	_age_pending.clear()
	if target.is_empty() or (not _native_cursor.is_empty() and native.is_empty()):
		return _block("没有可验证的全年龄续接点。可切回 R18 或选择其他存档。")
	_event = {}
	_resume = {}
	_entry_pending = false
	var moved := not _same_scene(_reference,target)
	if not _seek(target,native,"",moved,true):
		return current()
	# Narrow relation certified by the rating data and the actual resumed cue.
	# It supplies the local cue guard without publishing a protected line.
	if not moved and target.get("source") == "OT":
		var cue := _store.step_at(_scene, target.step)
		if not predecessor.is_empty() and cue.get("approx_source_predecessor") == predecessor:
			_cg_source_predecessor = _reference.merged({"step":predecessor,"epoch":_epoch,"visit_id":_visit_id},true)
		elif predecessor.is_empty():
			_age_visual_resume = _age_resume_chain(skipped, cue)
	return _pump()


func _age_resume_chain(skipped: Dictionary, cue: Dictionary) -> Dictionary:
	# A safe visual chain may depend on the final line of the skipped range.
	# Do not mark that line read or grant CG, lighting or audio permissions.
	var prior: String = cue.get("approx_source_predecessor", "")
	if skipped.get("resume") != _reference or not prior.begins_with("line-") \
			or cue.get("id") != _reference.get("step") or cue.get("command") != "ot.stage_approx" \
			or cue.get(SessionCues.VERIFIED_CUE) != true or cue.get("approx_chain") != [] \
			or protected_age_reference(_reference.merged({"step":prior}, true)) != skipped:
		return {}
	var resume := {"first":cue.id, "prior":prior, "epoch":_epoch, "visit":_visit_id, "scene":_reference.scene}
	if cue.has("source_suffix_scope"):
		# Continuous play can use a mixed scene where the original replacement
		# and its wait were both skipped. Only admit a fresh, self-contained
		# background transition and its own wait. Never attest the skipped pair.
		var meta: Dictionary = cue.source_suffix_scope
		if not _valid_suffix_meta(meta, cue) or meta.role != "member" \
				or cue.origin.site.get("callee") != 108336 or cue.get("wait") != "none" \
				or protected_age_reference(_reference.merged({"step":meta.seed_id}, true)) != skipped \
				or protected_age_reference(_reference.merged({"step":meta.seed_wait_id}, true)) != skipped:
			return {}
		var following := _store.next_reference(_scene, cue.id)
		var endpoint := _store.step_at(_scene, following.get("step", ""))
		if endpoint.get("command") != "ot.stage_approx" or endpoint.get(SessionCues.VERIFIED_CUE) != true \
				or endpoint.origin.site.get("callee") != 105816 or endpoint.get("wait") != "complete" \
				or endpoint.get("source_suffix_scope") != meta or endpoint.get("approx_chain") != [cue.id] \
				or endpoint.get("approx_source_predecessor") != prior or not protected_age_reference(following).is_empty():
			return {}
		resume["wait"] = endpoint.id
		resume["scope"] = meta
	return resume


func _age_visual_continuation(step: Dictionary) -> bool:
	var resume := _age_visual_resume
	return _age_enabled and not resume.is_empty() and resume.epoch == _epoch and resume.visit == _visit_id \
		and resume.scene == _reference.get("scene") and step.get("id") == _reference.get("step") \
		and step.get("command") == "ot.stage_approx" and step.get(SessionCues.VERIFIED_CUE) == true \
		and step.get("approx_source_predecessor") == resume.prior \
		and (step.id == resume.first or resume.first in step.get("approx_chain", []))


func _age_visual_pair(step: Dictionary) -> bool:
	return _age_visual_resume.has("wait") and _age_visual_continuation(step) \
		and step.id in [_age_visual_resume.first, _age_visual_resume.wait] \
		and step.get("source_suffix_scope") == _age_visual_resume.scope \
		and _suffix_pending.is_empty() and _suffix_attested.is_empty()


func _pump() -> Dictionary:
	for turn in MAX_INTERNAL_STEPS:
		if not _event.is_empty():
			return current()
		if _reference.is_empty():
			return _block("运行器没有可执行的正式位置。")
		if _age_enabled:
			if _age_rating == null or not _age_rating.ready:
				return _block("全年龄分级数据不可用。")
			if not protected_age_reference(_reference).is_empty():
				return protect_restored_age_content(_reference)
		if _entry_pending:
			_entry_pending = false
			var selected := _host_plan("enter", {})
			if not selected.is_empty():
				var plan: Dictionary = selected["plan"]
				if plan.get("kind") != "continue":
					_apply_plan(plan, plan.get("step", {}), "enter", selected["owner"])
					continue
				_adopt_state(plan)
		if _compiled_chapter_owns(_reference):
			_execute_chapter01()
			continue
		if not _reference.has("step"):
			return _block("没有宿主接管受限原机游标。")
		var step := _store.step_at(_scene, _reference["step"])
		if step.is_empty():
			return _block(_store.last_error)
		var hook := _host_plan("before_step", step)
		if not hook.is_empty():
			if hook["plan"].get("kind") != "continue":
				_apply_plan(hook["plan"], step, "before", hook["owner"])
				continue
			_adopt_state(hook["plan"])
		if _aya06_donor_ready() and _native_cursor.is_empty():
			if _otr_aya06.supersedes_donor_tail(_reference, step, _state, _epoch, _visit_id):
				_step_forward()
				continue
			step = _otr_aya06.adjust_donor_tail_step(_reference, step, _state, _epoch, _visit_id)
		if _ready and _otr_aya06.owns(_reference):
			if _otr_aya06.supersedes(_reference, step):
				_step_forward()
				continue
			var aya_action: Dictionary = _otr_aya06.take(_reference, _epoch, _visit_id, _state.get("otr", {}).get("owner", ""))
			if not aya_action.is_empty():
				_offer_action(aya_action, step, "otr_aya06", null, {})
				continue
		elif _ready:
			if _otr_visual_live.legacy_superseded(_reference, _otr_visual_visit()):
				_step_forward()
				continue
			var otr_visual: Dictionary = _otr_visual_live.take(_reference, _otr_visual_visit())
			if not otr_visual.is_empty():
				_offer_action(otr_visual, step, "otr_visual_live", null, {})
				continue
			if _otr_chapter_donor.consume_legacy(_reference,_epoch,_visit_id):
				_step_forward()
				continue
			var chapter_tail: Dictionary = _otr_chapter_donor.take(_reference,step,_source_dialogue_previous,_state,
				_epoch,_visit_id,_product,_normal_source_origin_known and not _replay_active())
			if not chapter_tail.is_empty():
				_offer_action(chapter_tail,step,"otr_chapter_donor",null,{})
				continue
			if _product == "main" and not _replay_active():
				var residual := _otr_route_audio.take(_reference, step, _otr_visual_visit(), _source_dialogue_previous)
				if not residual.is_empty():
					_offer_action(residual, step, "otr_route_audio", null, {})
					continue
		_execute_step(step)
	return _block("连续内部控制超出执行边界，已停在实际位置。")


func _execute_chapter01() -> void:
	if not _state.get("ot", {}).get("flags") is Dictionary:
		_block("首章入口没有实际本篇状态。")
		return
	var plan: Dictionary = _chapter01.next(_state, _epoch, _visit_id)
	match plan["kind"]:
		"line":
			var location := {"source": "OT", "scene": _chapter01_script.SCENE, "step": plan["step"]}
			if not _seek(location, {}, "", false):
				return
			var step := _store.step_at(_scene, _reference["step"])
			var line := _store.read_line(_scene, step)
			if line.is_empty():
				_block(_store.last_error)
				return
			line.merge(_chapter01.line_fields(plan["step"], _state), true)
			_event = _event_for("line", line)
			_resume = {"step": step.duplicate(true), "origin": "step", "owner": ""}
		"action":
			var action: Dictionary = plan["action"]
			var pc: int = action["args"]["chapter_pc"]
			var operation := "OT:%s:%s:%d" % [_chapter01_script.SCENE, _visit_id, pc]
			_offer_action(action, action, "chapter01", null, {"operation_id": operation})
			_event["chapter_pc"] = pc
			_event["step"] = action["id"]
			_event["reference"]["step"] = action["id"]
		"jump":
			if _seek(plan["target"]):
				_chapter01.commit_replacement(_state)
				if is_instance_valid(_ot_host):
					_commit_profile({"profile": _ot_host.call("persistent_state", _state)})
		"blocked":
			_block(plan["reason"])


var _04b_tail_owner:Dictionary={}
func _clear_suffix() -> void:
	_suffix_pending={}
	_suffix_attested={}
	_04b_tail_owner={}



func _suffix_context(meta:Dictionary)->Dictionary:
	return {"scene":_reference.get("scene"),"epoch":_epoch,"visit_id":_visit_id,"seed_id":meta.get("seed_id"),"seed_wait_id":meta.get("seed_wait_id")}


func _valid_suffix_meta(meta:Variant, step:Dictionary)->bool:
	if not meta is Dictionary or meta.size()!=3 or not meta.get("seed_id") is String or not meta.get("seed_wait_id") is String or meta.seed_id==meta.seed_wait_id or meta.get("role") not in ["seed_prefix","seed","seed_wait","member"]:
		return false
	var prefix:String="ot-approx:"+str(_reference.get("scene"))+":"
	if not meta.seed_id.begins_with(prefix) or not meta.seed_wait_id.begins_with(prefix):
		return false
	return step.get("id")==meta.seed_id if meta.role=="seed" else (step.get("id")==meta.seed_wait_id if meta.role=="seed_wait" else step.get("id") not in [meta.seed_id,meta.seed_wait_id])


func _suffix_ready(step:Dictionary)->bool:
	var meta:Variant=step.get("source_suffix_scope")
	if not _valid_suffix_meta(meta,step):
		return false
	var ctx:=_suffix_context(meta)
	if meta.role in ["seed_prefix","seed"]:
		if meta.seed_id=="ot-approx:s03c_04b.sob:51536":
			if _04b_tail_owner.get("schema")!="ot-04b-tail-live-owner/1" or _04b_tail_owner.get("scene")!="s03c_04b.sob" or _04b_tail_owner.get("epoch")!=_epoch or _04b_tail_owner.get("visit_id")!=_visit_id or _04b_tail_owner.get("service_final_wait_pc")!=51092:return false
		return _suffix_pending.is_empty() and _suffix_attested.is_empty()
	if meta.role=="seed_wait":
		return _suffix_pending==ctx
	return _suffix_attested==ctx


func _suffix_complete(action:Dictionary,receipt:Dictionary)->void:
	var meta:Variant=action.get("source_suffix_scope")
	if not _valid_suffix_meta(meta,action):
		_clear_suffix()
		return
	var ctx:=_suffix_context(meta)
	var good:bool=receipt.get("status")=="ot_stage_approx_complete" and receipt.get("program_id")==action.get("id")
	if meta.role=="seed_prefix" and good and _suffix_pending.is_empty() and _suffix_attested.is_empty():
		pass
	elif meta.role=="seed" and good and receipt.get("suffix_seed_started")==meta.seed_wait_id:
		_suffix_pending=ctx
		if meta.seed_id=="ot-approx:s03c_04b.sob:51536":_04b_tail_owner={}
	elif meta.role=="seed_wait" and good and _suffix_pending==ctx and receipt.get("suffix_seed_settled")==meta.seed_id:
		_suffix_pending={}
		_suffix_attested=ctx
	elif meta.role=="member" and _suffix_attested==ctx and (good or (receipt.get("status")=="ot_stage_approx_guard_skipped" and receipt.get("program_id")==action.get("id") and action.get("approx_guard_skip")==true)):
		pass
	else:
		_clear_suffix()


func _source_ui_entry_ready(step:Dictionary)->bool:
	if not UIEntry.action_matches(step,str(_reference.get("scene",""))) or not _normal_source_origin_known or _replay_active() or _state.get("ot",{}).get("flags",{}).get("892")!=0:return false
	var m:Dictionary=step.source_ui_entry
	return _source_ui_entry.get("source")=="OT" and _source_ui_entry.get("scene")==_reference.get("scene") and _source_ui_entry.get("epoch")==_epoch and _source_ui_entry.get("visit_id")==_visit_id and _source_ui_entry.get("entry_step")==m.entry_step and _source_ui_entry.get("first_line")==m.first_line

func otr_chapter_tail_handoff() -> Dictionary:
	return _otr_chapter_donor.handoff(_reference,_epoch,_visit_id) if _ready else {}


func _otr_visual_visit() -> Dictionary:
	return _otr_span_visit if not _otr_span_visit.is_empty() else _otr_restored_visual_visit


func _otr_audio_ready(step:Dictionary)->bool:
	if _product!="main"or _reference.get("source")!="OTR"or step.get("command")!="otr.source_audio"or _otr_span_visit.get("epoch")!=_epoch or _otr_span_visit.get("visit_id")!=_visit_id or _otr_span_visit.get("scene")!=_reference.get("scene"):return false
	var r:Dictionary=_state.get("otr",{});var a:Dictionary=r.get("r_01d",{});var owner:Variant=r.get("owner");var q:Dictionary=step.get("otr_audio_scope",{})
	if not owner is String or owner.is_empty()or a.get("epoch")!=_epoch or a.get("accepted")!=true or a.get("r_owner")!=owner or _otr_span_visit.get("source_owner")!=owner or not q.get("chain")is Array:return false
	if _source_dialogue_previous!={"source":"OTR","scene":_reference.scene,"step":q.get("previous_line"),"epoch":_epoch,"visit_id":_visit_id}:return false
	for id:String in q.chain:
		if _otr_audio_completed.get(id)!=_visit_id:return false
	return true


func _otr_span_source_visit() -> Dictionary:
	if not _otr_span_visit.is_empty():
		return _otr_span_visit
	if _replay_active():
		return {}
	return _otr_visual_live.restored_stage_span_scope(_reference.merged({"epoch":_epoch,"visit_id":_visit_id},true), _otr_restored_visual_visit)


func _otr_span_ready(step: Dictionary) -> bool:
	if (_product!="main" or _reference.get("source")!="OTR"
		or not str(step.get("id","")).begins_with("otr-span:"+str(_reference.get("scene",""))+":")
		or step.get("command")!="otr.stage_span"):
		return false
	var source_visit := _otr_span_source_visit()
	if source_visit.get("epoch")!=_epoch or source_visit.get("visit_id")!=_visit_id or source_visit.get("scene")!=_reference.get("scene"):
		return false
	var route: Dictionary = _state.get("otr",{})
	var accepted: Dictionary = route.get("r_01d",{})
	var owner: Variant = route.get("owner")
	if (not owner is String or owner.is_empty() or accepted.get("epoch")!=_epoch or accepted.get("accepted")!=true
		or accepted.get("r_owner")!=owner or source_visit.get("source_owner")!=owner):
		return false
	var predecessor: Variant = step.get("args",{}).get("source_predecessor")
	return predecessor is String and _source_dialogue_previous=={
		"source":"OTR","scene":_reference.scene,"step":predecessor,"epoch":_epoch,"visit_id":_visit_id}


# A source Gallery selection grants a visual visit only for the active
# child. Never install its scope on the session, the profile or a bookmark.
func _ot_recall_visit(step: Dictionary) -> Dictionary:
	if _age_enabled or _product != "main" or not _replay_active() or _reference.get("source") != "OT" \
			or step.get("id") != _reference.get("step") or _normal_source_origin_known:
		return {}
	var row: Dictionary = _ot_host.gallery_replay_row(_state, _epoch, _visit_id)
	if row.is_empty() or row.scene != _reference.scene or step.id in row.normal_only_old_owner_ids:
		return {}
	var scope := {"scene": row.scene, "epoch": _epoch, "visit_id": _visit_id,
		"G892": _state.ot.flags["892"], "selection": row.H699_action,
		"source_sha256": row.child_source_sha256, "scene_sha256": row.scene_sha256}
	if row.entry.mode == "source_replay_prefix_candidate":
		var operation := "%s/%s/replay-prefix/%s" % [_epoch, _visit_id, row.scene]
		if _replay_prefix_done.get("operation_id") != operation or _replay_prefix_done.get("scene") != row.scene \
				or _replay_prefix_done.get("epoch") != _epoch or _replay_prefix_done.get("visit_id") != _visit_id:
			return {}
		scope["prefix"] = operation
	if step.get("command") == "stage.background" and step.get("priority") == "production_fallback":
		return scope
	var shared_body: bool = scope.has("prefix") and step.get("command") == "ot.stage_approx"
	var split_shot: bool = row.scene in ["s01_14k.sob", "s03_15g.sob"] and step.get("command") in ["ot.stage_cg_shot", "ot.stage_cg_wait"]
	if not (shared_body or split_shot) or step.get(SessionCues.VERIFIED_CUE) != true:
		return {}
	var site: Dictionary = step.get("origin", {}).get("site", {})
	if site.get("coordinate") != "SOB_CODE" or site.get("offset", -1) < row.entry.entry_pc or site.offset >= row.return.gate_pc:
		return {}
	return scope


func _approx_step_ready(step: Dictionary) -> bool:
	if _approx_visit.get("epoch") != _epoch or _approx_visit.get("visit_id") != _visit_id or _approx_visit.get("scene") != _reference.get("scene") or _reference.get("source") != "OT":
		return false
	if step.has("source_ui_entry") and not _source_ui_entry_ready(step):
		return false
	if step.has("source_suffix_scope") and not _suffix_ready(step) and not _age_visual_pair(step):
		return false
	if step.has("source_scope_required_flags"):
		var req:Variant=step.source_scope_required_flags
		if not req is Dictionary or req.size()!=1 or req.get("892")!=0:
			return false
		if _replay_active():
			if _ot_recall_visit(step).is_empty():
				return false
		elif not _normal_source_origin_known or _approx_visit.get("normal_G892_zero")!=true or not _state.get("ot",{}).get("flags",{}).get("892") is int or _state.ot.flags["892"]!=0:
			return false
	var predecessor: Variant = step.get("approx_source_predecessor", null)
	if predecessor is String:
		if predecessor.is_empty():
			if not _cg_source_predecessor.is_empty(): return false
		elif _cg_source_predecessor.get("step") != predecessor or _cg_source_predecessor.get("scene") != _reference.get("scene") or _cg_source_predecessor.get("source") != "OT" or _cg_source_predecessor.get("epoch") != _epoch or _cg_source_predecessor.get("visit_id") != _visit_id:
			if not _age_visual_continuation(step):
				return false
	else:
		return false
	var chain: Variant = step.get("approx_chain")
	if not chain is Array: return false
	for id: Variant in chain:
		if not id is String or not id.begins_with("ot-approx:" + str(_reference.get("scene")) + ":") or _approx_completed.get(id) != _visit_id:
			return false
	return true


func _ot_normal_opening_uses_original_stage(step: Dictionary) -> bool:
	if (not _ready or _product != "main" or not _normal_source_origin_known or _replay_active()
			or _reference.get("source") != "OT" or _reference.get("scene") != _chapter01_script.SCENE
			or step.get("id") != OT_FIRST_BG_FALLBACK or step.get("priority") != "production_fallback"
			or step.get("command") != "stage.background" or step.get("origin", {}).get("site") != "bg[0]"):
		return false
	var flags: Dictionary = _state.get("ot", {}).get("flags", {})
	for flag: String in ["864", "892", "905"]:
		if not flags.get(flag) is int or flags[flag] != 0:
			return false
	# The original 504 branch leaves the already black canvas alone. Its
	# next load is EF05A, followed by the compiled source visual operations.
	var prepare := _store.step_at(_scene, "ot:s01_01a.sob:628")
	var site: Dictionary = prepare.get("origin", {}).get("site", {})
	var transition := _store.step_at(_scene, "chapter01.visual:s01_01a.sob:724")
	return (prepare.get("command") == "background.prepare" and site.get("coordinate") == "SOB_CODE"
		and site.get("offset") == 628 and prepare.get("media", {}).get("asset_key") == "OT:PIC.LPK/ef05a.elg"
		and transition.get("command") == "ot.chapter01_visual")


func _execute_step(step: Dictionary) -> void:
	if _otv_candidate_live() and _reference.get("scene")=="M09_02" and step.get("resolver")=="otv.misaki_empty_stack_end":
		var loc:Dictionary=_reference.duplicate(true);loc["epoch"]=_epoch;loc["visit_id"]=_visit_id
		var tail:Dictionary=_otv_candidate_view.finish(loc,"")
		if tail.is_empty() or int(tail.source_read_bank_index)!=444 or int(tail.source_terminal_site)!=8244:
			_block("OTV final source scene receipts incomplete");return
		_record_otv_read(444)
	if step.get("omit_legacy_if_otv_bgm")==true or step.get("omit_legacy_if_otv_se")==true or step.get("omit_legacy_if_otv_stage_pilot")==true:
		if _otv_candidate_live():
			_step_forward();return
	if step.get("verified_otv_bgm_cue")==true or step.get("verified_otv_se_cue")==true or step.get("verified_otv_stage_pilot")==true:
		if not _otv_candidate_live():
			_block("OTV preview source admission absent");return
	var ota_route13_cursor := OTARoute13Choice.execute_cursor(_reference, step)
	if not ota_route13_cursor.is_empty():
		_set_ota_cursor(ota_route13_cursor["site"], ota_route13_cursor["record_sha256"])
	elif OTACompiled.owns(_reference):
		var ota_cursor: Dictionary = _ota_menu_script.cursor(_reference, step)
		if ota_cursor.is_empty():
			ota_cursor = _ota_service_script.cursor(_reference, step)
		if ota_cursor.is_empty():
			ota_cursor = _ota_notice_script.cursor(_reference, step)
		if ota_cursor.is_empty():
			ota_cursor = _ota_gallery_script.cursor(_reference, step)
		if ota_cursor.is_empty() and OTACompiled.admits(_reference, step):
			ota_cursor = _ota_shared_voice_script.cursor(_reference, step)
		if ota_cursor.is_empty():
			ota_cursor = _ota_control_ops_script.cursor(_reference, step)
		if not ota_cursor.is_empty():
			_set_ota_cursor(ota_cursor.site, ota_cursor.record_sha256)
	if _ot_normal_opening_uses_original_stage(step):
		_step_forward()
		return
	if _legacy_ot_view and _chapter01.active and _reference.get("source") == "OT" and step.get("priority") == "production_fallback":
		if _reference.get("scene") == "s00_00.sob" and step.get("id") == OT_PROLOGUE_BGM_FALLBACK \
				and step.get("command") == "audio.bgm_play" and step.get("origin", {}).get("site") == "bgm[0]":
			_step_forward()
			return
		if _reference.get("scene") == OT_SECOND_SCENE and step.get("id") == OT_SECOND_BG_FALLBACK \
				and step.get("command") == "stage.background" and step.get("origin", {}).get("site") == "bg[0]":
			_step_forward()
			return
		if _reference.get("scene") == OT_SECOND_SCENE and step.get("id") == OT_SECOND_ENTRY_FALLBACK \
				and step.get("command") == "stage.background" and step.get("origin", {}).get("site") == "stage[0]":
			_begin_ot_second_entry()
			return
	if step.get("kind")=="line":_cg_source_entry={}
	if step.get("kind")=="line" and step.get("command")=="ot.source_dialogue":
		_offer_omitted_source_line(step);return
	if step.get("kind")=="line":
		_source_dialogue_bridge={}
		_reference_audio_entry={}
		_source_ui_entry={}
	# Exact original reconciliation service already consumed these two source
	# audio callers in this same visit. Never suppress a generic/other route.
	var source_04b:Dictionary=_state.get("ot",{}).get("source_04b_reconciled",{})
	if source_04b.get("epoch")==_epoch and source_04b.get("visit_id")==_visit_id and source_04b.get("scene")=="s03c_04b.sob" and _reference.get("source")=="OT" and _reference.get("scene")=="s03c_04b.sob" and source_04b.get("source_pcs")==[50932,50980]:
		var reconcile_site:Variant=step.get("origin",{}).get("site",{})
		if reconcile_site is Dictionary and reconcile_site.get("coordinate")=="SOB_CODE" and ((step.get("id")=="native-audio-50932" and step.get("command")=="audio.ot_source_bgm" and int(reconcile_site.get("offset",-1))==50932) or (step.get("id")=="ot.se:s03c_04b.sob:50980" and step.get("command")=="audio.ot_source_se" and int(reconcile_site.get("offset",-1))==50980)):
			_step_forward();return
		if step.get("id")=="line-code-51132-index-0":
			_state.ot.erase("source_04b_reconciled")
	if _replay_active():
		var row:Dictionary=_ot_host.gallery_replay_row(_state,_epoch,_visit_id)
		if row.is_empty():_block("回想来源或原父帧无法核对");return
		if row.entry.mode=="source_replay_prefix_candidate" and (_replay_prefix_done.get("epoch")!=_epoch or _replay_prefix_done.get("visit_id")!=_visit_id or _replay_prefix_done.get("scene")!=row.scene):_block("回想前段尚未完成");return
		var site:Variant=step.get("origin",{}).get("site",{})
		if (step.get("kind")=="action" and site is Dictionary and site.get("coordinate")=="SOB_CODE" and (int(site.get("offset",-1))<int(row.entry.entry_pc) or int(site.get("offset",-1))>=int(row.return.gate_pc))) or step.get("id") in row.normal_only_old_owner_ids:
			_step_forward();return
		if step.get("id")==row.return.terminal_step:
			var plan:Dictionary=_ot_host.begin_gallery_replay_return(_control_reference(),step,_state,_epoch,_visit_id,_replay_completed_line)
			_apply_plan(plan,step,"step",_ot_host)
			return

	if step.get("command")==LightingWriteCaps.COMMAND:
		var write_ref:Dictionary=_reference.duplicate(true)
		write_ref["epoch"]=_epoch
		write_ref["visit_id"]=_visit_id
		var claim:Dictionary=_lighting_writes.resolve(write_ref,step)
		if not claim.ok:
			_block("OT source lighting write capability invalid: "+str(claim.get("reason","")))
			return
		if not _lighting_state_known or not _lighting_writes.source_path_ready(claim.pin,write_ref,_lighting_visit,_cg_source_predecessor):
			# Missing actual source path taints the lighting state; never guess a value.
			_lighting_state_known=false
			_lighting_visit={}
			_step_forward()
			return
		var result:Dictionary=_lighting_writes.apply_write(write_ref,step,_state,_lighting_visit,_cg_source_predecessor)
		if not result.ok:
			_block("OT source lighting state invalid: "+str(result.get("reason","")))
			return
		_state=result.state
		_step_forward()
		return
	if step.has(SessionCues.REF_AUDIO_SKIP) and not (_replay_active() and _reference.get("scene")=="s01_02f2.sob" and step.get("id")=="g08:ot_s01_02f2:stage[0]" and step[SessionCues.REF_AUDIO_SKIP].get("replay_prefix_pc")!=1108) and _reference_audio_ready(str(step[SessionCues.REF_AUDIO_SKIP].get("previous_line","")),step[SessionCues.REF_AUDIO_SKIP]):
		_step_forward()
		return
	if step.get("approx_reference_audio")==true and not _reference_audio_ready(str(step.get("approx_source_predecessor","")),step.get("reference_audio_preflight",{})):
		if step.get("reference_original_fallback") is Dictionary:
			_offer_action(step.reference_original_fallback,step,"step",null,{})
		else:
			_step_forward()
		return
	if step.get(SessionCues.VERIFIED_CUE) == true and step.get("command") in ["ot.stage_cg_shot", "ot.stage_cg_wait", CGWriteCaps.COMMAND]:
		if _stage_span_visit.get("epoch") != _epoch or _stage_span_visit.get("visit_id") != _visit_id or _stage_span_visit.get("scene") != _reference.get("scene"):
			_step_forward()
			return
		if step.get("command") == "ot.stage_cg_wait" and (_cg_span_pending.get("span_id") != step.get("args", {}).get("span_id") or _cg_span_receipt.get("after_value") != 1):
			if not _cg_span_pending.is_empty():
				_block("CG 区间待呈现任务缺少原位写入回执")
				return
			_step_forward()
			return
		if step.get("command") == CGWriteCaps.COMMAND:
			var write_ref:Dictionary=_reference.duplicate(true)
			write_ref["epoch"]=_epoch
			write_ref["visit_id"]=_visit_id
			var pinned: Dictionary = _cg_writes.resolve(write_ref,step,_state)
			if not pinned.ok:
				_block("CG 原位状态写入参数无效")
				return
			var cg_bridge:Dictionary=_cg_source_bridge_receipt(pinned.pin)
			if pinned.pin.get("mode","ordered_triple") in ["source_only","source_entry","source_tail"] and not _cg_writes.source_path_ready(pinned.pin,write_ref,_cg_source_predecessor,cg_bridge,_cg_source_entry):
				_step_forward()
				return
			if not _cg_span_pending.is_empty() and (_cg_span_pending.get("write_id") != step.id or _cg_span_pending.get("flag") != pinned.flag or _cg_span_pending.get("before_value") != pinned.before):
				_block("CG 区间原位写入前态不匹配")
				return
			_sync_profile()
			var result: Dictionary = _cg_writes.apply_write(write_ref,step,_state,_profile,_ot_host,_cg_source_predecessor,cg_bridge,_cg_source_entry)
			if not result.ok:
				_block("CG 原旗写入证据无效：" + str(result.get("reason","")))
				return
			_state = result.state
			if _replay_active():
				_state["profile"]=_profile.duplicate(true)
			else:
				# A restored story may still carry zero even though the persistent
				# profile already owns this picture. Keep the write receipt separate.
				var first_ot_write:bool = _profile.get("ot_flags",{}).get(str(int(result.flag)),0)==0
				_profile = result.profile
				if result.get("changed",false):
					persistent_gallery_changed.emit(int(result.flag))
					if first_ot_write: first_ot_gallery_write.emit(int(result.flag))
			if not _cg_span_pending.is_empty():
				if _cg_span_pending.get("write_id") != step.id or _cg_span_pending.get("flag") != result.flag:
					_block("CG 区间原位写入不匹配")
					return
				_cg_span_receipt = _cg_span_pending.duplicate(true)
				_cg_span_receipt["after_value"] = 1
			_step_forward()
			return
	if step.get("command")=="otr.source_state_write" and step.get(SessionCues.VERIFIED_CUE)==true:
		if _product!="main"or _replay_active():_step_forward();return
		var ref:=_reference.duplicate(true);ref["epoch"]=_epoch;ref["visit_id"]=_visit_id
		var actual := _otr_span_visit
		var visual := _otr_visual_visit()
		var same_20a: bool = step.id=="otr-state-write:s03c_20a.tob:12143" and ref.get("source")=="OTR" and ref.get("scene")=="s03c_20a.tob"
		var state_barrier: bool = same_20a and _otr_visual_live.before_20a_G196(ref,visual)
		if state_barrier:
			actual=visual
		var chapter_donor: Dictionary = _otr_chapter_donor.write_scope(ref,step)
		if not chapter_donor.is_empty():
			actual=chapter_donor
		var r:Dictionary=_otr_state_writes.apply(ref,step,_state,actual,_source_dialogue_previous)
		if r.ok:
			if not _otr_source_write_seen(r.receipt):
				_state = r.state
				_otr_state_write_receipts.append(r.receipt)
			if state_barrier:
				_otr_visual_live.note_20a_G196(ref,visual,r.receipt)
			if not chapter_donor.is_empty():
				_otr_chapter_donor.note_write(ref,step,r.receipt)
		_step_forward();return
	if step.get("command") == "ot.stage_approx" and step.get(SessionCues.VERIFIED_CUE) == true:
		if step.get("whole_upgrade_source")==true and (not _whole_upgrade_live or not _cues.plan_for_marker(_whole_upgrade_visit).valid_marker(_whole_upgrade_visit,_reference,_epoch,_visit_id)):
			_step_forward()
			return
		# An independently pinned new reset can retire an earlier completed
		# source gap, but never consume an unresolved earlier seed/wait.
		var sm:Variant=step.get("source_suffix_scope")
		if sm is Dictionary and (sm.get("role")=="seed" or (sm.get("role")=="seed_prefix" and step.get("approx_chain",[]).is_empty())) and _valid_suffix_meta(sm,step) and _suffix_pending.is_empty() and not _suffix_attested.is_empty() and _suffix_attested!=_suffix_context(sm):
			_suffix_attested={}
		if not _approx_step_ready(step):
			if step.has("source_suffix_scope"):_clear_suffix()
			_step_forward()
			return
		if _offer_14a_parent(step) or _offer_native_ot_eyecatch(step):
			return
	if step.get("command")=="otr.source_audio" and step.get(SessionCues.VERIFIED_CUE)==true and not _otr_audio_ready(step):
		_step_forward();return
	if step.get("command")=="otr.stage_span" and step.get(SessionCues.VERIFIED_CUE)==true and not _otr_span_ready(step):
		_step_forward()
		return
	if step.get("command") == "ot.stage_span" and step.get(SessionCues.VERIFIED_CUE) == true:
		if _stage_span_visit.get("epoch") != _epoch or _stage_span_visit.get("visit_id") != _visit_id or _stage_span_visit.get("scene") != _reference.get("scene"):
			_step_forward()
			return
	if step.has(SessionCues.SPAN_SKIP):
		var span_id: String = step[SessionCues.SPAN_SKIP]
		if (_approx_completed.get(span_id) == _visit_id if span_id.begins_with("ot-approx:") else _stage_span_completed.get(span_id) == _visit_id):
			_step_forward()
			return
	if step.get(SessionCues.CONDITIONAL_SKIP) == true and _stage_mode_active():
		_step_forward()
		return
	if step.get(SessionCues.OPTIONAL_STAGE) == true:
		if step.get("command") == "ot.stage_entry":
			# Missing context is an old save or unsupported entry; keep legacy route.
			if _stage_entry_context.is_empty():
				_step_forward()
				return
		elif not _stage_mode_active():
			_step_forward()
			return
	if step.get(SessionCues.LEGACY_SKIP) == true or (_legacy_ot_view and ot_line_sound.suppress_legacy(_reference, step)):
		_step_forward()
		return
	if step.get(SessionCues.VERIFIED_CUE) == true and step.get("command") != "ot.stage_approx" and not _source_cue_enabled(step):
		if _event.is_empty():
			_step_forward()
		return
	if step.get(SessionCues.VERIFIED_CUE) == true and _legacy_ot_view and _independent_se_script.is_start(_reference, step):
		if _ot_effects_setting == 0:
			_step_forward()
			return
		step = _independent_se_script.assign_original_slot(step)
	var ota_action := _cues.ota.owns(_reference) and String(step.get("id", "")).begins_with("ota:")
	if ota_action:
		var source_site: Dictionary = step["origin"]["site"]
		_set_ota_cursor(int(source_site.offset), source_site.record_sha256)
		if step.get("command") == "audio.ota_chapter":
			step = step.duplicate(true)
			step["args"]["se_enabled"] = _ot_effects_setting != 0
			step["args"]["voice_enabled"] = _ota_voice_enabled
		elif (source_site.offset == 1147 and _reference["scene"] == "11_1b") \
				or (source_site.offset == 465 and _reference["scene"] == "11_2a") \
				or (source_site.offset == 999 and _reference["scene"] == "13_1b"):
			step = step.duplicate(true)
			step["args"]["confirm_modifier_ctrl"] = _ota_confirm_modifier_ctrl
	elif step.has("ota_original_exit"):
		var source_exit: Dictionary = step["ota_original_exit"]
		_set_ota_cursor(int(source_exit.offset), source_exit.record_sha256)
	if step.get("command") == "ota.chapter_body_format":
		if not OTACompiled.admits(_reference, step) or not step.get("args", {}).get("body_format") is Dictionary:
			_block("后日谈正文未绑定原字号位置。")
			return
		ota_source_committed.emit(_native_cursor.duplicate(true), {"phase": "text_format"})
		_step_forward()
		return
	if _reference.get("source") == "OTA" and _ota_targeted_page_script.recognizes(_reference, step):
		var ota_local: Dictionary = _state.get("side", {}).get("OTA", {})
		if not _ota_targeted_page_script.matches(_store, _scene, _reference, step, ota_local, _epoch, _visit_id):
			_block("后日谈原正文入口的印字、标记或等待不符。")
			return
		_step_forward()
		return
	if _ota_eye_configured and OTACompiled.owns(_reference) and _ota_eye_script.recognizes(_reference, step):
		var plan: Dictionary = _ota_eye.make_plan(_store, _reference, step, _epoch, _visit_id, _ota_confirm_modifier_ctrl)
		if plan.get("kind") != "action":
			_block(plan.get("reason", "后日谈眼幕原调用未绑定。"))
			return
		_offer_action(plan.action, step, "ota_eyecatch", null, plan)
		return
	if OTACompiled.owns(_reference) and step.get("command") == "ota.original_pending" \
			and not _ota_service_script.recognizes(_reference, step) \
			and not _ota_notice_script.recognizes(_reference, step) \
			and (not OTACompiled.admits(_reference, step) or _ota_shared_voice_script.cursor(_reference, step).is_empty()):
		var site: Dictionary = step.get("origin", {}).get("site", {})
		_block("OTA %s@%s 的原操作码 %s 尚未验证接入。" % [_reference.scene, site.get("offset"), site.get("opcode")])
		return
	# Only the source-authenticated G864 clear cue may alter this local state.
	# The overlay pins the original scene hash and SOB_CODE site.
	if step.get(SessionCues.VERIFIED_CUE) == true and step.get("command") == "ot.g864_clear":
		var args: Dictionary = step.get("args", {})
		var site: Dictionary = step.get("origin", {}).get("site", {})
		var flags: Dictionary = _state.get("ot", {}).get("flags", {})
		if _reference.get("source") != "OT" or args.get("flag") != 864 or args.get("value") != 0 or site.get("coordinate") != "SOB_CODE" or not flags.get("864") is int:
			_block("G864 原位清除证据无效：" + step["id"])
			return
		flags["864"] = 0
		_step_forward()
		return
	if step["kind"] in ["action", "parallel", "jump"]:
		var host_override := _host_plan("resolve", step)
		if not host_override.is_empty():
			_apply_plan(host_override["plan"], step, "step", host_override["owner"])
			if ota_action and host_override["plan"].get("kind") == "continue":
				var site: Dictionary = step["origin"]["site"]
				ota_source_committed.emit({"source": "OTA", "scene": _scene.get("scene"), "coordinate": "TOB_FILE",
					"site": int(site.offset), "record_sha256": site.record_sha256}, {"phase": "state_write"})
			return
	match step["kind"]:
		"line":
			var line := _store.read_line(_scene, step)
			if line.is_empty():
				_block(_store.last_error)
				return
			_apply_voice_gate(step, line)
			var font_pin: Dictionary = _otr_visual_live.font_20a_at(_reference,_otr_visual_visit())
			if not font_pin.is_empty():line["otr_20a_source_font"]=font_pin
			if uses_legacy_ot_view():
				ot_line_sound.prepare_line(_state, _reference, step, line)
			if step.has("ota_page"):
				_attach_ota_page(step["ota_page"], line)
			if _np_r10:
				line["np_prior_read"] = _profile.get("np_r10_page_read", {}).get(_reference["step"]) == true
			_event = _event_for("line", line)
			_resume = {"step": step.duplicate(true), "origin": "step", "owner": ""}
		"action", "parallel":
			_offer_action(step, step, "step", null, {})
		"jump":
			_commit_original_14a_read(step)
			var target := _store.next_reference(_scene, _reference["step"])
			var read_flag := _ot_completion_flag(step, target, {})
			if _seek(target, {}, "", true, true, {"step":step.id,"kind":"jump","edge_id":""}):
				_commit_ot_completion(read_flag)
		"choice":
			_offer_choice(step.get("options", []), step, "step", null)
			if _event.get("kind") == "choice" and not _translate_choice():
				_block("选单无法核对。" + Manuscript.last_error)
		"branch", "dispatch", "return":
			var request := _store.control_request(_scene, step["id"])
			if request.is_empty():
				_block(_store.last_error)
				return
			var selected := _host_plan("resolve", request)
			if selected.is_empty():
				_block("原位控制尚无可消费回执：%s" % request.get("resolver", request["kind"]))
				return
			_apply_plan(selected["plan"], request, "step", selected["owner"])
		"call":
			_enter_call(step)
		"end":
			_event = _event_for("end", step)
		"blocked":
			_block(String(step.get("reason", "执行稿在此缺少可核对后继。")))


func _attach_ota_page(page: Dictionary, line: Dictionary) -> void:
	_set_ota_cursor(page.wait_pc, page.wait_sha256)
	var read_slots: Dictionary = _state.get("profile", {}).get("side_ota_read_slots", {})
	var index: int = page.message
	var table := String(read_slots.get(_reference["scene"], ""))
	var nibble := index >> 2
	var bits := "0123456789abcdef".find(table.substr(nibble, 1)) if nibble < table.length() else 0
	line["ota_source_line"] = page.merged({"was_read": bits >= 0 and (bits & (1 << (index & 3))) != 0})


# Compilation may remove a legacy scene's entry step. Interpret only an
# empty, pending original entry through the exact alias carried by that scene.
func _ota_old_entry_alias(bookmark: Dictionary, cursor: Dictionary, doc: Dictionary) -> String:
	if cursor.get("source") != "OTA" or not OTACompiled.owns(cursor) \
			or not doc.has("ota_compiled_r01") or doc.get("scene") != cursor.get("scene") \
			or bookmark.get("entry_pending") != true or not bookmark["event"].is_empty() \
			or not bookmark["resume"].is_empty():
		return ""
	var side: Variant = bookmark["state"].get("side")
	var local: Variant = side.get("OTA") if side is Dictionary else null
	if not local is Dictionary or local.get("epoch") != bookmark["epoch"] \
			or local.get("mode") != "ordinary" or local.has("gallery_frame"):
		return ""
	var legacy: String = doc.get("ota_legacy_entry", "")
	var entry: String = doc.get("entry", "")
	if not legacy.begins_with("g08:") or entry.is_empty() or cursor.get("step") != legacy \
			or doc.get("cue_leading", {}).get(legacy) != entry:
		return ""
	if not bookmark.native_cursor.is_empty() and not _ota_old_native_entry(bookmark, cursor, doc, local):
		return ""
	return entry


const OTA_LEGACY_NATIVE_HEADS := {
	"11_2a": {"site": 420, "root": "11_1a", "previous_scene": "11_1b",
		"old_sha": "83e16808c3026ed8fc0bf9d0c57d1efba9631cc60ccab607ecae57abd5cfd373",
		"compiled_sha": "0c905d7a6f2c6fcce9c98102da7a7892637313f56cc89c02a955e4c957c45ffa",
		"tob_sha": OTAProgram.CONTINUOUS_TOB_SHA,
		"record_sha": "aa3f3184629b81e985b7f1ba0c3bb507a9b24145d045de9f45694cf303af47a5"},
	"50_1": {"site": 464, "root": "50_1", "previous_scene": "",
		"old_sha": "a70a83cb208c353b5bbb38d3b1b79099faab18446d2f14bd8122a5e40b543958",
		"compiled_sha": "e94ee5478f306b5a2a3a4e3094be7b167aacef85682d9ca257f09e2c42621001",
		"tob_sha": "fbe323efd6c0a65e0d670bbf06212823beec96c750979a81a821c0b06a8ee62a",
		"record_sha": "6efe0fc0fc5ff0e497bc55ff306040a1ae35cdb77bc14cec974b0e468102a70e"},
}


func _ota_old_native_entry(bookmark: Dictionary, cursor: Dictionary, doc: Dictionary, local: Dictionary) -> bool:
	# The legacy ordinary visit kept the source head cursor but had no cue revision or in-flight work.
	var scene: String = cursor.scene
	var pin: Dictionary = OTA_LEGACY_NATIVE_HEADS.get(scene, {})
	if pin.is_empty() or not cursor.get("step") is String or cursor.size() != 3 \
			or cursor.step != "g08:ota_%s:bg[0]" % scene \
			or bookmark.get("product_id") != "after-story" or bookmark.has("cue_revision") \
			or bookmark.get("scene_tree") != OTAProgram.SCENE_TREE or not bookmark.stack.is_empty() \
			or local.get("root") != pin.root or local.get("source_scene", "") != pin.previous_scene or local.get("subcalls") != []:
		return false
	for key: String in ["pending_service", "service", _ota_shared_voice_script.PENDING]:
		var pending: Variant = local.get(key, {})
		if not pending is Dictionary or not pending.is_empty():
			return false
	var native: Dictionary = bookmark.native_cursor
	if not native.get("site") is int or native != {"source": "OTA", "scene": scene, "coordinate": "TOB_FILE", "site": pin.site}:
		return false
	if _store._legacy_entries.get(scene, {}).get("sha256") != pin.old_sha \
			or doc.get("ota_compiled_r01") != pin.compiled_sha or doc.get("entry") != "ota:%s:%d" % [scene, pin.site]:
		return false
	var head := _store.step_at(doc, doc.entry)
	var origin: Dictionary = head.get("origin", {})
	var site: Variant = origin.get("site")
	# JSON stores the compiled offset and opcode as floats. Compare their exact numeric values.
	return head.get("command") == "ota.chapter_state" and origin.get("system") == "OTA" \
		and origin.get("source_sha256") == pin.tob_sha \
		and site is Dictionary and site.size() == 4 and site.get("coordinate") == "TOB_FILE" \
		and site.get("offset") == pin.site and site.get("opcode") == 18 and site.get("record_sha256") == pin.record_sha


func _valid_ota_line(bookmark: Dictionary, page: Dictionary) -> bool:
	var side: Variant = bookmark.state.get("side")
	var local: Variant = side.get("OTA") if side is Dictionary else null
	if bookmark.product_id != "after-story" or not local is Dictionary \
			or not is_same(local.get("epoch"), bookmark.epoch) or not local.get("flags") is Dictionary:
		return false
	var native: Dictionary = bookmark.native_cursor
	var expected := _ota_cursor(bookmark.reference.scene, page.wait_pc, page.wait_sha256)
	if bookmark.event.has("ota_source_line"):
		var saved: Variant = bookmark.event.ota_source_line
		if not saved is Dictionary:
			return false
		for key: String in page:
			if not Manuscript.same_source_value(saved.get(key), page[key]):
				return false
	elif native.is_empty():
		return true
	elif not native.has("record_sha256"):
		expected.erase("record_sha256")
	return Manuscript.same_source_value(native, expected)


func _restore_ota_position() -> void:
	if _event.get("kind") != "line":
		if _event.is_empty() and _reference.has("step"):
			_reference["step"] = _scene.get("cue_leading", {}).get(_reference["step"], _reference["step"])
		return
	var step := _store.step_at(_scene, _reference["step"])
	var page: Dictionary = step.get("ota_page", {})
	if page.is_empty():
		return
	var old_missing_flags: bool = not _event.has("ota_source_line")
	if old_missing_flags:
		var flags: Dictionary = _state.get("side", {}).get("OTA", {}).get("flags", {})
		# Offsets are local to one TOB. G207 is written in 11_1a and
		# inherited by 11_1b, which in turn writes G32.
		if _reference["scene"] == "11_1b" or (_reference["scene"] == "11_1a" and page.literal_pc > 1441):
			flags["207"] = 1
		if _reference["scene"] == "11_1b" and page.literal_pc > 32129:
			flags["32"] = 1
	_attach_ota_page(page, _event)
	_event["native_cursor"] = _native_cursor.duplicate(true)
	_resume["step"] = step.duplicate(true)


func _set_ota_cursor(site: int, raw_sha: String) -> void:
	_native_cursor = _ota_cursor(_reference["scene"], site, raw_sha)


func _ota_cursor(scene: String, site: int, raw_sha: String) -> Dictionary:
	return {"source": "OTA", "scene": scene, "coordinate": "TOB_FILE",
		"site": site, "record_sha256": raw_sha}



var _eye14a_entry: Dictionary = {}
var _eye14a_front_check: Callable


func set_ot_14a_front_check(check: Callable) -> void:
	_eye14a_front_check = check


func _offer_14a_parent(step: Dictionary) -> bool:
	if (_eye14a_entry.is_empty() or _eye14a_entry.get("epoch") != _epoch
			or _eye14a_entry.get("visit_id") != _visit_id or _reference.get("scene") != _eye14a_script.SCENE
			or not _eye14a_script.matches_anchor(step)):
		return false
	var flags: Dictionary = _state.get("ot", {}).get("flags", {})
	var phase: String = _eye14a_entry.phase
	if phase not in ["incoming", "card_pending"] or not _eye14a_script.known_flags(flags):
		return false
	if not _eye14a_front_check.is_valid() or not _eye14a_front_check.call(_eye14a_entry):
		_eye14a_entry = {}
		return false
	if phase == "incoming" and _eye14a_script.prepare(_eye14a_entry, flags, _chapter01.settings):
		var scskip: Dictionary = _eye14a_script.scskip_frame(_reference, _eye14a_entry)
		_stack.append(scskip)
		_offer_action(_eye14a_script.scskip_action(scskip), step, "ot_14a_scskip", null, {"operation_id":scskip.stack_frame_id})
		_event["step"] = _eye14a_script.SKIP_ID
		_event["reference"]["step"] = _eye14a_script.SKIP_ID
		return true
	# The original @648 clears G864 without synthesizing an initial fade.
	if flags["864"] != 0:
		flags["864"] = 0
	var modifier := KEY_SHIFT if int(_chapter01.settings.get("h9_4_0", 0)) == 0 else KEY_CTRL
	if flags["914"] != 0 or flags["915"] != 0 or Input.is_physical_key_pressed(modifier):
		_eye14a_entry["phase"] = "card_bypassed"
		return false
	var recipe: Dictionary = _eye14a_script.recipe_for(DataPaths.root())
	if recipe.is_empty():
		return false
	flags["912"] = int(recipe.original_parent.G912_photo.unsigned)
	flags["912:1"] = int(recipe.original_parent.G912_suffix.unsigned)
	_eye14a_entry["phase"] = "eye_dispatched"
	var child := {"epoch":_epoch,"visit_id":_visit_id,"caller":_reference.duplicate(true),
		"callee":{"source":"OT","scene":"eyecatch.sob"},"request_pc":932,"yield_pc":956,"resume_pc":960,
		"stack_frame_id":"%s/%s/OT:%s@932" % [_epoch,_visit_id,_eye14a_script.SCENE]}
	var action := {"id":_eye14a_script.EYE_ID,"command":_native_eye_script.COMMAND,"wait":"complete",
		"args":{"child":child,"source":"OT","scene":_eye14a_script.SCENE,"request_pc":932,"yield_pc":956,"resume_pc":960,
			"exact_previous_visit":_eye14a_entry.previous_visit_id},
		"origin":{"system":"original_source","source_sha256":_eye14a_script.ORIGINAL_SHA,
			"site":{"coordinate":"SOB_CODE","offset":932}}}
	_stack.append(child)
	_offer_action(action, step, "ot_native_eyecatch", null, {"operation_id":child.stack_frame_id})
	_event["step"] = _eye14a_script.EYE_ID
	_event["reference"]["step"] = _eye14a_script.EYE_ID
	return true



func _ot_completion_flag(step: Dictionary, target: Dictionary, edge: Dictionary) -> int:
	if (_product != "main" or _age_enabled or not _normal_source_origin_known or _legacy_ot_view
			or _replay_active() or not _native_cursor.is_empty() or _reference.get("source") != "OT"):
		return 0
	return _ot_recall_read.flag_for_exit(_reference, step, target, edge, _source_dialogue_previous,
		_epoch, _visit_id, _state.get("ot", {}), _store._scene_files.get("OT", {}))


func _commit_ot_completion(flag: int) -> void:
	if flag == 0:
		return
	var key := str(flag)
	_state.ot.flags[key] = 1
	var bank: Dictionary = _profile.get_or_add("ot_flags", {})
	var changed: bool = bank.get(key, 0) != 1
	bank[key] = 1
	_state.profile.get_or_add("ot_flags", {})[key] = 1
	if changed:
		persistent_gallery_changed.emit(flag)


func _commit_original_14a_read(step: Dictionary) -> void:
	if (_product != "main" or not _normal_source_origin_known or _legacy_ot_view or _replay_active()
			or _reference.get("source") != "OT" or _reference.get("scene") != _eye14a_script.SCENE
			or step.get("id") != _eye14a_script.OUTGOING
			or _source_dialogue_previous != {"source":"OT","scene":_eye14a_script.SCENE,"step":"line-593","epoch":_epoch,"visit_id":_visit_id}
			or _tail_ledger.is_empty()):
		return
	var last: Dictionary = _tail_ledger.back()
	if (last.get("id") != "ot-approx:s04_14a.sob:26484" or last.get("pc") != 26484
			or last.get("callee") != 105064 or last.get("status") != "ot_stage_approx_complete"
			or last.get("flags", {}).get("905") != 0):
		return
	# The original @26552 records this scene after the final body and page retirement.
	_state.ot.flags["727"] = 1
	var profile: Dictionary = _state.get("profile", {})
	var seen: Dictionary = profile.get("ot_flags", {})
	seen["727"] = 1
	profile["ot_flags"] = seen
	_state["profile"] = profile
	_sync_profile()


func _complete_14a_scskip(action: Dictionary, receipt: Dictionary) -> Dictionary:
	var child: Dictionary = action.args.child
	if (_stack.is_empty() or _stack.back() != child or child.caller != _reference or child.epoch != _epoch
			or child.visit_id != _visit_id or child != _eye14a_script.scskip_frame(_reference, _eye14a_entry)):
		return _block("小鸠章卡前的 ScSkip 未从当前父帧返回。")
	var flags: Dictionary = _state["ot"]["flags"]
	var result: String = _eye14a_script.complete_prompt(_eye14a_entry, flags, receipt)
	if result == "unbound":
		return _block("小鸠章卡前的 ScSkip 缺少实际选择回执。")
	_stack.pop_back()
	_event = {}
	_resume = {}
	if result == "outer_parent_unbound":
		# The regular prompt does not own the special G910 outer return.
		_eye14a_entry = {}
	elif result == "skip":
		var target := _store.next_reference(_scene, _eye14a_script.OUTGOING)
		if target.get("source") != "OT" or target.get("scene") != _eye14a_script.NEXT:
			return _block("小鸠已读跳过缺少原 H1 后继。")
		flags["912"] = 0
		if not _seek(target, {}, "", true, true, {"step":_eye14a_script.OUTGOING,"kind":"jump","edge_id":""}):
			return current()
	return _pump()


var _native_eye_ready: Dictionary = {}
var _native_eye_g864_first: Dictionary = {}
var _native_eye_sites: Dictionary[String, PackedFloat64Array] = {}


func _note_native_ot_eyecatch_predecessor(action: Dictionary, receipt: Dictionary) -> void:
	if not _ready or _reference.get("source") != "OT" or receipt.get("program_id") != action.get("id"):
		return
	var skipped: bool = receipt.get("status") == "ot_stage_approx_guard_skipped"
	var site: Dictionary = action.get("origin", {}).get("site", {})
	var pc: Variant = site.get("offset")
	if site.get("coordinate") != "SOB_CODE" or not (pc is float or pc is int):
		return
	if not skipped and (receipt.get("status") != "ot_stage_approx_complete" or site.get("callee") != 105816):
		return
	# Only rule out unrelated offsets. Even after a hit, read and
	# authenticate the current recipe before accepting a predecessor.
	var scene: String = _reference.scene
	if _native_eye_sites.has(scene) and float(pc) not in _native_eye_sites[scene]:
		return
	var recipe: Dictionary = _native_eye_script.recipe_for(DataPaths.root(), scene)
	if recipe.is_empty():
		return
	if not _native_eye_sites.has(scene):
		var sites := PackedFloat64Array(_native_eye_script.retained_pair(recipe))
		sites.append(recipe.before_pc)
		_native_eye_sites[scene] = sites
	var current := {"epoch":_epoch,"visit_id":_visit_id,"scene":_reference.scene,"before":recipe.before}
	if skipped:
		var offset: int = _native_eye_script.retained_site(recipe, action)
		if offset < 0 or _state.ot.get("flags", {}).get("864") != 0:
			return
		var pair: Array = _native_eye_script.retained_pair(recipe)
		if offset == pair[0]:
			_native_eye_g864_first = current
		elif _native_eye_g864_first == current:
			_native_eye_g864_first = {}
			_native_eye_ready = current.merged({"retained_G864_zero":true})
		return
	if action.get("id") != recipe.before or pc != recipe.before_pc:
		return
	if not _native_eye_script.retained_pair(recipe).is_empty():
		_state.ot["flags"]["864"] = 0
	_native_eye_ready = current


func _offer_native_ot_eyecatch(next: Dictionary, inline := false) -> bool:
	if not _ready or _product != "main" or _legacy_ot_view or not _normal_source_origin_known or _replay_active():
		return false
	# A current predecessor is necessary for both dispatch paths. Reject
	# unrelated cues before opening the file, then verify the recipe as usual.
	if (_native_eye_ready.get("epoch") != _epoch or _native_eye_ready.get("visit_id") != _visit_id
			or _native_eye_ready.get("scene") != _reference.get("scene") or not _native_eye_ready.has("before")
			or (inline and _native_eye_ready.before != next.get("id"))
			or (not inline and not next.has("approx_chain"))):
		return false
	var old: Dictionary = _state.get("ot", {}).get("native_eyecatch_return", {})
	if old.get("epoch") == _epoch and old.get("visit_id") == _visit_id and old.get("scene") == _reference.scene:
		return false
	var recipe: Dictionary = (_native_eye_script.inline_parent_at(DataPaths.root(), _reference.get("scene"), next) if inline
		else _native_eye_script.parent_at(DataPaths.root(), _reference.get("scene"), next))
	if recipe.is_empty() or _approx_completed.get(recipe.before) != _visit_id:
		return false
	var current := {"epoch":_epoch,"visit_id":_visit_id,"scene":recipe.scene,"before":recipe.before}
	var retained := _native_eye_ready == current.merged({"retained_G864_zero":true})
	if _native_eye_ready != current and not retained:
		return false
	var flags: Dictionary = _state.get("ot", {}).get("flags", {})
	if flags.get("892") != 0 or not flags.get("905") is int or not flags.get("914") is int or not flags.get("915") is int:
		return false
	if retained and (not flags.get("864") is int or flags["864"] != 0):
		return false
	var parent: Dictionary = recipe.original_parent
	flags["862"] = int(parent.G862)
	flags["863"] = int(parent.G863)
	var modifier := KEY_SHIFT if int(_chapter01.settings.get("h9_4_0", 0)) == 0 else KEY_CTRL
	if flags["905"] != 0 or flags["914"] != 0 or flags["915"] != 0 or Input.is_physical_key_pressed(modifier):
		return false
	var child := {"epoch": _epoch, "visit_id": _visit_id,
		"stack_frame_id": "%s/%s/OT:%s@%d" % [_epoch, _visit_id, recipe.scene, int(recipe.call_pc)],
		"caller": _reference.duplicate(true), "callee": {"source":"OT","scene":"eyecatch.sob"},
		"request_pc": recipe.call_pc, "yield_pc": recipe.yield_pc, "resume_pc": recipe.resume_pc}
	var id := "ot-native-eye:%s:%d" % [recipe.scene, int(recipe.call_pc)]
	var action := {"id": id, "command": _native_eye_script.COMMAND, "wait":"complete",
		"args":{"child":child, "source":"OT", "scene":recipe.scene, "request_pc":recipe.call_pc,
			"yield_pc":recipe.yield_pc, "resume_pc":recipe.resume_pc},
		"origin":{"system":"original_source","source_sha256":recipe.source_sha256,
			"site":{"coordinate":"SOB_CODE","offset":recipe.call_pc}}}
	if inline:
		action.args["after_wait"] = true
	if retained:
		action.args["retained_G864_zero"] = true
	flags["912"] = int(parent.G912_photo.unsigned)
	flags["912:1"] = int(parent.G912_suffix.unsigned)
	_stack.append(child)
	_offer_action(action, next, "ot_native_eyecatch", null, {"operation_id": child.stack_frame_id})
	_event["step"] = id
	_event["reference"]["step"] = id
	return true


func _complete_native_ot_eyecatch(action: Dictionary, receipt: Dictionary) -> Dictionary:
	var child: Dictionary = action.args.child
	if (receipt.get("status") != "complete" or receipt.get("child") != child
			or receipt.get("request_pc") != child.request_pc or receipt.get("yield_pc") != child.yield_pc
			or receipt.get("resume_pc") != child.resume_pc or receipt.get("child_ret_pc") != 10624
			or receipt.get("child_returned") != true or receipt.get("black_committed") != true
			or _stack.is_empty() or _stack.back() != child or child.caller != _reference
			or child.epoch != _epoch or child.visit_id != _visit_id):
		return _block("本篇眼幕未归还当前原父帧。")
	_stack.pop_back()
	_state.ot["native_eyecatch_return"] = {"epoch":_epoch,"visit_id":_visit_id,"scene":_reference.scene,
		"request_pc":child.request_pc,"resume_pc":child.resume_pc,"child_ret_pc":10624}
	if action.args.get("retained_G864_zero") == true and _whole_upgrade_history and _reference.scene == "s01_03a.sob":
		_native_eye_ready = {"epoch":_epoch, "visit_id":_visit_id, "scene":_reference.scene,
			"request_pc":int(child.request_pc), "resume_pc":int(child.resume_pc), "child_ret_pc":10624}
	_event = {}
	_resume = {}
	if action.args.get("after_wait") == true:
		_step_forward()
	return _pump()


# A retained eye releases the predecessor stage. Only forward the receipt
# from this same, just-completed child. Presentation verifies the actual
# 02F1/02F2 handoff and the inherited plan independently.
func _natural_03a_eye() -> Dictionary:
	if _reference.get("source") != "OT" or _reference.get("scene") != "s01_03a.sob" \
			or _state.get("ot", {}).get("flags", {}).get("864") != 0:
		return {}
	var actual: Variant = _state.ot.get("native_eyecatch_return")
	if not actual is Dictionary or actual.get("epoch") != _epoch or actual.get("visit_id") != _visit_id \
			or actual.get("scene") != _reference.scene or actual.get("request_pc") != 924 \
			or actual.get("resume_pc") != 952 or actual.get("child_ret_pc") != 10624:
		return {}
	# The recipe contains JSON numbers, the presenter compares a Variant
	# dictionary. Canonicalise *after* proving the exact numeric values.
	return {"epoch": actual.epoch, "visit_id": actual.visit_id, "scene": actual.scene,
		"request_pc": int(actual.request_pc), "resume_pc": int(actual.resume_pc), "child_ret_pc": int(actual.child_ret_pc)}


func _begin_ot_second_entry() -> void:
	var flags: Dictionary = _state.get("ot", {}).get("flags", {})
	if not flags.get("864") is int or not flags.get("905") is int:
		_block("次场入口缺少 G864/G905 原状态。")
		return
	flags["862"] = 1
	flags["863"] = 0
	flags["867"] = 2
	flags["861"] = {"space": "module_buffer", "scene": OT_SECOND_SCENE, "value": 81597}
	if flags["864"] != 0:
		if flags["905"] == 0:
			_offer_ot_second_entry(616, "ot.chapter01_visual", {"op": "shot", "color": 0,
				"duration_ms": 800, "clear": true}, "none")
			return
		# +616/+656 return inside the helpers in seek mode. +680 still clears G864.
		flags["864"] = 0
	_offer_ot_second_eyecatch(flags)


func _offer_ot_second_eyecatch(flags: Dictionary) -> void:
	var modifier := KEY_SHIFT if int(_chapter01.settings["h9_4_0"]) == 0 else KEY_CTRL
	if flags["905"] != 0 or int(flags.get("915", 0)) != 0 or int(flags.get("914", 0)) != 0 \
			or Input.is_physical_key_pressed(modifier):
		_step_forward()
		return
	var child := {"epoch": _epoch, "visit_id": _visit_id,
		"stack_frame_id": "%s/%s/OT:s01_02a.sob@964" % [_epoch, _visit_id],
		"caller": _reference.duplicate(true), "callee": {"source": "OT", "scene": "eyecatch.sob"},
		"request_pc": 964, "yield_pc": 988, "resume_pc": 992}
	flags["912"] = 39
	flags["912:1"] = 0
	_stack.append(child)
	_offer_ot_second_entry(964, "ot.chapter01_eyecatch", {"source": "OT", "scene": OT_SECOND_SCENE,
		"request_pc": 964, "yield_pc": 988, "resume_pc": 992, "eye_index": 39, "eye_parameter": 0,
		"theme": 1, "date": 0, "child": child}, "complete")


func _offer_ot_second_entry(pc: int, command: String, args: Dictionary, wait: String) -> void:
	var id := "chapter01.visual:%s:%d" % [OT_SECOND_SCENE, pc]
	var action := {"id": id, "command": command, "args": args, "wait": wait,
		"origin": {"system": "OT", "locator": OT_SECOND_SCENE, "source_sha256": OT_SECOND_SOURCE_SHA,
			"site": {"coordinate": "SOB_CODE", "offset": pc}}}
	_offer_action(action, action, "ot_second_entry", null,
		{"operation_id": "OT:%s:%s:%d" % [OT_SECOND_SCENE, _visit_id, pc]})
	_event["chapter_pc"] = pc
	_event["step"] = id
	_event["reference"]["step"] = id


func _complete_ot_second_entry(action: Dictionary, receipt: Dictionary) -> Dictionary:
	var pc: int = action["origin"]["site"]["offset"]
	if pc == 964:
		var child: Dictionary = action["args"]["child"]
		if receipt.get("status") != "complete" or receipt.get("site") != 964 \
				or receipt.get("request_pc") != 964 or receipt.get("yield_pc") != 988 or receipt.get("resume_pc") != 992 \
				or receipt.get("child_ret_pc") != 10624 or receipt.get("child") != child \
				or receipt.get("child_returned") != true or receipt.get("black_committed") != true \
				or _stack.is_empty() or _stack.back() != child or child["caller"] != _reference:
			return _block("次场 EyeCatch 缺少当前子场回父及落黑完成回执。")
		_stack.pop_back()
		_state["ot"]["s01_02a_eyecatch"] = {"epoch": _epoch, "visit_id": _visit_id,
			"request_pc": 964, "yield_pc": 988, "child_ret_pc": 10624, "resume_pc": 992}
	elif receipt.get("status") not in ["original_visual_applied", "complete"]:
		return _block("次场原位黑场动作或画面等待尚未完成 +%d。" % pc)
	_event = {}
	_resume = {}
	match pc:
		616:
			_offer_ot_second_entry(656, "ot.chapter01_visual", {"op": "wait", "include_quake": false}, "complete")
		656:
			var flags: Dictionary = _state["ot"]["flags"]
			flags["864"] = 0
			_offer_ot_second_eyecatch(flags)
		964:
			_step_forward()
	return _pump()


func _stage_mode_active() -> bool:
	return _stage_mode.get("source") == "OT" and _stage_mode.get("scene") == _reference.get("scene") and _stage_mode.get("epoch") == _epoch and _stage_mode.get("visit_id") == _visit_id


func _source_cue_enabled(step: Dictionary) -> bool:
	var args: Dictionary = step["args"]
	var gate: Variant = args.get("source_gate")
	if gate == null and args.get("skip_on_original_skip") == true and not args.has("source_gates"):
		gate = {"flag": 905, "equals": 0}
	var gates: Variant = args.get("source_gates", [] if gate == null else [gate])
	if not gates is Array:
		_block("演出动作原旗条件无效：" + step["id"])
		return false
	var flags: Dictionary = _state.get("ot", {}).get("flags", {})
	# Validate every operand first; unknown original flags must never be silently skipped.
	for predicate: Variant in gates:
		if not predicate is Dictionary or not predicate.has("flag") or predicate.has("equals") == predicate.has("not_equals"):
			_block("演出动作原旗条件无效：" + step["id"])
			return false
		var key := str(int(predicate["flag"]))
		if _reference["source"] != "OT" or not flags.get(key) is int:
			_block("演出动作不能核对当前原旗：" + step["id"])
			return false
	for predicate: Dictionary in gates:
		var word: int = flags[str(int(predicate["flag"]))]
		if predicate.has("equals") and word != int(predicate["equals"]):
			return false
		if predicate.has("not_equals") and word == int(predicate["not_equals"]):
			return false
	return true


func _apply_voice_gate(step: Dictionary, line: Dictionary) -> void:
	if not step.has("voice_gate"):
		return
	if is_instance_valid(_ot_host) and _ot_host.has_method("voice_enabled"):
		if _ot_host.call("voice_enabled", step.duplicate(true), _state.duplicate(true)) == true:
			line["voice_allowed"] = true
			return
	line.erase("voice")
	line["voice_allowed"] = false


func _prepare_np_r10() -> bool:
	return is_instance_valid(_side_host) and _side_host.call("prepare_np_r10") == true


func _np_context() -> Dictionary:
	return {"epoch": _epoch, "visit_id": _visit_id, "next_visit_id": str(_visit_counter + 1),
		"graph_sha256": NP_R10_SHA, "stack": _stack.duplicate(true), "settings": _np_settings.duplicate(),
		"frame": _stack.back().duplicate(true) if not _stack.is_empty() else {}}


func _np_plan(method: StringName, step: Dictionary, payload: Variant = null, pending_request: Dictionary = {}) -> Dictionary:
	var context := _np_context()
	context["pending_request"] = pending_request.duplicate(true)
	if method == &"choose" and _np_node(str(_reference.get("step", ""))).get("control", {}).get("kind") == "chapter_call":
		context["settings"]["ask_read_skip"] = true
	if method == &"after_line" and payload is Dictionary:
		context["advance_receipt"] = payload.duplicate(true)
		context["line_receipt"] = context["advance_receipt"]
	return _side_host.call("plan_np_r10", method, _control_reference(), step.duplicate(true),
		_state.duplicate(true), context, payload)


# The built-in OTA line handler reads only its page mask and count. Send it
# a private copy of those fields and apply the returned changes at commit.
# Other hosts and nonstandard replies still use the full state contract.
func _ota_line_plan(host: Object, step: Dictionary) -> Dictionary:
	var program: Script = host.get_script()
	if program == null or program.resource_path != SIDE_HOST_PATH:
		return {}
	var ota: Object = host.get("ota")
	if not is_instance_valid(ota) or ota.get_script() != host.AfterStory:
		return {}
	var profile: Dictionary = _state.get("profile", {})
	var page := {}
	for field: String in ["side_ota_read_slots", "side_ota_read_count"]:
		if profile.has(field):
			page[field] = profile[field]
	var isolated := {"profile": page.duplicate(true)}
	var plan: Dictionary = host.call("after_line", _control_reference(), step.duplicate(true), isolated, _epoch, _visit_id)
	if plan.get("kind") != "continue" or not plan.get("ota_read_added") is bool or plan.size() != 3 \
			or not plan.get("state") is Dictionary or plan.state.size() != 1 or not plan.state.get("profile") is Dictionary:
		return {}
	var result := {"owner": host, "plan": {"kind": "continue", "ota_read_added": plan.ota_read_added}}
	if plan.ota_read_added:
		var patch: Dictionary = plan.state.profile
		if patch.size() != 2 or not patch.get("side_ota_read_slots") is Dictionary \
				or not patch.get("side_ota_read_count") is int:
			return {}
		result.ota_read_state = _state.merged({"profile": profile.merged(patch, true)}, true)
	elif not is_same(plan.state, isolated) or plan.state.profile != page:
		return {}
	return result


func _host_plan(method: StringName, step: Dictionary, payload: Variant = null) -> Dictionary:
	if _np_r10 and _reference.get("source") == "NP":
		if method not in [&"resolve", &"after_line"]:
			return {}
		# The original gallery launches the child with an empty BCS return
		# stack. Its verified RET belongs to the gallery instead of a normal
		# chapter parent, and must not advance into the normal sequel scene.
		if method == &"resolve" and _stack.is_empty() and _gallery_np_return.is_valid() \
				and _gallery_np_return.call(_reference, step) == true:
			return {"owner": _side_host, "plan": {"kind": "gallery_recall_end"}}
		var np_plan := _np_plan(method, step, payload)
		if np_plan.get("kind", "unhandled") == "unhandled":
			return {}
		return {"owner": _side_host, "plan": np_plan}
	for host: Object in _hosts:
		if not host.has_method(method):
			continue
		if _skip_empty_hook(host,method,_reference,step):
			continue
		if method == &"after_line" and host == _side_host and OTACompiled.owns(_reference):
			var read := _ota_line_plan(host, step)
			if not read.is_empty():
				return read
		var args := [_control_reference(), _state.duplicate(true), _epoch, _visit_id]
		if method != &"enter":
			args.insert(1, step.duplicate(true))
		var plan: Variant = host.callv(method, args)
		if plan is Dictionary and plan.get("kind", "unhandled") != "unhandled":
			return {"owner": host, "plan": plan}
	return {}


func _apply_plan(plan: Dictionary, step: Dictionary, origin: String, owner: Object,
		np_completed_request: Dictionary = {}) -> void:
	match plan.get("kind", "unhandled"):
		"continue":
			_adopt_state(plan)
			if origin in ["after", "step"]:
				_step_forward()
		"jump":
			if _np_r10:
				_plan_np_jump(plan, step, origin, np_completed_request)
			else:
				_plan_jump(plan, step, origin)
		"choice":
			_adopt_state(plan)
			_offer_choice(plan.get("options", []), step, origin, owner)
			if _event.get("kind") == "choice":
				if plan.get("prompt") is String:
					_event["prompt"] = plan["prompt"]
				if not _translate_choice():
					_block("选单无法核对。" + Manuscript.last_error)
					return
				if plan.get("ota_choice_cancel") == true:
					_event["ota_choice_cancel"] = true
		"line":
			_offer_source_line(plan, step, origin, owner)
		"video", "service", "handoff", "action":
			_adopt_state(plan)
			_offer_action(plan.get("action", {}), step, origin, owner, plan)
		"gallery_replay_return":
			_normal_source_origin_known=false
			# Adopt only transient source state, never merge replay profile.
			_state=plan.state.duplicate(true)
			_state["profile"]=_profile.duplicate(true)
			_reference={};_scene={};_stack.clear();_native_cursor={};_replay_completed_line={}
			_clear_replay_prefix()
			_offer_replay_gallery(int(plan.page),7,int(plan.index))
		"gallery_recall_end":
			_event = _event_for("gallery_recall_end", {})
		"end":
			if _np_r10 and not _np_end_allowed(plan, np_completed_request):
				_block("明日香篇原驱动返回与当前父帧不一致。")
				return
			_adopt_state(plan)
			var summary := plan.duplicate(true)
			summary.erase("state")
			summary.erase("profile")
			_event = _event_for("end", summary)
		"blocked":
			_block(String(plan.get("reason", plan.get("error", "原位条件缺少运行证据。"))))
		_:
			_block("原位控制没有返回可执行计划。")


func _plan_jump(plan: Dictionary, step: Dictionary, origin: String) -> void:
	var target: Dictionary = plan.get("target", {})
	if origin == "step":
		match step.get("kind"):
			"branch":
				target = _store.next_reference(_scene, step["id"], String(plan.get("case_id", "")))
			"dispatch":
				var transfer: Dictionary = plan.get("r24_source_transfer", {})
				var r24: bool = not transfer.is_empty() and _reference.get("source") == "OT" \
					and _reference.get("scene") == "s03_23a.sob" and step.get("id") == "ot-3201:s03_23a.sob:close" \
					and transfer.get("visit_id") == _visit_id and transfer.get("epoch") == _epoch \
					and transfer.get("source_owner") == _state.otr.get("owner") \
					and transfer.get("frame_id") == _state.ot.parent.get("stack_frame_id") \
					and transfer.get("pc") == 5231 and transfer.get("target") == 146 \
					and target == {"source":"OTR","scene":"s03_24.tob","coordinate":"TOB_FILE","site":146}
				if not r24 and (step.get("candidates", []).has(target) or not _verified_native_continuation(plan, step)):
					target = _store.accept_host_target(_scene, step["id"], target)
			"return":
				if step.get("candidates", []).has(target) or not _verified_native_continuation(plan, step):
					var active: Dictionary = plan.get("active_frame", _stack.back() if not _stack.is_empty() else {})
					var observed: Dictionary = plan.get("observed_frame", {})
					target = _store.accept_host_return(_scene, step["id"], target, active, observed)
	if target.is_empty():
		_block(_store.last_error if not _store.last_error.is_empty() else "原位分派没有核定目标。")
		return
	var resolved: Dictionary = plan.get("resolved", {})
	if not resolved.is_empty():
		if not _same_scene(target, resolved) or not resolved.has("step"):
			_block("原机游标没有同场的执行稿映射。")
			return
	var continuation: Dictionary = plan.get("continuation", {})
	if not continuation.is_empty() and (step.get("kind") != "return" or plan.get("active_frame", {}).is_empty()):
		_block("原机二次分派缺少确认的返回栈。")
		return
	var old_state := _state
	if plan.get("state") is Dictionary:
		_state = plan["state"].duplicate(true)
	var popped: Dictionary = {}
	if step.get("kind") == "return" and not _stack.is_empty() and _stack.back() == plan.get("active_frame"):
		popped = _stack.pop_back()
	var destination := resolved if not resolved.is_empty() else target
	if not continuation.is_empty():
		destination = continuation
	var native := target if _same_scene(target, destination) and _has_cursor(target) else {}
	var actual_edge:Dictionary={"step":step.get("id",""),"kind":step.get("kind",""),"edge_id":String(plan.get("edge_id",""))}
	var guard:Dictionary=plan.get("source_guard_edge_receipt",{})
	if step.get("resolver")=="ot.original_guard_slice" and guard.get("source")=="OT" and guard.get("scene")==_reference.get("scene") and guard.get("step")==step.id and guard.get("epoch")==_epoch and guard.get("visit_id")==_visit_id and guard.get("target",{}).get("scene")==destination.get("scene") and guard.get("h1") is int and guard.get("ret") is int:
		actual_edge["native_h1"]=guard.h1;actual_edge["native_ret"]=guard.ret
	var choice:Dictionary=_state.get("ot",{}).get("last_choice",{})
	if step.get("resolver")=="ot.plan_choice" and choice.get("epoch")==_epoch and choice.get("visit_id")==_visit_id and choice.get("scene")==_reference.get("scene") and choice.get("step")==step.id and choice.get("row") is int and _integral_native_pc(choice.get("h1")) and _integral_native_pc(choice.get("ret")):
		actual_edge["choice_row"]=choice.row;actual_edge["native_h1"]=int(choice.h1);actual_edge["native_ret"]=int(choice.ret)
	if _aya06_donor_ready() and origin == "step" and native.is_empty():
		var donor_action: Dictionary = _otr_aya06.take_donor_tail(_reference, destination, actual_edge, _state, _epoch, _visit_id)
		if not donor_action.is_empty():
			# Let the source finish its own stage and audio before committing the approved jump.
			_state = old_state
			if not popped.is_empty():
				_stack.append(popped)
			_offer_action(donor_action, step, "otr_aya06_donor", null, {})
			_resume["aya06_donor_jump"] = {"plan": plan.duplicate(true), "origin": origin}
			return
	# The guard plan carries a pre-transition profile. Merge it before adding
	# the completion, and never publish a write after a rejected seek.
	var read_flag := _ot_completion_flag(step, destination, actual_edge) if actual_edge.has("native_h1") else 0
	if not _seek(destination, native,
			String(plan.get("edge_id", "")),true,true,actual_edge):
		_state = old_state
		if not popped.is_empty():
			_stack.append(popped)
	else:
		_commit_profile(plan)
		_commit_ot_completion(read_flag)


func _aya06_donor_ready() -> bool:
	return _ready and _product == "main" and _normal_source_origin_known and not _replay_active() \
			and _reference.get("source") == "OT" and _reference.get("scene") == "s04_06j1.sob"


func _np_node(id: String) -> Dictionary:
	return _side_host.call("np_r10_node", id) if is_instance_valid(_side_host) else {}


func _np_ref(id: Variant) -> Dictionary:
	return _side_host.call("np_r10_ref", id) if id is String and is_instance_valid(_side_host) else {}


func _np_cursor(ref: Dictionary) -> Dictionary:
	var raw: Variant = _np_node(str(ref.get("step", ""))).get("site")
	if not raw is Dictionary or not raw.get("coordinate") is String or not _integral_native_pc(raw.get("offset")):
		return {}
	var cursor := {"source": "NP", "scene": ref["scene"], "node": ref["step"],
		"coordinate": raw["coordinate"], "site": int(raw["offset"])}
	for field: String in ["CODE", "FILE"]:
		if _integral_native_pc(raw.get(field)):
			cursor[field] = int(raw[field])
	return cursor


func _np_end_allowed(plan: Dictionary, completed_request: Dictionary) -> bool:
	var retirement: Variant = plan.get("np_frame", {})
	if retirement is Dictionary and retirement.get("op") == "retire_driver":
		if _reference.get("step") != "scrmain/FILE/658" or completed_request.get("node") != _reference["step"] \
				or plan.get("np_return") not in ["title_usable", "restore_original_history_frame", "open_original_save_before_new_driver"]:
			return false
		var actual_ids: Array = _stack.map(func(frame: Dictionary) -> Variant: return frame.get("stack_frame_id"))
		if actual_ids.size() not in [3, 4] or retirement.get("frame_ids") != actual_ids:
			return false
		_stack.clear()
		return true
	if not _stack.is_empty():
		return false
	match plan.get("np_return"):
		"title_usable", "restore_original_history_frame", "open_original_save_before_new_driver":
			return _reference.get("step") == "system/root_return"
		"selector_cancel_title", "outside_np_work":
			return _reference.get("step") == "title._bp/FILE/2938"
	return false


func _plan_np_jump(plan: Dictionary, step: Dictionary, origin: String, completed_request: Dictionary) -> void:
	var target: Dictionary = plan.get("target", {})
	if target.is_empty() or target.get("source") != "NP" or target != _np_ref(target.get("step")):
		_block("明日香篇原位目标未注册。")
		return
	if origin == "boot":
		if target.get("step") != NP_TITLE_ENTRY or plan.has("np_frame"):
			_block("明日香篇新游戏未从原标题进入。")
			return
	elif step.get("id") != _reference.get("step"):
		_block("明日香篇返回不属于当前原节点。")
		return
	elif step.get("kind") == "dispatch":
		if _store.accept_host_target(_scene, step["id"], target).is_empty():
			_block(_store.last_error)
			return
	elif step.get("kind") == "line":
		if _store.next_reference(_scene, step["id"]) != target:
			_block("明日香篇正文返回偏离原后继。")
			return
	else:
		_block("明日香篇原位计划缺少正式分派步。")
		return
	var frames := _np_updated_frames(plan.get("np_frame", {}), target, completed_request)
	if not frames.get("ok", false):
		_block("明日香篇原父帧无法核对：%s" % frames.get("reason", ""))
		return
	var old_state := _state
	var old_stack := _stack.duplicate(true)
	if plan.get("state") is Dictionary:
		_state = plan["state"].duplicate(true)
	_stack.assign(frames["stack"])
	if not _seek(target, {}, String(plan.get("edge_id", "")), true, true):
		_stack.assign(old_stack)
		_state = old_state
		return
	_commit_profile(plan)


func _np_updated_frames(change: Variant, target: Dictionary, completed_request: Dictionary) -> Dictionary:
	var frames := _stack.duplicate(true)
	if not change is Dictionary:
		return {"ok": false, "reason": "invalid_frame_plan"}
	if change.is_empty():
		return {"ok": true, "stack": frames}
	var control: Dictionary = _np_node(_reference["step"]).get("control", {})
	match change.get("op"):
		"push":
			var opened := _np_open_frame(change, target, control)
			if opened.is_empty():
				return {"ok": false, "reason": "invalid_original_call"}
			frames.append(opened)
		"body_return", "release":
			if frames.is_empty() or change.get("id") != frames.back().get("stack_frame_id"):
				return {"ok": false, "reason": "caller_frame_absent_or_stale"}
			var frame: Dictionary = frames.back()
			if frame.get("epoch") != _epoch:
				return {"ok": false, "reason": "caller_frame_epoch_mismatch"}
			if change["op"] == "body_return":
				if control.get("kind") != "return" or frame.get("np_phase") != "body" \
						or frame.get("role") != "chapter" or frame.get("callee", {}).get("scene") != _reference.get("scene") \
						or frame.get("framework_return") != target:
					return {"ok": false, "reason": "chapter_body_return_outside_frame"}
				frame["np_phase"] = "framework"
				frame["body_retired"] = true
				frame["retired_at"] = _reference["step"]
			else:
				if frame.get("resume") != target or not _np_frame_releases_here(frame, control):
					return {"ok": false, "reason": "invalid_original_resume"}
				if frame.get("role") == "chapter" and completed_request.get("frame_id") != frame.get("stack_frame_id"):
					return {"ok": false, "reason": "missing_actual_framework_release"}
				frames.pop_back()
		_:
			return {"ok": false, "reason": "unknown_frame_plan"}
	return {"ok": true, "stack": frames}


func _np_open_frame(change: Dictionary, target: Dictionary, control: Dictionary) -> Dictionary:
	if control.get("kind") not in ["call", "chapter_call"] or change.get("call_node") != _reference.get("step"):
		return {}
	var edges: Dictionary = control.get("edges", {})
	var callee := _np_ref(edges.get("callee"))
	var resume := _np_ref(edges.get("resume"))
	var framework := _np_ref(control.get("framework_call", {}).get("return_anchor"))
	var detour := _np_ref(edges.get("date_path"))
	var role := "chapter" if control.get("kind") == "chapter_call" else "call"
	var skipped: bool = change.get("skipped", false) == true
	if callee.is_empty() or resume.is_empty() or change.get("callee") != callee or change.get("resume") != resume \
			or change.get("role") != role or (role == "chapter" and framework.is_empty()):
		return {}
	if skipped:
		if role != "chapter" or target != framework:
			return {}
	elif target != callee and (role != "chapter" or detour.is_empty() or target != detour or change.get("entry_detour") != detour):
		return {}
	_nonce += 1
	return {"epoch": _epoch, "visit_id": _visit_id if _same_scene(_reference, target) else str(_visit_counter + 1),
		"stack_frame_id": "%s/np-frame/%d" % [_epoch, _nonce], "caller": _reference.duplicate(true),
		"callee": callee, "entry": callee, "resume": resume, "entry_detour": detour,
		"call_node": _reference["step"], "role": role, "np_phase": "framework" if skipped else "body",
		"framework_return": framework, "skipped": skipped, "read_decision": change.get("read_decision", ""),
		"body_retired": skipped, "retired_at": ""}


func _np_frame_releases_here(frame: Dictionary, control: Dictionary) -> bool:
	if frame.get("role") == "chapter":
		return frame.get("np_phase") == "framework" and control.get("kind") == "framework_return" \
			and frame.get("framework_return") == _reference
	return frame.get("role") == "call" and frame.get("np_phase") == "body" \
		and frame.get("callee", {}).get("scene") == _reference.get("scene") and control.get("kind") == "return"


func _integral_native_pc(v:Variant)->bool:
	return (v is int or (v is float and is_finite(v) and floor(v)==v)) and v>=0 and v<=2147483647

func _verified_native_continuation(plan: Dictionary, step: Dictionary) -> bool:
	if plan.get("verified_source_return") != true:
		return false
	var resolver := String(step.get("resolver", ""))
	var family := resolver.get_slice(".", 0)
	if family not in ["np", "ota", "otr"]:
		return false
	if not step.get("candidates", []).is_empty() and resolver not in ["ota.open_entry", "ota.control_at"]:
		return false
	var observed: Dictionary = plan.get("observed_frame", {})
	return observed.get("epoch") == _epoch and observed.get("visit_id") == _visit_id \
		and observed.get("site") is int and observed["site"] >= 0


func _enter_call(step: Dictionary) -> void:
	var target := _store.accept_host_target(_scene, step["id"], step.get("target", {}))
	var resume := _store.accept_host_target(_scene, step["id"], step.get("resume", {}))
	if target.is_empty() or resume.is_empty():
		_block("原机调用缺少已核验的子场或恢复点。")
		return
	var next_visit := _visit_id if _same_scene(_reference, target) else str(_visit_counter + 1)
	_stack.append({
		"epoch": _epoch, "visit_id": next_visit, "stack_frame_id": _epoch + "/frame/" + str(_nonce),
		"caller": _reference.duplicate(true),
		"callee": {"source": target["source"], "scene": target["scene"]},
		"resume": resume,
	})
	_nonce += 1
	if not _seek(target,{},"",true,true):
		_stack.pop_back()


func _adopt_state(plan: Dictionary) -> void:
	if plan.get("state") is Dictionary:
		_state = plan["state"].duplicate(true)
	_commit_profile(plan)


func _commit_profile(plan: Dictionary) -> void:
	if _replay_active():return
	_sync_profile()
	if plan.get("profile") is Dictionary:
		_merge_profile(plan["profile"])
		_state["profile"] = _profile.duplicate(true)


func _translate_choice() -> bool:
	# UI services have no manuscript menu. Their labels are generated in
	# the original service and must retain gallery and age-gate semantics.
	if _reference.get("source") == "OTA" and _reference.get("scene") in ["gallery", "extra", "main", "title"]:
		return true
	if _reference.get("source") == "NP" and not _np_r10 and _event.get("options",[]).any(func(row): return str(row.get("id","")).begins_with("row-")):
		var ref := _reference.duplicate()
		ref.step = "start_oretuba/CODE/%d" % int(_state.get("side",{}).get("NP",{}).get("parent_pc",-1))
		return Manuscript.localize_menu(_event, ref)
	return Manuscript.localize_menu(_event)


func _offer_choice(rows: Array, step: Dictionary, origin: String, owner: Object) -> void:
	var options: Array[Dictionary] = []
	var ids: Dictionary = {}
	for row: Variant in rows:
		if not row is Dictionary or not row.get("id") is String or row["id"].is_empty() or ids.has(row["id"]):
			_block("原选单出现无法区分的实际选项。")
			return
		var label: Variant = row.get("text", row.get("label"))
		if not label is String or label.is_empty():
			_block("原选单缺少可显示的选项文案。")
			return
		var option: Dictionary = row.duplicate(true)
		option["text"] = label
		option["enabled"] = row.get("enabled", true) == true
		_apply_age_choice(option)
		ids[option["id"]] = true
		options.append(option)
	if options.is_empty():
		_block("没有可核对的原选项。")
		return
	_event = _event_for("choice", {"options": options})
	_resume = {"step": step.duplicate(true), "origin": origin, "owner": _host_name(owner)}


# A source-verified textbox-only cue does not own the Stage page. JSON
# numeric callee words may deserialize as integral float; only exact source
# cue provenance and matching step may keep an existing visual suffix.
func _suffix_nonstage_ui(action:Dictionary,step:Dictionary)->bool:
	if action.get("command")!="ot.stage_approx" or action.get(SessionCues.VERIFIED_CUE)!=true or step.get(SessionCues.VERIFIED_CUE)!=true or action.get("id")!=step.get("id") or action.has("actions"):
		return false
	var origin:Variant=action.get("origin")
	if not origin is Dictionary or origin!=step.get("origin") or origin.get("system")!="original_source" or not origin.get("site") is Dictionary:
		return false
	var site:Dictionary=origin.site
	var helper:Variant=site.get("callee")
	if site.get("coordinate")!="SOB_CODE" or not (helper is int or (helper is float and is_finite(helper) and floor(helper)==helper)):
		return false
	return int(helper) in [29824,30496,32968,33216]


func _offer_action(action: Dictionary, step: Dictionary, origin: String, owner: Object, plan: Dictionary) -> void:
	if _age_enabled:
		var ref := _reference.merged({"step":str(action.get("id",""))},true)
		if not protected_age_reference(ref).is_empty():
			protect_restored_age_content(ref)
			return
		if _age_rating != null and _age_rating.ready and _age_rating.stage_has_protected_asset(action):
			_offer_age_intermission({"resume":{}})
			return
	if not action.has("command") and not action.has("actions"):
		_block("原演出没有可交给呈现端的命令。")
		return
	_nonce += 1
	var raw := action.duplicate(true)
	var command:String=str(raw.get("command",""))
	var is_ui:bool=_suffix_nonstage_ui(raw,step)
	if (_tail_visit_live or _restored_tail_current()) and not is_ui and command!="ot.stage_approx" and not (command=="ot.chapter01_visual" and _reference.get("scene")=="s01_01a.sob") and (raw.has("actions") or command.begins_with("stage.") or command.begins_with("background.") or command.begins_with("transition.") or command in ["ot.stage_visual","ot.stage_span","ot.stage_cg_shot","ot.stage_cg_wait","ot.chapter01_visual","ot.stage_entry","control.service"]):
		_tail_ledger=[]
	if not raw.has("source_suffix_scope") and not is_ui and (raw.has("actions") or command.begins_with("stage.") or command.begins_with("background.") or command.begins_with("transition.") or command in ["ot.stage_approx","ot.stage_visual","ot.stage_span","ot.stage_cg_shot","ot.stage_cg_wait","ot.chapter01_visual","ot.stage_entry","control.service"]):
		_clear_suffix()
	if plan.has("operation_id"):
		var operation: Variant = plan["operation_id"]
		raw["operation_id"] = operation.duplicate(true) if operation is Dictionary or operation is Array else operation
	raw["epoch"] = _epoch
	raw["visit_id"] = _visit_id
	if command in ["audio.se_play", "audio.bgm_play"] and _reference.get("source") == "OTR":
		var visual_visit := _otr_visual_visit()
		if command == "audio.se_play":
			var exact_stock: Dictionary = _otr_visual_live.legacy_audio_contract(_reference, visual_visit)
			if not exact_stock.is_empty():
				raw["otr_legacy_audio_lane"] = exact_stock
		if origin == "step" and raw.get("id") == _reference.step and _product == "main" and not _replay_active() \
				and visual_visit.get("scene") == _reference.scene and visual_visit.get("epoch") == _epoch \
				and visual_visit.get("visit_id") == _visit_id and not str(visual_visit.get("source_owner", "")).is_empty():
			var prior := _source_dialogue_previous
			var preceding_line := ""
			if prior.get("source") == "OTR" and prior.get("scene") == _reference.scene \
					and prior.get("epoch") == _epoch and prior.get("visit_id") == _visit_id:
				preceding_line = str(prior.get("step", ""))
			raw["otr_stock_audio_scope"] = {"schema": "otr-stock-audio-visit/1", "scene": _reference.scene,
				"epoch": _epoch, "visit_id": _visit_id, "source_owner": visual_visit.source_owner,
				"previous_line": preceding_line}
	if _np_r10:
		if owner != _side_host or not command.begins_with("np.r10."):
			_block("明日香篇原位设备没有实际所有者。")
			return
		var frame: Dictionary = _stack.back() if not _stack.is_empty() else {}
		raw["np_request"] = {"graph_sha256": NP_R10_SHA, "node": _reference.get("step", ""),
			"request": "%s/%d" % [_epoch, _nonce], "epoch": _epoch, "visit_id": _visit_id,
			"frame_id": frame.get("stack_frame_id", "")}
	# Target-only OTR 06A exact original visual entry/stop. Still requires
	# explicit product reference option and actual same fresh source owner.
	if _product=="main" and _reference.get("source")=="OTR"and _reference.get("scene")=="s03c_06a.tob"and _otr_span_visit.get("scene")==_reference.scene and _otr_span_visit.get("epoch")==_epoch and _otr_span_visit.get("visit_id")==_visit_id:
		var rr:Dictionary=_state.get("otr",{});var accepted:Dictionary=rr.get("r_01d",{});var r_owner:Variant=rr.get("owner");var normal:Variant=rr.get("flags",{}).get("734")
		if r_owner is String and not r_owner.is_empty()and accepted.get("epoch")==_epoch and accepted.get("accepted")==true and accepted.get("r_owner")==r_owner and _otr_span_visit.get("source_owner")==r_owner and normal is int and normal==0:
			var mode:=""
			if raw.get("id")=="g08:otr_s03c_06a:bgm[0]" and raw.get("command")=="audio.bgm_play"and _source_dialogue_previous.is_empty():mode="bgm"
			if raw.get("id")=="g08:otr_s03c_06a:stage[0]" and raw.get("command")=="stage.background"and _source_dialogue_previous.is_empty():mode="entry"
			if raw.get("id")=="g08:otr_s03c_06a:stage[1]"and raw.get("command")=="audio.se_play"and _source_dialogue_previous=={"source":"OTR","scene":_reference.scene,"step":"line-8","epoch":_epoch,"visit_id":_visit_id}:mode="exit"
			if not mode.is_empty():raw["otr_06a_haze_preview_context"]={"schema":"otr-06a-haze-fresh-owner/1","mode":mode,"source":"OTR","scene":_reference.scene,"epoch":_epoch,"visit_id":_visit_id,"source_owner":r_owner,"normal_G734":normal,"manual_predecessor":"line-8"if mode=="exit"else ""}
			if mode in ["bgm","entry"]:raw["otr_06a_entry_audio_context"]={"schema":"otr-source-audio-context/1","source":"OTR","scene":_reference.scene,"epoch":_epoch,"visit_id":_visit_id,"source_owner":r_owner,"source_owner_admitted":true,"source_pc":2352,"record_sha256":"8651e2ec501029e3576abd0b21239825a143c2fd14ed6a3f149a4e07e86cf9d8"}
	# Pure target visual preview capability, never authenticated native action.
	if raw.get("command") in ["stage.sprite_show","stage.background"] and _product=="main"and _reference.get("source")=="OTR"and _otr_span_visit.get("scene")==_reference.get("scene")and _otr_span_visit.get("epoch")==_epoch and _otr_span_visit.get("visit_id")==_visit_id:
		var r:Dictionary=_state.get("otr",{});var a:Dictionary=r.get("r_01d",{});var r_owner:Variant=r.get("owner")
		if r_owner is String and not r_owner.is_empty()and a.get("epoch")==_epoch and a.get("accepted")==true and a.get("r_owner")==r_owner and _otr_span_visit.get("source_owner")==r_owner and _source_dialogue_previous.get("source")=="OTR"and _source_dialogue_previous.get("scene")==_reference.get("scene")and _source_dialogue_previous.get("epoch")==_epoch and _source_dialogue_previous.get("visit_id")==_visit_id:
			raw["otr_target_preview_context"]={"schema":"otr-target-preview-fresh-owner/1","source":"OTR","scene":_reference.scene,"epoch":_epoch,"visit_id":_visit_id,"source_owner":r_owner,"manual_predecessor":_source_dialogue_previous.step}
	if raw.get("command")=="otr.source_audio" and raw.get(SessionCues.VERIFIED_CUE)==true and _otr_audio_ready(step):
		var site:Dictionary=raw.origin.site
		raw["otr_source_audio_context"]={"schema":"otr-source-audio-context/1","source":"OTR","scene":_reference.scene,"epoch":_epoch,"visit_id":_visit_id,"source_owner":_otr_span_visit.source_owner,"source_owner_admitted":true,"source_pc":site.start,"record_sha256":site.sha256}
	if raw.get("command")=="otr.stage_span" and raw.get(SessionCues.VERIFIED_CUE)==true and _otr_span_ready(step):
		var source_visit := _otr_span_source_visit()
		var schema := "otr-restored-owner-span/1" if _otr_span_visit.is_empty() else "otr-fresh-owner-span/1"
		raw["otr_source_span_context"]={"schema":schema,"source":"OTR","scene":_reference.scene,
			"epoch":_epoch,"visit_id":_visit_id,"source_owner":source_visit.source_owner,
			"manual_predecessor":step.get("args",{}).get("source_predecessor")}
	if raw.get("command") in ["ot.stage_span", "ot.stage_cg_shot", "ot.stage_cg_wait", "ot.stage_approx"] and raw.get(SessionCues.VERIFIED_CUE) == true:
		if raw.get("whole_upgrade_source")==true and _whole_upgrade_live and _cues.plan_for_marker(_whole_upgrade_visit).valid_marker(_whole_upgrade_visit,_reference,_epoch,_visit_id):
			raw["whole_upgrade_visit"]=_whole_upgrade_visit.duplicate(true)
			raw["whole_upgrade_history"]=_whole_upgrade_history
			if raw.get("id") == "ot-approx:s01_03a.sob:960":
				if _whole_upgrade_history:
					raw["native_eye_return"] = _native_eye_ready.duplicate()
				else:
					var eye := _natural_03a_eye()
					if not eye.is_empty():
						raw["native_eye_return"] = eye
		raw["source_flags"] = _state.get("ot", {}).get("flags", {}).duplicate(true)
		if _age_visual_pair(step):
			raw["age_visual_pair"] = _age_visual_resume.duplicate(true)
		if raw.get("id")=="ot-approx:s03c_04b.sob:51536" and raw.get("source_suffix_scope",{}).get("role")=="seed" and _suffix_ready(step):
			raw["source_04b_tail_owner"]=_04b_tail_owner.duplicate(true)
		if raw.has("source_ui_entry") and _source_ui_entry_ready(step):
			raw["source_ui_entry_receipt"]=_source_ui_entry.duplicate(true)
		if raw.has("source_scope_required_flags") and _approx_step_ready(step):
			if _replay_active():
				raw["ot_recall_visit"] = _ot_recall_visit(step)
			else:
				raw["source_scope_receipt"]={"schema":"ot-normal-G892-visit/1","scene":_reference.get("scene"),"epoch":_epoch,"visit_id":_visit_id,"G892":0}
		if not _lighting_state_known or not _lighting_writes.state_valid(_state):
			raw.source_flags.erase("787")
			raw.source_flags.erase("788")
		if raw.get("command") == "ot.stage_cg_wait":
			raw["cg_span_receipt"] = _cg_span_receipt.duplicate(true)
	if raw.get("command") in ["ot.stage_entry", "stage.background"] and not _stage_entry_context.is_empty():
		raw["stage_entry_context"] = _stage_entry_context.duplicate(true)
	if command in ["stage.background", "ot.stage_cg_shot", "ot.stage_cg_wait"] and origin == "step" and _replay_active():
		var visit := _ot_recall_visit(step)
		if not visit.is_empty():
			raw["ot_recall_visit"] = visit
	# The action already owns its payload. Only the top-level envelope is
	# different. current() deep copies both views for the caller.
	_event = _stamp_event("action", raw.duplicate())
	_event["token"] = "%s/%d" % [_epoch, _nonce]
	_event["action"] = raw
	_resume = {"step": step.duplicate(true), "origin": origin, "owner": _host_name(owner)}


func _step_forward() -> void:
	if not _reference.has("step"):
		_block("不能从原机游标按执行稿数组猜下一个步骤。")
		return
	_seek(_store.next_reference(_scene, _reference["step"]), {}, "", false, true)


func _seek(target: Dictionary, native: Dictionary = {}, edge_id: String = "", enter_cues := true, verified_source_navigation := false, actual_source_edge:Dictionary={}) -> bool:
	if _replay_active() and not _replay_prefix_pending.is_empty():
		_block("回想前段未结束不能移动游标")
		return false
	if _replay_active() and (target.get("source")!="OT" or target.get("scene")!=_state.ot.replay_context.scene):
		_block("回想场不能进入普通后继")
		return false
	if _replay_active() and enter_cues and not _reference.is_empty():_replay_completed_line={}
	if target.is_empty():
		_block(_store.last_error if not _store.last_error.is_empty() else "执行稿没有后继。")
		return false
	if not _cold_opening_epoch.is_empty() and not _is_main_opening(target):
		if not _prepare():
			_block(_error)
			return false
		_cold_opening_epoch = ""
	var next_name := String(target.get("scene", ""))
	if (_product == "trial-ota-11" and target.get("source") == "OTA" and next_name == "11_2a") or (
			_product == "trial-ot-s01" and target.get("source") == "OT" and next_name.begins_with("s")
			and next_name.length() > 3 and next_name.substr(1, 2).is_valid_int() and not next_name.begins_with("s01_")):
		_event = _event_for("end", {})
		_resume = {}
		return false
	var moved := not _same_scene(_reference, target)
	var next_legacy: bool = _product == "trial-ot-s01" and target.get("source") == "OT"
	var next_scene := _load_target_scene(target, false, next_legacy) if moved else _scene
	var proposed_whole:Dictionary={}
	if moved and not next_legacy and not next_scene.is_empty():
		proposed_whole=_choose_whole_upgrade(target,next_scene,enter_cues,native,actual_source_edge)
		# A source picture fault must not retire the current visit or select the default view.
		if proposed_whole.get("status") == "ot_original_picture_blocked":
			_block(proposed_whole.reason)
			_event["picture_failure"] = proposed_whole.picture.duplicate(true)
			return false
		if not proposed_whole.is_empty():
			var alt:=_load_target_scene(target,_whole_view(proposed_whole))
			if not alt.is_empty():next_scene=alt
			else:proposed_whole={}
	if enter_cues:
		_otr_span_visit={}
		_age_visual_resume = {}
		_otr_restored_visual_visit = {}
		_otr_audio_completed={}
		_clear_source_dialogue()
		_source_ui_entry={}
		_reference_audio_entry={}
		_clear_suffix()
		_reference_audio_predecessor={}
		_approx_completed = {}
	# An explicit same-scene/native reposition is not the reviewed fresh-entry path.
	if enter_cues and not moved:
		_approx_visit.erase("normal_G892_zero")
		_tail_ledger=[];_tail_visit_live=false
	if moved and _otv_candidate_live() and _otv_candidate_view!=null and _otv_candidate_view.has_method("finish") and target.get("source")=="OTV" and verified_source_navigation and (_reference.get("step")=="legacy-next" or (_reference.get("scene")=="M09_01" and _reference.get("step")=="host-otv.misaki_next" and _state.get("side",{}).get("OTV",{}).get("movie_returned")==true)):
		var prior:Dictionary=_reference.duplicate(true);prior["epoch"]=_epoch;prior["visit_id"]=_visit_id
		var tail:Dictionary=_otv_candidate_view.finish(prior,str(target.get("scene","")))
		if not tail.is_empty():
			_record_otv_read(int(tail.source_read_bank_index))
	if moved:_otv_candidate_visit={}
	if moved and enter_cues and native.is_empty() and not next_scene.is_empty() and target.get("source")=="OTV" and _otv_candidate_view!=null and _otv_candidate_view.has_method("finish") and not _otv_candidate_view.carry.is_empty() and _otv_candidate_view.carry.get("next_scene")==target.get("scene") and target.get("step")==next_scene.get("entry") and (_otv_source_route or _profile.get("otv_read_bank",{}).get(str(int(_otv_candidate_view.stage_pilot._route[target.scene].source_read_bank_index)),0)!=1):
		var admit:Dictionary={"source":"OTV","scene":target.scene,"entry":next_scene.entry,"normal_source_entry":true,"visual_preview_only":true,"allow_actor_count_projection":true,"movie_boundary_preview":true,"fresh_normal_no_jump":true,"chapter_prompt_absent":true,"exact_donor_ack":false,"epoch":_epoch,"visit_id":str(_visit_counter+1)}
		var next_otv:Dictionary=_otv_candidate_view.apply(next_scene,admit)
		if not next_otv.is_empty():next_scene=next_otv;_otv_candidate_visit=admit
		elif _otv_source_route:
			_block("美咲篇原场演出无法与已完成的前场衔接")
			return false
	if moved and enter_cues and native.is_empty() and not next_scene.is_empty() \
			and target.get("source") == "OTV" and target.get("scene") == "M01_01" and target.get("step") == next_scene.get("entry") \
			and _reference.get("source") == "OTV" and _reference.get("scene") == "S01_14J2" and _reference.get("step") == "host-otv.j2_donor_tail":
		var ack: Dictionary = _state.get("side", {}).get("OTV", {}).get("ack", {})
		if ack.get("epoch") == _epoch and ack.get("target") == "S01_14J2" and ack.get("consumed") == true:
			if _product == "main" and verified_source_navigation and not _replay_active():
				_open_otv_source_route()
			if _otv_candidate_view != null and _otv_candidate_first_read and _otv_candidate_media_check.is_valid() \
					and _otv_candidate_view.bgm_plan.scene_preflight("M01_01", _otv_candidate_media_check):
				var admit: Dictionary = {"source": "OTV", "scene": "M01_01", "entry": next_scene.entry,
					"normal_source_entry": true, "visual_preview_only": _otv_candidate_visual_preview_only,
					"fresh_normal_no_jump": true, "chapter_prompt_absent": true, "exact_donor_ack": true,
					"epoch": _epoch, "visit_id": str(_visit_counter + 1)}
				var alt_otv: Dictionary = _otv_candidate_view.apply(next_scene, admit)
				if not alt_otv.is_empty():
					next_scene = alt_otv
					_otv_candidate_visit = admit
				_otv_candidate_first_read = false
	if enter_cues and not moved and not _whole_upgrade_visit.is_empty():
		# Explicit non-linear reposition is not a fresh source receipt.
		_whole_upgrade_live=false
		_tail_ledger=[];_tail_visit_live=false
	if enter_cues and not moved and _restored_tail_current():
		_tail_ledger = []
		_restored_tail = {}
	if next_scene.is_empty():
		_block(_cues.last_error if not _cues.last_error.is_empty() else _store.last_error)
		return false
	if target.has("step"):
		if not target["step"] is String or _store.step_at(next_scene, target["step"]).is_empty():
			_block(_store.last_error)
			return false
	elif not _has_cursor(target):
		_block("正式后继既不是步骤也不是原机游标。")
		return false

	var previous := _reference.duplicate(true)
	var previous_visit := _visit_id
	var previous_stage_mode := _stage_mode.duplicate(true)
	var eye14a_incoming: Dictionary = {}
	if (_ready and moved and verified_source_navigation and enter_cues and native.is_empty() and not next_legacy
			and _product == "main" and _normal_source_origin_known and not _replay_active()
			and (_tail_visit_live or _restored_tail_current()) and target.get("step") == next_scene.get("entry")
			and _eye14a_script.known_flags(_state.get("ot", {}).get("flags", {}))
			and _store._scene_files.get("OT", {}).get(_eye14a_script.PREVIOUS, {}).get("sha256") == "473aedecf95591c2d0524ac9a117dcbb01bdfc01445d9af24c0e109712c2ab59"):
		eye14a_incoming = _eye14a_script.bind_entry(previous, target, actual_source_edge, _tail_ledger,
			_epoch, previous_visit, str(_visit_counter + 1))
	if moved: _eye14a_entry = eye14a_incoming
	if moved:_cg_source_entry={}
	_scene = next_scene
	_reference = target.duplicate(true)
	if enter_cues and target.has("step"):
		_reference["step"] = next_scene.get("cue_leading", {}).get(target["step"], target["step"])
	if moved or not native.is_empty() or _has_cursor(target):
		_native_cursor = native.duplicate(true) if not native.is_empty() else (target.duplicate(true) if _has_cursor(target) else {})
	if _np_r10:
		_native_cursor = _np_cursor(_reference)
	_entry_pending = moved or _has_cursor(target)
	if moved:
		if _ot_line_sound != null:
			_ot_line_sound.leave_scene(_state)
		_legacy_ot_view = next_legacy
		_visit_counter += 1
		_visit_id = str(_visit_counter)
		var ot_end_state: Dictionary = _state.get("ot", {})
		if not ot_end_state.is_empty():
			var evidence: Dictionary = ot_end_state.get(FlowProductProgress.TRAIL, {})
			ot_end_state.erase(FlowProductProgress.TRAIL)
			if verified_source_navigation and enter_cues and _product == "main" and not _replay_active() 					and native.is_empty() and target.get("step") == next_scene.get("entry"):
				var ending_trail := FlowProductProgress.trail_after_transition(previous, target,
					_epoch, previous_visit, _visit_id, evidence)
				if not ending_trail.is_empty():
					ot_end_state[FlowProductProgress.TRAIL] = ending_trail
		if _ready:
			_otr_chapter_donor.enter(previous,target,actual_source_edge if verified_source_navigation else {},
				_state,_epoch,previous_visit,_visit_id)
			var aya_natural_entry: bool = _normal_source_origin_known and verified_source_navigation and enter_cues \
					and _product == "main" and not _replay_active() and native.is_empty() and target.get("step") == next_scene.get("entry")
			_otr_aya06.note_named_entry(previous, target, actual_source_edge, _state, _epoch, previous_visit, _visit_id, aya_natural_entry)
		_otr_span_visit={}
		_otr_restored_visual_visit = {}
		if (_ready and verified_source_navigation and enter_cues and _product=="main" and not _replay_active()
			and _normal_source_origin_known and target.get("step")==next_scene.get("entry")):
			_otr_restored_visual_visit = _otr_visual_live.fresh_20a_visit(previous,target,native,
				actual_source_edge,_state.get("otr",{}),_epoch,previous_visit,_visit_id)
		if verified_source_navigation and enter_cues and native.is_empty() and _product=="main" and target.get("source")=="OTR" and target.get("step")==next_scene.get("entry"):
			var r:Dictionary=_state.get("otr",{});var accepted:Dictionary=r.get("r_01d",{});var owner:Variant=r.get("owner")
			if owner is String and not owner.is_empty()and accepted.get("epoch")==_epoch and accepted.get("accepted")==true and accepted.get("r_owner")==owner:
				_otr_span_visit={"scene":target.scene,"epoch":_epoch,"visit_id":_visit_id,"source_owner":owner}
		_whole_upgrade_visit=proposed_whole
		_whole_upgrade_live=not proposed_whole.is_empty()
		_whole_upgrade_history=false
		_tail_ledger=[];_tail_visit_live=verified_source_navigation and enter_cues and target.get("step")==next_scene.get("entry") and target.get("source")=="OT" and native.is_empty()
		_restored_tail = {}
		_lighting_visit={"source":"OT","scene":target.get("scene"),"epoch":_epoch,"visit_id":_visit_id,"entry_proven":target.get("step")==next_scene.get("entry")} if _lighting_state_known and target.get("source")=="OT" else {}
		_stage_entry_context = {}
		_stage_mode = {}
		_stage_span_completed = {}
		_cg_span_pending = {}
		_cg_span_receipt = {}
		_cg_source_predecessor = {}
		_stage_span_visit = {"scene": target.get("scene"), "epoch": _epoch, "visit_id": _visit_id} if target.get("source") == "OT" else {}
		_approx_visit = _stage_span_visit.duplicate(true) if _product == "main" else {}
		if _normal_source_origin_known and target.get("source")=="OT" and target.get("step")==next_scene.get("entry") and _state.get("ot",{}).get("flags",{}).get("892") is int and _state.ot.flags["892"]==0:
			_approx_visit["normal_G892_zero"]=true
			_reference_audio_entry={"scene":target.scene,"epoch":_epoch,"visit_id":_visit_id,"mode":"normal"}
			for candidate:Dictionary in next_scene.get("steps",[]):
				if candidate.get("kind")=="line":break
				if candidate.has("source_ui_entry") and UIEntry.action_matches(candidate,target.scene):
					var m:Dictionary=candidate.source_ui_entry
					_source_ui_entry={"schema":"ot-ui-entry-receipt/1","source":"OT","scene":target.scene,"epoch":_epoch,"visit_id":_visit_id,"entry_step":m.entry_step,"first_line":m.first_line}
					break
		_approx_completed = {}
		var flags: Dictionary = _state.get("ot", {}).get("flags", {})
		var parent:Dictionary=_state.get("ot",{}).get("parent",{})
		if verified_source_navigation and native.is_empty() and _product=="main" and _normal_source_origin_known and not _replay_active() and target.get("source")=="OT" and previous.get("source")=="OT" and previous.has("step") and not previous_visit.is_empty() and target.get("step")==next_scene.get("entry") and flags.get("864") is int and flags.get("892") is int and flags["892"]==0 and flags.get("905") is int and flags["905"]==0 and parent.get("source")=="OT" and parent.get("scene")=="main.sob" and parent.get("offset")==1984 and parent.get("epoch")==_epoch and parent.get("stack_frame_id") is String and not parent.stack_frame_id.is_empty():
			_cg_source_entry={"source":"OT","scene":target.scene,"entry_step":target.step,"epoch":_epoch,"visit_id":_visit_id,"G864":flags["864"],"G892":0,"G905":0,"parent_offset":1984}
		if target.get("source") == "OT" and previous.get("source") == "OT" and target.has("step") and previous.has("step") and flags.get("864") is int and flags.get("905") is int:
			_stage_entry_context = {
				"source": "OT", "epoch": _epoch, "visit_id": _visit_id, "previous_visit_id": previous_visit,
				"previous": {"source": previous.source, "scene": previous.scene, "step": previous.step},
				"target": {"source": target.source, "scene": target.scene, "step": target.step},
				"edge_id": edge_id, "flags": {"864": flags["864"], "905": flags["905"]},
				"previous_stage_mode": previous_stage_mode,
			}
		var position := _reference.duplicate(true)
		position["epoch"] = _epoch
		position["visit_id"] = _visit_id
		if not edge_id.is_empty():
			position["edge_id"] = edge_id
		# The verified rejection body reaches R 01E@654 in the native
		# controller. The visible body resumes from the canonical OT 01E.
		const AYA_JOIN := "OTR:s03c_01d2.tob@TOB:4121:canon-OT:s03c_01e.sob"
		if (verified_source_navigation and actual_source_edge.get("step") == AYA_JOIN
				and previous.get("source") == "OTR" and previous.get("scene") == "s03c_01d2.tob"
				and target.get("source") == "OT" and target.get("scene") == "s03c_01e.sob"
				and _state.get("otr", {}).get("shared_01e") == {"source": "OTR", "scene": "s03c_01e.tob", "offset": 654}):
			position["flow_aya_01e"] = AYA_JOIN
		entered.emit(position, snapshot())
		if not previous.is_empty():
			transitioned.emit(previous, position)
	return true


func _record_otv_read(index: int) -> void:
	# _plan_jump commits the incoming host profile only after _seek succeeds.
	# Keep the incoming movie receipt and prior read bits while adding this read.
	var incoming: Dictionary = _state.get("profile", {}).duplicate(true)
	var bank: Dictionary = _profile.get("otv_read_bank", {}).duplicate(true)
	for key: Variant in incoming.get("otv_read_bank", {}):
		if incoming["otv_read_bank"][key] == 1:
			bank[key] = 1
	bank[str(index)] = 1
	incoming["otv_read_bank"] = bank
	_state["profile"] = incoming


func _control_reference() -> Dictionary:
	var result := _reference.duplicate(true)
	if _product=="main" and not _opening_custody_fresh_epoch.is_empty() and _opening_custody_fresh_epoch==_epoch and _visit_id=="1" and result.get("source")=="OT" and result.get("scene")=="s00_00.sob" and not _replay_active():
		result["opening_custody_fresh_main_epoch"]=_epoch
	if not _native_cursor.is_empty():
		result["native_cursor"] = _native_cursor.duplicate(true)
	return result


# Only the actual fresh source entry accepts the alternate visual owner.
func _choose_whole_upgrade(ref:Dictionary,default_scene:Dictionary,enter_cues:bool,native:Dictionary,actual_source_edge:Dictionary={})->Dictionary:
	if not enter_cues or not native.is_empty() or _product!="main" or ref.get("source")!="OT" or not _normal_source_origin_known or _replay_active() or not _lighting_state_known or ref.get("step")!=default_scene.get("entry") or not _whole_upgrade_preflight.is_valid():return {}
	var selected_plan=_cues.whole_plan
	var pin:Dictionary=selected_plan.scene_pin(str(ref.get("scene","")))
	var edge_pin:Dictionary={}
	var opening_receipt:Dictionary={}
	var observed_edge: bool = not actual_source_edge.is_empty() and (_tail_visit_live
		or (_restored_tail_current() and ref.scene in _restored_tail.targets))
	if pin.is_empty() and observed_edge:
		var opening_pin:Dictionary=_cues.opening_plan.scene_pin(str(ref.get("scene","")))
		if not opening_pin.is_empty() and _opening_tail_matches(ref,actual_source_edge,opening_pin):
			selected_plan=_cues.opening_plan;pin=opening_pin
			opening_receipt={"previous":{"source":"OT","scene":_reference.scene,"visit_id":_visit_id},"epoch":_epoch,"tail":_tail_ledger.slice(-4)}
	if pin.is_empty() and observed_edge:
		selected_plan=_cues.inherited_plan
		pin=selected_plan.scene_pin(str(ref.get("scene","")))
		var mode:String="default" if _whole_upgrade_visit.is_empty() else ("alternate_inherited" if _cues.plan_for_marker(_whole_upgrade_visit)==_cues.inherited_plan else "alternate_independent")
		edge_pin=_inherited_tail.match_edge(ref,_reference,actual_source_edge,_tail_ledger,mode,_state.get("ot",{}).get("flags",{}))
		if edge_pin.is_empty():return {}
	if pin.is_empty() or pin.get("entry_step")!=ref.get("step"):return {}
	var flags:Dictionary=_state.get("ot",{}).get("flags",{})
	for key:String in ["905","864","892","914","915","787","788"]:
		if not flags.get(key) is int:return {}
	if flags["905"]!=0 or flags["892"]!=0:return {}
	var disabled_prelude_receipt:Dictionary={}
	if selected_plan==_cues.whole_plan and flags["864"]==0 and pin.get("initial_source_route",{}).has("disabled_prelude_actual_tail"):
		disabled_prelude_receipt=_disabled_prelude_tail_receipt(ref,actual_source_edge,pin)
		if disabled_prelude_receipt.is_empty():return {}
	# Validate the alternate source view before preflight; default view intact.
	var alternate:=_load_target_scene(ref,"opening" if selected_plan==_cues.opening_plan else ("inherited" if selected_plan==_cues.inherited_plan else true))
	if alternate.is_empty():return {}
	var marker:Dictionary=selected_plan.marker(ref.scene,_epoch,str(_visit_counter+1))
	if marker.is_empty():return {}
	var input_pin:Dictionary=pin.duplicate(false)
	# Do not extend overlapping preflight to a restricted destination.
	if selected_plan == _cues.whole_plan and (not _age_enabled or (_age_rating != null \
			and _age_rating.ready and protected_age_reference(ref).is_empty())):
		var pulse := _outgoing_pulse(actual_source_edge)
		if not pulse.is_empty():
			input_pin["outgoing_pulse_ms"] = pulse
	if not edge_pin.is_empty():input_pin["actual_inherited_receipt"]={"edge":edge_pin,"previous":{"source":"OT","scene":_reference.scene,"visit_id":_visit_id},"epoch":_epoch}
	if not opening_receipt.is_empty():input_pin["actual_opening_receipt"]=opening_receipt
	if not disabled_prelude_receipt.is_empty():input_pin["actual_disabled_prelude_receipt"]=disabled_prelude_receipt
	var receipt:Variant=_whole_upgrade_preflight.call(marker.duplicate(true),input_pin,flags.duplicate(true))
	if not receipt is Dictionary:return {}
	if receipt==marker:return marker
	if receipt.get("ok") == false and receipt.get("status") == "ot_original_picture_blocked" and receipt.get("marker") == marker \
			and receipt.get("reason") is String and not receipt.reason.is_empty() and receipt.get("picture") is Dictionary \
			and receipt.picture.get("source") == "OT" and receipt.picture.get("scene") == marker.scene:
		return receipt
	return {}


# Slot restore already validated the original cursor, visit marker and cue revision.
# Require the same line after rebasing and the ordinary source visit receipts.
func saved_line_route(saved: Dictionary, scope: Dictionary) -> Dictionary:
	if (_entry_pending or not _native_cursor.is_empty() or _resume.get("origin") != "step"
			or _event.get("kind") != "line" or _reference != saved.reference or _epoch == saved.epoch
			or _event.get("reference") != _reference or _event.get("visit_id") != _visit_id or _event.get("epoch") != _epoch
			or _event.get("source") != _reference.source or _event.get("scene") != _reference.scene
			or _event.get("step") != _reference.step or _resume.step.id != _reference.step
			or _approx_visit.get("epoch") != _epoch or _approx_visit.get("visit_id") != _visit_id
			or _approx_visit.get("scene") != _reference.scene or _approx_visit.get("normal_G892_zero") != true):
		return {}
	var step := _store.step_at(_scene, _reference.step)
	var pc := int(step.get("origin", {}).get("site", {}).get("source_address", -1))
	# A choice edge belongs to the entire visit. Its row, return PC,
	# acceptance flags and recorded choice are still verified in full.
	var saved_choice: bool = _reference.scene in ["s01_08e1.sob", "s01_08e2.sob"]
	var pin := _saved_source_route(saved, scope, false, saved_choice)
	return {} if pin.is_empty() or pc < 0 else {"pin":pin, "source_pc":pc}


# Some original replacement plans retain a legacy display command. It
# releases the renderer; later dialogue must retain the resulting static
# pages. Accept only a command explicitly retained in the pinned program.
func saved_residual_route(saved: Dictionary) -> Dictionary:
	if not _whole_upgrade_history or _reference.get("source") != "OT" or _event.get("kind") != "line":
		return {}
	var route := saved_line_route(saved, {"source":"OT","scene":_reference.scene,"visit_id":_visit_id})
	if route.is_empty() and _cues.plan_for_marker(_whole_upgrade_visit) == _cues.whole_plan:
		if (not _whole_upgrade_live or not _normal_source_origin_known or not _lighting_state_known
				or _entry_pending or not _native_cursor.is_empty() or _resume.get("origin") != "step"
				or _event.get("reference") != _reference or _event.get("visit_id") != _visit_id
				or _event.get("epoch") != _epoch or _resume.step.id != _reference.step
				or saved.get("reference") != _reference or saved.get("visit_id") != _visit_id or saved.epoch == _epoch
				or not _cues.whole_plan.valid_marker(_whole_upgrade_visit, _reference, _epoch, _visit_id)):
			return {}
		var pin: Dictionary = _cues.whole_plan.scene_pin(_reference.scene).duplicate(false)
		var tail: Dictionary = pin.get("initial_source_route",{}).get("disabled_prelude_actual_tail",{})
		if not tail.is_empty() and not _bind_saved_optional_edge(saved,pin,tail):
			return {}
		var source := _store.step_at(_scene, _reference.step)
		var pc := int(source.get("origin",{}).get("site",{}).get("source_address",-1))
		if source.get("kind") != "line" or pc < 0:
			return {}
		route = {"pin":pin,"source_pc":pc}
	if route.is_empty():
		return {}
	var previous := {}
	for item: Dictionary in _scene.steps:
		if item.id == _reference.step:
			if previous.get("id") not in route.pin.get("alternate_legacy_residual_ids",[]):
				return {}
			var args: Dictionary = previous.get("args",{})
			match previous.get("command"):
				"stage.fade":
					var phases: Array = args.get("phase_ms",[])
					if previous.get("wait") != "none" or args.get("mode") != "black_pulse" or phases.size() != 2 or phases[0] <= 0 or phases[1] <= 0:
						return {}
					route["pulse"] = phases
				"stage.sprite_remove":
					if args.get("duration_ms",0) != 0 or not args.get("all") is bool:
						return {}
					if not args.all:
						var slot: Variant = args.get("slot")
						if not (slot is int or slot is float) or not is_finite(float(slot)) or slot != int(slot) or slot < 0 or slot >= 6:
							return {}
				"stage.sprite_show":
					if args.get("operation") != "chr_add" or args.get("duration_ms",0) != 0 or not previous.get("media") is Dictionary:
						return {}
				_:
					return {}
			route["residual"] = previous
			return route
		var cmd: String = item.get("command","")
		if cmd.begins_with("stage.") or cmd.begins_with("background.") or cmd.begins_with("transition.") or cmd.begins_with("ot.stage"):
			previous = item
	return {}


func resume_saved_stage_line(accept_pages: Callable, route: Dictionary) -> bool:
	if not accept_pages.call(_whole_upgrade_visit, _event, _state.ot.flags, route):
		return false
	_whole_upgrade_live = true
	return true


func resume_dialogue_log_line(saved_runtime: Dictionary, resume_stage: Callable) -> void:
	resume_bookmarked_line(saved_runtime, resume_stage)


func resume_bookmarked_line(saved_runtime: Dictionary, resume_stage: Callable, from_chapter_card := false) -> void:
	if (_event.get("kind") != "line" or not _whole_upgrade_history
			or saved_runtime.get("whole_upgrade_live") != true
			or not _cues.plan_for_marker(_whole_upgrade_visit).valid_marker(_whole_upgrade_visit, _reference, _epoch, _visit_id)):
		return
	if resume_stage.call(_whole_upgrade_visit, _event) or (from_chapter_card and _resume_saved_card_prelude(saved_runtime)):
		_whole_upgrade_live = true


func resume_bookmarked_prelude(saved: Dictionary) -> void:
	if (_event.get("kind") != "line" or not _whole_upgrade_history
			or saved.get("whole_upgrade_live") != true or saved.reference != _reference
			or not _cues.plan_for_marker(_whole_upgrade_visit).valid_marker(_whole_upgrade_visit, _reference, _epoch, _visit_id)):
		return
	if _resume_saved_card_prelude(saved):
		_whole_upgrade_live = true


func _resume_saved_opening_head(saved: Dictionary) -> bool:
	if (_reference.scene != OT_SECOND_SCENE or _cues.plan_for_marker(_whole_upgrade_visit) != _cues.opening_plan
			or _entry_pending or not _native_cursor.is_empty() or _resume.get("origin") != "step"
			or not _normal_source_origin_known or not _lighting_state_known or not _whole_upgrade_preflight.is_valid()
			or saved.reference != _reference or saved.visit_id != _visit_id or saved.epoch == _epoch):
		return false
	var pc: Variant = _resume.step.get("origin", {}).get("site", {}).get("source_address")
	if (_reference.step != "line-10" or pc != 1008) and (_reference.step != "line-14" or pc != 1148):
		return false
	var flags: Dictionary = _state.get("ot", {}).get("flags", {})
	# The optional original fade and wait were skipped on this path.
	# The next enabled operation is @1240, after both white dialogue lines.
	if flags.get("864") != 0 or flags.get("905") != 0 or flags.get("892") != 0:
		return false
	var scope := {"source":"OT", "scene":OT_SECOND_SCENE, "visit_id":_visit_id}
	var proof := _saved_source_route(saved, scope, false)
	if not proof.has("saved_opening_entry"):
		return false
	proof.saved_opening_entry = proof.saved_opening_entry.merged({"epoch":_epoch}, true)
	return _whole_upgrade_preflight.call(_whole_upgrade_visit, proof, flags) == _whole_upgrade_visit


func _resume_saved_card_prelude(saved: Dictionary) -> bool:
	if _resume_saved_opening_head(saved) or _resume_saved_optional_prelude(saved):
		return true
	if (_cues.plan_for_marker(_whole_upgrade_visit) != _cues.inherited_plan
			or _entry_pending or not _native_cursor.is_empty() or _resume.get("origin") != "step"
			or not _normal_source_origin_known or not _lighting_state_known or not _whole_upgrade_preflight.is_valid()
			or saved.reference != _reference or saved.visit_id != _visit_id or saved.epoch == _epoch):
		return false
	var flags: Dictionary = _state.get("ot", {}).get("flags", {})
	if flags.get("864") != 0 or flags.get("905") != 0 or flags.get("892") != 0:
		return false
	var entry := _saved_source_route(saved, {}, false, true)
	if not entry.has("saved_inherited_entry"):
		return false
	var prior_visit: String = entry.saved_inherited_entry.previous.visit_id
	if not prior_visit.is_valid_int() or int(prior_visit) + 1 != int(_visit_id):
		return false
	# Some scenes contain more than one line after the two disabled
	# calls. The verified source row must still precede the first enabled cue.
	var pc: Variant = _resume.step.get("origin", {}).get("site", {}).get("source_address")
	var prefix: Array = entry.initial_source_route.get("first_original_source_operations", [])
	var step := _store.step_at(_scene, _reference.step)
	if (step.get("kind") != "line" or step.get("origin", {}).get("site", {}).get("source_address") != pc
			or not (pc is int or pc is float) or pc < 0 or prefix.size() < 3):
		return false
	for i in 2:
		var gates: Array = prefix[i].args.get("source_gates", [])
		if (gates.size() != 2 or gates[0].get("flag") != 905 or gates[0].get("equals") != 0
				or gates[1].get("flag") != 864 or gates[1].get("not_equals") != 0 or prefix[i].origin_site.offset >= pc):
			return false
	if prefix[2].origin_site.offset <= pc:
		return false
	entry.saved_inherited_entry = entry.saved_inherited_entry.merged({"epoch":_epoch}, true)
	return _whole_upgrade_preflight.call(_whole_upgrade_visit, entry, flags) == _whole_upgrade_visit


func _saved_card_choice_matches(bookmark: Dictionary, step: Dictionary, row: Dictionary, edge: Dictionary) -> bool:
	if (bookmark.reference.scene not in ["s01_08e1.sob", "s01_08e2.sob"] or step.get("resolver") != "ot.plan_choice"
			or step.get("id") != "native-choice-54664"):
		return false
	var ot: Dictionary = bookmark.state.ot
	var previous: Dictionary = ot.get("last_choice", {})
	if (previous.get("epoch") != bookmark.epoch or previous.get("visit_id") != bookmark.stage_entry_context.previous_visit_id
			or previous.get("scene") != row.previous_scene or previous.get("step") != step.id
			or previous.get("row") != edge.actual_choice_row or previous.get("h1") != edge.original_H1_site
			or previous.get("ret") != edge.actual_choice_ret_pc):
		return false
	var history_count: Variant = ot.flags.get("808")
	if not history_count is int or history_count <= 0:
		return false
	var history_key := "807" if history_count == 1 else "807:%d" % (history_count - 1)
	var acceptance: Dictionary = row.actual_source_edge_condition
	return ot.flags.get("913") == acceptance.G913_after_accept and ot.flags.get(history_key) == acceptance.G807_history_value


# A chapter card can save a line before the first enabled source transition.
# The frozen preceding pages must still pass the same presentation preflight.
func _resume_saved_optional_prelude(saved_runtime: Dictionary) -> bool:
	if (_cues.plan_for_marker(_whole_upgrade_visit) != _cues.whole_plan
			or _reference.scene not in OPTIONAL_INITIAL_TAIL_TARGETS or _entry_pending
			or not _native_cursor.is_empty() or _resume.get("origin") != "step"
			or not _normal_source_origin_known or not _lighting_state_known or not _whole_upgrade_preflight.is_valid()):
		return false
	var flags: Dictionary = _state.get("ot", {}).get("flags", {})
	if flags.get("864") != 0 or flags.get("905") != 0 or flags.get("892") != 0:
		return false
	var pin: Dictionary = _cues.whole_plan.scene_pin(_reference.scene).duplicate(false)
	var route: Dictionary = pin.get("initial_source_route", {})
	var tail: Dictionary = route.get("disabled_prelude_actual_tail", {})
	var pc: Variant = _resume.get("step", {}).get("origin", {}).get("site", {}).get("source_address")
	var seed: Variant = route.get("seed", {}).get("origin_site", {}).get("offset")
	if (tail.get("mode") != "exact_disabled_optional_G864_prelude"
			or not (pc is int or pc is float) or not (seed is int or seed is float) or pc < 0 or pc >= seed):
		return false
	if not _bind_saved_optional_edge(saved_runtime, pin, tail):
		return false
	return _whole_upgrade_preflight.call(_whole_upgrade_visit, pin, flags) == _whole_upgrade_visit


func _bind_saved_optional_edge(saved_runtime: Dictionary, pin: Dictionary, tail: Dictionary) -> bool:
	var ctx: Dictionary = _stage_entry_context
	var previous: Dictionary = ctx.get("previous", {})
	var previous_visit: String = ctx.get("previous_visit_id", "")
	var target: Dictionary = ctx.get("target", {})
	if (saved_runtime.get("reference") != _reference or ctx.get("epoch") != _epoch or ctx.get("visit_id") != _visit_id
			or ctx.get("source") != "OT" or ctx.get("flags") != {"864":0, "905":0}
			or not previous_visit.is_valid_int() or int(previous_visit) + 1 != int(_visit_id)
			or previous != {"source":"OT", "scene":tail.get("previous_scene"), "step":tail.get("actual_outgoing_step")}
			or target != {"source":"OT", "scene":_reference.scene, "step":pin.get("entry_step")}
			or ctx.get("edge_id") != tail.get("runtime_edge_id") or ctx.get("previous_stage_mode") != {}):
		return false
	var prior_pin: Dictionary = _store._scene_files.get("OT", {}).get(previous.scene, {})
	if not prior_pin.get("file") is String or prior_pin.get("sha256") != tail.get("actual_previous_scene_sha256"):
		return false
	if FastArchive.get_sha256(_store._pack_root.path_join(prior_pin.file)) != prior_pin.sha256:
		return false
	var prior: Dictionary = _store.load_scene("OT", previous.scene)
	var jump: Dictionary = _store.step_at(prior, previous.step)
	if jump.get("kind") != "jump" or _store.next_reference(prior, jump.id) != target:
		return false
	pin["actual_disabled_prelude_receipt"] = {"epoch":_epoch, "contract":tail,
		"previous":{"source":"OT", "scene":previous.scene, "visit_id":previous_visit}}
	return true


func _observe_restored_line_tail() -> void:
	if (_product != "main" or _reference.get("source") != "OT" or _legacy_ot_view
			or not _normal_source_origin_known or not _lighting_state_known or _replay_active()
			or _entry_pending or not _native_cursor.is_empty() or _event.get("kind") != "line"
			or _event.get("reference") != _reference or _event.get("visit_id") != _visit_id
			or _resume.get("origin") != "step" or _resume.get("step", {}).get("id") != _reference.get("step")
			or _approx_visit.get("epoch") != _epoch or _approx_visit.get("visit_id") != _visit_id
			or _approx_visit.get("scene") != _reference.get("scene")):
		return
	var targets: Array[String] = []
	# All restore entry points start with an empty ledger. No inherited
	# actions are authorized until this visit completes the real source
	# tail and traverses the pinned outgoing edge.
	if _reference.scene == "s01_01a.sob":
		targets.append(OT_SECOND_SCENE)
	for target: String in _inherited_tail.rows:
		for edge: Dictionary in _inherited_tail.rows[target]:
			if edge.previous_scene == _reference.scene:
				targets.append(target)
				break
	if _reference.scene == _eye14a_script.PREVIOUS:
		targets.append(_eye14a_script.SCENE)
	var current:=FastRoute.version(_cues)
	for scene: String in OPTIONAL_INITIAL_TAIL_TARGETS:
		if current and FastRoute.PREDECESSORS.has(scene):
			if FastRoute.PREDECESSORS[scene]==_reference.scene:
				targets.append(scene)
			continue
		var route: Dictionary = _cues.whole_plan.scene_pin(scene).get("initial_source_route", {})
		var tail: Dictionary = route.get("disabled_prelude_actual_tail", {})
		if tail.get("previous_scene") == _reference.scene:
			targets.append(scene)
	if not targets.is_empty():
		# The restored line starts an empty observation window. Only the real
		# presenter completions from this epoch may establish the remaining tail.
		_restored_tail = {"epoch": _epoch, "visit_id": _visit_id, "scene": _reference.scene, "targets": targets}


func _restored_tail_current() -> bool:
	return (not _restored_tail.is_empty() and _restored_tail.get("epoch") == _epoch
		and _restored_tail.get("visit_id") == _visit_id and _reference.get("source") == "OT"
		and _restored_tail.get("scene") == _reference.get("scene"))


# Only the three source-proven optional initial fade/wait intervals.
func _disabled_prelude_tail_receipt(ref:Dictionary,edge:Dictionary,pin:Dictionary)->Dictionary:
	if _reference.get("source") != "OT" or ref.get("source") != "OT" or ref.get("scene") not in OPTIONAL_INITIAL_TAIL_TARGETS:
		return {}
	if not _tail_visit_live and (not _restored_tail_current() or ref.scene not in _restored_tail.targets):
		return {}
	var c:Dictionary=pin.get("initial_source_route",{}).get("disabled_prelude_actual_tail",{})
	if c.get("mode")!="exact_disabled_optional_G864_prelude" or c.get("require_actual_G864")!=0 or c.get("require_actual_G905")!=0 or c.get("previous_scene")!=_reference.get("scene"):return {}
	# Current loaded predecessor must still be the exact immutable baseline
	# pinned by the source tail contract, not a similarly named scene.
	var prior_pin:Dictionary=_store._scene_files.get("OT",{}).get(str(_reference.get("scene","")),{})
	var prior_sha:Variant=c.get("actual_previous_scene_sha256")
	if not prior_sha is String or prior_sha.length()!=64 or not prior_sha.is_valid_hex_number(false) or prior_pin.get("sha256")!=prior_sha or not prior_pin.get("file") is String or FastArchive.get_sha256(_store._pack_root.path_join(prior_pin.file))!=prior_sha:return {}
	if edge.get("kind")!="jump" or edge.get("step")!=_reference.get("step") or edge.get("step")!=c.get("actual_outgoing_step") or edge.get("edge_id")!=c.get("runtime_edge_id") or edge.get("edge_id")!="":return {}
	var mode:String="default" if _whole_upgrade_visit.is_empty() else ("alternate_independent" if _cues.plan_for_marker(_whole_upgrade_visit)==_cues.whole_plan else "unproved")
	if mode not in c.get("allowed_previous_modes",[]):return {}
	var required:Variant=c.get("required_actual_tail_pins")
	if not required is Array or required.size() not in [5,6] or _tail_ledger.size()<required.size():return {}
	var actual:Array=_tail_ledger.slice(-required.size())
	for i:int in required.size():
		var a:Dictionary=actual[i];var b:Dictionary=required[i]
		if b.get("required_status")!="ot_stage_approx_complete" or a.get("status")!="ot_stage_approx_complete" or a.get("id")!=b.get("id") or a.get("pc")!=b.get("pc") or a.get("callee")!=b.get("callee") or a.get("flags",{}).get("905")!=0:return {}
	return {"epoch":_epoch,"previous":{"source":"OT","scene":_reference.scene,"visit_id":_visit_id},"source_edge":edge.duplicate(true),"tail":actual,"contract":c.duplicate(true)}


func _whole_view(marker:Dictionary)->Variant:
	if marker.is_empty():return false
	var p=_cues.plan_for_marker(marker)
	return "opening" if p==_cues.opening_plan else ("inherited" if p==_cues.inherited_plan else true)

func _opening_tail_matches(ref:Dictionary,edge:Dictionary,pin:Dictionary)->bool:
	if _reference.get("source")!="OT" or _reference.get("scene")!="s01_01a.sob" or ref.get("scene")!="s01_02a.sob" or not _whole_upgrade_visit.is_empty() or _tail_ledger.size()<4:return false
	var evidence:Dictionary=pin.get("initial_source_route",{}).get("typed_predecessor_bridge_evidence",{})
	var tail:Dictionary=evidence.get("predecessor_exact_source_tail",{})
	if edge.get("step")!=tail.get("anchor") or edge.get("step")!=_reference.get("step") or edge.get("kind")!="jump" or edge.get("edge_id")!="":return false
	var rows:Variant=tail.get("actions")
	if not rows is Array or rows.size()!=4:return false
	var actual:Array=_tail_ledger.slice(-4)
	for i:int in 4:
		var a:Dictionary=actual[i];var r:Dictionary=rows[i]
		if a.id!=r.id or a.status!="original_visual_applied" or a.args!=r.args or a.origin.get("site")!=r.origin.site or a.wait!=r.wait:return false
	return true

func _snapshot_uses_pre_r17(bookmark: Dictionary, ref: Dictionary) -> bool:
	if ref.get("source") != "OT" or bookmark.has("normal_source_history_v1"):
		return false
	if bookmark.get("product_id") == "trial-ot-s01":
		return true
	if _build16_classroom_start(bookmark, ref):
		return true
	var previous := _load_target_scene(ref, false, true)
	return not previous.is_empty() and bookmark.get("cue_revision") == previous.get("cue_revision")


func _build16_classroom_start(bookmark: Dictionary, ref: Dictionary) -> bool:
	# These historical entry/first-line bookmarks predate both cue revisions
	# and the G914/G915 fields. Keep them on the shipped legacy scene view.
	if ref.get("source") != "OT" or ref.get("scene") != "s01_02a.sob" \
			or ref != bookmark.get("reference") or bookmark.get("product_id") != "main" \
			or bookmark.get("visit_id") != "3" or bookmark.get("visit_counter") != 3:
		return false
	if bookmark.has("cue_revision") or bookmark.has("reference_audio_mode") \
			or bookmark.has("whole_upgrade_visit_v1") or bookmark.has("approx_visit_v1") \
			or not bookmark.get("native_cursor", {}).is_empty() or not bookmark.get("stack", []).is_empty():
		return false
	var ot: Variant = bookmark.get("state", {}).get("ot")
	if not ot is Dictionary:
		return false
	var parent: Variant = ot.get("parent")
	if not parent is Dictionary or parent.get("source") != "OT" or parent.get("scene") != "main.sob" \
			or parent.get("offset") != 1984 or parent.get("epoch") != bookmark.get("epoch"):
		return false
	var flags: Variant = ot.get("flags")
	if not flags is Dictionary or flags.has("914") or flags.has("915"):
		return false
	for name: String in ["864", "892", "905"]:
		if not flags.get(name) is int or flags[name] != 0:
			return false
	var event: Dictionary = bookmark.get("event", {})
	var resume: Dictionary = bookmark.get("resume", {})
	match ref.get("step"):
		"g08:ot_s01_02a:bg[0]":
			return bookmark.get("entry_pending") == true and event.is_empty() and resume.is_empty()
		"line-10":
			return bookmark.get("entry_pending") == false and event.get("kind") == "line" \
				and resume.get("origin") == "step" and resume.get("step", {}).get("id") == "line-10"
	return false


func _load_target_scene(ref: Dictionary, whole: Variant = false, legacy_ot := false, np_revision: Variant = null, review:=false, consume:=false) -> Dictionary:
	if not ref.get("source") is String or not ref.get("scene") is String:
		return {}
	if ref["source"] == "NP":
		var revision := NP_R10_SHA if np_revision == null and _np_r10 else str(np_revision) if np_revision != null else ""
		if not revision.is_empty():
			return _store.load_scene(ref["source"], ref["scene"], revision)
	if (review or consume) and not legacy_ot:
		var reused:=_same_view(ref,whole,consume)
		if not reused.is_empty():return reused
	var scene := _store.load_scene(ref["source"], ref["scene"])
	if scene.is_empty():
		return scene
	if ref["source"] == "OTR" and ref["scene"] == "s03_24.tob" and is_instance_valid(_ot_host):
		var original_projection: Dictionary = _ot_host.r24_projection(scene)
		if not original_projection.is_empty():
			return original_projection
	if legacy_ot and ref["source"] == "OT":
		return _pre_r17_cues.apply(scene)
	var addition := {}
	if ref.source == "OT":
		addition = Manuscript.supplement(ref.scene, _store._scene_files.OT[ref.scene].sha256)
		if not Manuscript.last_error.is_empty():
			_store.last_error = Manuscript.last_error
			return {}
	var projection:Dictionary={}
	if ref.source in ["OT","OTR"]:
		var known:Dictionary=_store._scene_files.get(ref.source,{}).get(ref.scene,{})
		projection=FastRoute.lookup(_cues,scene,known.get("sha256",""),whole,addition)
	if projection.is_empty():
		projection=_cues.apply(scene,whole,addition)
		if review and not legacy_ot and ref.source in ["OTA","OTV","OTR"]:
			_retain_side(ref,whole,scene,projection)
	else:
		_cues.last_error=""
		if review:_retain_view(ref,whole,projection)
	if projection.is_empty() and not _cues.last_error.is_empty():
		_store.last_error = _cues.last_error
	if Refusal.owns(ref):
		projection = Refusal.project(projection, DataPaths.root())
		if projection.is_empty():
			_store.last_error = "亚衣拒绝支的原始指令、演出资源或剧本无法核对。"
	return projection


func _same_scene(a: Dictionary, b: Dictionary) -> bool:
	return not a.is_empty() and a.get("source") == b.get("source") and a.get("scene") == b.get("scene")


func _has_cursor(ref: Dictionary) -> bool:
	var site: Variant = ref.get("site")
	return ref.get("coordinate") is String and (site is int or (site is float and site == floorf(site))) and site >= 0


func _host_name(owner: Object) -> String:
	if not is_instance_valid(owner):
		return ""
	return "ot" if owner == _ot_host else "side"


func _owner_for(name: String) -> Object:
	match name:
		"ot":
			return _ot_host
		"side":
			return _side_host
	return null


func _valid_continuation(continuation: Dictionary) -> bool:
	var owner: Variant = continuation.get("owner")
	if not owner is String or continuation.get("origin") not in ["step", "before", "after", "enter", "before_line"]:
		return false
	return owner.is_empty() or is_instance_valid(_owner_for(owner))


func _offer_source_line(plan: Dictionary, step: Dictionary, origin: String, owner: Object) -> void:
	if origin != "before" or owner != _ot_host or not plan.get("line") is Dictionary:
		_block("宿主正文没有明确的原位等待。")
		return
	var line: Dictionary = plan["line"]
	var native := _source_line_location(line)
	if native.is_empty():
		_block("宿主正文缺少原场或原指令坐标。")
		return
	var next := _event_for("line", line)
	var reference := _source_line_reference(_reference, native)
	next["reference"] = reference
	next["step"] = reference["step"]
	next["native_reference"] = native
	var continuation := {
		"step": step.duplicate(true), "origin": "before_line", "owner": _host_name(owner),
		"anchor": _reference.duplicate(true),
	}
	if not _validate_source_line(_reference, step, plan.get("state", _state), next, continuation):
		_block("宿主正文未通过原位窗口核对。")
		return
	Manuscript.apply_line(next, Manuscript.lookup(reference))
	_adopt_state(plan)
	_event = next
	_resume = continuation


func _validate_source_line(anchor: Dictionary, step: Dictionary, state: Dictionary, event: Dictionary,
		continuation: Dictionary) -> bool:
	if not is_instance_valid(_ot_host) or not _ot_host.has_method("valid_synthetic_line"):
		return false
	var native := _source_line_location(event)
	if native.is_empty() or step.get("kind") != "line" or event.get("kind") != "line" \
			or continuation.get("owner") != "ot" or event.get("native_reference") != native \
			or event.has("voice") or event.has("voice_request"):
		return false
	var reference := _source_line_reference(anchor, native)
	if event.get("reference") != reference or event.get("step") != reference["step"]:
		return false
	return _ot_host.call("valid_synthetic_line", anchor, state, event) == true


func _source_line_location(line: Dictionary) -> Dictionary:
	var source: Variant = line.get("synthetic_source")
	var scene: Variant = line.get("synthetic_scene")
	var site: Variant = line.get("synthetic_site")
	if not source is String or source.is_empty() or not scene is String or scene.is_empty() \
			or not site is int or site < 0:
		return {}
	return {"source": source, "scene": scene, "coordinate": "TOB_FILE", "site": site}


func _source_line_reference(anchor: Dictionary, native: Dictionary) -> Dictionary:
	return {"source": anchor["source"], "scene": anchor["scene"],
		"step": "native-line:%s:%s@%s:%d" % [native["source"], native["scene"], native["coordinate"], native["site"]]}


func _event_for(kind: String, values: Dictionary) -> Dictionary:
	return _stamp_event(kind, values.duplicate(true))


func _stamp_event(kind: String, result: Dictionary) -> Dictionary:
	result["kind"] = kind
	result["source"] = _reference.get("source", "")
	result["scene"] = _reference.get("scene", "")
	result["step"] = _reference.get("step", "")
	result["reference"] = _reference.duplicate(true)
	result["epoch"] = _epoch
	result["visit_id"] = _visit_id
	if not _native_cursor.is_empty():
		result["native_cursor"] = _native_cursor.duplicate(true)
	if _scene.has("cue_revision"):
		result["cue_revision"] = _scene["cue_revision"]
	if _np_r10 and result["source"] == "NP":
		result["np_r10_sha256"] = NP_R10_SHA
	return result


func _block(reason: String) -> Dictionary:
	_resume = {}
	_event = _event_for("blocked", {"reason": reason})
	return current()

func otr_source_state_write_receipts()->Array:
	return _otr_state_write_receipts.duplicate(true)

func _otr_source_write_seen(receipt: Dictionary) -> bool:
	return _otr_state_write_receipts.any(func(saved: Dictionary) -> bool:
		return int(saved.get("source_pc", -1)) == int(receipt.source_pc) \
			and saved.get("source_index") == receipt.source_index and saved.get("after") == receipt.after \
			and saved.get("epoch") == receipt.epoch and saved.get("visit_id") == receipt.visit_id \
			and saved.get("source_owner") == receipt.source_owner)


func _apply_aya_gallery_words(action: Dictionary, receipt: Dictionary) -> void:
	if _product != "main" or _replay_active() or _reference.get("source") != "OTR":
		return
	var route: Dictionary = _state.get("otr", {})
	var accepted: Dictionary = route.get("r_01d", {})
	var owner: Variant = route.get("owner")
	if not owner is String or owner.is_empty() or not route.get("flags") is Dictionary \
			or accepted.get("epoch") != _epoch or accepted.get("accepted") != true or accepted.get("r_owner") != owner:
		return
	for write: Dictionary in _otr_visual_live.confirmed_aya_gallery_words(action, receipt):
		if write.epoch != _epoch or write.visit_id != _visit_id or write.source_owner != owner:
			continue
		var flag := str(int(write.source_index))
		var previous: Variant = route.flags.get(flag)
		var gallery_receipt := {"id": action.id, "source_pc": write.source_pc, "source_index": write.source_index,
			"before": previous, "after": write.value, "epoch": _epoch, "visit_id": _visit_id,
			"source_owner": owner, "persistent_profile": false}
		if _otr_source_write_seen(gallery_receipt):
			continue
		route.flags[flag] = int(write.value)
		_otr_state_write_receipts.append(gallery_receipt)


func restored_aya_saved_cg(ref: Dictionary) -> Dictionary:
	if (_product!="main" or _replay_active() or _event.get("kind")!="line"
		or ref.get("source")!="OTR" or ref.get("scene")!=_reference.get("scene")
		or ref.get("step")!=_reference.get("step") or ref.get("epoch")!=_epoch or ref.get("visit_id")!=_visit_id):
		return {}
	var context := _otr_visual_visit()
	var candidate: Dictionary = _otr_visual_live.restored_cg_front(ref,context)
	if candidate.is_empty():
		return {}
	return candidate


func restored_aya_native_front() -> Dictionary:
	if _product != "main" or _replay_active() or _event.get("kind") != "line" \
			or _event.get("scene") != _reference.get("scene") or _event.get("step") != _reference.get("step"):
		return {}
	var visit := _otr_visual_visit()
	if visit.get("epoch") != _epoch or visit.get("visit_id") != _visit_id:
		return {}
	return _otr_visual_live.route_opening_for_restore(_reference, visit)


func historical_06c_completed_front() -> Dictionary:
	if (_event.get("kind") != "line" or _event.get("step") != "line-2"
			or _reference.get("scene") != "s03c_06c.tob" or _reference.get("source") != "OTR"):
		return {}
	var context := _otr_visual_visit()
	if (context.get("historical_06c") != true or context.get("scene") != _reference.scene
			or context.get("epoch") != _epoch or context.get("visit_id") != _visit_id):
		return {}
	var pinned: Dictionary = _otr_visual_live.completed_06c_front()
	if pinned.is_empty():
		return {}
	return {"context":context.merged({"source":"OTR","actual_source_owner":true,"actual_source_cursor":true},true),"proof":pinned}

func prepare_guide_route(atlas, guide, hero: String, previous: Dictionary) -> Dictionary:
	var job := guide_route_request(atlas, guide, hero, previous)
	return job.run.call(null) if job.ok else job


func guide_route_request(atlas, guide, hero: String, previous: Dictionary) -> Dictionary:
	if atlas == null or guide == null or not atlas._entry_nodes.has(hero) or _replay_active() \
			or not _prepare_cleared_chapters():
		return {"ok":false,"message":"当前无法核对攻略入口。"}
	var node: String = atlas._entry_nodes[hero]
	if _age_enabled and (_age_rating == null or not _age_rating.ready or _age_rating.chapter_locked(node)):
		return {"ok":false,"message":"全年龄模式下无法进入此章。"}
	var current_profile := profile()
	var ticket: Dictionary = _cleared_chapters.selection(node,_store,current_profile)
	var runner:=preload("res://fast/shelf.gd").obtain("res://formal/flow_guide_run.gd")
	if runner==null:return {"ok":false,"message":"当前无法核对攻略入口。"}
	var job: Dictionary = runner.new().prepare(atlas, guide, hero, current_profile, ticket, previous)
	if job.ok:
		job["profile"] = current_profile
	return job

# Only a real OT jump/dispatch after the last dialogue can carry this
# overlay. Inspect the executing view, including any native suppression.
func _outgoing_pulse(edge: Dictionary) -> Array:
	if _reference.get("source") != "OT" or edge.get("kind") not in ["jump","dispatch"] \
			or edge.get("step") != _reference.get("step") or _scene.get("scene") != _reference.get("scene"):
		return []
	var steps: Array = _scene.steps
	if steps.size() < 3 or steps[-1].id != edge.step or steps[-1].kind != edge.kind:
		return []
	# Original visual and audio cues may follow the final line before H1.
	# They keep their own guards and run normally before this check.
	var index := steps.size() - 2
	while index > 0 and steps[index].get("verified_source_cue") == true and steps[index].kind == "action":
		index -= 1
	if index < 1 or steps[index].kind != "line":
		return []
	index -= 1
	while index > 0 and steps[index].get("verified_source_cue") == true and steps[index].kind == "action":
		index -= 1
	var fade: Dictionary = steps[index]
	if fade.get("command") != "stage.fade" or fade.get("wait") != "none" \
			or fade.has(SessionCues.SPAN_SKIP) or fade.has(SessionCues.CONDITIONAL_SKIP) or fade.has(SessionCues.LEGACY_SKIP):
		return []
	var args: Dictionary = fade.get("args",{})
	var phases: Array = args.get("phase_ms",[])
	if args.get("mode") != "black_pulse" or args.get("direction") != "out" or phases.size() != 2 \
			or phases[0] <= 0 or phases[1] <= 0 or phases[0] + phases[1] != args.get("duration_ms"):
		return []
	return phases.duplicate()

# The pinned hosts reject most steps based solely on the reference and
# command. Allocate the full isolated state only after routing.
# All ambiguous input and every actual handler use the original call path.
const _MENU_LINES:={"s01_12b.sob":"line-534","s01_13b.sob":"line-694"}
const _CROSSOVER_SCENES:=["s03_23a.sob","s03_23a.tob","s03_24.tob","s03c_01d.sob","s03c_01d2.tob","s03c_04b.sob"]

func _skip_empty_hook(host: Object, method: StringName, ref: Dictionary, step: Dictionary) -> bool:
	if method != &"before_step" and method != &"after_line" and method != &"resolve":
		return false
	var source: Variant = ref.get("source")
	var scene: Variant = ref.get("scene")
	var id: Variant = step.get("id")
	if not source is String or not scene is String or scene.is_empty() or not id is String or id.is_empty():
		return false
	var program: Script = host.get_script()
	if program == null:
		return false
	if method == &"resolve":
		# The R coda owns specific sprite commands. Keep all crossover
		# scenes, jumps, named resolvers and custom hosts on the full path.
		if source != "OT" or scene in _CROSSOVER_SCENES or step.get("kind") != "action" \
				or ref.get("step") != id or step.has("resolver"):
			return false
		var command: Variant = step.get("command")
		if not command is String or not (command.begins_with("stage.") or command.begins_with("audio.") \
				or command == "ot.stage_approx" or command == "ot.stage_entry"):
			return false
		return (host == _side_host and program.resource_path == SIDE_HOST_PATH) or \
				(host == _ot_host and program.resource_path in [OT_HOST_PATH, OT_OPENING_HOST_PATH])
	if host == _side_host and program.resource_path == SIDE_HOST_PATH:
		if source == "OTA":
			# Compiled scenes have no legacy pre-step hooks. Keep the
			# gallery and original route 13 choice, and every read receipt.
			return method == &"before_step" and OTACompiled.owns(ref) \
				and scene not in ["gallery", OTARoute13Choice.SCENE]
		return source in ["OT", "OTR", "OTV", "NP"]
	if host != _ot_host or program.resource_path not in [OT_HOST_PATH, OT_OPENING_HOST_PATH]:
		return false
	if scene in _CROSSOVER_SCENES:
		return false
	if source == "OT":
		return _MENU_LINES.get(scene, "") != id
	return source in ["OTR", "OTV", "OTA", "NP"]


# Own at most one pending reviewed scene, private to this Session.
# Validation and the predecessor checks are read-only. The first actual
# restore consumes the document and clears the slot before publishing it.
# No epoch, profile, stack, menu outcome, bookmark or host state is cached.
var _reviewed:={}
var _review_hits:=0
var _review_taken:=0


func _same_view(ref:Dictionary,whole:Variant,take:bool)->Dictionary:
	if _reviewed.is_empty():return {}
	var pending:=_reviewed
	if take:_reviewed={}
	if ref.get("source")!=pending.source or ref.get("scene")!=pending.scene or typeof(whole)!=typeof(pending.kind) or whole!=pending.kind:
		return {}
	if _store.get_instance_id()!=pending.store or _cues.get_instance_id()!=pending.cues or Refusal.owns(ref) or not FastRoute.version(_cues):
		return {}
	var known:Dictionary=_store._scene_files.get(ref.source,{}).get(ref.scene,{})
	if known.get("sha256")!=pending.pin or known.get("file")!=pending.file:return {}
	if pending.has("side"):
		if not _side_current(pending,known):return {}
	elif not _projection_current(pending,known):return {}
	_store.last_error=""
	_cues.last_error=""
	_review_hits+=1
	if take:_review_taken+=1
	return pending.doc


func _projection_current(pending:Dictionary,known:Dictionary)->bool:
	var path:String=_store._pack_root.path_join(known.file)
	if FileAccess.file_exists(path) or FastRoute.Data.document_sha(path)!=pending.pin:return false
	var row:Array=FastRoute._rows.get(pending.key,[])
	if row.size()!=7 or row[0]!=pending.pin or row[6]!=pending.projection:return false
	var addition:Dictionary=Manuscript.supplement(pending.scene,pending.pin) if pending.source=="OT" else {}
	if (pending.source=="OT" and not Manuscript.last_error.is_empty()) or FastRoute.Data.sha(var_to_bytes(addition))!=row[1]:return false
	return not FastRoute.Data._stream_path("res://fast/projection.dat",int(row[3]),int(row[4]),row[6]).is_empty()


func _retain_view(ref:Dictionary,whole:Variant,doc:Dictionary)->void:
	_reviewed={}
	if ref.get("source") not in ["OT","OTR"] or Refusal.owns(ref) or doc.is_empty():return
	if ref.source=="OTR" and ref.scene=="s03_24.tob":return
	var key:String=ref.source+":"+ref.scene+":"+str(whole)
	var row:Array=FastRoute._rows.get(key,[])
	if row.size()!=7:return
	var known:Dictionary=_store._scene_files[ref.source][ref.scene]
	var path:String=_store._pack_root.path_join(known.file)
	var split:=FastRoute.Data._location(path)
	var source:Array=FastRoute.Data._documents.get(path.substr(split+1),[]) if split>0 else []
	if source.is_empty() or source[6]!=1 or source[1]!=row[0] or source[4]+row[5]>4194304 or FileAccess.file_exists(path):return
	_reviewed={"doc":doc,"key":key,"kind":whole,"source":ref.source,"scene":ref.scene,"file":known.file,"pin":row[0],"projection":row[6],
			"store":_store.get_instance_id(),"cues":_cues.get_instance_id()}


# A chapter restore asks for the same scene in bookmark validation, host
# validation and final transfer. Preserve both OTA sources and the registration
# that attach() installed. If any owner is replaced the usual attach runs again.
func _review_record(path:String,pin:String)->bool:
	var at:=FastRoute.Data._location(path)
	var row:Array=FastRoute.Data._documents.get(path.substr(at+1),[]) if at>0 else []
	return row.size()==7 and row[6]==1 and row[1]==pin and row[4]<=4194304 and not FileAccess.file_exists(path)


func _retain_side(ref:Dictionary,whole:Variant,scene:Dictionary,doc:Dictionary)->void:
	_reviewed={}
	if doc.is_empty() or typeof(whole)!=TYPE_BOOL or whole or Refusal.owns(ref):return
	if _store.get_script()!=ExecutionStore or not FastRoute.version(_cues):return
	if ref.source=="OTR" and ref.scene=="s03_24.tob":return
	var known:Dictionary=_store._scene_files[ref.source][ref.scene]
	var data:={"doc":doc,"side":true,"kind":whole,"source":ref.source,"scene":ref.scene,
		"file":known.file,"pin":known.sha256,"root":_store._pack_root,
		"store":_store.get_instance_id(),"cues":_cues.get_instance_id()}
	var path:String=_store._pack_root.path_join(known.file)
	if ref.source=="OTA":
		var prior:Dictionary=_store._legacy_entries.get(ref.scene,{})
		if not known.has("pack_root") or prior.is_empty() or doc.get("ota_compiled_r01")!=known.sha256:return
		if not is_same(ExecutionStore.Compiled._scenes.get(ref.scene),known) or not ExecutionStore.Compiled._identity.has(ref.scene):return
		path=String(known.pack_root).path_join(known.file)
		if not _review_record(_store._pack_root.path_join(prior.file),prior.sha256):return
		data.prior=prior.duplicate()
		data.identity=ExecutionStore.Compiled._identity[ref.scene]
		data.compiled=known.pack_root
	elif not is_same(scene,doc) or _cues.ota.owns(doc) or _cues._patches.has(_cues._scene_key(doc)):
		return
	if _review_record(path,known.sha256):_reviewed=data


func _side_current(item:Dictionary,known:Dictionary)->bool:
	if _store._pack_root!=item.root or _store.get_script()!=ExecutionStore:return false
	var path:String=_store._pack_root.path_join(known.file)
	if item.source=="OTA":
		if known.get("pack_root")!=item.compiled or _store._legacy_entries.get(item.scene)!=item.prior:return false
		if not is_same(ExecutionStore.Compiled._scenes.get(item.scene),known) or not is_same(ExecutionStore.Compiled._identity.get(item.scene),item.identity):return false
		if FileAccess.file_exists(_store._pack_root.path_join(item.prior.file)) or FastRoute.Data.document_sha(_store._pack_root.path_join(item.prior.file))!=item.prior.sha256:return false
		path=String(known.pack_root).path_join(known.file)
	elif _cues.ota.owns(item.doc) or _cues._patches.has(_cues._scene_key(item.doc)):
		return false
	return not FileAccess.file_exists(path) and FastRoute.Data.document_sha(path)==item.pin
