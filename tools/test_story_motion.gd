extends SceneTree
## Exercise the two indefinite NP requests and their own stop calls. Use the
## installed graph and picture service, with no player profile or audio.
const Paths := preload("res://formal/data_paths.gd")
const Catalog := preload("res://formal/presentation_catalog.gd")
const Graph := preload("res://formal/np_r10_graph.gd")
const Visual := preload("res://formal/np_r10_presentation.gd")
const Options := preload("res://system/visual_options.gd")
const BG := "a02_b0/CODE/22696"
const START := "a02_b0/CODE/22916"
const STOP := "a02_b0/CODE/23448"
const DRAW := "a05_b0/CODE/1952"
const SHAKE := "a05_b0/CODE/2044"
const RELEASE := "a05_b0/CODE/2516"
var graph := Graph.new()
var stage := Visual.new()
var sequence := 0
var errors := 0
var stopping := {}
var input_gate := true

func _initialize() -> void:
	_run.call_deferred()


func _check(condition: bool, label: String) -> void:
	if not condition:
		printerr("FAIL ", label)
		errors += 1


func _execute(id: String, fast := false, alternate := []) -> Dictionary:
	var node := graph.node(id)
	var ref := graph.ref_for_node(id)
	if node.is_empty() or ref.is_empty():
		return {}
	ref.merge({"epoch":"motion", "visit_id":"test"})
	sequence += 1
	var ticket := {"epoch":ref.epoch, "visit_id":ref.visit_id, "node":id, "frame_id":"",
		"request":str(sequence), "graph_sha256":Graph.SHA256}
	var items := []
	for use_id: Variant in node.semantics.asset_uses:
		items.append(graph.material(int(use_id)))
	var args := {"semantics":node.semantics, "resources":items,
		"receipt_kind":node.semantics.presentation_receipt.kind,
		"source_state":{"ending_skip_input_gate":input_gate}}
	if fast:
		args.source_state["visual_duration_ms"] = 0
	if not alternate.is_empty():
		args["resolved_operands"] = alternate
	return await stage.run(stage, ref, {"np_request":ticket, "args":args}, Callable())


func _ctrl(down: bool) -> void:
	var event := InputEventKey.new()
	event.keycode = KEY_CTRL
	event.pressed = down
	stage.source_input(event)


func _begin_stop(id: String, fast := false) -> void:
	stopping = await _execute(id, fast)


func _stop(id: String, check_sample: Callable) -> void:
	stopping = {}
	_begin_stop(id)
	_check(stopping.is_empty(), id + " should wait")
	for tick in 75:
		stage._process(0.004)
		await process_frame
		if tick + 1 in [1,14,19,41,42,75]:
			check_sample.call(tick + 1)
		if tick < 74 and not stopping.is_empty():
			_check(false, id + " released at tick " + str(tick + 1))
			return
	_check(stopping.get("ok", false), id + " did not release after 300 ms")


