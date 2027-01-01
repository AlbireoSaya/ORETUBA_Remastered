extends SceneTree
## Reach both kinds of original menu from installed chapter records.
## Unrelated dialogue, audio and picture commands use test receipts.
const Session := preload("res://formal/session.gd")
const Chapters := preload("res://formal/cleared_chapter_select.gd")
const Player := preload("res://formal/player.gd")
const Manuscript := preload("res://formal/manuscript.gd")
var session := Session.new()
var player := Player.new()
var cancelled := {}
var checks := 0
var errors := 0


func _initialize() -> void:
	_run.call_deferred()


func _check(ok: bool, label: String) -> void:
	checks += 1
	if not ok:
		errors += 1
		printerr("FAIL ", label)


func _menu(scene: String) -> Dictionary:
	var ticket := session.cleared_chapter_selection("OTA:" + scene, Chapters.DOMAIN)
	if ticket.get("kind") != "bookmark":
		return {}
	var state := session.restore(ticket.bookmark.runtime, true)
	for step in 240:
		if state.get("scene") != scene:
			return {}
		match state.kind:
			"line":
				state = session.advance({"confirmed": true, "ota_wait_pc": state.ota_source_line.wait_pc}, true)
			"action":
				var action: Dictionary = state.action
				if action.get("command") not in ["ota.chapter_visual", "audio.ota_chapter", "ota.chapter_message"]:
					return {}
				state = session.complete(state.token, {"ok": true, "site": action.origin.site.offset,
					"epoch": state.epoch, "visit_id": state.visit_id})
			"choice":
				return session.snapshot()
			_:
				return {}
	return {}


func _legacy(saved: Dictionary, scene: String) -> void:
	var old := saved.duplicate(true)
	old.event.erase("ota_choice_cancel")
	_check(Manuscript.localize_menu(old.event, old.reference, true), scene + " previous translation")
	var restored := session.restore(old)
	_check(restored.get("kind") == "choice" and restored.get("options") == saved.event.options, scene + " labels")
	if restored.get("kind") != "choice":
		return
	var before := session.snapshot()
	player._state = restored
	cancelled = {}
	for down: bool in [true, false]:
		var key := InputEventKey.new()
		key.keycode = KEY_ESCAPE
		key.pressed = down
		_check(player._consume_ota_choice_cancel(key, down, "esc"), scene + " consume Esc")
	_check(cancelled.get("step") == restored.step and cancelled.get("epoch") == restored.epoch, scene + " cancel")
	_check(session.snapshot() == before and before.event.get("ota_choice_cancel") == true \
		and session.validate_snapshot(before), scene + " cancel kept selection and G285")
	var options: Array = saved.resume.step.args.choice.options
	for row: Dictionary in options:
		var offer := session.restore(before)
		_check(offer.get("kind") == "choice" and offer.get("ota_choice_cancel") == true, scene + " reloaded menu")
		var result := session.choose(row.id)
		var local: Dictionary = session._state.side.OTA
		_check(result.get("kind") != "blocked" and local.selected.get(scene) == row.row \
			and local.flags.get("285") == row.write.value, scene + " " + row.id)
		if scene == "13_3c0":
			_check(result.get("scene") == row.target.scene, scene + " branch " + row.id)


func _damaged(saved: Dictionary, scene: String) -> void:
	var special := scene == "13_3c0"
	var field := "route13_choice" if special else "native_graph_choice"
	var read_slot := "read_slot" if special else "choice_read_slot"
	var cases := ["reverse", "disabled", "omitted", "number", "empty", "foreign_slot", "visit", "position",
		"cancel", "handler", "site", "flags", "selected"]
	if not special:
		cases.append_array(["evidence", "binding", "next", "stamp"])
	for kind in cases:
		var copy := saved.duplicate(true)
		var wait: Dictionary = copy.state.side.OTA[field]
		match kind:
			"handler": copy.resume.owner = ""
			"site":
				copy.native_cursor.site = true
				copy.event.native_cursor.site = true
			"flags", "selected": copy.state.side.OTA[kind] = 4
			"evidence": wait.evidence[1] = 4
			"binding": wait.binding = 1
			"next": wait.next_site = 0
			"stamp": wait.evidence[3].record_sha256 = 5
			"reverse":
				wait.options.reverse()
				copy.event.options.reverse()
			"disabled", "omitted", "number", "empty":
				for rows: Array in [wait.options, copy.event.options]:
					for row: Dictionary in rows:
						match kind:
							"disabled": row.enabled = false
							"omitted": row.erase("enabled")
							"number": row.enabled = 1
							"empty": row.text = ""
			"foreign_slot": wait[read_slot] = 99999
			"visit": wait.visit_id = "old"
			"position": wait["position" if special else "phase"] = 0
			"cancel": copy.event.ota_choice_cancel = false
		var before := session.current()
		var accepted := session.validate_snapshot(copy)
		var event := session.restore(copy)
		_check(not accepted and event.get("kind") == "blocked" and session.current() == before, scene + " " + kind)


func _run() -> void:
	player._playing = true
	player.ota_choice_cancelled.connect(func(ref: Dictionary): cancelled = ref)
	for scene in ["13_3c0", "24_2b"]:
		var saved := _menu(scene)
		_check(not saved.is_empty() and session.validate_snapshot(saved), scene + " menu")
		if not saved.is_empty():
			_damaged(saved, scene)
			_legacy(saved, scene)
	player.free()
	print("OTA menu recovery checks ", checks, " errors ", errors)
	quit(int(errors != 0))
