extends RefCounted
const FastTables := preload("res://fast/extra.gd")
## Source-trace projections for the two 06A/B chapters and the admitted 06C opening.
const FILE := "presentation-otr-aya06-r01.json"
const SHA := "ce2916752a1db21e2ef6c9a2583a15a8c41f27503f51026519fe33a003688dd9"
const TREE := "33e1cf6fdb00ec4828614aa635315916ecc76a43721e04d3a7936a723786f355"
const SCENES := {
	"s03c_06a.tob": "a154741aac0e3207940d3a0d984cfa87a2ef247dffe62dc1c5fe745619467bc2",
	"s03c_06b.tob": "cf85cb557bada77ed6aebd876eb2880b756c6421f0a83d8dd3c38cc22eb4c567",
}
const EARLY_06C := "s03c_06c.tob"
const CHAPTER_162 := "OTR:" + EARLY_06C
const FILE_06C := "presentation-otr-aya06c-opening-r05.json"
const SHA_06C := "251b19238693e569d00d2268c4aa29d574018e5e1a452b6202a853454d45c42e"
const STOCK_SHA_06C := "89dcd2a6dbec8069423a88b03ea3f90278703ede165699a7a8db315b92e7ddb8"
const TOB_SHA_06C := "0c4ab72ea792451d0cf2a8bcaa09eeba7f8875ac91d3577653a7f48f580f4f51"
const COMMAND := "otr.aya06_program"
const ENTRY := "g08:otr_s03c_06a:bg[0]"
const DONOR := "OT:s04_06j1.sob@SOB_CODE:6524:otr.ai_06j1_or_ot_original"
const DONOR_SCENE := "s04_06j1.sob"
const DONOR_TOB := "s04_06j1.tob"
const DONOR_TOB_SHA := "fbdb96a1dc28ec9aa3f6d3001a53cdc044a21bbb550f82ea111f7b012ea74982"
const DONOR_SOB_SHA := "78ed060675e37b8d5ac5c96e14077d52ad621aff63a91bce8c82389846145ed4"
const DONOR_COMMAND := "otr.aya06_donor_tail"
const DONOR_RECORDS := [8131, 8148, 8172, 8190, 8241, 8258, 8290, 8320, 8338, 8355, 8372, 8394]
const MIRROR_TAIL_VISUAL := {6072:29824, 6136:109848, 6176:105816, 6340:106396, 6380:105816, 6444:105064}
const MIRROR_SE809_SHA := "1f8f8330ca2734c13035f7ad0228ec65016514cf9d7f09a11d545d748f3d0918"
const EYE_FILE := "presentation-otr-aya06-eye-r02.json"
const EYE_SHA := "1f8cbff98705abc0da952502e2529841bade5fc2b3efbbffde8d77b035d66e82"
const CHAPTER_160 := "OTR:s03c_06a.tob"
# The source-audio and stage-span overlays shipped before the full
# presenter. These six exact installed steps duplicate its source ranges.
const PRIOR_CUES := {
	"otr-source:s03c_06c.tob:2849": ["otr.source_audio",2849,2879,"46e05a7d3a56ed20b2177a9a88c379ae213e6e37ae727ccad0fb15dca957bd57"],
	"otr-source:s03c_06c.tob:3132": ["otr.source_audio",3132,3150,"703d81d7969e9c1131848d66852d4dcbf5ba0d3f3cb33f6c5d4b325ffd1728de"],
	"otr-source:s03c_06a.tob:3396": ["otr.source_audio",3396,3426,"9d0dc94370d5574a3cf390f96ea4727f88811b343d06fbc8a6ff5f9b885a0fab"],
	"otr-source:s03c_06a.tob:5669": ["otr.source_audio",5669,5694,"158ebcfdfcc5fdf30d9d9e4252417dd1cbedd645e294733eda0d0824607084d5"],
	"otr-source:s03c_06b.tob:2202": ["otr.source_audio",2202,2227,"df281a95f8431f2498c2342cc88771922dcd0161e982b9b58e79672fb14584e3"],
	"otr-span:s03c_06a.tob:3426-3530": ["otr.stage_span",3426,3530,"4dc46d560285b54b039d85c5417d772588a766319ff7123e05d0788504ac2e65"],
	"otr-span:s03c_06a.tob:7401-7425": ["otr.stage_span",7401,7425,"54dd62494342003ed3955edc6e0aa5f874cea9b6a3fdc1b956e52f77d2e35529"],
	"otr-span:s03c_06a.tob:7943-7967": ["otr.stage_span",7943,7967,"54dd62494342003ed3955edc6e0aa5f874cea9b6a3fdc1b956e52f77d2e35529"],
}
var _entry_06c: Dictionary = {}
var _eye_enabled := false
var _eye_entry: Dictionary = {}
var _eye_used: Dictionary = {}
var _donor_enabled := false
var _donor_pending: Dictionary = {}
var _donor_committed: Dictionary = {}
var scenes: Dictionary = {}
var _attempt: Dictionary = {}
var _complete: Dictionary = {}
var _scope: String = ""