func _screen() -> void:
	_check((await _execute(BG)).get("ok", false) and stage._background_image.texture != null, "A02 picture")
	stage.set_process(false)
	var base: Vector2 = stage._background_image.position
	_check((await _execute(START)).get("ok", false), "A02 register")
	for x in [-2, -4, -6, -8, -10, -12, -14, -10]:
		stage._process(0.004)
		var point := Vector2(x, 0)
		_check(stage._layers.position == point and stage._background_image.position == base + point, "A02 tick " + str(x))
	stage.set_paused(true)
	stage._process(1.7)
	stage.set_paused(false)
	_check(stage._layers.position == Vector2(-10, 0), "A02 pause")
	var saved := stage.snapshot()
	_check(stage.restore(saved), "A02 restore")
	_check(stage._layers.position == Vector2(-10, 0) and stage._background_image.position == base + Vector2(-10,0),
		"A02 immediate pose after restore")
	# Restoring resets the input scope. A fresh request must own Ctrl.
	_check((await _execute(START)).get("ok", false), "A02 input owner")
	stage._process(0.032)
	input_gate = false
	_ctrl(true)
	_check(not stage._ctrl_held.is_empty(), "A02 Ctrl with skip blocked")
	await _stop(STOP, func(tick: int) -> void:
		var expected := Vector2({1:-6, 14:-9, 19:7, 41:-7, 42:-5, 75:0}[tick], 0)
		_check(stage._layers.position == expected and stage._background_image.position == base + expected,
			"A02 release sample " + str(tick) + " got " + str(stage._layers.position)))
	_ctrl(false)
	input_gate = true
	_check(stage._quake_state.is_empty(), "A02 stop retained")
	_check((await _execute(START)).get("ok", false), "A02 restart")
	stage._process(12.032)
	_check(not stage._quake_state.is_empty(), "A02 must span both messages")
	Options.shake = false
	stage._process(0.016)
	_check(stage._layers.position == Vector2.ZERO and stage._background_image.position == base, "A02 option")
	Options.shake = true
	stage._process(0.024)
	_ctrl(true)
	stopping = {}
	_begin_stop(STOP)
	_check(stopping.get("ok", false) and stage._quake_state.is_empty()
		and stage._layers.position == Vector2.ZERO and stage._background_image.position == base, "A02 fast release")
	_ctrl(false)
	if stopping.is_empty():
		stage.reset()
		await process_frame
		return
	_check(not (await _execute(START, false, [250,6,0,0,-2,1])).get("ok", false), "A02 bad duration")
	_check((await _execute(START)).get("ok", false), "A02 replacement")
	stage._process(0.004)
	stage._capture_world()
	_check(stage._quake_state.is_empty() and stage._layers.position == Vector2.ZERO
		and stage._background_image.position == base, "A02 scene change")
	_check((await _execute(START)).get("ok", false), "A02 cancel start")
	stage._process(0.012)
	stopping = {}
	_begin_stop(STOP)
	stage.reset()
	await process_frame
	_check(stopping.get("status") == "np_quake_stop_cancelled", "A02 stale stop")
	_check(stage._layers.position == Vector2.ZERO and stage._background_image.position == Vector2.ZERO
		and stage._quake_state.is_empty(), "A02 reset")
	_check((await _execute("a01_b0/CODE/4448")).get("ok", false), "A01 finite start")
	stage._process(0.015)
	_check(stage._layers.position != Vector2.ZERO, "A01 finite first tick")
	stage._process(1.0)
	_check(stage._layers.position == Vector2.ZERO and stage._quake_state.is_empty(), "A01 finite end")


func _portrait() -> void:
	stage.reset()
	_check((await _execute(SHAKE)).get("active_slot") == false, "A05 empty slot")
	_check((await _execute(RELEASE)).get("active_slot") == false, "A05 empty stop")
	_check(not (await _execute(SHAKE, false, [4,10,7,-1,0])).get("ok", false), "A05 wrong empty start")
	_check(not (await _execute(RELEASE, true, [4,300,1])).get("ok", false), "A05 wrong empty stop")
	_check((await _execute(DRAW, true)).get("ok", false) and stage._actor_nodes.has("5"), "A05 drawing")
	if not stage._actor_nodes.has("5"):
		return
	var initial: Vector2 = stage._actor_nodes["5"].position
	_check(not (await _execute(SHAKE, false, [5,10,6,-1,0])).get("ok", false), "A05 unverified shape")
	_check((await _execute(SHAKE)).get("ok", false), "A05 register")
	_check(stage._install_actor("3", stage._actors["5"].duplicate(true)), "A05 second actor")
	_check((await _execute("a03_a0/CODE/14632")).get("ok", false), "A03 independent motion")
	var before := stage._sprite_motion.duplicate(true)
	_check(not (await _execute(SHAKE, false, [3,10,7,-1,0])).get("ok", false), "A05 wrong occupied start")
	_check(not (await _execute(RELEASE, true, [3,300,1])).get("ok", false), "A05 wrong occupied stop")
	_check(not (await _execute(RELEASE, true, [5,250,1])).get("ok", false), "A05 wrong release duration")
	_check(not (await _execute(RELEASE, true, [5,300,0])).get("ok", false), "A05 wrong release flag")
	_check(before.size() == 2 and stage._sprite_motion == before, "A05 rejected command changed a job")
	stage._clear_actor("3")
	for y in [3,6,9,12,15,18,22,19]:
		stage._process(0.004)
		_check(stage._actor_nodes["5"].position == initial + Vector2(0,y), "A05 tick " + str(y))
	var saved := stage.snapshot()
	Options.shake = false
	_check(stage.restore(saved) and stage._actor_nodes["5"].position == initial, "A05 muted restore")
	Options.shake = true
	_check(stage.restore(saved) and stage._actor_nodes["5"].position == initial + Vector2(0,19), "A05 restore")
	await _stop(RELEASE, func(tick: int) -> void:
		var expected := Vector2(0,{1:15, 14:15, 19:3, 41:10, 42:8, 75:0}[tick])
		_check(stage._actor_nodes["5"].position == initial + expected,
			"A05 release sample " + str(tick) + " got " + str(stage._actor_nodes["5"].position-initial)))
	_check(stage._sprite_motion.is_empty() and stage._actor_nodes["5"].position == initial, "A05 stop retained")
	_check((await _execute(SHAKE)).get("ok", false), "A05 restart")
	stage._process(0.012)
	Options.shake = false
	stage._process(0.004)
	_check(stage._actor_nodes["5"].position == initial, "A05 option")
	Options.shake = true
	stopping = {}
	_begin_stop(RELEASE, true)
	_check(stopping.get("ok", false) and stage._sprite_motion.is_empty()
		and stage._actor_nodes["5"].position == initial, "A05 fast release")
	if stopping.is_empty():
		stage.reset()
		await process_frame
		return
	_check((await _execute(SHAKE)).get("ok", false), "A05 replacement")
	stage._process(0.016)
	_check((await _execute(DRAW, true)).get("ok", false), "A05 redraw")
	stage._process(0.024)
	_check(stage._sprite_motion.is_empty() and stage._actor_nodes["5"].position == initial, "A05 replacement retained")
	_check((await _execute("a05_b0/CODE/13380")).get("ok", false), "A05 finite")
	stage._process(0.012)
	_check(stage._actor_nodes["5"].position != initial, "A05 finite motion")
	Options.shake = false
	stage._process(0.020)
	_check(stage._actor_nodes["5"].position == initial, "A05 finite option")
	stage._process(0.25)
	Options.shake = true
	_check(stage._sprite_motion.is_empty() and stage._actor_nodes["5"].position == initial, "A05 finite end")
	stage.reset()


