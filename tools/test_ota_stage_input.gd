extends SceneTree
## Run the beta1 22_1a eyecatch through its original dispatcher.
## No audio, personal profiles or saves are required.
const Paths := preload("res://formal/data_paths.gd")
const Menu := preload("res://formal/cleared_chapter_select.gd")
const Session := preload("res://formal/session.gd")
const Host := preload("res://formal/presentation.gd")
const Player := preload("res://formal/player.gd")
const Eye := preload("res://formal/ota_eyecatch_control.gd")
const Program := preload("res://formal/ota_compiled_program.gd")
var session := Session.new()
var host := Host.new()
var player := Player.new()
var checks := 0
var errors := 0
var receipt := {}


func _initialize() -> void:
	_run.call_deferred()


func _check(condition: bool, label: String) -> void:
	checks += 1
	if not condition:
		printerr("OTA stage input failed ", label)
		errors += 1


func _run() -> void:
	root.add_child(host)
	host.size = Vector2(800, 600)
	player._presentation = host
	if session._prepare() and host.configure(Paths.root()):
		var ticket := session.cleared_chapter_selection("OTA:22_1a", Menu.DOMAIN)
		var saved: Dictionary = ticket.get("bookmark", {}).get("runtime", {})
		if not saved.is_empty():
			for interruption in ["overlay", "focus", "suspend"]:
				await _exercise(saved, interruption)
			await _all_fast_entries()
	player.free()
	host.free()
	print("OTA stage input ", checks, " checks, errors ", errors)
	quit(0 if checks > 0 and errors == 0 else 1)


func _play(ref: Dictionary, action: Dictionary) -> void:
	receipt = await host._execute(ref, action)


func _key(code: Key) -> InputEventKey:
	var event := InputEventKey.new()
	event.keycode = code
	event.pressed = true
	return event


func _exercise(saved: Dictionary, interruption: String) -> void:
	var event := session.restore(saved, true)
	if event.get("step") != "ota:22_1a:355" or event.get("action", {}).get("command") != Eye.COMMAND:
		_check(false, "wrong chapter entry")
		return
	var action: Dictionary = event.action.duplicate(true)
	var location: Dictionary = event.reference.merged({"epoch": event.epoch, "visit_id": event.visit_id})
	for key in ["epoch", "visit_id", "operation_id"]:
		action[key] = event[key]
	receipt = {}
	_play(location, action)
	var eye = host._ota_stage()._eye_variant
	if eye == null or not eye.active() or eye._phase != "cross_in":
		_check(false, "could not enter the transition " + str(receipt.get("status")))
		return
	var modifier := _key(eye._modifier)
	_check(host.request_story_action_input(modifier), "modifier press")
	_check(host.request_story_action_input(_key(KEY_ENTER)), "confirm press")
	# The overlay or another app receives the key-up.
	match interruption:
		"overlay":
			host.set_paused(true)
			host.request_story_action_input(modifier)
			await process_frame
			_check(eye._phase_ms == 0.0, "paused clock")
			host.set_paused(false)
		"focus":
			player.notification(Node.NOTIFICATION_WM_WINDOW_FOCUS_OUT)
			player.notification(Node.NOTIFICATION_WM_WINDOW_FOCUS_IN)
		"suspend":
			player.notification(Node.NOTIFICATION_APPLICATION_PAUSED)
			player.notification(Node.NOTIFICATION_APPLICATION_RESUMED)
	_check(not eye._modifier_held and not eye._pressed_edge, interruption + " kept input")
	await process_frame
	await process_frame
	_check(not eye._trace[1].get("interrupted", false), interruption + " skipped original fade")
	_check(eye.active() and receipt.is_empty(), interruption + " prematurely returned")
	# A fresh modifier still fast-forwards and returns to the original parent.
	_check(host.request_story_action_input(modifier), interruption + " swallowed new input")
	for frame in 30:
		if not receipt.is_empty():
			break
		await process_frame
	if receipt.is_empty():
		host.clear_presentation()
		await process_frame
		_check(false, interruption + " failed to return")
		return
	_check(receipt.get("ok") == true and receipt.get("released") == true and not eye.active()
			and host._ota_stage()._eye_variant == null, interruption + " stale layers")
	var next := session.complete(event.token, receipt)
	_check(next.get("step") == "ota:22_1a:803", interruption + " wrong return site")
	_check(session.complete(event.token, receipt) == next, interruption + " duplicate completion")


func _all_fast_entries() -> void:
	var controller: Eye = session._ota_eye
	var store := session._store
	var layers := 0
	_check(controller._scenes.size() == 52, "beta1 transition count")
	for id: String in controller._scenes:
		var recipe: Dictionary = controller._scenes[id]
		var doc := store.load_scene("OTA", id)
		if doc.is_empty():
			_check(false, "cannot open " + id)
			continue
		var step := store.step_at(Program.normalize(doc), recipe.step)
		var ref := {"source": "OTA", "scene": id, "step": recipe.step}
		var epoch := "epoch-" + id
		var visit := "visit-" + id
		var plan := controller.make_plan(store, ref, step, epoch, visit, false)
		if plan.get("kind") != "action":
			_check(false, "missing transition " + id)
			continue
		var loc := ref.merged({"epoch": epoch, "visit_id": visit})
		var action: Dictionary = plan.action.merged({"epoch": epoch, "visit_id": visit,
				"operation_id": plan.operation_id})
		action.args["initial_fast"] = true
		var result := await host._execute(loc, action)
		_check(result.get("initial_fast") == true and result.get("ok") == true
				and controller.attest(store, ref, step, result, action, epoch, visit).is_empty()
				and host._ota_stage()._eye_variant == null, "fast transition " + id)
		layers += int(result.get("layers", 0))
	_check(layers == 461, "beta1 transition layers")
