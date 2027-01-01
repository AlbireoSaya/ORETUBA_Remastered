extends SceneTree
## A Print keeps its registered image until the next page. The actor or
## explicit binding that supplied it can already be gone at a save point.
const Paths := preload("res://formal/data_paths.gd")
const Catalog := preload("res://formal/presentation_catalog.gd")
const Graph := preload("res://formal/np_r10_graph.gd")
const Visual := preload("res://formal/np_r10_presentation.gd")
var stage := Visual.new()
var copy := Visual.new()
var graph := Graph.new()
var replies := {}
var serial := 0
var errors := 0
var checks := 0
var covered := 0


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


func _check_saved(id: String, original: Dictionary) -> void:
	covered += 1
	var saved := stage.snapshot()
	var old_face := stage._front_face.texture
	_check(stage.validate_snapshot(saved) and saved.face_state == original and old_face != null,
		id + " initial display")
	var expected := stage._selected_face_owner(original.speaker_sha)
	var replay := bytes_to_var(var_to_bytes(saved)) as Dictionary
	var ok := copy.restore(replay)
	_check(ok, id + " retained face")
	if not ok:
		return
	var live := copy._front_face.texture
	_check(live != null and live.get_size() == old_face.get_size() and live.get_class() == old_face.get_class()
		and copy._face_state == original, id + " matching crop")
	if old_face is AtlasTexture:
		_check(live is AtlasTexture and live.region == old_face.region, id + " atlas region")
	_check(copy._selected_face_owner(original.speaker_sha) == expected
		and copy._actors == saved.actors and copy._source_meta == saved.meta, id + " current bindings unchanged")
	_check(copy.restore(copy.snapshot()) and copy._face_state == original, id + " resave")
	var altered := saved.duplicate(true)
	altered.face_state.source_canonical_id = "different"
	_check(not copy.restore(altered), id + " changed asset")
	altered = saved.duplicate(true)
	altered.face_state.node = id
	_check(not copy.restore(altered), id + " foreign page")
	altered = saved.duplicate(true)
	var explicit: bool = original.original_branch == "explicit_binding"
	altered.face_state.original_branch = "ordinary_slot_fallback" if explicit else "explicit_binding"
	_check(not copy.restore(altered), id + " wrong owner")
	altered = saved.duplicate(true)
	altered.meta.face_time_zone = 1
	_check(not copy.restore(altered), id + " changed overlay")
	if explicit:
		altered = saved.duplicate(true)
		altered.meta.face_bindings[original.speaker_sha] = {"alias":original.alias, "node":id}
		_check(not copy.restore(altered), id + " incorrect binding site")
	elif saved.actors.has("5"):
		altered = saved.duplicate(true)
		altered.actors.erase("5")
		_check(not copy.restore(altered), id + " missing replacement")
	_check(copy.restore(saved), id + " restore after negative cases")


func _sequence(script: String, start: int, page: int, stops: Array) -> void:
	stage.reset()
	var id := "%s/CODE/%d" % [script, start]
	var shown := {}
	for _index in 16:
		var step := graph.step_record(id)
		var node: Dictionary = step.np_node
		var rule: String = node.semantics.rule
		if rule == "print":
			_check(id == "%s/CODE/%d" % [script, page], id + " expected page")
			shown = stage.present_page(graph.ref_for_node(id), step.np_line)
			_check(shown.get("status") == "displayed_highres", id + " original face")
			if shown.get("status") != "displayed_highres":
				return
			_check(stage.restore(stage.snapshot()), id + " original owner")
		elif rule in ["face_bind", "draw_bustshot", "shake_bustshot", "stop_bustshot_shake", "fade_bustshot", "font"]:
			_start(id, "action")
			_check(await _finish("action"), id + " original action")
		var code := int(id.get_slice("/", 2))
		if code in stops:
			_check_saved(id, shown)
			if code == stops.back():
				return
		id = node.next
	_check(false, script + " did not reach expected change")


func _run() -> void:
	var catalog := Catalog.open(Paths.root())
	if not graph.configure() or not catalog.error.is_empty():
		stage.free()
		copy.free()
		quit(2)
		return
	root.add_child(stage)
	stage._media.configure(catalog)
	stage.set_process(false)
	root.add_child(copy)
	copy._media = stage._media
	copy.set_process(false)
	await _sequence("a01_b0", 6272, 6428, [6484])
	await _sequence("a01_b0", 25400, 25556, [25612])
	await _sequence("a01_c0", 13828, 13984, [14040])
	await _sequence("a01_c0", 28240, 28396, [28452])
	await _sequence("a02_b0", 23060, 23216, [23272])
	await _sequence("a02_b0", 23872, 24028, [24220])
	await _sequence("a03_a0", 5040, 5196, [5328])
	await _sequence("a03_a0", 5740, 5896, [5952, 6008])
	await _sequence("a05_b0", 1952, 2452, [2628, 2840])
	_check(covered == 11, "retained displays")
	stage.reset()
	await process_frame
	copy.free()
	stage.free()
	Catalog.FastArt.release()
	print("NP retained faces ", covered, " checks ", checks, " errors ", errors)
	quit(int(errors != 0))
