extends SceneTree
## Headless fixtures use imported beta1 calls and decoded source art. These are
## branch tests of the retention predicate, not playback or save receipts.
const Paths := preload("res://formal/data_paths.gd")
const Session := preload("res://formal/session.gd")
const Catalog := preload("res://formal/presentation_catalog.gd")
const Stage := preload("res://formal/presentation_stage.gd")
const Program := preload("res://formal/ot_approx_program.gd")
const Approx := preload("res://formal/ot_approx_stage_host.gd")
const Pictures := preload("res://formal/ot_picture_calls.gd")
const Existing := preload("res://formal/ot_existing_portrait.gd")
const Pins := preload("res://formal/ot_legacy_portrait_pins.gd")

var session := Session.new()
var catalog
var stage := Stage.new()
var normal := Program.new()
var whole := Program.new()
var docs := {}
var failures := 0
var tested := 0
var checks := 0


func _initialize() -> void:
	call_deferred("_run")


func _finalize() -> void:
	Catalog.FastArt.release()


func _run() -> void:
	quit(1)
	var data := Paths.root()
	catalog = Catalog.open(data)
	if not session._prepare() or catalog.picture_library_status() != "active" \
			or not normal.configure(data, {}, Program.FILE) \
			or not whole.configure(data, {}, Session.SessionCues.WholePlan.PROGRAM):
		printerr("Missing beta1 story or images.")
		return
	root.add_child(stage)
	stage._ot_approx_host = Approx.new(stage)
	for id: String in Pins.SITES:
		_test(id)
	print("OT original portrait guards ", tested, " cases, ", checks, " checks, ", failures, " failures")
	stage.free()
	if tested == 52 and failures == 0:
		quit(0)


func _check(pass_condition: bool, id: String, branch: String) -> void:
	checks += 1
	if not pass_condition:
		failures += 1
		printerr("FAIL ", id, " ", branch)


func _test(id: String) -> void:
	var pin := Pins.lookup(id)
	var scene: String = pin.request.scene
	var ref := {"source": "OT", "scene": scene}
	var upgraded: bool = not session._cues.whole_plan.scene_pin(scene).is_empty()
	if not docs.has(scene):
		docs[scene] = session._load_target_scene(ref, upgraded)
	var old: Dictionary = session._store.step_at(docs[scene], id)
	var source_id := "ot-approx:%s:%d" % [scene, pin.request.site]
	var cue: Dictionary = session._store.step_at(docs[scene], source_id)
	var program: Program = whole if upgraded else normal
	var row: Dictionary = program._scene(scene).get(source_id, {})
	if row.is_empty() or old.is_empty() or cue.get("command") != "ot.stage_approx" \
			or row.origin_site != cue.origin.site:
		_check(false, id, "projection")
		return
	var asset := {}
	for op: Dictionary in row.operations:
		if op.method != "actor" or op.args.get("slot") != pin.slot:
			continue
		var bound := Pictures.bind_operation(catalog, scene, row.origin_site, op)
		asset = bound.get("bindings", {}).get(op.args.key, {})
		break
	var tex: Texture2D = catalog.texture(asset)
	if tex == null or pin.slot == old.args.slot:
		_check(false, id, "distinct_slots_and_texture")
		return
	var visit := {"visit_id": "test", "epoch": "test"}
	var loc := ref.merged(visit).merged({"step": id})
	var action := old.merged(visit)
	var holder := ref.merged({"visit_id": visit.visit_id})
	var key := str(pin.slot)
	var node: TextureRect = stage._texture_node(stage._layers)
	node.texture = tex
	var layer := {"asset": asset, "canvas": [800, 600], "rect": pin.rects[0], "opacity": 1.0}
	stage._sprite_nodes[key] = node
	stage._sprite_data[key] = layer
	# Two same-character source layers, including a second seat, can coexist.
	var extra := "5" if key != "5" else "4"
	stage._sprite_data[extra] = layer.merged({"rect": [0, 0, 150, 300]}, true)
	var prior: Dictionary = stage._sprite_data.duplicate(true)
	for rect: Array in pin.rects:
		layer.rect = rect
		var answer := Existing.retained(loc, action, stage, catalog)
		_check(answer.get("original_page") == "visible", id, "visible")
	layer.rect = pin.rects[0]
	_check(stage._sprite_data == prior, id, "other_source_layer_preserved")
	var original := action.merged({"priority": "original"}, true)
	_check(Existing.retained(loc, original, stage, catalog).is_empty(), id, "native_write")
	var replay := action.merged({"ot_recall_visit": {}})
	_check(Existing.retained(loc, replay, stage, catalog).is_empty(), id, "gallery")
	var later := loc.merged({"visit_id": "later"}, true)
	_check(Existing.retained(later, action, stage, catalog).is_empty(), id, "visit")
	var split := action.duplicate(true)
	split.args.rect[0] += 40
	_check(Existing.retained(loc, split, stage, catalog).is_empty(), id, "split_screen")
	var mirror: Array = pin.rects[0].duplicate()
	mirror[2] = -mirror[2]
	layer.rect = mirror
	_check(Existing.retained(loc, action, stage, catalog).is_empty(), id, "mirror")
	layer.rect = pin.rects[0]
	node.hide()
	_check(Existing.retained(loc, action, stage, catalog).is_empty(), id, "hidden")
	node.show()
	layer.asset = asset.duplicate(true)
	layer.asset.image_selection_request.use_id += 1
	_check(Existing.retained(loc, action, stage, catalog).is_empty(), id, "another_producer")
	layer.asset = asset
	var live = stage._ot_approx_host
	live.scope = holder
	stage._ot_visual_scope = holder
	live.transition.active = {"scope": holder, "owner": live.transition.port.clock.serial,
		"new_frame": {"layers": {}}}
	_check(Existing.retained(loc, action, stage, catalog).is_empty(), id, "outgoing_only")
	live.transition.active.new_frame.layers[key] = layer
	_check(Existing.retained(loc, action, stage, catalog).get("original_page") == "incoming", id, "incoming")
	live.transition.active.owner += 1
	_check(Existing.retained(loc, action, stage, catalog).is_empty(), id, "stale_transition")
	live.transition.active = {}
	live.scope = {}
	stage._ot_visual_scope = {}
	stage._sprite_data.clear()
	stage._sprite_nodes.clear()
	node.free()
	tested += 1
