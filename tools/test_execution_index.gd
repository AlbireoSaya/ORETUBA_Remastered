extends SceneTree
## Only synthetic temporary files. A failed reload must not expose a prior
## root, its scene table, or a partially admitted OTA overlay.
const Prelude := preload("res://execution_store.gd")
const Story := preload("res://formal/vendor/execution_store.gd")
const Trial := preload("res://formal/trial_ota_store.gd")
const START := {"source": "OT", "scene": "demo", "step": "first"}
const END := {"source": "OT", "scene": "demo", "step": "last"}


class Menu extends RefCounted:
	var reply: Variant

	func plan_ot_choice(_epoch, _node, _offset, _row, _flags, _live):
		return reply


class RevisionView extends RefCounted:
	var document: Variant

	func load_scene(_scene):
		return document


var _root := ""
var _path := ""
var _checks := 0
var _failures := 0


func _check(ok: bool, label: String) -> void:
	_checks += 1
	if not ok:
		_failures += 1
		printerr("FAIL execution index ", label)


func _write(file: String, data: Dictionary) -> bool:
	var stream := FileAccess.open(file, FileAccess.WRITE)
	return stream != null and stream.store_string(JSON.stringify(data))


func _initialize() -> void:
	var scratch := DirAccess.create_temp("execution-index")
	if scratch == null:
		quit(2)
		return
	_root = scratch.get_current_dir()
	_path = _root.path_join("manifest.json")
	var scene := _root.path_join("demo.json")
	var steps := [{"id": "first", "kind": "choice", "options": [{"id": "go", "target": END}]},
			{"id": "last", "kind": "end"}]
	var document := {"schema": "vn-execution/1", "source": "OT", "scene": "demo", "entry": "first", "steps": steps}
	if not _write(scene, document):
		quit(2)
		return
	var row := {"source": "OT", "scene": "demo", "file": "demo.json", "sha256": FileAccess.get_sha256(scene)}
	var manifest := {"schema": "vn-execution/1", "entry": START, "scenes": [row]}
	for store in [Prelude.new(), Story.new()]:
		_reload(store, manifest)
		_damaged_steps(store, document)
		_branches(store)
		_host(store)
		_menu(store)
		_text(store)
		if store is Prelude:
			var original: Dictionary = store.load_registered_scene("OT", "demo", scene, row.sha256)
			_check(not original.is_empty() and original.is_read_only(), "registered scene")
			_check(not store.open_manifest(_path, _root, "0".repeat(64)) and store.entry().is_empty()
					and store.load_registered_scene("OT", "demo", scene, row.sha256).is_empty(), "changed registration")
		else:
			_projection(store)
	_check(_write(_path, manifest), "write trial")
	var trial := Trial.new()
	_check(not trial.open_manifest(_path, _root) and not trial.last_error.is_empty(), "incomplete OTA")
	_check(trial.entry().is_empty() and trial.load_scene("OT", "demo").is_empty(), "partial OTA exposed")
	print("Execution index ", _checks, " checks, errors ", _failures)
	quit(1 if _failures else 0)


func _reload(store: RefCounted, manifest: Dictionary) -> void:
	for defect in ["missing", "duplicate", "checksum", "entry", "root", "identity"]:
		_check(_write(_path, manifest) and store.open_manifest(_path, _root), "valid " + defect)
		var scene: Dictionary = store.load_scene("OT", "demo")
		_check(store.entry() == START and store.next_reference(scene, "first", "go") == END, "valid step " + defect)
		var bad := manifest.duplicate(true)
		match defect:
			"duplicate": bad.scenes.append(bad.scenes[0])
			"checksum": bad.scenes[0].sha256 = ["wrong type"]
			"entry": bad.entry.scene = "unknown"
			"root": bad.scenes[0].file = "../demo.json"
			"identity": bad.schema = 3
		_check(_write(_path, bad), "damaged fixture " + defect)
		var path := _path + ".absent" if defect == "missing" else _path
		_check(not store.open_manifest(path, _root) and not store.last_error.is_empty(), "accepted " + defect)
		_check(store.entry().is_empty(), "old entry " + defect)
		_check(store.load_scene("OT", "demo").is_empty(), "old scene " + defect)
	_check(_write(_path, manifest) and store.open_manifest(_path, _root) and store.entry() == START, "recover")


func _branches(store: RefCounted) -> void:
	for kind: String in ["choice", "branch"]:
		var field := "options" if kind == "choice" else "cases"
		var step := {"kind": kind, "id": "select"}
		var scene := {"steps": [step]}
		step[field] = [{"id": "go", "target": END}]
		_check(store.next_reference(scene, "select", "go") == END, kind)
		for rows in [null, 7, [null], [{}], [{"id": 3}], [{"id": "go", "target": false}]]:
			step[field] = rows
			var result: Variant = store.next_reference(scene, "select", "go")
			_check(result is Dictionary and result.is_empty() and not store.last_error.is_empty(), "invalid " + kind)


