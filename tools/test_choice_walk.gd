extends SceneTree
## The same choice index can refer to different paths after a rewind.
const Walk := preload("res://formal/navigation_choice_walk.gd")
var _errors := 0


func _initialize() -> void:
	_branches()
	_invalid()
	_prelude()
	_limits()
	print("Reached choices ", "PASS" if _errors == 0 else "FAIL")
	quit(0 if _errors == 0 else 1)


func _check(ok: bool, label: String) -> void:
	if not ok:
		_errors += 1
		printerr("FAIL ", label)


func _menu(step: String, epoch := "start") -> Dictionary:
	var ref := {"source": "OT", "scene": "test", "step": step}
	var event := {"kind": "choice", "epoch": epoch, "reference": ref,
		"options": [{"id": "a", "enabled": true}, {"id": "b", "enabled": true}]}
	return {"product": "main", "presentation": {"stage": {"count": 1}},
		"runtime": {"epoch": epoch, "product_id": "main", "event": event, "reference": ref}}


func _rewind(walk: Walk, step: String) -> void:
	var target := walk.target(-1)
	_check(not target.is_empty(), "missing target " + step)
	if target.is_empty():
		return
	_check(target.runtime.reference.step == step, "unexpected target " + step)
	walk.resume(target[Walk.CURSOR], "rewind", target.runtime.event)
	_check(walk.cursor().get("on_choice", false), "lost choice during resume")


func _branches() -> void:
	var walk := Walk.new()
	walk.begin("start")
	var first := _menu("first")
	_check(walk.note_menu(first) and not walk.note_menu(first), "duplicate menu")
	first.runtime.event.options[0].enabled = false
	walk.leave_menu("a")
	_check(walk.note_menu(_menu("old")), "second menu")
	walk.leave_menu("a")
	var old := walk.cursor()
	var save := walk.snapshot()
	var target := walk.target(-1)
	target.presentation.stage.count = 19
	target.runtime.event.options[0].enabled = false
	_check(walk.snapshot() == save and save.entries[0].bookmark.runtime.event.options[0].enabled,
		"mutating a target or the original changed the archive")
	target.presentation.stage.count = 1
	target.runtime.event.options[0].enabled = true
	_rewind(walk, "old")
	_rewind(walk, "first")
	walk.leave_menu("a")
	_check(walk.contains(old) and walk.can_jump(1), "repeating the same answer lost the path")
	_rewind(walk, "first")
	walk.leave_menu("b")
	_check(not walk.can_jump(1) and walk.can_jump(-1), "wrong branch after changing answer")
	_check(walk.note_menu(_menu("new", "rewind")), "replacement menu")
	walk.leave_menu("a")
	_check(not walk.contains(old) and walk.target(-1).runtime.reference.step == "new", "stale cursor reused")
	var restored := Walk.new()
	var plan := Walk.prepare(save)
	save.entries[1].bookmark.presentation.stage.count = 77
	restored.adopt(plan)
	restored.resume(old, "load", {"kind": "line"})
	_check(restored.target(-1).presentation.stage.count == 1, "archive alias")
	_rewind(restored, "old")
	_rewind(restored, "first")
	restored.leave_menu("a")
	var huge := _menu("different", "rewind")
	huge.presentation.extra = "x".repeat(Walk.ENTRY_BYTES)
	_check(restored.note_menu(huge) and not restored.can_jump(1) and restored.can_jump(-1),
		"oversized replacement retained a stale continuation")
	restored.resume(old, "rewind", {"kind": "line"})
	_check(restored.cursor().is_empty() and not restored.can_jump(-1), "bad cursor in the same epoch")


func _invalid() -> void:
	var walk := Walk.new()
	walk.begin("start")
	walk.note_menu(_menu("first"))
	walk.leave_menu("a")
	for field in ["reference", "option", "answer", "cursor", "lease", "bytes"]:
		var save := walk.snapshot()
		var row: Dictionary = save.entries[0]
		match field:
			"reference": row.bookmark.runtime.reference.reference = 7
			"option":
				row.bookmark.runtime.event.options[0].enabled = "yes"
				row.identity[3][0][1] = "yes"
			"answer": row.accepted = "not offered"
			"cursor": row.bookmark[Walk.CURSOR] = walk.cursor()
			"lease": row.bookmark[Walk.PRELUDE] = {}
		row.bytes = var_to_bytes(row.bookmark).size()
		if field == "bytes":
			row.bytes += 1
		_check(Walk.prepare(save).is_empty(), "invalid " + field)


func _prelude() -> void:
	var walk := Walk.new()
	walk.begin("start")
	var event: Dictionary = _menu("intro").runtime.event
	event.reference.source = "Prelude"
	var lease := {"epoch": "start", "reference": event.reference, "lease": 1}
	_check(walk.note_prelude_menu(lease, event), "prelude menu")
	walk.leave_menu("a")
	_check(walk.snapshot().is_empty() and walk.target(-1)[Walk.PRELUDE] == lease, "prelude saved to disk")
	event.options = 0
	_check(not walk.note_prelude_menu(lease, event), "bad prelude options")


func _limits() -> void:
	var walk := Walk.new()
	walk.begin("start")
	for i in Walk.LIMIT:
		_check(walk.note_menu(_menu(str(i))), "missing menu " + str(i))
		walk.leave_menu("a")
	var saved := walk.snapshot()
	_check(not walk.note_menu(_menu("extra")) and walk.snapshot() == saved, "entry count limit")
	_check(var_to_bytes(saved) == var_to_bytes(walk._storage_view()) and Walk.prepare(saved) == saved,
		"full archive changed on serialization")
	walk.begin("large")
	var padding := PackedByteArray()
	padding.resize(Walk.ENTRY_BYTES - 4096)
	for i in 9:
		var menu := _menu(str(i), "large")
		menu.presentation.extra = padding
		_check(walk.note_menu(menu) == (i < 8), "archive size limit " + str(i))
		walk.leave_menu("b")
	_check(walk.snapshot().entries.size() == 8 and not Walk.prepare(walk.snapshot()).is_empty(),
		"last valid archive became unreadable")
