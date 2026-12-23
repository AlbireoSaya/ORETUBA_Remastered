extends RefCounted
const FastArchive := preload("res://fast/archive.gd")
## One-shot, thread-owned source data admission for Presentation.configure.
## Build only private RefCounted objects. The caller joins the worker and
## checks ready() before installing any field on a live Presentation.

const StageInputs := preload("res://formal/main_opening_stage_witness.gd")
const OptionalInputs := preload("res://formal/presentation_optional_inputs.gd")
const StageSnapshot := preload("res://formal/presentation_stage_snapshot.gd")
const OptionalSnapshot := preload("res://formal/presentation_optional_snapshot.gd")
const ReplayPrefix := preload("res://formal/ot_replay_prefix_plan.gd")
const OtrActorPreview := preload("res://formal/otr_actor_target_preview.gd")
const OtrHazePreview := preload("res://formal/otr_06a_haze_preview.gd")
const OtrBackgroundPreview := preload("res://formal/otr_target_background_preview.gd")
const InheritedTail := preload("res://formal/ot_inherited_tail.gd")
const WholePlan := preload("res://formal/ot_whole_owner_plan.gd")
const ApproxProgram := preload("res://formal/ot_approx_program.gd")
const OtrAudioBridge := preload("res://formal/otr_audio_bridge.gd")
const StageCapabilities := preload("res://formal/ot_stage_capabilities.gd")
const StageEntry := preload("res://formal/ot_stage_entry.gd")
const StageCarry := preload("res://formal/ot_stage_carry.gd")
const StageSpan := preload("res://formal/ot_stage_span.gd")
const OtrStageSpan := preload("res://formal/otr_stage_span.gd")
const StageCgSpan := preload("res://formal/ot_stage_cg_span.gd")

const OPENING_PLAN := "presentation-ot-opening-owner-upgrades-v1.json"
const OPENING_PROGRAM := "presentation-ot-opening-owner-program-v1.json"

var root := ""
var _gallery_prefix = ReplayPrefix.new()
var _otr_actor_target_preview = OtrActorPreview.new()
var _otr_06a_haze_preview = OtrHazePreview.new()
var _otr_target_background_preview = OtrBackgroundPreview.new()
var _opening_program = ApproxProgram.new()
var _inherited_tail = InheritedTail.new()
var _inherited_program = ApproxProgram.new()
var _whole_upgrade_program = ApproxProgram.new()
var _otr_audio_bridge = OtrAudioBridge.new()
var _ot_stage_capabilities = StageCapabilities.new()
var _ot_stage_entry = StageEntry.new()
var _ot_stage_carry = StageCarry.new()
var _ot_stage_span = StageSpan.new()
var _otr_stage_span = OtrStageSpan.new()
var _ot_stage_cg_span = StageCgSpan.new()
var _opening_plan_sha := ""
var _opening_program_sha := ""
var _inherited_plan_sha := ""
var _inherited_program_sha := ""
var _whole_upgrade_plan_sha := ""
var _whole_upgrade_program_sha := ""

var _gate := Mutex.new()
var _started := false
var _cancelled := false
var _done := false
var _accepted := false
var _phase := "idle"
var _error := ""


func cancel() -> void:
	_gate.lock()
	_cancelled = true
	_accepted = false
	_gate.unlock()


func status() -> Dictionary:
	_gate.lock()
	var result := {"started": _started, "cancelled": _cancelled, "done": _done,
		"ready": _done and _accepted and not _cancelled, "phase": _phase, "error": _error}
	_gate.unlock()
	return result


func ready() -> bool:
	_gate.lock()
	var result := _done and _accepted and not _cancelled
	_gate.unlock()
	return result


func _enter(phase: String) -> bool:
	_gate.lock()
	_phase = phase
	var live := not _cancelled
	_gate.unlock()
	return live


func _set_error(reason: String) -> void:
	_gate.lock()
	_error = reason
	_gate.unlock()


func _finish(ok: bool, reason: String = "") -> bool:
	_gate.lock()
	_done = true
	_accepted = ok and not _cancelled
	_error = "cancelled" if _cancelled else reason
	_phase = "done"
	var result := _accepted
	_gate.unlock()
	return result


# A fresh, unmuted title initialization has the same owner set as the
# completion of the opening. Keep ordinary configure for all live re-entry,
# muted previews, unverified releases and failed checks.
func restore_initial(data_root: String) -> bool:
	if OS.get_name() != "Windows" or not OS.has_feature("template_release"):
		return false
	return build(data_root) and ready()


