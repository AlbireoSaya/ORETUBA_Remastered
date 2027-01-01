extends SceneTree
## Use beta1 story data only. No presentation, media playback or save files.
const Paths := preload("res://formal/data_paths.gd")
const Menu := preload("res://formal/cleared_chapter_select.gd")
const Session := preload("res://formal/session.gd")
const Rating := preload("res://formal/age_rating.gd")
const Gallery := preload("res://formal/otv_cg_capabilities.gd")
const CHAPTER := "OTA:31_1"

var _session := Session.new()
var _added := 0


class OtherRoute:
	extends RefCounted

	func resolve(ref: Dictionary, step: Dictionary, state: Dictionary, _epoch: String, _visit: String) -> Dictionary:
		ref.scene = "custom"
		step.command = "custom"
		state.profile.other.marker = true
		return {"kind": "continue", "state": state}

	func after_line(_ref: Dictionary, _step: Dictionary, state: Dictionary) -> Dictionary:
		state.profile.other.marker = true
		return {"kind": "continue", "state": state}


class NextAction:
	extends RefCounted

	func finish(_ref: Dictionary, step: Dictionary, _state: Dictionary, _epoch: String,
			_visit: String, receipt: Dictionary) -> Dictionary:
		step.args.rows[0].value = "owner"
		receipt.rows.clear()
		return {"kind": "action", "action": step}


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var ok := _session._prepare() and _session._hosts.size() == 2
	ok = ok and _guards() and _check_ot_actions() and _check_ota_hooks() and _custom_route() \
			and _event_ownership() and _advance_lines() and _profiles()
	print("Session hooks and profile ownership ", "PASS" if ok else "FAIL")
	quit(0 if ok else 1)


func _guards() -> bool:
	var main := _session._ot_host
	var side := _session._side_host
	var other := RefCounted.new()
	for hook in [&"before_step", &"after_line"]:
		for source in ["OTR", "OTV", "NP", "OTA"]:
			var ref := {"source": source, "scene": "unit", "step": "line-1"}
			var step := {"id": ref.step}
			if not _session._skip_empty_hook(main, hook, ref, step) \
					or _session._skip_empty_hook(side, hook, ref, step) != (source != "OTA") \
					or _session._skip_empty_hook(other, hook, ref, step) \
					or _session._skip_empty_hook(main, hook, ref, {}) \
					or _session._skip_empty_hook(side, &"resolve", ref, step):
				return false
		for scene in Session._CROSSOVER_SCENES:
			if _session._skip_empty_hook(main, hook, {"source": "OTR", "scene": scene}, {"id": "line-1"}):
				return false
		for scene: String in Session._MENU_LINES:
			if _session._skip_empty_hook(main, hook, {"source": "OT", "scene": scene}, {"id": Session._MENU_LINES[scene]}):
				return false
	return not _session._skip_empty_hook(side, &"before_step", {"source": "OTA", "scene": "gallery"}, {"id": "blocked-exit"})


func _check_ot_actions() -> bool:
	var sample := {"source": "OT", "scene": "s01_05.sob", "step": "cue"}
	var cue := {"kind": "action", "id": "cue", "command": "stage.sprite_show"}
	if _session._skip_empty_hook(RefCounted.new(), &"resolve", sample, cue):
		return false
	for host: Object in _session._hosts:
		if not _session._skip_empty_hook(host, &"resolve", sample, cue):
			return false
		for change: Dictionary in [{"kind": "jump"}, {"kind": "parallel"}, {"resolver": "ot.scene_return"},
				{"id": "different"}, {"command": "flow.r_aya"}, {"command": "control.service"}]:
			if _session._skip_empty_hook(host, &"resolve", sample, cue.merged(change, true)):
				return false
		for scene: String in Session._CROSSOVER_SCENES:
			if _session._skip_empty_hook(host, &"resolve", sample.merged({"scene": scene}, true), cue):
				return false
	var original := {"ot": {"parent": {}}, "otr": {}, "profile": {}}
	var state := original.duplicate(true)
	var checked := 0
	for scene: String in _session._store._scene_files.OT:
		var ref := {"source": "OT", "scene": scene}
		var doc := _session._load_target_scene(ref)
		if doc.is_empty():
			printerr("Unavailable OT scene ", scene)
			return false
		for step: Dictionary in doc.steps:
			if step.get("kind") != "action":
				continue
			ref.step = step.id
			for host: Object in _session._hosts:
				if not _session._skip_empty_hook(host, &"resolve", ref, step):
					continue
				var result: Dictionary = host.call(&"resolve", ref, step, state, "epoch", "1")
				if result.get("kind") != "unhandled" or state != original:
					printerr("Lost OT action at ", ref, " result ", result.get("kind"))
					return false
				checked += 1
	print("OT presentation hooks checked ", checked)
	return checked == 150316