func configure(root: String, tree_sha := TREE) -> bool:
	scenes = {}
	_eye_enabled = false
	_donor_enabled = false
	clear()
	var path := root.path_join(FILE)
	# On older product packs this optional program is simply unavailable.
	if not FileAccess.file_exists(path):
		return true
	if tree_sha != TREE or FastTables.Data.Integrity.file(path) != SHA:
		return false
	var obj: Variant = FastTables.document(path)
	if not obj is Dictionary or obj.get("schema") != "wingless-otr-aya06/1" or obj.get("tree_sha256") != TREE:
		return false
	for scene: String in SCENES:
		var program: Dictionary = obj.get("scenes", {}).get(scene, {})
		if program.get("stock_sha256") != SCENES[scene]:
			return false
	scenes = obj.scenes
	var chapter_path := root.path_join(FILE_06C)
	if FileAccess.file_exists(chapter_path):
		if FastTables.Data.Integrity.file(chapter_path) != SHA_06C:
			return false
		var chapter: Variant = FastTables.document(chapter_path)
		if not chapter is Dictionary or chapter.get("schema") != "wingless-otr-aya06c-complete-visual/4" \
				or chapter.get("tree_sha256") != TREE or chapter.get("scene") != EARLY_06C:
			return false
		var program: Dictionary = chapter.get("program", {})
		if program.get("stock_sha256") != STOCK_SHA_06C or program.get("source_sha256") != TOB_SHA_06C:
			return false
		scenes[EARLY_06C] = program
	var eye_path := root.path_join(EYE_FILE)
	_eye_enabled = FileAccess.file_exists(eye_path)
	var donor_path := root.path_join("otr-donors").path_join(DONOR_TOB)
	_donor_enabled = _eye_enabled and FileAccess.file_exists(donor_path) and FileAccess.get_sha256(donor_path) == DONOR_TOB_SHA
	return not _eye_enabled or FileAccess.get_sha256(eye_path) == EYE_SHA

func clear() -> void:
	_attempt.clear()
	_complete.clear()
	_scope = ""
	_eye_entry.clear()
	_entry_06c.clear()
	_eye_used.clear()
	_donor_pending.clear()
	_donor_committed.clear()

func _r_owner(state: Dictionary, epoch: String) -> String:
	var r: Dictionary = state.get("otr",{})
	var owner: Variant = r.get("owner")
	if not owner is String or owner.is_empty():
		return ""
	var first: Dictionary = r.get("r_01d",{})
	var last: Dictionary = r.get("r_05i",{})
	var flags: Dictionary = r.get("flags",{})
	if first.get("epoch") != epoch or first.get("r_owner") != owner or first.get("scene") != "s03c_01d.tob" 			or first.get("pc") != 15209 or first.get("accepted") != true 			or last.get("epoch") != epoch or last.get("r_owner") != owner or last.get("scene") != "s04_05i.tob" 			or last.get("pc") != 26979 or last.get("accepted") != true or last.get("row") != 0 			or flags.get("718") != 3 or flags.get("734") != 0 or flags.get("752") != 0:
		return ""
	return owner

func _target_entry(target: Dictionary) -> bool:
	return _eye_enabled and target.get("source") == "OTR" and target.get("scene") == "s03c_06a.tob" 		and target.get("step") == ENTRY

