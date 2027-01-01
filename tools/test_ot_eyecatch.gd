extends SceneTree
## Check the paired stage receipts and the exact child request. No story
## content is displayed and no receipt is submitted to the presentation.
const Session := preload("res://formal/session.gd")
const Scope := preload("res://formal/ot_native_eyecatch_scope.gd")
const Paths := preload("res://formal/data_paths.gd")
const Tables := preload("res://fast/extra.gd")
const Eye14A := preload("res://formal/ot_eyecatch_14a.gd")
var _session := Session.new()
var _errors := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	if "--bench-recipes" in OS.get_cmdline_user_args():
		_measure_recipes()
		return
	if not _session._prepare():
		printerr("Cannot prepare session")
		quit(1)
		return
	var original: Variant = Tables.document(Paths.root().path_join(Scope.FILE))
	if (not original is Dictionary or original.get("schema") != "wingless-ot-native-eyecatch/1"
			or original.get("scenes", {}).size() != Scope.PARENTS.size()):
		printerr("Invalid OT recipe document")
		quit(1)
		return
	var retained := 0
	for scene: String in Scope.PARENTS:
		var recipe := Scope.recipe_for(Paths.root(), scene)
		if (recipe.is_empty() or not Scope.inline_dispatch(recipe)
				or var_to_bytes(recipe) != var_to_bytes(original.scenes.get(scene))):
			printerr("Missing or changed OT recipe ", scene)
			quit(1)
			return
		_check_scene(recipe, false)
		if not Scope.retained_pair(recipe).is_empty():
			_check_scene(recipe, true)
			retained += 1
	_check_revalidation(Scope.recipe_for(Paths.root(), Scope.PARENTS.keys()[0]))
	_check_special()
	print("OT eyecatch scenes ", Scope.PARENTS.size(), " retained pairs ", retained, " errors ", _errors)
	quit(0 if _errors == 0 and retained > 0 else 1)


func _measure_recipes() -> void:
	# Time just the lookup. Include every field, its type and order in
	# the digest, including the separate 14a recipe at the end.
	var trace := HashingContext.new()
	trace.start(HashingContext.HASH_SHA256)
	var directory := Paths.root()
	var times: Array[int] = []
	var memory := OS.get_static_memory_usage()
	var total := 0
	for scene: String in Scope.PARENTS:
		var start := Time.get_ticks_usec()
		var recipe := Scope.recipe_for(directory, scene)
		var elapsed := Time.get_ticks_usec() - start
		times.append(elapsed)
		total += elapsed
		trace.update(var_to_bytes(recipe))
	var retained := OS.get_static_memory_usage() - memory
	trace.update(var_to_bytes(Scope.recipe_for(directory, Eye14A.SCENE)))
	var digest := trace.finish().hex_encode()
	var first := times[0]
	times.sort()
	print("RECIPES ", JSON.stringify({"count": times.size(), "total_us": total, "first_us": first,
			"median_us": times[times.size() >> 1], "p95_us": times[int(times.size() * .95)],
			"memory": retained, "digest": digest}))
	quit(0 if digest == "dc04a0c7274c633543907ca78aaa50bf03b161c907d3bfca7d84a793d6463fd5" else 1)


func _check(ok: bool, detail: String) -> void:
	if not ok:
		printerr("FAIL ", _session._reference.get("scene", ""), " ", detail)
		_errors += 1


func _cue(scene: String, pc: Variant, helper: int) -> Dictionary:
	return {"command": "ot.stage_approx", "verified_source_cue": true,
			"id": "ot-approx:%s:%d" % [scene, int(pc)],
			"origin": {"system": "original_source",
				"site": {"coordinate": "SOB_CODE", "offset": pc, "callee": helper}},
			"source_flags": {"864": 0, "905": 0},
			"args": {"source_gates": [{"flag": 905, "equals": 0}, {"flag": 864, "not_equals": 0}]}}


func _note(cue: Dictionary) -> void:
	var status := "ot_stage_approx_guard_skipped" if cue.has("approx_guard_skip") else "ot_stage_approx_complete"
	_session._note_native_ot_eyecatch_predecessor(cue, {"status": status, "program_id": cue.id})


func _reset_scene(recipe: Dictionary) -> void:
	var scene: String = recipe.scene
	_session._product = "main"
	_session._normal_source_origin_known = true
	_session._epoch = "test"
	_session._visit_id = "17"
	_session._reference = {"source": "OT", "scene": scene, "step": recipe.before}
	_session._state = {"ot": {"flags": {"864": 0, "892": 0, "905": 0, "914": 0, "915": 0}}}
	_session._stack.clear()
	_session._native_eye_ready = {}
	_session._native_eye_g864_first = {}
	_session._approx_completed = {recipe.before: "17"}