func _check_ota_hooks() -> bool:
	# Execute both pinned hosts directly for every elided call. No outcome
	# may be lost, including at the compiled native choice boundary.
	var checked := 0
	var lines := 0
	var masks: Array = [null, "f".repeat(800), "2", "00000001", "z!"] \
		if "--stress-session-hooks" in OS.get_cmdline_user_args() else [null]
	var reader := Session.new()
	var state := {"ot": {"parent": {}}, "otr": {}, "profile": {}}
	for scene: String in Session.OTACompiled._scenes:
		var doc: Dictionary = _session._store.load_scene("OTA", scene)
		if doc.is_empty():
			return false
		for step: Dictionary in doc.steps:
			var ref := {"source": "OTA", "scene": scene, "step": step.id}
			var line: bool = step.get("kind") == "line"
			if line:
				lines += 1
				for mask in masks:
					if not _same_read(reader, ref, step, mask):
						printerr("Different read state at ", ref)
						return false
			for hook in [&"before_step", &"after_line"]:
				if hook == &"after_line" and not line:
					continue
				for host: Object in _session._hosts:
					if not _session._skip_empty_hook(host, hook, ref, step):
						continue
					var result: Dictionary = host.call(hook, ref, step, state, "epoch", "1")
					if result.get("kind") != "unhandled":
						printerr("Lost ", hook, " at ", ref, " result ", result.get("kind"))
						return false
					checked += 1
	print("OTA hooks checked ", checked, " lines ", lines, " read comparisons ", lines * masks.size())
	return checked == 128093 and lines == 18007


func _same_read(reader: Session, ref: Dictionary, step: Dictionary, mask: Variant) -> bool:
	var profile := {"np_r10_page_read": {"keep": true}, "ot_flags": {"other": 1}}
	if mask != null:
		profile.side_ota_read_slots = {ref.scene: mask, "keep": "2"}
		profile.side_ota_read_count = 8
	reader._reference = ref
	reader._state = {"ot": {"parent": {}}, "side": {"OTA": {"flags": {"x": 1}}}, "profile": profile}
	var before := var_to_bytes(reader._state)
	var side := _session._side_host
	var full: Dictionary = side.call("after_line", ref, step, reader._state.duplicate(true), "epoch", "visit")
	var result := reader._ota_line_plan(side, step)
	if result.is_empty() or var_to_bytes(reader._state) != before:
		return false
	var next: Dictionary = result.get("ota_read_state", reader._state)
	return full == result.plan.merged({"state": next}) and var_to_bytes(full.state) == var_to_bytes(next)


func _custom_route() -> bool:
	var custom := OtherRoute.new()
	_session._hosts.append(custom)
	_session._reference = {"source": "OT", "scene": "s01_05.sob", "step": "cue"}
	_session._state = {"profile": {"other": {"marker": false}}}
	var cue := {"kind": "action", "id": "cue", "command": "stage.sprite_show"}
	var action := _session._host_plan(&"resolve", cue)
	_session._hosts.pop_back()
	if action.get("owner") != custom or not action.plan.state.profile.other.marker \
			or _session._state.profile.other.marker or cue.command != "stage.sprite_show" \
			or _session._reference.scene != "s01_05.sob":
		return false
	var side := _session._side_host
	var story: Object = side.ota
	side.ota = OtherRoute.new()
	_session._reference = {"source": "OTA", "scene": "31_1", "step": "line-1"}
	_session._state = {"profile": {"other": {"marker": false}}}
	var result := _session._host_plan(&"after_line", {"id": "line-1"})
	side.ota = story
	return result.get("owner") == side and result.plan.state.profile.other.marker \
			and not _session._state.profile.other.marker and not result.has("ota_read_state")