func _damaged_steps(store: RefCounted, document: Dictionary) -> void:
	for steps in [false, [null], [{}], [{"id": 2, "kind": "line"}]]:
		var scene := {"steps": steps}
		var entry: Variant = store.step_at(scene, "bad")
		_check(entry is Dictionary and entry.is_empty() and not store.last_error.is_empty(), "broken step lookup")
	for step in [false, null, {}, {"id": " "}, {"id": 3, "kind": "end"}, {"id": "x", "kind": false},
			{"id": "x", "kind": "unknown"}, {"id": "first", "kind": "end"}]:
		var bad := document.duplicate(true)
		bad.steps.append(step)
		var result: Variant = store._validate_scene(bad, "OT", "demo", "test", {})
		_check(result is Dictionary and result.is_empty() and not store.last_error.is_empty(), "bad step accepted")
	var correct: Dictionary = store.load_scene("OT", "demo")
	_check(store.step_at(correct, "first").get("id") == "first", "step lookup recovery")


func _projection(store: Story) -> void:
	var scene := store.load_scene("OT", "demo")
	var original: Array = scene.steps
	var inserted := {"id": "added", "kind": "end"}
	original.reverse()
	_check(is_same(store.step_at(scene, "first"), original[1]), "reordered step")
	original.insert(0, inserted)
	_check(is_same(store.step_at(scene, "last"), original[1]), "inserted step")
	original.remove_at(0)
	_check(store.step_at(scene, "added").is_empty(), "removed step")
	original[0] = inserted
	_check(is_same(store.step_at(scene, "added"), inserted), "same length replacement")
	scene.steps = [original[1], inserted]
	_check(is_same(store.step_at(scene, "first"), scene.steps[0]) and store.step_at(scene, "last").is_empty(),
			"replacement array")
	scene.steps[0] = null
	_check(store.step_at(scene, "first").is_empty(), "damaged cached step")
	scene.steps[0] = original[1]
	_check(is_same(store.step_at(scene, "first"), original[1]), "recover damaged cached step")
	var view := RevisionView.new()
	store.install_np_r10_view(view)
	var target := {"source": "NP", "scene": "demo", "step": "target"}
	view.document = {"schema": "vn-execution/1", "source": "NP", "scene": "demo", "entry": "start",
			"np_r10_sha256": Story.NP_R10_SHA, "steps": [{"id": "start", "kind": "action", "np_next": target},
			{"id": "skip", "kind": "end"}, {"id": "target", "kind": "end"}]}
	var projected := store.load_scene("NP", "demo", Story.NP_R10_SHA)
	_check(store.next_reference(projected, "start") == target, "NP projected next step")
	view.document = false
	_check(store.load_scene("NP", "demo", Story.NP_R10_SHA).is_empty(), "broken view")
	view.document = projected
	_check(not store.open_manifest(_path + ".absent", _root) and store.load_scene("NP", "demo", Story.NP_R10_SHA).is_empty(),
			"failed reload left prior view")


func _host(store: RefCounted) -> void:
	var step := {"kind": "dispatch", "id": "host", "resolver": "choice", "args": {}, "candidates": [END]}
	var scene := {"source": "OT", "scene": "demo", "steps": [step]}
	var frame := {"epoch": "one", "visit_id": "two", "stack_frame_id": "three",
			"callee": {"source": "OT", "scene": "demo"}, "resume": END}
	_check(store.accept_host_target(scene, "host", END) == END, "legal dispatch")
	for kind in ["dispatch", "call", "return"]:
		step.kind = kind
		step.candidates = false
		var result: Variant = store.accept_host_return(scene, "host", END, frame, frame) if kind == "return" \
				else store.accept_host_target(scene, "host", END)
		_check(result is Dictionary and result.is_empty() and not store.last_error.is_empty(), "invalid host " + kind)
	step.candidates = [END]
	_check(store.accept_host_return(scene, "host", END, frame, frame) == END, "legal return")
	for field in ["callee", "resume"]:
		var changed := frame.duplicate(true)
		changed[field] = 7
		var invalid: Variant = store.accept_host_return(scene, "host", END, frame, changed)
		_check(invalid is Dictionary and invalid.is_empty() and not store.last_error.is_empty(), "invalid " + field)
	step.kind = "call"
	step.target = END
	step.resume = START
	_check(store.accept_host_target(scene, "host", END) == END, "legal call")
	step.erase("resume")
	var broken: Variant = store.accept_host_target(scene, "host", END)
	_check(broken is Dictionary and broken.is_empty() and not store.last_error.is_empty(), "missing resume")


