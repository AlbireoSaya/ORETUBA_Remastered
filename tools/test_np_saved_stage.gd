extends SceneTree
## Interrupt the two original sustained shakes and try damaged copies of the bookmark.
const Paths := preload("res://formal/data_paths.gd")
const Host := preload("res://formal/presentation.gd")
const Chapters := preload("res://formal/cleared_chapter_select.gd")
const Legacy := preload("res://formal/np_legacy_dynamic_visual.gd")
const Timing := preload("res://formal/np_legacy_retime.gd")
const Graph := preload("res://formal/np_r10_graph.gd")
const Visual := preload("res://formal/np_r10_presentation.gd")
var owner := Host.new()
var stage: Visual
var graph := Graph.new()
var replies := {}
var serial := 0
var errors := 0
var checks := 0
var commits := 0
var rejected := 0
var ref := {}
var shot := {}


func _initialize() -> void:
	_run.call_deferred()


func _check(ok: bool, label: String) -> void:
	checks += 1
	if not ok:
		errors += 1
		printerr("FAIL ", label)


func _start(id: String, tag: String) -> void:
	replies.erase(tag)
	var node := graph.node(id)
	var ref := graph.ref_for_node(id)
	serial += 1
	ref.merge({"epoch":str(stage._generation), "visit_id":str(serial)})
	var ticket := {"node":id, "epoch":ref.epoch, "visit_id":ref.visit_id, "frame_id":"chapter",
		"request":str(serial), "graph_sha256":Graph.SHA256}
	var rows := []
	for item: Variant in node.semantics.get("asset_uses", []):
		rows.append(graph.material(int(item)))
	var args := {"semantics":node.semantics, "resources":rows, "operation":node.operation,
		"receipt_kind":node.semantics.get("presentation_receipt", {}).get("kind", "")}
	replies[tag] = await stage.run(stage, ref, {"np_request":ticket, "args":args}, Callable())


func _finish(tag: String) -> bool:
	stage._process(5.0)
	await process_frame
	return replies.get(tag, {}).get("ok", false)


func _commit() -> void:
	commits += 1


func _damage(changes: Dictionary, label: String) -> void:
	var corrupt := shot.duplicate(true)
	corrupt.np_r10_visual.merge(changes, true)
	var before := stage.snapshot()
	var generation := stage._generation
	var prior := commits
	var accepted := owner.is_valid_snapshot(corrupt)
	_check(not accepted, label + " preflight")
	if accepted:
		return
	_check(not owner.restore(corrupt, false, {}, ref, _commit), label + " host")
	_check(not stage.restore(corrupt.np_r10_visual, _commit), label + " stage")
	_check(stage._generation == generation and stage.snapshot() == before and commits == prior,
		label + " preserved current scene")
	rejected += 1


func _resume(label: String) -> void:
	var accepted := commits
	_check(owner.is_valid_snapshot(shot), label + " valid")
	_check(owner.restore(shot, false, {}, ref, _commit) and commits == accepted + 1, label + " restored once")
	_check(stage.snapshot() == shot.np_r10_visual, label + " position")


func _actor() -> void:
	_start("a05_b0/CODE/1952", "actor")
	_check(await _finish("actor"), "original portrait")
	_start("a05_b0/CODE/2044", "shake")
	_check(replies.shake.ok, "sustained actor")
	stage._process(0.016)
	shot = owner.snapshot()
	ref = graph.ref_for_node("a05_b0/CODE/2044")
	var v: Dictionary = shot.np_r10_visual
	var actor: Dictionary = v.actors["5"]
	var job: Dictionary = v.sprite_motion["5"]
	var live: TextureRect = stage._actor_nodes["5"]
	var point := live.position
	_damage({"actors":{}}, "motion without an actor")
	_damage({"sprite_motion":{"5":{}}}, "empty motion")
	_damage({"sprite_motion":{"5":false}}, "invalid motion")
	_damage({"sprite_motion":{"6":job}}, "motion on a different actor")
	_damage({"sprite_motion":{"5":{"sustained":true, "origin":[0, 0]}}}, "missing elapsed")
	for change: Dictionary in [{"origin":[]}, {"elapsed_ms":NAN}, {"elapsed_ms":-1},
			{"sustained":"yes"}, {"sustained":false}, {"release_tick":0},
			{"release_tick":1, "release_length":0}, {"release_length":1}]:
		_damage({"sprite_motion":{"5":job.merged(change, true)}}, "motion " + str(change))
	for change: Dictionary in [{"row":{}}, {"row":false}, {"point":[null, 1]}, {"point":[0]},
			{"opacity":INF}, {"z":[]}, {"deferred_draw":0}, {"face_alias":12}]:
		_damage({"actors":{"5":actor.merged(change, true)}}, "actor " + str(change))
	for change: Dictionary in [{"geometry":[]}, {"role":"eye"}, {"canonical_id":{}}, {"parts":false},
			{"site":"wrong"}, {"node":17}, {"selection_status":"missing"}, {"use_id":0.5}]:
		var altered := actor.merged({"row":actor.row.merged(change, true)}, true)
		_damage({"actors":{"5":altered}}, "actor material " + str(change))
	_damage({"actors":{5:actor}}, "non-string slot")
	_damage({"pending":{"3":{}}}, "empty pending draw")
	_damage({"eye":{"row":actor.row, "amount":0.5}}, "portrait as eye")
	_damage({"background":{"row":actor.row, "point":[0,0]}}, "portrait as background")
	_damage({"background":{"row":{}, "point":[0,INF]}}, "invalid solid background")
	_damage({"film":{"rgb":0, "strength":{}}}, "film strength")
	_damage({"meta":{"face_bindings":[]}}, "face bindings")
	_damage({"meta":{"face_binding_order":false}}, "binding order")
	_damage({"face_state":{"status":"displayed_original", "use_id":[]}}, "face use")
	_damage({"schema":false}, "bad schema")
	_damage({"queued_actor":{"rule":"move_bustshot", "values":[5,0,0,0,0,0,0,256,500,1], "use_id":{}}}, "queued action")
	_damage({"face_state":{"status":"displayed_highres", "node":"incomplete"}}, "missing owner")
	_damage({"eye":{"row":{}, "amount":0.5}}, "eye without an image")
	_damage({"eye":{"row":stage._media.material(716922), "amount":NAN}}, "non-finite close")
	_damage({"audio":{"schema":"broken"}}, "audio")
	_check(stage._actor_nodes.get("5") == live and live.position == point, "original actor retained")
	stage._process(0.004)
	_check(live.position != point, "original animation advanced")
	_resume("actor")
	_start("a05_b0/CODE/2516", "stop")
	_check(await _finish("stop") and stage._sprite_motion.is_empty(), "actor released")