func _event_ownership() -> bool:
	var session := Session.new()
	session._reference = {"source": "OT", "scene": "s01_05.sob", "step": "cue"}
	session._ot_host = NextAction.new()
	var step := {"kind": "action", "id": "cue", "command": "stage.sprite_show", "wait": "complete",
		"args": {"rows": [{"value": "source"}]}}
	var original := step.duplicate(true)
	var operation := {"tag": ["unit"]}
	session._offer_action(step, step, "step", session._ot_host, {"operation_id": operation})
	var event := session.current()
	operation.tag.clear()
	step.args.rows.clear()
	event.args.rows[0].value = "caller"
	if event.action.args.rows != original.args.rows:
		return false
	event.action.args.rows.clear()
	event.reference.clear()
	var retry := session.current()
	for wrong in [{"epoch": [9]}, {"visit_id": 0}, {"operation_id": "old"}, {"ok": "yes"},
			{"status": 1}, {"status": {}}, {"status": &"submitted"}]:
		if session.complete(event.token, {"ok": true}.merged(wrong, true)) != retry:
			return false
	if retry.args != original.args or retry.action.args != original.args \
			or retry.operation_id != {"tag": ["unit"]} or retry.action.operation_id != retry.operation_id \
			or retry.reference.step != original.id or session._resume.step != original:
		return false
	var receipt := {"ok": true, "operation_id": retry.operation_id, "rows": [1, 2]}
	var next := session.complete(retry.token, receipt)
	return next.get("kind") == "action" and next.token != retry.token \
			and next.action.args.rows[0].value == "owner" and receipt.rows == [1, 2] \
			and session._resume.step == original and session.current() == next


func _advance_lines() -> bool:
	var menu := Menu.new()
	var rating := Rating.new()
	if not menu.configure(Paths.flow_dir(), Paths.root().path_join("prelude-chapters")) \
			or not rating.configure(Paths.root()) or rating.chapter_locked(CHAPTER):
		return false
	var mark: Dictionary = menu.selection(CHAPTER, null, {}).get("bookmark", {})
	if mark.is_empty() or not rating.protected_interval(mark.runtime.reference).is_empty():
		return false
	_session.set_age_rating(rating, true)
	_session.ota_line_read_added.connect(func() -> void: _added += 1)
	_session.load_profile({"np_r10_page_read": {"keep": true}})
	var saved := var_to_bytes(mark)
	for visit in 2:
		var event := _session.restore(mark.runtime, true)
		for i in 4:
			if event.get("kind") != "line" or not event.has("ota_source_line") \
					or event.ota_source_line.was_read != (visit == 1):
				return false
			var snapshot := _session.snapshot()
			var saved_step: Dictionary = snapshot.resume.step.duplicate(true)
			snapshot.resume.step.clear()
			snapshot.event.ota_source_line.clear()
			if saved_step.is_empty() or _session._resume.step != saved_step or _session.current() != event:
				return false
			var prior: Dictionary = _session._state.profile
			var bytes := var_to_bytes(prior)
			var pc: int = event.ota_source_line.wait_pc
			for invalid in [{"ota_wait_pc": pc + 1, "confirmed": true},
					{"ota_wait_pc": str(pc), "confirmed": true}, {"ota_wait_pc": pc, "confirmed": 1}]:
				if _session.advance(invalid) != event:
					return false
			event = _session.advance({"ota_wait_pc": float(pc), "confirmed": true}, true)
			if bytes != var_to_bytes(prior) or _added != (i + 1 if visit == 0 else 4):
				return false
		if event.get("kind") != "action" or _session.profile().get("side_ota_read_count") != 4:
			return false
	return var_to_bytes(mark) == saved and _session.profile().np_r10_page_read == {"keep": true}


func _profiles() -> bool:
	var session := Session.new()
	session._cg_writes._flags = {"pinned": true}
	session._otv_cg_caps = Gallery.new()
	session._otv_cg_caps._flags = {"pinned": true}
	var old := {"ot_flags": {"pinned": 1, "other": 1}, "otv_cg_flags": {"pinned": 1},
			"left": [{"nested": [1]}], "right": [0]}
	var incoming := {"ot_flags": {"pinned": 0, "other": 0}, "otv_cg_flags": {"pinned": 0}, "right": [2]}
	var sealed := var_to_bytes([old, incoming])
	session._profile = old
	session._state = {"profile": incoming}
	var merged := session.profile()
	if merged.ot_flags != {"pinned": 1, "other": 0} or merged.otv_cg_flags != {"pinned": 1} \
			or merged.right != [2] or merged.left != old.left:
		return false
	merged.left[0].nested.append(3)
	merged.right.clear()
	if session._profile.left != old.left or session._profile.right != incoming.right:
		return false
	session._profile.left[0].nested.clear()
	session._profile.right.clear()
	session._profile.ot_flags.clear()
	session._profile.otv_cg_flags.clear()
	if var_to_bytes([old, incoming]) != sealed:
		return false
	session.load_profile(incoming)
	return session.profile() == incoming
