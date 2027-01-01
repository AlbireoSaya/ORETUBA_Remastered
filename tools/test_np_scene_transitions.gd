extends SceneTree
## Use the installed NP script and the same picture selector as a live scene.
const Paths := preload("res://formal/data_paths.gd")
const Catalog := preload("res://formal/presentation_catalog.gd")
const Graph := preload("res://formal/np_r10_graph.gd")
const Visual := preload("res://formal/np_r10_presentation.gd")
const FIRST := "a01_b0/CODE/22036"
const NEXT := "a01_b0/CODE/22260"
const FADE := "a01_a0/CODE/3160"
var stage := Visual.new()
var graph := Graph.new()
var replies := {}
var serial := 0
var errors := 0
var checks := 0
var eyes := 0
var restored := 0
var sizes := {}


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
	var args := {"semantics":node.semantics, "resources":rows, "source_state":{"ending_skip_input_gate":true},
		"receipt_kind":node.semantics.get("presentation_receipt", {}).get("kind", "")}
	replies[tag] = await stage.run(stage, ref, {"np_request":ticket, "args":args}, Callable())


func _finish(tag: String) -> bool:
	stage._process(5.0)
	await process_frame
	return replies.get(tag, {}).get("ok", false)


func _eye(id: String) -> void:
	eyes += 1
	stage.reset()
	_start(id, "close")
	_check(await _finish("close") and stage._eye_state.get("amount") == 1.0, id + " close")
	if stage._eye_state.is_empty():
		return
	var upper := stage._eye_top.texture as AtlasTexture
	var lower := stage._eye_bottom.texture as AtlasTexture
	var saved := stage.snapshot()
	var size := upper.atlas.get_size()
	sizes[str(size)] = sizes.get(str(size), 0) + 1
	var ok := stage.restore(saved)
	_check(ok, id + " restore")
	if not ok:
		return
	restored += 1
	for pair: Array in [[upper, stage._eye_top], [lower, stage._eye_bottom]]:
		var original: AtlasTexture = pair[0]
		var strip := pair[1].texture as AtlasTexture
		_check(strip != null and strip.atlas.get_size() == size and strip.region == original.region
			and strip.filter_clip and pair[1].size == Vector2(1280, 360), id + " restored region")
	_check(stage._eye_top.position.y == 0 and stage._eye_bottom.position.y == 360
		and stage.snapshot().eye == saved.eye, id + " closed pose")


func _replace(old: String) -> void:
	stage.reset()
	_start(old, "old")
	_check(not replies.has("old") and stage._retired_layers.get_child_count() > 0, old + " started")
	stage.reset()
	_start(FADE, "new")
	var captured := stage._retired_layers.get_children()
	_check(not captured.is_empty(), old + " new capture")
	await process_frame
	_check(replies.has("old") and not replies.old.ok, old + " cancelled")
	_check(not replies.has("new") and stage._retired_layers.get_children() == captured, old + " kept new capture")
	_check(await _finish("new") and stage._retired_layers.get_child_count() == 0, old + " new release")


func _open_eye() -> void:
	stage.reset()
	_start(FIRST, "eye")
	_check(await _finish("eye"), "closed before change")
	_start(NEXT, "open")
	stage._process(0.3)
	await process_frame
	var saved := stage.snapshot()
	_check(not replies.has("open") and saved.eye.amount > 0.0 and saved.eye.amount < 1.0, "opening in progress")
	stage.reset()
	_start(FADE, "replacement")
	await process_frame
	_check(replies.has("open") and not replies.open.ok, "cancelled reveal must not acknowledge the scene")
	_check(await _finish("replacement"), "new scene released")
	var ok := stage.restore(saved)
	_check(ok, "resume partial reveal")
	if ok:
		_check(is_equal_approx(stage._eye_top.position.y, -360.0 * (1.0 - saved.eye.amount))
			and is_equal_approx(stage._eye_bottom.position.y, 720.0 - 360.0 * saved.eye.amount), "partial pose")
		_start(NEXT, "resume")
		_check(await _finish("resume") and stage._eye_state.is_empty() and stage._eye_top.texture == null
			and stage._eye_bottom.texture == null, "new reveal finished")