func _menu(store: RefCounted) -> void:
	var flow := Menu.new()
	var args := {"node_id": "OT:demo", "menu_offset": 1}
	var step := {"kind": "dispatch", "id": "menu", "resolver": "ot.plan_choice", "args": args, "candidates": [END]}
	var scene := {"source": "OT", "scene": "demo", "steps": [step]}
	var plan := {"target": "OT:demo"}
	plan.make_read_only()
	flow.reply = plan
	var result: Variant = store.plan_ot_choice(scene, "menu", flow, "one", 0, {}, true)
	_check(result is Dictionary and result.get("target") == END and plan.target == "OT:demo", "immutable menu")
	for reply in [false, {}, {"target": 3}, {"target": "OT:outside"}]:
		flow.reply = reply
		result = store.plan_ot_choice(scene, "menu", flow, "one", 0, {}, true)
		_check(result is Dictionary and result.is_empty() and not store.last_error.is_empty(), "invalid flow result")
	flow.reply = plan
	for bad in [{}, {"node_id": 3, "menu_offset": 1}, {"node_id": "OT:demo", "menu_offset": 0.5}]:
		step.args = bad
		result = store.plan_ot_choice(scene, "menu", flow, "one", 0, {}, true)
		_check(result is Dictionary and result.is_empty() and not store.last_error.is_empty(), "broken menu")
	step.args = args
	for candidates in [false, [null], [{}]]:
		step.candidates = candidates
		result = store.plan_ot_choice(scene, "menu", flow, "one", 0, {}, true)
		_check(result is Dictionary and result.is_empty() and not store.last_error.is_empty(), "broken destinations")


func _text(store: RefCounted) -> void:
	var file := _root.path_join("script.json")
	var line := {"seq": 1, "lineno": 2, "index": 0, "cn": "test", "speaker": "actor"}
	var body := {"scene_id": "demo", "lines": [line]}
	_check(_write(file, body), "manuscript fixture")
	var window := {"file": "script.json", "offset": 0, "length": FileAccess.get_file_as_bytes(file).size(),
			"sha256": FileAccess.get_sha256(file), "legacy_scene_id": "demo"}
	var reference := {"seq": 1, "lineno": 2, "index": 0}
	var scene := {"source": "OT", "scene": "demo", "text_source": window}
	var step := {"kind": "line", "id": "first", "line_ref": reference}
	var method := "_evidence_line" if store is Story else "read_line"
	var good: Dictionary = store.call(method, scene, step)
	_check(good.get("text") == "test" and good.get("speaker") == "actor", "manuscript result")
	for key in ["seq", "index", "lineno"]:
		var saved: Variant = reference[key]
		reference[key] = "invalid"
		var error: Variant = store.call(method, scene, step)
		_check(error is Dictionary and error.is_empty() and not store.last_error.is_empty(), "wrong " + key)
		reference[key] = saved
	for key in ["length", "offset", "legacy_scene_id"]:
		var saved: Variant = window[key]
		window[key] = 1e99
		var error: Variant = store.call(method, scene, step)
		_check(error is Dictionary and error.is_empty() and not store.last_error.is_empty(), "invalid " + key)
		window[key] = saved
	window.erase("legacy_scene_id")
	var invalid: Variant = store.call(method, scene, step)
	_check(invalid is Dictionary and invalid.is_empty() and not store.last_error.is_empty(), "missing legacy identity")
	step.line_ref = window
	invalid = store.call(method, scene, step)
	_check(invalid is Dictionary and invalid.is_empty() and not store.last_error.is_empty(), "missing text field")
	step.line_ref = reference
	var bad_file := _root.path_join("bad.json")
	_check(_write(bad_file, {"scene_id": "demo", "lines": [null]}), "damaged manuscript")
	scene.text_source = {"file": "bad.json", "offset": 0, "length": FileAccess.get_file_as_bytes(bad_file).size(),
			"sha256": FileAccess.get_sha256(bad_file), "legacy_scene_id": "demo"}
	invalid = store.call(method, scene, step)
	_check(invalid is Dictionary and invalid.is_empty() and not store.last_error.is_empty(), "invalid row")
	for broken in [7, [null], [{}]]:
		scene.native_lines = broken
		invalid = store.read_native_line(scene, "first")
		_check(invalid is Dictionary and invalid.is_empty() and not store.last_error.is_empty(), "invalid native line")
	var legacy := _root.path_join("legacy.json")
	line.index = null
	_check(_write(legacy, {"scene_id": "demo", "lines": [line]}), "optional index fixture")
	scene.text_source = {"file": "legacy.json", "offset": 0, "length": FileAccess.get_file_as_bytes(legacy).size(),
			"sha256": FileAccess.get_sha256(legacy), "legacy_scene_id": "demo"}
	reference.index = null
	var accepted: Dictionary = store.call(method, scene, step)
	_check(accepted.get("text") == "test", "optional index")
