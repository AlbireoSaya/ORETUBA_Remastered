extends SceneTree
## Validate the entire chapter return path before a saved NP page replaces a live visit.
const Session := preload("res://formal/session.gd")
const Chapters := preload("res://formal/cleared_chapter_select.gd")
const Paths := preload("res://formal/data_paths.gd")
const Stage := preload("res://formal/np_r10_presentation.gd")
var session := Session.new()
var checks := 0
var errors := 0
var rejected := 0


func _initialize() -> void:
	_run.call_deferred()


func _check(ok: bool, label: String) -> void:
	checks += 1
	if not ok:
		errors += 1
		if errors <= 12:
			printerr("FAIL ", label)


func _reject(copy: Dictionary, label: String) -> void:
	var live := session.current()
	var accepted := session.validate_snapshot(copy)
	var result := session.restore(copy)
	_check(not accepted and result.get("kind") == "blocked" and session.current() == live, label)
	rejected += 1


func _chapters(menu: Chapters) -> void:
	var count := 0
	for id: String in menu._bookmarks._entries:
		if not id.begins_with("NP:"):
			continue
		var directory := menu._directory
		var ticket := menu._bookmarks.resolve(id, directory.chapters[id], directory.picture_sources.get(id, ""))
		var saved: Dictionary = ticket.get("bookmark", {}).get("runtime", {})
		if saved.get("stack", []).size() != 2 or not session.validate_snapshot(saved):
			_check(false, id + " missing chapter record")
			continue
		count += 1
		var line := session.restore(saved)
		_check(line.kind == "line" and line.step == saved.reference.step, id + " display")
		var current := session.snapshot()
		_check(current.epoch != saved.epoch and session.validate_snapshot(current), id + " resave")
		for damage in ["root", "chapter", "both", "order", "skipped", "retired", "old", "revision", "missing"]:
			var copy := current.duplicate(true)
			match damage:
				"root": copy.stack.pop_front()
				"chapter": copy.stack.pop_back()
				"both": copy.stack.clear()
				"order": copy.stack.reverse()
				"skipped": copy.stack.back().skipped = true
				"retired": copy.stack.front().body_retired = true
				"old": copy.state.side.NP.epoch = saved.epoch
				"revision": copy.state.side.NP.erase("np_r10_sha256")
				"missing": copy.state.side.erase("NP")
			_reject(copy, id + " " + damage)
		if count == 1:
			for key in ["entry", "resume", "callee", "entry_detour", "framework_return", "role",
					"np_phase", "caller", "visit_id", "skipped", "epoch"]:
				var copy := current.duplicate(true)
				copy.stack.back()[key] = 2
				_reject(copy, id + " invalid " + key)
	_check(count == 26, "chapter count")


func _read_choice() -> void:
	session.load_profile({"np_r10_completed_chapters": ["a01_a0"]})
	session.set_np_r10_settings({"ask_read_skip": true})
	var menu := session.boot("np-asuka")
	_check(menu.kind == "choice" and session.validate_snapshot(session.snapshot()), "work menu")
	var start := session.choose("np-work-1")
	_check(start.get("step") == "start_oretuba/CODE/468", "start")
	if start.get("kind") != "action":
		return
	var stage := Stage.new()
	root.add_child(stage)
	var ref: Dictionary = start.reference.merged({"epoch": start.epoch, "visit_id": start.visit_id})
	var context := session.np_r10_live_context.bind(start.action.np_request)
	var receipt := await stage.run(stage, ref, start.action, context)
	stage.free()
	var prompt := session.complete(start.token, receipt)
	_check(prompt.kind == "choice" and prompt.step == "start_oretuba/CODE/560", "read prompt")
	if prompt.kind != "choice":
		return
	var saved := session.snapshot()
	session.set_np_r10_settings({"ask_read_skip": false})
	_check(session.validate_snapshot(saved), "restore with changed setting")
	for key in ["node", "visit_id", "epoch", "missing"]:
		var copy := saved.duplicate(true)
		if key == "missing":
			copy.state.side.NP.erase("active_read_choice")
		else:
			copy.state.side.NP.active_read_choice[key] = "old"
		_reject(copy, "read prompt " + key)
	for skip in [false, true]:
		var offered := session.restore(saved)
		_check(offered.get("kind") == "choice" and offered.epoch != saved.epoch, "rebased offer")
		var target := session.choose("np-read-yes" if skip else "np-read-no")
		_check(target.get("step") == ("framework/CODE/7140" if skip else "a01_a0/CODE/56"), "resume from prompt")


func _run() -> void:
	var menu := Chapters.new()
	if not menu.configure(Paths.flow_dir(), Paths.root().path_join("prelude-chapters")):
		quit(2)
		return
	_chapters(menu)
	await _read_choice()
	print("NP chapter returns rejected ", rejected, " checks ", checks, " errors ", errors)
	quit(int(errors != 0))