func _screen() -> void:
	stage.reset()
	_start("a02_b0/CODE/22696", "background")
	_check(await _finish("background"), "original background")
	_start("a02_b0/CODE/22916", "quake")
	_check(replies.quake.ok, "sustained quake")
	stage._process(0.016)
	shot = owner.snapshot()
	ref = graph.ref_for_node("a02_b0/CODE/22916")
	var v: Dictionary = shot.np_r10_visual
	var current := stage._background_image.texture
	for change: Dictionary in [{"elapsed_ms":[]}, {"sustained":false}, {"release_tick":4, "release_length":0}]:
		_damage({"quake":v.quake.merged(change, true)}, "quake " + str(change))
	_damage({"quake":{"amplitude":[0,1], "duration_ms":100}}, "missing clock")
	_damage({"quake":{"amplitude":[0], "elapsed_ms":10, "duration_ms":100}}, "missing axis")
	_damage({"scroll":{"from":[0,0], "to":[1,0], "duration_ms":110}}, "missing scroll clock")
	_damage({"scroll":{"from":[0,0], "to":[{},0], "elapsed_ms":10, "duration_ms":110}}, "invalid scroll")
	_damage({"wave":{"speed":1, "origin":"a06_c0/CODE/532"}}, "missing wave source")
	_damage({"background":{"row":v.background.row.merged({"use_id":[]}, true)}}, "bad source")
	_check(stage._background_image.texture == current, "background retained")
	stage._process(0.004)
	_resume("quake")
	_start("a02_b0/CODE/23448", "stop_quake")
	_check(await _finish("stop_quake") and stage._quake_state.is_empty(), "quake released")


func _legacy_frames(legacy: Legacy, value: Variant) -> int:
	var count := 0
	if value is Array:
		for item: Variant in value:
			count += _legacy_frames(legacy, item)
	elif value is Dictionary:
		if value.has_all(["background", "film", "actors", "sprite_motion", "scroll", "quake"]):
			_check(legacy._show(owner, value), "legacy frame " + str(value.background.get("use_id")))
			return 1
		for child: Variant in value.values():
			count += _legacy_frames(legacy, child)
	return count


func _compatibility() -> void:
	var menu := Chapters.new()
	_check(menu.configure(Paths.flow_dir(), Paths.root().path_join("prelude-chapters")), "chapter menu")
	var cards := 0
	for id: String in menu._bookmarks._entries:
		if not id.begins_with("NP:"):
			continue
		var directory := menu._directory
		var ticket := menu._bookmarks.resolve(id, directory.chapters[id], directory.picture_sources.get(id, ""))
		_check(ticket.has("bookmark") and owner.is_valid_snapshot(ticket.bookmark.presentation), id)
		cards += 1
	_check(cards == 26, "chapter records")
	# Legacy saves can carry the retired pixels for a current appearance.
	# Verify the recorded migration independently of the current actor state.
	var migrated := 0
	for key: String in stage._media.retired_portrait_rows:
		var expected := stage._media.material(int(key))
		var old := expected.merged(stage._media.retired_portrait_rows[key].previous, true)
		_check(stage._snapshot_binding_valid(old, ["bustshot"]) and stage._saved_actor_material(old) == expected,
			"retired portrait " + key)
		migrated += 1
	_check(migrated > 0, "retired portrait coverage")
	var legacy := Legacy.new()
	var timing := Timing.new()
	timing.open()
	legacy._load_table()
	legacy.attach_retiming(timing.data)
	_check(_legacy_frames(legacy, legacy._table) == 45, "legacy dynamic frames")
	_check(_legacy_frames(legacy, timing.data) == 3, "retimed frames")
	legacy.clear()


func _run() -> void:
	root.add_child(owner)
	if not graph.configure() or not owner.configure(Paths.root()):
		owner.free()
		quit(2)
		return
	stage = owner._np_r10
	stage.set_process(false)
	await _actor()
	await _screen()
	stage.reset()
	stage._process(0.016)
	_check(stage.snapshot().is_empty() and stage._sprite_motion.is_empty(), "no motion after reset")
	_compatibility()
	owner.queue_free()
	await process_frame
	await process_frame
	print("NP saved stage rejected ", rejected, " checks ", checks, " errors ", errors)
	quit(int(errors != 0))