func _resume_release(actor: bool) -> void:
	stage.reset()
	if actor:
		_check((await _execute(DRAW, true)).get("ok", false), "restore actor fixture")
	var start := SHAKE if actor else START
	var stop := RELEASE if actor else STOP
	_check((await _execute(start)).get("ok", false), start + " before stop")
	stage._process(0.036)
	stopping = {}
	_begin_stop(stop)
	stage._process(0.076)
	await process_frame
	var saved := stage.snapshot()
	var at: Vector2 = stage._actor_nodes["5"].position if actor else stage._layers.position
	_check(stopping.is_empty() and stage.restore(saved), stop + " restore during release")
	await process_frame
	_check(not stopping.is_empty() and not stopping.ok, stop + " cancelled obsolete receipt")
	stage.set_paused(true)
	stage._process(1.0)
	stage.set_paused(false)
	_check(at == (stage._actor_nodes["5"].position if actor else stage._layers.position), stop + " paused pose")
	# 19 out of the original 75 ticks have elapsed. A second save must
	# retain the deadline even without the original waiting coroutine.
	for tick in 56:
		stage._process(0.004)
		var active := not stage._sprite_motion.is_empty() if actor else not stage._quake_state.is_empty()
		_check(active == (tick < 55), stop + " duration at tick " + str(tick + 20))
		if tick == 37:
			_check(stage.restore(stage.snapshot()), stop + " resave")
	if actor:
		stage._actor_pose("5", Vector2(150, 0), 1.0)
		stage._process(0.016)
		_check(stage._actors["5"].point[0] == 150, stop + " expired job moved new pose")
	else:
		_check(stage._layers.position == Vector2.ZERO, stop + " restored screen origin")
	stage.reset()


func _run() -> void:
	var catalog := Catalog.open(Paths.root())
	if not graph.configure() or not catalog.error.is_empty():
		printerr("NP graph or formal picture service unavailable")
		quit(1)
		return
	root.add_child(stage)
	stage._media.configure(catalog)
	var enabled := Options.shake
	Options.shake = true
	await _screen()
	await _portrait()
	await _resume_release(false)
	await _resume_release(true)
	Options.shake = enabled
	stage.free()
	Catalog.FastArt.release()
	print("NP screen and single-actor shake failures=", errors)
	quit(0 if errors == 0 else 1)
