extends RefCounted
## Native normal fall-through writes the chapter flag immediately after the
## gallery RET. The session commits it only once the authentic successor opens.
const Slots := preload("res://formal/ot_gallery_replay_table.gd")
const Domain := preload("res://formal/progress_domain.gd")
const Progress := preload("res://formal/flow_product_progress.gd")

# Four rating intervals resume before the last dialogue. Their last protected
# lines must have been read in this visit, even if rating changes later.
const BEFORE_TAIL := {
	"s01_02f2.sob": "line-308",
	"s02_14e.sob": "line-1369",
	"s03_15g.sob": "line-1218",
	"s03_21b.sob": "line-1023",
}
const ORIGIN := "ot_recall_origin_v1"
var _protected_line := {}
var _recorded_epoch := ""


func note_line(line: Dictionary) -> void:
	if line.get("source") == "OT" and BEFORE_TAIL.get(line.get("scene")) == line.get("step"):
		_protected_line = line.duplicate()
		_recorded_epoch = line.epoch


# The first save can use its own epoch. On a repeated load/save, the
# corresponding real history row still belongs to the original epoch.
# Preserve only the address, never a new row or an entitlement.
func attach_origin(mark: Dictionary) -> void:
	if _recorded_epoch.is_empty() or _recorded_epoch == mark.epoch or _protected_line.get("epoch") != mark.epoch:
		return
	var scene: String = mark.reference.get("scene", "")
	if (mark.event.get("kind") != "line" or mark.reference.get("source") != "OT"
			or _protected_line.scene != scene or _protected_line.visit_id != mark.visit_id):
		return
	for row: Dictionary in Slots.TABLE:
		if row.scene == scene and mark.state.profile.get("ot_flags", {}).get(str(row.G_flag), 0) == 0:
			mark[ORIGIN] = {"epoch":mark.epoch, "visit":mark.visit_id, "scene":scene,
				"line":BEFORE_TAIL[scene], "recorded_epoch":_recorded_epoch}
			return


# Reject a mismatched optional address without affecting bookmark validity.
# Reading the original verified history row is required on every restore.
func restore_visit(mark: Dictionary, history: Object, new_epoch: String) -> void:
	var ref: Dictionary = mark.get("reference", {})
	var scene: String = ref.get("scene", "")
	if not BEFORE_TAIL.has(scene) or not is_instance_valid(history) or not history.has_method("read_confirmed_line_bookmark"):
		return
	var epoch: String = mark.get("epoch", "")
	var visit: String = mark.get("visit_id", "")
	var step: String = ref.get("step", "")
	var line: String = BEFORE_TAIL[scene]
	if not step.begins_with("line-") or step.trim_prefix("line-").to_int() <= line.trim_prefix("line-").to_int():
		return
	if mark.has(ORIGIN):
		var address: Variant = mark[ORIGIN]
		if not address is Dictionary or not address.get("recorded_epoch") is String:
			return
		var recorded: String = address.recorded_epoch
		if (address != {"epoch":epoch, "visit":visit, "scene":scene, "line":line, "recorded_epoch":recorded}
				or recorded.length() != 32 or not recorded.is_valid_hex_number()):
			return
		epoch = recorded
	var key := JSON.stringify([epoch, visit, "OT:" + scene, line])
	var read: Dictionary = history.read_confirmed_line_bookmark(key).get("runtime", {})
	if (read.get("product_id") == "main" and read.get("epoch") == epoch and read.get("visit_id") == visit
			and read.get("reference") == {"source":"OT","scene":scene,"step":line}
			and read.get("scene_tree") == mark.get("scene_tree")
			and read.get("normal_source_history_v1") == {"schema":"ot-normal-source-history/1","epoch":epoch,"visit_id":visit}
			and Progress._ordinary_ot_parent(read.get("state", {}).get("ot", {}), epoch)):
		_recorded_epoch = epoch
		_protected_line = {"source":"OT", "scene":scene, "step":line, "epoch":new_epoch, "visit_id":visit}


func flag_for_exit(ref: Dictionary, step: Dictionary, target: Dictionary, edge: Dictionary,
		completed: Dictionary, epoch: String, visit: String, ot: Dictionary, files: Dictionary) -> int:
	var scene: String = ref.get("scene", "")
	if (ref.get("source") != "OT" or target.get("source") != "OT" or ref.get("step") != step.get("id")
			or completed.get("scene") != scene or not Progress._ordinary_ot_parent(ot, epoch)
			or not ot.get("replay_context", {}).is_empty() or visit.is_empty()):
		return 0
	for row: Dictionary in Slots.TABLE:
		# G681 is already managed by ot.scene_return and the original reset.
		if row.scene != scene or row.G_flag == 681 or row.return.terminal_step != step.id:
			continue
		if (files.get(scene, {}).get("sha256") != row.scene_sha256
				or completed != {"source":"OT", "scene":scene, "step":row.return.last_line, "epoch":epoch, "visit_id":visit}
				or Domain.active_mode() != Domain.PERSONAL):
			return 0
		if BEFORE_TAIL.has(scene) and _protected_line != {"source":"OT", "scene":scene, "step":BEFORE_TAIL[scene], "epoch":epoch, "visit_id":visit}:
			return 0
		if step.get("kind") == "jump" and step.get("target") == target:
			return row.G_flag
		if (scene == "s01_13c1.sob" and step.get("kind") == "dispatch" and step.get("resolver") == "ot.original_guard_slice"
				and edge.get("native_h1") is int and edge.get("native_ret") is int and step.get("candidates", []).has(target)):
			return row.G_flag
	return 0