func _check_scene(recipe: Dictionary, retained: bool) -> void:
	_reset_scene(recipe)
	var scene: String = recipe.scene
	var cue := _cue(scene, int(recipe.before_pc), 105816)
	_note(_cue(scene, float(recipe.before_pc) + 1., 105816))
	_check(not _session._offer_native_ot_eyecatch(cue, true), "unrelated cue armed a transition")
	if retained:
		var pair := Scope.retained_pair(recipe)
		var first := _cue(scene, float(pair[0]), 106396)
		first.approx_guard_skip = true
		cue.approx_guard_skip = true
		_note(cue)
		_check(_session._native_eye_ready.is_empty(), "missing first receipt")
		_note(first)
		var invalid := cue.duplicate(true)
		invalid.source_flags["864"] = 1
		_note(invalid)
		_check(_session._native_eye_ready.is_empty(), "invalid retained flags")
	_note(cue)
	_session._visit_id = "18"
	_check(not _session._offer_native_ot_eyecatch(cue, true), "stale visit")
	_session._visit_id = "17"
	_session._state.ot.native_eyecatch_return = {"scene": scene, "epoch": "test", "visit_id": "17"}
	_check(not _session._offer_native_ot_eyecatch(cue, true), "repeated return")
	_session._state.ot.erase("native_eyecatch_return")
	var accepted := _session._offer_native_ot_eyecatch(cue, true)
	_check(accepted, "missing predecessor, retained=%s" % retained)
	if accepted:
		var event := _session.current()
		_check(Scope.for_action(Paths.root(), event, event.action) == recipe, "invalid child")
		_check(event.action.args.get("retained_G864_zero", false) == retained, "wrong dispatch")


func _write(path: String, text: String) -> bool:
	var target := FileAccess.open(path, FileAccess.WRITE)
	if target == null:
		return false
	var written := target.store_string(text)
	target.close()
	return written


func _check_revalidation(recipe: Dictionary) -> void:
	_reset_scene(recipe)
	var cue := _cue(recipe.scene, float(recipe.before_pc), 105816)
	var scratch := DirAccess.create_temp("wingless-eye")
	if scratch == null:
		_check(false, "temporary directory")
		return
	var text := FileAccess.get_file_as_string(Paths.root().path_join(Scope.FILE))
	# Same length, still valid JSON. Only the scratch copy may be changed.
	# Damage outside the requested scene must also invalidate this recipe.
	var damaged := text.replace('"schema"', '"Schema"')
	var path := scratch.get_current_dir().path_join(Scope.FILE)
	if damaged == text or not _write(path, text):
		_check(false, "copy recipe")
		return
	var previous := Paths._selected
	Paths._selected = scratch.get_current_dir()
	_note(cue)
	_check(not _session._native_eye_ready.is_empty(), "valid copy")
	_check(_write(path, damaged), "damage copy")
	_check(not _session._offer_native_ot_eyecatch(cue, true), "changed recipe still dispatched")
	_session._native_eye_ready = {}
	_note(cue)
	_check(_session._native_eye_ready.is_empty(), "changed recipe still armed")
	_check(_write(path, text), "restore copy")
	_note(cue)
	_check(_session._offer_native_ot_eyecatch(cue, true), "valid recipe did not recover")
	Paths._selected = previous
	_check_copy(scratch, Scope.FILE, recipe)


func _check_special() -> void:
	var text := FileAccess.get_file_as_string(Paths.root().path_join(Eye14A.RECIPE_FILE))
	var original: Variant = JSON.parse_string(text)
	var recipe := Scope.recipe_for(Paths.root(), Eye14A.SCENE)
	if not original is Dictionary or recipe.is_empty() or var_to_bytes(recipe) != var_to_bytes(original.get("recipe")):
		_check(false, "14a recipe")
		return
	var scratch := DirAccess.create_temp("wingless-eye-special")
	if scratch == null:
		_check(false, "14a temporary directory")
		return
	var path := scratch.get_current_dir().path_join(Eye14A.RECIPE_FILE)
	_check(_write(path, text.replace('"schema"', '"Schema"')), "14a damage")
	_check(Scope.recipe_for(scratch.get_current_dir(), Eye14A.SCENE).is_empty(), "14a damaged file")
	_check_copy(scratch, Eye14A.RECIPE_FILE, recipe)


func _check_copy(scratch: DirAccess, name: String, recipe: Dictionary) -> void:
	var directory := scratch.get_current_dir()
	var path := directory.path_join(name)
	var text := FileAccess.get_file_as_string(Paths.root().path_join(name))
	var scene: String = recipe.scene
	_check(_write(path, text + " "), "append " + name)
	_check(Scope.recipe_for(directory, scene).is_empty(), "accepted longer file " + name)
	_check(scratch.remove(name) == OK, "remove " + name)
	_check(Scope.recipe_for(directory, scene).is_empty(), "accepted missing file " + name)
	_check(_write(path, text), "restore " + name)
	var restored := Scope.recipe_for(directory, scene)
	_check(restored == recipe, "restore recipe " + name)
	if restored.has("dispatch"):
		restored.dispatch.clear()
	restored.erase("scene")
	_check(Scope.recipe_for(directory, scene) == recipe, "mutable alias " + name)
	var worker := Thread.new()
	if worker.start(Scope.recipe_for.bind(directory, scene)) == OK:
		_check(worker.wait_to_finish() == recipe, "worker lookup " + name)
	else:
		_check(false, "worker start")