func _donor_owner(ref: Dictionary, state: Dictionary, epoch: String, visit: String) -> String:
	if not _donor_enabled or ref.get("source") != "OT" or ref.get("scene") != DONOR_SCENE:
		return ""
	var owner := _r_owner(state, epoch)
	var capture: Dictionary = state.get("otr", {}).get("capture", {})
	if owner.is_empty() or capture.get("epoch") != epoch or capture.get("visit") != visit \
			or capture.get("r_owner") != owner or capture.get("cache_718") != 3 \
			or capture.get("source", {}).get("scene") != DONOR_TOB:
		return ""
	return owner

func _donor_legacy(ref: Dictionary, step: Dictionary, index: int, command: String) -> bool:
	var origin: Dictionary = step.get("origin", {})
	return ref.get("step") == "g08:ot_s04_06j1:stage[%d]" % index and step.get("id") == ref.step \
		and step.get("command") == command and origin.get("system") == "legacy_production" \
		and origin.get("locator") == "story/scene_ot_s04_06j1.tjs" and origin.get("site") == "stage[%d]" % index

func supersedes_donor_tail(ref: Dictionary, step: Dictionary, state: Dictionary, epoch: String, visit: String) -> bool:
	if _donor_owner(ref, state, epoch, visit).is_empty():
		return false
	var args: Dictionary = step.get("args", {})
	if _donor_legacy(ref, step, 4, "audio.se_play"):
		return step.get("media", {}).get("product_asset") == "legacy_game:story_assets/se__ot_se809.ogg"
	if _donor_legacy(ref, step, 6, "stage.fade"):
		return args.get("duration_ms") == 1200 and args.get("mode") == "black_pulse"
	var origin: Dictionary = step.get("origin", {})
	var site: Dictionary = origin.get("site", {}) if origin.get("site") is Dictionary else {}
	if step.get("id") != ref.get("step") or origin.get("locator") != DONOR_SCENE or site.get("coordinate") != "SOB_CODE":
		return false
	var pc := int(site.get("offset", -1))
	if step.get("command") == "ot.stage_approx":
		return step.get("verified_source_cue") == true and origin.get("system") == "original_source" \
			and MIRROR_TAIL_VISUAL.has(pc) and site.get("callee") == MIRROR_TAIL_VISUAL[pc] \
			and ref.step == "ot-approx:%s:%d" % [DONOR_SCENE, pc] and args.get("program_id") == ref.step
	if origin.get("source_sha256") != DONOR_SOB_SHA:
		return false
	if step.get("command") == "audio.ot_source_se":
		if step.get("approx_reference_audio") != true or step.get("approx_source_anchor") != DONOR \
				or step.get("approx_source_predecessor") != "line-123" or args.get("audio_slot") != 8 \
				or ref.step != "ot.se:%s:%d" % [DONOR_SCENE, pc]:
			return false
		return (pc == 6224 and site.get("callee") == 130904 and args.get("operation") == "one_shot" \
			and args.get("asset_key") == "OT:SE.LPK/se809.ogg" and args.get("reference_media_sha256") == MIRROR_SE809_SHA) \
			or (pc == 6488 and site.get("callee") == 132560 and args.get("operation") == "one_shot_stop")
	if step.get("command") != "audio.ot_source_bgm":
		return false
	return (ref.step == "native-bgm-6308" and site.get("offset") == 6308 and args.get("operation") == "stop" \
		and args.get("fade_ms") == 1200) or (ref.step == "native-bgm-6412" and site.get("offset") == 6412 \
		and args.get("operation") == "wait")

func adjust_donor_tail_step(ref: Dictionary, step: Dictionary, state: Dictionary, epoch: String, visit: String) -> Dictionary:
	if not _donor_legacy(ref, step, 5, "stage.fade") or _donor_owner(ref, state, epoch, visit).is_empty():
		return step
	var args: Dictionary = step.get("args", {})
	if args.get("duration_ms") != 1000 or args.get("mode") != "black_pulse":
		return step
	var result := step.duplicate(true)
	result.args.erase("mode")
	result.args.erase("phase_ms")
	return result

func _donor_edge(ref: Dictionary, target: Dictionary, edge: Dictionary) -> bool:
	return ref.get("step") == DONOR and _target_entry(target) and edge.get("step") == DONOR \
		and edge.get("kind") == "dispatch" and edge.get("edge_id") == DONOR + ":" + CHAPTER_160

