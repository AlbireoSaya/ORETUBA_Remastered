extends SceneTree
## Cancel pending input without retiring the current OTA wait. The
## one-page fixture has no scene data, pictures, audio or profile.
const Host := preload("res://formal/presentation.gd")
const Player := preload("res://formal/player.gd")
var host := Host.new()
var player := Player.new()
var stage
var camera := {}
var cancels := 0
var checks := 0
var errors := 0


func _initialize() -> void:
	_run.call_deferred()


func _check(value: bool, label: String) -> void:
	checks += 1
	if not value:
		printerr("OTA wait input failed ", label)
		errors += 1


func _key(code: Key, down := true) -> InputEventKey:
	var key := InputEventKey.new()
	key.keycode = code
	key.pressed = down
	return key


func _run() -> void:
	root.add_child(host)
	player._presentation = host
	player._motion_bridge = Player.MotionBridgeScript.new()
	player._playing = true
	player.ota_choice_cancelled.connect(func(_ref): cancels += 1)
	stage = host._ota_stage()
	stage._pages.append({"rows": {}})
	for mode in ["focus", "overlay", "suspend"]:
		_audio_and_choice(mode)
		await _camera_wait(mode)
	await _fast_wait()
	await _replace_row()
	player._motion_bridge.free()
	player.free()
	host.free()
	print("OTA wait input ", checks, " checks, errors ", errors)
	quit(1 if errors else 0)


func _interrupt(mode: String) -> void:
	match mode:
		"focus":
			player.notification(Node.NOTIFICATION_WM_WINDOW_FOCUS_OUT)
		"overlay":
			player._set_story_paused(true)
		"suspend":
			player.notification(Node.NOTIFICATION_APPLICATION_PAUSED)


func _resume(mode: String) -> void:
	match mode:
		"focus":
			player.notification(Node.NOTIFICATION_WM_WINDOW_FOCUS_IN)
		"overlay":
			player._set_story_paused(false)
		"suspend":
			player.notification(Node.NOTIFICATION_APPLICATION_RESUMED)


func _audio_and_choice(mode: String) -> void:
	player._state = {"kind": "action", "source": "OTA"}
	player._action_token = "wait"
	for owner in ["timer0", "bgm_transition", "se_slot"]:
		player._ota_audio_wait_owner = owner
		_check(player._consume_ota_wait_input(_key(KEY_ENTER), true, "enter"), "old press")
		_interrupt(mode)
		_resume(mode)
		var old := player._poll_ota_audio_wait(owner, "wait")
		_check(not old.confirm and not old.cancel, mode + " stale " + owner)
		_check(player._consume_ota_wait_input(_key(KEY_ENTER, false), false, "enter"), "orphan release")
		_check(player._consume_ota_wait_input(_key(KEY_ENTER), true, "enter"), "new press")
		var fresh := player._poll_ota_audio_wait(owner, "wait")
		_check(fresh.confirm == (owner == "timer0") and fresh.cancel == (owner != "timer0"), "new " + owner)
		player._consume_ota_wait_input(_key(KEY_ENTER, false), false, "enter")
	player._ota_audio_wait_owner = ""
	player._state = {"kind": "choice", "source": "OTA", "ota_choice_cancel": true,
		"step": "selection", "epoch": "e", "visit_id": "v"}
	cancels = 0
	player._consume_ota_choice_cancel(_key(KEY_ESCAPE), true, "esc")
	_interrupt(mode)
	_resume(mode)
	player._consume_ota_choice_cancel(_key(KEY_ESCAPE, false), false, "esc")
	_check(cancels == 0, mode + " stale cancel")
	player._consume_ota_choice_cancel(_key(KEY_ESCAPE), true, "esc")
	player._consume_ota_choice_cancel(_key(KEY_ESCAPE, false), false, "esc")
	_check(cancels == 1, mode + " new cancel")


func _pan(fast: bool) -> void:
	camera = {}
	stage._pages[0]["pan"] = {"mode": "camera"}
	camera = await stage._camera.wait(stage, 1651, [null, 1], fast)


func _camera_wait(mode: String) -> void:
	_pan(false)
	_check(host.request_story_action_input(_key(KEY_ENTER)), "camera press")
	_interrupt(mode)
	await process_frame
	await process_frame
	_check(stage._pages[0].has("pan") and camera.is_empty(), mode + " stale camera skip")
	_resume(mode)
	_check(host.request_story_action_input(_key(KEY_ENTER)), mode + " camera no longer listening")
	await process_frame
	await process_frame
	_check(camera.get("interrupted") == true, mode + " new camera skip")


func _fast_wait() -> void:
	_pan(true)
	host.set_paused(true)
	await process_frame
	await process_frame
	_check(camera.is_empty(), "paused camera")
	host.set_paused(false)
	await process_frame
	await process_frame
	_check(camera.get("interrupted") == true, "initial fast mode lost")


func _wait_row(result: Dictionary) -> void:
	var loc := {"source": "OTA", "scene": "11_1b"}
	result.merge(await stage._run_foreground(1, 85, [0, null, null, 1], loc, {}))


func _replace_row() -> void:
	var old := {}
	var current := {}
	stage._pages[0].rows = {"0": {"job": {}}}
	_wait_row(old)
	stage.clear()
	_wait_row(current)
	await process_frame
	await process_frame
	_check(old.get("status") == "superseded", "old foreground wait")
	_check(current.is_empty() and stage._row_waiting, "obsolete wait stopped new foreground input")
	stage._pages[0].rows.clear()
	await process_frame
	await process_frame
	_check(current.get("status") == "complete" and not stage._row_waiting, "new foreground wait")