func _pending_actor(id: String) -> void:
	# The first DrawBS is deferred until the following DrawScene. With a
	# fresh stage, it owns no visible node yet.
	stage.reset()
	_check(stage.snapshot().is_empty(), id + " reset")
	_start(id, "queue")
	var saved := stage.snapshot()
	_check(replies.get("queue", {}).get("ok", false) and not saved.visible
		and saved.pending.size() == 1 and saved.actors.is_empty(), id + " deferred")
	var slot: String = saved.pending.keys()[0]
	var expected: Dictionary = saved.pending[slot]
	_check(stage.restore(saved) and not stage.visible, id + " first restore")
	var again := stage.snapshot()
	_check(again == saved, id + " retained deferred action on resave")
	stage.reset()
	_check(stage.restore(again), id + " second restore")
	var scene: String = graph.node(id).next
	_start(scene, "draw")
	_check(await _finish("draw") and stage._pending.is_empty() and stage._actors.get(slot) == expected
		and stage._actor_nodes.has(slot) and stage._actor_nodes[slot].texture != null, scene + " submitted actor")


func _press(key: Key, down: bool) -> void:
	var event: Variant
	if key == KEY_NONE:
		event = InputEventMouseButton.new()
		event.button_index = MOUSE_BUTTON_LEFT
	else:
		event = InputEventKey.new()
		event.keycode = key
	event.pressed = down
	stage.source_input(event)


func _interruption(id: String, interruption: String, button: Key) -> void:
	stage.reset()
	_start(id, "wait")
	await process_frame
	if Engine.get_process_frames() == stage._waiter.get("frame"):
		await process_frame
	var label := id + " " + interruption + " " + str(button)
	_check(stage.owns_input(), label + " waiting")
	_press(button, true)
	_press(KEY_CTRL, true)
	_check(not stage._held.is_empty() and not stage._ctrl_held.is_empty() and stage._held.values()[0].fresh,
		label + " initial press")
	match interruption:
		"window":
			stage.notification(Node.NOTIFICATION_WM_WINDOW_FOCUS_OUT)
			stage.notification(Node.NOTIFICATION_WM_WINDOW_FOCUS_IN)
		"focus":
			stage.notification(Node.NOTIFICATION_APPLICATION_FOCUS_OUT)
			stage.notification(Node.NOTIFICATION_APPLICATION_FOCUS_IN)
		"application":
			stage.notification(Node.NOTIFICATION_APPLICATION_PAUSED)
			stage.notification(Node.NOTIFICATION_APPLICATION_RESUMED)
		"tree":
			paused = true
			paused = false
		"menu":
			stage.set_paused(true)
			_press(KEY_CTRL, true)
			stage.set_paused(false)
		"reset":
			stage.reset()
			_start(id, "next")
			await process_frame
			_check(replies.has("wait") and not replies.wait.ok, label + " old request cancelled")
			_check(stage._held.is_empty() and stage._ctrl_held.is_empty(), label + " discarded prior input")
			_press(button, true)
			_press(button, false)
			await process_frame
			_check(replies.get("next", {}).get("cause") == "input", label + " new request released")
			return
	_check(stage._ctrl_held.is_empty(), label + " no held skip")
	_press(KEY_CTRL, false)
	_press(button, false)
	await process_frame
	_check(stage.owns_input() and not replies.has("wait"), label + " old release ignored")
	_press(button, true)
	_press(button, false)
	await process_frame
	_check(replies.get("wait", {}).get("cause") == "input", label + " fresh confirm")


func _run() -> void:
	var catalog := Catalog.open(Paths.root())
	if not graph.configure() or not catalog.error.is_empty():
		stage.free()
		quit(2)
		return
	root.add_child(stage)
	stage._media.configure(catalog)
	stage.set_process(false)
	var waits := 0
	for scene: String in graph._index.scenes:
		for step: Dictionary in graph.load_scene(scene).steps:
			var rule: String = step.np_node.get("semantics", {}).get("rule", "")
			if rule == "eyecatch":
				await _eye(step.id)
			if rule == "wait" or step.id == "end_oretuba/CODE/672":
				waits += 1
				for mode: String in ["window", "focus", "application", "tree", "menu", "reset"]:
					for key in [KEY_ENTER, KEY_NONE]:
						await _interruption(step.id, mode, key)
	_check(waits == 20, "waits and end page")
	_check(eyes == 29, "all original eye transitions")
	await _open_eye()
	await _pending_actor("a02_b0/CODE/248")
	for scene: String in ["a04_a1", "a04_a2", "a04_a3", "a04_a4", "a05_b0", "a05_c0", "a05_d0", "a05_e0"]:
		await _pending_actor(scene + "/CODE/336")
	for id: String in [FADE, "end_oretuba/CODE/1160", "end_oretuba/CODE/616", "end_oretuba/CODE/696"]:
		await _replace(id)
	stage.reset()
	await process_frame
	stage.free()
	Catalog.FastArt.release()
	print("NP transitions ", restored, "/", eyes, " ", sizes, " checks ", checks, " errors ", errors)
	quit(int(errors != 0))