func take_donor_tail(ref: Dictionary, target: Dictionary, edge: Dictionary, state: Dictionary,
		epoch: String, visit: String) -> Dictionary:
	if not _donor_edge(ref, target, edge) or not _donor_pending.is_empty():
		return {}
	var owner := _donor_owner(ref, state, epoch, visit)
	if owner.is_empty():
		return {}
	var scope := {"source":"OT", "scene":DONOR_SCENE, "step":DONOR, "epoch":epoch, 
		"visit_id":visit, "source_owner":owner, "native_scene":DONOR_TOB, "native_sha256":DONOR_TOB_SHA}
	if _donor_committed == scope:
		return {}
	_donor_pending = scope.duplicate(true)
	return {"id":DONOR, "kind":"action", "command":DONOR_COMMAND, "wait":"complete", "aya06_donor_scope":scope}

func donor_tail_bound(ref: Dictionary, action: Dictionary) -> bool:
	var scope: Dictionary = action.get("aya06_donor_scope", {})
	return _donor_enabled and action.get("command") == DONOR_COMMAND and action.get("id") == DONOR \
		and ref.get("source") == "OT" and ref.get("scene") == DONOR_SCENE and ref.get("step") == DONOR \
		and scope.get("source") == ref.source and scope.get("scene") == ref.scene and scope.get("step") == ref.step \
		and scope.get("epoch") == ref.get("epoch") and scope.get("visit_id") == ref.get("visit_id") \
		and scope.get("source_owner") is String and not scope.source_owner.is_empty() \
		and scope.get("native_scene") == DONOR_TOB and scope.get("native_sha256") == DONOR_TOB_SHA

func accept_donor_tail(action: Dictionary, receipt: Dictionary) -> bool:
	var scope: Dictionary = action.get("aya06_donor_scope", {})
	if _donor_pending.is_empty() or scope != _donor_pending or receipt.get("aya06_donor_scope") != scope \
			or receipt.get("ok") != true or receipt.get("settled_black") != true or receipt.get("donor_se_retired") != true \
			or receipt.get("source_pcs") != DONOR_RECORDS:
		return false
	_donor_committed = _donor_pending
	_donor_pending = {}
	return true

func note_named_entry(previous: Dictionary,target: Dictionary,edge: Dictionary,state: Dictionary,
		epoch: String, prior_visit: String, visit: String, admitted_source_navigation: bool) -> bool:
	if admitted_source_navigation and _note_named_06c(previous,target,edge,state,epoch,prior_visit,visit):
		return true
	if not admitted_source_navigation or not _target_entry(target) or _eye_used.has(epoch) 			or previous.get("source") != "OT" or previous.get("scene") != "s04_06j1.sob" or previous.get("step") != DONOR 			or edge.get("step") != DONOR or edge.get("kind") != "dispatch" 			or edge.get("edge_id") != DONOR+":OTR:s03c_06a.tob" 			or not visit.is_valid_int() or not prior_visit.is_valid_int() or visit.to_int() != prior_visit.to_int()+1:
		return false
	var owner := _donor_owner(previous, state, epoch, prior_visit)
	if owner.is_empty() or _donor_committed.get("epoch") != epoch or _donor_committed.get("visit_id") != prior_visit \
			or _donor_committed.get("source_owner") != owner:
		return false
	_donor_committed = {}
	# Exact live named product branch. This is a local first-entry lease,
	# not invented raw x86 G683/G717/G716/H58 values or a save marker.
	_eye_entry = {"mode":"verified_named_initial","epoch":epoch,"visit_id":visit,"source_owner":owner,
		"prior_visit":prior_visit,"source_branch_pc":8792,"source_body_pc":434}
	return true

func _note_named_06c(previous: Dictionary, target: Dictionary, edge: Dictionary, state: Dictionary,
		epoch: String, prior_visit: String, visit: String) -> bool:
	var tail := "OTR:s03c_06b.tob@TOB:17245:jump:" + CHAPTER_162
	if not scenes.has(EARLY_06C) or target != {"source":"OTR","scene":EARLY_06C,"step":"g08:otr_s03c_06c:bg[0]"} \
			or previous != {"source":"OTR","scene":"s03c_06b.tob","step":tail} \
			or edge.get("step") != tail or edge.get("kind") != "jump" \
			or not visit.is_valid_int() or not prior_visit.is_valid_int() or visit.to_int() != prior_visit.to_int()+1:
		return false
	if _scope != "%s:%s:s03c_06b.tob" % [epoch, prior_visit] or _complete.get(tail) != true:
		return false
	var owner := _r_owner(state,epoch)
	if owner.is_empty():
		return false
	_entry_06c = {"epoch":epoch,"visit_id":visit,"source_owner":owner,"mode":"completed_06b_original_black"}
	return true

