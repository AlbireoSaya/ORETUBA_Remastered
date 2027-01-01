extends SceneTree
## Start with an actual OTA action, invalidate only a temporary copy of
## the r02 receipt, then try to replay the previously accepted instruction.
const Paths := preload("res://formal/data_paths.gd")
const Program := preload("res://formal/ota_compiled_program.gd")
const Author := preload("res://formal/ota_author_addendum.gd")
const Trial := preload("res://formal/trial_ota_store.gd")
const REF := {"source": "OTA", "scene": "11_2a", "step": "ota:11_2a:420"}
const COMMAND := "ota.chapter_state"
var _errors := 0
var _checks := 0


func _check(ok: bool, context: String) -> void:
	_checks += 1
	if not ok:
		_errors += 1
		printerr("OTA admission failed ", context)


func _open(store: Trial) -> bool:
	return store.open_manifest(Paths.manifest_path(), Paths.text_root()) and Program.active() and Author.active()


func _action(store: Trial) -> Dictionary:
	var scene := store.load_scene(REF.source, REF.scene)
	if scene.is_empty():
		return {}
	return store.step_at(Program.normalize(scene), REF.step)


func _accepted(action: Dictionary) -> bool:
	return Program.admits(REF, action) and Program.admits_site(REF, COMMAND, 420)


func _write(path: String, content: String) -> bool:
	var file := FileAccess.open(path, FileAccess.WRITE)
	return file != null and file.store_string(content)


func _initialize() -> void:
	var scratch := DirAccess.create_temp("ota-admission")
	var trial := Trial.new()
	if scratch == null or not _open(trial):
		printerr("Requires the beta1 OTA index and author addendum")
		quit(2)
		return
	var real := _action(trial)
	if real.get("command") != COMMAND or not _accepted(real):
		printerr("Cannot register the OTA chapter state action")
		quit(2)
		return
	_malformed(real)
	_check(_open(Trial.new()) and _accepted(real) and _accepted(_action(trial)), "parallel valid stores")
	var directory := scratch.get_current_dir()
	var receipt := directory.path_join(Author.RECEIPT)
	_check(_write(receipt, "{}"), "prepare missing leaf")
	_reject(directory, trial, real, "missing leaf")
	var manifest := Program.ROOT.path_join("manifest.json")
	for path in [Author.LEAF, manifest]:
		var target := directory.path_join(path)
		_check(DirAccess.make_dir_recursive_absolute(target.get_base_dir()) == OK, "prepare path")
		_check(DirAccess.copy_absolute(Paths.root().path_join(path), target) == OK, "copy metadata")
	var original := FileAccess.get_file_as_string(Paths.root().path_join(Author.RECEIPT))
	for key in ["schema", "base_zip_sha256", "author_zip_sha256", "base_manifest_sha256", "leaf_sha256"]:
		var wrong: Dictionary = JSON.parse_string(original)
		wrong[key] = 1
		_check(_write(receipt, JSON.stringify(wrong)), "write " + key)
		_reject(directory, trial, real, key)
	_check(_write(receipt, "{"), "truncate receipt")
	_reject(directory, trial, real, "truncated receipt")
	_check(_write(receipt, original), "restore receipt")
	var repaired := Program.read_index(directory)
	_check(repaired.get("ok") == true and Program.active() and Author.active(), "accept repaired addendum")
	var legacy: Dictionary = JSON.parse_string(original)
	legacy.erase("schema")
	_check(_write(receipt, JSON.stringify(legacy)), "prepare legacy receipt")
	_check(Program.read_index(directory).get("ok") and Author.active(), "accept original schema-less receipt")
	var base := directory.path_join("base-only")
	var target := base.path_join(manifest)
	_check(DirAccess.make_dir_recursive_absolute(target.get_base_dir()) == OK, "prepare r01 only")
	_check(DirAccess.copy_absolute(directory.path_join(manifest), target) == OK, "copy r01 manifest")
	_check(Program.read_index(base).get("ok") and Program.active() and not Author.active(), "optional addendum")
	_check(not _accepted(real) and trial.load_scene(REF.source, REF.scene).is_empty(), "other installation")
	_check(_open(trial) and _accepted(_action(trial)), "restore original installation")
	print("OTA admission ", _checks, " checks, errors ", _errors)
	quit(1 if _errors else 0)


func _reject(directory: String, stale: Trial, action: Dictionary, context: String) -> void:
	_check(_accepted(action), "before " + context)
	var result: Variant = Program.read_index(directory)
	_check(result is Dictionary and result.get("ok") == false, "accepted " + context)
	_check(not Author.active() and not Program.active() and not Program.owns(REF), "stale scene " + context)
	_check(not Program.admits(REF, action), "stale action " + context)
	_check(not Program.admits_site(REF, COMMAND, 420), "stale site " + context)
	var replay: Variant = stale.load_scene(REF.source, REF.scene)
	_check(replay is Dictionary and replay.is_empty() and not stale.last_error.is_empty(), "stale load " + context)
	_check(_open(Trial.new()) and not Program.admits(REF, action), "retained command " + context)
	replay = stale.load_scene(REF.source, REF.scene)
	_check(replay is Dictionary and replay.is_empty(), "rebound stale store " + context)
	_check(_open(stale) and _accepted(_action(stale)), "reload " + context)


func _malformed(action: Dictionary) -> void:
	for field in ["id", "command", "origin", "native_dispatched"]:
		var bad := action.duplicate(true)
		bad[field] = 1
		var result: Variant = Program.admits(REF, bad)
		_check(is_same(result, false), "invalid action " + field)
	for field in ["source", "scene", "step"]:
		var bad := REF.duplicate()
		bad[field] = 1
		var result: Variant = Program.admits(bad, action)
		_check(is_same(result, false), "invalid location " + field)
		result = Program.admits_site(bad, COMMAND, 420)
		_check(is_same(result, false), "invalid site " + field)
	var missing := REF.duplicate()
	missing.erase("step")
	var result: Variant = Program.admits(missing, {})
	_check(is_same(result, false), "absent step")
