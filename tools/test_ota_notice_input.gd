extends SceneTree
## Drive the real H58 unlock notices with isolated flags and audio disabled.
const Paths := preload("res://formal/data_paths.gd")
const Trial := preload("res://formal/trial_ota_store.gd")
const Compiled := preload("res://formal/ota_compiled_program.gd")
const Notice := preload("res://formal/ota_notice_service.gd")
const Host := preload("res://formal/presentation.gd")
const Player := preload("res://formal/player.gd")
var host := Host.new()
var player := Player.new()
var store := Trial.new()
var ticket := {}
var checks := 0
var errors := 0
var issued := 0


func _initialize() -> void:
	_run.call_deferred()


func _check(ok: bool, label: String) -> void:
	checks += 1
	if not ok:
		errors += 1
		printerr("OTA notice failed ", label)


func _run() -> void:
	root.add_child(host)
	host.size = Vector2(800, 600)
	player._presentation = host
	if not store.open_manifest(Paths.manifest_path(), Paths.text_root()) or not host.configure(Paths.root(), true):
		player.free()
		host.free()
		quit(2)
		return
	for scene: String in Notice.Data.ROWS:
		await _test_notice(scene)
	_check(issued == 17, "coverage")
	player.free()
	host.free()
	print("OTA notices ", issued, " sites, ", checks, " checks, errors ", errors)
	quit(1 if errors else 0)


func _execute(location: Dictionary, action: Dictionary) -> void:
	ticket = await host._execute(location, action)


func _click(button: MouseButton, point: Vector2, down: bool, device := 0) -> void:
	var event := InputEventMouseButton.new()
	event.button_index = button
	event.position = point
	event.pressed = down
	event.device = device
	host.request_ota_notice_input(event)


func _test_notice(scene: String) -> void:
	var row: Dictionary = Notice.Data.ROWS[scene]
	var location := {"source": "OTA", "scene": scene, "step": "ota:%s:%d" % [scene, row.site],
			"epoch": "isolated", "visit_id": scene + "-visit"}
	var context := {"epoch": location.epoch, "visit_id": location.visit_id, "mode": "ordinary",
			"root": scene, "flags": {}}
	if row.gate != null:
		context.flags[str(row.gate)] = 1
	var doc := Compiled.normalize(store.load_scene("OTA", scene))
	var step := store.step_at(doc, location.step)
	var result := Notice.plan(location, step, context)
	for phase in ["voice", "modal"]:
		if phase == "voice" and not row.stop_voice:
			continue
		if result.get("kind") != "wait" or result.pending.stage != phase:
			_check(false, scene + " phase " + phase)
			return
		var action: Dictionary = result.action
		action.merge({"epoch": location.epoch, "visit_id": location.visit_id})
		action.args["se_enabled"] = false
		context.pending_service = result.pending
		context.flags.merge(result.write_flags, true)
		ticket = {}
		_execute(location, action)
		if phase == "modal":
			if not host.ota_notice_active():
				_check(false, scene + " did not open " + str(ticket.get("status")))
				return
			issued += 1
			await _interact(scene)
		_check(ticket.get("ok") == true and ticket.get("released") == true, scene + " release " + phase)
		result = Notice.finish(location, step, context, ticket)
	_check(result.get("kind") == "next" and result.get("next_site") == row.to, scene + " return")
	_check(context.flags.get(str(row.seen)) == 1, scene + " unlock")


func _interact(scene: String) -> void:
	var view = host._ota_notice
	var button := MOUSE_BUTTON_LEFT if issued % 2 == 1 else MOUSE_BUTTON_RIGHT
	var target: Vector2 = view._button.get_global_rect().get_center()
	_click(button, target, true)
	host.set_paused(true)
	await process_frame
	_check(not view._ready_for_input and not view._fade.is_running(), scene + " paused fade")
	host.set_paused(false)
	for frame in 180:
		if view._ready_for_input:
			break
		await process_frame
	_click(button, target, false)
	_check(view._ready_for_input and view._fade == null and ticket.is_empty(), scene + " first frame")
	for mode in ["focus", "suspend", "pause", "other device"]:
		_click(button, target, true, 3)
		match mode:
			"focus":
				player.notification(Node.NOTIFICATION_WM_WINDOW_FOCUS_OUT)
				player.notification(Node.NOTIFICATION_WM_WINDOW_FOCUS_IN)
			"suspend":
				player.notification(Node.NOTIFICATION_APPLICATION_PAUSED)
				player.notification(Node.NOTIFICATION_APPLICATION_RESUMED)
			"pause":
				host.set_paused(true)
				host.set_paused(false)
		_click(button, target, false, 4 if mode == "other device" else 3)
		_check(host.ota_notice_active() and ticket.is_empty(), scene + " stale release " + mode)
		if not host.ota_notice_active():
			return
		host.clear_ota_input()
	var expected := "button_1" if button == MOUSE_BUTTON_LEFT else "story_selector1"
	if issued % 3 == 0:
		var escape := InputEventKey.new()
		escape.keycode = KEY_ESCAPE
		escape.pressed = true
		escape.echo = true
		host.request_ota_notice_input(escape)
		_check(ticket.is_empty(), scene + " echo")
		escape.echo = false
		host.request_ota_notice_input(escape)
		expected = "bucket5"
	else:
		_click(button, target, true)
		_click(button, target, false)
	_check(not host.ota_notice_active() and ticket.get("input_intent") == expected, scene + " fresh confirmation")
	if host.ota_notice_active():
		view.cancel()