## Synchronous and await-independent; safe to run on a dedicated worker.
## The optional programs retain the old configure condition and failure
## behavior: their errors disable only the matching upgrade. The seven
## audio/stage validators retain their original short-circuit order.
func build(data_root: String) -> bool:
	_gate.lock()
	if _started:
		_gate.unlock()
		return false
	_started = true
	_phase = "start"
	var cancelled_before_start := _cancelled
	_gate.unlock()
	if cancelled_before_start:
		return _finish(false)
	root = data_root.simplify_path()
	if root.is_empty():
		return _finish(false, "empty_root")
	if not _enter("stage_inputs"):
		return _finish(false)
	var known_stages := StageInputs.matches(root)
	if not _enter("optional_inputs"):
		return _finish(false)
	var known_optional := known_stages and OptionalInputs.matches(root)
	if not configure_optional(root, self, known_optional):
		return _finish(false, _error)
	if not _enter("stage_owners"):
		return _finish(false)
	if not (known_stages and StageSnapshot.restore(self, root)) and not configure_stages(root):
		return _finish(false, _error)
	return _finish(true)


## Legacy synchronous callers retain their existing owner instances. An async
## build uses this private instance and publishes only after build() succeeds.
func configure_optional(data_root: String, owner: Object = null, use_snapshot := false) -> bool:
	root = data_root
	if owner == null:
		owner = self
	owner._opening_plan_sha = ""
	owner._opening_program_sha = ""
	owner._inherited_plan_sha = ""
	owner._inherited_program_sha = ""
	owner._whole_upgrade_plan_sha = ""
	owner._whole_upgrade_program_sha = ""
	if not _enter("gallery_prefix"):
		return false
	owner._gallery_prefix.configure(root)
	if not _enter("otr_actor_preview"):
		return false
	owner._otr_actor_target_preview.configure(root)
	if not _enter("otr_haze_preview"):
		return false
	owner._otr_06a_haze_preview.configure(root)
	if not _enter("otr_background_preview"):
		return false
	owner._otr_target_background_preview.configure(root)
	if not _enter("optional_owners"):
		return false
	if use_snapshot and owner == self and OptionalSnapshot.restore(self, root):
		return _enter("optional_complete")
	if not _enter("opening_program"):
		return false
	if (FastArchive.file_exists(root.path_join(OPENING_PLAN))
			and FastArchive.file_exists(root.path_join(OPENING_PROGRAM))
			and owner._opening_program.configure(root, {}, OPENING_PROGRAM)):
		owner._opening_plan_sha = FastArchive.get_sha256(root.path_join(OPENING_PLAN))
		owner._opening_program_sha = FastArchive.get_sha256(root.path_join(OPENING_PROGRAM))
	if not _enter("inherited_program"):
		return false
	if (owner._inherited_tail.configure(root) and not owner._inherited_tail.rows.is_empty()
			and owner._inherited_program.configure(root, {}, InheritedTail.PROGRAM)):
		owner._inherited_plan_sha = FastArchive.get_sha256(root.path_join(InheritedTail.PLAN))
		owner._inherited_program_sha = FastArchive.get_sha256(root.path_join(InheritedTail.PROGRAM))
	if not _enter("whole_upgrade_program"):
		return false
	if (FastArchive.file_exists(root.path_join(WholePlan.FILE))
			and FastArchive.file_exists(root.path_join(WholePlan.PROGRAM))
			and owner._whole_upgrade_program.configure(root, {}, WholePlan.PROGRAM)):
		owner._whole_upgrade_plan_sha = FastArchive.get_sha256(root.path_join(WholePlan.FILE))
		owner._whole_upgrade_program_sha = FastArchive.get_sha256(root.path_join(WholePlan.PROGRAM))
	return _enter("optional_complete")


## Keep the old audio/stage short-circuit order and exact return semantics.
## A missing optional table is still accepted by its original validator.
func configure_stages(data_root: String, owner: Object = null) -> bool:
	root = data_root
	if owner == null:
		owner = self
	if not _enter("otr_audio"):
		return false
	var audio_manifest: Variant = JSON.parse_string(FastArchive.get_file_as_string(root.path_join("执行稿/r07/manifest.json")))
	var audio_ok: bool = (not FastArchive.file_exists(root.path_join("presentation-otr-audio-source-program-v1.json"))
		or (audio_manifest is Dictionary and owner._otr_audio_bridge.configure(root, audio_manifest)))
	if not audio_ok:
		_set_error("otr_audio")
		return false
	if not _enter("stage_capabilities"):
		return false
	if not owner._ot_stage_capabilities.configure(root):
		_set_error(owner._ot_stage_capabilities.last_error)
		return false
	if not _enter("stage_entry"):
		return false
	if not owner._ot_stage_entry.configure(root):
		_set_error(owner._ot_stage_entry.last_error)
		return false
	if not _enter("stage_carry"):
		return false
	if not owner._ot_stage_carry.configure(root):
		_set_error(owner._ot_stage_carry.last_error)
		return false
	if not _enter("stage_span"):
		return false
	if not owner._ot_stage_span.configure(root):
		_set_error(owner._ot_stage_span.last_error)
		return false
	if not _enter("otr_stage_span"):
		return false
	if not owner._otr_stage_span.configure(root):
		_set_error(owner._otr_stage_span.last_error)
		return false
	if not _enter("stage_cg_span"):
		return false
	if not owner._ot_stage_cg_span.configure(root):
		_set_error(owner._ot_stage_cg_span.last_error)
		return false
	return _enter("stages_complete")