func note_restored_entry(bookmark: Dictionary,target: Dictionary,state: Dictionary,epoch: String,visit: String,
		from_chapter_card: bool) -> bool:
	# A direct entry card may reopen a *pre-body* committed product
	# bookmark. Ordinary LOAD/log and a card whose saved event is already
	# a line own the stable scene page only; they never replay @1835.
	if not from_chapter_card or not _target_entry(target) or bookmark.get("product_id") != "main" 			or bookmark.get("entry_pending") != true or not bookmark.get("event",{}).is_empty() 			or not bookmark.get("resume",{}).is_empty() or not bookmark.get("native_cursor",{}).is_empty() 			or not bookmark.has("normal_source_history_v1") or not bookmark.get("stack",[]).is_empty() 			or not state.get("ot",{}).get("replay_context",{}).is_empty() or _eye_used.has(epoch):
		return false
	var owner := _r_owner(state,epoch)
	if owner.is_empty():
		return false
	_eye_entry = {"mode":"confirmed_flow_preamble","epoch":epoch,"visit_id":visit,"source_owner":owner,
		"source_body_pc":434}
	return true

func note_chapter_restart(chapter_id: String, bookmark: Dictionary, state: Dictionary, epoch: String, visit: String) -> bool:
	# Called only after Player confirms the exact catalog chapter and after
	# Session validates the stored formal line. This is a product chapter
	# restart and leaves the historical natural-entry provenance untouched.
	if chapter_id == CHAPTER_162:
		return _note_06c_card(bookmark,state,epoch,visit)
	if not _eye_enabled or chapter_id != CHAPTER_160 or _eye_used.has(epoch):
		return false
	var reference: Dictionary = bookmark.get("reference", {})
	var resume: Dictionary = bookmark.get("resume", {})
	var event: Dictionary = bookmark.get("event", {})
	if bookmark.get("product_id") != "main" or not owns(reference):
		return false
	if reference.get("scene") != "s03c_06a.tob" or reference.get("step") != "line-2":
		return false
	if event.get("kind") != "line" or resume.get("origin") != "step" or resume.get("step", {}).get("id") != "line-2":
		return false
	if bookmark.get("entry_pending") != false or bookmark.get("visit_id") != visit 			or not bookmark.get("native_cursor", {}).is_empty() or not bookmark.get("stack", []).is_empty() 			or not state.get("ot", {}).get("replay_context", {}).is_empty():
		return false
	var owner := _r_owner(state, epoch)
	if owner.is_empty():
		return false
	_eye_entry = {"mode":"confirmed_flow_preamble", "epoch":epoch, "visit_id":visit, "source_owner":owner,
		"source_body_pc":434}
	return true

func _note_06c_card(bookmark: Dictionary, state: Dictionary, epoch: String, visit: String) -> bool:
	var reference := {"source":"OTR","scene":EARLY_06C,"step":"line-2"}
	var wait: Dictionary = bookmark.get("resume",{})
	var event: Dictionary = bookmark.get("event",{})
	var r: Dictionary = state.get("otr",{})
	var owner := _r_owner(state,epoch)
	if not scenes.has(EARLY_06C) or owner.is_empty() or r.get("r_01d",{}).get("row") != 0 \
			or not bookmark.has("normal_source_history_v1") or bookmark.get("product_id") != "main" \
			or bookmark.get("reference") != reference or bookmark.get("visit_id") != visit \
			or bookmark.get("entry_pending") != false or not bookmark.get("stack",[]).is_empty() \
			or not bookmark.get("native_cursor",{}).is_empty() or not state.get("ot",{}).get("replay_context",{}).is_empty() \
			or event.get("kind") != "line" or event.get("reference") != reference \
			or wait.get("origin") != "step" or wait.get("step",{}).get("id") != "line-2":
		return false
	_entry_06c = {"epoch":epoch,"visit_id":visit,"source_owner":owner,"mode":"explicit_from_flow_chapter"}
	return true

