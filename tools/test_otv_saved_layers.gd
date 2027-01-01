extends SceneTree
## Replay real chapter entry data and perturb disposable copies. No profile writes.
const Menu := preload("res://formal/cleared_chapter_select.gd")
const Paths := preload("res://formal/data_paths.gd")
const Saved := preload("res://formal/otv_route_saved_stage.gd")

var runtime: Dictionary
var stage: Dictionary
var checks := 0
var failures := 0


func _initialize() -> void:
	var menu := Menu.new()
	if not menu.configure(Paths.flow_dir(), Paths.root().path_join("prelude-chapters")):
		quit(2)
		return
	var count := 0
	for id: String in menu._directory.chapters:
		if not id.begins_with("OTV:"):
			continue
		count += 1
		var card := menu.selection(id, null, {}).get("bookmark", {}) as Dictionary
		_check(card.has("presentation") and Saved.matches(card.presentation.otv_source_stage, card.runtime), id)
		if id == "OTV:M02_04" and not card.is_empty():
			runtime = card.runtime.duplicate(true)
			stage = card.presentation.otv_source_stage.duplicate(true)
	_check(count == 27, "every chapter")
	if stage.get("actors", {}).has("0") and stage.get("front", {}).has("0"):
		_perturb()
	else:
		_check(false, "chapter with previous actor and page")
	print("OTV saved layers: %d checks, %d failures" % [checks, failures])
	quit(int(failures != 0))


func _check(ok: bool, label: String) -> void:
	checks += 1
	if not ok:
		failures += 1
		printerr("FAIL ", label)


func _reject(path: String, values: Array) -> void:
	var keys := path.split(".")
	for value: Variant in values:
		var damaged := stage.duplicate(true)
		var part: Dictionary = damaged
		for i in keys.size() - 1:
			part = part[keys[i]]
		part[keys[-1]] = value
		_check(not Saved.matches(damaged, runtime), path + " " + type_string(typeof(value)))


func _perturb() -> void:
	for field in ["epoch", "visit_id", "scene"]:
		_reject(field, [[], false, 4, "elsewhere"])
	_reject("clock", [NAN, INF, -1.0])
	_reject("cursor", [1])
	_reject("actor_cursor", [1])
	_reject("front.0", ["missing", {}, null])
	_reject("front.0.origin", [[], {}])
	_reject("front.0.position", [[2, 1], Vector2(NAN, 0)])
	_reject("front.0.z", [10000])
	_reject("front.0.instance", [91])
	_reject("front.0.rule_enabled", [true, "no"])
	_reject("actors.0", [false, {}])
	_reject("actors.0.saved_origin.id", ["otv-stage:M02_03:55037"])
	_reject("actors.0.action", [[], {"id": 1, "frame": NAN}])
	_reject("actors.0.base", ["bad", Vector2(1, INF)])
	_reject("actors.0.fade", [{"duration": 0.0}, null])
	_reject("actors.0.fade_gain", [-0.5, INF])
	_reject("actors.0.move", [{"duration": 0.25, "elapsed": 0.1}])
	_reject("quake", [{"duration": 0.8, "elapsed": 0.1, "raw": {"Param": []}}])
	_reject("effects", [{"42": {"id": 42}}, {"52": []}, {"57": null}])
	_reject("eye_nodes", [[{}]])
	_reject("particles", [[{}]])
	_reject("jobs", [{"0": "missing"}, {"0": {"kind": "fade_in"}}])
	stage.jobs["0"] = {"owner": "0", "kind": "move", "elapsed": 0.5, "duration": 2.0,
		"from": Vector2(360, 962), "to": Vector2(480, 362), "from_scale": 3.0, "to_scale": 1.0}
	_check(Saved.matches(stage, runtime), "active move")
	_reject("jobs.0.duration", [0.0, INF, "2"])
	_reject("jobs.0.elapsed", [-1.0, 3.0, NAN])
	_reject("jobs.0.kind", [false, [], "fade_out"])
	_reject("jobs.0.to", [null, [10, 30]])
	_reject("jobs.0.owner", ["1", null])
	_reject("jobs.0.source_updates", [0])