func owns(ref: Dictionary) -> bool:
	if ref.get("source") != "OTR" or not scenes.has(ref.get("scene")):
		return false
	if ref.scene != EARLY_06C:
		return true
	var scene: Dictionary = scenes[EARLY_06C]
	var step: String = ref.get("step","")
	return scene.stock.has(step) or scene.lines.has(step) or scene.groups.has(step) or PRIOR_CUES.has(step) or scene.prior_cues.has(step)

func _supersedes_source_cue(ref: Dictionary, step: Dictionary) -> bool:
	var scene: Dictionary = scenes[ref.scene]
	var pin: Array = PRIOR_CUES.get(ref.step, scene.get("prior_cues",{}).get(ref.step,[]))
	if pin.is_empty() or step.get("verified_source_cue") != true or step.get("command") != pin[0] 			or step.get("args", {}).get("program_id") != ref.step:
		return false
	var origin: Dictionary = step.get("origin", {})
	var site: Dictionary = origin.get("site", {})
	if origin.get("system") != "original_source" or origin.get("locator") != ref.scene 			or origin.get("source_sha256") != scenes[ref.scene].source_sha256 			or site.get("coordinate") != "TOB_FILE" or site.get("end") != pin[2]:
		return false
	return site.get("start", site.get("offset")) == pin[1] and site.get("sha256", site.get("record_sha256")) == pin[3]

func supersedes(ref: Dictionary, stock_step: Dictionary) -> bool:
	if not owns(ref) or stock_step.get("kind") != "action" or stock_step.get("id") != ref.get("step"):
		return false
	var pin: Dictionary = scenes[ref.scene].stock.get(ref.step, {})
	if pin.is_empty():
		return _supersedes_source_cue(ref, stock_step)
	for k: String in pin:
		if stock_step.get(k) != pin[k]:
			return false
	return true

func take(ref: Dictionary, epoch: String, visit_id: String, source_owner: Variant) -> Dictionary:
	if not owns(ref) or epoch.is_empty() or visit_id.is_empty():
		return {}
	var scene: String = ref.scene
	var step: String = ref.step
	var old: String = "%s:%s:%s" % [epoch,visit_id,scene]
	if old != _scope:
		_attempt.clear()
		_complete.clear()
		_scope = old
	var rows: Array = scenes[scene].groups.get(step, [])
	if rows.is_empty() or _complete.has(step) or not _attempt.is_empty():
		return {}
	var id: String = "otr-aya06:%s:%s" % [scene, step]
	var source_id := String(source_owner) if source_owner is String and not source_owner.is_empty() else "otr-aya06/" + epoch
	_attempt = {"id":id,"epoch":epoch,"visit_id":visit_id,"scene":scene,"step":step,"source_owner":source_id}
	if scene == EARLY_06C and step == "line-2":
		if _entry_06c.get("epoch") != epoch or _entry_06c.get("visit_id") != visit_id or _entry_06c.get("source_owner") != source_id:
			_attempt.clear()
			return {}
		_attempt["entry_06c"] = _entry_06c.mode
		_entry_06c.clear()
	if scene == "s03c_06a.tob" and step == "line-2" and _eye_entry.get("epoch") == epoch 			and _eye_entry.get("visit_id") == visit_id and _eye_entry.get("source_owner") == source_id:
		_attempt["eye_entry"] = _eye_entry.duplicate(true)
		_eye_entry = {}
		_eye_used[epoch] = visit_id
	return {"id":id,"kind":"action","command":COMMAND,"args":{},"wait":"complete",
		"aya06_scope":_attempt.duplicate(true)}

func accept(action: Dictionary, receipt: Dictionary) -> bool:
	if _attempt.is_empty() or action.get("aya06_scope") != _attempt or receipt.get("aya06_scope") != _attempt 			or receipt.get("status") != "otr_aya06_committed" or receipt.get("ok") != true:
		return false
	_complete[_attempt.step] = true
	_attempt.clear()
	return true

func line_checkpoint(ref: Dictionary) -> Dictionary:
	return scenes.get(ref.get("scene"),{}).get("lines",{}).get(ref.get("step"),{}) if owns(ref) else {}
